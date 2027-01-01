"""Run directly with Python, without the application or a database."""
import ast
from datetime import date, timedelta
from itertools import product
import os
from pathlib import Path
import re
import runpy
import unittest
from types import SimpleNamespace
from unittest.mock import Mock
from xml.etree import ElementTree

import polib


ROOT = Path(__file__).resolve().parents[1]
rules = runpy.run_path(str(ROOT / 'models/leave_change_rules.py'))
removed_dates = rules['removed_dates']


def model_method(file, name, translate=lambda text, *args: text % args):
    source = ROOT / 'models' / (file + '.py')
    method = next(n for n in ast.walk(ast.parse(source.read_text()))
                  if isinstance(n, ast.FunctionDef) and n.name == name)
    method.decorator_list = []
    scope = dict(_=translate, timedelta=timedelta, fields=SimpleNamespace(Date=SimpleNamespace(to_date=date.fromisoformat)))
    exec(compile(ast.Module(body=[method], type_ignores=[]), str(source), 'exec'), scope)
    return scope[name]


class TestLeaveChangeOffline(unittest.TestCase):
    first = date(2027, 2, 1)

    def day(self, offset):
        return self.first + timedelta(days=offset)

    def test_existing_white_label_seam(self):
        # Run the actual test and its source readers without importing the server.
        source = ROOT / 'tests/test_holidays.py'
        suite = ast.parse(source.read_text())
        test_name = 'test_no_screen_in_this_module_says_the_engines_name'
        methods = [node for node in suite.body if isinstance(node, ast.FunctionDef)
                   and node.name in ('_read', '_code')]
        cls = next(n for n in suite.body if isinstance(n, ast.ClassDef) and n.name == 'TestHolidaysSeams')
        methods.append(next(n for n in cls.body if getattr(n, 'name', '') == test_name))
        scope = dict(os=os, re=re, get_module_path=lambda module: str(ROOT.parent / module))
        exec(compile(ast.Module(body=methods, type_ignores=[]), str(source), 'exec'), scope)
        scope[test_name](self)

    def test_only_offer_shortening_if_some_time_can_remain(self):
        for unit, minimum, longer in [('day', 1, 2), ('half_day', 0.5, 1), ('hour', 1 / 60, 2 / 60)]:
            self.assertFalse(rules['can_shorten'](unit, minimum))
            self.assertTrue(rules['can_shorten'](unit, longer))
        for name, row in [('pb_timeoff', 'q'), ('timeoff_tabs', 'r'), ('timeoff_fix', 'b')]:
            tree = ElementTree.parse(ROOT / f'static/src/xml/{name}.xml')
            buttons = {b.get('t-on-click', ''): b for b in tree.iter('button')}
            shorten, = [b for k, b in buttons.items() if "'shorten'" in k]
            cancel, = [b for k, b in buttons.items() if "'cancel'" in k and 'Approved(' in k]
            self.assertEqual(shorten.get('t-if'), row + '.change.can_shorten')
            self.assertIsNone(cancel.get('t-if'))

    def test_all_half_day_subsets_and_extensions(self):
        # Independent oracle in half-day slots, including changes at both ends,
        # same-length moves, extending one end while moving the other, and gaps.
        def span(start, stop):
            return (self.day(start // 2), self.day((stop - 1) // 2),
                    (start % 2) / 2, ((stop - 1) % 2 + 1) / 2)

        for start, stop in product(range(2), range(1, 11)):
            if stop <= start:
                continue
            original = span(start, stop)
            old = set(range(start, stop))
            self.assertEqual(removed_dates(*original), {self.day(d // 2) for d in old})
            for a, b in product(range(-2, 12), range(-1, 13)):
                if b <= a:
                    continue
                keep = set(range(a, b))
                if keep < old:
                    self.assertEqual(removed_dates(*original, span(a, b)),
                                     {self.day(d // 2) for d in old - keep}, (original, span(a, b)))
                else:
                    with self.assertRaises(ValueError, msg=(original, span(a, b))):
                        removed_dates(*original, span(a, b))

    def test_hour_edges(self):
        hours = (self.first, self.first, 9, 14)
        self.assertEqual(removed_dates(*hours, (self.first, self.first, 9, 13)), {self.first})
        for a, b in [(8, 11), (11, 15), (11, 11), (12, 11), (9, 14)]:
            with self.assertRaises(ValueError):
                removed_dates(*hours, (self.first, self.first, a, b))

    def test_finished_pay_uses_one_scoped_lookup_and_only_removed_dates(self):
        check = model_method('leave_change', '_finished_leave_days')
        leave = SimpleNamespace(employee_id=SimpleNamespace(id=13), company_id=SimpleNamespace(id=5))
        # Both ends are removed. The middle period is inside the query range
        # but entirely retained. The overlapping periods must not duplicate days.
        removed = removed_dates(self.first, self.day(9), 0, 1, (self.day(2), self.day(7), 0, 1))
        periods = [SimpleNamespace(date_from=self.day(a), date_to=self.day(b))
                   for a, b in [(-3, 0), (2, 7), (7, 8), (8, 8)]]
        slips = SimpleNamespace(_fields={'payslip_run_id'}, sudo=lambda: slips,
                                search_fetch=Mock(return_value=periods))
        board = SimpleNamespace(env={'hr.payslip': slips, 'hr.payslip.run': object()})
        self.assertEqual(check(board, leave, removed), {self.first, self.day(8)})
        slips.search_fetch.assert_called_once_with([
            ('employee_id', '=', 13), ('company_id', '=', 5),
            ('date_from', '<=', self.day(9)), ('date_to', '>=', self.first),
            '|', ('state', 'in', ('done', 'paid')), '&',
            ('state', 'not in', ('draft', 'cancel', 'cancelled', 'rejected')),
            ('payslip_run_id.state', 'in', ('done', 'close')),
        ], ['date_from', 'date_to'])

    def test_without_payroll_or_without_the_pay_run_extension(self):
        check = model_method('leave_change', '_finished_leave_days')
        board = SimpleNamespace(env={})
        leave = SimpleNamespace(employee_id=SimpleNamespace(id=13), company_id=SimpleNamespace(id=5))
        self.assertEqual(check(board, leave, {self.first}), set())
        slip = SimpleNamespace(date_from=self.first, date_to=self.first)
        slips = SimpleNamespace(_fields={}, sudo=lambda: slips, search_fetch=Mock(return_value=[slip]))
        board.env['hr.payslip'] = slips
        self.assertEqual(check(board, leave, set()), set())
        slips.search_fetch.assert_not_called()
        self.assertEqual(check(board, leave, {self.first}), {self.first})
        domain, fields = slips.search_fetch.call_args.args
        self.assertEqual(fields, ['date_from', 'date_to'])
        self.assertIn(('state', 'in', ('done', 'paid')), domain)
        self.assertNotIn('payslip_run_id', str(domain))

    def test_overnight_shift_extends_locks_but_not_the_paid_period(self):
        check = model_method('leave_change', '_check_removed_days')
        prior = self.day(-1)
        leave = SimpleNamespace(employee_id=SimpleNamespace(id=13), company_id=SimpleNamespace(id=5),
                                request_unit_hours=True, request_date_from=self.first, date_from=self.first)
        shifts = SimpleNamespace(sudo=lambda: shifts, search_count=lambda domain: 1)
        locks = SimpleNamespace(_locked_dates=Mock(return_value=set()))
        board = SimpleNamespace(env={'hr.shift.planning': shifts, 'pb.wf.lock': locks},
                                _finished_leave_days=Mock(return_value=set()))
        check(board, leave, {self.first})
        board._finished_leave_days.assert_called_once_with(leave, {self.first})
        locks._locked_dates.assert_called_once_with(leave.company_id, {prior, self.first})

    def test_employee_notes_are_private_and_escaped(self):
        company = SimpleNamespace(id=4)
        employee = SimpleNamespace(user_id=SimpleNamespace(id=3), company_id=company, id=5)
        leave = SimpleNamespace(id=9, ids=[9], state='cancel')
        def log(i, after, message):
            alert = SimpleNamespace(id=i, user_id=employee.user_id, company_id=company, res_model='hr.leave',
                                    res_id=9, kind='leave_trim' if after else 'leave_cancel')
            return SimpleNamespace(alert_id=alert, leave_id=leave, before='original', after=after, reason=message)
        rows = [log(11, False, '<b>Plans changed</b>'), log(10, 'shorter', 'Earlier return')]
        def search(domain, order):
            self.assertEqual(order, 'id desc')
            for condition in [('company_id', '=', 4), ('employee_id', '=', 5), ('leave_id.employee_id', '=', 5)]:
                self.assertIn(condition, domain)
            return rows
        class Env(dict):
            uid = 3
        env = Env({'pb.leave.change': SimpleNamespace(sudo=lambda: SimpleNamespace(search=search))})
        board = SimpleNamespace(env=env, _change_dates=lambda facts: facts)
        notes = model_method('leave_change', '_employee_changes')
        alerts = SimpleNamespace(ids=[10, 11])
        self.assertEqual(notes(board, employee, alerts=alerts)[10],
                         dict(dates='shorter', reason='Reason: Earlier return'))
        self.assertEqual(notes(board, employee, leaves=leave)[9]['reason'], 'Reason: <b>Plans changed</b>')
        rows[0].alert_id.res_id = 55
        self.assertNotIn(11, notes(board, employee, alerts=alerts))
        env.uid = 7
        self.assertFalse(notes(board, employee, leaves=leave))
        self.assertFalse(notes(board, employee, alerts=alerts))
        for path, expression in [('pb_me_portal/views/alerts.xml', "row['reason']"),
                                 ('pb_ess_workforce/views/portal_templates.xml', "r['change']['reason']")]:
            template = ElementTree.parse(ROOT.parent / path)
            self.assertIn(expression, [n.get('t-esc') for n in template.iter()])

    def test_same_dates_can_mean_a_different_half_day(self):
        board = SimpleNamespace(_fmt=lambda d: str(d.day), _range=lambda a, b: '1–2')
        facts = dict(date_from='2027-03-01', date_to='2027-03-02', unit='half_day', start='am', end='am')
        for lang, morning, afternoon in [('en_US', 'morning only on 2', 'afternoon only on 1'),
                                         ('vi_VN', 'buổi sáng ngày 2', 'buổi chiều ngày 1'),
                                         ('id_ID', 'pagi hari pada 2', 'sore hari pada 1')]:
            cat = None if lang == 'en_US' else polib.pofile(str(ROOT / 'i18n' / (lang + '.po')))
            dates = model_method('leave_change', '_change_dates',
                                 lambda t, arg: (cat.find(t).msgstr if cat else t) % arg)
            self.assertIn(morning, dates(board, facts))
            self.assertIn(afternoon, dates(board, dict(facts, start='pm')))
            self.assertEqual(dates(board, dict(facts, end='pm')), '1–2')

    def test_holiday_blocker_explains_only_unavailable_approved_actions(self):
        board = SimpleNamespace(sudo=lambda flag: board, _open_approval_ids=lambda ids: {2},
                                _own_balance_denied=lambda employee: employee == 1)
        hr = SimpleNamespace(sudo=lambda: hr, browse=lambda i: i)
        self.assertEqual(model_method('holiday_blockers', '_who_decides')(
            SimpleNamespace(env={'pb.timeoff': board}), SimpleNamespace(state='validate')), (False, ''))
        cards = [dict(state='validate', id=i, employee_id=i, change=i == 4) for i in range(1, 5)]
        cards.append(dict(state='confirm', can_refuse=True))
        model_method('holiday_blockers', '_explain_approved')(
            SimpleNamespace(env={'pb.timeoff': board, 'hr.employee': hr}), cards)
        for card, words in zip(cards, ['your own leave', 'Approval is still in progress', 'cannot edit']):
            self.assertIn(words, card['change_hint'])
            self.assertIn('Time Off officer', card['change_hint'])
        self.assertNotIn('change_hint', cards[3])
        self.assertEqual(cards[4], dict(state='confirm', can_refuse=True))
        self.assertIn('t-esc="b.change_hint"', (ROOT / 'static/src/xml/timeoff_fix.xml').read_text())

    def test_catalogues_and_templates(self):
        py, js = set(), set()
        for name in ('leave_change', 'leave_messages'):
            for node in ast.walk(ast.parse((ROOT / f'models/{name}.py').read_text())):
                if isinstance(node, ast.Call) and '_' in (getattr(node.func, 'id', ''), getattr(node.func, 'attr', '')):
                    py.add(node.args[0].value)
        py.add('Cancelled')
        blockers = ast.parse((ROOT / 'models/holiday_blockers.py').read_text())
        method = next(n for n in ast.walk(blockers) if getattr(n, 'name', '') == '_explain_approved')
        py.update(n.args[0].value for n in ast.walk(method) if isinstance(n, ast.Call) and getattr(n.func, 'id', '') == '_')
        for name in ('pb_holidays', 'timeoff_holidays'):
            source = (ROOT / f'static/src/js/{name}.js').read_text()
            js.update(re.findall(r'_t\("([^"]+)"', source))
            xml = ElementTree.parse(ROOT / f'static/src/xml/{name}.xml')
            js.update(t.strip() for t in xml.getroot().itertext() if any(c.isalpha() for c in t))
            js.update(value for node in xml.iter() for key, value in node.attrib.items()
                      if key in ('title', 'aria-label', 'placeholder', 'alt', 'label'))
        js.update(re.findall(r'_t\("([^"]+)"', (ROOT / 'static/src/js/leave_change.js').read_text()))
        template = ElementTree.parse(ROOT / 'static/src/xml/leave_change.xml')
        js.update(t.strip() for t in template.getroot().itertext() if any(c.isalpha() for c in t))
        mail = ElementTree.parse(ROOT / 'data/mail_template.xml').find(".//record[@id='mail_template_leave_changed']")
        self.assertNotIn('t-raw', ElementTree.tostring(mail, encoding='unicode'))
        self.assertNotRegex(' '.join(mail.itertext()), '(?i)odoo')
        alerts = {'Your leave was cancelled (%s)', 'Your leave was shortened. Your new dates are %s.'}
        for module, terms, tag in [(ROOT, py, 'python'), (ROOT, js, 'javascript'),
                                   (ROOT.parent / 'pb_me_portal', alerts, 'python')]:
            for lang in ('vi_VN', 'id_ID'):
                cat = polib.pofile(str(module / 'i18n' / (lang + '.po')), check_for_duplicates=True)
                self.assertTrue(cat.to_binary())
                for term in terms:
                    item = cat.find(term)
                    self.assertTrue(item and item.msgstr and not item.fuzzy, (term, lang))
                    self.assertIn('module: ' + module.name, item.comment)
                    self.assertIn('odoo-' + tag, item.comment)
                    self.assertTrue(item.occurrences, term)
                    self.assertNotRegex(term + item.msgstr, '(?i)odoo')
                    self.assertCountEqual(re.findall(r'%(?:\(\w+\))?s', term),
                                          re.findall(r'%(?:\(\w+\))?s', item.msgstr))


if __name__ == '__main__':
    unittest.main()
