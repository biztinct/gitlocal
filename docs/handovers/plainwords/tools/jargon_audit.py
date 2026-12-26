#!/usr/bin/env python3
"""PLAINWORDS P2c — word-level audit of ALL English help text.

    python3 docs/handovers/plainwords/tools/jargon_audit.py                 # every unit, summary + list
    python3 docs/handovers/plainwords/tools/jargon_audit.py --only data:lessons.L3 --only manifest:pb_import
    python3 docs/handovers/plainwords/tools/jargon_audit.py --spec my.json   # as if the spec were applied
    python3 docs/handovers/plainwords/tools/jargon_audit.py --json out.json

A UNIT is what a person reads in one place: one lesson step (field steps with
the lines the generator writes from the field), a lesson's title + goal, its
quiz, one answer (one role variant), one walkthrough step, one screen's
"what is this / what next" pair, one manifest field (every key of it), one
screen's purpose / before / after lines.

For each unit, every occurrence of a jargon word (TERMS) is listed, with
`explained` = the same unit seems to explain it (an explaining pattern beside
the word, or the term's own plain paraphrase somewhere in the unit). The
heuristic only sorts the list: every line marked `NOT explained` is read by
hand and either fixed or justified in the report. `src` blocks ("Grounded
in") and `match` phrases are not help text and are skipped.
"""
import argparse
import json
import os
import re
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import export_for_translation as ex                                   # noqa: E402
import apply_english as ae                                            # noqa: E402

TERMS = {
    'recompute': r'\bre-?comput\w*',
    'component': r'\bcomponents?\b',
    'scheme': r'\bschemes?\b',
    'statutory': r'\bstatutory\b',
    'deduction': r'\bdeductions?\b',
    'approver': r'\bapprovers?\b',
    'provision': r'\bprovisions?\b',
    'accrual': r'\baccru(al|als|ed|es|ing|e)\b',
    'variance': r'\bvariances?\b',
    'retro': r'\bretro\w*',
    'read-only': r'\bread[- ]only\b',
    'derived': r'\bderived\b',
    'source field': r'\bsource fields?\b',
    'lens': r'\blens(es)?\b',
}
#: The term's own plain paraphrase anywhere in the unit counts as explaining it.
PARAPHRASE = {
    'recompute': r'work(ed|s|ing)? (\w+ ){0,3}out again|comput\w* (\w+ ){0,2}again|calculat\w* (\w+ ){0,2}again',
    'component': r'(one|an?|each) (item|line|part|amount)s? (on|of|in) (a|the|each|every) payslip|pay items?|items? on (a|the) payslip',
    'scheme': r'group of (staff|people|employees)|same (pay )?rules|set of (pay )?rules|groups? of staff',
    'statutory': r'(required|set|asked) by (the )?law|the law (says|asks|requires|sets)|by law',
    'deduction': r'taken (off|out)|takes? (off|out)|comes? off',
    'approver': r'(people|person|someone|anyone|whoever) who (checks?|approves?|says?|must say|decides?)|says? yes',
    'provision': r'set aside|put aside',
    'accrual': r'build(s|ing)? up|built up|set aside|put aside',
    'variance': r'differen(ce|t)',
    'retro': r'(earlier|past|previous|last) (month|period|pay run)|back ?pay|make (it )?good|for a month already paid',
    'read-only': r'cannot (type|change|edit|write)|can\'t (type|change)|only (look|read|see)',
    'derived': r'worked out (from|by)',
    'source field': r'(field|box|value) (it|that it|the system) (is )?read(s)? from',
    'lens': r'\bview\b|way of looking',
}
EXPLAIN_AFTER = r'(\s?\(|, (which|that|meaning|the|a|an|one|for example|such as|i\.e\.)\b| (is|are|means|mean|was) | —|: )'
EXPLAIN_BEFORE = r'(called|named|known as|so-called|means|is the|a|an)\s+["“]?$'


