"""The Decision Room plan displays the hiring request in the reader's language."""

from odoo.tests import tagged

from odoo.addons.pb_hiring.tests.test_offer import OfferCase


@tagged('post_install', '-at_install', 'hiring_translations')
class TestPlanRequestLanguage(OfferCase):

    def test_plan_row_uses_request_language(self):
        team = f't{self.dept.id}'
        role = f'r{self.job.id}'
        plan = self.env['pb.decision.plan'].sudo().create({
            'name': 'DEMO selection language plan', 'company_id': self.company.id,
            'scope_kind': 'company', 'scope_ref': str(self.company.id),
            'status': 'approved',
            'state': {'moves': [{'team': team, 'role': role, 'n': 1, 'month': 3}]},
        })
        self.req.write({'pb_plan_id': plan.id, 'pb_plan_line_key': f'{team}|{role}|3'})
        for lang in ('en_US', 'vi_VN', 'id_ID'):
            with self.subTest(lang=lang):
                req = self.req.with_context(lang=lang)
                selection = dict(req.fields_get(['request_state'])['request_state']['selection'])
                row, = plan.with_context(lang=lang)._pb_line_rows()
                self.assertEqual(row['request']['id'], req.id)
                self.assertEqual(row['request']['state'], selection[req.request_state])
