# Part of Payobook. See LICENSE file for full copyright and licensing details.
"""TIMESHEETS stage 1, fix round 1 — on a company WITH the default route.

Owner decisions (18 Dec 2026):

  * an added clock-out waits for approval like any other fix (it counts the
    time it adds, so the "small fix" rule no longer applies it at once);
  * a manager's fix goes to HR: when the person who sent it in is the only
    approver the default route names, any one person with HR or payroll
    rights decides, never the sender and never the person whose day it is;
  * HR or payroll fixing someone else's day from the row still applies at
    once; nobody's own day does;
  * an upgrade gives the new route to a company whose route is still exactly
    the old default, and leaves a route the company changed alone.

Plus the checker's findings: privacy of the legal given name, Undo of a
clock-out fix after the clock-in changed, night shifts, daylight saving, the
zone label's date, the recent-fixes line and per-id Undo errors.
"""

from datetime import date, datetime, time, timedelta

from unittest.mock import patch

from odoo import fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, tagged

from odoo.addons.pb_attendance_flow.models.attendance_correction_approval import (
    MANAGER_OR_HR_SLOT, default_definition, old_default_definition,
    reseat_stuck_fixes, round1_default_definition,
)


@tagged('post_install', '-at_install')
class TestFixRoute(TransactionCase):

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
            'name': 'DEMO TSR rule', 'company_id': False,
            'grace_in_minutes': 15, 'grace_out_minutes': 15,
            'open_checkout_hours': 16})
        cls.tmpl = cls.env['hr.shift.template'].create({
            'name': 'DEMO TSR Day', 'code': 'DEMOTSRD', 'start_hour': 8.0,
            'end_hour': 16.0, 'is_overnight': False, 'shift_type': 'morning',
            'company_id': cls.company.id})
        cls.night = cls.env['hr.shift.template'].create({
            'name': 'DEMO TSR Night', 'code': 'DEMOTSRN', 'start_hour': 22.0,
            'end_hour': 6.0, 'is_overnight': True, 'shift_type': 'night',
            'company_id': cls.company.id})

        # THE WORLD THESE TESTS ARE ABOUT: the company runs the shipped
        # default route, laid fresh (whatever route the database had is
        # archived for this transaction only)
        cls._fresh_default_route(cls.company)

        cls.hr = cls._user('demo_tsr_hr', ['hr.group_hr_user',
                                           'hr_attendance.group_hr_attendance_officer'])
        cls.hr2 = cls._user('demo_tsr_hr2', ['hr.group_hr_user',
                                             'hr_attendance.group_hr_attendance_officer'])
        cls.mgr = cls._user('demo_tsr_mgr', [])
        cls.mgr_emp = cls.Emp.create({
            'name': 'DEMO TSR Manager', 'tz': 'UTC', 'user_id': cls.mgr.id,
            'company_id': cls.company.id})
        cls.worker_u = cls._user('demo_tsr_worker', [])
        cls.worker = cls.Emp.create({
            'name': 'DEMO TSR Worker', 'tz': 'UTC', 'user_id': cls.worker_u.id,
            'parent_id': cls.mgr_emp.id, 'company_id': cls.company.id})

    @classmethod
    def _fresh_default_route(cls, company):
        process = cls.env['biz.approval.process']._by_key('correction')
        cls.env['biz.approval.binding'].sudo().search([
            ('company_id', '=', company.id),
            ('process_id', '=', process.id)]).write({'active': False})
        cls.env['biz.approval.workflow'].sudo().search([
            ('company_id', '=', company.id),
            ('process_id', '=', process.id)]).write({'active': False})
        assert cls.env['hr.attendance.correction']._approval_seed_default(company)
        return process

    @classmethod
    def _user(cls, login, xmlids, company=None):
        company = company or cls.company
        groups = [cls.env.ref('base.group_user').id] + [cls.env.ref(x).id for x in xmlids]
        return cls.env['res.users'].with_context(no_reset_password=True).create({
            'name': login.replace('_', ' ').upper(), 'login': login,
            'company_id': company.id, 'company_ids': [(6, 0, [company.id])],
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

    def _open(self, emp, d=None, at=(8, 0), source=False):
        d = d or self.day
        return self.Att.create({'employee_id': emp.id, 'pb_entry_source': source,
                                'check_in': datetime.combine(d, time(*at))})

    def _item(self, emp, kind='missing_punch', ci='08:00', co='16:00', d=None):
        return {'employee_id': emp.id, 'date': (d or self.day).isoformat(),
                'kind': kind, 'check_in': ci, 'check_out': co,
                'reason_code': 'forgot', 'row_key': 'k%s' % emp.id}

    def _fix(self, user, items):
        return self.Flow.with_user(user).fix_times(items)

    def _row(self, user, emp, d=None):
        d = d or self.day
        data = self.Flow.with_user(user).get_control_data(d.isoformat(), d.isoformat())
        return [r for r in data['exceptions'] if r['employee_id'] == emp.id]

    def _seated(self, corr):
        request = corr.sudo().approval_request_id
        step = request.step_ids.filtered(lambda s: s.status == 'active')
        return step.seat_ids.filtered(lambda s: s.status == 'open').mapped('acting_user_id')

    def _approve(self, user, corr):
        self.Flow.with_user(user).correction_action(corr.id, 'approve')
        corr.invalidate_recordset()

    # =================================================================== 1
    def test_01_the_default_route_is_manager_or_hr(self):
        process = self.env['biz.approval.process']._by_key('correction')
        workflow = self.env['biz.approval.workflow'].sudo().search([
            ('company_id', '=', self.company.id), ('process_id', '=', process.id),
            ('active', '=', True)], limit=1)
        step = workflow.published_version_id.definition['steps'][0]
        self.assertEqual(step['who']['mode'], 'adapter')
        self.assertEqual(step['who']['slot'], MANAGER_OR_HR_SLOT)
        # fix round 2: own day, or 15 minutes or more (one combined fact)
        self.assertEqual(step['condition'], {'fact': 'needs_check', 'op': 'eq', 'value': True})

    # =================================================================== 2
    def test_02_an_added_clock_out_counts_the_time_it_adds(self):
        punch = self._open(self.worker, at=(8, 0))
        corr = self.Corr.create({
            'employee_id': self.worker.id, 'date': self.day,
            'correction_type': 'adjust', 'attendance_id': punch.id,
            'new_check_out': datetime.combine(self.day, time(8, 10)),
            'reason': 'DEMO'})
        self.assertEqual(corr._correction_minutes(), 10)
        corr.write({'new_check_out': datetime.combine(self.day, time(16, 30))})
        self.assertEqual(corr._correction_minutes(), 510)
        # a new punch with only a clock-in: the time from it until now, at
        # most a day
        open_new = self.Corr.create({
            'employee_id': self.worker.id, 'date': self.day,
            'correction_type': 'create',
            'new_check_in': datetime.combine(self.day, time(9, 0)),
            'reason': 'DEMO'})
        self.assertEqual(open_new._correction_minutes(), 24 * 60)

    # =================================================================== 3
    def test_03_employee_own_missing_clock_out_waits_for_their_manager(self):
        self._open(self.worker, at=(8, 0))
        res = self._fix(self.worker_u, [self._item(
            self.worker, 'missing_checkout', ci='', co='16:30')])[0]
        self.assertTrue(res['ok'], res)
        self.assertEqual(res['outcome'], 'waiting',
                         'an added clock-out on your own day is never applied at once')
        corr = self.Corr.browse(res['correction_id'])
        self.assertEqual(corr.state, 'submitted')
        self.assertEqual(self._seated(corr), self.mgr)
        self.assertEqual(res['waiting']['who'], 'DEMO TSR MGR')
        # the employee cannot approve their own day
        with self.assertRaises(UserError):
            self._approve(self.worker_u, corr)
        self._approve(self.mgr, corr)
        self.assertEqual(corr.state, 'approved')
        self.assertEqual(corr.attendance_id.check_out,
                         datetime.combine(self.day, time(16, 30)))

    # =================================================================== 4
    def test_04_line_manager_missing_clock_out_waits_for_hr(self):
        report = self._emp('DEMO TSR Report', parent=self.mgr_emp)
        punch = self._open(report, at=(8, 0))
        res = self._fix(self.mgr, [self._item(report, 'missing_checkout', ci='', co='16:00')])[0]
        self.assertTrue(res['ok'], res)
        self.assertEqual(res['outcome'], 'waiting')
        self.assertFalse(res['waiting']['stuck'], res)
        self.assertEqual(res['waiting']['who'], 'HR')
        corr = self.Corr.browse(res['correction_id'])
        seated = self._seated(corr)
        self.assertIn(self.hr, seated)
        self.assertIn(self.hr2, seated)
        self.assertNotIn(self.mgr, seated, 'the sender is never asked')
        # the manager's row: waiting for HR, Withdraw; HR's row: for them
        mrow = self._row(self.mgr, report)[0]['waiting']
        self.assertEqual((mrow['who'], mrow['mine'], mrow['for_me']), ('HR', True, False))
        hrow = self._row(self.hr, report)[0]['waiting']
        self.assertTrue(hrow['for_me'])
        self.assertFalse(hrow['stuck'])
        # the sender cannot approve it, by any door
        with self.assertRaises(UserError):
            self._approve(self.mgr, corr)
        with self.assertRaises(AccessError):
            corr.with_user(self.mgr)._apply_direct()
        punch.invalidate_recordset()
        self.assertFalse(punch.check_out)
        # any one HR person approves, and it is applied
        self._approve(self.hr2, corr)
        self.assertEqual(corr.state, 'approved')
        punch.invalidate_recordset()
        self.assertEqual(punch.check_out, datetime.combine(self.day, time(16, 0)))
        self.assertEqual(punch.pb_entry_source, 'correction')

    # =================================================================== 5
    def test_05_manager_missing_punch_waits_for_hr_and_hr_approves(self):
        report = self._emp('DEMO TSR Report P', parent=self.mgr_emp)
        self._shift(report)
        res = self._fix(self.mgr, [self._item(report)])[0]
        self.assertEqual(res['outcome'], 'waiting', res)
        self.assertEqual(res['waiting']['who'], 'HR')
        corr = self.Corr.browse(res['correction_id'])
        self.assertNotIn(self.mgr, self._seated(corr))
        self._approve(self.hr, corr)
        self.assertEqual(corr.state, 'approved')
        self.assertTrue(self.Att.search([('employee_id', '=', report.id),
                                         ('check_in', '=', datetime.combine(self.day, time(8, 0)))]))
        self.assertFalse(self._row(self.mgr, report), 'the exception is gone')

    # =================================================================== 6
    def test_06_hr_own_day_waits_hr_other_day_applies_at_once(self):
        hr_self = self._user('demo_tsr_selfhr', [
            'hr.group_hr_user', 'hr_attendance.group_hr_attendance_manager'])
        me = self._emp('DEMO TSR Self HR', user=hr_self)       # no manager
        self._open(me, at=(8, 0))
        res = self._fix(hr_self, [self._item(me, 'missing_checkout', ci='', co='16:00')])[0]
        self.assertEqual(res['outcome'], 'waiting', res)
        corr = self.Corr.browse(res['correction_id'])
        seated = self._seated(corr)
        self.assertNotIn(hr_self, seated, 'never the person whose day it is')
        self.assertIn(self.hr, seated)
        with self.assertRaises(UserError):
            self._approve(hr_self, corr)
        self._approve(self.hr, corr)
        self.assertEqual(corr.state, 'approved')
        # HR with a manager of their own: their manager decides
        boss_u = self._user('demo_tsr_boss', [])
        boss = self._emp('DEMO TSR Boss', user=boss_u)
        hr_emp_u = self._user('demo_tsr_hr_emp', [
            'hr.group_hr_user', 'hr_attendance.group_hr_attendance_officer'])
        hr_emp = self._emp('DEMO TSR HR with boss', user=hr_emp_u, parent=boss)
        self._open(hr_emp, at=(8, 0))
        res = self._fix(hr_emp_u, [self._item(hr_emp, 'missing_checkout', ci='', co='16:00')])[0]
        self.assertEqual(res['outcome'], 'waiting', res)
        self.assertEqual(self._seated(self.Corr.browse(res['correction_id'])), boss_u)
        # HR on someone else's day: at once, no approval request (unchanged)
        other = self._emp('DEMO TSR Other')
        self._open(other, at=(8, 0))
        res = self._fix(self.hr, [self._item(other, 'missing_checkout', ci='', co='16:00')])[0]
        self.assertEqual(res['outcome'], 'applied', res)
        corr = self.Corr.browse(res['correction_id'])
        self.assertTrue(corr.applied_direct)
        self.assertFalse(corr.approval_request_id)

    # =================================================================== 7
    def test_07_nobody_in_hr_but_the_sender_says_so_plainly(self):
        co = self.env['res.company'].create({'name': 'DEMO TSR Lone Co'})
        self._fresh_default_route(co)
        tmpl = self.env['hr.shift.template'].create({
            'name': 'DEMO TSR Lone', 'code': 'DEMOTSRL', 'start_hour': 8.0,
            'end_hour': 16.0, 'shift_type': 'morning', 'company_id': co.id})
        lone = self._user('demo_tsr_lone', [
            'hr.group_hr_user', 'hr_attendance.group_hr_attendance_manager'], company=co)
        me = self._emp('DEMO TSR Lone HR', user=lone, company=co)
        self._shift(me, tmpl=tmpl, company=co)
        res = self.Flow.with_user(lone).with_company(co).fix_times([self._item(me)])[0]
        self.assertTrue(res['ok'], res)
        self.assertEqual(res['outcome'], 'waiting')
        self.assertEqual(res['waiting']['stuck'],
                         'Nobody else in HR or payroll can approve this fix. Ask your '
                         'administrator to give one more person HR or payroll rights.')

    # =================================================================== 8
    def test_08_the_upgrade_leaves_an_edited_route_alone(self):
        Corr = self.Corr
        Seed = self.env['biz.approval.seed']
        untouched = self.env['res.company'].create({'name': 'DEMO TSR Old route'})
        edited = self.env['res.company'].create({'name': 'DEMO TSR Edited route'})
        old = old_default_definition()
        mine = old_default_definition()
        mine['steps'][0]['condition']['value'] = 30        # the company's choice
        process = self.env['biz.approval.process']._by_key('correction')
        for company, definition in ((untouched, old), (edited, mine)):
            # a new company may already be given today's route on creation;
            # put it back to the state a database upgraded from 1.5 is in
            for model in ('biz.approval.binding', 'biz.approval.workflow'):
                self.env[model].sudo().search([
                    ('company_id', '=', company.id),
                    ('process_id', '=', process.id)]).write({'active': False})
            self.assertTrue(Seed.lay(company, 'correction', 'Attendance corrections',
                                     definition, model_name='hr.attendance.correction'))
        self.assertEqual(Corr._upgrade_default_route(untouched), 'changed')
        self.assertEqual(Corr._upgrade_default_route(edited), 'edited')
        self.assertEqual(Corr._upgrade_default_route(untouched), 'current',
                         'running it twice changes nothing more')
        # fix round 2: the 1.6.0 default is upgraded too; an edited 1.6.0
        # route is left alone
        round1 = self.env['res.company'].create({'name': 'DEMO TSR Round 1'})
        round1_edited = self.env['res.company'].create({'name': 'DEMO TSR Round 1 edited'})
        mine1 = round1_default_definition()
        mine1['steps'][0]['condition']['value'] = 20
        for company, definition in ((round1, round1_default_definition()),
                                    (round1_edited, mine1)):
            for model in ('biz.approval.binding', 'biz.approval.workflow'):
                self.env[model].sudo().search([
                    ('company_id', '=', company.id),
                    ('process_id', '=', process.id)]).write({'active': False})
            self.assertTrue(Seed.lay(company, 'correction', 'Attendance corrections',
                                     definition, model_name='hr.attendance.correction'))
        self.assertEqual(Corr._upgrade_default_route(round1), 'changed')
        self.assertEqual(Corr._upgrade_default_route(round1_edited), 'edited')
        self.assertEqual(Corr._upgrade_default_route(round1), 'current')

        def live(company):
            process = self.env['biz.approval.process']._by_key('correction')
            return self.env['biz.approval.workflow'].sudo().search([
                ('company_id', '=', company.id),
                ('process_id', '=', process.id)]).published_version_id.definition

        self.assertEqual(live(untouched)['steps'][0]['who']['slot'], MANAGER_OR_HR_SLOT)
        self.assertEqual(live(untouched)['steps'][0]['condition'],
                         default_definition()['steps'][0]['condition'])
        self.assertEqual(live(edited)['steps'][0]['who'], {'mode': 'manager'})
        self.assertEqual(live(edited)['steps'][0]['condition']['value'], 30)
        self.assertEqual(live(round1)['steps'][0]['condition'],
                         default_definition()['steps'][0]['condition'])
        self.assertEqual(live(round1_edited)['steps'][0]['condition'],
                         {'fact': 'minutes', 'op': 'gte', 'value': 20})

    # =================================================================== 9
    def test_09_a_line_manager_never_receives_the_legal_given_name(self):
        if 'pb_legal_first_name' not in self.Emp._fields:
            self.skipTest('pb_employee_vault is not installed')
        report = self._emp('DEMO TSR Private', parent=self.mgr_emp)
        report.sudo().write({'pb_legal_first_name': 'DEMOSECRET', 'barcode': 'DEMO99'})
        self._shift(report)
        mrow = self._row(self.mgr, report)[0]
        self.assertEqual(mrow['first_name'], 'DEMO TSR Private')
        self.assertEqual(mrow['code'], '')
        self.assertNotIn('DEMOSECRET', str(self.Flow.with_user(self.mgr).get_control_data(
            self.day.isoformat(), self.day.isoformat())))
        hrow = self._row(self.hr, report)[0]
        self.assertEqual(hrow['first_name'], 'DEMOSECRET')
        self.assertEqual(hrow['code'], 'DEMO99')
        # a payroll manager without the HR user group holds neither field
        pay = self._user('demo_tsr_payroll', ['om_hr_payroll.group_hr_payroll_manager'])
        if not pay.has_group('hr.group_hr_user'):
            prow = self._row(pay, report)[0]
            self.assertEqual((prow['first_name'], prow['code']), ('DEMO TSR Private', ''))

    # =================================================================== 10
    def test_10_undo_of_a_clock_out_fix(self):
        emp = self._emp('DEMO TSR Undo out')
        punch = self._open(emp, at=(8, 0), source='grid')
        res = self._fix(self.hr, [self._item(emp, 'missing_checkout', ci='', co='16:00')])[0]
        corr = self.Corr.browse(res['correction_id'])
        self.assertEqual(corr.fix_prev_check_in, datetime.combine(self.day, time(8, 0)))
        # the clock-in was moved after the fix: Undo refuses
        punch.sudo().write({'check_in': datetime.combine(self.day, time(7, 0))})
        bad = self.Flow.with_user(self.hr).undo_fix([corr.id])[0]
        self.assertFalse(bad['ok'])
        self.assertIn('changed after the fix', bad['message'])
        # put it back: Undo restores the punch exactly, its source included
        punch.sudo().write({'check_in': datetime.combine(self.day, time(8, 0))})
        ok = self.Flow.with_user(self.hr).undo_fix([corr.id])[0]
        self.assertTrue(ok['ok'], ok)
        punch.invalidate_recordset()
        self.assertFalse(punch.check_out)
        self.assertEqual(punch.pb_entry_source, 'grid')
        self.assertEqual(punch.check_in, datetime.combine(self.day, time(8, 0)))

    # =================================================================== 11
    def test_11_night_shift_and_impossible_spans(self):
        sleeper = self._emp('DEMO TSR Night late')
        self._shift(sleeper, tmpl=self.night, start=(22, 0), end=(6, 0))
        # a late clock-in after midnight belongs to the next date
        res = self._fix(self.hr, [self._item(sleeper, ci='00:30', co='06:00')])[0]
        self.assertTrue(res['ok'], res)
        punch = self.Corr.browse(res['correction_id']).fix_attendance_id
        nxt = self.day + timedelta(days=1)
        self.assertEqual(punch.check_in, datetime.combine(nxt, time(0, 30)))
        self.assertEqual(punch.check_out, datetime.combine(nxt, time(6, 0)))
        # the same time in and out is refused, never a 24-hour record
        same = self._emp('DEMO TSR Night same')
        self._shift(same, tmpl=self.night, start=(22, 0), end=(6, 0))
        res = self._fix(self.hr, [self._item(same, ci='22:00', co='22:00')])[0]
        self.assertFalse(res['ok'])
        self.assertEqual(res['message'], 'Clock out must be after clock in.')
        # a missing clock-out that would make 16.5 hours is refused, with why
        long_day = self._emp('DEMO TSR Long')
        self._open(long_day, at=(7, 25))
        res = self._fix(self.hr, [self._item(long_day, 'missing_checkout', ci='', co='23:55')])[0]
        self.assertFalse(res['ok'])
        self.assertEqual(res['message'], 'That makes 16.5 hours in one clock record. '
                                         'A record can be at most 16 hours, so check the times.')

    # =================================================================== 12
    def test_12_daylight_saving_and_the_zone_of_the_row(self):
        tz_name = 'Australia/Sydney'
        # 4 Oct 2026: clocks go forward at 02:00 → 02:30 does not exist
        spring = date(2026, 10, 4)
        autumn = date(2026, 4, 5)
        if self.today <= spring:
            self.skipTest('the test days must be in the past')
        emp = self._emp('DEMO TSR Sydney', tz=tz_name)
        self._shift(emp, d=spring, start=(15, 0), end=(23, 0))   # UTC times
        self._shift(emp, d=autumn, start=(15, 0), end=(23, 0))
        res = self._fix(self.hr, [self._item(emp, ci='02:30', co='09:00', d=spring)])[0]
        self.assertFalse(res['ok'])
        self.assertIn('does not exist on', res['message'])
        res = self._fix(self.hr, [self._item(emp, ci='02:30', co='09:00', d=autumn)])[0]
        self.assertFalse(res['ok'])
        self.assertIn('happens twice on', res['message'])
        tz = self.env['hr.attendance']._pb_local_tz(emp)
        self.assertEqual(self.Flow._zone_label(tz, date(2026, 6, 10)), 'Sydney time (GMT+10)')
        self.assertEqual(self.Flow._zone_label(tz, date(2026, 12, 10)), 'Sydney time (GMT+11)')

    # =================================================================== 13
    def test_13_recent_fixes_and_undo_by_id(self):
        emp = self._emp('DEMO TSR Recent')
        self._shift(emp)
        res = self._fix(self.hr, [self._item(emp)])[0]
        recent = self.Flow.with_user(self.hr).recent_fixes()
        mine = [r for r in recent if r['correction_id'] == res['correction_id']]
        self.assertEqual(len(mine), 1)
        self.assertEqual(mine[0]['times'], '08:00 AM – 04:00 PM')
        self.assertEqual(mine[0]['outcome'], 'applied')
        self.assertGreater(mine[0]['seconds_left'], 500)
        self.assertFalse([r for r in self.Flow.with_user(self.hr2).recent_fixes()
                          if r['correction_id'] == res['correction_id']],
                         'only the caller\'s own fixes')
        # a bad id is one refusal, never the whole call
        out = self.Flow.with_user(self.hr).undo_fix(['x', res['correction_id']])
        self.assertEqual([o['ok'] for o in out], [False, True])
        self.assertEqual(out[0]['message'], 'This fix could not be found.')
        self.assertEqual(self.Flow.with_user(self.hr).undo_fix('123')[0]['correction_id'], 123)
        self.assertFalse([r for r in self.Flow.with_user(self.hr).recent_fixes()
                          if r['correction_id'] == res['correction_id']])

    # =================================================================== 14
    def test_14_server_words_follow_the_readers_language(self):
        lang = self.env['res.lang']._lang_get('vi_VN')
        if not lang or not lang.active:
            self.skipTest('Vietnamese is not installed')
        vi = self.Corr.with_context(lang='vi_VN')._fix_reason_labels()
        self.assertNotEqual(vi['forgot'], 'Forgot to clock')
        self.assertNotEqual(self.Flow.with_context(lang='vi_VN')._day_label(date(2026, 11, 9)),
                            'Mon 9 Nov')

    # ============================================ fix round 2 (owner, 18 Dec)
    def _composer_fix(self, user, emp, vals, submit=True):
        Flow = self.Flow.with_user(user)
        payload = dict({'employee_id': emp.id, 'date': self.day.isoformat(),
                        'reason': 'DEMO'}, **vals)
        corr = self.Corr.browse(Flow.create_correction(payload)['id'])
        if submit:
            Flow.correction_action(corr.id, 'submit')
        corr.invalidate_recordset()
        return corr

    @staticmethod
    def _dt(d, hh, mm):
        return datetime.combine(d, time(hh, mm)).strftime('%Y-%m-%d %H:%M:%S')

    # =================================================================== 15
    def test_15_a_fix_to_your_own_day_always_waits(self):
        """STAGE1_CHECK2 finding 2: every one of these was applied at once."""
        # a) 14 more minutes on an own clock-out, through the composer, twice
        punch = self.Att.create({
            'employee_id': self.worker.id, 'pb_entry_source': 'grid',
            'check_in': datetime.combine(self.day, time(8, 0)),
            'check_out': datetime.combine(self.day, time(16, 0))})
        corr = self._composer_fix(self.worker_u, self.worker, {
            'correction_type': 'adjust', 'attendance_id': punch.id,
            'new_check_out': self._dt(self.day, 16, 14)})
        self.assertEqual(corr._correction_minutes(), 14)
        self.assertEqual(corr.state, 'submitted', 'a 14-minute own fix waits')
        self.assertEqual(self._seated(corr), self.mgr)
        facts = corr.sudo().approval_request_id.facts
        self.assertIs(facts['own_day']['value'], True)
        punch.invalidate_recordset()
        self.assertEqual(punch.check_out, datetime.combine(self.day, time(16, 0)),
                         'nothing moved before the approval')
        # b) a new 14-minute punch on an empty own day
        corr = self._composer_fix(self.worker_u, self.worker, {
            'correction_type': 'create', 'date': (self.day - timedelta(days=1)).isoformat(),
            'new_check_in': self._dt(self.day - timedelta(days=1), 9, 0),
            'new_check_out': self._dt(self.day - timedelta(days=1), 9, 14)})
        self.assertEqual(corr.state, 'submitted')
        # c) removing your own open clock-in (it counts 0 minutes)
        d3 = self.day - timedelta(days=2)
        open_punch = self.Att.create({'employee_id': self.worker.id,
                                      'pb_entry_source': 'grid',
                                      'check_in': datetime.combine(d3, time(8, 0))})
        corr = self._composer_fix(self.worker_u, self.worker, {
            'correction_type': 'delete', 'date': d3.isoformat(),
            'attendance_id': open_punch.id})
        self.assertEqual(corr._correction_minutes(), 0)
        self.assertEqual(corr.state, 'submitted')
        self.assertTrue(open_punch.exists())
        # d) on the row: a missing punch of 07:30-07:44 AM on your own day
        d4 = self.day - timedelta(days=4)
        self._shift(self.worker, d=d4)
        res = self._fix(self.worker_u, [self._item(self.worker, ci='08:00', co='08:14', d=d4)])[0]
        self.assertEqual(res['outcome'], 'waiting', res)
        # e) HR's own 5-minute fix waits too (never for HR themselves)
        hr_emp = self._emp('DEMO TSR HR self small', user=self.hr)
        hr_punch = self.Att.create({
            'employee_id': hr_emp.id, 'pb_entry_source': 'grid',
            'check_in': datetime.combine(self.day, time(8, 0)),
            'check_out': datetime.combine(self.day, time(16, 0))})
        corr = self._composer_fix(self.hr, hr_emp, {
            'correction_type': 'adjust', 'attendance_id': hr_punch.id,
            'new_check_in': self._dt(self.day, 8, 5)})
        self.assertEqual(corr.state, 'submitted')
        self.assertNotIn(self.hr, self._seated(corr))

    # =================================================================== 16
    def test_16_the_portal_own_fix_waits(self):
        if 'pb.ess.workforce' not in self.env:
            self.skipTest('the employee portal is not installed')
        now = fields.Datetime.now()      # the worker's zone is UTC
        if now.hour == 0 and now.minute < 20:
            self.skipTest('too close to midnight for a same-day clock-in')
        ess = self.env['pb.ess.workforce'].with_user(self.worker_u)
        ten_ago = now - timedelta(minutes=10)
        res = ess.request_fix(now.date().isoformat(), 'DEMO forgot',
                              check_in=ten_ago.strftime('%H:%M'))
        corr = self.Corr.browse(res['id'])
        self.assertLess(corr._correction_minutes(), 15)
        self.assertEqual(res['state'], 'submitted',
                         'a clock-in only fix from the portal waits')
        self.assertEqual(self._seated(corr), self.mgr)
        week = ess.get_my_week(now.date().isoformat())
        if week:
            self.assertTrue(week['fix_to_manager'])
        # nobody to ask but HR: the form says so
        lone_u = self._user('demo_tsr_portal_lone', [])
        self._emp('DEMO TSR Portal lone', user=lone_u)
        week = self.env['pb.ess.workforce'].with_user(lone_u).get_my_week(
            now.date().isoformat())
        if week:
            self.assertFalse(week['fix_to_manager'])

    # =================================================================== 17
    def test_17_a_managers_small_fix_for_a_report_still_applies_at_once(self):
        report = self._emp('DEMO TSR Report small', parent=self.mgr_emp)
        punch = self.Att.create({
            'employee_id': report.id, 'pb_entry_source': 'grid',
            'check_in': datetime.combine(self.day, time(8, 0)),
            'check_out': datetime.combine(self.day, time(16, 0))})
        corr = self._composer_fix(self.mgr, report, {
            'correction_type': 'adjust', 'attendance_id': punch.id,
            'new_check_out': self._dt(self.day, 16, 5)})
        self.assertEqual(corr.state, 'approved', 'small, and not their own day')
        punch.invalidate_recordset()
        self.assertEqual(punch.check_out, datetime.combine(self.day, time(16, 5)))
        facts = corr.sudo().approval_request_id.facts
        self.assertIs(facts['own_day']['value'], False)
        self.assertIs(facts['needs_check']['value'], False)

    # =================================================================== 18
    def test_18_stuck_fixes_move_to_the_new_route_on_upgrade(self):
        Seed = self.env['biz.approval.seed']
        process = self.env['biz.approval.process']._by_key('correction')
        for model in ('biz.approval.binding', 'biz.approval.workflow'):
            self.env[model].sudo().search([
                ('company_id', '=', self.company.id),
                ('process_id', '=', process.id)]).write({'active': False})
        self.assertTrue(Seed.lay(self.company, 'correction', 'Attendance corrections',
                                 old_default_definition(),
                                 model_name='hr.attendance.correction'))
        # stuck kind 1 (blocked): own day, nobody named "their manager"
        lone_u = self._user('demo_tsr_stuck_lone', [])
        lone = self._emp('DEMO TSR Stuck lone', user=lone_u)
        self._shift(lone)
        res = self._fix(lone_u, [self._item(lone)])[0]
        blocked = self.Corr.browse(res['correction_id'])
        b_request = blocked.sudo().approval_request_id
        self.assertEqual(b_request.state, 'blocked', 'the old route: stuck')
        # stuck kind 2 (pending, only the sender seated): a manager's fix
        report = self._emp('DEMO TSR Report stuck', parent=self.mgr_emp)
        self._shift(report)
        res = self._fix(self.mgr, [self._item(report)])[0]
        sent = self.Corr.browse(res['correction_id'])
        s_request = sent.sudo().approval_request_id
        self.assertEqual(s_request.state, 'pending')
        self.assertEqual(self._seated(sent), self.mgr)

        self.assertEqual(self.Corr._upgrade_default_route(self.company), 'changed')
        out = reseat_stuck_fixes(self.env)
        self.assertGreaterEqual(out['moved'], 1)
        b_request.invalidate_recordset()
        self.assertEqual(b_request.state, 'pending')
        seated = self._seated(blocked)
        self.assertIn(self.hr, seated)
        self.assertNotIn(lone_u, seated)
        self._approve(self.hr, blocked)
        self.assertEqual(blocked.state, 'approved')
        # the engine has no documented door for kind 2 (somebody already holds
        # the seat): it is left exactly as it was, to be withdrawn and sent
        # again
        s_request.invalidate_recordset()
        self.assertEqual(s_request.state, 'pending')
        self.assertEqual(self._seated(sent), self.mgr)
        # running it again moves nothing
        self.assertEqual(reseat_stuck_fixes(self.env)['moved'], 0)

    # =================================================================== 19
    def test_19_the_upgrade_keeps_the_routes_language(self):
        lang = self.env['res.lang']._lang_get('vi_VN')
        if not lang or not lang.active:
            self.skipTest('Vietnamese is not installed')
        Corr = self.Corr
        vi_old = Corr._code_translation('Their manager', 'vi_VN')
        vi_new = Corr._code_translation('Their manager, or HR', 'vi_VN')
        if not vi_old or not vi_new:
            self.skipTest('no Vietnamese words for the step')
        Seed = self.env['biz.approval.seed']
        process = self.env['biz.approval.process']._by_key('correction')
        company = self.env['res.company'].create({'name': 'DEMO TSR Viet route'})
        for model in ('biz.approval.binding', 'biz.approval.workflow'):
            self.env[model].sudo().search([
                ('company_id', '=', company.id),
                ('process_id', '=', process.id)]).write({'active': False})
        old = old_default_definition()
        old['steps'][0]['title'] = vi_old
        self.assertTrue(Seed.lay(company, 'correction', 'Attendance corrections',
                                 old, model_name='hr.attendance.correction'))
        self.assertEqual(Corr._upgrade_default_route(company), 'changed')
        step = self.env['biz.approval.workflow'].sudo().search([
            ('company_id', '=', company.id), ('process_id', '=', process.id)
        ]).published_version_id.definition['steps'][0]
        self.assertEqual(step['title'], vi_new)
        self.assertNotEqual(step['who']['label'],
                            'Their manager, or HR when the manager sent it in')

    # =================================================================== 20
    def test_20_an_administrator_never_approves_their_own_day(self):
        """No route (the module's own ladder): the administrator exception
        used to let them approve and apply their own day."""
        process = self.env['biz.approval.process']._by_key('correction')
        self.env['biz.approval.binding'].sudo().search([
            ('company_id', '=', self.company.id),
            ('process_id', '=', process.id)]).write({'active': False})
        admin = self._user('demo_tsr_admin', ['base.group_system',
                                              'hr_attendance.group_hr_attendance_manager'])
        me = self._emp('DEMO TSR Admin', user=admin)
        punch = self.Att.create({
            'employee_id': me.id, 'pb_entry_source': 'grid',
            'check_in': datetime.combine(self.day, time(8, 0)),
            'check_out': datetime.combine(self.day, time(16, 0))})
        corr = self._composer_fix(admin, me, {
            'correction_type': 'adjust', 'attendance_id': punch.id,
            'new_check_out': self._dt(self.day, 18, 0)})
        self.assertEqual(corr.state, 'submitted')
        self.assertFalse(corr.with_user(admin).can_approve)
        with self.assertRaises(AccessError):
            corr.with_user(admin).action_approve()
        punch.invalidate_recordset()
        self.assertEqual(punch.check_out, datetime.combine(self.day, time(16, 0)))
        # another officer still can
        corr.with_user(self.hr).action_approve()
        self.assertEqual(corr.state, 'approved')

    # =================================================================== 21
    def test_21_approved_but_not_saved_says_why_and_what_to_do(self):
        report = self._emp('DEMO TSR Report gone', parent=self.mgr_emp)
        punch = self.Att.create({
            'employee_id': report.id, 'pb_entry_source': 'grid',
            'check_in': datetime.combine(self.day, time(8, 0)),
            'check_out': datetime.combine(self.day, time(16, 0))})
        corr = self._composer_fix(self.mgr, report, {
            'correction_type': 'adjust', 'attendance_id': punch.id,
            'new_check_out': self._dt(self.day, 17, 0)})
        self.assertEqual(corr.state, 'submitted')
        # the punch goes before HR decides: the approval cannot be carried out
        punch.sudo().unlink()
        self._approve(self.hr, corr)
        request = corr.sudo().approval_request_id
        self.assertEqual(request.state, 'approved')
        self.assertTrue(request.block_reason)
        self.assertEqual(corr.state, 'submitted')
        mine = self.Flow.with_user(self.mgr)._waiting_who(corr)[corr.id]
        self.assertTrue(mine['failed'].startswith(request.block_reason.strip()[:20]))
        self.assertIn('Withdraw it', mine['failed'])
        theirs = self.Flow.with_user(self.hr)._waiting_who(corr)[corr.id]
        self.assertIn('can withdraw it', theirs['failed'])
        self.assertFalse(theirs['for_me'])
        # the form says it too, and the sender can still withdraw
        self.assertEqual(self.Flow.with_user(self.mgr).get_correction(corr.id)['failed'],
                         mine['failed'])
        data = self.Flow.with_user(self.hr).get_correction(corr.id)
        self.assertFalse(data['can_approve'] or data['can_refuse'],
                         'nothing is left to approve on the form')

    # =================================================================== 22
    def test_22_a_reviewer_reads_local_times_never_utc(self):
        report = self._emp('DEMO TSR Report HCM', tz='Asia/Ho_Chi_Minh',
                           parent=self.mgr_emp)
        # 07:30 AM - 04:30 PM in Ho Chi Minh City = 00:30 - 09:30 UTC
        self._shift(report, start=(0, 30), end=(9, 30))
        res = self._fix(self.mgr, [self._item(report, ci='07:30', co='16:30')])[0]
        self.assertEqual(res['outcome'], 'waiting', res)
        corr = self.Corr.browse(res['correction_id'])
        self.assertEqual(corr.new_check_in, datetime.combine(self.day, time(0, 30)))
        detail = corr._approval_detail(corr.sudo().approval_request_id)
        chips = {c['label']: c['value'] for c in detail['chips']}
        self.assertEqual(chips['Day'], self.Flow._day_label(self.day))
        self.assertEqual(chips['Clock in'], '07:30 AM')
        self.assertEqual(chips['Clock out'], '04:30 PM')
        self.assertEqual(chips['Time zone'], 'Ho Chi Minh City time (GMT+7)')
        self.assertNotIn(':00', ' '.join(chips.values()), 'no seconds, no raw time')
        self.assertNotIn(self.day.isoformat(), str(detail))
        self.assertNotIn(self.day.isoformat(),
                         corr.sudo().approval_request_id.title)
        # the route's own words name the rule, never the fact's key
        reasons = ' '.join(corr.sudo().approval_request_id.step_ids.mapped('include_reason'))
        self.assertIn('Their own day, or 15 minutes or more', reasons)
        self.assertNotIn('needs_check', reasons)
        # the review form: day label, local times, the zone; no record number
        data = self.Flow.with_user(self.hr).get_correction(corr.id)
        self.assertEqual(data['date_label'], self.Flow._day_label(self.day))
        rows = {r['label']: r for r in data['review']['rows']}
        self.assertEqual((rows['Clock in']['was'], rows['Clock in']['now']), ('', '07:30 AM'))
        self.assertEqual(rows['Clock out']['now'], '04:30 PM')
        self.assertEqual(data['review']['zone'], 'Ho Chi Minh City time (GMT+7)')
        # an adjust shows the time it replaces
        punch = self.Att.create({
            'employee_id': report.id, 'pb_entry_source': 'grid',
            'check_in': datetime.combine(self.day - timedelta(days=1), time(0, 25)),
            'check_out': datetime.combine(self.day - timedelta(days=1), time(9, 30))})
        adj = self._composer_fix(self.mgr, report, {
            'correction_type': 'adjust', 'attendance_id': punch.id,
            'date': (self.day - timedelta(days=1)).isoformat(),
            'new_check_in': self._dt(self.day - timedelta(days=1), 0, 0)})
        rows = {r['label']: r for r in self.Flow.with_user(self.hr).get_correction(
            adj.id)['review']['rows']}
        self.assertEqual((rows['Clock in']['was'], rows['Clock in']['now']),
                         ('07:25 AM', '07:00 AM'))
        punches = self.Flow.with_user(self.hr).get_day_punches(
            report.id, (self.day - timedelta(days=1)).isoformat())
        self.assertEqual((punches[0]['in_label'], punches[0]['out_label']),
                         ('07:25 AM', '04:30 PM'))

    # =================================================================== 23
    def test_23_a_crafted_save_never_scans_years(self):
        d = date(2020, 1, 6)
        wins = self.Flow._fix_windows([d, d + timedelta(days=3), d + timedelta(days=40),
                                       d + timedelta(days=2000)])
        self.assertEqual(len(wins), 3)
        self.assertTrue(all((b - a).days < 31 for a, b in wins))
        seen = []
        Engine = self.env.registry['pb.attendance.exception.engine']
        original = Engine._get_exceptions

        def spy(engine_self, employees, df, dt, *args, **kwargs):
            seen.append((df, dt))
            return original(engine_self, employees, df, dt, *args, **kwargs)

        emp = self._emp('DEMO TSR Crafted')
        self._shift(emp)
        with patch.object(Engine, '_get_exceptions', spy):
            out = self._fix(self.hr, [self._item(emp, d=date(2020, 1, 6)),
                                      self._item(emp)])
        self.assertEqual([o['ok'] for o in out], [False, True])
        self.assertTrue(seen)
        self.assertTrue(all((b - a).days < 31 for a, b in seen), seen)
