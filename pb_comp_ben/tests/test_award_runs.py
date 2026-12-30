"""Awards must follow the active company even after the picker has loaded."""
from odoo.exceptions import UserError
from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install', 'award_runs')
class TestAwardRuns(TransactionCase):
    def test_switch_company_before_preview_or_confirmation(self):
        here = self.env.company
        other = self.env['res.company'].create({'name': 'Other award test company'})
        scheme = self.env['hr.formula.config'].sudo().create({
            'name': 'Other award scheme', 'code': 'OTHERAWARD', 'country_code': 'VN',
            'company_id': other.id,
        })
        run = self.env['hr.payslip.run'].sudo().with_company(other).create({
            'name': 'Other award run', 'pb_formula_config_id': scheme.id,
            'date_start': '2099-12-01', 'date_end': '2099-12-31',
        })
        board = self.env['pb.incentives'].sudo()
        visible = lambda company: [r['id'] for r in board.with_context(allowed_company_ids=company.ids)._open_runs()]
        self.assertIn(run.id, visible(other))
        self.assertNotIn(run.id, visible(here))
        scoped = board.with_context(allowed_company_ids=here.ids)
        preview = scoped.preview_queue(run.id)
        self.assertFalse(preview['ok'])
        self.assertFalse(preview['run'])
        self.assertIn('company you have not selected', preview['problem'])
        self.assertIn('no longer exists', scoped.preview_queue(-1)['problem'])
        with self.assertRaises(UserError):
            scoped.confirm_queue(run.id)

    def test_slips_without_a_company_do_not_hide_the_run(self):
        here = self.env.company
        other = self.env['res.company'].create({'name': 'Other mixed award company'})
        env = self.env['pb.incentives'].sudo().with_context(allowed_company_ids=here.ids).env
        run = env['hr.payslip.run'].create({
            'name': 'Mixed award run', 'date_start': '2099-12-01', 'date_end': '2099-12-31',
        })
        employee = env['hr.employee'].create({'name': 'Award employee', 'company_id': here.id})
        values = {'employee_id': employee.id, 'name': 'Award slip', 'company_id': False,
                  'payslip_run_id': run.id, 'date_from': run.date_start, 'date_to': run.date_end}
        slip = env['hr.payslip'].create(values)
        self.assertFalse(slip.company_id)
        visible = lambda: run.id in [r['id'] for r in env['pb.incentives']._open_runs()]
        self.assertTrue(visible())
        env['hr.payslip'].create(dict(values, company_id=here.id))
        self.assertTrue(visible())
        slip.company_id = other
        self.assertFalse(visible())
        self.assertFalse(env['pb.incentives'].preview_queue(run.id)['run'])
