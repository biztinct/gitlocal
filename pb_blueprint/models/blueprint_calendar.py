# -*- coding: utf-8 -*-
"""The pay calendar and where the money goes — the server half.

Three decisions live here, and none of them is a payroll formula:

* **when inputs close**, so everybody knows the day after which a change waits
  for the next run;
* **which day is payday**, expressed as a rule rather than a date — "the second
  last working day" survives every month, a date does not — and shown as the
  real date it lands on next, worked out from the company's own working
  calendar and the public holidays on it;
* **what to do with a late input**, which is a policy, not a setting: carrying
  it forward, approving an off-cycle run, or reopening under two signatures are
  three different promises to the people being paid.

Payment currency is the configuration's own and is shown, never chosen: a
configuration that calculates in one currency and pays in another is a bank
conversion at release, not a payroll formula. The bank identifier type is a
preference the bank layouts read; no account number is ever invented here.
"""
import json
from datetime import date, datetime, timedelta

import pytz

from odoo import _, api, fields, models
from odoo.exceptions import AccessError

from .payday import (CUTOFF_RULES, DEFAULT_WORKDAYS, MAX_DAYS_BEFORE,
                     PAYDAY_RULES, PayCalendar, next_month)

LATE_POLICIES = ('next_cycle', 'off_cycle', 'reopen')
BANK_ID_TYPES = ('domestic', 'swift')

DEFAULT_CALENDAR = {
    # THE CUT-OFF IS A RULE NOW, AND `cutoff_day` IS STILL HERE.
    #
    # It used to be a bare day number, and every configuration on every
    # database has one stored. Defaulting the new rule to `fixed` means a draft
    # saved before today reads back as exactly what it was — "inputs close on
    # the 20th" — rather than silently becoming a different promise during an
    # upgrade. The day keeps its meaning under the fixed rule and is ignored,
    # not deleted, under the other two, so switching rules and switching back
    # returns the number the person typed.
    'cutoff_rule': 'fixed',
    'cutoff_day': 20,
    'cutoff_days_before': 3,
    'payday_rule': 'last_working',
    'payday_day': 25,
    'late_inputs': 'next_cycle',
}

DEFAULT_PAYMENT = {
    'bank_id_type': 'domestic',
}


