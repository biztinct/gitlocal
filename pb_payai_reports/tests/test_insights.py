"""Explain this report: what leaves, what comes back, who may ask.
Written by the orchestrator. Same made-up world as test_report_store."""
import json
import re
from types import SimpleNamespace
from unittest.mock import patch

from odoo.exceptions import AccessError, UserError
from odoo.service.model import get_public_method
from odoo.tests import tagged
from odoo.tests.common import freeze_time

from ..reports.insights import Sheet, check_items, fact_sheet, fill, is_insight_request
from .test_report_store import PLANNER, FakeAI, TestReportStore

CONFIG = 'odoo.addons.pb_payai_reports.models.report_planner.PayaiReportPlanner._config'
BY_PERSON = 'Report on gross pay by employee last month'


class Ready(FakeAI):
    def is_available(self):
        return True


class InsightAI(Ready):
    """Answers the insights call from `answers`; `answers` may be callables given the prompt."""
    def __init__(self, answers=()):
        super().__init__()
        self.answers = list(answers)

    def generate_text(self, prompt, max_tokens=2000, temperature=0.7, **kwargs):
        if not prompt.startswith('You are a payroll'):
            return super().generate_text(prompt, max_tokens, temperature, **kwargs)
        self.prompts.append(prompt)
        if not self.answers:
            raise RuntimeError('provider is down: account 12345 over quota')
        answer = self.answers.pop(0)
        return answer(prompt) if callable(answer) else answer


def token_of(prompt, stand_in):
    return re.search(r'\{\{fig:(x_t\d+r\d+)\}\} "%s"' % re.escape(stand_in), prompt).group(1)


