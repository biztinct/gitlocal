"""Question help through the real client and staff gates, with a fake provider."""
import json
from io import BytesIO
from secrets import token_urlsafe
from unittest.mock import patch

from lxml import html
from openpyxl import Workbook

from odoo import Command, api, SUPERUSER_ID
from odoo.exceptions import AccessError, UserError
from odoo.modules.registry import Registry
from odoo.tests import BaseCase, HttpCase, tagged, TransactionCase
from odoo.tests.common import get_db_name


class HelpFixture:
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        params = cls.env['ir.config_parameter'].sudo()
        params.set_param('pb_settings.live', False)
        params.set_param('pb_client_setup.daily_reads', False)
        cls.company = cls.env['res.company'].create({'name': 'Pine Lantern Workshop'})
        cls.admin = cls.env['pb.cs.plan'].with_company(cls.company)
        cls.plan = cls.admin._admin_plan()
        cls.password = token_urlsafe(24)
        contacts = cls.env['pb.cs.contact']
        for name in ('Hazel Reed', 'Birch Slate'):
            login = name.replace(' ', '-').lower() + '@example.invalid'
            user = cls.env['res.users'].with_context(no_reset_password=True).create(dict(
                name=name, login=login, email=login, password=cls.password,
                company_id=cls.company.id, company_ids=[Command.set(cls.company.ids)],
                group_ids=[Command.set(cls.env.ref('pb_client_setup.group_cs_client').ids)]))
            contacts |= contacts.create(dict(plan_id=cls.plan.id, name=name, user_id=user.id, email=login))
        cls.main, cls.other = contacts
        cls.plan.main_contact_id = cls.main
        cls.plan.area_ids.write(dict(enabled=True, owner_id=cls.main.id))
        cls.client = cls.env['pb.cs.plan'].with_user(cls.main.user_id)
        cls.guest = cls.env['pb.cs.plan'].with_user(cls.other.user_id)
        cls.question = cls.env['pb.cs.question'].create(dict(
            area_id=cls.env.ref('pb_client_setup.area_plat').id, bank_key='TEST-HELP',
            name='When do you review leave?', band='own', shape='words', detail='Choose a day.',
            example='On Friday.', usual_answer='Every Friday.'))
        cls.config = cls.env['payroll.ai.config'].create(dict(
            company_id=cls.company.id, purpose='client_setup', provider_type='ollama', is_active=True))

    def setUp(self):
        super().setUp()
        fake = patch.object(type(self.plan), '_request_reading', return_value='Choose a weekday.')
        self.provider = fake.start()
        self.addCleanup(fake.stop)

    def ask(self, action, text='', item=0):
        row = self.client._answer_for(self.question.id)[-1]
        return self.client._payai_action(self.question.id, row.revision or 0, action, text, item)

    def upload(self):
        book, data = Workbook(), BytesIO()
        book.active.title = 'Annual Leave'
        book.active.append(['Review every Monday.'])
        book.save(data)
        book.close()
        source = self.client._start_upload('handbook', 'Private policy title.xlsx', data.getvalue())
        self.provider.return_value = json.dumps(dict(requirements=[dict(
            source='s%s' % source.id, target=self.question.bank_key, kind='draft', topic='leave',
            quote='Review every Monday.', statement='Review on Monday.', payload={})]))
        return source


