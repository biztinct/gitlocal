# -*- coding: utf-8 -*-
"""`pb.paycal` — the Payroll calendar lens's only server surface.

The cockpit shape this product keeps: an `AbstractModel` facade, `@api.model`
reads, every independent probe in its own `_safe()` so one failing number
answers zero instead of taking the screen down, `env.companies` scoping, a row
cap, and no sudo in a read.

THE QUESTION THIS LENS ANSWERS: how long have I got. Everything else on the
screen is context for the countdown at the top of it.
"""

import logging
from datetime import date

from dateutil.relativedelta import relativedelta

from odoo import _, api, fields, models
from odoo.addons.pb_hr_payroll_formula.pay_calendar import PayCalendar, company_calendar, planned_payday
from odoo.exceptions import AccessError, UserError
from odoo.tools import format_date

from .month_approval import propose_reopen
from .payroll_calendar import _build_month_dates

from .comp_common import (
    GROUP_HEAD, GROUP_USER, P_REMINDERS, flag,
)

_logger = logging.getLogger(__name__)

BOARD_LIMIT = 60


def _refusal():
    return {
        'allowed': False, 'can_write': False,
        'months': [], 'next': None, 'kpis': {}, 'reminders_on': False,
        'why': _("The payroll calendar is looked after by the pay team. Ask "
                 "your payroll lead to add you to it."),
    }


