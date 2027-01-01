from odoo import Command
from odoo.exceptions import AccessError
from odoo.tests import TransactionCase, new_test_user, tagged


@tagged('post_install', '-at_install', 'payai_reports')
class TestReportProviderSettings(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company, cls.other_company = cls.env['res.company'].create([
            {'name': 'Report settings test company'},
            {'name': 'Report settings second company'},
        ])
        admin = cls.env.ref('base.user_admin')
        admin.write({'company_ids': [Command.link(cls.company.id), Command.link(cls.other_company.id)]})
        cls.configs = cls.env['payroll.ai.config'].with_user(admin).with_context(
            allowed_company_ids=[cls.company.id, cls.other_company.id],
        )
        cls.first, cls.second, cls.foreign = cls.configs.create([
            {'provider_type': 'openai'},
            {'provider_type': 'anthropic', 'model_name': 'test-model'},
            {'provider_type': 'openai', 'company_id': cls.other_company.id},
        ])
        cls.manager = new_test_user(
            cls.env, login='payai_report_settings_manager',
            groups='pb_payroll_ai_insights.group_payai_manager',
            company_id=cls.company.id, company_ids=[Command.set([cls.company.id])],
        )

    def _save(self, row, enabled):
        desk = {'enabled': True, 'model': '', 'hard_model': '', 'limit': 100,
                'report_insights': enabled}
        return row.settings_save_provider(
            'insights', row.id, row.write_date.isoformat(), row.provider_type,
            row.model_name, 60, 500, 0, '', None, desk,
        )

    def test_save_switch_for_the_company(self):
        for enabled in (True, False):
            self.foreign.report_insights = not enabled
            self.assertEqual(self._save(self.second, enabled), self.second.id)
            panel = self.configs.settings_provider_panel('insights')
            shown = {item['id']: item for item in panel['rows']}
            for row in self.first | self.second:
                self.assertEqual(row.report_insights, enabled)
                self.assertEqual(shown[row.id]['report_insights'], enabled)
            self.assertEqual(self.foreign.report_insights, not enabled)

    def test_payai_manager_cannot_change_the_switch(self):
        row = self.first.with_user(self.manager).with_context(allowed_company_ids=[self.company.id])
        with self.assertRaises(AccessError):
            self._save(row, True)
        self.assertFalse(self.first.report_insights)
        self.assertFalse(self.second.report_insights)

    def test_standard_form_writes_and_new_connections_follow_the_company_setting(self):
        self.first.report_insights = True
        self.assertTrue(self.second.report_insights)
        self.assertFalse(self.foreign.report_insights)
        new = self.configs.create({'provider_type': 'ollama'})
        self.assertTrue(new.report_insights)
        new.report_insights = False
        self.assertFalse(self.first.report_insights)
        self.assertFalse(self.second.report_insights)
