"""Review the next January in the current company. Recheck every selection on save."""
from datetime import date, datetime, timedelta
import json

from odoo import _, api, fields, models
from odoo.exceptions import UserError
from odoo.addons.pb_timeoff.models.rize_policy import _manager


class OpeningReview(models.AbstractModel):
    _inherit = 'pb.leave.policy.studio'

    @api.model
    def january_review(self, year=None):
        _manager(self.env)
        today = fields.Date.today()
        year = int(year or today.year + 1)
        if year not in (today.year, today.year + 1):
            raise UserError(_('Choose this year or next year.'))
        start = date(year, 1, 1)
        prior = start - timedelta(days=1)
        company = self.env.company
        staff = self.env['hr.employee'].search([('company_id', '=', company.id)], order='name, id')
        editions = self.env['pb.leave.policy.edition'].search([
            ('company_id', '=', company.id), ('state', '=', 'published'),
            ('effective_from', '<=', start), '|', ('effective_to', '=', False), ('effective_to', '>=', start)])
        by_family = {(p.code, p.country_id.id): p for p in editions}
        types = self.env['hr.leave.type'].search([
            ('company_id', 'in', [False, company.id]), ('pb_policy_category', 'in', ['annual', 'wellness'])])
        jobs = self.env['pb.leave.policy.year.opening'].search([
            ('company_id', '=', company.id), ('year', '=', year)])
        existing = {job.employee_id.id: job for job in jobs}
        planning = jobs._planning(company, year)
        allocations = self.env['hr.leave.allocation'].search([
            ('employee_id', 'in', staff.ids), ('state', '!=', 'refuse'),
            ('holiday_status_id', 'in', types.ids), ('date_from', '<=', date(year, 12, 31)),
            '|', ('date_to', '=', False), ('date_to', '>=', prior)])
        by_person = allocations.grouped('employee_id')
        leaves = self.env['hr.leave'].search([
            ('employee_id', 'in', staff.ids), ('holiday_status_id', 'in', types.ids),
            ('request_date_from', '<=', prior), ('state', 'in', ['confirm', 'validate1', 'validate'])])
        waiting = {(l.employee_id.id, l.holiday_status_id.id) for l in leaves
                   if l.state != 'validate' or l.request_date_to >= start}
        rows = []
        for emp in staff:
            family = emp.sudo().pb_leave_policy_id
            country = emp.pb_leave_country_id or family.country_id
            policy = by_family.get((family.code, country.id)) if family else None
            joined = emp['date_of_joining'] if 'date_of_joining' in emp._fields else emp.first_contract_date
            row = dict(id=emp.id, name=emp.name, country=country.name or _('Check country'),
                       joined=str(joined) if joined else '', ready=False, status='', wellness=0)
            rows.append(row)
            if emp.id in existing:
                job = existing[emp.id]
                row['status'] = {'scheduled': _('Scheduled'), 'done': _('Completed'),
                                 'blocked': _('Needs review'), 'draft': _('Draft')}[job.state]
                row['detail'] = job.result if job.state == 'blocked' else ''
                if job.state == 'scheduled':
                    if emp._left_before_leave_year(year):
                        row.update(status=_('Needs review'), detail=_('This person left before January. Check their final pay.'))
                    elif (emp.id, job.leave_type_id.id) in waiting:
                        row.update(status=_('Needs review'), detail=_('Scheduled. Resolve open or cross-year requests before January.'))
                    elif planning['enabled'] and year > today.year:
                        plan = job.sudo()._forecast(today, planning)
                        if not plan:
                            row.update(status=_('Needs review'), detail=_('Check eligibility and existing grants.'))
                        elif plan['short']:
                            row.update(status=_('Needs review'), detail=_('Next year’s bookings exceed the estimate. Check the requests.'))
                        else:
                            row['plan'] = plan
            elif emp._left_before_leave_year(year):
                row['status'] = _('This person left before January. Check their final pay.')
            elif not family:
                row['status'] = _('No policy assigned')
            elif not policy or country != family.country_id:
                row['status'] = _('Check the policy for 1 January')
            elif not joined or joined > start:
                row['status'] = _('Check the joining date')
            elif policy.full_time_only and not emp.sudo().pb_policy_full_time_confirmed:
                row['status'] = _('Check eligibility')
            elif today > start:
                row['status'] = _('Use a reviewed opening balance')
            else:
                kinds = types.filtered(lambda t: t.pb_policy_country_id == country and t.requires_allocation)
                annual = kinds.filtered(lambda t: t.pb_policy_category == 'annual')
                sick = kinds.filtered(lambda t: t.pb_policy_category == 'wellness')
                rule = policy._rule_for('wellness')
                grants = by_person.get(emp, allocations.browse())
                if len(annual) != 1 or annual.request_unit == 'hour':
                    row['status'] = _('Check the annual leave type and your access')
                elif (emp.id, annual.id) in waiting:
                    row['status'] = _('Resolve open or cross-year requests')
                elif grants.filtered(lambda a: a.holiday_status_id in (annual | sick)
                                     and (not a.date_to or a.date_to >= start)):
                    row['status'] = _('Review existing grants for this year')
                elif sick and (len(sick) != 1 or sick.request_unit == 'hour' or not rule
                               or rule.counting != 'working' or rule.limit_period != 'year'
                               or rule.review_reason or rule.quantity <= 0):
                    row['status'] = _('Check the sick leave rule')
                else:
                    closing = grants.filtered(lambda a: a.holiday_status_id == annual and a.date_to == prior)
                    reviewed = policy._reviewed_close(emp, annual, year)
                    if reviewed and (closing or reviewed.joined != joined or reviewed.edition_id != policy):
                        row['status'] = _('Review the imported closing balance')
                    elif (joined < start and not closing and not reviewed and not policy._has_reviewed_zero_close(emp, annual, prior)):
                        row['status'] = _('Confirm the closing balance')
                    elif any(a.state != 'validate' or not a.pb_policy_posting_id
                             or a.allocation_type != 'regular' for a in closing):
                        row['status'] = _('Check the December grant')
                    else:
                        row.update(ready=True, status=_('Ready'), edition=policy.id, annual=annual.id,
                                   days=policy.annual_days, cap=policy._carry_limit(year - joined.year) if closing or reviewed else 0,
                                   wellness=rule.quantity if sick else 0, sick=sick.id or False)
        for row in rows:
            row['needs_review'] = not row['ready'] and row['status'] not in (_('Scheduled'), _('Completed'))
        cron = self.env.ref('pb_timeoff.cron_policy_year_opening').sudo()
        return dict(rows=rows, year=year, current=today.year, company=company.name, enabled=cron.active, planning=planning)

    @api.model
    def authorize_january(self, year, selected, reference, enable=False):
        _manager(self.env)
        if not isinstance(reference, str) or not reference.strip() or not selected:
            raise UserError(_('Select people and enter who approved the opening.'))
        preview = self.january_review(year)
        ready = {row['id']: row for row in preview['rows'] if row['ready']}
        values = []
        for item in selected:
            row = ready.pop(item['id'], None)
            if not row or row != item:
                raise UserError(_('The records changed. Refresh the list and check the people again.'))
            values.append(dict(employee_id=row['id'], edition_id=row['edition'], year=preview['year'],
                               leave_type_id=row['annual'], wellness_type_id=row['sick'],
                               employment_start=row['joined'], review_reference=reference.strip()))
        Opening = self.env['pb.leave.policy.year.opening']
        cron = self.env.ref('pb_timeoff.cron_policy_year_opening').sudo()
        if not cron.active:
            if enable is not True or Opening.sudo().search_count([('state', '=', 'scheduled')]):
                raise UserError(_('Ask a system administrator to review the existing schedule and start the daily job.'))
            # The only job this action can enable. No backdated runs or other queued work.
            cron.write({'active': True, 'nextcall': datetime(preview['year'], 1, 1, 0, 5),
                        'interval_number': 1, 'interval_type': 'days'})
        Opening.create(values).action_schedule()
        return len(values)

    @api.model
    def save_planning(self, year, values, expected):
        _manager(self.env)
        company = self.env.company
        opening = self.env['pb.leave.policy.year.opening']
        if type(year) is not int or year != fields.Date.today().year + 1:
            raise UserError(_('Choose next year to change advance booking.'))
        current = opening._planning(company, year)
        if current != expected:
            raise UserError(_('These dates changed. Refresh the page and try again.'))
        if not isinstance(values, dict) or type(values.get('enabled')) is not bool:
            raise UserError(_('Check the advance booking settings.'))
        try:
            first, show, expiry = (date.fromisoformat(values[k]) for k in ('book_from', 'show_from', 'expires'))
        except (TypeError, KeyError, ValueError):
            raise UserError(_('Enter all three dates.'))
        if first.year != year - 1 or show.year != year - 1 or first > show or expiry.year != year:
            raise UserError(_('Start booking this year, show the estimate on or after that date and choose an expiry next year.'))
        data = dict(enabled=values['enabled'], book_from=str(first), show_from=str(show), expires=str(expiry))
        jobs = opening.sudo().search([('company_id', '=', company.id), ('year', '=', year)])
        if data == current:
            return current
        if jobs:
            jobs._stamp({'booking_revision': max(jobs.mapped('booking_revision')) + 1})
            if self.env['hr.leave'].sudo().search_count([
                    ('employee_id', 'in', jobs.employee_id.ids), ('holiday_status_id', 'in', jobs.leave_type_id.ids),
                    ('state', 'in', ['confirm', 'validate1', 'validate']),
                    ('request_date_from', '>=', date(year, 1, 1)), ('request_date_from', '<=', date(year, 12, 31))], limit=1):
                raise UserError(_('There are already bookings for this year. Review them before changing the dates.'))
        self.env['ir.config_parameter'].sudo().set_param(opening._planning_key(company, year), json.dumps(data))
        return data
