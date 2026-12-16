# Part of Payobook. See LICENSE file for full copyright and licensing details.
"""PORTAL3 P4 — remote work for HR: who may use the two screens, the rules
screen's checks and "Start using these rules", the try-it against the real
send, office days, HR's cancel, the Excel file, and the abroad ticks through
the approvals inbox (declared by the request, nothing else accepted)."""

import base64
import io
from datetime import date
from unittest.mock import patch

from odoo import http
from odoo.exceptions import AccessError, UserError
from odoo.tests import HttpCase, TransactionCase, tagged

from odoo.addons.pb_remote_work.models.remote_rules import PbRemoteRules
from odoo.addons.pb_remote_work.models.remote_work import feature_writes

from .common import RemoteFixtures, pin_dbfilter


class HrFixtures(RemoteFixtures):

    @classmethod
    def _hr_setup(cls, tag):
        cls._rw_setup(tag)
        env = cls.env
        Users = env['res.users'].with_context(no_reset_password=True)

        def user(key, company, groups):
            return Users.create({
                'name': 'DEMO %s %s' % (tag, key), 'login': 'p3hr_%s_%s' % (tag, key),
                'email': 'p3hr_%s_%s@example.invalid' % (tag, key),
                'password': 'p3hr_%s_%s' % (tag, key),
                'company_id': company.id, 'company_ids': [(6, 0, [company.id])],
                'group_ids': [(6, 0, [env.ref('base.group_user').id] + [env.ref(g).id for g in groups])]})

        cls.hr_mgr_user = user('hrmgr', cls.company, ('hr.group_hr_manager',))
        cls.company2 = env['res.company'].create({'name': 'DEMO Remote %s Other Co' % tag,
                                                  'country_id': cls.vn.id})
        cls.other_hr_user = user('otherhr', cls.company2, ('hr.group_hr_manager',))
        cls.stranger = env['hr.employee'].create({'name': 'DEMO %s stranger' % tag,
                                                  'company_id': cls.company2.id})

    def hr(self, user=None):
        return self.env['pb.remote.hr'].with_user(user or self.hr_mgr_user)

    def approve_all(self, rec):
        self.decide(rec, self.mgr_user)
        self.decide(rec, self.head_user)
        rec.invalidate_recordset()
        self.assertEqual(rec.state, 'approved')


