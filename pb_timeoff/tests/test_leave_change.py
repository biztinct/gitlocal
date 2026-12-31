"""Run with --test-tags leavecancel on an isolated test copy."""
from datetime import date, timedelta
from unittest.mock import patch

from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install', 'leavecancel')
class TestApprovedLeaveChange(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env['res.company'].create({
            'name': 'Leave change test', 'country_id': cls.env.ref('base.vn').id})
        cls.other = cls.env['res.company'].create({'name': 'Separate leave company'})
        cls.company.resource_calendar_id.tz = 'UTC'

        def user(name, company, *groups):
            login = 'leavechange.%s@example.invalid' % name
            return cls.env['res.users'].with_context(no_reset_password=True).create({
                'name': name, 'login': login, 'email': login, 'tz': 'UTC', 'lang': 'en_US',
                'company_ids': [(6, 0, company.ids)], 'company_id': company.id,
                'group_ids': [(6, 0, [cls.env.ref(g).id for g in ('base.group_user', *groups)])]})

        cls.officer = user('officer', cls.company, 'hr_holidays.group_hr_holidays_user')
        cls.outsider = user('outside', cls.other, 'hr_holidays.group_hr_holidays_user')
        cls.staff = user('staff', cls.company)
        cls.payroll = user('payroll', cls.company, 'om_hr_payroll.group_hr_payroll_manager')
        cls.emp = cls.env['hr.employee'].sudo().create({
            'name': 'Sample employee', 'user_id': cls.staff.id, 'work_email': cls.staff.email,
            'company_id': cls.company.id, 'resource_calendar_id': cls.company.resource_calendar_id.id,
            'tz': 'UTC'})
        cls.monday = date.today() + timedelta(days=14 - date.today().weekday())
        cls.to = cls._as(cls.officer)

    @classmethod
    def _as(cls, user):
        return cls.env['pb.timeoff'].with_user(user).with_context(
            allowed_company_ids=user.company_id.ids, lang='en_US', tz='UTC')

    def _book(self, unit='day', counted=True, **extra):
        kind = self.env['hr.leave.type'].sudo().with_company(self.company).create({
            'name': 'Sample leave', 'request_unit': unit, 'company_id': self.company.id,
            'requires_allocation': counted, 'allocation_validation_type': 'hr',
            'leave_validation_type': 'no_validation', 'create_calendar_meeting': True})
        kind.write({'country_id': False, 'pb_policy_country_id': False})
        common = dict(employee_id=self.emp.id, holiday_status_id=kind.id)
        if counted:
            grant = self.env['hr.leave.allocation'].sudo().with_company(self.company).create(dict(
                common, name='Test grant', date_from=date.today(), number_of_days=10, allocation_type='regular'))
            if grant.state != 'validate':
                grant.action_approve()
        vals = dict(common, request_date_from=self.monday, request_date_to=self.monday + timedelta(days=4))
        vals.update(extra)
        lv = self.env['hr.leave'].sudo().with_company(self.company).with_context(
            mail_notify_force_send=False).create(vals)
        self.assertEqual(lv.state, 'validate')
        facts = self.to.get_person_panel(self.emp.id, kind.id)['requests'][0]['change']
        self.assertTrue(facts)
        return lv, facts

    def _trim(self, first=0, last=2, **parts):
        return dict(action='shorten', date_from=str(self.monday + timedelta(days=first)),
                    date_to=str(self.monday + timedelta(days=last)), **parts)

    def _save(self, facts, change):
        pv = self.to.preview_approved_change(facts, change)
        return self.to.save_approved_change(facts, change, '  Returned early  ', pv)

    def _assert_message(self, lv, kind, subject):
        alerts = self.env['pb.me.alert'].sudo().search([
            ('user_id', '=', self.staff.id), ('res_id', '=', lv.id), ('kind', '=', kind)])
        self.assertEqual(len(alerts), 1)
        self.assertEqual(alerts.company_id, self.company)
        self.assertIn(subject, alerts.with_context(lang='en_US')._sentence({}))
        mail = self.env['mail.mail'].sudo().search([
            ('model', '=', 'hr.leave'), ('res_id', '=', lv.id), ('subject', '=', subject)])
        self.assertEqual(len(mail), 1)
        self.assertEqual(mail.email_to, self.emp.work_email)
        self.assertIn('Returned early', mail.body_html)
        self.assertNotIn('odoo', mail.body_html.lower())

    def test_cancel_preview_is_reversible_and_saves_once(self):
        lv, facts = self._book()
        change = {'action': 'cancel'}
        meeting = lv.meeting_id
        pv = self.to.preview_approved_change(facts, change)
        self.assertEqual((pv['old'], pv['new']), (5, 10))
        self.assertEqual(lv.state, 'validate')
        self.assertTrue(meeting.active)
        self.assertFalse(self.to._visible_changes(self.emp.ids))
        result = self.to.save_approved_change(facts, change, 'Returned early', pv)
        self.assertEqual((result['state'], lv.state), ('cancel', 'cancel'))
        self.assertFalse(meeting.active)
        self.assertNotIn(lv.id, [r['id'] for r in self.to.get_calendar_day(day=str(self.monday))['leaves']])
        self.assertFalse(self.env['resource.calendar.leaves'].sudo().search([('holiday_id', '=', lv.id)]))
        panel = self.to.get_person_panel(self.emp.id, facts['type_id'])
        self.assertEqual(panel['requests'][0]['state'], 'cancel')
        self.assertFalse(panel['requests'][0]['change'])
        self.assertEqual(panel['record']['rows'][-1]['run'], 10)
        with self.assertRaises(AccessError):
            self.to.save_approved_change(facts, change, 'Retry', pv)
        self._assert_message(lv, 'leave_cancel', 'Your leave was cancelled')

    def test_shorten_balance_calendar_and_history(self):
        lv, facts = self._book()
        self._save(facts, self._trim(1, 3))
        self.assertEqual((lv.state, lv.number_of_days), ('validate', 3))
        self.assertEqual(lv.request_date_from, self.monday + timedelta(days=1))
        self.assertNotIn(lv.id, [r['id'] for r in self.to.get_calendar_day(day=str(self.monday))['leaves']])
        self.assertIn(lv.id, [r['id'] for r in self.to.get_calendar_day(day=str(lv.request_date_from))['leaves']])
        resource = self.env['resource.calendar.leaves'].sudo().search([('holiday_id', '=', lv.id)])
        self.assertEqual((resource.date_from, resource.date_to), (lv.date_from, lv.date_to))
        self.assertTrue(lv.meeting_id.active)
        self.assertEqual(lv.meeting_id.stop.date(), lv.request_date_to)
        panel = self.to.get_person_panel(self.emp.id, facts['type_id'])
        self.assertEqual(panel['requests'][0]['change']['amount'], 3)
        self.assertEqual(panel['record']['rows'][-1]['run'], 7)
        self.assertEqual(self.to._change_left(lv), 7)
        row, = [r for r in panel['record']['rows'] if r.get('history')]
        self.assertIn('Returned early', row['what'])
        self.assertIn(self.officer.name, row['by'])
        self.assertTrue(row['date'])
        self.assertFalse(row['effect'])
        entries = self.to.get_records_tab(scope={'country': self.emp.pb_leave_country_id.code},
                                          type_id=facts['type_id'], view='entries')
        self.assertIn(row['what'], [item['what'] for item in entries['rows']])
        with self.assertRaises(UserError):
            self.to.preview_approved_change(facts, {'action': 'cancel'})
        self._assert_message(lv, 'leave_trim', 'Your leave was shortened')

    def test_permission_reason_stale_preview_and_no_extension(self):
        lv, facts = self._book()
        change = self._trim()
        pv = self.to.preview_approved_change(facts, change)
        for user in (self.staff, self.outsider, self.payroll):
            with self.assertRaises(AccessError):
                self._as(user).preview_approved_change(facts, change)
            with self.assertRaises(AccessError):
                self._as(user).save_approved_change(facts, change, 'Retry', pv)
        self.assertFalse(self._as(self.payroll).get_person_panel(self.emp.id)['requests'][0]['change'])
        with self.assertRaises(AccessError):
            self.to.env['pb.leave.change'].search([])
        for reason in (' ', 'x' * 251, 'odoo', 'Reason\x00'):
            with self.assertRaises(UserError):
                self.to.save_approved_change(facts, change, reason, pv)
        for bad in (self._trim(-1, 1), self._trim(0, 4), self._trim(3, 6), self._trim(3, 2),
                    dict(change, state='validate'), {'action': 'move'}):
            with self.assertRaises(UserError):
                self.to.preview_approved_change(facts, bad)
        with self.assertRaises(UserError):
            self.to.save_approved_change(facts, self._trim(1, 3), 'Changed dates', pv)
        self.assertEqual(lv.number_of_days, 5)
        self.assertFalse(self.to._visible_changes(self.emp.ids))

    def test_locked_date_rechecked_only_on_removed_days(self):
        if 'pb.wf.lock' not in self.env:
            self.skipTest('Weekly Close is not installed')
        lv, facts = self._book('half_day')
        pv = self.to.preview_approved_change(facts, {'action': 'cancel'})
        self.env['pb.wf.lock'].sudo().with_company(self.company).lock_day(self.company.id, self.monday)
        with self.assertRaisesRegex(UserError, 'Locked dates'):
            self.to.save_approved_change(facts, {'action': 'cancel'}, 'Retry', pv)
        with self.assertRaisesRegex(UserError, 'Locked dates'):
            self.to.preview_approved_change(facts, self._trim(period_from='pm'))
        self._save(facts, self._trim(period_to='am'))
        self.assertEqual(lv.request_date_to_period, 'am')
        self.assertEqual(lv.number_of_days, 2.5)

    def test_finished_pay_and_half_day_edges(self):
        lv, facts = self._book('half_day', request_date_from_period='pm')
        with self.assertRaises(UserError):
            self.to.preview_approved_change(facts, self._trim(0, 1))
        with patch.object(type(self.to), '_finished_leave_days', return_value={self.monday}):
            with self.assertRaisesRegex(UserError, 'finished pay'):
                self.to.preview_approved_change(facts, {'action': 'cancel'})
        self._save(facts, self._trim(0, 0, period_from='pm'))
        self.assertEqual(lv.number_of_days, 0.5)
        self.assertEqual(lv.request_date_from_period, 'pm')

    def test_hours_and_no_balance(self):
        lv, facts = self._book('hour', False, request_date_to=self.monday,
                               request_hour_from=9, request_hour_to=12)
        pv = self.to.preview_approved_change(facts, self._trim(0, 0, hour_from='10:00', hour_to='12:00'))
        self.assertIsNone(pv['new'])
        self.assertEqual(pv['after']['amount'], 2)
        with self.assertRaises(UserError):
            self.to.preview_approved_change(facts, self._trim(0, 0, hour_from='08:00', hour_to='10:00'))
        self.assertEqual(lv.request_hour_from, 9)
