# Part of Payobook. See LICENSE file for full copyright and licensing details.
"""TIMESHEETS stage 5 — "Undo the last import" (attendance-days files).

Bookkeeping, the undo itself, every refusal, skip-and-tell, access by role and
company, and that a second undo changes nothing. The punch-file half (records
pairing CHANGED, punches) is in pb_clock/tests/test_import_undo_punches.py.
"""

import base64
from datetime import date, datetime, time, timedelta

from odoo.exceptions import UserError
from odoo.tests import TransactionCase, tagged

MAPPING = {'employee': 'Employee', 'date': 'Date',
           'check_in': 'Check In', 'check_out': 'Check Out'}


@tagged('post_install', '-at_install')
class TestImportUndo(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        cls.Att = cls.env['hr.attendance'].sudo()
        cls.Batch = cls.env['pb.attendance.import.batch']
        Emp = cls.env['hr.employee']
        cls.ea = Emp.create({'name': 'DEMO Undo A', 'company_id': cls.company.id,
                             'tz': 'UTC', 'barcode': 'U5A'})
        cls.eb = Emp.create({'name': 'DEMO Undo B', 'company_id': cls.company.id,
                             'tz': 'UTC', 'barcode': 'U5B'})
        cls.ec = Emp.create({'name': 'DEMO Undo C', 'company_id': cls.company.id,
                             'tz': 'UTC', 'barcode': 'U5C'})
        cls.officer = cls._user('s5_officer', ['hr_attendance.group_hr_attendance_officer'])
        cls.plain = cls._user('s5_plain', [])
        cls.d = cls._weekday(date.today() - timedelta(days=9))
        cls.d2 = cls.d - timedelta(days=1)

    @classmethod
    def _user(cls, login, groups, company=None):
        ids = [cls.env.ref('base.group_user').id] + [cls.env.ref(g).id for g in groups]
        company = company or cls.company
        return cls.env['res.users'].with_context(no_reset_password=True).create({
            'name': login, 'login': login, 'group_ids': [(6, 0, ids)],
            'company_id': company.id, 'company_ids': [(6, 0, [company.id])]})

    @staticmethod
    def _weekday(d):
        while d.weekday() >= 5:
            d -= timedelta(days=1)
        return d

    # ------------------------------------------------------------ helpers
    def _import(self, rows, user=None, name='demo-s5.csv'):
        text = "Employee,Date,Check In,Check Out\n" + "\n".join(
            "%s,%s,%s,%s" % r for r in rows) + "\n"
        b64 = base64.b64encode(text.encode()).decode()
        Wiz = self.env['pb.attendance.import.wizard'].with_user(user or self.officer)
        return Wiz.commit(b64, name, MAPPING)

    def _three(self, d=None, user=None, name='demo-s5.csv'):
        iso = (d or self.d).isoformat()
        return self._import([('U5A', iso, '08:00', '16:00'),
                             ('U5B', iso, '09:00', '17:00'),
                             ('U5C', iso, '07:30', '15:30')], user=user, name=name)

    def _flow(self, user=None):
        return self.env['pb.attendance.flow'].with_user(user or self.officer)

    def _mine(self):
        return self.Att.search([('employee_id', 'in', (self.ea | self.eb | self.ec).ids)])

    def _slip(self, emp, state):
        """A payslip for `emp` over the month of self.d, in `state` (set
        directly: the approval chain is not what these tests are about)."""
        first = self.d.replace(day=1)
        last = (first + timedelta(days=32)).replace(day=1) - timedelta(days=1)
        slip = self.env['hr.payslip'].sudo().create({
            'employee_id': emp.id, 'date_from': first, 'date_to': last,
            'name': 'DEMO S5 slip'})
        self.env.cr.execute("UPDATE hr_payslip SET state = %s WHERE id = %s", [state, slip.id])
        slip.invalidate_recordset(['state'])
        return slip

    def _month_words(self):
        from babel.dates import format_date
        pattern = 'MMM' if self.d.year == date.today().year else 'MMM y'
        return format_date(self.d.replace(day=1), pattern, locale='en_US')

    # ============================================================ bookkeeping
    def test_01_every_import_keeps_a_record(self):
        iso = self.d.isoformat()
        res = self._import([('U5A', iso, '08:00', '16:00'),
                            ('U5B', iso, '09:00', '17:00'),
                            ('NOPE', iso, '08:00', '16:00')])
        batch = self.Batch.sudo().browse(res['batch_id'])
        self.assertEqual((batch.rows_total, batch.rows_added, batch.rows_skipped), (3, 2, 1))
        self.assertEqual(batch.user_id, self.officer)
        self.assertEqual(batch.filename, 'demo-s5.csv')
        self.assertEqual(batch.mode, 'days')
        self.assertEqual((batch.date_from, batch.date_to), (self.d, self.d))
        self.assertEqual(sorted(batch.line_ids.mapped('action')), ['created', 'created'])
        made = self._mine()
        self.assertEqual(len(made), 2)
        self.assertEqual(made.mapped('pb_import_batch_id'), batch,
                         "each record links to the import that made it")
        hist = self._flow().import_history()
        card = hist['imports'][0]
        self.assertEqual(card['id'], batch.id)
        self.assertEqual((card['added'], card['created'], card['changed'], card['skipped']),
                         (2, 2, 0, 1))
        self.assertTrue(card['can_undo'])
        self.assertEqual(card['who'], self.officer.name)
        self.assertEqual(card['file'], 'demo-s5.csv')

    # ================================================================== undo
    def test_02_undo_removes_what_it_added(self):
        batch_id = self._three()['batch_id']
        before = self._mine()
        self.assertEqual(len(before), 3)
        pv = self._flow().import_undo_preview(batch_id)
        self.assertTrue(pv['ok'])
        self.assertEqual(pv['lines'], ["Removes 3 clock records."])
        res = self._flow().import_undo(batch_id)
        self.assertEqual(res['lines'], ["Removed 3 clock records."])
        self.assertFalse(self._mine(), "the records the import made are gone")
        batch = self.Batch.sudo().browse(batch_id)
        self.assertEqual(batch.state, 'undone')
        self.assertEqual(batch.undone_by_id, self.officer)
        self.assertTrue(batch.undone_at)
        self.assertIn('Removed 3 clock records.', batch.undo_note)
        self.assertTrue(any('Import undone by' in (m.body or '') for m in batch.message_ids))
        card = self._flow().import_history()['imports'][0]
        self.assertEqual(card['state'], 'undone')
        self.assertFalse(card['can_undo'])
        self.assertEqual(card['undone_by'], self.officer.name)
        # the sentence is written again from numbers in each reader's
        # language, not read back from the undoer's language
        batch.undo_note = 'Đã xoá 3 bản ghi chấm công.'
        card = self._flow().import_history()['imports'][0]
        self.assertEqual(card['undo_note'], "Removed 3 clock records.")

    def test_03_second_undo_changes_nothing(self):
        batch_id = self._three()['batch_id']
        self._flow().import_undo(batch_id)
        # a record entered by hand afterwards must survive a second attempt
        self.Att.create({'employee_id': self.ea.id,
                         'check_in': datetime.combine(self.d, time(8, 0)),
                         'check_out': datetime.combine(self.d, time(12, 0))})
        pv = self._flow().import_undo_preview(batch_id)
        self.assertFalse(pv['ok'])
        self.assertEqual(pv['refusal'], "This import was already undone.")
        with self.assertRaisesRegex(UserError, "already undone"):
            self._flow().import_undo(batch_id)
        self.assertEqual(len(self._mine()), 1)

    # ============================================================== refusals
    def test_04_only_the_latest_import(self):
        first = self._three(d=self.d2, name='first.csv')['batch_id']
        second = self._import([('U5A', self.d.isoformat(), '08:00', '16:00')],
                              name='second.csv')['batch_id']
        pv = self._flow().import_undo_preview(first)
        self.assertEqual(pv['refusal'], "Only the latest import can be undone.")
        with self.assertRaisesRegex(UserError, "latest import"):
            self._flow().import_undo(first)
        self.assertEqual(len(self._mine()), 4, "nothing changed")
        # an import that added nothing does not take the place of the latest
        again = self._import([('U5A', self.d.isoformat(), '08:00', '16:00')],
                             name='repeat.csv')
        self.assertEqual(again['created'], 0)
        self.assertTrue(self._flow().import_undo_preview(second)['ok'])
        cards = {c['id']: c for c in self._flow().import_history()['imports']}
        self.assertTrue(cards[second]['can_undo'])
        self.assertFalse(cards[first]['can_undo'])
        self.assertFalse(cards[again['batch_id']]['can_undo'])

    def test_05_closed_day_refuses_whole_undo(self):
        if 'pb.wf.lock' not in self.env:
            self.skipTest('pb_close not installed')
        batch_id = self._three()['batch_id']
        self.env['pb.wf.lock'].sudo().create({
            'company_id': self.company.id, 'date': self.d, 'state': 'locked'})
        pv = self._flow().import_undo_preview(batch_id)
        self.assertFalse(pv['ok'])
        # fix round 1 (B1): only closed, not sent — the sentence says closed
        self.assertIn("is closed.", pv['refusal'])
        self.assertNotIn("sent to payroll", pv['refusal'])
        self.assertIn("Reopen it on the Close screen first.", pv['refusal'])
        with self.assertRaisesRegex(UserError, "is closed"):
            self._flow().import_undo(batch_id)
        self.assertEqual(len(self._mine()), 3, "nothing changed")
        self.assertEqual(self.Batch.sudo().browse(batch_id).state, 'done')
        # a payslip for the closed day: now it was sent to payroll
        if 'hr.payslip' in self.env:
            self._slip(self.ea, 'draft')
            pv = self._flow().import_undo_preview(batch_id)
            self.assertIn("is sent to payroll", pv['refusal'])
            self.assertEqual(len(self._mine()), 3)

    def test_06_access_by_role(self):
        batch_id = self._three()['batch_id']
        msg = "Only attendance, HR or payroll officers of this company can undo an import."
        # an employee without an officer role
        self.assertEqual(self._flow(self.plain).import_undo_preview(batch_id)['refusal'], msg)
        with self.assertRaisesRegex(UserError, "Only attendance, HR or payroll officers"):
            self._flow(self.plain).import_undo(batch_id)
        self.assertEqual(self._flow(self.plain).import_history()['imports'], [])
        # a payroll manager may (one of the three roles)
        if self.env.ref('om_hr_payroll.group_hr_payroll_manager', raise_if_not_found=False):
            pm = self._user('s5_payroll', ['om_hr_payroll.group_hr_payroll_manager'])
            self.assertTrue(self._flow(pm).import_undo_preview(batch_id)['ok'])
        self.assertEqual(len(self._mine()), 3)

    def test_07_access_by_company(self):
        other = self.env['res.company'].create({'name': 'DEMO S5 Other Co'})
        officer2 = self._user('s5_officer_other',
                              ['hr_attendance.group_hr_attendance_officer'], company=other)
        batch_id = self._three()['batch_id']
        flow2 = self.env['pb.attendance.flow'].with_user(officer2).with_company(other)
        self.assertEqual(
            flow2.import_undo_preview(batch_id)['refusal'],
            "Only attendance, HR or payroll officers of this company can undo an import.")
        with self.assertRaises(UserError):
            flow2.import_undo(batch_id)
        self.assertNotIn(batch_id, [c['id'] for c in flow2.import_history()['imports']])
        self.assertEqual(len(self._mine()), 3)

    def test_08_superuser_is_refused(self):
        batch_id = self._three()['batch_id']
        batch = self.Batch.sudo().browse(batch_id)
        self.assertEqual(batch._refusal(),
                         "An import can only be undone by a person who is signed in.")
        with self.assertRaises(UserError):
            batch.action_undo()
        self.assertEqual(len(self._mine()), 3)

    # ========================================================= skip and tell
    def test_09_changed_since_is_left_and_counted(self):
        batch_id = self._three()['batch_id']
        edited = self._mine().filtered(lambda a: a.employee_id == self.eb)
        edited.write({'check_out': datetime.combine(self.d, time(18, 0))})
        pv = self._flow().import_undo_preview(batch_id)
        self.assertEqual(pv['lines'], [
            "Removes 2 clock records.",
            "Leaves 1 as it is: someone changed it after the import."])
        res = self._flow().import_undo(batch_id)
        self.assertIn("Removed 2 clock records.", res['lines'])
        left = self._mine()
        self.assertEqual(left, edited, "only the changed record stays")
        self.assertEqual(left.check_out, datetime.combine(self.d, time(18, 0)))

    def test_10_hanging_overtime_is_left_and_counted(self):
        batch_id = self._three()['batch_id']
        self.env['hr.overtime.request'].sudo().create({
            'employee_id': self.ec.id, 'date': self.d, 'planned_hours': 1.0,
            'approved_hours': 1.0, 'reason': 'DEMO S5', 'state': 'approved'})
        pv = self._flow().import_undo_preview(batch_id)
        self.assertEqual(pv['lines'], [
            "Removes 2 clock records.",
            "Leaves 1 as it is: a fix, approved overtime or an approved week depends on it."])
        self._flow().import_undo(batch_id)
        self.assertEqual(self._mine().employee_id, self.ec)

    def test_11_nothing_left_to_undo(self):
        batch_id = self._import([('U5A', self.d.isoformat(), '08:00', '16:00')])['batch_id']
        self._mine().write({'check_in': datetime.combine(self.d, time(7, 0))})
        pv = self._flow().import_undo_preview(batch_id)
        self.assertFalse(pv['ok'])
        self.assertIn("nothing left to undo", pv['refusal'])
        with self.assertRaisesRegex(UserError, "nothing left to undo"):
            self._flow().import_undo(batch_id)
        self.assertEqual(self.Batch.sudo().browse(batch_id).state, 'done')
        self.assertEqual(len(self._mine()), 1)

    def test_12_older_imports_are_named(self):
        # a record imported before the bookkeeping existed has no import
        self.Att.create({'employee_id': self.ea.id, 'pb_entry_source': 'import',
                         'check_in': datetime.combine(self.d2, time(8, 0)),
                         'check_out': datetime.combine(self.d2, time(16, 0))})
        self.assertTrue(self._flow().import_history()['older'])

    # =================================================================== pay
    def test_13_pay_sees_the_restored_records(self):
        if 'pb.clock.payroll' not in self.env:
            self.skipTest('pb_attendance_policy not installed')
        Pay = self.env['pb.clock.payroll']
        start = self.d - timedelta(days=self.d.weekday())
        end = start + timedelta(days=6)
        sig0 = Pay.signature(self.ea, start, end)
        batch_id = self._three()['batch_id']
        sig1 = Pay.signature(self.ea, start, end)
        self.assertNotEqual(sig0, sig1, "pay reads the imported record")
        self._flow().import_undo(batch_id)
        self.assertEqual(Pay.signature(self.ea, start, end), sig0,
                         "after the undo pay reads exactly what it read before")

    # ======================================================== fix round 1
    def test_14_pay_already_settled_refuses(self):
        """B1: a payslip sent for approval, approved or done covers the day:
        refused, nothing changes."""
        if 'hr.payslip' not in self.env:
            self.skipTest('payroll not installed')
        batch_id = self._three()['batch_id']
        for state in ('verify', 'level1', 'level2', 'done'):
            slip = self._slip(self.eb, state)
            pv = self._flow().import_undo_preview(batch_id)
            self.assertFalse(pv['ok'], state)
            self.assertIn("is already confirmed or paid", pv['refusal'])
            self.assertIn("This import cannot be undone here.", pv['refusal'])
            with self.assertRaisesRegex(UserError, "already confirmed or paid"):
                self._flow().import_undo(batch_id)
            self.assertEqual(len(self._mine()), 3, "nothing changed")
            # rejected: a rejected payslip does not count
            self.env.cr.execute("UPDATE hr_payslip SET state = 'cancel' WHERE id = %s", [slip.id])
            slip.invalidate_recordset(['state'])
        self.assertTrue(self._flow().import_undo_preview(batch_id)['ok'])

    def test_15_draft_pay_is_allowed_and_told(self):
        """B1: a draft payslip: allowed, and — only once it was worked out
        (fix round 2, F6) — the confirm says pay for that month must be
        worked out again."""
        if 'hr.payslip' not in self.env:
            self.skipTest('payroll not installed')
        batch_id = self._three()['batch_id']
        slip = self._slip(self.ea, 'draft')
        # fix round 2 (F6): a draft never worked out needs nothing
        pv = self._flow().import_undo_preview(batch_id)
        self.assertEqual(pv['lines'], ["Removes 3 clock records."])
        # worked out from clock hours (the stamp), or with computed lines
        if 'pb_clock_stamp' in slip._fields:
            self.env.cr.execute("UPDATE hr_payslip SET pb_clock_stamp = 'old' WHERE id = %s",
                                [slip.id])
            slip.invalidate_recordset(['pb_clock_stamp'])
        else:
            slip.compute_sheet()
        line = "Pay for %s must be calculated again." % self._month_words()
        pv = self._flow().import_undo_preview(batch_id)
        self.assertTrue(pv['ok'])
        self.assertEqual(pv['lines'], ["Removes 3 clock records.", line])
        res = self._flow().import_undo(batch_id)
        self.assertEqual(res['lines'], ["Removed 3 clock records.", line])
        self.assertFalse(self._mine())

    def test_16_overtime_approved_before_the_import_does_not_block(self):
        """C4: approved overtime that existed before the import does not hang
        on the imported record; overtime approved after it does."""
        OT = self.env['hr.overtime.request'].sudo()
        OT.create({'employee_id': self.ec.id, 'date': self.d, 'planned_hours': 1.0,
                   'approved_hours': 1.0, 'reason': 'DEMO S5 before', 'state': 'approved'})
        batch_id = self._three()['batch_id']
        pv = self._flow().import_undo_preview(batch_id)
        self.assertEqual(pv['lines'], ["Removes 3 clock records."])
        # approved after the import: that one does hold its day
        OT.create({'employee_id': self.eb.id, 'date': self.d, 'planned_hours': 1.0,
                   'approved_hours': 1.0, 'reason': 'DEMO S5 after', 'state': 'approved'})
        pv = self._flow().import_undo_preview(batch_id)
        self.assertEqual(pv['lines'], [
            "Removes 2 clock records.",
            "Leaves 1 as it is: a fix, approved overtime or an approved week depends on it."])
        self._flow().import_undo(batch_id)
        self.assertEqual(self._mine().employee_id, self.eb)

    def test_17_deleted_since_is_told(self):
        """C7: a record somebody deleted after the import is counted."""
        batch_id = self._three()['batch_id']
        self._mine().filtered(lambda a: a.employee_id == self.ea).unlink()
        pv = self._flow().import_undo_preview(batch_id)
        self.assertEqual(pv['lines'], ["Removes 2 clock records.",
                                       "1 was deleted since and stays deleted."])
        self._flow().import_undo(batch_id)
        self.assertFalse(self._mine())

    def test_18_malformed_id_gets_a_sentence(self):
        """C7: a forged id is one plain sentence, not a technical error."""
        for bad in ('12abc', [1], None, -4, 10 ** 9):
            with self.assertRaisesRegex(UserError, "This import no longer exists."):
                self._flow().import_undo_preview(bad)
            with self.assertRaisesRegex(UserError, "This import no longer exists."):
                self._flow().import_undo(bad)
