from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged

from .common import LeaveSetupCase


@tagged('post_install', '-at_install', 'leave_request_kinds')
class TestRequestKinds(LeaveSetupCase):
    def setUp(self):
        super().setUp()
        self.setup = self.env['pb.leave.setup'].with_user(self.hr_user).with_company(self.company)
        self.company.country_id = self.env.ref('base.vn')
        self.local = self._kind('Example local')
        self.local.write({'pb_policy_country_id': self.env.ref('base.vn').id,
                          'country_id': self.env.ref('base.in').id})
        self.shared = self._kind('Example shared', company_id=False)

    def rows(self):
        return {r['id']: r for r in self.setup.get_asking()['requests']['kinds']}

    def test_live_scope_and_policy_precedence(self):
        other = self.env['res.company'].create({'name': 'Other example company'})
        outside = self._kind('Other employer', company_id=other.id)
        inactive = self._kind('Archived leave', active=False)
        rows = self.rows()
        self.assertEqual(rows[self.local.id]['country'], 'VN')
        self.assertFalse(rows[self.shared.id]['country'])
        self.assertTrue(rows[self.shared.id]['shared'])
        self.assertNotIn(outside.id, rows)
        self.assertNotIn(inactive.id, rows)
        self.local.name = 'Example renamed'
        self.assertEqual(self.rows()[self.local.id]['name'], 'Example renamed')
        self.local.active = False
        self.assertNotIn(self.local.id, self.rows())
        self.local.active = True
        self.assertIn(self.local.id, self.rows())

    def test_one_flag_on_original_kind(self):
        before = self.local.leave_validation_type
        flag = bool(self.local.support_document)
        args = [self.company.id, self.local.id, 'VN', 'document', not flag, flag]
        self.setup.set_request_option(*args)
        self.assertEqual(self.local.support_document, not flag)
        self.assertEqual(self.rows()[self.local.id]['document'], not flag)
        self.assertEqual(self.local.leave_validation_type, before)
        with self.assertRaises(UserError):
            self.setup.set_request_option(*args)  # stale form

    def test_write_scope_and_read_only(self):
        args = [self.company.id, self.local.id, 'VN', 'hr_only', True, False]
        with self.assertRaises(AccessError):
            self.setup.with_user(self.officer).set_request_option(*args)
        with self.assertRaises(AccessError):
            self.setup.with_user(self.plain).get_asking()
        for index, value in [(0, -1), (1, 0), (2, 'IN'), (3, 'active'), (4, 'false')]:
            wrong = args.copy()
            wrong[index] = value
            with self.assertRaises(UserError):
                self.setup.set_request_option(*wrong)
        self.local.active = False
        with self.assertRaises(UserError):
            self.setup.set_request_option(*args)

    def test_employee_visibility(self):
        portal = self.env['pb.ess.workforce'].with_user(self.portal_user)

        def offered():
            return portal._my_appliable_types(self.emp_portal)

        self.assertIn(self.local.id, offered().ids)
        self.setup.set_request_option(self.company.id, self.local.id, 'VN', 'hr_only', True, False)
        self.assertNotIn(self.local.id, offered().ids)
        self.assertTrue(self.rows()[self.local.id]['hr_only'])
        self.assertIn(self.shared.id, offered().ids)
        self.shared.country_id = self.env.ref('base.in')
        self.assertNotIn(self.shared.id, offered().ids)
