# Part of Payobook. See LICENSE file for full copyright and licensing details.
"""TIMEOFF2 P5 — the "Leave records" tab and "Change a balance".

Reads (Year summary, Every entry, the downloads) pass ``_require_officer`` as
the REAL user, then read sudo inside ``env.companies`` (the page's doctrine).

"Change a balance" is the one place on this page that changes a balance:

* only for ``hr_holidays.group_hr_holidays_user`` (FACTS F39);
* "Add days" = a regular allocation created and approved AS THE REAL USER
  through stock (stock's own refusals stay — an officer's own allocation);
* "Take days away" = a balance correction (``pb.leave.correction``, see
  ``leave_correction.py``), never more than is left;
* "Undo" = the days of a correction added back, once.

Year summary arithmetic (current leave year, ruling R9 — Left IS the
Balances number):

    carried in + given + changed by HR - expired - taken - booked == left

where the allocations in play are the ones that had not run out before the
year began; "given" is every one of those that is not a policy carry-over or
an HR change; "expired" is what ran out this year unused; "taken" is the
leave counted against the balance to date. An earlier year shows what
happened in THAT year (dated movements) and no "left".
"""

import base64
import io
from collections import defaultdict
from datetime import date, timedelta

from dateutil.relativedelta import relativedelta

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError

from .timeoff_tabs import _NO_COUNTRY, _r

#: Year summary rows per page (the Balances page size).
_SUM_PAGE = 40
#: Every entry rows per page (mock-up `records`).
_ENTRY_PAGE = 80
#: Most rows in one download.
_DOWNLOAD_CAP = 10000
#: How many earlier leave years the year switch reaches back.
_YEARS_BACK = 3
_HOLIDAYS_USER = 'hr_holidays.group_hr_holidays_user'


def _xlsx_book(sheets):
    """Several sheets in one workbook: ``[(title, columns, rows, keys)]``.
    Written like the filter kit's one-sheet writer (text is always text,
    never a formula)."""
    import openpyxl
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter
    from odoo.addons.pb_filter_kit.models.filter_mixin import _CONTROL_RE, _set_text, _sheet_title

    wb = openpyxl.Workbook()
    wb.properties.creator = 'Payobook'
    first = True
    for title, columns, rows, keys in sheets:
        ws = wb.active if first else wb.create_sheet()
        first = False
        ws.title = _sheet_title(title)
        head_font = Font(bold=True, color='241F52')
        head_fill = PatternFill('solid', fgColor='EDEAF8')
        widths = []
        for idx, col in enumerate(columns, start=1):
            label = _CONTROL_RE.sub('', str(col.get('label') or col.get('key')))
            cell = ws.cell(row=1, column=idx)
            _set_text(cell, label)
            cell.font = head_font
            cell.fill = head_fill
            cell.alignment = Alignment(vertical='center')
            widths.append(min(max(len(label) + 2, 10), 48))
        for r, row in enumerate(rows, start=2):
            for idx, key in enumerate(keys, start=1):
                value = row.get(key)
                cell = ws.cell(row=r, column=idx)
                if value is None or value == '':
                    continue
                if isinstance(value, bool):
                    _set_text(cell, 'Yes' if value else 'No')
                elif isinstance(value, (int, float)):
                    cell.value = value
                else:
                    text = _CONTROL_RE.sub('', str(value))
                    if text:
                        _set_text(cell, text)
                        widths[idx - 1] = min(max(widths[idx - 1], len(text) + 2), 48)
        for idx, w in enumerate(widths, start=1):
            ws.column_dimensions[get_column_letter(idx)].width = w
        ws.freeze_panes = 'B2' if len(columns) > 1 else 'A2'
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


