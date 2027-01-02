# -*- coding: utf-8 -*-
"""CHARTFIX (owner, 28 Dec 2026) — words that ask for a chart are answered.

"Show headcount by department as a bar chart" opens with a LOOK verb, so the
command path read it as "open the screen called headcount by department bar
chart" and asked "Which screen do you mean?". A suggested follow-up ("Would
you like a bar chart of …?") went to the model's tool call and came back as
the command list. Both are questions for the answer path, which draws charts.
The screens that have "chart" in their own name stay doors.
"""
from unittest.mock import patch

from odoo.tests.common import TransactionCase, tagged

from odoo.addons.pb_payai_actions.payai import i18n, registry, runner
from odoo.addons.pb_payroll_ai_insights.tests.common import payai_group_ids

CHART_ASKS = (
    'create a chart with count of employees per department', 'Show me the chart with count of employees per department',
    'chart with count of employees per department', 'make me a graph of leave by type',
    'Show headcount by department as a bar chart',
    'Would you like a bar chart of the department headcounts available in this data instead?',
    'pie chart of leave by type',
    'Show me a graph of payroll cost',
    'chart headcount by department',
    'Draw a chart of overtime by month',
    'Give me a line graph for net pay',
    'payroll cost for the last six months in a chart',
    'Can you plot net pay by month',
    'Show me the overtime chart',
    'Show the headcount chart',
    'Leave by type as a pie',
    'payroll cost by month in a nice graph',
    'Vẽ đồ thị lương theo tháng',
    'Vẽ biểu đồ cột số nhân viên theo phòng ban',
    'bieu do luong theo thang',
)
NOT_CHART_ASKS = (
    'create a new employee', 'show me the payslips', 'make me a payslip',
    'Open the org chart',
    'Show the organisation chart',
    'Show Lan on the org chart',
    'Go to chart of accounts',
    'Open PayAI Dashboard pinned charts',
    'Mở sơ đồ tổ chức',
    'Mở biểu đồ tổ chức',
    'Show the Gantt chart for Retail',
    'Open the Suggest a chart screen',
    'Show the chart of account',
    # "Đỗ Thị" is a name and "đô thị" is urban — never "đồ thị" (a graph).
    'Duyệt nghỉ phép của Đỗ Thị Hà',
    'Gửi phiếu lương tháng 6 cho Đỗ Thị Lan',
    'Approve leave for Do Thi Lan',
    'Chạy lương cho khối Đô thị',
    'Mở bảng lương tháng 6 của Đỗ Thị Lan',
    'Open the chart',
    'Show the June run',
    'Open payslips',
    'Approve the June run',
    'Run payroll for Retail',
    'What can you do?',
    '',
)


@tagged('post_install', '-at_install', 'payai')
class TestChartfix(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        g = cls.env.ref
        company = cls.env.company
        cls.officer = cls.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Chartfix Officer', 'login': 'chartfix.officer@test.invalid',
            'lang': 'en_US', 'company_id': company.id, 'company_ids': [(6, 0, [company.id])],
            'group_ids': [(6, 0, [g('base.group_user').id, payai_group_ids(cls.env)[0],
                                  g('pb_hr_payroll_base.group_payroll_base_officer').id,
                                  g('om_hr_payroll.group_hr_payroll_user').id])]})

    def setUp(self):
        super().setUp()
        token = i18n.set_lang('en_US')
        self.addCleanup(i18n.reset_lang, token)

    def _engine_and_context(self):
        Conv = self.env['payroll.ai.conversation'].with_user(self.officer)
        session = Conv.create({'name': 'Chartfix', 'user_id': self.officer.id})
        return (self.env['payroll.ai.engine'].with_user(self.officer),
                {'conversation_id': session.id})

    def test_01_words_that_ask_for_a_chart(self):
        for text in CHART_ASKS:
            self.assertTrue(registry.asks_for_chart(text), text)

    def test_02_screens_and_orders_are_not_chart_asks(self):
        for text in NOT_CHART_ASKS:
            self.assertFalse(registry.asks_for_chart(text), text)

    def test_03_a_chart_ask_leaves_the_command_path(self):
        """`handle` returns None — the answer path takes it — and neither
        Open a screen nor the model's tool call is asked."""
        engine, context = self._engine_and_context()
        self.assertEqual(registry.match('Show the headcount by department bar chart')[0],
                         'open_screen')
        asked = []
        with patch.object(runner, 'ask_model',
                          side_effect=lambda ctx, message: asked.append(message)):
            for text in ('Show headcount by department as a bar chart',
                         'Show the headcount by department bar chart',
                         # "payroll" used to make these a pay run's status.
                         'Show payroll cost by department as a bar chart',
                         'Show me a graph of payroll cost',
                         'Xem biểu đồ lương theo tháng',
                         'Would you like a bar chart of the department headcounts '
                         'available in this data instead?'):
                self.assertIsNone(runner.handle(engine, text, context), text)
            self.assertFalse(asked, 'the model was asked to pick a command for a chart')
            # Proof the stub is on the path: other words do reach the model.
            runner.handle(engine, 'zebra okapi quagga', context)
            self.assertEqual(asked, ['zebra okapi quagga'])

    def test_04_a_screen_with_chart_in_its_name_is_still_a_command(self):
        engine, context = self._engine_and_context()
        out = runner.handle(engine, 'Open the org chart', context)
        self.assertTrue(out, 'the org chart is a screen, not a chart of figures')
        self.assertEqual(out.get('intent'), 'command')

    def test_05_an_order_that_mentions_a_chart_stays_an_order(self):
        """The chart rule steps in only when the phrase table found nothing
        or Open a screen."""
        for text in ('Send back the June run because the bar chart is wrong',
                     'Run payroll for June and show me a bar chart of the total',
                     "Show Lan's access rights as a bar chart"):
            hit = registry.match(text)
            if hit is None or hit[0] == 'open_screen':
                continue        # not an order on this build: nothing to protect
            engine, context = self._engine_and_context()
            with patch.object(runner, 'run', return_value={'kind': 'stub'}) as ran:
                out = runner.handle(engine, text, context)
            self.assertTrue(ran.called, text)
            self.assertTrue(out, text)

    def test_06_what_can_you_do_keeps_its_card_when_sent_as_a_question(self):
        """The chip rides among the follow-ups, which are sent `ask_only`."""
        engine, context = self._engine_and_context()
        engine = engine.with_context(payai_ask_only=True)
        self.assertFalse(engine._ask_only_skips('What can you do?', context))
        self.assertTrue(engine._ask_only_skips(
            'Which department grew the most this year?', context))
