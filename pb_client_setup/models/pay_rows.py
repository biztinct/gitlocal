"""Guided pay tables. Scheme identifiers and calendar months are company scoped."""
from datetime import date, datetime, timedelta
import re

import pytz

from babel.dates import format_date
from dateutil.relativedelta import relativedelta

from odoo import _
from odoo.exceptions import AccessError, UserError

from .packs import Pack, SchemeHistory, TimeChecks, _integer, _keys, _step, _text
from .roster_packs import _day, _later, _revision
from .time_packs import TimeAnswer, _box_error, _date_text, _display, _row_error


CONFIG = 'hr.formula.config'
CALENDAR = 'pb.payroll.calendar'


class PayTable(SchemeHistory, TimeAnswer, TimeChecks, Pack):
    fields = ('rows',)
    ref = 'guided_setup'

    def service(self, company):
        return self.env[self.model].with_context(allowed_company_ids=company.ids)

    def _domain(self, company):
        return [('company_id', '=', company.id), ('state', '!=', 'archived'), ('parent_branch_id', '=', False)]

    def _schemes(self, company):
        if CONFIG not in self.env:
            return []
        return self._usual_read(('pay_schemes', self.name, company.id),
                                lambda: self.env[CONFIG].search(self._domain(company), order='id'))

    def _has_eligible_scheme(self, company):
        # The plan and welcome page only need a yes/no prerequisite. Their
        # readers do not necessarily have access to payroll configuration.
        domain = self._domain(company)
        return CONFIG in self.env and self._usual_read(('has_scheme', tuple(domain)), lambda: bool(
            self.env[CONFIG].sudo().search_count(domain, limit=1)))

    def _scheme_info(self, scheme):
        return dict(id=scheme.id, name=scheme.name, country=scheme.country_id.name or scheme.country_code,
                    currency=scheme.currency_id.name, status=_('Live') if scheme.state == 'active' else _('Draft'))

    def scheme_snapshot(self, company, payload):
        return [dict(id=s.id, name=s.name, country=s.country_id.id, code=s.country_code,
                     currency=s.currency_id.name, live=s.state == 'active')
                for s in self._schemes(company) if not payload.get('scheme_id') or s.id == payload['scheme_id']]

    def saved_payload(self, company, value, reviewed):
        return reviewed or super().saved_payload(company, value, reviewed)

    def _names(self, company):
        if not self.saved_schemes:
            return {s.id: self._label(s) for s in self._schemes(company)}
        names = {}
        for item in self.saved_schemes:
            country = self.env['res.country'].browse(item['country']).exists()
            names[item['id']] = ' · '.join(filter(None, (item['name'], country.name or item['code'],
                                                        item['currency'], _('Live') if item['live'] else _('Draft'))))
        return names

    def _label(self, scheme):
        info = self._scheme_info(scheme)
        return ' · '.join(filter(None, (info['name'], info['country'], info['currency'], info['status'])))

    def _available(self):
        return CONFIG in self.env and self.model in self.env

    def can_open(self, company, payload=None):
        return self._available() and self._has_access(self.env[CONFIG], 'read')

    def review_access(self, company):
        if not self.can_open(company) or not self.env.user.has_group('base.group_system'):
            return _('Ask a payroll administrator to review these dates and settings.')
        return False

    def client_steps(self, payload):
        steps = self.steps(payload)
        if not self._available() and steps[-1]['id'] == 'rows':
            steps[-1]['choices']['payProblem'] = _('This setting is not available. Ask your administrator to set it up first.')
        return steps

    def supported(self, raw, quote):
        return False

    def read_parts(self, raw, quote, existing=None):
        return {}

    def _rows(self, payload):
        _keys(payload, self.fields)
        rows = payload.get('rows')
        if not isinstance(rows, list) or not rows or not all(isinstance(row, dict) for row in rows):
            raise _box_error('rows', _('Add at least one row.'))
        if not self._available():
            raise UserError(_('This setting is not available. Ask your administrator to set it up first.'))
        self._check_columns(rows)
        return rows

    def _check_columns(self, rows):
        for index, row in enumerate(rows):
            if any(str(key).isdecimal() for key in row):
                self.question._check_retired_columns(row, index)

    def _row_keys(self, row, allowed, index, field):
        if row.keys() - set(allowed):
            raise _row_error(index, field, _('Check the fields in this row.'))

    def _scheme_id(self, raw, schemes, index=None):
        message = _('Choose a pay scheme from this company.')
        try:
            ident = _integer(raw, message)
            if ident in schemes:
                return ident
        except UserError:
            pass
        if index is None:
            raise _box_error('scheme_id', message)
        raise _row_error(index, 'scheme_id', message)

    def read_answer(self, value):
        # The old revision can refer to a scheme that has since been archived.
        # Only the replacement is validated against today's eligible schemes.
        if self.previous_text(value):
            return {}
        return value

    def draft(self, value):
        value = super().draft(value)
        if 'rows' in value and (not isinstance(value['rows'], list)
                                or any(not isinstance(row, dict) for row in value['rows'])):
            raise _box_error('rows', _('Check the fields in this row.'))
        self._check_columns(value.get('rows', []))
        return value

    def preview(self, payload):
        previous = self.previous_text(payload)
        if previous:
            return previous
        try:
            return _text(self.lines(payload, self.env.company)) or self.question.name
        except (KeyError, ValueError, TypeError):
            return self.question.name

    def client_partial_lines(self, payload):
        return [('', self.previous_text(payload) or self.question.name)]

    def example(self, payload, company, inputs):
        return _text(self.lines(payload, company))

    def compare(self, company, payload):
        if self.saved_records is not None and not self.saved_match:
            reason = self.blocked(company, payload)
            if reason:
                return dict(before=None, before_lines=[], after_lines=self.lines(payload, company),
                            blocked=reason, already=False)
        result = super().compare(company, payload)
        result['revision_key'] = _revision([self.hidden(company, payload), self.choices(company)['schemes']])
        return result

    def _prepare(self, value, snapshot):
        self._check_confirmations(value)
        if snapshot is not None and snapshot['hidden'] != self.hidden(self.env.company, value):
            raise UserError(_('The settings changed. Check the rows again.'))


