from secrets import token_urlsafe
from urllib.parse import urlsplit, urlunsplit

from lxml import html

from odoo import Command
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import HttpCase, TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestSetupPlan(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env['ir.config_parameter'].sudo().set_param('pb_settings.live', False)
        cls.plan = cls.env['pb.cs.plan']._admin_plan()
        cls.area = cls.env.ref('pb_client_setup.area_plat')
        cls.questions = cls.env['pb.cs.question'].create([
            {'name': name, 'area_id': cls.area.id, 'example': example, 'detail': detail, 'shape': 'words'}
            for name, example, detail in [('What is the work week?', 'Monday to Friday.', 'Tell us the days people work.'),
                                          ('Which day starts the week?', 'Monday.', 'Pick the first day on your calendar.')]
        ])
        cls.people = cls.env['pb.cs.contact'].create([
            {'name': name, 'email': email, 'plan_id': cls.plan.id}
            for name, email in [('Mira Fern', 'fern@example.invalid'), ('Sol Reed', 'reed@example.invalid')]
        ])
        cls.plan.main_contact_id = cls.people[0]
        cls.plan.area_ids.filtered('enabled').owner_id = cls.people[0]
        cls.plan.area_ids.filtered(lambda a: a.area_id == cls.area).owner_id = cls.people[1]

    def test_t1_remove_restore(self):
        q = self.questions[0]
        before = self.plan._welcome(self.people[1])
        self.plan.change_plan('include_question', q.id, False)
        after = self.plan._welcome(self.people[1])
        self.assertEqual(after['total'], before['total'] - 1)
        self.assertTrue(q.exists())
        self.plan.change_plan('include_question', q.id, True)
        self.assertEqual(self.plan._welcome(self.people[1]), before)

    def test_t2_assignment(self):
        main, other = self.people
        self.assertGreater(len(self.plan._welcome(main)['topics']), 1)
        self.assertEqual([t['id'] for t in self.plan._welcome(other)['topics']], [self.area.id])
        admin = self.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Orchid Lead', 'login': 'orchid-lead@example.invalid', 'company_id': self.plan.company_id.id,
            'company_ids': [Command.set(self.plan.company_id.ids)],
            'group_ids': [Command.set(self.env.ref('base.group_system').ids)]})
        self.plan.with_user(admin).change_plan('mode', False, 'analyst')
        self.assertFalse(self.plan._welcome(other)['topics'])
        self.assertTrue(self.plan._welcome(main)['topics'])
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            self.plan.change_plan('include_area', self.area.id, False)

    def test_t2_invitations_and_rights(self):
        self.plan.send_invitations()
        for person in self.people:
            self.assertTrue(person.user_id.share)
            self.assertTrue(person.user_id._has_group('pb_client_setup.group_cs_client'))
            self.assertFalse(person.user_id._has_group('base.group_user'))
            with self.assertRaises(AccessError):
                self.plan.with_user(person.user_id).read_plan()
            self.assertFalse(self.env['ir.model.access'].with_user(person.user_id).check('res.partner', 'write', False))
            self.assertFalse(self.env['pb.cs.contact'].with_user(person.user_id).has_access('read'))
            mails = self.env['mail.mail'].search([('email_to', '=', person.email)])
            invites = mails.filtered(lambda m: m.subject == 'Your Payobook set-up invitation')
            self.assertEqual(len(invites), 1)
            self.assertIn('/web/signup', invites.body_html)
            self.assertIn(self.area.name, invites.body_html)
            self.assertNotIn('Odoo', invites.body_html)
        self.plan.send_invitations()
        self.assertEqual(self.env['mail.mail'].search_count([('subject', '=', 'Your Payobook set-up invitation'),
                                                             ('email_to', 'in', self.people.mapped('email'))]), 2)

    def test_first_open(self):
        company = self.env['res.company'].create({'name': 'Cedar Works'})
        plans = self.env['pb.cs.plan'].with_company(company)
        opened = plans._admin_plan()
        self.assertEqual(opened.company_id, company)
        self.assertEqual(opened, plans._admin_plan())
        self.assertEqual(len(opened.area_ids.filtered(lambda row: row.area_id.fixed and row.enabled)), 3)

    def test_live_plan_can_be_organised(self):
        self.env['ir.config_parameter'].sudo().set_param('pb_settings.live', 'ready')
        self.assertTrue(self.plan.read_plan()['live'])
        self.plan.change_plan('include_question', self.questions[0].id, False)
        self.assertIn(self.questions[0], self.plan.omitted_ids)
        self.assertFalse(self.people.user_id)

    def test_t2_other_company(self):
        company = self.env['res.company'].create({'name': 'Fern Works'})
        other = self.env['pb.cs.plan'].create({'company_id': company.id})
        person = self.env['pb.cs.contact'].create({'plan_id': other.id, 'name': 'Mira Fern',
                                                   'email': 'other-fern@example.invalid'})
        with self.assertRaises(AccessError):
            self.plan._welcome(person)
        with self.assertRaises(UserError):
            self.plan.change_plan('assign', self.area.id, person.id)
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            self.plan.main_contact_id = person

    def test_t2_existing_staff_keeps_access(self):
        self.people[0].email = self.env.user.login
        with self.assertRaises(UserError), self.env.cr.savepoint():
            self.plan.send_invitations()
        self.assertFalse(self.people.user_id)

    def test_t19_help(self):
        topic = next(t for t in self.plan.read_plan()['topics'] if t['id'] == self.area.id)
        for q in self.questions:
            row = next(row for row in topic['questions'] if row['id'] == q.id)
            self.assertEqual((row['example'], row['detail']), (q.example, q.detail))


