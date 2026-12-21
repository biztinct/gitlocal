"""Run on a neutralised database. All test records roll back."""
from uuid import uuid4

from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user

from ..desk import DEFAULT


@tagged('post_install', '-at_install')
class TestDesk(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.desk = cls.env['pb.desk']
        cls.company = cls.env.company
        cls.desk._policy(cls.company).unlink()
        def sample(role, group):
            user = new_test_user(cls.env, login='desk-' + role + '@example.invalid', groups=group)
            return cls.desk.with_user(user)
        cls.employee = sample('staff', 'base.group_user')
        cls.admin = sample('admin', 'base.group_user,base.group_system')
        cls.access_team = sample('access-team', 'base.group_user,biz_access.group_access_manager')
        cls.lead = sample('lead', 'hr.group_hr_manager')
        cls.other = sample('other', 'hr.group_hr_manager')

    def settings(self, flags):
        self.admin._save_rules(dict(rules=DEFAULT, revision=self.desk._policy(self.company).revision or 0,
                                    changes={str(self.employee.env.uid): flags}))

    def request_data(self):
        return dict(op='create', receipt=uuid4().hex, company=self.company.id, source=0,
                    user=self.other.env.uid, rows=[dict(title='Review shift', body='Missing shift', p=1,
                    topic=2, ch=0, context=dict(module='Time', screen='Shifts', reporter='Not me'),
                    files=[dict(name='shift.txt', url='data:text/plain;base64,c2hpZnQ=')])])

    def test_independent_permissions_and_revocation(self):
        payload = self.request_data()
        for desk in (self.access_team, self.employee):
            with self.assertRaises(AccessError):
                desk._perform(False, payload)
            with self.assertRaises(AccessError):
                desk._save_rules(dict(revision=0, rules=DEFAULT))
        with self.assertRaises(AccessError):
            self.employee._snapshot(False)
        with self.assertRaises(AccessError):
            self.lead._save_rules(dict(revision=0, rules=DEFAULT))
        self.settings({'raise': True, 'company': False})
        new = self.employee._perform(False, payload)
        self.assertEqual(new, self.employee._perform(False, payload))
        self.other._perform(False, self.request_data())
        own, = self.employee._snapshot(False)['tickets']
        self.assertEqual(own['user'], self.employee.env.uid)
        self.assertEqual(own['ch'], 1)
        self.assertEqual(own['context']['reporter'], self.employee.env.user.name)
        file = own['msgs'][0]['files'][0]['id']
        self.assertEqual(self.admin._download(False, 0, self.company.id, file)[2], b'shift')
        self.settings(None)
        with self.assertRaises(AccessError):
            self.employee._download(False, 0, self.company.id, file)
        with self.assertRaises(AccessError):
            self.employee._snapshot(False)

    def test_admin_default_and_saved_restrictions(self):
        self.assertTrue(self.admin._rights()['configure'])
        self.assertTrue(self.admin._rights()['browse'])
        self.assertTrue(self.admin._perform(False, self.request_data())['ids'])
        self.assertTrue(self.lead._rights()['raiseTicket'])
        self.assertFalse(self.lead._rights()['configure'])
        self.assertNotIn('rules', self.lead._snapshot(False))
        rules = dict(DEFAULT, **{'raise': [True, False, False]})
        self.admin._save_rules(dict(revision=0, rules=rules))
        self.assertFalse(self.admin._rights()['raiseTicket'])
        self.assertTrue(self.admin._rights()['configure'])
        with self.assertRaises(AccessError):
            self.admin._perform(False, self.request_data())

    def test_tenant_administrator(self):
        profile = self.env.ref('pb_vendor_access.role_tenant_administrator', raise_if_not_found=False)
        if not profile:
            self.skipTest('Tenant roles are not installed')
        self.env['pb.role.assignment'].create(dict(user_id=self.employee.env.uid, profile_id=profile.id))
        self.assertTrue(self.employee._rights()['configure'])
        self.assertTrue(self.employee._rights()['raiseTicket'])
        self.assertFalse(self.employee._rights()['team'])
        self.employee._save_rules(dict(revision=0, rules=DEFAULT))

    def test_screen_context_survives_new_ticket_and_followup(self):
        data = self.request_data()
        ctx = data['rows'][0]['context']
        ctx.update(navigation='Workforce › Time › Shifts', company='Not here', at=1, url='private')
        ref, = self.lead._perform(False, data)['ids']
        self.lead._perform(False, dict(op='append', company=self.company.id, source=0,
            items=[dict(ref=ref, rev=1)], body='Follow up', ch=1,
            context=dict(module='Workforce', screen='Exceptions', navigation='Workforce › Time › Exceptions')))
        ticket = next(t for t in self.other._snapshot(False)['tickets'] if t['ref'] == ref)
        saved = ticket['context']
        self.assertEqual(saved['navigation'], ctx['navigation'])
        self.assertEqual(saved['company'], self.company.name)
        self.assertEqual(saved['reporter'], self.lead.env.user.name)
        self.assertGreater(saved['at'], 1)
        self.assertNotIn('url', saved)
        self.assertEqual(ticket['msgs'][-1]['context']['navigation'], 'Workforce › Time › Exceptions')

    def test_read_only_and_isolation(self):
        ref, = self.lead._perform(False, self.request_data())['ids']
        args = dict(company=self.company.id, source=0, items=[dict(ref=ref, rev=1)], body='Follow up')
        for desk in (self.other, self.admin):
            for op in ('reply', 'append'):
                with self.assertRaises(AccessError):
                    desk._perform(False, dict(args, op=op))
        with self.assertRaises(AccessError):
            self.lead._perform(False, dict(args, op='change', s=1))
        with self.assertRaises(AccessError):
            self.lead._perform(False, dict(args, op='reply', source=1))
        with self.assertRaises(AccessError):
            self.lead._perform(False, dict(args, op='reply', company=self.company.id + 1))
        with self.assertRaises(AccessError):
            self.lead._snapshot(True)
        with self.assertRaises(AccessError):
            self.employee.env['pb.desk.ticket'].search([])
        with self.assertRaises(AccessError):
            self.lead.env['pb.desk.file'].search([])
        self.lead._perform(False, dict(args, op='reply', note=True))
        with self.assertRaises(UserError):
            self.lead._perform(False, dict(args, op='reply'))
        t = self.env['pb.desk.ticket'].browse(ref)
        self.assertFalse(t.details['msgs'][-1]['note'])
        t.details = dict(t.details, msgs=t.details['msgs'] + [dict(note=True, text='Private')])
        self.assertNotIn('Private', str(self.other._snapshot(False)['tickets']))
        item = self.env['pb.desk.file'].search([('ticket_id', '=', ref)])
        item.internal = True
        with self.assertRaises(AccessError):
            self.admin._download(False, 0, self.company.id, item.id)

    def test_file_checks(self):
        row = self.request_data()
        row['rows'][0]['files'][0]['name'] = 'wrong.png'
        with self.assertRaises(UserError), self.env.cr.savepoint():
            self.lead._perform(False, row)
        self.assertFalse(self.env['pb.desk.ticket'].search([('requester_id', '=', self.lead.env.uid)]))
