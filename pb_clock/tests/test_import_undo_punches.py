# -*- coding: utf-8 -*-
"""TIMESHEETS stage 5 — undoing a punch file.

A punch file adds punches; pairing turns them into clock records and notes on
the same import what it CREATED and what it CHANGED (with the values before).
Undo removes the records it created, puts the changed ones back, deletes the
file's punches and pairs the people again.
"""
import base64
from datetime import date, datetime, timedelta

import pytz

from odoo.exceptions import UserError
from odoo.tests import tagged

from .common import ClockCase


def b64(text):
    return base64.b64encode(text.encode('utf-8')).decode()


def attlog(*rows):
    return ''.join('     %s\t%s\t%s\t1\t0\t0\n' % r for r in rows)


@tagged('post_install', '-at_install', 'pb_clock')
class TestImportUndoPunches(ClockCase):
    maxDiff = None

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        groups = [cls.env.ref('base.group_user').id,
                  cls.env.ref('hr_attendance.group_hr_attendance_officer').id]
        cls.officer = cls.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'clk_s5_officer', 'login': 'clk_s5_officer',
            'group_ids': [(6, 0, groups)],
            'company_id': cls.company.id, 'company_ids': [(6, 0, [cls.company.id])]})

    def _flow(self):
        return self.env['pb.attendance.flow'].with_user(self.officer).with_company(self.company)

    def _upload(self, text, name):
        res = self._flow().import_commit(b64(text), name, {}, 'punches')
        self.Pairing.with_user(self.officer).with_company(self.company).run(
            company_ids=[self.company.id], now=self.now)
        return res

    def test_01_mixed_created_and_changed(self):
        first = self._upload(attlog(('885', '2026-11-03 07:11:02', '0'),
                                    ('885', '2026-11-03 16:31:40', '1')),
                             'TEST-0001_first_attlog.dat')
        day = self.device_atts(self.e885)
        self.assertEqual(len(day), 1)
        before_out = day.check_out
        b1 = self.env['pb.attendance.import.batch'].sudo().browse(first['batch_id'])
        self.assertEqual(b1.mode, 'punches')
        self.assertEqual((b1.rows_added, b1.line_ids.mapped('action')), (2, ['created']))

        # the second file: a later clock-out for 885 (changes that day) and a
        # new day for 227 (creates one)
        second = self._upload(attlog(('885', '2026-11-03 18:05:00', '1'),
                                     ('227', '2026-11-04 07:00:00', '0'),
                                     ('227', '2026-11-04 16:00:00', '1')),
                              'TEST-0001_second_attlog.dat')
        b2 = self.env['pb.attendance.import.batch'].sudo().browse(second['batch_id'])
        self.assertEqual(sorted(b2.line_ids.mapped('action')), ['changed', 'created'])
        self.assertNotEqual(self.device_atts(self.e885).check_out, before_out)
        self.assertEqual(len(self.device_atts(self.e227)), 1)

        pv = self._flow().import_undo_preview(b2.id)
        self.assertTrue(pv['ok'], pv)
        self.assertEqual(pv['lines'], ["Removes 1 clock record.", "Puts 1 back as it was.",
                                       "Removes 3 punches."])
        # the first file is no longer the latest
        self.assertEqual(self._flow().import_undo_preview(b1.id)['refusal'],
                         "Only the latest import can be undone.")

        self._flow().import_undo(b2.id)
        self.assertEqual(self.device_atts(self.e885).check_out, before_out,
                         "the changed day is back as it was")
        self.assertFalse(self.device_atts(self.e227), "the created day is gone")
        self.assertFalse(self.Punch.sudo().search([('import_batch_id', '=', b2.id)]))
        self.assertEqual(self.Punch.sudo().search_count([('import_batch_id', '=', b1.id)]), 2,
                         "the first file's punches stay")
        self.assertEqual(b2.state, 'undone')
        self.assertEqual(b1.state, 'done')
        with self.assertRaisesRegex(UserError, "already undone"):
            self._flow().import_undo(b2.id)

    # ------------------------------------------------ fix round 1 (A1)
    def _snapshot(self, emps):
        """Everything pay and the screens read for these people over
        Mon 9 – Sun 15 Nov: clock records (ids, times, worked hours, overtime,
        source, import), built-in overtime lines, overtime requests, the
        Exceptions rows, the clock pay facts and fingerprint, punch states."""
        Att = self.env['hr.attendance'].sudo()
        first, last = date(2026, 11, 9), date(2026, 11, 15)
        atts = Att.search([('employee_id', 'in', emps.ids)], order='id')
        snap = {
            'atts': [(a.id, a.employee_id.id, str(a.check_in), str(a.check_out),
                      round(a.worked_hours, 4), round(a.overtime_hours or 0.0, 4),
                      a.pb_entry_source, a.pb_import_batch_id.id,
                      bool(a.pb_clock_auto_closed)) for a in atts],
            'ot_lines': sorted(
                (o.employee_id.id, str(o.date), round(o.duration, 4), o.status)
                for o in self.env['hr.attendance.overtime.line'].sudo().search(
                    [('employee_id', 'in', emps.ids)])),
            'ot_requests': sorted(
                (r.id, r.state, r.actual_hours, r.approved_hours)
                for r in self.env['hr.overtime.request'].sudo().search(
                    [('employee_id', 'in', emps.ids)])),
            'exceptions': sorted(repr(sorted((k, str(v)) for k, v in r.items()))
                                 for r in self.env['pb.attendance.exception.engine']
                                 ._get_exceptions(emps, first, last)),
            'punches': [(p.id, p.state, p.attendance_id.id, str(p.work_day), p.note or '')
                        for p in self.Punch.sudo().search(
                            [('employee_id', 'in', emps.ids)], order='id')],
        }
        if 'pb.clock.payroll' in self.env:
            Pay = self.env['pb.clock.payroll']
            snap['pay'] = repr(Pay.facts_many(emps, first, last, live=True))
            snap['stamp'] = [Pay.signature(e, first, last) for e in emps]
        return snap

    def _stray_tap_case(self):
        """The checker's case: file A (machine data, Wed 11 Nov 08:00–17:00);
        a machine record no punch supports (Thu 12 Nov); then file B — one
        stray tap Tue 10 Nov 20:00 plus Fri 13 Nov 08:00 / 17:00. Pairing joins
        the stray tap to Wednesday (within the 21-hour day), deletes Wednesday's
        and Thursday's records and makes a Tuesday-evening one."""
        a = self._upload(attlog(('885', '2026-11-11 08:00:00', '0'),
                                ('885', '2026-11-11 17:00:00', '1')),
                         'TEST-0001_A_attlog.dat')
        thu_in = self.tz.localize(datetime(2026, 11, 12, 8, 0)).astimezone(
            pytz.UTC).replace(tzinfo=None)
        self.Att.sudo().create({'employee_id': self.e885.id, 'pb_entry_source': 'device',
                                'check_in': thu_in, 'check_out': thu_in + timedelta(hours=9)})
        before = self._snapshot(self.e885)
        wed = self.device_atts(self.e885)[0]
        b = self._upload(attlog(('885', '2026-11-10 20:00:00', '0'),
                                ('885', '2026-11-13 08:00:00', '0'),
                                ('885', '2026-11-13 17:00:00', '1')),
                         'TEST-0001_B_attlog.dat')
        self.assertFalse(wed.exists(), "pairing deleted Wednesday's record")
        batch = self.env['pb.attendance.import.batch'].sudo().browse(b['batch_id'])
        self.assertEqual(sorted(batch.line_ids.mapped('action')),
                         ['created', 'created', 'deleted', 'deleted'],
                         "the deletions are on file B's record")
        return a, b, batch, before, wed.id

    def test_03_stray_tap_undo_is_exact(self):
        """Without a hand fix: after the undo everything pay and the screens
        read is identical to before file B — Wednesday comes back under its
        own id."""
        _a, b, batch, before, wed_id = self._stray_tap_case()
        pv = self._flow().import_undo_preview(batch.id)
        self.assertTrue(pv['ok'], pv)
        self.assertEqual(pv['lines'], ["Removes 2 clock records.",
                                       "Puts 2 back as they were.", "Removes 3 punches."])
        self._flow().import_undo(batch.id)
        self.assertTrue(self.Att.sudo().browse(wed_id).exists(), "same id")
        self.assertEqual(self._snapshot(self.e885), before)

    def test_04_stray_tap_with_a_hand_fix_elsewhere(self):
        """With Friday fixed by hand after file B: Friday stays (told), and
        every other day is exactly as before file B."""
        _a, b, batch, before, wed_id = self._stray_tap_case()
        fri = self.device_atts(self.e885)[-1]
        fri.sudo().write({'check_out': fri.check_out + timedelta(minutes=30)})
        pv = self._flow().import_undo_preview(batch.id)
        self.assertTrue(pv['ok'], pv)
        self.assertEqual(pv['lines'], [
            "Removes 1 clock record.", "Puts 2 back as they were.", "Removes 1 punch.",
            "Keeps 2 punches: clock records that stay use them.",
            "Leaves 1 as it is: someone changed it after the import."])
        self._flow().import_undo(batch.id)
        after = self._snapshot(self.e885)
        fri_id = fri.id
        # Friday is the one record left by design; without it, identical
        drop_fri = lambda rows: [r for r in rows if r[0] != fri_id]  # noqa: E731
        self.assertEqual(drop_fri(after['atts']), before['atts'])
        self.assertEqual([p for p in after['punches'] if p[2] != fri_id], before['punches'])
        self.assertEqual(self.Att.sudo().browse(wed_id).check_in,
                         self.tz.localize(datetime(2026, 11, 11, 8, 0)).astimezone(
                             pytz.UTC).replace(tzinfo=None))

    def test_05_a_deleted_record_that_cannot_come_back_refuses(self):
        """If the time a deleted record held is taken since (someone fixed the
        stray Tuesday record by hand, so it stays), the undo is refused with
        the day named — never a silent loss."""
        _a, b, batch, before, wed_id = self._stray_tap_case()
        tue = self.device_atts(self.e885)[0]
        tue.sudo().write({'check_out': tue.check_out + timedelta(minutes=5)})
        pv = self._flow().import_undo_preview(batch.id)
        self.assertFalse(pv['ok'])
        self.assertIn("cannot be put back", pv['refusal'])
        self.assertIn("CLK Worker 885", pv['refusal'])
        with self.assertRaisesRegex(UserError, "cannot be put back"):
            self._flow().import_undo(batch.id)
        self.assertEqual(batch.state, 'done')
        self.assertTrue(tue.exists())

    # ------------------------------------------------ fix round 2 (F1)
    # Several punch sources reach one person before the pairing job runs.
    # Each case is checked against a CONTROL path in the same database (a
    # savepoint rolled back): only the earlier files imported and paired.
    # After "undo the last file" and one more pairing run, everything pay
    # and the screens read must be the same as on the control path.

    def _file(self, text, name):
        """Upload a punch file WITHOUT running the pairing job."""
        res = self._flow().import_commit(b64(text), name, {}, 'punches')
        return self.env['pb.attendance.import.batch'].sudo().browse(res['batch_id'])

    def _pair(self):
        return self.Pairing.with_user(self.officer).with_company(self.company).run(
            company_ids=[self.company.id], now=self.now)

    def _state(self, emps):
        """What pay and the screens read for these people over Mon 9 – Sun
        15 Nov, with no record ids (the control path makes other ids):
        clock records (times, worked hours, overtime, source, auto-closed,
        the file they belong to), punches, the Exceptions rows and the clock
        pay figures."""
        Att = self.env['hr.attendance'].sudo()
        first, last = date(2026, 11, 9), date(2026, 11, 15)
        self.env.flush_all()
        atts = Att.search([('employee_id', 'in', emps.ids)], order='employee_id, check_in')
        out = {
            'atts': [(a.employee_id.id, str(a.check_in), str(a.check_out),
                      round(a.worked_hours, 4), round(a.overtime_hours or 0.0, 4),
                      a.pb_entry_source, bool(a.pb_clock_auto_closed),
                      a.pb_import_batch_id.filename or '') for a in atts],
            'punches': [(p.user_code, str(p.punch_utc), p.state, str(p.work_day),
                         p.note or '', str(p.attendance_id.check_in) if p.attendance_id else '',
                         p.import_batch_id.filename or '')
                        for p in self.Punch.sudo().search(
                            [('user_code', 'in', ['885', '227', '555'])],
                            order='punch_utc, user_code, id')],
            'exceptions': sorted(
                repr(sorted((k, str(v)) for k, v in r.items()
                            if k == 'employee_id' or not (k == 'id' or k.endswith('_id')
                                                          or k.endswith('_ids'))))
                for r in self.env['pb.attendance.exception.engine']._get_exceptions(
                    emps, first, last)),
        }
        if 'pb.clock.payroll' in self.env:
            out['pay'] = repr(self.env['pb.clock.payroll'].facts_many(
                emps, first, last, live=True))
        return out

    def _control(self, steps, emps):
        """Run `steps` in a savepoint, read the state, roll it all back."""
        sp = self.env.cr.savepoint()
        try:
            steps()
            return self._state(emps)
        finally:
            sp.close(rollback=True)
            self.env.invalidate_all()

    def _loose(self, emps):
        """Punches counted on a clock record that does not exist: the loss."""
        return self.Punch.sudo().search([('employee_id', 'in', emps.ids),
                                         ('state', 'in', ('paired', 'middle')),
                                         ('attendance_id', '=', False)])

    def _undo_last_and_compare(self, before_steps, last_file, emps, control):
        """Both files reach the ledger before ONE pairing run; undo the last
        one; nothing is lost; one more run changes nothing; the state equals
        the control path's."""
        before_steps()
        b = last_file()
        self._pair()
        pv = self._flow().import_undo_preview(b.id)
        self.assertTrue(pv['ok'], pv)
        self._flow().import_undo(b.id)
        self.assertEqual(b.state, 'undone')
        self.assertFalse(self._loose(emps), "no punch is left counted on nothing")
        after = self._state(emps)
        self._pair()
        self.assertEqual(self._state(emps), after, "a later pairing run changes nothing")
        self.assertEqual(after, control)
        return b

    def test_06_two_files_before_pairing_other_days(self):
        """The checker's S5: file A (Mon) and file B (Tue), same person, one
        pairing run, undo B: Monday stays."""
        A = lambda: self._file(attlog(('885', '2026-11-09 08:00:00', '0'),  # noqa: E731
                                      ('885', '2026-11-09 17:00:00', '1')),
                               'TEST-0001_A_attlog.dat')
        B = lambda: self._file(attlog(('885', '2026-11-10 08:00:00', '0'),  # noqa: E731
                                      ('885', '2026-11-10 17:00:00', '1')),
                               'TEST-0001_B_attlog.dat')
        control = self._control(lambda: (A(), self._pair()), self.e885)
        self.assertEqual(len(control['atts']), 1)
        holder = {}
        b = self._undo_last_and_compare(lambda: holder.update(a=A()), B, self.e885, control)
        self.assertEqual(len(self.device_atts(self.e885)), 1, "Monday is still there")
        # B's own bookkeeping holds Tuesday only; A's holds Monday only
        self.assertEqual(len(holder['a'].line_ids), 1)
        self.assertEqual(holder['a'].line_ids.day, date(2026, 11, 9))
        self.assertEqual(b.line_ids.mapped('day'), [date(2026, 11, 10)])

    def test_07_unknown_number_then_a_new_file(self):
        """The checker's S5c: A's punches wait as an unknown number; HR sets
        the person's clock number; file B arrives; one pairing run; undo B."""
        emp = self.env['hr.employee'].create({
            'name': 'CLK Worker 555', 'company_id': self.company.id,
            'tz': 'Asia/Ho_Chi_Minh'})

        def first():
            self._file(attlog(('555', '2026-11-09 08:00:00', '0'),
                              ('555', '2026-11-09 17:00:00', '1')), 'TEST-0001_A_attlog.dat')
            self._pair()
            self.assertEqual(set(self.Punch.sudo().search(
                [('user_code', '=', '555')]).mapped('state')), {'unmatched'})
            emp.pb_clock_code = '555'
        B = lambda: self._file(attlog(('555', '2026-11-10 08:00:00', '0'),  # noqa: E731
                                      ('555', '2026-11-10 17:00:00', '1')),
                               'TEST-0001_B_attlog.dat')
        control = self._control(lambda: (first(), self._pair()), emp)
        self.assertEqual(len(control['atts']), 1)
        self._undo_last_and_compare(first, B, emp, control)

    def test_08_clock_in_and_clock_out_from_two_files(self):
        """The checker's S5d: file A has Wednesday's 08:00 clock-in, file B
        the 17:00 clock-out; one pairing run; undo B: the day goes back to an
        open record from A's clock-in, never lost."""
        A = lambda: self._file(attlog(('885', '2026-11-11 08:00:00', '0')),  # noqa: E731
                               'TEST-0001_A_attlog.dat')
        B = lambda: self._file(attlog(('885', '2026-11-11 17:00:00', '1')),  # noqa: E731
                               'TEST-0001_B_attlog.dat')
        control = self._control(lambda: (A(), self._pair()), self.e885)
        self._undo_last_and_compare(A, B, self.e885, control)
        day = self.device_atts(self.e885)
        self.assertEqual(len(day), 1)
        self.assertFalse(day.check_out, "an open record from A's clock-in")

    def test_09_door_machine_clock_in_and_a_file_clock_out(self):
        """A door machine sent the 08:00 clock-in (no import); a file brings
        the 17:00 clock-out before the job runs; undo the file: the door
        machine's day stays, open."""
        door = lambda: self.punch('885', '2026-11-11 08:00', source='adms')  # noqa: E731
        B = lambda: self._file(attlog(('885', '2026-11-11 17:00:00', '1')),  # noqa: E731
                               'TEST-0001_B_attlog.dat')
        control = self._control(lambda: (door(), self._pair()), self.e885)
        self._undo_last_and_compare(door, B, self.e885, control)
        self.assertEqual(len(self.device_atts(self.e885)), 1)

    def test_10_night_shift_across_midnight(self):
        """A's 22:00 clock-in on Thursday and B's 06:00 clock-out on Friday
        make one night shift; undo B: an open Thursday-night record again."""
        A = lambda: self._file(attlog(('885', '2026-11-12 22:00:00', '0')),  # noqa: E731
                               'TEST-0001_A_attlog.dat')
        B = lambda: self._file(attlog(('885', '2026-11-13 06:00:00', '1')),  # noqa: E731
                               'TEST-0001_B_attlog.dat')
        control = self._control(lambda: (A(), self._pair()), self.e885)
        A()
        b = B()
        self._pair()
        night = self.device_atts(self.e885)
        self.assertEqual(len(night), 1)
        self.assertEqual(self.hours(night), 8.0, "one night shift from both files")
        self._flow().import_undo(b.id)
        self.assertFalse(self._loose(self.e885))
        self._pair()
        self.assertEqual(self._state(self.e885), control)
        self.assertFalse(self.device_atts(self.e885).check_out)

    def test_11_three_files_in_a_row(self):
        """Files A, B and C reach the ledger before one pairing run (C also
        moves B's Tuesday clock-out and adds 227's day); undo C: exactly the
        state of A and B paired together."""
        def ab():
            self._file(attlog(('885', '2026-11-09 08:00:00', '0'),
                              ('885', '2026-11-09 17:00:00', '1')), 'TEST-0001_A_attlog.dat')
            self._file(attlog(('885', '2026-11-10 08:00:00', '0'),
                              ('885', '2026-11-10 17:00:00', '1'),
                              ('227', '2026-11-10 07:00:00', '0')), 'TEST-0001_B_attlog.dat')
        C = lambda: self._file(attlog(('885', '2026-11-10 18:30:00', '1'),  # noqa: E731
                                      ('885', '2026-11-11 08:00:00', '0'),
                                      ('885', '2026-11-11 17:00:00', '1'),
                                      ('227', '2026-11-10 16:00:00', '1')),
                               'TEST-0001_C_attlog.dat')
        emps = self.e885 | self.e227
        control = self._control(lambda: (ab(), self._pair()), emps)
        self.assertEqual(len(control['atts']), 3)
        c = self._undo_last_and_compare(ab, C, emps, control)
        self.assertEqual(sorted(set(c.line_ids.mapped('action'))), ['changed', 'created'])
        # the rule stays: B is not the latest import any more
        b = self.env['pb.attendance.import.batch'].sudo().search(
            [('filename', '=', 'TEST-0001_B_attlog.dat'), ('company_id', '=', self.company.id)])
        self.assertEqual(self._flow().import_undo_preview(b.id)['refusal'],
                         "Only the latest import can be undone.")

    def test_12_the_earlier_file_can_still_be_undone(self):
        """After undoing B, A's own bookkeeping is whole: if A were the latest
        import, its undo would give back the state before A (the rule "only
        the latest import, and not once a later one was undone" is kept;
        here it is set aside to prove A's record of what it did)."""
        from unittest.mock import patch
        before = self._state(self.e885)
        a = self._file(attlog(('885', '2026-11-11 08:00:00', '0')), 'TEST-0001_A_attlog.dat')
        b = self._file(attlog(('885', '2026-11-11 17:00:00', '1'),
                              ('885', '2026-11-12 08:00:00', '0'),
                              ('885', '2026-11-12 17:00:00', '1')), 'TEST-0001_B_attlog.dat')
        self._pair()
        self._flow().import_undo(b.id)
        Batch = type(self.env['pb.attendance.import.batch'])
        with patch.object(Batch, '_is_latest', lambda s: True):
            pv = self._flow().import_undo_preview(a.id)
            self.assertTrue(pv['ok'], pv)
            self._flow().import_undo(a.id)
        self.assertFalse(self._loose(self.e885))
        self.assertEqual(self._state(self.e885), before)

    def test_13_old_shared_bookkeeping_is_refused_by_name(self):
        """An import noted the old way (one pairing run noted on both files)
        cannot be taken back safely: the undo is REFUSED, naming the person
        and the day, and nothing changes — never a silent loss."""
        from unittest.mock import patch
        Pairing = type(self.env['pb.clock.pairing'])
        self._file(attlog(('885', '2026-11-09 08:00:00', '0'),
                          ('885', '2026-11-09 17:00:00', '1')), 'TEST-0001_A_attlog.dat')
        b = self._file(attlog(('885', '2026-11-10 08:00:00', '0'),
                              ('885', '2026-11-10 17:00:00', '1')), 'TEST-0001_B_attlog.dat')
        # the bookkeeping before fix round 2: every new punch in one pass
        with patch.object(Pairing, '_arrivals', lambda s, punches: [punches]):
            self._pair()
        before = self._state(self.e885)
        pv = self._flow().import_undo_preview(b.id)
        self.assertFalse(pv['ok'])
        self.assertEqual(pv['refusal'],
                         "This import cannot be undone: the clock record of CLK Worker 885 "
                         "on Mon 9 Nov also uses punches from another file or clock machine.")
        with self.assertRaisesRegex(UserError, "CLK Worker 885 on Mon 9 Nov"):
            self._flow().import_undo(b.id)
        self.assertEqual(b.state, 'done')
        self.assertEqual(self._state(self.e885), before, "nothing changed")

    def test_02_punches_a_changed_record_uses_are_kept(self):
        res = self._upload(attlog(('227', '2026-11-04 07:00:00', '0'),
                                  ('227', '2026-11-04 16:00:00', '1')),
                           'TEST-0001_attlog.dat')
        day = self.device_atts(self.e227)
        # someone fixes the record by hand after the import
        day.sudo().write({'check_out': day.check_out.replace(minute=30)})
        pv = self._flow().import_undo_preview(res['batch_id'])
        self.assertFalse(pv['ok'])
        self.assertIn("nothing left to undo", pv['refusal'])
        self.assertEqual(len(self.device_atts(self.e227)), 1)
