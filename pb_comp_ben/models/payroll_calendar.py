# -*- coding: utf-8 -*-
"""`pb.payroll.calendar` — when inputs close, and when people are paid.

A payroll month has two dates that everybody needs and nobody writes down: the
day changes stop being accepted, and the day money arrives. They live in a
spreadsheet, in somebody's head, or in an email sent every month by hand.

THE REMINDERS ARE THE POINT. A calendar nobody is reminded by is a calendar
nobody reads. The daily job is idempotent per (month, offset): it searches for
the note it would leave before it leaves it, so a cron that runs twice, or a
server restarted mid-morning, sends one email and not two (the vault's
`_cron_expiry_check` shape).

IT SHIPS SWITCHED OFF (R54). The first night after an install would otherwise
email every HR manager about every cut-off already inside its window. Off, the
job COUNTS what it would have sent and logs the number, and the lens says the
same thing on screen with the same number.
"""

import logging
from datetime import date, timedelta

from odoo import _, api, fields, models
from odoo.addons.base.models.ir_model import MODULE_UNINSTALL_FLAG
from odoo.addons.pb_hr_payroll_formula.pay_calendar import (
    MAX_DAYS_BACK, PayCalendar, company_calendar, fixed_payday, planned_payday,
)
from odoo.exceptions import AccessError, MissingError, UserError
from odoo.tools import format_date

from .month_approval import propose_reopen
from .comp_common import GROUP_HEAD, GROUP_USER, P_REMINDERS, flag

_logger = logging.getLogger(__name__)

#: How many months "Build the year ahead" makes.
BUILD_MONTHS = 12

# An RPC value cannot be this object, even if the caller knows the key.
_DEMO_MONTH_REMOVAL = object()


class PayrollCalendarCompany(models.Model):
    _inherit = 'res.company'

    pb_payday_conflict = fields.Selection([
        ('close_before', 'Move the closing date too'),
        ('same_day', 'Close and pay on the same day'),
        ('pay_after', 'Pay on the next working day instead'),
        ('keep', 'Keep payday on its usual date'),
    ], string='If the moved payday falls before the closing date',
        required=True, default='close_before', copy=False)

    def write(self, vals):
        if 'pb_payday_conflict' in vals:
            self.env['pb.paycal']._require_write()
        return super().write(vals)


