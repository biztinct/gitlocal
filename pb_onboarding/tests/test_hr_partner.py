import runpy
from pathlib import Path

from odoo.exceptions import AccessError, ValidationError
from odoo.tests import TransactionCase, new_test_user, tagged


@tagged('post_install', '-at_install')
class TestHrPartner(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.officer = new_test_user(cls.env, login='demo_hr_officer', groups='hr.group_hr_user')
        cls.manager = new_test_user(cls.env, login='demo_hr_manager', groups='hr.group_hr_manager,pb_lifecycle.group_lifecycle_manager')
        cls.staff = new_test_user(cls.env, login='demo_hr_staff', groups='base.group_user')
        cls.Employee = cls.env['hr.employee']
        cls.person = cls.Employee.create({'name': 'Demo partner', 'user_id': cls.staff.id})
        cls.joiner = cls.Employee.create({'name': 'Demo joiner'})
        cls.Rule = cls.env['pb.hrbp.rule']

    def choices(self, model):
        field = self.env[model].with_user(self.officer).fields_get(['hrbp_user_id'])['hrbp_user_id']
        users = self.officer | self.manager | self.staff
        return users.with_user(self.officer).with_context(active_test=False).search(
            [('id', 'in', users.ids)] + field['domain'])

    def test_explicit_designation_only(self):
        before = self.staff.all_group_ids
        self.person.with_user(self.manager).pb_hr_partner = True
        self.assertEqual(self.staff.all_group_ids, before)
        for model in ('hr.employee', 'pb.hrbp.rule'):
            self.assertEqual(self.choices(model), self.staff)
        self.joiner.with_user(self.officer).hrbp_user_id = self.staff
        self.person.with_user(self.manager).pb_hr_partner = False
        self.assertFalse(self.choices('hr.employee'))
        self.assertEqual(self.joiner.hrbp_user_id, self.staff)

    def test_protected_designation(self):
        with self.assertRaises(AccessError), self.cr.savepoint():
            self.person.with_user(self.officer).pb_hr_partner = True
        with self.assertRaises(ValidationError), self.cr.savepoint():
            self.joiner.with_user(self.manager).pb_hr_partner = True
        with self.assertRaises(ValidationError), self.cr.savepoint():
            self.joiner.with_user(self.officer).hrbp_user_id = self.manager
        with self.assertRaises(ValidationError), self.cr.savepoint():
            self.Rule.with_user(self.manager).create({'hrbp_user_id': self.officer.id})
        self.person.pb_hr_partner = True
        with self.assertRaises(ValidationError), self.cr.savepoint():
            self.person.with_user(self.manager).user_id = self.manager
        self.assertFalse(self.person.copy_data()[0].get('pb_hr_partner'))

    def test_skip_stale_rule_and_inactive_login(self):
        self.person.pb_hr_partner = True
        first = self.Employee.create({'name': 'Demo previous partner', 'user_id': self.manager.id,
                                      'pb_hr_partner': True})
        self.Rule.create([{'sequence': -102, 'hrbp_user_id': self.manager.id},
                          {'sequence': -101, 'hrbp_user_id': self.staff.id}])
        self.assertEqual(self.Rule.assign_for(self.joiner), self.manager)
        first.pb_hr_partner = False
        self.assertEqual(self.Rule.assign_for(self.joiner), self.staff)
        self.staff.action_archive()
        self.assertFalse(self.choices('hr.employee'))
        self.assertNotEqual(self.Rule.assign_for(self.joiner), self.staff)

    def test_carry_over_people_and_rules_only(self):
        existing = self.Employee.create({'name': 'Demo rule contact', 'user_id': self.manager.id})
        unused = self.Employee.create({'name': 'Demo other officer', 'user_id': self.officer.id})
        self.Rule.create({'hrbp_user_id': self.manager.id})
        self.joiner.hrbp_user_id = self.staff
        self.env.flush_all()
        script = Path(__file__).parents[1] / 'migrations/19.0.1.5.3/post-migrate.py'
        runpy.run_path(str(script))['migrate'](self.cr, '19.0.1.5.2')
        self.env.invalidate_all()
        self.assertTrue(existing.pb_hr_partner and self.person.pb_hr_partner)
        self.assertFalse(unused.pb_hr_partner)
