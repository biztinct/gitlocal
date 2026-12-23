from odoo.tests import TransactionCase, new_test_user, tagged


@tagged('post_install', '-at_install')
class TestHrPartner(TransactionCase):

    def test_hr_partner_choices_and_rules(self):
        officer = new_test_user(self.env, login='demo_hr_officer', groups='hr.group_hr_user')
        manager = new_test_user(self.env, login='demo_hr_manager', groups='hr.group_hr_manager')
        staff = new_test_user(self.env, login='demo_hr_staff', groups='base.group_user')
        former = new_test_user(self.env, login='demo_hr_archived', groups='hr.group_hr_user')
        former.active = False
        users = officer | manager | staff | former
        for model in ('hr.employee', 'pb.hrbp.rule'):
            field = self.env[model].with_user(officer).fields_get(['hrbp_user_id'])['hrbp_user_id']
            found = users.with_user(officer).with_context(active_test=False).search(
                [('id', 'in', users.ids)] + field['domain'])
            self.assertCountEqual(found.ids, [officer.id, manager.id])
        rules = self.env['pb.hrbp.rule']
        rules.create([{'sequence': -102, 'hrbp_user_id': staff.id},
                      {'sequence': -101, 'hrbp_user_id': manager.id}])
        employee = self.env['hr.employee'].create({'name': 'Demo partner assignment'})
        self.assertEqual(rules.assign_for(employee), manager)
