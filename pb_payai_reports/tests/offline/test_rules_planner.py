"""The no-AI planner and the wording check. Plain unittest, no database."""
import unittest

from pb_payai_reports.reports.catalogue import describe
from pb_payai_reports.reports.plan import validate_plan
from pb_payai_reports.reports.rules_planner import (
    fold, is_report_request, rules_plan, wanted_format)
from datetime import date

from pb_payai_reports.reports.wording import extract_json, sentence_is_clean

CAT = describe()
TODAY = date(2026, 12, 29)


clean = sentence_is_clean


class RulesPlanner(unittest.TestCase):
    def plan(self, question, current=None):
        plan = rules_plan(question, CAT, current)
        if plan is not None:
            validate_plan(plan, CAT, TODAY)
        return plan

    def test_cost_by_department(self):
        plan = self.plan('Report on payroll cost by department for the last 6 months')
        self.assertEqual(plan['period'], {'preset': 'last_6_months'})
        charts = [i for i in plan['items'] if i['type'] == 'chart']
        self.assertIn(['department'], [i['group_by'] for i in charts])
        self.assertEqual({i['measure'] for i in plan['items'] if 'measure' in i}, {'payroll_total_cost'})

    def test_overtime_pay_is_not_also_hours(self):
        measures = {i.get('measure') for i in self.plan('overtime pay by month')['items']}
        self.assertEqual(measures - {None}, {'overtime_pay'})

    def test_every_plan_is_valid(self):
        for q in ('headcount by department', 'net pay trend this year', 'leavers last quarter',
                  'average salary by country as a bar chart', 'gross pay by department and month pivot',
                  'one page summary of payroll cost', 'slides on headcount by job',
                  'Chi phí lương theo phòng ban tháng này', 'jumlah karyawan per departemen',
                  'compare gross pay with last year by month'):
            with self.subTest(q=q):
                self.assertIsNotNone(self.plan(q))

    def test_unknown_question(self):
        self.assertIsNone(self.plan('what is the weather'))
        self.assertIsNone(self.plan(''))

    def test_person_grouping_is_only_on_request(self):
        dims = [d for i in self.plan('gross pay by department')['items'] for d in i.get('group_by', [])]
        self.assertNotIn('employee', dims)

    def test_kind_and_format(self):
        self.assertEqual(self.plan('one page summary of headcount')['kind'], 'one_page')
        self.assertEqual(self.plan('slides on payroll cost')['kind'], 'deck')
        self.assertEqual(wanted_format('send me this in Excel'), 'xlsx')
        self.assertEqual(wanted_format('as a PowerPoint deck'), 'pptx')
        self.assertIsNone(wanted_format('headcount by department'))

    def test_follow_up_changes_only_what_it_names(self):
        first = self.plan('payroll cost by department last 6 months')
        second = self.plan('show it month by month', first)
        self.assertEqual(second['period'], first['period'])
        self.assertTrue(any(i.get('group_by') == ['month'] for i in second['items']))
        third = self.plan('make it a one page summary', second)
        self.assertEqual(third['kind'], 'one_page')
        self.assertEqual([i.get('measure') for i in third['items']], [i.get('measure') for i in second['items']])
        self.assertIsNone(self.plan('thank you', first))

    def test_follow_up_ignores_filters_it_was_not_given(self):
        first = dict(self.plan('headcount by department'), filters={'company': [7]})
        self.assertEqual(self.plan('last year', first)['filters'], {'company': [7]})

    def test_is_report_request(self):
        self.assertTrue(is_report_request('Give me a report on overtime'))
        self.assertTrue(is_report_request('báo cáo chi phí lương'))
        self.assertFalse(is_report_request('how many people joined'))
        for q in ('How do I prepare a government report?', 'How can I build my own report', 'how to export payroll to excel',
                  'Show me how to download the payroll report', 'Làm thế nào để tạo báo cáo?', 'Cách lập báo cáo bảo hiểm',
                  'Bagaimana cara membuat laporan?'):
            self.assertFalse(is_report_request(q), q)
        for q in ('How do I get a report on overtime hours by department?', 'Show me a report', 'Báo cáo số nhân viên theo phòng ban',
                  'Report on headcount by department', 'Show me how headcount changed, as a report'):
            self.assertTrue(is_report_request(q), q)

    def test_fold(self):
        self.assertEqual(fold('  Phòng   BAN đã '), 'phong ban da')


class Wording(unittest.TestCase):
    IDS = {'f_total', 'f_change'}

    def test_tokens_pass(self):
        self.assertTrue(clean('Sales has the highest cost at {{fig:f_total}}.', self.IDS))

    def test_typed_numbers_are_refused(self):
        for bad in ('Cost was 500 this month.', 'Up by {{fig:f_change}} to 1,2 million.',
                    'Cost rose ５ times.', 'It is ½ of the total.', 'Costs grew 12%.',
                    'Costs grew {{fig:f_change}}%.'):
            with self.subTest(bad=bad):
                self.assertFalse(clean(bad, self.IDS))

    def test_number_words_are_refused(self):
        for bad in ('Cost doubled since March.', 'About two thirds of the cost is in Sales.',
                    'Nearly a million was paid.', 'Chi phí tăng gấp đôi.', 'Naik dua kali lipat.',
                    'Half of the teams grew.', 'Up twelve percent.'):
            with self.subTest(bad=bad):
                self.assertFalse(clean(bad, self.IDS))

    def test_ordinary_words_pass(self):
        for good in ('A team stands out: Sales.', 'Look at overtime next.',
                     'Phòng Kinh doanh có chi phí cao nhất: {{fig:f_total}}.'):
            with self.subTest(good=good):
                self.assertTrue(clean(good, self.IDS))

    def test_unknown_token_braces_markup_and_length(self):
        for bad in ('Total {{fig:f_other}}.', 'Total {{ fig:f_total }}.', 'Total {f_total}.',
                    '<b>Total</b> {{fig:f_total}}', 'x' * 300, 'two\nlines', '', None, 5):
            with self.subTest(bad=bad):
                self.assertFalse(clean(bad, self.IDS))

    def test_extract_json(self):
        extract = extract_json
        self.assertEqual(extract('Here: {"a": {"b": 1}} thanks'), {'a': {'b': 1}})
        self.assertEqual(extract('```json\n{"sentences": ["x"]}\n```'), {'sentences': ['x']})
        self.assertIsNone(extract('no json'))
        self.assertIsNone(extract('[1, 2]'))
        self.assertIsNone(extract(None))
        self.assertEqual(extract('{bad} {"ok": true}'), {'ok': True})


