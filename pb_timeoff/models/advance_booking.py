"""Reserve next year's scheduled annual leave without posting a December grant."""
from datetime import date, timedelta
import json

from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError


class AnnualOpening(models.Model):
    _inherit = 'pb.leave.policy.year.opening'

    # Touch the same row for simultaneous bookings. With repeatable-read, the
    # second transaction must retry with a snapshot including the first one.
    booking_revision = fields.Integer(default=0, readonly=True, copy=False)

    @api.model
    def _planning_key(self, company, year):
        return 'pb_timeoff.annual_planning.%d.%d' % (company.id, year)

    @api.model
    def _planning(self, company, year):
        raw = self.env['ir.config_parameter'].sudo().get_param(self._planning_key(company, year))
        return json.loads(raw) if raw else {
            'enabled': False, 'book_from': str(date(year - 1, 12, 1)),
            'show_from': str(date(year - 1, 12, 27)), 'expires': str(date(year, 12, 31)),
        }

    def _annual_reservations(self):
        self.ensure_one()
        return self.env['hr.leave'].sudo().search([
            ('employee_id', '=', self.employee_id.id), ('holiday_status_id', '=', self.leave_type_id.id),
            ('request_date_from', '>=', date(self.year, 1, 1)),
            ('request_date_from', '<=', date(self.year, 12, 31)),
            ('state', 'in', ['confirm', 'validate1', 'validate'])])

    def _check_reserved_days(self, carry, expires):
        """No automatic negative balance or silent cancellation at final close."""
        self.ensure_one()
        requests = self._annual_reservations()
        total = sum(requests.mapped('number_of_days'))
        later = sum(requests.filtered(lambda r: r.request_date_to > expires).mapped('number_of_days'))
        if (total > self.edition_id.annual_days + carry + 0.00001
                or later > self.edition_id.annual_days + 0.00001):
            raise UserError(_('Next year’s requests exceed the final balance. Review the dates and amounts before retrying.'))

    def _forecast(self, today, settings):
        """Private. Call only for the employee or an authorised administrator."""
        self.ensure_one()
        employee, kind, policy = self.employee_id, self.leave_type_id, self.edition_id
        start = date(self.year, 1, 1)
        prior = start - timedelta(days=1)
        if (self.state != 'scheduled' or not self.authorized_by or not employee.active
                or (employee.pb_leave_country_id and employee.pb_leave_country_id != policy.country_id)
                or employee.company_id != self.company_id or not kind.active or not kind.requires_allocation
                or kind.pb_policy_category != 'annual' or kind.request_unit == 'hour'
                or (kind.company_id and kind.company_id != employee.company_id)
                or (kind.pb_policy_country_id and kind.pb_policy_country_id != policy.country_id)
                or employee._pb_policy_for_date(start) != policy
                or (policy.full_time_only and not employee.pb_policy_full_time_confirmed)
                or self.employment_start > start or self._left_before_opening()):
            return None
        grants = self.env['hr.leave.allocation'].sudo().search([
            ('employee_id', '=', employee.id), ('holiday_status_id', '=', kind.id),
            ('state', '!=', 'refuse'), ('date_from', '<=', date(self.year, 12, 31)),
            '|', ('date_to', '=', False), ('date_to', '>=', prior)])
        # Never blend a real opening or an unmanaged entitlement with a forecast.
        if any(g.state != 'validate' or g.date_to != prior or not g.pb_policy_posting_id
               or g.allocation_type != 'regular' for g in grants):
            return None
        reviewed = policy._reviewed_close(employee, kind, self.year)
        if reviewed and (grants or reviewed.joined != self.employment_start or reviewed.edition_id != policy):
            return None
        if (self.employment_start < start and not grants and not reviewed
                and not policy._has_reviewed_zero_close(employee, kind, prior)):
            return None
        carry = 0
        shown = str(today) >= settings['show_from']
        if shown and reviewed:
            carry = min(policy._carry_limit(self.year - self.employment_start.year), reviewed.closing)
        if shown and grants:
            # Include approved time and reserve pending December requests.
            by_grant = policy._closing_usage(employee, kind, prior)
            remaining = sum(max(0, by_grant.get(g, {}).get('virtual_remaining_leaves', 0)) for g in grants)
            carry = min(policy._carry_limit(self.year - self.employment_start.year), remaining)
        requests = self._annual_reservations()
        booked = sum(requests.filtered(lambda r: r.state == 'validate').mapped('number_of_days'))
        waiting = sum(requests.filtered(lambda r: r.state != 'validate').mapped('number_of_days'))
        expires = fields.Date.to_date(settings['expires'])
        later = sum(requests.filtered(lambda r: r.request_date_to > expires).mapped('number_of_days'))
        remaining = policy.annual_days + carry - booked - waiting
        return dict(year=self.year, new=policy.annual_days, carry=round(carry, 4), shown=shown,
                    booked=booked, waiting=waiting, left=round(remaining, 4),
                    later=round(policy.annual_days - later, 4), expires=settings['expires'],
                    short=remaining < -0.00001 or later > policy.annual_days + 0.00001)

    @api.model
    def _for_dates(self, employee, kind, first, last, reserve=False):
        today = fields.Date.today()
        if (not first or first.year != today.year + 1 or not last or last.year != first.year
                or kind.pb_policy_category != 'annual'):
            return None
        settings = self._planning(employee.company_id, first.year)
        if not settings['enabled'] or str(today) < settings['book_from']:
            return None
        job = self.sudo().search([('employee_id', '=', employee.id), ('leave_type_id', '=', kind.id),
                                  ('state', '=', 'scheduled'), ('year', '=', first.year)], limit=1)
        if not job:
            return None
        if reserve:
            job._stamp({'booking_revision': job.booking_revision + 1})
        projection = job._forecast(today, settings)
        if projection:
            if str(last) > settings['expires']:
                projection['left'] = min(projection['left'], projection['later'])
            projection['note'] = _(
                'Estimated for %(year)s. Your final balance depends on leave taken through 31 December.',
                year=first.year)
        return projection


