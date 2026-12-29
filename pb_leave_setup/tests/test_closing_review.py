from datetime import date
from unittest.mock import patch

from odoo import Command, fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user


@tagged('post_install', '-at_install', 'pb_leave_policy_studio')
class TestClosingReview(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.studio = cls.env['pb.leave.policy.studio']
        country = cls.env.ref('base.is')
        cls.policy = cls.env['pb.leave.policy.edition'].create({
            'name': 'Demo close', 'code': 'DEMO-CLOSE', 'country_id': country.id,
            'effective_from': '2030-01-01', 'annual_days': 20, 'carry_basis': 'service',
            'carry_cap': 8, 'opening_cap': 45, 'source_reference': 'Demo rules',
            'joiner_proration': 'half_month', 'exit_proration': 'half_month', 'round_exit_days': True,
            'rule_ids': [Command.create(dict(category='annual', name='Demo annual', quantity=20,
                counting='working', limit_period='year'))]})
        cls.policy.action_publish()
        cls.employee = cls.env['hr.employee'].create(dict(
            name='Demo Closing Review', employee_id='CLOSE01', work_email='close01@example.invalid',
            date_of_joining='2029-01-10', pb_leave_policy_id=cls.policy.id,
            pb_leave_country_id=country.id, pb_policy_full_time_confirmed=True))
        cls.kind = cls.env['hr.leave.type'].create(dict(name='Demo close annual',
            pb_policy_category='annual', pb_policy_country_id=country.id, company_id=cls.env.company.id,
            requires_allocation=True, allocation_validation_type='no_validation'))
        cls.line = 'close01@example.invalid,CLOSE01,2029-01-10,IS,'

    def test_months_and_precision(self):
        p = self.policy
        self.assertEqual(p._joiner_days(date(2030,10,15),2030),5)
        self.assertAlmostEqual(p._joiner_days(date(2030,10,16),2030),20*2.5/12)
        self.assertEqual(p._exit_months(date(2030,1,1),date(2030,1,15)),0.5)
        self.assertEqual(p._exit_months(date(2030,1,1),date(2030,1,16)),1)
        self.assertEqual(p._exit_days(1),1.67)
        self.assertAlmostEqual(p.copy({'round_exit_days':False})._exit_days(1),20/12)

    def test_identity_permissions_and_invalid_amounts(self):
        reader = new_test_user(self.env,login='DEMO_read_close',groups='base.group_user')
        with self.assertRaises(AccessError):
            self.studio.with_user(reader).preview_closing(2031,self.line+'8')
        with patch.object(fields.Date, 'today', return_value=date(2030,12,28)):
            for text in (self.line+'-1',self.line+'nan',self.line+'100',self.line+'',
                         self.line.replace('CLOSE01','bad')+'8', self.line.replace('IS','GB')+'8',
                         self.line+'8\n'+self.line+'12'):
                self.assertTrue(all(r.get('issue') for r in self.studio.preview_closing(2031,text)))

    def test_import_and_revise_after_opening(self):
        def approve(days):
            line = self.line+str(days)
            rows = self.studio.preview_closing(2031,line)
            self.assertFalse(rows[0].get('issue'),rows)
            self.studio.approve_closing(2031,line,rows,'Approved by demo HR')
            return rows
        with patch.object(fields.Date,'today', return_value=date(2030,12,28)):
            first = approve(12)
            with self.assertRaises(UserError):
                self.studio.approve_closing(2031,self.line+'12',first,'Stale')
            self.assertEqual(approve(15)[0]['change'],3)
            job = self.env['pb.leave.policy.year.opening'].create(dict(
                employee_id=self.employee.id,edition_id=self.policy.id,leave_type_id=self.kind.id,
                year=2031,employment_start='2029-01-10',review_reference='Approved demo'))
            job.action_schedule()
            self.assertEqual(job._forecast(fields.Date.today(),job._planning(job.company_id,2031))['left'],35)
        with patch.object(fields.Date,'today', return_value=date(2031,1,1)):
            job._cron_open_year()
            self.assertEqual(job.state,'done',job.result)
            def total():
                return sum(self.env['hr.leave.allocation'].search([
                    ('employee_id','=',self.employee.id),('state','=','validate')]).mapped('number_of_days'))
            self.assertEqual(total(),35)
            self.assertEqual(approve(20)[0]['change'],1)
            self.assertEqual(total(),36)
            self.assertEqual(approve(21)[0]['change'],0)
            self.assertEqual(total(),36)
            approve(0)
            self.assertEqual(total(),20)
            approve(12)
            self.assertEqual(total(),32)
            self.assertEqual(self.env['pb.leave.year.close'].search_count([('employee_id','=',self.employee.id)]),6)
            booking = self.env['hr.leave'].with_context(leave_fast_create=True).create(dict(
                employee_id=self.employee.id,holiday_status_id=self.kind.id,request_date_from='2031-01-06',
                request_date_to='2031-02-10',pb_policy_evidence_ref='Demo',name='Demo'))
            self.assertGreater(booking.number_of_days,20)
            self.assertTrue(self.studio.preview_closing(2031,self.line+'1')[0].get('issue'))
            booking.with_context(pb_leave_engine_apply=True).action_approve()
            self.assertTrue(self.studio.preview_closing(2031,self.line+'1')[0].get('issue'))
            self.assertEqual(booking.state,'validate')
            self.assertEqual(self.policy.post_rollover(self.employee.id,self.kind.id,2031,'Retry','2029-01-10').days,12)
            self.assertEqual(total(),32)

    def test_revise_imported_balance_before_january(self):
        with patch.object(fields.Date, 'today', return_value=date(2030, 12, 29)):
            original = self.policy.post_opening_balance(
                self.employee.id, self.kind.id, '2030-12-28', 10, 0, 10, 'First review', '2029-01-10')
            job = self.env['pb.leave.policy.year.opening'].create(dict(
                employee_id=self.employee.id, edition_id=self.policy.id, leave_type_id=self.kind.id,
                year=2031, employment_start='2029-01-10', review_reference='Demo schedule'))
            job.action_schedule()
            self.employee.date_of_joining = '2030-01-10'
            line = self.line.replace('2029-01-10', '2030-01-10')
            for bad in ('12', '12,0', '12,0,nan', '12,0,9', '12,1,9', '12,0,-8'):
                self.assertTrue(self.studio.preview_closing(2031, line + bad)[0].get('issue'))
            text = line + '12,0,8'
            rows = self.studio.preview_closing(2031, text)
            self.assertEqual((rows[0]['prior'], rows[0]['carry']), (10, 8))
            self.studio.approve_closing(2031, text, rows, 'Revised by HR')
            self.assertEqual(job.employment_start, self.employee.date_of_joining)
            self.assertEqual(original.allocation_id.state, 'refuse')
            self.assertEqual(original.days, 10)
            self.assertFalse(self.studio.preview_closing(2031, text)[0]['changed'])
            with self.assertRaises(UserError):
                self.studio.approve_closing(2031, text, rows, 'Stale')
            zero = line + '0,0,20'
            self.studio.approve_closing(2031, zero, self.studio.preview_closing(2031, zero), 'Final')
            plan = job._forecast(fields.Date.today(), dict(show_from='2030-12-01', expires='2031-12-31'))
            self.assertEqual(plan['left'], 20)
            self.assertFalse(self.studio.preview_closing(2031, zero)[0]['changed'])
            user = new_test_user(self.env, login='review_zero_demo', groups='base.group_portal')
            self.employee.user_id = user
            ess = self.env['pb.ess.workforce'].with_user(user)
            with patch.object(fields.Date, 'context_today', return_value=date(2030, 12, 29)):
                tiles = [b for b in ess.get_my_leave()['balances'] if b['id'] == self.kind.id]
                self.assertEqual([(b['taken'], b['balance']) for b in tiles], [(20, 0)])
            with patch.object(fields.Date, 'context_today', return_value=date(2031, 1, 1)):
                self.assertNotIn(self.kind.id, [b['id'] for b in ess.get_my_leave()['balances']])