class PbBlueprintCalendar(models.AbstractModel):
    _inherit = 'pb.blueprint.studio'

    # ==================================================================
    # Reading the tab
    # ==================================================================
    @api.model
    def bp_calendar_data(self, config_id):
        config, blueprint, err = self._guard(config_id, require_blueprint=False)
        if err:
            return err
        calendar, payment = self._calendar_prefs(blueprint)
        return {
            'ok': True,
            'calendar': calendar,
            'payment': dict(payment, currency=config.currency_id.name or '',
                            currency_symbol=config.currency_id.symbol or ''),
            'preview': self._payday_preview(config, blueprint, calendar),
            'doors': {'pay_delivery': self._has_pay_delivery()},
            'cycle_label': self._cycle_label(config),
            'editable': config.state == 'draft' and not self._has_payslips(config),
            'readonly_reason': self._tax_readonly_reason(config),
            'revision': blueprint.revision if blueprint else 0,
        }

    def _cycle_label(self, config):
        from .blueprint_studio import cycle_label
        return cycle_label(config.cycle_type)

    def _has_pay_delivery(self):
        return bool(self.env.ref('pb_pay_delivery.action_pb_pay_delivery',
                                 raise_if_not_found=False))

    def _calendar_prefs(self, blueprint):
        stored = blueprint.calendar() if blueprint else {}
        calendar = dict(DEFAULT_CALENDAR)
        payment = dict(DEFAULT_PAYMENT)
        calendar.update({k: v for k, v in (stored.get('calendar') or {}).items()
                         if k in DEFAULT_CALENDAR})
        payment.update({k: v for k, v in (stored.get('payment') or {}).items()
                        if k in DEFAULT_PAYMENT})
        calendar['cutoff_day'] = self._clamp(calendar['cutoff_day'], 1, 28,
                                             DEFAULT_CALENDAR['cutoff_day'])
        calendar['cutoff_days_before'] = self._clamp(
            calendar['cutoff_days_before'], 0, MAX_DAYS_BEFORE,
            DEFAULT_CALENDAR['cutoff_days_before'])
        calendar['payday_day'] = self._clamp(calendar['payday_day'], 1, 31,
                                             DEFAULT_CALENDAR['payday_day'])
        if calendar['cutoff_rule'] not in CUTOFF_RULES:
            calendar['cutoff_rule'] = DEFAULT_CALENDAR['cutoff_rule']
        if calendar['payday_rule'] not in PAYDAY_RULES:
            calendar['payday_rule'] = DEFAULT_CALENDAR['payday_rule']
        if calendar['late_inputs'] not in LATE_POLICIES:
            calendar['late_inputs'] = DEFAULT_CALENDAR['late_inputs']
        if payment['bank_id_type'] not in BANK_ID_TYPES:
            payment['bank_id_type'] = DEFAULT_PAYMENT['bank_id_type']
        return calendar, payment

    @staticmethod
    def _clamp(value, low, high, fallback):
        """Pull a stored number back into range — for READING a preference."""
        try:
            number = int(value)
        except (TypeError, ValueError):
            return fallback
        return min(high, max(low, number))

    @staticmethod
    def _whole(value, low, high):
        """A whole number inside the range, or None — for SAVING one.

        Deliberately not the same function as `_clamp`: silently pulling a
        person's 31 back to 28 changes what they asked for without telling
        them, and a cut-off day is a promise to everybody being paid.
        """
        try:
            number = int(value)
        except (TypeError, ValueError):
            return None
        return number if low <= number <= high else None

    # ==================================================================
    # The payday preview
    # ==================================================================
    @api.model
    def bp_calendar_preview(self, config_id, month=None, rule=None, day=None,
                            cutoff=None):
        """The real dates the chosen rules land on, before anything is saved.

        `cutoff` is an optional dict of the cut-off keys being tried, so the
        screen can show the date for a rule the person is still deciding about.
        `rule` and `day` stay as they were — every existing caller keeps its
        signature.
        """
        config, blueprint, err = self._guard(config_id, require_blueprint=False)
        if err:
            return err
        calendar, _payment = self._calendar_prefs(blueprint)
        if rule in PAYDAY_RULES:
            calendar['payday_rule'] = rule
        if day is not None:
            calendar['payday_day'] = self._clamp(day, 1, 31,
                                                 calendar['payday_day'])
        for key, low, high in (('cutoff_day', 1, 28),
                               ('cutoff_days_before', 0, MAX_DAYS_BEFORE)):
            if (cutoff or {}).get(key) is not None:
                calendar[key] = self._clamp(cutoff[key], low, high,
                                            calendar[key])
        if (cutoff or {}).get('cutoff_rule') in CUTOFF_RULES:
            calendar['cutoff_rule'] = cutoff['cutoff_rule']
        return {'ok': True,
                'preview': self._payday_preview(config, blueprint, calendar, month)}

    def _payday_preview(self, config, blueprint, calendar, month=None):
        """An explicit pay period, or the earliest payday still to come."""
        if month:
            try:
                period = date.fromisoformat(str(month)[:7] + '-01')
            except ValueError:
                return None
            schedule = PayCalendar(lambda y, m: self._company_calendar(config, y, m))
            return self._period_preview(schedule, calendar, period.year, period.month)
        upcoming = self._upcoming_paydays(config, blueprint, calendar)
        return upcoming[0] if upcoming else None

    def _upcoming_paydays(self, config, blueprint, calendar, count=1):
        today = fields.Date.context_today(self)
        start = blueprint.effective_from if blueprint else None
        # Last month's pay can still be due. Never invent a period before
        # the scheme started, or show a date before its exact start day.
        first = today.replace(day=1) - timedelta(days=1)
        if start:
            first = max(first, start)
        year, number = first.year, first.month
        earliest = str(max(today, start or today))
        schedule = PayCalendar(lambda y, m: self._company_calendar(config, y, m))
        upcoming = []
        # Each period pays in order. Two consecutive periods can share a
        # date when only one rolls forward, so count distinct dates.
        for _period in range(2 * count + 3):
            preview = self._period_preview(schedule, calendar, year, number)
            if preview and preview['date'] >= earliest and (
                    not upcoming or preview['date'] > upcoming[-1]['date']):
                upcoming.append(preview)
                if len(upcoming) == count:
                    break
            year, number = next_month(year, number)
        return upcoming

    def _period_preview(self, schedule, calendar, year, month_no):
        dates = schedule.dates(calendar, year, month_no)
        if not dates:
            return None
        closes, when, weekends, holiday_count = dates
        calendar_name, has_calendar = schedule.month(year, month_no)[2:]
        return {
            'period': '%04d-%02d' % (year, month_no),
            'date': str(when),
            'weekday': self._weekday_name(when),
            'long': self._long_date(when),
            'skipped_weekends': weekends,
            'skipped_holidays': holiday_count,
            'calendar_name': calendar_name,
            'has_calendar': has_calendar,
            'month_label': self._month_name(month_no),
            'year': year,
            'cutoff': {
                'date': str(closes),
                'weekday': self._weekday_name(closes),
                'long': self._long_date(closes),
                'days_to_payday': (when - closes).days,
            },
        }

    def _company_calendar(self, config, year, month_no):
        company = config.company_id
        calendar = company.resource_calendar_id
        if not calendar:
            return DEFAULT_WORKDAYS, set(), '', False
        days = {int(line.dayofweek) for line in calendar.attendance_ids if line.dayofweek}
        # Leave times are stored in UTC. A local Friday holiday can start on
        # Thursday in UTC and must not turn Thursday into a second holiday.
        zone = pytz.timezone(calendar.tz or 'UTC')

        def midnight(y, m):
            return zone.localize(datetime(y, m, 1)).astimezone(pytz.utc).replace(tzinfo=None)

        first, end = midnight(year, month_no), midnight(*next_month(year, month_no))
        leaves = calendar.env['resource.calendar.leaves'].sudo().search([
            ('resource_id', '=', False), ('time_type', '=', 'leave'),
            ('company_id', 'in', [False, company.id]),
            ('calendar_id', 'in', [False, calendar.id]),
            ('date_from', '<', end), ('date_to', '>=', first),
        ])
        holidays = set()
        for leave in leaves:
            start = pytz.utc.localize(max(first, leave.date_from)).astimezone(zone).date()
            stop = pytz.utc.localize(min(end - timedelta(microseconds=1), leave.date_to)).astimezone(zone).date()
            while start <= stop:
                holidays.add(start)
                start += timedelta(days=1)
        return days or DEFAULT_WORKDAYS, holidays, calendar.name or '', True

    @api.model
    def _weekday_name(self, when):
        return [_("Monday"), _("Tuesday"), _("Wednesday"), _("Thursday"),
                _("Friday"), _("Saturday"), _("Sunday")][when.weekday()]

    @api.model
    def _month_name(self, month_no):
        return [_("January"), _("February"), _("March"), _("April"), _("May"),
                _("June"), _("July"), _("August"), _("September"),
                _("October"), _("November"), _("December")][month_no - 1]

    def _long_date(self, when):
        return _("%(weekday)s %(day)s %(month)s %(year)s",
                 weekday=self._weekday_name(when), day=when.day,
                 month=self._month_name(when.month), year=when.year)

    # ==================================================================
    # Saving
    # ==================================================================
    @api.model
    def bp_calendar_save(self, config_id, calendar=None, payment=None,
                         revision=None):
        config, blueprint, err = self._guard(config_id)
        if err:
            return err
        conflict = self._revision_guard(blueprint, revision)
        if conflict:
            return conflict
        if config.state != 'draft' or self._has_payslips(config):
            return {'ok': False, 'reason': self._tax_readonly_reason(config)}

        current, current_payment = self._calendar_prefs(blueprint)
        calendar = calendar or {}
        payment = payment or {}

        cutoff_rule = calendar.get('cutoff_rule', current['cutoff_rule'])
        if cutoff_rule not in CUTOFF_RULES:
            return {'ok': False, 'reason': _(
                "Choose one of the three cut-off rules.")}
        cutoff = self._whole(calendar.get('cutoff_day', current['cutoff_day']),
                             1, 28)
        if cutoff is None:
            return {'ok': False, 'reason': _(
                "The cut-off day is a day between 1 and 28, so it exists in "
                "every month — February has no 29th most years, and April has "
                "no 31st at all.")}
        before = self._whole(
            calendar.get('cutoff_days_before', current['cutoff_days_before']),
            0, MAX_DAYS_BEFORE)
        if before is None:
            return {'ok': False, 'reason': _(
                "A cut-off set before payday is between 0 and %s working "
                "days before it.", MAX_DAYS_BEFORE)}
        rule = calendar.get('payday_rule', current['payday_rule'])
        if rule not in PAYDAY_RULES:
            return {'ok': False, 'reason': _(
                "Choose one of the three payday rules.")}
        day = self._whole(calendar.get('payday_day', current['payday_day']), 1, 31)
        if day is None:
            return {'ok': False, 'reason': _(
                "A fixed payday is a day between 1 and 31.")}
        late = calendar.get('late_inputs', current['late_inputs'])
        if late not in LATE_POLICIES:
            return {'ok': False, 'reason': _(
                "Choose what happens to an input that arrives late.")}
        bank = payment.get('bank_id_type', current_payment['bank_id_type'])
        if bank not in BANK_ID_TYPES:
            return {'ok': False, 'reason': _(
                "Choose how the bank identifies an account.")}

        clean = {'cutoff_rule': cutoff_rule, 'cutoff_day': cutoff,
                 'cutoff_days_before': before,
                 'payday_rule': rule, 'payday_day': day,
                 'late_inputs': late}
        try:
            blueprint.write({
                'calendar_json': json.dumps(
                    {'calendar': clean, 'payment': {'bank_id_type': bank}},
                    sort_keys=True),
                'revision': blueprint.revision + 1,
            })
        except AccessError:
            raise
        except Exception as exc:
            return {'ok': False, 'reason': self._plain(exc)}
        return {'ok': True, 'calendar': clean,
                'payment': {'bank_id_type': bank,
                            'currency': config.currency_id.name or '',
                            'currency_symbol': config.currency_id.symbol or ''},
                'preview': self._payday_preview(config, blueprint, clean),
                'revision': blueprint.revision}

    # ==================================================================
    # The door to the bank layouts
    # ==================================================================
    @api.model
    def bp_pay_delivery_action(self, config_id):
        config, blueprint, err = self._guard(config_id, require_blueprint=False)
        if err:
            return err
        action = self.env.ref('pb_pay_delivery.action_pb_pay_delivery',
                              raise_if_not_found=False)
        if not action:
            return {'ok': False, 'reason': _(
                "Bank file layouts are not available on this database.")}
        back = {'label': _("New configuration"), 'tag': 'pb_blueprint',
                'context': {'config_id': config.id}}
        return {
            'ok': True,
            'action': {
                'type': 'ir.actions.client',
                'tag': action.tag,
                'name': action.name,
                'target': 'current',
                'context': {'pb_back': back},
            },
        }