class AnnualReservation(models.Model):
    _inherit = 'hr.leave'

    def write(self, vals):
        # Core misses an end-date-only edit and changes between half and
        # whole days. Re-check those edits against the scheduled budget.
        result = super().write(vals)
        if (set(vals) & {'request_date_to', 'request_unit_half', 'request_date_from_period',
                         'request_date_to_period', 'number_of_days'}
                and not set(vals) & {'request_date_from', 'date_from', 'date_to',
                                     'holiday_status_id', 'employee_id', 'state'}):
            year = fields.Date.today().year + 1
            opening = self.env['pb.leave.policy.year.opening']
            changed = self.filtered(lambda r: r.state in ('confirm', 'validate1', 'validate')
                                    and r.request_date_to and r.request_date_to.year >= year
                                    and r.holiday_status_id.pb_policy_category == 'annual'
                                    and opening._planning(r.employee_id.sudo().company_id, year)['enabled'])
            if changed:
                changed._check_validity()
        return result

    def _check_validity(self):
        """Use the scheduled budget only before an allocation exists.

        All other requests retain the native allocation and mandatory-day checks.
        The reservation sum includes every current row, including this batch.
        """
        regular = self
        for leave in self.sorted(lambda l: (l.employee_id.id, l.holiday_status_id.id)):
            if leave.state not in ('confirm', 'validate1', 'validate'):
                continue
            opening = self.env['pb.leave.policy.year.opening']
            if (leave.request_date_from and leave.request_date_to
                    and leave.request_date_from.year <= fields.Date.today().year < leave.request_date_to.year
                    and leave.holiday_status_id.pb_policy_category == 'annual'
                    and opening._planning(leave.employee_id.sudo().company_id, fields.Date.today().year + 1)['enabled']):
                raise ValidationError(_('Send separate annual leave requests for December and January.'))
            projection = opening._for_dates(
                leave.employee_id.sudo(), leave.holiday_status_id.sudo(),
                leave.request_date_from, leave.request_date_to, reserve=True)
            if not projection:
                continue
            if leave.has_mandatory_day and not self.env.user.has_group('hr_holidays.group_hr_holidays_user'):
                raise ValidationError(_('You cannot request leave on a mandatory working day.'))
            if projection['short']:
                raise ValidationError(_('This request exceeds next year’s available days. Shorten it or ask HR to review your balance.'))
            regular -= leave
        if regular:
            return super(AnnualReservation, regular)._check_validity()
