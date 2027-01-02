"""Local pay reading. Only the two scoped services below open these records.

The attachment and its parent have no general read or write grants.
Confirmation records the matches without changing any employees.
"""
from base64 import b64decode, b64encode
from collections import Counter, defaultdict
from datetime import datetime
from time import monotonic
import json
import re
import unicodedata

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError

from odoo.tools import format_date
from .pay_reader import public_total, read_pay_file, _sensitive, _SAVE, oversized_pay_file
from .pay_words import describe, message
from .start_pack import _KEEP_ONLY, _when
from .start_people import badge


def _number(value):
    return ''.join((value or '').split()).casefold()


def _people(rows):
    return [dict(row=p['row'], key=p['key'], name=p['details'].get('name', ''),
                 staff=p['details'].get('staff', '')) for p in rows]


def _name_key(name):
    return unicodedata.normalize('NFC', ' '.join((name or '').casefold().split()))


def _matches(people, employees, choices):
    """Preview before confirmation. Archived namesakes still prevent a guess."""
    indexes = defaultdict(lambda: defaultdict(list))
    for emp in employees:
        indexes['name'][_name_key(emp.name)].append(emp)
        if not emp.active:
            continue
        for field in ('employee_id', 'barcode', 'pb_source_ref'):
            if field == 'barcode' and _number(emp.employee_id):
                continue
            if field in emp._fields and _number(emp[field]):
                indexes[field][_number(emp[field])].append(emp)
    proposed, conflicts, former = {}, {}, {}
    reserved = set(choices.values())
    for person in people:
        row, staff = str(person['row']), person['staff']
        name = _name_key(person['name'])
        if _number(staff):
            probes = [('employee_id', _number(staff)), ('barcode', _number(staff)),
                      ('barcode', _number(badge(staff))), ('pb_source_ref', _number(staff))]
        else:
            probes = [('name', name)]
        for field, key in probes:
            hits = indexes[field].get(key) if key else None
            if not hits:
                continue
            if len(hits) == 1:
                emp = hits[0]
                if not emp.active:
                    former[row] = emp.id
                elif row not in choices:
                    if field != 'name' and name and name != _name_key(emp.name):
                        conflicts[row] = emp.id
                    elif emp.id not in reserved:
                        proposed[row] = emp.id
            break
    counts = Counter(proposed.values())
    matched = {row: emp for row, emp in proposed.items() if counts[emp] == 1}
    matched.update({row: emp for row, emp in choices.items() if emp})
    unmatched = [p for p in people if str(p['row']) not in matched and str(p['row']) not in choices]
    return matched, unmatched, conflicts, former


def _employee(emp):
    return dict(id=emp.id, name=emp.name, staff=emp.employee_id or emp.barcode or '',
                department=emp.department_id.name or '', job=emp.job_id.name or '', archived=not emp.active)


def _resave(env):
    return env._('This file has formulas but no saved results, so we cannot see the amounts. Open it in Excel, Google Sheets or LibreOffice, save it, and upload it again.')


