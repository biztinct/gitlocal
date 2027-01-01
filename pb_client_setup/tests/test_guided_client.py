"""Client route checks for the guided answers, including evidence and revisions."""
import ast
import json
import logging
import re
from statistics import median
from datetime import timedelta
from pathlib import Path
from secrets import token_urlsafe
from unittest.mock import patch
from xml.etree import ElementTree

import polib
from lxml import html
from psycopg2 import IntegrityError

from odoo import Command, fields
from odoo.modules.module import Manifest
from odoo.tests import HttpCase, tagged

from ..models import approval_currency
from ..models.approval_page import short_name
from ..models.setup_packs import PolicyQuestions
from .common import plain_section, start_pay_scheme


@tagged('post_install', '-at_install')
class TestGuidedClient(HttpCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env['ir.config_parameter'].sudo().set_param('pb_settings.live', False)
        company = cls.env['res.company'].create({'name': 'Guided workshop'})
        cls.plan = cls.env['pb.cs.plan'].with_company(company)._admin_plan()
        cls.plan.area_ids.write({'enabled': True})
        cls.password = token_urlsafe(28)
        cls.user = cls.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Fern Lake', 'login': 'guided-client@example.invalid',
            'email': 'guided-client@example.invalid', 'password': cls.password,
            'company_id': cls.plan.company_id.id, 'company_ids': [Command.set(cls.plan.company_id.ids)],
            'group_ids': [Command.set(cls.env.ref('pb_client_setup.group_cs_client').ids)]})
        cls.contact = cls.env['pb.cs.contact'].create({
            'plan_id': cls.plan.id, 'email': cls.user.login, 'name': cls.user.name, 'user_id': cls.user.id})
        cls.plan.main_contact_id = cls.contact
        cls.q = cls.env.ref('pb_client_setup.q_py_02')

    def _sign_in_reader(self, user, password):
        # Start a fresh session for each reader. Client accounts require
        # an interactive login, which HttpCase.authenticate with a user skips.
        self.authenticate(None, None)
        login = html.fromstring(self.url_open('/web/login').content)
        self.url_open('/web/login', data={
            'login': user.login, 'password': password,
            'csrf_token': login.xpath('//input[@name="csrf_token"]/@value')[0],
            'redirect': '/client-setup' if user.share else '/client-setup/answers'})

    def open_question(self):
        if self.q.bank_key == 'PY-02':
            start_pay_scheme(self.plan)
        self._sign_in_reader(self.user, self.password)
        self.page_url = '/client-setup/answers?question=%s' % self.q.id
        return self.reopen()

    def reopen(self):
        doc = html.fromstring(self.url_open(self.page_url).content)
        self.csrf = doc.xpath('//input[@name="csrf_token"]/@value')[0]
        self.revision = int(doc.xpath('//body/@data-revision')[0])
        view = json.loads(doc.xpath('//*[@data-pack-view]/@data-pack-view')[0])
        self.edit_token = {key: view[key] for key in ('edit_id', 'edit_revision')}
        return view

    def _measure_answers(self, counts):
        from odoo.http import request
        from ..controllers.answers import ClientAnswers
        render = ClientAnswers._render_answers

        def measure(controller, *args, **kwargs):
            # Count the actual request and its lazy template on the same cursor.
            request.env.invalidate_all()
            before = request.env.cr.sql_log_count
            response = render(controller, *args, **kwargs)
            response.flatten()
            counts.append(request.env.cr.sql_log_count - before)
            return response

        return patch.object(ClientAnswers, '_render_answers', measure)

    def test_every_assigned_pack_opens_over_http_for_both_readers(self):
        from ..models.packs import _PACKS
        start_pay_scheme(self.plan)
        company = self.plan.company_id
        password = token_urlsafe(28)
        admin = self.env['res.users'].with_context(no_reset_password=True).create(dict(
            name='Example setup administrator', login='setup-admin@example.invalid', password=password,
            company_id=company.id, company_ids=[Command.set(company.ids)], lang='en_US',
            group_ids=[Command.set([self.env.ref('base.group_user').id, self.env.ref('base.group_system').id])]))
        self.plan.mode = 'client'
        assigned = self.plan._assigned_questions(False)
        questions = assigned.browse()
        for key in _PACKS:
            questions |= assigned.filtered(lambda q: q.adapter_key == key)
        self.assertIn(self.env.ref('pb_client_setup.q_ws_16'), questions)
        # A real, unfinished draft keeps a deferred question accessible even
        # if the optional service or the prerequisite is not available yet.
        deferred = self.plan._later_questions(questions)
        self.env['pb.cs.answer'].create([
            dict(plan_id=self.plan.id, question_id=qid, state='open', revision=1, answered_by=admin.id)
            for qid in deferred])
        timings = []
        for user, secret in ((self.user, self.password), (admin, password)):
            self._sign_in_reader(user, secret)
            for live in (False, 'ready'):
                self.env['ir.config_parameter'].sudo().set_param('pb_settings.live', live)
                # Compile shared templates before comparing individual pages.
                self.assertEqual(self.url_open('/client-setup/answers?question=%s' % questions[0].id).status_code, 200)
                for question in questions:
                    with self.subTest(role=user.login, live=live, question=question.bank_key):
                        counts = []
                        with self._measure_answers(counts):
                            response = self.url_open('/client-setup/answers?question=%s' % question.id)
                        self.assertEqual(response.status_code, 200)
                        timings.append((counts[-1], question.bank_key, user.share, bool(live)))
                        doc = html.fromstring(response.content)
                        self.assertEqual(doc.xpath('string(//body/@data-reader)'), str(user.id))
                        self.assertEqual(doc.xpath('string(//body/@data-question)'), str(question.id))
                        self.assertEqual(len(doc.xpath('//main//small[@class="cs-secret-hint"]')), 1)
                        if not live and question.adapter_key == 'approval_path':
                            # A single table contains all approval questions.
                            page = json.loads(doc.xpath('string(//*[@data-pack-view]/@data-pack-view)'))
                            self.assertEqual({r['id']: r['name'] for r in page['routes']}[question.id],
                                             short_name(question))
                        else:
                            self.assertEqual(doc.xpath('string(//main//h1)'), question.name)
        self.assertTrue(timings)
        highest = sorted(timings, reverse=True)[:10]
        logging.getLogger(__name__).info(
            'Answers GET median %s, highest (queries, question, contact, live) %s',
            median(row[0] for row in timings), highest)
        self.assertLess(highest[0][0], 225, highest)

    def test_supplier_note_has_one_warning_for_the_group(self):
        self._sign_in_reader(self.user, self.password)
        q = self.env.ref('pb_client_setup.q_ws_21')
        doc = html.fromstring(self.url_open('/client-setup/answers?question=%s' % q.id).content)
        self.assertEqual(len(doc.xpath('//main//small[@class="cs-secret-hint"]')), 1)
        self.assertFalse(doc.xpath('//*[@data-rows or @id="cs-new-row"]//small[@class="cs-secret-hint"]'))
        self.assertIn('Name of the person responsible', doc.text_content())
        self.assertTrue(doc.xpath('//textarea[@data-key="5"]'))

    @patch.object(PolicyQuestions, 'available', lambda self: False)
    def test_uninstalled_policy_question_is_only_in_admin_notices(self):
        q = self.env.ref('pb_client_setup.q_ws_17')
        self._sign_in_reader(self.user, self.password)
        doc = html.fromstring(self.url_open('/client-setup/answers').content)
        self.assertNotIn(q.name, doc.text_content())
        self.assertEqual(self.url_open('/client-setup/answers?question=%s' % q.id).status_code, 403)
        notices = self.plan.review_settings()['later']
        notice = next(item for item in notices if item['id'] == q.id)
        self.assertEqual(notice['name'], q.name)
        self.assertEqual(notice['status'], 'Not available here')

    def test_only_client_save_clears_plain_file_source(self):
        q = plain_section(self)
        answer = self.plan.env['pb.cs.answer'].create(dict(plan_id=self.plan.id, question_id=q.id,
            answered_by=self.env.uid, state='answered', revision=1, sheet_revision=1,
            sheet_filename='Access.xlsx', value=dict(choice='clock', words='')))
        self.plan._save_answer(q.id, answer.revision, 'save', dict(choice='both'))
        self.assertTrue(answer.staff_entered and answer._awaiting_confirmation())
        self.plan.with_user(self.user)._save_answer(q.id, answer.revision, 'save', dict(choice='clock'))
        self.assertFalse(answer.staff_entered or answer._awaiting_confirmation())
        row = next(r for r in self.plan.review_settings()['rows'] if r['id'] == answer.id)
        self.assertFalse(row.get('individual_only'))
        self.assertIn(self.user.name, row['source'])

    def _return_and_post(self, key, value, correction, field, partial, posted):
        self.q = self.plan.env.ref('pb_client_setup.q_' + key)
        if self.q._pack().model not in self.env:
            self.skipTest('The owning app is optional.')
        self.open_question()
        answer = self.plan.env['pb.cs.answer'].create(dict(plan_id=self.plan.id, question_id=self.q.id,
            answered_by=self.user.id, state='answered', revision=1, value=value))
        self.plan.env['pb.cs.requirement'].create(dict(answer_id=answer.id, revision=1,
            reviewed=correction, accepted_correction=correction, correction_base=dict(value=value)))
        review = self.plan.review_settings()
        with patch.object(type(self.plan), '_send_document') as send:
            self.plan.change_review(review['token'], 'send_back', answer.id, dict(reason='Please check.'))
            send.assert_called_once()
        self.reopen()
        self.change('pack_edit', changes={field: partial})
        self.change('pack_submit', changes={field: posted})
        self.change('pack_confirm')
        self.env.invalidate_all()
        self.assertEqual(answer.value, value)
        row = next(r for r in self.plan.review_settings()['rows'] if r['id'] == answer.id)
        self.assertEqual((row['kind'], row['value']), ('draft', correction))
        self.assertTrue(row['corrected'])

    def test_returned_payday_after_typing_and_restoring_day(self):
        self._return_and_post('py_02', dict(rule='fixed', day=15), dict(rule='fixed', day=20), 'day', '1', '15')

    def test_returned_yes_after_a_temporary_no(self):
        value = dict(pb_ess_portal_clock=True, pb_me_project_time_enabled=False)
        self._return_and_post('wf_24', value, dict(value, pb_ess_portal_clock=False),
                              'pb_ess_portal_clock', 'no', 'yes')

    def test_return_and_confirm_reopens_the_shift_correction(self):
        self.q = self.plan.env.ref('pb_client_setup.q_wf_01')
        if self.q._pack().model not in self.env:
            self.skipTest('Workforce is optional.')
        original = dict(name='Day', start='08:00', end='17:00', break_minutes=60)
        corrected = dict(rows=[dict(original, break_minutes=45)])
        answer = self.plan.env['pb.cs.answer'].create(dict(plan_id=self.plan.id, question_id=self.q.id,
            answered_by=self.user.id, state='answered', revision=1, value=dict(rows=[original])))
        self.plan.env['pb.cs.requirement'].create(dict(answer_id=answer.id, revision=1,
            decision='accepted', reviewed=corrected, accepted_correction=corrected))
        review = self.plan.review_settings()
        with patch.object(type(self.plan), '_send_document') as send:
            self.plan.change_review(review['token'], 'send_back', answer.id, dict(reason='Check the break.'))
            send.assert_called_once()
        self.assertEqual(self.open_question()['value'], dict(rows=[original]))
        self.change('pack_confirm')
        self.env.invalidate_all()
        row = next(r for r in self.plan.review_settings()['rows'] if r['id'] == answer.id)
        self.assertTrue(row['corrected'])
        self.assertEqual((row['kind'], row['value']), ('draft', corrected))

    def test_returned_unreadable_correction_stays_in_history_after_confirmation(self):
        self.q = self.plan.env.ref('pb_client_setup.q_wf_01')
        if self.q._pack().model not in self.env:
            self.skipTest('Workforce is optional.')
        original = dict(name='Day', start='08:00', end='17:00', break_minutes=60)
        correction = dict(rows=[{'name': 'Day', 'start': '08:00', 'end': '17:00', 'break': 'Varies'}])
        answer = self.plan.env['pb.cs.answer'].create(dict(plan_id=self.plan.id, question_id=self.q.id,
            answered_by=self.user.id, state='answered', revision=1, value=dict(rows=[original])))
        history = self.plan.env['pb.cs.requirement'].create(dict(answer_id=answer.id, revision=1,
            decision='accepted', reviewed=correction, accepted_correction=correction, released_reviewed=True))
        review = self.plan.review_settings()
        with patch.object(type(self.plan), '_send_document') as send:
            self.plan.change_review(review['token'], 'send_back', answer.id, dict(reason='Check the break.'))
            send.assert_called_once()
        self.open_question()
        self.change('pack_confirm')
        self.env.invalidate_all()
        review = self.plan.review_settings()
        row = next(r for r in review['rows'] if r['id'] == answer.id)
        self.assertEqual(row['kind'], 'draft')
        self.assertFalse(row['blocked'] or row['corrected'])
        self.assertIn('Varies', row['earlier_correction'])
        saved = self.plan.change_review(review['token'], 'apply', answer.id)
        row = next(r for r in saved['rows'] if r['id'] == answer.id)
        self.assertEqual(row['kind'], 'updated')
        self.assertFalse(row.get('earlier_correction'))
        self.assertEqual(history.reviewed, correction)

    def test_administrator_can_return_an_unconverted_accepted_answer(self):
        from ..models.released_upgrade import convert
        self.q = self.plan.env.ref('pb_client_setup.q_co_03')
        raw = {'rows': [{'0': 'Old contact', '1': '123'}]}
        answer = self.plan.env['pb.cs.answer'].create(dict(plan_id=self.plan.id, question_id=self.q.id,
            answered_by=self.user.id, state='answered', revision=1, value=raw))
        self.plan.env['pb.cs.requirement'].create(dict(answer_id=answer.id, revision=1,
            decision='accepted', reviewed=raw))
        self.assertTrue(convert(self.env, rescan=True))
        review = self.plan.review_settings()
        row = next(row for row in review['rows'] if row['id'] == answer.id)
        self.assertTrue(row['earlier_answer'] and row['earlier_title'])
        self.assertIn('Old contact', row['client_text'])
        self.assertNotIn('before_lines', row)
        self.assertNotIn('current_lines', row)
        with patch.object(type(self.plan), '_send_document') as send:
            self.plan.change_review(review['token'], 'send_back', answer.id, dict(reason='Check the phone number.'))
            send.assert_called_once()
        self.assertEqual((answer.state, answer.value, answer.released_current), ('talk', raw, True))
        self.open_question()
        self.assertIn('Old contact', self.url_open(self.page_url).text)

    def test_three_released_answers_and_waiting_cards_for_both_readers(self):
        from ..models.released_upgrade import convert
        self.q = self.plan.env.ref('pb_client_setup.q_wf_01')
        if self.q._pack().model not in self.env:
            self.skipTest('Workforce is optional.')
        self.assertFalse(self.plan._is_live())
        note = 'Night shifts only run in peak season.'
        cases = [('wf_01', {'rows': [{'name': 'Day', 'start': '08:00', 'end': '17:00', 'break': '60'}]}),
                 ('in_16', dict(words='Only after checking.')),
                 ('op_12', dict(choice='no', words='Only for managers.'))]
        lines = []
        for key, value in cases:
            q = self.plan.env.ref('pb_client_setup.q_' + key)
            answer = self.plan.env['pb.cs.answer'].create(dict(plan_id=self.plan.id, question_id=q.id,
                state='answered', revision=1, answered_by=self.user.id, value=value))
            if q == self.q:
                shift = answer
                answer.write(dict(clarification=note, clarification_revision=1))
            quote = note if q == self.q else value['words']
            lines.append(self.plan.env['pb.cs.line'].create(dict(plan_id=self.plan.id, area_id=q.area_id.id,
                from_question_id=q.id, author_id=self.user.id, statement='Please check this rule.', quote=quote,
                kind='ask' if q == self.q else 'manual', source='own',
                evidence=[dict(key='w%s' % answer.id, quote=quote, revision=1)])))
        token = self.plan._document(self.plan, self.contact)['token']
        check = self.plan._check_inputs(self.q.area_id)[2]
        self.assertTrue(convert(self.env, rescan=True))
        self.assertEqual(self.plan._check_inputs(self.q.area_id)[2], check)
        self.assertEqual((shift.state, shift.revision, shift.clarification), ('answered', 1, note))
        self.assertEqual(shift.value['rows'][0]['break_minutes'], 60)
        self.assertTrue(self.open_question()['confirmed'])
        self.assertTrue(self.change('pack_confirm')['confirmed'])
        self.assertEqual(self.revision, 1)
        for person in (self.contact, self.plan.env['pb.cs.contact']):
            doc = self.plan._document(self.plan, person)
            self.assertEqual(doc['token'], token)
            self.assertEqual({r['entry'] for r in doc['lines'] if r['entry']}, {line.id for line in lines})
        for line in lines:
            doc = html.fromstring(self.url_open('/client-setup/answers?question=%s' % line.from_question_id.id).content)
            self.assertEqual(doc.xpath('//*[@data-found]/@data-found'), [str(line.id)])
            if line == lines[0]:
                self.assertIn(note, doc.xpath('//*[@data-pack-view]')[0].text_content())
                self.assertTrue(doc.xpath('//*[@data-found]//*[@data-reply]'))
            if line == lines[2]:
                self.assertTrue(doc.xpath('//b[.="Your answer"]/../p[contains(., "Only for managers")]'))
                self.assertFalse(doc.xpath('//details[summary="Your earlier answer and files"]'))
        result = self.url_open('/client-setup/proposal', data=dict(csrf_token=self.csrf, item=lines[0].id,
            revision=lines[0].revision, action='reply', statement='Only in December.'))
        self.assertTrue(result.json()['ok'])
        self.assertFalse(html.fromstring(self.url_open(self.page_url).content).xpath('//*[@data-found]'))

    def test_client_scripts_follow_module_version(self):
        self.open_question()
        version = Manifest.for_addon('pb_client_setup').version
        for page, url in [('answers', self.page_url), ('requirements', '/client-setup/requirements?view=document')]:
            response = self.url_open(url)
            self.assertEqual(response.status_code, 200)
            scripts = html.fromstring(response.content).xpath('//script/@src')
            self.assertIn(f'/pb_client_setup/static/src/{page}_page.js?v={version}', scripts)

    def change(self, action, **data):
        response = self.url_open('/client-setup/answers/save', data={
            'csrf_token': self.csrf, 'question': self.q.id, 'revision': self.revision,
            'action': action, 'value': json.dumps(dict(self.edit_token, **data))})
        self.assertEqual(response.status_code, 200, response.text)
        result = response.json()
        self.revision = result['revision']
        view = result['pack_view']
        self.edit_token = {key: view[key] for key in ('edit_id', 'edit_revision')}
        return view

    def proposal(self, words, payload):
        return json.dumps({'requirements': [{
            'source': 'words', 'quote': words, 'statement': words, 'topic': 'payday',
            'target': self.q.bank_key, 'kind': 'draft', 'payload': payload}]})

    def test_installed_bands_match_catalogue(self):
        # The standalone checker compares this same XML with the design JSON.
        # Only the module, without the design documents, is installed on a site.
        expected = {}
        for name in ('questions.xml', 'more_questions.xml'):
            root = ElementTree.parse(Path(__file__).parents[1] / 'data' / name)
            for record in root.iterfind(".//record[@model='pb.cs.question']"):
                key = record.findtext("field[@name='bank_key']")
                expected[key] = (record.findtext("field[@name='band']"),
                                 record.findtext("field[@name='fill_source']") or False)
        questions = self.env['pb.cs.question'].with_context(active_test=False).search([
            ('bank_key', 'in', list(expected))])
        self.assertEqual({q.bank_key: (q.band, q.fill_source) for q in questions}, expected)
        plan = self.plan.read_plan()
        bands = {q['id']: q['band'] for topic in plan['topics'] for q in topic['questions']}
        self.assertTrue(bands)
        for q in questions.filtered(lambda q: q.id in bands):
            self.assertEqual(bands[q.id], q.band)

    def test_question_bands_counts_and_navigation(self):
        first = self.env.ref('pb_client_setup.area_plat')
        second = self.env.ref('pb_client_setup.area_co')
        self.plan.omitted_ids = self.plan._plan_questions()
        items = self.env['pb.cs.question'].create([
            dict(name=name, area_id=area.id, sequence=seq, band=band, fill_source=source,
                 shape='words', example='A sample answer.', detail='Tell us how this works.')
            for name, area, seq, band, source in [
                ('Office', first, 1, 'files', 'people'), ('Days off', first, 2, 'files', 'calendar'),
                ('Hours', first, 3, 'files', 'shifts'), ('Pay', first, 6, 'files', 'pay'),
                ('Policy', first, 7, 'files', 'handbook'), ('Week', first, 5, 'usual', False),
                ('Colour', first, 4, 'own', False), ('Logo', second, 3, 'files', 'basics'),
                ('Other dates', first, 1, 'later', False), ('Notes', first, 2, 'later', False),
                ('Other names', second, 0, 'later', False),
            ]])
        for q in (items[0], items[8]):
            self.env['pb.cs.answer'].create(dict(plan_id=self.plan.id, question_id=q.id,
                answered_by=self.user.id, revision=1, state='answered', value={'words': 'Example'}))
        self._sign_in_reader(self.user, self.password)
        welcome = html.fromstring(self.url_open('/client-setup').content)
        self.assertIn('About 8 short questions', welcome.text_content())
        self.assertIn('· plus 2 that can wait', welcome.text_content())
        base = '/client-setup/answers'
        urls = [f'{base}?question={q.id}' for q in items]
        for index in (0, 6, 7, 8, 9, 10):
            doc = html.fromstring(self.url_open(urls[index] if index else base).content)
            self.assertEqual(doc.xpath('//body/@data-question'), [str(items[index].id)])
            for label, at in [('Previous question', index - 1), ('Next question', index + 1)]:
                self.assertEqual(doc.xpath('//main//a[normalize-space(.)=$label]/@href', label=label),
                                 [urls[at]] if 0 <= at < len(urls) else [])
            position = doc.xpath('string(//*[@class="cs-mobile-questions"]/span)')
            if index == 0:
                self.assertEqual(position, 'Question 1 of 7 in ' + first.name)
                self.assertEqual(doc.xpath('//nav[@id="cs-questions"]/details/summary/small/text()'),
                                 ['1 of 7 answered', '1 question'])
                for container in ('//nav[@id="cs-questions"]', '//dialog[@class="cs-all-questions"]'):
                    self.assertEqual(doc.xpath(container + '//a[@data-question-link]/@href'),
                                     urls[:7] + urls[8:10] + [urls[7], urls[10]])
                    self.assertEqual(doc.xpath(container + '//*[@class="cs-band-heading"]/text()'),
                                     ['Your answers', 'Your answers'])
                    self.assertEqual(doc.xpath(container + '//details[@class="cs-can-wait"]/summary/text()'),
                                     ['Can wait · 2 questions · 1 answered', 'Can wait · 1 question'])
                    self.assertFalse(doc.xpath(container + '//details[@class="cs-can-wait" and @open]'))
                self.assertFalse(doc.xpath('//nav[@id="cs-questions"]//h4'))
                self.assertEqual(len(doc.xpath('//dialog/section[h3]/h4[@class="cs-band-heading"]')), 2)
            if index == 8:
                self.assertEqual(position, 'Can wait · 1 of 2')
                self.assertTrue(doc.xpath('//nav/details[@open]/details[@open]/a[@aria-current]'))
                self.assertTrue(doc.xpath('//dialog//details[@open]/div/a[@href=$url]', url=urls[index]))

        self.plan.omitted_ids |= items[10]
        page = html.fromstring(self.url_open(urls[7]).content)
        self.assertFalse(page.xpath('//nav[@id="cs-questions"]/details[2]/*[@class="cs-band-heading"] | //dialog/section[2]/h4'))
        self.plan.omitted_ids |= items[:8]
        welcome = html.fromstring(self.url_open('/client-setup').content)
        self.assertTrue(welcome.xpath('//a[normalize-space(.)="Start"]'))
        self.assertNotIn('There are no questions for you yet.', welcome.text_content())
        self.assertEqual(welcome.xpath('normalize-space(//div[@class="cs-area"]/span[b=$name]/small)',
                                       name=first.name), '2 can wait')
        page = html.fromstring(self.url_open(base).content)
        self.assertEqual(page.xpath('//body/@data-question'), [str(items[8].id)])
        self.assertEqual(page.xpath('//nav[@id="cs-questions"]/details/summary/small/text()'), ['2 can wait'])

    def test_band_display_words(self):
        # Scan the actual source and translations, without treating technical ids as labels.
        module = Path(__file__).parents[1]
        forbidden = re.compile(r'\b[A-Z]{2}-\d{2}\b|(?i:odoo)')

        def check(path, text):
            self.assertNotRegex(text or '', forbidden, str(path))

        for relative in ('views/answers.xml', 'views/welcome.xml', 'static/src/plan.xml'):
            path = module / relative
            for node in ElementTree.parse(path).iter():
                check(path, node.text)
                check(path, node.tail)
                for attr in ('title', 'aria-label', 'placeholder', 'alt', 'string'):
                    check(path, node.get(attr))
        for relative in ('models/plan.py', 'models/answers.py', 'models/ongoing.py', 'controllers/answers.py'):
            path = module / relative
            for call in ast.walk(ast.parse(path.read_text())):
                if (isinstance(call, ast.Call) and getattr(call.func, 'attr', '') == '_'
                        and call.args and isinstance(call.args[0], ast.Constant)):
                    check(path, call.args[0].value)
        for field in ('band', 'fill_source'):
            definition = self.env['pb.cs.question']._fields[field]
            check(field, definition.string)
            for _, label in definition.selection:
                check(field, label)
        for name in ('plan.js', 'answers_page.js'):
            path = module / 'static/src' / name
            for match in re.finditer(r'''_t\(\s*(["'`])(.*?)\1''', path.read_text(), re.S):
                check(path, match[2])
        for lang in ('vi_VN', 'id_ID'):
            for entry in polib.pofile(str(module / 'i18n' / (lang + '.po'))):
                check(lang, entry.msgid)
                check(lang, entry.msgstr)

    def _band_questions(self, area, bands):
        return self.env['pb.cs.question'].create([
            dict(name=f'Example question {i}', area_id=area.id, sequence=i, band=band,
                 fill_source='people' if band == 'files' else False, shape='words',
                 example='An example.', detail='Tell us how this works.')
            for i, band in enumerate(bands, 1)])

    def test_hidden_usual_result_takes_no_space(self):
        self._sign_in_reader(self.user, self.password)
        cookie = [item.value for item in self.opener.cookies if item.name == 'session_id'][-1]
        question = self.env.ref('pb_client_setup.q_op_03')
        self.browser_js('/client-setup/answers?question=%s' % question.id, """
            const line = document.querySelector("main [data-usual-result]");
            if (!document.querySelector("main [data-usual-keep]") || !line.hidden ||
                getComputedStyle(line).display !== "none" || line.getClientRects().length) {
                throw Error("An empty result still takes up space");
            }
            line.textContent = "Kept 1 usual choice.";
            line.hidden = false;
            if (!line.offsetHeight) throw Error("The result is missing");
            console.log("test successful");
        """, cookies={'session_id': cookie})

    def test_usual_edit_keeps_the_list_until_save(self):
        self.plan.mode = 'client'
        area = self.env.ref('pb_client_setup.area_plat')
        first, second = self._band_questions(area, ['usual', 'usual'])
        (first | second).write(dict(usual_answer='Every Friday.'))
        self._sign_in_reader(self.user, self.password)
        url = '/client-setup/answers?question=%s' % first.id
        doc = html.fromstring(self.url_open(url).content)
        token = doc.xpath('//main//*[@data-usual-id]/@data-token')[0]
        reply = self.url_open('/client-setup/answers/save', data={
            'csrf_token': doc.xpath('//input[@name="csrf_token"]/@value')[0],
            'question': first.id, 'revision': 0, 'action': 'usual_edit',
            'value': json.dumps(dict(area=area.id, choices=[dict(id=first.id, token=token)]))})
        editor = html.fromstring(reply.json()['page'])
        self.assertFalse(editor.xpath('//main//*[@data-usual-keep]'))
        self.assertTrue(editor.xpath('//main//*[@data-usual-restore and not(@hidden)]'))
        again = html.fromstring(self.url_open(url).content)
        self.assertEqual(again.xpath('//main//*[@data-usual-id]/@data-token'), [token])
        dialog = '//dialog[@data-usual-topic="%s"]//*[@data-usual-id]' % area.id
        self.assertGreaterEqual(len(doc.xpath(dialog)), 2)
        for page in (editor, again):
            self.assertEqual(len(page.xpath(dialog)), len(doc.xpath(dialog)))
            self.assertTrue(page.xpath('//*[@data-offered="%s"]' % first.id))
            self.assertTrue(page.xpath('//*[@data-usual-individual]'))

    def test_changing_a_kept_choice_clears_the_result(self):
        self._sign_in_reader(self.user, self.password)
        q = self.env.ref('pb_client_setup.q_op_11')
        url = '/client-setup/answers?question=%s' % q.id
        doc = html.fromstring(self.url_open(url).content)
        common = dict(csrf_token=doc.xpath('//input[@name="csrf_token"]/@value')[0], question=q.id)
        token = doc.xpath('//main//*[@data-usual-id]/@data-token')[0]
        reply = self.url_open('/client-setup/answers/save', data=dict(common, revision=0, action='usual_keep',
            value=json.dumps(dict(area=q.area_id.id, choices=[dict(id=q.id, token=token)]))))
        self.assertEqual(reply.json()['message'], 'Kept 1 usual choice.')
        saved = html.fromstring(reply.json()['page'])
        self.assertIn('Saved as your answer.', saved.xpath('string(//main//*[@data-usual-kept])'))
        revision = saved.xpath('string(//body/@data-revision)')
        changed = self.url_open('/client-setup/answers/save', data=dict(common, revision=revision, action='save',
            value=json.dumps(dict(choice='yes')))).json()
        self.assertFalse(changed['usual_kept'])
        self.assertFalse(changed.get('message'))
        self.assertFalse(html.fromstring(self.url_open(url).content).xpath('//main//*[@data-usual-kept]'))

    def test_usual_plain_sentence_survives_the_press(self):
        self._sign_in_reader(self.user, self.password)
        for key in ('op_03', 'py_11'):
            question = self.env.ref('pb_client_setup.q_' + key)
            doc = html.fromstring(self.url_open('/client-setup/answers?question=%s' % question.id).content)
            card, = doc.xpath('//main//*[@data-usual-id]')
            text = card.xpath('string(p)')
            self.assertTrue(text)
            reply = self.url_open('/client-setup/answers/save', data={
                'csrf_token': doc.xpath('//input[@name="csrf_token"]/@value')[0],
                'question': question.id, 'revision': 0, 'action': 'usual_keep',
                'value': json.dumps(dict(area=question.area_id.id, choices=[
                    dict(id=question.id, token=card.get('data-token'))]))})
            self.assertEqual(reply.status_code, 200)
            page = html.fromstring(reply.json()['page'])
            self.assertEqual(page.xpath('string(//main//*[@data-usual-kept]/p)'), text)
            self.assertNotIn('Meeting minutes: 1440', page.text_content())

    def test_usual_page_query_budget(self):
        if 'pb.leave.setup' not in self.env:
            self.skipTest('Leave set-up is optional.')
        self.plan.company_id.country_id = self.env.ref('base.in')
        leave = self.plan.env['pb.leave.setup']
        for i in range(10):
            values = dict(name='Sample break %s' % i, counted=i < 2, unit='day')
            if i < 2:
                values.update(pay='paid', funding='employer', earning='monthly', days_per_year=12,
                              earn_from='2025-01-01')
            kind = leave.save_kind(0, values)['id']
            if 2 <= i < 6:
                leave.env['hr.leave.type'].browse(kind).pb_policy_category = 'annual'
        question = self.env.ref('pb_client_setup.q_lv_08')
        paths = self.plan._plan_questions().filtered(lambda q: q.adapter_key == 'approval_path')
        self.assertGreater(len(paths), 50)
        self._sign_in_reader(self.user, self.password)
        with patch.object(type(leave), 'get_kind', autospec=True, side_effect=type(leave).get_kind) as drawer:
            self._check_page_budget(question, paths)
        drawer.assert_not_called()

    def test_page_budget_with_time_rules_pay_scheme_and_approvals(self):
        if not all(model in self.env for model in ('pb.workforce.setup', 'pb.blueprint.studio',
                                                   'pb.paycal', 'pb.approval.matrix')):
            self.skipTest('Workforce, pay and approval settings are optional.')
        studio = self.plan.env['pb.workforce.setup']
        shift = studio.save_shift(dict(name='Office', start='09:00', end='17:00', break_minutes=30))['id']
        studio.save_week(dict(name='Office week', weeks=[[shift] * 7]))
        studio.save_rules({'clock': {'before': 2, 'after': 2},
                           'rates': {'normal': 180, 'holiday': 350, 'night': 40}})
        self.assertFalse(studio.confirm_rules()['problems'])
        self.assertEqual(studio.rules()['state'], 'active')
        start_pay_scheme(self.plan)
        client = self.plan.with_user(self.user).with_context(allowed_company_ids=self.plan.company_id.ids)
        client._save_answer(self.q.id, 0, 'confirm', dict(rule='fixed', day=25))
        paths = self.plan._plan_questions().filtered(lambda q: q.adapter_key == 'approval_path')
        self._sign_in_reader(self.user, self.password)
        for key in ('wf_09', 'py_04', 'ap_17', 'co_03', 'co_02'):
            with self.subTest(question=key):
                self._check_page_budget(self.env.ref('pb_client_setup.q_' + key), paths, active=True)

    def _check_page_budget(self, question, paths, active=False):
        url = '/client-setup/answers?question=%s' % question.id
        self.assertEqual(self.url_open(url).status_code, 200)
        counts = []
        with self._measure_answers(counts):
            with patch.object(type(self.plan), '_usual_choices', return_value={}):
                baseline = self.url_open(url)
            model = type(self.plan)
            with patch.object(model, '_application_card', autospec=True, side_effect=model._application_card) as card:
                full = self.url_open(url)
        self.assertEqual((baseline.status_code, full.status_code), (200, 200))
        # There are no saved paths in these fixtures. Other pages only look
        # at their own answer, even with hundreds of questions in the sidebar.
        self.assertEqual(card.call_count, 0 if question in paths else 1)
        self.assertFalse(html.fromstring(baseline.content).xpath('//*[@data-usual-id]'))
        doc = html.fromstring(full.content)
        offered = set(map(int, doc.xpath('//*[@data-usual-id]/@data-usual-id')))
        self.assertGreater(len(offered.intersection(paths.ids)), 20)
        if active:
            for key in ('wf_09', 'wf_10', 'wf_11', 'py_04'):
                self.assertIn(self.env.ref('pb_client_setup.q_' + key).id, offered, key)
        else:
            self.assertIn(question.id, offered)
        without, with_choices = counts
        logging.getLogger(__name__).info('Answers GET %s without choices %d, with choices %d, added %d',
                                         question.bank_key, without, with_choices, with_choices - without)
        self.assertGreater(without, 0)
        self.assertLessEqual(with_choices - without, 150, question.bank_key)
        self.assertLess(with_choices, 225, question.bank_key)

    def test_usual_counts_fallback_and_refreshed_page(self):
        self.plan.mode = 'client'
        self.plan.omitted_ids = self.plan._plan_questions()
        area = self.env.ref('pb_client_setup.area_plat')
        first, broken, later = self._band_questions(area, ['usual', 'usual', 'later'])
        first.usual_answer = 'Every Friday.'
        original = type(first)._written_usual

        def read(question):
            if question.id == broken.id:
                raise ValueError('No answer available')
            return original(question)

        self._sign_in_reader(self.user, self.password)
        with patch.object(type(first), '_written_usual', read):
            doc = html.fromstring(self.url_open('/client-setup/answers?question=%s' % first.id).content)
            rail = '//nav[@id="cs-questions"]'
            self.assertEqual(doc.xpath(rail + '//*[@class="cs-band-heading"]/text()'),
                             ['Usual choice ready', 'Your answers'])
            self.assertEqual(doc.xpath(rail + '//small[@data-topic-count]/text()'), ['2 questions'])
            self.assertFalse(doc.xpath(rail + '//button[@data-usual-all]'))
            self.assertFalse(doc.xpath('//dialog//*[@data-usual-id]'))
            self.assertEqual(doc.xpath('//main//*[@data-usual-id]/p/text()'), ['Every Friday.'])
            token = doc.xpath('//main//*[@data-usual-id]/@data-token')[0]
            response = self.url_open('/client-setup/answers/save', data={
                'csrf_token': doc.xpath('//input[@name="csrf_token"]/@value')[0],
                'question': first.id, 'revision': 0, 'action': 'usual_keep',
                'value': json.dumps(dict(area=area.id, choices=[dict(id=first.id, token=token)]))})
            result = response.json()
            self.assertEqual(result['message'], 'Kept 1 usual choice.')
            doc = html.fromstring(result['page'])
            self.assertFalse(doc.xpath('//*[@data-usual-all or @data-usual-keep]'))
            self.assertEqual(doc.xpath(rail + '//small[@data-topic-count]/text()'), ['1 of 2 answered'])
            self.assertEqual(doc.xpath('//main//*[@data-usual-kept]/small/text()'), ['You kept the usual choice'])
            self.assertEqual(doc.xpath('//body/@data-revision'), ['1'])
            self.assertFalse(doc.xpath('//main//fieldset[@hidden]'))

    def test_live_optional_review_reaches_contact(self):
        self.plan.omitted_ids = self.plan._plan_questions()
        area = self.env.ref('pb_client_setup.area_plat')
        untouched, first, second = self._band_questions(area, ['later'] * 3)
        self.user.email = self.user.login
        self.env['ir.config_parameter'].sudo().set_param('pb_settings.live', 'ready')
        for q in (first, second):
            self.plan._record_followup(q, 'complete')
        self.assertEqual(self.plan._welcome_progress(self.contact)['left'], 0)
        admin = self.env['pb.cs.plan'].with_company(self.plan.company_id)
        admin.change_plan('review_area', area.id)
        progress = self.plan._welcome_progress(self.contact)
        self.assertEqual((progress['left'], progress['first']), (2, first.id))
        self.assertEqual(self.plan._progress(untouched)[untouched.id]['status'], 'open')
        self._sign_in_reader(self.user, self.password)
        welcome = html.fromstring(self.url_open('/client-setup').content)
        self.assertIn('2 questions to check', welcome.text_content())
        url = '/client-setup/answers?question=%s'
        self.assertEqual(welcome.xpath('//a[normalize-space(.)="Answer remaining questions"]/@href'), [url % first.id])
        mail = self.env['mail.mail'].sudo()
        before = mail.search([])
        admin.change_plan('remind')
        self.assertEqual((mail.search([]) - before).mapped('email_to'), [self.user.email])
        # A setting changed after completion. It remains real work in both directions.
        self.plan._record_followup(second, 'complete', baseline='previous value')
        self.assertEqual(self.plan._progress(second)[second.id]['status'], 'changed')
        self.assertEqual(self.plan._welcome_progress(self.contact)['left'], 2)
        for current, target in ((first, second), (second, first)):
            page = html.fromstring(self.url_open(url % current.id).content)
            self.assertEqual(page.xpath('//a[normalize-space(.)="Next question to check"]/@href'), [url % target.id])

    def test_blocked_optional_question_is_visible_but_never_counted(self):
        if 'pb.org.structure' not in self.env:
            self.skipTest('Job structure is optional.')
        centre = self.env.ref('pb_client_setup.q_pe_04')
        centre.band = 'later'
        self.plan.omitted_ids = self.plan._plan_questions() - centre
        self.env['hr.department'].search([('company_id', '=', self.plan.company_id.id)]).write({'active': False})
        self.assertIn(centre.id, self.plan._later_questions(centre))
        _, current = self._band_questions(centre.area_id, ['own', 'later'])
        for contact in (self.contact, False):
            self.plan.main_contact_id = contact
            snapshot = self.plan.read_plan()
            self.assertEqual((snapshot['total'], snapshot['can_wait']), (1, 1))
        self.plan.main_contact_id = self.contact
        self._sign_in_reader(self.user, self.password)
        welcome = html.fromstring(self.url_open('/client-setup').content)
        self.assertIn('· plus 1 that can wait', welcome.text_content())
        page = html.fromstring(self.url_open('/client-setup/answers?question=%s' % current.id).content)
        self.assertEqual(page.xpath('string(//*[@class="cs-mobile-questions"]/span)'), 'Can wait · 1 of 1')
        for root in ('//nav[@id="cs-questions"]', '//dialog[@class="cs-all-questions"]'):
            fold = root + '//details[@class="cs-can-wait"]'
            self.assertEqual(page.xpath(fold + '/summary/text()'), ['Can wait · 1 question'])
            self.assertEqual(page.xpath(fold + '//*[@class="cs-later"]/b/text()'), [centre.name])
            self.assertEqual(len(page.xpath(fold + '//a[@data-question-link]')), 1)

    def test_contact_sees_only_delegated_questions_in_band_order(self):
        self.plan.main_contact_id = self.env['pb.cs.contact'].create(dict(
            plan_id=self.plan.id, name='Another reader', email='other-reader@example.invalid'))
        area = self.env.ref('pb_client_setup.area_plat')
        tail, own, other, usual, files = self._band_questions(area, ['later', 'own', 'files', 'usual', 'files'])
        self.env['pb.cs.answer'].create([dict(plan_id=self.plan.id, question_id=q.id,
            delegated_to=self.contact.id, state='passed') for q in (tail, own, usual, files)])
        self._sign_in_reader(self.user, self.password)
        page = html.fromstring(self.url_open('/client-setup/answers').content)
        self.assertEqual(page.xpath('//body/@data-question'), [str(files.id)])
        for root in ('//nav[@id="cs-questions"]', '//dialog[@class="cs-all-questions"]'):
            self.assertEqual(page.xpath(root + '//a[@data-question-link]/@href'),
                             ['/client-setup/answers?question=%s' % q.id for q in (files, usual, own, tail)])
            self.assertNotIn(other.name, page.xpath(root)[0].text_content())
        topic, = self.plan._welcome(self.contact)['topics']
        self.assertEqual((topic['count'], topic['can_wait']), (3, 1))

    def test_payday_later_cannot_open_or_post_until_pay_setup_starts(self):
        payday = self.q
        if payday._pack().model not in self.env:
            self.skipTest('Payroll setup is optional.')
        self.q = self.env.ref('pb_client_setup.q_wf_01')
        self.open_question()
        url = '/client-setup/answers?question=%s' % payday.id
        doc = html.fromstring(self.url_open(self.page_url).content)
        for container in ('//nav', '//dialog'):
            entries = doc.xpath(container + '//*[@class="cs-later"]')
            self.assertTrue(any(payday.name in item.text_content() and 'Later' in item.text_content()
                                and 'after your pay set-up has started' in item.text_content() for item in entries))
            self.assertFalse(doc.xpath(container + '//details[@class="cs-can-wait"]//b[text()=$name]',
                                       name=payday.name))
        self.assertFalse(doc.xpath('//a[@href=$url]', url=url))
        deferred = self.url_open(url)
        self.assertEqual(deferred.status_code, 403)
        self.assertIn('Back to questions', deferred.text)
        self.assertIn('after your pay set-up has started', deferred.text)
        for action in ('confirm', 'pack_submit'):
            response = self.url_open('/client-setup/answers/save', data={
                'csrf_token': self.csrf, 'question': payday.id, 'revision': 0, 'action': action,
                'value': json.dumps({'rule': 'last_working'})})
            self.assertEqual(response.status_code, 403)
        self.assertFalse(self.env['pb.cs.answer'].search([
            ('plan_id', '=', self.plan.id), ('question_id', '=', payday.id)]))
        before = self.plan._welcome(self.contact)['total']
        self.assertNotIn(payday, self.plan._question_scope(self.contact))
        start_pay_scheme(self.plan)
        self.assertEqual(self.plan._welcome(self.contact)['total'], before + 3)
        self.assertIn(self.env.ref('pb_client_setup.q_py_03'), self.plan._question_scope(self.contact))
        self.q, self.page_url = payday, url
        self.assertEqual(self.reopen()['step']['id'], 'rule')
        self.assertTrue(self.change('pack_submit', changes={'rule': 'last_working'})['complete'])

    def test_check_examples_when_only_payroll_is_deferred(self):
        payday = self.q
        self.q = self.env.ref('pb_client_setup.q_wf_01')
        self.open_question()
        self.assertFalse(self.plan._all_signed())  # Other areas still need checks.
        self.plan.area_ids.filtered(lambda row: not row.area_id.fixed and row.area_id != payday.area_id).write(
            {'enabled': False})
        self.assertFalse(self.plan._check_summary())
        self.assertTrue(self.plan._all_signed())
        doc = html.fromstring(self.url_open('/client-setup/checks').content)
        later, = doc.xpath('//main//*[@class="cs-later"]')
        self.assertIn('Payroll', later.text_content())
        self.assertIn('Later', later.text_content())
        self.assertIn('We will ask this after your pay set-up has started.', later.text_content())
        self.assertIn('Ready to go live', doc.text_content())
        self.assertNotIn('No rule was given', doc.text_content())
        self.assertFalse(doc.xpath('//button[@value="sign"] | //main//a[contains(@href,"area=payroll")]'))

        # Removing the question from the plan does not defer the payroll area.
        self.plan.change_plan('include_question', payday.id, False)
        self.assertFalse(self.plan._payday_later())
        self.assertIn('payroll', self.plan._check_areas())
        self.assertFalse(self.plan._all_signed())
        doc = html.fromstring(self.url_open('/client-setup/checks').content)
        self.assertFalse(doc.xpath('//main//*[@class="cs-later"]'))
        self.assertTrue(doc.xpath('//button[@value="sign"]'))
        self.assertNotIn('Ready to go live', doc.text_content())
        self.plan.change_plan('include_question', payday.id, True)
        self.plan.area_ids.filtered(lambda row: row.area_id == payday.area_id).enabled = False
        self.assertFalse(self.plan._payday_later())
        self.assertFalse(self.plan._all_signed())

    def test_saved_payday_stays_answered_after_activation(self):
        if 'pb.blueprint.studio' not in self.env:
            self.skipTest('Payroll setup is optional.')
        self.open_question()
        company = self.plan.company_id
        pack = self.q.with_company(company)._pack()
        scheme = pack._schemes(company)
        total = self.plan._welcome(self.contact)['total']
        self.change('pack_submit', changes={'rule': 'fixed'})
        self.change('pack_submit', changes={'day': 23})
        self.change('pack_confirm')
        review = self.plan.review_settings()
        row = next(r for r in review['rows'] if r.get('pack') == 'payday')
        result = self.plan.change_review(review['token'], 'apply', row['id'])
        saved = next(r for r in result['rows'] if r['id'] == row['id'])
        self.assertTrue(saved['can_undo'], saved)
        from odoo.addons.pb_hr_payroll_formula.models.scheme_proposal import SCHEME_APPLY_KEY, SCHEME_APPLY_TOKEN
        # The live scheme gate asks for approval; the test stands in for an approved change.
        scheme.config_id.with_context(**{SCHEME_APPLY_KEY: SCHEME_APPLY_TOKEN}).action_activate()
        self.assertFalse(pack._schemes(company))
        self.assertIn('no draft pay scheme', pack.blocked(company))
        self.assertEqual(self.plan._welcome(self.contact)['total'], total + 1)
        self.assertIn(self.env.ref('pb_client_setup.q_py_04'), self.plan._question_scope(self.contact))
        self.assertIn('PY-02', self.plan._check_inputs(self.q.area_id)[1])
        self.assertEqual(self.reopen()['status'], 'Saved in settings')
        doc = html.fromstring(self.url_open(self.page_url).content)
        state = doc.xpath('//nav//*[@data-status-id=$key]/@data-state', key=str(self.q.id))
        self.assertEqual(state, ['answered'])
        count, = doc.xpath('//nav//details[.//*[@data-status-id=$key]]/summary/small/text()', key=str(self.q.id))
        self.assertRegex(count, r'^1 of \d+ answered$')
        self.assertTrue(doc.xpath('//*[@data-understood]//*[@data-answer-id=$key]', key=str(self.q.id)))
        self.assertTrue(any(line.get('question') == self.q.id
                            for line in self.plan._document(self.plan, self.contact)['lines']))

    def test_steps_autosave_confirm_and_change(self):
        view = self.open_question()
        self.assertEqual(view['step']['id'], 'rule')
        view = self.change('pack_edit', changes={'rule': 'fixed'})
        self.assertEqual(view['step']['id'], 'day')
        self.assertEqual(self.reopen()['value'], {'rule': 'fixed'})
        view = self.change('pack_submit', changes={'day': '25'})
        self.assertTrue(view['complete'])
        self.assertFalse(view['confirmed'])
        view = self.change('pack_confirm')
        self.assertTrue(view['confirmed'])
        self.assertIn('before_lines', view)
        self.assertIn('after_lines', view)
        self.assertNotIn('action', view)
        old_revision = self.revision
        row = self.env['pb.cs.answer'].search([('plan_id', '=', self.plan.id), ('question_id', '=', self.q.id)])
        self.assertTrue(row)
        original = row.read(['state', 'value', 'revision', 'guided_input', 'clarification', 'write_date'])[0]
        view = self.change('pack_change')
        self.assertTrue(view['editing'])
        self.assertEqual(self.revision, old_revision)
        self.assertEqual(view['value'], {'rule': 'fixed', 'day': 25})
        view = self.change('pack_edit_many', changes={'rule': 'fixed', 'day': 26})
        self.assertEqual(self.reopen()['value']['day'], 26)
        row.invalidate_recordset()
        self.assertEqual(row.read(list(original.keys() - {'id'}))[0], original)
        self.assertTrue(self.change('pack_keep')['confirmed'])
        self.assertEqual(self.reopen()['value']['day'], 25)
        row.invalidate_recordset()
        self.assertEqual(row.read(list(original.keys() - {'id'}))[0], original)

        self.change('pack_change')
        view = self.change('pack_submit_many', changes={'rule': 'last_working', 'day': 25})
        self.assertTrue(view['complete'])
        self.assertEqual(view['value'], {'rule': 'last_working'})
        self.assertEqual(self.revision, old_revision)
        row.invalidate_recordset()
        self.assertEqual(row.read(list(original.keys() - {'id'}))[0], original)
        self.assertTrue(self.change('pack_confirm')['confirmed'])
        self.assertGreater(self.revision, old_revision)
        row.invalidate_recordset()
        self.assertEqual(row.value, {'rule': 'last_working'})
        stale = self.url_open('/client-setup/answers/save', data={
            'csrf_token': self.csrf, 'question': self.q.id, 'revision': old_revision,
            'action': 'pack_confirm', 'value': '{}'})
        self.assertEqual(stale.status_code, 409)

    def test_steering_and_exact_request(self):
        self.open_question()
        service = type(self.env['pb.cs.plan'])
        words = '  We pay after each delivery.  '
        packs = [self.env.ref('pb_client_setup.q_' + key)._pack() for key in ('py_02', 'wf_01', 'wf_07', 'ap_27')]
        packs = [pack for pack in packs if pack.model in self.env]
        settings_before = [pack.current(self.plan.company_id) for pack in packs]
        with patch.object(service, '_connection', return_value=self.env['payroll.ai.config']):
            view = self.change('pack_read', words=words)
        self.assertEqual(view['step']['id'], 'rule')
        self.assertEqual(view['words'], words)
        self.assertFalse(view['complete'])
        view = self.change('pack_request', words=words)
        self.assertTrue(view['sent'])
        self.assertFalse(view['confirmed'])
        self.assertTrue(self.reopen()['sent'])
        self.change('pack_request', words=words)
        lines = self.env['pb.cs.line'].search([
            ('plan_id', '=', self.plan.id), ('from_question_id', '=', self.q.id)])
        self.assertEqual(len(lines), 1)
        self.assertEqual((lines.kind, lines.statement, lines.quote), ('todo', words, words))
        self.assertEqual([pack.current(self.plan.company_id) for pack in packs], settings_before)
        self.assertEqual(self.change('pack_submit', changes={'rule': 'last_working'})['value'],
                         {'rule': 'last_working'})

    def test_read_rejects_unsupported_and_preserves_budget(self):
        self.open_question()
        service = type(self.env['pb.cs.plan'])
        config = self.env['payroll.ai.config'].create({
            'company_id': self.plan.company_id.id, 'provider_type': 'ollama',
            'purpose': 'client_setup', 'is_active': True})
        self.env['ir.config_parameter'].sudo().set_param('pb_client_setup.daily_reads', 2)
        words = 'We pay on the fixed day.'
        with patch.object(service, '_connection', return_value=config), patch.object(
                service, '_request_reading', side_effect=[
                    self.proposal(words, {'rule': 'not_offered'}), TimeoutError(),
                    self.proposal(words, {'rule': 'fixed', 'day': 25})]) as reader:
            self.assertEqual(self.change('pack_read', words=words)['step']['id'], 'rule')
            self.assertEqual(self.plan._remaining_reads(), 1)
            self.assertEqual(self.change('pack_read', words=words)['step']['id'], 'rule')
            self.assertEqual(self.plan._remaining_reads(), 1)
            view = self.change('pack_read', words=words)
            self.assertEqual(view['step']['id'], 'day')
            self.assertEqual(view['value'], {'rule': 'fixed'})
            self.assertFalse(view['steering'])
            self.assertFalse(view['words'])
            self.assertEqual(reader.call_count, 3)
        self.assertEqual(self.plan._remaining_reads(), 0)

    def test_shift_break_followup_and_table_edit(self):
        self.q = self.env.ref('pb_client_setup.q_wf_01')
        if self.q._pack().model not in self.env:
            self.skipTest('Workforce setup is optional.')
        self.open_question()
        rows = [{'name': 'Night', 'start': '20:00', 'end': '04:00', 'break_minutes': ''}]
        view = self.change('pack_submit', changes={'rows': rows})
        self.assertEqual(view['step']['id'], 'break_minutes')
        self.assertEqual(view['parts'][0]['id'], 'rows')
        rows[0]['break_minutes'] = 30
        self.change('pack_edit', changes={'rows': rows})
        view = self.change('pack_submit', changes={'rows': rows})
        self.assertTrue(view['complete'])
        self.assertIn('ends the next day', str(view['lines']))
        self.assertIn('7 hours and 30 minutes', view['example'])

    def test_late_and_leave_followups(self):
        self.q = self.env.ref('pb_client_setup.q_wf_07')
        if self.q._pack().model not in self.env:
            self.skipTest('Workforce setup is optional.')
        self.open_question()
        self.assertEqual(self.change('pack_submit', changes={'mode': 'bands'})['step']['id'], 'groups')
        view = self.change('pack_submit', changes={'groups': {'all': [
            {'from': 1, 'to': None, 'hours': .5, 'pay_late_minutes': True}]}})
        self.assertTrue(view['complete'])
        self.assertEqual(view['value']['groups']['worker'][0]['hours'], .5)
        view = self.change('pack_submit', changes={'groups': {'worker': [
            {'from': 1, 'to': None, 'hours': 1, 'pay_late_minutes': True}]}})
        self.assertEqual(view['value']['groups']['manager'][0]['hours'], .5)
        self.assertEqual(view['value']['groups']['worker'][0]['hours'], 1)

        self.q = self.env.ref('pb_client_setup.q_ap_27')
        if self.q._pack().model not in self.env:
            self.skipTest('Leave setup is optional.')
        self.open_question()
        self.change('pack_edit', changes={'steps': 'two'})
        view = self.change('pack_submit', changes={'steps': 'two'})
        self.assertEqual(view['step']['control'], 'ordered')
        view = self.change('pack_submit', changes={'steps': [{'kind': 'manager'}, {'kind': 'manager2'}]})
        self.assertEqual(view['step']['id'], 'scope')
        view = self.change('pack_submit', changes={'scope': 'all'})
        self.assertTrue(view['complete'])
        view = self.change('pack_submit', changes={'long_days': 5})
        self.assertEqual(view['value']['long_days'], 5)
        view = self.change('pack_submit', changes={'steps': [{'kind': 'manager'}]})
        self.assertEqual(view['value']['scope'], 'all')
        self.assertEqual(view['value']['long_days'], 5)

    def test_payday_phrases_and_private_text(self):
        from ..models.reading import _payday_phrase
        self.open_question()
        service = type(self.env['pb.cs.plan'])
        config = self.env['payroll.ai.config'].create({
            'company_id': self.plan.company_id.id, 'provider_type': 'ollama',
            'purpose': 'client_setup', 'is_active': True})
        for words in ('We pay on the 25th', 'We pay on the 25th of each month', 'Pay monthly on the 25th',
                      'Last working day, every month', 'trả lương vào ngày làm việc cuối cùng của tháng',
                      'on the 1st', 'on the 22nd', 'on the 23rd', 'on the 11th'):
            self.assertTrue(_payday_phrase(words), words)
        for words in ('5 people are paid each month', 'on the 21th', 'on the 32nd', 'Pay on 5, 25',
                      'Pay Alex on the 25th', 'Pay on 25, account 123456'):
            self.assertFalse(_payday_phrase(words), words)
        words = 'We pay on the 25th'
        value = dict(rule='fixed', day=25)
        with patch.object(service, '_connection', return_value=config), patch.object(
                service, '_request_reading', return_value=self.proposal(words, value)):
            view = self.change('pack_read', words=words)
        self.assertEqual(view['value'], value)
        answer = self.plan.env['pb.cs.answer'].search([('plan_id', '=', self.plan.id), ('question_id', '=', self.q.id)])
        self.assertFalse(answer.value)
        self.assertEqual(self.reopen()['value'], value)
        self.change('pack_confirm')
        answer.invalidate_recordset()
        self.assertEqual(answer.value, value)

    def test_typed_correction_and_failed_read_stay_on_edit(self):
        self.open_question()
        self.change('pack_submit', changes={'rule': 'fixed'})
        self.change('pack_submit', changes={'day': 25})
        self.change('pack_confirm')
        self.change('pack_change')
        service = type(self.env['pb.cs.plan'])
        config = self.env['payroll.ai.config'].create({
            'company_id': self.plan.company_id.id, 'provider_type': 'ollama',
            'purpose': 'client_setup', 'is_active': True})
        words = 'We pay on day 28.'
        with patch.object(service, '_connection', return_value=config), patch.object(
                service, '_request_reading', return_value=self.proposal(words, {'day': 28})):
            view = self.change('pack_read', words=words, step='day')
        self.assertEqual(view['value'], {'rule': 'fixed', 'day': 28})
        self.assertFalse(view['steering'])
        self.assertFalse(view['words'])
        with patch.object(service, '_connection', return_value=self.env['payroll.ai.config']):
            view = self.change('pack_read', words='Change it somehow.', step='day')
            self.assertEqual(view['step']['id'], 'day')
            self.assertTrue(view['failed_read'])
            self.assertFalse(view['steering'])
            self.assertEqual(view['words'], 'Change it somehow.')
            self.assertTrue(view['request_option'])
            self.assertEqual(self.reopen()['words'], view['words'])
            self.assertEqual(self.reopen()['step']['id'], 'day')
            view = self.change('pack_read', words='We need another rule.')
            self.assertEqual(view['step']['id'], 'day')
        self.change('pack_change')
        with patch.object(service, '_connection', return_value=config), patch.object(
                service, '_request_reading', side_effect=TimeoutError()):
            view = self.change('pack_read', words='Something different.')
        self.assertEqual(view['step']['id'], 'rule')
        self.assertTrue(view['steering'])
        view = self.change('pack_submit', changes={'rule': 'last_working'})
        self.assertEqual(view['value'], {'rule': 'last_working'})
        self.assertFalse(view['steering'])
        self.assertFalse(view['words'])

    def test_unsubmitted_words_are_draft_not_steering(self):
        self.open_question()
        view = self.change('pack_words', words='Not submitted yet', step='rule')
        self.assertFalse(view['steering'])
        self.assertFalse(view['words'])
        self.assertEqual(self.reopen()['draft_words'], 'Not submitted yet')
        view = self.change('pack_submit', changes={'rule': 'fixed'})
        self.assertEqual(view['step']['id'], 'day')
        self.assertFalse(view['words'])
        self.assertFalse(view['draft_words'])

    def test_locked_and_live_answer_remains_visible(self):
        self.open_question()
        self.change('pack_submit', changes={'rule': 'fixed'})
        self.change('pack_submit', changes={'day': 25})
        status = self.change('pack_confirm')['status']
        self.plan.mode = 'analyst'
        for live in (False, 'ready'):
            self.env['ir.config_parameter'].sudo().set_param('pb_settings.live', live)
            doc = html.fromstring(self.url_open(self.page_url).content)
            self.assertFalse(doc.xpath('//*[@data-pack-view]'))
            self.assertFalse(doc.xpath('//*[@data-pack-submit]'))
            self.assertIn(status, doc.text_content())
            self.assertIn('25', doc.xpath('//*[contains(@class, "cs-pack-lines")]')[0].text_content())

    def test_document_suggestions_partial_and_complete_and_files(self):
        self.open_question()
        service = self.env['pb.cs.plan'].with_user(self.user)
        config = self.env['payroll.ai.config'].create({
            'company_id': self.plan.company_id.id, 'provider_type': 'ollama',
            'purpose': 'client_setup', 'is_active': True})
        for words, payload, complete in (
                ('We pay on a fixed day.', {'rule': 'fixed'}, False),
                ('We pay on day 25.', {'rule': 'fixed', 'day': 25}, True)):
            item = service._collect('call', 'Sample notes', body=words)
            reply = json.loads(self.proposal(words, payload))
            reply['requirements'][0]['source'] = 's%s' % item.id
            with patch.object(type(service), '_connection', return_value=config), patch.object(
                    type(service), '_request_reading', return_value=json.dumps(reply)):
                service._read_collection()
            view = self.reopen()
            suggestion = view['suggestions'][0]
            view = self.change('pack_suggestion', id=suggestion['id'], revision=suggestion['revision'])
            self.assertEqual(view['complete'], complete)
            self.assertFalse(view['confirmed'])
            if not complete:
                self.assertEqual(view['step']['id'], 'day')
        response = self.url_open('/client-setup/answers/file', data={
            'csrf_token': self.csrf, 'question': self.q.id, 'revision': self.revision},
            files={'file': ('sample.txt', b'Payday notes')})
        self.assertEqual(response.status_code, 200)
        doc = html.fromstring(self.url_open(self.page_url).content)
        self.assertTrue(doc.xpath('//*[@data-upload]'))
        self.assertFalse(doc.xpath('//*[@data-pack-read-files]'))
        self.assertFalse(any(key.startswith('f') for key in self.plan._inventory(self.contact, self.q)))
        self.assertIn('sample.txt', doc.text_content())
        self.reopen()
        self.change('pack_words', words='More details', step='rule')
        self.assertTrue(self.plan._topic_files(self.contact).filtered(lambda file: file.name == 'sample.txt'))

    def _record_client_match(self, key, value):
        # Use the client's own submission, then the same comparison and
        # record-only path as review. No settings write or fabricated IDs.
        self.q = self.plan.env.ref('pb_client_setup.q_' + key)
        company = self.plan.company_id
        client = self.plan.with_user(self.user).with_context(allowed_company_ids=company.ids)
        answer = client._save_answer(self.q.id, 0, 'confirm', value)
        # Simple answers can match on submission. People and restricted
        # settings need the administrator's review before they can match.
        domain = [('answer_id', '=', answer.id), ('revision', '=', answer.revision)]
        decision = self.env['pb.cs.requirement'].search(domain)
        if not decision:
            self.plan.review_settings()
            decision = self.env['pb.cs.requirement'].search(domain)
        self.assertTrue(self.q._pack().recorded_match(decision), key)
        view = self.open_question()
        self.assertTrue(view['saved'], view)
        self.assertEqual(view['status'], 'Saved in settings')
        self.assertNotIn('employee_ids', json.dumps(view))
        return answer

    def _check_reopened_match(self):
        view = self.reopen()
        self.assertFalse(view['saved'], view)
        self.assertEqual(view['status'], 'Sent for review')
        self.assertNotIn('employee_ids', json.dumps(view))
        client = self.plan.with_user(self.user).with_context(allowed_company_ids=self.plan.company_id.ids)
        plan, contact = client._document_actor()
        line = next(row for row in client._document(plan, contact)['lines'] if row['question'] == self.q.id)
        self.assertEqual(line['kind'], 'draft')

    def test_client_rechecks_leave_cells(self):
        if 'pb.leave.setup' not in self.env:
            self.skipTest('Leave set-up is optional.')
        leave = self.plan.env['pb.leave.setup']
        kind = leave.save_kind(0, dict(name='Personal leave', counted=True, unit='day',
                                       pay='paid', funding='employer', hr_only=False))['id']
        self._record_client_match('lv_03', dict(kinds=[dict(id=kind, hr_only=False)]))
        leave.save_kind(kind, dict(hr_only=True))
        self._check_reopened_match()

    def test_client_rechecks_approval_cover(self):
        pack = self.plan.env.ref('pb_client_setup.q_ar_04')._pack()
        if pack.model not in self.env:
            self.skipTest('Approval Matrix is optional.')
        company = self.plan.company_id
        first, second = self.env['res.users'].with_context(no_reset_password=True).create([
            dict(name='Reviewer ' + key, login='cover-' + key + '@example.invalid',
                 company_id=company.id, company_ids=[Command.set(company.ids)],
                 group_ids=[Command.set(self.env.ref('base.group_user').ids)]) for key in ('one', 'two')])
        today = fields.Date.context_today(self.plan)
        dates = dict(date_from=str(today), date_to=str(today + timedelta(days=5)), reason='Annual leave')
        matrix = self.plan.env[pack.model]
        record = matrix.set_delegation(dict(company_id=company.id, principal_user_id=first.id,
                                            delegate_user_id=second.id, **dates))
        self._record_client_match('ar_04', dict(rows=[
            dict(principal=first.id, delegate=second.id, roles='all', **dates)]))
        matrix.end_delegation(record['id'])
        self._check_reopened_match()

    def test_client_rechecks_shift_rows(self):
        studio, shift, week = self.time_week()
        row = dict(name='Morning', start='08:00', end='16:00', break_minutes=30)
        self._record_client_match('wf_01', dict(rows=[row]))
        studio.save_shift(dict(row, break_minutes=45), shift)
        self._check_reopened_match()

    def test_client_reopens_archived_shift(self):
        studio, shift, week = self.time_week()
        row = dict(name='Morning', start='08:00', end='16:00', break_minutes=30)
        self._record_client_match('wf_01', dict(rows=[row]))
        self.env['hr.shift.template'].browse(shift).active = False
        self._check_reopened_match()

    def test_client_rechecks_roster_rows(self):
        studio, shift, week = self.time_week()
        self._record_client_match('wf_02', dict(rows=[dict(name='Week', weeks=[[shift] * 7])]))
        studio.save_week(dict(name='Week', weeks=[[shift] * 5 + [False, False]]), week)
        self._check_reopened_match()

    def test_client_rechecks_employee_weeks_after_start(self):
        studio, shift, week = self.time_week()
        person = self.env['hr.employee'].create(dict(name='Alex', company_id=self.plan.company_id.id))
        today = studio._today()
        studio.assign_week(person.ids, week, str(today))
        self._record_client_match('wf_04', dict(rows=[
            dict(audience='everyone', week_id=week, date_from=str(today), start_week=1, mode='replace')]))
        with patch.object(type(studio), '_today', return_value=today + timedelta(days=1)):
            page = html.fromstring(self.url_open(self.page_url).content)
            self.assertIn('Saved in settings', page.text_content())
            self.assertFalse(page.xpath('//*[@data-pack-change]'))
        other = studio.save_week(dict(name='Short week', weeks=[[shift] * 4 + [False] * 3]))['id']
        studio.assign_week(person.ids, other, str(today))
        self._check_reopened_match()

    def test_client_rechecks_late_groups(self):
        studio, shift, week = self.time_week()
        company = self.plan.company_id
        line = dict(hours=0, pay_late_minutes=False, **{'from': 1, 'to': None})
        self.plan.env.ref('pb_client_setup.q_wf_07')._pack().apply(dict(
            mode='bands', groups=dict(worker=[line], manager=[dict(line, pay_late_minutes=True)])), company)
        person = self.env['hr.employee'].create(dict(name='Alex', company_id=company.id))
        studio.set_late_rule(person.ids, 'worker')
        self._record_client_match('wf_08', dict(rows=[dict(audience='everyone', group='worker')]))
        studio.set_late_rule(person.ids, 'manager')
        self._check_reopened_match()

    def test_client_rechecks_pay_rows(self):
        questions, scheme = self._pay_questions()
        pack = questions['py_19']._pack()
        value = pack.current(self.plan.company_id)
        self._record_client_match('py_19', value)
        month = '4' if value['rows'][0]['month'] != '4' else '5'
        self.assertTrue(pack.service(self.plan.company_id).save_tax_year_start(scheme.id, month, confirmed=True)['ok'])
        self._check_reopened_match()

    def test_client_rechecks_pay_alert_without_showing_the_setting(self):
        pack = self.plan.env.ref('pb_client_setup.q_py_12')._pack()
        if not pack.can_open(self.plan.company_id):
            self.skipTest('Pay alerts are optional.')
        service = pack.service(self.plan.company_id)
        value = dict(pb_review_change_pct=15)
        service.pb_save_section(pack.ref, value, in_place=True)
        self._record_client_match('py_12', value)
        # A private read returns no values to the client even when it succeeds.
        # Losing the setting itself must also clear the recorded match.
        with patch.object(type(pack), 'current', return_value=None):
            self._check_reopened_match()
        self.assertEqual(self.reopen()['status'], 'Saved in settings')
        service.pb_save_section(pack.ref, dict(pb_review_change_pct=20), in_place=True)
        self._check_reopened_match()
        self.assertFalse(self.reopen()['before_lines'])

    def test_client_rechecks_calendar_months(self):
        questions, scheme = self._pay_questions()
        pack = questions['py_04']._pack()
        company = self.plan.company_id
        service = pack.service(company)
        key = '2027-04-01'
        ident = service.build_year(11, 21, key, months=1, offsets='3,0')['ids'][0]
        value = pack.current(company, dict(scheme_id=scheme.id, rows=[dict(month=key)]))
        self._record_client_match('py_04', value)
        row = dict(value['rows'][0], reminder_offset_days='5,0')
        self.assertTrue(service.save_month(ident, {k: row[k] for k in pack.date_fields}))
        self._check_reopened_match()

    def test_client_summary_keeps_each_label_with_its_value(self):
        if 'pb.company.profile' not in self.env:
            self.skipTest('Company details are optional.')
        self.q = self.env.ref('pb_client_setup.q_co_01')
        self.open_question()
        name = ('Example ' * 8).strip()
        self.change('pack_submit_many', changes=dict(name=name, vat='', company_registry='123456789'))
        self.change('pack_confirm')
        page = html.fromstring(self.url_open(self.page_url).content)
        summary = page.xpath('//*[@data-answer-id="%s"]//dd' % self.q.id)[0].text_content()
        self.assertIn(name, summary)
        self.assertTrue(summary.endswith(name + '…'), summary)

    def test_client_rechecks_company_logo(self):
        if 'pb.company.profile' not in self.env:
            self.skipTest('Company details are optional.')
        from odoo.addons.pb_settings.tests.test_company_profile import _PNG
        self.plan.company_id.logo = False
        self.q = self.env.ref('pb_client_setup.q_co_04')
        form = self.open_question()['company_form']
        self.assertIn('Settings › Your company', form['no_logo'])
        self.assertNotIn('logo_settings', form)
        self._record_client_match('co_04', dict(logo_use='none'))
        self.plan.company_id.logo = _PNG
        self._check_reopened_match()

    def test_client_pasted_first_day_details_preview_as_single_lines(self):
        if 'pb.joining.board' not in self.env:
            self.skipTest('Joining is optional.')
        self.q = self.env.ref('pb_client_setup.q_pe_15')
        self.assertIn('one line', self.open_question()['company_form']['line_help'])
        result = self.change('pack_submit_many', changes=dict(
            place='Front desk\nLevel 2', bring='Signed forms\r\nand your ID card'))
        expected = dict(place='Front desk Level 2', bring='Signed forms and your ID card')
        self.assertEqual(result['value'], expected)
        self.assertTrue(self.change('pack_confirm')['confirmed'])
        self.assertEqual(self.reopen()['value'], expected)

    def test_client_reopens_renamed_cost_centre(self):
        if 'pb.org.structure' not in self.env:
            self.skipTest('Job structure is optional.')
        company = self.plan.company_id
        centre = self.env['pb.cost.centre'].create(dict(name='Packing costs', code='PACK', company_id=company.id))
        team = self.env['hr.department'].create(dict(name='Packing', company_id=company.id,
                                                     pb_cost_centre_id=centre.id))
        self._record_client_match('pe_04', dict(rows=[dict(code=centre.code, name=centre.name, team=team.id)]))
        centre.name = 'Warehouse costs'
        self._check_reopened_match()

    def test_client_reopens_archived_job(self):
        if 'pb.org.structure' not in self.env:
            self.skipTest('Job structure is optional.')
        company = self.plan.company_id
        level = self.env['pb.job.level'].create(dict(name='Starter level', company_id=company.id))
        job = self.env['hr.job'].create(dict(name='Workshop helper', pb_level_id=level.id, company_id=company.id))
        self._record_client_match('pe_03', dict(rows=[dict(job=job.name, level=level.name)]))
        job.active = False
        self._check_reopened_match()

    def test_client_rechecks_job_levels(self):
        if 'pb.org.structure' not in self.env:
            self.skipTest('Job structure is optional.')
        company = self.plan.company_id
        level = self.env['pb.job.level'].create(dict(name='Starter level', company_id=company.id))
        job = self.env['hr.job'].create(dict(name='Workshop helper', pb_level_id=level.id, company_id=company.id))
        self._record_client_match('pe_03', dict(rows=[dict(job=job.name, level=level.name)]))
        job.no_of_recruitment = 4
        self.assertEqual(self.reopen()['status'], 'Saved in settings')
        job.pb_level_id = False
        self._check_reopened_match()

    def test_already_and_saved_status(self):
        from ..models.packs import Payday
        self.open_question()
        value = {'rule': 'fixed', 'day': 25}
        self.change('pack_submit', changes={'rule': 'fixed'})
        self.change('pack_submit', changes={'day': 25})
        with patch.object(Payday, 'blocked', return_value=False), patch.object(
                Payday, 'current', return_value=value), patch.object(Payday, 'target_ids', return_value=[]):
            self.assertEqual(self.change('pack_confirm')['status'], 'Saved in settings')
            self.assertEqual(self.reopen()['status'], 'Saved in settings')
            self.change('pack_change')
            self.change('pack_submit', changes={'day': 26})
            self.change('pack_confirm')
            row = self.env['pb.cs.answer'].search([('plan_id', '=', self.plan.id), ('question_id', '=', self.q.id)])
            self.plan._save_review(row, self.env['pb.cs.requirement'], {
                'decision': 'updated', 'before': {'value': value},
                'reviewed': {'rule': 'fixed', 'day': 26}})
        with patch.object(Payday, 'blocked', return_value=False), patch.object(
                Payday, 'current', return_value={'rule': 'fixed', 'day': 26}):
            self.assertEqual(self.reopen()['status'], 'Saved in settings')

    def test_review_words_belong_to_the_confirmed_leave_answer(self):
        self.q = self.env.ref('pb_client_setup.q_ap_27')
        if self.q._pack().model not in self.env:
            self.skipTest('Leave setup is optional.')
        kind = self.env['hr.leave.type'].create({
            'name': 'Workshop leave', 'requires_allocation': False, 'leave_validation_type': 'hr',
            'company_id': self.plan.company_id.id, 'pb_pay_treatment': 'paid', 'pb_pay_funding': 'employer'})
        self.open_question()
        words = 'The boss signs it off.'
        with patch.object(type(self.plan), '_read_pack_words',
                          return_value=({'steps': [{'kind': 'manager'}]}, True)):
            self.change('pack_read', words=words)
        self.change('pack_submit', changes={'scope': kind.ids})
        self.change('pack_confirm')

        def review():
            return next(row for row in self.plan.review_settings()['rows'] if row['question'] == self.q.id)

        self.assertEqual(review()['words'], words)
        self.change('pack_change')
        choices = {'steps': [{'kind': 'head'}], 'scope': kind.ids}
        self.change('pack_edit_many', changes=choices)
        self.assertEqual(review()['words'], words)
        self.change('pack_keep')
        self.assertEqual(review()['words'], words)
        self.change('pack_change')
        self.change('pack_submit_many', changes=choices)
        self.change('pack_confirm')
        row = review()
        self.assertEqual(row['value'], choices)
        self.assertFalse(row['words'])
        self.assertNotIn(words, row['text'])

    def test_leave_scope_edit_keeps_approval_steps(self):
        self.q = self.env.ref('pb_client_setup.q_ap_27')
        if self.q._pack().model not in self.env:
            self.skipTest('Leave setup is optional.')
        kind = self.env['hr.leave.type'].create({
            'name': 'Sample leave', 'requires_allocation': False, 'leave_validation_type': 'manager',
            'company_id': self.plan.company_id.id, 'pb_pay_treatment': 'paid', 'pb_pay_funding': 'employer'})
        self.open_question()
        steps = [{'kind': 'manager'}, {'kind': 'hr'}]
        self.change('pack_submit', changes={'steps': steps})
        self.change('pack_submit', changes={'scope': 'all'})
        view = self.change('pack_submit', changes={'scope': [kind.id]})
        self.assertEqual(view['value']['steps'], steps)
        self.assertEqual(view['value']['scope'], [kind.id])
        optional = next(step for step in view['steps'] if step['control'] == 'optional_number')
        self.assertEqual(optional['choices']['preserve'], 'Keep the current rule')
        self.assertEqual(optional['choices']['off'], 'No extra HR check')
        self.assertEqual(optional['choices']['extra'], 'Add an extra HR check')

    def test_guided_labels_translate_on_client_page(self):
        self.open_question()
        for lang, submit, documents in (
                ('vi_VN', 'Gửi', 'Từ tài liệu của bạn'),
                ('id_ID', 'Kirim', 'Dari dokumen Anda')):
            self.env['res.lang']._activate_lang(lang)
            self.env['ir.module.module']._load_module_terms(['pb_client_setup'], [lang])
            response = self.url_open('/client-setup/language', data={
                'csrf_token': self.csrf, 'lang': lang, 'stage': 'answers', 'question': self.q.id})
            doc = html.fromstring(response.content)
            headings = doc.xpath('//nav[@id="cs-questions"]//*[@class="cs-band-heading"]/text()')
            self.assertIn('Từ tệp của bạn' if lang == 'vi_VN' else 'Dari berkas Anda', headings)
            self.assertIn('Câu trả lời của bạn' if lang == 'vi_VN' else 'Jawaban Anda', headings)
            folds = doc.xpath('//dialog//details[@class="cs-can-wait"]/summary/text()')
            prefix = 'Có thể để sau · ' if lang == 'vi_VN' else 'Bisa ditunda · '
            self.assertTrue(folds and all(text.startswith(prefix) for text in folds))
            labels = json.loads(doc.xpath('//*[@data-pack-labels]/@data-labels')[0])
            self.assertEqual(labels['submit'], submit)
            warning = ('Không bao giờ nhập mật khẩu hoặc khóa ở đây.' if lang == 'vi_VN'
                       else 'Jangan pernah memasukkan kata sandi atau kunci di sini.')
            self.assertEqual(labels['secretHint'], warning)
            self.assertEqual(doc.xpath('string(//*[@data-guided-example]/b)'),
                             'Ví dụ' if lang == 'vi_VN' else 'Contoh')
            hints = doc.xpath('//*[@class="cs-secret-hint"]')
            self.assertTrue(hints)
            self.assertEqual({n.text_content() for n in hints}, {warning})
            self.assertEqual(labels['documents'], documents)
            self.assertEqual(doc.xpath('string(//*[@data-saved])'), 'Đã lưu' if lang == 'vi_VN' else 'Tersimpan')
            self.assertEqual(doc.xpath('string(//*[@data-saving])'), 'Đang lưu…' if lang == 'vi_VN' else 'Menyimpan…')
            journey = doc.xpath('//*[contains(@class, "cs-journey")]')[0].text_content()
            self.assertIn('Tiếp theo →' if lang == 'vi_VN' else 'Berikutnya →', journey)
            self.assertNotIn('Your answers save here.', doc.text_content())
            self.assertEqual(labels['addGroup'], 'Thêm nhóm nhân viên' if lang == 'vi_VN' else 'Tambah kelompok karyawan')
            self.assertIn('%s', labels['weekNumber'])
            self.csrf = doc.xpath('//input[@name="csrf_token"]/@value')[0]

    def test_browser_retry_redraw_and_group_names(self):
        self.open_question()
        cookie = [item.value for item in self.opener.cookies if item.name == 'session_id'][-1]
        self.browser_js(self.page_url, """
            (async () => {
                const wait = async (test) => {
                    for (let i = 0; i < 100; i++) {
                        if (test()) return;
                        await new Promise(resolve => setTimeout(resolve, 100));
                    }
                    throw Error("Expected guided screen did not appear");
                };
                await wait(() => document.querySelector(".cs-pack-choice-group"));
                if (!document.querySelector(".cs-pack-choice-group legend").textContent.trim()) {
                    throw Error("Choice group has no label");
                }
                const original = window.fetch;
                let failed = false;
                window.fetch = (...args) => {
                    if (!failed && args[0] === "/client-setup/answers/save") {
                        failed = true;
                        return Promise.reject(new TypeError("Offline"));
                    }
                    return original(...args);
                };
                document.querySelector('input[value="last_working"]').click();
                document.querySelector("[data-pack-submit]").click();
                await wait(() => !document.querySelector("[data-error]").hidden);
                document.querySelector("[data-retry]").click();
                await wait(() => document.querySelector("[data-pack-content] h2")?.textContent === "Is this right?");
                console.log("test successful");
            })();
        """, cookies={'session_id': cookie})

    def test_browser_remove_name(self):
        self.q = self.env.ref('pb_client_setup.q_wf_01')
        if self.q._pack().model not in self.env:
            self.skipTest('Workforce setup is optional.')
        self.open_question()
        cookie = [item.value for item in self.opener.cookies if item.name == 'session_id'][-1]
        self.browser_js(self.page_url, """
            (async () => {
                for (let i = 0; i < 100 && !document.querySelector("[data-pack-remove]"); i++) {
                    await new Promise(resolve => setTimeout(resolve, 100));
                }
                const remove = document.querySelector("[data-pack-remove]");
                if (!remove || remove.getAttribute("aria-label") !== "Remove row 1") {
                    throw Error("The row removal has no specific accessible name");
                }
                console.log("test successful");
            })();
        """, cookies={'session_id': cookie})

    def test_payday_help_and_unreadable_before_are_client_safe(self):
        pack = self.q._pack()
        if pack.model not in self.env:
            self.skipTest('Payroll setup is optional.')
        self.open_question()
        doc = html.fromstring(self.url_open(self.page_url).content)
        self.assertIn('second last working day', doc.text_content())
        self.assertIn('previous working day', doc.text_content())
        reason = 'There is no draft pay scheme. Start one in Set up pay first.'
        with patch.object(type(pack), 'blocked', return_value=reason), patch.object(
                type(pack), 'not_set_yet', return_value=True):
            view = self.change('pack_submit', changes={'rule': 'last_working'})
            self.assertNotIn(reason, json.dumps(view))
            view = self.change('pack_confirm')
            self.assertEqual(view['status'], 'Draft for your administrator')
            self.assertEqual(view['before_lines'], [['', 'Not set yet']])
            self.assertNotIn(reason, json.dumps(view))
        with patch.object(type(pack), 'blocked', return_value=reason), patch.object(
                type(pack), 'not_set_yet', return_value=False):
            view = self.reopen()
            self.assertEqual(view['before_lines'], [])
            self.assertTrue(view['after_lines'])
            self.assertNotIn(reason, json.dumps(view))

    def test_client_late_auto_band_survives_confirmation(self):
        self.q = self.env.ref('pb_client_setup.q_wf_07')
        pack = self.q._pack()
        if pack.model not in self.env:
            self.skipTest('Workforce setup is optional.')
        self.open_question()
        self.change('pack_submit', changes={'mode': 'bands'})
        with patch.object(type(pack), 'blocked', return_value='This company uses more than one set of rules.'), patch.object(
                type(pack), 'current', return_value=None), patch.object(type(pack), 'not_set_yet', return_value=False):
            view = self.change('pack_submit', changes={'groups': {'all': [
                {'from': 16, 'to': None, 'hours': .5, 'pay_late_minutes': True}]}})
            self.assertTrue(view['complete'])
            self.assertIn('1 to 15 minutes late', str(view['lines']))
            self.assertIn('Added automatically', str(view['lines']))
            self.assertIn('Added automatically', str(next(part['summary_lines'] for part in view['parts'] if part['id'] == 'groups')))
            self.assertEqual(view['value']['groups']['worker'][0]['to'], 15)
            view = self.change('pack_confirm')
            self.assertEqual(view['status'], 'Draft for your administrator')
            self.assertEqual(view['before_lines'], [])
            self.assertIn('Added automatically', str(self.reopen()['lines']))
            self.assertNotIn('more than one set of rules', str(view))

    def test_client_leave_does_not_expose_administrator_warnings(self):
        self.q = self.env.ref('pb_client_setup.q_ap_27')
        pack = self.q._pack()
        if pack.model not in self.env:
            self.skipTest('Leave setup is optional.')
        reason = 'Choose a company route for this request in Approvals first.'
        with patch.object(type(pack), 'blocked', return_value=reason), patch.object(
                type(pack), 'current', return_value=None), patch.object(type(pack), 'warnings', side_effect=AssertionError('Client must not count staff')):
            view = self.open_question()
            self.assertEqual(view['step']['question'], self.q.name)
            self.assertEqual(view['step']['hint'], 'Pick the one that fits, or build your own.')
            self.change('pack_submit', changes={'steps': [{'kind': 'manager'}]})
            self.change('pack_submit', changes={'scope': 'all'})
            view = self.change('pack_confirm')
            self.assertEqual(view['status'], 'Draft for your administrator')
            self.assertEqual(view['before_lines'], [])
            self.assertNotIn(reason, json.dumps(view))

    def test_answer_sidebar_rows_and_labelled_earlier_parts(self):
        self.open_question()
        self.change('pack_submit', changes={'rule': 'last_working'})
        self.change('pack_confirm')
        payday = self.q
        self.q = self.env.ref('pb_client_setup.q_wf_01')
        if self.q._pack().model not in self.env:
            self.skipTest('Workforce setup is optional.')
        self.open_question()
        view = self.change('pack_submit', changes={'rows': [
            {'name': 'Morning Shift', 'start': '08:00', 'end': '16:30', 'break_minutes': 60}]})
        summary = view['parts'][0]['summary_lines']
        self.assertEqual(summary, [['Morning Shift', '08:00 to 16:30, 60 minutes unpaid break']])
        self.change('pack_confirm')
        doc = html.fromstring(self.url_open(self.page_url).content)
        rows = doc.xpath('//*[@data-understood]/li')
        self.assertTrue({payday.id, self.q.id} <= {int(row.get('data-answer-id')) for row in rows})
        rows = [row for row in rows if int(row.get('data-answer-id')) in (payday.id, self.q.id)]
        self.assertEqual(len(rows), 2)
        for row in rows:
            self.assertTrue(row.xpath('./div/b/text()'))
            self.assertTrue(row.xpath('./div/dl/div/dd/text()'))
            self.assertEqual(row.xpath('./a/text()'), ['Edit'])
            self.assertTrue(row.xpath('./a/@href')[0].endswith(row.get('data-answer-id') + '#cs-edit-answer'))

    def time_week(self):
        if 'pb.workforce.setup' not in self.env:
            self.skipTest('Workforce setup is optional.')
        studio = self.env['pb.workforce.setup'].with_company(self.plan.company_id)
        shift = studio.save_shift(dict(name='Morning', start='08:00', end='16:00', break_minutes=30))['id']
        week = studio.save_week(dict(name='Week', weeks=[[shift] * 7]))['id']
        return studio, shift, week

    def test_time_client_shift_and_night_drafts(self):
        studio, shift, _week = self.time_week()
        before = studio._rules_state()[0]
        self.q = self.env.ref('pb_client_setup.q_wf_06')
        step = self.open_question()['step']
        self.assertEqual(step['control'], 'table')
        self.assertEqual([r['shift_id'] for r in step['choices']['rows'] if not r['fixed']], [shift])
        line = dict(shift_id=shift, overtime_from='15:30', break_start='11:00', break_minutes=20,
                    second_break_start='14:00', second_break_minutes=10)
        self.change('pack_edit', changes={'rows': [dict(line, break_start='')]})
        self.assertEqual(self.reopen()['value']['rows'][0]['break_start'], '')
        self.assertTrue(self.change('pack_submit', changes={'rows': [line]})['complete'])
        self.assertTrue(self.change('pack_confirm')['confirmed'])
        self.assertEqual(self.reopen()['value']['rows'], [line])
        self.change('pack_change')
        response = self.url_open('/client-setup/answers/save', data={
            'csrf_token': self.csrf, 'question': self.q.id, 'revision': self.revision,
            'action': 'pack_submit_many', 'value': json.dumps(dict(
                self.edit_token, changes={'rows': [dict(line, break_start='')]}))})
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json()['box'], dict(time=True, row=0, field='break_start'))
        self.assertEqual(self.reopen()['value']['rows'], [line])
        self.q = self.env.ref('pb_client_setup.q_wf_10')
        view = self.open_question()
        for key, control, value in [('on', 'one', 'yes'), ('from', 'time', '21:00'),
                                    ('to', 'time', '05:00'), ('extra', 'number', 25)]:
            self.assertEqual((view['step']['id'], view['step']['control']), (key, control))
            if key == 'to':
                response = self.url_open('/client-setup/answers/save', data={
                    'csrf_token': self.csrf, 'question': self.q.id, 'revision': self.revision,
                    'action': 'pack_submit', 'value': json.dumps({'changes': {'to': '21:00'}})})
                self.assertEqual(response.status_code, 409)
                self.assertEqual(response.json()['box'], dict(time=True, field='to'))
            if key == 'from':
                failed = self.change('pack_read', words='Start after sunset.', step=key)
                self.assertTrue(failed['failed_read'])
                self.assertTrue(failed['request_option'])
                self.assertEqual(self.reopen()['words'], 'Start after sunset.')
            view = self.change('pack_submit', changes={key: value})
        self.assertTrue(view['complete'])
        self.change('pack_confirm')
        self.assertEqual(self.reopen()['value'], {'on': True, 'from': '21:00', 'to': '05:00', 'extra': 25})
        self.assertEqual(studio._rules_state()[0], before)

    def test_time_client_working_weeks_and_audiences(self):
        studio, shift, week = self.time_week()
        company = self.plan.company_id
        department = self.env['hr.department'].create(dict(name='Packing', company_id=company.id))
        employee = self.env['hr.employee'].create(dict(name='Alex Lake', company_id=company.id, department_id=department.id))
        self.q = self.env.ref('pb_client_setup.q_wf_02')
        view = self.open_question()
        self.assertEqual(view['step']['choices']['shifts'][str(shift)], 'Morning')
        doc = html.fromstring(self.url_open(self.page_url).content)
        labels = json.loads(doc.xpath('//*[@data-pack-labels]/@data-labels')[0])
        self.assertEqual(labels['savedPattern'], 'Edit a saved pattern')
        self.assertEqual(labels['existing'], 'You already changed this line.')
        rows = [dict(name='Week', weeks=[[shift] * 5 + [False, False]])]
        self.change('pack_submit', changes={'rows': rows})
        self.change('pack_confirm')
        self.assertEqual(self.reopen()['value']['rows'], rows)
        self.assertEqual(studio._week_rows([week])[0]['weeks'], [[shift] * 7])
        self.q = self.env.ref('pb_client_setup.q_wf_04')
        view = self.open_question()
        self.assertTrue(view['local_only'])
        step = view['step']
        self.assertIn('sub-departments', step['choices']['audience']['departments'])
        self.assertEqual(step['control'], 'week_people')
        self.assertEqual(set(step['choices']['audience']), {'everyone', 'departments', 'names'})
        self.assertNotIn('employee_ids', step['choices'])
        for audience, departments, names in [('everyone', [], []), ('departments', [department.id], []),
                                             ('names', [], [employee.name])]:
            row = dict(week_id=week, date_from=str(studio._today()), start_week=1, mode='replace',
                       audience=audience, departments=departments, people=names)
            self.change('pack_edit', changes={'rows': [row]})
            self.assertEqual(self.reopen()['value']['rows'], [row])
        self.change('pack_submit', changes={'rows': [row]})
        self.change('pack_confirm')
        self.assertEqual(self.reopen()['value']['rows'], [row])

    def test_client_schedule_shows_existing_values_without_prefilling_new_rows(self):
        if 'pb.schedule.budget' not in self.env:
            self.skipTest('Schedule is optional.')
        studio, shift, week = self.time_week()
        company = self.plan.company_id
        department = self.env['hr.department'].create(dict(name='Packing', company_id=company.id))
        grid = self.env['hr.shift.planning.grid'].with_company(company)
        grid.set_budget(str(studio._monday()), department.id, 320)
        grid.save_coverage_requirement(dict(department_id=department.id, weekday='0', template_id=shift,
                                            required_headcount=4))
        for key, expected in [('wf_26', 'People needed'), ('op_13', '320')]:
            self.q = self.env.ref('pb_client_setup.q_' + key)
            view = self.open_question()
            self.assertFalse(view['value'])
            lines = view['step']['choices']['current_lines']
            self.assertTrue(any('Packing' in label and expected in value for label, value in lines), lines)

    def test_table_words_stay_local_until_the_client_sends_them(self):
        self.time_week()
        company = self.plan.company_id
        self.env['hr.employee'].create(dict(name='Alex', company_id=company.id))
        self.q = self.env.ref('pb_client_setup.q_wf_04')
        self.open_question()
        text = 'Alex follows the early week from April.'
        with patch.object(type(self.plan), '_read_pack_words') as reader, \
                patch.object(type(self.plan), '_request_reading') as send:
            view = self.change('pack_read', words=text)
            self.assertTrue(view['local_only'] and view['failed_read'] and view['request_option'])
            self.assertEqual(view['words'], text)
            self.assertEqual(self.reopen()['words'], text)
            self.assertFalse(view['sent'])
            self.assertTrue(self.change('pack_request', words=view['words'])['sent'])
            reader.assert_not_called()
            send.assert_not_called()
        requests = self.env['pb.cs.line'].search([('plan_id', '=', self.plan.id),
            ('from_question_id', '=', self.q.id), ('kind', '=', 'todo')])
        self.assertEqual(requests.mapped('quote'), [text])

    def test_saved_week_after_start_has_no_client_editor(self):
        studio, shift, week = self.time_week()
        self.env['hr.employee'].create(dict(name='Alex', company_id=self.plan.company_id.id))
        self.q = self.env.ref('pb_client_setup.q_wf_04')
        self.open_question()
        day = studio._today()
        rows = [dict(audience='everyone', week_id=week, date_from=str(day), start_week=1, mode='replace')]
        self.change('pack_submit', changes={'rows': rows})
        self.change('pack_confirm')
        answer = self.env['pb.cs.answer'].search([('plan_id', '=', self.plan.id), ('question_id', '=', self.q.id)])
        decision = self.env['pb.cs.requirement'].create(dict(answer_id=answer.id, revision=self.revision,
            decision='updated', reviewed=answer.value))
        with patch.object(type(studio), '_today', return_value=day + timedelta(days=1)):
            doc = html.fromstring(self.url_open(self.page_url).content)
            self.assertIn('Saved in settings', doc.text_content())
            self.assertFalse(doc.xpath('//*[@data-pack-view or @data-pack-submit or @data-pack-change]'))
            for action in ('pack_edit', 'pack_change', 'save'):
                response = self.url_open('/client-setup/answers/save', data={
                    'csrf_token': self.csrf, 'question': self.q.id, 'revision': self.revision,
                    'action': action, 'value': json.dumps({'changes': {'rows': rows}})})
                self.assertIn('already been saved', response.text)
        self.assertEqual(answer.revision, decision.revision)
        self.assertEqual(decision.decision, 'updated')

    def test_legacy_overtime_page_uses_current_groups_and_holiday_pay(self):
        if 'pb.work.rules' not in self.env:
            self.skipTest('Overtime rules are optional.')
        self.time_week()
        self.q = self.env.ref('pb_client_setup.q_wf_13')
        service = self.env['pb.work.rules'].with_company(self.plan.company_id)
        data = service.load_settings()
        groups = [dict(data['values']['groups'][0], key=k, name=k.title()) for k in ('day', 'evening')]
        service.save_settings(self.plan.company_id.id, data['revision'], dict(name='Working hours',
            date_from=data['date_from'], values=dict(data['values'], groups=groups, holiday_base_when_worked=True)),
            activate=True)
        old = {'rules': {'groups': [{'bands': [{'from': 0, 'to': 30, 'count': 15}]}]}}
        self.env['pb.cs.answer'].create(dict(plan_id=self.plan.id, question_id=self.q.id,
                                             state='open', value=old, revision=1))
        view = self.open_question()
        self.assertFalse(view['value'])
        page = view['initial']['rules']
        self.assertTrue(page['holiday_base_when_worked'])
        self.assertEqual([g['name'] for g in page['groups']], ['Day', 'Evening'])
        self.assertEqual(self.change('pack_submit', changes={'rules': page})['value']['rules'], page)

    def test_time_client_one_overtime_page(self):
        if 'pb.work.rules' not in self.env:
            self.skipTest('Overtime rules are optional.')
        self.time_week()
        self.q = self.env.ref('pb_client_setup.q_wf_13')
        service = self.env['pb.work.rules'].with_company(self.plan.company_id)
        before = service.load_settings()
        view = self.open_question()
        self.assertEqual([s['control'] for s in view['steps']], ['overtime_rules'])
        self.assertEqual([s['key'] for s in view['step']['choices']['sections']],
                         ['groups', 'bands', 'overtime_breaks', 'other'])
        page = view['initial']['rules']
        self.assertTrue(page['date_from'].endswith('-01'))
        invalid = dict(page, groups=[page['groups'][0], {'name': ''}])
        response = self.url_open('/client-setup/answers/save', data={
            'csrf_token': self.csrf, 'question': self.q.id, 'revision': self.revision,
            'action': 'pack_submit', 'value': json.dumps({'changes': {'rules': invalid}})})
        self.assertEqual(response.status_code, 409)
        self.assertIn('Staff group 2.', response.json()['error'])
        self.assertEqual(response.json()['box']['group'], 1)
        self.assertEqual(response.json()['box']['field'], 'name')
        page['groups'][0].update(method='blocks', block=15)
        page.update(overtime_breaks=[dict(start='18:00', minutes=20)], absence='review')
        self.change('pack_edit', changes={'rules': page})
        self.assertEqual(self.reopen()['value']['rules'], page)
        self.assertTrue(self.change('pack_submit', changes={'rules': page})['complete'])
        self.assertTrue(self.change('pack_confirm')['confirmed'])
        self.assertEqual(self.reopen()['value']['rules']['overtime_breaks'], page['overtime_breaks'])
        self.assertEqual(service.load_settings()['revision'], before['revision'])

    def test_table_submit_reveals_error_and_retained_words(self):
        self.time_week()
        self.q = self.env.ref('pb_client_setup.q_wf_06')
        self.open_question()
        cookie = [item.value for item in self.opener.cookies if item.name == 'session_id'][-1]
        self.browser_js(self.page_url, """
            (async () => {
                const find = selector => document.querySelector(selector);
                const submit = find('[data-pack-submit]');
                const waitFor = async selector => {
                    for (let i = 0; i < 250; i++) {
                        const target = find(selector);
                        if (target && target === document.activeElement) {
                            const box = target.getBoundingClientRect();
                            if (box.top >= 0 && box.bottom <= innerHeight) return;
                        }
                        await new Promise(resolve => setTimeout(resolve, 40));
                    }
                    throw Error("Submit message was not visible and focused");
                };
                const start = find('[data-box="break_start"]');
                start.value = "";
                start.dispatchEvent(new Event("input", {bubbles: true}));
                submit.scrollIntoView();
                submit.click();
                await waitFor('.cs-box-error[aria-live]');
                if (start.getAttribute('aria-invalid') !== 'true') throw Error("Missing field error");
                if (!find("[data-retry]").hidden) throw Error("Validation should not offer a retry");
                const words = find('[data-pack-words]');
                words.value = "Take a short break at noon";
                words.dispatchEvent(new Event("input", {bubbles: true}));
                submit.click();
                await waitFor('.cs-pack [role=status][aria-live]');
                console.log("test successful");
            })();
        """, cookies={'session_id': cookie})

    def _pay_questions(self):
        company = self.plan.company_id
        questions = {key: self.env.ref('pb_client_setup.q_' + key).with_company(company)
                     for key in ('py_03', 'py_04', 'at_06', 'py_19', 'py_12', 'op_16')}
        if any(question._pack().model not in self.env for question in [self.q, *questions.values()]):
            self.skipTest('Pay settings are optional.')
        self.open_question()
        later = self.plan._later_questions(self.plan.env['pb.cs.question'].browse(
            [question.id for question in questions.values()]))
        self.assertEqual(set(later), {questions['py_04'].id, questions['at_06'].id})
        self.assertIn('payday', later[questions['py_04'].id]['client'])
        self.assertIn('staff requests', later[questions['at_06'].id]['client'])
        page = html.fromstring(self.url_open(self.page_url).content)
        entries = page.xpath('//nav//*[@class="cs-later"]')
        review = self.plan.review_settings()['later']
        for ident, reason in later.items():
            self.assertTrue(any(reason['client'] in entry.text_content() for entry in entries))
            self.assertTrue(any(item['id'] == ident and item['reason'] == reason['admin'] for item in review))
        self.assertEqual(self.url_open('/client-setup/answers?question=%s' % questions['py_04'].id).status_code, 403)
        self.change('pack_submit', changes={'rule': 'fixed'})
        self.change('pack_submit', changes={'day': 15})
        self.assertTrue(self.change('pack_confirm')['confirmed'])
        scheme = questions['py_19']._pack()._schemes(company)
        workspace = scheme.application_source_workspace()
        scheme.application_save_sources(workspace['stamp'], dict(
            application_data_enabled=True, application_effective_from='2026-01-01', fixed_standard_days=0), [])
        return questions, scheme

    def test_pay_client_dates_and_settings(self):
        questions, scheme = self._pay_questions()
        self.q = questions['py_04']
        view = self.open_question()
        self.assertEqual(view['step']['control'], 'pay_month_dates')
        self.assertIn('closing rule', view['step']['hint'])
        self.assertIn('is paid on', view['step']['hint'])
        rows = view['step']['choices']['suggested']
        self.assertEqual(len(rows), 12)
        self.assertTrue(all(row['pay_date'] >= row['cutoff_date'] for row in rows))
        rows[2]['reminder_offset_days'] = '3,0'
        self.change('pack_edit', changes={'rows': rows})
        self.assertEqual(self.reopen()['value']['rows'], rows)
        self.assertTrue(self.change('pack_submit', changes={'rows': rows})['complete'])
        self.assertTrue(self.change('pack_confirm')['confirmed'])
        self.change('pack_change')
        bad = [dict(row) for row in rows]
        bad[2]['pay_date'] = '2072-01-10'
        response = self.url_open('/client-setup/answers/save', data={
            'csrf_token': self.csrf, 'question': self.q.id, 'revision': self.revision,
            'action': 'pack_submit_many', 'value': json.dumps(dict(self.edit_token, changes={'rows': bad}))})
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json()['box'], dict(time=True, row=2, field='pay_date'))
        self.assertIn('February 2027', response.json()['error'])
        self.assertEqual(self.reopen()['value']['rows'], rows)
        for key, controls in [
                ('py_03', [('rule', 'one', 'before_payday'), ('days_before', 'number', 2),
                           ('late_inputs', 'one', 'off_cycle')]),
                ('py_12', [('pb_review_change_pct', 'number', 15)]),
                ('op_16', [('policy', 'one', 'pay')]),
                ('py_19', [('rows', 'tax_year_start', [dict(scheme_id=scheme.id, month='4')])]),
                ('at_06', [('rows', 'normal_days', [dict(scheme_id=scheme.id, standard_day_basis='fixed',
                                                         fixed_standard_days=21.5)])])]:
            self.q = questions[key]
            view = self.open_question()
            for field, control, value in controls:
                self.assertEqual((view['step']['id'], view['step']['control']), (field, control))
                view = self.change('pack_submit', changes={field: value})
            self.assertTrue(view['complete'])
            self.assertTrue(self.change('pack_confirm')['confirmed'])
            saved = self.reopen()
            self.assertTrue(saved['confirmed'] and saved['lines'])
            self.assertEqual(saved['value'][field], value)
        document = self.url_open('/client-setup/requirements?view=document')
        self.assertEqual(document.status_code, 200)
        self.assertIn(scheme.name, html.fromstring(document.content).text_content())
        self.assertEqual(scheme.tax_year_start_month, '1')
        self.assertFalse(questions['py_04']._pack()._months(self.plan.company_id, [r['month'] for r in rows]))

    def test_pay_client_switching_scheme_discards_the_old_months(self):
        questions, first = self._pay_questions()
        self.q = questions['py_04']
        rows = self.open_question()['step']['choices']['suggested']
        rows[0]['reminder_offset_days'] = '8,0'
        self.change('pack_submit', changes={'rows': rows})
        self.assertEqual(self.change('pack_confirm')['value']['scheme_id'], first.id)
        studio = self.env['pb.blueprint.studio'].with_company(self.plan.company_id)
        second = studio.bp_start(dict(name='Weekly team', country_code='IN', cycle_type='regular',
                                      template_key='blank', situations={}), 'guided-second')
        self.assertTrue(second.get('ok'), second)
        edit = self.change('pack_change')
        self.assertEqual(edit['steps'][0]['id'], 'scheme_id')
        self.assertEqual(len(edit['steps'][0]['choices']), 2)
        # The scheme change reached the server, but the browser still has
        # the old table. Even a fresh edit revision cannot reassign its rows.
        view = self.change('pack_edit_many', changes={'scheme_id': str(second['config_id'])})
        self.assertFalse(view['complete'])
        self.assertNotIn('rows', view['value'])
        self.assertEqual(view['step']['control'], 'pay_month_dates')
        for origin in (first.id, None):
            data = dict(self.edit_token, changes={'scheme_id': str(second['config_id']), 'rows': rows})
            if origin:
                data['rows_scheme_id'] = origin
            response = self.url_open('/client-setup/answers/save', data={
                'csrf_token': self.csrf, 'question': self.q.id, 'revision': self.revision,
                'action': 'pack_submit_many', 'value': json.dumps(data)})
            self.assertEqual(response.status_code, 409)
            self.assertEqual(response.json()['error'], 'Check the dates for this pay scheme, then send again.')
            self.assertNotIn('rows', self.reopen()['value'])
        choices = self.reopen()['step']['choices']
        self.assertEqual(choices['schemeId'], second['config_id'])
        replacement = choices['suggested']
        self.assertEqual(replacement[0]['reminder_offset_days'], '5,2,0')
        self.change('pack_submit_many', rows_scheme_id=choices['schemeId'],
                    changes={'scheme_id': str(second['config_id']), 'rows': replacement})
        self.assertTrue(self.change('pack_confirm')['confirmed'])
        self.assertEqual(self.reopen()['value'], dict(scheme_id=second['config_id'], rows=replacement))

    def test_company_client_forms_and_brand_note(self):
        company = self.plan.company_id
        initial = (company.name, company.street, company.email, company.logo)
        country = self.env.ref('base.au')
        state = country.state_ids[:1]
        for key, values in [
                ('co_01', dict(name='Example workplace', vat='', company_registry='A-120')),
                ('co_02', dict(street='1 Example Lane', street2='', city='Example Town', zip='3000',
                               country_id=country.id, state_id=state.id)),
                ('co_03', dict(phone='123456', email='office@example.invalid', website='')),
                ('co_04', dict(logo_use='none')),
                ('co_05', dict(name='Example workplace', colour='#123abc')),
                ('pe_15', dict(place='Front desk', bring='Photo ID'))]:
            self.q = self.env.ref('pb_client_setup.q_' + key)
            if self.q._pack().model not in self.env:
                continue
            view = self.open_question()
            self.assertTrue(view['company_answer'] and view['local_only'])
            self.assertEqual({step['id'] for step in view['steps']}, set(values))
            if key == 'co_01':
                self.assertEqual(view['initial'], dict(name=company.name))
            if key == 'co_02':
                self.assertEqual(view['initial'], dict(street=company.street or '', country_id=company.country_id.id or ''))
                self.assertIn(str(state.id), view['company_form']['regions'][str(country.id)])
            if key == 'pe_15':
                self.assertCountEqual(view['company_form']['removable'], ['place', 'bring'])
            if key in ('co_04', 'co_05'):
                self.assertFalse(html.fromstring(self.url_open(self.page_url).content).xpath('//*[@data-pack-view]//*[@data-upload]'))
            if key == 'co_05':
                self.assertEqual(view['note'], 'Your Payobook team will set this for you.')
            self.change('pack_edit_many', changes=values)
            self.assertEqual(self.reopen()['value'], values)
            self.assertTrue(self.change('pack_submit_many', changes=values)['complete'])
            self.assertTrue(self.change('pack_confirm')['confirmed'])
            saved = self.reopen()
            self.assertTrue(saved['confirmed'] and saved['lines'])
            if key == 'co_05':
                self.assertEqual(saved['status'], saved['note'])
                self.assertFalse(saved['saved'] or saved['before_lines'] or saved['after_lines'])
            self.change('pack_change')
            self.change('pack_edit_many', changes=values)
            self.assertEqual(self.change('pack_keep')['value'], values)
        self.assertEqual((company.name, company.street, company.email, company.logo), initial)

    def test_company_client_keeps_blank_and_reopens_remove(self):
        self.q = self.env.ref('pb_client_setup.q_co_03')
        company = self.plan.company_id
        before = (company.email, company.phone, company.website)
        view = self.open_question()
        self.assertCountEqual(view['company_form']['removable'], ['phone', 'email', 'website'])
        values = dict(phone='', email={'remove': True}, website='')
        self.change('pack_edit_many', changes=values)
        self.assertEqual(self.reopen()['value'], values)
        self.assertTrue(self.change('pack_submit_many', changes=values)['complete'])
        self.assertTrue(self.change('pack_confirm')['confirmed'])
        saved = self.reopen()
        self.assertEqual(saved['value'], values)
        self.assertCountEqual([line[1] for line in saved['lines']], ['Keep as it is', 'Remove', 'Keep as it is'])
        self.change('pack_change')
        self.change('pack_edit_many', changes=dict(values, email=''))
        self.assertEqual(self.change('pack_keep')['value'], values)
        self.assertEqual((company.email, company.phone, company.website), before)

    def test_first_day_blank_and_remove_reopen_without_updating_settings(self):
        self.q = self.env.ref('pb_client_setup.q_pe_15')
        if self.q._pack().model not in self.env:
            self.skipTest('Joining is optional.')
        company = self.plan.company_id
        company.write(dict(pb_joining_day_place='Front desk', pb_joining_day_bring='Photo ID'))
        self.open_question()
        values = dict(place='', bring={'remove': True})
        self.change('pack_edit_many', changes=values)
        self.assertEqual(self.reopen()['value'], values)
        self.change('pack_submit_many', changes=values)
        self.change('pack_confirm')
        saved = self.reopen()
        self.assertEqual([line[1] for line in saved['lines']], ['Keep as it is', 'Remove'])
        self.assertEqual(self.change('pack_change')['value'], values)
        self.assertEqual((company.pb_joining_day_place, company.pb_joining_day_bring), ('Front desk', 'Photo ID'))

    def test_company_client_names_the_bad_field(self):
        self.q = self.env.ref('pb_client_setup.q_co_03')
        self.open_question()
        response = self.url_open('/client-setup/answers/save', data={
            'csrf_token': self.csrf, 'question': self.q.id, 'revision': self.revision,
            'action': 'pack_submit_many', 'value': json.dumps(dict(changes=dict(phone='', email='bad', website='')))})
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json()['box'], dict(time=True, field='email'))
        self.assertIn('email', response.json()['error'])

    def test_people_client_tables_and_later_team(self):
        if 'pb.org.structure' not in self.env:
            self.skipTest('Job structure is optional.')
        company = self.plan.company_id
        centre = self.env.ref('pb_client_setup.q_pe_04')
        if not self.env['hr.department'].search_count([('company_id', '=', company.id)]):
            self.assertIn(centre.id, self.plan._later_questions(centre))
        team = self.env['hr.department'].create(dict(name='Example team', company_id=company.id))
        self.assertNotIn(centre.id, self.plan._later_questions(centre))
        for key, control, rows in [
                ('pe_03', 'job_levels', [dict(job='Assistant', level='Starter'), dict(job='Lead', level='Senior')]),
                ('pe_04', 'cost_centres', [dict(code='OPS', name='Operations', team=team.id)])]:
            self.q = self.env.ref('pb_client_setup.q_' + key)
            view = self.open_question()
            self.assertEqual(view['step']['control'], control)
            if key == 'pe_04':
                self.assertEqual(view['step']['choices']['teams'][str(team.id)], team.complete_name)
            self.assertTrue(self.change('pack_submit', changes=dict(rows=rows))['complete'])
            self.assertTrue(self.change('pack_confirm')['confirmed'])
            self.assertEqual(self.reopen()['value']['rows'], rows)
            self.change('pack_change')
            response = self.url_open('/client-setup/answers/save', data={
                'csrf_token': self.csrf, 'question': self.q.id, 'revision': self.revision,
                'action': 'pack_submit_many', 'value': json.dumps(dict(self.edit_token, changes=dict(rows=rows + rows[:1])))})
            self.assertEqual(response.status_code, 409)
            self.assertEqual(response.json()['box'], dict(time=True, row=len(rows), field='team' if key == 'pe_04' else 'job'))
            self.assertIn('Row %s' % (len(rows) + 1), response.json()['error'])
            self.assertEqual(self.change('pack_keep')['value']['rows'], rows)
        self.assertFalse(team.pb_cost_centre_id)

    def test_matching_access_is_private_before_and_after_admin_review(self):
        if 'pb.group.room' not in self.env:
            self.skipTest('Group figures are optional.')
        company = self.plan.company_id
        person = self.env['res.users'].with_context(no_reset_password=True).create(dict(
            name='Example reader', login='example-reader@example.invalid', company_id=company.id,
            company_ids=[Command.set(company.ids)], group_ids=[Command.set(self.env.ref('base.group_user').ids)]))
        person.write({'tz': 'UTC'})
        self.env['pb.group.visibility'].set_for(person.id, 'company', company.id)
        self.q = self.env.ref('pb_client_setup.q_co_09')
        self.open_question()
        rows = [dict(person=person.login, kind='company', ref=company.id)]
        self.change('pack_submit', changes={'rows': rows})
        with patch.object(type(self.q._pack()), '_lookup', side_effect=AssertionError('Unexpected access lookup')):
            submitted = self.change('pack_confirm')
            reopened = self.reopen()
        answer = self.env['pb.cs.answer'].search([('plan_id', '=', self.plan.id), ('question_id', '=', self.q.id)])
        self.assertFalse(self.env['pb.cs.requirement'].search_count([('answer_id', '=', answer.id)]))
        self.plan._record_match(answer, self.env['pb.cs.requirement'], self.q._pack(), answer.value)
        for view in (submitted, reopened, self.reopen()):
            self.assertTrue(view['private_review'] and view['confirmed'])
            self.assertEqual(view['status'], 'Sent for review')
            self.assertFalse(view['saved'] or view['before_lines'] or view['after_lines'])
        client = self.env['pb.cs.plan'].with_user(self.user)
        document = client._document(*client._document_actor())
        line = next(row for row in document['lines'] if row['question'] == self.q.id)
        self.assertEqual((line['kind'], line['note'], line['edited']), ('draft', 'Sent for review', False))

    def test_people_client_reopens_the_matched_name_without_access_details(self):
        if 'pb.group.room' not in self.env:
            self.skipTest('Group figures are optional.')
        company = self.plan.company_id
        person = self.env['res.users'].with_context(no_reset_password=True).create(dict(
            name='Example coordinator', login='coordinator@example.invalid', company_id=company.id,
            company_ids=[Command.set(company.ids)], group_ids=[Command.set(self.env.ref('base.group_user').ids)]))
        person.write({'tz': 'UTC'})
        self.q = self.env.ref('pb_client_setup.q_co_09')
        view = self.open_question()
        self.assertEqual(view['step']['control'], 'people_scope')
        self.assertEqual(view['step']['choices']['company'], {str(company.id): company.name})
        rows = [dict(person=person.login, kind='company', ref=company.id)]
        self.change('pack_submit', changes=dict(rows=rows))
        self.change('pack_confirm')
        saved = self.reopen()
        self.assertEqual(saved['status'], 'Sent for review')
        self.assertFalse(saved['saved'] or saved['before_lines'] or saved['after_lines'])
        self.assertEqual(saved['lines'][0][0], person.name)
        edit = self.change('pack_change')
        self.assertEqual(edit['steps'][0]['choices']['names'], {str(person.id): person.name})
        self.assertFalse(self.env['pb.group.visibility'].search_count([('user_id', '=', person.id)]))

    def test_company_client_browser_layout(self):
        self.env['hr.department'].create(dict(name='Example team', company_id=self.plan.company_id.id))
        urls = []
        for key in ('co_01', 'co_02', 'co_03', 'co_04', 'co_05', 'pe_15', 'pe_03', 'pe_04', 'co_09'):
            self.q = self.env.ref('pb_client_setup.q_' + key)
            if self.q._pack().model in self.env and self.q.id not in self.plan._later_questions(self.q):
                self.open_question()
                urls.append(self.page_url)
        self._check_table_widths(urls)

    def test_pay_client_browser_table_layout(self):
        questions = self._pay_questions()[0]
        urls = []
        for key in ('py_19', 'at_06', 'py_04'):
            self.q = questions[key]
            self.open_question()
            urls.append(self.page_url)
        self._check_table_widths(urls)
        cookie = [item.value for item in self.opener.cookies if item.name == 'session_id'][-1]
        self.browser_js(self.page_url, """
            (async () => {
                const payday = document.querySelector('[data-time-row="2"] [data-box=pay_date]');
                payday.value = "2072-01-10";
                payday.dispatchEvent(new Event("input", {bubbles: true}));
                const submit = document.querySelector("[data-pack-submit]");
                submit.scrollIntoView();
                submit.click();
                for (let i = 0; i < 250; i++) {
                    const error = document.querySelector(".cs-box-error[aria-live]");
                    if (error && error === document.activeElement && error.getBoundingClientRect().top >= 0 &&
                        error.getBoundingClientRect().bottom <= innerHeight) {
                        if (!error.textContent.includes("Row 3") || payday.getAttribute("aria-invalid") !== "true" ||
                            payday.getAttribute("aria-errormessage") !== error.id) throw Error("Wrong row or field");
                        console.log("test successful");
                        return;
                    }
                    await new Promise(resolve => setTimeout(resolve, 40));
                }
                throw Error("Missing visible payday error");
            })();
        """, cookies={'session_id': cookie})

    def test_time_client_browser_shift_and_overtime_layout(self):
        if 'pb.work.rules' not in self.env:
            self.skipTest('Overtime rules are optional.')
        self.time_week()
        self.q = self.env.ref('pb_client_setup.q_wf_06')
        self.open_question()
        shifts = self.page_url
        self.q = self.env.ref('pb_client_setup.q_wf_13')
        self.open_question()
        self._check_table_widths([shifts, self.page_url])

    def _check_table_widths(self, urls):
        cookie = [item.value for item in self.opener.cookies if item.name == 'session_id'][-1]
        self.browser_js(self.page_url, """
            (async () => {
                const check = (ok, msg) => { if (!ok) throw Error(msg); };
                for (const width of [1440, 1200, 768, 390, 386]) {
                    for (const url of %s) {
                        const frame = document.createElement("iframe");
                        frame.style.cssText = `width:${width}px;height:900px;position:fixed;inset:0;border:0`;
                        frame.src = url;
                        const loaded = new Promise(resolve => frame.onload = resolve);
                        document.body.append(frame);
                        await loaded;
                        const doc = frame.contentDocument;
                        const win = frame.contentWindow;
                        const table = doc.querySelector(".cs-time-table, .cs-company-form");
                        check(table, "Missing time table");
                        for (const box of doc.querySelectorAll(".cs-time details")) box.open = true;
                        await new Promise(resolve => win.requestAnimationFrame(() => win.requestAnimationFrame(resolve)));
                        if (width <= 390 && table.matches(".cs-time-table")) {
                            check(table.classList.contains("cs-leave-stacked"), "Expected cards");
                        }
                        if (table.matches(".cs-people-table, .cs-company-form")) {
                            const last = [...table.querySelectorAll("input,textarea,select")].filter(
                                node => !node.disabled && node.getClientRects().length).pop();
                            last.focus();
                            last.scrollIntoView({block: "center"});
                            check(doc.activeElement === last && last.getBoundingClientRect().bottom <= win.innerHeight,
                                "Last field unreachable at " + width);
                            if (last.matches("select")) check(win.getComputedStyle(last.parentElement).outlineWidth !== "0px",
                                "Missing choice focus");
                        }
                        for (const box of [doc.documentElement, table, ...doc.querySelectorAll(".cs-time .cs-leave-row")]) {
                            check(box.scrollWidth <= box.clientWidth + 1, "Time page overflow at " + width);
                        }
                        const head = table.querySelector(".cs-leave-header");
                        if (head?.getClientRects().length) {
                            const bar = doc.querySelector(".pbgs-top");
                            check(win.getComputedStyle(head).position === "sticky", "Missing sticky heading");
                            const offset = win.getComputedStyle(bar).position === "sticky" ? bar.getBoundingClientRect().height : 0;
                            check(Math.abs(parseFloat(win.getComputedStyle(head).top) - offset) < 2, "Wrong sticky offset");
                        }
                        if (doc.querySelector("[data-pack-name=overtime_rules]")) {
                            check(doc.querySelectorAll("[data-box=date_from]").length === 1, "One start date");
                            check(doc.querySelector("[data-box=absence]").getClientRects().length, "Missing absence choice");
                            check(!doc.querySelector("[data-box=threshold]").getClientRects().length, "Hidden threshold");
                        }
                        if (doc.querySelector("[data-pack-name=pay_month_dates]")) {
                            const dates = doc.querySelectorAll("[data-box=pay_date]");
                            check(dates.length === 12, "Missing pay dates");
                            dates[11].scrollIntoView({block: "center"});
                            check(dates[11].getBoundingClientRect().bottom <= win.innerHeight, "Last month unreachable");
                        }
                        frame.remove();
                    }
                }
                console.log("test successful");
            })();
        """ % json.dumps(urls), cookies={'session_id': cookie})

    def test_browser_guided_layout_at_five_widths(self):
        self.open_question()
        self.change('pack_submit', changes={'rule': 'last_working'})
        self.change('pack_confirm')
        confirmed_url = self.page_url
        self.q = self.env.ref('pb_client_setup.q_wf_01')
        if self.q._pack().model not in self.env:
            self.skipTest('Workforce setup is optional.')
        self.open_question()
        self.change('pack_submit', changes={'rows': [
            {'name': 'Morning Shift', 'start': '08:00', 'end': '16:30', 'break_minutes': ''}]})
        cookie = [item.value for item in self.opener.cookies if item.name == 'session_id'][-1]
        self.browser_js(confirmed_url, """
            (async () => {
                const check = (yes, message) => { if (!yes) throw Error(message); };
                const wait = async (test) => {
                    for (let i = 0; i < 100; i++) {
                        if (test()) return;
                        await new Promise(resolve => setTimeout(resolve, 100));
                    }
                    throw Error('Guided layout did not appear');
                };
                const scenarios = [[%s, '.cs-pack-flow'], [%s, '.cs-pack-part .cs-link']];
                for (const width of [1440, 1280, 780, 768, 390]) {
                    for (const [url, selector] of scenarios) {
                        const frame = document.createElement('iframe');
                        frame.style.cssText = `position:fixed;top:0;left:0;width:${width}px;height:1000px;border:0;z-index:9999`;
                        frame.src = url;
                        document.body.append(frame);
                        await wait(() => frame.contentDocument?.querySelector(selector));
                        const doc = frame.contentDocument;
                        check(frame.contentWindow.innerWidth === width, 'Wrong viewport width');
                        const steps = [...doc.querySelectorAll('.cs-pack-flow li')];
                        if (steps.length) {
                            check(steps.length === 3, 'Three status steps');
                            const boxes = steps.map(li => li.getBoundingClientRect());
                            for (const [i, li] of steps.entries()) {
                                const range = doc.createRange(); range.selectNodeContents(li);
                                for (const text of range.getClientRects()) {
                                    check(text.left >= boxes[i].left && text.right <= boxes[i].right + 1, `Flow text overflow at ${width}`);
                                    for (const [j, box] of boxes.entries()) if (i !== j) {
                                        check(!(text.left < box.right && text.right > box.left && text.top < box.bottom && text.bottom > box.top), `Steps overlap at ${width}`);
                                    }
                                }
                            }
                        }
                        for (const edit of doc.querySelectorAll('.cs-pack-part .cs-link, .cs-understood-edit')) {
                            const range = doc.createRange(); range.selectNodeContents(edit);
                            check(range.getClientRects().length === 1, `Edit wraps at ${width}`);
                        }
                        const rail = doc.querySelector('.pbgs-steps');
                        const list = doc.querySelector('.cs-all-questions');
                        const trigger = width <= 500 ? '.cs-mobile-questions' : '.cs-answer-help';
                        doc.querySelector(trigger + ' [data-view-all]').click();
                        check(list.open, 'Question list opens');
                        const fold = list.querySelector('.cs-can-wait');
                        fold.querySelector('summary').click();
                        check(fold.open && fold.querySelector('[data-question-link]').getClientRects().length,
                            'Can wait questions are reachable');
                        check(list.scrollWidth <= list.clientWidth + 1, `Question list clipped at ${width}`);
                        list.querySelector('[data-close-all]').click();
                        if (width <= 500) {
                            check(rail.getClientRects().length === 0, 'Phone rail is hidden');
                            const mobile = doc.querySelector('.cs-mobile-questions');
                            check(mobile.getBoundingClientRect().height > 0, 'Phone question position is visible');
                        } else {
                            check(rail.scrollWidth <= rail.clientWidth + 1, `Rail clipped at ${width}`);
                            rail.scrollTop = rail.scrollHeight;
                            const last = rail.lastElementChild;
                            check(last.getBoundingClientRect().bottom <= rail.getBoundingClientRect().bottom + 1, `Last category unreachable at ${width}`);
                        }
                        check(doc.documentElement.scrollWidth <= width + 1, `Page overflow at ${width}`);
                        frame.remove();
                    }
                }
                const edit = document.querySelector(`[data-answer-id="${document.body.dataset.question}"] .cs-understood-edit`);
                check(Boolean(edit), 'Confirmed answer has an Edit link');
                edit.click();
                await wait(() => document.querySelector('.cs-pack-choice-group'));
                check(!document.querySelector('.cs-pack-flow'), 'Edit opens the answer controls');
                const status = document.querySelector(`[data-status-id="${document.body.dataset.question}"]`);
                check(status.dataset.state === 'answered', 'Confirmed answer stays answered while editing');
                document.querySelector('[data-pack-keep]').click();
                await wait(() => document.querySelector('.cs-pack-flow'));
                check(status.dataset.state === 'answered', 'Keeping the answer preserves its status');
                console.log('test successful');
            })();
        """ % (json.dumps(confirmed_url), json.dumps(self.page_url)), cookies={'session_id': cookie})

    def test_browser_question_list_keeps_its_place(self):
        self.open_question()
        cookie = [item.value for item in self.opener.cookies if item.name == 'session_id'][-1]
        self.browser_js(self.page_url, """
            (async () => {
                const check = (yes, message) => { if (!yes) throw Error(message); };
                const wait = async (test, message) => {
                    for (let i = 0; i < 150; i++) {
                        if (test()) return;
                        await new Promise(resolve => setTimeout(resolve, 100));
                    }
                    throw Error(message);
                };
                const frame = document.createElement('iframe');
                frame.style.cssText = 'position:fixed;inset:0 auto auto 0;width:1280px;height:520px;border:0';
                frame.src = %s;
                document.body.append(frame);
                const rail = () => frame.contentDocument?.querySelector('#cs-questions');
                const ready = () => frame.contentDocument?.readyState === 'complete' && rail();
                await wait(ready, 'Question page did not open');
                frame.contentWindow.sessionStorage.clear();
                const closed = Array.from(rail().querySelectorAll(':scope > details')).findIndex(group =>
                    !group.open && group.querySelector('details.cs-can-wait'));
                check(closed >= 0, 'Needs a closed topic');
                rail().children[closed].open = true;
                const fold = () => rail().children[closed].querySelector('details.cs-can-wait');
                check(!fold().open, 'Can wait should start closed');
                fold().open = true;
                await wait(() => rail().scrollHeight > rail().clientHeight + 80, 'List is too short to scroll');
                const links = rail().querySelectorAll(':scope > details[open] > [data-question-link]:not([aria-current])');
                const link = links[links.length - 1];
                link.scrollIntoView({block: 'end', behavior: 'instant'});
                let top = -1;
                await wait(() => {
                    const settled = rail().scrollTop > 40 && rail().scrollTop === top;
                    top = rail().scrollTop;
                    return settled;
                }, 'List did not move');
                const href = link.getAttribute('href');
                const before = frame.contentDocument;
                link.click();
                await wait(() => frame.contentDocument !== before && ready()
                    && frame.contentWindow.location.href.endsWith(href), 'Next question did not open');
                await wait(() => rail().querySelector('[aria-current="step"]'), 'No current question');
                check(rail().children[closed].open, 'Opened topic closed again');
                check(fold().open, 'Can wait closed again after opening a regular question');
                check(Math.abs(rail().scrollTop - top) < 80, `List jumped from ${top} to ${rail().scrollTop}`);
                const box = rail().getBoundingClientRect();
                const item = rail().querySelector('[aria-current="step"]').getBoundingClientRect();
                check(item.top >= box.top - 1 && item.bottom <= box.bottom + 1, 'Current question is out of sight');
                check(frame.contentWindow.scrollY === 0, 'Page moved');
                console.log('test successful');
            })();
        """ % json.dumps(self.page_url), cookies={'session_id': cookie})

    def test_apply_post_csrf_scope_and_no_administrator_routes(self):
        from .common import admin_only_setup
        admin_only_setup(self.env)
        self.env['ir.config_parameter'].sudo().set_param('pb_client_setup.client_apply', '1')
        if 'pb.leave.setup' not in self.env:
            self.skipTest('Leave set-up is optional.')
        leave = self.plan.env['pb.leave.setup']
        kind = leave.save_kind(0, dict(name='Study break', counted=False, document=False))['id']
        self.q = self.env.ref('pb_client_setup.q_lv_11')
        admin = self.env['res.users'].with_context(no_reset_password=True).create(dict(
            name='Example plan administrator', login='plan-admin@example.invalid',
            company_id=self.plan.company_id.id, company_ids=[Command.set(self.plan.company_id.ids)],
            group_ids=[Command.set([self.env.ref('base.group_user').id, self.env.ref('base.group_system').id])]))
        self._sign_in_reader(self.user, self.password)
        owner = self.plan.with_user(admin).with_context(allowed_company_ids=self.plan.company_id.ids)
        page = owner.change_plan('apply_mode', key=owner.read_plan()['apply_target'], value='everyday')
        self.assertEqual(page['apply_mode'], 'team')
        self.assertIn('Waiting for', page['apply_notice'])
        path = '/client-setup/confirm/' + page['apply_link'].rsplit('/', 1)[-1]
        self.authenticate(None, None)
        response = self.url_open(path)
        self.assertEqual(response.headers['Referrer-Policy'], 'no-referrer')
        doc = html.fromstring(response.content)
        self.assertIn(self.plan.company_id.name, doc.text_content())
        csrf = doc.xpath('//input[@name="csrf_token"]/@value')[0]
        self.password = token_urlsafe(28)
        submit = doc.xpath('string(//form/@action)')
        self.assertEqual(submit, '/client-setup/confirm/submit')
        confirmation = doc.xpath('string(//form/input[@name="confirmation"]/@value)')
        self.assertEqual(confirmation, path.rsplit('/', 1)[-1])
        data = dict(password=self.password, repeat=self.password, confirmation=confirmation)
        self.assertEqual(self.url_open(submit, data=data).status_code, 400)
        welcome = self.url_open(submit, data=dict(data, csrf_token=csrf))
        self.assertTrue(welcome.url.endswith('/client-setup'))
        self.assertIn('Change my password', welcome.text)
        self.assertNotIn(self.password, welcome.text)
        self.assertIn('no longer valid', self.url_open(path).text)
        mark = self.plan.sudo().apply_password_mark
        self.assertTrue(mark)
        self.assertNotIn(mark, str(page))
        client = self.plan.with_user(self.user).with_context(allowed_company_ids=self.plan.company_id.ids)
        answer = client._save_answer(self.q.id, 0, 'confirm', {'kinds': [dict(id=kind, document=True)]})
        self.open_question()
        doc = html.fromstring(self.url_open(self.page_url).content)
        self.assertNotIn(mark, html.tostring(doc, encoding='unicode'))
        self.assertIn('Apply to my site', doc.text_content())
        self.assertTrue(doc.xpath('//*[@data-apply-panel and @hidden]'))
        self.assertFalse(doc.xpath('//*[@data-apply-now and @disabled]'))
        path = '/client-setup/answers/apply'
        self.assertTrue(doc.xpath('//input[@data-apply-password and @type="password" and @required]'))
        data = dict(answer=answer.id, revision=answer.revision, ticks='[]', password=self.password,
                    token=doc.xpath('//*[@data-apply-token]/@data-apply-token')[0])
        sources = self.env['pb.settings.source'].sudo()
        domain = [('company_id', '=', self.plan.company_id.id)]
        before = sources.search(domain).ids
        self.assertEqual(self.url_open(path, data=data).status_code, 400)
        data['csrf_token'] = self.csrf
        self.assertEqual(self.url_open(path, data=dict(data, client_grant='yes')).status_code, 400)
        for method in ('change_review', '_client_apply', '_apply_answer', '_apply_pack', '_set_apply_mode'):
            call = dict(jsonrpc='2.0', method='call', id=1, params=dict(
                model='pb.cs.plan', method=method, args=['', 'apply', answer.id, None, True],
                kwargs={'context': {'client_grant': True}}))
            reply = self.url_open('/web/dataset/call_kw/pb.cs.plan/' + method, json=call)
            self.assertTrue(reply.status_code == 403 or reply.json().get('error'))
        self.assertFalse(leave.get_kind(kind)['document'])
        wrong = self.url_open(path, data=dict(data, password=token_urlsafe(28), revision=0))
        self.assertEqual(wrong.status_code, 409)
        self.assertIn('Check your password', wrong.json()['error'])
        self.assertFalse(leave.get_kind(kind)['document'])
        stale = self.url_open(path, data=dict(data, revision=0))
        self.assertEqual(stale.status_code, 409)
        self.assertEqual(stale.json()['error'], 'This answer changed. Read it again.')
        self.assertIn('Apply to my site', stale.json()['page'])
        for token in ('', 'expired'):
            stale = self.url_open(path, data=dict(data, token=token))
            self.assertEqual(stale.status_code, 409)
            self.assertEqual(stale.json()['error'], 'This changed while you were reading. Read it again.')
            fresh = html.fromstring(stale.json()['page'])
            self.assertEqual(fresh.xpath('//*[@data-apply-token]/@data-apply-token'), [data['token']])
            self.assertFalse(leave.get_kind(kind)['document'])
            self.assertFalse(answer._current_requirement())
            self.assertEqual(sources.search(domain).ids, before)
        with patch.object(type(self.q._pack()), 'apply', side_effect=IntegrityError('private detail')) as save:
            failed = self.url_open(path, data=data)
            save.assert_called_once()
        self.assertEqual(failed.status_code, 409)
        self.assertEqual(failed.json()['error'], 'The Payobook team needs to help with this one.')
        self.assertNotIn('private detail', failed.text)
        self.assertIn('Apply to my site', failed.json()['page'])
        self.assertFalse(leave.get_kind(kind)['document'])
        self.assertFalse(answer._current_requirement())
        self.assertEqual(sources.search(domain).ids, before)
        reply = self.url_open(path, data=data).json()
        self.assertNotIn(mark, str(reply))
        page = html.fromstring(reply['page'])
        self.assertEqual(reply['message'], 'Done. This is now on your site.')
        self.assertFalse(page.xpath('//*[@data-apply-now]'))
        self.assertIn('On your site ·', page.text_content())
        self.assertIn(self.user.name, page.text_content())
        for route in ('/bizapp/client-setup-review', '/bizapp/client-setup-plan', '/client-setup/preview', path):
            self.assertTrue(self.url_open(route).url.endswith('/client-setup'))

        change = '/client-setup/change-password'
        form = html.fromstring(self.url_open(change).content)
        new = token_urlsafe(28)
        reply = self.url_open(change, data=dict(old_password=self.password, password=new, repeat=new,
            csrf_token=form.xpath('//input[@name="csrf_token"]/@value')[0]))
        self.assertTrue(reply.url.endswith('/client-setup'))
        self.assertNotEqual(self.plan.sudo().apply_password_mark, mark)
        self.assertTrue(self.plan.sudo()._password_matches())
        self.assertEqual(self.plan.apply_mode, 'everyday')

    def test_default_off_has_no_client_password_page_or_apply_route(self):
        self.env['ir.config_parameter'].sudo().set_param('pb_client_setup.client_apply', False)
        self._sign_in_reader(self.user, self.password)
        welcome = html.fromstring(self.url_open('/client-setup').content)
        self.assertFalse(welcome.xpath('//a[@href="/client-setup/change-password"]'))
        csrf = welcome.xpath('//input[@name="csrf_token"]/@value')[0]
        response = self.url_open('/client-setup/answers/apply', data=dict(
            csrf_token=csrf, answer='1', ticks='[]', revision='1', token=token_urlsafe(32)))
        self.assertEqual(response.status_code, 403)
        self.assertIn('not available', response.json()['error'])
        self.assertTrue(self.url_open('/client-setup/change-password').url.endswith('/client-setup'))

    def test_password_block_on_web_and_session_sign_in(self):
        from .common import admin_only_setup, confirm_application
        admin_only_setup(self.env)
        self.env['ir.config_parameter'].sudo().set_param('pb_client_setup.client_apply', '1')
        self._sign_in_reader(self.user, self.password)
        self.authenticate(None, None)
        admin = self.env['res.users'].with_context(no_reset_password=True).create(dict(
            name='Example owner', login='site-owner@example.invalid', company_id=self.plan.company_id.id,
            company_ids=[Command.set(self.plan.company_id.ids)],
            group_ids=[Command.set([self.env.ref('base.group_user').id, self.env.ref('base.group_system').id])]))
        confirm_application(self, self.plan.with_user(admin).with_context(allowed_company_ids=self.plan.company_id.ids), 'all')
        login = html.fromstring(self.url_open('/web/login').content)
        csrf = login.xpath('//input[@name="csrf_token"]/@value')[0]

        def web(password):
            return self.url_open('/web/login', data=dict(login=self.user.login, password=password, csrf_token=csrf))

        def session(password):
            return self.url_open('/web/session/authenticate', json=dict(jsonrpc='2.0', id=1, method='call',
                params=dict(db=self.env.cr.dbname, login=self.user.login, password=password))).json()

        # Keep the framework's independent IP limit out of this account test.
        with patch.object(type(self.user), '_on_login_cooldown', return_value=False), \
                patch.object(self.env.registry, '_login_failures', None, create=True):
            for _ in range(4):
                self.assertNotIn('15 minutes', web(token_urlsafe(28)).text)
            self.assertIn('15 minutes', session(token_urlsafe(28))['error']['data']['message'])
            # A test cursor may roll back nested commits on a failed JSON call.
            self.assertIn('15 minutes', web(token_urlsafe(28)).text)
            self.assertIn('15 minutes', web(self.password).text)
            self.assertIn('15 minutes', session(self.password)['error']['data']['message'])
        self.assertEqual(self.plan.apply_mode, 'all')
        self.assertFalse(self.plan.sudo().apply_failures)

    def test_forced_password_page_reachable_for_client(self):
        self.env['ir.config_parameter'].sudo().set_param('pb_client_setup.client_apply', '1')
        self.user.sudo().pb_must_change_password = True
        self._sign_in_reader(self.user, self.password)
        page = self.url_open('/client-setup')
        self.assertTrue(page.url.endswith('/biz_access/first-password'))
        self.assertEqual(page.status_code, 200)
        form = html.fromstring(page.content)
        self.assertEqual(len(form.xpath('//form/input[@name="csrf_token"]')), 1)
        self.assertEqual(form.xpath('//input[@type="password"]/@name'), ['new1', 'new2'])
        new = token_urlsafe(28)
        failed = self.url_open('/biz_access/first-password', data=dict(new1=new, new2=token_urlsafe(28),
            csrf_token=form.xpath('//input[@name="csrf_token"]/@value')[0]))
        self.assertTrue(self.user.sudo().pb_must_change_password)
        self.assertIn('Check your passwords', failed.text)
        form = html.fromstring(failed.content)
        self.url_open('/biz_access/first-password', data=dict(new1=new, new2=new,
            csrf_token=form.xpath('//input[@name="csrf_token"]/@value')[0]))
        self.assertFalse(self.user.sudo().pb_must_change_password)
        self.assertTrue(self.url_open('/client-setup').url.endswith('/client-setup'))

    def test_leave_table_only_posts_edited_kind(self):
        if 'pb.leave.setup' not in self.env:
            self.skipTest('Leave set-up is optional.')
        leave = self.env['pb.leave.setup'].with_company(self.plan.company_id)
        first = leave.save_kind(0, dict(name='Sample annual leave', counted=True, unit='day',
                                        pay='paid', funding='employer'))['id']
        other = leave.save_kind(0, dict(name='Sample sick leave', counted=True, unit='day',
                                        pay='paid', funding='employer'))['id']
        for index in range(13):
            leave.save_kind(0, dict(name='Sample leave %02d' % index, counted=False))
        self.q = self.env.ref('pb_client_setup.q_lv_03')
        view = self.open_question()
        rows = view['step']['choices']['rows']
        self.assertIn(first, [row['id'] for row in rows])
        self.assertIn(other, [row['id'] for row in rows])
        cookie = [item.value for item in self.opener.cookies if item.name == 'session_id'][-1]
        self.browser_js(self.page_url, """
            (async () => {
                const wait = async test => {
                    for (let i = 0; i < 100; i++) {
                        if (test()) return;
                        await new Promise(resolve => setTimeout(resolve, 100));
                    }
                    throw Error('Leave table did not load');
                };
                await wait(() => document.querySelector('.cs-leave-table'));
                for (const width of [1440, 1280, 905, 768, 390]) {
                    const frame = document.createElement('iframe');
                    frame.style.cssText = `position:fixed;top:0;left:0;width:${width}px;height:850px;border:0;z-index:9999`;
                    frame.src = location.href;
                    document.body.append(frame);
                    await wait(() => frame.contentDocument?.querySelector('.cs-leave-table'));
                    const doc = frame.contentDocument;
                    const kinds = [...doc.querySelectorAll('.cs-leave-row')];
                    if (kinds.length < 15) throw Error('Missing leave rows');
                    if (doc.documentElement.scrollWidth > width + 1) throw Error('Page overflows at ' + width);
                    kinds.at(-1).scrollIntoView();
                    if (kinds.at(-1).getBoundingClientRect().top >= frame.contentWindow.innerHeight) {
                        throw Error('Last kind unreachable at ' + width);
                    }
                    frame.remove();
                }
                const rows = [...document.querySelectorAll('.cs-leave-row')];
                const row = rows.find(row => row.textContent.includes('Sample annual leave'));
                if (!row || !rows.some(r => r.textContent.includes('Sample sick leave'))) throw Error('Missing kinds');
                const field = row.querySelector('select');
                field.value = 'true';
                field.dispatchEvent(new Event('input', {bubbles: true}));
                document.querySelector('[data-pack-submit]').click();
                await wait(() => document.querySelector('[data-pack-submit]').textContent === "Yes, that's right");
                const text = document.querySelector('[data-pack-content]').textContent;
                if (!text.includes('Sample annual leave') || text.includes('Sample sick leave')) throw Error('Wrong answer rows');
                console.log('test successful');
            })();
        """, cookies={'session_id': cookie})
        self.env.invalidate_all()
        answer = self.env['pb.cs.answer'].search([('plan_id', '=', self.plan.id),
                                                   ('question_id', '=', self.q.id)])
        self.assertEqual(answer.value, {'kinds': [{'id': first, 'hr_only': True}]})
        self.assertFalse(leave.get_kind(first)['hr_only'])
        self.assertFalse(leave.get_kind(other)['hr_only'])

    def test_leave_fixed_cell_refused_on_submit(self):
        if 'pb.leave.setup' not in self.env:
            self.skipTest('Leave set-up is optional.')
        leave = self.env['pb.leave.setup'].with_company(self.plan.company_id)
        kind = leave.save_kind(0, dict(name='Sample leave', counted=False))['id']
        self.q = self.env.ref('pb_client_setup.q_lv_08')
        view = self.open_question()
        row = next(row for row in view['step']['choices']['rows'] if row['id'] == kind)
        self.assertIn('max_balance', row['fixed'])
        response = self.url_open('/client-setup/answers/save', data={
            'csrf_token': self.csrf, 'question': self.q.id, 'revision': self.revision,
            'action': 'pack_submit', 'value': json.dumps({'changes': {
                'kinds': [{'id': kind, 'max_balance': 10}]}})})
        self.assertEqual(response.status_code, 409, response.text)
        self.assertEqual(response.json()['error'], row['fixed']['max_balance'])
        self.assertEqual(response.json()['error'], 'Only for leave that builds up.')
        self.env.invalidate_all()
        self.assertFalse(self.env['pb.cs.answer'].search([
            ('plan_id', '=', self.plan.id), ('question_id', '=', self.q.id)]))
        self.assertEqual(leave.get_kind(kind)['max_balance'], 0)

    def _check_merged_bookmark(self, old):
        response = self.url_open('/client-setup/answers?question=%s' % old.id, allow_redirects=False)
        self.assertEqual(response.status_code, 303)
        self.assertTrue(response.headers['Location'].endswith('/client-setup/answers?question=%s' % old.retired_into.id))

    def test_merged_bookmark_checks_access_to_both_questions(self):
        self._sign_in_reader(self.user, self.password)
        old = self.env.ref('pb_client_setup.q_wf_14')
        self._check_merged_bookmark(old)
        for omitted in (old.retired_into, old):
            self.plan.omitted_ids = omitted
            response = self.url_open('/client-setup/answers?question=%s' % old.id, allow_redirects=False)
            self.assertEqual(response.status_code, 403)
            self.assertNotIn('Location', response.headers)

    def test_retired_recruiter_cover_has_no_copy_leave_button(self):
        retired = self.env.ref('pb_client_setup.q_ap_20')
        self.env['pb.cs.answer'].create(dict(plan_id=self.plan.id, question_id=retired.id,
            state='answered', value={'rows': [dict(kind='manager')]}))
        generic = self.env.ref('pb_client_setup.q_ap_17')
        self.q = (generic if generic in self.plan._question_scope(self.contact)
                  else self.env.ref('pb_client_setup.q_wf_01'))
        self.open_question()
        doc = html.fromstring(self.url_open(self.page_url).content)
        history = doc.xpath('//nav//*[@class="cs-later"]')
        self.assertTrue(any(retired.name in entry.text_content() and retired.retired_into.name in entry.text_content()
                            for entry in history))
        self.assertFalse(doc.xpath('//button[contains(., "Use the time off steps")] | //*[@value="copy_leave"]'))
        if retired.retired_into._pack().available():
            self._check_merged_bookmark(retired)
        else:
            self.assertEqual(self.url_open('/client-setup/answers?question=%s' % retired.id).status_code, 403)

    def test_leave_later_and_retired_answer_read_only(self):
        if 'pb.leave.setup' not in self.env:
            self.skipTest('Leave set-up is optional.')
        # New companies adopt approval paths by default. Explicitly exercise
        # the prerequisite that makes Extra checks a Later question.
        self.plan.company_id._lp_unadopt()
        self.assertFalse(self.plan.company_id.pb_lp_adopted)
        retired = self.env.ref('pb_client_setup.q_lv_06')
        self.env['pb.cs.answer'].create({'plan_id': self.plan.id, 'question_id': retired.id,
                                         'state': 'answered', 'value': {'choice': 'other', 'words': 'Sample leave starts after two months'}})
        self.q = self.env.ref('pb_client_setup.q_lv_02')
        self.open_question()
        doc = html.fromstring(self.url_open(self.page_url).content)
        history = doc.xpath('//nav//*[@class="cs-later"]')
        self.assertTrue(any(retired.name in item.text_content() and 'Now asked under' in item.text_content()
                            and 'Sample leave starts after two months' in item.text_content()
                            for item in history))
        self._check_merged_bookmark(retired)
        extra = self.env.ref('pb_client_setup.q_lv_15')
        self.assertTrue(any(extra.name in item.text_content() and 'after leave approvals are set up' in
                            item.text_content() for item in history))
        self.assertEqual(self.url_open('/client-setup/answers?question=%s' % extra.id).status_code, 403)

    def test_first_kind_has_no_link_to_later_pay_question(self):
        if 'pb.leave.setup' not in self.env:
            self.skipTest('Leave set-up is optional.')
        from ..models.leave_packs import LeaveKindPack

        self.q = self.env.ref('pb_client_setup.q_lv_02')
        pay = self.env.ref('pb_client_setup.q_lv_13')
        with patch.object(LeaveKindPack, '_kinds', return_value=self.env['hr.leave.type']):
            view = self.open_question()
            self.assertNotIn(pay.id, view['question_ids'])
            cookie = [item.value for item in self.opener.cookies if item.name == 'session_id'][-1]
            self.browser_js(self.page_url, """
                (async () => {
                    for (let i = 0; i < 100 && !document.querySelector('.cs-leave-table'); i++) {
                        await new Promise(resolve => setTimeout(resolve, 100));
                    }
                    const add = [...document.querySelectorAll('[data-pack-content] button')]
                        .find(button => button.textContent === 'Add a kind of leave');
                    if (!add) throw Error('Missing add kind button');
                    add.click();
                    const row = document.querySelector('.cs-leave-row');
                    if (row.querySelector('a')) throw Error('Link opens a Later question');
                    if (!row.textContent.includes('You can decide pay after your administrator has saved this.')) {
                        throw Error('Missing pay explanation');
                    }
                    console.log('test successful');
                })();
            """, cookies={'session_id': cookie})

    def test_leave_amount_defaults_and_step_names(self):
        if 'pb.leave.setup' not in self.env:
            self.skipTest('Leave set-up is optional.')
        leave = self.env['pb.leave.setup'].with_company(self.plan.company_id)
        kind = leave.save_kind(0, dict(name='Sample annual leave', counted=True, unit='day',
                                       pay='paid', funding='employer', earning='none',
                                       days_per_year=12, earn_from='2025-01-01'))['id']
        self.q = self.env.ref('pb_client_setup.q_lv_05')
        view = self.open_question()
        row = next(r for r in view['step']['choices']['rows'] if r['id'] == kind)
        self.assertEqual(row['values']['earn_from'], '2025-01-01')
        self.assertEqual(row['month_default'], 'This month')
        cookie = [item.value for item in self.opener.cookies if item.name == 'session_id'][-1]
        pay = '/client-setup/answers?question=%s' % self.env.ref('pb_client_setup.q_lv_13').id
        steps = '/client-setup/answers?question=%s' % self.env.ref('pb_client_setup.q_lv_07').id
        self.browser_js(self.page_url, """
            (async () => {
                const wait = async test => {
                    for (let i = 0; i < 100; i++) {
                        if (test()) return;
                        await new Promise(resolve => setTimeout(resolve, 100));
                    }
                    throw Error('Missing leave control');
                };
                const kindRow = doc => [...doc.querySelectorAll('.cs-leave-row')]
                    .find(row => row.textContent.includes('Sample annual leave'));
                const choose = (row, label, value) => {
                    const field = row.querySelector('select[aria-label="Sample annual leave · ' + label + '"]');
                    field.value = value;
                    field.dispatchEvent(new Event('input', {bubbles: true}));
                };
                await wait(() => kindRow(document));
                const allowance = kindRow(document);
                choose(allowance, 'How days are given', 'monthly');
                const month = allowance.querySelector('input[type=month]');
                if (month.disabled || month.value || !allowance.textContent.includes('This month')) {
                    throw Error('Wrong first month default');
                }
                const frame = document.createElement('iframe');
                document.body.append(frame);
                frame.src = %s;
                await wait(() => kindRow(frame.contentDocument));
                const pay = kindRow(frame.contentDocument);
                choose(pay, 'Pay during leave', 'partial');
                const percentage = pay.querySelector('input[aria-label="Sample annual leave · Percent paid"]');
                if (percentage.disabled || percentage.value !== '') throw Error('Percentage must be entered');
                frame.remove();
                const serviceFrame = document.createElement('iframe');
                document.body.append(serviceFrame);
                serviceFrame.src = %s;
                await wait(() => kindRow(serviceFrame.contentDocument));
                const serviceRow = kindRow(serviceFrame.contentDocument);
                const disabled = [...serviceRow.querySelectorAll('button')].find(button => button.textContent === 'No extra days');
                if (!disabled?.disabled || disabled.getAttribute('aria-disabled') !== 'true') {
                    throw Error('Disabled service choice must be announced as disabled');
                }
                serviceFrame.remove();
                console.log('test successful');
            })();
        """ % (json.dumps(pay), json.dumps(steps)), cookies={'session_id': cookie})
        # Enable build-up so the service-step editor is available.
        leave.save_kind(kind, dict(earning='monthly', days_per_year=12))
        self.browser_js(steps, """
            (async () => {
                for (let i = 0; i < 100 && !document.querySelector('.cs-leave-table'); i++) {
                    await new Promise(resolve => setTimeout(resolve, 100));
                }
                const row = [...document.querySelectorAll('.cs-leave-row')]
                    .find(row => row.textContent.includes('Sample annual leave'));
                const add = [...row.querySelectorAll('button')].find(button => button.textContent === 'Add another step');
                if (!add || add.disabled) throw Error('Missing service-step editor');
                const clear = [...row.querySelectorAll('button')].find(button => button.textContent === 'No extra days');
                if (!clear || clear.disabled || clear.getAttribute('aria-disabled') === 'true') {
                    throw Error('Available service choice must be enabled');
                }
                const luminance = color => {
                    const channels = color.match(/[0-9.]+/g).slice(0, 3).map(Number)
                        .map(value => value / 255)
                        .map(value => value <= 0.04045 ? value / 12.92 : ((value + 0.055) / 1.055) ** 2.4);
                    return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2];
                };
                let background = clear;
                while (background && getComputedStyle(background).backgroundColor === 'rgba(0, 0, 0, 0)') {
                    background = background.parentElement;
                }
                const ink = luminance(getComputedStyle(clear).color);
                const surface = luminance(background ? getComputedStyle(background).backgroundColor : 'rgb(255, 255, 255)');
                if ((Math.max(ink, surface) + 0.05) / (Math.min(ink, surface) + 0.05) < 4.5) {
                    throw Error('Service choice contrast below 4.5:1');
                }
                add.click();
                const names = [...row.querySelectorAll('.cs-pack-row input')].map(field => field.getAttribute('aria-label'));
                if (!names.includes('Sample annual leave: After this many years') ||
                    !names.includes('Sample annual leave: Total extra days')) throw Error('Missing kind in accessible names');
                console.log('test successful');
            })();
        """, cookies={'session_id': cookie})

    def test_starter_already_added_is_disabled_for_the_client(self):
        if 'pb.leave.setup' not in self.env:
            self.skipTest('Leave set-up is optional.')
        leave = self.env['pb.leave.setup'].with_company(self.plan.company_id)
        starter = leave.starter_list('IN', self.plan.company_id.id)['rows'][0]
        leave.starter_apply('IN', self.plan.company_id.id, keys=[starter['key']])
        self.q = self.env.ref('pb_client_setup.q_lv_01')
        self.open_question()
        view = self.change('pack_submit', changes={'country': 'IN'})
        self.assertEqual(view['step']['control'], 'leave_starters')
        self.assertTrue(next(row for row in view['step']['choices'] if row['key'] == starter['key'])['made'])
        cookie = [item.value for item in self.opener.cookies if item.name == 'session_id'][-1]
        self.browser_js(self.page_url, """
            (async () => {
                const wait = async test => {
                    for (let i = 0; i < 100; i++) {
                        if (test()) return;
                        await new Promise(resolve => setTimeout(resolve, 100));
                    }
                    throw Error('Missing starter list');
                };
                const made = () => [...document.querySelectorAll('[data-pack-content] .cs-pack-choice')]
                    .find(label => label.textContent.includes(%s) && label.textContent.includes('Already added'));
                await wait(made);
                const checkbox = made().querySelector('input[type=checkbox]');
                if (!checkbox.checked || !checkbox.disabled) throw Error('Already added kind is editable');
                const available = [...document.querySelectorAll('[data-pack-content] input[type=checkbox]')]
                    .find(field => !field.disabled);
                if (!available) throw Error('No available kind');
                available.click();
                document.querySelector('[data-pack-submit]').click();
                await wait(() => document.querySelector('[data-pack-content] h2')?.textContent === 'Is this right?');
                if (document.querySelector('[data-pack-content]').textContent.includes(%s)) {
                    throw Error('Already made kind included in answer');
                }
                console.log('test successful');
            })();
        """ % (json.dumps(starter['name']), json.dumps(starter['name'])), cookies={'session_id': cookie})

    def approval_table(self):
        self.q = self.env.ref('pb_client_setup.q_ap_17')
        if self.q not in self.plan._question_scope(self.contact):
            self.skipTest('Approval Matrix is optional.')
        return self.open_question()['routes']

    @staticmethod
    def route_answers(routes):
        return [dict(id=line['id'], token=line['token'], value=line['value']) for line in routes if not line['fixed']]

    def post_routes(self, rows, action='routes_confirm', status=200):
        response = self.url_open('/client-setup/answers/save', data={
            'csrf_token': self.csrf, 'question': self.q.id, 'revision': self.revision,
            'action': action, 'value': json.dumps(dict(rows=rows))})
        self.assertEqual(response.status_code, status, response.text[:500])
        return response.json()

    def test_route_cards_are_separate_and_keep_the_table_open(self):
        from .common import admin_only_setup
        admin_only_setup(self.env)
        self.env['ir.config_parameter'].sudo().set_param('pb_client_setup.client_apply', '1')
        paths = [r for r in self.approval_table() if not r['fixed']]
        first, second = [r for r in paths if r['id'] != self.q.id][:2]
        answers = self.env['pb.cs.answer'].create([
            dict(plan_id=self.plan.id, question_id=line['id'], state='answered', revision=1,
                 value=dict(mode='steps', steps=[dict(who='manager')]), answered_by=self.user.id)
            for line in (first, second)])
        page = html.fromstring(self.url_open(self.page_url).content)
        self.assertCountEqual(page.xpath('//*[@data-application]/@data-application'), list(map(str, answers.ids)))
        for row in answers:
            self.assertIn(row.question_id.name, page.text_content())
        sources = self.env['pb.settings.source'].sudo()
        domain = [('company_id', '=', self.plan.company_id.id)]
        before = sources.search(domain).ids
        route = answers[1].question_id._pack()
        current = route.current(self.plan.company_id)
        response = self.url_open('/client-setup/answers/apply', data=dict(
            csrf_token=self.csrf, answer=answers[1].id, revision=1, ticks='[]', question=self.q.id))
        self.assertEqual(response.status_code, 409)
        refreshed = html.fromstring(response.json()['page'])
        self.assertEqual(refreshed.xpath('string(//body/@data-question)'), str(self.q.id))
        self.assertFalse(any(answers.mapped('usual_kept')))
        self.assertFalse(answers[1]._current_requirement())
        self.assertEqual(route.current(self.plan.company_id), current)
        self.assertEqual(sources.search(domain).ids, before)

    def test_apply_and_change_password_share_failures_even_when_refresh_fails(self):
        from .common import admin_only_setup
        admin_only_setup(self.env)
        from ..controllers.answers import ClientAnswers
        from .common import confirm_application
        self.env['ir.config_parameter'].sudo().set_param('pb_client_setup.client_apply', '1')
        paths = [r for r in self.approval_table() if not r['fixed'] and r['id'] != self.q.id]
        admin = self.env['res.users'].with_context(no_reset_password=True).create(dict(
            name='Example administrator', login='apply-check@example.invalid', company_id=self.plan.company_id.id,
            company_ids=[Command.set(self.plan.company_id.ids)],
            group_ids=[Command.set([self.env.ref('base.group_user').id, self.env.ref('base.group_system').id])]))
        owner = self.plan.with_user(admin).with_context(allowed_company_ids=self.plan.company_id.ids)
        confirm_application(self, owner, 'all')
        answer = self.env['pb.cs.answer'].create(dict(plan_id=self.plan.id, question_id=paths[0]['id'],
            state='answered', revision=1, answered_by=self.user.id, value=dict(mode='steps', steps=[dict(who='manager')])))
        self.open_question()
        plan = self.plan.sudo()
        original = plan._password_mark(self.user)
        route = answer.question_id._pack()
        before = route.current(plan.company_id)
        apply = '/client-setup/answers/apply'
        data = dict(csrf_token=self.csrf, answer=answer.id, revision=1, ticks='[]',
                    question=self.q.id, token='expired', password=token_urlsafe(28))
        with patch.object(type(plan), '_verify_apply_password', side_effect=AssertionError) as verify:
            for bad in [dict(question='invalid'), dict(question='invalid', password=self.password),
                        dict(question=-1), dict(answer='bad'), dict(revision='bad'), dict(ticks='[1]'),
                        dict(ticks='{}'), dict(ticks='['), dict(token='x' * 257), dict(unexpected=1)]:
                self.assertEqual(self.url_open(apply, data=dict(data, **bad)).status_code, 400)
            verify.assert_not_called()
        self.assertFalse(plan.apply_failures)
        with patch.object(ClientAnswers, '_updated_answers', side_effect=RuntimeError) as refresh:
            reply = self.url_open(apply, data=data)
            self.assertEqual(reply.status_code, 409)
            self.assertIn('Check your password', reply.json()['error'])
            refresh.assert_called_once()
        plan.invalidate_recordset()
        self.assertEqual(len(plan.apply_failures), 1)
        change = '/client-setup/change-password'
        for attempt in range(2, 6):
            new = token_urlsafe(28)
            reply = self.url_open(change, data=dict(csrf_token=self.csrf, old_password=token_urlsafe(28),
                                                   password=new, repeat=new))
            self.assertIn('Check your passwords', reply.text)
            plan.invalidate_recordset()
            self.assertEqual(plan._password_mark(self.user), original)
            if attempt < 5:
                self.assertEqual(len(plan.apply_failures), attempt)
                self.assertEqual(plan.apply_mode, 'all')
        self.assertEqual(plan.apply_mode, 'team')
        self.assertEqual(plan.apply_reset_reason, 'attempts')
        self.assertFalse(plan.apply_password_mark)
        denied = self.url_open(apply, data=dict(data, password=self.password))
        self.assertIn('Five incorrect', denied.json()['error'])
        self.assertEqual(route.current(plan.company_id), before)
        self.assertFalse(answer._current_requirement())

    def test_route_table_scope_leave_link_and_progress(self):
        routes = self.approval_table()
        scope = self.plan._question_scope(self.contact)
        paths = scope.filtered(lambda q: q.adapter_key == 'approval_path')
        self.assertEqual({r['id'] for r in routes if not r.get('leave')}, set(paths.ids))
        self.assertFalse(paths._unavailable_paths())
        self.assertNotIn(self.env.ref('pb_client_setup.q_ap_20').id, [r['id'] for r in routes])
        counted = (scope - paths).filtered(lambda q: q.band != 'later')
        self.assertEqual(self.plan._welcome(self.contact)['total'], len(counted) + 1)
        doc = html.fromstring(self.url_open(self.page_url).content)
        links = doc.xpath('//nav//a[@data-question-link]')
        self.assertEqual(sum(a.xpath('string(.//b)') == 'Who approves what' for a in links), 1)
        self.assertEqual(doc.xpath('string(//nav[@id="cs-questions"]/details[@open]/a[1]//b)'),
                         'Who approves what')
        leave = self.env.ref('pb_client_setup.q_ap_27')
        if leave in scope:
            line, = [r for r in routes if r.get('leave')]
            self.assertEqual(line['id'], leave.id)
            self.assertEqual(line['fixed'], "answered under '%s'" % leave.name)
            self.assertNotIn('options', line)
            self.post_routes([dict(id=leave.id, token=[0, False, False], value=dict(mode='none'))],
                             'routes_draft', 409)
        other = (paths - self.q)[:1]
        if other:
            other._pack().process.model_name = False
            self.assertNotIn(other.id, [r['id'] for r in self.reopen()['routes']])

    def test_approval_table_rechecks_the_published_decision(self):
        self.approval_table()
        company = self.plan.company_id
        if company not in self.env.user.company_ids:
            self.env.user.write({'company_ids': [Command.link(company.id)]})
        pack = self.q.with_company(company)._pack()
        matrix = pack.env[pack.model]
        original = pack.current(company)
        value = dict(mode='steps', steps=[dict(who='manager')])

        def publish(definition):
            draft = matrix.get_workflow(original['workflow'])['draft']
            saved = matrix.save_draft(draft['version_id'], draft['draft_revision'], definition)
            self.assertFalse(saved['errors'])
            warnings = pack.engine.validate_for_publish(draft['version_id'])['warnings']
            matrix.publish(draft['version_id'], saved['draft_revision'], confirmations=[w['code'] for w in warnings])

        publish(pack._definition(value, original['definition']))
        rows = self.route_answers(self.reopen()['routes'])
        next(row for row in rows if row['id'] == self.q.id)['value'] = value
        self.post_routes(rows)
        self.env.invalidate_all()
        self.plan.review_settings()
        for status in ('Saved in settings', 'Sent for review'):
            view = self.reopen()
            line = next(row for row in view['routes'] if row['id'] == self.q.id)
            self.assertEqual(line['status'], status)
            self.assertIn(status, str(view['summary']))
            if status == 'Saved in settings':
                publish(original['definition'])

    def test_table_preview_keep_confirm_edit_and_stale_revision(self):
        rows = self.route_answers(self.approval_table())
        self.assertTrue(rows)
        self.assertTrue(all(r['value'] == dict(mode='keep') for r in rows))
        change = next(r for r in rows if r['id'] == self.q.id)
        change['value'] = dict(mode='steps', steps=[dict(who='manager')])
        preview = self.post_routes(rows, 'routes_preview')['lines']
        self.assertEqual(len(preview), 2)
        self.assertIn('Their manager', preview[0][1])
        self.assertIn('(%s requests)' % (len(rows) - 1), preview[1][1])
        domain = [('plan_id', '=', self.plan.id), ('question_id', 'in', [r['id'] for r in rows])]
        self.assertFalse(self.env['pb.cs.answer'].search(domain))
        self.post_routes(rows)
        self.env.invalidate_all()
        saved = self.env['pb.cs.answer'].search(domain)
        self.assertEqual(len(saved), len(rows))
        self.assertEqual(set(saved.mapped('state')), {'answered'})
        kept = saved.filtered(lambda a: a.question_id != self.q)
        self.assertTrue(all(a.value == dict(mode='keep') for a in kept))
        self.assertTrue(kept)
        self.assertTrue(all(a.usual_kept and a.usual_route and a.usual_by_client for a in kept))
        self.assertTrue(all(a._current_requirement().before['already'] for a in kept))
        self.post_routes(rows, status=409)
        view = self.reopen()
        self.assertTrue(view['confirmed'])
        self.assertEqual(next(r for r in view['routes'] if r['id'] == self.q.id)['value'], change['value'])
        doc = html.fromstring(self.url_open(self.page_url).content)
        self.assertEqual(doc.xpath('//nav//*[@data-status-id=$q]/text()', q=str(self.q.id)), ['Done'])
        updated = self.route_answers(view['routes'])
        line = next(r for r in updated if r['id'] == self.q.id)
        line['value'] = dict(mode='keep')
        result = self.post_routes([line], 'routes_draft')
        self.assertTrue(result['tokens'][str(self.q.id)][1])
        self.env.invalidate_all()
        self.assertEqual((saved - kept).value, change['value'])
        self.post_routes(self.route_answers(self.reopen()['routes']))
        self.env.invalidate_all()
        self.assertEqual((saved - kept).value, dict(mode='keep'))
        self.assertTrue(all(a.revision == 1 for a in kept))

    def test_table_fixed_and_money_lines_refused_before_any_answer(self):
        routes = self.approval_table()
        pack = self.q._pack()
        rows = self.route_answers(routes)
        line = next(r for r in rows if r['id'] == self.q.id)
        line['value'] = dict(mode='steps', steps=[dict(who='manager')])
        pack.process.write(dict(bulk_ok=False, money=True))
        for action in ('routes_preview', 'routes_confirm'):
            self.assertIn('second person', self.post_routes(rows, action, 409)['error'])
        original = type(pack).blocked

        def fixed(adapter, company, payload=None):
            return 'Finish the draft first.' if adapter.question.id == self.q.id else original(adapter, company, payload)

        with patch.object(type(pack), 'blocked', fixed):
            locked = next(r for r in self.reopen()['routes'] if r['id'] == self.q.id)
            self.assertEqual(locked['fixed'], 'Finish the draft first.')
            self.assertNotIn('options', locked)
            self.assertEqual(self.post_routes(rows, status=409)['error'], locked['fixed'])
        self.assertFalse(self.env['pb.cs.answer'].search([('plan_id', '=', self.plan.id)]))

    def test_table_wish_stays_with_one_request(self):
        rows = self.route_answers(self.approval_table())
        line = next(r for r in rows if r['id'] == self.q.id)
        line.pop('value')
        line['words'] = 'Ask two team leaders at the same time.'
        self.post_routes(rows)
        self.env.invalidate_all()
        answer = self.env['pb.cs.answer'].search([('plan_id', '=', self.plan.id), ('question_id', '=', self.q.id)])
        self.assertTrue(answer._pack_request_sent())
        self.assertFalse(answer.clarification)
        self.assertEqual(answer.guided_input['source_words'], line['words'])
        self.assertNotEqual(answer.state, 'answered')
        self.assertTrue(next(r for r in self.reopen()['routes'] if r['id'] == self.q.id)['sent'])

    def test_browser_copy_only_compatible_requests_and_leave_readonly(self):
        routes = self.approval_table()
        if not any(r.get('leave') for r in routes):
            self.skipTest('Leave is optional.')
        # Keep the real page and server-generated options. Remove manager
        # from one destination so the test does not depend on optional apps.
        pack = self.q._pack()
        original = type(pack).choices
        target = next((r['id'] for r in routes if not r['fixed'] and r['id'] != self.q.id), None)
        if not target:
            self.skipTest('Copy needs another editable request.')

        def choices(adapter, company):
            result = original(adapter, company)
            if adapter.question.id == target:
                result['who'].pop('manager', None)
            return result

        cookie = [item.value for item in self.opener.cookies if item.name == 'session_id'][-1]
        with patch.object(type(pack), 'choices', choices):
            self.browser_js(self.page_url, """
                (async () => {
                    const line = id => document.querySelector('[data-route-id="' + id + '"]');
                    for (let i = 0; i < 100 && !line(%s); i++) await new Promise(r => setTimeout(r, 100));
                    const source = line(%s), target = line(%s), leave = line(%s);
                    if (leave.querySelector("select") || !leave.querySelector("a[href]")) throw Error("Leave link");
                    const pick = source.querySelector("select");
                    if (pick.value !== "keep") throw Error("Default");
                    pick.value = "manager";
                    pick.dispatchEvent(new Event("input", {bubbles: true}));
                    if (pick.value !== "manager") throw Error("Shortcut lost");
                    source.querySelector(".cs-leave-cell > button").click();
                    if (target.querySelector("select").value !== "keep") throw Error("Copied an unavailable step");
                    const result = source.querySelector("details").textContent;
                    if (!result.includes(target.querySelector("strong").textContent) ||
                        !result.includes("does not offer that step")) throw Error("Missing reason");
                    if (!document.querySelector(".cs-route-changed")) throw Error("Missing changed line");
                    console.log("test successful");
                })();
            """ % (self.q.id, self.q.id, target, self.env.ref('pb_client_setup.q_ap_27').id),
                cookies={'session_id': cookie})

    def test_client_people_tables_show_draft_roles_and_explicit_cover(self):
        routes = self.approval_table()
        rows = self.route_answers(routes)
        line = next(r for r in rows if r['id'] == self.q.id)
        role = self.env['biz.approval.role'].create(dict(key='sample_needed', name='Sample checker'))
        unused = self.env['biz.approval.role'].create(dict(key='sample_unused', name='Spare checker'))
        line['value'] = dict(mode='steps', steps=[dict(who='role', role=role.key)])
        self.post_routes([line], 'routes_draft')
        self.q = self.env.ref('pb_client_setup.q_ar_03')
        holders = self.open_question()['step']
        self.assertEqual(holders['control'], 'approval_holders')
        roles = holders['choices']['roles']
        self.assertNotIn(unused.key, roles)
        self.assertTrue(all(info['needed_for'] for info in roles.values()))
        self.assertIn(next(r for r in routes if r['id'] == line['id'])['name'], roles[role.key]['note'])
        self.q = self.env.ref('pb_client_setup.q_ar_04')
        cover = self.open_question()['step']
        self.assertEqual(cover['control'], 'approval_cover')
        self.assertEqual(cover['choices']['all'], 'All responsibilities')
        self.assertNotIn('platform_owner', cover['choices']['roles'])

    def test_refused_names_are_addressed_to_the_submitted_box(self):
        routes = self.approval_table()
        name = 'Workshop person with no account'
        self.env['hr.employee'].with_company(self.plan.company_id).create(
            dict(name=name, company_id=self.plan.company_id.id))
        line = next(r for r in self.route_answers(routes) if r['id'] == self.q.id)
        line['value'] = dict(mode='steps', steps=[dict(who='person', person=name)])
        result = self.post_routes([line], 'routes_draft', 409)
        self.assertEqual(result['box'], dict(route=self.q.id, field='step-0'))
        self.assertIn('Step 1', result['error'])
        self.q = self.env.ref('pb_client_setup.q_ar_04')
        self.open_question()
        response = self.url_open('/client-setup/answers/save', data={
            'csrf_token': self.csrf, 'question': self.q.id, 'revision': self.revision,
            'action': 'pack_submit', 'value': json.dumps(dict(changes=dict(rows=[dict(principal=name)])))})
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json()['box'], dict(row=0, field='principal'))
        self.assertIn('Cover 1 — Who will be away?', response.json()['error'])
        self.assertIn('has no sign-in yet', response.json()['error'])

    def test_approval_table_translates_the_controls(self):
        self.approval_table()
        for lang, label in [('vi_VN', 'Tìm yêu cầu'), ('id_ID', 'Cari permintaan')]:
            self.env['res.lang']._activate_lang(lang)
            response = self.url_open('/client-setup/language', data={
                'csrf_token': self.csrf, 'lang': lang, 'stage': 'answers', 'question': self.q.id})
            doc = html.fromstring(response.content)
            controls = json.loads(doc.xpath('//*[@data-pack-labels]/@data-labels')[0])
            self.assertEqual(controls['find'], label)
            self.assertNotEqual(controls['second'], 'This pays money. Who is the second person to check it?')
            routes = json.loads(doc.xpath('//*[@data-pack-view]/@data-pack-view')[0])['routes']
            self.assertNotIn('After it is sent in', next(r for r in routes if r['id'] == self.q.id)['current'])
            for number in (45, 48, 66):
                q = self.env.ref('pb_client_setup.q_ap_%s' % number).with_context(lang=lang)
                self.assertNotIn('?', short_name(q))
            self.csrf = doc.xpath('//input[@name="csrf_token"]/@value')[0]

    def test_withdraw_route_words_after_keep_and_before_first_confirmation(self):
        self.q = self.env.ref('pb_client_setup.q_ap_17')
        note = 'Check staff on leave.'
        self.plan.env['pb.cs.answer'].create(dict(plan_id=self.plan.id, question_id=self.q.id,
            answered_by=self.user.id, revision=1, clarification=note, clarification_revision=1))
        rows = self.route_answers(self.approval_table())
        for replacement in [dict(mode='keep'), dict(mode='keep'), dict(mode='steps', steps=[dict(who='manager')])]:
            line = next(r for r in rows if r['id'] == self.q.id)
            line.pop('value')
            line['words'] = 'Two different leaders should check together.'
            self.post_routes(rows)
            self.env.invalidate_all()
            domain = [('plan_id', '=', self.plan.id), ('from_question_id', '=', self.q.id), ('dropped', '=', False)]
            self.assertTrue(self.env['pb.cs.line'].search(domain))
            view = self.reopen()
            self.assertTrue(next(r for r in view['routes'] if r['id'] == self.q.id)['sent'])
            rows = self.route_answers(view['routes'])
            line = next(r for r in rows if r['id'] == self.q.id)
            line['value'] = replacement
            self.post_routes([line], 'routes_draft')
            self.post_routes(self.route_answers(self.reopen()['routes']))
            self.env.invalidate_all()
            answer = self.env['pb.cs.answer'].search([
                ('plan_id', '=', self.plan.id), ('question_id', '=', self.q.id)])
            self.assertEqual(answer.value, replacement)
            self.assertEqual(answer._client_note(), note)
            self.assertFalse(self.env['pb.cs.line'].search(domain))
            view = self.reopen()
            line = next(r for r in view['routes'] if r['id'] == self.q.id)
            self.assertFalse(line['words'] or line['sent'])
            self.assertEqual(line['note'], note)
            rows = self.route_answers(view['routes'])

    def test_replacing_and_retyping_sent_route_words(self):
        routes = self.approval_table()
        domain = [('plan_id', '=', self.plan.id), ('from_question_id', '=', self.q.id),
                  ('source', '=', 'own'), ('kind', '=', 'todo'), ('dropped', '=', False)]

        def send(routes, words, draft=False):
            rows = self.route_answers(routes)
            line = next(r for r in rows if r['id'] == self.q.id)
            line.pop('value')
            line['words'] = words
            if draft:
                self.post_routes([line], 'routes_draft')
            else:
                self.post_routes(rows)
            self.env.invalidate_all()
            return self.reopen()

        first = 'Both directors check together.'
        second = 'Ask the local director first.'
        view = send(routes, first)
        original, = self.env['pb.cs.line'].search(domain)
        view = send(view['routes'], second, draft=True)
        self.assertFalse(view['confirmed'])
        self.assertFalse(original.dropped)
        view = send(view['routes'], first)
        self.assertTrue(view['confirmed'])
        self.assertEqual(self.env['pb.cs.line'].search(domain), original)
        line = next(r for r in view['routes'] if r['id'] == self.q.id)
        self.assertTrue(line['sent'])
        self.assertEqual(line['words'], first)
        view = send(view['routes'], second)
        self.assertTrue(view['confirmed'])
        self.assertTrue(original.dropped)
        self.assertEqual(self.env['pb.cs.line'].search(domain).mapped('quote'), [second])

    def test_pending_money_limit_can_be_skipped_and_replaced_after_currency_change(self):
        rows = self.route_answers(self.approval_table())
        line = next(r for r in rows if r['id'] == self.q.id)
        line['value'] = dict(mode='steps', steps=[dict(who='manager')])
        self.post_routes(rows)
        line = next(r for r in self.route_answers(self.reopen()['routes']) if r['id'] == self.q.id)
        line['value']['limit'] = dict(fact='amount', value=500, step=dict(who='manager2'))
        self.post_routes([line], 'routes_draft')
        loaded = self.reopen()['routes']
        pending = next(r for r in loaded if r['id'] == self.q.id)
        self.assertTrue(pending['token'][1])
        self.assertEqual(pending['value']['limit']['value'], 500)
        currency = self.plan.company_id.currency_id
        other = self.env.ref('base.SGD') if currency != self.env.ref('base.SGD') else self.env.ref('base.USD')
        with patch.object(approval_currency, '_currencies', return_value=currency | other):
            stale = self.route_answers(loaded)
            self.assertIn('Still needs an answer.', str(self.post_routes(stale, 'routes_preview')))
            next(r for r in stale if r['id'] == self.q.id)['value']['limit']['value'] = 600
            self.post_routes(stale, 'routes_preview', status=409)
            view = self.reopen()
            invalid = next(r for r in view['routes'] if r['id'] == self.q.id)
            self.assertEqual(invalid['value'], dict(mode='attention'))
            self.assertIn('more than one currency', invalid['error'])
            rows = self.route_answers(view['routes'])
            other_line = next(r for r in rows if r['id'] != self.q.id)
            other_line['value'] = dict(mode='none')
            self.assertIn('Still needs an answer.', str(self.post_routes(rows, 'routes_preview')))
            self.post_routes(rows)
            view = self.reopen()
            self.assertFalse(view['confirmed'])
            self.assertEqual(next(r for r in view['routes'] if r['id'] == other_line['id'])['value'], other_line['value'])
            rows = self.route_answers(view['routes'])
            line = next(r for r in rows if r['id'] == self.q.id)
            self.assertEqual(line['token'], pending['token'])
            line['value'] = dict(mode='steps', steps=[dict(who='manager2')])
            self.post_routes(rows)
            view = self.reopen()
            self.assertTrue(view['confirmed'])
            self.assertEqual(next(r for r in view['routes'] if r['id'] == self.q.id)['value'], line['value'])

    def test_departed_approver_and_pending_edit_do_not_block_other_requests(self):
        rows = self.route_answers(self.approval_table())
        company = self.plan.company_id
        staff = self.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Past reviewer', 'login': 'past-reviewer@example.invalid',
            'company_id': company.id, 'company_ids': [Command.set(company.ids)],
            'group_ids': [Command.set(self.env.ref('base.group_user').ids)]})
        target = next(r for r in rows if r['id'] == self.q.id)
        target['value'] = dict(mode='steps', steps=[dict(who='person', person=staff.id)])
        self.post_routes(rows)
        target = next(r for r in self.route_answers(self.reopen()['routes']) if r['id'] == self.q.id)
        target['value'] = dict(mode='none')
        self.assertTrue(self.post_routes([target], 'routes_draft')['tokens'][str(self.q.id)][1])
        staff.active = False
        view = self.reopen()
        invalid = next(r for r in view['routes'] if r['id'] == self.q.id)
        self.assertFalse(invalid['token'][1])
        self.assertIn('Please check', invalid['error'])
        self.assertNotIn(str(staff.name), str(invalid))
        rows = self.route_answers(view['routes'])
        other = next(r for r in rows if r['id'] != self.q.id)
        other['value'] = dict(mode='none')
        self.assertIn('Still needs an answer.', str(self.post_routes(rows, 'routes_preview')))
        self.post_routes(rows)
        view = self.reopen()
        self.assertFalse(view['confirmed'])
        self.assertEqual(next(r for r in view['routes'] if r['id'] == other['id'])['value'], other['value'])
        rows = self.route_answers(view['routes'])
        next(r for r in rows if r['id'] == self.q.id)['value'] = dict(mode='keep')
        self.post_routes(rows)
        self.assertTrue(self.reopen()['confirmed'])

    def test_restore_skipped_route_and_read_legacy_rows(self):
        self.approval_table()
        answer = self.env['pb.cs.answer'].create(dict(plan_id=self.plan.id, question_id=self.q.id,
            state='skipped', revision=7, value=dict(rows=[dict(kind='manager')])))
        line = next(r for r in self.reopen()['routes'] if r['id'] == self.q.id)
        self.assertTrue(line['restore'])
        restore = [dict(id=self.q.id, token=line['token'])]
        self.post_routes(restore, 'routes_restore')
        self.post_routes(restore, 'routes_restore', 409)
        answer.invalidate_recordset()
        self.assertEqual(answer.state, 'open')
        line = next(r for r in self.reopen()['routes'] if r['id'] == self.q.id)
        self.assertFalse(line['fixed'])
        self.assertEqual(line['value'], dict(mode='steps', steps=[dict(who='manager')]))
        answer.write(dict(value=dict(rows=[dict(kind='unknown')])))
        self.assertTrue(next(r for r in self.reopen()['routes'] if r['id'] == self.q.id)['error'])

    def test_route_scope_rejects_retired_hidden_later_omitted_and_foreign_ids(self):
        self.approval_table()
        hidden = self.q.copy(dict(bank_key='TEST-HIDDEN', hidden_from_client=True))
        omitted = self.q.copy(dict(bank_key='TEST-OMITTED'))
        self.plan.omitted_ids = [Command.link(omitted.id)]
        other = self.env['res.company'].create(dict(name='Other approval company'))
        foreign = self.env['pb.cs.plan'].with_company(other)._admin_plan()
        foreign.area_ids.write(dict(enabled=True))
        self.assertIn(omitted, foreign._question_scope(False))
        for question in [self.env.ref('pb_client_setup.q_ap_20'), hidden, self.env.ref('pb_client_setup.q_py_02'),
                         omitted, self.env.ref('pb_client_setup.q_ar_03')]:
            row = dict(id=question.id, token=[0, False, False], value=dict(mode='keep'))
            self.post_routes([row], 'routes_draft', 409)
        outsider = self.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Another company reviewer', 'login': 'another-reviewer@example.invalid',
            'company_id': other.id, 'company_ids': [Command.set(other.ids)],
            'group_ids': [Command.set(self.env.ref('base.group_user').ids)]})
        row = dict(id=self.q.id, token=[0, False, False],
                   value=dict(mode='steps', steps=[dict(who='person', person=outsider.id)]))
        self.assertIn('no longer available', self.post_routes([row], 'routes_draft', 409)['error'])
        bad = dict(id=self.q.id, token=[0, False, False], value=dict(mode='attention'))
        self.post_routes([bad], 'routes_draft', 409)
        self.assertFalse(self.env['pb.cs.answer'].search([('plan_id', 'in', [foreign.id, self.plan.id])]))

    def test_delegated_and_analyst_routes_cannot_be_changed_by_main_contact(self):
        rows = self.route_answers(self.approval_table())
        line = next(r for r in rows if r['id'] == self.q.id)
        colleague = self.env['pb.cs.contact'].create(dict(plan_id=self.plan.id, name='Another client',
                                                          email='another-client@example.invalid'))
        answer = self.env['pb.cs.answer'].create(dict(plan_id=self.plan.id, question_id=self.q.id,
                                                       delegated_to=colleague.id, state='passed'))
        self.assertIn('colleague', self.post_routes([line], 'routes_draft', 409)['error'])
        self.assertIn('colleague', next(r for r in self.reopen()['routes'] if r['id'] == self.q.id)['fixed'])
        answer.delegated_to = False
        company = self.plan.company_id
        analyst = self.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Setup analyst', 'login': 'setup-analyst@example.invalid',
            'company_id': company.id, 'company_ids': [Command.set(company.ids)],
            'group_ids': [Command.set(self.env.ref('base.group_user').ids)]})
        self.plan.write(dict(mode='analyst', analyst_id=analyst.id))
        self.assertIn('analyst', self.post_routes([line], 'routes_draft', 409)['error'])
        answer.delegated_to = self.contact
        line = next(r for r in self.route_answers(self.reopen()['routes']) if r['id'] == self.q.id)
        self.post_routes([line], 'routes_draft')
        answer.invalidate_recordset()
        self.assertEqual(answer.value, dict(mode='keep'))

    def test_holders_can_keep_every_row_without_any_assignments(self):
        self.approval_table()
        self.q = self.env.ref('pb_client_setup.q_ar_03')
        with patch.object(type(self.q._pack()), '_needed', return_value={}):
            self.assertFalse(self.open_question()['step']['choices']['roles'])
            view = self.change('pack_submit', changes=dict(rows=[]))
            self.assertTrue(view['complete'])
            self.assertEqual(view['lines'], [['', 'Keep what is set now']])
            self.assertFalse(view['example'])
            self.assertEqual(self.change('pack_confirm')['status'], 'No change')
            self.assertTrue(self.reopen()['confirmed'])
        self.assertFalse(self.env['pb.cs.requirement'].search([
            ('answer_id.plan_id', '=', self.plan.id), ('answer_id.question_id', '=', self.q.id)]))

    def test_browser_sixty_requests_filter_copy_money_and_durable_preview_at_386(self):
        self.approval_table()
        # Real per-question revisions, even on a clone with few optional apps.
        template = self.q.copy_data()[0]
        sample = self.env['pb.cs.question'].create([
            dict(template, name='Sample request %02d' % i, bank_key='TEST-PAGE-%02d' % i) for i in range(59)])
        money, dest = sample[0], sample[1]
        route_type = type(self.q._pack())
        original = route_type._money

        def is_money(adapter):
            return adapter.question.id == money.id or original(adapter)

        cookie = [item.value for item in self.opener.cookies if item.name == 'session_id'][-1]
        with patch.object(route_type, '_money', is_money):
            self.browser_js(self.page_url, """
                (async () => {
                    const assert = (ok, reason) => { if (!ok) throw Error(reason); };
                    const wait = async test => {
                        for (let i = 0; i < 300; i++) {
                            if (test()) return;
                            await new Promise(r => setTimeout(r, 100));
                        }
                        throw Error("Approval page timed out");
                    };
                    const frame = document.createElement("iframe");
                    frame.style.cssText = "position:fixed;top:0;left:0;width:386px;height:800px;border:0";
                    frame.src = location.href;
                    document.body.append(frame);
                    const get = s => frame.contentDocument?.querySelector(s);
                    await wait(() => get(".cs-route-editor .cs-leave-row"));
                    const doc = frame.contentDocument;
                    const request = id => get('[data-route-id="' + id + '"]');
                    const source = request(%s), money = request(%s), dest = request(%s);
                    const cards = [...doc.querySelectorAll("[data-route-id]")];
                    const submit = get("[data-pack-submit]");
                    const enter = (field, value) => {
                        field.value = value;
                        field.dispatchEvent(new frame.contentWindow.Event("input", {bubbles: true}));
                    };
                    assert(cards.length >= 60, "Missing requests");
                    assert(frame.contentWindow.innerWidth === 386, "Check phone size");
                    assert(doc.documentElement.scrollWidth <= 387, "Phone overflow");
                    assert(source.lastElementChild.getBoundingClientRect().top >=
                        source.firstElementChild.getBoundingClientRect().bottom - 1, "Cards must stack");
                    enter(money.querySelector("select"), "steps");
                    enter(money.querySelector(".cs-route-fields select"), "manager");
                    assert(submit.disabled && money.textContent.includes("second person"), "Two checkers");
                    enter(get(".cs-route-tools input[type=search]"), "no such request");
                    assert(money.hidden && get(".cs-route-warning").textContent.includes("Sample request 00"), "Hidden error");
                    get(".cs-route-warning button").click();
                    assert(!money.hidden && money.contains(doc.activeElement), "Show it");
                    money.querySelector(".cs-route-fields button").click();
                    enter(money.querySelectorAll(".cs-route-fields select")[1], "manager2");
                    assert(!submit.disabled, "Second approver");
                    enter(source.querySelector("select"), "manager");
                    source.querySelector("input[type=checkbox]").click();
                    const limit = source.querySelector("[data-approval-field=limit]");
                    assert(!source.textContent.includes("means"), "Help without a limit");
                    enter(limit, "500");
                    const unit = source.querySelector(".cs-route-pair > span").textContent;
                    assert(source.textContent.includes("500 " + unit + " means 501 " + unit), "Wrong limit help");
                    enter([...source.querySelectorAll("select")].pop(), "manager2");
                    const copy = () => source.querySelector(".cs-leave-cell > button").click();
                    const action = text => [...source.querySelectorAll('[role="status"] button')].find(b => b.textContent.startsWith(text));
                    copy();
                    assert(source.textContent.includes("Sample request 01"), "Copy preview missing");
                    assert(dest.querySelector("select").value === "keep", "Copied before confirming");
                    action("Cancel").click();
                    assert(dest.querySelector("select").value === "keep", "Cancel changed a line");
                    enter(money.querySelector("select"), "keep");
                    copy();
                    assert(source.querySelector("details").textContent.includes("second person"), "Must skip money");
                    action("Copy to ").click();
                    assert(money.querySelector("select").value === "keep", "Conditional step counted on money");
                    action("Undo copy").click();
                    assert(dest.querySelector("select").value === "keep" && !action("Undo copy"), "Undo failed");
                    copy();
                    action("Copy to ").click();
                    assert(dest.querySelector("[data-approval-field=limit]").value === "500", "Copied limit");
                    const otherField = dest.querySelector("[data-approval-field=limit]");
                    for (let n = 501; n <= 520; n++) enter(limit, String(n));
                    assert(!action("Undo copy"), "Undo survived another edit");
                    assert(cards.every(card => card.isConnected) && otherField.isConnected, "Rebuilt unrelated controls");
                    assert(doc.documentElement.scrollWidth <= 387, "Open editor overflow");
                    submit.click();
                    await wait(() => !get("[data-pack-change]").hidden && !submit.disabled);
                    assert(get("[data-pack-content]").textContent.includes("520"), "Preview missed last choice");
                    get("[data-pack-change]").click();
                    assert(limit.isConnected && limit.value === "520", "Edit lost a choice");
                    frame.style.width = "1440px";
                    const header = get(".cs-leave-header");
                    await wait(() => header.offsetHeight && frame.contentWindow.innerWidth === 1440);
                    cards[30].scrollIntoView({block: "center"});
                    await new Promise(resolve => frame.contentWindow.requestAnimationFrame(resolve));
                    const bar = get(".pbgs-top").getBoundingClientRect();
                    assert(Math.abs(header.getBoundingClientRect().top - Math.max(0, bar.bottom)) < 1,
                        "Rows can show between page bar and header");
                    frame.remove();
                    console.log("test successful");
                })();
            """ % (self.q.id, money.id, dest.id), cookies={'session_id': cookie}, timeout=120)
        saved = next(r for r in self.reopen()['routes'] if r['id'] == self.q.id)
        self.assertEqual(saved['value']['limit']['value'], 520)
        self.assertEqual(saved['value']['limit']['currency'], self.plan.company_id.currency_id.name)

    def test_client_rechecks_claim_payment(self):
        if 'pb.expense.pay.setup' not in self.env:
            self.skipTest('Claim payments are optional.')
        company = self.plan.company_id
        company.pb_claims_paid_by = 'finance'
        self._record_client_match('ex_07', dict(paid_by='finance'))
        company.pb_claims_paid_by = 'payrun'
        self._check_reopened_match()

    def test_client_rechecks_claim_over_limit(self):
        if 'pb.expense.allowance' not in self.env:
            self.skipTest('Claim limits are optional.')
        company = self.plan.company_id
        company.pb_expense_allow_over = False
        self._record_client_match('ex_03', dict(allow_over='no'))
        company.pb_expense_allow_over = True
        self._check_reopened_match()

    def test_client_rechecks_trip_cost_name(self):
        if 'pb.trip.expense.category' not in self.env:
            self.skipTest('Trips are optional.')
        cost = self.env['pb.trip.expense.category'].create(dict(name='Example tolls'))
        self._record_client_match('ex_05', dict(rows=[dict(name=cost.name)]))
        cost.name = 'New tolls'
        self._check_reopened_match()

    def test_client_rechecks_year_limit(self):
        if 'pb.expense.allowance' not in self.env:
            self.skipTest('Claim limits are optional.')
        company = self.plan.company_id
        kind = self.plan.env['product.product'].create(dict(name='Example tickets', company_id=company.id,
                                                             can_be_expensed=True, standard_price=0))
        limit = self.plan.env['pb.expense.allowance'].create(dict(product_id=kind.id, year=2028, amount=0))
        self._record_client_match('ex_02', dict(rows=[dict(kind=kind.id, year=2028, amount=0,
                                                           currency=company.currency_id.name)]))
        limit.active = False
        self._check_reopened_match()

    def _setup_form(self, key, values, *, previous=None):
        self.q = self.plan.env.ref('pb_client_setup.q_' + key)
        pack = self.q._pack()
        if not pack.available():
            self.skipTest('The owning app is optional.')
        view = self.open_question()
        self.assertEqual(view['setup_form'], pack.name)
        self.assertTrue(view['company_answer'] and view['local_only'])
        self.assertFalse(view['request_option'])
        self.assertEqual([step['id'] for step in view['steps']], [k for k in pack.fields if k != 'lang'])
        if previous:
            self.change('pack_edit_many', changes=previous)
        self.change('pack_edit_many', changes=values)
        draft = self.reopen()
        self.assertFalse(draft['confirmed'])
        review = self.change('pack_submit_many', changes=values)
        self.assertTrue(review['complete'] and review['lines'])
        self.assertFalse(review['example'])
        self.assertTrue(self.change('pack_confirm')['confirmed'])
        saved = self.reopen()
        self.assertTrue(saved['confirmed'] and saved['private_review'] and saved['lines'])
        self.assertFalse(saved['saved'] or saved['before_lines'] or saved['after_lines'])
        self.assertTrue(self.change('pack_change')['editing'])
        self.assertEqual(self.change('pack_keep')['value'], saved['value'])
        return saved

    def test_setup_switches_keep_lookup_and_clear_unused_limits(self):
        for key, values, previous, expected in [
                ('ws_16', dict(look='', prepare='no'), dict(look='yes'), dict(prepare=False)),
                ('ws_17', dict(on='no', person_day='', company_day=''),
                 dict(on='yes', person_day='4', company_day='20'), dict(on=False)),
                ('in_07', dict(on='yes'), None, dict(on=True)),
                ('cm_03', dict(owner=False), None, dict(owner=False))]:
            with self.subTest(key=key):
                saved = self._setup_form(key, values, previous=previous)
                self.assertEqual(saved['value'], expected)

    def test_setup_learning_answers(self):
        for key, values in [
                ('le_09', dict(reminders='yes', manager_days='17', hr_days='45')),
                ('le_10', dict(cert_reminders='no', renew_before='72')),
                ('le_11', dict(enforce_cap='12')),
                ('le_12', dict(feedback_on='yes', followup_on='yes', followup_days='8')),
                ('le_13', dict(report_pack='yes', report_pack_period='weekly',
                               report_pack_email='learning@example.invalid')),
                ('le_16', dict(guide='yes')), ('le_01', None)]:
            with self.subTest(key=key):
                if values is None:
                    pack = self.plan.env.ref('pb_client_setup.q_le_01')._pack()
                    if not pack.available():
                        self.skipTest('Country courses are optional.')
                    values = dict.fromkeys(pack.fields, 'no')
                saved = self._setup_form(key, values)
                self.assertEqual(set(saved['value']), set(values))

    def test_setup_hiring_answers(self):
        for key, values in [
                ('hi_13', dict(people=[])),
                ('hi_16', dict(rows=[dict(kind='todo', owner='hr', title='Prepare a desk', days=-1)])),
                ('op_05', dict(trigger='on_accept', auto_invite='no', place='Front desk', bring='Work pass')),
                ('op_02', dict(line_managers_move='yes', note_sharing='no', interview_lock='yes')),
                ('op_07', dict(months='3'))]:
            with self.subTest(key=key):
                saved = self._setup_form(key, values)
                if key == 'hi_16':
                    self.assertEqual(saved['value']['rows'][0]['days'], -1)
                    self.assertEqual(saved['value']['lang'], self.user.lang)
                self.assertNotIn('signoff_advisory', str(saved))

    def test_setup_hiring_matches_a_person_in_this_company(self):
        user = self.env['res.users'].with_context(no_reset_password=True).create(dict(
            name='Example Recruiter', login='recruiter-test@example.invalid',
            company_id=self.plan.company_id.id, company_ids=[Command.set(self.plan.company_id.ids)]))
        row = dict(country=False, recruiter=user.login, standin=user.name, lead=False,
                   start='2031-04-01', end='2031-04-03')
        saved = self._setup_form('hi_01', dict(rows=[row]))
        self.assertEqual(saved['value']['rows'], [dict(row, recruiter=user.id, standin=user.id)])
        choices = saved['steps'][0]['choices']
        self.assertEqual(choices['names'], {str(user.id): user.name})
        self.assertNotIn(user.login, str(saved['lines']))
        for text in ('Stand-in for the talent lead', "Talent lead's first day away", "Talent lead's last day away",
                     '1 Apr 2031', '3 Apr 2031'):
            self.assertIn(text, str(saved['lines']))
        self.assertNotIn(row['start'], str(saved['lines']))

    def test_setup_review_form_year_and_date(self):
        if 'pb.review.form' not in self.env:
            self.skipTest('Review forms are optional.')
        year = self.plan.env['pb.goal.cycle'].create(dict(name='Example year', company_id=self.plan.company_id.id,
            date_start='2031-01-01', date_end='2031-12-31'))
        self.plan.env['pb.review.form'].create(dict(cycle_id=year.id))
        cycle = str(year.id)
        scores = self._setup_form('ta_05', dict(cycle=cycle, share_goals='52', share_skills='33', share_questions='15'))
        self.assertIn(year.name, str(scores['lines']))
        saved = self._setup_form('ta_06', dict(cycle=cycle, reveal='manager_done', reveal_date=''),
                                 previous=dict(cycle=cycle, reveal='date', reveal_date='2031-05-01'))
        self.assertFalse(saved['value']['reveal_date'])
        self.assertNotIn('2031-05-01', str(saved['lines']))
        self.assertIn('End-of-year review', str(saved['lines']))
        self.assertIn(year.name, str(saved['lines']))

    def test_supplier_and_wall_notes_have_no_settings_write(self):
        for key, action, value in [
                ('ws_21', 'pb_vendor_access.action_pb_vendors_board', 'Example supplier'),
                ('ta_10', 'pb_home_hub.action_pb_home_hub', 'Work anniversaries')]:
            with self.subTest(key=key):
                question = self.plan.env.ref('pb_client_setup.q_' + key)
                self.assertFalse(question._pack())
                answer = self.plan.with_user(self.user)._save_answer(
                    question.id, 0, 'save', dict(rows=[{'0': value}]))
                row = next(item for item in self.plan.review_settings()['rows'] if item['id'] == answer.id)
                self.assertTrue(row['settings_note'] and row['read_only'])
                self.assertEqual(row['kind'], 'manual')
                self.assertIn(value, row['text'])
                if self.env.ref(action, raise_if_not_found=False):
                    self.assertEqual(row['link']['label'], 'Open in settings')
                    self.assertEqual(row['link']['action'], action)
                else:
                    self.assertFalse(row['link']['action'])