@tagged('post_install', '-at_install')
class TestClientWelcome(HttpCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env['ir.config_parameter'].sudo().set_param('pb_settings.live', False)
        cls.plan = cls.env['pb.cs.plan']._admin_plan()
        cls.password = token_urlsafe(28)
        user = cls.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Mira Fern', 'login': 'orchid-http-case@example.invalid', 'password': cls.password,
            'company_id': cls.plan.company_id.id, 'company_ids': [Command.set(cls.plan.company_id.ids)],
            'group_ids': [Command.set(cls.env.ref('pb_client_setup.group_cs_client').ids)]})
        person = cls.env['pb.cs.contact'].create({'plan_id': cls.plan.id, 'email': user.login, 'name': user.name,
                                                 'user_id': user.id})
        cls.plan.main_contact_id = person

    def test_t2_direct_links(self):
        self.authenticate(None, None)
        page = self.url_open('/web/login')
        csrf = html.fromstring(page.content).xpath('//input[@name="csrf_token"]/@value')[0]
        response = self.url_open('/web/login', data={'login': 'orchid-http-case@example.invalid',
                                                     'password': self.password, 'csrf_token': csrf,
                                                     'redirect': '/client-setup'})
        self.assertEqual(urlsplit(response.url).path, '/client-setup')

        for path in ('/', '/web', '/odoo', '/my', '/bizapp', '/odoo/settings', '/client-setup/preview',
                     '/bizapp/client-setup-review', '/client-setup/to-do.xlsx'):
            with self.subTest(path=path):
                response = self.url_open(path)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(urlsplit(response.url).path, '/client-setup')
                dom = html.fromstring(response.content)
                self.assertIn('Welcome, Mira', dom.text_content())
                self.assertFalse(dom.xpath('//nav | //aside'))
                self.assertNotIn('Odoo', dom.text_content())
        self.assertEqual(self.url_open('/client-setup').headers['Cache-Control'], 'no-store')
        # A normal backend form save is unavailable to a client, even for their own contact.
        person = self.plan.main_contact_id
        call = {'jsonrpc': '2.0', 'method': 'call', 'id': 1, 'params': {'model': 'pb.cs.contact', 'method': 'write',
                'args': [[person.id], {'name': 'Changed by a backend form'}], 'kwargs': {}}}
        response = self.url_open('/web/dataset/call_kw/pb.cs.contact/write', json=call)
        self.assertTrue(response.status_code == 403 or bool(response.json().get('error')))
        person.invalidate_recordset(['name'])
        self.assertEqual(person.name, 'Mira Fern')


        for lang, expected in [('vi_VN', 'Chào mừng'), ('id_ID', 'Selamat datang'), ('en_US', 'Welcome')]:
            self.env['res.lang']._activate_lang(lang)
            page = self.url_open('/client-setup')
            csrf = html.fromstring(page.content).xpath('//input[@name="csrf_token"]/@value')[0]
            page = self.url_open('/client-setup/language', data={'csrf_token': csrf, 'lang': lang})
            document = html.fromstring(page.content)
            self.assertEqual(document.get('lang'), lang.replace('_', '-'))
            self.assertIn(expected, document.text_content())

    def test_t2_invited_first_sign_in(self):
        person = self.plan.main_contact_id
        partner = person.user_id.partner_id
        partner.signup_prepare(signup_type='signup')
        parts = urlsplit(partner._get_signup_url_for_action(url='/client-setup')[partner.id])
        path = urlunsplit(('', '', parts.path, parts.query, ''))
        self.authenticate(None, None)
        page = self.url_open(path)
        form = html.fromstring(page.content).xpath('//input[@name="confirm_password"]/ancestor::form')[0]
        values = {e.get('name'): e.get('value', '') for e in form.xpath('.//input[@name]')}
        password = token_urlsafe(26)
        values.update(password=password, confirm_password=password)
        response = self.url_open(path, data=values)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(urlsplit(response.url).path, '/client-setup')
        self.assertIn('Welcome, Mira', html.fromstring(response.content).text_content())

    def test_first_answer_renders_a_revision_and_saves(self):
        self.authenticate(None, None)
        # First request on the isolated service can include a cold routing and template build.
        login = html.fromstring(self.url_open('/web/login', timeout=90).content)
        token = login.xpath('//input[@name="csrf_token"]/@value')[0]
        self.url_open('/web/login', data={'login': 'orchid-http-case@example.invalid',
                                         'password': self.password, 'csrf_token': token, 'redirect': '/client-setup'})
        question = self.env['pb.cs.question'].create({
            'area_id': self.env.ref('pb_client_setup.area_pay').id, 'shape': 'choice',
            'name': 'When does the training team get paid?', 'example': 'Each Friday.',
            'detail': 'Give the usual pay day for the training team.'})
        url = '/client-setup/answers?question=%s' % question.id
        doc = html.fromstring(self.url_open(url).content)
        revision = doc.xpath('//body/@data-revision')
        self.assertEqual(revision, ['0'])
        token = doc.xpath('//input[@name="csrf_token"]/@value')[0]
        saved = self.url_open('/client-setup/answers/save', data={
            'csrf_token': token, 'question': str(question.id), 'revision': revision[0],
            'action': 'save', 'value': '{"choice":"other","words":"Each Friday"}'})
        self.assertEqual(saved.status_code, 200)
        self.assertEqual(saved.json()['revision'], 1)
        self.assertEqual(saved.json()['summary'], 'Each Friday')
        # Exercise the restricted client HTTP allowlist as well as the model scope.
        wrong_question = self.url_open('/client-setup/answers/departments', data={
            'csrf_token': token, 'question': str(question.id), 'revision': '1', 'source': 's0'})
        self.assertEqual(wrong_question.status_code, 409)
        self.assertIn('error', wrong_question.json())
        doc = html.fromstring(self.url_open(url).content)
        self.assertEqual(doc.xpath('//textarea[@name="words"]/text()'), ['Each Friday'])
        signed_out = self.url_open('/client-setup/logout')
        self.assertEqual(urlsplit(signed_out.url).path, '/web/login')
        self.assertEqual(urlsplit(self.url_open('/client-setup/answers').url).path, '/web/login')

    def test_t2_document_and_sources(self):
        self.authenticate(None, None)
        login = html.fromstring(self.url_open('/web/login').content)
        csrf = login.xpath('//input[@name="csrf_token"]/@value')[0]
        self.url_open('/web/login', data={'login': 'orchid-http-case@example.invalid',
            'password': self.password, 'csrf_token': csrf, 'redirect': '/client-setup'})
        chats = ['chat-%s' % c.id for c in self.env['pb.cs.channel'].search([])]
        for kind in ['files', 'note', 'call'] + chats:
            page = self.url_open('/client-setup/requirements?kind=' + kind)
            self.assertEqual(page.status_code, 200)
            self.assertEqual(page.headers['Cache-Control'], 'no-store')
            content = html.fromstring(page.content)
            self.assertTrue(content.xpath('//main'))
            self.assertFalse(content.xpath('//a[contains(@href,"/bizapp/")]'))
            self.assertNotIn('Odoo', content.xpath('//body')[0].text_content())
        token = content.xpath('//input[@name="csrf_token"]/@value')[0]
        saved = self.url_open('/client-setup/collect', data={'kind': 'note', 'name': 'Demo', 'body': '<h2>Pay</h2>', 'csrf_token': token})
        self.assertTrue(saved.json()['ok'])
        page = self.url_open('/client-setup/requirements?view=document')
        self.assertEqual(page.status_code, 200)
        content = html.fromstring(page.content)
        self.assertFalse(content.xpath('//a[contains(@href,"/bizapp/")]'))
        doc = self.url_open('/client-setup/requirements.docx')
        self.assertEqual(doc.status_code, 200)
        self.assertTrue(doc.content.startswith(b'PK'))


