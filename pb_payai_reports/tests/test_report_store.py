"""The report store, the five calls of the chat page, the plan and wording steps.
Written by the orchestrator. Same made-up world as test_report_engine."""
import json
from unittest.mock import patch

from odoo.exceptions import AccessError, UserError
from odoo.service.model import get_public_method
from odoo.tests import tagged
from odoo.tests.common import freeze_time

from .test_report_engine import TestReportEngine

PLANNER = 'odoo.addons.pb_payai_reports.models.report_planner.PayaiReportPlanner._provider'
ASK = 'Report on gross pay by company last month'      # the made-up payslips are in February 2024


class FakeAI:
    """Answers the plan call, then the wording call, from two prepared lists."""
    def __init__(self, plans=(), words=()):
        self.plans, self.words, self.prompts = list(plans), list(words), []

    def generate_text(self, prompt, max_tokens=2000, temperature=0.7, **kwargs):
        self.prompts.append(prompt)
        queue = self.plans if prompt.startswith('You plan') else self.words
        if not queue:
            raise RuntimeError('provider is down: account 12345 over quota')
        return queue.pop(0)


@freeze_time('2024-03-15 03:00:00')
@tagged('post_install', '-at_install', 'payai_reports')
class TestReportStore(TestReportEngine):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        payai = cls.env.ref('pb_payroll_ai_insights.group_payai_user')
        (cls.manager | cls.officer | cls.both).write({'group_ids': [(4, payai.id)]})
        cls.Report = cls.env['pb.payai.report']

    def ask(self, user, question=ASK, report_id=None, ai=None, companies=None):
        Report = self.Report.with_user(user).with_context(
            allowed_company_ids=(companies or user.company_ids).ids)
        with patch(PLANNER, return_value=ai):
            return Report.rpc_ask(question, report_id)

    # ------------------------------------------------------------ the page
    def test_s01_a_question_becomes_a_page_without_any_ai(self):
        page = self.ask(self.manager)
        self.assertTrue(page['ok'], page)
        self.assertIn('<svg', page['html'])
        self.assertIn('brk-', page['html'])
        row = self.Report.browse(page['report_id'])
        self.assertEqual((row.user_id, row.made_by, row.words), (self.manager, 'rules', 'skipped'))
        self.assertTrue(page['suggestions'])
        self.assertIn('pdf', page['formats'])

    def test_s02_a_report_belongs_to_one_person(self):
        page = self.ask(self.manager)
        other = self.Report.with_user(self.officer)
        with self.assertRaises(UserError):
            other.rpc_open(page['report_id'])
        with self.assertRaises(UserError):
            other.rpc_file(page['report_id'], 'pdf')
        with self.assertRaises(UserError):
            other.rpc_behind(page['report_id'], 'fig:x')
        # nobody reads the rows directly, their owner included: the calls are the only way in
        for user in (self.officer, self.both, self.manager):
            with self.assertRaises(AccessError):
                self.Report.with_user(user).search([('id', '=', page['report_id'])])
        with self.assertRaises(AccessError):
            self.Report.with_user(self.manager).browse(page['report_id']).read(['doc_json'])
        self.assertEqual(other.rpc_mine(), [])
        # nobody writes or makes a row from the browser
        mine = self.Report.with_user(self.manager).browse(page['report_id'])
        with self.assertRaises(AccessError):
            mine.write({'doc_json': '{}'})
        with self.assertRaises(AccessError):
            self.Report.with_user(self.manager).create({
                'name': 'x', 'user_id': self.manager.id, 'company_id': self.a.id})

    def test_s03_no_payai_role_no_report(self):
        payai = self.env.ref('pb_payroll_ai_insights.group_payai_user')
        if payai not in self.employee.all_group_ids:
            # (on a site where every internal login is given the PayAI role this part has no subject)
            with self.assertRaises(AccessError):
                self.ask(self.employee)
            with self.assertRaises(AccessError):
                self.Report.with_user(self.employee).rpc_mine()
        portal = self.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Sample portal', 'login': 'portal@reports.invalid',
            'group_ids': [(6, 0, [self.env.ref('base.group_portal').id])]})
        with self.assertRaises(AccessError):
            self.ask(portal)
        with self.assertRaises(AccessError):
            self.Report.rpc_ask(ASK)                     # the system itself is not a person

    def test_s04_a_person_without_payroll_gets_plain_words_not_figures(self):
        payai = self.env.ref('pb_payroll_ai_insights.group_payai_user')
        self.employee.write({'group_ids': [(4, payai.id)]})
        page = self.ask(self.employee)
        self.assertFalse(page['ok'])
        self.assertTrue(page['messages'])
        self.assertNotIn('html', page)
        self.assertFalse(self.Report.sudo().search([('user_id', '=', self.employee.id)]))

    def test_s05_nothing_recognised(self):
        page = self.ask(self.manager, 'what is the weather like')
        self.assertFalse(page['ok'])
        self.assertTrue(any('report on' in m.lower() for m in page['messages']))

    # ------------------------------------------------------------ the AI
    def test_s06_ai_plan_is_only_a_choice_from_the_list(self):
        good = json.dumps({'version': 1, 'kind': 'one_page', 'period': {'from': '2024-02-01', 'to': '2024-02-29'},
                           'filters': {'company': [self.b.id]},
                           'title_hint': 'Gross pay was 999', 'items': [
                               {'type': 'kpi', 'measure': 'payroll_gross'},
                               {'type': 'chart', 'measure': 'payroll_gross', 'group_by': ['company']}]})
        ai = FakeAI(plans=[good])
        page = self.ask(self.manager, ai=ai)
        self.assertTrue(page['ok'], page)
        row = self.Report.browse(page['report_id'])
        plan = json.loads(row.plan_json)
        self.assertEqual((row.made_by, plan['kind']), ('ai', 'one_page'))
        self.assertFalse(plan['filters'].get('company'))      # a filter never comes from the model
        self.assertNotIn('999', row.doc_json)
        self.assertNotIn('999', page['html'])

    def test_s07_a_bad_ai_plan_falls_back_to_the_rules(self):
        bad = json.dumps({'version': 1, 'items': [{'type': 'kpi', 'measure': 'bank_balance'}]})
        ai = FakeAI(plans=[bad, 'I would rather chat'])
        page = self.ask(self.manager, ai=ai)
        self.assertTrue(page['ok'], page)
        self.assertEqual(self.Report.browse(page['report_id']).made_by, 'rules')
        self.assertIn('REFUSED', ai.prompts[1])

    def test_s08_ai_wording_with_a_typed_number_is_thrown_away(self):
        ai = FakeAI(words=[json.dumps({'sentences': ['Gross pay was 5000 this month.']}),
                           json.dumps({'sentences': ['Pay has doubled.']})])
        page = self.ask(self.manager, ai=ai)
        self.assertTrue(page['ok'], page)
        row = self.Report.browse(page['report_id'])
        self.assertEqual(row.words, 'refused')
        self.assertNotIn('5000', row.doc_json.replace('5000.0', ''))
        self.assertNotIn('doubled', row.doc_json)
        self.assertFalse([b for b in json.loads(row.doc_json)['blocks'] if b.get('role') == 'commentary'])

    def test_s09_ai_wording_with_tokens_is_kept_and_labelled(self):
        probe = self.Report.browse(self.ask(self.manager)['report_id'])
        fid = next(iter(json.loads(probe.doc_json)['figures']))
        ai = FakeAI(words=[json.dumps({'sentences': ['Gross pay stands at {{fig:%s}}.' % fid]})])
        page = self.ask(self.manager, ai=ai)
        row = self.Report.browse(page['report_id'])
        self.assertEqual(row.words, 'written')
        blocks = [b for b in json.loads(row.doc_json)['blocks'] if b.get('role') == 'commentary']
        self.assertEqual(len(blocks), 1)
        self.assertIn('{{fig:%s}}' % fid, blocks[0]['text'])
        self.assertIn('Gross pay stands at', page['html'])

    def test_s10_what_the_ai_is_sent(self):
        ai = FakeAI(plans=['{}'], words=['{}'])
        self.ask(self.manager, ASK + ', email a@b.invalid, about 12,500,000', ai=ai)
        sent = '\n'.join(ai.prompts)
        self.assertNotIn('a@b.invalid', sent)
        self.assertNotIn('12,500,000', sent)
        self.assertNotIn(self.manager.login, sent)
        self.assertNotIn('Sample South', sent)               # the other company's label never leaves

    def test_s11_a_provider_fault_is_never_shown(self):
        page = self.ask(self.manager, ai=FakeAI())           # raises on every call
        self.assertTrue(page['ok'], page)
        self.assertNotIn('12345', json.dumps(page))

    # ----------------------------------------------------- follow-up, files
    def test_s12_follow_up_changes_the_same_report(self):
        first = self.ask(self.manager)
        second = self.ask(self.manager, 'make it a one-page summary', first['report_id'])
        self.assertTrue(second['ok'], second)
        self.assertEqual(second['report_id'], first['report_id'])
        self.assertEqual(second['kind'], 'one_page')
        with self.assertRaises(UserError):                   # somebody else's id is not a follow-up target
            self.ask(self.officer, 'make it a one-page summary', first['report_id'])

    def test_s13_a_file_is_queued_for_its_owner_only(self):
        page = self.ask(self.manager)
        out = self.Report.with_user(self.manager).with_context(
            allowed_company_ids=self.manager.company_ids.ids).rpc_file(page['report_id'], 'pdf')
        self.assertTrue(out['ok'], out)
        job = self.env['biz.report.job'].browse(out['job_id'])
        self.assertEqual(job.create_uid, self.manager)
        self.assertFalse(self.env['biz.report.job'].with_user(self.officer).search([('id', '=', job.id)]))
        self.assertFalse(self.Report.with_user(self.manager).rpc_file(page['report_id'], 'exe')['ok'])

    def test_s14_changed_companies_need_fresh_figures(self):
        page = self.ask(self.both, companies=self.a | self.b)
        Report = self.Report.with_user(self.both).with_context(allowed_company_ids=self.a.ids)
        self.assertTrue(Report.rpc_open(page['report_id'])['stale'])
        self.assertFalse(Report.rpc_file(page['report_id'], 'pdf')['ok'])
        fresh = Report.rpc_refresh(page['report_id'])
        self.assertTrue(fresh['ok'], fresh)
        self.assertFalse(fresh['stale'])
        self.assertNotIn('Sample South', fresh['html'])

    # ------------------------------------------- access taken away afterwards
    def _both(self, companies):
        return self.Report.with_user(self.both).with_context(allowed_company_ids=companies.ids)

    def test_s18_a_company_taken_away_hides_the_figures_and_the_file(self):
        page = self.ask(self.both, companies=self.a | self.b)
        self.assertIn('Sample South', page['html'])
        out = self._both(self.a | self.b).rpc_file(page['report_id'], 'pdf')
        self.assertTrue(out['ok'], out)
        Job = self.env['biz.report.job']
        job = Job.browse(out['job_id'])
        self.assertEqual(Job.with_user(self.both).with_context(
            allowed_company_ids=(self.a | self.b).ids).rpc_status(job.id)['state'], 'queued')
        self.both.write({'company_ids': [(3, self.b.id)]})
        # the file first: status and download are refused before anything is cleaned up
        mine = Job.with_user(self.both).with_context(allowed_company_ids=self.a.ids)
        with self.assertRaises(AccessError):
            mine.rpc_status(job.id)
        with self.assertRaises(AccessError):
            mine.browse(job.id).check_access('read')
        shown = self._both(self.a).rpc_open(page['report_id'])
        self.assertTrue(shown['hidden'])
        self.assertEqual((shown['html'], shown['formats']), ('', []))
        self.assertNotIn('Sample South', json.dumps(shown))
        self.assertFalse(job.exists())
        self.assertFalse(self._both(self.a).rpc_file(page['report_id'], 'pdf')['ok'])
        self.assertFalse(self._both(self.a).rpc_behind(page['report_id'], 'fig:a_total')['ok'])
        again = self.ask(self.both, 'make it a one-page summary', page['report_id'], companies=self.a)
        self.assertNotIn('Sample South', json.dumps(again))   # the old plan is not a starting point either
        fresh = self._both(self.a).rpc_refresh(page['report_id'])
        self.assertNotIn('Sample South', json.dumps(fresh))

    def test_s19_a_role_taken_away_hides_the_figures(self):
        page = self.ask(self.manager)
        Report = self.Report.with_user(self.manager).with_context(
            allowed_company_ids=self.manager.company_ids.ids)
        self.assertFalse(Report.rpc_open(page['report_id'])['hidden'])
        keep = self.env.ref('base.group_user') | self.env.ref('pb_payroll_ai_insights.group_payai_user')
        self.manager.write({'group_ids': [(6, 0, keep.ids)]})
        shown = Report.rpc_open(page['report_id'])
        self.assertTrue(shown['hidden'])
        self.assertEqual(shown['html'], '')
        self.assertFalse(Report.rpc_file(page['report_id'], 'pdf')['ok'])
        self.assertFalse(Report.rpc_refresh(page['report_id'])['ok'])

    def test_s19b_gaining_access_keeps_the_figures_and_a_glitch_keeps_the_files(self):
        page = self.ask(self.manager)
        Report = self.Report.with_user(self.manager).with_context(
            allowed_company_ids=self.manager.company_ids.ids)
        out = Report.rpc_file(page['report_id'], 'pdf')
        self.env['hr.employee'].create({'name': 'New Joiner Example', 'company_id': self.a.id})
        self.assertFalse(Report.rpc_open(page['report_id'])['hidden'])
        kernel = 'odoo.addons.pb_payai_reports.models.report_access.PayaiReportAccess.rk_search'
        with patch(kernel, side_effect=RuntimeError('database hiccup')):
            self.assertTrue(Report.rpc_open(page['report_id'])['hidden'])      # cannot tell: hide …
        self.assertTrue(self.env['biz.report.job'].browse(out['job_id']).exists())   # … but keep the file
        self.assertFalse(Report.rpc_open(page['report_id'])['hidden'])

    def test_s20_a_damaged_row_gives_a_plain_message(self):
        page = self.ask(self.manager)
        Report = self.Report.with_user(self.manager).with_context(
            allowed_company_ids=self.manager.company_ids.ids)
        self.Report.browse(page['report_id']).write({'plan_json': '{"items": [null, 7, {"group_by": [null]}]}'})
        self.assertFalse(Report.rpc_open(page['report_id'])['hidden'])
        self.Report.browse(page['report_id']).write({'doc_json': '{broken', 'plan_json': ''})
        self.assertTrue(Report.rpc_open(page['report_id'])['hidden'])
        self.assertFalse(Report.rpc_refresh(page['report_id'])['ok'])
        self.assertFalse(Report.rpc_file(page['report_id'], 'pdf')['ok'])
        self.assertFalse(Report.rpc_behind(page['report_id'], ['fig'])['ok'])
        self.assertIsInstance(Report.rpc_mine('many'), list)

    def test_s21_names_ids_and_single_groups_stay_home(self):
        staff = self.env['hr.employee'].create({'name': 'Quillon Varketh', 'company_id': self.a.id})
        ai = FakeAI(plans=['{}', '{}'], words=['{}', '{}'])
        page = self.ask(self.manager, 'Report on gross pay by company last month for quillon varketh at %s'
                        % self.a.name, ai=ai)
        self.assertTrue(page['ok'], page)
        sent = '\n'.join(ai.prompts)
        self.assertNotIn('varketh', sent.lower())
        self.env['hr.employee'].create({'name': 'Zorvén Ábelqi', 'company_id': self.a.id})
        ai3 = FakeAI(plans=['{}', '{}'], words=['{}', '{}'])
        self.ask(self.manager, 'Report on gross pay last month for zorven abelqi', ai=ai3)
        self.assertNotIn('abelqi', '\n'.join(ai3.prompts).lower())
        self.assertNotIn(self.a.name, sent)
        self.assertIn('[name]', sent)
        words = [p for p in ai.prompts if not p.startswith('You plan')]
        self.assertTrue(words)
        self.assertIn('_total}}', '\n'.join(words))
        # one group's pay can be one person's pay: it is not sent; a month or a head count is
        doc = json.loads(self.Report.browse(page['report_id']).doc_json)
        base = next(f for k, f in doc['figures'].items() if k.endswith('_total'))

        def fig(measure, groups):
            return dict(base, label='Highest value', source=dict(base['source'], measure=measure, group_by=groups))
        doc['figures'].update(
            p_highest=fig('payroll_gross', ['department']), p_share=fig('payroll_gross', ['department', 'month']),
            m_highest=fig('payroll_gross', ['month']), h_highest=dict(fig('headcount', ['department'])),
            e_total=fig('headcount', ['employee']))
        kept = self.env['pb.payai.report.planner']._figures_for_words(doc)
        self.assertFalse({'p_highest', 'p_share', 'e_total'} & set(kept))
        self.assertTrue({'m_highest', 'h_highest'} <= set(kept))
        # a follow-up: the plan on screen goes without its filters (record ids)
        row = self.Report.browse(page['report_id'])
        plan = json.loads(row.plan_json)
        plan['filters'] = {'department': [staff.department_id.id or 987654]}
        row.write({'plan_json': json.dumps(plan)})
        ai2 = FakeAI(plans=['{}', '{}'])
        self.ask(self.manager, 'split it by department', page['report_id'], ai=ai2)
        screen = [line for p in ai2.prompts for line in p.splitlines() if line.startswith('PLAN ON SCREEN')]
        self.assertTrue(screen)
        self.assertNotIn('filters', ''.join(screen))
        self.assertNotIn('987654', '\n'.join(ai2.prompts))

    # ------------------------------------------------------ behind, log, RPC
    def test_s15_behind_a_number(self):
        page = self.ask(self.manager)
        Report = self.Report.with_user(self.manager).with_context(
            allowed_company_ids=self.manager.company_ids.ids)
        doc = json.loads(self.Report.browse(page['report_id']).doc_json)
        fid = next(k for k, f in doc['figures'].items() if f.get('source'))
        behind = Report.rpc_behind(page['report_id'], 'fig:' + fid)
        self.assertTrue(behind['ok'], behind)
        self.assertTrue(behind['rows'])
        keys = [k for k, _title in behind['about']['columns']]
        self.assertIn('value', keys)
        for row in behind['rows']:
            self.assertFalse({'decimals', 'currency'} & set(row))
            self.assertTrue(all(isinstance(v, str) for v in row.values()))
            self.assertIn('$', row['value'])                 # written out, not a bare number
        for forged in ('fig:nope', 'ds:nope', 'x', '', None, {'measure': 'payroll_gross'}):
            self.assertFalse(Report.rpc_behind(page['report_id'], forged if isinstance(forged, str) else '')['ok'])

    def test_s16_the_log(self):
        page = self.ask(self.manager)
        Log = self.env['pb.payai.report.log']
        made = Log.search([('report_ref', '=', page['report_id']), ('kind', '=', 'made')])
        self.assertEqual(made.user_id, self.manager)
        self.assertIn('payroll_gross', made.measures)
        with self.assertRaises(AccessError):
            Log.with_user(self.manager).search([])

    def test_s17_only_the_five_calls_are_open_to_the_browser(self):
        for name in ('rpc_ask', 'rpc_open', 'rpc_refresh', 'rpc_file', 'rpc_behind', 'rpc_mine'):
            get_public_method(self.Report, name)
        for name in ('_compute', '_file', '_mine', '_payload', '_gate', '_log', '_allowed', '_access_mark', '_drop_files'):
            with self.assertRaises(AccessError):
                get_public_method(self.Report, name)
        planner = self.env['pb.payai.report.planner']
        for name in ('plan_for', 'add_words', '_provider'):
            with self.assertRaises(AccessError):
                get_public_method(planner, name)

    # --- CHATFOLLOW: the report turn is still in the chat after a reload ---

    def test_s22_the_report_turn_is_kept_in_the_askers_own_chat(self):
        Conv = self.env['payroll.ai.conversation']
        page = self.ask(self.manager)
        self.assertTrue(page['ok'], page)
        chat = Conv.with_user(self.manager).browse(page['session_id'])
        self.assertEqual(chat.user_id, self.manager)
        rows = chat.get_history(limit=10)[-2:]
        self.assertEqual([r['role'] for r in rows], ['user', 'assistant'])
        self.assertEqual([r['intent'] for r in rows], ['payai_report', 'payai_report'])
        self.assertEqual(rows[0]['content'], ASK)
        self.assertIn(page['title'], rows[1]['content'])
        self.assertEqual(rows[1]['card'], {'kind': 'report', 'report_id': page['report_id']})
        self.assertTrue(rows[1]['timestamp'].endswith('Z'))
        # nothing of the report's figures or page is in the chat rows
        self.assertNotIn('<svg', json.dumps(rows))
        # ...and they are not part of the history handed to the model
        self.assertEqual(
            [r for r in chat.get_history(limit=10, skip_intents=('helper_note', 'payai_report'))
             if r['intent'] == 'payai_report'], [])

    def test_s23_someone_elses_chat_id_is_not_written_to(self):
        Conv = self.env['payroll.ai.conversation']
        theirs = Conv.with_user(self.officer).get_or_create_session()
        before = len(theirs.sudo().message_ids)
        page = self.Report.with_user(self.manager).rpc_ask(ASK, None, theirs.id)
        self.assertTrue(page['ok'], page)
        self.assertNotEqual(page['session_id'], theirs.id)
        self.assertEqual(len(theirs.sudo().message_ids), before)
        for odd in ('x', -1, [1], {'a': 1}, 10 ** 12):
            self.assertTrue(self.Report.with_user(self.manager).rpc_ask(ASK, None, odd)['ok'])

    def test_s24_a_refused_question_keeps_nothing(self):
        Conv = self.env['payroll.ai.conversation']
        chat = Conv.with_user(self.manager).get_or_create_session()
        before = len(chat.message_ids)
        page = self.Report.with_user(self.manager).rpc_ask('   ', None, chat.id)
        self.assertFalse(page['ok'])
        self.assertEqual(len(chat.message_ids), before)

    def test_s25_a_chat_cleared_while_the_report_was_made_stays_empty(self):
        """The call saw messages when it started; a fresh look at the database
        finds none (here: because the test's own rows are not committed, which
        is exactly what a "New chat" pressed meanwhile looks like)."""
        Conv = self.env['payroll.ai.conversation']
        chat = Conv.with_user(self.manager).get_or_create_session()
        chat.add_message('user', 'An earlier question')
        before = len(chat.message_ids)
        page = self.Report.with_user(self.manager).rpc_ask(ASK, None, chat.id)
        self.assertTrue(page['ok'], page)
        self.assertEqual(len(chat.message_ids), before)

    def test_s26_the_kept_line_is_in_the_readers_language(self):
        if not self.env['res.lang']._lang_get('vi_VN'):
            self.skipTest('Vietnamese is not switched on here.')
        self.manager.lang = 'vi_VN'
        page = self.Report.with_user(self.manager).with_context(lang='vi_VN').rpc_ask(ASK)
        chat = self.env['payroll.ai.conversation'].with_user(self.manager).browse(page['session_id'])
        self.assertIn('Báo cáo của bạn đã sẵn sàng', chat.get_history(limit=2)[-1]['content'])

for _name in dir(TestReportEngine):
    if _name.startswith('test_') and callable(getattr(TestReportEngine, _name)):
        setattr(TestReportStore, _name, None)       # the engine's own tests run in their own class