class SchemeRows(PayTable):
    """One answer per eligible scheme. Write only rows that actually changed."""
    action = 'pb_formula_studio.action_pb_formula_studio'

    def _schemes(self, company):
        if self.saved_match and self.saved_records and CONFIG in self.env:
            # A recorded match concerns these schemes only. New or retired
            # schemes must not silently replace one in the comparison.
            return self.env[CONFIG].with_context(active_test=False).search([
                ('company_id', '=', company.id), ('id', 'in', self.saved_records)], order='id')
        return super()._schemes(company)

    def link(self):
        link = super().link()
        if self.saved_records is not None and (not self.can_open(self.env.company)
                                               or self.saved_records != self.target_ids(self.env.company, None)):
            link['action'] = False
        return link

    def later(self, company):
        if not self._has_eligible_scheme(company):
            return _later(_('We will ask this after your pay set-up has started.'))
        return False

    def choices(self, company):
        return dict(schemes=[self._scheme_info(s) for s in self._schemes(company)], options=self._options())

    def prefill(self, company):
        return self.current(company) or {}

    def steps(self, payload):
        return [_step('rows', self.question.name, self.name, self.choices(self.env.company))]

    def clean(self, payload):
        rows = self._rows(payload)
        schemes = {s.id: s for s in self._schemes(self.env.company)}
        values = {}
        options = self._options()
        for index, row in enumerate(rows):
            ident = self._scheme_id(row.get('scheme_id'), schemes, index)
            if ident in values:
                raise _row_error(index, 'scheme_id', _('Use just one row for each pay scheme.'))
            values[ident] = dict(scheme_id=ident, **self._clean(row, options, index))
        for index, scheme in enumerate(schemes.values()):
            if scheme.id not in values:
                raise _row_error(index, 'scheme_id', _('Add a row for %(scheme)s.', scheme=scheme.name))
        return dict(rows=[values[ident] for ident in sorted(values)])

    def current(self, company, payload=None):
        if not self._available():
            return None
        return dict(rows=[dict(scheme_id=s.id, **self._value(s)) for s in self._schemes(company)])

    def lines(self, payload, company):
        names = self._names(company)
        return [(names.get(row['scheme_id'], _('Earlier pay scheme')), self._description(row))
                for row in payload['rows']]

    def target_ids(self, company, payload):
        return [s.id for s in self._schemes(company)]

    def same_target(self, company, saved, records):
        return records == self.target_ids(company, saved)

    def hidden(self, company, payload):
        return [dict(id=s.id, **self._extra(s)) for s in self._schemes(company)]

    def _extra(self, scheme):
        return {}

    def blocked(self, company, payload=None):
        reason = super().blocked(company, payload)
        if reason:
            return reason
        ids = self.target_ids(company, payload)
        if not ids or payload and ids != [row['scheme_id'] for row in payload['rows']]:
            return _('The pay schemes have changed. Check each row again.')
        return False

    def _changes(self, company, payload):
        by_id = {s.id: s for s in self._schemes(company)}
        for index, row in enumerate(payload['rows']):
            scheme = by_id.get(row['scheme_id'])
            if scheme and dict(scheme_id=scheme.id, **self._value(scheme)) != row:
                yield index, scheme, row

    def save_access(self, company, payload, undo=False):
        reason = self.review_access(company)
        if reason:
            return reason
        try:
            for index, scheme, row in self._changes(company, payload):
                if not self._has_access(scheme, 'write') or not self._editable(scheme):
                    return _('Ask a payroll manager to change %(scheme)s.', scheme=scheme.name)
        except AccessError:
            return _('Ask a payroll administrator to review these dates and settings.')
        return False

    def _warning(self, scheme, row):
        if scheme.state == 'active':
            return _('This pay scheme is in use. The next pay run will use the new answer.')
        return ''

    def confirmation(self, payload, company):
        result = []
        for index, scheme, row in self._changes(company, payload):
            warning = self._warning(scheme, row)
            if warning:
                result.append(dict(code='scheme_%s' % scheme.id, message=scheme.name + ' · ' + warning))
        return result

    def _save_reviewed(self, value, snapshot):
        self._prepare(value, snapshot)
        company = self.env.company
        with self.env.cr.savepoint():
            for index, scheme, row in self._changes(company, value):
                self._put(scheme, row, index)
        return self.target_ids(company, value)


