"""Guided leave settings. A table answer contains only the selected cells.

The drawer is the source of values and locks. Never pass its staff, history or
other private details to the client or to the reading service.
"""
import math
import re
from datetime import date
from types import SimpleNamespace

from dateutil.relativedelta import relativedelta

from odoo import _, fields
from odoo.exceptions import UserError
from odoo.fields import Domain
from odoo.tools import format_date

from .packs import Pack, QuotedNumbers, _integer, _keys, _step, _text


def _boolean(value):
    if type(value) is not bool:
        raise UserError(_('Choose yes or no.'))
    return value


def _number(value, maximum=None):
    if isinstance(value, str) and re.fullmatch(r'[0-9]{1,10}(?:\.[0-9]{1,2})?', value):
        value = float(value)
    if (type(value) not in (float, int) or not 0 <= value <= 2147483647
            or not math.isfinite(value) or round(value, 2) != value
            or (maximum is not None and value > maximum)):
        raise UserError(_('Check the number. Use up to two decimal places.'))
    return value


def _month(value):
    try:
        if isinstance(value, str) and re.fullmatch(r'[0-9]{4}-[0-9]{2}(?:-01)?', value):
            return date.fromisoformat(value[:7] + '-01').isoformat()
    except ValueError:
        pass
    raise UserError(_('Pick the first month.'))


def _rows(payload):
    _keys(payload, ('kinds',))
    rows = payload.get('kinds')
    if not isinstance(rows, list) or not rows or len(rows) > 600:
        raise UserError(_('Choose at least one kind of leave.'))
    return rows


def _yes(value):
    return _('Yes') if value else _('No')


class LeavePack(Pack):
    model = 'pb.leave.setup'
    action = 'pb_leave_setup.action_pb_leave_set_up'
    ref = 'leave_kinds/leave_kinds'
    confirmations = ()

    @property
    def label(self):
        return _('Workforce › Settings › Leave set-up › Kinds of leave')

    def link(self):
        return dict(action=self.action, label=self.label, context={'pb_ls_step': 'kinds'})

    def _service(self, company):
        if self.model not in self.env:
            raise UserError(_('Leave set-up is not available.'))
        return self.env[self.model].with_context(allowed_company_ids=[company.id])

    def can_open(self, company, payload=None):
        return super().can_open(company) and self._service(company)._can_read()

    def review_access(self, company):
        if self.model in self.env and not self.can_open(company):
            return _('You need Time Off access to check this against the settings.')
        return False

    def save_access(self, company, payload, undo=False):
        if not self.can_open(company) or not self._service(company)._can_write():
            return _('You need permission to change Leave set-up.')
        return False

    def _check_ticks(self, value, snapshot=None):
        for warning in self.confirmation(value, self.env.company):
            if warning['code'] not in self.confirmations:
                raise UserError(warning['message'])
            if snapshot is not None and warning['code'] == 'leave_build_up':
                snapshot['build_up'] = True

    def _save_reviewed(self, value, snapshot):
        self._check_ticks(value, snapshot)
        return self._save(value)

    def example(self, payload, company, inputs):
        return _text(self.lines(payload, company))

    def client_request_option(self):
        return True

    def client_example(self, payload, company):
        return ''

    def previous_text(self, value):
        if isinstance(value, dict) and ('rows' in value or 'choice' in value or 'words' in value):
            return super().previous_text(value)
        return ''

    def client_partial_lines(self, payload):
        # An incomplete table is not a legacy list of free-text answers.
        return [('', self.previous_text(payload) or self.question.name)]

    def supported(self, raw, quote):
        # Do not turn an unsupported limit, waiting rule or notification
        # into a simpler switch. Keep these answers for a person's review.
        if self.key in ('LV-03', 'LV-10', 'LV-11') and re.search(
                r'\b(?:[0-9]+|one|two|three|four|five|six|seven|eight|nine|ten)\b', quote, re.I):
            return False
        if self.key == 'LV-05' and re.search(r'(?i)\b(?:request|take|use|ask for)\b.*\b(?:after|months?)\b', quote):
            return False
        if self.key == 'LV-08' and re.search(
                r'\b(?:take|advance|ahead)\b.*\b[0-9]+\s+days?\b', quote, re.I):
            return False
        if self.key in ('LV-03', 'LV-08', 'LV-10', 'LV-11') and re.search(
                r'\b(?:borrow|up to .* in advance|manager|after|within|before|only if|grade|team)\b',
                quote, re.I):
            return False
        evidence = QuotedNumbers(quote)

        def matches(obj):
            if isinstance(obj, list):
                return all(matches(v) for v in obj)
            if isinstance(obj, dict):
                return all(matches(v) for k, v in obj.items() if k != 'id')
            if isinstance(obj, str) and re.fullmatch(r'\d{4}-\d{2}(?:-01)?', obj):
                return obj[:7] in quote
            if type(obj) in (int, float) or isinstance(obj, str) and re.fullmatch(r'\d+(?:\.\d+)?', obj):
                return evidence.has(obj)
            return True

        return matches(raw)


