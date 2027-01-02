"""Check the real stage 8 validators and pack registration without a database."""
import ast
import re
from datetime import date
from pathlib import Path
from types import SimpleNamespace
import unittest
from xml.etree import ElementTree


ROOT = Path(__file__).resolve().parents[3] / 'pb_client_setup'


def load():
    # Use an isolated namespace. Never register a substitute application module.
    ns = dict(_PACKS={}, date=date, UserError=ValueError, AccessError=PermissionError,
              _=lambda text, **kw: text % kw if kw else text)
    for filename, names in (
            ('credentials', None), ('released', {'numbered'}), ('models/setting_adapters', {'SettingAdapter'}),
            ('models/packs', {'_keys', '_integer', '_step', 'TimeChecks', 'Pack', '_text'}),
            ('models/roster_packs', {'_later'}), ('models/setup_packs', None), ('models/hiring_packs', None),
            ('models/workbook', {'_setup_columns', '_setup_hint', '_setup_value', '_translated_yes_no'})):
        path = ROOT / (filename + '.py')
        tree = ast.parse(path.read_text())
        tree.body = [node for node in tree.body if not isinstance(node, ast.ImportFrom)
                     and (not names or getattr(node, 'name', '') in names)]
        exec(compile(tree, str(path), 'exec'), ns)
    return ns