def explained(term, text, m):
    low = text.lower()
    if re.search(PARAPHRASE.get(term, r'(?!x)x'), low):
        return True
    after = low[m.end():m.end() + 16]
    if re.match(EXPLAIN_AFTER, after):
        return True
    before = low[max(0, m.start() - 14):m.start()]
    return bool(re.search(r'(called|named|known as)\s+(an? |the )?["“]?$', before))


def _texts(node, skip_src=True):
    """Every English string under a dumped node (pairs, English-only)."""
    out = []
    if isinstance(node, dict):
        if isinstance(node.get('en'), str) and set(node) <= {'en', 'vi', '__pos'}:
            return [node['en']]
        if skip_src and node.get('k') == 'src':
            return []
        for k, v in node.items():
            if k in ('match', 'showMe', 'anchor', 'screen', 'nav', 'act', 'key', 'id', 'field',
                     'screens', 'places', 'chips', 'icon', 'line', 'modes', 'entry', 'watch',
                     'try', 'practice', 'dynamic', 'moment', 'requires', 'tip_requires', 'a'):
                continue
            out += _texts(v, skip_src)
    elif isinstance(node, list):
        for v in node:
            out += _texts(v, skip_src)
    return out


def data_units(data):
    units = {}
    for lk, lesson in (data.get('lessons') or {}).items():
        units['data:lessons.%s (title, goal)' % lk] = _texts({'t': lesson.get('title'), 'g': lesson.get('goal')})
        for i, st in enumerate(lesson.get('steps') or ()):
            units['data:lessons.%s.steps[%d]' % (lk, i)] = _texts(st)
        if lesson.get('quiz'):
            units['data:lessons.%s.quiz' % lk] = _texts(lesson['quiz'])
    for q in data.get('qa') or ():
        head = {'label': q.get('label'), 'simpler': q.get('simpler')}
        if q.get('roleVariants'):
            for role, blocks in q['roleVariants'].items():
                units['data:qa[%s].roleVariants.%s' % (q['id'], role)] = _texts([head, blocks])
        else:
            units['data:qa[%s]' % q['id']] = _texts([head, q.get('blocks')])
    for sc in data.get('scenarios') or ():
        units['data:scenarios[%s] (name, tagline)' % sc['key']] = _texts({'n': sc.get('name'), 't': sc.get('tagline')})
        for st in sc.get('steps') or ():
            units['data:scenarios[%s].steps[%s]' % (sc['key'], st.get('key'))] = _texts(st.get('say'))
    for key, ctx in (data.get('screenCtx') or {}).items():
        units['data:screenCtx.%s' % key] = _texts({'b': ctx.get('blurb'), 'n': ctx.get('next')})
    return units


def manifest_units(manifests_by_mod):
    units = {}
    for mod, mans in manifests_by_mod.items():
        for screen, man in mans.items():
            for f in man.get('fields') or ():
                units['manifest:%s:%s.fields[%s]' % (mod, screen, f.get('key'))] = _texts(
                    {k: v for k, v in f.items() if k not in ('from', 'ref', 'via', 'column', 'values')})
            units['manifest:%s:%s (purpose, before, after)' % (mod, screen)] = _texts(
                {'p': man.get('purpose'), 'b': man.get('before'), 'a': man.get('after')})
    return units


def audit(units):
    rows = []
    for uid, texts in units.items():
        text = ' \n'.join(t for t in texts if t)
        for term, rx in TERMS.items():
            for m in re.finditer(rx, text, re.IGNORECASE):
                s = max(0, m.start() - 60)
                rows.append({'unit': uid, 'term': term, 'explained': explained(term, text, m),
                             'snippet': ' '.join(text[s:m.end() + 60].split())})
    return rows