@tagged('post_install', '-at_install')
class TestPayai(HelpFixture, TransactionCase):
    def test_cache_scope_language_and_no_follow_up_retention(self):
        self.client._save_answer(self.question.id, 0, 'save', {'words': 'Secret answer about lunch.'})
        self.client._attach_answer_file(self.question.id, 1, 'Secret file.txt', b'No file in explanations.')
        self.provider.return_value = 'easy ' * 103
        first = self.ask('explain')
        self.assertEqual(len(first['text'].split()), 90)
        self.assertEqual(self.ask('explain'), first)
        self.provider.assert_called_once()
        body = json.loads(self.provider.call_args.args[-1][-1]['content'])
        self.assertEqual(set(body), {'question', 'detail', 'example', 'choices', 'country', 'people', 'language'})
        self.assertEqual(body['language'], 'English')
        self.assertNotIn('Secret', str(body))
        self.assertNotIn('No file', str(body))
        self.question.detail = 'Choose your usual day.'
        self.ask('explain')
        self.assertEqual(self.provider.call_count, 2)
        for locale, language in [('vi_VN', 'Vietnamese'), ('id_ID', 'Indonesian')]:
            if self.env['res.lang']._lang_get(locale):
                self.client.with_context(lang=locale)._payai_action(self.question.id, 2, 'explain')
                self.assertEqual(json.loads(self.provider.call_args.args[-1][-1]['content'])['language'], language)
        self.provider.reset_mock()
        text = 'Can Hazel Reed at fern@example.invalid check Annual Leave?'
        for _ in range(2):
            self.ask('follow', text)
        self.assertEqual(self.provider.call_count, 2)
        sent = str(self.provider.call_args)
        self.assertIn('Annual Leave', sent)
        for secret in ['Hazel Reed', 'fern@example.invalid', 'Pine Lantern', 'Secret answer']:
            self.assertNotIn(secret, sent)
        follow = self.env['pb.cs.read'].search([('plan_id', '=', self.plan.id), ('action', '=', 'follow')])
        self.assertFalse(any(follow.mapped('cache_key') + follow.mapped('explanation')))
        self.provider.return_value = 'OUT_OF_SCOPE'
        self.assertIn('only help', self.ask('follow', 'Plan my holiday')['text'])
        self.provider.reset_mock()
        for bad in ['a\nb', 'a' * 301, 'Password: example123']:
            self.assertIn('error', self.ask('follow', bad))
        self.provider.assert_not_called()
        self.assertEqual(self.client._answer_for(self.question.id)[-1].value['words'], 'Secret answer about lunch.')

    def test_handbook_and_own_file_propose_then_use_and_check(self):
        self.upload()
        self.client._attach_answer_file(self.question.id, 0, 'A note.txt', b'Head Office only.')
        self.client._collect('note', 'Private meeting', body='Unrelated confidential note')
        self.client._start_upload('pay', 'Wages.csv', b'Person,Pay\nBluebell,876543')
        another = self.env.ref('pb_client_setup.q_ws_01')
        self.client._attach_answer_file(another.id, 0, 'Elsewhere.txt', b'Unrelated address suggestion.')
        draft, = self.ask('fill')['drafts']
        sent = str(self.provider.call_args)
        self.assertIn('Head Office', sent)
        self.assertNotIn('Private policy title', sent)
        self.assertNotIn('Unrelated confidential note', sent)
        for secret in ['Bluebell', 'Wages.csv', '876543', 'Unrelated address suggestion']:
            self.assertNotIn(secret, sent)
        proof, = draft['proof']
        self.assertIn('Private policy title.xlsx', proof['name'])
        self.assertIn('Sheet Annual Leave', proof['name'])
        self.assertEqual(proof['quote'], 'Review every Monday.')
        self.assertFalse(self.client._answer_for(self.question.id)[-1].value)
        self.ask('drop', item=draft['id'])
        with self.assertRaises(UserError):
            self.ask('use', item=draft['id'])
        draft, = self.ask('fill')['drafts']
        self.ask('use', item=draft['id'])
        answer = self.client._answer_for(self.question.id)[-1]
        self.assertEqual(answer.value, {'words': proof['quote']})
        self.assertEqual(answer.state, 'open')
        self.assertTrue(answer._awaiting_confirmation())
        self.client._save_answer(self.question.id, answer.revision, 'save', answer.value)
        self.assertFalse(answer._awaiting_confirmation())
        self.assertEqual(answer.state, 'answered')

    def test_missing_proof_and_changed_answer(self):
        self.upload()
        first, = self.ask('fill')['drafts']
        self.provider.return_value = self.provider.return_value.replace('Monday', 'Thursday')
        self.assertFalse(self.ask('fill')['drafts'])
        with self.assertRaises(UserError):
            self.ask('use', item=first['id'])

        def change(*args):
            self.client._save_answer(self.question.id, 0, 'save', {'words': 'My decision.'})
            return 'A stale explanation.'

        self.provider.side_effect = change
        self.assertIn('changed', self.ask('explain')['error'])
        self.assertFalse(self.env['pb.cs.read'].search_count([
            ('plan_id', '=', self.plan.id), ('cache_key', '!=', False)]))

    def test_fallback_history_and_admin_only(self):
        self.assertEqual(self.plan._payai_usage(), (0, 200))
        params = self.env['ir.config_parameter'].sudo()
        params.set_param('pb_client_setup.daily_reads', 7)
        old = self.plan._payai_settings()
        self.assertEqual((old['setup'], old['live'], old['mode']), (7, 7, 'formulas'))
        with self.assertRaises(AccessError):
            self.client.save_payai_settings(old)
        for bad in [dict(mode='raw'), dict(live=-1), dict(setup=True), dict(enabled=1)]:
            with self.assertRaises(UserError):
                self.admin.save_payai_settings(dict(old, **bad))
        saved = self.admin.save_payai_settings(dict(old, setup=12, live=3, mode='hidden'))
        self.assertEqual(saved['history'][0]['by'], self.admin.env.user.name)
        self.assertTrue(saved['history'][0]['at'])
        with self.assertRaises(UserError):
            self.admin.save_payai_settings(old)
        params.set_param('pb_client_setup.daily_reads', 2)
        self.assertEqual(self.plan._remaining_reads(), 12)
        self.assertEqual(self.admin.read_plan()['payai']['values'], saved['values'])
        params.set_param('pb_settings.live', 'yes')
        self.assertEqual(self.plan._remaining_reads(), 3)

    def test_off_limit_private_and_live(self):
        self.upload()
        for key in ('py_02', 'ws_03', 'ws_19'):
            q = self.env.ref('pb_client_setup.q_' + key)
            if q not in self.plan._question_scope(self.main):
                continue
            for action in ('fill', 'explain', 'follow'):
                self.assertIn('error', self.client._payai_action(q.id, 0, action, 'What does it mean?'))
        for options in [dict(enabled=False), dict(enabled=True, setup=0), dict(enabled=True, setup=5)]:
            self.admin.save_payai_settings(dict(self.plan._payai_settings(), **options))
            self.config.is_active = options.get('setup') != 5
            for action in ('fill', 'explain', 'follow'):
                self.assertIn('error', self.ask(action, 'Why?'))
            self.assertTrue(self.ask('usual')['ok'])
        self.provider.assert_not_called()
        self.config.is_active = True
        self.env['ir.config_parameter'].sudo().set_param('pb_settings.live', 'yes')
        self.assertIn('error', self.ask('fill'))
        self.provider.assert_not_called()
        self.question.band = 'later'
        draft, = self.ask('fill')['drafts']
        self.assertIn('Monday', self.ask('use', item=draft['id'])['draft'])
        self.assertFalse(self.client._answer_for(self.question.id)[-1])

    def test_usual_for_another_band_and_refund(self):
        offer = self.plan._usual_choice(self.question, self.env['pb.cs.answer'], self.main)
        self.ask('usual')
        self.client._keep_usual(self.question.area_id.id, [dict(id=self.question.id, token=offer['token'])])
        self.assertEqual(self.client._answer_for(self.question.id)[-1].value['words'], 'Every Friday.')
        self.provider.assert_not_called()
        self.provider.side_effect = TimeoutError
        self.assertIn('error', self.ask('follow', 'Why Friday?'))
        self.assertEqual(self.plan._remaining_reads(), 200)
        self.provider.side_effect = None
        self.ask('explain')
        self.ask('explain')
        self.assertEqual(self.plan._remaining_reads(), 199)
        self.assertIn('1 of 200', self.admin.review_settings()['payai']['usage'])

    def test_team_at_limit_sends_one_generic_notice(self):
        self.admin.save_payai_settings(dict(self.plan._payai_settings(), setup=0))
        self.env['ir.mail_server'].sudo().search([]).write({'active': False})
        server = self.env['ir.mail_server'].sudo().create(dict(
            name='Test only', smtp_host='example.invalid', smtp_debug=False))
        analyst = self.env['res.users'].with_context(no_reset_password=True).create(dict(
            name='Fern Oak', login='fern-oak@example.invalid', email='fern-oak@example.invalid',
            company_id=self.company.id, company_ids=[Command.set(self.company.ids)],
            group_ids=[Command.set(self.env.ref('base.group_user').ids)]))
        self.plan.analyst_id = analyst
        message = 'Please explain the Monday rule.'
        # Never deliver mail, even when an outgoing server is present.
        with patch.object(type(self.env['mail.mail']), 'send') as send:
            self.ask('ask', message)
            with self.assertRaises(UserError):
                self.ask('ask', message)
            notice, = self.env['mail.mail'].sudo().search([('mail_server_id', '=', server.id)])
            self.assertEqual(notice.email_to, analyst.email)
            self.assertNotIn(message, notice.body_html)
            self.assertNotIn(self.main.name, notice.body_html)
            self.assertIn('client-setup-review', notice.body_html)
            send.assert_not_called()
        self.assertEqual(self.plan._payai_usage(), (0, 0))
        self.provider.assert_not_called()

    def test_team_conversation_scope_and_no_outgoing_mail(self):
        self.env['ir.mail_server'].sudo().search([]).write({'active': False})
        self.config.is_active = False
        analyst = self.env['res.users'].with_context(no_reset_password=True).create(dict(
            name='Sage Finch', login='sage-finch@example.invalid', company_id=self.company.id,
            company_ids=[Command.set(self.company.ids)], group_ids=[Command.set(self.env.ref('base.group_user').ids)]))
        self.plan.analyst_id = analyst
        domain = [('user_id', '=', analyst.id)]
        activities = self.env['mail.activity'].sudo()
        before = activities.search_count(domain)
        queued = self.env['mail.mail'].sudo().search_count([])
        self.ask('ask', 'Which day should we use?')
        self.assertEqual(self.client._answer_for(self.question.id)[-1].state, 'talk')
        self.assertEqual(activities.search_count(domain), before + 1)
        self.assertEqual(self.env['mail.mail'].sudo().search_count([]), queued)
        thread, = self.admin.read_plan()['payai']['threads']
        self.assertTrue(thread['waiting'])
        self.assertEqual(thread['name'], self.main.name)
        for op in ('ask', 'close', 'follow', 'fill', 'usual', 'explain'):
            with self.assertRaises(AccessError):
                self.guest._payai_action(self.question.id, 1, op, 'Who?', thread['id'])
        with self.assertRaises(AccessError):
            self.client.answer_payai_message(thread['id'], 'Pretend reply')
        reply, = self.admin.answer_payai_message(thread['id'], 'Use the last Friday.')
        self.assertFalse(reply['waiting'])
        with self.assertRaises(UserError):
            self.admin.answer_payai_message(thread['id'], 'Duplicate reply')
        self.ask('ask', 'Every month?', reply['id'])
        follow, = self.admin.review_settings()['payai']['threads']
        reply, = self.admin.answer_payai_message(follow['id'], 'Yes.')
        self.ask('close', item=reply['id'])
        self.assertFalse(self.plan._team_threads())
        self.assertEqual(len(self.plan._team_events(self.question, self.main)), 5)
        self.assertFalse(self.plan._team_events(self.question, self.other))
        self.provider.assert_not_called()


