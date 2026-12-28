"""Exercise the released answer formats offline, without loading a database."""
import ast
import json
import runpy
import unittest
from pathlib import Path
from types import SimpleNamespace
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[3] / 'pb_client_setup'
HISTORY = runpy.run_path(str(ROOT / 'released.py'))
LABELS = HISTORY['labels']()
COLUMNS = LABELS['en_US']['columns']
QUESTIONS = {q.findtext("field[@name='bank_key']"): q for path in (ROOT / 'data').glob('*questions.xml')
             for q in ElementTree.parse(path).iter('record')}


def converters():
    # Keep the real inheritance and conversion functions. Make the final
    # settings validator permissive so it cannot mask a lossy conversion.
    ns = dict(UserError=ValueError, numbered=HISTORY['numbered'], _=lambda text: text,
              money_unit=lambda *args: 'VND')
    nodes = {}
    methods = {'from_answer', '_keys', '_rename_breaks', '_selection', '_additions',
               'from_sheet', '_sheet_row', '_by_label', '_rows', 'added_bands'}
    literals = {'name', 'adapter_key', 'legacy_hours', 'fields', 'columns', 'field'}
    for path in (ROOT / 'models').glob('*.py'):
        for node in ast.parse(path.read_text()).body:
            if isinstance(node, ast.FunctionDef) and node.name == '_keys':
                exec(compile(ast.Module([node], []), str(path), 'exec'), ns)
            if isinstance(node, ast.ClassDef):
                nodes[node.name] = node

    def load(name):
        if name in ns:
            return ns[name]
        node = nodes[name]
        node.bases = [b for b in node.bases if isinstance(b, ast.Name) and b.id in nodes]
        for base in node.bases:
            load(base.id)
        parts = []
        for part in node.body:
            if isinstance(part, ast.FunctionDef) and part.name in methods:
                parts.append(part)
            if isinstance(part, ast.Assign) and getattr(part.targets[0], 'id', '') in literals:
                try:
                    ast.literal_eval(part.value)
                except ValueError:
                    continue
                parts.append(part)
        node.body = parts or [ast.Pass()]
        tree = ast.fix_missing_locations(ast.Module([node], []))
        exec(compile(tree, name, 'exec'), ns)
        return ns[name]

    for name in nodes:
        cls = load(name)
        if hasattr(cls, 'from_answer') and 'name' in vars(cls):
            yield vars(cls).get('adapter_key', cls.name), cls