class LeaveKindPack(LeavePack):
    fields = ('kinds',)
    needs_build = ()
    later_group = 'leave_kinds'

    def preview(self, payload):
        if isinstance(payload, dict) and isinstance(payload.get('kinds'), list):
            company = self.env.company
            ids = {r.get('id') for r in payload['kinds'] if isinstance(r, dict) and type(r.get('id')) is int}
            if self.review_access(company) or (self.can_open(company) and self._shared_ids(company).intersection(ids)):
                # Render the stored cells without reading the current setting.
                try:
                    return _text(self.lines(payload, company))
                except (UserError, KeyError, TypeError, ValueError):
                    return self.previous_text(payload) or _('Please answer this question again.')
        return super().preview(payload)

    def invalid_review(self, company, value):
        # A policy may have been published after the client answered.
        if not self.can_open(company) or not isinstance(value.get('kinds'), list):
            return False
        ids = {r.get('id') for r in value['kinds'] if isinstance(r, dict) and type(r.get('id')) is int}
        if self._shared_ids(company).intersection(ids):
            return dict(reason=self._shared_message(), link=self.link())
        service = self._service(company)
        for kind in self._kinds(company):
            if kind.id in ids and service._policy_bound(kind):
                action = 'pb_leave_setup.action_pb_leave_policies'
                allowed = self.env['pb.leave.policy.studio']._can_manage()
                return dict(reason=self._policy_message(),
                            link=dict(action=action if allowed else False, label=_('Leave policies'), context={}))
        return False

    def _shared_message(self):
        return _('This kind of leave is shared with another company. Change it in Leave set-up.')

    def _shared_ids(self, company):
        if not self._peer_companies(company):
            return set()
        return {kind.id for kind in self._kinds(company) if not kind.company_id}

    def _require_unshared(self, company, ids):
        if self._shared_ids(company).intersection(ids):
            raise UserError(self._shared_message())

    def _policy_message(self):
        return _('This kind follows a leave policy. It is changed in Leave policies.')

    def _kinds(self, company):
        return self._usual_read('kinds', lambda: self._read_kinds(company))

    def _read_kinds(self, company):
        service = self._service(company)
        service._require_read()
        return service._Kind().search(service._ls_kind_domain(company), order='name, id')

    def later(self, company):
        if self.model not in self.env or not self._kinds(company):
            return dict(client=_('We will ask this after your kinds of leave are chosen.'),
                        admin=_('Not asked yet. Choose the kinds of leave first.'),
                        workbook=_('We left this out because the kinds of leave have not been chosen.'))
        return False

    def _details(self, company, ids):
        allowed = set(self._kinds(company).ids)
        service = self._service(company)
        if not set(ids) <= allowed:
            raise UserError(_('Choose a kind of leave on this list.'))
        if getattr(self, '_usual_cache', None) is not None:
            details = self._usual_read('leave_details', lambda: self._usual_details(company))
            return {key: details[key] for key in ids}
        return {key: service.get_kind(key) for key in ids}

    def _options(self, company, key):
        if self.model not in self.env:
            return {}
        options = self._usual_read('leave_options', lambda: self._service(company)._options())
        return {v['key']: v['label'] for v in options[key]}

    def _columns(self, company):
        return self._usual_read(('leave_columns', self.name), lambda: self._build_columns(company))

    def _build_columns(self, company):
        raise NotImplementedError

    def _locks(self, info, changes):
        fixed = {}
        if info['locks']['policy']:
            return dict.fromkeys(self._columns(self.env.company), self._policy_message())
        if (changes.get('earning', info['earning']) == 'none'
                or info['unit'] == 'hour' or not info['counted']):
            fixed.update(dict.fromkeys(self.needs_build, _('Only for leave that builds up.')))
        return fixed

    def _row(self, info):
        row = dict(id=info['id'], name=info['name'], on=info['state'] == 'on',
                   status='' if info['state'] == 'on' else _('Switched off'),
                   fixed=self._locks(info, {}), policy=info['locks']['policy'])
        if row['policy']:
            row['destination'] = _('Leave policies')
        return row

    def choices(self, company):
        columns = self._columns(company)
        rows = []
        if self.model in self.env:
            peers = self._peer_companies(company)
            kinds = self._kinds(company)
            details = self._details(company, kinds.ids)
            for kind in kinds:
                info = details[kind.id]
                row = self._row(info)
                row['values'] = {k: info[k] for k in columns if k in info}
                # These are presentation hints only. The save path independently
                # checks every cell and the shared-kind restriction.
                conditional = self._conditional_cells(info)
                if not kind.company_id and peers:
                    row['fixed'] = dict.fromkeys(columns, self._shared_message())
                elif not row['policy']:
                    row['conditional'] = conditional
                rows.append(row)
        return dict(columns=[dict(key=k, **spec) for k, spec in columns.items()], rows=rows)

    def _conditional_cells(self, info):
        return {}

    def client_part_lines(self, step, payload, added=None):
        return self.lines(payload, self.env.company) if step['id'] == 'kinds' else []

    def steps(self, payload):
        return [_step('kinds', self.question.name, 'leave_table', self.choices(self.env.company))]

    def _cell(self, value, spec):
        if spec['type'] == 'choice':
            if not isinstance(value, str) or value not in spec['choices']:
                raise UserError(_('Choose one of the options shown.'))
            return value
        if spec['type'] == 'yes_no':
            return _boolean(value)
        if spec['type'] == 'month':
            return _month(value)
        if spec.get('integer'):
            return _integer(value, _('Enter a whole number of months in the range shown.'), 0, spec['max'])
        return _number(value, spec.get('max'))

    def _normalize(self, info, cells):
        return cells

    def clean(self, payload):
        rows = _rows(payload)
        company = self.env.company
        columns = self._columns(company)
        parsed = {}
        for row in rows:
            _keys(row, ('id', *columns))
            key = _integer(row.get('id'), _('Choose a kind of leave.'))
            if key in parsed or len(row) < 2:
                raise UserError(_('Give each kind of leave one row with at least one answer.'))
            parsed[key] = {k: self._cell(row[k], spec) for k, spec in columns.items() if k in row}
        details = self._details(company, parsed)
        self._require_unshared(company, parsed)
        result = []
        for key, cells in parsed.items():
            info = details[key]
            fixed = self._locks(info, cells)
            for field in cells:
                if field in fixed:
                    raise UserError(fixed[field])
            cells = self._normalize(info, cells)
            self._validate_setting(key, cells)
            result.append(dict(id=key, **cells))
        return dict(kinds=result)

    def read_parts(self, raw, quote, existing=None):
        # Check evidence for the new words only. An earlier reply can contain
        # other kinds or just some of the cells for this kind.
        if not self.supported(raw, quote):
            return {}
        _rows(raw)
        return self._read_rows(self._merge_rows(existing or {}, raw))

    def _row_key(self, row):
        if self.name == 'leave_kinds' and row.get('id') is False and isinstance(row.get('name'), str):
            return row['name'].strip().casefold()
        return _integer(row.get('id'), _('Choose a kind of leave.'))

    def _merge_rows(self, existing, new, *, reject_conflicts=False):
        merged = {}
        for source in (existing, new):
            if not source.get('kinds'):
                continue
            seen = set()
            for row in _rows(source):
                _keys(row, ('id', *self._columns(self.env.company)))
                key = self._row_key(row)
                if key in seen:
                    raise UserError(_('List each kind of leave once.'))
                seen.add(key)
                prior = merged.get(key, {})
                if reject_conflicts and any(k in prior and prior[k] != v for k, v in row.items()):
                    return None
                merged[key] = {**prior, **row}
        return dict(kinds=list(merged.values()))

    def focused_read_parts(self, raw, quote, existing):
        if not self.read_parts(raw, quote, existing):
            return {}
        # Only explicitly quoted cells participate in conflict detection.
        # read_parts can include previous rows and derived pay defaults.
        columns = self._columns(self.env.company)
        if self.name == 'leave_kinds':
            return dict(kinds=self._resolve(self.env.company, raw))
        return dict(kinds=[dict(id=self._row_key(row), **{
            k: self._cell(row[k], spec) for k, spec in columns.items() if k in row
        }) for row in _rows(raw)])

    def merge_read_parts(self, accepted, parts):
        if not parts:
            return accepted
        return self._merge_rows(accepted, parts, reject_conflicts=True)

    def finish_read_parts(self, value, accepted):
        return self.draft(self._read_rows(self._merge_rows(value, accepted)))

    def _read_rows(self, raw):
        return self.clean(raw)

    def _usual_details(self, company):
        # Same company/read gate as get_kind. Do not fetch history, translations
        # or allocations for every row of every table just to show a proposal.
        service = self._service(company)
        kinds = self._kinds(company)
        # The owner checks a published policy once per scope. Shared kinds
        # check all companies, company kinds check just their own company.
        def policy(kind):
            return bool(kind.pb_policy_category and self._usual_read(
                ('leave_policy', kind.company_id.id), lambda: service._policy_bound(kind)))

        used = {kind.id for kind, count in self.env['hr.leave'].sudo()._read_group(
            [('holiday_status_id', 'in', kinds.ids)], ['holiday_status_id'], ['__count'])}
        return {k.id: dict(
            id=k.id, name=k.name, on=k.active, counted=bool(k.requires_allocation),
            state=service._state(k)[0], pay_decided=service._pay_decided(k),
            unit=k.request_unit or 'day', hr_only=bool(k.pb_ls_hr_only), document=bool(k.support_document),
            backdate_ok=bool(k.pb_backdate_ok), backdate_alert=bool(k.pb_backdate_alert),
            pay=k.pb_pay_treatment or 'unconfigured', funding=k.pb_pay_funding or 'unconfigured',
            pay_pct=round((k.pb_paid_fraction or 0) * 100, 2),
            employer_pct=round((k.pb_employer_paid_fraction or 0) * 100, 2),
            earning=k.pb_ls_earning or 'none', days_per_year=k.pb_ls_days_per_year or 0,
            waiting_months=k.pb_ls_waiting_months or 0, max_balance=k.pb_ls_max_balance or 0,
            take_ahead=bool(k.pb_ls_take_ahead), expire_months=k.pb_ls_expire_months or 0,
            earn_from=fields.Date.to_string(k.pb_ls_earn_from) if k.pb_ls_earn_from else '',
            steps=[dict(years=s.after_years, days=s.extra_days) for s in k.pb_ls_step_ids],
            locks=dict(policy=policy(k), used=k.id in used))
            for k in kinds}

    def usual_current(self, company):
        rows = []
        columns = self._columns(company)
        shared = self._shared_ids(company)
        for info in self._usual_read('leave_details', lambda: self._usual_details(company)).values():
            if info['id'] in shared:
                continue
            fixed = self._locks(info, {})
            if self.name == 'leave_pay' and info['pay'] == 'unconfigured':
                continue
            cells = {k: info[k] for k in columns if k not in fixed and info.get(k) != ''}
            if not cells:
                continue
            try:
                if self.name != 'leave_kinds':
                    cells = self._normalize(info, {k: self._cell(v, columns[k]) for k, v in cells.items()})
            except UserError:
                continue
            rows.append(dict(id=info['id'], **cells))
        return dict(kinds=rows) if rows else None

    def usual_preview(self, raw):
        # Already projected and normalised from the owner's stored cells.
        # _save_answer still runs the full clean, including owner checks.
        return raw

    def _validate_setting(self, key, cells):
        service = self._service(self.env.company)
        # The editor checks the same cells when building the controls,
        # summary and example. Saving always uses a fresh pack.
        self._usual_read(('leave_check', self.name, key, repr(cells)),
                         lambda: service._clean(cells, service._kind(key)))

    def target_ids(self, company, payload):
        return [row['id'] for row in payload['kinds']]

    def current(self, company, payload=None):
        if not payload:
            return dict(kinds=[dict(id=r['id'], **r['values']) for r in self.choices(company)['rows']])
        data = self._details(company, self.target_ids(company, payload))
        return dict(kinds=[{k: data[row['id']][k] for k in row} for row in payload['kinds']])

    def blocked(self, company, payload=None):
        reason = super().blocked(company, payload)
        if reason or not payload:
            return reason
        before = self.current(company, payload)
        shared = {k.id for k in self._kinds(company) if not k.company_id}
        if any(a['id'] in shared and not self.equal(dict(kinds=[a]), dict(kinds=[b]))
               for a, b in zip(before['kinds'], payload['kinds'])):
            if self._peer_companies(company):
                return self._shared_message()
        return False

    def _format(self, key, spec, value):
        if spec['type'] == 'yes_no':
            return _yes(value)
        if spec['type'] == 'choice':
            return spec['choices'].get(value, _('Not decided yet'))
        if spec['type'] == 'month':
            return format_date(self.env, fields.Date.to_date(value), date_format='MMMM y') if value else _('Not set yet')
        return '%g' % value

    def lines(self, payload, company):
        columns = self._columns(company)
        # As in leave approval, resolve only names in this company's list.
        if getattr(self, '_usual_cache', None) is not None:
            # _kinds already applied the owning service's home-country filter.
            names = self._usual_read('leave_names', lambda: {k.id: k.name for k in self._kinds(company)})
        else:
            service = self._service(company)
            domain = Domain.AND([service._ls_kind_domain(company), [('id', 'in', self.target_ids(company, payload))]])
            names = {kind.id: kind.name for kind in service._Kind().search_fetch(domain, ['name'])}
        lines = []
        for row in payload['kinds']:
            values = ['%s · %s' % (spec['label'], self._format(k, spec, row[k]))
                      for k, spec in columns.items() if k in row]
            lines.append((names.get(row['id'], _('Kind of leave')), ', '.join(values)))
        return lines

    def review_payload(self, company, value, reviewed=None):
        if reviewed is not None:
            return self.from_answer(reviewed)
        payload = self.from_answer(value)
        before = self.current(company, payload)
        changed = [row for row, old in zip(payload['kinds'], before['kinds'])
                   if not self.equal(dict(kinds=[row]), dict(kinds=[old]))]
        # Keep the full answer for the already-set path, which records the
        # match without a settings write or undo snapshot.
        return dict(kinds=changed) if changed else payload

    def review_cells(self, company, before, after):
        # The review snapshot retains the exact values the owning service
        # writes. Show the differences without changing that snapshot.
        if not before or self.name == 'leave_kinds':
            return []
        columns = self._columns(company)
        details = self._details(company, self.target_ids(company, after))
        old = {row['id']: row for row in before['kinds']}
        groups = []
        for row in after['kinds']:
            prior = old[row['id']]
            cells = [dict(label=spec['label'], before=self._format(key, spec, prior[key]),
                          after=self._format(key, spec, row[key]))
                     for key, spec in columns.items() if key in row and key in prior
                     and prior[key] != row[key]]
            if cells:
                groups.append(dict(id=row['id'], name=details[row['id']]['name'], cells=cells))
        return groups

    def review_notes(self, payload, after_lines):
        # The first line for each kind contains its cells. Everything after
        # those lines is a pack note, including any named review notes.
        return after_lines[len(payload['kinds']):]

    schedule = ('earning', 'days_per_year', 'earn_from', 'waiting_months', 'expire_months',
                'steps', 'max_balance', 'take_ahead')

    def _first_month(self, row, info):
        # Match save_kind's default only on a write that would set it.
        if (row.get('earning') in ('monthly', 'yearly') and not row.get('earn_from')
                and (info['earning'] == 'none' or not info['earn_from'])
                and any(info[k] != v for k, v in row.items())):
            return fields.Date.context_today(self._service(self.env.company)).replace(day=1)
        return None

    def _build_up_rows(self, company, payload):
        # A switch or a change from hours can wake a dormant schedule. Use
        # the nightly job's own predicate on the proposed kind, without writing.
        rows = []
        service = self._service(company)
        for row in payload['kinds']:
            if not row['id'] or not (row.keys() & {*self.schedule, 'on', 'unit'}):
                continue
            info = service.get_kind(row['id'])
            changed = any(k in row and row[k] != info[k] for k in self.schedule)
            after = {**info, **row}
            if after['earning'] == 'none':
                continue
            if changed and self.name == 'leave_allowance':
                # Require the allowance acknowledgement even while off.
                rows.append((row, info, after))
                continue
            kind = service._kind(row['id'])
            proposed = kind.new(dict(active=row.get('on', info['state'] == 'on'),
                                     request_unit=after['unit'], requires_allocation=after['counted'],
                                     pb_policy_category=kind.pb_policy_category,
                                     pb_ls_earning=after['earning'], pb_ls_days_per_year=after['days_per_year']))
            if proposed._pb_ls_earns() and (changed or not kind._pb_ls_earns()):
                rows.append((row, info, after))
        return rows

    def _build_up_modes(self, company, payload):
        return {after['earning'] for _, _, after in self._build_up_rows(company, payload)}

    def _month_lines(self, company, payload):
        return []

    def confirmation(self, payload, company):
        if self.blocked(company, payload):
            return []
        building = self._build_up_rows(company, payload)
        if not building:
            return []
        message = _("From the next nightly run this adds leave days to people's balances. "
                    "Undo stops future days; it does not take back days already added.")
        if any(after['earning'] == 'yearly' for _, _, after in building):
            message += ' ' + _("People get this year's days as well. If you also load starting balances, "
                               "check they are not counted twice.")
        choices = {'monthly': _('a share each month'), 'yearly': _('all at once each year')}
        lines = [('', message)]
        for row, info, after in building:
            default = self._first_month(row, info)
            month = default or fields.Date.to_date(after['earn_from']) or fields.Date.context_today(self.question).replace(day=1)
            month_label = format_date(self.env, month, date_format='MMMM y')
            if default or not after['earn_from']:
                month_label = _('This month (%(month)s)', month=month_label)
            lines.append((after['name'], _('%(days)s days a year, %(earning)s, from %(month)s',
                                          days='%g' % after['days_per_year'],
                                          earning=choices[after['earning']], month=month_label)))
        return [dict(code='leave_build_up', message=_text(lines))]

    def extra_lines(self, company, payload, snapshot=None):
        if self.name == 'leave_allowance' or (
                snapshot.get('build_up') if snapshot else self._build_up_modes(company, payload)):
            return [('', _('Undo restores the settings only. Days already added stay in the balance.'))]
        return []

    def _save(self, value):
        company = self.env.company
        service = self._service(company)
        before = self.current(company, value)
        for row, old in zip(value['kinds'], before['kinds']):
            if row != old:
                service.save_kind(row['id'], {k: v for k, v in row.items() if k != 'id'})
        return self.target_ids(company, value)

    def _restore_value(self, before, saved):
        return before

    def undo_issue(self, company, snapshot):
        before = snapshot.get('value')
        if before:
            try:
                reason = self.blocked(company, before)
                if reason:
                    return reason
                details = self._details(company, self.target_ids(company, before))
                for row in before['kinds']:
                    self._check_restore(details[row['id']], row)
            except UserError as error:
                return str(error)
        return False

    def _check_restore(self, info, row):
        # Reject e.g. restoring hours after build-up has since been enabled.
        if row.get('unit') == 'hour' and info['earning'] != 'none':
            raise UserError(_('Choose whole or half days for leave that builds up.'))

    def restore(self, company, before, saved, records, hidden):
        # A prior value can include a choice no longer offered to clients
        # (notably undecided pay). Only a server snapshot may restore it.
        reason = self.blocked(company, before)
        if reason:
            raise UserError(reason)
        self._check_ticks(before)
        details = self._details(company, self.target_ids(company, before))
        for row in before['kinds']:
            # When restoring dependent cells, check their locks on the
            # side of the switch where they are enabled.
            info = details[row['id']]
            fixed = self._locks(info, row if row.get('earning', 'none') != 'none' else {})
            self._check_restore(info, row)
            if any(k in fixed and row[k] != info[k] for k in row):
                raise UserError(_('This setting can no longer be changed here. Open Leave set-up.'))
        self._save(before)

    def restore_snapshot(self, company, saved, records, snapshot):
        before = self._restore_value(snapshot['value'], saved)
        self.restore(company, before, saved, records, snapshot.get('hidden', {}))
        self.verify(company, before, before)


