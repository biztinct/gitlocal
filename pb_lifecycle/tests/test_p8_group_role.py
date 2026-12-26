"""APPROVALS P8 — a responsibility that became a group (the HR lead) keeps
working where a Workflow Studio step names it as "An existing responsibility".

Before P8 a group was refused there ("Choose a single-person responsibility"),
so turning the HR lead into a group would have broken every step that already
named it — on save, on publish and when a run reached it. Such a step now goes
to the group's FIRST-NAMED person, the same person it reached before; "A team"
stays the way to reach anyone on it.
"""
import uuid

from odoo.tests.common import TransactionCase, tagged

from odoo.addons.pb_lifecycle.models import workflow_definition as D
from odoo.addons.pb_lifecycle.models.workflow_models import internal


@tagged('post_install', '-at_install')
class TestP8GroupRole(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env['pb.workflow'].sudo().search([('enabled', '=', True)]).write({'enabled': False})
        internal(cls.env['pb.workflow.event'].search([('state', '=', 'pending')])).write({'state': 'excluded'})
        internal(cls.env['pb.workflow.run'].search([('state', 'in', ['running', 'waiting', 'failed'])])).write({'state': 'held'})
        cls.company = cls.env.company
        Users = cls.env['res.users'].with_context(no_reset_password=True)

        def person(name, groups):
            return Users.create({
                'name': name, 'login': 'p8-wf-%s' % uuid.uuid4().hex[:8],
                'company_id': cls.company.id, 'company_ids': [(6, 0, cls.company.ids)],
                'group_ids': [(6, 0, [cls.env.ref(g).id for g in groups])]})
        cls.admin = person('P8 workflow publisher', ['base.group_system', 'pb_lifecycle.group_workflow_publisher'])
        cls.first = person('P8 first HR lead', ['base.group_user'])
        cls.second = person('P8 second HR lead', ['base.group_user'])
        cls.service = cls.env['pb.workflow.studio'].with_user(cls.admin).with_company(cls.company)
        cls.role = cls.env['biz.approval.role'].sudo().search([('key', '=', 'hr_lead')], limit=1)
        Resp = cls.env['biz.approval.responsibility'].sudo()
        Resp.search([('company_id', '=', cls.company.id), ('role_id', '=', cls.role.id)]).write({'active': False})
        Resp.create({'company_id': cls.company.id, 'role_id': cls.role.id, 'scope_key': '',
                     'scope_label': cls.company.name, 'user_id': cls.first.id,
                     'pool_user_ids': [(6, 0, (cls.first | cls.second).ids)]})

    def test_p8_the_hr_lead_is_offered_and_a_step_naming_it_runs(self):
        self.assertTrue(self.role.is_pool)
        row = self.service.create_workflow('P8 HR lead task', '', 'Test')
        w = self.env['pb.workflow'].browse(row['id'])
        meta = self.service.metadata('', workflow_id=w.id)
        self.assertIn(self.role.id, [r['id'] for r in meta['roles']],
                      'a step that names the HR lead keeps its name on screen')
        d = D.fresh('P8 HR lead task')
        d['trigger']['kind'] = 'manual'
        node = {'id': 'hr', 'type': 'task', 'title': 'HR lead looks', 'stage': 0,
                'owner': {'kind': 'role', 'id': self.role.id}, 'due': 2}
        d['nodes'].append(node)
        d['order'].append('hr')
        self.assertFalse([i for i in self.service._validate(w.sudo(), d)
                          if i.get('code') == 'bad_role'])
        self.service.save_draft(w.id, w.revision, d)
        self.service.publish(w.id, w.revision)
        self.service.activate(w.id, True)
        result = self.service.start(w.id, None, str(uuid.uuid4()))
        self.assertFalse(result['error'], result)
        run = self.env['pb.workflow.run'].browse(result['run_id'])
        step = run.step_ids.filtered(lambda s: s.key == 'hr')
        self.assertEqual(step.state, 'waiting', step.error)
        self.assertEqual(step.assignee_id, self.first,
                         'the first-named HR lead, as before the change')