class PbPayrollCalendar(models.Model):
    _name = 'pb.payroll.calendar'
    _description = 'Payroll month'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'month desc, id desc'

    #: R3 — `activity_schedule()` lives on `mail.activity.mixin`, not on
    #: `mail.thread`; a model that inherits only the latter raises AttributeError
    #: inside the per-record try/except and reports zero nudges forever.

    name = fields.Char(compute='_compute_name', store=True, string='Month')
    month = fields.Date(string='Month', required=True, index=True,
                        help='Any day in the month; the first is what is kept.')
    cutoff_date = fields.Date(string='Changes close', required=True,
                              tracking=True)
    pay_date = fields.Date(string='People are paid', required=True,
                           tracking=True)
    country_id = fields.Many2one('res.country', string='Country')
    company_id = fields.Many2one(
        'res.company', string='Company', index=True,
        default=lambda self: self.env.company)
    reminder_offset_days = fields.Char(
        string='Remind this many days before', default='5,2,0',
        help='Days before the closing date to send a reminder, separated by '
             'commas. 0 means on the day itself.')
    state = fields.Selection(
        [('upcoming', 'Ahead'), ('closed', 'Closed')],
        default='upcoming', required=True, tracking=True, string='Status')
    notes = fields.Text(string='Notes')
    reminder_log = fields.Text(string='Reminders sent', readonly=True,
                               copy=False)

    _month_company_uniq = models.Constraint(
        'unique(month, company_id)',
        'There is already a payroll month for that month.')

    @api.depends('month')
    def _compute_name(self):
        for rec in self:
            rec.name = rec.month.strftime('%B %Y') if rec.month else _('Month')

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('month'):
                vals['month'] = fields.Date.to_date(vals['month']).replace(day=1)
        return super().create(vals_list)

    def write(self, vals):
        if vals.get('month'):
            vals['month'] = fields.Date.to_date(vals['month']).replace(day=1)
        return super().write(vals)

    def _lock_months(self):
        # SKIP LOCKED omits both busy rows and IDs that are already gone.
        # Only a skipped row that still exists needs a retry.
        locked = self.try_lock_for_update()
        if (self - locked).exists():
            raise UserError(_("Someone else is changing this month. Try again in a moment."))
        return locked

    def _unlink_demo_month(self, seed, registration):
        """Only the single month from this seed's register may skip protection."""
        self.ensure_one()
        registration.ensure_one()
        if (registration._name != 'pb.demo.record' or registration.seed_id != seed
                or registration.model_name != self._name or registration.res_id != self.id):
            raise UserError(_("%(month)s is not part of this demo. It was kept.",
                              month=format_date(self.env, self.month, date_format='MMMM y')))
        return self.with_context(_pb_demo_month=(_DEMO_MONTH_REMOVAL, self.id)).unlink()

    @api.ondelete(at_uninstall=True)
    def _check_month_removal(self):
        # Even the framework's uninstall flag can arrive in an RPC context.
        # Only a real registry rebuild can use it.
        if self.env.context.get(MODULE_UNINSTALL_FLAG) and self.env.su and not self.env.registry.ready:
            return
        locked = self._lock_months()
        if len(self) == 1 and self.env.context.get('_pb_demo_month') == (_DEMO_MONTH_REMOVAL, self.id):
            return
        service = self.env['pb.paycal']
        for cal in locked:
            problem = service._removal_problem(cal)
            if problem:
                raise UserError(problem)

    # -------------------------------------------------------------- offsets
    def _offsets(self):
        """The reminder offsets, largest first, as clean integers."""
        self.ensure_one()
        raw = self.reminder_offset_days or '5,2,0'
        out = []
        for piece in str(raw).split(','):
            piece = piece.strip()
            if not piece:
                continue
            try:
                out.append(abs(int(float(piece))))
            except (TypeError, ValueError):
                continue
        return sorted(set(out), reverse=True)

    def action_close(self):
        for rec in self:
            rec.state = 'closed'
            rec.message_post(body=_("This month is closed to changes."))
        return True

    def action_reopen(self, reason=''):
        """Take a closed month back. Somebody else has to agree (P7)."""
        for rec in self:
            held = propose_reopen(rec, reason)
            if held is not None and not held.get('applied'):
                continue
            if held is not None:
                continue        # the approved reopen already ran
            rec.state = 'upcoming'
        return True

    # ------------------------------------------------------------ the builder
    @api.model
    def build_year(self, cutoff_day, pay_day, start_month=False,
                   company_id=False, country_id=False, months=BUILD_MONTHS,
                   offsets='5,2,0'):
        """Make the next twelve months from one pattern.

        Skips a month that already exists rather than refusing the whole batch —
        somebody who builds a year in March and again in April wants the nine
        months they have not got, not an error message.
        """
        try:
            cutoff_day = max(1, min(28, int(cutoff_day)))
            pay_day = max(1, min(28, int(pay_day)))
            months = max(1, min(24, int(months)))
        except (TypeError, ValueError):
            raise UserError(_(
                "The closing day and the pay day have to be day numbers "
                "between 1 and 28."))
        company = self.env['res.company'].browse(int(company_id)) \
            if company_id else self.env.company
        first = fields.Date.to_date(start_month) if start_month else \
            fields.Date.context_today(self)
        first = first.replace(day=1)
        schedule = PayCalendar(lambda y, m: company_calendar(company, y, m))
        made, skipped = [], 0
        for i in range(months):
            month = _add_months(first, i)
            if self.search_count([('month', '=', month),
                                  ('company_id', '=', company.id)]):
                skipped += 1
                continue
            cutoff, pay = _build_month_dates(
                month, cutoff_day, pay_day, schedule, company.id, company.pb_payday_conflict)
            made.append(self.create({
                'month': month,
                'cutoff_date': cutoff,
                'pay_date': pay,
                'company_id': company.id,
                'country_id': int(country_id) if country_id else False,
                'reminder_offset_days': offsets or '5,2,0',
            }).id)
        return {'created': len(made), 'skipped': skipped, 'ids': made}

    # ----------------------------------------------------------- the reminders
    @api.model
    def _cron_payroll_calendar_reminders(self):
        """Daily. One mail per (month, offset), ever.

        R36 — "today" is taken from the SERVER, because a date written from a
        laptop a day ahead makes a date-driven job look broken when it is fine.
        """
        today = fields.Date.context_today(self)
        on = flag(self.env, P_REMINDERS)
        sent, would = 0, 0
        rows = self.search([('state', '=', 'upcoming'),
                            ('cutoff_date', '>=', today - timedelta(days=1))])
        for cal in rows:
            try:
                offset = cal._due_offset(today)
                if offset is None:
                    continue
                if cal._already_reminded(offset):
                    continue
                if not on:
                    would += 1
                    continue
                if cal._send_reminder(offset):
                    cal._note_reminder(offset)
                    sent += 1
            except Exception:               # noqa: BLE001 — one month, not all
                _logger.exception(
                    'pb_comp_ben: reminder failed for payroll month %s', cal.id)
        if on:
            _logger.info('pb_comp_ben: sent %s cut-off reminder(s)', sent)
        else:
            _logger.info(
                'pb_comp_ben: cut-off reminders are switched off — %s would '
                'have gone out today', would)
        return {'sent': sent, 'would': would, 'enabled': on}

    def _due_offset(self, today):
        """Which reminder is due today, if any."""
        self.ensure_one()
        if not self.cutoff_date:
            return None
        days = (self.cutoff_date - today).days
        return days if days in self._offsets() else None

    def _already_reminded(self, offset):
        self.ensure_one()
        return ('#%s' % offset) in (self.reminder_log or '')

    def _note_reminder(self, offset):
        self.ensure_one()
        stamp = '#%s %s' % (offset, fields.Date.to_string(
            fields.Date.context_today(self)))
        self.reminder_log = '\n'.join(
            filter(None, [self.reminder_log or '', stamp]))

    def _recipients(self):
        """Who is told. The pay team, by GROUP — transitively.

        R7 — `res.users.group_ids` is DIRECT membership only and misses everyone
        who holds a group through `implied_ids`, which is most administrators.
        `res.groups.all_user_ids` is the transitive set.
        """
        self.ensure_one()
        emails = []
        for xmlid in (GROUP_HEAD, GROUP_USER):
            group = self.env.ref(xmlid, raise_if_not_found=False)
            if not group:
                continue
            for user in group.sudo().all_user_ids:
                if user.email and user.email not in emails:
                    emails.append(user.email)
        return emails

    def _send_reminder(self, offset):
        """One email to the pay team. Recipient passed EXPLICITLY (R6)."""
        self.ensure_one()
        template = self.env.ref('pb_comp_ben.mail_template_cutoff_reminder',
                                raise_if_not_found=False)
        if not template:
            _logger.warning('pb_comp_ben: the cut-off reminder email is missing')
            return False
        to = self._recipients()
        if not to:
            self.message_post(body=_(
                "Nobody in the pay team has an email address, so the reminder "
                "was not sent."))
            return False
        template.sudo().with_context(
            pb_cutoff_offset=offset).send_mail(
                self.id, force_send=False,
                email_values={'email_to': ','.join(to)})
        self.message_post(body=_(
            "Reminder sent — %(when)s.",
            when=(_("changes close today") if offset == 0
                  else _("%s days before changes close") % offset)))
        return True

    # -------------------------------------------------------------- the reads
    @api.model
    def next_cutoff(self, company_id=False):
        """The next month whose changes have not closed yet."""
        today = fields.Date.context_today(self)
        domain = [('state', '=', 'upcoming'), ('cutoff_date', '>=', today)]
        if company_id:
            domain.append(('company_id', '=', int(company_id)))
        return self.search(domain, order='cutoff_date, id', limit=1)