@tagged('post_install', '-at_install')
class TestMenuAccess(TransactionCase):
    def test_setup_roles(self):
        from datetime import timedelta
        from odoo import fields
        from odoo.addons.biz_access.models.pb_access_request import ENGINE_APPLY

        staff = self.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Sample staff', 'login': token_urlsafe(12),
            'group_ids': [Command.set([self.env.ref('base.group_user').id])]})
        plan = self.env['pb.cs.plan'].with_user(staff)
        access = self.env['pb.access']
        item = self.env.ref('pb_client_setup.item_setup_plan')
        viewer = self.env.ref('pb_client_setup.role_cs_viewer')
        manager = self.env.ref('pb_client_setup.role_cs_manager')
        with self.assertRaises(AccessError):
            plan.read_plan()
        with self.assertRaises(AccessError):
            access.with_user(staff).give_menu_access(item.id, viewer.id, viewer.revision, staff.id, 'Review')
        for revision, reason in [(viewer.revision, ' '), (viewer.revision + 1, 'Review')]:
            with self.assertRaises(UserError):
                access.give_menu_access(item.id, viewer.id, revision, staff.id, reason)
        apply = access.with_context(**{ENGINE_APPLY: True})._menu_assignment
        apply(item.id, viewer.id, viewer.revision, staff.id, 'Review', False, approved=True)
        self.assertEqual(set(plan.read_plan()), {'readonly', 'company', 'topics'})
        with self.assertRaises(AccessError):
            plan.change_plan('mode', value='analyst')
        apply(item.id, manager.id, manager.revision, staff.id, 'Implementation',
              str(fields.Date.today()), approved=True)
        self.assertFalse(staff.has_group('base.group_system'))
        self.assertTrue(plan._can_manage_plan())
        self.assertIn('people', plan.read_plan())
        with self.assertRaises(AccessError):
            plan._review_plan(changing=True)
        row = access._assignments(manager, staff)
        self.assertEqual(row.last_day, fields.Date.today())
        row.write({'last_day': fields.Date.today() - timedelta(days=1)})
        row._expire_menu_roles()
        self.assertFalse(plan._can_manage_plan())
        self.assertTrue(plan.read_plan()['readonly'])
