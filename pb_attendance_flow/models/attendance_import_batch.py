# Part of Payobook. See LICENSE file for full copyright and licensing details.
"""TIMESHEETS stage 5 — every import keeps a record of what it did, so the
latest one can be taken back.

``pb.attendance.import.batch`` — one row per committed import: who ran it,
when, the file name, the kind of file and the row counts. ``hr.attendance``
carries ``pb_import_batch_id`` (the last import that touched the record) and
``pb.attendance.import.line`` lists, per import, each clock record it CREATED
or CHANGED, with the values it left (``after_vals``) and, for a change, the
values before (``before_vals``). Imports made before this bookkeeping existed
have no batch: they are not listed as undoable and the Import tab says so.

UNDO (``action_undo``), in ONE transaction — every step raises on a problem,
nothing is caught and committed half-way:

  1. refuse with one plain sentence, changing nothing, when the caller is the
     superuser (the record must always name a real person), is not an
     attendance / HR / payroll officer of the import's company, the import is
     already undone, it is not the latest import of its company, or any day it
     touched is closed for payroll (``pb.wf.lock``, soft hook);
  2. otherwise SKIP AND TELL, per record: a record someone changed after the
     import (its values or its source differ from what the import left), a
     record a fix hangs on (a correction that is not refused), a day with
     approved overtime, a day in a week sent for timesheet approval, and a
     record the shift calculation owns are left exactly as they are and
     counted, never silently;
  3. delete the records the import created, put the changed ones back as they
     were; modules that add their own kind of import (pb_clock: the punch
     ledger) take their part back through ``_undo_extra_plan`` /
     ``_undo_extra_apply``;
  4. mark the import undone (by whom, when, what it did) and post it on the
     import's chatter.

Pay reads clock records live (see STAGE5_REPORT.md): nothing is cached, so the
next compute sees the result; a payslip computed before stays stamped with the
old fingerprint and its approval is refused until it is computed again.
"""

import json
from datetime import datetime

import pytz
from babel.dates import format_date as babel_format_date
from babel.numbers import format_decimal

from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError
from odoo.tools import SQL

from .attendance_fix import clock_label

#: the values of a clock record an import sets and an undo puts back
TRACKED = ('check_in', 'check_out')

#: payslip states that mean pay for the days is settled: sent for approval,
#: approved, done (FIX ROUND 1, B1). A draft — computed or not — is not.
PAY_DONE = ('verify', 'level1', 'level2', 'done', 'paid')


class UndoRefused(UserError):
    """FIX ROUND 2 (F1): a whole refusal sentence found while the undo was
    being applied (the savepoint is rolled back; the sentence is shown as it
    is, without a second "cannot be undone" in front)."""


def _plain(value):
    if isinstance(value, datetime):
        return fields.Datetime.to_string(value)
    if hasattr(value, '_name'):
        return value.id or False
    return value


def dump_vals(record, keys):
    """The record's values for `keys`, as stored JSON text."""
    return json.dumps({k: _plain(record[k]) for k in keys}, sort_keys=True)


def load_vals(model, text):
    """Stored JSON text → write() values for `model` (datetimes parsed)."""
    raw = json.loads(text or '{}')
    out = {}
    for k, v in raw.items():
        field = model._fields.get(k)
        if field is None:
            continue
        if field.type == 'datetime':
            # a stored row (row_to_json) writes '2026-11-18T01:00:00'
            v = fields.Datetime.to_datetime(str(v).replace('T', ' ')[:19]) if v else False
        elif field.type == 'many2one':
            # a link put back only to a record that still exists
            v = model.env[field.comodel_name].sudo().browse(v).exists().id if v else False
        out[k] = v
    return out


