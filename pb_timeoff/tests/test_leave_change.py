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

    def _assert_message(self, lv, kind, subject, result):
        self.assertTrue(result['notified'])
        self.assertTrue(result['alerted'])
        log = self.to._visible_changes(self.emp.ids).filtered(lambda row: row.leave_id == lv)
        self.assertEqual(len(log), 1)
        dates = self.to._range(lv.request_date_from, lv.request_date_to)
        alerts = self.env['pb.me.alert'].sudo().search([
            ('user_id', '=', self.staff.id), ('res_id', '=', lv.id), ('kind', '=', kind)])
        self.assertEqual(len(alerts), 1)
        self.assertEqual(log.alert_id, alerts)
        self.assertEqual(alerts.key, 'leave-change:%s' % log.id)
        self.assertEqual(alerts.company_id, self.company)
        sentence = alerts.with_context(lang='en_US')._sentence({})
        self.assertIn(subject, sentence)
        self.assertIn(dates, sentence)
        inbox = self._as(self.staff).env['pb.me.alert']._open_inbox()
        self.assertIn((sentence, 'Reason: Returned early'), [(item['text'], item['reason']) for item in inbox['new']])
        reader = self._as(self.staff)
        self.assertEqual(reader._employee_changes(self.emp, leaves=lv)[lv.id]['reason'], 'Reason: Returned early')
        self.assertFalse(self._as(self.outsider)._employee_changes(self.emp, leaves=lv))
        if 'pb.ess.workforce' in reader.env:
            requests = reader.env['pb.ess.workforce'].get_my_leave()['requests']
            own = next(r for r in requests if r['id'] == lv.id)
            self.assertEqual(own['change'], {'title': subject, 'reason': 'Reason: Returned early'})
        mail = self.env['mail.mail'].sudo().search([
            ('model', '=', 'hr.leave'), ('res_id', '=', lv.id), ('subject', '=', subject)])
        self.assertEqual(len(mail), 1)
        self.assertEqual(log.mail_id, mail)
        self.assertEqual(mail.state, 'outgoing')
        self.assertFalse(mail.auto_delete)
        self.assertEqual((mail.mail_message_id.model, mail.mail_message_id.res_id), ('hr.leave', lv.id))
        self.assertEqual(mail.email_to, self.emp.work_email)
        self.assertIn(dates, mail.body_html)
        self.assertIn(log.before['label'], mail.body_html)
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
        self.assertFalse(self.env['pb.me.alert'].sudo().search([
            ('res_model', '=', 'hr.leave'), ('res_id', '=', lv.id), ('kind', '=', 'leave_cancel')]))
        self.assertFalse(self.env['mail.mail'].sudo().search([
            ('model', '=', 'hr.leave'), ('res_id', '=', lv.id), ('subject', '=', 'Your leave was cancelled')]))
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
        self._assert_message(lv, 'leave_cancel', 'Your leave was cancelled', result)

    def test_shorten_balance_calendar_and_history(self):
        lv, facts = self._book()
        original = self.to._range(self.monday, self.monday + timedelta(days=4))
        shorter = self.to._range(self.monday + timedelta(days=1), self.monday + timedelta(days=3))
        self.assertTrue(facts['can_shorten'])
        self.assertEqual(facts['label'], original)
        self.assertNotIn('/', original)
        change = self._trim(1, 3)
        pv = self.to.preview_approved_change(facts, change)
        self.assertEqual(pv['after']['label'], shorter)
        result = self.to.save_approved_change(facts, change, 'Returned early', pv)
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
        self.assertIn(original, row['what'])
        self.assertIn(shorter, row['what'])
        self.assertIn('Returned early', row['what'])
        self.assertIn(self.officer.name, row['by'])
        self.assertTrue(row['date'])
        self.assertFalse(row['effect'])
        entries = self.to.get_records_tab(scope={'country': self.emp.pb_leave_country_id.code},
                                          type_id=facts['type_id'], view='entries')
        self.assertIn(row['what'], [item['what'] for item in entries['rows']])
        with self.assertRaises(UserError):
            self.to.preview_approved_change(facts, {'action': 'cancel'})
        self._assert_message(lv, 'leave_trim', 'Your leave was shortened', result)

    def test_dates_follow_the_reader_and_the_employee(self):
        lv, facts = self._book()
        for lang in ('vi_VN', 'id_ID'):
            if not self.env['res.lang']._lang_get(lang):
                self.env['res.lang']._activate_lang(lang)
        self.staff.lang = 'vi_VN'
        self._save(facts, self._trim(0, 1))
        log = self.to._visible_changes(self.emp.ids)
        for lang in ('en_US', 'vi_VN', 'id_ID'):
            reader = self.to.with_context(lang=lang)
            dates = reader._range(lv.request_date_from, lv.request_date_to)
            self.assertNotIn('/', dates)
            self.assertEqual(reader._approved_facts(lv)['label'], dates)
            self.assertIn(dates, reader._change_summary(log))
            self.assertIn(dates, log.alert_id.with_context(lang=lang)._sentence({}))
            if lang == self.staff.lang:
                self.assertIn(dates, log.mail_id.body_html)
        # A one-day preview and its email use the same weekday as the drawer.
        self.staff.lang = 'id_ID'
        self._save(self.to._approved_facts(lv), self._trim(0, 0))
        latest = self.to._visible_changes(self.emp.ids)[-1]
        single = self.to.with_context(lang='id_ID')._range(self.monday, self.monday)
        self.assertIn(single, latest.mail_id.body_html)
        self.assertIn(single, latest.alert_id.with_context(lang='id_ID')._sentence({}))

    def test_same_dates_half_day_and_two_distinct_employee_messages(self):
        end = self.monday + timedelta(days=1)
        lv, facts = self._book('half_day', request_date_to=end)
        self._save(facts, self._trim(0, 1, period_to='am'))
        log = self.to._visible_changes(self.emp.ids)
        detail = 'morning only on ' + self.to._fmt(end)
        self.assertIn(detail, log.mail_id.body_html)
        self.assertIn(detail, self.to._change_summary(log))
        cancel = {'action': 'cancel'}
        facts = self.to._approved_facts(lv)
        pv = self.to.preview_approved_change(facts, cancel)
        reason = '<b>Plans changed</b> & confirmed'
        self.to.save_approved_change(facts, cancel, reason, pv)
        reader = self._as(self.staff)
        messages = reader.env['pb.me.alert']._open_inbox()['new']
        shortened, = [m for m in messages if 'shortened' in m['text']]
        self.assertIn(detail, shortened['text'])
        self.assertEqual(shortened['reason'], 'Reason: Returned early')
        self.assertIn('Reason: ' + reason, [m['reason'] for m in messages if 'cancelled' in m['text']])
        self.assertEqual(reader._employee_changes(self.emp, leaves=lv)[lv.id]['reason'], 'Reason: ' + reason)

    def test_one_whole_day_can_only_be_cancelled(self):
        lv, facts = self._book(request_date_to=self.monday)
        self.assertFalse(facts['can_shorten'])
        self.assertEqual(self._save(facts, {'action': 'cancel'})['state'], 'cancel')
        self.assertEqual(lv.state, 'cancel')
        lv, facts = self._book('half_day', request_date_to=self.monday)
        self.assertTrue(facts['can_shorten'])
        self._save(facts, self._trim(0, 0, period_from='am'))
        self.assertFalse(self.to._approved_facts(lv)['can_shorten'])

    def test_missing_mail_does_not_hide_a_saved_alert(self):
        lv, facts = self._book()
        # A truthy sender return value is insufficient without a real row.
        with patch.object(type(self.env['mail.template']), 'send_mail', return_value=2147483647):
            result = self._save(facts, self._trim())
        self.assertFalse(result['notified'])
        self.assertTrue(result['alerted'])
        log = self.to._visible_changes(self.emp.ids)
        self.assertFalse(log.mail_id)
        self.assertEqual(log.alert_id.res_id, lv.id)

    def test_missing_alert_does_not_hide_a_queued_email(self):
        lv, facts = self._book()
        with patch.object(type(self.env['pb.me.alert']), '_queue_alerts', return_value=None):
            result = self._save(facts, {'action': 'cancel'})
        self.assertTrue(result['notified'])
        self.assertFalse(result['alerted'])
        log = self.to._visible_changes(self.emp.ids)
        self.assertFalse(log.alert_id)
        self.assertEqual(log.mail_id.res_id, lv.id)

    def test_no_address_and_alerts_off_still_confirm_the_change(self):
        lv, facts = self._book()
        self.company.sudo().pbme_alerts_on = False
        self.emp.work_email = False
        self.staff.partner_id.email = False
        self.emp.work_contact_id.email = False
        result = self._save(facts, {'action': 'cancel'})
        self.assertEqual(lv.state, 'cancel')
        self.assertFalse(result['notified'])
        self.assertFalse(result['alerted'])
        log = self.to._visible_changes(self.emp.ids)
        self.assertFalse(log.mail_id or log.alert_id)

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
        for reason in (' ', 'x' * 251, 'odoo', 'Mixed oDoO name', 'Reason\x00'):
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

    def _slip(self, first, last, *, state='done', employee=None, run=None):
        """A plain payslip with no saved leave inputs or snapshot."""
        slip = self.env['hr.payslip'].sudo().with_company(self.company).create({
            'name': 'Leave period test', 'employee_id': (employee or self.emp).id,
            'company_id': self.company.id, 'date_from': self.monday + timedelta(days=first),
            'date_to': self.monday + timedelta(days=last), 'state': state,
            'payslip_run_id': run.id if run else False,
        })
        if 'application_snapshot_id' in slip._fields:
            self.assertFalse(slip.application_snapshot_id)
        return slip

    def test_unlinked_finished_slip_blocks_preview_and_save_after_pay_finishes(self):
        lv, facts = self._book()
        actions = [self._trim(0, 2), {'action': 'cancel'}]
        previews = [self.to.preview_approved_change(facts, action) for action in actions]
        before = self.to._change_left(lv)
        meeting = lv.meeting_id
        original = (meeting.start, meeting.stop)
        self._slip(3, 3)  # Thursday only, after both previews were made.
        expected = 'Already used in finished pay: %s. Ask payroll to review the pay first.' % (
            self.to._fmt(self.monday + timedelta(days=3)))
        for action, preview in zip(actions, previews):
            with self.subTest(action=action):
                with self.assertRaises(UserError) as refused:
                    self.to.preview_approved_change(facts, action)
                self.assertEqual(str(refused.exception), expected)
                with self.assertRaises(UserError) as refused:
                    self.to.save_approved_change(facts, action, 'Plans changed', preview)
                self.assertEqual(str(refused.exception), expected)
                self.assertEqual(lv.state, 'validate')
                self.assertEqual(self.to._approved_facts(lv), facts)
                self.assertEqual(self.to._change_left(lv), before)
                self.assertTrue(meeting.active)
                self.assertEqual((meeting.start, meeting.stop), original)
                self.assertFalse(self.to._visible_changes(self.emp.ids))

    def test_draft_slip_does_not_stop_cancellation(self):
        lv, facts = self._book()
        self._slip(0, 4, state='draft')
        self._save(facts, {'action': 'cancel'})
        self.assertEqual(lv.state, 'cancel')

    def test_finished_period_ending_sunday_does_not_charge_the_weekend(self):
        # Thursday to Tuesday. Keep both paid work days, remove next week's
        # two days and the intervening weekend at the end of the pay period.
        day = lambda offset: self.monday + timedelta(days=offset)
        lv, facts = self._book(request_date_from=day(3), request_date_to=day(8))
        self.assertEqual(lv.number_of_days, 4)
        self._slip(0, 6)
        with self.assertRaises(UserError) as refused:
            self.to.preview_approved_change(facts, {'action': 'cancel'})
        self.assertEqual(str(refused.exception),
                         'Already used in finished pay: %s, %s. Ask payroll to review the pay first.'
                         % (self.to._fmt(day(3)), self.to._fmt(day(4))))
        self._save(facts, self._trim(3, 4))
        self.assertEqual((lv.request_date_to, lv.number_of_days), (day(4), 2))

    def test_pay_covering_only_a_public_holiday_allows_cancel(self):
        calendar = self.company.resource_calendar_id
        holiday = self.monday + timedelta(days=2)
        self.env['pb.holidays'].sudo()._create_row(
            self.company, calendar, 'Day off', holiday, holiday, calendars=calendar)
        lv, facts = self._book()
        self.assertEqual(lv.number_of_days, 4)
        self._slip(2, 2)
        self._save(facts, {'action': 'cancel'})
        self.assertEqual(lv.state, 'cancel')

    def test_finished_pay_only_on_kept_days_allows_trim_at_both_ends(self):
        lv, facts = self._book()
        self._slip(1, 3)
        self._save(facts, self._trim(1, 3))
        self.assertEqual((lv.request_date_from, lv.request_date_to),
                         (self.monday + timedelta(days=1), self.monday + timedelta(days=3)))
        self.assertEqual(lv.number_of_days, 3)

    def test_another_employees_finished_pay_does_not_block(self):
        lv, facts = self._book()
        other = self.env['hr.employee'].sudo().with_company(self.company).create({
            'name': 'Other employee', 'company_id': self.company.id,
            'resource_calendar_id': self.company.resource_calendar_id.id})
        self._slip(0, 4, employee=other)
        self._save(facts, self._trim(0, 2))
        self.assertEqual(lv.number_of_days, 3)

    def test_finished_run_includes_draft_but_excludes_rejected_slips(self):
        lv, facts = self._book()
        run = self.env['hr.payslip.run'].sudo().with_company(self.company).create({
            'name': 'Finished period', 'date_start': self.monday,
            'date_end': self.monday + timedelta(days=4), 'state': 'done'})
        self._slip(0, 0, state='cancel', run=run)
        self._slip(1, 1, state='draft', run=run)
        self._slip(2, 2, state='verify', run=run)
        self.assertEqual(self.to._finished_leave_days(lv, {self.monday + timedelta(days=i) for i in range(5)}),
                         {self.monday + timedelta(days=i) for i in (1, 2)})
        with self.assertRaisesRegex(UserError, 'finished pay'):
            self.to.preview_approved_change(facts, self._trim(2, 4))
        self._save(facts, self._trim(1, 4))
        self.assertEqual(lv.number_of_days, 4)

    def test_finished_pay_and_half_day_edges(self):
        lv, facts = self._book('half_day', request_date_from_period='pm')
        with self.assertRaises(UserError):
            self.to.preview_approved_change(facts, self._trim(0, 1))
        self._slip(0, 0)
        with self.assertRaisesRegex(UserError, 'finished pay'):
            self.to.preview_approved_change(facts, {'action': 'cancel'})
        self._save(facts, self._trim(0, 0, period_from='pm'))
        self.assertEqual(lv.number_of_days, 0.5)
        self.assertEqual(lv.request_date_from_period, 'pm')

    def test_hours_and_no_balance(self):
        lv, facts = self._book('hour', False, request_date_to=self.monday,
                               request_hour_from=9, request_hour_to=12)
        self.assertTrue(facts['can_shorten'])
        pv = self.to.preview_approved_change(facts, self._trim(0, 0, hour_from='10:00', hour_to='12:00'))
        self.assertIsNone(pv['new'])
        self.assertEqual(pv['after']['amount'], 2)
        with self.assertRaises(UserError):
            self.to.preview_approved_change(facts, self._trim(0, 0, hour_from='08:00', hour_to='10:00'))
        self.assertEqual(lv.request_hour_from, 9)