class LeaveUnit(LeaveKindPack):
    name = 'leave_unit'
    sensitivity = 'everyday'
    usual = 'current'

    def _build_columns(self, company):
        return dict(unit=dict(type='choice', label=_('Smallest amount'),
                              choices=self._options(company, 'units')))

    def _locks(self, info, changes):
        fixed = super()._locks(info, changes)
        if not fixed and info['locks']['used']:
            # Ask the owner for its translated lock sentence, without saving.
            try:
                self._validate_setting(info['id'], {'unit': 'day' if info['unit'] != 'day' else 'half_day'})
            except UserError as error:
                fixed['unit'] = str(error)
        return fixed

    def _row(self, info):
        row = super()._row(info)
        if info['earning'] != 'none':
            row['excluded'] = {'unit': ['hour']}
        return row

    def _normalize(self, info, cells):
        if cells['unit'] == 'hour' and info['earning'] != 'none':
            raise UserError(_('Choose whole or half days for leave that builds up.'))
        return cells

    def extra_lines(self, company, payload, snapshot=None):
        notes = super().extra_lines(company, payload, snapshot)
        before = (snapshot or {}).get('value') or self.current(company, payload)
        if any(r['unit'] == 'hour' for r in before['kinds']):
            details = self._details(company, self.target_ids(company, before))
            if any(r['unit'] == 'hour' and details[r['id']]['earning'] != 'none' for r in before['kinds']):
                notes.append(('', _('You cannot switch back to hours here while this leave builds up.')))
        return notes