class PbAttendanceImportBatch(models.Model):
    _name = 'pb.attendance.import.batch'
    _description = 'Attendance import'
    _inherit = ['mail.thread']
    _order = 'id desc'
    _rec_name = 'filename'

    company_id = fields.Many2one('res.company', string='Company', required=True,
                                 index=True, readonly=True)
    user_id = fields.Many2one('res.users', string='Imported by', required=True,
                              readonly=True, index=True)
    filename = fields.Char(string='File', readonly=True)
    mode = fields.Selection([('days', 'Attendance days'),
                             ('punches', 'Time-clock punches')],
                            string='Kind of file', default='days', required=True,
                            readonly=True)
    rows_total = fields.Integer(string='Rows in the file', readonly=True)
    rows_added = fields.Integer(string='Added', readonly=True,
                                help='Clock records added (a punch file: punches added).')
    rows_skipped = fields.Integer(string='Skipped', readonly=True)
    date_from = fields.Date(string='First day', readonly=True)
    date_to = fields.Date(string='Last day', readonly=True)
    line_ids = fields.One2many('pb.attendance.import.line', 'batch_id',
                               string='Clock records', readonly=True)
    state = fields.Selection([('done', 'Saved'), ('undone', 'Undone')],
                             string='Status', default='done', required=True,
                             readonly=True, index=True, tracking=True)
    undone_by_id = fields.Many2one('res.users', string='Undone by', readonly=True)
    undone_at = fields.Datetime(string='Undone on', readonly=True)
    undo_note = fields.Char(string='What the undo did', readonly=True)
    # the same as numbers, so the list says it in each reader's language
    undo_counts = fields.Char(readonly=True)

    # ------------------------------------------------------------ bookkeeping
    @api.model
    def _start(self, filename, mode, company=None):
        """A new batch for the import about to be written (sudo: the caller
        has already checked the officer right)."""
        return self.sudo().create({
            'company_id': (company or self.env.company).id,
            'user_id': self.env.uid,
            'filename': (filename or '')[:250] or False,
            'mode': mode,
        })

    def _finish(self, total, added, skipped, days=None):
        """Row counts and the days the import covers, once it is written."""
        self.ensure_one()
        vals = {'rows_total': total, 'rows_added': added, 'rows_skipped': skipped}
        days = [d for d in (days or []) if d]
        days += [d for d in self.sudo().line_ids.mapped('day') if d]
        days += self._extra_days()
        if days:
            vals.update(date_from=min(days), date_to=max(days))
        self.sudo().write(vals)

    def _extra_days(self):
        """Days touched by another module's part of the import (pb_clock: the
        punches the file brought). Extend and add to super()'s answer."""
        return []

    def _approved_ot(self, pairs):
        """{(employee id, day): sorted approved overtime ids} — what is
        approved on those days right now (one read)."""
        pairs = {(e, d) for e, d in pairs if e and d}
        out = {}
        if not pairs or 'hr.overtime.request' not in self.env:
            return out
        for r in self.env['hr.overtime.request'].sudo().search([
                ('employee_id', 'in', list({e for e, _d in pairs})),
                ('date', 'in', list({d for _e, d in pairs})),
                ('state', '=', 'approved')], order='id'):
            key = (r.employee_id.id, r.date)
            if key in pairs:
                out.setdefault(key, []).append(r.id)
        return out

    def _note_created(self, attendances, keys=TRACKED):
        """Lines for clock records this import created."""
        Line = self.env['pb.attendance.import.line'].sudo()
        cache = {}
        day_of = {a.id: a._pb_local_day(cache) for a in attendances}
        ot = self._approved_ot({(a.employee_id.id, day_of[a.id]) for a in attendances}) \
            if self else {}
        vals = []
        for batch in self:
            for att in attendances:
                vals.append({
                    'batch_id': batch.id, 'attendance_id': att.id,
                    'employee_id': att.employee_id.id, 'action': 'created',
                    'day': day_of[att.id],
                    'after_vals': dump_vals(att, keys),
                    'source_after': att.pb_entry_source or False,
                    'ot_before': json.dumps(ot.get((att.employee_id.id, day_of[att.id]), [])),
                })
        if vals:
            Line.create(vals)
        if self and attendances:
            todo = attendances.filtered(lambda a: a.pb_import_batch_id != self[-1])
            if todo:
                todo.sudo().write({'pb_import_batch_id': self[-1].id})

    def _note_changed(self, attendance, before, keys=TRACKED):
        """A clock record this import changed. `before` = its values before
        the change ({field: value}). A second change by the same import keeps
        the first `before` and refreshes the values it left."""
        Line = self.env['pb.attendance.import.line'].sudo()
        after = dump_vals(attendance, keys)
        for batch in self:
            line = Line.search([('batch_id', '=', batch.id),
                                ('attendance_id', '=', attendance.id)], limit=1)
            if line:
                line.write({'after_vals': after,
                            'source_after': attendance.pb_entry_source or False})
                continue
            day = attendance._pb_local_day({})
            ot = self._approved_ot({(attendance.employee_id.id, day)})
            was = {k: _plain(before.get(k)) for k in keys}
            # fix round 2 (F1): the import the record belonged to before —
            # an undo gives it back that link too (not yet moved: it is
            # written below)
            was['pb_import_batch_id'] = attendance.pb_import_batch_id.id or False
            Line.create({
                'batch_id': batch.id, 'attendance_id': attendance.id,
                'employee_id': attendance.employee_id.id, 'action': 'changed',
                'day': day,
                'before_vals': json.dumps(was, sort_keys=True),
                'after_vals': after,
                'source_after': attendance.pb_entry_source or False,
                'ot_before': json.dumps(ot.get((attendance.employee_id.id, day), [])),
            })
        if self:
            attendance.sudo().write({'pb_import_batch_id': self[-1].id})

    #: tables whose link to a clock record an undo puts back itself, or that
    #: the platform works out again (never copied back blindly)
    _RELINK_SKIP = ('hr_employee', 'pb_clock_punch')

    def _links_to(self, att_id):
        """{"table.column": [ids]} of the rows that point at this clock record
        and would lose the link when it is deleted (ON DELETE SET NULL)."""
        cr = self.env.cr
        cr.execute("""
            SELECT c.conrelid::regclass::text, a.attname
              FROM pg_constraint c
              JOIN pg_attribute a ON a.attrelid = c.conrelid AND a.attnum = ANY(c.conkey)
             WHERE c.contype = 'f' AND c.confrelid = 'hr_attendance'::regclass
               AND c.confdeltype = 'n'""")
        out = {}
        for table, column in cr.fetchall():
            table = table.strip('"')
            if table in self._RELINK_SKIP:
                continue
            cr.execute(SQL("SELECT id FROM %s WHERE %s = %s",
                           SQL.identifier(table), SQL.identifier(column), att_id))
            ids = [r[0] for r in cr.fetchall()]
            if ids:
                out['%s.%s' % (table, column)] = ids
        return out

    def _note_deleted(self, attendance):
        """FIX ROUND 1 (A1): the import's pairing is about to DELETE this clock
        record (a stray tap joined another day; a machine record no punch
        supports any more). Keep the whole stored row and what points at it,
        so an undo puts it back exactly — same id, same values, same links.
        Call BEFORE the delete, inside the same savepoint."""
        attendance.ensure_one()
        if not self:
            return
        Line = self.env['pb.attendance.import.line'].sudo()
        attendance.flush_recordset()
        self.env.cr.execute(
            "SELECT row_to_json(a)::text FROM hr_attendance a WHERE a.id = %s",
            [attendance.id])
        hit = self.env.cr.fetchone()
        if not hit:
            return
        row_json = hit[0]
        links = json.dumps(self._links_to(attendance.id), sort_keys=True)
        day = attendance._pb_local_day({})
        ot = self._approved_ot({(attendance.employee_id.id, day)})
        for batch in self:
            line = Line.search([('batch_id', '=', batch.id),
                                ('attendance_id', '=', attendance.id)], limit=1)
            if line and line.action == 'created':
                # made and removed by the same import: nothing to undo
                line.unlink()
                continue
            vals = {'action': 'deleted', 'old_id': attendance.id,
                    'row_json': row_json, 'links_json': links}
            if line:
                # changed first, then removed: put back as it was BEFORE the
                # import (the row, then its values before the change)
                line.write(vals)
                continue
            Line.create(dict(vals, batch_id=batch.id, employee_id=attendance.employee_id.id,
                             day=day, attendance_id=attendance.id,
                             ot_before=json.dumps(ot.get((attendance.employee_id.id, day), []))))

    # ------------------------------------------------------------ who / which
    def _is_latest(self):
        """The newest import of its company that added something."""
        self.ensure_one()
        latest = self.sudo().search([('company_id', '=', self.company_id.id),
                                     ('rows_added', '>', 0)], limit=1)
        return latest == self

    @api.model
    def _latest_ids(self, company_ids):
        """{company_id: batch id} of each company's latest import."""
        out = {}
        for cid in company_ids:
            latest = self.sudo().search([('company_id', '=', cid),
                                         ('rows_added', '>', 0)], limit=1)
            if latest:
                out[cid] = latest.id
        return out

    def _refusal(self):
        """One plain sentence when this undo may not run, else ''."""
        self.ensure_one()
        # who is asking comes from THIS environment; the import is read sudo
        # (a person without the right must get the sentence, not an error)
        if self.env.su:
            return _("An import can only be undone by a person who is signed in.")
        batch = self.sudo()
        flow = self.env['pb.attendance.flow']
        companies = self.env.user.company_ids
        people = batch.line_ids.employee_id.company_id
        if (not flow._is_officer() or batch.company_id not in companies
                or any(c not in companies for c in people)):
            return _("Only attendance, HR or payroll officers of this company "
                     "can undo an import.")
        if batch.state == 'undone':
            return _("This import was already undone.")
        if not batch._is_latest():
            return _("Only the latest import can be undone.")
        touched = batch._touched()
        paid = batch._pay_days(touched, PAY_DONE)
        if paid:
            # FIX ROUND 1 (B1): pay already confirmed, approved or paid
            return _("Pay for %(days)s is already confirmed or paid. "
                     "This import cannot be undone here.",
                     days=batch._days_words(sorted(paid)))
        locked = batch._locked_days(touched)
        if locked:
            sent = batch._pay_days(touched, None, only_days=set(locked))
            if sent:
                return _("This import cannot be undone: %(days)s is sent to payroll. "
                         "Reopen it on the Close screen first.",
                         days=batch._days_words(sorted(sent)))
            return _("This import cannot be undone: %(days)s is closed. "
                     "Reopen it on the Close screen first.",
                     days=batch._days_words(locked))
        return ''

    def _touched(self):
        """{(company id, employee id or False, day)} — every day this import
        (and its pairing) touched: added, changed, removed, before and after."""
        self.ensure_one()
        out = set()
        Att = self.env['hr.attendance']
        for line in self.sudo().line_ids:
            emp = line.employee_id
            if not emp:
                continue
            cid = emp.company_id.id
            if line.day:
                out.add((cid, emp.id, line.day))
            att = line.attendance_id
            if att:
                day = att._pb_local_day({})
                if day:
                    out.add((cid, emp.id, day))
            for text in (line.before_vals, line.row_json):
                if not text:
                    continue
                before = load_vals(Att, text)
                if before.get('check_in'):
                    out.add((cid, emp.id, Att._pb_local_day_of(emp, before['check_in'], {})))
        for cid, emp_id, day in self._extra_touched():
            out.add((cid, emp_id or False, day))
        return {t for t in out if t[2]}

    def _extra_touched(self):
        """(company id, employee id or False, day) another module's part
        touched (pb_clock: the file's punches). Extend."""
        return []

    def _locked_days(self, touched=None):
        """The days this import touched that are closed for payroll."""
        self.ensure_one()
        if 'pb.wf.lock' not in self.env:
            return []
        touched = self._touched() if touched is None else touched
        if not touched:
            return []
        Lock = self.env['pb.wf.lock'].sudo()
        hit = Lock._locked_pairs([c for c, _e, _d in touched], [d for _c, _e, d in touched])
        return sorted({d for (_c, d) in hit})

    def _pay_slips(self, touched):
        """{(employee id, day): payslips} — payslips (not rejected) that cover
        a day this import touched, for the person it touched."""
        out = {}
        if 'hr.payslip' not in self.env:
            return out
        pairs = {(e, d) for _c, e, d in touched if e}
        if not pairs:
            return out
        Slip = self.env['hr.payslip'].sudo()
        days = [d for _e, d in pairs]
        slips = Slip.search([('employee_id', 'in', list({e for e, _d in pairs})),
                             ('date_from', '<=', max(days)), ('date_to', '>=', min(days)),
                             ('state', '!=', 'cancel')])
        for s in slips:
            for e, d in pairs:
                if s.employee_id.id == e and s.date_from <= d <= s.date_to:
                    out.setdefault((e, d), Slip.browse())
                    out[(e, d)] |= s
        return out

    def _pay_days(self, touched, states, only_days=None):
        """The touched days a payslip in `states` (None: any not rejected)
        covers, optionally only among `only_days`."""
        days = set()
        for (_e, d), slips in self._pay_slips(touched).items():
            if only_days is not None and d not in only_days:
                continue
            if states is None or any(s.state in states for s in slips):
                days.add(d)
        return days

    def _pay_months(self, touched):
        """First days of the months of DRAFT payslips that cover a touched day
        AND were worked out from clock hours: their pay must be worked out
        again after the undo (B1). FIX ROUND 2 (F6): a draft never computed,
        or computed without clock hours, needs nothing — the clock-hours stamp
        says which (the path strip's "to calculate again" reads the same);
        without that stamp, a draft that has computed lines."""
        months = set()
        for _key, slips in self._pay_slips(touched).items():
            for s in slips:
                if s.state == 'draft' and self._slip_computed(s):
                    months.add(s.date_from.replace(day=1))
        return sorted(m.isoformat() for m in months)

    @staticmethod
    def _slip_computed(slip):
        if 'pb_clock_stamp' in slip._fields:
            return bool(slip.pb_clock_stamp)
        return bool('line_ids' in slip._fields and slip.line_ids)

    def _days_words(self, days):
        flow = self.env['pb.attendance.flow']
        shown = ', '.join(flow._day_label(d) for d in days[:3])
        if len(days) > 3:
            shown = _("%(days)s and %(n)s more days", days=shown, n=len(days) - 3)
        return shown

    # ------------------------------------------------------------ the plan
    def _undo_plan(self):
        """What an undo would do, without doing it.

        {'remove': hr.attendance, 'restore': [(line, record)], 'changed_since': n,
         'hanging': n, 'gone': n, 'extra': {...}}"""
        self.ensure_one()
        Att = self.env['hr.attendance'].sudo()
        lines = self.sudo().line_ids
        remove = Att.browse()
        restore = []
        changed_since = hanging = 0
        dead = lines.filtered(lambda l: l.action == 'deleted')
        others = lines - dead
        live = others.filtered(lambda l: l.attendance_id)
        # C7: a record someone deleted after the import stays deleted (told)
        gone = len(others) - len(live)
        # what hangs on the records, in a few batched reads
        hang_ids = self._hanging_ids(live)
        for line in live:
            att = line.attendance_id
            if line._edited_since():
                changed_since += 1
                continue
            if att.id in hang_ids:
                hanging += 1
                continue
            if line.action == 'created':
                remove |= att
            else:
                restore.append((line, att))
        # A1: records the import's pairing deleted come back (same id)
        revive = [line for line in dead
                  if line.old_id and line.row_json and not Att.browse(line.old_id).exists()]
        plan = {'remove': remove, 'restore': restore, 'revive': revive,
                'changed_since': changed_since, 'hanging': hanging, 'gone': gone,
                'kept_ids': set(live.attendance_id.ids) - set(remove.ids)
                - {a.id for _l, a in restore},
                'pay_months': self._pay_months(self._touched())}
        plan['blocked'] = self._revive_blocked(plan)
        plan['extra'] = self._undo_extra_plan(plan)
        return plan

    @staticmethod
    def _dt(value):
        """A stored datetime ('2026-11-18T01:00:00' or with a space) → naive UTC."""
        if not value:
            return False
        if isinstance(value, datetime):
            return value
        return fields.Datetime.to_datetime(str(value).replace('T', ' ')[:19])

    def _revive_vals(self, line):
        """(check-in, check-out) a deleted record comes back with."""
        row = json.loads(line.row_json or '{}')
        ci, co = self._dt(row.get('check_in')), self._dt(row.get('check_out'))
        if line.before_vals:
            before = json.loads(line.before_vals)
            if 'check_in' in before:
                ci = self._dt(before.get('check_in'))
            if 'check_out' in before:
                co = self._dt(before.get('check_out'))
        return ci, co

    def _revive_blocked(self, plan):
        """One plain sentence naming the day when a record the import (or its
        pairing) deleted cannot be put back — the undo is then REFUSED, never a
        silent loss — else ''. It cannot when another record now covers that
        time, or a fix or an approved week now holds that day."""
        revive = plan['revive']
        if not revive:
            return ''
        Att = self.env['hr.attendance'].sudo()
        restored = {a.id: load_vals(Att, line.before_vals) for line, a in plan['restore']}
        gone_ids = set(plan['remove'].ids)
        far = datetime(9999, 1, 1)
        for line in revive:
            emp = line.employee_id
            ci, co = self._revive_vals(line)
            if not emp.exists() or not ci:
                return self._revive_sentence(line)
            end = co or far
            spans = []
            near = Att.search([('employee_id', '=', emp.id), ('check_in', '<', end),
                               '|', ('check_out', '=', False), ('check_out', '>', ci)])
            near |= Att.browse([i for i in restored if i]).filtered(
                lambda a: a.employee_id == emp)
            for a in near:
                if a.id in gone_ids:
                    continue
                vals = restored.get(a.id) or {}
                a_ci = vals.get('check_in', a.check_in)
                a_co = vals.get('check_out', a.check_out)
                spans.append((a_ci, a_co or far))
            for other in revive:
                if other is not line and other.employee_id == emp:
                    o_ci, o_co = self._revive_vals(other)
                    spans.append((o_ci, o_co or far))
            if any(s < end and ci < e for s, e in spans if s):
                return self._revive_sentence(line)
            day = line.day
            if day and 'hr.attendance.correction' in self.env and self.env[
                    'hr.attendance.correction'].sudo().search_count([
                        ('employee_id', '=', emp.id), ('date', '=', day),
                        ('state', '!=', 'refused'),
                        ('create_date', '>=', self.create_date)], limit=1):
                return self._revive_sentence(line)
            if day and 'pb.timesheet.freeze' in self.env and self.env[
                    'pb.timesheet.freeze'].sudo().frozen_map([(emp.id, day)]):
                return self._revive_sentence(line)
        return ''

    def _revive_sentence(self, line):
        flow = self.env['pb.attendance.flow']
        return _("This import cannot be undone: the clock record of %(name)s on "
                 "%(day)s cannot be put back, because that day has changed since.",
                 name=line.employee_id.name or _("a person"),
                 day=flow._day_label(line.day) if line.day else '')

    def _hanging_ids(self, lines):
        """Ids of the records something else depends on: a fix (a correction
        that is not refused or taken back), overtime approved on that day
        AFTER the import (C4: overtime approved before it does not depend on
        the imported record), a week sent for timesheet approval, the shift
        calculation."""
        atts = lines.attendance_id
        if not atts:
            return set()
        out = set()
        Att = atts.sudo()
        if 'pb_policy_roster_id' in Att._fields:
            out |= set(Att.filtered('pb_policy_roster_id').ids)
        Corr = self.env['hr.attendance.correction'].sudo()
        mine = set(atts.ids)
        for c in Corr.search(['|', ('attendance_id', 'in', atts.ids),
                              ('fix_attendance_id', 'in', atts.ids),
                              ('state', '!=', 'refused')]):
            if c.fix_undone:
                continue
            out |= {a.id for a in (c.attendance_id | c.fix_attendance_id) if a.id in mine}
        cache = {}
        day_of = {a.id: a._pb_local_day(cache) for a in Att}
        pairs = {(a.employee_id.id, day_of[a.id]) for a in Att if day_of[a.id]}
        if pairs:
            approved = self._approved_ot(pairs)
            before = {}
            for line in lines:
                if line.ot_before is not False and line.ot_before is not None:
                    try:
                        before[line.attendance_id.id] = set(json.loads(line.ot_before))
                    except (ValueError, TypeError):
                        pass
            frozen = {}
            if 'pb.timesheet.freeze' in self.env:
                frozen = self.env['pb.timesheet.freeze'].sudo().frozen_map(list(pairs))
            for a in Att:
                key = (a.employee_id.id, day_of[a.id])
                now = set(approved.get(key, []))
                # an import recorded before this rule existed: any approved
                # overtime on the day counts, as before
                since = now - before[a.id] if a.id in before else now
                if since or key in frozen:
                    out.add(a.id)
        return out

    def _undo_extra_plan(self, plan):
        """Another module's part of the undo plan (pb_clock: punches).
        Return a dict; it travels as plan['extra']."""
        return {}

    def _undo_extra_apply(self, plan):
        """Take another module's part back. Runs AFTER the clock records."""
        return None

    def _num(self, n):
        """A count in the reader's own number style ("1,240" / "1.240")."""
        try:
            return format_decimal(n, locale=self.env['pb.attendance.flow']._babel())
        except Exception:   # noqa: BLE001
            return str(n)

    def _plan_counts(self, plan):
        """The plan as plain numbers. Stored on an undone import so its
        sentence is written again in each reader's own language."""
        counts = {'remove': len(plan['remove']),
                  # records changed AND records the pairing removed both come
                  # back "as they were"
                  'restore': len(plan['restore']) + len(plan.get('revive') or []),
                  'changed_since': plan['changed_since'], 'hanging': plan['hanging'],
                  'gone': plan.get('gone', 0),
                  'pay_months': list(plan.get('pay_months') or [])}
        counts.update(self._extra_plan_counts(plan))
        return counts

    def _months_words(self, months):
        """['2026-11-01', '2026-12-01'] → "Nov and Dec" (the year when it is
        not this year), in the reader's language."""
        flow = self.env['pb.attendance.flow']
        this_year = fields.Date.context_today(self).year
        # "Dec" in English; the full name where the short one is not a word
        # (Vietnamese "thg 12" → "tháng 12")
        short = (self.env.lang or 'en_US').startswith('en')
        words = []
        for iso in months:
            d = fields.Date.to_date(iso)
            pattern = ('MMM' if short else 'MMMM') + ('' if d.year == this_year else ' y')
            try:
                words.append(babel_format_date(d, pattern, locale=flow._babel()))
            except Exception:   # noqa: BLE001
                words.append(d.strftime('%b' if d.year == this_year else '%b %Y'))
        if len(words) <= 1:
            return ''.join(words)
        return _("%(first)s and %(last)s", first=', '.join(words[:-1]), last=words[-1])

    def _extra_plan_counts(self, plan):
        """Another module's numbers (pb_clock: punches removed / kept)."""
        return {}

    def _plan_lines(self, plan, done=False):
        """The plan (or what was done) in plain sentences, exact counts."""
        return self._count_lines(self._plan_counts(plan), done)

    def _count_lines(self, counts, done=False):
        """Sentences from `_plan_counts` numbers (a plan, or a stored undo)."""
        n_rm, n_rs = counts.get('remove', 0), counts.get('restore', 0)
        plan = {'changed_since': counts.get('changed_since', 0),
                'hanging': counts.get('hanging', 0)}
        n_kept = plan['changed_since'] + plan['hanging']
        out = []
        if done:
            if n_rm:
                out.append(_("Removed 1 clock record.") if n_rm == 1
                           else _("Removed %s clock records.", self._num(n_rm)))
            if n_rs:
                out.append(_("Put 1 back as it was.") if n_rs == 1
                           else _("Put %s back as they were.", self._num(n_rs)))
        else:
            if n_rm:
                out.append(_("Removes 1 clock record.") if n_rm == 1
                           else _("Removes %s clock records.", self._num(n_rm)))
            if n_rs:
                out.append(_("Puts 1 back as it was.") if n_rs == 1
                           else _("Puts %s back as they were.", self._num(n_rs)))
        out += self._extra_count_lines(counts, done)
        if plan['changed_since']:
            n = plan['changed_since']
            out.append(_("Leaves 1 as it is: someone changed it after the import.") if n == 1
                       else _("Leaves %s as they are: someone changed them after the import.", n))
        if plan['hanging']:
            n = plan['hanging']
            out.append(_("Leaves 1 as it is: a fix, approved overtime or an approved week depends on it.")
                       if n == 1 else
                       _("Leaves %s as they are: a fix, approved overtime or an approved week depends on them.", n))
        if counts.get('gone'):
            n = counts['gone']
            out.append(_("1 was deleted since and stays deleted.") if n == 1
                       else _("%s were deleted since and stay deleted.", self._num(n)))
        if counts.get('pay_months'):
            out.append(_("Pay for %s must be calculated again.",
                         self._months_words(counts['pay_months'])))
        return out, n_kept

    def _extra_count_lines(self, counts, done=False):
        return []

    def _undo_note_words(self):
        """What the undo did, in the READER's language (falls back to the
        sentence saved at the time, for an undo recorded without numbers)."""
        self.ensure_one()
        if self.undo_counts:
            try:
                return ' '.join(self._count_lines(json.loads(self.undo_counts), True)[0])
            except (ValueError, TypeError):
                pass
        return self.undo_note or ''

    def _plan_empty(self, plan):
        return (not plan['remove'] and not plan['restore'] and not plan.get('revive')
                and not self._extra_has_work(plan))

    def _revive(self, line):
        """Put back a clock record the import's pairing deleted: the stored row
        under its OWN id (so pay fingerprints, links and history match), the
        links that pointed at it, then its values before the import changed
        it (if it did), then let the platform work out what follows from it
        (overtime lines, the person's last record)."""
        Att = self.env['hr.attendance'].sudo()
        cr = self.env.cr
        self.env.flush_all()
        cr.execute("""INSERT INTO hr_attendance
                      SELECT * FROM json_populate_record(NULL::hr_attendance, %s::json)""",
                   [line.row_json])
        for key, ids in json.loads(line.links_json or '{}').items():
            table, column = key.split('.', 1)
            cr.execute(SQL("UPDATE %s SET %s = %s WHERE id = ANY(%s) AND %s IS NULL",
                           SQL.identifier(table), SQL.identifier(column), line.old_id,
                           list(ids), SQL.identifier(column)))
        self.env.invalidate_all()
        att = Att.browse(line.old_id)
        stored = [name for name, f in Att._fields.items() if f.store and name != 'id']
        att.modified(stored, create=True)
        line.attendance_id = att.id
        if line.before_vals:
            att.write(load_vals(Att, line.before_vals))
        else:
            att._update_overtime()
        return att

    def _extra_has_work(self, plan):
        return False

    #: the overtime figures the platform stores on a clock record
    _OT_FIELDS = ('overtime_hours', 'validated_overtime_hours', 'overtime_status',
                  'expected_hours')

    def _settle_overtime(self, atts):
        """FIX ROUND 2 (F1): the platform works a record's overtime figures
        out BEFORE it removes the overtime lines of a record that is open
        again (no check-out), so a record put back open would keep the
        closed day's overtime. Work them out again from the lines as they
        are now, so the record reads exactly as before the import."""
        if not atts:
            return
        self.env.flush_all()
        for name in self._OT_FIELDS:
            field = atts._fields.get(name)
            if field is not None and field.store and field.compute:
                self.env.add_to_compute(field, atts)
        self.env.flush_all()

    # ------------------------------------------------------------ doors
    def undo_preview(self):
        """{ok, refusal, lines} — what Undo would do, in plain numbers. A READ."""
        self.ensure_one()
        refusal = self._refusal()
        if refusal:
            return {'ok': False, 'refusal': refusal, 'lines': []}
        batch = self.sudo()
        plan = batch._undo_plan()
        if plan.get('blocked'):
            return {'ok': False, 'refusal': plan['blocked'], 'lines': []}
        if batch._plan_empty(plan):
            return {'ok': False, 'lines': [], 'refusal': _(
                "There is nothing left to undo: every record of this import "
                "was changed or removed since.")}
        lines, _kept = batch._plan_lines(plan)
        return {'ok': True, 'refusal': '', 'lines': lines}

    def action_undo(self):
        """Take the import back — all or nothing. Returns {message, lines}.
        `self` carries the REAL user's environment (the refusals read it);
        the work itself runs sudo after them."""
        self.ensure_one()
        # one undo at a time per import: a second click waits here, then
        # finds the import already undone
        self.env.cr.execute(
            'SELECT id FROM pb_attendance_import_batch WHERE id = %s FOR UPDATE',
            [self.id])
        self.invalidate_recordset(['state'])
        refusal = self._refusal()
        if refusal:
            raise UserError(refusal)
        who = self.env.user
        self = self.sudo()
        plan = self._undo_plan()
        if plan.get('blocked'):
            raise UserError(plan['blocked'])
        if self._plan_empty(plan):
            raise UserError(_(
                "There is nothing left to undo: every record of this import "
                "was changed or removed since."))
        Att = self.env['hr.attendance'].sudo()
        try:
            # fix round 2 (F1): one savepoint, so a refusal found while
            # applying leaves nothing changed even inside a larger transaction
            with self.env.cr.savepoint():
                # remove first: a removed record frees the time a restored one
                # may need again (one open record per person is a platform rule)
                if plan['remove']:
                    plan['remove'].unlink()
                for line in plan['revive']:
                    self._revive(line)
                for line, att in plan['restore']:
                    att.write(load_vals(Att, line.before_vals))
                self._settle_overtime(Att.browse(
                    [a.id for _l, a in plan['restore']]
                    + [line.old_id for line in plan['revive']]).exists())
                self._undo_extra_apply(plan)
        except UndoRefused:
            raise
        except (UserError, ValidationError) as exc:
            # the whole undo rolls back with this error: nothing was changed
            raise UserError(_("This import cannot be undone: %s",
                              str(exc.args[0] if exc.args else exc))) from exc
        counts = self._plan_counts(plan)
        lines, _kept = self._count_lines(counts, done=True)
        note = ' '.join(lines)
        self.write({'state': 'undone', 'undone_by_id': who.id,
                    'undone_at': fields.Datetime.now(),
                    'undo_note': note[:250],
                    'undo_counts': json.dumps(counts)})
        self.message_post(body=_("Import undone by %(who)s. %(what)s",
                                 who=who.name, what=note))
        return {'message': _("Import undone."), 'lines': lines}

    # ------------------------------------------------------------ the list
    def _when_words(self, dt_utc):
        """'Mon 21 Dec, 09:12 AM' in the reader's own zone (the year only when
        it is not this year)."""
        if not dt_utc:
            return ''
        try:
            tz = pytz.timezone(self.env.user.tz or 'UTC')
        except pytz.UnknownTimeZoneError:
            tz = pytz.UTC
        local = pytz.UTC.localize(dt_utc).astimezone(tz)
        flow = self.env['pb.attendance.flow']
        today = fields.Date.context_today(self)
        if local.year != today.year:
            try:
                day = babel_format_date(local.date(), 'EEE d MMM y', locale=flow._babel())
            except Exception:   # noqa: BLE001
                day = flow._day_label(local.date())
        else:
            day = flow._day_label(local.date())
        return '%s, %s' % (day, clock_label(local.hour * 60 + local.minute))

    def _card(self, latest_ids, officer):
        self.ensure_one()
        lines = self.sudo().line_ids
        n_changed = len(lines.filtered(lambda l: l.action == 'changed'))
        n_created = len(lines.filtered(lambda l: l.action == 'created'))
        flow = self.env['pb.attendance.flow']
        days = ''
        if self.date_from:
            days = flow._day_label(self.date_from)
            if self.date_to and self.date_to != self.date_from:
                days = '%s – %s' % (days, flow._day_label(self.date_to))
        latest = latest_ids.get(self.company_id.id) == self.id
        return {
            'id': self.id,
            'file': self.filename or _("File without a name"),
            'mode': self.mode,
            'who': self.user_id.name or '',
            'when': self._when_words(self.create_date),
            'company': self.company_id.name or '',
            'days': days,
            'added': self.rows_added,
            'created': n_created,
            'changed': n_changed,
            'skipped': self.rows_skipped,
            'total': self.rows_total,
            'state': self.state,
            'undone_by': self.undone_by_id.name or '',
            'undone_when': self._when_words(self.undone_at),
            'undo_note': self._undo_note_words() if self.state == 'undone' else '',
            'latest': latest,
            'can_undo': bool(officer and latest and self.state == 'done'),
        }