if __name__ == '__main__':
    unittest.main()


class ReviewRound(unittest.TestCase):
    """Faults a second reviewer reproduced; each must stay fixed."""

    def plan(self, question, current=None):
        plan = rules_plan(question, CAT, current)
        if plan is not None:
            validate_plan(plan, CAT, TODAY)
        return plan

    def measures(self, plan):
        return {i['measure'] for i in plan['items'] if 'measure' in i}

    def test_average_gross_pay_is_the_average(self):
        self.assertEqual(self.measures(self.plan('average gross pay by department')), {'average_gross'})

    def test_deductions_by_type_keeps_the_breakdown(self):
        plan = self.plan('deductions by type last month')
        self.assertEqual(self.measures(plan), {'deduction_by_type'})
        self.assertIn(['deduction_type'], [i.get('group_by') for i in plan['items']])

    def test_same_period_last_year_compares(self):
        first = self.plan('payroll cost by department for the last 3 months')
        again = self.plan('Compare with the same period last year', first)
        self.assertEqual(again['period'], {'preset': 'last_3_months'})
        self.assertEqual([i['compare'] for i in again['items'] if i['type'] == 'kpi'], ['same_period_last_year'])

    def test_table_follows_the_chart(self):
        first = self.plan('payroll cost by department')
        again = self.plan('split it by country', first)
        tables = [i['group_by'] for i in again['items'] if i['type'] == 'table']
        self.assertTrue(tables and all(g == ['country'] for g in tables))

    def test_number_words_in_three_languages(self):
        ids = {'a', 'b'}
        for bad in ('zero people left', 'thirteen joined', 'a fifth of pay', 'Chapter XIV', 'June fourth at noon',
                    'Có một phòng ban', 'hai phòng', 'lương tăng năm lần', 'tỷ đồng', 'Ada dua tim',
                    'sepertiga gaji', 'up per-cent', 'about {{fig:a}}％', '{{fig:a}}{{fig:b}}',
                    '{{fig:a}}.{{fig:b}} in total', '{{fig:a}}th', 'made in Odoo', 'see http://x'):
            self.assertFalse(clean(bad, ids), bad)
        for good in ('Gross pay came to {{fig:a}}, mostly from the largest team.',
                     'Tổng lương trong năm nay là {{fig:a}}.',
                     'Total gaji adalah {{fig:a}} dan naik dari bulan lalu.',
                     'Pay rose to {{fig:a}}; the change was {{fig:b}}.'):
            self.assertTrue(clean(good, ids), good)

    def test_json_with_braces_in_text(self):
        self.assertEqual(extract_json('x {"a": "}{"} y'), {'a': '}{'})
        self.assertIsNone(extract_json('{' * 500))


class ReviewRoundTwo(unittest.TestCase):
    def plan(self, question, current=None):
        plan = rules_plan(question, CAT, current)
        if plan is not None:
            validate_plan(plan, CAT, TODAY)
        return plan

    def test_wording_second_round(self):
        ids = {'a', 'b'}
        for bad in ('Gross pay quintupled', 'Gaji bulan keempat naik', 'Lương tăng trong năm tháng',
                    'Made by Ｏｄｏｏ.', 'Payroll rose because Sales hired staff', 'It fell to −{{fig:a}}',
                    'down -{{fig:a}}', 'Có sáu phòng ban', 'Gaji naik karena lembur', 'about ２ teams'):
            self.assertFalse(clean(bad, ids), bad)
        for good in ('Lương không đổi so với tháng trước.', 'Chi phí công ty tăng lên {{fig:a}}.',
                     'Sau đó tổng lương là {{fig:a}}, từ mức {{fig:b}}.', 'Tỷ lệ nghỉ việc là {{fig:a}}.',
                     'Trong năm nay tổng lương là {{fig:a}}.', 'Biaya gaji naik menjadi {{fig:a}}.',
                     'Net pay was {{fig:a}} - the change was {{fig:b}}.'):
            self.assertTrue(clean(good, ids), good)

    def test_deductions_keep_their_types_month_by_month(self):
        again = self.plan('show it month by month', self.plan('deductions by type'))
        charts = [i for i in again['items'] if i['type'] == 'chart']
        self.assertTrue(all(i['group_by'][0] == 'deduction_type' for i in charts))
        self.assertEqual(len({repr(sorted(i.items())) for i in charts}), len(charts))

    def test_pivot_follows_a_split(self):
        again = self.plan('split it by country', self.plan('gross pay by department and month pivot'))
        pivots = [i for i in again['items'] if i['type'] == 'pivot']
        self.assertTrue(pivots and all(i['rows'] == ['country'] for i in pivots))

    def test_file_words_are_report_requests(self):
        for q in ('Export gross pay as XLSX', 'headcount as docx', 'net pay pptx'):
            self.assertTrue(is_report_request(q), q)
        self.assertFalse(is_report_request('in other words, who approves leave?'))