class ReleasedAnswers(unittest.TestCase):
    def test_every_extra_cell(self):
        marker = 'unaccounted cell'
        covered = set()
        for key, cls in converters():
            pack = cls()
            pack.model = 'test'
            pack.env = type('Env', (dict,), {'company': None})(test=True)
            pack.question = SimpleNamespace(process_key='test')
            pack.clean = lambda value: value
            pack.sheet_choice = lambda choice: dict(selected=choice)
            pack.no_change = lambda value: False
            pack.company_matches = lambda company: None
            pack._roles = lambda *a, **kw: {'hr': dict(label='HR lead')}
            pack.choices = lambda company: dict(scopes={}, roles={'hr': dict(label='HR lead', pool=True)})
            code = next(k for k, q in QUESTIONS.items() if q.findtext("field[@name='adapter_key']") == key)
            covered.add(key)
            if key in ('approval_route', 'leave_approval'):
                rows = [dict(kind='manager'), dict(kind='manager2'), dict(kind='role', name='HR lead'),
                        dict(kind='person', name='Ana'), dict(kind='amount', amount='500', currency='VND')]
                columns = ['kind', 'name', 'amount', 'currency']
            elif key == 'late':
                rows = [{'from': '1', 'to': '', 'outcome': 'hour', 'who': 'all'}]
                columns = list(rows[0])
            elif key == 'shifts':
                rows = [{'name': 'Day', 'start': '08:00', 'end': '17:00', 'break': '60'}]
                columns = [*rows[0], 'break_minutes']
            elif code in COLUMNS:
                columns = [str(i) for i in range(len(COLUMNS[code]))]
                rows = [{'0': '20'}]
                if key == 'approval_holders':
                    rows = [{'0': '', '1': '', '2': 'HR lead', '3': 'Ana'}]
                if key == 'pay_closing_day':
                    rows = [{'0': '20', '2': 'next pay'}]
            else:
                columns, rows = [], []
            cases = []
            if code in COLUMNS:
                # Even a sparse sheet may contain only the last or first cell.
                cases.extend({'rows': [{column: marker}]} for column in columns)
            for row in rows:
                for column in set(columns + ['99', 'extra']) - row.keys():
                    prefix = [dict(kind='manager'), dict(kind='role', name='HR lead')] if row.get('kind') == 'amount' else []
                    cases.append(dict(rows=[*prefix, dict(row, **{column: marker})]))
            if rows:
                cases.append(dict(rows=rows, extra=marker))
            else:
                cases.extend([dict(choice='yes', words='', extra=marker), dict(words='Note', extra=marker)])
            for raw in cases:
                with self.subTest(pack=key, raw=raw):
                    try:
                        result = pack.from_answer(raw)
                    except ValueError:
                        continue
                    self.assertIn(marker, json.dumps(result))
            if key == 'approval_holders':
                with self.assertRaises(ValueError):
                    pack.from_answer(dict(rows=[dict(rows[0], **{'3': 'Ana, Ben'})]))
                self.assertEqual(pack.from_sheet(dict(rows=[dict(rows[0], **{'3': 'Ana, Ben'})]))['rows'][0]['people'],
                                 ['Ana', 'Ben'])
            if key == 'payday':
                self.assertEqual(pack.from_answer(dict(choice='last_working', words='25th')), dict(rule='last_working'))
            if key == 'late':
                pack.validate = lambda value: []
                first = {'from': 1, 'to': 14, 'hours': 0, 'pay_late_minutes': False}
                self.assertEqual(pack.added_bands({'rows': [{'from': '15', 'who': 'all'}]},
                    dict(mode='bands', groups={'worker': [first]})), {'worker': 14})
        self.assertGreaterEqual(len(covered), 51)

    def test_released_labels(self):
        for lang, data in LABELS.items():
            for key, columns in COLUMNS.items():
                self.assertEqual(len(data['columns'][key]), len(columns))
                rows = [{str(i): f'Item {n}/{i}' for i in range(len(columns))} for n in range(7)]
                text = HISTORY['earlier_text'](key, dict(rows=rows), lang)
                for i, label in enumerate(data['columns'][key]):
                    self.assertIn(f'{label}: Item 6/{i}', text)
            choice = HISTORY['earlier_text']('WF-20', dict(choice='no', words='Only managers'), lang)
            self.assertIn(data['choices']['default']['no'], choice)
            self.assertIn('Only managers', choice)
            late = HISTORY['earlier_text']('WF-07', {'rows': [
                {'who': 'worker', 'from': '6', 'to': '15', 'outcome': 'bonus'}]}, lang)
            for part in ['6', '15', data['labels']['worker'], data['outcome']['bonus']]:
                self.assertIn(part, late)
        self.assertEqual(COLUMNS['AR-04'][:2], ['Person giving cover', 'Person taking over'])
        self.assertEqual(COLUMNS['LV-13'][2], 'Paid by the employer')
        self.assertEqual(COLUMNS['LV-05'][0], 'Kind of leave')

    @staticmethod
    def upgrade_functions():
        path = ROOT / 'models/released_upgrade.py'
        body = [n for n in ast.parse(path.read_text()).body if isinstance(n, ast.FunctionDef)]
        ns = dict(HISTORY, UserError=ValueError)
        exec(compile(ast.Module(body, []), str(path), 'exec'), ns)
        return ns

    def test_live_shapes_missing_provider_and_retirement(self):
        ns = self.upgrade_functions()
        shifts = dict(converters())['shifts']()
        shifts.env = {}
        shifts.model = 'workforce'
        shifts.clean = lambda value: value
        plan = SimpleNamespace(company_id=1)
        cases = [('WF-01', {'rows': [{'name': 'Day', 'start': '08:00', 'end': '17:00', 'break': '60'}]}),
                 ('IN-16', {'words': 'Every Friday'}), ('IN-07', {'choice': 'no', 'words': 'Except managers'})]
        for key, raw in cases:
            question = SimpleNamespace(id=1, bank_key=key, retired_into=False, hidden_from_client=False,
                with_context=lambda **kw: question, with_company=lambda company: question,
                _pack=lambda: shifts if key == 'WF-01' else None)
            answer = SimpleNamespace(value=raw, state='answered', question_id=question, plan_id=plan)
            answer.write = lambda values: vars(answer).update(values)
            line = SimpleNamespace(target_id=question, plan_id=plan, accepted_id=False, confirmed=False,
                dropped=False, proposal=raw, revision=1, quote='File text', evidence=[{'quote': 'File text'}])
            line.write = lambda values: vars(line).update(values)
            if key == 'WF-01':
                before = (vars(answer).copy(), vars(line).copy())
                self.assertFalse(ns['_answer'](answer, False, True))
                self.assertFalse(ns['_suggestion'](line))
                self.assertEqual((vars(answer), vars(line)), before)
                shifts.env['workforce'] = True
            self.assertTrue(ns['_answer'](answer, False, True))
            self.assertTrue(ns['_suggestion'](line))
            self.assertFalse(line.dropped)
            self.assertEqual(answer.state, 'answered')
            self.assertEqual(line.proposal, answer.value)
            self.assertEqual(getattr(answer, 'released_value', answer.value), raw)
            if key == 'WF-01':
                self.assertEqual(answer.value['rows'][0]['break_minutes'], '60')
            else:
                self.assertEqual(answer.value, raw)
        question.bank_key = 'WF-15'
        question.retired_into = SimpleNamespace(bank_key='WF-13')
        line.proposal = {'rows': [{'0': 'Office', '1': 'Full blocks'}]}
        self.assertTrue(ns['_suggestion'](line))
        self.assertTrue(line.dropped and line.released_history)
        self.assertEqual((line.quote, line.evidence, line.proposal['rows'][0]['1']),
                         ('File text', [{'quote': 'File text'}], 'Full blocks'))

    def test_all_changed_tables(self):
        ns = self.upgrade_functions()
        changed = set()
        for key, columns in COLUMNS.items():
            hint = QUESTIONS[key].findtext("field[@name='answer_hint']") or ''
            current = [s.strip() for s in hint.splitlines() if s.strip()]
            if columns == current:
                continue
            changed.add(key)
            question = SimpleNamespace(id=1, bank_key=key, retired_into=False, hidden_from_client=False,
                with_context=lambda **kw: question, with_company=lambda company: question,
                _columns=lambda: [dict(label=s) for s in current], _pack=lambda: None)
            for length in (1, len(columns)):
                raw = dict(rows=[{str(i): str(i + 10) for i in range(length)}])
                answer = SimpleNamespace(value=raw, state='answered', question_id=question,
                    plan_id=SimpleNamespace(company_id=1), file_ids=False, clarification=False)
                answer.write = lambda vals: vars(answer).update(vals)
                self.assertTrue(ns['_answer'](answer, False, False))
                self.assertEqual(answer.state, 'open', key)
                self.assertTrue(answer.released_current)
                self.assertEqual(answer.released_value, raw)
        self.assertTrue(set('PE-02 PE-10 PE-16 PE-24 AT-07 WF-19 WF-21 WF-22'.split()) <= changed)
        self.assertEqual(len(changed), 54)


if __name__ == '__main__':
    unittest.main()
