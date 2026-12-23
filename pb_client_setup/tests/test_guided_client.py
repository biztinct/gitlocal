"""Client route checks for the guided answers, including evidence and revisions."""
import json
from secrets import token_urlsafe
from unittest.mock import patch

from lxml import html

from odoo import Command
from odoo.tests import HttpCase, tagged

from .common import start_pay_scheme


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
            'name': 'Fern Lake', 'login': 'guided-client@example.invalid', 'password': cls.password,
            'company_id': cls.plan.company_id.id, 'company_ids': [Command.set(cls.plan.company_id.ids)],
            'group_ids': [Command.set(cls.env.ref('pb_client_setup.group_cs_client').ids)]})
        cls.contact = cls.env['pb.cs.contact'].create({
            'plan_id': cls.plan.id, 'email': cls.user.login, 'name': cls.user.name, 'user_id': cls.user.id})
        cls.plan.main_contact_id = cls.contact
        cls.q = cls.env.ref('pb_client_setup.q_py_02')

    def open_question(self):
        if self.q.bank_key == 'PY-02':
            start_pay_scheme(self.plan)
        self.authenticate(None, None)
        login = html.fromstring(self.url_open('/web/login').content)
        self.url_open('/web/login', data={
            'login': self.user.login, 'password': self.password,
            'csrf_token': login.xpath('//input[@name="csrf_token"]/@value')[0],
            'redirect': '/client-setup'})
        self.page_url = '/client-setup/answers?question=%s' % self.q.id
        return self.reopen()

    def reopen(self):
        doc = html.fromstring(self.url_open(self.page_url).content)
        self.csrf = doc.xpath('//input[@name="csrf_token"]/@value')[0]
        self.revision = int(doc.xpath('//body/@data-revision')[0])
        view = json.loads(doc.xpath('//*[@data-pack-view]/@data-pack-view')[0])
        self.edit_token = {key: view[key] for key in ('edit_id', 'edit_revision')}
        return view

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
        self.assertFalse(doc.xpath('//a[@href=$url]', url=url))
        self.assertEqual(self.url_open(url).status_code, 403)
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
        self.assertEqual(self.plan._welcome(self.contact)['total'], before + 1)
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
        self.assertEqual(self.plan._welcome(self.contact)['total'], total)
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
            self.assertFalse(view['words'])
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
        self.assertTrue(doc.xpath('//*[@data-pack-read-files]'))
        self.assertIn('sample.txt', doc.text_content())
        self.reopen()
        self.change('pack_words', words='More details', step='rule')
        self.assertTrue(self.plan._topic_files(self.contact).filtered(lambda file: file.name == 'sample.txt'))

    def test_already_and_saved_status(self):
        from ..models.packs import Payday
        self.open_question()
        value = {'rule': 'fixed', 'day': 25}
        self.change('pack_submit', changes={'rule': 'fixed'})
        self.change('pack_submit', changes={'day': 25})
        with patch.object(Payday, 'blocked', return_value=False), patch.object(
                Payday, 'current', return_value=value), patch.object(Payday, 'target_ids', return_value=[]):
            self.assertEqual(self.change('pack_confirm')['status'], 'Already set this way')
            self.assertEqual(self.reopen()['status'], 'Already set this way')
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
            response = self.url_open('/client-setup/language', data={
                'csrf_token': self.csrf, 'lang': lang, 'stage': 'answers', 'question': self.q.id})
            doc = html.fromstring(response.content)
            labels = json.loads(doc.xpath('//*[@data-pack-labels]/@data-labels')[0])
            self.assertEqual(labels['submit'], submit)
            self.assertEqual(labels['documents'], documents)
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

    def test_browser_guided_layout_at_three_widths(self):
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
                for (const width of [1440, 768, 390]) {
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
                        if (width <= 500) {
                            check(rail.getClientRects().length === 0, 'Phone rail is hidden');
                            const mobile = doc.querySelector('.cs-mobile-questions');
                            check(mobile.getBoundingClientRect().height > 0, 'Phone question position is visible');
                            mobile.querySelector('[data-view-all]').click();
                            check(doc.querySelector('.cs-all-questions').open, 'Phone question list opens');
                            doc.querySelector('[data-close-all]').click();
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