class LeaveHR(LeaveKindPack):
    name = 'leave_hr_only'
    sensitivity = 'access'
    usual = 'current'

    def _build_columns(self, company):
        return dict(hr_only=dict(type='yes_no', label=_('Only HR can enter this')))


class LeaveDocument(LeaveKindPack):
    name = 'leave_document'
    sensitivity = 'everyday'
    usual = 'current'

    def _build_columns(self, company):
        return dict(document=dict(type='yes_no', label=_('A document is needed')))

    def lines(self, payload, company):
        return super().lines(payload, company) + [('', _('This reminds the person. It does not stop the request.'))]


class LeavePastDates(LeaveKindPack):
    name = 'leave_past_dates'
    sensitivity = 'everyday'
    usual = 'current'

    def _build_columns(self, company):
        return dict(backdate_ok=dict(type='yes_no', label=_('Allow requests for past dates')),
                    backdate_alert=dict(type='yes_no', label=_('Tell HR'), requires={'backdate_ok': True}))

    def _locks(self, info, changes):
        fixed = super()._locks(info, changes)
        if not changes.get('backdate_ok', info['backdate_ok']):
            fixed.setdefault('backdate_alert', _('Allow past dates first.'))
        return fixed

    def _conditional_cells(self, info):
        return dict(backdate_alert=dict(key='backdate_ok', values=[False],
                                        reason=_('Allow past dates first.')))


class LeaveLimits(LeaveKindPack):
    name = 'leave_limits'
    sensitivity = 'everyday'
    usual = 'current'
    needs_build = ('max_balance', 'take_ahead')

    def _build_columns(self, company):
        return dict(max_balance=dict(type='number', label=_('Most days held'), min=0, zero=_('No limit')),
                    take_ahead=dict(type='yes_no', label=_('Take days in advance')))

    def _locks(self, info, changes):
        fixed = super()._locks(info, changes)
        if info['earning'] != 'monthly':
            fixed.setdefault('take_ahead', _('Only for leave given a share each month.'))
        return fixed

    def _format(self, key, spec, value):
        if key == 'max_balance' and not value:
            return _('No limit')
        return super()._format(key, spec, value)


