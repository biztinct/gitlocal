# Part of Payobook. See LICENSE file for full copyright and licensing details.
"""TIMESHEETS stage 1 — fix a missing clock time on the exception row.

What must hold (owner decisions, 18 Dec 2026):

  * HR or payroll (the four cockpit officer groups) saving a fix on someone
    else's day applies it at once; nobody applies a fix to their OWN day;
  * anyone else allowed to file (a line manager) goes through the existing
    approval path, ends 'waiting', and has no door to apply it themselves;
  * the server never trusts the browser's row: locked day, stale row, overlap,
    a midnight that only a night shift may cross, another company's person;
  * one bad row in a batch never fails the others;
  * the person who saved a fix may undo it for ten minutes, and only while the
    clock record is as the fix left it.
"""

from datetime import date, datetime, time, timedelta

from odoo.exceptions import AccessError, UserError
from odoo.orm.utils import check_method_name
from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestFixOnRow(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        cls.Flow = cls.env['pb.attendance.flow']
        cls.Corr = cls.env['hr.attendance.correction']
        cls.Att = cls.env['hr.attendance']
        cls.Emp = cls.env['hr.employee']
        cls.today = date.today()
        cls.day = cls.today - timedelta(days=3)

        cls.env['pb.attendance.rule'].sudo().search([]).write({'active': False})
        cls.env['pb.attendance.rule'].sudo().create({
            'name': 'DEMO TS1 rule', 'company_id': False,
            'grace_in_minutes': 15, 'grace_out_minutes': 15,
            'open_checkout_hours': 16})

        cls.tmpl = cls.env['hr.shift.template'].create({
            'name': 'DEMO Day shift', 'code': 'DEMOTS1D', 'start_hour': 8.0,
            'end_hour': 16.0, 'is_overnight': False, 'shift_type': 'morning',
            'company_id': cls.company.id})
        cls.night = cls.env['hr.shift.template'].create({
            'name': 'DEMO Night shift', 'code': 'DEMOTS1N', 'start_hour': 22.0,
            'end_hour': 6.0, 'is_overnight': True, 'shift_type': 'night',
            'company_id': cls.company.id})

        cls.hr = cls._user('demo_ts1_hr', ['hr.group_hr_user',
                                           'hr_attendance.group_hr_attendance_officer'])
        cls.hr2 = cls._user('demo_ts1_hr2', ['hr.group_hr_user',
                                             'hr_attendance.group_hr_attendance_officer'])
        cls.mgr = cls._user('demo_ts1_mgr', [])
        cls.mgr_emp = cls.Emp.create({
            'name': 'DEMO TS1 Manager', 'tz': 'UTC', 'user_id': cls.mgr.id,
            'company_id': cls.company.id})

    @classmethod
    def _user(cls, login, xmlids):
        groups = [cls.env.ref('base.group_user').id] + [cls.env.ref(x).id for x in xmlids]
        return cls.env['res.users'].with_context(no_reset_password=True).create({
            'name': login.replace('_', ' ').upper(), 'login': login,
            'group_ids': [(6, 0, groups)]})

    # ------------------------------------------------------------ helpers
    def _emp(self, name, tz='UTC', parent=None, user=None, company=None):
        return self.Emp.create({
            'name': name, 'tz': tz, 'company_id': (company or self.company).id,
            'parent_id': parent.id if parent else False,
            'user_id': user.id if user else False})

    def _shift(self, emp, d=None, tmpl=None, start=(8, 0), end=(16, 0), company=None):
        d = d or self.day
        tmpl = tmpl or self.tmpl
        end_day = d + timedelta(days=1) if end <= start else d
        return self.env['hr.shift.planning'].create({
            'employee_id': emp.id, 'shift_template_id': tmpl.id, 'date': d,
            'start_datetime': datetime.combine(d, time(*start)),
            'end_datetime': datetime.combine(end_day, time(*end)),
            'state': 'published', 'company_id': (company or self.company).id})

    def _item(self, emp, kind='missing_punch', ci='08:00', co='16:00', d=None, code='forgot'):
        return {'employee_id': emp.id, 'date': (d or self.day).isoformat(),
                'kind': kind, 'check_in': ci, 'check_out': co,
                'reason_code': code, 'row_key': 'k%s' % emp.id}

    def _fix(self, user, items):
        return self.Flow.with_user(user).fix_times(items)

    def _row(self, user, emp, d=None):
        d = d or self.day
        data = self.Flow.with_user(user).get_control_data(d.isoformat(), d.isoformat())
        return [r for r in data['exceptions'] if r['employee_id'] == emp.id]

    # =================================================================== 1
    def test_01_each_of_the_four_groups_applies_at_once(self):
        for xmlid in ('hr_attendance.group_hr_attendance_officer',
                      'hr_attendance.group_hr_attendance_manager',
                      'om_hr_payroll.group_hr_payroll_manager',
                      'hr.group_hr_manager'):
            with self.subTest(group=xmlid):
                login = 'demo_ts1_' + xmlid.split('.')[1]
                user = self._user(login, [xmlid])
                emp = self._emp('DEMO TS1 for ' + login)
                self._shift(emp)
                res = self._fix(user, [self._item(emp)])[0]
                self.assertTrue(res['ok'], res)
                self.assertEqual(res['outcome'], 'applied')
                corr = self.Corr.browse(res['correction_id'])
                self.assertEqual(corr.state, 'approved')
                self.assertTrue(corr.applied_direct)
                self.assertEqual(corr.applied_by_id, user)
                self.assertFalse(corr.approval_request_id,
                                 'a direct apply must never open an approval request')
                punch = corr.fix_attendance_id
                self.assertEqual(punch.check_in, datetime.combine(self.day, time(8, 0)))
                self.assertEqual(punch.check_out, datetime.combine(self.day, time(16, 0)))
                self.assertEqual(punch.pb_entry_source, 'correction')
                self.assertEqual(corr.reason, 'Forgot to clock')
                self.assertFalse(self._row(user, emp), 'the exception is gone')

    # =================================================================== 2
    def test_02_nobody_applies_a_fix_to_their_own_day(self):
        hr_self = self._user('demo_ts1_selfhr', [
            'hr.group_hr_manager', 'hr_attendance.group_hr_attendance_manager'])
        me = self._emp('DEMO TS1 Self HR', user=hr_self)
        self._shift(me)
        row = self._row(hr_self, me)
        self.assertTrue(row)
        self.assertFalse(row[0]['can_fix_now'])
        res = self._fix(hr_self, [self._item(me)])[0]
        self.assertTrue(res['ok'], res)
        self.assertEqual(res['outcome'], 'waiting')
        corr = self.Corr.browse(res['correction_id'])
        self.assertEqual(corr.state, 'submitted')
        self.assertFalse(corr.applied_direct)
        # and the explicit door refuses it too, whoever calls it
        draft = self.Corr.with_user(hr_self).create({
            'employee_id': me.id, 'date': self.day - timedelta(days=1),
            'correction_type': 'create',
            'new_check_in': datetime.combine(self.day - timedelta(days=1), time(8, 0)),
            'new_check_out': datetime.combine(self.day - timedelta(days=1), time(16, 0)),
            'reason_code': 'forgot'})
        with self.assertRaises(AccessError):
            draft._apply_direct()

    # =================================================================== 3
    def test_03_line_manager_waits_and_has_no_door_to_apply(self):
        worker = self._emp('DEMO TS1 Report', parent=self.mgr_emp)
        self._shift(worker)
        row = self._row(self.mgr, worker)
        self.assertTrue(row, 'a line manager sees their direct report')
        self.assertFalse(row[0]['can_fix_now'])
        res = self._fix(self.mgr, [self._item(worker)])[0]
        self.assertTrue(res['ok'], res)
        self.assertEqual(res['outcome'], 'waiting')
        self.assertTrue(res['waiting']['mine'])
        corr = self.Corr.browse(res['correction_id'])
        self.assertEqual(corr.state, 'submitted')
        mine = corr.with_user(self.mgr)
        with self.assertRaises(UserError):  # AccessError is a UserError
            self.Flow.with_user(self.mgr).correction_action(corr.id, 'approve')
        with self.assertRaises(AccessError):
            mine._apply_direct()
        with self.assertRaises(AccessError):
            mine.write({'state': 'approved'})
        with self.assertRaises(AccessError):
            mine.write({'applied_direct': True})
        with self.assertRaises(AccessError):
            self.Flow.with_user(self.mgr).save_correction(
                corr.id, {'new_check_out': '2020-01-01 10:00:00'})
        with self.assertRaises(AccessError):
            check_method_name('_apply_direct')
        corr.invalidate_recordset()
        self.assertEqual(corr.state, 'submitted')
        self.assertFalse(self.Att.search([('employee_id', '=', worker.id)]))
        # the row now says it is waiting, instead of an empty form
        row = self._row(self.mgr, worker)
        self.assertEqual(row[0]['waiting']['correction_id'], corr.id)
        # the person who sent it can withdraw it
        self.Flow.with_user(self.mgr).withdraw_fix(corr.id)
        corr.invalidate_recordset()
        self.assertEqual(corr.state, 'refused')
        self.assertTrue(corr.fix_undone)
        self.assertFalse(self._row(self.mgr, worker)[0]['waiting'])

    # =================================================================== 4
    def test_04_a_locked_day_is_refused_with_the_next_step(self):
        if 'pb.wf.lock' not in self.env:
            self.skipTest('pb_close is not installed')
        emp = self._emp('DEMO TS1 Locked')
        self._shift(emp)
        self.env['pb.wf.lock'].sudo().create({
            'company_id': self.company.id, 'date': self.day})
        res = self._fix(self.hr, [self._item(emp)])[0]
        self.assertFalse(res['ok'])
        self.assertEqual(res['message'],
                         'This day is already sent to payroll. Reopen it in '
                         'Close & send to payroll first.')
        self.assertFalse(self.Corr.search([('employee_id', '=', emp.id)]))

    # =================================================================== 5
    def test_05_missing_checkout_uses_the_open_punch(self):
        emp = self._emp('DEMO TS1 Open')
        d = self.today - timedelta(days=2)
        punch = self.Att.create({'employee_id': emp.id,
                                 'check_in': datetime.combine(d, time(8, 0))})
        row = [r for r in self._row(self.hr, emp, d) if r['kind'] == 'missing_checkout']
        self.assertTrue(row)
        self.assertEqual(row[0]['open_punch_id'], punch.id)
        self.assertEqual(row[0]['known_in'], '08:00 AM')
        res = self._fix(self.hr, [self._item(emp, 'missing_checkout', ci='', co='17:30', d=d)])[0]
        self.assertTrue(res['ok'], res)
        corr = self.Corr.browse(res['correction_id'])
        self.assertEqual(corr.correction_type, 'adjust')
        self.assertEqual(corr.attendance_id, punch)
        self.assertEqual(punch.check_in, datetime.combine(d, time(8, 0)))
        self.assertEqual(punch.check_out, datetime.combine(d, time(17, 30)))
        # undo puts the punch back exactly as it was: open, device source
        undo = self.Flow.with_user(self.hr).undo_fix([corr.id])[0]
        self.assertTrue(undo['ok'], undo)
        punch.invalidate_recordset()
        self.assertFalse(punch.check_out)
        self.assertFalse(punch.pb_entry_source)

    # =================================================================== 6
    def test_06_midnight_only_for_a_night_shift(self):
        night = self._emp('DEMO TS1 Night')
        self._shift(night, tmpl=self.night, start=(22, 0), end=(6, 0))
        res = self._fix(self.hr, [self._item(night, ci='22:00', co='06:00')])[0]
        self.assertTrue(res['ok'], res)
        punch = self.Corr.browse(res['correction_id']).fix_attendance_id
        self.assertEqual(punch.check_in, datetime.combine(self.day, time(22, 0)))
        self.assertEqual(punch.check_out,
                         datetime.combine(self.day + timedelta(days=1), time(6, 0)))
        # a day shift may not roll over midnight
        day = self._emp('DEMO TS1 Day')
        self._shift(day)
        res = self._fix(self.hr, [self._item(day, ci='08:00', co='06:00')])[0]
        self.assertFalse(res['ok'])
        self.assertEqual(res['message'], 'Clock out must be after clock in.')

    # =================================================================== 7
    def test_07_overlap_is_refused(self):
        emp = self._emp('DEMO TS1 Overlap')
        self._shift(emp)
        # a night punch from the day before runs into this morning
        prev = self.day - timedelta(days=1)
        self.Att.create({'employee_id': emp.id, 'pb_entry_source': 'grid',
                         'check_in': datetime.combine(prev, time(20, 0)),
                         'check_out': datetime.combine(self.day, time(9, 0))})
        res = self._fix(self.hr, [self._item(emp)])[0]
        self.assertFalse(res['ok'])
        self.assertIn('overlap', res['message'])

    # =================================================================== 8
    def test_08_one_bad_row_in_a_batch_of_three(self):
        a, b, c = (self._emp('DEMO TS1 Batch %s' % n) for n in 'ABC')
        for e in (a, b, c):
            self._shift(e)
        res = self._fix(self.hr, [self._item(a), self._item(b, co=''), self._item(c)])
        self.assertEqual([r['ok'] for r in res], [True, False, True])
        self.assertEqual(res[1]['message'], 'Pick the clock-out time.')
        self.assertEqual(res[1]['outcome'], 'error')
        self.assertTrue(self.Att.search([('employee_id', '=', a.id)]))
        self.assertFalse(self.Att.search([('employee_id', '=', b.id)]))
        self.assertTrue(self.Att.search([('employee_id', '=', c.id)]))

    # =================================================================== 9
    def test_09_stale_row_fixed_by_someone_else(self):
        emp = self._emp('DEMO TS1 Stale')
        self._shift(emp)
        first = self._fix(self.hr, [self._item(emp)])[0]
        self.assertTrue(first['ok'])
        again = self._fix(self.hr2, [self._item(emp, ci='09:00', co='17:00')])[0]
        self.assertFalse(again['ok'])
        self.assertTrue(again['stale'])
        self.assertEqual(self.Corr.search_count([('employee_id', '=', emp.id)]), 1)

    # =================================================================== 10
    def test_10_undo_rules(self):
        emp = self._emp('DEMO TS1 Undo')
        self._shift(emp)
        res = self._fix(self.hr, [self._item(emp)])[0]
        corr = self.Corr.browse(res['correction_id'])
        # another user may not
        other = self.Flow.with_user(self.hr2).undo_fix([corr.id])[0]
        self.assertFalse(other['ok'])
        self.assertEqual(other['message'], 'Only the person who saved this fix can undo it.')
        # after the punch changed, it may not
        punch = corr.fix_attendance_id
        punch.sudo().write({'check_out': datetime.combine(self.day, time(17, 0))})
        changed = self.Flow.with_user(self.hr).undo_fix([corr.id])[0]
        self.assertFalse(changed['ok'])
        self.assertIn('changed after the fix', changed['message'])
        punch.sudo().write({'check_out': datetime.combine(self.day, time(16, 0))})
        # after ten minutes, it may not
        corr.sudo().write({'applied_at': datetime.now() - timedelta(minutes=11)})
        late = self.Flow.with_user(self.hr).undo_fix([corr.id])[0]
        self.assertFalse(late['ok'])
        self.assertIn('10 minutes', late['message'])
        # within the time, the maker may — and the punch is gone again
        corr.sudo().write({'applied_at': datetime.now()})
        ok = self.Flow.with_user(self.hr).undo_fix([corr.id])[0]
        self.assertTrue(ok['ok'], ok)
        self.assertFalse(punch.exists())
        corr.invalidate_recordset()
        self.assertEqual(corr.state, 'refused')
        self.assertTrue(corr.fix_undone)
        self.assertTrue(self._row(self.hr, emp), 'the exception is back')

    # =================================================================== 11
    def test_11_company_isolation(self):
        other = self.env['res.company'].create({'name': 'DEMO TS1 Other Co'})
        tmpl_b = self.env['hr.shift.template'].create({
            'name': 'DEMO B Day', 'code': 'DEMOTS1B', 'start_hour': 8.0,
            'end_hour': 16.0, 'shift_type': 'morning', 'company_id': other.id})
        emp_b = self._emp('DEMO TS1 Company B', company=other)
        self._shift(emp_b, tmpl=tmpl_b, company=other)
        user_a = self.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'DEMO TS1 A only', 'login': 'demo_ts1_a_only',
            'company_id': self.company.id, 'company_ids': [(6, 0, [self.company.id])],
            'group_ids': [(6, 0, [self.env.ref('base.group_user').id,
                                  self.env.ref('hr_attendance.group_hr_attendance_manager').id])]})
        res = self._fix(user_a, [self._item(emp_b)])[0]
        self.assertFalse(res['ok'])
        self.assertEqual(res['message'], 'You cannot fix times for this person.')
        self.assertFalse(self.Corr.sudo().search([('employee_id', '=', emp_b.id)]))

    # =================================================================== 12
    def test_12_row_carries_what_the_form_needs_in_the_persons_zone(self):
        emp = self._emp('DEMO TS1 Zone', tz='Asia/Ho_Chi_Minh')
        # 07:30–04:30 PM in Ho Chi Minh City = 00:30–09:30 UTC
        self._shift(emp, start=(0, 30), end=(9, 30))
        row = self._row(self.hr, emp)[0]
        self.assertEqual(row['shift_start'], '07:30 AM')
        self.assertEqual(row['shift_end'], '04:30 PM')
        self.assertEqual(row['shift_start_min'], 450)
        self.assertEqual(row['tz_label'], 'Ho Chi Minh City time (GMT+7)')
        self.assertTrue(row['can_fix_now'])
        self.assertFalse(row['waiting'])
        res = self._fix(self.hr, [self._item(emp, ci='07:30', co='16:30')])[0]
        punch = self.Corr.browse(res['correction_id']).fix_attendance_id
        self.assertEqual(punch.check_in, datetime.combine(self.day, time(0, 30)))
        self.assertEqual(punch.check_out, datetime.combine(self.day, time(9, 30)))

        # a browser may store the old name of the same zone: one zone, one label
        twin = self._emp('DEMO TS1 Zone Twin', tz='Asia/Saigon')
        self._shift(twin, start=(0, 30), end=(9, 30))
        data = self.Flow.with_user(self.hr).get_control_data(
            self.day.isoformat(), self.day.isoformat())
        twin_row = [r for r in data['exceptions'] if r['employee_id'] == twin.id][0]
        self.assertEqual(twin_row['tz_label'], 'Ho Chi Minh City time (GMT+7)')
        self.assertEqual(twin_row['shift_start'], '07:30 AM')
        self.assertNotIn('Saigon time (GMT+7)', data['zones'])

    # =================================================================== 13
    def test_13_the_bookkeeping_is_sealed(self):
        emp = self._emp('DEMO TS1 Seal', user=self.hr2)
        corr = self.Corr.with_user(self.hr2).create({
            'employee_id': emp.id, 'date': self.day, 'correction_type': 'create',
            'new_check_in': datetime.combine(self.day, time(8, 0)),
            'reason_code': 'other', 'applied_direct': True, 'fix_from_row': True})
        self.assertFalse(corr.applied_direct, 'stripped on create')
        self.assertFalse(corr.fix_from_row)
        self.assertEqual(corr.reason, 'Other', 'the reason is filled from its label')
        with self.assertRaises(AccessError):
            corr.with_user(self.hr2).write({'fix_attendance_id': False, 'applied_direct': True})
        # reason_code freezes with the other reviewed facts
        corr.with_user(self.hr2).action_submit()
        with self.assertRaises(AccessError):
            corr.with_user(self.hr2).write({'reason_code': 'forgot'})

    # =================================================================== 14
    def test_14_the_corrections_panel_survives_a_fix_it_cannot_act_on(self):
        """A worker's own-day fix waits for their team manager. HR may be
        unable to read that approval request, and the manager cannot read
        hr.employee: neither may break the corrections panel or the card."""
        worker_u = self._user('demo_ts1_worker', [])
        worker = self._emp('DEMO TS1 Worker', parent=self.mgr_emp, user=worker_u)
        self._shift(worker)
        res = self._fix(worker_u, [self._item(worker)])[0]
        self.assertTrue(res['ok'], res)
        self.assertEqual(res['outcome'], 'waiting')
        cid = res['correction_id']
        for user in (self.hr, self.mgr):
            with self.subTest(user=user.login):
                page = self.Flow.with_user(user).get_correction_page(None)
                card = [c for c in page['cards'] if c['id'] == cid]
                self.assertTrue(card, 'the waiting fix is listed')
                self.assertEqual(card[0]['employee'], 'DEMO TS1 Worker')
                self.assertEqual(card[0]['state'], 'submitted')
        detail = self.Flow.with_user(self.hr).get_correction(cid)
        self.assertEqual(detail['id'], cid)
        # the row says who it waits for; the one who must approve sees "you"
        mrow = self._row(self.mgr, worker)
        hrow = self._row(self.hr, worker)
        if mrow and mrow[0]['waiting'] and not mrow[0]['waiting']['stuck'] \
                and self.Corr.browse(cid).approval_request_id:
            self.assertTrue(mrow[0]['waiting']['for_me'])
            self.assertFalse(hrow[0]['waiting']['for_me'])
        # a manager cannot read hr.employee pictures: the row uses the public one
        if mrow:
            self.assertIn('/hr.employee.public/', mrow[0]['avatar_url'])
        self.assertIn('/hr.employee/', hrow[0]['avatar_url'])
