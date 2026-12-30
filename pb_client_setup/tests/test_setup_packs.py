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
        self.assertFalse(reader['link']['action'])
        self.assertEqual(rows.search_count([('answer_id', '=', answer.id)]), count)
        with self.assertRaises(AccessError):
            self.analyst.change_review(self.analyst.review_settings()['token'], 'apply', answer.id)
        if limited:
            restricted = self.row(answer, self.settings)
            self.assertTrue(restricted['read_only'] and restricted['blocked'], restricted)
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
        self.exercise(pack, dict(look=True, prepare=True), dict(look=True, prepare=True, decide=True))
        self.assertTrue(self.company.payai_tier_decide)
        self.assertEqual(self.other.payai_tier_look, untouched)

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
        self.exercise(pack, dict(owner=self.analyst.env.user.login), dict(owner=1))
        self.assertEqual(pack.clean(dict(owner=False)), dict(owner=False))

    def test_policy_questions(self):
        pack = self.installed('ws_17')
        raw = dict(on=True, person_day=4, company_day=40)
        self.assertTrue(pack.blocked(self.company, raw))
        self.env['payroll.ai.config'].create(dict(provider_type='ollama', purpose='policy_answers',
            model_name='example', company_id=self.company.id, is_active=True))
        self.env['pb.policy.document'].create(dict(name='Example handbook', filename='handbook.txt',
            file=base64.b64encode(b'Leave requests must be sent to the manager at least one week before the first day of leave.'),
            company_id=self.company.id, published=True))
        self.exercise(pack, raw, dict(raw, person_day=41))
        self.assertFalse(self.other.pb_policy_ai_on)

    def test_reminders(self):
        pack = self.installed('le_09')
        raw = dict(pack.current(self.company), manager_days=17, hr_days=45)
        raw['reminders'] = not raw['reminders']
        self.exercise(pack, raw, dict(raw, manager_days=61))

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

    def test_joining(self):
        pack = self.installed('hi_16')
        row = dict(kind='todo', owner='hr', title='Prepare the desk', days=-5)
        foreign = self.env['pb.hiring.prejoin.template'].create(dict(company_id=self.other.id, title='Keep this task'))
        self.exercise(pack, dict(rows=[row]), dict(rows=[dict(row, id=foreign.id)]), limited=True)
        self.assertTrue(foreign.active)
        self.assertEqual(foreign.title, 'Keep this task')

    def test_papers(self):
        pack = self.installed('op_05')
        raw = dict(trigger='on_accept', auto_invite=not pack.current(self.company)['auto_invite'],
                   place='Front desk', bring='Work pass')
        self.exercise(pack, raw, dict(raw, trigger='later'), limited=True)

    def test_agency(self):
        pack = self.installed('op_07')
        self.exercise(pack, dict(months=pack.current(self.company)['months'] % 36 + 1), dict(months=37), limited=True)

    def test_interviews(self):
        pack = self.installed('op_02')
        raw = pack.current(self.company)
        raw['line_managers_move'] = not raw['line_managers_move']
        self.exercise(pack, raw, dict(raw, signoff_advisory=True), limited=True)

    def year(self, pack):
        cycle = self.env['pb.goal.cycle'].create(dict(name='Example year', company_id=self.company.id,
            date_start='2031-01-01', date_end='2031-12-31'))
        self.assertTrue(pack.later(self.company))
        self.assertFalse(self.env['pb.review.form'].search_count([('cycle_id', '=', cycle.id)]))
        self.env['pb.review.form'].create(dict(cycle_id=cycle.id))
        return str(cycle.id)

    def test_scores(self):
        pack = self.installed('ta_05')
        raw = dict(cycle=self.year(pack), share_goals=52, share_skills=33, share_questions=15)
        self.exercise(pack, raw, dict(raw, share_goals=53), limited=True)

    def test_date(self):
        pack = self.installed('ta_06')
        day = fields.Date.context_today(self.service) - timedelta(days=1)
        raw = dict(cycle=self.year(pack), reveal='date', reveal_date=str(day))
        self.exercise(pack, raw, dict(raw, reveal='release'), limited=True)

    def test_earlier_decision_is_history(self):
        pack = self.installed('ws_16')
        answer = self.historical_choice('ws_16', 'prepare')
        migration = Path(__file__).parents[1] / 'migrations/19.0.18.1.0/end-migrate.py'
        runpy.run_path(str(migration))['migrate'](self.env.cr, '19.0.18.0.0')
        row = self.row(answer, self.service)
        self.assertTrue(row['read_only'] and row['earlier_answer'])
        self.assertIn('Prepare a change', row['text'])
        self.assertFalse(row['can_undo'])