class PbAttendanceImportLine(models.Model):
    _name = 'pb.attendance.import.line'
    _description = 'Clock record an import touched'
    _order = 'id'

    batch_id = fields.Many2one('pb.attendance.import.batch', required=True,
                               ondelete='cascade', index=True, readonly=True)
    attendance_id = fields.Many2one('hr.attendance', string='Clock record',
                                    ondelete='set null', index=True, readonly=True)
    employee_id = fields.Many2one('hr.employee', readonly=True, index=True)
    day = fields.Date(readonly=True)
    action = fields.Selection([('created', 'Added'), ('changed', 'Changed'),
                               ('deleted', 'Removed')],
                              required=True, readonly=True)
    before_vals = fields.Text(readonly=True)
    after_vals = fields.Text(readonly=True)
    source_after = fields.Char(readonly=True)
    # FIX ROUND 1 (A1): a clock record the import's pairing DELETED — the
    # whole stored row (put back under the same id) and what pointed at it
    old_id = fields.Integer(readonly=True, index=True)
    row_json = fields.Text(readonly=True)
    links_json = fields.Text(readonly=True)
    # FIX ROUND 1 (C4): the approved overtime on this person's day when the
    # import touched it; only overtime approved AFTER the import blocks undo
    ot_before = fields.Char(readonly=True)

    def _edited_since(self):
        """True when the record is no longer as the import left it."""
        self.ensure_one()
        att = self.attendance_id
        if not att:
            return True
        if att.employee_id != self.employee_id:
            return True
        if (att.pb_entry_source or False) != (self.source_after or False):
            return True
        after = json.loads(self.after_vals or '{}')
        for k, v in after.items():
            if k in att._fields and (_plain(att[k]) or False) != (v or False):
                return True
        return False


class HrAttendance(models.Model):
    _inherit = 'hr.attendance'

    pb_import_batch_id = fields.Many2one(
        'pb.attendance.import.batch', string='Import', readonly=True, copy=False,
        index=True, ondelete='set null',
        help='The last import that added or changed this clock record.')