class PayRead(models.Model):
    _name = 'pb.cs.pay.read'
    _description = 'Pay file reading'
    _rec_name = 'upload_id'

    upload_id = fields.Many2one('pb.cs.upload', required=True, ondelete='cascade', index=True)
    _once = models.Constraint('UNIQUE(upload_id)', 'This file already has a reading.')
    state = fields.Selection([('read', 'Read'), ('problems', 'Needs fixing'),
                              ('not_read', 'Kept for the team')], required=True)
    sheet = fields.Char()
    candidates = fields.Json()
    people = fields.Integer()
    counts = fields.Json()
    columns = fields.Json()
    totals = fields.Json()
    problems = fields.Json()
    warnings = fields.Json()
    review = fields.Json()
    row_data = fields.Binary(attachment=True, copy=False)
    corrections = fields.Json()
    corrected_by = fields.Many2one('res.users', ondelete='restrict')
    corrected_at = fields.Datetime()
    # Choices and protected column boundaries belong to a sheet, not its position.
    sheet_choices = fields.Json()
    confirmed_by = fields.Many2one('res.users', ondelete='restrict')
    confirmed_at = fields.Datetime()
    matches = fields.Json()
    matched_count = fields.Integer()
    unmatched = fields.Json()
    unmatched_count = fields.Integer()
    decisions = fields.Json()
    leave_notes = fields.Json()
    decided_by = fields.Many2one('res.users', ondelete='restrict')
    decided_at = fields.Datetime()

    def _rows(self):
        payload = self.with_context(bin_size=False).row_data
        if not payload:
            raise UserError(self.env._('This file is not available.'))
        return json.loads(b64decode(payload))['rows']

    def _status(self):
        if not self:
            return self.env._('Saved')
        if self.state == 'read' or _SAVE in (self.problems or []):
            count = sum(n for k, n in self.counts.items() if k not in ('detail', 'private', 'empty', 'text'))
            people = self.env._('1 person') if self.people == 1 else self.env._('%(count)s people', count=self.people)
            columns = self.env._('1 pay column') if count == 1 else self.env._('%(count)s pay columns', count=count)
            counts = self.env._('Read: %(people)s, %(columns)s', people=people, columns=columns)
            if _SAVE in (self.problems or []):
                return ' · '.join([self.env._('Needs a re-save'), counts, _resave(self.env)])
            if self.upload_id.plan_id._can_review_pay():
                check = self.env._('Checked by %(who)s · %(date)s', who=self.confirmed_by.name,
                                   date=_when(self.env, self.confirmed_at)) if self.confirmed_by else self.env._('Not checked yet')
            else:
                check = self.env._('Checked') if self.confirmed_by else self.env._('Waiting for a check')
            return counts + ' · ' + check
        reasons = ' '.join(message(self.env, p) for p in self.problems)
        if self.state == 'not_read':
            return reasons
        return self.env._('We could not read this file: %(reason)s', reason=reasons)

    @api.model
    def _read_upload(self, upload, *, sheet=None, corrections=None):
        reading = self.search([('upload_id', '=', upload.id)])
        history = dict(reading.sheet_choices or {})
        selected = sheet or reading.sheet or None
        saved = history.get(selected, {})
        choices = saved.get('choices', {})
        changed = corrections is not None and corrections != choices
        if changed:
            choices = corrections
            specs = choices.get('columns', {}) if isinstance(choices, dict) else None
            if not isinstance(specs, dict) or any(
                    not isinstance(col, str) or not isinstance(spec, dict) or 'show_private' in spec
                    or spec.get('use') == 'private' or col.upper() in saved.get('private', {})
                    for col, spec in specs.items()):
                raise UserError(self.env._('Choose only columns that are not private.'))
            for spec in specs.values():
                label = spec.get('label', '')
                if not isinstance(label, str) or len(label) > 160 or '\x00' in label:
                    raise UserError(self.env._('Check your choices and try again.'))
        raw = upload._attachment().raw
        result = read_pay_file(raw, upload.name, selected, corrections=choices)
        if (changed or sheet) and not result['review']:
            raise UserError(message(self.env, result['problems'][0]))
        selected = result['sheet'] or selected
        private = {c['column']: c['label'] for c in result['columns'] if c['kind'] == 'private'}
        if result['review'] and (set(saved.get('private', {})) - private.keys() or
                                 any(_sensitive(c['label']) for c in result['review']['columns']
                                     if c['use'] == 'private' or changed)):
            raise UserError(self.env._('Keep the private headings in place. Check the heading rows.'))
        if result['review']:
            saved = dict(saved, choices=result['corrections'], private=private)
            if changed:
                saved.update(by=self.env.uid, at=fields.Datetime.to_string(fields.Datetime.now()))
            history[selected] = saved
        payload = {k: result[k] for k in ('rows', 'unassigned')}
        values = {k: result[k] for k in ('state', 'people', 'counts', 'columns', 'problems',
                                        'warnings', 'review', 'totals')}
        values.update(sheet=selected, candidates=reading.candidates or result['candidates'],
                      row_data=b64encode(json.dumps(payload, allow_nan=False).encode()),
                      corrections=saved.get('choices', {}), sheet_choices=history,
                      corrected_by=saved.get('by'), corrected_at=saved.get('at'),
                      confirmed_by=False, confirmed_at=False, matches={}, matched_count=0,
                      unmatched=[], unmatched_count=0, decisions={}, leave_notes={}, decided_by=False, decided_at=False)
        private_model = self.with_context(_cs_keep_only=_KEEP_ONLY)
        if reading:
            private_model.browse(reading.id).write(values)
        else:
            reading = private_model.create(dict(values, upload_id=upload.id))
        upload.revision += 1
        return reading

    def _employees(self):
        return self.env['hr.employee'].with_context(active_test=False).search([
            ('company_id', '=', self.upload_id.plan_id.company_id.id)], order='name, id')

    def _preview(self, people, employees, changes=None):
        active = set(employees.filtered('active').ids)
        keys = {str(p['row']) for p in people}
        choices = dict(self.decisions or {})
        auto, _, conflicts, former = _matches(people, employees, choices)
        choices = {k: v for k, v in choices.items() if not v or v in active or v == former.get(k)}
        if changes is not None:
            if not isinstance(changes, dict):
                raise UserError(self.env._('Choose a person from this company.'))
            used = {emp for row, emp in auto.items() if row not in changes}
            for row, emp in changes.items():
                if row not in keys or (emp is not None and (type(emp) is not int or
                        emp and emp not in active and emp != former.get(row))):
                    raise UserError(self.env._('Choose a person from this company.'))
                if emp is None:
                    choices.pop(row, None)
                else:
                    if emp and emp in used:
                        raise UserError(self.env._('Choose each person only once.'))
                    choices[row] = emp
                    used.add(emp)
        matched, unmatched, conflicts, former = _matches(people, employees, choices)
        return choices, matched, unmatched, conflicts, former

    def _match(self, decisions=None, note=None):
        if self.state != 'read' or (decisions is None and self.confirmed_by):
            raise UserError(self.env._('Check and confirm the reading first.'))
        people = _people(self._rows())
        choices, matched, unmatched, conflicts, _ = self._preview(people, self._employees(), decisions)
        updates = {}
        if decisions is None:
            if conflicts:
                raise UserError(self.env._('Check the different names before you confirm.'))
            updates.update(confirmed_by=self.env.uid, confirmed_at=fields.Datetime.now())
        elif decisions:
            updates.update(decided_by=self.env.uid, decided_at=fields.Datetime.now())
        if conflicts:
            updates.update(confirmed_by=False, confirmed_at=False)
        notes = {k:v for k,v in (self.leave_notes or {}).items() if choices.get(k) == 0}
        if note is not None:
            if (not isinstance(note, str) or not note.strip() or len(note) > 500 or '\x00' in note
                    or not decisions or len(decisions) != 1 or next(iter(decisions.values())) != 0):
                raise UserError(self.env._('Write a short reason for leaving this row out.'))
            notes[next(iter(decisions))] = note.strip()
        self.write(dict(updates, leave_notes=notes, decisions=choices, matches=matched, matched_count=len(matched),
                        unmatched=unmatched, unmatched_count=len(unmatched)))
        self.upload_id.revision += 1

    def _pairs(self, people):
        employees = self._employees()
        choices, matches, unmatched, conflicts, former = self._preview(people, employees)
        directory = {e.id: _employee(e) for e in employees if e.active or e.id in former.values()}
        used = set(matches.values())
        pairs, issues, omitted, remaining = [], [], [], []
        for p in people:
            row = str(p['row'])
            item = dict(p, manual=row in choices, byName=not p['staff'] and row not in choices)
            if row in conflicts:
                issues.append(dict(item, employee=directory[conflicts[row]], taken=conflicts[row] in used))
            elif row in matches:
                pairs.append(dict(item, employee=directory[matches[row]]))
            elif row in choices:
                omitted.append(dict(item, reason=(self.leave_notes or {}).get(row, '')))
            else:
                remaining.append(dict(item, former=directory.get(former.get(row))))
        return dict(pairs=pairs, matched=len(pairs), conflicts=issues, unmatched=remaining,
                    missing=[e for i,e in directory.items() if i not in used and not e['archived']],
                    chosen=[p for p in pairs if p['manual']] + omitted, omitted=omitted,
                    stale=bool(self.confirmed_by and (matches != (self.matches or {}) or conflicts
                                                      or choices != (self.decisions or {}))))

    def _page_data(self):
        """Allow-list the screen fields. Do not send formulas or pay cells."""
        review = self.review or {}
        rows = self._rows()
        people = _people(rows)
        labels = review.get('row_labels', {})
        excluded = [dict(r, label=labels.get(str(r['row']), ''), why=describe(self.env, r['reason']))
                    for r in review.get('excluded_rows', [])]
        columns = []
        for c in review.get('columns', []):
            item = {k: c[k] for k in ('column', 'label', 'kind', 'use', 'source_sheet', 'hidden') if k in c}
            if c['use'] != 'private':
                item.update(why=describe(self.env, c['reason']), meaning=describe(self.env, c['kind']))
            columns.append(item)
            if c['use'] == 'pay':
                key = c['column']
                item['typedRows'] = next((v.get('typed_rows', []) for v in self.columns or [] if v['column'] == key), [])
                values = [p['values'][key] for p in rows if key in p['values']]
                item['sum'] = public_total(values)
                item['file'] = review.get('file_totals', {}).get(key) if item['sum'] is not None else None
        notes = review.get('warnings', self.warnings or [])
        # Keep positions separate from the translated sentences so the
        # reviewer can act on each note beside the relevant control.
        general, row_notes, column_notes = [], {}, defaultdict(list)
        visible = {c['column'] for c in columns if c['use'] != 'private'}
        for note in notes:
            # Readings saved before the privacy fix may have values in the text.
            note = re.sub(r"(The biggest gap is on row \d+), .*", r"\1.", note)
            note = re.sub(r"^Row (\d+) '.*' may be a total,", r"Row \1 may be a total,", note)
            row = re.match(r"Row (\d+) may be a total,", note)
            column = re.match(r"Column ([A-Z]+) ", note)
            if row:
                row_notes[row[1]] = message(self.env, note)
            elif column and column[1] in visible:
                column_notes[column[1]].append(message(self.env, note))
            else:
                general.append(message(self.env, note))
        data = dict(state=self.state, sheet=self.sheet, candidates=self.candidates or [],
                    problems=[_resave(self.env) if p == _SAVE else message(self.env, p) for p in self.problems or []],
                    choiceCount=len(self.decisions or {}), dealt=list(self.decisions or {}),
                    warnings=general, rowNotes=row_notes, columnNotes=dict(column_notes),
                    headings=review.get('heading_rows', []), key=review.get('key_column'),
                    names=review.get('name_column'), columns=columns, excluded=excluded, people=people,
                    first=review.get('first_people', []), last=review.get('last_people', []),
                    corrections=self.corrections or {}, totals=self.totals or {},
                    corrected=self.corrected_by.name, correctedAt=_when(self.env, self.corrected_at),
                    confirmed=self.confirmed_by.name, confirmedAt=_when(self.env, self.confirmed_at))
        if self.state == 'read':
            data.update(self._pairs(people))
        return data


