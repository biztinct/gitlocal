"""Start pack through the actual upload, answer and review services."""
import json
from io import BytesIO
from secrets import token_urlsafe
from unittest.mock import patch

from lxml import html
from openpyxl import load_workbook
from psycopg2 import OperationalError

from odoo import Command
from odoo.exceptions import AccessError, UserError
from odoo.tests import HttpCase, tagged

from ..models import start_changes, start_pack
from ..released import value_key
from .test_start_pack import HEADER, packed, workbook
from .test_time_packs import TimePackCase


PEOPLE = ['PE-02', 'PE-17', 'WF-08']
CALENDAR = ['WF-01', 'WF-05']
CREATED = ['PE-01', 'PE-03', 'PE-04', 'PE-05', 'PE-06', 'OP-15']
COLUMNS = HEADER + ['Part of', 'Job title', 'Job level', 'Cost centre code', 'Cost centre name',
                    'Workplace', 'Contract type', 'Late rule group', 'Clock number']


@tagged('post_install', '-at_install')
class TestStartFill(TimePackCase, HttpCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env['ir.config_parameter'].sudo().set_param('pb_tenancy.seat_limit', '0')
        cls.company.country_id = cls.env.ref('base.vn')
        cls.plan.mode = 'client'
        cls.password = token_urlsafe(28)
        cls.user = cls.env['res.users'].with_context(no_reset_password=True).create(dict(
            name='File reader', login='fill-reader@example.invalid', password=cls.password, lang='en_US',
            company_id=cls.company.id, company_ids=[Command.set(cls.company.ids)],
            group_ids=[Command.set(cls.env.ref('pb_client_setup.group_cs_client').ids)]))
        cls.contact = cls.env['pb.cs.contact'].create(dict(
            name=cls.user.name, email=cls.user.login, user_id=cls.user.id, plan_id=cls.plan.id))
        cls.plan.main_contact_id = cls.contact
        cls.client = cls.env['pb.cs.plan'].with_user(cls.user)
        cls.contract = cls.env['hr.contract.type'].create(dict(name='Workshop contract'))
        cls.answers = cls.env['pb.cs.answer'].sudo().with_company(cls.company)

    def _login(self):
        self.assertTrue(self.user.share)
        self.authenticate(None, None)
        login = html.fromstring(self.url_open('/web/login').content)
        self.url_open('/web/login', data=dict(login=self.user.login, password=self.password,
            csrf_token=login.xpath('//input[@name="csrf_token"]/@value')[0], redirect='/client-setup'))

    def _saved(self):
        return {a.question_id.bank_key: a for a in self.answers.search([('plan_id', '=', self.plan.id)])}

    def _people(self, site='Warehouse', filename='Staff.xlsx'):
        rows = [
            ['FF-01', 'Linh Tran', 'Packing', '', 'Operations', 'Fill lead', 'Senior fill',
             'FC1', 'Packing unit', 'Office', self.contract.name, 'Manager', '77101'],
            ['FF-02', 'Alex Vale', 'Packing', 'FF-01', 'Operations', 'Fill operator', 'Junior fill',
             'FC1', 'Packing unit', site, self.contract.name, 'Worker', '77102'],
            ['FF-03', 'Mai Lake', 'Packing', 'FF-01', 'Operations', 'Fill operator', 'Junior fill',
             'FC1', 'Packing unit', site, '', 'Worker', '77103'],
        ]
        result = self.client._start_upload('people', filename, workbook(rows, COLUMNS))
        self.assertFalse(result.problems)
        return result

    def _calendar(self, title='Closure', shift='Evening', extra=None):
        book = load_workbook(BytesIO(self.client._start_template('calendar')))
        days, shifts = book.worksheets[1:]
        if days.max_row > 3:
            days.delete_rows(4, days.max_row - 3)
        days.append([title, '2028-04-13', '2028-04-14', 'Company closure'])
        if extra:
            days.append(extra)
        shifts.append([shift, '17:00', '01:00', 30])
        return self.client._start_upload('calendar', 'Calendar.xlsx', packed(book))

    def _assert_filled(self, answer, upload, checked=False):
        self.assertEqual(answer.fill_upload_id, upload)
        self.assertEqual(answer.answered_by, self.user)
        self.assertEqual(answer.state, 'answered')
        self.assertEqual(answer.current_value_key, value_key(answer.value))
        self.assertEqual(answer._awaiting_confirmation(), not checked)
        if not checked:
            self.assertEqual(answer.sheet_revision, answer.revision)
            self.assertEqual(answer.sheet_filename, upload.name)
        self.assertEqual(answer.question_id._clean_answer(answer.value or {}), answer.value or {})

    def _review(self):
        info = self.service.review_settings()
        return info['token'], {r['id']: r for r in info['rows']}

    def test_read_then_confirm_and_review_all_eleven(self):
        empty = self.client._start_page()
        self.assertEqual((empty['filled'], empty['fillable']), (0, 11))
        people = self._people()
        self.assertEqual(set(self._saved()), set(PEOPLE))
        calendar = self._calendar()
        self.assertFalse(calendar.problems)
        answers = self._saved()
        self.assertEqual(set(answers), set(PEOPLE + CALENDAR))
        for key in PEOPLE + CALENDAR:
            self._assert_filled(answers[key], people if key in PEOPLE else calendar)
        self.assertEqual(answers['PE-02'].value, {'rows': [{'0': 'Warehouse'}]})
        self.assertEqual([r['0'] for r in answers['PE-17'].value['rows']], [self.contract.name])
        self.assertEqual({n: r['group'] for r in answers['WF-08'].value['rows'] for n in r['people']},
                         {'Linh Tran': 'manager', 'Alex Vale': 'worker', 'Mai Lake': 'worker'})
        self.assertEqual(answers['WF-05'].value['rows'], [
            dict(name='Closure', date='2028-04-13', date_to='2028-04-14', kind='company')])
        self.assertEqual(answers['WF-01'].value['rows'], [
            dict(name='Evening', start='17:00', end='01:00', break_minutes=30)])
        self.assertFalse(self.env['hr.employee'].search([('company_id', '=', self.company.id)]))
        self.assertEqual(self.client._start_page()['filled'], 5)
        self.assertTrue(self.client.start_pack_action(people.id, people.revision, 'confirm'), people.problems)
        answers = self._saved()
        self.assertEqual(set(answers), set(PEOPLE + CALENDAR + CREATED))
        for key in CREATED:
            self._assert_filled(answers[key], people, checked=key != 'PE-05')
        for key in PEOPLE + CALENDAR:
            self.assertTrue(answers[key]._awaiting_confirmation())
        self.assertEqual(answers['PE-01'].value['rows'], [
            {'0': 'Operations', '1': ''}, {'0': 'Packing', '1': 'Operations'}])
        self.assertEqual(answers['PE-03'].value['rows'], [
            dict(job='Fill lead', level='Senior fill'), dict(job='Fill operator', level='Junior fill')])
        team = self.env['hr.department'].search([('company_id', '=', self.company.id), ('name', '=', 'Packing')])
        self.assertEqual(answers['PE-04'].value['rows'], [dict(code='FC1', name='Packing unit', team=team.id)])
        self.assertEqual([(r['0'], r['1']) for r in answers['PE-05'].value['rows']],
                         [('Alex Vale', 'Linh Tran'), ('Mai Lake', 'Linh Tran')])
        self.assertEqual(answers['OP-15'].value['rows'][1], {'0': '77102', '1': 'FF-02'})
        file = answers['PE-06'].file_ids.attachment_id
        self.assertEqual((file.res_model, file.res_id, file.company_id, file.public),
                         ('pb.cs.answer', answers['PE-06'].id, self.company, False))
        self.assertNotEqual(file, people.attachment_id)
        self.assertEqual(file.raw, people.attachment_id.raw)
        _, review = self._review()
        for key in CREATED:
            row = review[answers[key].id]
            if key == 'PE-05':
                self.assertTrue(row['needs_confirmation'])
                continue
            self.assertEqual(row['kind'], 'start_pack')
            self.assertEqual(row['blocked'], 'Created by the start pack')
            self.assertTrue(row['read_only'])
        document = self.client._document(*self.client._document_actor())
        by_question = {r['question']: r for r in document['lines'] if r.get('question')}
        for key in CREATED:
            line = by_question[answers[key].question_id.id]
            self.assertEqual((line['kind'], line['note']), ('set', 'Set from your People file'), key)
        page = self.client._start_page()
        self.assertEqual((page['filled'], page['fillable']), (11, 11))
        self.assertEqual(set(self.plan._plan_questions().filtered(
            lambda q: q._answer_band()[0] == 'files').mapped('bank_key')), set(answers))

    def test_unchecked_is_blocked_for_individual_and_batch_apply(self):
        self._people()
        self._calendar()
        answers = self._saved()
        before = self.env['hr.shift.template'].search([('company_id', '=', self.company.id)])
        for key in PEOPLE + CALENDAR:
            a = answers[key]
            token, review = self._review()
            row = review[a.id]
            self.assertTrue(row['needs_confirmation'], key)
            label = 'Calendar' if key in CALENDAR else 'People'
            self.assertIn(a.fill_upload_id.name, row['source'])
            self.assertIn("From the client's %s file — the client has not checked this." % label, row['source'])
            self.assertIn('confirm this answer first', row['blocked'])
            with self.assertRaisesRegex(UserError, 'confirm this answer first'):
                self.service.change_review(token, 'apply', a.id)
            if a.question_id._pack():
                with self.assertRaisesRegex(UserError, 'confirm this answer first'):
                    self.service._change_pack_answer(a.question_id.id, a.revision, 'pack_confirm', {})
            else:
                self.assertIn("the client has not checked this", row['source'])
                with self.assertRaisesRegex(UserError, 'confirm this answer first'):
                    self.service.change_review(token, 'accept', a.id)
            self.assertTrue(a._awaiting_confirmation())
        result = self.service.change_review(self._review()[0], 'update', value=[answers['WF-01'].id])
        self.assertEqual(result['batch_summary'], dict(saved=0, not_saved=1))
        self.assertEqual(self.env['hr.shift.template'].search([('company_id', '=', self.company.id)]), before)
        self.assertFalse(self.env['pb.cs.requirement'].search([
            ('answer_id', 'in', [a.id for a in answers.values()]), ('decision', '=', 'updated')]))

    def test_replacement_only_refreshes_unchanged_unchecked_values(self):
        first = self._people()
        self._calendar()
        answers = self._saved()
        original = answers['PE-02']
        second = self._people('East', 'East.xlsx')
        self.assertEqual(original, self._saved()['PE-02'])
        self.assertEqual((original.revision, original.value['rows'][0]['0']), (2, 'East'))
        self._assert_filled(original, second)
        self.assertFalse(first.current)
        self.client._save_answer(original.question_id.id, original.revision, 'save', original.value)
        self.assertFalse(original._awaiting_confirmation())
        edited = answers['PE-17']
        self.client._save_answer(edited.question_id.id, edited.revision, 'save', {'rows': [{'0': 'Personal choice'}]})
        shift = answers['WF-01']
        self.client._change_pack_answer(shift.question_id.id, shift.revision, 'pack_confirm', {})
        self.assertFalse(shift._awaiting_confirmation())
        protected = [(a, a.revision, a.value, a.fill_upload_id) for a in (original, edited, shift)]
        third = self._people('West')
        new_calendar = self._calendar('New closure', 'Morning')
        for answer, revision, value, source in protected:
            self.assertEqual((answer.revision, answer.value, answer.fill_upload_id), (revision, value, source))
        self._assert_filled(answers['WF-08'], third)
        self._assert_filled(answers['WF-05'], new_calendar)
        self.assertEqual(answers['WF-05'].value['rows'][0]['name'], 'New closure')
        _, review = self._review()
        self.assertNotIn('has not checked', review[original.id]['source'])
        self.assertFalse(review[shift.id].get('needs_confirmation'))

    def test_edited_value_with_current_file_mark_is_not_replaced(self):
        first = self._people()
        edited = self._saved()['PE-02']
        original_key = edited.current_value_key
        edited.write(dict(value={'rows': [{'0': 'Changed by the reader'}]}))
        self.assertNotEqual(edited.current_value_key, original_key)
        self.assertTrue(edited._awaiting_confirmation())
        self._people('West')
        self.assertEqual((edited.value, edited.fill_upload_id, edited.revision),
                         ({'rows': [{'0': 'Changed by the reader'}]}, first, 1))

    def test_existing_answers_omissions_and_team_choices(self):
        other = self.env['hr.department'].with_company(self.other).create(dict(
            name='Other team', company_id=self.other.id))
        department = self.env.ref('pb_client_setup.q_pe_01')
        existing = self.client._save_answer(department.id, 0, 'save', {'rows': [{'0': 'My team'}]})
        self.plan.omitted_ids |= self.env.ref('pb_client_setup.q_pe_17')
        u = self._people()
        self.assertTrue(self.client.start_pack_action(u.id, u.revision, 'confirm'), u.problems)
        self.assertEqual((existing.revision, existing.value), (1, {'rows': [{'0': 'My team'}]}))
        self.assertFalse(existing.fill_upload_id)
        self.assertNotIn('PE-17', self._saved())
        answer = self._saved()['PE-04']
        pack = self.service.env['pb.cs.question'].browse(answer.question_id.id)._pack()
        choices = pack.choices(self.company)['teams']
        self.assertIn(answer.value['rows'][0]['team'], choices)
        self.assertNotIn(other.id, choices)
        with self.assertRaises(UserError):
            pack.clean(dict(rows=[dict(team=other.id, code='FC1', name='Packing unit')]))
        again = self._people('West')
        self.assertTrue(self.client.start_pack_action(again.id, again.revision, 'confirm'), again.problems)
        self.assertEqual((answer.fill_upload_id, answer.revision), (again, 2))

    def test_invalid_cleaned_row_is_an_upload_problem(self):
        bad = self._calendar(extra=['Too long', '2028-05-01', '2028-06-15', 'Company closure'])
        self.assertEqual(bad.state, 'problems')
        self.assertEqual([p['row'] for p in bad.problems], [5])
        self.assertIn('31 days', bad.problems[0]['message'])
        self.assertFalse(self._saved())
        bad = self.client._start_upload('people', 'Roles.xlsx', workbook(
            [['FF-01', 'Ari', 'Packing', 'x' * 129, 'Junior']],
            HEADER[:3] + ['Job title', 'Job level']))
        self.assertEqual(bad.state, 'problems')
        self.assertEqual([p['row'] for p in bad.problems], [2])
        self.assertFalse(self._saved())

    def test_cost_centre_cleaning_failure_found_at_read(self):
        # Valid in the People file but a typed cost centre answer allows only 256 characters.
        u = self.client._start_upload('people', 'Units.xlsx', workbook([
            ['FF-01', 'Ari', 'Packing', 'FC3', 'x' * 257]],
            HEADER[:3] + ['Cost centre code', 'Cost centre name']))
        self.assertEqual(u.state, 'problems')
        with self.assertRaisesRegex(UserError, 'Check the file'):
            self.client.start_pack_action(u.id, u.revision, 'confirm')
        self.assertEqual([p['row'] for p in u.problems], [2])
        self.assertFalse(u.confirmed_by or u.created or self._saved())
        for model in ('hr.department', 'hr.employee', 'pb.cost.centre'):
            self.assertFalse(self.env[model].search([('company_id', '=', self.company.id)]))

    def test_empty_removes_mark_and_keeps_file(self):
        u = self._people()
        self._calendar()
        for key in ('PE-02', 'WF-05'):
            a = self._saved()[key]
            original = a.fill_upload_id
            self.client._save_answer(a.question_id.id, a.revision, 'start_empty')
            self.assertFalse(a.fill_upload_id or a.sheet_revision or a.sheet_filename or a.value or a.current_value_key)
            self.assertFalse(a._awaiting_confirmation())
            self.assertEqual(a.state, 'open')
            self.assertTrue(self.client._start_download(original.id).raw)
        self.assertEqual(self.client._start_page()['filled'], 3)
        self._people('East')
        self.assertFalse(self._saved()['PE-02'].value)
        self.assertTrue(u.attachment_id.exists())

    def test_rematching_and_live_protection(self):
        u = self.client._start_upload('people', 'Team.xlsx', workbook(
            [['FF-01', 'Linh', 'Packing', 'East']], HEADER[:3] + ['Room']))
        self.assertFalse(self._saved())
        self.client._start_rematch(u.id, u.revision, dict(u.columns, Room='workplace'))
        a = self._saved()['PE-02']
        self._assert_filled(a, u)
        self.env['ir.config_parameter'].sudo().set_param('pb_settings.live', '1')
        with self.assertRaisesRegex(UserError, 'live'):
            self.client._save_answer(a.question_id.id, a.revision, 'start_empty')
        with self.assertRaisesRegex(UserError, 'live'):
            self.client._save_answer(a.question_id.id, a.revision, 'save', a.value)
        self.assertTrue(a._awaiting_confirmation())

    def test_http_labels_checks_and_start_empty(self):
        self._people()
        self._calendar()
        self._login()
        answers = self._saved()

        def page(answer):
            response = self.url_open('/client-setup/answers', params={'question': answer.question_id.id})
            self.assertEqual(response.status_code, 200)
            return html.fromstring(response.content.decode())

        for key, action, label in [('PE-02', 'save', 'People'), ('WF-01', 'pack_confirm', 'Calendar'),
                                   ('WF-05', 'start_empty', 'Calendar')]:
            answer = answers[key]
            doc = page(answer)
            self.assertIn('From your files', doc.xpath(
                '//nav[@id="cs-questions"]//div[@class="cs-band-heading"]/text()'))
            self.assertEqual(doc.xpath('string(//*[@data-start-pending])').strip(),
                             'From your %s file · not checked yet' % label)
            self.assertEqual(doc.xpath('//small[@data-status-id=$key]/text()', key=str(answer.question_id.id)),
                             ['Filled, please check'])
            self.assertTrue(doc.xpath('//button[@data-action="start_empty"]'))
            if action == 'save':
                self.assertEqual(doc.xpath('//button[@data-start-check]/text()'), ['Looks right'])
            else:
                labels = json.loads(doc.xpath('//*[@data-pack-labels]/@data-labels')[0])
                self.assertEqual(labels['confirm'], 'Looks right')
                self.assertEqual(doc.xpath('//button[@data-start-guided]/text()'), ['Looks right'])
                self.assertTrue(doc.xpath('//button[@data-start-guided]/following-sibling::button[@data-action="start_empty"]'))
            post = dict(question=answer.question_id.id, action=action, revision=answer.revision,
                        csrf_token=doc.xpath('//input[@name="csrf_token"]/@value')[0],
                        column_signature=answer.question_id._column_signature(),
                        value=json.dumps(answer.value if action == 'save' else {}))
            response = self.url_open('/client-setup/answers/save', data=post)
            self.assertEqual(response.status_code, 200, response.text[:300])
            self.assertFalse(response.json()['start_unchecked'])
            refreshed = page(answer)
            self.assertFalse(refreshed.xpath('//*[@data-start-pending or @data-start-check or @data-action="start_empty"]'))
            if action == 'start_empty':
                self.assertFalse(refreshed.xpath('//*[@data-start-checked]'))
            else:
                self.assertEqual(refreshed.xpath('string(//*[@data-start-checked])').strip(),
                                 'From your %s file · checked' % label)
            self.assertEqual(self.url_open('/client-setup/answers/save', data=post).status_code, 409)

    def test_assigned_scope_and_draft_are_protected(self):
        self._calendar()
        a = self._saved()['WF-01']
        changed = dict(name='My shift', start='08:00', end='16:30', break_minutes=45)
        self.client._change_pack_answer(a.question_id.id, a.revision, 'pack_edit', {'changes': {'rows': [changed]}})
        self.assertEqual(a.state, 'open')
        self.assertTrue(a._awaiting_confirmation())
        original = (a.revision, a.value, a.fill_upload_id)
        self._calendar('New office day', 'New shift')
        self.assertEqual((a.revision, a.value, a.fill_upload_id), original)
        self.assertEqual(a.value['rows'][0]['name'], 'My shift')
        self.plan.main_contact_id = self.env['pb.cs.contact'].create(dict(
            plan_id=self.plan.id, name='Other reader', email='fill-other@example.invalid'))
        with self.assertRaises(AccessError):
            self.client._save_answer(a.question_id.id, a.revision, 'start_empty')
        self.assertFalse(self.client._start_page()['filled'])
        self._people()
        self.assertNotIn('PE-02', self._saved())

    def _confirm(self, upload):
        self.assertTrue(self.client.start_pack_action(upload.id, upload.revision, 'confirm'), upload.problems)

    def _undo(self, upload):
        self.assertTrue(self.service.start_pack_action(upload.id, upload.revision, 'undo'))

    def _other_contact(self):
        user = self.env['res.users'].with_context(no_reset_password=True).create(dict(
            name='Second contact', login='fill-second@example.invalid',
            company_id=self.company.id, company_ids=[Command.set(self.company.ids)],
            group_ids=[Command.set(self.env.ref('pb_client_setup.group_cs_client').ids)]))
        return self.env['pb.cs.contact'].create(dict(plan_id=self.plan.id, user_id=user.id,
            name=user.name, email=user.login))

    def test_typed_before_upload_survives_all_five_reading_answers(self):
        values = {
            'PE-02': [{'0': 'South office'}],
            'PE-17': [{'0': 'My contract'}],
            'WF-08': [dict(audience='everyone', group='manager')],
            'WF-01': [dict(name='My morning', start='08:00', end='16:00', break_minutes=30)],
            'WF-05': [dict(name='My day', date='2028-03-01', date_to='2028-03-01', kind='company')],
        }
        typed = {}
        for key, rows in values.items():
            q = self.plan.env.ref('pb_client_setup.q_' + key.lower().replace('-', '_'))
            # A saved late group remains in scope even if the policy later changes.
            if key == 'WF-08':
                self.answers.create(dict(plan_id=self.plan.id, question_id=q.id, state='open'))
            a = self.client._save_answer(q.id, 0, 'confirm' if q._pack() else 'save', dict(rows=rows))
            typed[key] = (a.id, a.value, a.revision)
        u = self._people()
        self._calendar()
        self._confirm(u)
        saved = self._saved()
        for key in PEOPLE + CALENDAR:
            a = saved[key]
            self.assertEqual((a.id, a.value, a.revision), typed[key], key)
            self.assertFalse(a.fill_upload_id)

    def test_independent_guards_on_unchanged_unchecked_answers(self):
        first = self._people()
        agenda = self._calendar()
        saved = self._saved()
        # Change exactly one condition per answer, without moving its revision.
        saved['PE-02'].delegated_to = self._other_contact()
        saved['PE-17'].clarification = 'Please check the trial period.'
        a = saved['WF-01']
        self.env['pb.cs.requirement'].sudo().create(dict(
            answer_id=a.id, revision=a.revision, decision='accepted'))
        a = saved['WF-05']
        attachment = self.env['ir.attachment'].create(dict(name='Note.txt', raw=b'Additional day',
            res_model=a._name, res_id=a.id, company_id=self.company.id))
        self.env['pb.cs.answer.file'].create(dict(answer_id=a.id, attachment_id=attachment.id,
            name=attachment.name, added_revision=a.revision, added_by=self.user.id))
        self._people('New room')
        self._calendar('A different day', 'A different shift')
        for key in ('PE-02', 'PE-17', 'WF-01', 'WF-05'):
            a = self._saved()[key]
            self.assertEqual((a.fill_upload_id, a.revision), (first if key in PEOPLE else agenda, 1), key)
        self.assertTrue(attachment.exists())
        self.assertEqual(self._saved()['WF-08'].revision, 2)

    def test_lost_sources_clear_only_untouched_fills(self):
        u = self._people()
        checked = self._saved()['PE-17']
        self.client._save_answer(checked.question_id.id, checked.revision, 'save', checked.value)
        self.client._start_rematch(u.id, u.revision, dict(u.columns, Workplace=''))
        self.assertNotIn('PE-02', self._saved())
        self.assertIn('WF-08', self._saved())
        self.client._start_upload('people', 'Short.xlsx', workbook([['FF-01', 'Linh', 'Packing']]))
        self.assertEqual(self._saved(), {'PE-17': checked})
        self._calendar()
        book = load_workbook(BytesIO(self.client._start_template('calendar')))
        book.remove(book.worksheets[2])
        book.worksheets[1].append(['Office closed', '2028-03-01'])
        self.client._start_upload('calendar', 'Days.xlsx', packed(book))
        self.assertNotIn('WF-01', self._saved())
        self.assertIn('WF-05', self._saved())

    def test_undo_withdraws_unchanged_answers_and_allows_correction(self):
        first = self._people()
        self._confirm(first)
        before = self._saved()
        copied = before['PE-06'].file_ids.attachment_id
        department = before['PE-04'].value['rows'][0]['team']
        self._undo(first)
        self.assertFalse(self._saved())
        self.assertFalse(copied.exists())
        self.assertTrue(first.attachment_id.exists())
        corrected = self._people('East', 'Corrected.xlsx')
        self._confirm(corrected)
        saved = self._saved()
        self.assertEqual(set(saved), set(PEOPLE + CREATED))
        self.assertTrue(all(a.fill_upload_id == corrected for a in saved.values()))
        self.assertEqual(saved['PE-02'].value['rows'][0]['0'], 'East')
        self.assertNotEqual(saved['PE-04'].value['rows'][0]['team'], department)
        self.assertEqual(saved['PE-06'].file_ids.attachment_id.raw, corrected.attachment_id.raw)

    def test_undo_preserves_client_edits_and_warns(self):
        u = self._people()
        self._confirm(u)
        a = self._saved()['PE-01']
        self.client._save_answer(a.question_id.id, a.revision, 'save', {'rows': [{'0': 'My own department'}]})
        self._undo(u)
        self.assertEqual(self._saved(), {'PE-01': a})
        self.assertFalse(a._start_created())
        self._login()
        page = self.url_open('/client-setup/answers', params={'question': a.question_id.id})
        self.assertIn('The records from Staff.xlsx were removed. Check this answer.', page.text)
        self.assertTrue(a.fill_warning)
        self.assertNotIn('From your People file · checked', page.text)
        self._confirm(self._people('New office'))
        self.assertEqual(a.value['rows'][0]['0'], 'My own department')
        self.assertFalse(a.fill_warning)

    def test_review_and_refresh_notice_revision_files_and_notes(self):
        first = self._people()
        self._confirm(first)
        saved = self._saved()
        saved['PE-01'].revision += 1
        saved['OP-15'].clarification = 'A new clock arrives tomorrow.'
        copied = saved['PE-06'].file_ids.attachment_id
        copied.raw = workbook([['FF-01', 'Linh', 'Office']])
        _, review = self._review()
        for key in ('PE-01', 'OP-15', 'PE-06'):
            self.assertNotEqual(review[saved[key].id]['kind'], 'start_pack', key)
        second = self._people('New office', 'Second.xlsx')
        self._confirm(second)
        for key in ('PE-01', 'OP-15', 'PE-06'):
            self.assertEqual(saved[key].fill_upload_id, first, key)
        for key in ('PE-03', 'PE-04', 'PE-05'):
            self.assertEqual(saved[key].fill_upload_id, second, key)
        self.assertTrue(copied.exists())

    def test_confirm_replaces_unchanged_list_and_clock_values(self):
        first = self._people()
        self._confirm(first)
        initial = self._saved()
        old_copy = initial['PE-06'].file_ids.attachment_id
        book = load_workbook(BytesIO(first.attachment_id.raw))
        book.active['M2'] = '88123'
        second = self.client._start_upload('people', 'Corrected.xlsx', packed(book))
        self._confirm(second)
        self.assertEqual(initial['OP-15'].value['rows'][0]['0'], '88123')
        self.assertFalse(old_copy.exists())
        self.assertEqual(initial['PE-06'].file_ids.attachment_id.raw, second.attachment_id.raw)
        self.assertTrue(initial['PE-06']._start_created())

    def test_700_people_do_not_exceed_answer_size(self):
        rows = [['FF-LEAD', 'Team lead', 'Office', '', '', 'VN']]
        rows.extend([f'FF-{i}', f'Person {i}', 'Office', 'FF-LEAD', str(80000 + i), 'VN'] for i in range(700))
        u = self.client._start_upload('people', 'Large.xlsx', workbook(rows, HEADER + ['Clock number', 'Country of work']))
        self._confirm(u)
        self.assertEqual(len(u.created['hr.employee']), 701)
        answers = self._saved()
        for key in ('PE-05', 'OP-15'):
            answer = answers[key]
            result = answer.value['rows']
            self.assertEqual(len(result), 600)
            self.assertEqual(result[-1], {'0': '…and 101 more people in your People file'})
            self.assertEqual(answer.question_id._clean_answer(answer.value), answer.value)
        reports = answers['PE-05']
        self.assertTrue(reports._start_unchecked())
        self.assertEqual(reports.value['rows'][0], {
            '0': 'Person 0', '1': 'Team lead', '2': self.env.ref('base.vn').with_context(lang='en_US').name,
            '3': 'Office', '4': ''})
        self.assertEqual(answers['OP-15'].value['rows'][598]['1'], 'FF-598')

    def test_analyst_checks_plain_and_guided_and_starts_empty(self):
        self.plan.write(dict(mode='analyst', analyst_id=self.service.env.uid))
        u = self._people()
        self._confirm(u)
        self.assertTrue(set(CREATED) <= self._saved().keys())
        self.assertFalse(self._calendar().problems)
        saved = self._saved()
        plain, guided, empty = (saved[k] for k in ('PE-02', 'WF-01', 'PE-17'))
        with self.assertRaises(AccessError):
            self.client._save_answer(plain.question_id.id, plain.revision, 'save', plain.value)
        other = self.env['pb.cs.plan'].with_company(self.company)
        with self.assertRaisesRegex(UserError, 'Ask the client'):
            other._change_pack_answer(guided.question_id.id, guided.revision, 'pack_confirm', {})
        self.service._save_answer(plain.question_id.id, plain.revision, 'save', plain.value)
        self.service._change_pack_answer(guided.question_id.id, guided.revision, 'pack_confirm', {})
        self.service._save_answer(empty.question_id.id, empty.revision, 'start_empty')
        self.assertFalse(plain._awaiting_confirmation() or guided._awaiting_confirmation())
        self.assertFalse(empty.fill_upload_id or empty.value)
        self.assertEqual(empty.state, 'open')

    def test_contact_reads_main_confirms_missing_questions(self):
        self.plan.main_contact_id = self._other_contact()
        u = self._people()
        self.assertFalse(self._saved())
        main = self.env['pb.cs.plan'].with_user(self.plan.main_contact_id.user_id)
        self.assertTrue(main.start_pack_action(u.id, u.revision, 'confirm'))
        self.assertEqual(set(self._saved()), set(PEOPLE + CREATED))
        for key in PEOPLE:
            self.assertTrue(self._saved()[key]._start_unchecked())

    def test_late_groups_use_whole_teams_and_group_exceptions(self):
        rows = [['A1', 'Ari', 'Office', 'Worker'], ['A2', 'Mai', 'Office', 'Worker'],
                ['B1', 'Bo', 'Stores', 'Manager'], ['B2', 'Jay', 'Stores', 'Worker'],
                ['B3', 'Kim', 'Stores', 'Worker']]
        u = self.client._start_upload('people', 'Groups.xlsx', workbook(rows, HEADER[:3] + ['Late rule group']))
        self.assertEqual(len(self._saved()['WF-08'].value['rows']), 2)
        self._confirm(u)
        office = self.plan.env['hr.department'].search([('company_id', '=', self.company.id), ('name', '=', 'Office')])
        result = self._saved()['WF-08'].value['rows']
        self.assertEqual(len(result), 3)
        self.assertIn(dict(audience='departments', departments=office.ids, people=[], group='worker'), result)
        self.assertIn(dict(audience='names', departments=[], people=['Jay', 'Kim'], group='worker'), result)
        self.assertIn(dict(audience='names', departments=[], people=['Bo'], group='manager'), result)

    def test_unrepresentable_late_groups_skip_only_that_answer(self):
        rows = [['FF-01', 'Ari', 'Packing', 'Office', 'Worker'],
                ['FF-02', 'a' * 201, 'Packing', 'Office', 'Manager']]
        u = self.client._start_upload('people', 'Names.xlsx', workbook(
            rows, HEADER[:3] + ['Workplace', 'Late rule group']))
        self.assertFalse(u.problems)
        self.assertEqual(u.summary['fill_notices'], ['long'])
        self._confirm(u)
        self.assertEqual(len(u.created['hr.employee']), 2)
        self.assertNotIn('WF-08', self._saved())
        self.assertIn('PE-02', self._saved())

    def test_company_cost_centre_clash_skips_only_the_answer(self):
        self.env['pb.cost.centre'].create(dict(name='Existing', code='Other', company_id=self.company.id))
        u = self.client._start_upload('people', 'Centres.xlsx', workbook(
            [['FF-01', 'Ari', 'Packing', 'Existing', 'Packing costs']],
            HEADER[:3] + ['Cost centre code', 'Cost centre name']))
        self.assertFalse(u.problems)
        self._confirm(u)
        self.assertEqual(u.summary['fill_notices'], ['centre'])
        self.assertNotIn('PE-04', self._saved())
        self.assertIn('PE-06', self._saved())

    def test_unchecked_progress_in_list_and_start_pack(self):
        questions = self.env.ref('pb_client_setup.q_pe_02') | self.env.ref('pb_client_setup.q_pe_17')
        self.plan.omitted_ids = self.plan._plan_questions() - questions
        self._people()
        self.assertEqual(self.client._start_page()['needed'], 2)
        self._login()

        def counts():
            doc = html.fromstring(self.url_open('/client-setup/answers').content)
            return doc.xpath('//nav[@id="cs-questions"]/details/summary/small/text()')

        self.assertEqual(counts(), ['2 questions'])
        a = self._saved()['PE-02']
        page = html.fromstring(self.url_open('/client-setup/answers', params={'question': a.question_id.id}).content)
        self.assertEqual(page.xpath('//small[@data-status-id=$key]/@data-checked-count', key=str(a.question_id.id)),
                         ['1 of 2 answered'])
        self.client._save_answer(a.question_id.id, a.revision, 'save', dict(rows=[{'0': 'Branch office'}]))
        self.assertEqual(self.client._start_page()['needed'], 1)
        self.assertEqual(counts(), ['1 of 2 answered'])

    def test_browser_filled_answer_autosave_and_start_empty_without_reload(self):
        questions = self.env.ref('pb_client_setup.q_pe_02') | self.env.ref('pb_client_setup.q_pe_17')
        self.plan.omitted_ids = self.plan._plan_questions() - questions
        self._people()
        self._login()
        cookie = [item.value for item in self.opener.cookies if item.name == 'session_id'][-1]
        urls = ['/client-setup/answers?question=%s' % self._saved()[key].question_id.id
                for key in ('PE-02', 'PE-17')]
        self.browser_js(urls[0], """
            (async () => {
                const check = (ok, message) => { if (!ok) throw Error(message); };
                const wait = async (test, message) => {
                    for (let i = 0; i < 100; i++) {
                        if (test()) return;
                        await new Promise(resolve => setTimeout(resolve, 100));
                    }
                    throw Error(message);
                };
                const frame = document.createElement("iframe");
                frame.width = "1280";
                document.body.append(frame);
                for (const [index, url] of %s.entries()) {
                    await new Promise(resolve => { frame.onload = resolve; frame.src = url; });
                    const doc = frame.contentDocument;
                    const find = selector => doc.querySelector(selector);
                    const count = () => find('#cs-questions > details > summary small').textContent.trim();
                    const status = () => find('[aria-current="step"] [data-status-id]').textContent.trim();
                    const input = () => find('[data-rows] [data-key="0"]');
                    const actions = '[data-start-check], [data-start-guided], [data-action="start_empty"]';
                    check(find('[data-start-check]') && find('[data-action="start_empty"]'), "Missing check actions");
                    check(status() === "Filled, please check", "Expected an unchecked fill");
                    check(count() === (index ? "1 of 2 answered" : "2 questions"), "Unexpected initial count");
                    if (index) {
                        find('[data-action="start_empty"]').click();
                        await wait(() => status() === "Not answered", "Start empty did not reset the status");
                        check(!find(actions) && !find('[data-start-source]'), "File actions stayed after Start empty");
                        check(count() === "1 of 2 answered" && !input().value, "Empty answer counted or retained data");
                    }
                    input().value = index ? "Own contract" : "Branch office";
                    input().dispatchEvent(new frame.contentWindow.Event("input", {bubbles: true}));
                    await wait(() => count() === (index ? "2 of 2 answered" : "1 of 2 answered"),
                               "Autosave did not update the topic count");
                    check(status() !== "Filled, please check" && status() !== "Not answered", "List status stayed stale");
                    check(!find(actions), "Looks right or Start empty stayed after editing");
                    if (!index) check(!find("[data-start-checked]").hidden, "Checked line missing");
                    check(frame.contentDocument === doc, "The answer reloaded");
                }
                console.log("test successful");
            })();
        """ % json.dumps(urls), cookies={'session_id': cookie})

    def test_cost_centre_code_cannot_reuse_another_rows_name(self):
        rows = [['CC1', 'Ari', 'Packing', 'A1', 'South'], ['CC2', 'Mai', 'Office', 'South', 'Front desk']]
        u = self.client._start_upload('people', 'Costs.xlsx', workbook(
            rows, HEADER[:3] + ['Cost centre code', 'Cost centre name']))
        self.assertEqual(u.state, 'problems')
        self.assertEqual([(p['row'], p['column']) for p in u.problems], [(3, 'Cost centre code')])
        self.assertIn('different cost centre', u.problems[0]['message'])
        self.assertFalse(self._saved())

    def test_late_groups_never_include_a_missing_person_in_a_subteam(self):
        teams = self.env['hr.department'].with_company(self.company)
        parent = teams.create(dict(name='Packing', company_id=self.company.id))
        child = teams.create(dict(name='Small team', company_id=self.company.id, parent_id=parent.id))
        self.env['hr.employee'].with_company(self.company).create(dict(
            name='Another worker', employee_id='KEEP', company_id=self.company.id, department_id=child.id))
        rows = [['A1', 'Ari', 'Packing', 'Worker'], ['A2', 'Mai', 'Packing', 'Worker']]
        u = self.client._start_upload('people', 'Group.xlsx', workbook(rows, HEADER[:3] + ['Late rule group']))
        expected = [dict(audience='names', departments=[], people=['Ari', 'Mai'], group='worker')]
        self.assertEqual(self._saved()['WF-08'].value['rows'], expected)
        self._confirm(u)
        self.assertEqual(self._saved()['WF-08'].value['rows'], expected)

    def test_only_latest_undo_restores_earlier_file_and_keeps_client_work(self):
        first = self._people()
        self._confirm(first)
        expected = {key: a.value for key, a in self._saved().items()}
        second = self.client._start_upload('people', 'Second.xlsx', first.attachment_id.raw)
        self._confirm(second)
        with self.assertRaisesRegex(UserError, 'Remove the newer file first'):
            self._undo(first)
        self.assertEqual([r['id'] for r in self.service.review_settings()['uploads'] if r.get('undo')], [second.id])
        self.assertEqual(self._saved()['PE-06'].fill_upload_id, second)
        personal = self._saved()['PE-01']
        self.client._save_answer(personal.question_id.id, personal.revision, 'save',
                                 dict(rows=[{'0': 'Personal choice'}]))
        self._undo(second)
        self.assertTrue(first.current)
        self.assertEqual(self.client._start_page()['people'], first)
        restored = self._saved()
        self.assertEqual(set(restored), set(expected))
        for key, answer in restored.items():
            if key == 'PE-01':
                self.assertEqual(answer.value['rows'][0]['0'], 'Personal choice')
                self.assertEqual(answer.fill_upload_id, second)
                continue
            self.assertEqual(answer.value, expected[key], key)
            self._assert_filled(answer, first, checked=key in CREATED and key != 'PE-05')
        self.assertEqual(restored['PE-06'].file_ids.attachment_id.raw, first.attachment_id.raw)

    def test_undo_restores_other_answers_after_department_renamed(self):
        first = self._people()
        self._confirm(first)
        team = self.plan.env['hr.department'].browse(self._saved()['PE-04'].value['rows'][0]['team'])
        team.name = 'Dispatch'
        book = load_workbook(BytesIO(first.attachment_id.raw))
        for row in range(2, 5):
            book.active.cell(row, 3).value = team.name
        corrected = self.client._start_upload('people', 'Corrected.xlsx', packed(book))
        self._confirm(corrected)
        self.assertEqual(self._saved()['PE-01'].fill_upload_id, corrected)
        self._undo(corrected)
        self.assertTrue(first.current)
        self.assertEqual(corrected.state, 'removed')
        self.assertEqual(team.name, 'Dispatch')
        restored = self._saved()
        self.assertNotIn('PE-01', restored)  # No partial list containing only the parent.
        self.assertNotIn('PE-04', restored)
        for key in ('PE-02', 'PE-03', 'PE-06', 'OP-15'):
            self.assertEqual(restored[key].fill_upload_id, first, key)
        self.assertEqual(restored['PE-06'].file_ids.attachment_id.raw, first.attachment_id.raw)

    def test_restore_skips_only_invalid_contract_and_names_question(self):
        first = self._people()
        self._confirm(first)
        question = self._saved()['PE-17'].question_id
        self.contract.name = 'Updated terms'
        second = self._people(filename='Updated.xlsx')
        self._confirm(second)
        self._undo(second)
        restored = self._saved()
        self.assertNotIn('PE-17', restored)
        for key in ('PE-01', 'PE-02', 'PE-06', 'OP-15', 'WF-08'):
            self.assertEqual(restored[key].fill_upload_id, first)
        result = next(r['result'] for r in self.service.review_settings()['uploads'] if r['id'] == second.id)
        self.assertIn(question.name, result)
        self.assertNotIn('PE-17', result)
        self.assertNotIn(restored['PE-02'].question_id.name, result)

    def test_one_unreadable_attachment_does_not_cancel_other_restores(self):
        first = self._people()
        self._confirm(first)
        second = self._people(filename='Second.xlsx')
        self._confirm(second)
        file_question = self._saved()['PE-06'].question_id
        with patch.object(type(first), '_attachment', side_effect=AccessError('Unavailable')), self.assertLogs(
                start_changes.__name__, level='ERROR'):
            self._undo(second)
        answers = self._saved()
        self.assertNotIn('PE-06', answers)
        self.assertEqual(answers['PE-01'].fill_upload_id, first)
        self.assertEqual(answers['OP-15'].fill_upload_id, first)
        self.assertEqual(second.summary['unrestored'], [file_question.id])

    def test_restore_moved_department_uses_names_from_first_file(self):
        columns = HEADER[:3] + ['Late rule group', 'Part of']
        first = self.client._start_upload('people', 'First.xlsx', workbook([['A1', 'Ari', 'Sort', 'Worker']], columns))
        self._confirm(first)
        dept = self.plan.env['hr.department'].browse(first.created['hr.department'])
        dept.parent_id = self.plan.env['hr.department'].create(dict(name='Stores', company_id=self.company.id))
        second = self.client._start_upload('people', 'Next.xlsx', workbook(
            [['A1', 'Ari', 'Sort', 'Manager', 'Stores']], columns))
        self._confirm(second)
        self._undo(second)
        answer = self._saved()['WF-08']
        self.assertEqual(answer.fill_upload_id, first)
        self.assertEqual(answer.value['rows'], [
            dict(audience='names', departments=[], people=['Ari'], group='worker')])

    def test_undo_restores_answers_in_a_disabled_topic(self):
        first = self._people()
        self._confirm(first)
        second = self._people(filename='Second.xlsx')
        self._confirm(second)
        keys = ('WF-08', 'OP-15')
        for key in keys:
            self.assertEqual(self._saved()[key].fill_upload_id, second)
        self.service.change_plan('include_area', self.env.ref('pb_client_setup.area_time').id, False)
        for key in keys:
            self.assertNotIn(self._saved()[key].question_id, self.plan._plan_questions())
        self._undo(second)
        self.assertFalse(second.summary.get('unrestored'))
        for key in keys:
            self.assertEqual(self._saved()[key].fill_upload_id, first)

    def _assert_department_warning(self, answer):
        self._login()
        page = self.url_open('/client-setup/answers', params={'question': answer.question_id.id})
        self.assertEqual(page.status_code, 200)
        self.assertIn('data-start-warning', page.text)
        self.assertNotIn('data-start-checked', page.text)
        self.assertIn('A department in this answer was removed. Check this answer.', page.text)
        self.assertNotIn('The records from ' + answer.fill_upload_id.name, page.text)

    def test_read_pending_file_preserves_note_and_warns_about_removed_department(self):
        data = workbook([['L1', 'Ari', 'Sorting', 'Worker'], ['L2', 'Bo', 'Sorting', 'Worker']],
                        HEADER[:3] + ['Late rule group'])
        first = self.client._start_upload('people', 'First.xlsx', data)
        self._confirm(first)
        pending = self.client._start_upload('people', 'Pending.xlsx', data)
        groups = self._saved()['WF-08']
        self.assertEqual(groups.value['rows'][0]['departments'], first.created['hr.department'])
        self.client._save_answer(groups.question_id.id, groups.revision, 'clarify', dict(words='Check the team.'))
        before = (groups.revision, groups.value, groups.clarification)
        self.plan._refresh_pending_people()
        self.assertFalse(groups.fill_warning)
        self._undo(first)
        self.assertEqual(pending.state, 'read')
        self.assertEqual(groups.fill_upload_id, pending)
        self.assertEqual((groups.revision, groups.value, groups.clarification), before)
        self.assertTrue(groups.fill_warning and groups._start_unchecked())
        self._assert_department_warning(groups)
        self.assertTrue(self.plan._confirmation_block(groups, groups.question_id._pack()))

    def test_pending_problem_keeps_note_and_flags_unchecked_groups(self):
        first = self.client._start_upload('people', 'First.xlsx', workbook([['A1', 'Ari', 'Stores'], ['B2', 'Bo', 'Sort']]))
        self._confirm(first)
        pending = self.client._start_upload('people', 'Next.xlsx', workbook(
            [['B2', 'Bo', 'Sort', 'A1', 'Worker']], HEADER + ['Late rule group']))
        answer = self._saved()['WF-08']
        self.client._save_answer(answer.question_id.id, answer.revision, 'clarify', {'words': 'Check this group.'})
        self.assertTrue(answer._start_unchecked())
        self.assertFalse(answer._start_unchanged())
        self._undo(first)
        self.assertEqual(pending.state, 'problems')
        self.assertEqual(answer.clarification, 'Check this group.')
        self.assertTrue(answer.fill_warning)
        self._assert_department_warning(answer)
        self.assertTrue(self.plan._confirmation_block(answer, answer.question_id._pack()))

    def test_pending_problem_withdraws_unchecked_groups(self):
        first = self.client._start_upload('people', 'First.xlsx', workbook([['A1', 'Ari', 'Stores'], ['B2', 'Bo', 'Sort']]))
        self._confirm(first)
        pending = self.client._start_upload('people', 'Next.xlsx', workbook(
            [['B2', 'Bo', 'Sort', 'A1', 'Worker']], HEADER + ['Late rule group']))
        self.assertFalse(pending.problems)
        self.assertTrue(self._saved()['WF-08'].value['rows'][0]['departments'])
        self.assertEqual(self._saved()['WF-08'].fill_upload_id, pending)
        self._undo(first)
        self.assertEqual(pending.state, 'problems')
        self.assertNotIn('WF-08', self._saved())

    def test_pending_groups_are_refilled_without_removed_department_ids(self):
        self._check_pending_groups(hidden=False)

    def test_hidden_pending_groups_are_refilled_after_undo(self):
        self._check_pending_groups(hidden=True)

    def _check_pending_groups(self, hidden):
        data = workbook([['L1', 'Ari', 'Sorting', 'Worker'], ['L2', 'Bo', 'Sorting', 'Worker']],
                        HEADER[:3] + ['Late rule group'])
        first = self.client._start_upload('people', 'First.xlsx', data)
        self._confirm(first)
        pending = self.client._start_upload('people', 'Pending.xlsx', data)
        groups = self._saved()['WF-08']
        self.assertEqual(groups.fill_upload_id, pending)
        self.assertEqual(groups.value['rows'][0]['departments'], first.created['hr.department'])
        revision = groups.revision
        if hidden:
            self.service.change_plan('include_question', groups.question_id.id, False)
        self._undo(first)
        if hidden:
            self.assertIn(groups.question_id, self.plan.omitted_ids)
        self.assertGreater(groups.revision, revision)
        self._assert_filled(groups, pending)
        self.assertEqual(groups.value['rows'], [
            dict(audience='names', departments=[], people=['Ari', 'Bo'], group='worker')])

    def test_failed_refill_keeps_undo_and_still_rechecks_pending(self):
        first = self._people()
        self._confirm(first)
        second = self._people(filename='Second.xlsx')
        self._confirm(second)
        pending = self._people(filename='Pending.xlsx')
        revision = pending.revision
        fill = start_pack.fill_answers

        def fail_restore(plan, person, upload, *args, **kwargs):
            if kwargs.get('restoring'):
                upload.name = 'Partial change.xlsx'
                raise ValueError('Refill failed')
            return fill(plan, person, upload, *args, **kwargs)

        with patch.object(start_pack, 'fill_answers', fail_restore), self.assertLogs(
                start_changes.__name__, level='ERROR') as log:
            self._undo(second)
        self.assertIn('upload %s failed to restore earlier answers' % first.id, log.output[0])
        self.assertEqual(first.name, 'Staff.xlsx')
        self.assertEqual(second.state, 'removed')
        self.assertGreater(pending.revision, revision)

    def test_failed_pending_read_does_not_cancel_undo(self):
        first = self._people()
        self._confirm(first)
        pending = self._people(filename='Pending.xlsx')
        people = self.plan.env['hr.employee'].browse(first.created['hr.employee'])
        revision = pending.revision

        def fail_read(*args, **kwargs):
            pending.name = 'Partial change.xlsx'
            raise ValueError('Cannot read pending file')

        with patch.object(type(self.plan), '_start_read', fail_read), self.assertLogs(
                start_changes.__name__, level='ERROR') as log:
            self._undo(first)
        self.assertIn('upload %s failed to refresh' % first.id, log.output[0])
        self.assertEqual(first.state, 'removed')
        self.assertFalse(people.exists())
        self.assertEqual((pending.name, pending.revision), ('Pending.xlsx', revision))

    def test_refresh_preserves_database_retry(self):
        first = self._people()
        self._confirm(first)
        self._people(filename='Pending.xlsx')
        with patch.object(type(self.plan), '_start_read', side_effect=OperationalError('retry')):
            with self.assertRaises(OperationalError), self.env.cr.savepoint():
                self._undo(first)
        self.assertEqual(first.state, 'confirmed')

    def _check_reports(self):
        upload = self._people()
        self._confirm(upload)
        answer = self._saved()['PE-05']
        self.assertTrue(answer._start_unchecked())
        self.client._save_answer(answer.question_id.id, answer.revision, 'save', answer.value)
        self.assertFalse(answer._start_unchecked())
        return upload, answer

    def test_checked_reports_still_set_in_document_and_configure(self):
        upload, answer = self._check_reports()
        self.assertTrue(answer._start_created())
        self.assertEqual(self._review()[1][answer.id]['kind'], 'start_pack')
        document = self.client._document(*self.client._document_actor())
        line = next(r for r in document['lines'] if r.get('question') == answer.question_id.id)
        self.assertEqual((line['kind'], line['note']), ('set', 'Set from your People file'))
        self._login()
        page = self.url_open('/client-setup/answers', params={'question': answer.question_id.id})
        self.assertEqual(html.fromstring(page.content.decode()).xpath('string(//*[@data-start-checked])').strip(),
                         'From your People file · checked')
        automatic = self._saved()['PE-01']
        page = self.url_open('/client-setup/answers', params={'question': automatic.question_id.id})
        self.assertIn('From your People file · set when you confirmed the file', page.text)

    def test_checked_reports_withdrawn_on_undo(self):
        upload, answer = self._check_reports()
        self._undo(upload)
        self.assertFalse(answer.exists())
        self.assertNotIn('PE-05', self._saved())

    def test_checked_reports_refresh_and_need_check_again(self):
        upload, answer = self._check_reports()
        book = load_workbook(BytesIO(upload.attachment_id.raw))
        book.active['B2'] = 'New manager name'
        corrected = self.client._start_upload('people', 'Updated.xlsx', packed(book))
        self._confirm(corrected)
        self._assert_filled(answer, corrected)
        self.assertEqual(answer.value['rows'][0]['1'], 'New manager name')
        self.assertTrue(answer._start_unchecked())

    def test_removed_file_warning_clears_on_personal_save(self):
        upload = self._people()
        self._confirm(upload)
        a = self._saved()['PE-01']
        self.client._save_answer(a.question_id.id, a.revision, 'save', dict(rows=[{'0': 'Own department'}]))
        self._undo(upload)
        self.assertTrue(a.fill_warning)
        self.client._save_answer(a.question_id.id, a.revision, 'save', a.value)
        self.assertFalse(a.fill_warning)
        self.assertEqual(a.value['rows'][0]['0'], 'Own department')
