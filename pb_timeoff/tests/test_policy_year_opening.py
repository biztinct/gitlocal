from datetime import date
from unittest.mock import patch
from odoo import fields
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install', 'pb_leave_policy')
class TestPolicyYearOpening(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.policy = cls.env['pb.leave.policy.edition'].create({
            'name': 'Scheduled year test', 'code': 'SCHEDULED_YEAR_TEST',
            'company_id': cls.env.company.id, 'country_id': cls.env.ref('base.vn').id,
            'effective_from': '2030-01-01', 'source_reference': 'Test annual policy'})
        cls.env['pb.leave.policy.rule'].create({'edition_id': cls.policy.id, 'name': 'Annual',
            'category': 'annual', 'quantity': 20, 'counting': 'working', 'limit_period': 'year'})
        cls.policy.action_publish()
        cls.employee = cls.env['hr.employee'].create({'name': 'Scheduled year subject',
            'company_id': cls.env.company.id, 'pb_leave_policy_id': cls.policy.id,
            'pb_policy_full_time_confirmed': True})
        cls.leave_type = cls.env['hr.leave.type'].create({'name': 'Scheduled annual',
            'requires_allocation': True, 'allocation_validation_type': 'no_validation',
            'pb_policy_category': 'annual', 'company_id': cls.env.company.id})

    def _job(self):
        return self.env['pb.leave.policy.year.opening'].create({
            'employee_id': self.employee.id, 'edition_id': self.policy.id,
            'leave_type_id': self.leave_type.id, 'year': 2031,
            'employment_start': '2020-01-01', 'review_reference': 'Approved future opening'})

    def test_scheduled_opening_waits_then_posts_once(self):
        self.policy.post_annual_credit(self.employee.id, self.leave_type.id, 2030, '2020-01-01')
        job = self._job()
        job.action_schedule()
        with patch.object(fields.Date, 'today', return_value=date(2030, 12, 31)):
            job._cron_open_year()
        self.assertEqual(job.state, 'scheduled')
        with patch.object(fields.Date, 'today', return_value=date(2031, 1, 1)):
            job._cron_open_year()
            job._cron_open_year()
        self.assertEqual(job.state, 'done')
        posts = self.env['pb.leave.policy.posting'].search([('employee_id', '=', self.employee.id), ('year', '=', 2031)])
        self.assertEqual(len(posts), 2)
        self.assertEqual(sum(posts.mapped('days')), 28)

    def test_unreconciled_year_blocks_without_partial_annual_grant(self):
        job = self._job()
        job.action_schedule()
        with patch.object(fields.Date, 'today', return_value=date(2031, 1, 1)):
            job._cron_open_year()
        self.assertEqual(job.state, 'blocked')
        self.assertIn('reconciled', job.result)
        self.assertFalse(self.env['hr.leave.allocation'].search([('employee_id', '=', self.employee.id)]))
        with self.assertRaises(UserError):
            job.write({'employment_start': '2031-01-01'})
        with self.assertRaises(AccessError):
            job.write({'state': 'done'})

    def test_reviewed_zero_gets_the_new_grant(self):
        self.policy.post_opening_balance(self.employee.id, self.leave_type.id, '2030-12-31',
                                         0, 0, 0, 'Verified zero at year end')
        job = self._job()
        job.action_schedule()
        with patch.object(fields.Date, 'today', return_value=date(2031, 1, 1)):
            job._cron_open_year()
        self.assertEqual(job.state, 'done')
        posts = self.env['pb.leave.policy.posting'].search([
            ('employee_id', '=', self.employee.id), ('year', '=', 2031)])
        self.assertEqual({p.kind: p.days for p in posts}, {'annual': 20, 'carry': 0})

    def test_archived_employee_does_not_receive_grant(self):
        job = self._job()
        job.action_schedule()
        self.employee.active = False
        with patch.object(fields.Date, 'today', return_value=date(2031, 1, 1)):
            job._cron_open_year()
        self.assertEqual(job.state, 'blocked')
        self.assertIn('archived', job.result)

    def test_wrong_wellness_kind_rolls_back_annual_credit(self):
        self.policy.post_annual_credit(self.employee.id, self.leave_type.id, 2030, '2020-01-01')
        job = self._job()
        job.wellness_type_id = self.leave_type
        job.action_schedule()
        with patch.object(fields.Date, 'today', return_value=date(2031, 1, 1)):
            job._cron_open_year()
        self.assertEqual(job.state, 'blocked')
        self.assertIn('sick leave', job.result)
        self.assertFalse(self.env['pb.leave.policy.posting'].search([
            ('employee_id', '=', self.employee.id), ('year', '=', 2031)]))

    def _advance(self):
        import json
        self.policy.post_annual_credit(self.employee.id, self.leave_type.id, 2030, '2020-01-01')
        job = self._job()
        job.action_schedule()
        conf = job._planning(job.company_id, job.year)
        conf.update(enabled=True, expires='2031-06-30')
        self.env['ir.config_parameter'].sudo().set_param(job._planning_key(job.company_id, job.year), json.dumps(conf))
        return job

    def _book(self, first, last):
        return self.env['hr.leave'].with_context(leave_fast_create=True).create({
            'employee_id': self.employee.id, 'holiday_status_id': self.leave_type.id,
            'request_date_from': first, 'request_date_to': last, 'pb_policy_evidence_ref': 'Demo signed request', 'name': 'Demo annual leave'})

    def test_future_reservations_and_final_opening(self):
        job = self._advance()
        def forecast():
            return job._for_dates(self.employee, self.leave_type, date(2031, 1, 6), date(2031, 1, 7))
        with patch.object(fields.Date, 'today', return_value=date(2030, 11, 30)):
            self.assertFalse(forecast())
        with patch.object(fields.Date, 'today', return_value=date(2030, 12, 1)):
            self.assertEqual(forecast()['left'], 20)
        with patch.object(fields.Date, 'today', return_value=date(2030, 12, 27)):
            self.assertEqual(forecast()['left'], 28)
            with self.assertRaisesRegex(ValidationError, 'separate annual'), self.cr.savepoint():
                self._book('2030-12-31', '2031-01-02')
            booking = self._book('2031-01-06', '2031-01-07')
            self.assertEqual(forecast()['waiting'], 2)
            with self.assertRaises(ValidationError), self.cr.savepoint():
                booking.write({'request_date_to': '2031-03-31'})
            self.assertEqual(forecast()['left'], 26)
            booking.with_context(pb_leave_engine_apply=True).action_approve()
            self.assertEqual(forecast()['booked'], 2)
            self.assertEqual(forecast()['left'], 26)
            balance = self.env['pb.timeoff']._pb_balance_numbers(
                self.employee.ids, self.leave_type.ids, today=date(2030, 12, 27))
            self.assertEqual(balance[self.employee.id, self.leave_type.id]['balance'], 20)
            with self.assertRaises(ValidationError), self.cr.savepoint():
                self._book('2031-02-03', '2031-03-31')
            self.assertEqual(job.state, 'scheduled')
        with patch.object(fields.Date, 'today', return_value=date(2031, 1, 1)):
            job._cron_open_year()
            job._cron_open_year()
            self.assertEqual(job.state, 'done', job.result)
            posts = self.env['pb.leave.policy.posting'].search([
                ('employee_id', '=', self.employee.id), ('year', '=', 2031)])
            self.assertEqual(len(posts), 2)
            self.assertEqual(posts.filtered(lambda p: p.kind == 'carry').allocation_id.date_to, date(2031, 6, 30))

    def test_projection_reserves_pending_prior_days_and_releases_on_refusal(self):
        job = self._advance()
        conf = job._planning(job.company_id, job.year)
        with patch.object(fields.Date, 'today', return_value=date(2030, 12, 28)):
            pending = self._book('2030-12-02', '2030-12-19')
            self.assertEqual(job._forecast(fields.Date.today(), conf)['carry'], 6)
            last_day = self._book('2030-12-31', '2030-12-31')
            self.assertEqual(job._forecast(fields.Date.today(), conf)['carry'], 5)
            last_day.with_context(pb_leave_engine_apply=True).action_refuse()
            pending.with_context(pb_leave_engine_apply=True).action_refuse()
            self.assertEqual(job._forecast(fields.Date.today(), conf)['carry'], 8)

    def test_january_shortfall_is_flagged(self):
        job = self._advance()
        with patch.object(fields.Date, 'today', return_value=date(2030, 12, 28)):
            self._book('2031-01-06', '2031-02-11')
            with self.assertRaises(UserError):
                job._check_reserved_days(4, date(2031, 6, 30))
            with self.assertRaises(ValidationError), self.cr.savepoint():
                self._book('2031-07-01', '2031-07-03')
            late = self._book('2030-12-02', '2030-12-23')
            late.with_context(pb_leave_engine_apply=True).action_approve()
            self.assertTrue(job._forecast(fields.Date.today(), job._planning(job.company_id, job.year))['short'])
        with patch.object(fields.Date, 'today', return_value=date(2031, 1, 1)):
            job._cron_open_year()
            self.assertEqual(job.state, 'blocked')
            self.assertIn('exceed the final balance', job.result)
            self.assertFalse(self.env['pb.leave.policy.posting'].search([
                ('employee_id', '=', self.employee.id), ('year', '=', 2031)]))
