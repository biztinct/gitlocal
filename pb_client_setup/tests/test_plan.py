from secrets import token_urlsafe
from urllib.parse import parse_qs, urlsplit, urlunsplit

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

    def _apply_selection(self, item):
        preview = next(row for row in self.plan.read_plan()['sets'] if row['id'] == item.id)
        result = self.plan.change_plan('apply_set', item.id)
        if preview['hidden']:
            self.assertEqual(result['confirm_set'], dict(id=item.id, hidden=preview['hidden']))
            result = self.plan.change_plan('apply_set', item.id, preview['hidden'])
        self.assertFalse(result['confirm_set'])
        self.plan.invalidate_recordset(['set_id'])
        self.assertEqual(self.plan.set_id, item)
        self.assertEqual(self.plan.read_plan()['set_id'], item.id)
        return result

    def test_question_sets_project_the_actual_client_questions(self):
        common = {'pay', 'time', 'leave', 'claims', 'approvals'}
        extended = common | {'hire', 'talent', 'learn'}
        for name, topics in [('essential', common), ('professional', extended),
                             ('enterprise', extended | {'connected'})]:
            item = self.env.ref('pb_client_setup.set_' + name)
            expected = {self.env.ref('pb_client_setup.area_' + key).id for key in topics}
            self.assertEqual(set(item.area_ids.ids), expected)
            self.assertFalse(item.omitted_ids)
            preview = next(row for row in self.plan.read_plan()['sets'] if row['id'] == item.id)
            result = self._apply_selection(item)
            self.assertEqual(result['set_id'], item.id)
            self.assertTrue(result['set_matches'])
            active = self.plan.area_ids.filtered('enabled').area_id
            self.assertEqual(set(active.filtered(lambda a: not a.fixed).ids), expected)
            self.assertEqual(len(active.filtered('fixed')), 3)
            self.assertEqual(preview['topics'], len(active))
            self.assertEqual(preview['questions'], result['total'])
            self.assertLess(preview['questions'], len(self.plan._question_scope(self.people[0])))

    def test_set_keeps_hidden_answers_and_rechecks_confirmation(self):
        q = self.questions[0]
        self.plan.change_plan('include_question', q.id, False)
        custom = self.plan.change_plan('save_set', value='Short list')['set_id']
        self.plan.change_plan('include_question', q.id, True)
        answer = self.plan._save_answer(q.id, 0, 'save', {'words': 'Five days'})
        for count in (False, True, 2):
            before = self.plan.change_plan('apply_set', custom, count)
            self.assertEqual(before['confirm_set'], dict(id=custom, hidden=1))
            self.assertIn(q, self.plan._plan_questions())
        after = self.plan.change_plan('apply_set', custom, 1)
        self.assertFalse(after['confirm_set'])
        self.assertNotIn(q, self.plan._plan_questions())
        self.assertTrue(answer.exists())
        restored = self.plan.change_plan('include_question', q.id, True)
        self.assertFalse(restored['set_matches'])
        self.assertIn(q, self.plan._plan_questions())
        self.assertEqual(self.plan._answer_for(q.id)[-1], answer)
        self.assertEqual(answer.value, {'words': 'Five days'})

    def test_custom_mix_and_shared_set_names(self):
        essential = self.env.ref('pb_client_setup.set_essential')
        self._apply_selection(essential)
        hire = self.env.ref('pb_client_setup.area_hire')
        mixed = self.plan.change_plan('include_area', hire.id, True)
        self.assertFalse(mixed['set_matches'])
        self.assertEqual(mixed['set_id'], essential.id)
        self.plan.change_plan('include_question', self.questions[0].id, False)
        saved = self.plan.change_plan('save_set', value=' My list ')
        item = self.env['pb.cs.set'].browse(saved['set_id'])
        self.assertTrue(saved['set_matches'])
        self.assertFalse(item.builtin or item.code)
        self.assertEqual(item.area_ids, essential.area_ids | hire)
        self.assertEqual(item.omitted_ids, self.questions[0])
        for name in ('  ', 'mYLi ST', 'Es SenTial'):
            with self.assertRaises(UserError):
                self.plan.change_plan('save_set', value=name)
        for action in ('rename_set', 'delete_set'):
            with self.assertRaises(UserError):
                self.plan.change_plan(action, essential.id, 'New title')
        with self.assertRaises(UserError):
            self.plan.change_plan('rename_set', item.id, ' Enterprise ')
        renamed = self.plan.change_plan('rename_set', item.id, 'New title')
        self.assertEqual(next(s['name'] for s in renamed['sets'] if s['id'] == item.id), 'New title')
        company = self.env['res.company'].create({'name': 'Lake garden'})
        other = self.env['pb.cs.plan'].with_company(company)._admin_plan()
        other.change_plan('apply_set', item.id)
        self.assertEqual(other.set_id, item)
        removed = self.plan.change_plan('delete_set', item.id)
        self.assertFalse(removed['set_id'])
        self.assertNotIn(item.id, [s['id'] for s in removed['sets']])
        for plan in (self.plan, other):
            self.assertFalse(plan.set_id)
            self.assertIn(hire, plan.area_ids.filtered('enabled').area_id)
            self.assertEqual(plan.omitted_ids, self.questions[0])

    def test_whole_topic_prompt_and_hidden_omissions(self):
        company = self.env['res.company'].create({'name': 'Example nursery'})
        self.plan = self.env['pb.cs.plan'].with_company(company)._admin_plan()
        enterprise = self.env.ref('pb_client_setup.set_enterprise')
        essential = self.env.ref('pb_client_setup.set_essential')
        self._apply_selection(enterprise)
        q = self.questions[0].copy({'area_id': self.env.ref('pb_client_setup.area_hire').id})
        answer = self.plan._save_answer(q.id, 0, 'save', {'words': 'Five days'})
        self.assertEqual(self.plan.change_plan('apply_set', essential.id)['confirm_set'],
                         dict(id=essential.id, hidden=1))
        self.assertEqual(self.plan.set_id, enterprise)
        self._apply_selection(essential)
        self.assertNotIn(q, self.plan._plan_questions())
        self.assertTrue(self.plan.change_plan('include_question', q.id, False)['set_matches'])
        self.assertTrue(answer.exists())
        self._apply_selection(enterprise)
        self.assertEqual(self.plan._answer_for(q.id)[-1], answer)
        self.assertEqual(answer.value, {'words': 'Five days'})

    def test_future_builtin_can_share_existing_custom_name(self):
        custom = self.plan.change_plan('save_set', value='Orchid mix')['set_id']
        sets = self.env['pb.cs.set']
        builtin = sets.create(dict(name='Or chid Mix', code='future', builtin=True))
        sets.flush_model()
        self.assertFalse(builtin.name_key)
        self.assertEqual(sets.browse(custom).name_key, 'orchidmix')
        self.plan.change_plan('rename_set', custom, 'Garden')
        with self.assertRaises(UserError):
            self.plan.change_plan('save_set', value='Orchid mix')

    def test_archived_applied_set(self):
        key = self.plan.change_plan('save_set', value='Spring mix')['set_id']
        self.env['pb.cs.set'].browse(key).active = False
        page = self.plan.read_plan()
        self.assertEqual(page['set_id'], key)
        self.assertFalse(page['set_matches'])
        self.assertNotIn(key, [item['id'] for item in page['sets']])

    def test_viewer_without_plan(self):
        company = self.env['res.company'].create({'name': 'Example garden'})
        viewer = self.env['res.users'].with_context(no_reset_password=True).create(dict(
            name='Plan viewer', login='plan-reader@example.invalid', company_id=company.id,
            company_ids=[Command.set(company.ids)], group_ids=[Command.set([
                self.env.ref('base.group_user').id, self.env.ref('pb_client_setup.group_cs_viewer').id])]))
        page = self.plan.with_user(viewer).with_company(company).read_plan()
        self.assertTrue(page['readonly'] and page['sets'])
        self.assertFalse(page['topics'] or page['can_edit_sets'] or page['set_id'])
        self.assertFalse(self.plan.search_count([('company_id', '=', company.id)]))

    def test_fit_uses_commercial_plan_name(self):
        for value, expected in [('Growth', 'professional'), ('growth ', 'professional'),
                                ('Professional', 'professional'), ('Sta Rter', 'essential'),
                                ('ENTERPRISE', 'enterprise'), (False, None)]:
            self.env['ir.config_parameter'].sudo().set_param('pb_tenancy.plan_name', value)
            page = self.plan.read_plan()
            self.assertEqual(page['plan_name'], value or '')
            fits = [s['id'] for s in page['sets'] if s['fits']]
            self.assertEqual(fits, [self.env.ref('pb_client_setup.set_' + expected).id] if expected else [])

    def test_live_site_refuses_all_set_actions(self):
        custom = self.plan.change_plan('save_set', value='Before launch')['set_id']
        self.env['ir.config_parameter'].sudo().set_param('pb_settings.live', 'ready')
        self.assertFalse(self.plan.read_plan()['can_edit_sets'])
        for action in ('apply_set', 'save_set', 'rename_set', 'delete_set'):
            with self.assertRaises(UserError):
                self.plan.change_plan(action, custom, 'Another name')
        self.assertEqual(self.plan.set_id.name, 'Before launch')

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

    def test_new_sign_in_link(self):
        main, other = self.people
        with self.assertRaises(UserError):
            self.plan.new_sign_in_link(main.id)
        self.assertFalse(self.plan.send_invitations()['already_sent'])
        self.assertTrue(self.plan.send_invitations()['already_sent'])
        partner = main.user_id.partner_id
        invitation = partner._generate_signup_token()
        servers = self.env['ir.mail_server'].search([])
        servers.active = False
        subject = [('subject', '=', 'Your new Payobook sign-in link')]
        before = self.env['mail.mail'].search_count(subject)
        link = self.plan.new_sign_in_link(main.id)['new_link']
        self.assertEqual((link['id'], link['emailed']), (main.id, False))
        self.assertEqual(self.env['mail.mail'].search_count(subject), before)
        token = parse_qs(urlsplit(link['url']).query)['token'][0]
        self.assertEqual(partner._get_partner_from_token(token), partner)
        self.assertFalse(partner._get_partner_from_token(invitation), 'The unused invitation has ended.')
        self.env['ir.mail_server'].create({'name': 'Example', 'smtp_host': 'localhost'})
        self.assertTrue(self.plan.new_sign_in_link(main.id)['new_link']['emailed'])
        mail = self.env['mail.mail'].search(subject, limit=1, order='id desc')
        self.assertEqual(mail.email_to, main.email)
        self.assertNotIn('Odoo', mail.body_html)
        # A page opened later never shows the link again.
        self.assertNotIn('new_link', self.plan.read_plan())

    def test_new_sign_in_link_rights(self):
        main, other = self.people
        self.plan.send_invitations()
        company = self.plan.company_id
        manager = self.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Set-up manager', 'login': 'setup-manager-link@example.invalid', 'company_id': company.id,
            'company_ids': [Command.set(company.ids)], 'group_ids': [Command.set([
                self.env.ref('base.group_user').id, self.env.ref('pb_client_setup.group_cs_manager').id])]})
        self.assertFalse(self.plan.with_user(manager).read_plan()['can_make_link'])
        for user in (manager, main.user_id):
            with self.assertRaises(AccessError):
                self.plan.with_user(user).new_sign_in_link(other.id)
        elsewhere = self.env['pb.cs.plan'].create({
            'company_id': self.env['res.company'].create({'name': 'Fern Works'}).id})
        person = self.env['pb.cs.contact'].create({'plan_id': elsewhere.id, 'name': 'Ash Moss',
                                                   'email': 'moss@example.invalid'})
        for key in (person.id, False, str(main.id)):
            with self.assertRaises(UserError):
                self.plan.new_sign_in_link(key)
        main.user_id.active = False
        with self.assertRaises(UserError):
            self.plan.new_sign_in_link(main.id)

    def test_same_person_twice(self):
        with self.assertRaisesRegex(UserError, 'already on the plan'):
            self.plan.change_plan('contact', 'Mira Fern', 'FERN@example.invalid')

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

    def test_new_link_replaces_a_password(self):
        person = self.plan.main_contact_id
        person.invited_at = '2027-01-01'
        person.user_id.pb_must_change_password = True
        parts = urlsplit(self.plan.new_sign_in_link(person.id)['new_link']['url'])
        path = urlunsplit(('', '', parts.path, parts.query, ''))
        self.authenticate(None, None)
        form = html.fromstring(self.url_open(path).content).xpath('//input[@name="confirm_password"]/ancestor::form')[0]
        values = {e.get('name'): e.get('value', '') for e in form.xpath('.//input[@name]')}
        password = token_urlsafe(26)
        values.update(password=password, confirm_password=password)
        self.assertNotIn('Odoo', html.fromstring(self.url_open(path, data=values).content).text_content())
        self.assertFalse(person.user_id.pb_must_change_password)
        csrf = html.fromstring(self.url_open('/web/login').content).xpath('//input[@name="csrf_token"]/@value')[0]
        response = self.url_open('/web/login', data={'login': person.user_id.login, 'password': password, 'csrf_token': csrf})
        self.assertEqual(urlsplit(response.url).path, '/client-setup')
        self.assertIn('Welcome, Mira', html.fromstring(response.content).text_content())
        # Signing in ends the link.
        token = parse_qs(parts.query)['token'][0]
        self.assertFalse(person.user_id.partner_id._get_partner_from_token(token))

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
        # Signing out after the sign-in has ended must not come back to this page after the next sign-in.
        again = self.url_open('/client-setup/logout')
        self.assertEqual((urlsplit(again.url).path, urlsplit(again.url).query), ('/web/login', ''))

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
        from odoo.addons.biz_access.models.pb_access_request import ENGINE_APPLY

        staff = self.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Sample staff', 'login': token_urlsafe(12),
            'group_ids': [Command.set([self.env.ref('base.group_user').id])]})
        plan = self.env['pb.cs.plan'].with_user(staff)
        access = self.env['pb.access']
        viewer = self.env.ref('pb_client_setup.role_cs_viewer')
        manager = self.env.ref('pb_client_setup.role_cs_manager')
        menu = self.env.ref('pb_client_setup.item_setup_plan')
        detail = access.screen_detail(menu.id)
        audience = detail['audience']
        roles = {r['id'] for r in audience['direct'] + audience['included']}
        self.assertTrue({viewer.id, manager.id}.issubset(roles))
        self.assertNotIn('levels', detail)
        self.assertFalse(hasattr(access, 'give_menu_access'))
        with self.assertRaises(AccessError):
            plan.read_plan()
        with self.assertRaises(AccessError):
            access.with_user(staff).grant(manager.id, staff.id, 'Implementation')

        # Use the same role operations that run after approval in People & assignments.
        approved = access.with_context(**{ENGINE_APPLY: True})
        approved.grant(viewer.id, staff.id, 'Review')
        page = plan.read_plan()
        self.assertEqual(set(page), {'readonly', 'company', 'topics', 'sets', 'set_id',
                                     'set_matches', 'plan_name', 'can_edit_sets'})
        self.assertTrue(page['sets'])
        self.assertFalse(page['can_edit_sets'])
        self.assertFalse(self.env['pb.cs.set'].with_user(staff).has_access('read'))
        with self.assertRaises(AccessError):
            plan.change_plan('apply_set', page['sets'][0]['id'])
        with self.assertRaises(AccessError):
            plan.change_plan('mode', value='analyst')
        approved.grant(manager.id, staff.id, 'Implementation')
        self.assertFalse(staff.has_group('base.group_system'))
        self.assertTrue(plan._can_manage_plan())
        self.assertIn('people', plan.read_plan())
        self.assertFalse(plan.read_plan()['can_edit_sets'])
        for action in ('apply_set', 'save_set', 'rename_set', 'delete_set'):
            with self.assertRaises(AccessError):
                plan.change_plan(action, page['sets'][0]['id'], 'Shared list')
        with self.assertRaises(AccessError):
            plan._review_plan(changing=True)
        approved.remove(manager.id, staff.id, 'Implementation complete')
        self.assertFalse(plan._can_manage_plan())
        self.assertTrue(plan.read_plan()['readonly'])
        approved.remove(viewer.id, staff.id, 'Review complete')
        with self.assertRaises(AccessError):
            plan.read_plan()