def load(spec_paths, repo):
    """(data tree after field fill, {module: MANIFESTS}) — today's source, or
    as if the given specs were applied."""
    sys.path.insert(0, os.path.join(repo, ex.AUTHOR_REL, 'tools'))
    import gen_learn_data as gen                                       # noqa: E402
    import export_manifests                                            # noqa: E402
    author_dir = os.path.join(repo, ex.AUTHOR_REL)
    man_texts = {}
    tmp = tempfile.mkdtemp(prefix='pw-audit-')
    try:
        if spec_paths:
            rows = []
            for p in spec_paths:
                with open(p, encoding='utf-8') as fh:
                    rows += [r for r in json.load(fh) if (r.get('en') or '').strip()]
            data_rows = [r for r in rows if r.get('eg_after') or (r.get('id') or '').startswith('data:')]
            man_rows = [r for r in rows if (r.get('id') or '').startswith('manifest:')]
            src, edits, _ref, _app = ae.plan_data(data_rows, author_dir)
            man_texts, _r2, _a2 = ae.plan_manifest_rows(man_rows, repo)
            os.makedirs(os.path.join(tmp, 'tools'))
            for n in ex.SOURCES:
                shutil.copy(os.path.join(author_dir, n), os.path.join(tmp, n))
            with open(os.path.join(tmp, ae.DATA), 'w', encoding='utf-8') as fh:
                fh.write(ae._apply_edits(src, edits))
            shutil.copy(os.path.join(author_dir, 'tools', 'dump_content.js'),
                        os.path.join(tmp, 'tools', 'dump_content.js'))
            data = ex.dump_author(tmp)
        else:
            data = ex.dump_author(author_dir)
        mans = {}
        for mod in ex.manifest_modules(repo):
            path = os.path.join(repo, mod, 'learn_manifest.py')
            if path in man_texts:
                alt = os.path.join(tmp, '%s_learn_manifest.py' % mod)
                with open(alt, 'w', encoding='utf-8') as fh:
                    fh.write(man_texts[path])
                path = alt
            mans[mod] = ex._load_manifests_file(path, 'pw_audit_%s' % mod)
        # field steps read the field — through the generator, with the
        # manifests as audited (applied specs included)
        flat = export_manifests.export(repo)
        for mod, ms in mans.items():
            for screen, man in ms.items():
                if screen in flat:
                    by = {f['key']: f for f in man.get('fields') or ()}
                    for key, f in (flat[screen].get('fields') or {}).items():
                        if key in by:
                            for k in ('plain', 'example', 'if_changed', 'how', 'filled_by'):
                                if k in by[key]:
                                    f[k] = by[key][k]
        gen.fill_field_steps(data, flat)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return data, mans


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--spec', action='append', default=[])
    ap.add_argument('--only', action='append', default=[], help='unit id prefix')
    ap.add_argument('--all', action='store_true', help='list explained hits too')
    ap.add_argument('--json', help='write every hit here')
    ap.add_argument('--repo', default=ex.REPO)
    args = ap.parse_args(argv)
    data, mans = load(args.spec, args.repo)
    units = data_units(data)
    units.update(manifest_units(mans))
    if args.only:
        def under(k, p):
            # A prefix ends at a path boundary: `data:lessons.L2` is lesson
            # L2, never L20–L29; `manifest:pb_pay` is not `pb_payruns`.
            return k == p or (k.startswith(p) and (k[len(p)] in '.[: (' or p[-1] in '.[:'))
        units = {k: v for k, v in units.items() if any(under(k, p) for p in args.only)}
    rows = audit(units)
    bad = [r for r in rows if not r['explained']]
    by = {}
    for r in rows:
        t = by.setdefault(r['term'], [0, 0])
        t[0] += 1
        t[1] += 0 if r['explained'] else 1
    print('%d unit(s), %d jargon hit(s), %d NOT explained in the same unit'
          % (len(units), len(rows), len(bad)))
    for term in TERMS:
        if term in by:
            print('  %-13s %4d hit(s), %4d not explained' % (term, by[term][0], by[term][1]))
    for r in (rows if args.all else bad):
        print('%s %-12s %s\n    … %s …' % ('ok ' if r['explained'] else 'NOT', r['term'], r['unit'], r['snippet']))
    if args.json:
        with open(args.json, 'w', encoding='utf-8') as fh:
            json.dump(rows, fh, ensure_ascii=False, indent=1)
    return 0


if __name__ == '__main__':
    sys.exit(main())