@tagged('post_install', '-at_install')
class TestPayaiHttp(HelpFixture, HttpCase):
    def login_card(self, contact):
        self.authenticate(None, None)
        login = html.fromstring(self.url_open('/web/login').content)
        self.url_open('/web/login', data=dict(
            login=contact.user_id.login, password=self.password, redirect='/client-setup',
            csrf_token=login.xpath('//input[@name="csrf_token"]/@value')[0]))
        page = html.fromstring(self.url_open('/client-setup/answers').content)
        self.csrf = page.xpath('//input[@name="csrf_token"]/@value')[0]

    def test_post_only_scoped_and_no_store(self):
        self.login_card(self.main)
        url = '/client-setup/answers?question=%s' % self.question.id
        doc = html.fromstring(self.url_open(url).content)
        card, = doc.xpath('//*[@data-payai]')
        self.assertEqual(card.xpath('.//summary/text()'),
                         ['Explain this question', 'What most companies choose', 'Ask the Payobook team'])
        self.assertTrue(card.xpath('.//*[@data-ai-action="fill"]'))
        self.assertTrue(card.xpath('.//*[@data-ai-keep]'))
        data = dict(csrf_token=self.csrf, action='explain', question=self.question.id, revision=0)
        response = self.url_open('/client-setup/payai', data=data)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['text'], 'Choose a weekday.')
        self.assertIn('no-store', response.headers['Cache-Control'])
        self.assertNotEqual(self.url_open('/client-setup/payai', allow_redirects=False).status_code, 200)
        self.assertIn(self.url_open('/client-setup/payai', data=dict(data, csrf_token='bad')).status_code, (400, 403))
        self.assertEqual(self.url_open('/client-setup/payai', data=dict(data, action='apply')).status_code, 403)
        self.login_card(self.other)
        self.assertEqual(self.url_open(url).status_code, 403)
        self.assertEqual(self.url_open('/client-setup/payai', data=dict(
            data, csrf_token=self.csrf, action='follow', text='Why?')).status_code, 403)
        self.provider.assert_called_once()