@freeze_time('2024-03-15 03:00:00')
@tagged('post_install', '-at_install', 'payai_reports', 'payai_insights')
class TestInsights(TestReportStore):

    def explain(self, user, report_id, ai=None, on=True, question=None, companies=None, via_ask=False):
        Report = self.Report.with_user(user).with_context(
            allowed_company_ids=(companies or user.company_ids).ids)
        # inside a test nothing is committed, so a second look at the database sees an empty chat
        planner = type(self.env['pb.payai.report.planner'])

        def config(this):
            if ai is None:
                return None
            return SimpleNamespace(report_insights=on(this.env.company) if callable(on) else on)
        with patch(PLANNER, return_value=ai), patch.object(type(self.Report), '_cleared_meanwhile', lambda *a: False), \
                patch.object(planner, '_config', config):
            if via_ask:
                return Report.rpc_ask(question, report_id)
            return Report.rpc_explain(report_id, question)

    def good(self, prompt):
        """Names the first person by token and gives that row's value and share."""
        row = token_of(prompt, 'Employee 1')
        return json.dumps({'insights': [
            {'kind': 'unusual', 'text': '{{fig:%s}} has the highest value at {{fig:%sc1}}, which is {{fig:%sc1pct}} of the total.'
             % (row, row, row)},
            {'kind': 'check', 'text': 'Look at the pay of {{fig:%s}} next.' % row}]})

    # ------------------------------------------------------------- the switch
    def test_i01_switched_off_nothing_leaves(self):
        page = self.ask(self.manager, BY_PERSON)
        ai = InsightAI([self.good])
        out = self.explain(self.manager, page['report_id'], ai=ai, on=False)
        self.assertFalse(out['ok'])
        self.assertIn('switched off', out['messages'][0])
        self.assertFalse(ai.prompts)
        out = self.explain(self.manager, page['report_id'], ai=None)
        self.assertFalse(out['ok'])
        self.assertIn('AI connection', out['messages'][0])

    # ------------------------------------------- stand-ins out, real names back
    def test_i02_people_and_companies_leave_under_stand_ins_and_come_back(self):
        page = self.ask(self.manager, BY_PERSON)
        ai = InsightAI([self.good])
        out = self.explain(self.manager, page['report_id'], ai=ai,
                           question='any insights on person two at %s? mail me at a.b@example.invalid' % self.a.name)
        self.assertTrue(out['ok'], out)
        sent = '\n'.join(ai.prompts)
        for secret in ('Person One', 'Person Two', 'person', self.a.name, 'example.invalid',
                       self.manager.login, self.manager.name, 'employee_id', '_id'):
            self.assertNotIn(secret.lower(), sent.lower().replace('a person', '').replace('person,', ''))
        self.assertIn('Employee 1', sent)
        self.assertIn('Employee 2', sent)
        self.assertIn('120', sent)                           # the figures themselves do go
        # no record id of an employee, a contract or a payslip
        self.assertNotIn('a.b@', sent)
        self.assertNotIn('"id"', sent)
        first, second = out['insights']
        self.assertEqual((first['kind'], second['kind']), ('unusual', 'check'))
        self.assertIn('Person One', first['text'])
        self.assertIn('120', first['text'])
        self.assertIn('60.0%', first['text'])
        self.assertNotIn('{{', first['text'] + second['text'])
        self.assertEqual(second['text'], 'Look at the pay of Person One next.')
        self.assertTrue(out['explained'])
        # kept with the report, shown again when it is opened, logged
        again = self.Report.with_user(self.manager).rpc_open(page['report_id'])
        self.assertEqual(again['insights'], out['insights'])
        log = self.env['pb.payai.report.log'].search([('report_ref', '=', page['report_id']), ('kind', '=', 'explained')])
        self.assertEqual(log.user_id, self.manager)
        # the chat keeps a line with no figure and no name of a person in it
        chat = self.env['payroll.ai.conversation'].with_user(self.manager).browse(out['session_id'])
        last = chat.get_history(limit=50)[-1]['content']
        self.assertIn('explained', last)
        self.assertNotIn('Person One', last)

    def test_i03_what_the_ai_typed_itself_is_thrown_away(self):
        page = self.ask(self.manager, BY_PERSON)

        def bad(prompt):
            row = token_of(prompt, 'Employee 1')
            return json.dumps({'insights': [
                {'kind': 'finding', 'text': 'Employee 1 earns 120 dollars.'},
                {'kind': 'finding', 'text': '{{fig:%s}} is paid twice as much.' % row},
                {'kind': 'finding', 'text': '{{fig:x_t9r9}} is the highest.'},
                {'kind': 'finding', 'text': '{{fig:%s}} is high because of overtime.' % row},
                {'kind': 'finding', 'text': '{{fig:%s}} <b>is</b> high.' % row},
                {'kind': 'finding', 'text': 'See http://example.invalid for {{fig:%s}}.' % row}]})
        out = self.explain(self.manager, page['report_id'], ai=InsightAI([bad, bad]))
        self.assertFalse(out['ok'])
        self.assertFalse(self.Report.browse(page['report_id']).insights_json)

        def mixed(prompt):
            row = token_of(prompt, 'Employee 2')
            return json.dumps({'insights': [
                {'kind': 'finding', 'text': 'Employee 2 earns 80.'},
                {'kind': 'nonsense', 'text': '{{fig:%s}} is the lowest.' % row}]})
        out = self.explain(self.manager, page['report_id'], ai=InsightAI([mixed]))
        self.assertTrue(out['ok'], out)
        self.assertEqual(out['insights'], [{'kind': 'finding', 'text': 'Person Two is the lowest.'}])
        for junk in ('not json', '[]', '{"insights": "x"}', '{"insights": [1, null, {"text": 5}]}'):
            self.assertFalse(self.explain(self.manager, page['report_id'], ai=InsightAI([junk, junk]))['ok'])
        # a provider fault is never shown
        out = self.explain(self.manager, page['report_id'], ai=InsightAI([]))
        self.assertNotIn('12345', json.dumps(out))

        # the AI types a real person's name, a row's name, a link or an odd digit itself
        def typed(prompt):
            row = token_of(prompt, 'Employee 1')
            return json.dumps({'insights': [
                {'text': 'Person Two is below {{fig:%s}}.' % row},
                {'text': 'See example.com about {{fig:%s}}.' % row},
                {'text': '{{fig:%s}} rose by \u2169.' % row},
                {'text': '{{fig:%s\uff11}} is high.' % row[:-1]},
                {'text': '\uff5b\uff5bfig:%s\uff5d\uff5d is high.' % row},
                {'text': '{{fig:%s}} is at {{fig:%sc1}} and\u200b{{fig:%sc1pct}}.' % (row, row, row)},
                # the value of another row beside this row's name
                {'text': '{{fig:%s}} earned {{fig:%sc1}}.' % (row, token_of(prompt, 'Employee 2'))},
                {'text': 'The highest is {{fig:%sc1}}.' % row},
                # "A at <a> against <a> for B": B never gets a value of its own
                {'text': '{{fig:%s}} was paid {{fig:%sc1}} compared with {{fig:%sc1}} for {{fig:%s}}.'
                 % (row, row, row, token_of(prompt, 'Employee 2'))},
                {'text': '{{fig:%s}} earned one dollar.' % row},
                {'text': '{{fig:%s}} is at {{fig:%sc1}} and\u034f {{fig:%sc1pct}}.' % (row, row, row)}]})
        self.assertFalse(self.explain(self.manager, page['report_id'], ai=InsightAI([typed, typed]))['ok'])

        def two(prompt):
            one, other = token_of(prompt, 'Employee 1'), token_of(prompt, 'Employee 2')
            return json.dumps({'insights': [{'text': '{{fig:%s}} is at {{fig:%sc1}}, while {{fig:%s}} is at {{fig:%sc1}}.'
                                             % (one, one, other, other)}]})
        out = self.explain(self.manager, page['report_id'], ai=InsightAI([two]))
        self.assertTrue(out['ok'], out)
        self.assertRegex(out['insights'][0]['text'], r'Person One is at \S*120\S*, while Person Two is at \S*80')

    def test_i03b_a_connection_that_is_not_usable_gets_nothing(self):
        page = self.ask(self.manager, BY_PERSON)

        class Down(InsightAI):
            def is_available(self):
                return False
        ai = Down([self.good])
        out = self.explain(self.manager, page['report_id'], ai=ai)
        self.assertFalse(out['ok'])
        self.assertFalse(ai.prompts)

    def test_i03c_a_pay_item_named_after_a_person(self):
        """A label that is free text (a deduction called "Loan - Person Two") is cleaned on the
        way out and read as it is on the way back."""
        page = self.ask(self.manager, BY_PERSON)
        row = self.Report.browse(page['report_id'])
        doc = json.loads(row.doc_json)
        doc['datasets']['zz'] = {
            'columns': [{'key': 'deduction_type', 'type': 'text', 'label': 'Kind'},
                        {'key': 'value', 'type': 'money', 'format': 'money', 'currency': 'USD', 'label': 'Deductions'}],
            'rows': [['Loan - Person Two12345 p.two@example.invalid', 30.0], ['Tax', 10.0],
                     ['Advance manager acct 1234 5678 9012 SN12345', 5.0]],
            'source': {'group_by': ['deduction_type'], 'measure': 'deductions'}, 'totals': {'value': 'sum'}}
        doc['blocks'].append({'type': 'table', 'dataset': 'zz', 'title': 'Deductions by kind'})
        row.write({'doc_json': json.dumps(doc)})

        def about_loan(prompt):
            token = re.search(r'\{\{fig:(x_t\d+r\d+)\}\} "Loan', prompt).group(1)
            return json.dumps({'insights': [{'text': '{{fig:%s}} is the largest at {{fig:%sc1}}.' % (token, token)}]})
        ai = InsightAI([about_loan])
        out = self.explain(self.manager, page['report_id'], ai=ai)
        self.assertTrue(out['ok'], out)
        sent = '\n'.join(ai.prompts)
        self.assertNotIn('person two', sent.lower())
        self.assertNotIn('p.two@', sent)
        self.assertNotIn('12345', sent)
        self.assertNotIn('5678', sent)
        self.assertNotIn('Advance manager', sent)             # the sign-in name before the "@"
        self.assertNotIn('Sample', sent)
        self.assertIn('Loan - Person Two12345 p.two@example.invalid is the largest at', out['insights'][0]['text'])

    def test_i03d_a_connection_shared_by_another_company_is_used(self):
        """Reports use the connection the chat uses. A company without its own connection
        works through the one another company shares, as the settings screen says."""
        Cfg = self.env['payroll.ai.config'].sudo()
        Cfg.search([]).write({'is_active': False})
        shared = Cfg.create({'provider_type': 'openai', 'purpose': 'insights', 'is_active': True,
                             'company_id': self.b.id, 'api_key': 'made-up-for-a-test'})
        planner = self.env['pb.payai.report.planner'].with_user(self.manager).with_company(self.a)
        self.assertEqual(planner._config(), shared)
        self.assertEqual(planner._config(), Cfg.with_company(self.a).get_active_config())

    # ----------------------------------------------------------- who may ask
    def test_i04_only_the_owner_with_the_payai_role(self):
        page = self.ask(self.manager, BY_PERSON)
        ai = InsightAI([self.good])
        with self.assertRaises(UserError):
            self.explain(self.officer, page['report_id'], ai=ai)
        with self.assertRaises(UserError):                  # refused: no role, or not their report
            self.explain(self.employee, page['report_id'], ai=ai)
        payai = self.env.ref('pb_payroll_ai_insights.group_payai_user')
        self.manager.write({'group_ids': [(3, payai.id)]})
        if not self.manager.has_group('pb_payroll_ai_insights.group_payai_user'):
            with self.assertRaises(AccessError):
                self.explain(self.manager, page['report_id'], ai=ai)
        self.assertFalse(ai.prompts)
        get_public_method(self.Report, 'rpc_explain')
        with self.assertRaises(AccessError):
            get_public_method(self.Report, '_explain')
        planner = self.env['pb.payai.report.planner']
        for name in ('explain', '_config', '_provider'):
            with self.assertRaises(AccessError):
                get_public_method(planner, name)

    def test_i05_access_taken_away_nothing_leaves(self):
        page = self.ask(self.both, BY_PERSON, companies=self.a | self.b)
        ai = InsightAI([self.good, self.good])
        # other companies ticked: the figures are not explained
        out = self.explain(self.both, page['report_id'], ai=ai, companies=self.a)
        self.assertFalse(out['ok'])
        # both ticked, but only the company the person works in has switched it on
        out = self.explain(self.both, page['report_id'], ai=ai, companies=self.a | self.b,
                           on=lambda company: company == self.a)
        self.assertFalse(out['ok'])
        self.assertIn('switched off', out['messages'][0])
        self.assertFalse(ai.prompts)
        self.both.write({'company_ids': [(3, self.b.id)]})
        out = self.explain(self.both, page['report_id'], ai=ai, companies=self.a)
        self.assertTrue(out['hidden'])
        self.assertFalse(out.get('insights'))
        self.assertFalse(ai.prompts)

    def test_i06_stored_insights_are_hidden_with_the_figures(self):
        page = self.ask(self.both, BY_PERSON, companies=self.a | self.b)
        out = self.explain(self.both, page['report_id'], ai=InsightAI([self.good]), companies=self.a | self.b)
        self.assertTrue(out['ok'] and out['insights'], out)
        self.both.write({'company_ids': [(3, self.b.id)]})
        hidden = self._both(self.a).rpc_open(page['report_id'])
        self.assertTrue(hidden['hidden'])
        self.assertNotIn('Person', json.dumps(hidden))

    # ------------------------------------------------------------ the chat box
    def test_i07_the_box_tells_explaining_from_changing(self):
        page = self.ask(self.manager, BY_PERSON)
        ai = InsightAI([self.good])
        out = self.explain(self.manager, page['report_id'], ai=ai, via_ask=True,
                           question='I want you to do some analysis and give me insights on this report')
        self.assertTrue(out['ok'] and out['insights'], out)
        self.assertEqual(out['report_id'], page['report_id'])
        # a measure in the sentence: it is a change to the report, and the insights go
        changed = self.ask(self.manager, 'analyse net pay by employee last month', page['report_id'])
        self.assertTrue(changed['ok'], changed)
        self.assertEqual(changed['insights'], [])
        # nothing on screen
        out = self.explain(self.manager, None, ai=ai, via_ask=True, question='give me insights')
        self.assertFalse(out['ok'])
        self.assertIn('first', out['messages'][0])
        # made again: the old explanation is not shown beside new figures
        self.explain(self.manager, page['report_id'], ai=InsightAI([self.good]))
        fresh = self.Report.with_user(self.manager).rpc_refresh(page['report_id'])
        self.assertEqual(fresh['insights'], [])

    # ------------------------------------------------------------ chat charts
    def chart_message(self, user, labels, values, title='Gross pay by person', role='assistant'):
        chat = self.env['payroll.ai.conversation'].with_user(user).create({'name': 'Charts', 'user_id': user.id})
        chart = {'type': 'bar', 'data': {'labels': labels, 'datasets': [{'label': 'Gross pay', 'data': values}]},
                 'options': {'plugins': {'title': {'display': True, 'text': title}}}}
        return chat, chat.add_message(role, 'Here is the chart.', chart_config=chart)

    def explain_chart(self, user, message_id, ai=None, on=True, question=None):
        Report = self.Report.with_user(user).with_context(allowed_company_ids=user.company_ids.ids)
        planner = type(self.env['pb.payai.report.planner'])
        with patch(PLANNER, return_value=ai), patch.object(
                planner, '_config', lambda this: SimpleNamespace(report_insights=on) if ai is not None else None):
            return Report.rpc_explain_chart(message_id, question)

    def test_i10_a_chat_chart_is_explained_with_names_kept_home(self):
        self.env['hr.department'].create({'name': 'Sales', 'company_id': self.a.id})
        chat, message = self.chart_message(self.manager, ['Person One', 'Sales', 'Person Two'], [120, 300, 80])

        def answer(prompt):
            row = re.search(r'\{\{fig:(x_t1r\d+)\}\} "Item 1"', prompt).group(1)
            return json.dumps({'insights': [
                {'kind': 'finding', 'text': '{{fig:%s}} is at {{fig:%sc1}}, which is {{fig:%sc1pct}} of the total.' % (row, row, row)},
                {'kind': 'check', 'text': 'Person Two is low.'}]})
        ai = InsightAI([answer])
        out = self.explain_chart(self.manager, message.id, ai=ai)
        self.assertTrue(out['ok'], out)
        sent = '\n'.join(ai.prompts)
        self.assertNotIn('Person One', sent)
        self.assertNotIn('Person Two', sent)
        self.assertIn('"Sales"', sent)                       # a department's name goes as it is
        self.assertIn('Item 2', sent)
        self.assertEqual(out['insights'], [{'kind': 'finding', 'text': 'Person One is at 120, which is 24.0% of the total.'}])
        # kept with the message and handed back with the chat's history, which now names its rows
        row = chat.get_history(limit=5)[-1]
        self.assertEqual((row['id'], row['explained']), (message.id, out['insights']))
        # switched off, or no chart, or not an answer: nothing leaves
        quiet = InsightAI([answer])
        self.assertIn('switched off', self.explain_chart(self.manager, message.id, ai=quiet, on=False)['messages'][0])
        plain = chat.add_message('assistant', 'No chart here.')
        asked = chat.add_message('user', 'mine', chart_config={'data': {'labels': ['a'], 'datasets': [{'data': [1]}]}})
        for other in (plain.id, asked.id, 0, 'x', None, 10 ** 9, 1e309):
            self.assertFalse(self.explain_chart(self.manager, other, ai=quiet)['ok'])
        self.assertFalse(quiet.prompts)
        # somebody else's chat is refused outright
        with self.assertRaises(AccessError):
            self.explain_chart(self.officer, message.id, ai=quiet)
        self.assertFalse(quiet.prompts)
        get_public_method(self.Report, 'rpc_explain_chart')
        Report = self.Report.with_user(self.manager)
        self.assertTrue(Report.rpc_wants_insight('explain this chart'))
        for yes in ('give me insights and recommendations', 'Explain the chart above', 'what stands out in this graph?',
                    'giải thích biểu đồ này', 'jelaskan grafik ini', 'any recommendations?', 'Explain this bar chart',
                    'What does this chart mean?', 'Explain this stacked bar chart', 'Biểu đồ này có ý nghĩa gì?',
                    'Apa arti grafik ini?', 'Tolong jelaskan grafik batang ini', 'How should I interpret this chart?',
                    'Biểu đồ này cho thấy điều gì?', 'Jelaskan grafik di atas'):
            self.assertTrue(Report.rpc_wants_insight(yes), yes)
        for no in ('create a report with insights', 'show headcount by department as a bar chart', 'hello', 5,
                   'create a chart of pay by department and explain it', 'explain this chart by department',
                   'analysis of gross pay for last year', 'Explain my payslip', 'Can you explain gross pay?',
                   'Tell me more about maternity leave', 'Explain the chart of accounts', 'Explain 2 + 2',
                   'Giải thích cách tạo biểu đồ này', 'Jelaskan cara menghapus grafik ini',
                   'Create the chart and explain it', 'Hãy tạo biểu đồ này và giải thích nó',
                   'Buat grafik ini dan jelaskan hasilnya'):
            self.assertFalse(Report.rpc_wants_insight(no), no)

    def test_i11_a_chart_of_averages_has_no_shares(self):
        from ..reports.insights import chart_document
        fmt = lambda value, spec: ('%%.%df' % spec.get('decimals', 0)) % value    # noqa: E731
        doc = chart_document({'type': 'bar', 'data': {'labels': ['A', 'B'], 'datasets': [{'label': 'Average pay', 'data': [10.5, 20]}]}})
        sheet = fact_sheet(doc, fmt, lambda d, i: '')
        self.assertEqual(sheet.facts['x_t1r1c1']['real'], '10.5')
        self.assertFalse([k for k in sheet.facts if k.endswith(('pct', 'sum', 'avg', 'xavg'))])
        # a head count month after month does not add up; pay month after month does
        months = ['Jan 2026', 'Feb 2026']
        for label, when in (('Headcount', months), ('Employee Count', months), ('Headcount', ['31 Jan 2026', '28 Feb 2026']),
                            ('Headcount', ['2026Q1', '2026Q2']), ('Headcount', ['01/26', '02/26']), ('Headcount', ['Mon', 'Tue']),
                            (['Headcount', 'by month'], ['Apr', 'May'])):
            stock = chart_document({'data': {'labels': when, 'datasets': [{'label': label if isinstance(label, str) else 'Sales', 'data': [100, 101]}]},
                                    'options': {'plugins': {'title': {'text': label}}}})
            self.assertNotIn('x_t1c1sum', fact_sheet(stock, fmt, lambda d, i: '').facts)
        flow = chart_document({'data': {'labels': months, 'datasets': [{'label': 'Gross pay', 'data': [1, 2]}]}})
        sheet = fact_sheet(flow, fmt, lambda d, i: '')
        self.assertEqual((sheet.facts['x_t1c1sum']['real'], sheet.facts['x_t1c1avg']['real'], sheet.facts['x_t1r1c1']['real']),
                         ('3', '1.5', '1'))
        two = chart_document({'data': {'labels': ['A', ['West', 'Coast']], 'datasets': [
            {'label': 'Net', 'data': [1, 2]}, {'label': 'Gross', 'data': [3, 4]}]}})
        sheet = fact_sheet(two, fmt, lambda d, i: '')
        self.assertEqual(sheet.facts['x_t1r2']['real'], 'West Coast')
        # several data sets: no whole-column figure at all (too easily said of the wrong one)
        self.assertFalse([k for k in sheet.facts if re.fullmatch(r'x_t1c\d+(sum|avg)', k)])
        self.assertIn('x_t1r1c2pct', sheet.facts)
        self.assertEqual(sheet.row_names & {'net', 'gross'}, {'net', 'gross'})      # nor typed by name
        # one data set: a total is a total and an average an average, also with the column named between
        one = fact_sheet(chart_document({'data': {'labels': ['East', 'West'], 'datasets': [
            {'label': 'Gross', 'data': [70, 110]}]}}), fmt, lambda d, i: '')
        good = ['{{fig:x_t1c1}} totals {{fig:x_t1c1sum}}.', '{{fig:x_t1c1}} averages {{fig:x_t1c1avg}}.',
                'The total for {{fig:x_t1c1}} is {{fig:x_t1c1sum}}.',
                '{{fig:x_t1r1}} is at {{fig:x_t1r1c1}}, of a total of {{fig:x_t1c1sum}}.',
                '{{fig:x_t1r1}} is at {{fig:x_t1r1c1}}, against {{fig:x_t1r2}} at {{fig:x_t1r2c1}}.',
                'The total is {{fig:x_t1c1sum}} and the average is {{fig:x_t1c1avg}}.',
                'The highest value, {{fig:x_t1r2c1}}, is for {{fig:x_t1r2}}.']
        wrong = ['{{fig:x_t1c1}} totals {{fig:x_t1c1avg}}.', '{{fig:x_t1c1}} averages {{fig:x_t1c1sum}}.',
                 'The total for {{fig:x_t1c1}} is {{fig:x_t1c1avg}}.', 'Tổng của {{fig:x_t1c1}} là {{fig:x_t1c1avg}}.',
                 '{{fig:x_t1c1}} totals {{fig:x_t1c1sum}} for {{fig:x_t1r1}}.',
                 'The total and average are {{fig:x_t1c1avg}} and {{fig:x_t1c1sum}}.',
                 'The amount is {{fig:x_t1c1sum}} on average.',
                 '{{fig:x_t1r1}} has {{fig:x_t1r1c1}}. It is {{fig:x_t1r1c1}} for {{fig:x_t1r2}} with a share of {{fig:x_t1r2c1pct}}.',
                 'The total is {{fig:x_t1c1sum}} for {{fig:x_t1r1}}. Its share is {{fig:x_t1r1c1pct}}.',
                 '{{fig:x_t1r1}} is at {{fig:x_t1r1c1}}. West is at {{fig:x_t1r1c1}}.']
        for text in good + wrong:
            kept, _refused = check_items({'insights': [{'kind': 'finding', 'text': text}]}, one.facts, one.row_names)
            self.assertEqual(bool(kept), text in good, text)
        # a chart that cannot be read whole is not read at all
        ok = {'label': 'x', 'data': [1]}
        for junk in (None, {}, {'data': {}}, {'data': {'labels': [], 'datasets': [ok]}},
                     {'data': {'labels': ['a'], 'datasets': True}}, {'data': {'labels': ['a'], 'datasets': [True]}},
                     {'data': {'labels': ['a'], 'datasets': [{'data': ['x']}]}},
                     {'data': {'labels': ['a'], 'datasets': [{'data': [{'x': 1, 'y': 2}]}]}},
                     {'data': {'labels': ['a', 'b'], 'datasets': [{'data': [1]}]}},
                     {'data': {'labels': ['a', {'k': 1}], 'datasets': [{'data': [1, 2]}]}},
                     {'data': {'labels': ['a'] * 51, 'datasets': [{'data': [1] * 51}]}},
                     {'data': {'labels': ['a', 'b'], 'datasets': [{'data': [0.00001, 2]}]}},
                     {'data': {'labels': ['a', 'b'], 'datasets': [{'data': [0.00011, -0.0001]}]}},
                     {'data': {'labels': ['a', 'b'], 'datasets': [{'data': [1, 10 ** 320]}]}},
                     {'data': {'labels': ['a', 'b', 'c'], 'datasets': [{'data': [36, None, 92]}]}},
                     {'data': {'labels': ['a'], 'datasets': [{'label': 'x' * 200 + 'Net', 'data': [1]},
                                                              {'label': 'x' * 200 + 'Gross', 'data': [2]}]}},
                     {'data': {'labels': ['a'], 'datasets': [{'label': ['Gross'], 'data': [1]}, {'label': ['Net'], 'data': [2]}]}},
                     {'data': {'labels': ['a'], 'datasets': [{'label': 'Pay', 'data': [1]}, {'label': 'pay', 'data': [2]}]}},
                     {'data': {'labels': ['a'], 'datasets': [ok] * 8}},
                     {'data': {'labels': ['a'], 'datasets': [{'data': [float('nan')]}]}}):
            self.assertIsNone(chart_document(junk), junk)

    def test_i12_chart_words_go_out_only_when_known(self):
        from ..reports.insights import strict_cleaner
        strict = strict_cleaner(lambda text: text, known={'sales', 'research and development'}, words={'sales'})
        for same in ('Sales', 'Research and Development', 'Gross pay by department', 'Jan 2026', '2026-01',
                     'T1/2026', 'Q2', 'Lương theo phòng ban', 'Full time', '31 Jan 2026', '20-29', '60+', '2026'):
            self.assertEqual(strict(same), same)
        for text, out in (('Mai', '…'), ('Pay for Mai (js7)', 'Pay for … (…)'), ('Mai E1234', '… …'),
                          ('1234/5678/9012', '…/…/…'), ('1234\u00a05678\u00a09012', '…\u00a0…\u00a0…'),
                          ('"alex smith"@example.com', '"… …"@….…'), ('Maria', '…'), ('Marketing', '…'),
                          ('Sales 123', 'Sales …'), ('Staff 42', 'Staff …'), ('Staff 2025', 'Staff …'),
                          ('Top 10 departments', 'Top … departments'), ('Staff 12/34/56/78', 'Staff …/…/…/…'),
                          ('Staff 12_34_56_78', 'Staff …_…_…_…'), ('Pay for "bao chi"@pay.net', '… … "… …"@….…'),
                          ('bao!@pay.net', '…!@….…'), ('²²²²', '…'), ('57%', '…%'), ('$74.19', '$….…'), ('87.34', '….…')):
            self.assertEqual(strict(text), out)
        # a word of somebody's name or sign-in is never an ordinary word
        for text, out in (('Staff 73 in June', 'Staff … in June'), ('Pay for 73 per week', 'Pay for … per week'),
                          ('Staff 73 in June <pay@example.org>', '… … … … <…@….…>'), ('june!smith@example.org', '…!…@….…')):
            self.assertEqual(strict(text), out)
        strict = strict_cleaner(lambda text: text, known={'js7', 'sales@hq', 'other'}, people={'bao', 'chi', 't42', 'may', 'js7', 'other'})
        for text, out in (('Bảo Chi', '… …'), ('Staff T42', 'Staff …'), ('Chi phí lương', '… phí lương'), ('May 2026', '… …'),
                          ('JS7', '…'), ('Sales@HQ', '…@…'), ('Other', '…')):
            self.assertEqual(strict(text), out)
        # in the flow: the title, the data set's name and the labels of one chart
        self.env['hr.department'].create({'name': 'Zebra Logistics', 'company_id': self.a.id})
        self.env['hr.employee'].create({'name': 'Mai', 'company_id': self.a.id})
        chat, message = self.chart_message(self.manager, ['Zebra Logistics', 'Mai', 'E1234', 'Quokka'], [1, 2, 3, 4],
                                           title='Pay for Mai (js7)')
        ai = InsightAI([lambda prompt: json.dumps({'insights': [
            {'kind': 'finding', 'text': '{{fig:x_t1r2}} is at {{fig:x_t1r2c1}}.'}]})])
        out = self.explain_chart(self.manager, message.id, ai=ai)
        self.assertEqual(out['insights'], [{'kind': 'finding', 'text': 'Mai is at 2.'}])
        sent = '\n'.join(ai.prompts)
        for gone in ('Mai', 'js7', 'E1234', 'Quokka'):
            self.assertNotIn(gone, sent)
        self.assertIn('"Zebra Logistics"', sent)
        self.assertIn('Item 3', sent)

    def test_i13_the_companies_of_the_chart_must_be_on(self):
        planner = type(self.env['pb.payai.report.planner'])
        ai = InsightAI(['{}'] * 6)

        def run(user, message, companies, on):
            Report = self.Report.with_user(user).with_context(allowed_company_ids=companies.ids)
            with patch(PLANNER, return_value=ai), patch.object(
                    planner, '_config', lambda this: SimpleNamespace(report_insights=this.env.company in on)):
                return Report.rpc_explain_chart(message.id)
        # made while working in both companies; only one has switched this on. Changing the
        # company ticked now changes nothing.
        Chat = self.env['payroll.ai.conversation'].with_user(self.both).with_context(
            allowed_company_ids=(self.a | self.b).ids)
        chat = Chat.create({'name': 'Charts', 'user_id': self.both.id})
        message = chat.add_message('assistant', 'Here.', chart_config={
            'data': {'labels': ['A', 'B'], 'datasets': [{'label': 'Gross pay', 'data': [1, 2]}]}})
        self.assertEqual(json.loads(message.chart_companies_json), (self.a | self.b).ids)
        self.assertIn('switched off', run(self.both, message, self.a, self.a)['messages'][0])
        self.assertFalse(ai.prompts)
        run(self.both, message, self.a, self.a | self.b)
        self.assertEqual(len(ai.prompts), 2)                 # sent (and the empty answer asked again)
        # a company's own connection decides, also one that is not in use: it does not borrow another's "on"
        self.env['payroll.ai.config'].sudo().create({
            'provider_type': 'ollama', 'purpose': 'insights', 'company_id': self.b.id,
            'is_active': False, 'report_insights': False})
        self.assertIn('switched off', run(self.both, message, self.a, self.a | self.b)['messages'][0])
        # a chart from before its companies were recorded, or with a damaged record: not explained
        for old in (False, '[1, "2"]', 'x', '[]'):
            message.sudo().write({'chart_companies_json': old})
            self.assertIn('too old', run(self.both, message, self.a | self.b, self.a | self.b)['messages'][0])
        message.sudo().write({'chart_companies_json': json.dumps((self.a | self.b).ids)})
        # no longer a member of one of the chart's companies: the chart is not explained at all
        self.both.sudo().write({'company_ids': [(3, self.b.id)]})
        self.assertIn('could not find', run(self.both, message, self.a, self.a | self.b)['messages'][0])
        self.assertEqual(len(ai.prompts), 2)

    # ------------------------------------------------------- the pure parts
    def test_i08_words_that_ask_for_insights(self):
        for yes in ('give me insights', 'Analyse this', 'analyze it please', 'what stands out?', 'explain this report',
                    'phân tích báo cáo này', 'jelaskan laporan ini', 'any outliers?'):
            self.assertTrue(is_insight_request(yes), yes)
        for no in ('split it by department', 'make it a one-page summary', 'turn it into slides', '', None, 5,
                   'show explained variance', 'Show the analysis by department for last year',
                   'analyse it per job title', 'give me the insights as a pdf', 'explain it in a bar chart',
                   'Show the analysis by employee', 'Show monthly analysis'):
            self.assertFalse(is_insight_request(no), no)

    def test_i09_the_fact_sheet(self):
        doc = {
            'meta': {'title': 'People and pay at Sample North', 'subtitle': 'February'},
            'figures': {'f_total': {'label': 'Gross pay', 'value': 200}, 'bad id': {'label': 'x', 'value': 1},
                        'a@b.example': {'label': 'y', 'value': 1}},
            'datasets': {
                'a': {'columns': [{'key': 'employee', 'type': 'text'}, {'key': 'value', 'type': 'money', 'label': 'Gross'}],
                      'rows': [['Ann Lee', 150.0], ['Bo Tran', 50.0]], 'source': {'group_by': ['employee']}},
                'b': {'columns': [{'key': 'month', 'type': 'text'}, {'key': 'series_a', 'type': 'money', 'label': 'Ann Lee'},
                                  {'key': 'series_b', 'type': 'money', 'label': 'Other'}],
                      'rows': [['Jan', 100.0, 5.0], ['Feb', 150.0, 0.0]], 'source': {'group_by': ['month', 'employee']}},
                'c': {'columns': [{'key': 'department', 'type': 'text'}, {'key': 'value', 'type': 'money'}],
                      'rows': [['Sample North Sales', 7.0]], 'totals': {'value': 'none'},
                      'source': {'group_by': ['department'], 'measure': 'average_gross'}}},
            'blocks': [{'type': 'table', 'dataset': 'a', 'title': 'Gross by employee'},
                       {'type': 'chart', 'dataset': 'b', 'title': 'Gross by month'},
                       {'type': 'chart', 'dataset': 'a', 'title': 'again'},
                       {'type': 'table', 'dataset': 'c', 'title': 'Average by department'},
                       {'type': 'table', 'dataset': 'missing'}, 'junk']}
        sheet = fact_sheet(doc, lambda value, spec: '%s!' % round(float(value), 3), lambda d, i: 'two hundred',
                           hide=['Sample North'], plain=['Other'])
        self.assertEqual(sheet.facts['x_t2c2'], {'real': 'Other', 'sent': 'Other'})
        sent = '\n'.join(sheet.lines)
        self.assertNotIn('Ann Lee', sent)
        self.assertNotIn('Bo Tran', sent)
        self.assertNotIn('Sample North', sent)
        self.assertIn('[company] Sales', sent)
        self.assertNotIn('bad id', sent)
        self.assertNotIn('a@b', sent)
        # the same person is the same stand-in in both tables, as a row and as a column
        self.assertEqual(sheet.facts['x_t1r1'], {'real': 'Ann Lee', 'sent': 'Employee 1'})
        self.assertEqual(sheet.facts['x_t2c1'], {'real': 'Ann Lee', 'sent': 'Employee 1'})
        self.assertEqual(sheet.facts['x_t1r1c1pct']['real'], '0.75!')
        self.assertEqual(sheet.facts['x_t1r1c1xavg']['real'], '1.5!')
        self.assertEqual(sheet.facts['x_t2r2c1chg']['real'], '50.0!')
        self.assertEqual(sheet.facts['x_t2r2c1chgpct']['real'], '0.5!')
        # in a table with a column per person, a value needs its own column named before it
        ok = '{{fig:x_t2r2}}: {{fig:x_t2c1}} is at {{fig:x_t2r2c1}}.'.replace(': ', ' shows that ')
        wrong = ok.replace('x_t2r2c1}}', 'x_t2r2c2}}')
        kept, _n = check_items({'insights': [{'text': ok}, {'text': wrong}, {'text': '{{fig:x_t2r2}} is at {{fig:x_t2r2c1}}.'}]},
                               sheet.facts)
        self.assertEqual([k['text'] for k in kept], [ok])
        for bad in (
                # the second column is named but gets the first column's value
                '{{fig:x_t2r2}} shows {{fig:x_t2c1}} at {{fig:x_t2r2c1}} compared with {{fig:x_t2r2c1}} for {{fig:x_t2c2}}.',
                # the total of the whole table right after a row's name
                '{{fig:x_t1r1}} has {{fig:x_t1c1sum}} in all.',
                '{{fig:x_t1r1}} fell to nought.', '{{fig:x_t1r1}} had a trio of rises.'):
            self.assertEqual(check_items({'insights': [{'text': bad}]}, sheet.facts), ([], 1), bad)
        fine = '{{fig:x_t1r1}} is at {{fig:x_t1r1c1}}, against a total of {{fig:x_t1c1sum}}.'
        self.assertEqual(len(check_items({'insights': [{'text': fine}]}, sheet.facts)[0]), 1)
        self.assertNotIn('x_t2r2c2chgpct', {k for k in sheet.facts if sheet.facts[k]['real'] == 'nan!'})
        # averages are never added up or shared out
        self.assertFalse([k for k in sheet.facts if k.startswith('x_t3') and k.endswith(('sum', 'avg', 'pct'))])
        self.assertNotIn('x_t4', sheet.facts)
        items, refused = check_items({'insights': [
            {'kind': 'finding', 'text': '{{fig:x_t1r1}} is at {{fig:x_t1r1c1}}.'},
            {'kind': 'finding', 'text': '{{fig:x_t1r1}}{{fig:x_t1r1c1}}'},
            {'kind': 'finding', 'text': 'Ann Lee is at 150.'}] + [{'text': 'More.'}] * 20}, sheet.facts)
        self.assertEqual(len(items), 6)                      # eight read, two refused
        self.assertEqual(refused, 2)
        # a table longer than what is shown: totals and shares are still of the whole table
        long = {'meta': {}, 'figures': {'x_t1r1c1': {'label': 'collides', 'value': 1},
                                        'f_text': {'label': 'damaged', 'value': 'Ann Lee a@b.example'},
                                        'f_inf': {'label': 'damaged', 'value': float('inf')}}, 'blocks': [{'dataset': 'l', 'title': 'Long'}],
                'datasets': {'l': {'columns': [{'key': 'department', 'type': 'text'}, {'key': 'value', 'type': 'money'}],
                                   'rows': [['D%d' % n, 100.0] for n in range(100)], 'source': {'group_by': ['department']}}}}
        big = fact_sheet(long, lambda value, spec: '%s!' % round(float(value), 3), lambda d, i: 'collides')
        self.assertEqual(big.facts['x_t1c1sum']['real'], '10000.0!')
        self.assertEqual(big.facts['x_t1r1c1pct']['real'], '0.01!')
        self.assertEqual(big.facts['x_t1r1c1']['real'], '100.0!')        # not the stored figure of the same id
        self.assertNotIn('x_t1r51', big.facts)
        self.assertFalse({'f_text', 'f_inf'} & set(big.facts))
        whole = {'meta': {}, 'blocks': [{'dataset': 'j', 'title': 'Joiners'}], 'datasets': {'j': {
            'columns': [{'key': 'department', 'type': 'text'}, {'key': 'value', 'type': 'integer', 'format': 'integer'}],
            'rows': [['A', 1], ['B', 2]], 'source': {'group_by': ['department']}}}}
        seen = []
        fact_sheet(whole, lambda value, spec: seen.append((float(value), spec.get('format'), spec.get('decimals'))) or 'x',
                   lambda d, i: '')
        self.assertIn((1.5, 'number', 1), seen)
        # a table by month AND department is not a month-by-month line
        mixed = {'meta': 'damaged', 'figures': [], 'blocks': [{'dataset': 'm', 'title': 'M'}],
                 'datasets': {'m': {'columns': [{'key': 'month', 'type': 'text'}, {'key': 'department', 'type': 'text'},
                                                {'key': 'value', 'type': 'money'}],
                                    'rows': [['Jan', 'East', 100.0], ['Jan', 'West', 150.0]],
                                    'source': {'group_by': ['month', 'department']}}}}
        flat = fact_sheet(mixed, lambda value, spec: str(value), lambda d, i: '')
        self.assertFalse([k for k in flat.facts if k.endswith(('chg', 'chgpct'))])
        ranked = {'meta': {}, 'blocks': [{'dataset': 'r', 'title': 'R'}],
                  'datasets': {'r': {'columns': [{'key': 'month', 'type': 'text'}, {'key': 'value', 'type': 'money'}],
                                     'rows': [['Mar', 200.0], ['Jan', 100.0]], 'source': {'group_by': ['month']}}}}
        self.assertFalse([k for k in fact_sheet(ranked, lambda value, spec: str(value), lambda d, i: '').facts
                          if k.endswith(('chg', 'chgpct'))])
        self.assertEqual(fill(items[0]['text'], sheet.facts), 'Ann Lee is at 150.0!.')
        self.assertIsInstance(Sheet(str), Sheet)


for _name in dir(TestReportStore):
    if _name.startswith('test_') and callable(getattr(TestReportStore, _name) or 0):
        setattr(TestInsights, _name, None)           # the store's own tests run in their own class
