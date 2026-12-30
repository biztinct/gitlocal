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
        with self.assertRaises(UserError):
            scoped.confirm_queue(run.id)