@tagged('post_install', '-at_install')
class TestPayaiReservation(BaseCase):
    """A second request runs while the first is inside its fake provider.

    Real cursors are necessary here. Only use the disposable database test suite.
    No artificial sleeps, no commit on a TransactionCase cursor.
    """

    def test_last_read_and_unlocked_plan(self):
        registry = Registry(get_db_name())
        with registry.cursor() as cr:
            env = api.Environment(cr, SUPERUSER_ID, {})
            company = env['res.company'].create({'name': 'Blue Acorn ' + token_urlsafe(6)})
            company_id = company.id
            plan = env['pb.cs.plan'].create({'company_id': company_id})
            plan_id = plan.id
            q = env.ref('pb_client_setup.q_ws_01')
            qid = q.id
            env['pb.cs.plan.area'].create(dict(plan_id=plan_id, area_id=q.area_id.id, enabled=True))
        context = dict(allowed_company_ids=[company_id], lang='en_US')

        def cleanup():
            with registry.cursor() as cr:
                env = api.Environment(cr, SUPERUSER_ID, {})
                env['pb.cs.plan'].browse(plan_id).unlink()
                env['res.company'].browse(company_id).unlink()

        self.addCleanup(cleanup)
        # Capture exceptions in the second transaction outside the provider:
        # a provider exception normally becomes a friendly failure.
        second, issues = [], []

        def while_reading(*args):
            if provider.call_count != 1:
                issues.append('The second request wrongly reached the provider.')
                return None
            try:
                with registry.cursor() as cr:
                    cr.execute('SELECT id FROM pb_cs_plan WHERE id = %s FOR UPDATE NOWAIT', [plan_id])
                    self.assertEqual(cr.fetchone()[0], plan_id)
                    service = api.Environment(cr, SUPERUSER_ID, context)['pb.cs.plan']
                    second.append(service._payai_action(qid, 0, 'follow', 'Why?'))
            except Exception as exc:
                issues.append(exc)
            return 'Choose an address.'

        model = registry['pb.cs.plan']
        settings = dict(version=0, enabled=True, mode='formulas', setup=1, live=1)
        with (patch.object(model, '_is_live', return_value=False),
              patch.object(model, '_payai_settings', return_value=settings),
              patch.object(model, '_connection', return_value=True),
              patch.object(model, '_reading_model', return_value='fake'),
              patch.object(model, '_request_reading', side_effect=while_reading) as provider,
              registry.cursor() as cr):
            service = api.Environment(cr, SUPERUSER_ID, context)['pb.cs.plan']
            result = service._payai_transaction(lambda reader: reader._payai_action(qid, 0, 'explain'))
            self.assertFalse(issues, issues)
            self.assertEqual(result['text'], 'Choose an address.')
            self.assertIn('error', second[0])
            provider.assert_called_once()
            self.assertEqual(service.browse(plan_id)._payai_usage(), (1, 1))