class SetupPacks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ns = load()
        cls.registry = cls.ns['_PACKS']
        cls.company = SimpleNamespace(id=2, name='Example')
        cls.env = SimpleNamespace(company=cls.company, _=cls.ns['_'])

    def pack(self, key):
        q = SimpleNamespace(area_id=SimpleNamespace(name='Example'), bank_key=key, name=key)
        pack = self.registry[key](self.env, q)
        pack.available = lambda: True
        return pack

    def test_registration(self):
        records = {r.findtext("field[@name='bank_key']"): r.findtext("field[@name='adapter_key']")
                   for path in (ROOT / 'data').glob('*questions.xml')
                   for r in ElementTree.parse(path).findall('record')}
        local = next(ast.literal_eval(n.value) for n in ast.parse((ROOT / 'models/reading.py').read_text()).body
                     if isinstance(n, ast.Assign) and getattr(n.targets[0], 'id', None) == '_LOCAL_SETUP')
        self.assertEqual(set(local), set(self.registry))
        self.assertEqual(len(local), 19)
        self.assertEqual(len([code for code in records if records[code] in local]), 19)
        for key in ('WS-19', 'WS-21', 'TA-10', 'HI-17'):
            self.assertNotIn(records[key], local)

    def test_all_setup_settings_destinations(self):
        # Exercise the real link builders, including the two notes. Check
        # against the menu owners and the step names used by the studio.
        tree = ast.parse((ROOT / 'models/review.py').read_text())
        method = next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == '_manual_link')
        method.decorator_list = []
        tree.body = [method]
        ns = {}
        exec(compile(tree, 'review.py', 'exec'), ns)
        plan = type('Plan', (), ns)()
        class Environment(dict):
            def _(self, text):
                return text

            def ref(self, action, **kwargs):
                return SimpleNamespace(sudo=lambda: SimpleNamespace(name=action))

        plan.env = Environment({'pb.cs.plan': plan})
        settings = ROOT.parent / 'pb_settings/static/src/js'
        studio = (settings / 'settings_studio.js').read_text()
        homes = (settings / 'settings_homes.js').read_text()
        expected = {
            'CM-03': ('home', 'ask_hr/ask_hr'),
            'LE-01': ('learning', 'learning/country_packs'),
            'LE-09': ('learning', 'learning/reminders'),
            'LE-10': ('learning', 'learning/reminders'),
            'LE-11': ('learning', 'learning/reminders'),
            'LE-12': ('learning', 'learning/feedback'),
            'LE-13': ('learning', 'learning/report_pack'),
            **dict.fromkeys(('HI-13', 'HI-16', 'OP-02', 'OP-05', 'OP-07'), ('hiring', 'hiring/hiring_setup')),
            **dict.fromkeys(('TA-05', 'TA-06'), ('talent', 'reviews/review_forms')),
        }
        direct = {
            'WS-16': ('pb_settings.action_pb_settings_hub', 'payai_can_act'),
            'WS-17': ('pb_home_hub.action_pb_home_hub', 'policies'),
            'WS-21': ('pb_vendor_access.action_pb_vendors_board', None),
            'TA-10': ('pb_home_hub.action_pb_home_hub', 'coming_up'),
            'IN-07': ('pb_updates.action_pb_updates_desk', None),
            'LE-16': ('pb_learn.action_learn_hub', 'settings'),
            'HI-01': ('pb_hiring.action_pb_hiring_countries', None),
        }
        questions = {r.findtext("field[@name='bank_key']"): r.findtext("field[@name='adapter_key']")
                     for path in (ROOT / 'data').glob('*questions.xml')
                     for r in ElementTree.parse(path).findall('record')}
        self.assertEqual(expected.keys() | direct.keys(),
                         {key for key, name in questions.items() if name in self.registry} | {'WS-21', 'TA-10'})
        for key in expected.keys() | direct.keys():
            with self.subTest(key=key):
                question = SimpleNamespace(bank_key=key, area_id=SimpleNamespace(name='Example'))
                pack = self.registry.get(questions[key])
                if pack:
                    destination = pack(plan.env, question)
                    link = destination.link()
                    self.assertTrue(destination.label)
                else:
                    link = plan._manual_link(question)
                action = link['action']
                module, xmlid = action.split('.')
                self.assertTrue(any(f'id="{xmlid}"' in p.read_text()
                                    for folder in ('views', 'data')
                                    for p in (ROOT.parent / module / folder).glob('*.xml')), action)
                lens = link['context'].get('pb_lens')
                if key in direct:
                    self.assertEqual((action, lens), direct[key])
                    continue
                menu, step = expected[key]
                self.assertEqual((link['settings_menu'], link['settings_step'], lens),
                                 (menu, step, 'workspace_settings'))
                self.assertIn(f'"{step}": W(', studio)
                self.assertIn(f'{menu}: {{ xmlid: "{action}"', homes)
                owner = re.search(rf'(?m)^    {menu}: hub\((.*)\),', homes)
                self.assertIn('"' + step.split('/')[0] + '"', owner[1])
        self.assertIn('payai_can_act: W(', studio)
        self.assertIn('vendors: W(', studio)
        self.assertIn('"hiring/hiring_rules": W(', studio)
        for file, marker in [('pb_me_payai/static/src/js/policy_desk.js', 'add("policies"'),
                             ('pb_me_portal_comm/static/src/backend/workspace.js', '["coming_up", Planner]'),
                             ('pb_learn/static/src/hub/learn_hub.js', 'key: "settings"')]:
            self.assertIn(marker, (ROOT.parent / file).read_text())

    def test_joining_task_display(self):
        pack = self.pack('joining_list')
        self.assertEqual([pack._timing(d) for d in (-10, -1, 0, 1, 3)], [
            '10 days before joining', '1 day before joining', 'On the joining day',
            '1 day after joining', '3 days after joining'])
        self.assertEqual(pack._task_title('Ask {manager} about {name}'), 'Ask the manager about the new joiner')

    def test_protected_switches(self):
        pack = self.pack('payai_actions')
        for extra in ('voice', 'decide', 'payai_tier_decide', 'payai_voice_go_ahead'):
            with self.assertRaises(ValueError):
                pack.clean(dict(look=True, prepare=True, **{extra: True}))
        with self.assertRaises(ValueError):
            pack.clean(dict(look=False, prepare=True))
        self.assertEqual(pack.clean(dict(prepare='no')), dict(prepare=False))
        rules = self.pack('interview_rules')
        with self.assertRaises(ValueError):
            rules.clean(dict(line_managers_move=True, note_sharing=True, interview_lock=True, signoff_advisory=True))

    def test_workbook_language_and_installed_yes_no_words(self):
        labels = {'en_US': ('Yes', 'No'), 'vi_VN': ('Có', 'Không'), 'id_ID': ('Ya', 'Tidak')}

        class WorkbookEnv(dict):
            def __init__(self, company, code):
                super().__init__()
                self.company = company
                self.words = dict(zip(('Yes', 'No'), labels[code]))
                self['res.lang'] = SimpleNamespace(
                    get_installed=lambda: list(labels.items()),
                    with_context=lambda lang: SimpleNamespace(env=WorkbookEnv(company, lang)))

            def _(self, word):
                return self.words.get(word, word)

        pack = self.pack('interview_rules')
        for code, words in labels.items():
            pack.env = WorkbookEnv(self.company, code)
            self.assertEqual(self.ns['_setup_hint'](pack).count(' / '.join(words)), 3)
            for yes, no in labels.values():
                self.assertEqual(self.ns['_setup_value'](pack, f'{yes} | {no} | {yes}'),
                                 dict(line_managers_move=True, note_sharing=False, interview_lock=True))
            self.assertFalse(self.ns['_setup_value'](pack, 'Yes | Maybe | No'))

    def test_setup_confirmation_has_no_stock_example(self):
        for key in self.registry:
            pack = self.pack(key)
            pack.question.example = 'An example only'
            self.assertFalse(pack.client_example({}, self.company), key)

    def test_disabled_course_reminders_keep_both_delays(self):
        pack = self.pack('course_reminders')
        pack.number = lambda key, label: self.ns['_whole'](label, 0, 60 if key == 'manager_days' else 90)
        pack.current = lambda company: dict(reminders=True, manager_days=7, hr_days=9)
        off = pack.edit(pack.current(self.company), dict(reminders='no'))
        self.assertEqual(off, {'reminders': 'no'})
        self.assertEqual(len(pack.steps(off)), 1)
        self.assertEqual(len(pack.client_steps(off)), 3)
        self.assertEqual(self.ns['_setup_value'](pack, 'No'), dict(reminders=False))
        self.assertEqual(pack.review_payload(self.company, off), dict(reminders=False, manager_days=7, hr_days=9))
        for key, maximum in [('manager_days', 60), ('hr_days', 90)]:
            for invalid in (None, '', '1.5', maximum + 1):
                with self.assertRaises(ValueError) as refusal:
                    pack.clean(dict(pack.current(self.company), **{key: invalid}))
                label = pack.choices(self.company)[key]['label']
                self.assertEqual(str(refusal.exception), f'{label}: enter a whole number from 0 to {maximum}.')

    def test_country_rule_undo_describes_restoration(self):
        pack = self.pack('country_courses')
        pack.confirmation = lambda value, company: [dict(code='rules', message='Adding rules assigns nobody.')]
        undo = pack.undo_confirmation(dict(value={}), self.company)
        self.assertEqual(undo[0]['code'], 'rules')
        self.assertIn('Undo restores', undo[0]['message'])
        self.assertNotIn('Adding rules', undo[0]['message'])

    def test_unavailable_policy_keeps_readable_answers(self):
        policy = self.pack('policy_questions')
        policy.available = lambda: False
        self.assertEqual(policy.later(self.company)['status'], 'Not available here')
        lines = policy.client_partial_lines(dict(on=True, person_day=4, company_day=40))
        self.assertEqual(lines, [('Let staff ask about policies', 'Yes'),
                                 ('Questions per person each day', '4'),
                                 ('Questions per company each day', '40')])

    def test_limits(self):
        policy = self.pack('policy_questions')
        self.assertEqual(policy.clean(dict(on='no')), dict(on=False))
        self.assertEqual(len(policy.steps(dict(on=False))), 1)
        for n, total in ((1, 0), (1001, 2000), (1, 100001), (True, 5), (2.5, 4)):
            with self.assertRaises(ValueError):
                policy.clean(dict(on=True, person_day=n, company_day=total))
        self.assertEqual(policy.clean(dict(on='yes', person_day='0', company_day='0'))['person_day'], 0)
        agency = self.pack('agency_wait')
        for n in (0, 37, -1, 2.5, True):
            with self.assertRaises(ValueError):
                agency.clean(dict(months=n))
        self.assertEqual(agency.clean(dict(months='36')), dict(months=36))

    def test_scores_and_dates(self):
        score = self.pack('review_scores')
        score.forms = lambda company: [SimpleNamespace(cycle_id=SimpleNamespace(id=7, name='Example'))]
        raw = dict(cycle=7, share_goals=55, share_questions=20, share_skills=25)
        self.assertEqual(score.clean(raw)['cycle'], '7')
        for change in (dict(cycle=9), dict(share_goals=56), dict(share_goals=55.0), dict(skills=[])):
            with self.assertRaises(ValueError):
                score.clean(dict(raw, **change))
        for day in ('2029-02-29', '20290131', False):
            with self.assertRaises(ValueError):
                self.ns['_day'](day)

    def test_dormant_switches_and_old_limits(self):
        pack = self.pack('payai_actions')
        company = SimpleNamespace(payai_tier_decide=True, name='Example')
        pack.current = lambda company: dict(look=False, prepare=True)
        self.assertIn('already allowed to decide', pack.issue(company, dict(look=True, prepare=False)))
        self.assertFalse(pack.restore_issue(company, dict(look=False, prepare=True)))
        before = dict(look=True, prepare=False)
        self.assertFalse(pack.restore_issue(company, before))
        ticks = pack.undo_confirmation(dict(value=before), company)
        self.assertEqual([t['code'] for t in ticks], ['action', 'decide_again'])
        self.assertEqual(ticks[-1]['message'], 'Undo restores the previous setting. PayAI will be able to decide again.')
        pack.env = SimpleNamespace(company=company)
        pack.confirmations = ('action',)
        with self.assertRaisesRegex(ValueError, 'PayAI will be able to decide again'):
            pack._check_confirmations(before)
        pack.confirmations = ('action', 'decide_again')
        pack._check_confirmations(before)
        company.payai_tier_decide = False
        self.assertEqual([t['code'] for t in pack.undo_confirmation(dict(value=before), company)], ['action'])
        rules = self.pack('interview_rules')
        rules.current = lambda company: dict(note_sharing=False)
        self.assertEqual([t['code'] for t in rules.effects(dict(note_sharing=True, line_managers_move=False),
                                                          self.company)], ['notes'])
        policy = self.pack('policy_questions')
        before = dict(on=True, person_day=30, company_day=10)
        with self.assertRaises(ValueError):
            policy.clean(before)
        writes = []
        policy.write_values = writes.append
        policy.current = lambda company, scope: writes[-1]
        policy.confirmations = ('policy',)
        policy.restore_snapshot(self.company, {}, [], dict(value=before, hidden={}))
        self.assertEqual(writes, [before])

    def test_matching_joining_tasks_reserves_existing_ids(self):
        pack = self.pack('joining_list')
        pack.from_answer = lambda value: dict(value, rows=[dict(r) for r in value['rows']])
        pack.templates = lambda company, lang: [
            SimpleNamespace(id=i, active=i != 2, kind='todo', title='Gửi thư') for i in (1, 2, 3)]
        value = dict(lang='vi_VN', rows=[dict(id=i, kind='todo', title='Gửi thư') for i in (False, 1, False)])
        resolved = pack.review_payload(self.company, value)
        self.assertEqual([r['id'] for r in resolved['rows']], [3, 1, False])
        self.assertFalse(value['rows'][0]['id'])

    def test_recruiter_optional_fields(self):
        pack = self.pack('hiring_people')
        pack.from_answer = lambda value: dict(rows=[dict(value)])
        old = dict(lead=12, standin=15, start='2031-03-01', end='2031-03-12')
        pack.current = lambda company, payload: dict(rows=[old])
        blank = dict(lead=False, standin=False, start='', end='')
        self.assertFalse(pack._incomplete_cover(blank))
        self.assertFalse(pack._incomplete_cover(old))
        replacement = dict(blank, standin=18, start='remove', end='remove')
        self.assertFalse(pack._incomplete_cover(replacement))
        self.assertEqual(pack.review_payload(self.company, replacement)['rows'],
                         [dict(old, standin=18, start='', end='')])
        pack.link = lambda: {}
        for key in ('standin', 'start', 'end'):
            for partial in (dict(blank, **{key: old[key]}), dict(old, **{key: blank[key]})):
                self.assertTrue(pack._incomplete_cover(partial))
                self.assertEqual(pack.invalid_review(self.company, dict(rows=[partial]))['reason'],
                                 "Give both of the talent lead's away dates and the stand-in.")
        self.assertEqual(pack.review_payload(self.company, blank)['rows'], [old])
        remove = dict.fromkeys(blank, 'remove')
        self.assertEqual(pack.review_payload(self.company, remove)['rows'], [blank])

    def test_refusals(self):
        for result in (False, dict(ok=False, msg='private_detail'), dict(error='private_detail')):
            with self.assertRaises(ValueError) as error:
                self.ns['_check'](result)
            self.assertNotIn('_', str(error.exception))


if __name__ == '__main__':
    unittest.main()