class LeaveServiceSteps(LeaveKindPack):
    name = 'leave_service_steps'
    sensitivity = 'everyday'
    usual = 'current'
    needs_build = ('steps',)

    def _build_columns(self, company):
        return dict(steps=dict(type='list', label=_('Extra days each year'), columns=[
            dict(key='years', label=_('After this many years'), type='number', integer=True, min=1, max=60),
            dict(key='days', label=_('Total extra days'), type='number', min=.01, max=60)]))

    def _cell(self, value, spec):
        if not isinstance(value, list) or len(value) > 60:
            raise UserError(_('Check the extra days for longer service.'))
        result = {}
        for step in value:
            _keys(step, ('years', 'days'))
            years = _integer(step.get('years'), _('Choose between 1 and 60 years.'), 1, 60)
            days = _number(step.get('days'), 60)
            if not days or years in result:
                raise UserError(_('Use each year once and enter more than zero extra days.'))
            result[years] = days
        return [dict(years=y, days=result[y]) for y in sorted(result)]

    def _format(self, key, spec, value):
        return ', '.join(_('After %(years)s years → %(days)s days', years=s['years'], days='%g' % s['days'])
                         for s in value) or _('No extra days')

    def lines(self, payload, company):
        return super().lines(payload, company) + [
            ('', _('Only the highest number of extra days reached applies. The steps do not add up.'))]


class LeavePay(LeaveKindPack):
    name = 'leave_pay'
    sensitivity = 'pay'
    usual = 'current'

    def _build_columns(self, company):
        def offered(key):
            return {k: label for k, label in self._options(company, key).items() if k != 'unconfigured'}
        return dict(pay=dict(type='choice', label=_('Pay during leave'), choices=offered('pay')),
                    pay_pct=dict(type='number', label=_('Percent paid'), min=0, max=100, explicit=True),
                    funding=dict(type='choice', label=_('Who pays'), choices=offered('funding')),
                    employer_pct=dict(type='number', label=_('Company share'), min=0, max=100))

    def _row(self, info):
        row = super()._row(info)
        row['excluded'] = {'funding': ['none']}
        return row

    def _conditional_cells(self, info):
        return dict(pay_pct=dict(key='pay', values=['paid', 'unpaid', 'unconfigured'],
                                 reason=_('Only for partly paid leave.')),
                    funding=dict(key='pay', values=['unpaid', 'unconfigured'],
                                 reason=_('Choose paid or partly paid leave first.')),
                    employer_pct=dict(key='funding', values=['none', 'unconfigured', 'employer', 'external'],
                                      reason=_('Only when both pay.')))

    def _normalize(self, info, cells):
        treatment = cells.get('pay', info['pay'])
        if treatment == 'unconfigured':
            raise UserError(_('Choose how this kind is paid.'))
        if treatment == 'partial':
            if 'pay_pct' not in cells and ('pay' in cells or info['pay'] != 'partial'):
                raise UserError(_('What percentage is paid?'))
            pct = cells.get('pay_pct', info['pay_pct'])
        else:
            pct = 100 if treatment == 'paid' else 0
            if cells.get('pay_pct', pct) != pct:
                raise UserError(_('Choose Partly paid to enter a different percentage.'))
        if treatment == 'unpaid':
            funding = 'none'
            if cells.get('funding', funding) != funding:
                raise UserError(_('Nobody pays for unpaid leave.'))
        else:
            funding = cells.get('funding', None if 'pay' in cells else info['funding'])
            if funding in (None, 'none', 'unconfigured'):
                raise UserError(_('Who pays for this leave?'))
        if funding == 'mixed' and 'employer_pct' not in cells and ('funding' in cells or info['funding'] != 'mixed'):
            raise UserError(_('What percentage does the company pay?'))
        share = cells.get('employer_pct', info['employer_pct'] if funding == 'mixed' else 0)
        if funding != 'mixed' and share:
            raise UserError(_('Only enter a company share when both pay.'))
        # The service rewrites all four fields even for a one-cell edit.
        return dict(pay=treatment, pay_pct=pct, funding=funding, employer_pct=share)

    def lines(self, payload, company):
        # Leave set-up stores zero in the company-share field unless both
        # pay. Only show that field when it describes the actual share.
        rows = []
        for row in payload['kinds']:
            visible = dict(row)
            if row.get('funding') != 'mixed':
                visible.pop('employer_pct', None)
            if row.get('pay') == 'unconfigured':
                visible.pop('pay_pct', None)
            rows.append(visible)
        return super().lines(dict(kinds=rows), company)

    def _format(self, key, spec, value):
        if key.endswith('_pct'):
            return '%g%%' % value
        return super()._format(key, spec, value)

    def steps(self, payload):
        step, = super().steps(payload)
        if payload and isinstance(payload.get('kinds'), list):
            for row in payload['kinds']:
                if not isinstance(row, dict):
                    continue
                if row.get('pay') == 'partial' and 'pay_pct' not in row:
                    step['question'] = (_('What percentage is paid?') if row.get('funding')
                                        else _('What percentage is paid and who pays it?'))
                    break
                if row.get('pay') in ('paid', 'partial') and not row.get('funding'):
                    step['question'] = _('Who pays for this leave?')
                    break
                if row.get('funding') == 'mixed' and 'employer_pct' not in row:
                    step['question'] = _('What percentage does the company pay?')
                    break
        return [step]

    def _read_rows(self, raw):
        try:
            return self.clean(raw)
        except UserError:
            # Keep only incomplete rows whose supplied cells are valid.
            if not isinstance(raw, dict) or self.steps(raw)[0]['question'] == self.question.name:
                raise
            self._check_partial(raw)
            return raw

    def _check_partial(self, raw):
        columns = self._columns(self.env.company)
        ids = []
        for row in _rows(raw):
            _keys(row, ('id', *columns))
            ids.append(_integer(row.get('id'), _('Choose a kind of leave.')))
            for key in row.keys() - {'id'}:
                self._cell(row[key], columns[key])
        self._require_unshared(self.env.company, ids)
        if len(set(ids)) != len(ids) or any(i['locks']['policy'] for i in self._details(self.env.company, ids).values()):
            raise UserError(_('Check the kinds of leave.'))

    def _check_restore(self, info, row):
        if info['state'] == 'on' and 'unconfigured' in (row['pay'], row['funding']):
            raise UserError(_('This kind of leave is switched on. Switch it off before you undo the pay decision.'))

    def extra_lines(self, company, payload, snapshot=None):
        before = snapshot['value'] if snapshot and snapshot.get('value') else self.current(company, payload)
        if any(a['pay'] != 'unpaid' and b['pay'] == 'unpaid'
               for a, b in zip(before['kinds'], payload['kinds'])):
            return [('', _('Leave requests and payroll will treat this leave as unpaid. '
                          'The paid or unpaid mark used for worked days stays the same. Before paying people, check the worked days on the payslip.'))]
        return []


