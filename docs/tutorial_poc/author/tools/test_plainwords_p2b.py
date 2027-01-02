#!/usr/bin/env python3
"""PLAINWORDS P2b — the Example (`eg`) in the content pipeline, and field
steps that speak the field's plain words.

    python3 docs/tutorial_poc/author/tools/test_plainwords_p2b.py

  T1  `eg` may ship English only (B("…")): accepted on a step, in a country
      variant and as an answer block; refused with empty English; refused
      anywhere that is not an Example; the language gate still wants `vi` for
      every other key; the shipped Example keeps `vi: ""` (never counted as
      untranslated); its English is still measured by the language gate.
  T2  a field step with `plain`: "It means" = the FIRST PARAGRAPH of plain
      (not its first sentence), the Example = the field's `example`; a field
      without `plain` keeps the old line; an authored `means` or `eg` on a
      field step is refused.
  T4  lesson L2, L1 and the answers whoapproves / stuckwaiting carry the new
      text (spot pins on distinctive sentences) and still keep their old
      Vietnamese; `--check` is clean.

Pure functions of the authoring tree and the manifest export: no odoo-bin.
Exit status 1 on any failure.
"""
import copy
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import gen_learn_data as gen                                      # noqa: E402
import export_manifests                                           # noqa: E402
import jargon                                                     # noqa: E402

FAILED = []
P = lambda en, vi=None: {'en': en, 'vi': vi or ('VI ' + en)}      # noqa: E731
E = lambda en: {'en': en}                                         # B("…") as dumped


def case(label, ok):
    print('  %s %s' % ('ok  ' if ok else 'FAIL', label))
    if not ok:
        FAILED.append(label)


REAL = gen.dump()

# ------------------------------------------------------------------- T1
print('T1 an Example may be English only, and only an Example')
probe = {'lessons': {'LX': {'title': P('Probe.'), 'steps': [
    {'look': P('Look.'), 'means': P('Means.'), 'affects': P('Affects.'),
     'eg': E('An is paid 10,000,000 ₫.'),
     'variants': {'generic': {'eg': E('A generic example.')}}},
]}}, 'qa': [{'id': 'x', 'label': P('Probe?'), 'blocks': [{'k': 'p', 'v': P('Text.')},
                                   {'k': 'eg', 'v': E('Answer example.')}]}],
    'scenarios': []}
case('English-only eg on a step, a variant and an answer block passes',
     gen.english_only_problems(probe) == [])
bad = copy.deepcopy(probe)
bad['lessons']['LX']['steps'][0]['means'] = E('English only means.')
case('English-only means is refused (the gate still wants vi elsewhere)',
     any('.means' in p and 'English only' in p for p in gen.english_only_problems(bad)))
bad = copy.deepcopy(probe)
bad['qa'][0]['blocks'][0]['v'] = E('English only paragraph.')
case('English-only answer paragraph is refused',
     any('blocks[0].v' in p for p in gen.english_only_problems(bad)))
bad = copy.deepcopy(probe)
bad['lessons']['LX']['steps'][0]['eg'] = E('')
case('an Example with empty English is refused',
     any('needs its English' in p for p in gen.english_only_problems(bad)))
bad = copy.deepcopy(probe)
bad['qa'][0]['blocks'][1]['v'] = E('   ')
case('an answer Example with blank English is refused',
     any('needs its English' in p for p in gen.english_only_problems(bad)))
case('the shipped authoring source has no English-only problem',
     gen.english_only_problems(REAL) == [])

bi = gen.Bi()
node = gen._lines_node(bi, 'probe', probe['lessons']['LX']['steps'][0])
case('the step ships eg as {en, vi: ""}', node.get('eg') == {'en': 'An is paid 10,000,000 ₫.', 'vi': ''})
case('… and the variant eg too',
     node.get('variants', {}).get('generic', {}).get('eg') == {'en': 'A generic example.', 'vi': ''})
case('… and neither counts as untranslated', bi.untranslated == [])
bi2 = gen.Bi()
gen._lines_node(bi2, 'probe', {'look': P('Look.'), 'means': {'en': 'No vi.', 'vi': ''},
                               'affects': P('A.')})
case('a means with no Vietnamese is still untranslated (language gate)',
     [w for w, _en in bi2.untranslated] == ['probe means'])
case('an Example written with both languages keeps its Vietnamese',
     gen.Bi().eg('w', P('Both.', 'Cả hai.')) == {'en': 'Both.', 'vi': 'Cả hai.'})
case('no Example ⇒ no eg key', 'eg' not in gen._lines_node(gen.Bi(), 'p', {'look': P('L.')}))

rows = jargon.leaves(dict(probe, i18n={'en': {}, 'vi': {}}, glossary={}, stations={},
                         morphs={}, missions=[], missionSteps={}, screenCtx={}, columns={}))
wheres = {w for _s, w, _en, _vi in rows}
case('the language gate measures an English-only Example (step, variant, answer)',
     {'LX.s0.eg', 'LX.s0.generic.eg', 'x.b1'} <= wheres)
long_probe = copy.deepcopy(probe)
long_probe['lessons']['LX']['steps'][0]['eg'] = E(' '.join(['word'] * 30) + '.')
fails, _w, _r, _s = jargon.lint(dict(REAL, lessons=long_probe['lessons']))
case('a 30-word authored Example fails the length rule',
     any('LX.s0.eg' in f for f in fails))

