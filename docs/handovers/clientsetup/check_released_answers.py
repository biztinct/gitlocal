"""Exercise the released answer formats offline, without loading a database."""
import ast
from contextlib import nullcontext
from unittest.mock import Mock
import unicodedata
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


class Roles:
    names = {'en_US': {'hr': 'HR lead', 'finance': 'Finance approver'},
             'vi_VN': {'hr': 'Trưởng phòng nhân sự', 'finance': 'Người duyệt tài chính'},
             'id_ID': {'hr': 'Kepala SDM', 'finance': 'Penyetuju keuangan'}}

    def sudo(self):
        return self

    def search(self, domain):
        self.keys = domain[0][2]
        return self

    def with_context(self, lang):
        return [SimpleNamespace(key=k, name=self.names[lang][k]) for k in self.keys]


class Record(SimpleNamespace):
    format_revision = 0
    revision = 1
    id = 1
    env = dict.fromkeys(['pb.cs.line', 'pb.cs.requirement'], Mock())
    sheet_revision = clarification_revision = 0

    def __getitem__(self, key):
        return getattr(self, key)

    def write(self, values):
        vars(self).update(values)


def registry():
    # Keep the real inheritance and conversion functions. Make the final
    # settings validator permissive so it cannot mask a lossy conversion.
    ns = dict(UserError=ValueError, _PACKS={}, role_key=HISTORY['role_key'], numbered=HISTORY['numbered'], _=lambda text: text,
              money_unit=lambda *args: 'VND')
    nodes = {}
    methods = {'from_answer', '_keys', '_rename_breaks', 'from_released', '_selection', '_additions',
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
            if isinstance(part, ast.FunctionDef) and (part.name in methods or
                    (name == 'Pack' and part.name == '__init_subclass__')):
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
        load(name)
    # Use Pack.__init_subclass__ itself to populate the same registry as the app.
    return ns['_PACKS']


class ReleasedAnswers(unittest.TestCase):
    def test_every_extra_cell(self):
        marker = 'unaccounted cell'
        covered = set()
        _PACKS = registry()
        for key, cls in _PACKS.items():
            pack = cls()
            pack.model = 'test'
            pack.env = type('Env', (dict,), {'company': None})(test=True)
            pack.env['biz.approval.role'] = Roles()
            pack.env['res.lang'] = SimpleNamespace(get_installed=lambda: [(lang, lang) for lang in Roles.names])
            pack.question = SimpleNamespace(process_key='test')
            pack.clean = lambda value: value
            pack.sheet_choice = lambda choice: dict(selected=choice)
            pack.no_change = lambda value: False
            pack.company_matches = lambda company: None
            pack._roles = lambda *a, **kw: {'hr': dict(label='HR lead')}
            pack.choices = lambda company: dict(scopes={}, roles={'hr': dict(label='HR lead', pool=True)})
            code = next(k for k, q in QUESTIONS.items() if q.findtext("field[@name='adapter_key']") == key)
            covered.add(key)
            if key in ('approval_path', 'leave_approval'):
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
                pack.choices = lambda company: dict(scopes={}, roles={'finance': dict(pool=False)})
                normal = {'0': '', '1': '', '2': 'PENYETUJU KEUANGAN', '3': 'Ana, Ben'}
                result = pack.from_answer(dict(rows=[normal]))['rows'][0]
                self.assertEqual((result['holder'], result['backup']), ('Ana', 'Ben'))
            if key == 'approval_path':
                label = unicodedata.normalize('NFD', 'TRƯỞNG PHÒNG NHÂN SỰ')
                raw = dict(rows=[dict(kind='manager', name=' '), dict(kind='role', name=label),
                                 dict(kind='amount', currency=' vnd ', amount='500', name=' ')])
                self.assertEqual(pack.from_answer(raw)['limit']['step']['role'], 'hr')
                pack.env['biz.approval.role'].names = dict(Roles.names, id_ID={'hr': 'Other', 'finance': 'HR lead'})
                self.assertIsNone(HISTORY['role_key'](pack.env, ['hr', 'finance'], 'hr lead'))
            if key == 'payday':
                self.assertEqual(pack.from_answer(dict(choice='last_working', words='25th')), dict(rule='last_working'))
            if key == 'late':
                pack.validate = lambda value: []
                first = {'from': 1, 'to': 14, 'hours': 0, 'pay_late_minutes': False}
                self.assertEqual(pack.added_bands({'rows': [{'from': '15', 'who': 'all'}]},
                    dict(mode='bands', groups={'worker': [first]})), {'worker': 14})
        self.assertEqual(set(_PACKS), covered)
        self.assertIn('approval_path', covered)
        self.assertGreaterEqual(len(covered), 51)

    def test_released_labels(self):
        for lang, data in LABELS.items():
            self.assertEqual(len(data['titles']), 352)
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
        shifts = registry()['shifts']()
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
            answer = Record(value=raw, state='answered', question_id=question, plan_id=plan)
            line = Record(target_id=question, plan_id=plan, accepted_id=False, confirmed=False,
                dropped=False, proposal=raw, revision=1, quote='File text', evidence=[{'quote': 'File text'}])
            if key == 'WF-01':
                missing = Record(value=raw, state='answered', question_id=question, plan_id=plan)
                ns['_answer'](missing, False, True)
                self.assertEqual((missing.state, missing.value, missing.released_current), ('answered', raw, True))
                shifts.env['workforce'] = True
                ns['_answer'](missing, False, True)
                self.assertEqual(missing.value, raw)
                self.assertEqual(shifts.from_released(dict(rows=[{}]))['rows'][0]['break_minutes'], 0)
            ns['_answer'](answer, False, True)
            ns['_suggestion'](line)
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
        ns['_suggestion'](line)
        self.assertTrue(line.dropped and line.released_history)
        self.assertEqual((line.quote, line.evidence, line.proposal['rows'][0]['1']),
                         ('File text', [{'quote': 'File text'}], 'Full blocks'))

    def test_registry_recovery(self):
        ns = self.upgrade_functions()
        env = type('Env', (dict,), {})()
        params = Mock()
        env['ir.config_parameter'] = SimpleNamespace(sudo=lambda: params)
        env.cr = Mock()
        env.cr.savepoint.side_effect = nullcontext
        events = []
        ns.update(STAMP='test', _logger=Mock(), _scan=lambda env: events.append('scan'),
                  _signed_comparisons=lambda env: events.append('verify'),
                  _stamp_comparisons=lambda env, verified: events.append('stamp'))
        params.get_param.return_value = 'done'
        ns['recover'](env)
        env.cr.execute.assert_not_called()
        params.get_param.return_value = 'needed'
        env.cr.fetchone.return_value = [False]
        ns['recover'](env)
        self.assertFalse(events)
        env.cr.fetchone.return_value = [True]
        scan = ns['_scan']
        ns['_scan'] = Mock(side_effect=RuntimeError())
        ns['recover'](env)
        ns['_logger'].error.assert_called_once()
        params.set_param.assert_not_called()
        ns['_scan'] = scan
        events.clear()
        ns['recover'](env)
        self.assertEqual(events, ['verify', 'scan', 'stamp'])
        params.set_param.assert_called_once_with('test', 'done')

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
                _columns=lambda names=current: [dict(label=s) for s in names], _pack=lambda: None)
            for length in (1, len(columns)):
                raw = dict(rows=[{str(i): str(i + 10) for i in range(length)}])
                answer = Record(value=raw, state='answered', question_id=question,
                    plan_id=SimpleNamespace(company_id=1), file_ids=False, clarification=False)
                ns['_answer'](answer, False, False)
                if key in ('PY-11', 'PY-29'):
                    self.assertEqual((answer.state, answer.revision), ('answered', 1))
                    continue
                self.assertEqual((answer.state, answer.revision), ('open', 2), key)
                ns['_answer'](answer, False, False)
                self.assertEqual(answer.revision, 2)
                live = Record(value=raw, state='answered', question_id=question, plan_id=answer.plan_id)
                ns['_answer'](live, False, True)
                self.assertEqual(live.state, 'answered')
                self.assertTrue(live.released_current)
                current = Record(value=raw, state='answered', question_id=question, plan_id=answer.plan_id, format_revision=1)
                ns['_answer'](current, False, False)
                self.assertEqual(current.state, 'answered')
                self.assertTrue(answer.released_current)
                self.assertEqual(answer.released_value, raw)
        self.assertTrue(set('PE-02 PE-10 PE-16 PE-24 AT-07 WF-19 WF-21 WF-22'.split()) <= changed)
        self.assertEqual(len(changed), 54)


if __name__ == '__main__':
    unittest.main()