class LeaveAllowance(LeaveKindPack):
    name = 'leave_allowance'
    sensitivity = 'everyday'
    usual = 'current'
    needs_build = ('days_per_year', 'earn_from', 'waiting_months', 'expire_months')

    def _build_columns(self, company):
        return dict(earning=dict(type='choice', label=_('How days are given'),
                                 choices=self._options(company, 'earning')),
                    days_per_year=dict(type='number', label=_('Days each year'), min=0, max=366),
                    earn_from=dict(type='month', label=_('First month')),
                    waiting_months=dict(type='number', integer=True, min=0, max=120,
                                        label=_('Wait after joining (months)'), advanced=True),
                    expire_months=dict(type='number', integer=True, min=0, max=60,
                                       label=_('Days run out after year end (months)'), zero=_('Never'), advanced=True))

    def _locks(self, info, changes):
        fixed = super()._locks(info, changes)
        if not info['counted'] or info['unit'] == 'hour':
            reason = (_('Only a kind counted against an allowance can build up.') if not info['counted']
                      else _('Choose whole or half days for leave that builds up.'))
            if not info['counted'] and info['locks']['used']:
                try:
                    self._validate_setting(info['id'], {'counted': True})
                except UserError as error:
                    reason = str(error)
            for key in self._columns(self.env.company):
                fixed.setdefault(key, reason)
        return fixed

    def _row(self, info):
        row = super()._row(info)
        if info['earning'] == 'none' or not info['earn_from']:
            row['month_default'] = _('This month')
        return row

    def _conditional_cells(self, info):
        if not info['counted'] or info['unit'] == 'hour':
            return {}
        return {key: dict(key='earning', values=['none'], reason=_('Only for leave that builds up.'))
                for key in self.needs_build}

    def _normalize(self, info, cells):
        if (cells.get('earning', info['earning']) != 'none'
                and not cells.get('days_per_year', info['days_per_year'])):
            raise UserError(_('Say how many days a year it gives.'))
        return cells

    def lines(self, payload, company):
        # Days given by HR have no active build-up schedule. The unchanged
        # dormant values still belong in the snapshot, but not the sentence.
        # review_cells continues to display any actual cell differences.
        visible = [({k: v for k, v in row.items() if k not in self.needs_build}
                    if row.get('earning') == 'none' else row)
                   for row in payload['kinds']]
        return super().lines(dict(kinds=visible), company)

    def _format(self, key, spec, value):
        if key == 'expire_months' and not value:
            return _('Never')
        return super()._format(key, spec, value)

    def _month_lines(self, company, payload):
        details = self._details(company, self.target_ids(company, payload))
        lines = []
        for row in payload['kinds']:
            info = details[row['id']]
            month = self._first_month(row, info)
            if month:
                lines.append((info['name'], _('First month · This month (%(month)s)',
                                            month=format_date(self.env, month, date_format='MMMM y'))))
        return lines

    def extra_lines(self, company, payload, snapshot=None):
        notes = super().extra_lines(company, payload, snapshot)
        if snapshot and snapshot.get('already'):
            return notes
        if snapshot:
            prior = snapshot['value']
            saved = snapshot.get('saved_hidden', {})
            months = [dict(id=r['id'], earn_from=saved[str(r['id'])]['earn_from'])
                      for r in payload['kinds'] if 'earn_from' not in r and str(r['id']) in saved
                      and r.get('earning') != 'none']
            if months:
                notes.extend(self.lines(dict(kinds=months), company))
        else:
            notes.extend(self._month_lines(company, payload))
            prior = self._with_first_month(self.current(company, payload), self.hidden(company, payload))
        if any(r.get('earn_from') == '' for r in prior['kinds']):
            notes.append(('', _('Undo cannot clear the first month. It stays on the kind of leave.')))
        return notes

    def _with_first_month(self, before, hidden):
        return dict(kinds=[dict(row, earn_from=hidden[str(row['id'])]['earn_from']) if 'earning' in row else row
                           for row in before['kinds']])

    def hidden(self, company, payload):
        # The owner may set the month on an earning write, including when
        # undo re-enables build-up. Guard the whole schedule against drift,
        # without replacing unchanged service steps or unrelated fields.
        ids = [r['id'] for r in payload['kinds'] if 'earning' in r]
        return {str(key): {k: info[k] for k in self.schedule}
                for key, info in self._details(company, ids).items()} if ids else {}

    def _save_reviewed(self, value, snapshot):
        if snapshot is not None:
            snapshot['value'] = self._with_first_month(snapshot['value'], snapshot['hidden'])
        return super()._save_reviewed(value, snapshot)

    def _save(self, value):
        company = self.env.company
        expected = self.hidden(company, value)
        rows = []
        for row in value['kinds']:
            if 'earning' in row:
                schedule = expected[str(row['id'])]
                month = self._first_month(row, dict(schedule, id=row['id']))
                if month:
                    row = dict(row, earn_from=month.isoformat())
                schedule.update({k: v for k, v in row.items() if k != 'id'})
            rows.append(row)
        records = super()._save(dict(kinds=rows))
        if self.hidden(company, value) != expected:
            raise UserError(_('The leave settings did not match. Nothing was saved.'))
        return records

    def _restore_value(self, before, saved):
        # An empty month cannot be written through the drawer.
        return dict(kinds=[{k: v for k, v in row.items() if k != 'earn_from' or v}
                           for row in before['kinds']])

    def example(self, payload, company, inputs):
        # Use the owner's read-only share calculations. Never run the posting
        # job or _earn_from: even that getter can write a missing start date.
        engine = self.env['pb.leave.earning']
        first = fields.Date.context_today(self.question).replace(day=1)
        end = first + relativedelta(months=12)
        people = self.env['hr.employee']
        employee = people.search([('company_id', '=', company.id), ('active', '=', True)], order='id', limit=1)
        if employee and engine._service_start(employee):
            # Do not expose the person's name or employment dates.
            lead = _('For one person here, over the next 12 months, before any balance limit '
                     'and once the kind is switched on.')
        else:
            employee = people.new({'company_id': company.id})
            for field in ('date_of_joining', 'first_contract_date'):
                if field in employee._fields:
                    employee[field] = first
                    break
            lead = _('For someone who joins on %(date)s, over the next 12 months, '
                     'before any balance limit and once the kind is switched on.', date=format_date(self.env, first, date_format='d MMMM y'))
        lines = [('', lead)]
        details = self._details(company, self.target_ids(company, payload))
        for row in payload['kinds']:
            original = details[row['id']]
            info = {**original, **row}
            if self._first_month(row, original):
                info['earn_from'] = first.isoformat()
            if info['earning'] == 'none':
                lines.append((info['name'], _('Given by HR')))
                continue
            kind = self._service(company)._kind(row['id'])
            draft = SimpleNamespace(pb_ls_waiting_months=info['waiting_months'],
                                    pb_ls_days_per_year=info['days_per_year'],
                                    _pb_ls_step_extra=kind._pb_ls_step_extra)
            start = date.fromisoformat(info['earn_from']) if info['earn_from'] else first
            total = 0
            if info['earning'] == 'monthly':
                for n in range(12):
                    month = first + relativedelta(months=n)
                    if month >= start:
                        total += (engine._month_share(draft, employee, month) or {}).get('days', 0)
            else:
                for year in range(max(first.year, start.year), end.year + 1):
                    due, values = engine._year_share(draft, employee, year)
                    if due and due < end:
                        total += values['days']
            lines.append((info['name'], _('%(days)s days', days='%g' % round(total, 2))))
        return _text(lines)