def _build_month_dates(month, cutoff_day, pay_day, schedule, company_id, policy):
    """Resolve the date pair for both a new month and the builder examples."""
    cutoff = month.replace(day=cutoff_day)
    usual = planned_payday(month.year, month.month, pay_day, cutoff_day)
    try:
        workdays = schedule.month(month.year, month.month)[0]
        pay = fixed_payday(month.year, month.month, pay_day, cutoff_day, workdays, schedule)[0]
        if pay >= cutoff:
            return cutoff, pay
        if policy == 'same_day':
            return pay, pay
        if policy in ('close_before', 'pay_after'):
            # Step from the moved payday for a closing date, or from the
            # original payday for a later payment. Either can cross months.
            forward = policy == 'pay_after'
            for offset in range(1, MAX_DAYS_BACK + 1):
                day = (usual + timedelta(days=offset) if forward
                       else pay - timedelta(days=offset))
                if day.weekday() in schedule.month(day.year, day.month)[0] and day not in schedule:
                    return (cutoff, day) if forward else (day, pay)
    except (AccessError, MissingError, KeyError, ValueError, OverflowError):
        _logger.warning('Cannot read working days for company %s in %s. Keeping the planned payday.',
                        company_id, month)
    # Explicit keep, an unavailable calendar, or no suitable day within the limit.
    return cutoff, usual


def _add_months(day, n):
    """The first of the month `n` months after `day`'s month."""
    month0 = day.month - 1 + n
    year = day.year + month0 // 12
    month = month0 % 12 + 1
    return date(year, month, 1)