class TaxYearStart(SchemeRows):
    name = 'tax_year_start'
    sensitivity = 'pay'
    usual = 'current'
    model = 'pb.formula.studio'

    @property
    def label(self):
        return _('Formula Studio › Tax year starts in')

    def _available(self):
        return super()._available() and 'tax_year_start_month' in self.env[CONFIG]._fields

    def _options(self):
        if not self._available():
            return {}
        choices = self.env[CONFIG]._fields['tax_year_start_month']._description_selection(self.env)
        return {key: format_date(date(2000, int(key), 1), 'MMMM', locale=self.env.lang or 'en_US')
                for key, label in choices}

    def _clean(self, row, options, index):
        self._row_keys(row, ('scheme_id', 'month'), index, 'month')
        month = row.get('month')
        if type(month) not in (int, str) or str(month) not in options:
            raise _row_error(index, 'month', _('Choose the first month of the tax year.'))
        return dict(month=str(month))

    def _description(self, row):
        return self._options().get(row['month'], _('Earlier month'))

    def _value(self, scheme):
        return dict(month=scheme.tax_year_start_month or '1')

    def _editable(self, scheme):
        return self.service(self.env.company)._tax_year_payload(scheme)['can_edit']

    def _warning(self, scheme, row):
        return ' '.join(filter(None, (super()._warning(scheme, row),
                                      scheme._pb_tax_year_change_warning(row['month']))))

    def _put(self, scheme, row, index):
        service = self.service(self.env.company)
        confirmed = 'scheme_%s' % scheme.id in self.confirmations
        result = service.save_tax_year_start(scheme.id, row['month'], confirmed=confirmed)
        if result.get('needs_confirm'):
            raise _row_error(index, 'month', result['warning'])
        if not result.get('ok') and not result.get('unchanged'):
            raise _row_error(index, 'month', _('Check the tax year start for %(scheme)s.', scheme=scheme.name))

    def link(self):
        link = super().link()
        if link['action'] and self.can_open(self.env.company):
            schemes = self._schemes(self.env.company)
            if len(schemes) == 1:
                link['context'] = dict(config_id=schemes.id)
        return link

    def implementer_link(self):
        action = 'pb_statutory.action_pb_statutory'
        return dict(action=action if self.env.ref(action, False) else False,
                    label=_('Tax tables and funds'), context={})


class NormalDays(SchemeRows):
    name = 'normal_days'
    sensitivity = 'pay'
    model = CONFIG

    @property
    def label(self):
        return _('Payroll sources')

    def _domain(self, company):
        return super()._domain(company) + [('application_data_enabled', '=', True)]

    def later(self, company):
        if not self._has_eligible_scheme(company):
            return _later(_('We will ask this when a pay scheme uses staff requests, such as leave requests, to work out pay.'))
        return False

    def steps(self, payload):
        steps = super().steps(payload)
        company = self.env.company
        if self._available():
            omitted = self.env[CONFIG].search(super()._domain(company) + [('application_data_enabled', '=', False)])
            if omitted:
                steps[0]['hint'] = _('We left out %(names)s because these schemes do not use staff requests to work out pay.',
                                     names=', '.join(omitted.mapped('name')))
        return steps

    def can_open(self, company, payload=None):
        if not super().can_open(company, payload):
            return False
        try:
            self.service(company)._application_require_access()
        except AccessError:
            return False
        return True

    def link(self):
        link = super().link()
        company = self.env.company
        link['direct'] = False
        if link['action'] and self.can_open(company):
            schemes = self._schemes(company) or self.env[CONFIG].search(super()._domain(company), limit=2)
            if len(schemes) == 1 and self.env.ref(self.action, False):
                link['direct'] = schemes.action_application_source_settings()
                link['label'] = link['direct']['name']
        return link

    def _options(self):
        if not self._available():
            return {}
        choices = self.env[CONFIG]._fields['standard_day_basis']._description_selection(self.env)
        labels = dict(calendar=_('Use each person’s work calendar'), fixed=_('A fixed number of days'))
        return {key: labels[key] for key, label in choices if key in labels}

    def _clean(self, row, options, index):
        self._row_keys(row, ('scheme_id', 'standard_day_basis', 'fixed_standard_days'), index, 'standard_day_basis')
        basis = row.get('standard_day_basis')
        if basis not in ('calendar', 'fixed') or basis not in options:
            raise _row_error(index, 'standard_day_basis', _('Choose the work calendar or a fixed number of days.'))
        if basis == 'calendar':
            return dict(standard_day_basis=basis)
        raw = row.get('fixed_standard_days')
        # The owning field stores 16 digits, including four decimal places.
        if (type(raw) not in (str, int, float) or not re.fullmatch(r'[0-9]{1,12}(?:[.][0-9]{1,4})?', str(raw))
                or float(raw) <= 0):
            raise _row_error(index, 'fixed_standard_days', _('Enter more than 0 days, with up to four decimal places.'))
        return dict(standard_day_basis=basis, fixed_standard_days=float(raw))

    def _value(self, scheme):
        value = dict(standard_day_basis=scheme.standard_day_basis)
        if scheme.standard_day_basis == 'fixed':
            value['fixed_standard_days'] = scheme.fixed_standard_days
        return value

    def _extra(self, scheme):
        return dict(days=scheme.fixed_standard_days)

    def _description(self, row):
        if row['standard_day_basis'] == 'calendar':
            detail = _('Use each person’s work calendar')
        else:
            detail = _('%(days)s days each month', days=_display(row['fixed_standard_days'], self.env.lang))
        return ' · '.join((_('Normal days'), detail))

    def _editable(self, scheme):
        return scheme.application_source_workspace()['can_edit']

    def _put(self, scheme, row, index, hidden=None):
        settings = dict(standard_day_basis=row['standard_day_basis'],
                        fixed_standard_days=row.get('fixed_standard_days', scheme.fixed_standard_days))
        if hidden is not None:
            settings['fixed_standard_days'] = hidden['days']
        # The stamp may change between schemes. Never reuse the review's copy.
        workspace = scheme.application_source_workspace()
        if not workspace['can_edit']:
            raise _row_error(index, 'standard_day_basis', _('Ask a payroll manager to change %(scheme)s.', scheme=scheme.name))
        try:
            scheme.application_save_sources(workspace['stamp'], settings, [])
        except AccessError:
            raise
        except UserError as error:
            raise _row_error(index, 'standard_day_basis', error) from None

    def restore(self, company, before, saved, records, hidden):
        self._check_confirmations(before)
        for index, scheme, row in self._changes(company, before):
            self._put(scheme, row, index, hidden[index])