class PayPlan(models.Model):
    _inherit = 'pb.cs.plan'

    @api.model
    def _can_review_pay(self):
        user = self.env.user
        return not user.share and (user._has_group('base.group_system') or
                                   user._has_group('pb_hr_payroll_base.group_payroll_base_manager'))

    @api.model
    def _start_pay_month(self, item, revision, month):
        plan, person = self._start_scope()
        upload = plan._start_item(person, item, revision)
        if upload.kind != 'pay' or upload.state != 'kept' or type(revision) is not int:
            raise UserError(self.env._('Choose a saved pay file.'))
        try:
            if not isinstance(month, str) or not re.fullmatch(r'[0-9]{4}-[0-9]{2}', month):
                raise ValueError
            value = datetime.strptime(month, '%Y-%m').date()
        except ValueError:
            raise UserError(self.env._('Choose a month and year.')) from None
        if oversized_pay_file(upload._attachment().raw, upload.name):
            raise UserError(self.env._('Use no more than 5,000 people on each sheet.'))
        plan._lock_for_change()
        if upload.search_count([('plan_id', '=', plan.id), ('kind', '=', 'pay'), ('current', '=', True),
                                ('pay_month', '=', value), ('id', '!=', item)]):
            raise UserError(self.env._('You already have a file for this month. Choose another month.'))
        if value != upload.pay_month:
            upload.pay_month = value
            plan.env['pb.cs.pay.read']._read_upload(upload)
            plan._fill_pay()
        return True

    @api.model
    def pay_review(self, item=None, revision=None, action='open', *, corrections=None, sheet=None, decisions=None, token=None, key=None, role=None,
                   cause=None, line=None, note=None, offset=0, run=None, month=None, discard=None):
        """Administrator RPC. Never accept a plan, company or file contents."""
        from .pay_draft import BUILD_SECONDS
        from .pay_replay import ACTIONS
        deadline = monotonic() + BUILD_SECONDS
        if not self._can_review_pay():
            raise AccessError(self.env._('You cannot open this review.'))
        company = self.env.company
        service = self.with_context({}, allowed_company_ids=[company.id], lang=self.env.lang).sudo()
        plan = service.search([('company_id', '=', company.id)], limit=1)
        if service._is_live():
            raise UserError(self.env._('This company is already live. Start pack is closed.'))
        if action != 'open':
            if not plan or type(revision) is not int or type(item) is not int:
                raise AccessError(self.env._('This file is not available.'))
            if action not in ACTIONS:
                plan._lock_for_change()
            if plan.pay_draft_id and action not in ('try_fix', 'cause'):
                plan.pay_draft_id._lock_pay()
        uploads = service.env['pb.cs.upload'].search([('plan_id', '=', plan.id), ('kind', '=', 'pay'),
            ('current', '=', True), ('state', '=', 'kept')], order='pay_month, id') if plan else service.env['pb.cs.upload']
        if item is not None and (type(item) is not int or item not in uploads.ids):
            raise AccessError(self.env._('This file is not available.'))
        upload = uploads.browse(item) if item else uploads[:1]
        readings = service.env['pb.cs.pay.read']
        reading = readings.search([('upload_id', '=', upload.id)]) if upload else readings
        draft = None
        reused = False
        if action in ACTIONS:
            if revision != upload.revision:
                raise UserError(self.env._('This file changed. Open Start pack again.'))
            page = plan._draft_page()
            replay = plan._replay_page(page, action, token, cause, line, note, offset, run, month, discard)
            if action == 'use_fix' or action in ('replay', 'recheck', 'exclude', 'restore') and replay.get('done'):
                plan._pay_questions()
            if action == 'use_fix':
                page = plan._draft_page()
            elif page['signed']:
                page['signed'] = plan._pay_signed()
            return dict(draft=page, replay=replay)
        if action in ('sign', 'sign_again'):
            if revision != upload.revision:
                raise UserError(self.env._('This file changed. Open Start pack again.'))
            reused = plan._sign_pay(token, run, action, deadline, month)
        elif action in ('build', 'copy', 'accept', 'role', 'switch', 'reject', 'input'):
            if revision != upload.revision:
                raise UserError(self.env._('This file changed. Open Start pack again.'))
            draft = plan._draft_page(action, token, key, role, deadline)
            if not draft.get('ask'):
                plan._pay_follow_up()
        elif action != 'open':
            if revision != upload.revision or not upload.pay_month or not reading:
                raise UserError(self.env._('This file changed. Open Start pack again.'))
            if action == 'sheet' and isinstance(sheet, str) and sheet in [c['sheet'] for c in reading.candidates or []]:
                reading = readings._read_upload(upload, sheet=sheet)
            elif action == 'read' and (reading.review or not corrections):
                reading = readings._read_upload(upload, corrections=corrections)
            elif action == 'confirm':
                reading._match()
            elif action == 'match' and decisions is not None:
                reading._match(decisions, note)
            else:
                raise UserError(self.env._('Check your choices and try again.'))
        if action in ('read', 'sheet', 'match', 'confirm'):
            plan._fill_pay()
        if plan and draft is None:
            draft = plan._draft_page()
        status = {r.upload_id.id:r for r in readings.search([('upload_id','in',uploads.ids)])}
        return dict(company=company.name, draft=draft, payai=plan._pay_help_panel(), reused=reused, renewed=action == 'sign_again' and not reused,
                    month=upload.pay_month.isoformat()[:7] if upload.pay_month else '',
                    replay=plan._replay_page(draft) if plan else None,
                    files=[dict(id=u.id, name=u.name, checked=bool(status.get(u.id) and status[u.id].confirmed_by),
                    status=status[u.id]._status().partition(' · ')[0] if u.id in status else '',
                    month=format_date(service.env, u.pay_month, date_format='MMMM y') if u.pay_month else '') for u in uploads],
                    item=upload.id, revision=upload.revision, reading=reading._page_data() if reading else None)

    def unlink(self):
        # SQL cascades do not run the binary field's attachment cleanup.
        self.check_access('unlink')
        self.env['pb.cs.upload'].sudo().search([('plan_id', 'in', self.ids), ('kind', '=', 'pay')]).unlink()
        return super().unlink()
