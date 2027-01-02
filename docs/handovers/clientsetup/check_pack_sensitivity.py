"""Check the shipped pack declarations and exercise the mode matrix offline."""
import ast
from collections import Counter, defaultdict
from pathlib import Path
from runpy import run_path
from types import SimpleNamespace
from xml.etree import ElementTree

import polib

HERE = Path(__file__).resolve().parent
MODULE = HERE.parents[2] / 'pb_client_setup'


def catalogue():
    classes = {}
    for path in (MODULE / 'models').glob('*.py'):
        if path.name == 'setting_adapters.py':  # Older adapters include a different WorkforceMenu.
            continue
        for cls in ast.parse(path.read_text()).body:
            if not isinstance(cls, ast.ClassDef):
                continue
            attrs = {key.id: node.value.value for node in cls.body if isinstance(node, ast.Assign)
                     and isinstance(node.value, ast.Constant) for key in node.targets if isinstance(key, ast.Name)}
            classes[cls.name] = (attrs, [ast.unparse(base) for base in cls.bases])

    def ancestry(cls):
        if cls in classes:
            yield cls
            for base in classes[cls][1]:
                yield from ancestry(base)

    assert classes['Pack'][0]['sensitivity'] == 'team'
    packs = {}
    for cls, (attrs, _) in classes.items():
        key = attrs.get('adapter_key', attrs.get('name'))
        chain = list(ancestry(cls))
        if not key or 'Pack' not in chain:
            continue
        assert key not in packs, key
        sensitivity = attrs.get('sensitivity')
        assert sensitivity in ('team', 'everyday', 'pay', 'approvals', 'access'), (key, 'declare sensitivity')
        own = any(classes[parent][0].get('own_rights') for parent in chain)
        shared = any(classes[parent][0].get('shared') for parent in chain)
        private = any(classes[parent][0].get('private_current') for parent in chain)
        packs[key] = (attrs['name'], sensitivity, own, shared, private)
    questions = defaultdict(list)
    for path in (MODULE / 'data').glob('*questions.xml'):
        for record in ElementTree.parse(path).iterfind(".//record[@model='pb.cs.question']"):
            row = {f.get('name'): f.text or f.get('eval') or f.get('ref') for f in record}
            if (row.get('hidden_from_client') == 'True' or row.get('active') == 'False'
                    or row.get('retired_into') not in (None, 'False')):
                continue
            key = row.get('adapter_key')
            if key in packs:
                questions[key].append(row['bank_key'])
    return packs, questions