# ------------------------------------------------------------------- T2
print('T2 a field step speaks the field\'s plain words')
MAN = export_manifests.export()
stage = MAN['payruns']['fields']['stage']
data = {'lessons': {'LX': {'steps': [
    {'field': 'payruns.stage', 'look': P('Look at the columns.')},
    {'field': 'payruns.net', 'look': P('Look.'), 'eg': E('Authored example.')},
    {'field': 'payruns.net', 'look': P('Look.'), 'means': P('Authored.')},
]}}, 'scenarios': []}
problems = gen.fill_field_steps(data, MAN)
st = data['lessons']['LX']['steps'][0]
para = stage['plain']['en'].split('\n\n')[0]
case('means = the first PARAGRAPH of plain (EN)', st['means']['en'] == ' '.join(para.split()))
case('… which is longer than its first sentence',
     len(st['means']['en']) > len(gen._first(stage['plain']['en'])))
case('… and the Vietnamese is the first paragraph of plain.vi',
     st['means']['vi'] == ' '.join(stage['plain']['vi'].split('\n\n')[0].split()))
case('eg = the field\'s example, both languages',
     st.get('eg') == {'en': ' '.join(stage['example']['en'].split()),
                      'vi': ' '.join(stage['example']['vi'].split())})
case('affects is unchanged (what changing it does)', st['affects'] == stage['if_changed'])
case('an authored eg on a field step is refused',
     any('step 1' in p and "'eg'" in p for p in problems))
case('an authored means on a field step is still refused',
     any('step 2' in p and "'means'" in p for p in problems))
# A field with no plain words keeps the old line.
man2 = copy.deepcopy(MAN)
man2['payruns']['fields']['stage']['plain'] = None
man2['payruns']['fields']['stage']['example'] = None
d2 = {'lessons': {'LX': {'steps': [{'field': 'payruns.stage', 'look': P('Look.')}]}}, 'scenarios': []}
gen.fill_field_steps(d2, man2)
s2 = d2['lessons']['LX']['steps'][0]
case('a field without plain: means = first sentence of how (as before), no eg',
     s2['means']['en'] == gen._first(stage['how']['en']) and 'eg' not in s2)
case('first_paragraph folds whitespace and skips blank lead lines',
     gen.first_paragraph('\n\n  One  two.\nthree.\n\nNext.') == 'One two. three.')

# ------------------------------------------------------------------- T4
print('T4 the rewritten lessons and answers')
gen.fill_field_steps(REAL, MAN)
L2 = REAL['lessons']['L2']
L1 = REAL['lessons']['L1']
QA = {q['id']: q for q in REAL['qa']}


def en(v):
    return (v or {}).get('en') or ''


case('L2 step 1 is tone B ("how this month\'s payroll is going")',
     "how this month's payroll is going" in en(L2['steps'][0]['look']))
case('… with the approved example, quoting the screen\'s own words',
     '"1 is waiting for a sign-off"' in en(L2['steps'][0]['eg']))
case('L2 step 2 says the columns are not months', 'They are not.' in en(L2['steps'][1]['look']))
case('L2 step 2 (a field step) shows the field\'s plain paragraph and example',
     en(L2['steps'][1]['means']).startswith('A pay run is the job of paying') and en(L2['steps'][1].get('eg')))
case('L2 step 4: Sent back, with the approved example',
     'Overtime for the warehouse team is missing' in en(L2['steps'][3]['eg']))
case('L2 step 7: Reject "throw this pay run away"',
     'throw this pay run away' in en(L2['steps'][6]['look']))
case('L2 every step has an Example', all(en(s.get('eg')) for s in L2['steps']))
case('L2 rewritten lines keep their old Vietnamese',
     L2['steps'][0]['look']['vi'].startswith('Thẻ Tháng này'))
case('L2 quiz is rewritten', 'Payday is {{payDay}}' in en(L2['quiz']['question']))
case('L1 step 5 points at the pay data box every database shows',
     L1['steps'][4]['anchor'] == 'pw-paydata'
     and 'Compute now. Choose what to keep afterwards.' in en(L1['steps'][4]['means']))
case('L1 every step has an Example', all(en(s.get('eg')) for s in L1['steps']))
wa = QA['whoapproves']['blocks']
case('whoapproves: tone B paragraph + an eg block after it',
     en(wa[0]['v']).startswith('Before staff can be paid, someone in your company must look at the pay run')
     and wa[1]['k'] == 'eg' and 'Ms Hà has it now' in en(wa[1]['v']))
sw = QA['stuckwaiting']['blocks']
case('stuckwaiting: tone B paragraph + an eg block after it',
     en(sw[0]['v']).startswith('Waiting does not mean something is broken')
     and sw[1]['k'] == 'eg' and "Lan's deputy" in en(sw[1]['v']))
case('stuckwaiting: the warn names "With nobody yet"', 'With nobody yet' in en(sw[3]['v']))
case('showMe anchors untouched',
     QA['whoapproves']['showMe'] == ['pk-route', 'ai-route']
     and QA['stuckwaiting']['showMe'] == ['pk-route', 'ai-move'])
case('every answer an Example was written for keeps its old Vietnamese on the paragraphs',
     QA['whoapproves']['blocks'][0]['v']['vi'].startswith('Những người mà công ty bạn'))
check = subprocess.run([sys.executable, os.path.join(HERE, 'gen_learn_data.py'), '--check'],
                       capture_output=True, text=True)
case('gen_learn_data.py --check is clean', check.returncode == 0)

print('%d failed' % len(FAILED))
sys.exit(1 if FAILED else 0)
