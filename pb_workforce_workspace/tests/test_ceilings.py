from odoo.exceptions import AccessError, ValidationError
from odoo.tests.common import TransactionCase, new_test_user, tagged


@tagged('post_install', '-at_install')
class TestCeilingEditor(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env['res.company'].create({'name': 'Ceiling editor company'})
        cls.other = cls.env['res.company'].create({'name': 'Ceiling editor other'})
        cls.manager = new_test_user(cls.env, login='ceiling_editor_manager',
            groups='base.group_user,hr_attendance.group_hr_attendance_manager', company_id=cls.company.id,
            company_ids=[(6, 0, [cls.company.id, cls.other.id])])
        cls.officer = new_test_user(cls.env, login='ceiling_editor_reader',
            groups='base.group_user,hr_attendance.group_hr_attendance_officer', company_id=cls.company.id,
            company_ids=[(6, 0, [cls.company.id])])
        cls.basic = new_test_user(cls.env, login='ceiling_editor_basic', groups='base.group_user',
            company_id=cls.company.id, company_ids=[(6, 0, [cls.company.id])])

    def facade(self, user=None):
        return self.env['pb.workforce.workspace'].with_user(user or self.manager).with_context(
            allowed_company_ids=[self.company.id])

    def test_company_override_preserves_shared_and_other_rules(self):
        f = self.facade()
        shared = self.env['pb.ot.ceiling']._for_company(self.company)
        old = shared.daily_cap
        other = self.env['pb.ot.ceiling'].create({'company_id': self.other.id, 'daily_cap': 3})
        data = f.ceiling_settings()
        values = dict(data['values'], daily_cap=5, weekly_cap=0)
        saved = f.save_ceiling_settings(self.company.id, data['revision'], values)
        self.assertEqual(saved['source'], 'company')
        self.assertEqual(saved['values']['daily_cap'], 5)
        self.assertEqual(shared.daily_cap, old)
        self.assertEqual(other.daily_cap, 3)
        self.assertEqual(self.env['pb.ot.ceiling']._for_company(self.company).daily_cap, 5)
        # Updating the same company rule does not create a second active row.
        f.save_ceiling_settings(self.company.id, saved['revision'], dict(values, monthly_cap=35))
        self.assertEqual(f.ceiling_settings()['active_company_rules'], 1)

    def test_officer_read_only_and_basic_denied(self):
        data = self.facade(self.officer).ceiling_settings()
        self.assertFalse(data['can_edit'])
        with self.assertRaises(AccessError):
            self.facade(self.officer).save_ceiling_settings(self.company.id, data['revision'], data['values'])
        with self.assertRaises(AccessError):
            self.facade(self.basic).ceiling_settings()

    def test_rejects_stale_and_cross_company_edits(self):
        f = self.facade()
        data = f.ceiling_settings()
        f.save_ceiling_settings(self.company.id, data['revision'], data['values'])
        with self.assertRaises(ValidationError):
            f.save_ceiling_settings(self.company.id, data['revision'], data['values'])
        with self.assertRaises(AccessError):
            f.save_ceiling_settings(self.other.id, data['revision'], data['values'])

    def test_rejects_invalid_values_and_unknown_fields(self):
        f = self.facade()
        data = f.ceiling_settings()
        for value in (-1, float('nan'), float('inf'), '', True):
            with self.assertRaises(ValidationError):
                f.save_ceiling_settings(self.company.id, data['revision'], dict(data['values'], daily_cap=value))
        with self.assertRaises(ValidationError):
            f.save_ceiling_settings(self.company.id, data['revision'], dict(data['values'], company_id=self.other.id))
        with self.assertRaises(ValidationError):
            f.save_ceiling_settings(self.company.id, data['revision'], dict(data['values'], name=' '))

    def test_defaults_without_saved_record_have_stable_revision(self):
        self.env['pb.ot.ceiling'].search([]).write({'active': False})
        f = self.facade()
        a = f.ceiling_settings()
        self.assertEqual(a['source'], 'default')
        self.assertEqual(a['revision'], f.ceiling_settings()['revision'])
        self.assertEqual(f.save_ceiling_settings(self.company.id, a['revision'], a['values'])['source'], 'company')

    def test_conflicting_active_rules_block_save(self):
        self.env['pb.ot.ceiling'].create([{'company_id': self.company.id}, {'company_id': self.company.id}])
        f = self.facade()
        data = f.ceiling_settings()
        self.assertEqual(data['active_company_rules'], 2)
        with self.assertRaises(ValidationError):
            f.save_ceiling_settings(self.company.id, data['revision'], data['values'])
