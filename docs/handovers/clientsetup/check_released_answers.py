"""Exercise the released answer formats offline, without loading a database."""
import ast
from contextlib import nullcontext
from datetime import date
from unittest.mock import Mock
import unicodedata
import json
import runpy
import unittest
from pathlib import Path
from types import SimpleNamespace
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[3] / 'pb_client_setup'
CASES = runpy.run_path(str(ROOT / 'tests/released_cases.py'))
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
    before = accepted_correction = correction_base = decision = False
    current_value_key = current_proposal_key = False
    released_current = released_value = released_proposal = False
    revision = 1
    fill_upload_id = False
    sheet_revision = 0
    id = 1

    def write(self, values):
        vars(self).update(values)


def registry():
    # Keep actual converters, validators and inheritance. Supply only external choices.
    ns = dict(UserError=ValueError, AccessError=PermissionError, date=date, _PACKS={}, role_key=HISTORY['role_key'], numbered=HISTORY['numbered'], _=lambda text, *args, **kw: text,
              _box_error=lambda field, text: ValueError(text), _row_error=lambda index, field, text: ValueError(text),
              money_unit=lambda *args: 'VND')
    nodes = {}
    methods = {'from_answer', '_keys', '_rename_breaks', 'from_released', '_selection', '_additions', '_check_cost_columns',
               'clean', '_part', 'sheet_choice', '_answered', 'from_sheet', '_sheet_row', '_by_label', '_rows', 'added_bands'}
    literals = {'name', 'adapter_key', 'legacy_hours', 'fields', 'columns', 'field', 'numbers'}
    for path in (ROOT / 'models').glob('*.py'):
        for node in ast.parse(path.read_text()).body:
            if isinstance(node, ast.FunctionDef) and node.name in ('_keys', '_step', '_integer', '_cell') and path.name in ('packs.py', 'time_packs.py'):
                exec(compile(ast.Module([node], []), str(path), 'exec'), ns)
            if isinstance(node, ast.ClassDef):
                # The older settings adapter shares its name with the guided
                # Workforce menu. Keep the pack regardless of file order.
                if path.name == 'setting_adapters.py' and node.name == 'WorkforceMenu':
                    continue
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
                    (name == 'Pack' and part.name in ('__init_subclass__', 'comparison_value', 'released_correction',
                                                      'match_equal', 'equal', 'read_answer', 'review_payload', 'saved_payload')) or
                    (name == 'PayClosingDay' and part.name == 'steps')):
                if name == 'Payday' and part.name == 'clean':
                    part.body = [stmt for stmt in part.body if not isinstance(stmt, ast.ImportFrom)]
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
        marker = CASES['MARKER']
        covered = set()
        _PACKS = registry()
        upgrade = self.upgrade_functions()
        for key, cls in _PACKS.items():
            pack = cls()
            pack.model = 'test'
            pack.env = type('Env', (dict,), {'company': None})(test=True)
            pack.env['biz.approval.role'] = Roles()
            pack.env['res.lang'] = SimpleNamespace(get_installed=lambda: [(lang, lang) for lang in Roles.names])
            pack.question = SimpleNamespace(process_key='test')
            pack.no_change = lambda value: False
            pack.company_matches = lambda company: None
            pack._roles = lambda *a, **kw: {'hr': dict(label='HR lead')}
            pack.choices = lambda company: dict(scopes={}, roles={'hr': dict(label='HR lead', pool=True)})
            code = next(k for k, q in QUESTIONS.items() if q.findtext("field[@name='adapter_key']") == key)
            covered.add(key)
            if cls.from_answer.__qualname__ == 'Pack.from_answer':
                # Check the first barrier itself, even when clean would also refuse.
                pack.clean = Mock(wraps=pack.clean)
                for raw in [dict(rows=[{'0': marker}]), dict(choice='yes'), dict(words=marker)]:
                    with self.subTest(pack=key, raw=raw), self.assertRaises(ValueError):
                        pack.from_answer(raw)
                pack.clean.assert_not_called()
            if key == 'pay_closing_day':
                pack.fields = ('rule', 'day', 'days_before', 'late_inputs')
                pack.choices = lambda company: dict(rule={'fixed': 'Day'}, day=dict(min=1, max=28),
                                                    days_before=dict(min=0, max=20),
                                                    late_inputs={'next_cycle': 'Next pay'})
                self.assertEqual(pack.from_answer({'rows': [{'0': '20', '2': 'next pay'}]})['day'], 20)
            elif key == 'payday':
                pack.fields = ('rule', 'day')
                pack.choices = lambda company: dict(rule={'last_working': 'Last day'})
            elif key in ('claim_payment', 'claim_over_limit'):
                pack.fields = (pack.field,)
                pack.choices = lambda company: {'payrun': 'Pay', 'yes': 'Yes'}
            elif key == 'shifts':
                pack.studio = SimpleNamespace(_minutes=lambda time: int(time[:2]) * 60 + int(time[3:]),
                                              _clean_shift=lambda row: None)
            elif key == 'leave_approval':
                pack.choices = lambda company: dict(steps={'manager': 'Manager'}, max_steps=4)
            base, extra = CASES['pair'](key)
            with self.subTest(pack=key):
                if key in CASES['BASES']:
                    self.assertTrue(pack.from_answer(base))
                if key in CASES['NEW_FORM_ONLY']:
                    self.assertEqual(cls.from_answer.__qualname__, 'Pack.from_answer')
                with self.assertRaises(ValueError):
                    pack.from_answer(extra)
                if key in CASES['NEW_FORM_ONLY']:
                    pack.clean.assert_not_called()
                if key in CASES['NEW_FORM_ONLY'] or key == 'approval_cover':
                    q = SimpleNamespace(bank_key=code, hidden_from_client=False, retired_into=False,
                        with_context=lambda **kw: q, with_company=lambda company: q, _pack=lambda: pack)
                    pack._ready = lambda: True
                    for raw in (base, extra):
                        saved = json.loads(json.dumps(raw))
                        answer = Record(value=raw, state='answered', question_id=q, plan_id=SimpleNamespace(company_id=1))
                        upgrade['_answer'](answer, None, False)
                        self.assertTrue(answer.released_current)
                        self.assertEqual((answer.value, answer.released_value), (saved, saved))
            cases = CASES['extra_cells'](key, COLUMNS.get(code))
            for raw in cases:
                if key == 'approval_holders' and '0' not in raw['rows'][0]:
                    # Resolving these sparse rows needs actual role and staff records.
                    # The installed suite runs the full set, including these rows.
                    continue
                with self.subTest(pack=key, raw=raw):
                    try:
                        result = pack.from_answer(raw)
                    except ValueError:
                        continue
                    self.assertIn(marker, json.dumps(result))
            if key == 'approval_holders':
                normal = {'2': 'PENYETUJU KEUANGAN', '3': 'Ana, Ben'}
                result = pack._sheet_row(normal, dict(scopes={}, roles={'finance': dict(pool=False)}))
                self.assertEqual((result['holder'], result['backup']), ('Ana', 'Ben'))
            if key == 'approval_path':
                label = unicodedata.normalize('NFD', 'TRƯỞNG PHÒNG NHÂN SỰ')
                self.assertEqual(HISTORY['role_key'](pack.env, ['hr', 'finance'], label), 'hr')
                pack.env['biz.approval.role'].names = dict(Roles.names, id_ID={'hr': 'Other', 'finance': 'HR lead'})
                self.assertIsNone(HISTORY['role_key'](pack.env, ['hr', 'finance'], 'hr lead'))
            if key in ('payday', 'claim_payment', 'claim_over_limit'):
                choice = dict(payday='last_working', claim_payment='payrun', claim_over_limit='yes')[key]
                raw = dict(choice=choice, words=marker)
                self.assertIn(marker, json.dumps(self.upgrade_functions()['_convert'](pack, raw)))
            if key == 'late':
                pack.validate = lambda value: []
                first = {'from': 1, 'to': 14, 'hours': 0, 'pay_late_minutes': False}
                self.assertEqual(pack.added_bands({'rows': [{'from': '15', 'who': 'all'}]},
                    dict(mode='bands', groups={'worker': [first]})), {'worker': 14})
        self.assertEqual(set(_PACKS), covered)
        self.assertIn('approval_path', covered)
        self.assertIn('workforce_menu', covered)
        self.assertGreaterEqual(len(covered), 52)

    def test_ordinary_acceptance_ignores_empty_boxes_and_preserves_other_text(self):
        changed = HISTORY['answer_changed']
        self.assertFalse(changed(dict(choice='read', words='In the morning'), dict(choice='read')))
        self.assertFalse(changed(dict(rows=[{'0': 'A'}]), dict(rows=[{'0': 'A', '1': ''}])))
        self.assertTrue(changed(dict(choice='other', words='A'), dict(choice='other', words='B')))
        self.assertTrue(changed(dict(choice='read'), dict(choice='prepare')))

    def test_released_choices_compare_meaning(self):
        packs = registry()
        for key in ('payday', 'claim_payment', 'claim_over_limit'):
            pack = packs[key]()
            pack.env = SimpleNamespace(company=None)
            if key == 'payday':
                pack.fields = ('rule', 'day')
                pack.choices = lambda company: dict(rule={'last_working': 'Last day'})
            else:
                pack.fields = (pack.field,)
                pack.choices = lambda company: {'payrun': 'Pay', 'yes': 'Yes'}
            base = dict(CASES['BASES'][key], words='Extra details')
            current = pack.from_answer(base)
            self.assertFalse(pack.released_correction(base, current), key)
            self.assertTrue(pack.released_correction(base, dict.fromkeys(current, 'different')), key)

    def test_earlier_trip_costs_show_names_without_internal_values(self):
        for lang, category in [('en_US', 'Category'), ('vi_VN', 'Loại'), ('id_ID', 'Kategori')]:
            old = dict(id=0, name='Parking', active=False, sequence=25, rename=False)
            for value in [old, dict(rows=[old]), dict(rows=[dict(old, id=83, active=True)])]:
                self.assertEqual(HISTORY['earlier_text']('EX-05', value, lang), f'{category}: Parking')
            mixed = {'rows': [old, {'0': 'Train', '1': '2', '2': '0', 'id': 83}]}
            text = HISTORY['earlier_text']('EX-05', mixed, lang)
            self.assertIn(f'{category}: Parking · {category}: Train', text)
            self.assertIn(LABELS[lang]['choices']['default']['no'], text)
            self.assertNotIn('83', text)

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
        ns = dict(HISTORY, UserError=ValueError, ATTEMPTS='attempts')
        for node in ast.parse(path.read_text()).body:
            if isinstance(node, ast.Assign) and getattr(node.targets[0], 'id', '') == 'NARROWED':
                ns['NARROWED'] = ast.literal_eval(node.value)
        exec(compile(ast.Module(body, []), str(path), 'exec'), ns)
        ns['_upgrade_write'] = lambda record, changes: record.write(changes)
        return ns

    def test_live_shapes_missing_provider_and_retirement(self):
        ns = self.upgrade_functions()
        shifts = registry()['shifts']()
        shifts.env = {}
        shifts.model = 'workforce'
        shifts.studio = SimpleNamespace(_minutes=lambda time: int(time[:2]) * 60 + int(time[3:]),
                                        _clean_shift=lambda row: None)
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
                self.assertEqual(shifts.from_released(dict(rows=[dict(name='Day', start='08:00', end='17:00')]))['rows'][0]['break_minutes'], 0)
            ns['_answer'](answer, False, False)
            ns['_suggestion'](line)
            self.assertFalse(line.dropped)
            self.assertEqual(answer.state, 'answered')
            self.assertEqual(line.proposal, answer.value)
            self.assertEqual(answer.released_value or answer.value, raw)
            if key == 'WF-01':
                self.assertEqual(answer.value['rows'][0]['break_minutes'], 60)
            else:
                self.assertEqual(answer.value, raw)
        question.bank_key = 'WF-15'
        question.retired_into = SimpleNamespace(bank_key='WF-13')
        line.proposal = {'rows': [{'0': 'Office', '1': 'Full blocks'}]}
        ns['_suggestion'](line)
        self.assertTrue(line.dropped and line.released_history)
        self.assertEqual((line.quote, line.evidence, line.proposal['rows'][0]['1']),
                         ('File text', [{'quote': 'File text'}], 'Full blocks'))

    def test_only_narrowed_routes_reopen_after_success(self):
        ns = self.upgrade_functions()
        pack = SimpleNamespace(name='approval_route', model='routes',
                               env={'routes': True, 'biz.approval.engine': True},
                               question=SimpleNamespace(_unavailable_paths=lambda: False),
                               from_answer=lambda raw: dict(steps=raw['rows']), added_bands=lambda *args: {})
        for key in ('AP-17', 'AP-35', 'AP-48'):
            q = SimpleNamespace(bank_key=key, retired_into=False, hidden_from_client=False,
                                with_context=lambda **kw: q, with_company=lambda company: q, _pack=lambda: pack)
            for live in (False, True):
                answer = Record(value=dict(rows=[dict(kind='manager')]), state='answered', question_id=q,
                                plan_id=SimpleNamespace(company_id=1), clarification='Check', clarification_revision=1)
                ns['_answer'](answer, None, live)
                self.assertEqual(answer.state, 'answered' if live or key == 'AP-17' else 'open')
                self.assertEqual((answer.revision, answer.clarification), (1, 'Check'))

    def test_faithful_copy_and_failed_correction(self):
        ns = self.upgrade_functions()
        pack = registry()['shifts']()
        pack.env = {'workforce': True}
        pack.model = 'workforce'
        pack.studio = SimpleNamespace(_minutes=lambda time: int(time[:2]) * 60 + int(time[3:]),
                                      _clean_shift=lambda row: None)
        q = SimpleNamespace(bank_key='WF-01', retired_into=False, hidden_from_client=False,
                            with_context=lambda **kw: q, with_company=lambda company: q, _pack=lambda: pack)
        raw = CASES['BASES']['shifts']
        for minutes in ('60', '45', 'Varies'):
            answer = Record(value=raw, state='answered', question_id=q, plan_id=SimpleNamespace(company_id=1),
                            clarification='Seasonal', clarification_revision=1)
            reviewed = dict(rows=[dict(raw['rows'][0], **{'break': minutes})])
            decision = Record(decision='accepted', reviewed=reviewed, released_reviewed=False)
            ns['_answer'](answer, decision, False)
            self.assertEqual((answer.revision, answer.state, answer.clarification), (1, 'answered', 'Seasonal'))
            self.assertEqual(answer.value['rows'][0]['break_minutes'], 60)
            self.assertEqual(decision.decision, 'accepted')
            self.assertEqual(decision.accepted_correction, decision.reviewed if minutes != '60' else False)
            if minutes == 'Varies':
                self.assertTrue(decision.released_reviewed)
                self.assertEqual(decision.reviewed, reviewed)
            else:
                self.assertEqual(decision.reviewed['rows'][0]['break_minutes'], int(minutes))

    @staticmethod
    def answer_type():
        path = ROOT / 'models/answers.py'
        methods = [n for n in ast.walk(ast.parse(path.read_text())) if isinstance(n, ast.FunctionDef)
                   and n.name in ('_same_value', '_write_revision', '_start_unchecked', '_client_note', '_plain_correction',
                                  '_guided_value', '_matches_plain_suggestion')]
        ns = dict(HISTORY, UserError=ValueError)
        exec(compile(ast.Module(methods, []), str(path), 'exec'), ns)
        return type('Answer', (Record,), {method.name: ns[method.name] for method in methods})

    def test_posted_numbers_and_switches_survive_drafts_until_confirmation(self):
        Answer = self.answer_type()
        packs = registry()
        for key, original, field, partial, posted in (
                ('payday', dict(rule='fixed', day=15), 'day', '1', '15'),
                ('self_service_time', dict(pb_ess_portal_clock=True, pb_me_project_time_enabled=False),
                 'pb_ess_portal_clock', 'no', 'yes')):
            pack = packs[key]()
            pack.env = SimpleNamespace(company=None)
            pack.fields = tuple(original)
            pack.choices = lambda company: (dict(rule={'fixed': 'Fixed'}) if key == 'payday'
                                            else {k: dict(type='one', label=k) for k in original})
            decisions = Mock()
            create_copy = decisions.sudo.return_value.create
            correction = dict(original, **{field: 20 if key == 'payday' else False})
            decisions.search.return_value = Record(reviewed=correction, accepted_correction=correction,
                                                   released_reviewed=False)
            answer = Answer(ensure_one=lambda: None, value=original, question_id=SimpleNamespace(_pack=lambda: pack),
                            clarification='', clarification_revision=0, env={'pb.cs.requirement': decisions})
            restored = dict(original, **{field: posted})
            self.assertTrue(answer._same_value(restored))
            changed = dict(original, **{field: partial})
            for revision, value in enumerate([changed, restored, original, changed, original], 2):
                confirming = revision >= 4
                carried = answer._write_revision(dict(revision=revision, value=value),
                                                  draft=not confirming, confirming=confirming)
                self.assertEqual(carried, revision <= 4)
                if carried:
                    saved = create_copy.call_args.args[0]
                    self.assertEqual(saved['correction_base'], dict(value=original))
                    self.assertEqual(saved['accepted_correction'], correction)
                    current = Record(**dict(saved, answer_id=answer))
                    self.assertEqual(answer._guided_value(current), value if revision == 2 else correction)
                if revision != 6:
                    decisions.search.return_value = Record(**create_copy.call_args.args[0])
                create_copy.reset_mock()
            decisions.create.assert_not_called()

    def test_upgrade_recovers_only_a_known_original_without_crossing_a_rejection(self):
        ns = self.upgrade_functions()
        ns['_answer'] = Mock()
        ns['_logger'] = Mock()
        Answer = self.answer_type()
        decisions, lines = Mock(), Mock()
        lines.search.return_value = False
        original, correction = dict(choice='read'), dict(choice='prepare')
        answer = Answer(question_id=SimpleNamespace(_pack=lambda: None, _clean_answer=dict, name='Access'),
                        value=original, revision=4,
                        env={'pb.cs.requirement': decisions, 'pb.cs.line': lines})
        prior = Record(revision=3, decision='updated', reviewed=correction, fingerprint=False)
        ns['_recover_prior'](answer, prior, False)
        ns['_logger'].warning.assert_called_once()
        lines.search.return_value = Record(proposal=original)
        prior.decision = 'rejected'
        ns['_recover_prior'](answer, prior, False)
        prior.decision = 'updated'
        answer.value = dict(choice='other')
        ns['_recover_prior'](answer, prior, False)
        decisions.create.assert_not_called()
        answer.value = original
        ns['_recover_prior'](answer, prior, False)
        decisions.create.assert_called_once_with(dict(answer_id=1, revision=4, correction_base=dict(value=original),
            reviewed=correction, accepted_correction=correction, released_reviewed=False))

    def test_identical_unreadable_contacts_match_only_against_a_stored_base(self):
        ns = self.upgrade_functions()
        ns['_logger'] = Mock()
        original = {'rows': [{'0': 'Office', '1': '123'}]}
        correction = {'rows': [{'0': 'Office', '1': '456'}]}
        pack = SimpleNamespace(name='contacts', model='profile', env={'profile': True}, read_answer=lambda v: {},
                               from_answer=Mock(side_effect=ValueError), released_correction=lambda a, b: a != b)
        q = Record(name='Contact details', bank_key='CO-03', _pack=lambda: pack, retired_into=False,
                   hidden_from_client=False, with_context=lambda **kw: q, with_company=lambda company: q)
        decisions, lines = Mock(), Mock()
        decisions.create.side_effect = lambda values: Record(**values)
        lines.search.return_value = Record(proposal=original)
        answer = self.answer_type()(question_id=q, plan_id=Record(company_id=1), value=original, revision=2,
                                    state='answered', env={'pb.cs.requirement': decisions, 'pb.cs.line': lines})
        prior = Record(revision=1, decision='accepted', reviewed=correction)
        self.assertFalse(answer._same_value(original))
        reordered = {'rows': [{'1': '123', '0': 'Office'}]}
        self.assertTrue(answer._same_value(original, base=dict(value=reordered)))
        self.assertFalse(answer._same_value(original, base=dict(value=correction)))
        ns['_recover_prior'](answer, prior, False)
        saved = decisions.create.call_args.args[0]
        self.assertTrue(saved['released_reviewed'])
        self.assertEqual(saved['accepted_correction'], correction)
        self.assertEqual(saved['correction_base'], dict(value=original))
        self.assertEqual(answer.state, 'answered')
        self.assertFalse(answer._same_value(original))
        ns['_logger'].warning.assert_not_called()
        lines.search.return_value = Record(proposal={'rows': [{'0': 'Another office'}]})
        ns['_recover_prior'](answer, prior, False)
        decisions.create.assert_called_once()
        ns['_logger'].warning.assert_called_once()
        self.assertIn(q.name, ns['_logger'].warning.call_args.args)

    def test_staff_edits_keep_the_source_until_a_client_saves(self):
        decisions, lines = Mock(), Mock()
        decisions.search.return_value = Record()
        answer = self.answer_type()(ensure_one=lambda: None, sheet_revision=1,
            question_id=SimpleNamespace(_pack=lambda: None, _clean_answer=dict),
            value=dict(choice='read'), clarification='', clarification_revision=0,
            env={'pb.cs.requirement': decisions, 'pb.cs.line': lines})
        answer._write_revision(dict(revision=2, value=dict(choice='prepare')), draft=True, staff_save=True)
        self.assertEqual(answer.sheet_revision, 2)
        self.assertTrue(answer.staff_entered)
        answer._write_revision(dict(revision=3, state='answered'))
        self.assertEqual(answer.sheet_revision, 3)
        self.assertTrue(answer.staff_entered)
        lines.search.return_value.write.assert_called_with({'accepted_revision': 3})
        answer._write_revision(dict(revision=4, value=dict(choice='read')), draft=True, client_save=True)
        self.assertEqual(answer.sheet_revision, 3)
        self.assertFalse(answer.staff_entered)
        self.assertEqual(lines.search.return_value.write.call_count, 2)

    def test_plain_file_marks_and_corrections_follow_the_value(self):
        Answer = self.answer_type()
        q = SimpleNamespace(_pack=lambda: None, _clean_answer=dict)
        original, correction = dict(choice='read'), dict(choice='prepare')
        lines, decisions = Mock(), Mock()
        create_copy = decisions.sudo.return_value.create
        decisions.search.return_value = Record(reviewed=correction, accepted_correction=correction,
                                               released_reviewed=False, correction_base=dict(value=original))
        answer = Answer(ensure_one=lambda: None, question_id=q, value=original, sheet_revision=1,
                        clarification='', clarification_revision=0, state='answered',
                        env={'pb.cs.requirement': decisions, 'pb.cs.line': lines})
        self.assertTrue(answer._matches_plain_suggestion(Record(target_id=q, proposal=original, user_edited=False)))
        for rev, state in enumerate(('answered', 'answered', 'skipped', 'answered'), 2):
            self.assertTrue(answer._write_revision(dict(revision=rev, state=state)))
            lines.search.return_value.write.assert_called_with({'accepted_revision': rev})
            self.assertEqual(answer.sheet_revision, rev)
            decisions.search.return_value = Record(**create_copy.call_args.args[0])
        for rev, value in enumerate((correction, original), 6):
            self.assertTrue(answer._write_revision(dict(revision=rev, value=value), draft=True, client_save=True))
            current = decisions.search.return_value = Record(**create_copy.call_args.args[0])
            self.assertEqual(answer._plain_correction(current), correction if rev == 7 else False)
            self.assertEqual(current.correction_base, dict(value=original))
        self.assertEqual(lines.search.return_value.write.call_count, 4)
        self.assertEqual(answer.sheet_revision, 5)
        decisions.create.assert_not_called()

    def test_unreadable_rows_are_never_equal_to_blank_or_to_each_other(self):
        pack = SimpleNamespace(read_answer=lambda value: {} if 'rows' in value else value,
                               clean=lambda value: dict(phone=value.get('phone', '')), equal=lambda a, b: a == b)
        old = dict(rows=[{'0': 'Office', '1': '123'}])
        answer = self.answer_type()(question_id=SimpleNamespace(_pack=lambda: pack), value=old)
        self.assertFalse(answer._same_value(old))
        self.assertFalse(answer._same_value(dict(phone='')))
        answer.value = dict(phone='')
        self.assertFalse(answer._same_value(old))
        pack.clean = Mock(side_effect=ValueError)
        self.assertFalse(answer._same_value(answer.value))

    def test_revisions_keep_only_corrections_for_the_same_value(self):
        Answer = self.answer_type()
        packs = registry()
        for key in ('payday', 'claim_payment', 'claim_over_limit', 'shifts', 'plain'):
            pack = packs[key]() if key != 'plain' else None
            if pack:
                pack.env = SimpleNamespace(company=None)
                if key == 'payday':
                    pack.fields = ('rule', 'day')
                    pack.choices = lambda company: dict(rule={'last_working': 'Last day'})
                elif key == 'shifts':
                    pack.model, pack.env = 'workforce', {'workforce': True}
                    pack.studio = SimpleNamespace(_minutes=lambda t: int(t[:2]) * 60 + int(t[3:]),
                                                  _clean_shift=lambda row: None)
                else:
                    pack.fields = (pack.field,)
                    pack.choices = lambda company: {'payrun': 'Pay', 'yes': 'Yes'}
            original = dict(choice='read', words='Morning')
            if pack:
                original = dict(CASES['BASES'][key])
                if 'choice' in original:
                    original['words'] = 'Morning'
            equivalent = pack.from_answer(original) if pack else dict(choice='read')
            decisions = Mock()
            create_copy = decisions.sudo.return_value.create
            correction = dict(rows=[{'break': 'Varies'}]) if key == 'shifts' else dict(choice='other')
            previous = Record(accepted_correction=correction, reviewed=correction, released_reviewed=key == 'shifts')
            decisions.search.return_value = previous
            answer = Answer(ensure_one=lambda: None, value=original, question_id=SimpleNamespace(_pack=lambda: pack),
                            clarification='Keep', clarification_revision=1,
                            env={'pb.cs.requirement': decisions, 'pb.cs.line': Mock()})
            answer.question_id._clean_answer = dict
            self.assertTrue(answer._write_revision(dict(revision=2, value=equivalent)), key)
            self.assertEqual(answer._client_note(), 'Keep')
            create_copy.assert_called_once_with(dict(answer_id=1, revision=2, reviewed=correction,
                accepted_correction=correction, correction_base=dict(value=original), released_reviewed=key == 'shifts'))
            previous = decisions.search.return_value = Record(**create_copy.call_args.args[0])
            create_copy.reset_mock()
            self.assertTrue(answer._write_revision(dict(revision=3, state='talk')), key)
            decisions.search.return_value = Record(**create_copy.call_args.args[0])
            create_copy.reset_mock()
            carried = answer._write_revision(dict(revision=4, value={'choice': 'different'}))
            self.assertEqual(carried, key == 'plain')
            if key == 'plain':
                self.assertFalse(answer._plain_correction(Record(**create_copy.call_args.args[0])))
            else:
                create_copy.assert_called_once_with(dict(answer_id=1, revision=4))
            decisions.create.assert_not_called()

    def test_file_only_decisions_convert_once(self):
        ns = self.upgrade_functions()
        pack = registry()['payday']()
        pack.model, pack.fields = 'pay', ('rule', 'day')
        pack.env = type('Env', (dict,), {'company': None})(pay=True)
        pack.choices = lambda company: dict(rule={'last_working': 'Last day'})
        for provider, raw, expected, earlier in [
                (None, dict(choice='prepare'), dict(choice='prepare'), False),
                (pack, dict(choice='last_working'), dict(rule='last_working'), False),
                (pack, dict(choice='obsolete'), dict(choice='obsolete'), True)]:
            q = SimpleNamespace(with_context=lambda **kw: q, with_company=lambda c: q, _pack=lambda: provider)
            for state in ('accepted', 'updated'):
                answer = Record(value=False, state='answered', question_id=q, plan_id=SimpleNamespace(company_id=1))
                decision = Record(decision=state, reviewed=raw, released_reviewed=False)
                for _ in range(2):
                    ns['_answer'](answer, decision, False)
                    self.assertEqual((decision.accepted_correction, decision.reviewed), (expected, expected))
                    self.assertEqual(decision.released_reviewed, earlier)
                    self.assertEqual((answer.value, answer.state, answer.revision), (False, 'answered', 1))

    def test_rescan_after_old_files_replaced_or_cleared_the_value(self):
        ns = self.upgrade_functions()
        q = SimpleNamespace(id=1, bank_key='PY-05', retired_into=False, hidden_from_client=False,
                            with_context=lambda **kw: q, with_company=lambda company: q, _pack=lambda: None)
        for replacement in (dict(choice='monthly', words=''), {}):
            answer = Record(value=dict(choice='split'), state='answered', question_id=q,
                            plan_id=SimpleNamespace(company_id=1))
            ns['_answer'](answer, False, True)
            self.assertTrue(answer.released_current)
            answer.value = replacement
            ns['_answer'](answer, False, True)
            self.assertFalse(answer.released_current or answer.released_value)
            self.assertEqual(answer.value, replacement)
            answer.value = dict(choice='split', words='New text')
            ns['_answer'](answer, False, True)
            self.assertTrue(answer.released_current)
            self.assertEqual(answer.released_value, answer.value)
            self.assertEqual(answer.revision, 1)

    def test_one_bad_record_does_not_stop_the_others(self):
        ns = self.upgrade_functions()
        params = Mock()
        env = type('Env', (dict,), {})()
        env['ir.config_parameter'] = SimpleNamespace(sudo=lambda: params)
        env.cr = Mock()
        env.cr.savepoint.side_effect = nullcontext
        rows = [Record(id=i) for i in range(3)]

        def save(record):
            if record.id == 1:
                raise KeyError('bad field')
            record.done = True

        def scan(env, failures):
            for record in rows:
                ns['_attempt'](env, failures, 'answer', record, save)

        ns.update(STAMP='test', _logger=Mock(), _scan=scan, _signed_comparisons=lambda *args: [])
        ns['convert'](env, rescan=True)
        self.assertEqual([getattr(row, 'done', False) for row in rows], [True, False, True])
        ns['_logger'].error.assert_called_once()
        self.assertEqual(ns['_logger'].error.call_args[0][1:3], ('answer', 1))
        params.set_param.assert_called_once_with('test', 'needed')

    def test_registry_recovery(self):
        ns = self.upgrade_functions()
        env = type('Env', (dict,), {})()
        params = Mock()
        env['ir.config_parameter'] = SimpleNamespace(sudo=lambda: params)
        env.cr = Mock()
        env.cr.savepoint.side_effect = nullcontext
        events = []
        ns.update(STAMP='test', _logger=Mock(), _scan=lambda env, failures: events.append('scan'),
                  _signed_comparisons=lambda env: events.append('verify') or [(Record(), [])],
                  _stamp_comparison=lambda check, canonical: events.append('stamp'))
        state = {'test': 'done'}
        params.get_param.side_effect = state.get
        params.set_param.side_effect = state.__setitem__
        ns['recover'](env)
        env.cr.execute.assert_not_called()
        state['test'] = 'needed'
        env.cr.fetchone.return_value = [False]
        ns['recover'](env)
        self.assertFalse(events)
        env.cr.fetchone.return_value = [True]
        scan = ns['_scan']
        ns['_scan'] = Mock(side_effect=RuntimeError())
        for _ in range(5):
            ns['recover'](env)
        self.assertEqual(ns['_scan'].call_count, 3)
        self.assertEqual(state, dict(test='stopped', attempts='3'))
        self.assertEqual(sum('stopped retrying' in call.args[0] for call in ns['_logger'].error.call_args_list), 1)
        ns['_scan'] = scan
        events.clear()
        ns['reset_recovery'](env)
        self.assertFalse(state['attempts'])
        self.assertEqual(state['test'], 'needed')
        ns['recover'](env)
        self.assertEqual(events, ['verify', 'scan', 'stamp'])
        self.assertEqual(state['test'], 'done')
        events.clear()
        self.assertTrue(ns['convert'](env, rescan=True))
        self.assertEqual(events, ['verify', 'scan', 'stamp'])
        for stage in ('_stamp_comparison', '_signed_comparisons'):
            ns[stage] = Mock(side_effect=ValueError('Out of date'))
            ns['_logger'].reset_mock()
            self.assertTrue(ns['convert'](env, rescan=True))
            self.assertEqual(state['test'], 'done')
            ns['recover'](env)
            ns[stage].assert_called_once()
            ns['_logger'].warning.assert_called_once()
            ns['_logger'].error.assert_not_called()

    def test_only_released_sites_are_scanned(self):
        for version in ('19.0.10.0.1', '19.0.10.0.2', '19.0.10.1.0', '19.0.9.0.0'):
            self.assertTrue(HISTORY['released_upgrade'](version))
        for version in (None, '19.0.11.0.0', '19.0.17.3.0', '19.0.17.4.0'):
            self.assertFalse(HISTORY['released_upgrade'](version))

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
                expected = 'answered' if key == 'WS-19' else 'open'
                self.assertEqual((answer.state, answer.revision), (expected, 1), key)
                ns['_answer'](answer, False, False)
                self.assertEqual(answer.revision, 1)
                live = Record(value=raw, state='answered', question_id=question, plan_id=answer.plan_id)
                ns['_answer'](live, False, True)
                self.assertEqual(live.state, 'answered')
                self.assertTrue(live.released_current)
                current = Record(value=raw, state='answered', question_id=question, plan_id=answer.plan_id, current_value_key=HISTORY['value_key'](raw))
                ns['_answer'](current, False, False)
                self.assertEqual(current.state, 'answered')
                self.assertTrue(answer.released_current)
                self.assertEqual(answer.released_value, raw)
        self.assertTrue(set('PE-02 PE-10 PE-16 PE-24 AT-07 WF-19 WF-21 WF-22'.split()) <= changed)
        stage_eight = set('HI-01 HI-02 HI-04 HI-07 HI-09 HI-15 OP-02 LE-01 LE-04 LE-09 LE-10 LE-16 '
                          'TA-09 TA-10 WS-19 WS-21 WS-22 CM-03 CM-04 CM-06 IN-01 IN-02'.split())
        self.assertTrue(stage_eight <= changed)
        self.assertEqual(len(changed - stage_eight), 54)


if __name__ == '__main__':
    unittest.main()