class PbTimeoffRecords(models.AbstractModel):
    _inherit = 'pb.timeoff'

    # ================================================================ leave year
    def _cutoff_md(self):
        """(month, day) of the configured cut-off (``pb_timeoff.carry_cutoff``,
        31 December when not set)."""
        Watch = self.env['pb.timeoff.carry.watch']
        try:
            c = Watch._cutoff_for(date(2001, 1, 1))
            return c.month, c.day
        except Exception:  # noqa: BLE001 — a bad setting means the calendar year
            return 12, 31

    def _leave_year_bounds(self, year):
        """``(first day, last day)`` of leave year ``year`` — the year that
        ends on the cut-off in ``year`` (1 Jan – 31 Dec unless set)."""
        m, d = self._cutoff_md()
        try:
            end = date(int(year), m, d)
        except ValueError:
            end = date(int(year), m, 28)
        return end - relativedelta(years=1) + timedelta(days=1), end

    def _leave_year_of(self, day):
        m, d = self._cutoff_md()
        try:
            end = date(day.year, m, d)
        except ValueError:
            end = date(day.year, m, 28)
        return day.year if day <= end else day.year + 1

    def _year_arg(self, year, today):
        current = self._leave_year_of(today)
        try:
            y = int(year or current)
        except (TypeError, ValueError):
            y = current
        return max(current - _YEARS_BACK, min(current, y)), current

    def _year_label(self, year):
        first, last = self._leave_year_bounds(year)
        if first.month == 1 and first.day == 1:
            return str(year)
        return _('%(a)s to %(b)s', a=self._fmt(first, True), b=self._fmt(last, True))

    # ================================================================ the tab
    def _records_kinds(self, code, emp_domain):
        """The kinds of leave Leave records offers for a country: the
        country's own and the shared ones that its people use (Balances'
        rule), counted kinds first."""
        kinds = self._country_kinds(code, emp_domain)
        # A cancelled booking can be the last one of a shared kind.
        history = self._visible_changes(employee_domain=emp_domain)
        if history:
            kinds |= self._kinds_for_country(code) & history.leave_type_id
        return kinds.filtered('requires_allocation') + kinds.filtered(lambda t: not t.requires_allocation)

    @api.model
    def get_records_tab(self, scope=None, type_id=False, view='summary', year=False, offset=0,
                        limit=False):
        """Leave records for one country of work and one kind of leave.
        ``view`` = 'summary' (one line per person, totals over everyone the
        line matches) or 'entries' (every entry, newest first)."""
        self._require_officer()
        try:
            offset = max(0, int(offset or 0))
            limit = max(1, min(int(limit or (_ENTRY_PAGE if view == 'entries' else _SUM_PAGE)), 200))
        except (TypeError, ValueError):
            offset, limit = 0, _SUM_PAGE
        return self.sudo()._records_tab(scope, type_id, view, year, offset, limit)

    def _records_head(self, scope, type_id, year):
        s = self._scope_norm(scope)
        if not s['country']:
            return None, {'needs_country': True}
        today = fields.Date.context_today(self)
        country_dom = self._emp_base_domain() + self._scope_emp_domain({'country': s['country']})
        kinds = self._records_kinds(s['country'], country_dom)
        country = self.env['res.country'].search([('code', '=', s['country'])], limit=1) \
            if s['country'] != _NO_COUNTRY else self.env['res.country']
        try:
            want = int(type_id or 0)
        except (TypeError, ValueError):
            want = 0
        kind = kinds.filtered(lambda t: t.id == want)[:1] or kinds[:1]
        y, current = self._year_arg(year, today)
        flags = {'can_change_balance': self.env.user.has_group(_HOLIDAYS_USER)}
        head = {
            'needs_country': False,
            'country': {'code': s['country'], 'name': country.name if country else _('No country set')},
            'kinds': [self._type_head(t, s['country']) for t in kinds],
            'type_id': kind.id or False,
            'kind': self._type_head(kind, s['country']) if kind else False,
            'year': y, 'current_year': current, 'year_label': self._year_label(y),
            'min_year': current - _YEARS_BACK, 'is_current': y == current,
            'flags': flags,
        }
        return kind, head

    def _records_tab(self, scope, type_id, view, year, offset, limit, everyone=False):
        kind, head = self._records_head(scope, type_id, year)
        if kind is None:
            return head
        if not kind:
            return dict(head, view=view, rows=[], total=0, totals={}, offset=0)
        emps = self.env['hr.employee'].search(
            self._emp_base_domain() + self._scope_emp_domain(scope), order='name, id')
        if view == 'entries':
            return dict(head, view='entries', **self._entries_page(emps, kind, head, offset, limit, everyone))
        return dict(head, view='summary', **self._summary_page(emps, kind, head, offset, limit, everyone))

    # ---------------------------------------------------------------- Year summary
    def _summary_numbers(self, emp_ids, kind, year, is_current, today):
        """``{employee id: {carried, given, changed, expired, taken, booked,
        waiting, left}}`` — None where a number does not apply (``carried``
        when nothing marks a carry-over for that person, L2)."""
        counted = bool(kind.requires_allocation)
        first, last = self._leave_year_bounds(year)
        out = {}
        if not emp_ids:
            return out
        Leave = self.env['hr.leave']
        if not counted:
            def fold(domain):
                return {e.id: (n or 0.0) for e, n in Leave._read_group(
                    domain, ['employee_id'], ['number_of_days:sum'])}
            common = [('employee_id', 'in', emp_ids), ('holiday_status_id', '=', kind.id)]
            upto = min(last, today)
            taken = fold(common + [('state', '=', 'validate'), ('request_date_from', '>=', first),
                                   ('request_date_from', '<=', upto)])
            booked = fold(common + [('state', '=', 'validate'), ('request_date_from', '>', today),
                                    ('request_date_from', '<=', last)]) if is_current else {}
            waiting = fold(common + [('state', 'in', ('confirm', 'validate1'))]) if is_current else {}
            for eid in emp_ids:
                out[eid] = {'carried': None, 'given': None, 'changed': None, 'expired': None,
                            'taken': _r(taken.get(eid), 2),
                            'booked': _r(booked.get(eid), 2) if is_current else None,
                            'waiting': _r(waiting.get(eid), 2) if is_current else None, 'left': None}
            return out
        Alloc = self.env['hr.leave.allocation']
        fnames = ['employee_id', 'number_of_days', 'date_from', 'date_to']
        has_post = 'pb_policy_posting_id' in Alloc._fields
        has_line = 'pb_updates_leave_line_id' in Alloc._fields
        if has_post:
            fnames.append('pb_policy_posting_id')
        if has_line:
            fnames.append('pb_updates_leave_line_id')
        allocs = Alloc.search_fetch([('employee_id', 'in', emp_ids), ('holiday_status_id', '=', kind.id),
                                     ('state', '=', 'validate')], fnames)
        ran_out = self._pb_expired_allocs(emp_ids, [kind.id], today=today) if allocs else {}
        Corr = self.env['pb.leave.correction']
        corrs = Corr.search_fetch([('employee_id', 'in', emp_ids), ('leave_type_id', '=', kind.id)],
                                  ['employee_id', 'kind', 'days', 'date', 'allocation_id'])
        added = {c.allocation_id.id: c for c in corrs if c.kind == 'add' and c.allocation_id}
        carry_ids = set()
        marked = set()
        if has_post:
            posted = allocs.filtered('pb_policy_posting_id')
            for a in posted:
                marked.add(a.employee_id.id)
                if a.pb_policy_posting_id.kind == 'carry':
                    carry_ids.add(a.id)
        if has_line:
            marked |= {a.employee_id.id for a in allocs if a.pb_updates_leave_line_id}
        acc = defaultdict(lambda: defaultdict(float))
        if is_current:
            nums = self._pb_ledger_numbers(emp_ids, [kind.id], today=today)
            for a in allocs:
                info = ran_out.get(a.id)
                if info and a.date_to < first:
                    continue                    # ran out before this year: history
                row = acc[a.employee_id.id]
                days = a.number_of_days or 0.0
                if a.id in carry_ids:
                    row['carried'] += days
                elif a.id in added:
                    row['changed'] += days
                else:
                    row['given'] += days
                if info:                        # ran out this year
                    row['expired'] += info['days'] - info['used'] - info['corrected']
                    row['taken_extra'] += info['used']
            for c in corrs:
                if c.kind == 'remove':
                    acc[c.employee_id.id]['removed'] += c.days or 0.0
            for info in ran_out.values():
                if info['date_to'] < first:
                    acc[info['emp']]['removed_gone'] += info['corrected']
            for eid in emp_ids:
                n = nums.get((eid, kind.id)) or {'taken': 0.0, 'booked': 0.0, 'waiting': 0.0, 'left': 0.0}
                row = acc.get(eid, {})
                removed = max(0.0, row.get('removed', 0.0) - row.get('removed_gone', 0.0))
                out[eid] = {
                    'carried': _r(row.get('carried'), 2) if eid in marked else None,
                    'given': _r(row.get('given', 0.0) + (0.0 if eid in marked else row.get('carried', 0.0)), 2),
                    'changed': _r(row.get('changed', 0.0) - removed, 2),
                    'expired': _r(row.get('expired'), 2),
                    'taken': _r((n['taken'] or 0.0) + row.get('taken_extra', 0.0), 2),
                    'booked': _r(n['booked'], 2), 'waiting': _r(n['waiting'], 2),
                    'left': _r(n['left'], 2),
                }
            return out
        # an earlier year: what happened in it (dated movements), no "left"
        for a in allocs:
            row = acc[a.employee_id.id]
            days = a.number_of_days or 0.0
            when = added[a.id].date if a.id in added else a.date_from
            if when and first <= when <= last:
                if a.id in carry_ids:
                    row['carried'] += days
                elif a.id in added:
                    row['changed'] += days
                else:
                    row['given'] += days
            info = ran_out.get(a.id)
            if info and first <= info['date_to'] <= last:
                row['expired'] += info['days'] - info['used'] - info['corrected']
        for c in corrs:
            if c.kind == 'remove' and first <= c.date <= last:
                acc[c.employee_id.id]['changed'] -= c.days or 0.0
        taken = {e.id: (n or 0.0) for e, n in Leave._read_group(
            [('employee_id', 'in', emp_ids), ('holiday_status_id', '=', kind.id), ('state', '=', 'validate'),
             ('request_date_from', '>=', first), ('request_date_from', '<=', last)],
            ['employee_id'], ['number_of_days:sum'])}
        for eid in emp_ids:
            row = acc.get(eid, {})
            out[eid] = {
                'carried': _r(row.get('carried'), 2) if eid in marked else None,
                'given': _r(row.get('given', 0.0) + (0.0 if eid in marked else row.get('carried', 0.0)), 2),
                'changed': _r(row.get('changed'), 2), 'expired': _r(row.get('expired'), 2),
                'taken': _r(taken.get(eid), 2), 'booked': None, 'waiting': None, 'left': None,
            }
        return out

    def _summary_page(self, emps, kind, head, offset, limit, everyone=False):
        today = fields.Date.context_today(self)
        nums = self._summary_numbers(emps.ids, kind, head['year'], head['is_current'], today)
        keys = ('carried', 'given', 'changed', 'expired', 'taken', 'booked', 'waiting', 'left')
        totals = {}
        for k in keys:
            vals = [nums[e][k] for e in emps.ids if nums.get(e, {}).get(k) is not None]
            totals[k] = _r(sum(vals), 2) if vals else None
        ids = emps.ids if everyone else emps.ids[offset:offset + limit]
        page = self.env['hr.employee'].browse(ids)
        k = self._per_day(page) if kind.request_unit == 'hour' else {}
        rows = []
        for e in page:
            n = dict(nums.get(e.id) or {})
            if k:
                for key in keys:
                    if n.get(key) is not None:
                        n[key] = _r(n[key] * k[e.id], 2)
            rows.append({'employee': self._emp_card(e), 'n': n})
        if k and totals:
            # an hours kind: the totals in hours too (each person's own day)
            allk = self._per_day(emps)
            for key in keys:
                vals = [nums[e][key] * allk[e] for e in emps.ids if nums.get(e, {}).get(key) is not None]
                totals[key] = _r(sum(vals), 2) if vals else None
        return {'rows': rows, 'total': len(emps), 'totals': totals, 'offset': offset,
                'page_size': limit, 'people': len(emps)}

    # ---------------------------------------------------------------- Every entry
    def _entries_all(self, emps, kind, head):
        """Every entry of the year for these people, newest first, each with
        its running "balance after" (worked out over the person's whole
        record, oldest first)."""
        today = fields.Date.context_today(self)
        first, last = self._leave_year_bounds(head['year'])
        counted = bool(kind.requires_allocation)
        by_emp = self._record_entries(emps.ids, kind, today)
        flat = []
        for eid, entries in by_emp.items():
            run = 0.0
            for d, order, row in entries:
                if row['effect']:
                    run += row['days']
                if first <= d <= last:
                    flat.append((d, order, eid, dict(row, run=_r(run, 4) if counted else None)))
        flat.sort(key=lambda x: (x[0], x[1], x[2]), reverse=True)
        return flat

    def _entries_page(self, emps, kind, head, offset, limit, everyone=False):
        flat = self._entries_all(emps, kind, head)
        chosen = flat if everyone else flat[offset:offset + limit]
        people = self.env['hr.employee'].browse(list({x[2] for x in chosen}))
        cards = {e.id: self._emp_card(e) for e in people}
        k = self._per_day(people) if kind.request_unit == 'hour' else {}
        rows = []
        labels = {}
        for d, _order, eid, row in chosen:
            m = k.get(eid, 1.0) if k else 1.0
            if d not in labels:
                labels[d] = self._fmt(d, True)
            rows.append({
                'employee': cards.get(eid) or {'id': eid, 'name': ''},
                'date': fields.Date.to_string(d), 'date_label': labels[d],
                'what': row['what'], 'days': _r(row['days'] * m, 2), 'effect': row['effect'],
                'history': row.get('history', False),
                'run': _r(row['run'] * m, 2) if row.get('run') is not None else None,
                'by': row['by'],
            })
        return {'rows': rows, 'total': len(flat), 'offset': offset, 'page_size': limit,
                'people': len(emps), 'totals': {}}

    # ---------------------------------------------------------------- download
    @api.model
    def download_records(self, scope=None, type_id=False, year=False):
        """Both views in one workbook: "Year summary" and "Every entry"."""
        self._require_officer()
        su = self.sudo()
        kind, head = su._records_head(scope, type_id, year)
        if kind is None:
            return {'ok': False, 'msg': _('Choose a country of work first.')}
        if not kind:
            return {'ok': False, 'msg': _('There is no kind of leave to download.')}
        emps = su.env['hr.employee'].search(su._emp_base_domain() + su._scope_emp_domain(scope),
                                            order='name, id')
        unit = ' (h)' if kind.request_unit == 'hour' else ''
        summ = su._summary_page(emps[:_DOWNLOAD_CAP], kind, head, 0, _DOWNLOAD_CAP, everyone=True)
        labels = [('carried', _('Carried in')), ('given', _('Given')), ('changed', _('Changed by HR')),
                  ('expired', _('Expired')), ('taken', _('Taken')), ('booked', _('Booked')),
                  ('waiting', _('Waiting')), ('left', _('Left'))]
        cols1 = [{'key': 'emp', 'label': _('Employee')}, {'key': 'dept', 'label': _('Department')}] + \
            [{'key': k, 'label': label + unit} for k, label in labels]
        rows1 = []
        for row in summ['rows']:
            r = {'emp': row['employee']['name'], 'dept': row['employee'].get('department') or ''}
            for k, _label in labels:
                v = row['n'].get(k)
                r[k] = -v if (k == 'expired' and v) else v
            rows1.append(r)
        ent = su._entries_page(emps, kind, head, 0, _DOWNLOAD_CAP, everyone=True)
        cols2 = [{'key': 'date', 'label': _('Date')}, {'key': 'emp', 'label': _('Employee')},
                 {'key': 'what', 'label': _('What happened')}, {'key': 'days', 'label': _('Days') + unit},
                 {'key': 'run', 'label': _('Balance after') + unit}, {'key': 'by', 'label': _('By')}]
        rows2 = [{'date': r['date'], 'emp': r['employee'].get('name') or '', 'what': r['what'],
                  'days': r['days'] if r['effect'] else None, 'run': r['run'], 'by': r['by'] or ''}
                 for r in ent['rows'][:_DOWNLOAD_CAP]]
        for r, src in zip(rows2, ent['rows']):
            if not src['effect'] and not src['history']:
                r['what'] = '%s (%s)' % (r['what'], _('still waiting'))
        try:
            blob = _xlsx_book([(_('Year summary'), cols1, rows1, [c['key'] for c in cols1]),
                               (_('Every entry'), cols2, rows2, [c['key'] for c in cols2])])
        except ImportError:
            return {'ok': False, 'msg': _('Spreadsheets cannot be written here yet.')}
        from odoo.addons.pb_filter_kit.models.filter_mixin import XLSX_MIME
        day = fields.Date.to_string(fields.Date.context_today(self))
        return {
            'ok': True,
            'file_b64': base64.b64encode(blob).decode('ascii'),
            'filename': 'leave-records-%s-%s-%s.xlsx' % ((head['country']['code'] or 'all').lower(),
                                                         head['year'], day),
            'mimetype': XLSX_MIME,
            'rows': len(rows1),
            'entries': len(rows2),
            'total': len(emps),
            'truncated': len(emps) > _DOWNLOAD_CAP or ent['total'] > _DOWNLOAD_CAP,
        }

    # ================================================================ Change a balance
    def _require_holidays_user(self):
        if not self.env.user.has_group(_HOLIDAYS_USER):
            raise AccessError(_('Only time off officers can change a balance.'))

    def _change_target(self, employee_id, type_id):
        su = self.sudo()
        try:
            emp = su.env['hr.employee'].browse(int(employee_id or 0)).exists()
            lt = su.env['hr.leave.type'].browse(int(type_id or 0)).exists()
        except (TypeError, ValueError):
            emp, lt = su.env['hr.employee'], su.env['hr.leave.type']
        if not emp:
            raise UserError(_('Choose a person.'))
        if emp.company_id.id not in self._co_ids():
            raise AccessError(_('This person works for a company you are not working in.'))
        if not lt:
            raise UserError(_('Choose a kind of leave.'))
        return emp, lt

    def _change_refusals(self, emp, lt, today):
        """``{'add': sentence or '', 'remove': sentence or ''}`` — what stops
        each direction for this person and kind, in plain words."""
        out = {'add': '', 'remove': ''}
        if not lt.requires_allocation:
            msg = _('%s is not counted against a balance, so there is nothing to change.', lt.name)
            return {'add': msg, 'remove': msg}
        code = emp.pb_leave_country_id.code or _NO_COUNTRY
        kind_country = self._type_country(lt)
        if kind_country and kind_country != code and code != _NO_COUNTRY:
            msg = _('%s is for people working in another country.', lt.name)
            return {'add': msg, 'remove': msg}
        Alloc = self.env['hr.leave.allocation'].sudo()
        mine = Alloc.search([('employee_id', '=', emp.id), ('holiday_status_id', '=', lt.id),
                             ('state', '=', 'validate')])
        if 'pb_policy_posting_id' in Alloc._fields and mine.filtered('pb_policy_posting_id'):
            out['add'] = _('%(kind)s for %(name)s comes from their leave policy. Add days through the '
                           'leave policy instead.', kind=lt.name, name=emp.name)
        if mine.filtered(lambda a: a.allocation_type == 'accrual'):
            out['remove'] = _('%(kind)s builds up through an accrual plan for %(name)s. Days cannot be '
                              'taken away from it here; change the plan\'s allocation instead.',
                              kind=lt.name, name=emp.name)
        elif not mine:
            out['remove'] = _('%(name)s has no days of %(kind)s to take away.', name=emp.name, kind=lt.name)
        if self._own_balance_denied(emp):
            own = _('You cannot change your own balance. Ask another time off officer.')
            out['add'] = out['add'] or own
            out['remove'] = out['remove'] or own
        return out

    def _own_balance_denied(self, emp):
        user_emp = self.env.user.employee_ids.filtered(lambda e: e.id == emp.id)
        choice = user_emp and self.env['biz.approval.engine']._local_choice(emp.company_id, 'balance')
        return user_emp and (choice == 'deny' or (not choice and not self.env.user.has_group('base.group_system')))

    def _change_room(self, emp, lt, today):
        """Days that can be taken away today: never more than the balance,
        nor more than stock can charge to the allocations in use (requests
        still waiting keep their days)."""
        n = self._pb_ledger_numbers([emp.id], [lt.id], today=today).get((emp.id, lt.id)) or {}
        left = n.get('left') or 0.0
        consumed = emp._get_consumed_leaves(lt, target_date=today)[0].get(emp, {}).get(lt, {})
        room = 0.0
        for alloc, vals in consumed.items():
            if not alloc or alloc.allocation_type != 'regular':
                continue
            if alloc.date_from > today or (alloc.date_to and alloc.date_to < today):
                continue
            v = vals.get('virtual_remaining_leaves', 0.0)
            if v > 0:
                room += v / (alloc._pb_unit_ratio() if lt.request_unit == 'hour' else 1.0)
        return _r(max(0.0, min(left, room)), 2), left

    @api.model
    def get_change_form(self, employee_id, type_id):
        """What the "Change a balance" form shows for one person and kind:
        left now, how much may be taken away, what stops each direction, and
        the corrections that can still be undone."""
        self._require_officer()
        self._require_holidays_user()
        emp, lt = self._change_target(employee_id, type_id)
        su = self.sudo()
        today = fields.Date.context_today(self)
        k = su._per_day(emp)[emp.id] if lt.request_unit == 'hour' else 1.0
        room, left = su._change_room(emp, lt, today) if lt.requires_allocation else (0.0, 0.0)
        corrs = su.env['pb.leave.correction'].search(
            [('employee_id', '=', emp.id), ('leave_type_id', '=', lt.id)], order='date desc, id desc')
        undone = {c.undo_of_id.id for c in corrs if c.undo_of_id}
        undoable = [{'id': c.id, 'days': _r(c.days * k, 2), 'reason': c.reason or '',
                     'date_label': su._fmt(c.date, True), 'by': c.create_uid.name or ''}
                    for c in corrs if c.kind == 'remove' and c.id not in undone][:5]
        return {
            'employee': su._emp_card(emp),
            'kind': su._type_head(lt, emp.pb_leave_country_id.code or _NO_COUNTRY),
            'unit': 'hour' if lt.request_unit == 'hour' else 'day',
            'left': _r(left * k, 2),
            'max_remove': _r(room * k, 2),
            'refusals': su._change_refusals(emp, lt, today),
            'undoable': undoable,
        }

    @api.model
    def change_balance(self, employee_id, type_id, direction, amount, reason, undo_of=False,
                       valid_from=False):
        """Add days (an approved allocation, made as the real user) or take
        days away (a balance correction). ``amount`` is in the kind's unit
        (hours for an hours kind). ``undo_of`` = a correction to add back.

        TIMEOFF2 P7 (optional, R7): ``valid_from`` = an EARLIER first day for
        added days (never later than today), so days added to let a holiday
        re-count a request dated before today cover that request — stock's
        balance check reads only the allocations valid on the request's first
        day. Ignored for taking days away and for an undo."""
        self._require_officer()
        self._require_holidays_user()
        emp, lt = self._change_target(employee_id, type_id)
        su = self.sudo()
        today = fields.Date.context_today(self)
        Corr = self.env['pb.leave.correction']
        undo = Corr
        if undo_of:
            undo = su.env['pb.leave.correction'].browse(int(undo_of)).exists()
            if not undo or undo.kind != 'remove' or undo.employee_id != emp or undo.leave_type_id != lt:
                raise UserError(_('This correction cannot be undone here.'))
            done = su.env['pb.leave.correction'].search([('undo_of_id', '=', undo.id)], limit=1)
            if done:
                raise UserError(_('This correction was already undone on %s.', su._fmt(done.date, True)))
            direction, reason = 'add', undo.reason
            amount = undo.days * (su._per_day(emp)[emp.id] if lt.request_unit == 'hour' else 1.0)
        if direction not in ('add', 'remove'):
            raise UserError(_('Choose whether to add days or take days away.'))
        reason = (reason or '').strip()
        if not reason:
            raise UserError(_('Write a reason for the change.'))
        try:
            amount = float(amount)
        except (TypeError, ValueError):
            amount = 0.0
        if not amount or amount <= 0:
            raise UserError(_('Enter a number of days greater than 0.'))
        k = su._per_day(emp)[emp.id] if lt.request_unit == 'hour' else 1.0
        days = amount / k
        self.env.cr.execute('SELECT pg_advisory_xact_lock(hashtext(%s))',
                            ['pb.leave.balance:%s:%s' % (emp.id, lt.id)])
        refusal = su._change_refusals(emp, lt, today)[direction]
        if refusal:
            raise UserError(refusal)
        who = self.env.user.name or ''
        if direction == 'remove':
            room, _left = su._change_room(emp, lt, today)
            if days > room + 0.00001:
                unit_room = _r(room * k, 2)
                if lt.request_unit == 'hour':
                    raise UserError(_('Only %s hours are left to take away.', self._num(unit_room)))
                raise UserError(_('Only %s days are left to take away.', self._num(unit_room)))
            row = Corr.create({'employee_id': emp.id, 'leave_type_id': lt.id, 'kind': 'remove',
                               'days': round(days, 4), 'reason': reason, 'date': today})
            return self._change_result(emp, lt, row, _('Balance correction saved.'))
        # add days: an ordinary allocation, created and approved AS THE REAL USER
        start = today
        if valid_from and not undo:
            try:
                start = min(today, fields.Date.to_date(valid_from) or today)
            except (TypeError, ValueError):
                start = today
        vals = {
            'name': reason[:200],
            'employee_id': emp.id, 'holiday_status_id': lt.id,
            'allocation_type': 'regular', 'number_of_days': round(days, 4),
            'date_from': start,
            'notes': _('%(reason)s (changed by %(who)s on Time Off)', reason=reason, who=who),
        }
        if undo:
            # the days come back with the validity of the days that went
            ends = su._undo_end(undo)
            if ends:
                vals['date_to'] = ends
        Alloc = self.env['hr.leave.allocation'].with_context(
            mail_create_nolog=True, allowed_company_ids=list({emp.company_id.id, *self._co_ids()}))
        try:
            with self.env.cr.savepoint():
                alloc = Alloc.create(vals)
                if alloc.state != 'validate':
                    alloc.action_approve()
                if alloc.state != 'validate':
                    raise UserError(_('These days need a second approval in Time Off, so they were not '
                                      'added. Ask a time off manager to add them.'))
        except AccessError:
            raise UserError(_('Time Off did not let you add days for %s. A time off manager can add '
                              'them.', emp.name))
        row = Corr.create({'employee_id': emp.id, 'leave_type_id': lt.id, 'kind': 'add',
                           'days': round(days, 4), 'reason': reason, 'date': today,
                           'allocation_id': alloc.id, 'undo_of_id': undo.id or False})
        msg = _('Correction undone. The days are back.') if undo else _('Days added.')
        return self._change_result(emp, lt, row, msg)

    def _undo_end(self, corr):
        """The last day of the allocations a correction was charged to, when
        they all end (else no end): what the days had before."""
        su = self.sudo()
        allocs = su.env['hr.leave.allocation'].search([
            ('employee_id', '=', corr.employee_id.id), ('holiday_status_id', '=', corr.leave_type_id.id),
            ('state', '=', 'validate'), ('allocation_type', '=', 'regular'),
            ('date_from', '<=', corr.date), '|', ('date_to', '=', False), ('date_to', '>=', corr.date)])
        if not allocs or any(not a.date_to for a in allocs):
            return False
        return max(allocs.mapped('date_to'))

    def _change_result(self, emp, lt, row, msg):
        su = self.sudo()
        today = fields.Date.context_today(self)
        k = su._per_day(emp)[emp.id] if lt.request_unit == 'hour' else 1.0
        n = su._pb_ledger_numbers([emp.id], [lt.id], today=today).get((emp.id, lt.id)) or {}
        return {'ok': True, 'id': row.id, 'message': msg, 'left': _r((n.get('left') or 0.0) * k, 2)}

    @api.model
    def search_change_people(self, scope=None, query='', limit=8):
        """The person picker of "Change a balance": the people of the shared
        line, by name."""
        self._require_officer()
        su = self.sudo()
        dom = su._emp_base_domain() + su._scope_emp_domain(scope)
        query = (query or '').strip()
        if query:
            dom.append(('name', 'ilike', query))
        emps = su.env['hr.employee'].search(dom, order='name, id', limit=max(1, min(int(limit or 8), 30)))
        return [dict(su._emp_card(e), country=e.pb_leave_country_id.code or '') for e in emps]