class LeaveExtraChecks(LeavePack):
    name = 'leave_extra_checks'
    sensitivity = 'approvals'
    usual = 'current'
    fields = ('unpaid_on', 'payrun_on')
    ref = 'approvals'

    @property
    def label(self):
        return _('Workforce › Settings › Leave set-up › Who approves')

    def link(self):
        return dict(action=self.action, label=self.label, context={'pb_ls_step': 'approve'})

    def later(self, company):
        if self.model not in self.env or not company.pb_lp_adopted:
            return dict(client=_('We will ask this after leave approvals are set up.'),
                        admin=_('Not asked yet. Set up leave approvals first.'),
                        workbook=_('We left this out because leave approvals are not set up.'))
        return False

    def blocked(self, company, payload=None):
        return super().blocked(company, payload) or (self.later(company) or {}).get('admin', False)

    def _extras(self, company):
        service = self._service(company)
        from odoo.addons.pb_leave_setup.models.leave_set_up import EXTRAS
        service._require_read()
        # get_set_up can create paths. Read the very same fields without it.
        owner = service._ls_company()
        return {k: owner[field] for k, field in EXTRAS.items()}

    def _labels(self):
        return dict(unpaid_on=_('Unpaid leave also goes to HR'),
                    payrun_on=_("Ask payroll when that month's pay is already being worked out"))

    def choices(self, company):
        if self.model not in self.env:
            return {}
        current = self._extras(company)
        return {k: dict(label=label, value=current[k], choices={True: _('Yes'), False: _('No')})
                for k, label in self._labels().items()}

    def preview(self, payload):
        if self.review_access(self.env.company):
            try:
                value = self.clean(payload)
                return _text([(label, _yes(value[k])) for k, label in self._labels().items()])
            except UserError:
                return self.previous_text(payload) or _('Please answer this question again.')
        return super().preview(payload)

    def steps(self, payload):
        return [_step(k, choice['label'], 'one', choice['choices'], self._long(self.env.company))
                for k, choice in self.choices(self.env.company).items()] or [
                    _step('unpaid_on', self.question.name, 'one', {})]

    def _long(self, company):
        current = self._extras(company)
        days = str(current['long_days']) if current['long_on'] else _('Switched off')
        return _('Set under Who should sign off on leave · %(days)s', days=days)

    def _answered(self, key, payload):
        return type(payload.get(key)) is bool

    def edit(self, payload, changes):
        return super().edit(payload, {k: (v == 'true' if v in ('true', 'false') else v)
                                       for k, v in changes.items()})

    def clean(self, payload):
        _keys(payload, self.fields)
        return {k: _boolean(payload.get(k)) for k in self.fields}

    def current(self, company, payload=None):
        values = self._extras(company)
        return {k: values[k] for k in self.fields}

    def lines(self, payload, company):
        return [(v['label'], _yes(payload[k])) for k, v in self.choices(company).items()] + [
            (_('Long leave (days)'), self._long(company))]

    def _save(self, value):
        company = self.env.company
        before = self._extras(company)
        self._service(company).set_extras({**before, **value})
        if self._extras(company) != {**before, **value}:
            raise UserError(_('The extra checks could not be saved. Nothing was changed.'))
        return [company.id]


class LeaveKinds(LeaveKindPack):
    name = 'leave_kinds'
    sensitivity = 'everyday'
    usual = 'current'
    later_group = None

    def later(self, company):
        # This question itself can create the first kind.
        return False

    def _build_columns(self, company):
        return dict(name=dict(type='text', label=_('Kind of leave')),
                    on=dict(type='yes_no', label=_('Switched on')))

    def _row(self, info):
        row = super()._row(info)
        if info['state'] != 'on' and not info['pay_decided']:
            row.update(excluded={'on': [True]}, why=_('Decide pay first'), question='LV-13')
        return row

    def choices(self, company):
        result = super().choices(company)
        for row in result['rows']:
            row['values']['on'] = row['on']
        result['new'] = dict(on=False, values={'on': False}, fixed={'on': _('Decide pay first')})
        result['pay_question'] = self.env.ref('pb_client_setup.q_lv_13').id
        return result

    def _kind_names(self, company):
        service = self._service(company)
        by_name = {}
        # Include off-list names in the duplicate check, never in the choices.
        for kind in service._Kind().search(service._scope()):
            for name in set(service._names(kind).values()) | {kind.name}:
                if name:
                    by_name.setdefault(name.strip().casefold(), set()).add(kind.id)
        return by_name

    def _resolve(self, company, payload):
        kinds = self._kinds(company)
        by_name = self._usual_read('leave_kind_names', lambda: self._kind_names(company))
        used, result = set(), []
        for row in _rows(payload):
            _keys(row, ('id', 'name', 'on'))
            name = row.get('name')
            if (not isinstance(name, str) or not name.strip() or len(name) > 200
                    or re.search(r'[<>\x00-\x1f]|odoo', name, re.I)):
                raise UserError(_('Give the kind of leave a name.'))
            name = name.strip()
            key = name.casefold()
            matches = by_name.get(key, set())
            if row.get('id') is False:
                if len(matches) > 1:
                    raise UserError(_('More than one kind has this name. Choose one from the list.'))
                ident = next(iter(matches), False)
            else:
                ident = _integer(row.get('id'), _('Choose a kind of leave.'))
                if ident not in matches:
                    raise UserError(_('The name has changed. Choose the kind again.'))
            if ident and ident not in kinds.ids:
                raise UserError(_('Check this name in Leave set-up.'))
            if (ident or key) in used:
                raise UserError(_('List each kind of leave once.'))
            used.add(ident or key)
            result.append(dict(id=ident, name=name, on=_boolean(row.get('on'))))
        return result

    def clean(self, payload):
        company = self.env.company
        rows = self._resolve(company, payload)
        self._require_unshared(company, [row['id'] for row in rows if row['id']])
        details = self._details(company, [row['id'] for row in rows if row['id']])
        for row in rows:
            info = details.get(row['id'])
            if info and info['locks']['policy']:
                raise UserError(self._locks(info, {})['on'])
            if row['on'] and (not info or (info['state'] != 'on' and not info['pay_decided'])):
                raise UserError(_('Decide pay first. Answer the question about pay during leave.'))
            if info:
                row['name'] = info['name']
        return dict(kinds=rows)

    def current(self, company, payload=None):
        if payload is None:
            return dict(kinds=[dict(id=k.id, name=k.name, on=k.active) for k in self._kinds(company)])
        result = []
        # New rows in a before snapshot have no switch value yet.
        rows = [dict(row, on=False) if row['on'] is None else row for row in payload['kinds']]
        resolved = self._resolve(company, dict(kinds=rows))
        details = self._details(company, [row['id'] for row in resolved if row['id']])
        for row in resolved:
            if row['id']:
                info = details[row['id']]
                result.append(dict(id=info['id'], name=info['name'], on=info['state'] == 'on'))
            else:
                result.append(dict(row, on=None))
        return dict(kinds=result)

    def equal(self, a, b):
        # Names are translated. IDs and switch values identify existing rows.
        def switches(value):
            return [(r['id'] or r['name'].strip().casefold(), r['on']) for r in value['kinds']]
        return a is not None and b is not None and switches(a) == switches(b)

    def verify(self, company, expected, scope):
        # A new name has a real id only after creation. Check name, state
        # and identity again, and store those ids on the saved decision.
        actual = super().verify(company, self.clean(expected), scope)
        if any(not row['id'] for row in actual['kinds']):
            raise UserError(_('A new kind could not be found. Nothing was saved.'))
        return actual

    def lines(self, payload, company):
        return [(r['name'], _('Not added yet') if r['on'] is None else
                 _('Switched on') if r['on'] else _('Switched off')) for r in payload['kinds']]

    def extra_lines(self, company, payload, snapshot=None):
        before = snapshot['value'] if snapshot and snapshot.get('value') else self.current(company, payload)
        notes = super().extra_lines(company, payload, snapshot)
        if any(not r['id'] for r in before['kinds']):
            notes.append(('', _('Undo leaves new kinds switched off. It does not remove them.')))
        if any(a['on'] is False and b['on'] for a, b in zip(before['kinds'], payload['kinds'])):
            notes.append(('', _('Undo switches the kind back but cannot put it back in Waiting for review.')))
        return notes

    def confirmation(self, payload, company):
        if self.blocked(company, payload):
            return []
        service = self._service(company)
        warnings = super().confirmation(payload, company)
        for row in payload['kinds']:
            if row['id'] and not row['on']:
                info = service.get_kind(row['id'])
                if info['state'] == 'on' and info['locks']['used']:
                    warnings.append(dict(code='switch_off_%s' % row['id'], message=_(
                        '%(name)s · Switched off. Nobody can ask for it; what was taken stays recorded.',
                        name=info['name'])))
        return warnings

    def _save(self, value):
        company = self.env.company
        service = self._service(company)
        ids = []
        for row in value['kinds']:
            ident = row['id']
            if not ident:
                ident = service.save_kind(0, dict(name=row['name'], company_id=company.id))['id']
            elif (service.get_kind(ident)['state'] == 'on') != row['on']:
                service.set_active(ident, row['on'])
            ids.append(ident)
        return ids

    def same_target(self, company, saved, records):
        return records == self.target_ids(company, saved)

    def undo_issue(self, company, snapshot):
        before = snapshot.get('value')
        if not before:
            return False
        # New kinds are already off. No switch needs restoring on those rows.
        rows = [r for r in before['kinds'] if r['id']]
        if rows:
            try:
                return self.blocked(company, self.clean(dict(kinds=rows)))
            except UserError as error:
                return str(error)
        return False

    def restore_snapshot(self, company, saved, records, snapshot):
        rows = [dict(row, on=bool(old['on'])) for old, row in zip(snapshot['value']['kinds'], saved['kinds'])]
        undo = self.clean(dict(kinds=rows))
        self.apply(undo, company)
        self.verify(company, undo, undo)


