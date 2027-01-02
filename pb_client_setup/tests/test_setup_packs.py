"""Use the real question, review, company and owning service on each round trip."""
import base64
from datetime import timedelta
from pathlib import Path
import runpy
from unittest.mock import patch

from odoo import Command, fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, tagged

from .test_claim_packs import ClaimCase


@tagged('post_install', '-at_install')
class TestSetupPacks(ClaimCase, TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        groups = ['pb_hiring.group_hiring_manager', 'pb_training.group_training_manager',
                  'pb_goals.group_goals_manager', 'pb_training.group_training_admin']
        cls.env['res.users'].browse(cls.service.env.uid).write(dict(group_ids=[
            Command.link(cls.env.ref(g).id) for g in groups if cls.env.ref(g, False)]))

    def installed(self, key):
        pack = self.pack(key)
        if not pack.available():
            self.skipTest('The owning app is optional.')
        return pack

    def queue(self):
        return self.env['mail.mail'].search([], order='id').ids

    def exercise(self, pack, raw, invalid, limited=False):
        self.assertFalse(pack.env.su)
        self.assertNotEqual(pack.env.uid, 1)
        for bad in (invalid, dict(raw, unexpected=True)):
            with self.assertRaises(UserError) as failure:
                pack.clean(bad)
            self.assertNotIn('_', str(failure.exception))
        mail = self.queue()
        value = pack.review_payload(self.company, raw)
        before = pack.current(self.company, value)
        self.assertNotEqual(before, value)
        answer = self.service._save_answer(pack.question.id, 0, 'save', raw)
        self.assertEqual(answer.state, 'open')
        self.assertEqual(pack.current(self.company, value), before)
        answer = self.confirm(pack, raw)
        self.assertEqual(pack.current(self.company, value), before)
        self.assertEqual(mail, self.queue())
        rows = self.env['pb.cs.requirement']
        count = rows.search_count([('answer_id', '=', answer.id)])
        reader = self.row(answer, self.analyst)
        self.assertTrue(reader['read_only'] and reader['blocked'])
        if pack.name in ('review_date', 'review_scores'):
            self.assertIn('Example year', reader['text'])
            self.assertNotIn('Please answer', reader['text'])
        self.assertFalse(reader['link']['action'])
        self.assertEqual(rows.search_count([('answer_id', '=', answer.id)]), count)
        with self.assertRaises(AccessError):
            self.analyst.change_review(self.analyst.review_settings()['token'], 'apply', answer.id)
        if limited:
            restricted = self.row(answer, self.settings)
            self.assertTrue(restricted['read_only'] and restricted['blocked'], restricted)
            self.assertTrue(restricted['can_send_back'])
            with self.assertRaises(UserError):
                self.settings.change_review(self.settings.review_settings()['token'], 'apply', answer.id)
        row = self.row(answer, self.service)
        self.assertEqual(row['kind'], 'draft', row)
        self.assertFalse(row['blocked'], row)
        self.assertTrue(row['before_lines'] and row['after_lines'])
        ticks = row['confirmations']
        if pack.shared or pack.name == 'joining_papers':
            self.assertTrue(any(self.other.name in w['message'] for w in ticks))
        if ticks:
            review = self.service.review_settings()
            batch = self.service.change_review(review['token'], 'update', value=[answer.id])
            self.assertEqual(batch['batch_summary'], dict(saved=0, not_saved=1))
            for tick in ticks:
                self.assertTrue(self.change(answer, omit=tick['code'])['save_failed'])
                self.assertEqual(pack.current(self.company, value), before)
        with patch.object(type(pack), 'verify', side_effect=UserError('Nothing was saved.')) as verify:
            self.assertTrue(self.change(answer)['save_failed'])
            verify.assert_called_once()
        self.assertEqual(pack.current(self.company, value), before)
        self.assertEqual(mail, self.queue())
        saved = self.change(answer)
        self.assertTrue(saved['can_undo'], saved)
        self.assertEqual(mail, self.queue())
        decision = answer._current_requirement()
        self.assertEqual(decision.before['value'], before)
        actual = pack.current(self.company, value)
        self.assertEqual(actual, decision.reviewed)
        self.assertTrue(saved['read_back'])
        for tick in saved.get('confirmations', []):
            self.assertIn('Undo', tick['message'])
            with self.assertRaises(UserError):
                self.change(answer, 'undo', omit=tick['code'])
            self.assertEqual(pack.current(self.company, value), actual)
        with patch.object(type(pack), 'current', return_value=None):
            with self.assertRaises(UserError):
                self.change(answer, 'undo')
        self.change(answer, 'undo')
        if pack.name == 'hiring_people':
            self.assertTrue(pack.current(self.company, value)['rows'][0]['inactive'])
        else:
            self.assertEqual(pack.current(self.company, value), before)
        self.assertEqual(mail, self.queue())
        with self.assertRaises(UserError):
            self.change(answer, 'undo')

    def test_actions(self):
        pack = self.installed('ws_16')
        self.company.write(dict(payai_tier_look=False, payai_tier_prepare=False, payai_tier_decide=True))
        untouched = self.other.payai_tier_look
        self.assertFalse(pack.review_payload(self.company, dict(prepare=False))['look'])
        for bad in (dict(prepare=True, look=False), dict(prepare=False, voice=True)):
            with self.assertRaises(UserError):
                pack.clean(bad)
        raw = dict(look=True, prepare=True)
        answer = self.confirm(pack, raw)
        row = self.row(answer, self.service)
        self.assertIn('already allowed to decide', row['blocked'])
        self.assertEqual(row['link']['context']['pb_lens'], 'payai_can_act')
        with self.assertRaisesRegex(UserError, 'already allowed to decide'):
            self.change(answer)
        self.assertFalse(self.company.payai_tier_look)
        self.assertTrue(self.company.payai_tier_decide)
        self.assertEqual(self.other.payai_tier_look, untouched)

    def test_undo_requires_a_tick_to_restore_payai_decisions(self):
        pack = self.installed('ws_16')
        self.company.write(dict(payai_tier_look=True, payai_tier_prepare=False, payai_tier_decide=True))
        answer = self.confirm(pack, dict(look=False, prepare=False))
        saved = self.change(answer)
        self.assertTrue(saved['can_undo'], saved)
        self.assertIn('Undo restores the previous setting. PayAI will be able to decide again.', [t['message'] for t in saved['confirmations']])
        with self.assertRaises(UserError):
            self.change(answer, 'undo', omit='decide_again')
        self.assertFalse(self.company.payai_tier_look)
        self.assertTrue(self.company.payai_tier_decide)
        self.change(answer, 'undo')
        self.assertTrue(self.company.payai_tier_look and self.company.payai_tier_decide)
        self.assertFalse(self.company.payai_tier_prepare)

    def test_actions_restore_dormant_preparation(self):
        pack = self.installed('ws_16')
        self.company.write(dict(payai_tier_look=False, payai_tier_prepare=True, payai_tier_decide=False))
        untouched = self.other.payai_tier_look
        self.exercise(pack, dict(look=True, prepare=True), dict(look=True, prepare=True, decide=True))
        self.assertFalse(self.company.payai_tier_decide)
        self.assertTrue(self.company.payai_tier_prepare)
        self.assertEqual(self.other.payai_tier_look, untouched)

    def test_sheet_and_policy_require_the_owning_role(self):
        for key, payload in [('in_07', dict(on=True)), ('ws_17', dict(on=False))]:
            with self.subTest(key=key):
                pack = self.installed(key)
                reviewer = type(pack)(self.analyst.env, pack.question.with_env(self.analyst.env))
                self.assertTrue(reviewer.role_issue())
                before = pack.current(self.company)
                answer = self.confirm(pack, payload)
                row = self.row(answer, self.analyst)
                self.assertTrue(row['read_only'] and row['blocked'])
                with self.assertRaises(AccessError):
                    reviewer.apply(payload, self.company)
                self.assertEqual(pack.current(self.company), before)

    def test_sheet(self):
        pack = self.installed('in_07')
        old = self.other.pb_records_sheet_details_now
        self.company.pb_records_sheet_details_now = False
        self.exercise(pack, dict(on=True), dict(on=1))
        self.assertEqual(self.other.pb_records_sheet_details_now, old)
        with patch.object(type(pack), 'data', return_value=dict(route='custom', can_set=True, on=False)):
            self.assertIn('own approval', pack.blocked(self.company, dict(on=True)))
        with patch.object(type(pack.env[pack.model]), 'set_details_now', return_value={'ok': False}):
            with self.assertRaises(UserError):
                pack.apply(dict(on=False), self.company)

    def test_hr_owner(self):
        pack = self.installed('cm_03')
        value = pack.clean(dict(owner=self.analyst.env.user.login))
        self.assertIn('cannot open it', str(pack.compare(self.company, value)['after_lines']))
        self.assertFalse(pack.extra_lines(self.company, dict(owner=self.service.env.uid)))
        self.exercise(pack, dict(owner=self.analyst.env.user.login), dict(owner=1))
        self.assertEqual(pack.clean(dict(owner=False)), dict(owner=False))

    def test_same_name_shows_only_the_chosen_work_email_in_admin_review(self):
        pack = self.installed('cm_03')
        chosen = self.analyst.env.user
        employees = self.service.env['hr.employee']
        address = 'chosen@example.invalid'
        employee = employees.create(dict(company_id=self.company.id, name=chosen.name, user_id=chosen.id))
        employee.work_email = address
        employees.create(dict(company_id=self.company.id, name=chosen.name, work_email='other@example.invalid'))
        answer = self.confirm(pack, dict(owner=chosen.name))
        self.assertEqual(answer.value['owner'], chosen.id)
        row = self.row(answer, self.service)
        self.assertIn(f'{chosen.name} ({address})', str(row['after_lines']))
        self.assertNotIn('other@example.invalid', str(row))
        self.assertNotIn(address, str(self.row(answer, self.analyst)))
        self.assertNotIn(address, str(self.client_view(answer)))
        self.assertTrue(self.change(answer)['can_undo'])
        answer = self.confirm(pack, dict(owner=False))
        self.assertIn(address, str(self.row(answer, self.service)['before_lines']))

    def test_deleted_question_owner_blocks_undo(self):
        pack = self.installed('cm_03')
        user = self.env['res.users'].with_context(no_reset_password=True).create(dict(
            name='Example owner', login='example-owner@example.invalid', company_id=self.company.id,
            company_ids=[Command.set(self.company.ids)], group_ids=[Command.set(self.env.ref('base.group_user').ids)]))
        answer = self.confirm(pack, dict(owner=user.id))
        self.assertTrue(self.change(answer)['can_undo'])
        user.unlink()
        self.assertFalse(pack.current(self.company)['owner'])
        self.assert_changed(answer)

    def test_policy_questions(self):
        pack = self.installed('ws_17')
        raw = dict(on=True, person_day=4, company_day=40)
        self.assertTrue(pack.blocked(self.company, raw))
        self.company.write(dict(pb_policy_ai_on=True, pb_policy_ai_person_day=60, pb_policy_ai_company_day=10))
        config = self.env['payroll.ai.config'].create(dict(provider_type='ollama', purpose='policy_answers',
            model_name='example', company_id=self.company.id, is_active=True))
        self.env['pb.policy.document'].create(dict(name='Example handbook', filename='handbook.txt',
            file=base64.b64encode(b'Leave requests must be sent to the manager at least one week before the first day of leave.'),
            company_id=self.company.id, published=True))
        self.exercise(pack, raw, dict(raw, person_day=41), limited=True)
        self.assertEqual(pack.current(self.company), dict(on=True, person_day=60, company_day=10))
        pack.env[pack.model].set_switch(False)
        answer = self.service._answer_for(pack.question.id)[-1]
        self.assertTrue(self.change(answer)['can_undo'])
        config.unlink()
        self.assertTrue(pack.issue(self.company, raw))
        self.assertTrue(self.row(answer, self.service)['can_undo'])
        self.change(answer, 'undo')
        self.assertEqual(pack.current(self.company), dict(on=False, person_day=60, company_day=10))
        self.assertFalse(self.other.pb_policy_ai_on)

    def test_reminders(self):
        pack = self.installed('le_09')
        raw = dict(pack.current(self.company), manager_days=17, hr_days=45)
        raw['reminders'] = True
        self.exercise(pack, raw, dict(raw, manager_days=61))

    def test_no_reminders_keeps_the_day_counts(self):
        pack = self.installed('le_09')
        pack.write_values(dict(reminders=True, manager_days=4, hr_days=13))
        answer = self.confirm(pack, dict(reminders='no'))
        self.assertEqual(answer.value, dict(reminders=False))
        self.assertTrue(self.change(answer)['can_undo'])
        self.assertEqual(pack.current(self.company), dict(reminders=False, manager_days=4, hr_days=13))
        self.change(answer, 'undo')
        self.assertEqual(pack.current(self.company), dict(reminders=True, manager_days=4, hr_days=13))

    def test_certificate_reminders(self):
        pack = self.installed('le_10')
        raw = dict(cert_reminders=not pack.current(self.company)['cert_reminders'], renew_before=72)
        self.exercise(pack, raw, dict(raw, renew_before=-1))

    def test_limit(self):
        pack = self.installed('le_11')
        raw = dict(enforce_cap=(pack.current(self.company)['enforce_cap'] + 1) % 10001)
        self.exercise(pack, raw, dict(enforce_cap=10001))

    def test_feedback(self):
        pack = self.installed('le_12')
        raw = dict(feedback_on=not pack.current(self.company)['feedback_on'], followup_on=True, followup_days=8)
        self.exercise(pack, raw, dict(raw, followup_days=0))

    def test_reports(self):
        pack = self.installed('le_13')
        pack.write_values(dict(report_pack=True, report_pack_period='monthly', report_pack_email=''))
        raw = dict(report_pack=True, report_pack_period='weekly', report_pack_email='training@example.invalid')
        self.exercise(pack, raw, dict(raw, report_pack_email='not an address'))

    def test_guide(self):
        pack = self.installed('le_16')
        self.exercise(pack, dict(guide=not pack.current(self.company)['guide']), dict(guide=True, voice=True))

    def test_country_courses(self):
        pack = self.installed('le_01')
        raw = pack.current(self.company)
        raw['vn'] = not raw['vn']
        self.exercise(pack, raw, dict(raw, vn=2), limited=True)

    def test_paused_course_rules_need_a_counted_tick(self):
        pack = self.installed('le_01')
        desk = pack.env[pack.model]
        desk.switch_pack('vn', True)
        rules = self.env['pb.training.requirement'].with_context(active_test=False)
        rule = rules.search([('company_id', '=', self.company.id), ('pack_key', '=', 'vn_osh')], limit=1)
        self.assertTrue(rule)
        channel = self.env['slide.channel'].with_company(self.company).create(dict(name='Example course'))
        rule.write(dict(active=True, auto_assign=True, channel_id=channel.id, ratio_people=0))
        desk.switch_pack('vn', False)
        self.assertTrue(rule.pack_paused)
        answer = self.confirm(pack, dict(pack.current(self.company), vn=True))
        row = self.row(answer, self.service)
        tick = next(w for w in row['confirmations'] if w['code'] == 'auto-vn-1')
        self.assertIn('automatically', tick['message'])
        self.assertNotIn('nobody', tick['message'])
        self.assertTrue(self.change(answer, omit=tick['code'])['save_failed'])
        self.assertFalse(rule.active)
        self.assertTrue(self.change(answer)['can_undo'])
        self.assertTrue(rule.active and rule.auto_assign)
        rule.auto_assign = False
        self.assert_changed(answer)
        rule.unlink()
        self.assert_changed(answer)

    def assert_changed(self, answer):
        self.assertFalse(self.row(answer, self.service).get('can_undo'))
        with self.assertRaises(UserError):
            self.change(answer, 'undo')

    def test_company_setting_changed_after_save(self):
        pack = self.installed('in_07')
        self.company.pb_records_sheet_details_now = False
        answer = self.confirm(pack, dict(on=True))
        self.assertTrue(self.change(answer)['can_undo'])
        pack.write_values(dict(on=False))
        self.assert_changed(answer)

    def test_country_blanks_keep_and_remove_is_explicit(self):
        pack = self.installed('hi_01')
        country = self.env.ref('base.sg').id
        rule = self.env['pb.hiring.country.rule'].create(dict(
            company_id=self.company.id, country_id=country, recruiter_id=self.service.env.uid,
            ta_lead_id=self.service.env.uid, cover_hr_fallback_id=self.settings.env.uid,
            ta_absent_from='2031-02-02', ta_absent_until='2031-02-05'))
        paused = self.env['pb.hiring.country.rule'].create(dict(
            company_id=self.company.id, country_id=self.env.ref('base.vn').id,
            active=False, recruiter_id=self.analyst.env.uid))
        options = pack.client_steps({})[0]['choices']
        self.assertNotIn('inactive', options)
        self.assertIn(str(country), options['countries'])
        self.assertNotIn(str(paused.country_id.id), options['countries'])
        self.assertIn('add_country', options)
        row = dict(country=country, recruiter=self.analyst.env.uid, lead=False, standin=False, start='', end='')
        answer = self.confirm(pack, dict(rows=[row]))
        self.assertIn('confidential', str(self.row(answer, self.service)['confirmations']))
        self.assertTrue(self.change(answer)['can_undo'])
        self.assertEqual(rule.ta_lead_id.id, self.service.env.uid)
        self.assertEqual(rule.cover_hr_fallback_id.id, self.settings.env.uid)
        self.assertEqual(str(rule.ta_absent_from), '2031-02-02')
        self.assertEqual(str(rule.ta_absent_until), '2031-02-05')
        replacement = dict(row, standin=self.service.env.uid, start='remove', end='remove')
        answer = self.confirm(pack, dict(rows=[replacement]))
        self.assertTrue(self.change(answer)['can_undo'])
        self.assertEqual(rule.cover_hr_fallback_id.id, self.service.env.uid)
        self.assertFalse(rule.ta_absent_from or rule.ta_absent_until)
        self.change(answer, 'undo')
        self.assertEqual(rule.cover_hr_fallback_id.id, self.settings.env.uid)
        self.assertEqual(str(rule.ta_absent_from), '2031-02-02')
        self.assertEqual(str(rule.ta_absent_until), '2031-02-05')
        answer = self.confirm(pack, dict(rows=[dict(row, lead='remove', standin='remove')]))
        self.assertIn('Remove', str(self.row(answer, self.service)['after_lines']))
        self.assertTrue(self.change(answer)['can_undo'])
        self.assertFalse(rule.ta_lead_id or rule.cover_hr_fallback_id or rule.ta_absent_from or rule.ta_absent_until)
        rule.recruiter_id = self.service.env.uid
        self.assert_changed(answer)
        rule.unlink()
        self.assert_changed(answer)

    def test_incomplete_cover_explained_to_client_and_reviewer(self):
        pack = self.installed('hi_01')
        reason = "Give both of the talent lead's away dates and the stand-in."
        cover = dict(standin=self.settings.env.uid, start='2031-03-02', end='2031-03-08')
        for mask in range(1, 7):
            row = dict(country=self.env.ref('base.sg').id, recruiter=self.analyst.env.uid)
            row.update({k: v for i, (k, v) in enumerate(cover.items()) if mask & (1 << i)})
            with self.subTest(mask=mask), self.assertRaisesRegex(UserError, reason):
                self.service._change_pack_answer(pack.question.id, 0, 'pack_submit_many',
                                                 dict(changes=dict(rows=[row])))
        # Earlier versions let an incomplete arrangement reach review.
        answer = self.env['pb.cs.answer'].create(dict(plan_id=self.plan.id, question_id=pack.question.id,
            answered_by=self.service.env.uid, state='answered', revision=1, value=dict(rows=[row])))
        self.assertEqual(self.row(answer, self.service)['blocked'], reason)

    def test_country_people(self):
        pack = self.installed('hi_01')
        row = dict(country=self.env.ref('base.sg').id, recruiter=self.analyst.env.uid, lead=self.service.env.uid,
                   standin=self.settings.env.uid, start='2031-03-02', end='2031-03-08')
        self.exercise(pack, dict(rows=[row]), dict(rows=[dict(row, end='2031-02-19')]), limited=True)
        previous = pack.target_ids(self.company, dict(rows=[row]))
        answer = self.service._answer_for(pack.question.id)[-1]
        self.assertTrue(self.change(answer)['can_undo'])
        self.assertEqual(previous, pack.target_ids(self.company, dict(rows=[row])))
        self.change(answer, 'undo')
        self.assertFalse(self.env['pb.hiring.country.rule'].search_count([('company_id', '=', self.other.id)]))

    def test_budget_people(self):
        pack = self.installed('hi_13')
        uid = self.analyst.env.uid
        self.exercise(pack, dict(people=[uid]), dict(people=[uid, uid]), limited=True)

    def test_joining_words_are_for_display_only(self):
        pack = self.installed('hi_16')
        title = 'Ask {manager} to call {name}'
        task = self.env['pb.hiring.prejoin.template'].create(dict(
            company_id=self.company.id, title=title, kind='todo', owner='hr', due_offset_days=-10))
        raw = dict(rows=[dict(id=task.id, title=title, kind='todo', owner='hr', days=-1)])
        answer = self.confirm(pack, raw)
        view = self.client_view(answer)
        self.assertEqual(view['value']['rows'][0]['title'], title)
        row = self.row(answer, self.service)
        for lines in (view['lines'], row['before_lines'], row['after_lines']):
            self.assertIn('Ask the manager to call the new joiner', str(lines))
            self.assertNotIn('{manager}', str(lines))
        self.assertIn('10 days before joining', str(row['before_lines']))
        self.assertIn('1 day before joining', str(row['after_lines']))
        self.assertTrue(self.change(answer)['can_undo'])
        self.assertEqual(task.title, title)
        self.assertEqual(task.due_offset_days, -1)

    def test_joining(self):
        pack = self.installed('hi_16')
        row = dict(kind='todo', owner='hr', title='Prepare the desk', days=-5)
        foreign = self.env['pb.hiring.prejoin.template'].create(dict(company_id=self.other.id, title='Keep this task'))
        self.exercise(pack, dict(rows=[row]), dict(rows=[dict(row, id=foreign.id)]), limited=True)
        self.assertTrue(foreign.active)
        self.assertEqual(foreign.title, 'Keep this task')

    def joining_contact(self, lang):
        login = 'example-joining-%s@example.invalid' % lang
        user = self.env['res.users'].with_context(no_reset_password=True).create(dict(
            name='Example contact ' + lang, login=login, lang=lang, company_id=self.company.id,
            company_ids=[Command.set(self.company.ids)],
            group_ids=[Command.set(self.env.ref('pb_client_setup.group_cs_client').ids)]))
        contact = self.env['pb.cs.contact'].create(dict(
            plan_id=self.plan.id, name=user.name, email=login, user_id=user.id))
        client = self.env['pb.cs.plan'].with_user(user).with_context(lang=lang, allowed_company_ids=self.company.ids)
        return contact, client

    def test_read_only_reviewer_can_return_a_joining_list(self):
        pack = self.installed('hi_16')
        contact, client = self.joining_contact('en_US')
        self.plan.write(dict(mode='client', main_contact_id=contact.id))
        before = pack.current(self.company, dict(lang='en_US'))
        task = dict(kind='todo', owner='hr', title='Create email password', days=-5)
        answer = client._save_answer(pack.question.id, 0, 'confirm', dict(rows=[task]))
        row = self.row(answer, self.settings)
        self.assertTrue(row['read_only'] and row['blocked'] and row['can_send_back'])
        reason = 'Please check the number of days.'
        with patch.object(type(self.service), '_send_document') as send:
            self.settings.change_review(self.settings.review_settings()['token'], 'send_back',
                                        answer.id, dict(reason=reason))
            send.assert_called_once()
        self.assertEqual(answer.state, 'talk')
        self.assertEqual(answer.guided_input['return_reason'], reason)
        self.assertEqual(pack.current(self.company, dict(lang='en_US')), before)

    def test_english_contact_edits_days_on_vietnamese_joining_list(self):
        pack = self.installed('hi_16')
        self.env['res.lang']._activate_lang('vi_VN')
        owner, vietnamese = self.joining_contact('vi_VN')
        contact, english = self.joining_contact('en_US')
        self.plan.write(dict(mode='client', main_contact_id=owner.id))
        self.plan.area_ids.filtered(lambda r: r.area_id == pack.question.area_id).owner_id = contact
        task = self.env['pb.hiring.prejoin.template'].with_context(lang='en_US').create(dict(
            company_id=self.company.id, title='Prepare desk', owner='hr', kind='todo', due_offset_days=-5))
        task.with_context(lang='vi_VN').title = 'Chuẩn bị bàn'
        key = pack.question.id
        original = dict(id=task.id, title='Chuẩn bị bàn', kind='todo', owner='hr', days=-5)
        answer = vietnamese._save_answer(key, 0, 'confirm', dict(rows=[original], lang='en_US'))
        self.assertEqual(answer.value['lang'], 'vi_VN')
        english._change_pack_answer(key, answer.revision, 'pack_change', {})
        for action in ('pack_submit_many', 'pack_confirm'):
            plan, _, _, question, current = english._answer_for(key)
            view = plan._pack_client_view(question, current)
            data = {k: view[k] for k in ('edit_id', 'edit_revision')}
            if action == 'pack_submit_many':
                self.assertEqual(view['value']['rows'], [original])
                data['changes'] = dict(rows=[dict(original, days=-7)])
            answer = english._change_pack_answer(key, answer.revision, action, data)
        self.assertEqual(answer.value['lang'], 'vi_VN')
        self.assertTrue(self.change(answer)['can_undo'])
        self.assertEqual(task.due_offset_days, -7)
        self.assertEqual(task.title, 'Prepare desk')
        self.assertEqual(task.with_context(lang='vi_VN').title, 'Chuẩn bị bàn')

    def test_joining_list_in_the_clients_language_and_a_second_save(self):
        pack = self.installed('hi_16')
        self.env['res.lang']._activate_lang('vi_VN')
        contact, client = self.joining_contact('vi_VN')
        self.plan.write(dict(mode='client', main_contact_id=contact.id))
        tasks = self.env['pb.hiring.prejoin.template'].with_context(lang='en_US')
        first, second, removed = tasks.create([
            dict(company_id=self.company.id, title=name, sequence=index, owner='hr')
            for index, name in enumerate(('Prepare desk', 'Welcome call', 'Collect keys'), 1)])
        first.with_context(lang='vi_VN').title = 'Chuẩn bị bàn'
        second.with_context(lang='vi_VN').title = 'Gọi chào mừng'
        foreign = tasks.create(dict(company_id=self.other.id, title='Meet Example Colleague'))
        plan, _, _, question, empty = client._answer_for(pack.question.id)
        initial = plan._pack_client_view(question, empty)['initial']
        self.assertNotIn(foreign.title, str(initial))
        self.assertFalse(pack.prefill(self.other))
        rows = {r['id']: r for r in initial['rows']}
        self.assertEqual(rows[first.id]['title'], 'Chuẩn bị bàn')
        added = dict(id=False, title='Gửi thư', kind='todo', owner='hr', days=-3)
        raw = dict(rows=[dict(rows[second.id], title='Gọi điện'), rows[first.id], added])
        mail = self.queue()
        answer = client._save_answer(question.id, 0, 'confirm', raw)
        self.assertEqual(answer.value['lang'], 'vi_VN')
        # A client-led plan has no assigned analyst review. This settings
        # reviewer can open the plan but cannot manage hiring.
        self.assertFalse(self.settings.env.su)
        self.assertFalse(self.settings.env['pb.hiring']._can_write())
        review = self.row(answer, self.settings)
        self.assertTrue(review['read_only'] and review['blocked'])
        self.assertFalse(review['link']['action'] or review['can_undo'])
        self.assertNotIn('before_lines', review)
        # Compare the complete text, including translated owner and task
        # labels, so no internal keys or record numbers can slip through.
        self.assertEqual(review['text'].splitlines(), [
            'Gọi điện · To-do · HR · 5 days before joining',
            'Chuẩn bị bàn · To-do · HR · 5 days before joining',
            'Gửi thư · To-do · HR · 3 days before joining',
        ])
        self.assertTrue(self.change(answer)['can_undo'])
        self.assertEqual(first.title, 'Prepare desk')
        self.assertEqual(second.title, 'Welcome call')
        self.assertEqual(second.with_context(lang='vi_VN').title, 'Gọi điện')
        self.assertFalse(removed.active)
        saved = pack.current(self.company, answer.value)
        self.assertEqual([r['id'] for r in saved['rows'][:2]], [second.id, first.id])
        new_id = saved['rows'][-1]['id']
        self.assertEqual(pack.review_payload(self.company, answer.value), saved)
        self.assertFalse(pack.match_equal(saved, dict(saved, rows=list(reversed(saved['rows'])))))
        self.assertFalse(answer.value['rows'][-1]['id'])
        raw['rows'][-1] = dict(added, days=-7)
        answer = client._save_answer(question.id, answer.revision, 'confirm', raw)
        self.assertTrue(self.change(answer)['can_undo'])
        actual = pack.current(self.company, answer.value)
        self.assertEqual([r['id'] for r in actual['rows']], [second.id, first.id, new_id])
        self.assertEqual(actual['rows'][-1]['days'], -7)
        self.assertEqual(len(pack.templates(self.company, 'vi_VN').filtered(lambda t: t.title == 'Gửi thư')), 1)
        self.assertTrue(foreign.active)
        self.assertEqual(mail, self.queue())

    def test_papers(self):
        pack = self.installed('op_05')
        self.company.write(dict(pb_joining_day_place='  Original place  ', pb_joining_day_bring='  Original items  '))
        raw = dict(trigger='on_accept', auto_invite=not pack.current(self.company)['auto_invite'],
                   place='Front desk', bring='Work pass')
        self.exercise(pack, raw, dict(raw, trigger='later'), limited=True)

    def test_agency(self):
        pack = self.installed('op_07')
        self.exercise(pack, dict(months=pack.current(self.company)['months'] % 36 + 1), dict(months=37), limited=True)

    def test_interviews(self):
        pack = self.installed('op_02')
        pack.write_values(dict(note_sharing=False))
        raw = dict(pack.current(self.company), note_sharing=True)
        self.assertIn('Notes shared earlier', str(pack.confirmation(raw, self.company)))
        raw['line_managers_move'] = not raw['line_managers_move']
        self.exercise(pack, raw, dict(raw, signoff_advisory=True), limited=True)

    def year(self, pack):
        cycle = self.env['pb.goal.cycle'].create(dict(name='Example year', company_id=self.company.id,
            date_start='2031-01-01', date_end='2031-12-31'))
        self.assertTrue(pack.later(self.company))
        self.assertFalse(self.env['pb.review.form'].search_count([('cycle_id', '=', cycle.id)]))
        self.env['pb.review.form'].create(dict(cycle_id=cycle.id))
        return str(cycle.id)

    def test_client_cannot_change_private_reviews_even_with_all_enabled(self):
        from .common import application_client, application_offer, refuse_offer
        scores, date = self.installed('ta_05'), self.installed('ta_06')
        cycle = self.year(scores)
        client = application_client(self)
        for pack, sensitivity, value in [
                (scores, 'pay', dict(cycle=cycle, share_goals=52, share_skills=33, share_questions=15)),
                (date, 'access', dict(cycle=cycle, reveal='date', reveal_date='2031-04-01'))]:
            self.assertEqual(pack.sensitivity, sensitivity)
            answer, card = application_offer(self, client, pack.question, value)
            self.assertTrue(card['team'])
            refuse_offer(self, answer, 'changed while',
                         lambda: pack.current(self.company, answer.value))

    def test_scores(self):
        pack = self.installed('ta_05')
        raw = dict(cycle=self.year(pack), share_goals=52, share_skills=33, share_questions=15)
        self.exercise(pack, raw, dict(raw, share_goals=53), limited=True)

    def test_date(self):
        pack = self.installed('ta_06')
        day = fields.Date.context_today(self.service) - timedelta(days=1)
        raw = dict(cycle=self.year(pack), reveal='date', reveal_date=str(day))
        self.exercise(pack, raw, dict(raw, reveal='release'), limited=True)

    def test_manager_done_without_finished_reviews(self):
        pack = self.installed('ta_06')
        raw = dict(cycle=self.year(pack), reveal='manager_done')
        form = pack.form(self.company, raw)
        form.write(dict(reveal='date', reveal_date=fields.Date.context_today(self.service) + timedelta(days=10)))
        answer = self.confirm(pack, raw)
        row = self.row(answer, self.service)
        self.assertFalse(row['confirmations'])
        for key in ('before_lines', 'after_lines'):
            self.assertIn(form.name, str(row[key]))
            self.assertIn(form.cycle_id.name, str(row[key]))
        from ..models.time_packs import _date_text
        self.assertIn(_date_text(pack.env, form.reveal_date), str(row['before_lines']))
        self.assertNotIn(str(form.reveal_date), str(row['before_lines']))
        self.assertTrue(self.change(answer)['can_undo'])
        self.assertEqual(form.reveal, 'manager_done')
        form.write(dict(reveal='date', reveal_date=fields.Date.context_today(self.service) + timedelta(days=5)))
        self.assert_changed(answer)
        form.unlink()
        self.assert_changed(answer)

    def test_finished_reviews_need_a_tick_even_in_a_batch(self):
        pack = self.installed('ta_06')
        raw = dict(cycle=self.year(pack), reveal='manager_done')
        form = pack.form(self.company, raw)
        today = fields.Date.context_today(self.service)
        form.write(dict(reveal='date', reveal_date=today + timedelta(days=10)))
        employee = self.env['hr.employee'].create(dict(name='Example team member', company_id=self.company.id))
        sheet = self.env['pb.goal.set'].create(dict(employee_id=employee.id, cycle_id=form.cycle_id.id))
        review = sheet._ensure_review('year_end', form.cycle_id.date_end)
        entry = self.env['pb.review.entry'].create(dict(review_id=review.id, form_id=form.id, mgr_state='done'))
        answer = self.confirm(pack, raw)
        mail = self.queue()
        row = self.row(answer, self.service)
        self.assertIn('Example year', self.row(answer, self.analyst)['text'])
        self.assertIn('straight away', str(pack.effects(dict(raw, reveal='date', reveal_date=str(today)), self.company)))
        tick, = row['confirmations']
        self.assertEqual(tick['code'], 'show-1')
        self.assertIn('Undo cannot hide', tick['message'])
        batch = self.service.change_review(self.service.review_settings()['token'], 'update', value=[answer.id])
        self.assertEqual(batch['batch_summary'], dict(saved=0, not_saved=1))
        self.assertTrue(self.change(answer, omit=tick['code'])['save_failed'])
        self.assertFalse(entry._may_show(today))
        self.assertTrue(self.change(answer)['can_undo'])
        self.assertTrue(entry._may_show(today))
        self.assertEqual(self.queue(), mail)

    def test_old_answers_with_unsaved_acceptance_are_asked_again(self):
        examples = {
            'hi_01': {'rows': [{'0': 'Singapore', '1': 'Recruitment team'}]},
            'ta_05': {'rows': [{'0': 'Goals', '1': '70'}]},
            'le_11': {'words': 'Up to twenty courses'},
            'le_12': {'rows': [{'0': 'Yes', '1': 'Yes', '2': '30'}]},
            'le_13': {'rows': [{'0': 'Yes', '1': 'Weekly', '2': 'team@example.invalid'}]},
        }
        answers = self.env['pb.cs.answer']
        for key, raw in examples.items():
            question = self.env.ref('pb_client_setup.q_' + key)
            answer = answers.create(dict(plan_id=self.plan.id, question_id=question.id,
                                         state='answered', value=raw, revision=1))
            self.env['pb.cs.requirement'].create(dict(answer_id=answer.id, revision=1,
                                                     decision='accepted', reviewed=raw))
            answers |= answer
        migration = Path(__file__).parents[1] / 'migrations/19.0.18.1.0/end-migrate.py'
        runpy.run_path(str(migration))['migrate'](self.env.cr, '19.0.18.0.0')
        for answer in answers:
            self.assertEqual(answer.state, 'open')
            self.assertTrue(answer.released_current)
            self.assertEqual(answer.released_value, examples[answer.question_id.bank_key.lower().replace('-', '_')])

    def test_earlier_decision_is_history(self):
        pack = self.installed('ws_16')
        answer = self.historical_choice('ws_16', 'prepare')
        migration = Path(__file__).parents[1] / 'migrations/19.0.18.1.0/end-migrate.py'
        runpy.run_path(str(migration))['migrate'](self.env.cr, '19.0.18.0.0')
        row = self.row(answer, self.service)
        self.assertTrue(row['read_only'] and row['earlier_answer'])
        self.assertIn('Prepare a change', row['text'])
        self.assertFalse(row['can_undo'])
