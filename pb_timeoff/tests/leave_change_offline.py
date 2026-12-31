"""Run directly with Python, without the application or a database."""
import ast
from datetime import date, timedelta
from itertools import product
import json
import os
from pathlib import Path
import re
import runpy
import unittest
from xml.etree import ElementTree

import polib


ROOT = Path(__file__).resolve().parents[1]
rules = runpy.run_path(str(ROOT / 'models/leave_change_rules.py'))
removed_dates = rules['removed_dates']
snapshot_days = rules['snapshot_days']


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

    def test_payroll_requires_a_saved_approved_source(self):
        dates = {self.first, self.day(1)}
        sources = [['hr.leave', 13, 'stamp', 'validate'], ['hr.leave', 14, 'stamp', 'confirm'],
                   ['hr.employee', 15, 'stamp', 'validate']]
        daily = {str(self.first): {'leave_hours': 4}, str(self.day(1)): {'leave_hours': 0}}
        for evidence in [{'daily_facts': daily}, {'facts': {'days': daily}}]:
            payload = json.dumps(dict(inputs=[dict(source_ids=sources),
                                              dict(source_ids=sources, evidence=evidence)]))
            self.assertEqual(snapshot_days(payload, 13, dates), {self.first})
            self.assertEqual(snapshot_days(payload, 13, {self.day(1)}), set())
            for other in (14, 15, 16):
                self.assertEqual(snapshot_days(payload, other, dates), set())
        payload = json.dumps(dict(inputs=[dict(source_ids=sources)]))
        self.assertEqual(snapshot_days(payload, 13, dates), dates)
        incomplete = {'daily_facts': {str(self.first): {}}}
        payload = json.dumps(dict(inputs=[dict(source_ids=sources, evidence=incomplete)]))
        self.assertEqual(snapshot_days(payload, 13, dates), dates)
        with self.assertRaises(ValueError):
            snapshot_days('broken', 13, dates)

    def test_catalogues_and_templates(self):
        py, js = set(), set()
        for name in ('leave_change', 'leave_messages'):
            for node in ast.walk(ast.parse((ROOT / f'models/{name}.py').read_text())):
                if isinstance(node, ast.Call) and '_' in (getattr(node.func, 'id', ''), getattr(node.func, 'attr', '')):
                    py.add(node.args[0].value)
        py.add('Cancelled')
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
