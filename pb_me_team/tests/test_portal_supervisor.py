from odoo.exceptions import AccessError
from odoo.tests import tagged
from odoo.addons.pb_approval_config.tests.common import MatrixCase


@tagged('post_install', '-at_install')
class TestPortalSupervisor(MatrixCase):

    def test_portal_role_follows_the_assigned_seat(self):
        portal = self._user('portal_test_supervisor', 'Portal Supervisor', ['base.group_portal'])
        employee = self.env['hr.employee'].create({
            'name': portal.name, 'user_id': portal.id, 'company_id': self.company.id})
        team = self.env['pb.me.team'].with_user(portal).with_company(self.company)
        self.hold(self.role_approver, self.fin)
        other_id = self.ask()['request_id']
        self.hold(self.role_approver, portal)
        assigned_id = self.ask()['request_id']
        self.assertFalse(team.approvals()['can_read'])
        portal.approval_supervisor_company_ids = self.company
        self.assertFalse(portal.has_group('base.group_user'))
        self.assertEqual([c['id'] for c in team.approvals()['cards']], [assigned_id])
        self.assertIsNone(team.approval(employee, other_id))
        with self.assertRaises(AccessError):
            team.decide(other_id, 's1', 'approve', '', 0, 'other')
        detail = team.approval(employee, assigned_id)
        self.assertTrue(detail['can_decide'])
        team.decide(assigned_id, detail['my_step_key'], 'approve', '', detail['lock_revision'], 'assigned')
        req = self.env['biz.approval.request'].browse(assigned_id)
        self.assertIn(portal, req.decision_ids.filtered(lambda d: d.action == 'approve').user_id)
        self.assertEqual(team.my_turn_count(), 0)
        self.assertEqual(team.approvals('done')['cards'][0]['id'], assigned_id)
        self.assertFalse(req.with_user(portal).has_access('read'))
        portal.approval_supervisor_company_ids = False
        self.assertIsNone(team.approval(employee, assigned_id))
