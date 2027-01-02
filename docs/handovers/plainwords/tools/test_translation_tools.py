#!/usr/bin/env python3
"""PLAINWORDS P2b T6 — export_for_translation.py / apply_translation.py.

    python3 docs/handovers/plainwords/tools/test_translation_tools.py

Works on a throwaway copy of the authoring source and one manifest (never on
the repo's own files): export → translate → apply → export again, and the
refusals (stale English, unknown id, chrome, empty Vietnamese). Then, read-only
on the real repo, that today's rewritten lines are listed against origin/19.1.
Exit status 1 on any failure.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import export_for_translation as ex                                   # noqa: E402
import apply_translation as ap                                        # noqa: E402

REPO = ex.REPO
FAILED = []


def case(label, ok, detail=''):
    print('  %s %s%s' % ('ok  ' if ok else 'FAIL', label, (' — %s' % detail) if (detail and not ok) else ''))
    if not ok:
        FAILED.append(label)


def sandbox():
    tmp = tempfile.mkdtemp(prefix='pw-t6-')
    author = os.path.join(tmp, ex.AUTHOR_REL)
    os.makedirs(os.path.join(author, 'tools'))
    for name in ex.SOURCES:
        shutil.copy(os.path.join(REPO, ex.AUTHOR_REL, name), os.path.join(author, name))
    shutil.copy(os.path.join(REPO, ex.DUMPER_REL), os.path.join(author, 'tools', 'dump_content.js'))
    os.makedirs(os.path.join(tmp, 'pb_payruns'))
    for name in ('__manifest__.py', 'learn_manifest.py'):
        shutil.copy(os.path.join(REPO, 'pb_payruns', name), os.path.join(tmp, 'pb_payruns', name))
    return tmp


tmp = sandbox()
try:
    print('T6 export')
    rows = ex.collect(repo=tmp, base_ref=None)
    ids = {r['id']: r for r in rows}
    eg_id = 'data:lessons.L2.steps[0].eg'
    case('an English-only Example is listed (no Vietnamese)', ids.get(eg_id, {}).get('reason') == 'no_vi')
    case('… with its English and an empty old_vi', ids[eg_id]['en'].startswith('The sentence says')
         and ids[eg_id]['old_vi'] == '')
    case('every row has id, where, en, old_vi', all(set(r) >= {'id', 'where', 'en', 'old_vi'} for r in rows))
    case('nothing with Vietnamese is listed without a base', all(r['reason'] == 'no_vi' for r in rows))
    units = ex.data_units(ex.dump_author(os.path.join(tmp, ex.AUTHOR_REL)))
    man = ex.manifest_units(tmp)
    look_id = 'data:lessons.L2.steps[0].look'
    net_id = 'manifest:pb_payruns:payruns.fields[net].plain'
    qa_eg = [k for k in units if k.startswith('data:qa[') and units[k][1] == ''
             and 'Ms Hà has it now' in units[k][0]]
    case('the ids name real places', look_id in units and net_id in man and len(qa_eg) == 1)

    print('T6 apply (round trip)')
    long_vi = ('Một đợt lương là công việc trả lương cho một nhóm nhân viên trong một tháng. ' * 3).strip()
    todo = [
        {'id': eg_id, 'vi': 'VI ví dụ "một" đợt.', 'en': units[eg_id][0]},
        {'id': look_id, 'vi': 'VI nhìn vào ô Tháng này.'},             # en from the export file
        {'id': qa_eg[0], 'vi': 'VI ví dụ câu trả lời.', 'en': units[qa_eg[0]][0]},
        {'id': net_id, 'vi': long_vi, 'en': man[net_id][0]},
    ]
    exported = {look_id: {'en': units[look_id][0]}}
    applied, refused = ap.apply_rows(todo, repo=tmp, exported=exported)
    case('four rows applied, none refused', len(applied) == 4 and not refused, refused)
    units2 = ex.data_units(ex.dump_author(os.path.join(tmp, ex.AUTHOR_REL)))   # node still parses it
    man2 = ex.manifest_units(tmp)                                               # python still imports it
    case('the Example now carries its Vietnamese (B("en") → B("en", "vi"))',
         units2[eg_id] == (units[eg_id][0], 'VI ví dụ "một" đợt.'))
    case('a rewritten line\'s stale Vietnamese is replaced', units2[look_id][1] == 'VI nhìn vào ô Tháng này.')
    case('an answer Example block too', units2[qa_eg[0]][1] == 'VI ví dụ câu trả lời.')
    case('a manifest dict\'s vi is replaced (long text wrapped, same words)',
         man2[net_id] == (man[net_id][0], long_vi))
    case('nothing else moved',
         {k: v for k, v in units2.items() if k not in (eg_id, look_id, qa_eg[0])}
         == {k: v for k, v in units.items() if k not in (eg_id, look_id, qa_eg[0])})
    again = {r['id'] for r in ex.collect(repo=tmp, base_ref=None)}
    case('export again: the translated rows are gone', eg_id not in again and qa_eg[0] not in again)
    applied, refused = ap.apply_rows([{'id': eg_id, 'vi': 'VI lần hai.', 'en': units[eg_id][0]}], repo=tmp)
    case('applying again replaces, never duplicates',
         applied and ex.data_units(ex.dump_author(os.path.join(tmp, ex.AUTHOR_REL)))[eg_id][1] == 'VI lần hai.')

    print('T6 the record of what is translated')
    rows_file = os.path.join(tmp, 'rows.json')
    net_en = ex.manifest_units(tmp)[net_id][0]
    with open(rows_file, 'w', encoding='utf-8') as fh:
        json.dump([{'id': net_id, 'vi': 'Bản dịch đã ghi sổ.', 'en': net_en}], fh, ensure_ascii=False)
    code = ap.main([rows_file, '--repo', tmp, '--from', os.path.join(tmp, 'none.json')])
    done = ex.load_done(tmp)
    case('the command records the row in translated.json with its English', code == 0
         and done.get(net_id) == ex.en_key(net_en), done)
    case('a dry run records nothing',
         ap.main([rows_file, '--repo', tmp, '--from', os.path.join(tmp, 'none.json'), '--dry-run']) == 0
         and ex.load_done(tmp) == done)

    sample = "pair = {'en': 'Lan’s pay', 'vi': 'Lương của Lan'}; count = 2"
    edit, = ap.plan_manifest('sample.py', sample, 'Lan’s pay', 'Tiền lương của Lan')
    _, start, end, replacement = edit
    case('curly apostrophe and accents preserve surrounding Python',
         sample[:start] + replacement + sample[end:] ==
         """pair = {'en': 'Lan’s pay', 'vi': "Tiền lương của Lan"}; count = 2""")

    print('T6 refusals')
    stale = {'id': look_id, 'vi': 'VI cũ.', 'en': 'Look at the card at the top. (an older English)'}
    applied, refused = ap.apply_rows([stale], repo=tmp)
    case('a row whose English no longer matches is refused as stale',
         not applied and refused and 'stale' in refused[0][1])
    applied, refused = ap.apply_rows([{'id': 'data:lessons.LZ.steps[0].look', 'vi': 'x', 'en': 'x'},
                                      {'id': eg_id, 'vi': '  ', 'en': units[eg_id][0]},
                                      {'id': 'chrome:fhExample', 'vi': 'Ví dụ', 'en': 'Example'}], repo=tmp)
    why = dict(refused)
    case('unknown id, empty Vietnamese and chrome are refused',
         not applied and 'unknown' in why.get('data:lessons.LZ.steps[0].look', '')
         and 'no Vietnamese' in why.get(eg_id, '') and 'by hand' in why.get('chrome:fhExample', ''), refused)
    before = open(os.path.join(tmp, ex.AUTHOR_REL, 'data.js'), encoding='utf-8').read()
    ap.apply_rows([{'id': look_id, 'vi': 'VI chạy thử.', 'en': units[look_id][0]}], repo=tmp, dry_run=True)
    case('--dry-run writes nothing',
         open(os.path.join(tmp, ex.AUTHOR_REL, 'data.js'), encoding='utf-8').read() == before)
finally:
    shutil.rmtree(tmp, ignore_errors=True)

print('T6 the real repo (read-only), against the pinned base')
has_base = subprocess.run(['git', '-C', REPO, 'rev-parse', '--verify', '-q', ex.BASE + '^{commit}'],
                          capture_output=True).returncode == 0
if has_base:
    real = {r['id']: r for r in ex.collect(REPO, scope='data', done={})}
    row = real.get('data:lessons.L2.steps[0].look')
    case('a rewritten L2 line is listed as en_changed, with its old Vietnamese',
         row and row['reason'] == 'en_changed' and bool(row['old_vi']))
    case('the pinned base is not origin/19.1 (merged rewrites must still be listed)', len(real) > 100)
    # Recorded as translated for exactly this English: not listed again.
    done = {'data:lessons.L2.steps[0].look': ex.en_key(row['en'])} if row else {}
    again = {r['id'] for r in ex.collect(REPO, scope='data', done=done)}
    case('a row recorded in translated.json is not listed again',
         'data:lessons.L2.steps[0].look' not in again and len(again) == len(real) - 1)
    stale = {'data:lessons.L2.steps[0].look': ex.en_key('some earlier English')}
    again = {r['id'] for r in ex.collect(REPO, scope='data', done=stale)}
    case('… but it is listed again when its English changed after the translation',
         'data:lessons.L2.steps[0].look' in again)
else:
    print('  SKIP the pinned base commit is not in this clone (fetch full history)')

print('%d failed' % len(FAILED))
sys.exit(1 if FAILED else 0)
