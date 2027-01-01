"""Check the decisions, pack declarations and translated editor inputs without a site."""
import ast
from collections import Counter
from pathlib import Path
import re
from xml.etree import ElementTree

import polib

from check_setup_packs import SetupPacks

HERE = Path(__file__).resolve().parent
MODULE = HERE.parents[2] / 'pb_client_setup'


def pack_sources():
    result = {}
    for path in (MODULE / 'models').glob('*.py'):
        for cls in ast.parse(path.read_text()).body:
            if not isinstance(cls, ast.ClassDef):
                continue
            attrs = {key.id: item.value.value for item in cls.body if isinstance(item, ast.Assign)
                     and isinstance(item.value, ast.Constant) for key in item.targets if isinstance(key, ast.Name)}
            key = attrs.get('adapter_key', attrs.get('name'))
            if not key:
                continue
            if attrs.get('usual') == 'current':
                assert not attrs.get('private_current'), key
                result[key] = 'a'
            elif any(isinstance(node, ast.FunctionDef) and node.name == 'usual_values' for node in cls.body):
                result[key] = 'b'
            else:
                result[key] = None
    return result


def check_declared(sources):
    # The same standalone fixture as check_setup_packs. Use the training
    # screen's actual number limits without importing its database services.
    SetupPacks.setUpClass()
    fixture = SetupPacks()
    training = ast.parse((MODULE.parent / 'pb_training/models/overview_l6.py').read_text())
    settings = next(item.value for item in training.body if isinstance(item, ast.Assign)
                    and getattr(item.targets[0], 'id', None) == 'SETTINGS')
    limits = {key.value: [ast.literal_eval(v) for v in value.elts[2:]]
              for key, value in zip(settings.keys, settings.values) if value.elts[0].value == 'int'}

    def private(*args):
        raise AssertionError('Read a private setting')

    for key, source in sources.items():
        if source != 'b':
            continue
        expected = {
            'self_service_time': dict(pb_ess_portal_clock=True, pb_me_project_time_enabled=True),
            'hours_for_pay': dict(pb_timesheet_payroll=True, pb_timesheet_block_run=False),
            'pay_change_alert': dict(pb_review_change_pct=30),
            'other_name_account': dict(policy='leave_out'),
        }
        if key in expected:
            path = 'time_packs.py' if key in ('self_service_time', 'hours_for_pay') else 'pay_packs.py'
            cls, = [c for c in ast.parse((MODULE / 'models' / path).read_text()).body
                    if isinstance(c, ast.ClassDef) and any(isinstance(a, ast.Assign)
                    and getattr(a.value, 'value', None) == key for a in c.body)]
            method, = [m for m in cls.body if getattr(m, 'name', '') == 'usual_values']
            result, = method.body
            assert isinstance(result, ast.Return) and result.value.func.id == 'dict'
            assert {kw.arg: ast.literal_eval(kw.value) for kw in result.value.keywords} == expected[key]
            continue
        pack = fixture.pack(key)
        pack.current = private
        pack.number = lambda name, label: fixture.ns['_whole'](label, *limits[name])
        value = pack.usual_values(fixture.company)
        assert value and pack.from_answer(pack.clean(value)) == value, key
        assert pack.client_lines(value, fixture.company), key


def check():
    entries = re.findall(r'^\| (\w+-\d+) \| [^|]+ \| (a|b|c|own) \| [^|\n]+ \|$',
                         (HERE / 'SELFSERVE_S2_USUAL_TABLE.md').read_text(), re.M)
    table = dict(entries)
    assert len(entries) == len(table) == 149, 'Expected one decision for each original visible question'
    sources = pack_sources()
    check_declared(sources)
    editor = ast.parse((MODULE / 'models/question_editor.py').read_text())
    choices = next(ast.literal_eval(node.value) for node in editor.body
                   if isinstance(node, ast.Assign) and node.targets[0].id == 'CHOICES')
    languages = {lang: polib.pofile(str(MODULE / 'i18n' / (lang + '.po')), check_for_duplicates=True)
                 for lang in ('vi_VN', 'id_ID')}
    for lang, term in [('vi_VN', 'lựa chọn thường dùng'), ('id_ID', 'pilihan umum')]:
        terms = [e for e in languages[lang] if 'usual choice' in e.msgid.lower()
                   or e.msgid in ('Usual Token', 'Usual By Client')]
        assert len(terms) >= 10
        for entry in terms:
            assert term in entry.msgstr.lower(), (lang, entry.msgid, entry.msgstr)
    for path in (MODULE / 'data').glob('*questions.xml'):
        for record in ElementTree.parse(path).iterfind(".//record[@model='pb.cs.question']"):
            row = {f.get('name'): f.text or f.get('eval') or f.get('ref') for f in record}
            if row.get('hidden_from_client') == 'True' or row.get('retired_into') not in (None, 'False'):
                continue
            key = row['bank_key']
            if key not in table and row['band'] != 'usual':
                continue
            assert key in table, (key, 'missing decision')
            decision = table.pop(key)
            if decision == 'own':
                assert row['band'] == 'own' and row.get('usual_answer') in (None, 'False'), key
                continue
            assert row['band'] == 'usual' and row['shape'] != 'file', key
            adapter = row.get('adapter_key')
            if adapter in sources:
                assert sources[adapter] == decision and not row.get('usual_answer'), (key, adapter, decision)
                continue
            assert decision == 'c' and row.get('usual_answer'), (key, 'missing written answer or pack')
            values = {'en_US': row['usual_answer']}
            ref = 'model:pb.cs.question,usual_answer:pb_client_setup.' + record.get('id')
            for lang, po in languages.items():
                entry = po.find(row['usual_answer'])
                assert entry and (ref, '') in entry.occurrences and 'fuzzy' not in entry.flags, (key, lang)
                values[lang] = entry.msgstr
            for lang, text in values.items():
                assert text.strip(), (key, lang)
                if row['shape'] == 'choice':
                    assert text == values['en_US'] and text in dict(choices.get(key, [('yes', ''), ('no', '')])), (key, lang)
                elif row['shape'] in ('list', 'rules'):
                    width = len(row['answer_hint'].splitlines())
                    assert len(text.splitlines()) == len(values['en_US'].splitlines()), (key, lang)
                    for line in text.splitlines():
                        cells = line.split('|')
                        assert len(cells) == width and all(c.strip() for c in cells), (key, lang, width, line)
                else:
                    assert row['shape'] == 'words', key
    assert not table, ('unmatched decisions', table)
    print('Checked all 149 decisions and three languages.', dict(sorted(Counter(dict(entries).values()).items())))


if __name__ == '__main__':
    check()