class PayMonthDates(PayTable):
    """One shared list of company dates. The scheme only supplies suggestions."""
    name = 'pay_month_dates'
    sensitivity = 'pay'
    usual = 'current'
    model = 'pb.paycal'
    action = 'pb_comp_ben.action_pb_paycal'
    ref = 'paycal'
    fields = ('scheme_id', 'rows')
    date_fields = ('cutoff_date', 'pay_date', 'reminder_offset_days')

    @property
    def label(self):
        return _('Payroll calendar')

    def _available(self):
        return super()._available() and CALENDAR in self.env and 'pb.blueprint.studio' in self.env

    def can_open(self, company, payload=None):
        return (super().can_open(company, payload) and self.service(company)._can_read()
                and self._has_access(self.env[CALENDAR], 'read'))

    def _answers(self, company):
        return self._usual_read(('pay_answers', company.id), lambda: self._confirmed_rules(company))

    def _confirmed_rules(self, company):
        # Keep free text and document suggestions out of the calendar.
        answers = self.env['pb.cs.answer'].search([
            ('plan_id.company_id', '=', company.id), ('state', '=', 'answered'),
            ('question_id.bank_key', 'in', ['PY-02', 'PY-03'])])
        # Written requirements are private even to setup administrators.
        # Only the confirmation predicate may check for an accepted document
        # line. The answers and packs keep the caller's access throughout.
        return {a.question_id.bank_key: a for a in answers
                if a.plan_id.sudo()._pack_confirmed(a, a.question_id._pack())}

    def later(self, company):
        if not self._has_eligible_scheme(company):
            return _later(_('We will ask this after your pay set-up has started.'))
        if 'PY-02' not in self._answers(company):
            return _later(_('Answer the payday question first so we can suggest the monthly dates.'))
        return False

    def _calendar(self, company):
        return self.service(company).env[CALENDAR]

    def _months(self, company, keys):
        if not keys or CALENDAR not in self.env or self.model not in self.env:
            return {}
        return self._usual_read(('pay_months', company.id, tuple(keys)), lambda: {
            str(rec.month): rec for rec in self._calendar(company).search([
                ('company_id', '=', company.id), ('month', 'in', keys)])})

    def _uses_answer(self, company, decision, pack, blueprint, multiple):
        if decision.decision == 'updated' and decision.records:
            return bool(blueprint and decision.records == blueprint.ids)
        return not multiple or bool(blueprint and pack._schemes(company).ids == blueprint.ids)

    def _blueprint(self, company, scheme):
        return self._usual_read(('pay_blueprint', company.id, scheme.id),
                                lambda: self.env['pb.formula.blueprint'].search([
                                    ('config_id', '=', scheme.id), ('company_id', '=', company.id)], limit=1))

    def payday_source(self, company, selected, rows=None):
        if not selected or not self._available():
            return None
        schemes = self._schemes(company)
        scheme = next((item for item in schemes if str(item.id) == str(selected)), None)
        if not scheme:
            return None
        answer = self._answers(company).get('PY-02')
        blueprint = self._blueprint(company, scheme)
        if answer and self._uses_answer(company, answer._current_requirement(), answer.question_id._pack(),
                                        blueprint, len(schemes) > 1):
            return None
        changed = 0
        if rows:
            if (not isinstance(rows, list) or len(rows) > 24 or any(
                    not isinstance(row, dict) or not self._valid_month(row.get('month')) for row in rows)):
                return None
            # Compare only the months in this answer, including gaps. Reminder
            # offsets are independent of the scheme's closing and payment dates.
            studio = self.env['pb.blueprint.studio'].with_context(allowed_company_ids=company.ids)
            try:
                prefs = self._rules(company, scheme, studio, blueprint)
                suggested = self._suggested_rows(company, scheme, studio, blueprint, prefs,
                                                 [row['month'] for row in rows])
            except UserError:
                # An old answer can outlive the working calendar that supplied it.
                return None
            changed = sum(any(row.get(field) != proposal[field] for field in ('cutoff_date', 'pay_date'))
                          for row, proposal in zip(rows, suggested, strict=True))
        if changed:
            note = _('These dates started from the payday rule of %(scheme)s.', scheme=scheme.name)
            note += ' ' + (_('1 month was changed by hand.') if changed == 1 else
                           _('%(count)s months were changed by hand.', count=changed))
        else:
            note = _('These dates follow the payday rule of %(scheme)s.', scheme=scheme.name)
        return dict(note=note,
                    other=_('This answer is not used for these dates.'),
                    question=answer.question_id.id if answer else False)

    def _rules(self, company, scheme, studio, blueprint):
        prefs = studio._calendar_prefs(blueprint)[0]
        multiple = len(self._schemes(company)) > 1
        for answer in self._answers(company).values():
            pack = answer.question_id._pack()
            decision = answer._current_requirement()
            if not self._uses_answer(company, decision, pack, blueprint, multiple):
                continue
            value = pack.from_answer(answer._guided_value(decision))
            prefs.update({pack.calendar_fields[k]: v for k, v in value.items()})
        return prefs

    def suggestions(self, company, scheme_id, start_month=None, months=12):
        if not self._available() or company != self.env.company:
            return []
        schemes = {s.id: s for s in self._schemes(company)}
        scheme = schemes[self._scheme_id(scheme_id, schemes)]
        studio = self.env['pb.blueprint.studio'].with_context(allowed_company_ids=company.ids)
        blueprint = self._blueprint(company, scheme)
        prefs = self._rules(company, scheme, studio, blueprint)
        if start_month:
            first = _day(start_month, _('Month')).replace(day=1)
        else:
            preview = studio._payday_preview(scheme, blueprint, prefs)
            if not preview:
                raise _box_error('rows', _('Check the working days in the company calendar.'))
            first = date.fromisoformat(preview['period'] + '-01')
        count = _integer(months, _('Choose between 1 and 24 months.'), 1, 24)
        if not 2000 <= first.year <= 2200 or (first + relativedelta(months=count - 1)).year > 2200:
            raise _box_error('month', _('Choose a month from 2000 to 2200.'))
        keys = [str(first + relativedelta(months=i)) for i in range(count)]
        rows = self._suggested_rows(company, scheme, studio, blueprint, prefs, keys)
        # A sparse working week can move a date outside the supported range.
        return self.clean(dict(scheme_id=scheme.id, rows=rows))['rows']

    def _pay_schedule(self, company, keys):
        # Same shift and local-midnight boundaries as company_calendar. Fetch
        # closures once, including adjacent months for a payday that moves.
        from odoo.addons.pb_hr_payroll_formula.pay_calendar import (
            DEFAULT_WORKDAYS, PayCalendar, _closed_dates, company_calendar)
        calendar = company.resource_calendar_id
        if not calendar:
            return PayCalendar(lambda y, m: company_calendar(company, y, m))
        hours = {}
        for line in calendar.attendance_ids:
            if not line.display_type and line.day_period != 'lunch' and line.hour_to > line.hour_from:
                hours.setdefault(int(line.dayofweek), set()).add((
                    timedelta(hours=line.hour_from), timedelta(hours=line.hour_to)))
        zone = pytz.timezone(calendar.tz or 'UTC')
        first = date.fromisoformat(min(keys)) - relativedelta(months=2)
        end = date.fromisoformat(max(keys)) + relativedelta(months=2)

        def midnight(day):
            local = zone.localize(datetime(day.year, day.month, 1))
            return local.astimezone(pytz.utc).replace(tzinfo=None)

        leaves = calendar.env['resource.calendar.leaves'].sudo().search([
            ('resource_id', '=', False), ('time_type', '=', 'leave'),
            ('company_id', 'in', [False, company.id]), ('calendar_id', 'in', [False, calendar.id]),
            ('date_from', '<', midnight(end)), ('date_to', '>', midnight(first))])

        def month(year, number):
            if not first <= date(year, number, 1) < end:
                return company_calendar(company, year, number)
            holidays = _closed_dates(leaves, zone, year, number, hours)
            return set(hours) or DEFAULT_WORKDAYS, holidays, calendar.name or '', True

        return PayCalendar(month)

    def _suggested_rows(self, company, scheme, studio, blueprint, prefs, keys):
        existing = self._months(company, keys)
        schedule = None
        if keys and getattr(self, '_usual_cache', None) is not None:
            schedule = self._usual_read(('pay_schedule', company.id, min(keys), max(keys)),
                                        lambda: self._pay_schedule(scheme.company_id, keys))
        rows = []
        for key in keys:
            cal = existing.get(key)
            if cal and cal.state == 'closed':
                rows.append(self._row(key, cal))
                continue
            # Use the scheme calendar's own holiday and working-day calculation.
            if schedule is None:
                preview = studio._payday_preview(scheme, blueprint, prefs, key[:7])
            else:
                period = date.fromisoformat(key)
                preview = studio._period_preview(schedule, prefs, period.year, period.month)
            if not preview or not preview['cutoff']:
                raise _box_error('rows', _('Check the working days in the company calendar.'))
            rows.append(dict(month=key, cutoff_date=preview['cutoff']['date'], pay_date=preview['date'],
                             reminder_offset_days=self._row(key, cal).get('reminder_offset_days') or '5,2,0'))
        return rows

    def choices(self, company):
        return dict(schemes=[self._scheme_info(s) for s in self._schemes(company)])

    def _selected(self, payload, company):
        schemes = {s.id: s for s in self._schemes(company)}
        default = next(iter(schemes)) if len(schemes) == 1 else None
        return self._scheme_id(payload.get('scheme_id', default), schemes)

    def steps(self, payload):
        company = self.env.company
        schemes = {str(s.id): self._label(s) for s in self._schemes(company)}
        steps = []
        if len(schemes) != 1 or (payload.get('scheme_id') and str(payload['scheme_id']) not in schemes):
            steps.append(_step('scheme_id', _('Which pay scheme should supply the dates?'), 'one', schemes))
        try:
            selected = self._selected(payload, company)
        except UserError:
            return steps or [_step('scheme_id', _('Which pay scheme should supply the dates?'), 'one', schemes)]
        steps.append(_step('rows', self.question.name, self.name, dict(scheme=schemes[str(selected)])))
        return steps

    def client_steps(self, payload):
        steps = super().client_steps(payload)
        if steps[-1]['id'] == 'rows' and self._available():
            company = self.env.company
            rows = payload.get('rows')
            try:
                selected = self._selected(payload, company)
                suggested = [] if rows else self._initial_rows(company, selected)
                steps[-1]['choices']['paydaySource'] = self.payday_source(company, selected, rows)
            except UserError as error:
                steps[-1]['choices']['payProblem'] = str(error)
                return steps
            rows = rows or suggested
            keys = [r['month'] for r in rows if isinstance(r, dict) and isinstance(r.get('month'), str)
                    and self._valid_month(r['month'])]
            closed = {key: self._row(key, cal) for key, cal in self._months(company, keys).items()
                      if cal.state == 'closed'}
            steps[-1]['choices'].update(suggested=suggested, closed=closed, schemeId=selected)
            notes = []
            if 'PY-03' not in self._answers(company):
                notes.append(_('Until you answer the closing day question, we use the pay scheme’s closing rule.'))
            for row in rows:
                if (isinstance(row, dict) and row.get('month') in keys and row['month'] not in closed
                        and self._valid_date(row.get('pay_date')) and self._valid_date(row.get('cutoff_date'))
                        and row['pay_date'][:7] > row['month'][:7]):
                    notes.append(_('%(month)s pay closes on %(close)s and is paid on %(pay)s.',
                                   month=format_date(date.fromisoformat(row['month']), 'MMMM', locale=self.env.lang or 'en_US'),
                                   close=_date_text(self.env, row['cutoff_date']), pay=_date_text(self.env, row['pay_date'])))
                    break
            steps[-1]['hint'] = ' '.join(notes)
        return steps

    def _initial_rows(self, company, selected):
        # A pack instance belongs to this question and request only.
        cache = self.__dict__.setdefault('_initial', {})
        if selected not in cache:
            cache[selected] = self._usual_read(('pay_dates', company.id, selected),
                                                lambda: self.suggestions(company, selected))
        return cache[selected]

    def usual_current(self, company):
        return self.prefill(company)

    def prefill(self, company):
        schemes = self._schemes(company)
        if len(schemes) == 1 and self._available():
            try:
                return dict(scheme_id=schemes.id, rows=self._initial_rows(company, schemes.id))
            except UserError:
                return {}  # client_steps shows the calendar problem in place.
        return {}

    def _answered(self, key, payload):
        if key == 'scheme_id':
            try:
                return bool(self._selected(payload, self.env.company))
            except UserError:
                return False
        return super()._answered(key, payload)

    def edit(self, payload, changes):
        value = super().edit(payload, changes)
        if 'scheme_id' in changes and str(payload.get('scheme_id')) != str(changes['scheme_id']):
            value.pop('rows', None)
        if 'rows' in changes and 'scheme_id' not in value:
            value['scheme_id'] = self._selected(value, self.env.company)
        return value

    @staticmethod
    def _valid_date(raw):
        try:
            return str(date.fromisoformat(raw)) == raw
        except (TypeError, ValueError):
            return False

    @staticmethod
    def _valid_month(key):
        try:
            day = date.fromisoformat(key)
            return 2000 <= day.year <= 2200 and day.day == 1 and key == str(day)
        except (TypeError, ValueError):
            return False

    def _check_columns(self, rows):
        if len(rows) > 24:
            raise _row_error(24, 'month', _('Choose between 1 and 24 months.'))
        super()._check_columns(rows)

    def _month_error(self, key, index, field, reason):
        if not self._valid_month(key):
            return _row_error(index, field, reason)
        month = format_date(date.fromisoformat(key), 'MMMM y', locale=self.env.lang or 'en_US')
        return _box_error(field, _('%(month)s: %(reason)s', month=month, reason=str(reason)), row=index)

    def _offsets(self, raw, index, key):
        if not isinstance(raw, str) or len(raw) > 200:
            raise self._month_error(key, index, 'reminder_offset_days', _('Enter reminder days as whole numbers, like 5, 2, 0.'))
        try:
            numbers = {_integer(piece.strip(), '', 0) for piece in raw.split(',')}
        except UserError:
            raise self._month_error(key, index, 'reminder_offset_days', _('Enter reminder days as whole numbers, like 5, 2, 0.')) from None
        return ','.join(map(str, sorted(numbers, reverse=True)))

    def _row(self, key, cal):
        if not cal:
            return dict(month=key)
        return dict(month=key, cutoff_date=str(cal.cutoff_date), pay_date=str(cal.pay_date),
                    reminder_offset_days=','.join(map(str, cal._offsets())))

    def clean(self, payload):
        rows = self._rows(payload)
        company = self.env.company
        selected = self._selected(payload, company)
        existing = self._months(company, [r['month'] for r in rows if self._valid_month(r.get('month'))])
        seen = set()
        clean = []
        for index, row in enumerate(rows):
            self._row_keys(row, ('month', *self.date_fields), index, 'month')
            key = row.get('month')
            if not self._valid_month(key) or key in seen:
                raise self._month_error(key, index, 'month', _('Choose a month. Use one row for each month.'))
            seen.add(key)
            cal = existing.get(key)
            if cal and cal.state == 'closed':
                if row != self._row(key, cal):
                    raise self._month_error(key, index, 'month', _('This month is closed. Keep its dates and reminders as they are.'))
                clean.append(row.copy())
                continue
            month = date.fromisoformat(key)
            dates = {}
            for field, label in [('cutoff_date', _('Closing date')), ('pay_date', _('Payday'))]:
                try:
                    dates[field] = _day(row.get(field), label)
                except UserError as error:
                    raise self._month_error(key, index, field, error) from None
            # Working-day offsets can cross the start of the month.
            if not month - relativedelta(days=62) <= dates['cutoff_date'] < month + relativedelta(months=1):
                raise self._month_error(key, index, 'cutoff_date', _('Choose a closing date in this month or up to 62 days before it starts.'))
            if not month - relativedelta(months=1) <= dates['pay_date'] < month + relativedelta(months=2):
                raise self._month_error(key, index, 'pay_date', _('Choose a payday in this month, the previous month or the following month.'))
            if dates['pay_date'] < dates['cutoff_date']:
                raise self._month_error(key, index, 'pay_date', _('Payday must be on or after the closing date.'))
            clean.append(dict(month=key, cutoff_date=str(dates['cutoff_date']), pay_date=str(dates['pay_date']),
                              reminder_offset_days=self._offsets(row.get('reminder_offset_days'), index, key)))
        return dict(scheme_id=selected, rows=sorted(clean, key=lambda r: r['month']))

    def _existing(self, company, payload):
        keys = [row['month'] for row in payload['rows']]
        return self._months(company, keys)

    def current(self, company, payload=None):
        if not payload or not self._available():
            return None
        existing = self._existing(company, payload)
        return dict(scheme_id=payload['scheme_id'], rows=[
            self._row(row['month'], existing.get(row['month'])) for row in payload['rows']])

    def hidden(self, company, payload):
        existing = self._existing(company, payload)
        result = []
        for row in payload['rows']:
            cal = existing.get(row['month'])
            # An undo that removes a month must not erase later notes or sent reminders.
            result.append(dict(id=cal.id, state=cal.state, offsets=cal.reminder_offset_days,
                               history=_revision([cal.notes, cal.reminder_log, cal.country_id.id])) if cal else False)
        return result

    def target_ids(self, company, payload):
        return [item['id'] for item in self.hidden(company, payload) if item]

    def same_target(self, company, saved, records):
        return (saved['scheme_id'] in self._schemes(company).ids
                and records == self.target_ids(company, saved))

    def lines(self, payload, company):
        result = [(_('Pay scheme'), self._names(company).get(payload['scheme_id'], _('Earlier pay scheme')))]
        for row in payload['rows']:
            label = format_date(date.fromisoformat(row['month']), 'MMMM y', locale=self.env.lang or 'en_US')
            if 'pay_date' not in row:
                result.append((label, _('Not set yet')))
                continue
            result.append((label, _('Changes close on %(close)s. Payday is %(pay)s. Reminder days before closing: %(days)s.',
                                    close=_date_text(self.env, row['cutoff_date']), pay=_date_text(self.env, row['pay_date']),
                                    days=row['reminder_offset_days'].replace(',', ', '))))
        return result

    def blocked(self, company, payload=None):
        if not self._available():
            return _('This setting is not available. Ask your administrator to set it up first.')
        if payload and payload['scheme_id'] not in self._schemes(company).ids:
            return _('The pay schemes have changed. Check each row again.')
        return False

    def save_access(self, company, payload, undo=False):
        if not self.can_open(company) or not self.service(company)._can_write():
            return _('Ask the head of the pay team to change the payroll calendar.')
        calendar = self._calendar(company)
        operations = ['write']
        if undo and any('pay_date' not in row for row in payload['rows']):
            operations.append('unlink')
        elif not undo and len(self._existing(company, payload)) < len(payload['rows']):
            operations.append('create')
        if not self._has_access(calendar, *operations):
            return _('Ask the head of the pay team to change the payroll calendar.')
        return False

    def confirmation(self, payload, company):
        from odoo.addons.pb_comp_ben.models.comp_common import P_REMINDERS, flag
        if not flag(self.env, P_REMINDERS):
            return []
        count = len(self._calendar(company).new({})._recipients())
        if not count:
            return [dict(code='reminders', message=_(
                'Nobody on the pay team will get a reminder email (no one has an email address).'))]
        return [dict(code='reminders', message=_(
            'People on the pay team who will get reminder emails: %(count)s.', count=count))]

    def _save_reviewed(self, value, snapshot):
        self._prepare(value, snapshot)
        company = self.env.company
        service = self.service(company)
        existing = self._existing(company, value)
        ids = []
        made = []
        with self.env.cr.savepoint():
            for index, row in enumerate(value['rows']):
                key = row['month']
                cal = existing.get(key)
                if cal:
                    ident = cal.id
                    if row == self._row(key, cal):
                        ids.append(ident)
                        continue
                    if cal.state == 'closed':
                        raise self._month_error(key, index, 'month', _('This month is closed. Keep its dates and reminders as they are.'))
                else:
                    # The builder clamps days to 28. Use safe placeholders only
                    # inside this transaction, then save the exact dates.
                    result = service.build_year(1, 2, start_month=key, months=1, offsets=row['reminder_offset_days'])
                    if result.get('created') != 1 or len(result.get('ids', [])) != 1:
                        raise self._month_error(key, index, 'month', _('The settings changed. Check the rows again.'))
                    ident = result['ids'][0]
                    made.append(ident)
                if not service.save_month(ident, {key: row[key] for key in self.date_fields}):
                    raise self._month_error(key, index, 'month', _('The saved rows did not match. Nothing was changed.'))
                ids.append(ident)
            if ids != self.target_ids(company, value):
                raise UserError(_('The saved rows did not match. Nothing was changed.'))
        if snapshot is not None:
            snapshot['created'] = made
        return ids

    def protected_months(self, company, payload, *, changes_only=False):
        service = self.service(company)
        existing = self._existing(company, payload)
        protected = {}
        for row in payload['rows']:
            key = row['month']
            cal = existing.get(key)
            if changes_only and cal and self._row(key, cal) == row:
                continue
            reason = service._month_protection(date.fromisoformat(key), company, bool(cal and cal.state == 'closed'))
            if reason:
                protected[key] = reason
        return protected

    def month_messages(self, protected, *, saved=False, undone=False):
        messages = []
        for key, reason in sorted(protected.items()):
            month = format_date(date.fromisoformat(key), 'MMMM y', locale=self.env.lang or 'en_US')
            if undone:
                if reason == 'closed':
                    message = _('%(month)s was kept because it is closed.', month=month)
                elif reason == 'payslip':
                    message = _('%(month)s was kept because it already has a payslip.', month=month)
                elif reason == 'run':
                    message = _('%(month)s was kept because it already has a pay run.', month=month)
                else:
                    message = _('%(month)s was left unchanged because it changed after you saved it.', month=month)
            elif reason == 'changed':
                message = _('%(month)s has changed since you saved it. You cannot undo that month.', month=month)
            elif reason == 'closed':
                message = _('%(month)s is closed. Its dates will stay as they are.', month=month)
            else:
                message = (_('%(month)s already has a payslip.', month=month) if reason == 'payslip' else
                           _('%(month)s already has a pay run.', month=month))
                message += ' ' + (_('You cannot undo that month.') if saved else
                                  _('You can save these dates, but you will not be able to undo that month.'))
            messages.append(message)
        if undone:
            messages.append(_('The other changes were undone.'))
        return ' '.join(messages)

    def undo_scope(self, company, saved, records, snapshot):
        # Keep the same indexes in the dates, record IDs and both snapshots.
        # A replaced record, later note or sent reminder must never be erased.
        before = snapshot['value']
        if any(len(items or []) != len(saved['rows']) for items in (
                records, before.get('rows'), snapshot.get('hidden'), snapshot.get('saved_hidden'))):
            # Incomplete historical snapshots cannot safely identify a month.
            return saved, [], snapshot, {row['month']: 'changed' for row in saved['rows']}
        kept = self.protected_months(company, saved)
        current = self.current(company, saved)
        hidden = self.hidden(company, saved)
        indexes = []
        for index, row in enumerate(saved['rows']):
            key = row['month']
            if not hidden[index] and records[index] in snapshot.get('created', []):
                # A month added by this save has already been removed.
                kept.pop(key, None)
                continue
            if key in kept or row == before['rows'][index]:
                continue
            if (before['rows'][index]['month'] != key
                    or current['rows'][index] != row or not hidden[index]
                    or hidden[index] != snapshot['saved_hidden'][index]
                    or hidden[index]['id'] != records[index]):
                kept[key] = 'changed'
                continue
            indexes.append(index)

        def selected(items):
            return [items[i] for i in indexes]

        scoped = dict(snapshot, value=dict(before, rows=selected(before['rows'])),
                      hidden=selected(snapshot['hidden']), saved_hidden=selected(snapshot['saved_hidden']))
        return dict(saved, rows=selected(saved['rows'])), selected(records), scoped, kept

    def restore_snapshot(self, company, saved, records, snapshot):
        before = snapshot['value']
        self._check_confirmations(before)
        service = self.service(company)
        for index, (row, now, old, ident) in enumerate(zip(
                before['rows'], saved['rows'], snapshot['hidden'], records, strict=True)):
            if row == now:
                continue
            if not old:
                if ident not in snapshot.get('created', []) or not service.remove_month(ident):
                    raise self._month_error(row['month'], index, 'month', _('The earlier value could not be restored. Nothing was changed.'))
            else:
                changes = {key: row[key] for key in self.date_fields}
                changes['reminder_offset_days'] = old['offsets']
                if old['id'] != ident or not service.save_month(ident, changes):
                    raise self._month_error(row['month'], index, 'month', _('The earlier value could not be restored. Nothing was changed.'))
        self.verify(company, before, saved)
        if self.hidden(company, saved) != snapshot['hidden']:
            raise UserError(_('The earlier value could not be restored. Nothing was changed.'))