class LeaveStarters(LeavePack):
    name = 'leave_starters'
    sensitivity = 'everyday'
    fields = ('country', 'keys')

    def choices(self, company):
        if self.model not in self.env:
            return {}
        countries = sorted(self._starter_countries(company), key=lambda c: not c['home'])
        result = {}
        for country in countries:
            code = country['code']
            data = self._starter_rows(company, code)
            result[code] = dict(label=country['label'], home=country['home'], warning=data['warning'],
                                rows=[dict(key=r['key'], name=r['name'], made=r['made']) for r in data['rows']])
        return result

    def preview(self, payload):
        if self.review_access(self.env.company) and isinstance(payload, dict):
            # The starter names are public catalogue data. Do not read which
            # kinds already exist or any company settings for this reviewer.
            from odoo.addons.pb_leave_setup.models.starters import pick_lang
            country = payload.get('country')
            keys = payload.get('keys')
            if isinstance(country, str) and isinstance(keys, list) and all(isinstance(k, str) for k in keys):
                try:
                    specs = self.env['pb.leave.starters']._country_kinds(country)
                    names = {f"{country}.{spec['key']}": pick_lang(spec.get('name'), self.env.lang)
                             for spec in specs}
                    if keys and all(k in names for k in keys):
                        return _text([(_('Kinds of leave'), ', '.join(names[k] for k in keys))])
                except UserError:
                    pass
            return self.previous_text(payload) or _('Please answer this question again.')
        return super().preview(payload)

    def _starter_countries(self, company):
        return self._usual_read(('leave_countries', company.id), self._service(company)._countries)

    def _list(self, company, country):
        if not isinstance(country, str) or country not in {c['code'] for c in self._starter_countries(company)}:
            raise UserError(_('Choose a country from the list.'))
        return self._starter_rows(company, country)

    def _starter_rows(self, company, country):
        return self._usual_read(('leave_starters', company.id, country),
                                lambda: self._service(company).starter_list(country, company.id))

    def steps(self, payload):
        choices = self.choices(self.env.company)
        country = payload.get('country')
        data = choices.get(country) if isinstance(country, str) else None
        result = [_step('country', _('Which country would you like to start with?'), 'one',
                        {code: c['label'] for code, c in choices.items()})]
        if data:
            result.append(_step('keys', _('Which kinds would you like to add?'), 'leave_starters',
                                data['rows'], data['warning']))
        return result

    def client_part_lines(self, step, payload, added=None):
        if step['id'] == 'keys':
            data = self._list(self.env.company, payload['country'])
            return [('', row['name']) for row in data['rows'] if row['key'] in payload['keys']]
        return super().client_part_lines(step, payload, added)

    def _answered(self, key, payload):
        if key == 'country':
            return isinstance(payload.get(key), str) and payload[key] in self.choices(self.env.company)
        return super()._answered(key, payload)

    def edit(self, payload, changes):
        value = super().edit(payload, changes)
        if 'country' in changes and changes['country'] != payload.get('country') and 'keys' not in changes:
            value.pop('keys', None)
        return value

    def _selection(self, payload, *, existing=False):
        _keys(payload, self.fields)
        country = payload.get('country')
        data = self._list(self.env.company, country)
        keys = payload.get('keys')
        allowed = {r['key'] for r in data['rows'] if existing or not r['made']}
        if (not isinstance(keys, list) or not keys or any(not isinstance(k, str) or k not in allowed for k in keys)
                or len(keys) != len(set(keys))):
            raise UserError(_('Choose kinds that have not been added yet.'))
        return dict(country=country, keys=keys)

    def clean(self, payload):
        return self._selection(payload)

    def from_answer(self, value):
        # A confirmed selection remains readable when it has since been made.
        return self._selection(value, existing=True)

    def current(self, company, payload=None):
        if not payload:
            return None
        data = self._list(company, payload['country'])
        made = {r['key'] for r in data['rows'] if r['made']}
        return dict(country=payload['country'], keys=[k for k in payload['keys'] if k in made])

    def target_ids(self, company, payload):
        data = self._list(company, payload['country'])
        ids = {r['key']: r['made_id'] for r in data['rows']}
        return [ids[k] for k in payload['keys']]

    def lines(self, payload, company):
        data = self._list(company, payload['country'])
        names = {r['key']: r['name'] for r in data['rows']}
        return [(_('Kinds of leave'), ', '.join(names[k] for k in payload['keys']) or _('None yet'))]

    def review_notes(self, payload, after_lines):
        return after_lines[1:]

    def extra_lines(self, company, payload, snapshot=None):
        warning = self._list(company, payload['country'])['warning']
        notes = [('', _('The kinds stay, switched off. Remove what you do not want in Leave set-up.'))]
        return ([('', warning)] if warning else []) + notes

    def compare(self, company, payload):
        return dict(super().compare(company, payload), undo_available=False)

    def can_restore(self, snapshot):
        return False

    def blocked(self, company, payload=None):
        reason = super().blocked(company, payload)
        if reason or not payload:
            return reason
        made = self.current(company, payload)['keys']
        if made and made != payload['keys']:
            return _('Some kinds have already been added. Choose the remaining kinds again.')
        return False

    def _save(self, value):
        company = self.env.company
        service = self._service(company)
        result = service.starter_apply(value['country'], company.id, keys=value['keys'])
        ids = self.target_ids(company, value)
        if set(ids) != set(result['created']) or any(service.get_kind(k)['state'] == 'on' for k in ids):
            raise UserError(_('The kinds could not all be added switched off. Nothing was saved.'))
        return ids
