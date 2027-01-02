# Part of Payobook. See LICENSE file for full copyright and licensing details.
"""TIMESHEETS stage 2 — the person was away: Convert to leave, Mark as day
off, Mark as absent, on a "No clock-in or clock-out" exception row.

What must hold (owner decisions, 19 Dec 2026):

  * Convert to leave makes a REAL leave request through the leave module, as
    the real user, on the company's normal leave approval: nothing is
    approved here, and the balance moves only when the leave module moves it.
    Only people the leave module lets record leave for others see it;
  * while the leave waits for approval the day is not asked about again; if
    the leave is refused or withdrawn, the day comes back;
  * Mark as day off cancels that day's shift with the roster's own verb and
    rights, with a reason the shift's history keeps; Undo puts it back
    exactly;
  * Mark as absent is HR's recorded decision: the row is cleared, Close &
    send to payroll shows it as dealt with, pay still counts the absence;
  * never your own day (day off, absent); a day sent to payroll is refused;
    one bad row never fails the others; Undo only by the maker, ten minutes.
"""

import unittest
from datetime import date, datetime, time, timedelta

import pytz

from odoo.exceptions import AccessError
from odoo.tests import TransactionCase, tagged


def _weekday_before(d, back):
    d = d - timedelta(days=back)
    while d.weekday() >= 5:
        d -= timedelta(days=1)
    return d