class PbPaycal(models.AbstractModel):
    _name = 'pb.paycal'
    _description = 'Payobook payroll calendar cockpit data'

    @api.model
    def _safe(self, fn, default=0):
        try:
            return fn()
        except Exception as e:              # noqa: BLE001
            _logger.debug('paycal metric failed: %s', e)
            return default

    @api.model
    def _can_read(self):
        user = self.env.user
        return bool(self.env.su or user._is_admin()
                    or user.has_group(GROUP_USER)
                    or user.has_group(GROUP_HEAD))

    @api.model
    def _can_write(self):
        return bool(self.env.su or self.env.user._is_admin()
                    or self.env.user.has_group(GROUP_HEAD))

    @api.model
    def _require_write(self):
        if not self._can_write():
            raise AccessError(_(
                "Building the payroll calendar is for the head of the pay "
                "team."))
        return True

    # ------------------------------------------------------------- the board
    @api.model
    def get_board(self, year=None):
        if not self._can_read():
            return _refusal()
        Cal = self.env['pb.payroll.calendar']
        today = fields.Date.context_today(self)
        year = int(year or today.year)
        scope = ['|', ('company_id', '=', False), ('company_id', 'in', self.env.companies.ids)]
        rows = Cal.search([
            ('month', '>=', date(year, 1, 1)),
            ('month', '<=', date(year, 12, 31)),
            *scope,
        ], order='month', limit=BOARD_LIMIT)
        months = [self._month_row(cal, today) for cal in rows]
        upcoming = [('state', '=', 'upcoming'), ('cutoff_date', '>=', today), *scope]
        next_month = Cal.search(upcoming, order='cutoff_date, id', limit=1)
        nxt = self._month_row(next_month, today) if next_month else None
        can_write = self._can_write()
        return {
            'allowed': True,
            'can_write': can_write,
            'can_build': can_write and Cal.has_access('create'),
            'build_days': self._build_days() if can_write else None,
            'payday_setting': self._payday_setting(),
            'year': year,
            'years': self._years(),
            'months': months,
            'next': nxt,
            'reminders_on': flag(self.env, P_REMINDERS),
            'kpis': {
                'planned': len(months),
                'closed': len([m for m in months if m['state'] == 'closed']),
                'ahead': Cal.search_count(upcoming),
                'reminders': sum(m['reminders'] for m in months),
            },
            'why': '',
        }

    @api.model
    def _years(self):
        today = date.today()
        return [today.year - 1, today.year, today.year + 1]

    @api.model
    def _month_row(self, cal, today):
        left = (cal.cutoff_date - today).days if cal.cutoff_date else None
        return {
            'id': cal.id,
            'label': _month_label(self.env, cal.month) or cal.name or '',
            'short': _month_short(self.env, cal.month.month) if cal.month else '',
            'month': cal.month and cal.month.isoformat() or '',
            'cutoff': cal.cutoff_date and cal.cutoff_date.isoformat() or '',
            'cutoff_label': _friendly(self.env, cal.cutoff_date),
            'pay': cal.pay_date and cal.pay_date.isoformat() or '',
            'pay_label': _friendly(self.env, cal.pay_date),
            'state': cal.state or 'upcoming',
            'days_left': left,
            'is_past': bool(left is not None and left < 0),
            'offsets': cal._offsets(),
            'reminders': len([1 for line in (cal.reminder_log or '').splitlines()
                              if line.strip()]),
            'log': [line for line in (cal.reminder_log or '').splitlines()
                    if line.strip()],
            'notes': cal.notes or '',
            'company': cal.company_id.name or '',
        }

    def _payday_setting(self):
        company = self.env.company
        field = company.fields_get(['pb_payday_conflict'], attributes=['string', 'selection'])['pb_payday_conflict']
        return dict(company=company.name, company_id=company.id, label=field['string'],
                    choices=field['selection'], value=company.pb_payday_conflict)

    def _build_days(self):
        try:
            pattern = self._example_days()
        except AccessError:
            pattern = None
        # A scheme can specify the 29th–31st. The builder only accepts
        # 1–28, so never silently turn a scheme's payday into the 28th.
        if not pattern or not all(1 <= day <= 28 for day in pattern):
            return dict(cutoff=25, pay=1)
        return dict(cutoff=pattern[0], pay=pattern[1])

    def _example_days(self):
        # The builder stores adjusted dates only. Do not infer the original
        # day numbers from them or choose between different pay schemes.
        if 'pb.blueprint.studio' not in self.env:
            return None
        blueprints = self.env['pb.formula.blueprint']
        if not blueprints.has_access('read') or not self.env['hr.formula.config'].has_access('read'):
            return None
        domain = [('company_id', '=', self.env.company.id), ('config_id.parent_branch_id', '=', False),
                  ('config_id.cycle_type', '=', 'regular'), ('state', '!=', 'abandoned')]
        records = blueprints.search(domain + [('config_id.state', '=', 'active')], limit=2)
        if not records:
            records = blueprints.search(domain + [('config_id.state', '!=', 'archived')], limit=2)
        if len(records) != 1 or not records.calendar().get('calendar'):
            return None
        prefs = self.env['pb.blueprint.studio']._calendar_prefs(records)[0]
        if prefs['cutoff_rule'] == prefs['payday_rule'] == 'fixed':
            return prefs['cutoff_day'], prefs['payday_day']
        return None

    @api.model
    def payday_examples(self, cutoff_day=None, pay_day=None):
        """Show each choice without changing the company or creating months."""
        self._require_write()
        company = self.env.company
        if cutoff_day is None and pay_day is None:
            try:
                pattern = self._example_days()
            except AccessError:
                pattern = None
        else:
            if any(type(day) is not int or not 1 <= day <= 28 for day in (cutoff_day, pay_day)):
                raise UserError(_("Enter a closing day and payday from 1 to 28."))
            pattern = cutoff_day, pay_day
        if pattern:
            cutoff_day, pay_day = pattern
            schedule = PayCalendar(lambda y, m: company_calendar(company, y, m))
            first = fields.Date.context_today(self).replace(day=1)
            month = first
            # Prefer an actual collision in the coming year. If there is
            # none, illustrate that all four choices leave these dates alone.
            for offset in range(12):
                candidate = first + relativedelta(months=offset)
                close, _moved_payday = _build_month_dates(
                    candidate, cutoff_day, pay_day, schedule, company.id, 'same_day')
                if close != candidate.replace(day=cutoff_day):
                    month = candidate
                    break
        else:
            # A stable illustration for companies without a fixed-day pattern.
            cutoff_day, pay_day = 20, 21
            month = date(2027, 2, 1)
            schedule = PayCalendar(lambda y, m: (set(range(5)), set(), '', False))

        def show(day):
            return format_date(self.env, day, date_format='EEEE d MMM y')

        usual = planned_payday(month.year, month.month, pay_day, cutoff_day)
        example = (_("Example: closing date %(close)s, usual payday %(pay)s.",
                     close=show(month.replace(day=cutoff_day)), pay=show(usual)) if pattern else
                   _("Example: closing date 20th, payday 21st. In February 2027 the 21st is a Sunday."))
        results = {}
        for key, _label in self._payday_setting()['choices']:
            close, pay = _build_month_dates(month, cutoff_day, pay_day, schedule, company.id, key)
            results[key] = _("Closing date %(close)s · Payday %(pay)s", close=show(close), pay=show(pay))
        if pattern and len(set(results.values())) == 1:
            example += ' ' + _("All four choices give the same dates in this example.")
        return dict(example=example, results=results)

    # ------------------------------------------------------------ the writes
    @api.model
    def save_payday_setting(self, policy, company_id):
        self._require_write()
        company = self.env.company
        if type(company_id) is not int or company_id != company.id:
            raise UserError(_("The company has changed. Open the payroll calendar again."))
        if not isinstance(policy, str) or policy not in dict(self._payday_setting()['choices']):
            raise UserError(_("Choose what to do if payday moves before the closing date."))
        # A pay lead may build months without general company write access.
        # Limit that permission to this one validated field on the current company.
        company.sudo().write({'pb_payday_conflict': policy})
        return self._payday_setting()

    @api.model
    def build_year(self, cutoff_day, pay_day, start_month=False, months=12,
                   offsets='5,2,0', payday_conflict=None, company_id=None):
        self._require_write()
        if not self.env['pb.payroll.calendar'].has_access('create'):
            raise AccessError(_("Ask the head of the pay team to build payroll months."))
        if company_id is not None and (type(company_id) is not int or company_id != self.env.company.id):
            raise UserError(_("The company has changed. Open the payroll calendar again."))
        try:
            with self.env.cr.savepoint():
                if payday_conflict is not None:
                    self.save_payday_setting(payday_conflict, company_id)
                return self.env['pb.payroll.calendar'].build_year(
                    cutoff_day, pay_day, start_month=start_month or False,
                    company_id=self.env.company.id, months=months, offsets=offsets)
        except AccessError:
            raise AccessError(_("Ask the head of the pay team to build payroll months.")) from None

    @api.model
    def set_state(self, calendar_id, state, reason=''):
        """Close or reopen. Only one of the two is a decision (P7)."""
        self._require_write()
        cal = self.env['pb.payroll.calendar'].browse(int(calendar_id)).exists()
        if not cal:
            return False
        if state == 'closed':
            return cal.action_close()
        held = propose_reopen(cal, reason)
        if held is not None:
            if not held.get('applied'):
                return dict(held, pending=True)
            return dict(held.get('result') or {},
                        reference=held.get('reference'))
        return cal.action_reopen(reason)

    @api.model
    def save_month(self, calendar_id, vals):
        self._require_write()
        cal = self.env['pb.payroll.calendar'].browse(int(calendar_id)).exists()
        if not cal:
            return False
        clean = {k: v for k, v in (vals or {}).items()
                 if k in ('cutoff_date', 'pay_date', 'reminder_offset_days',
                          'notes')}
        cal.write(clean)
        return True

    @api.model
    def _month_protection(self, month, company, closed=False):
        """Check the period even before a payroll calendar row exists.

        Only return a reason code. A shared month belongs to all companies.
        """
        if closed:
            return 'closed'
        end = month + relativedelta(months=1)
        live = [('state', '!=', 'cancel')]
        companies = [('company_id', 'in', [False, company.id])] if company else []
        if self.env['hr.payslip'].sudo().with_context(active_test=False).search_count(
                live + companies + [('date_from', '<', end), ('date_to', '>=', month)], limit=1):
            return 'payslip'
        # A run can cover more months than its slips. With no live slips,
        # use the scheme's company and keep unassigned runs in scope.
        runs = self.env['hr.payslip.run'].sudo().with_context(active_test=False)
        fallback = [('slip_ids', 'not any', live)]
        if company and 'pb_formula_config_id' in runs._fields:
            fallback = ['&', *fallback, '|', ('pb_formula_config_id', '=', False),
                        '|', ('pb_formula_config_id.company_id', '=', False),
                        ('pb_formula_config_id.company_id', '=', company.id)]
        scope = ['|', ('slip_ids', 'any', live + companies), *fallback]
        if runs.search_count([('date_start', '<', end), ('date_end', '>=', month)] + scope, limit=1):
            return 'run'
        return False

    @api.model
    def _removal_problem(self, cal):
        cal.ensure_one()
        reason = self._month_protection(cal.month, cal.company_id, cal.state != 'upcoming')
        if not reason:
            return False
        month = format_date(self.env, cal.month, date_format='MMMM y')
        if reason == 'closed':
            return _("%(month)s is closed. Only open months can be removed.", month=month)
        if reason == 'payslip':
            return _("%(month)s already has a payslip. Keep it in the calendar.", month=month)
        return _("%(month)s already has a pay run. Keep it in the calendar.", month=month)

    @api.model
    def remove_month(self, calendar_id):
        """Remove one unused month in the selected company, under the caller's rights."""
        self._require_write()
        if type(calendar_id) is not int or calendar_id <= 0:
            raise UserError(_("Choose a payroll month in this company."))
        cal = self.env['pb.payroll.calendar'].search([('id', '=', calendar_id)])
        if not cal:
            return True  # Already absent from the caller's calendar.
        if cal.company_id != self.env.company:
            raise UserError(_("Choose a payroll month in this company."))
        return cal.unlink()

    @api.model
    def run_reminders_now(self):
        """"Run it now" does EXACTLY what the night does (R53) — same method."""
        self._require_write()
        return self.env['pb.payroll.calendar']._cron_payroll_calendar_reminders()

    @api.model
    def set_reminders(self, enabled):
        self._require_write()
        self.env['ir.config_parameter'].sudo().set_param(
            P_REMINDERS, '1' if enabled else '0')
        return bool(enabled)


