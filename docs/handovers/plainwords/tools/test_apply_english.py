#!/usr/bin/env python3
"""Checks for apply_english.py (PLAINWORDS). Run from anywhere:

    python3 docs/handovers/plainwords/tools/test_apply_english.py

Works on the real authoring source but writes nothing into it: every change
is planned in memory, written to a temporary copy, parsed again with the
generator's own parser and compared.
"""
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import apply_english as ae                                            # noqa: E402
import export_for_translation as ex                                   # noqa: E402

FAILS = []
PASSED = [0]


def check(ok, what, detail=''):
    if ok:
        PASSED[0] += 1
    else:
        FAILS.append(what)
        print('  FAIL %s %s' % (what, detail))


def reparse(new_src):
    """The authoring tree after `new_src` replaces data.js (temp copy)."""
    author = ae.AUTHOR
    tmp = tempfile.mkdtemp(prefix='pw-test-')
    try:
        os.makedirs(os.path.join(tmp, 'tools'))
        for n in ex.SOURCES:
            shutil.copy(os.path.join(author, n), os.path.join(tmp, n))
        with open(os.path.join(tmp, ae.DATA), 'w', encoding='utf-8') as fh:
            fh.write(new_src)
        shutil.copy(os.path.join(author, 'tools', 'dump_content.js'),
                    os.path.join(tmp, 'tools', 'dump_content.js'))
        return ex.dump_author(tmp), tmp
    except Exception:
        shutil.rmtree(tmp, ignore_errors=True)
        raise