def check():
    packs, questions = catalogue()
    table = {}
    for line in (HERE / 'SELFSERVE_S2_SENSITIVITY_TABLE.md').read_text().splitlines():
        if line.startswith('| `'):
            key, keys, value, door, reason = [s.strip() for s in line.strip('|').split('|')]
            key = key.strip('`')
            assert reason and key not in table and keys == ', '.join(sorted(questions[key])), key
            _, _, _, shared, private = packs[key]
            expected = 'team' if private or value == 'team' else 'one company' if shared else value
            assert door == expected, (key, door, expected)
            table[key] = value
    assert table == {key: value for key, (_, value, _, _, _) in packs.items()}

    # Run the actual policy method without importing database services.
    tree = ast.parse((MODULE / 'models/client_apply.py').read_text())
    tree.body = [next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == '_allows_application')]
    ns = {'Pack': type('Pack', (), {}), 'permitted': run_path(str(MODULE / 'apply_policy.py'))['permitted']}
    exec(compile(tree, 'client_apply.py', 'exec'), ns)
    assert {key for key, mode in table.items() if mode == 'team'} == {
        'site_brand', 'clock_handling', 'interview_rules', 'sheet_details',
        'hours_for_pay', 'other_name_account', 'pay_change_alert'}
    assert table['approval_path'] == 'approvals' and table['work_weeks'] == 'everyday'
    assert all(table[key] == 'pay' for key in ('shifts', 'days_off', 'review_scores'))
    assert table['review_date'] == 'access' and table['leave_past_dates'] == 'everyday'
    assert packs['people_scope'][3:] == (True, True)
    reserved = {'AP-50', 'AP-56', 'AP-57', 'AR-03', 'AR-04'}
    visible = set().union(*questions.values())
    assert reserved - visible == {'AP-57'}  # The workspace question is hidden.
    for mode in ('team', 'everyday', 'all'):
        sample = type('Approval', (), dict(name='approval_route', sensitivity='approvals', private_current=False))()
        assert not ns['permitted'](mode, 'AP-57', sample)
    for key, (name, sensitivity, own, shared, private) in packs.items():
        pack = type(name, (ns['Pack'],), dict(name=name, sensitivity=sensitivity, own_rights=own, shared=shared,
                                                    private_current=private))()
        for bank_key in questions[key]:
            for mode, allowed in [('team', ()), ('everyday', ('everyday',)),
                                  ('all', ('everyday', 'pay', 'approvals', 'access'))]:
                for peers in (False, True):
                    companies = SimpleNamespace(sudo=lambda: companies, with_context=lambda **kw: companies,
                                                search_count=lambda domain, limit: int(peers))
                    plan = SimpleNamespace(apply_mode=mode, _client_apply_on=lambda: True, env={'res.company': companies},
                                           company_id=SimpleNamespace(id=1))
                    assert ns['_allows_application'](plan, SimpleNamespace(bank_key=bank_key), pack) == (
                        sensitivity in allowed and not private and key != 'self_service_time'
                        and bank_key not in reserved and not (shared and peers)), (key, mode, peers)
                pack.private_current = True
                assert not ns['_allows_application'](plan, SimpleNamespace(bank_key=bank_key), pack)
                pack.private_current = private
    route = type('Route', (ns['Pack'],), dict(name='approval_route', sensitivity='approvals',
                                            private_current=False, shared=False))()
    plan = SimpleNamespace(apply_mode='all', _client_apply_on=lambda: True)
    for process in ('roles', 'support', 'tenant', 'hiring_cover', 'expense'):
        question = SimpleNamespace(bank_key='EX', process_key=process)
        assert ns['_allows_application'](plan, question, route) == (process == 'expense')
    # Attribution must never become an extra public parameter or guard.
    for source, method in [('packs', 'apply'), ('review', 'change_review'), ('plan', 'change_plan'),
                           ('client_apply', 'use_answer')]:
        tree = ast.parse((MODULE / 'models' / (source + '.py')).read_text())
        public = next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == method)
        assert not any(a.arg in ('pressed_by', 'client_grant') for a in ast.walk(public) if isinstance(a, ast.arg))
    assert '_CLIENT_APPLY' not in (MODULE / 'models/packs.py').read_text()
    assert len(packs) == 71 and sum(map(len, questions.values())) == 130
    for lang in ('vi_VN', 'id_ID'):
        po = polib.pofile(str(MODULE / 'i18n' / (lang + '.po')), check_for_duplicates=True)
        source = 'models/client_apply.py'
        tree = ast.parse((MODULE / source).read_text())
        messages = [node.args[0].value for node in ast.walk(tree)
                    if isinstance(node, ast.Call) and getattr(node.func, 'attr', None) == '_']
        resets = ['This person needs to sign in and choose their own password first.',
                  'The account was archived.', 'The company changed.', 'The site went live.',
                  'Your sign-in details changed. Ask the Payobook team to switch this on again.',
                  'The person who gave permission can no longer manage this site.',
                  'Our team now fills in the answers.', 'The chosen administrator gave up permission.',
                  'This person became a full administrator.', 'The Payobook team stopped this permission.',
                  'This person no longer qualifies as a Client Set-up Manager.',
                  'Five incorrect passwords. Ask the Payobook team to switch this on again.']
        for ref, texts in [('code:addons/pb_client_setup/' + source, messages),
                           ('code:addons/pb_client_setup/models/plan.py', resets),
                           ('code:addons/pb_client_setup/models/review.py', ['Payobook team']),
                           ('code:addons/pb_client_setup/static/src/plan.xml', ['Save choice', 'Stop this',
                            'Managers must choose their own password before you can select them.',
                            'No one qualifies yet. Choose an active Client Set-up Manager in this company who has signed in and chosen their own password. Full administrators cannot be chosen.']),
                           ('code:addons/pb_client_setup/static/src/review.xml',
                            ['Use this on our site', 'Check answer', 'Your password', 'Send back',
                             'The Payobook team will do this one', 'There are no answers to check yet.']),
                           ('code:addons/pb_client_setup/static/src/review.js', ['%s of %s questions are in use'])]:
            for text in texts:
                entry = po.find(text)
                assert entry and entry.translated() and ref in dict(entry.occurrences), (lang, ref, text)
    effective = Counter('team' if packs[key][4] or key == 'self_service_time' or bank_key in reserved
                        else table[key] for key, keys in questions.items() for bank_key in keys)
    print(len(packs), 'packs,', sum(map(len, questions.values())), 'visible questions in three modes.')
    print('Declared', Counter(table.values()), 'Questions on a single-company site', effective)


if __name__ == '__main__':
    check()
