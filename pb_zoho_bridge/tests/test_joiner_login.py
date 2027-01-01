# -*- coding: utf-8 -*-
"""TIERS T2 (T2.14) — a joiner's automatic account is their employee login.

The account the bridge makes on arrival is a portal account; since T2 it is
also the employee's `user_id` (ledger T-R10, "one link"), so every My Payobook
page finds them. An existing INTERNAL account on the same address is recorded
on `pb_portal_user_id` only — whose full account it is stays HR's call.
"""

from odoo.tests import TransactionCase, tagged

PARAM = 'pb_zoho_bridge.auto_create_logins'


@tagged('post_install', '-at_install')
class TestJoinerLogin(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Pipeline = cls.env['pb.zoho.pipeline']
        cls.company = cls.env.company
        cls.Users = cls.env['res.users'].with_context(no_reset_password=True)

    def _employee(self, name, email):
        return self.env['hr.employee'].create({
            'name': name, 'work_email': email, 'company_id': self.company.id})

    def _summary(self):
        return {'logins': 0}

    def test_t2_14_a_new_account_is_the_employee_login(self):
        self.env['ir.config_parameter'].sudo().set_param(PARAM, '1')
        emp = self._employee('T2 Joiner Linh', 't2.joiner.linh@example.com')
        summary = self._summary()
        user = self.Pipeline._auto_create_login(emp, self.company, summary)
        self.assertTrue(user)
        self.assertTrue(user.share, 'an employee login is a portal account')
        self.assertEqual(summary['logins'], 1)
        emp.invalidate_recordset()
        self.assertEqual(emp.user_id, user)
        self.assertEqual(emp.pb_portal_user_id, user)
        # hr's `_sync_user` ran on the link: nothing the person sees changed
        self.assertEqual(emp.name, 'T2 Joiner Linh')
        self.assertEqual(emp.work_email, 't2.joiner.linh@example.com')
        if hasattr(user, '_pb_employee_only'):
            self.assertTrue(user._pb_employee_only())

    def test_t2_14b_an_existing_full_account_is_not_moved(self):
        self.env['ir.config_parameter'].sudo().set_param(PARAM, '1')
        internal = self.Users.create({
            'name': 'T2 Existing Staff', 'login': 't2.existing.staff@example.com',
            'group_ids': [(6, 0, [self.env.ref('base.group_user').id])]})
        emp = self._employee('T2 Joiner Staff', 't2.existing.staff@example.com')
        self.assertFalse(self.Pipeline._auto_create_login(
            emp, self.company, self._summary()))
        emp.invalidate_recordset()
        self.assertEqual(emp.pb_portal_user_id, internal)
        self.assertFalse(emp.user_id)

    def test_t2_14c_an_existing_employee_login_is_linked(self):
        self.env['ir.config_parameter'].sudo().set_param(PARAM, '1')
        portal = self.Users.create({
            'name': 'T2 Existing Portal', 'login': 't2.existing.portal@example.com',
            'group_ids': [(6, 0, [self.env.ref('base.group_portal').id])]})
        emp = self._employee('T2 Existing Portal', 't2.existing.portal@example.com')
        self.Pipeline._auto_create_login(emp, self.company, self._summary())
        emp.invalidate_recordset()
        self.assertEqual(emp.pb_portal_user_id, portal)
        self.assertEqual(emp.user_id, portal)

    def test_t2_14d_switched_off_does_nothing(self):
        self.env['ir.config_parameter'].sudo().set_param(PARAM, '0')
        emp = self._employee('T2 Joiner Off', 't2.joiner.off@example.com')
        summary = self._summary()
        self.assertFalse(self.Pipeline._auto_create_login(
            emp, self.company, summary))
        emp.invalidate_recordset()
        self.assertFalse(emp.user_id)
        self.assertFalse(emp.pb_portal_user_id)
        self.assertEqual(summary['logins'], 0)
        self.assertFalse(self.env['res.users'].with_context(
            active_test=False).search_count(
                [('login', '=', 't2.joiner.off@example.com')]))

    # ---- the sign-in link on the employee record -------------------------
    def _officer(self):
        return self.Users.create({
            'name': 'T2 Link Officer', 'login': 't2.link.officer@example.com',
            'group_ids': [(6, 0, [self.env.ref('base.group_user').id,
                                  self.env.ref('hr.group_hr_user').id])]})

    def test_link_never_sets_a_password_on_a_full_account(self):
        """An HR officer points the field at an administrator: no token."""
        officer = self._officer()
        admin = self.Users.create({
            'name': 'T2 Link Admin', 'login': 't2.link.admin@example.com',
            'group_ids': [(6, 0, [self.env.ref('base.group_user').id,
                                  self.env.ref('base.group_system').id])]})
        emp = self._employee('T2 Link Target', 't2.link.target@example.com')
        as_officer = emp.with_user(officer)
        as_officer.write({'pb_portal_user_id': admin.id})
        url = as_officer.read(['pb_portal_signup_url'])[0]['pb_portal_signup_url']
        self.assertTrue(url)
        self.assertNotIn('token', url)
        self.assertTrue(url.endswith('/web/login'))

    def test_link_for_a_new_employee_account_still_works(self):
        portal = self.Users.create({
            'name': 'T2 Link Joiner', 'login': 't2.link.joiner@example.com',
            'email': 't2.link.joiner@example.com',
            'group_ids': [(6, 0, [self.env.ref('base.group_portal').id])]})
        emp = self._employee('T2 Link Joiner', 't2.link.joiner@example.com')
        emp.write({'pb_portal_user_id': portal.id})
        self.assertIn('token=', emp.pb_portal_signup_url)

    def test_link_has_no_token_once_the_person_has_signed_in(self):
        portal = self.Users.create({
            'name': 'T2 Link Regular', 'login': 't2.link.regular@example.com',
            'email': 't2.link.regular@example.com',
            'group_ids': [(6, 0, [self.env.ref('base.group_portal').id])]})
        self.env['res.users.log'].with_user(portal).sudo().create({})
        self.env['res.users.log'].flush_model()
        self.env.cr.execute(
            "UPDATE res_users_log SET create_uid = %s WHERE id = "
            "(SELECT max(id) FROM res_users_log)", [portal.id])
        portal.invalidate_recordset()
        self.assertTrue(portal.login_date)
        emp = self._employee('T2 Link Regular', 't2.link.regular@example.com')
        emp.write({'pb_portal_user_id': portal.id})
        self.assertNotIn('token', emp.pb_portal_signup_url)