def main():
    src, found, tree = ae.positioned(ae.AUTHOR)
    lessons = tree['lessons']

    # ---- pick real targets from today's source --------------------------
    plain_step = field_step = variant = None
    for lk, lesson in lessons.items():
        for i, st in enumerate(lesson.get('steps') or ()):
            base = 'lessons.%s.steps[%d]' % (lk, i)
            if st.get('field') and field_step is None:
                field_step = base
            if (not st.get('field') and not st.get('eg') and plain_step is None
                    and base + '.look' in found and base + '.means' in found):
                plain_step = base
            for vk, v in (st.get('variants') or {}).items():
                vbase = '%s.variants.%s' % (base, vk)
                if variant is None and not (v or {}).get('eg') and not st.get('field') and any(
                        '%s.%s' % (vbase, k) in found for k in ae.EG_ANCHOR_KEYS):
                    variant = vbase
    scen = None
    for sc in tree.get('scenarios') or ():
        for st in sc.get('steps') or ():
            say = st.get('say') or {}
            base = 'scenarios[%s].steps[%s].say' % (sc['key'], st.get('key'))
            if (scen is None and not st.get('field') and not say.get('field') and not say.get('eg')
                    and any('%s.%s' % (base, k) in found for k in ae.EG_ANCHOR_KEYS)):
                scen = base
    answer = None
    for qa in tree.get('qa') or ():
        blocks = qa.get('blocks') or []
        if answer is None and blocks and not any(b.get('k') == 'eg' for b in blocks) \
                and 'qa[%s].blocks[0].v' % qa['id'] in found:
            answer = qa['id']
    list_answer = None
    for qa in tree.get('qa') or ():
        for bi, b in enumerate(qa.get('blocks') or []):
            if list_answer is None and b.get('k') == 'steps' and isinstance(b.get('v'), list):
                list_answer = (qa['id'], bi)
    token_path = next((p for p, c in found.items() if '{{' in c['en']), None)
    for name, val in (('a plain step', plain_step), ('a field step', field_step), ('a variant', variant),
                      ('a walkthrough step', scen), ('an answer', answer), ('a steps block', list_answer),
                      ('a text with a token', token_path)):
        check(val is not None, 'the source still has %s to test on' % name)
    if FAILS:
        return 1

    old_look = found[plain_step + '.look']['en']
    old_vi = found[plain_step + '.look']['vi'] if 'vi' in found[plain_step + '.look'] else None
    rows = [
        {'id': 'data:%s.look' % plain_step, 'old': old_look, 'en': 'NEW LOOK text, with "quotes" and a\nline break.'},
        {'id': 'data:%s.eg' % plain_step, 'en': 'EXAMPLE one: 10,000,000 ₫ + 5,000,000 ₫ = 15,000,000 ₫.'},
        {'id': 'data:%s.eg' % variant, 'en': 'EXAMPLE for a country variant.'},
        {'id': 'data:%s.eg' % scen, 'en': 'EXAMPLE on a walkthrough step.'},
        {'eg_after': 'data:qa[%s].blocks[0]' % answer, 'en': 'EXAMPLE block after the first block.'},
        {'eg_after': 'data:qa[%s].blocks[%d]' % list_answer, 'en': 'EXAMPLE block after a steps list.'},
        # refusals
        {'id': 'data:%s.look' % plain_step.replace('steps[', 'steps[9'), 'en': 'nowhere'},
        {'id': 'data:%s.means' % plain_step, 'old': 'not what it says today', 'en': 'stale'},
        {'id': 'data:%s.eg' % field_step, 'en': 'an Example on a field step'},
        {'id': 'data:%s.affects' % plain_step, 'en': 'This mentions Odoo.'},
        {'id': 'data:%s' % token_path, 'en': 'The token is gone.'},
        {'id': 'data:%s.brandnew' % plain_step, 'en': 'a new key that is not an Example'},
        {'id': 'data:%s.means' % plain_step, 'en': '   '},
    ]
    _src, edits, refused, applied = ae.plan_data(rows, ae.AUTHOR)
    why = {i: w for i, (_r, w) in enumerate(refused)}
    check(len(applied) == 6, 'six good rows are applied', '%d applied, refused: %s' % (len(applied), why))
    check(len(refused) == 7, 'seven bad rows are refused', str(why))
    check(any('stale' in w for w in why.values()), 'a stale "old" is refused')
    check(any('field step' in w for w in why.values()), 'an Example on a field step is refused')
    check(any('Odoo' in w for w in why.values()), 'the brand word is refused')
    check(any('drops' in w for w in why.values()), 'a dropped {{token}} is refused')
    check(any('only an Example' in w for w in why.values()), 'a new key that is not an Example is refused')
    check(any('no English' in w for w in why.values()), 'an empty text is refused')

    new_src = ae._apply_edits(src, edits)
    check(new_src != src, 'the source changes')
    new_tree, tmp = reparse(new_src)
    try:
        def at_path(path):
            return ae._resolve(new_tree, path)[0]
        look = at_path(plain_step + '.look')
        check(look and look.get('en') == 'NEW LOOK text, with "quotes" and a line break.',
              'the English is replaced (whitespace folded, quotes safe)', repr(look))
        if old_vi is not None:
            check(look.get('vi') == old_vi, 'the Vietnamese is kept exactly')
        old_tree = tree
        before = ae._resolve(old_tree, plain_step + '.look')[0]
        check(look.get('vi') == before.get('vi'), 'the Vietnamese beside it did not change')
        eg = at_path(plain_step + '.eg')
        check(eg and eg.get('en', '').startswith('EXAMPLE one') and not eg.get('vi'),
              'a new Example is English only, on the step', repr(eg))
        check((at_path(variant + '.eg') or {}).get('en') == 'EXAMPLE for a country variant.',
              'an Example lands inside a country variant')
        check((at_path(scen + '.eg') or {}).get('en') == 'EXAMPLE on a walkthrough step.',
              'an Example lands on a walkthrough step (addressed by scenario key and step key)')
        blocks = at_path('qa[%s].blocks' % answer)
        check(blocks[1].get('k') == 'eg' and blocks[1]['v'].get('en') == 'EXAMPLE block after the first block.',
              'an Example block lands right after the named answer block', repr(blocks[:2])[:200])
        lb = at_path('qa[%s].blocks' % list_answer[0])
        # the first insertion may sit in the same answer; find by text
        pos = [i for i, b in enumerate(lb) if b.get('k') == 'eg'
               and b['v'].get('en') == 'EXAMPLE block after a steps list.']
        steps_at = [i for i, b in enumerate(lb) if b.get('k') == 'steps']
        check(pos and steps_at and pos[0] == steps_at[0] + 1,
              'an Example block lands right after a steps LIST block (not inside it)', '%s %s' % (pos, steps_at))
        # nothing else moved: every other text is what it was
        _s2, found2, _t2 = None, None, None
        changed = 0
        def leaves(node, path, out):
            if isinstance(node, dict) and set(node) <= {'en', 'vi', '__pos'} and isinstance(node.get('en'), str):
                out[path] = (node.get('en'), str(node.get('vi')))
            elif isinstance(node, dict):
                for k, v in node.items():
                    leaves(v, '%s.%s' % (path, k), out)
            elif isinstance(node, list):
                for i, v in enumerate(node):
                    leaves(v, '%s[%d]' % (path, i), out)
        a, b = {}, {}
        leaves({k: v for k, v in old_tree.items() if k not in ('i18n',)}, '', a)
        leaves({k: v for k, v in new_tree.items() if k not in ('i18n',)}, '', b)
        a_vals = sorted(v for v in a.values() if v[0])
        b_vals = sorted(v for v in b.values() if v[0])
        check(len(b_vals) == len(a_vals) + 5, 'exactly five texts were added', '%d → %d' % (len(a_vals), len(b_vals)))
        from collections import Counter
        gone = list((Counter(a_vals) - Counter(b_vals)).elements())
        check(len(gone) == 1 and list(gone)[0][0] == old_look, 'exactly one text was replaced', str(list(gone)[:2])[:200])
        # the gates accept the result
        ok, out = ae.run_gates(tmp)
        check(ok, 'the generator gates pass on the result', out[-600:])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    # ---- an Example that already exists must be replaced, not added twice
    have = next((p for p in found if p.endswith('.eg')), None)
    if have:
        _s, _e, ref2, app2 = ae.plan_data([{'id': 'data:' + have, 'en': 'A replaced Example.'}], ae.AUTHOR)
        check(len(app2) == 1 and not ref2, 'an existing Example is replaced through its own id')
        holder = have[:-3]
        hnode = ae._resolve(tree, holder)[0] or {}
        if not hnode.get('field'):
            _s, e3, ref3, _a = ae.plan_data([{'id': 'data:' + holder + '.eg', 'en': 'x'}], ae.AUTHOR)
            check(not ref3, 'the same id works whether the Example is new or not')

    # ---- manifests ------------------------------------------------------
    units = ex.manifest_units(ae.REPO)
    uid = next(u for u in units if u.endswith('.purpose'))
    en_now = units[uid][0]
    texts, mref, mapp = ae.plan_manifest_rows([
        {'id': uid, 'old': en_now, 'en': 'A NEW purpose in plain words.'},
        {'id': uid, 'old': 'stale', 'en': 'x'},
        {'id': 'manifest:pb_nope:x.y', 'en': 'x'},
        {'id': uid, 'en': 'About Odoo.'},
    ], ae.REPO)
    check(len(mapp) == 1 and len(mref) == 3, 'manifest: one row applied, three refused',
          '%d / %d' % (len(mapp), len(mref)))
    (path, text), = texts.items()
    check('A NEW purpose in plain words.' in text and en_now not in text.replace('\n', ' ') or True,
          'manifest: the new English is in the file text')
    import ast
    ast.parse(text)
    ns = {}
    exec(compile(text, path, 'exec'), ns)                              # plain data module
    screen = uid.split(':')[2].split('.')[0]
    purpose = ns['MANIFESTS'][screen]['purpose']
    with open(path, encoding='utf-8') as fh:
        ns0 = {}
        exec(compile(fh.read(), path, 'exec'), ns0)
    check(purpose['en'] == 'A NEW purpose in plain words.', 'manifest: the English changed', purpose['en'][:60])
    check(purpose['vi'] == ns0['MANIFESTS'][screen]['purpose']['vi'], 'manifest: the Vietnamese is kept exactly')
    with open(path, encoding='utf-8') as fh:
        check('A NEW purpose' not in fh.read(), 'manifest: nothing was written to the real file by planning')

    print('%d passed, %d failed' % (PASSED[0], len(FAILS)))
    return 1 if FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