@tagged('post_install', '-at_install')
class TestRemoteHr(HrFixtures, TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls._hr_setup('hr')

    def setUp(self):
        super().setUp()
        self._rw_today()

    # ================================================================ access
    def test_h01_access_refused_on_every_method(self):
        rec = self.send(self.vals())
        calls = [
            ('rules_overview', ()), ('rules_load', (self.policy.id,)),
            ('rules_save', (self.policy.id, {'days_per_year': 30})),
            ('rules_start', (self.policy.id,)), ('rules_stop', (self.policy.id,)),
            ('rules_people', (self.policy.id, 'DEMO', 'employee')),
            ('rules_preview', (self.policy.id, {}, {})),
            ('rules_create', (self.company.id, self.env.ref('base.sg').id, 'DEMO Town')),
            ('requests_head', ()), ('requests_page', ({},)), ('request_detail', (rec.id,)),
            ('request_cancel', (rec.id, 'DEMO reason')), ('requests_export', ({},)),
        ]
        for user in (self.emp_user, self.mgr_user):
            for name, args in calls:
                with self.assertRaises(AccessError, msg='%s: %s' % (user.login, name)):
                    getattr(self.hr(user), name)(*args)
        # an HR officer reads the list but not the rules screen
        officer = self.hr(self.hr_user)
        self.assertEqual(officer.requests_page({})['total'], 1)
        for name, args in calls[:8]:
            with self.assertRaises(AccessError, msg='officer: %s' % name):
                getattr(officer, name)(*args)
        # HR of another company: nothing of this company, on every method
        other = self.hr(self.other_hr_user)
        self.assertEqual(other.rules_overview()['rules'], [])
        self.assertEqual(other.requests_page({})['total'], 0)
        for name, args in calls:
            if name in ('rules_overview', 'requests_head', 'requests_page', 'requests_export'):
                continue
            with self.assertRaises(AccessError, msg='other company: %s' % name):
                getattr(other, name)(*args)
        self.assertEqual(other.requests_export({})['count'], 0)

    # ============================================================ validation
    def test_h02_save_checks_every_answer(self):
        hr = self.hr()
        rev = hr.rules_load(self.policy.id)['values']['revision']
        with self.assertRaises(UserError):
            hr.rules_save(self.policy.id, {'days_per_request': 30, 'days_per_year': 20}, rev)
        with self.assertRaises(UserError):
            hr.rules_save(self.policy.id, {'home_tz': 'Not/AZone'}, rev)
        with self.assertRaises(UserError):
            hr.rules_save(self.policy.id, {'home_city': '  '}, rev)
        # people of another company, a portal login as the stand-in
        with self.assertRaises(UserError):
            hr.rules_save(self.policy.id, {'country_head': self.stranger.id}, rev)
        with self.assertRaises(UserError):
            hr.rules_save(self.policy.id, {'leadership': [self.ceo.id, self.stranger.id]}, rev)
        with self.assertRaises(UserError):
            hr.rules_save(self.policy.id, {'standin': self.emp_user.id}, rev)
        with self.assertRaises(UserError):
            hr.rules_save(self.policy.id, {'office_days_on': True, 'office_first_date': False}, rev)
        # in use: a change that leaves a blocker is refused
        with self.assertRaises(UserError):
            hr.rules_save(self.policy.id, {'country_head': False}, rev)
        data = hr.rules_save(self.policy.id, {
            'days_per_year': 25, 'home_city_aliases': 'DEMO Alias',
            'leadership': [self.mgr.id], 'office_days_on': True,
            'office_first_date': '2027-01-08', 'office_every_weeks': 2,
            'arrangements': [{'employee_id': self.other.id, 'note': 'DEMO note', 'date_to': '2027-01-15'}]}, rev)
        self.assertEqual(data['values']['days_per_year'], 25)
        self.assertEqual([p['id'] for p in data['values']['leadership']], [self.mgr.id])
        self.assertEqual(data['values']['arrangements'][0]['employee']['id'], self.other.id)
        # a second screen holding the old revision cannot overwrite it
        with self.assertRaises(UserError):
            self.env['pb.remote.policy'].flush_model()
            self.env.cr.execute("UPDATE pb_remote_policy SET edit_version = edit_version + 1 WHERE id = %s",
                                [self.policy.id])
            self.policy.invalidate_recordset()
            hr.rules_save(self.policy.id, {'days_per_year': 24}, data['values']['revision'])

    def test_h03_new_rules_start_not_in_use_and_start_checks(self):
        sg = self.env.ref('base.sg')
        self.other.user_id = False
        sg_emp = self.env['hr.employee'].create({
            'name': 'DEMO hr SG person', 'company_id': self.company.id,
            'resource_calendar_id': self.calendar.id, 'user_id': self.other_user.id,
            'parent_id': self.mgr.id, 'payroll_country': 'SG'})
        hr = self.hr()
        data = hr.rules_create(self.company.id, sg.id, 'DEMO Lion City')
        pid = data['values']['id']
        self.assertFalse(data['values']['in_use'])
        self.assertEqual(data['values']['home_tz'], 'Asia/Singapore')
        Me = self.env['pb.me.remote']
        self.assertFalse(Me.policy_for(sg_emp), 'not in use: covers nobody')
        texts = [p['text'] for p in data['problems'] if p['kind'] == 'block']
        self.assertIn('Choose the country head.', texts)
        self.assertIn('Choose the CEO.', texts)
        with self.assertRaises(UserError) as caught:
            hr.rules_start(pid, data['values']['revision'])
        self.assertIn('Choose the country head.', str(caught.exception))
        # a country head without a login, a CEO without a login and no stand-in
        self.ceo.user_id = False
        nologin = self.env['hr.employee'].create({'name': 'DEMO hr no login', 'company_id': self.company.id})
        rev = hr.rules_load(pid)['values']['revision']
        data = hr.rules_save(pid, {'country_head': nologin.id, 'ceo': self.ceo.id}, rev)
        texts = [p['text'] for p in data['problems'] if p['kind'] == 'block']
        self.assertIn('The country head has no login. Give them one, or choose someone who has.', texts)
        self.assertIn('The CEO has no login. Choose someone to approve for the CEO.', texts)
        # the CEO without a login is fine with a stand-in
        data = hr.rules_save(pid, {'country_head': self.head.id, 'standin': self.standin_user.id},
                             data['values']['revision'])
        self.assertFalse([p for p in data['problems'] if p['kind'] == 'block'])
        data = hr.rules_start(pid, data['values']['revision'])
        self.assertTrue(data['values']['in_use'])
        self.assertTrue(Me.policy_for(sg_emp), 'in use: covers the people of that country')
        rec = self.send(self.vals(), emp=sg_emp)
        # stop: covers nobody, the request stays readable
        hr.rules_stop(pid, data['values']['revision'])
        self.assertFalse(Me.policy_for(sg_emp))
        self.assertEqual(hr.request_detail(rec.id)['person'], sg_emp.name)
        self.assertEqual(self.env['pb.remote.policy'].browse(pid).exists().id, pid)

    # ============================================================== try it
    def test_h04_try_it_says_what_the_send_does(self):
        hr = self.hr()
        de = self.env.ref('base.de')
        cases = [
            self.vals('2027-03-01', '2027-03-05'),                       # allowed
            self.vals('2027-03-01', '2027-03-15'),                       # 11 days: one request is at most 10
            self.vals('2027-03-01', '2027-03-05', city='DEMO City'),     # the home city: no request
            self.abroad(de, '2027-03-01', '2027-03-05'),                 # 6 hours in March: too far
            self.abroad(self.env.ref('base.in'), '2027-03-01', '2027-03-05'),  # 1 h 30: allowed
        ]
        for vals in cases:
            sample = {'employee_id': self.emp.id, 'place_kind': vals['place_kind'],
                      'country_id': vals['country_id'], 'city': vals['city'], 'tz': vals['tz'],
                      'date_from': vals['date_from'], 'date_to': vals['date_to']}
            tried = hr.rules_preview(self.policy.id, {}, sample)['try']
            vals = dict(vals, purpose='-', contact_phone='-', contact_address='-')
            try:
                with self.env.cr.savepoint():
                    self.send(vals)
                    sent, reason = True, ''
                    raise _Rollback()
            except _Rollback:
                pass
            except UserError as exc:
                sent, reason = False, exc.args[0]
            self.assertEqual(tried['verdict'] == 'allowed', sent, vals)
            if not sent:
                self.assertEqual(tried['reason'], reason, vals)
        # unsaved answers count, and nothing is written
        tried = hr.rules_preview(self.policy.id, {'days_per_request': 12},
                                 {'employee_id': self.emp.id, 'place_kind': 'country',
                                  'city': 'DEMO Town', 'date_from': '2027-03-01',
                                  'date_to': '2027-03-15'})['try']
        self.assertEqual(tried['verdict'], 'allowed')
        self.policy.invalidate_recordset()
        self.assertEqual(self.policy.days_per_request, 10)
        # who approves, with names
        self.assertEqual([s['name'] for s in tried['steps']], [self.mgr_user.name, self.head_user.name])
        # a person of another country of work is not covered
        self.other.payroll_country = 'SG'
        tried = hr.rules_preview(self.policy.id, {}, {'employee_id': self.other.id})['try']
        self.assertEqual(tried['verdict'], 'not_covered')

    # ========================================================== office days
    def _office(self, first='2027-01-08', weeks=2):
        self.policy.write({'office_days_on': True, 'office_first_date': first,
                           'office_every_weeks': weeks})

    def days_of(self, emp, d1, d2):
        return self.env['pb.remote.rules'].office_days(emp, d1, d2).get(emp.id, {})

    def test_h05_office_days_every_two_weeks_with_a_holiday_skipped(self):
        self._office()
        self.holiday(date(2027, 2, 5))
        days = self.days_of(self.emp, date(2027, 1, 4), date(2027, 2, 28))
        self.assertEqual(sorted(days), [date(2027, 1, 8), date(2027, 1, 22), date(2027, 2, 19)],
                         'the holiday is skipped and the later dates do not move')
        self.assertTrue(all(d.weekday() == 4 for d in days))
        self.assertEqual({v['kind'] for v in days.values()}, {'office'})
        # the screen's list names the skipped holiday
        preview = self.env['pb.remote.rules'].office_preview(self.policy, date(2027, 1, 4), 3, self.emp)
        self.assertEqual([(o['date'], o['skipped']) for o in preview],
                         [(date(2027, 1, 8), False), (date(2027, 1, 22), False),
                          (date(2027, 2, 5), True), (date(2027, 2, 19), False)])
        self.assertEqual(preview[2]['holiday'], 'DEMO holiday')

    def test_h06_office_days_across_month_and_year_ends(self):
        self._office('2026-12-25', 1)
        Rules = self.env['pb.remote.rules']
        self.assertEqual(Rules.office_dates(self.policy, date(2026, 12, 28), date(2027, 1, 10)),
                         [date(2027, 1, 1), date(2027, 1, 8)])
        self.assertEqual(Rules.office_dates(self.policy, date(2027, 1, 30), date(2027, 2, 6)),
                         [date(2027, 2, 5)])
        self.assertEqual(Rules.office_dates(self.policy, date(2026, 12, 1), date(2026, 12, 24)), [])
        self._office('2027-01-29', 4)
        self.assertEqual(Rules.office_dates(self.policy, date(2027, 1, 1), date(2027, 3, 31)),
                         [date(2027, 1, 29), date(2027, 2, 26), date(2027, 3, 26)])

    def test_h07_who_has_no_office_day(self):
        self._office('2027-01-08', 1)
        span = (date(2027, 1, 4), date(2027, 1, 31))
        self.assertEqual(len(self.days_of(self.emp, *span)), 4)
        # a job title left out
        job = self.env['hr.job'].create({'name': 'DEMO hr field job', 'company_id': self.company.id})
        self.other.job_id = job
        self.policy.office_excluded_job_ids = [(6, 0, job.ids)]
        self.assertFalse(self.days_of(self.other, *span))
        # an existing arrangement, until 15 January
        self.env['pb.remote.policy.exception'].create({
            'policy_id': self.policy.id, 'employee_id': self.emp.id, 'date_to': '2027-01-15'})
        self.assertEqual(sorted(self.days_of(self.emp, *span)), [date(2027, 1, 22), date(2027, 1, 29)])
        # approved remote work that day shows as remote work instead
        rec = self.send(self.vals('2027-01-22', '2027-01-22'))
        with feature_writes():      # test set-up: the state, not the route
            rec.sudo().write({'state': 'approved'})
        self.assertEqual(self.days_of(self.emp, *span)[date(2027, 1, 22)]['kind'], 'remote')
        # nobody without rules in use, and nothing with office days off
        self.policy.in_use = False
        self.assertFalse(self.days_of(self.mgr, *span))
        self.policy.in_use = True
        self.policy.office_days_on = False
        self.assertFalse(self.days_of(self.mgr, *span))

    def test_h08_approved_leave_shows_as_leave(self):
        self._office('2027-01-08', 1)
        kind = self.env['hr.leave.type'].create({
            'name': 'DEMO hr leave', 'requires_allocation': False, 'company_id': self.company.id,
            'leave_validation_type': 'no_validation'})
        leave = self.env['hr.leave'].with_context(leave_skip_state_check=True).sudo().create({
            'employee_id': self.mgr.id, 'holiday_status_id': kind.id,
            'request_date_from': '2027-01-15', 'request_date_to': '2027-01-15'})
        self.env.cr.execute("UPDATE hr_leave SET state = 'validate' WHERE id = %s", [leave.id])
        leave.invalidate_recordset()
        days = self.days_of(self.mgr, date(2027, 1, 4), date(2027, 1, 22))
        self.assertEqual(days[date(2027, 1, 15)]['kind'], 'leave')
        self.assertEqual(days[date(2027, 1, 8)]['kind'], 'office')

    def test_h09_office_days_read_in_one_pass(self):
        self._office('2027-01-08', 1)
        Rules = self.env['pb.remote.rules']
        people = self.emp | self.mgr | self.head | self.other

        def count(emps, last):
            self.env.invalidate_all()
            before = self.env.cr.sql_log_count
            Rules.office_days(emps, date(2027, 1, 4), last)
            return self.env.cr.sql_log_count - before

        one = count(self.emp, date(2027, 1, 10))
        many = count(people, date(2027, 6, 30))
        self.assertLessEqual(many, one + 2, 'no query per person or per day')

    # =========================================================== HR cancel
    def test_h10_hr_cancel_before_the_start_gives_every_day_back(self):
        rec = self.send(self.vals('2027-03-01', '2027-03-05'))
        self.approve_all(rec)
        Rules = self.env['pb.remote.rules']
        self.assertEqual(Rules.held(self.emp, 2027), (5, 1))
        hr = self.hr(self.hr_user)
        with self.assertRaises(UserError):
            hr.request_cancel(rec.id, 'no')
        detail = hr.request_cancel(rec.id, 'DEMO business need')
        self.assertEqual(detail['status']['key'], 'hr_cancelled')
        self.assertEqual(Rules.held(self.emp, 2027), (0, 0))
        message = rec.message_ids.filtered(lambda m: 'DEMO business need' in (m.body or ''))
        self.assertTrue(message)
        self.assertIn(self.emp_user.partner_id, message.partner_ids, 'the person is told')
        # the person's own page says so
        rows = self.env['pb.me.remote'].with_user(self.emp_user).rows(self.emp)
        self.assertEqual(rows[0]['status']['label'], 'Cancelled by HR')
        self.assertEqual(rows[0]['hr_note'], 'DEMO business need')
        with self.assertRaises(UserError):
            hr.request_cancel(rec.id, 'DEMO again please')

    def test_h11_hr_cancel_after_the_start_gives_back_from_today(self):
        rec = self.send(self.vals('2027-01-05', '2027-01-08'))
        self.approve_all(rec)
        self.startPatcher(patch.object(PbRemoteRules, 'person_today',
                                       lambda self_, emp, pol: date(2027, 1, 7)))
        hr = self.hr(self.hr_user)
        detail = hr.request_detail(rec.id)
        self.assertEqual(detail['cancel']['mode'], 'from_today')
        hr.request_cancel(rec.id, 'DEMO needed in the office')
        rec.invalidate_recordset()
        self.assertEqual(rec.state, 'approved')
        self.assertTrue(rec.cut_short)
        self.assertEqual((rec.date_to, rec.original_date_to), (date(2027, 1, 6), date(2027, 1, 8)))
        self.assertEqual(rec.working_days, 2)
        self.assertEqual(self.env['pb.remote.rules'].held(self.emp, 2027), (2, 1),
                         'the two days already worked stay used')
        self.assertEqual(self.env['pb.me.remote'].status(rec)['key'], 'cut_short')

    # ================================================================ list
    def test_h12_list_filters_totals_and_export(self):
        a = self.send(self.vals('2027-03-01', '2027-03-05', purpose='=SUM(A1:A9)'))
        self.approve_all(a)
        b = self.send(self.abroad(self.env.ref('base.in'), '2027-04-05', '2027-04-06'))
        hr = self.hr(self.hr_user)
        page = hr.requests_page({'year': 2027})
        self.assertEqual(page['total'], 2)
        self.assertEqual(page['counts']['approved'], 1)
        self.assertEqual(page['counts']['waiting'], 1)
        row = next(r for r in page['rows'] if r['id'] == b.id)
        self.assertEqual(row['deciding'], self.mgr_user.name)
        self.assertIn('days 7 of 20', row['used'])
        self.assertIn('requests 2 of 2', row['used'])
        self.assertEqual(hr.requests_page({'place': 'abroad'})['total'], 1)
        self.assertEqual(hr.requests_page({'status': 'approved'})['total'], 1)
        self.assertEqual(hr.requests_page({'year': 2026})['total'], 0)
        # All years by default, so next year's requests do not hide; each
        # row's totals name the year the request starts in.
        self.assertEqual(hr.requests_head()['year'], '')
        every = hr.requests_page({})
        self.assertEqual(every['total'], 2)
        row = next(r for r in every['rows'] if r['id'] == b.id)
        self.assertTrue(row['used'].startswith('2027:'), row['used'])
        self.assertIn('days 7 of 20', row['used'])
        self.assertEqual(hr.requests_page({'country_id': self.vn.id})['total'], 2)
        self.assertEqual(hr.requests_page({'q': 'nobody-like-this'})['total'], 0)
        detail = hr.request_detail(b.id)
        self.assertTrue(detail['abroad'])
        self.assertEqual(detail['time_difference'], '1 h 30 min')
        self.assertIsNone(detail['cancel'], 'only an approved request can be cancelled')
        # the Excel file: a text that looks like a formula stays text
        import openpyxl
        out = hr.requests_export({})
        self.assertEqual(out['count'], 2)
        sheet = openpyxl.load_workbook(io.BytesIO(base64.b64decode(out['file_b64']))).active
        cells = [c for row in sheet.iter_rows() for c in row if c.value == '=SUM(A1:A9)']
        self.assertTrue(cells)
        self.assertEqual(cells[0].data_type, 's')

    # =============================================== ticks through the inbox
    def test_h13_ticks_through_the_approvals_inbox(self):
        rec = self.send(self.abroad(self.env.ref('base.in'), other_item='DEMO laptop'))
        request = self.request_of(rec)
        Inbox = self.env['pb.approval.inbox']
        # the first approver is not the last: no ticks, and a tick sent anyway is dropped
        mine = Inbox.with_user(self.mgr_user).get_request(request.id)
        self.assertEqual(mine['inputs'], [])
        step = self.active_step(rec)
        Inbox.with_user(self.mgr_user).decide(request.id, step.key, 'approve',
                                              inputs={'abroad_ok': True, 'equipment_ok': True})
        rec.invalidate_recordset()
        self.assertFalse(rec.abroad_approved_by, 'a tick from a step that does not ask is not kept')
        # the last approver is asked for both
        head = Inbox.with_user(self.head_user)
        payload = head.get_request(request.id)
        self.assertEqual([i['key'] for i in payload['inputs']], ['abroad_ok', 'equipment_ok'])
        self.assertEqual(payload['inputs'][1]['items'], ['DEMO laptop'])
        step = self.active_step(rec)
        for inputs in (None, {}, {'abroad_ok': True},
                       {'abroad_ok': True, 'equipment_okay': True},
                       {'abroad_ok': 'no', 'equipment_ok': True}):
            with self.assertRaises(UserError, msg=inputs):
                head.decide(request.id, step.key, 'approve', inputs=inputs)
        # "Approve selected" and the dock still refuse it
        self.assertEqual(head.decide_many([request.id], confirmed=True)['done'], 0)
        with self.assertRaises(UserError):
            head.act('pb.remote.work', rec.id, 'approve')
        head.decide(request.id, step.key, 'approve',
                    inputs={'abroad_ok': True, 'equipment_ok': '1', 'not_declared': True})
        rec.invalidate_recordset()
        self.assertEqual(rec.state, 'approved')
        self.assertEqual(rec.abroad_approved_by, self.head_user)
        self.assertEqual(rec.equipment_approved_by, self.head_user)

    def test_h14_other_requests_are_unchanged(self):
        # a request in the country asks for nothing, at any step
        rec = self.send(self.vals())
        request = self.request_of(rec)
        Inbox = self.env['pb.approval.inbox']
        self.assertEqual(Inbox.with_user(self.mgr_user).get_request(request.id)['inputs'], [])
        self.decide(rec, self.mgr_user)
        self.assertEqual(Inbox.with_user(self.head_user).get_request(request.id)['inputs'], [])
        # every other kind of request: the engine's default asks for nothing
        Mixin = self.env['biz.approval.adapter.mixin']
        self.assertEqual(Mixin._approval_decision_inputs(request, request.step_ids[:1]), [])
        for model in self.env.registry.descendants(['biz.approval.adapter.mixin'], '_inherit'):
            if model in ('pb.remote.work', 'biz.approval.adapter.mixin'):
                continue
            Model = self.env[model]
            if Model._abstract:
                continue
            self.assertEqual(type(Model)._approval_decision_inputs,
                             type(Mixin)._approval_decision_inputs, model)


class _Rollback(Exception):
    pass


@tagged('post_install', '-at_install')
class TestRemoteHrPages(HrFixtures, HttpCase):
    """The manager pages draw the declared ticks and pass them as
    `pbin_<key>`; the inbox keeps only the declared keys."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        pin_dbfilter(cls)
        cls._hr_setup('hrp')

    def setUp(self):
        super().setUp()
        self._rw_today()

    def test_h20_the_manager_page_ticks(self):
        rec = self.send(self.abroad(self.env.ref('base.in')))
        self.decide(rec, self.mgr_user)
        request = self.request_of(rec)
        step = self.active_step(rec)
        self.authenticate(self.head_user.login, self.head_user.login)
        page = self.url_open('/my/team/approvals/%s' % request.id, timeout=60)
        self.assertEqual(page.status_code, 200)
        self.assertIn('name="pbin_abroad_ok"', page.text)
        self.assertNotIn('pbin_equipment_ok', page.text, 'no equipment, no equipment tick')
        self.assertIn('I approve working from abroad', page.text)
        data = {'csrf_token': http.Request.csrf_token(self), 'step_key': step.key,
                'lock_revision': request.lock_revision, 'idem': 'demo-p4', 'action': 'approve'}
        refused = self.url_open('/my/team/approvals/%s/decide' % request.id, data=data, timeout=60)
        self.assertIn('I approve working from abroad', refused.text)
        rec.invalidate_recordset()
        self.assertEqual(rec.state, 'submitted')
        done = self.url_open('/my/team/approvals/%s/decide' % request.id,
                             data=dict(data, pbin_abroad_ok='1', idem='demo-p4b'), timeout=60)
        self.assertIn('ok=approve', done.url)
        rec.invalidate_recordset()
        self.assertEqual(rec.state, 'approved')
        self.assertEqual(rec.abroad_approved_by, self.head_user)