@tagged('post_install', '-at_install')
class TestDayActions(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        if 'pb.timeoff' not in cls.env:
            # pb_attendance_flow does not depend on pb_timeoff; the leave
            # half of these tests needs it (check finding 15)
            raise unittest.SkipTest('pb_timeoff is not installed')
        cls.company = cls.env.company
        cls.Flow = cls.env['pb.attendance.flow']
        cls.Mark = cls.env['pb.attendance.day.mark']
        cls.Emp = cls.env['hr.employee']
        cls.Leave = cls.env['hr.leave']
        cls.today = date.today()
        # a weekday in the past: the default work calendar must count it
        cls.day = _weekday_before(cls.today, 3)

        cls.env['pb.attendance.rule'].sudo().search([]).write({'active': False})
        cls.env['pb.attendance.rule'].sudo().create({
            'name': 'DEMO TS2 rule', 'company_id': False,
            'grace_in_minutes': 15, 'grace_out_minutes': 15,
            'open_checkout_hours': 16})
        cls.tmpl = cls.env['hr.shift.template'].create({
            'name': 'DEMO TS2 Day shift', 'code': 'DEMOTS2D', 'start_hour': 8.0,
            'end_hour': 16.0, 'is_overnight': False, 'shift_type': 'morning',
            'company_id': cls.company.id})

        # HR who may do all three: time off officer + the roster's manager
        cls.hr = cls._user('demo_ts2_hr', [
            'hr.group_hr_user', 'hr_holidays.group_hr_holidays_user',
            'hr_attendance.group_hr_attendance_manager'])
        cls.hr2 = cls._user('demo_ts2_hr2', [
            'hr.group_hr_user', 'hr_holidays.group_hr_holidays_user',
            'hr_attendance.group_hr_attendance_manager'])
        # an attendance officer only: may mark absent, may not change the
        # roster, may not record leave for others
        cls.att_officer = cls._user('demo_ts2_attoff', [
            'hr_attendance.group_hr_attendance_officer'])
        cls.boss_user = cls._user('demo_ts2_boss', [])
        cls.boss = cls.Emp.create({'name': 'DEMO TS2 Boss', 'tz': 'UTC',
                                   'user_id': cls.boss_user.id,
                                   'company_id': cls.company.id})

        # the company's leave approval process, with the HR lead seat
        cls.Leave._approval_seed_default(cls.company)
        role = cls.env['biz.approval.role'].search([('key', '=', 'hr_lead')], limit=1)
        cls.env['biz.approval.responsibility'].search([
            ('company_id', '=', cls.company.id), ('role_id', '=', role.id)]).write({'active': False})
        cls.env['biz.approval.responsibility'].create({
            'company_id': cls.company.id, 'role_id': role.id, 'scope_key': '',
            'scope_label': cls.company.name, 'user_id': cls.hr2.id})

        Type = cls.env['hr.leave.type']
        cls.t_manager = Type.create({
            'name': 'DEMO TS2 Leave (manager)', 'requires_allocation': False,
            'leave_validation_type': 'manager', 'company_id': cls.company.id})
        cls.t_none = Type.create({
            'name': 'DEMO TS2 Leave (nobody)', 'requires_allocation': False,
            'leave_validation_type': 'no_validation', 'company_id': cls.company.id})
        cls.t_counted = Type.create({
            'name': 'DEMO TS2 Annual', 'requires_allocation': True,
            'leave_validation_type': 'manager', 'company_id': cls.company.id})
        cls.t_half = Type.create({
            'name': 'DEMO TS2 Half days', 'requires_allocation': False,
            'request_unit': 'half_day',
            'leave_validation_type': 'manager', 'company_id': cls.company.id})
        cls.t_hr = Type.create({
            'name': 'DEMO TS2 Leave (HR)', 'requires_allocation': False,
            'leave_validation_type': 'hr', 'company_id': cls.company.id})
        cls.t_both = Type.create({
            'name': 'DEMO TS2 Leave (both)', 'requires_allocation': False,
            'leave_validation_type': 'both', 'company_id': cls.company.id})

    @classmethod
    def _user(cls, login, xmlids, company=None):
        groups = [cls.env.ref('base.group_user').id] + [cls.env.ref(x).id for x in xmlids]
        vals = {'name': login.replace('_', ' ').upper(), 'login': login,
                'group_ids': [(6, 0, groups)]}
        if company:
            vals.update(company_id=company.id, company_ids=[(6, 0, [company.id])])
        return cls.env['res.users'].with_context(no_reset_password=True).create(vals)

    # ------------------------------------------------------------ helpers
    def _emp(self, name, user=None, company=None):
        return self.Emp.create({
            'name': name, 'tz': 'UTC', 'company_id': (company or self.company).id,
            'parent_id': self.boss.id, 'leave_manager_id': self.boss_user.id,
            'user_id': user.id if user else False})

    def _shift(self, emp, d=None, company=None, tmpl=None, hours=(8, 16)):
        d = d or self.day
        return self.env['hr.shift.planning'].create({
            'employee_id': emp.id, 'shift_template_id': (tmpl or self.tmpl).id, 'date': d,
            'start_datetime': datetime.combine(d, time(hours[0], 0)),
            'end_datetime': datetime.combine(d, time(hours[1], 0)),
            'state': 'published', 'company_id': (company or self.company).id})

    def _row(self, user, emp, d=None):
        d = d or self.day
        data = self.Flow.with_user(user).get_control_data(d.isoformat(), d.isoformat())
        return [r for r in data['exceptions']
                if r['employee_id'] == emp.id and r['kind'] == 'missing_punch']

    def _base(self, emp, d=None):
        return {'employee_id': emp.id, 'date': (d or self.day).isoformat(),
                'kind': 'missing_punch', 'row_key': 'k%s' % emp.id}

    def _leave_item(self, emp, lt, part='full', d=None):
        return dict(self._base(emp, d), type_id=lt.id, part=part)

    def _reason_item(self, emp, code, note='', d=None):
        return dict(self._base(emp, d), reason_code=code, note=note)

    # =================================================================== 1
    def test_01_who_sees_which_action(self):
        emp = self._emp('DEMO TS2 Rights')
        self._shift(emp)
        acts = self._row(self.hr, emp)[0]['acts']
        self.assertEqual(acts, {'leave': True, 'day_off': True, 'absent': True})
        # an attendance officer: day off (owner A1) and absent; the leave
        # module does not let them file leave for others
        acts = self._row(self.att_officer, emp)[0]['acts']
        self.assertEqual(acts, {'leave': False, 'day_off': True, 'absent': True})
        res = self.Flow.with_user(self.att_officer).convert_to_leave(
            [self._leave_item(emp, self.t_manager)])[0]
        self.assertFalse(res['ok'])
        self.assertEqual(res['message'], 'You cannot request leave for this person.')
        with self.assertRaises(AccessError):
            self.Flow.with_user(self.att_officer).leave_kinds(emp.id, self.day.isoformat())
        # a line manager: Convert to leave for a direct report (owner A2),
        # never day off or absent
        mgr_emp = self._emp('DEMO TS2 Report of boss')
        self._shift(mgr_emp)
        rows = self._row(self.boss_user, mgr_emp)
        self.assertTrue(rows, 'a line manager sees their direct report')
        self.assertEqual(rows[0].get('acts'), {'leave': True, 'day_off': False, 'absent': False})
        res = self.Flow.with_user(self.boss_user).mark_absent(
            [self._reason_item(mgr_emp, 'no_show')])[0]
        self.assertFalse(res['ok'])
        res = self.Flow.with_user(self.boss_user).mark_day_off(
            [self._reason_item(mgr_emp, 'swapped')])[0]
        self.assertFalse(res['ok'])
        self.assertEqual(res['message'], 'You cannot change the roster for this person.')

    # =================================================================== 2
    def test_02_never_your_own_day_for_day_off_or_absent(self):
        me = self._emp('DEMO TS2 Me', user=self.hr)
        shift = self._shift(me)
        acts = self._row(self.hr, me)[0]['acts']
        self.assertEqual(acts, {'leave': False, 'day_off': False, 'absent': False},
                         'never your own day from this screen (owner A2)')
        mine = self.Flow.with_user(self.hr).convert_to_leave([self._leave_item(me, self.t_manager)])[0]
        self.assertFalse(mine['ok'])
        self.assertEqual(mine['message'], 'You cannot request leave for this person.')
        off = self.Flow.with_user(self.hr).mark_day_off([self._reason_item(me, 'swapped')])[0]
        self.assertFalse(off['ok'])
        self.assertIn('your own day', off['message'])
        absent = self.Flow.with_user(self.hr).mark_absent([self._reason_item(me, 'no_show')])[0]
        self.assertFalse(absent['ok'])
        self.assertIn('your own day', absent['message'])
        self.assertEqual(shift.state, 'published')
        self.assertFalse(self.Mark.sudo().search([('employee_id', '=', me.id)]))
        self.assertFalse(self.Leave.sudo().search([('employee_id', '=', me.id)]))

    # =================================================================== 3
    def test_03_leave_follows_the_managers_route_and_hides_the_row(self):
        emp = self._emp('DEMO TS2 Leave A')
        self._shift(emp)
        res = self.Flow.with_user(self.hr).convert_to_leave(
            [self._leave_item(emp, self.t_manager)])[0]
        self.assertTrue(res['ok'], res)
        self.assertEqual(res['outcome'], 'waiting')
        mark = self.Mark.sudo().browse(res['mark_id'])
        leave = mark.leave_id
        self.assertEqual(leave.state, 'confirm', 'nothing is approved here')
        self.assertEqual(leave.create_uid, self.hr, 'made as the real user')
        self.assertEqual(leave.employee_id, emp)
        request = leave.approval_request_id
        self.assertTrue(request, 'it goes through the normal leave approval')
        seats = request.step_ids.filtered('included').seat_ids
        self.assertEqual(seats.acting_user_id, self.boss_user)
        self.assertFalse(self._row(self.hr, emp), 'waiting leave: not asked again')
        # the manager approves in Time off, as with any leave
        leave.with_user(self.boss_user).action_approve()
        leave.invalidate_recordset()
        self.assertEqual(leave.state, 'validate')
        self.assertFalse(self._row(self.hr, emp))

    def test_04_leave_with_no_approval_is_approved_by_the_leave_module(self):
        emp = self._emp('DEMO TS2 Leave B')
        self._shift(emp)
        res = self.Flow.with_user(self.hr).convert_to_leave(
            [self._leave_item(emp, self.t_none)])[0]
        self.assertTrue(res['ok'], res)
        self.assertEqual(res['outcome'], 'approved')
        leave = self.Mark.sudo().browse(res['mark_id']).leave_id
        self.assertEqual(leave.state, 'validate')
        self.assertFalse(leave.approval_request_id, 'no route for a kind nobody approves')
        self.assertFalse(self._row(self.hr, emp))

    def test_05_refused_or_withdrawn_leave_brings_the_day_back(self):
        emp = self._emp('DEMO TS2 Leave C')
        self._shift(emp)
        res = self.Flow.with_user(self.hr).convert_to_leave(
            [self._leave_item(emp, self.t_manager)])[0]
        leave = self.Mark.sudo().browse(res['mark_id']).leave_id
        self.assertFalse(self._row(self.hr, emp))
        leave.with_user(self.boss_user).action_refuse()
        leave.invalidate_recordset()
        self.assertEqual(leave.state, 'refuse')
        self.assertTrue(self._row(self.hr, emp), 'refused: the day is back')
        # withdrawn with Undo: the leave module's own withdraw, then back
        emp2 = self._emp('DEMO TS2 Leave D')
        self._shift(emp2)
        res2 = self.Flow.with_user(self.hr).convert_to_leave(
            [self._leave_item(emp2, self.t_manager)])[0]
        leave2 = self.Mark.sudo().browse(res2['mark_id']).leave_id
        undo = self.Flow.with_user(self.hr).undo_day_marks([res2['mark_id']])[0]
        self.assertTrue(undo['ok'], undo)
        leave2.invalidate_recordset()
        self.assertIn(leave2.state, ('cancel', 'refuse'))
        self.assertTrue(self._row(self.hr, emp2), 'withdrawn: the day is back')

    def test_06_the_balance_moves_only_when_the_leave_module_moves_it(self):
        emp = self._emp('DEMO TS2 Balance')
        self._shift(emp)
        alloc = self.env['hr.leave.allocation'].sudo().create({
            'name': 'DEMO TS2 allocation', 'employee_id': emp.id,
            'holiday_status_id': self.t_counted.id, 'number_of_days': 5,
            'date_from': date(self.day.year, 1, 1), 'allocation_type': 'regular'})
        if alloc.state != 'validate':
            alloc.action_approve()
        Timeoff = self.env['pb.timeoff'].sudo()

        def numbers():
            return Timeoff._pb_ledger_numbers([emp.id], [self.t_counted.id])[(emp.id, self.t_counted.id)]

        before = numbers()
        self.assertEqual(before['left'], 5)
        pv = self.Flow.with_user(self.hr).leave_preview(
            emp.id, self.day.isoformat(), self.t_counted.id, 'full')
        self.assertTrue(pv['ok'], pv)
        self.assertIn('5 days left now', pv['balance'])
        self.assertIn('4 days after approval', pv['balance'])
        res = self.Flow.with_user(self.hr).convert_to_leave(
            [self._leave_item(emp, self.t_counted)])[0]
        self.assertTrue(res['ok'], res)
        waiting = numbers()
        self.assertEqual(waiting['left'], 5, 'waiting: the balance has not moved')
        self.assertEqual(waiting['waiting'], 1)
        leave = self.Mark.sudo().browse(res['mark_id']).leave_id
        leave.with_user(self.boss_user).action_approve()
        self.env.invalidate_all()
        self.assertEqual(numbers()['left'], 4, 'approved: the leave module took one day')

    def test_07_half_day_leave_keeps_the_row(self):
        emp = self._emp('DEMO TS2 Half')
        self._shift(emp)
        kinds = self.Flow.with_user(self.hr).leave_kinds(emp.id, self.day.isoformat())['kinds']
        half = [k for k in kinds if k['id'] == self.t_half.id]
        self.assertTrue(half and half[0]['half_ok'])
        res = self.Flow.with_user(self.hr).convert_to_leave(
            [self._leave_item(emp, self.t_half, part='am')])[0]
        self.assertTrue(res['ok'], res)
        self.assertTrue(res['stays'])
        leave = self.Mark.sudo().browse(res['mark_id']).leave_id
        self.assertTrue(leave.request_unit_half)
        self.assertTrue(self._row(self.hr, emp), 'the other half still needs times')
        # a whole-day kind refuses half a day with a plain sentence
        bad = self.Flow.with_user(self.hr).convert_to_leave(
            [self._leave_item(emp, self.t_manager, part='pm')])[0]
        self.assertFalse(bad['ok'])
        self.assertEqual(bad['message'], 'This kind of leave is taken in whole days.')

    # =================================================================== 8
    def test_08_day_off_cancels_the_shift_with_a_reason_and_undo_restores_it(self):
        emp = self._emp('DEMO TS2 Off')
        shift = self._shift(emp)
        start, end = shift.start_datetime, shift.end_datetime
        gone = self.Flow.with_user(self.hr).mark_day_off(
            [self._reason_item(emp, 'public_holiday')])[0]
        self.assertFalse(gone['ok'], 'no "Public holiday" reason any more (fix round B1)')
        self.assertEqual(gone['message'], 'Pick a reason.')
        res = self.Flow.with_user(self.hr).mark_day_off(
            [self._reason_item(emp, 'swapped')])[0]
        self.assertTrue(res['ok'], res)
        shift.invalidate_recordset()
        self.assertEqual(shift.state, 'cancelled')
        self.assertEqual(shift.pb_off_reason, 'swapped')
        self.assertEqual(self.Mark.sudo().browse(res['mark_id']).via, 'roster')
        tracked = shift.message_ids.tracking_value_ids.filtered(
            lambda t: t.field_id.name == 'pb_off_reason')
        self.assertTrue(tracked, 'the reason is in the shift history')
        self.assertEqual(tracked[0].create_uid, self.hr)
        self.assertFalse(self._row(self.hr, emp))
        # Other needs a note
        emp2 = self._emp('DEMO TS2 Off other')
        self._shift(emp2)
        bad = self.Flow.with_user(self.hr).mark_day_off([self._reason_item(emp2, 'other')])[0]
        self.assertEqual(bad['message'], 'Write a short note for Other.')
        # Undo puts the shift back exactly
        undo = self.Flow.with_user(self.hr).undo_day_marks([res['mark_id']])[0]
        self.assertTrue(undo['ok'], undo)
        shift.invalidate_recordset()
        self.assertEqual(shift.state, 'published')
        self.assertEqual((shift.start_datetime, shift.end_datetime), (start, end))
        self.assertFalse(shift.pb_off_reason)
        self.assertTrue(self._row(self.hr, emp), 'the day is back')

    # =================================================================== 9
    def test_09_absent_is_recorded_and_close_shows_it_dealt_with(self):
        emp = self._emp('DEMO TS2 Absent')
        shift = self._shift(emp)
        res = self.Flow.with_user(self.att_officer).mark_absent(
            [self._reason_item(emp, 'unpaid_agreed')])[0]
        self.assertTrue(res['ok'], res)
        mark = self.Mark.sudo().browse(res['mark_id'])
        self.assertEqual((mark.kind, mark.reason_code, mark.marked_by_id),
                         ('absent', 'unpaid_agreed', self.att_officer))
        self.assertTrue(mark.marked_at)
        self.assertEqual(shift.state, 'published', 'the roster is untouched')
        self.assertFalse(self.env['hr.attendance'].search([('employee_id', '=', emp.id)]),
                         'no hours are made')
        self.assertFalse(self._row(self.hr, emp))
        if 'pb.close' in self.env:
            rows, _s, _t = self.env['pb.close'].sudo()._classify(
                emp, self.day, self.day, [self.day], self.today)
            self.assertTrue(any(r['kind'] == 'missing_punch' for r in rows),
                            'Close still sees the missing punch')
        # the time review flags the day
        if 'pb.time.review' in self.env:
            amap = self.Mark._absent_map(emp.ids, self.day, self.day)
            self.assertEqual(amap[(emp.id, self.day.isoformat())], 'Unpaid day agreed')
        # undo clears it
        undo = self.Flow.with_user(self.att_officer).undo_day_marks([mark.id])[0]
        self.assertTrue(undo['ok'], undo)
        self.assertTrue(self._row(self.hr, emp))
        self.assertFalse(self.Mark._absent_map(emp.ids, self.day, self.day))

    # =================================================================== 10
    def test_10_a_locked_day_is_refused_for_all_three(self):
        if 'pb.wf.lock' not in self.env:
            self.skipTest('pb_close is not installed')
        emp = self._emp('DEMO TS2 Locked')
        shift = self._shift(emp)
        self.env['pb.wf.lock'].sudo().create({'company_id': self.company.id, 'date': self.day})
        msg = ('This day is already sent to payroll. Reopen it in '
               'Close & send to payroll first.')
        for res in (
            self.Flow.with_user(self.hr).convert_to_leave([self._leave_item(emp, self.t_manager)])[0],
            self.Flow.with_user(self.hr).mark_day_off([self._reason_item(emp, 'swapped')])[0],
            self.Flow.with_user(self.hr).mark_absent([self._reason_item(emp, 'no_show')])[0],
        ):
            self.assertFalse(res['ok'])
            self.assertEqual(res['message'], msg)
        self.assertEqual(shift.state, 'published')
        self.assertFalse(self.Leave.sudo().search([('employee_id', '=', emp.id)]))

    # =================================================================== 11
    def test_11_one_bad_row_in_a_batch_of_three(self):
        a, b, c = (self._emp('DEMO TS2 Batch %s' % n) for n in 'ABC')
        for e in (a, b, c):
            self._shift(e)
        res = self.Flow.with_user(self.hr).mark_absent([
            self._reason_item(a, 'no_show'),
            self._reason_item(b, 'other'),
            self._reason_item(c, 'no_show')])
        self.assertEqual([r['ok'] for r in res], [True, False, True])
        self.assertEqual(res[1]['message'], 'Write a short note for Other.')
        self.assertTrue(self._row(self.hr, b))
        self.assertFalse(self._row(self.hr, a))
        # leave in bulk: one person cannot take this kind (another company's
        # kind), the others can
        other = self.env['res.company'].create({'name': 'DEMO TS2 Kind Co'})
        foreign = self.env['hr.leave.type'].create({
            'name': 'DEMO TS2 Foreign kind', 'requires_allocation': False,
            'leave_validation_type': 'manager', 'company_id': other.id})
        d, e2 = self._emp('DEMO TS2 Batch D'), self._emp('DEMO TS2 Batch E')
        for e in (d, e2):
            self._shift(e)
        res = self.Flow.with_user(self.hr).convert_to_leave([
            self._leave_item(d, self.t_manager), self._leave_item(e2, foreign)])
        self.assertTrue(res[0]['ok'], res[0])
        self.assertFalse(res[1]['ok'])
        self.assertEqual(res[1]['message'], 'DEMO TS2 Batch E cannot take DEMO TS2 Foreign kind.')
        self.assertFalse(self.Leave.sudo().search([('employee_id', '=', e2.id)]))

    # =================================================================== 12
    def test_12_stale_row_already_dealt_with(self):
        emp = self._emp('DEMO TS2 Stale')
        self._shift(emp)
        first = self.Flow.with_user(self.hr).mark_absent([self._reason_item(emp, 'no_show')])[0]
        self.assertTrue(first['ok'])
        again = self.Flow.with_user(self.hr2).mark_day_off([self._reason_item(emp, 'swapped')])[0]
        self.assertFalse(again['ok'])
        self.assertTrue(again['stale'])
        self.assertEqual(self.Mark.sudo().search_count([('employee_id', '=', emp.id)]), 1)

    # =================================================================== 13
    def test_13_undo_rules(self):
        emp = self._emp('DEMO TS2 Undo')
        self._shift(emp)
        res = self.Flow.with_user(self.hr).mark_absent([self._reason_item(emp, 'no_show')])[0]
        mark = self.Mark.sudo().browse(res['mark_id'])
        other = self.Flow.with_user(self.hr2).undo_day_marks([mark.id])[0]
        self.assertFalse(other['ok'])
        # check 2 F4.4: one neutral sentence, the same as for an id that
        # does not exist — it never tells that a record exists
        self.assertEqual(other['message'], 'You cannot undo this.')
        missing = self.Flow.with_user(self.hr2).undo_day_marks([mark.id + 100000, 'x'])
        self.assertEqual([m['message'] for m in missing], ['You cannot undo this.'] * 2)
        mark._sealed().write({'marked_at': datetime.now() - timedelta(minutes=11)})
        late = self.Flow.with_user(self.hr).undo_day_marks([mark.id])[0]
        self.assertFalse(late['ok'])
        self.assertIn('10 minutes', late['message'])
        mark._sealed().write({'marked_at': datetime.now()})
        if 'pb.wf.lock' in self.env:
            lock = self.env['pb.wf.lock'].sudo().create(
                {'company_id': self.company.id, 'date': self.day})
            locked = self.Flow.with_user(self.hr).undo_day_marks([mark.id])[0]
            self.assertFalse(locked['ok'])
            self.assertIn('sent to payroll', locked['message'])
            lock.unlink()
        recent = self.Flow.with_user(self.hr).recent_fixes()
        self.assertIn('m%s' % mark.id, [r['key'] for r in recent])
        ok = self.Flow.with_user(self.hr).undo_day_marks([mark.id])[0]
        self.assertTrue(ok['ok'], ok)
        self.assertTrue(mark.undone)
        again = self.Flow.with_user(self.hr).undo_day_marks([mark.id])[0]
        self.assertFalse(again['ok'])

    # =================================================================== 14
    def test_14_another_company_is_refused(self):
        other = self.env['res.company'].create({'name': 'DEMO TS2 Other Co'})
        tmpl_b = self.env['hr.shift.template'].create({
            'name': 'DEMO TS2 B Day', 'code': 'DEMOTS2B', 'start_hour': 8.0,
            'end_hour': 16.0, 'shift_type': 'morning', 'company_id': other.id})
        emp_b = self._emp('DEMO TS2 Company B', company=other)
        shift_b = self._shift(emp_b, company=other, tmpl=tmpl_b)
        user_a = self._user('demo_ts2_a_only', [
            'hr_holidays.group_hr_holidays_user', 'hr_attendance.group_hr_attendance_manager'],
            company=self.company)
        for res in (
            self.Flow.with_user(user_a).convert_to_leave([self._leave_item(emp_b, self.t_manager)])[0],
            self.Flow.with_user(user_a).mark_day_off([self._reason_item(emp_b, 'swapped')])[0],
            self.Flow.with_user(user_a).mark_absent([self._reason_item(emp_b, 'no_show')])[0],
        ):
            self.assertFalse(res['ok'])
            self.assertEqual(res['message'], "You cannot change this person's days.")
        self.assertEqual(shift_b.state, 'published')
        self.assertFalse(self.Mark.sudo().search([('employee_id', '=', emp_b.id)]))

    # =================================================================== 15
    def test_15_the_record_is_sealed(self):
        emp = self._emp('DEMO TS2 Seal')
        self._shift(emp)
        res = self.Flow.with_user(self.hr).mark_absent([self._reason_item(emp, 'no_show')])[0]
        mark = self.Mark.browse(res['mark_id'])
        with self.assertRaises(AccessError):
            mark.with_user(self.hr).write({'reason_code': 'other'})
        with self.assertRaises(AccessError):
            self.Mark.with_user(self.hr).create({
                'employee_id': emp.id, 'date': self.day, 'kind': 'absent',
                'company_id': self.company.id})
        with self.assertRaises(AccessError):
            mark.with_user(self.hr).unlink()
        # even with full rights, never without the seal
        with self.assertRaises(AccessError):
            mark.sudo().write({'undone': True})

    # =========================================================== fix round 1
    # ------------------------------------------------------------ A1
    def test_16_officers_mark_a_day_off_through_the_row_only(self):
        """Owner A1: an HR / payroll officer with no roster rights marks a
        day off from the row; the roster's own rights are NOT widened."""
        emp = self._emp('DEMO TS2 A1')
        shift = self._shift(emp)
        Shift = self.env['hr.shift.planning']
        self.assertFalse(Shift.browse(shift.id).with_user(self.att_officer)._filtered_access('write'),
                         'the officer still cannot change the roster')
        res = self.Flow.with_user(self.att_officer).mark_day_off(
            [self._reason_item(emp, 'roster_wrong')])[0]
        self.assertTrue(res['ok'], res)
        shift.invalidate_recordset()
        self.assertEqual((shift.state, shift.pb_off_reason), ('cancelled', 'roster_wrong'))
        mark = self.Mark.sudo().browse(res['mark_id'])
        self.assertEqual((mark.via, mark.marked_by_id), ('officer', self.att_officer))
        tracked = shift.message_ids.tracking_value_ids.filtered(
            lambda t: t.field_id.name == 'pb_off_reason')
        self.assertEqual(tracked[:1].create_uid, self.att_officer, 'the history names the officer')
        with self.assertRaises(AccessError):
            Shift.browse(shift.id).with_user(self.att_officer).write({'pb_off_note': 'x'})
        self.assertFalse(self._row(self.hr, emp))
        # Undo by the same officer, with the same narrow write
        undo = self.Flow.with_user(self.att_officer).undo_day_marks([mark.id])[0]
        self.assertTrue(undo['ok'], undo)
        shift.invalidate_recordset()
        self.assertEqual(shift.state, 'published')
        self.assertTrue(self._row(self.hr, emp))
        # own day still refused
        me = self._emp('DEMO TS2 A1 me', user=self.att_officer)
        self._shift(me)
        own = self.Flow.with_user(self.att_officer).mark_day_off([self._reason_item(me, 'swapped')])[0]
        self.assertFalse(own['ok'])
        self.assertIn('your own day', own['message'])

    # ------------------------------------------------------------ A2
    def test_17_a_line_manager_converts_a_report_day_to_leave(self):
        emp = self._emp('DEMO TS2 A2 report')
        self._shift(emp)
        mgr = self.Flow.with_user(self.boss_user)
        kinds = mgr.leave_kinds(emp.id, self.day.isoformat())['kinds']
        self.assertIn(self.t_hr.id, [k['id'] for k in kinds])
        pv = mgr.leave_preview(emp.id, self.day.isoformat(), self.t_hr.id, 'full')
        self.assertTrue(pv['ok'] and not pv['blocked'], pv)
        res = mgr.convert_to_leave([self._leave_item(emp, self.t_hr)])[0]
        self.assertTrue(res['ok'], res)
        self.assertEqual(res['outcome'], 'waiting')
        mark = self.Mark.sudo().browse(res['mark_id'])
        leave = mark.leave_id
        self.assertEqual(mark.via, 'manager')
        self.assertEqual(leave.state, 'confirm', 'nothing is approved here')
        self.assertEqual(leave.create_uid, self.boss_user, 'the request records who filed it')
        self.assertIn('DEMO TS2 BOSS', leave.sudo().private_name or '')
        self.assertTrue(leave.pb_backdated, 'a past day: written down as entered late')
        seats = leave.approval_request_id.step_ids.filtered('included').seat_ids
        self.assertEqual(seats.acting_user_id, self.hr2, 'the normal route: HR lead')
        self.assertFalse(self._row(self.hr, emp))
        leave.with_user(self.hr2).action_approve()
        leave.invalidate_recordset()
        self.assertEqual(leave.state, 'validate')
        # a route whose only step is the manager themself: the independence
        # rule means nobody could ever approve it — said before saving, and
        # nothing is made
        emp2 = self._emp('DEMO TS2 A2 report 2')
        self._shift(emp2)
        pv = mgr.leave_preview(emp2.id, self.day.isoformat(), self.t_manager.id, 'full')
        self.assertTrue(pv['blocked'])
        self.assertIn('nobody else is set to approve it', pv['block_reason'])
        bad = mgr.convert_to_leave([self._leave_item(emp2, self.t_manager)])[0]
        self.assertFalse(bad['ok'])
        self.assertIn('nobody else is set to approve it', bad['message'])
        self.assertFalse(self.Leave.sudo().search([('employee_id', '=', emp2.id)]))
        # undo by the manager: the leave module's own withdraw
        emp3 = self._emp('DEMO TS2 A2 report 3')
        self._shift(emp3)
        res3 = mgr.convert_to_leave([self._leave_item(emp3, self.t_hr)])[0]
        self.assertTrue(res3['ok'], res3)
        undo = mgr.undo_day_marks([res3['mark_id']])[0]
        self.assertTrue(undo['ok'], undo)
        self.assertIn(self.Mark.sudo().browse(res3['mark_id']).leave_id.state, ('cancel', 'refuse'))

    def test_18_a_line_manager_only_for_direct_reports(self):
        other_boss = self.Emp.create({'name': 'DEMO TS2 Other boss', 'company_id': self.company.id})
        stranger = self.Emp.create({'name': 'DEMO TS2 Not my report', 'tz': 'UTC',
                                    'company_id': self.company.id, 'parent_id': other_boss.id})
        self._shift(stranger)
        mgr = self.Flow.with_user(self.boss_user)
        res = mgr.convert_to_leave([self._leave_item(stranger, self.t_hr)])[0]
        self.assertFalse(res['ok'])
        self.assertEqual(res['message'], "You cannot change this person's days.")
        with self.assertRaises(AccessError):
            mgr.leave_kinds(stranger.id, self.day.isoformat())
        with self.assertRaises(AccessError):
            self.env['pb.timeoff'].with_user(self.boss_user)._pb_file_for_report(
                stranger, self.t_hr, self.day, self.day)
        # the manager's own day: nothing
        self._shift(self.boss)
        own = self._row(self.boss_user, self.boss)
        if own:
            self.assertFalse(own[0]['acts']['leave'])
        res = mgr.convert_to_leave([self._leave_item(self.boss, self.t_hr)])[0]
        self.assertFalse(res['ok'])
        self.assertFalse(self.Leave.sudo().search([('employee_id', '=', self.boss.id)]))
        # the narrow path is private: no RPC name
        self.assertTrue(self.env['pb.timeoff']._pb_file_for_report.__name__.startswith('_'))

    # ------------------------------------------------------------ B2
    def test_19_hr_and_payroll_managers_without_time_off_rights(self):
        emp = self._emp('DEMO TS2 B2')
        self._shift(emp)
        xmlids = ['hr.group_hr_manager']
        if self.env.ref('om_hr_payroll.group_hr_payroll_manager', raise_if_not_found=False):
            xmlids.append('om_hr_payroll.group_hr_payroll_manager')
        for n, xmlid in enumerate(xmlids):
            user = self._user('demo_ts2_b2_%s' % n, [xmlid, 'hr_attendance.group_hr_attendance_officer'])
            self.assertFalse(user.has_group('hr_holidays.group_hr_holidays_user'))
            acts = self._row(user, emp)[0]['acts']
            self.assertFalse(acts['leave'], '%s: the link stays hidden' % xmlid)
            res = self.Flow.with_user(user).convert_to_leave([self._leave_item(emp, self.t_hr)])[0]
            self.assertFalse(res['ok'])
            self.assertEqual(res['message'], 'You cannot request leave for this person.')
            with self.assertRaisesRegex(AccessError, 'You cannot request leave for this person.'):
                self.Flow.with_user(user).leave_kinds(emp.id, self.day.isoformat())
            self.assertFalse(user.has_group('hr_holidays.group_hr_holidays_user'),
                             'their leave rights are not widened')

    # ------------------------------------------------------------ B3
    def test_20_plain_sentences_for_leave_problems(self):
        emp = self._emp('DEMO TS2 B3')
        self._shift(emp)
        label = self.Flow._day_label(self.day)
        # nothing left of a kind counted against a balance
        pv = self.Flow.with_user(self.hr).leave_preview(
            emp.id, self.day.isoformat(), self.t_counted.id, 'full')
        self.assertTrue(pv['blocked'], pv)
        self.assertEqual(pv['block_reason'], 'DEMO TS2 B3 has no DEMO TS2 Annual left.')
        res = self.Flow.with_user(self.hr).convert_to_leave([self._leave_item(emp, self.t_counted)])[0]
        self.assertEqual(res['message'], 'DEMO TS2 B3 has no DEMO TS2 Annual left.')
        # already has leave that day (an approved half day keeps the row)
        self.env['pb.timeoff'].with_user(self.hr).apply_on_behalf(
            emp.id, self.t_half.id, self.day, self.day, period_from='am', period_to='am')
        self.assertTrue(self._row(self.hr, emp), 'half a day: the row stays')
        pv = self.Flow.with_user(self.hr).leave_preview(
            emp.id, self.day.isoformat(), self.t_hr.id, 'full')
        self.assertEqual(pv['block_reason'], 'DEMO TS2 B3 already has leave on %s.' % label)
        res = self.Flow.with_user(self.hr).convert_to_leave([self._leave_item(emp, self.t_hr)])[0]
        self.assertEqual(res['message'], 'DEMO TS2 B3 already has leave on %s.' % label)
        # the case comes from FACTS, never from the leave module's words
        # (check 2 F2): whatever the message says, the sentence is ours
        plain = self.Flow._leave_refusal
        self.assertEqual(plain('Any words at all', emp, self.day, self.t_hr),
                         'DEMO TS2 B3 already has leave on %s.' % label)
        emp2 = self._emp('DEMO TS2 B3 second')
        days_kind = self.t_counted.copy()
        days_kind.name = 'DEMO TS2 Extra Days'
        self.assertEqual(plain('Any words at all', emp2, self.day, days_kind),
                         'DEMO TS2 B3 second has no DEMO TS2 Extra Days left.')
        self.assertEqual(plain('The employee does not have enough extra hours.',
                               emp2, self.day, self.t_hr),
                         'This leave could not be saved. Open Time off to see why.',
                         'a kind not counted against a balance is never "no days left"')
        if 'pb.wf.lock' in self.env:
            lock = self.env['pb.wf.lock'].sudo().create(
                {'company_id': self.company.id, 'date': self.day})
            self.assertEqual(plain('', emp2, self.day, self.t_hr),
                             'Leave cannot be changed for this day: it is sent to payroll.')
            lock.unlink()
        self.assertEqual(plain(AccessError('x'), emp2, self.day, self.t_hr),
                         'You cannot request leave for this person.')

    # ------------------------------------------------------------ B4
    def test_21_bulk_leave_lists_only_kinds_someone_can_take(self):
        a, b = self._emp('DEMO TS2 B4 a'), self._emp('DEMO TS2 B4 b')
        alloc = self.env['hr.leave.allocation'].sudo().create({
            'name': 'DEMO TS2 B4 allocation', 'employee_id': a.id,
            'holiday_status_id': self.t_counted.id, 'number_of_days': 3,
            'date_from': date(self.day.year, 1, 1), 'allocation_type': 'regular'})
        if alloc.state != 'validate':
            alloc.action_approve()
        data = self.Flow.with_user(self.hr).leave_kinds_many([a.id, b.id])
        by = {k['id']: k for k in data['kinds']}
        self.assertEqual(data['people'], 2)
        self.assertEqual(by[self.t_counted.id]['ok'], [a.id])
        self.assertEqual(by[self.t_counted.id]['empty'], [b.id])
        self.assertEqual(data['kinds'][0]['people'], 2, 'the kind most can take comes first')
        self.assertNotEqual(data['kinds'][0]['id'], self.t_counted.id)
        # a kind nobody can take is not listed
        nobody = self.env['hr.leave.type'].create({
            'name': 'DEMO TS2 Nobody has days', 'requires_allocation': True,
            'leave_validation_type': 'hr', 'company_id': self.company.id})
        data = self.Flow.with_user(self.hr).leave_kinds_many([a.id, b.id])
        self.assertNotIn(nobody.id, [k['id'] for k in data['kinds']])
        # a line manager: only their direct reports count
        other = self.Emp.create({'name': 'DEMO TS2 B4 other', 'company_id': self.company.id})
        data = self.Flow.with_user(self.boss_user).leave_kinds_many([a.id, other.id])
        self.assertEqual(data['people'], 1)

    # ------------------------------------------------------------ B5
    def test_22_waiting_leave_hides_the_persons_own_day(self):
        syd = 'Australia/Sydney'
        zone = pytz.timezone(syd)
        emp = self.Emp.create({'name': 'DEMO TS2 B5 Sydney', 'tz': syd, 'company_id': self.company.id,
                               'parent_id': self.boss.id, 'leave_manager_id': self.boss_user.id})
        cal = self.env['resource.calendar'].create({'name': 'DEMO TS2 Sydney week', 'tz': syd,
                                                    'company_id': self.company.id})
        emp.resource_calendar_id = cal
        mon = self.day - timedelta(days=self.day.weekday() + 7)
        days = [mon + timedelta(days=i) for i in range(3)]

        def local_shift(d, h0, hours):
            start = zone.localize(datetime.combine(d, time(h0, 0))).astimezone(pytz.utc).replace(tzinfo=None)
            return self.env['hr.shift.planning'].create({
                'employee_id': emp.id, 'shift_template_id': self.tmpl.id, 'date': d,
                'start_datetime': start, 'end_datetime': start + timedelta(hours=hours),
                'state': 'published', 'company_id': self.company.id})
        for d in days:
            local_shift(d, 8, 8)
        def rows():
            data = self.Flow.with_user(self.hr).get_control_data(days[0].isoformat(), days[-1].isoformat())
            return sorted(r['date'] for r in data['exceptions']
                          if r['employee_id'] == emp.id and r['kind'] == 'missing_punch')
        self.assertEqual(rows(), [d.isoformat() for d in days])
        res = self.Flow.with_user(self.hr).convert_to_leave(
            [self._leave_item(emp, self.t_hr, d=days[1])])[0]
        self.assertTrue(res['ok'], res)
        leave = self.Mark.sudo().browse(res['mark_id']).leave_id
        self.assertLess(leave.date_from.date(), days[1], 'in UTC the leave starts the day before')
        self.assertEqual(rows(), [days[0].isoformat(), days[2].isoformat()],
                         'only Tuesday leaves the list')
        # a night shift (22:00 to 06:00): the leave on its day hides it, the
        # next day stays
        night = self._emp('DEMO TS2 B5 night')
        night.write({'tz': syd, 'resource_calendar_id': cal.id})
        for d in days[:2]:
            start = zone.localize(datetime.combine(d, time(22, 0))).astimezone(pytz.utc).replace(tzinfo=None)
            self.env['hr.shift.planning'].create({
                'employee_id': night.id, 'shift_template_id': self.tmpl.id, 'date': d,
                'start_datetime': start, 'end_datetime': start + timedelta(hours=8),
                'state': 'published', 'company_id': self.company.id})
        self.env['pb.timeoff'].with_user(self.hr).apply_on_behalf(
            night.id, self.t_hr.id, days[1], days[1])
        data = self.Flow.with_user(self.hr).get_control_data(days[0].isoformat(), days[-1].isoformat())
        left = sorted(r['date'] for r in data['exceptions']
                      if r['employee_id'] == night.id and r['kind'] == 'missing_punch')
        self.assertEqual(left, [days[0].isoformat()],
                         "Tuesday's leave hides Tuesday's night shift, not Monday's")

    # ------------------------------------------------------------ B6
    def test_23_waiting_leave_filed_elsewhere_and_undo_after_an_approver(self):
        emp = self._emp('DEMO TS2 B6 elsewhere')
        self._shift(emp)
        self.env['pb.timeoff'].with_user(self.hr).apply_on_behalf(
            emp.id, self.t_hr.id, self.day, self.day)
        self.assertFalse(self._row(self.hr, emp), 'waiting leave from Time off: hidden here')
        if 'pb.close' in self.env:
            rows, _s, _t = self.env['pb.close'].sudo()._classify(
                emp, self.day, self.day, [self.day], self.today)
            self.assertTrue(any(r['kind'] == 'missing_punch' for r in rows),
                            'it stays on Close & send to payroll until decided')
        # undo refused once an approver has acted (first of two steps)
        emp2 = self._emp('DEMO TS2 B6 undo')
        self._shift(emp2)
        res = self.Flow.with_user(self.hr).convert_to_leave([self._leave_item(emp2, self.t_both)])[0]
        self.assertTrue(res['ok'], res)
        leave = self.Mark.sudo().browse(res['mark_id']).leave_id
        leave.with_user(self.boss_user).action_approve()
        leave.invalidate_recordset()
        self.assertNotEqual(leave.state, 'validate')
        undo = self.Flow.with_user(self.hr).undo_day_marks([res['mark_id']])[0]
        self.assertFalse(undo['ok'])
        self.assertEqual(undo['message'], 'Already being approved. Open Time off to withdraw it.')
        self.assertNotIn(leave.state, ('cancel', 'refuse'))

    def test_24_same_row_twice_in_one_call(self):
        emp = self._emp('DEMO TS2 Twice')
        self._shift(emp)
        res = self.Flow.with_user(self.hr).mark_day_off([
            self._reason_item(emp, 'swapped'), self._reason_item(emp, 'swapped')])
        self.assertTrue(res[0]['ok'], res[0])
        self.assertFalse(res[1]['ok'])
        self.assertEqual(res[1]['message'], 'Someone already dealt with this day. The list will refresh.')

    # ------------------------------------------------------------ B1
    def test_25_a_paid_public_holiday_is_not_asked_about(self):
        if 'pb.clock.payroll' not in self.env:
            self.skipTest('pb_attendance_policy is not installed')
        emp = self._emp('DEMO TS2 Holiday')
        shift = self._shift(emp)
        Leaves = self.env['resource.calendar.leaves'].sudo()
        vals = {'name': 'DEMO TS2 Public holiday', 'company_id': self.company.id,
                'calendar_id': False, 'resource_id': False, 'time_type': 'leave',
                'date_from': datetime.combine(self.day, time(0, 0)),
                'date_to': datetime.combine(self.day, time(23, 59, 59))}
        if 'pb_holiday_kind' in Leaves._fields:
            vals['pb_holiday_kind'] = 'public'
        Leaves.create(vals)
        self.assertIn(self.day.isoformat(),
                      self.env['pb.attendance.exception.engine']._holiday_map(emp, self.day, self.day)
                      .get(emp.id, set()))
        self.assertFalse(self._row(self.hr, emp), 'a paid holiday with no clock times is not a row')
        off = self.Flow.with_user(self.hr).mark_day_off([self._reason_item(emp, 'roster_wrong')])[0]
        self.assertFalse(off['ok'])
        self.assertEqual(off['message'], 'This day is a public holiday, so it stays paid. '
                                         'It cannot be marked as day off.')
        self.assertEqual(shift.state, 'published', 'the holiday shift is untouched')
        # absent and leave on that day (a stale screen, a direct call) say
        # the holiday too, never "someone already dealt with" (check 2 F4.3)
        absent = self.Flow.with_user(self.hr).mark_absent([self._reason_item(emp, 'no_show')])[0]
        self.assertFalse(absent['ok'])
        self.assertEqual(absent['message'], 'This day is a public holiday, so it stays paid. '
                                            'It cannot be marked as absent.')
        leave = self.Flow.with_user(self.hr).convert_to_leave([self._leave_item(emp, self.t_hr)])[0]
        self.assertFalse(leave['ok'])
        self.assertEqual(leave['message'], 'This day is a public holiday, so it stays paid. '
                                           'No leave is needed.')
        self.assertFalse(self.Mark.sudo().search([('employee_id', '=', emp.id)]))
        self.assertFalse(self.Leave.sudo().search([('employee_id', '=', emp.id)]))
        if 'pb.close' in self.env:
            rows, _s, _t = self.env['pb.close'].sudo()._classify(
                emp, self.day, self.day, [self.day], self.today)
            self.assertFalse([r for r in rows if r['kind'] == 'missing_punch'],
                             'not a missing punch on Close either')

    # =========================================================== fix round 2
    # ------------------------------------------------------------ F1
    def _path_company(self):
        """The test company on its leave approval paths (pb_leave_setup)."""
        if 'pb.leave.path' not in self.env or 'pb_lp_adopted' not in self.company._fields:
            self.skipTest('pb_leave_setup is not installed')
        self.company._lp_adopt()
        self.company.invalidate_recordset()
        self.assertTrue(self.company.pb_lp_adopted)

    def _agree(self, mgr, emp, lt, blocked):
        """Preview, single row, bulk and a direct call give the same answer."""
        pv = mgr.leave_preview(emp.id, self.day.isoformat(), lt.id, 'full')
        self.assertTrue(pv['ok'], pv)
        self.assertEqual(bool(pv['blocked']), blocked, pv)
        res = mgr.convert_to_leave([self._leave_item(emp, lt)])[0]
        self.assertEqual(res['ok'], not blocked, res)
        if blocked:
            self.assertEqual(res['message'], pv['block_reason'])
            self.assertFalse(self.Leave.sudo().search([('employee_id', '=', emp.id)]),
                             'nothing is saved')
            self.assertFalse(self.Mark.sudo().search([('employee_id', '=', emp.id)]))
        return pv, res

    def test_26_leave_paths_manager_then_hr_line_manager(self):
        """Check 2 F1: a line manager converting ONE row in a company on
        leave paths. "Their manager" is the person filing, so the route skips
        that step and goes on to HR — the box says so, the button works, and
        the box, the bulk bar and a direct call agree."""
        self._path_company()
        mgr = self.Flow.with_user(self.boss_user)
        emp = self._emp('DEMO TS2 F1 path report')
        self._shift(emp)
        pv, res = self._agree(mgr, emp, self.t_both, blocked=False)
        self.assertEqual(res['outcome'], 'waiting')
        leave = self.Mark.sudo().browse(res['mark_id']).leave_id
        self.assertEqual(leave.create_uid, self.boss_user)
        request = leave.sudo().approval_request_id
        self.assertTrue(request.kind_key.startswith('lp:'), 'routed by its leave path')
        manager_step = request.step_ids.filtered(lambda s: s.sequence == min(request.step_ids.mapped('sequence')))
        self.assertFalse(manager_step.included, '"Their manager" is skipped: the manager filed it')
        seats = request.step_ids.filtered('included').seat_ids
        self.assertEqual(seats.acting_user_id, self.hr2, 'it goes to HR')
        with self.assertRaises(Exception):
            leave.with_user(self.boss_user).action_approve()
        # the bulk bar, two reports at once: the same answer for each
        a, b = self._emp('DEMO TS2 F1 bulk a'), self._emp('DEMO TS2 F1 bulk b')
        for e in (a, b):
            self._shift(e)
        many = mgr.convert_to_leave([self._leave_item(a, self.t_both), self._leave_item(b, self.t_both)])
        self.assertEqual([r['ok'] for r in many], [True, True], many)
        # an HR officer who is also the person's line manager: the same
        self.boss_user.group_ids = [(4, self.env.ref('hr_holidays.group_hr_holidays_user').id)]
        c = self._emp('DEMO TS2 F1 officer-manager report')
        self._shift(c)
        pv, res = self._agree(mgr, c, self.t_both, blocked=False)

    def test_27_leave_paths_nobody_else_can_approve_is_refused(self):
        """Still refused, saving nothing, when the real save would leave the
        manager approving their own filing: a "Manager only" path, and the
        HR team that stands in for the manager is that same manager alone,
        while the independence rule is on."""
        self._path_company()
        role = self.env['biz.approval.role'].search([('key', '=', 'hr_lead')], limit=1)
        Resp = self.env['biz.approval.responsibility']
        Resp.search([('company_id', '=', self.company.id), ('role_id', '=', role.id)]).write(
            {'active': False})
        seat = Resp.create({'company_id': self.company.id, 'role_id': role.id, 'scope_key': '',
                            'scope_label': self.company.name, 'user_id': self.boss_user.id})
        mgr = self.Flow.with_user(self.boss_user)
        emp = self._emp('DEMO TS2 F1 alone')
        self._shift(emp)
        pv, res = self._agree(mgr, emp, self.t_manager, blocked=True)
        self.assertIn('nobody else is set to approve it', pv['block_reason'])
        many = mgr.convert_to_leave([self._leave_item(emp, self.t_manager)] * 2)
        self.assertEqual([r['ok'] for r in many], [False, False])
        self.assertFalse(self.Leave.sudo().search([('employee_id', '=', emp.id)]))
        # somebody else in that HR team: the save would ask them, and the
        # box agrees
        seat.pool_user_ids = [(4, self.hr2.id)]
        pv, res = self._agree(mgr, emp, self.t_manager, blocked=False)
        seats = self.Mark.sudo().browse(res['mark_id']).leave_id.sudo() \
            .approval_request_id.step_ids.filtered('included').seat_ids
        self.assertEqual(seats.acting_user_id, self.hr2)

    def test_28_no_path_company_box_and_save_agree(self):
        """A company on its plain leave route (no paths): "Their manager"
        is the manager filing, the independence rule is on, nobody else —
        refused before and at saving; a kind HR approves goes through."""
        if getattr(self.company, 'pb_lp_adopted', False):
            self.skipTest('this company is on leave paths')
        mgr = self.Flow.with_user(self.boss_user)
        emp = self._emp('DEMO TS2 F1 no path')
        self._shift(emp)
        self._agree(mgr, emp, self.t_manager, blocked=True)
        self._agree(mgr, emp, self.t_hr, blocked=False)

    # ------------------------------------------------------------ F2
    def test_29_plain_sentences_in_vietnamese(self):
        """Check 2 F2: the case is decided from facts, so a Vietnamese reader
        gets the same plain sentence, in Vietnamese; dates as the row shows
        them."""
        self.env['res.lang']._activate_lang('vi_VN')
        self.hr.lang = 'vi_VN'
        hr = self.Flow.with_user(self.hr).with_context(lang='vi_VN')
        emp = self._emp('DEMO TS2 F2 vi')
        self._shift(emp)
        # no balance
        pv = hr.leave_preview(emp.id, self.day.isoformat(), self.t_counted.id, 'full')
        self.assertTrue(pv['blocked'], pv)
        self.assertEqual(pv['block_reason'], 'DEMO TS2 F2 vi không còn DEMO TS2 Annual nào.')
        res = hr.convert_to_leave([self._leave_item(emp, self.t_counted)])[0]
        self.assertEqual(res['message'], 'DEMO TS2 F2 vi không còn DEMO TS2 Annual nào.')
        # kind not allowed (another company's kind)
        other = self.env['res.company'].create({'name': 'DEMO TS2 F2 Co'})
        foreign = self.env['hr.leave.type'].create({
            'name': 'DEMO TS2 F2 Foreign', 'requires_allocation': False,
            'leave_validation_type': 'hr', 'company_id': other.id})
        pv = hr.leave_preview(emp.id, self.day.isoformat(), foreign.id, 'full')
        self.assertEqual(pv['error'], 'DEMO TS2 F2 vi không được nghỉ loại DEMO TS2 F2 Foreign.')
        res = hr.convert_to_leave([self._leave_item(emp, foreign)])[0]
        self.assertEqual(res['message'], 'DEMO TS2 F2 vi không được nghỉ loại DEMO TS2 F2 Foreign.')
        # overlap: the row's own date label when the screen sends it, the
        # server's in the reader's language otherwise
        self.env['pb.timeoff'].with_user(self.hr).apply_on_behalf(
            emp.id, self.t_half.id, self.day, self.day, period_from='am', period_to='am')
        pv = hr.leave_preview(emp.id, self.day.isoformat(), self.t_hr.id, 'full',
                              day_label='Thứ 4 16 Tháng 12')
        self.assertEqual(pv['block_reason'], 'DEMO TS2 F2 vi đã có nghỉ phép vào Thứ 4 16 Tháng 12.')
        res = hr.convert_to_leave([dict(self._leave_item(emp, self.t_hr),
                                        day_label='Thứ 4 16 Tháng 12')])[0]
        self.assertEqual(res['message'], 'DEMO TS2 F2 vi đã có nghỉ phép vào Thứ 4 16 Tháng 12.')
        label = hr._day_label(self.day)
        res = hr.convert_to_leave([self._leave_item(emp, self.t_hr)])[0]
        self.assertEqual(res['message'], 'DEMO TS2 F2 vi đã có nghỉ phép vào %s.' % label)
        self.assertFalse(self.Mark.sudo().search([('employee_id', '=', emp.id)]))

    # ------------------------------------------------------------ F3
    def _two_shifts(self, name):
        emp = self._emp(name)
        first = self._shift(emp, hours=(7, 11))
        second = self._shift(emp, hours=(13, 17))
        rows = sorted(self._row(self.hr, emp), key=lambda r: r['shift_id'])
        self.assertEqual([r['shift_id'] for r in rows], [first.id, second.id])
        return emp, first, second, rows

    def _row_item(self, row, **extra):
        return dict({'employee_id': row['employee_id'], 'date': row['date'],
                     'kind': row['kind'], 'row_key': row['row_key']}, **extra)

    def test_30_two_unworked_shifts_on_one_day(self):
        """Check 2 F3: one person, two shifts with no clock times on one day.
        Every row has its own key (the list never goes blank); day off acts
        on the shift of its own row; absent and leave are per day."""
        emp, first, second, rows = self._two_shifts('DEMO TS2 F3 split')
        data = self.Flow.with_user(self.hr).get_control_data(
            self.day.isoformat(), self.day.isoformat())
        keys = [r['row_key'] for r in data['exceptions']]
        self.assertEqual(len(keys), len(set(keys)), 'every row key is unique')
        self.assertTrue(rows[1]['row_key'].endswith('-s%d' % second.id))
        again = sorted(self._row(self.hr, emp), key=lambda r: r['shift_id'])
        self.assertEqual([r['row_key'] for r in again], [r['row_key'] for r in rows], 'stable')
        # day off on the SECOND row cancels the second shift only
        off = self.Flow.with_user(self.hr).mark_day_off(
            [self._row_item(rows[1], reason_code='swapped')])[0]
        self.assertTrue(off['ok'], off)
        self.assertFalse(off['whole_day'])
        (first | second).invalidate_recordset()
        self.assertEqual((first.state, second.state), ('published', 'cancelled'))
        left = self._row(self.hr, emp)
        self.assertEqual([r['shift_id'] for r in left], [first.id])
        # pressing the second row again (a stale screen): it is gone, said
        # as such, and the first shift is untouched
        again = self.Flow.with_user(self.hr).mark_day_off(
            [self._row_item(rows[1], reason_code='swapped')])[0]
        self.assertFalse(again['ok'])
        self.assertTrue(again['stale'])
        first.invalidate_recordset()
        self.assertEqual(first.state, 'published')
        # pressing it on the first row cancels the first
        off1 = self.Flow.with_user(self.hr).mark_day_off(
            [self._row_item(rows[0], reason_code='swapped')])[0]
        self.assertTrue(off1['ok'], off1)
        first.invalidate_recordset()
        self.assertEqual(first.state, 'cancelled')
        self.assertFalse(self._row(self.hr, emp))
        # undo each: each shift back
        for res in (off, off1):
            self.assertTrue(self.Flow.with_user(self.hr).undo_day_marks([res['mark_id']])[0]['ok'])
        (first | second).invalidate_recordset()
        self.assertEqual((first.state, second.state), ('published', 'published'))
        self.assertEqual(len(self._row(self.hr, emp)), 2)

    def test_31_two_shifts_absent_and_leave_are_per_day(self):
        emp, first, second, rows = self._two_shifts('DEMO TS2 F3 absent')
        res = self.Flow.with_user(self.hr).mark_absent(
            [self._row_item(rows[1], reason_code='no_show')])[0]
        self.assertTrue(res['ok'], res)
        self.assertTrue(res['whole_day'])
        self.assertFalse(self._row(self.hr, emp), 'both rows of the day are cleared')
        (first | second).invalidate_recordset()
        self.assertEqual((first.state, second.state), ('published', 'published'))
        self.assertTrue(self.Flow.with_user(self.hr).undo_day_marks([res['mark_id']])[0]['ok'])
        self.assertEqual(len(self._row(self.hr, emp)), 2, 'undo brings both back')
        # both rows ticked in one call: one decision, both rows say so
        both = self.Flow.with_user(self.hr).mark_absent(
            [self._row_item(r, reason_code='no_show') for r in rows])
        self.assertEqual([r['ok'] for r in both], [True, True], both)
        self.assertEqual(both[0]['mark_id'], both[1]['mark_id'])
        self.assertEqual(self.Mark.sudo().search_count(
            [('employee_id', '=', emp.id), ('undone', '=', False)]), 1)
        self.assertTrue(self.Flow.with_user(self.hr).undo_day_marks([both[0]['mark_id']])[0]['ok'])
        self.assertEqual(len(self._row(self.hr, emp)), 2)
        # leave for the whole day: both rows go; undo brings both back
        lv = self.Flow.with_user(self.hr).convert_to_leave(
            [self._row_item(rows[0], type_id=self.t_hr.id, part='full')])[0]
        self.assertTrue(lv['ok'], lv)
        self.assertTrue(lv['whole_day'])
        self.assertFalse(self._row(self.hr, emp))
        self.assertTrue(self.Flow.with_user(self.hr).undo_day_marks([lv['mark_id']])[0]['ok'])
        self.assertEqual(len(self._row(self.hr, emp)), 2)
        both = self.Flow.with_user(self.hr).convert_to_leave(
            [self._row_item(r, type_id=self.t_hr.id, part='full') for r in rows])
        self.assertEqual([r['ok'] for r in both], [True, True], both)
        self.assertEqual(len(self.Leave.sudo().search([('employee_id', '=', emp.id),
                                                       ('state', 'not in', ('cancel', 'refuse'))])), 1)

    def test_32_two_shifts_stage_one_fix_uses_its_own_row(self):
        """Stage 1 on a two-shift day: a fix is read against the row it was
        saved from (its shift), undo and withdraw still work."""
        emp, first, second, rows = self._two_shifts('DEMO TS2 F3 fix')
        item = self._row_item(rows[1], check_in='13:00', check_out='17:00', reason_code='forgot')
        stale = dict(item, row_key='%s-%s-missing_punch-s999999' % (emp.id, self.day.isoformat()))
        self.assertTrue(self.Flow.with_user(self.hr).fix_times([stale])[0]['stale'],
                        'a shift that is not on the list is not fixed')
        res = self.Flow.with_user(self.hr).fix_times([item])[0]
        self.assertTrue(res['ok'], res)
        self.assertEqual(res['outcome'], 'applied')
        att = self.env['hr.attendance'].sudo().search([('employee_id', '=', emp.id)])
        self.assertEqual((att.check_in.hour, att.check_out.hour), (13, 17))
        self.assertFalse(self._row(self.hr, emp))
        undo = self.Flow.with_user(self.hr).undo_fix([res['correction_id']])[0]
        self.assertTrue(undo['ok'], undo)
        self.assertEqual(len(self._row(self.hr, emp)), 2)
        # a manager's fix waits; withdraw brings the day back
        rep = self.Emp.browse(emp.id)
        mgr = self.Flow.with_user(self.boss_user)
        res = mgr.fix_times([self._row_item(self._row(self.boss_user, rep)[0], check_in='07:00',
                                            check_out='11:00', reason_code='forgot')])[0]
        self.assertTrue(res['ok'], res)
        self.assertEqual(res['outcome'], 'waiting')
        waiting = self._row(self.boss_user, rep)
        self.assertEqual(len(waiting), 2)
        self.assertTrue(all(r.get('waiting') for r in waiting), 'the day waits, both rows say so')
        mgr.withdraw_fix(res['correction_id'])
        self.assertTrue(all(not r.get('waiting') for r in self._row(self.boss_user, rep)))

    # ------------------------------------------------------------ F4
    def test_33_server_code_with_full_rights_is_refused(self):
        emp = self._emp('DEMO TS2 F4 su')
        shift = self._shift(emp)
        for call in ('mark_day_off', 'mark_absent', 'convert_to_leave'):
            with self.assertRaises(AccessError):
                getattr(self.Flow.with_user(self.hr).sudo(), call)(
                    [self._reason_item(emp, 'swapped')])
        self.assertEqual(shift.state, 'published')
        self.assertFalse(self.Mark.sudo().search([('employee_id', '=', emp.id)]))

    def test_34_an_archived_person_gets_no_leave_kinds(self):
        emp = self._emp('DEMO TS2 F4 archived')
        emp.active = False
        for user in (self.hr, self.boss_user):
            with self.assertRaises(AccessError):
                self.Flow.with_user(user).leave_kinds(emp.id, self.day.isoformat())
            data = self.Flow.with_user(user).leave_kinds_many([emp.id])
            self.assertEqual((data['people'], data['kinds']), (0, []))