def _friendly(env, day):
    """"25 September" — the date on a page, not the one in the database.

    Called from the board's model methods, so `env._()` reads the caller's
    language (LEARN REFRESH step 6). Every placeholder is offered to every
    sentence, so a translation may write the month as a name or a number."""
    if not day:
        return ''
    args = {'day': day.day, 'month': _month_name(env, day.month),
            'num': day.month, 'year': day.year}
    if day.year == date.today().year:
        return env._("%(day)s %(month)s", **args)
    return env._("%(day)s %(month)s %(year)s", **args)


def _month_name(env, month):
    return [env._("January"), env._("February"), env._("March"), env._("April"), env._("May"),
            env._("June"), env._("July"), env._("August"), env._("September"), env._("October"),
            env._("November"), env._("December")][month - 1]


def _month_short(env, month):
    return [env._("Jan"), env._("Feb"), env._("Mar"), env._("Apr"), env._("May"), env._("Jun"),
            env._("Jul"), env._("Aug"), env._("Sep"), env._("Oct"), env._("Nov"),
            env._("Dec")][month - 1]


def _month_label(env, month):
    """"September 2026" — the stored `name` is English for ever (it is
    computed once, in whatever language the write ran in)."""
    if not month:
        return ''
    return env._("%(month)s %(year)s", month=_month_name(env, month.month),
             num=month.month, year=month.year)
