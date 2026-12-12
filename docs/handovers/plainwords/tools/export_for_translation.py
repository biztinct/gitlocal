#!/usr/bin/env python3
"""PLAINWORDS P2b (S6) — list every help text that needs Vietnamese, for Codex.

    python3 docs/handovers/plainwords/tools/export_for_translation.py
    python3 docs/handovers/plainwords/tools/export_for_translation.py --scope data
    python3 docs/handovers/plainwords/tools/export_for_translation.py --out /tmp/rows.json

Writes `docs/handovers/plainwords/to_translate.json` (or `--out`): a JSON list of

    {"id": ..., "where": ..., "en": ..., "old_vi": ..., "reason": ...}

one row for every user-facing text whose English is NEW or CHANGED since
`--base`, or that has NO Vietnamese — unless it is recorded as translated.
`old_vi` is the Vietnamese it carries today (stale for a rewritten line, ""
for a new one, the earlier builders' unreviewed Vietnamese for a `new` row
that has some); `reason` is `no_vi`, `new` or `en_changed`.

THE BASE IS PINNED, NOT `origin/19.1`. The base is the last commit BEFORE the
PLAINWORDS rewrite began (`BASE` below). Comparing with `origin/19.1` listed
nothing once the rewritten English was merged there, although its Vietnamese
was still the old one.

WHAT COUNTS AS DONE. `apply_translation.py` records every row it writes in
`docs/handovers/plainwords/translated.json` (`{id: sha1 of the English}`). A
row whose English still has that sha1 is not listed again; a row whose
English changed after it was translated is listed again. Commit that file
with the translation. The translator returns `{id, vi}`
rows (optionally with the `en` they translated) to `apply_translation.py`.

WHAT IS WALKED
--------------
* The Learn authoring source (`docs/tutorial_poc/author/data.js` with
  `practice-data.js`), loaded THROUGH THE GENERATOR'S OWN PARSER
  (`tools/dump_content.js`, a node VM — the only parser that agrees with the
  browser). Every bilingual leaf the `B(en, vi)` maker produced is a row
  candidate, including an Example written as `B("…")` with English only. Its
  id is `data:<path in the dumped tree>`, e.g. `data:lessons.L2.steps[3].means`.
  Chrome words (`I18N`) are listed as `chrome:<key>` but are edited by hand.
* Every `<module>/learn_manifest.py` (plain data, loaded by file path as the
  truth gate loads it). Every `{'en': …, 'vi': …}` dict in it is a candidate;
  its id is `manifest:<module>:<path>`, with a list of fields addressed by the
  field's `key` (`manifest:pb_payruns:payruns.fields[net].plain`).

Nothing here writes the source. Run it from anywhere; it needs node and git.
"""
import argparse
import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(HERE))))
AUTHOR_REL = os.path.join('docs', 'tutorial_poc', 'author')
SOURCES = ('practice-data.js', 'data.js')
DUMPER_REL = os.path.join(AUTHOR_REL, 'tools', 'dump_content.js')
OUT = os.path.join(HERE, '..', 'to_translate.json')
_SKIP_DIRS = {'docs', 'node_modules', '.git', '.claude', '__pycache__'}


# --------------------------------------------------------------- the author
def dump_author(author_dir, dumper=None):
    """The dumped authoring tree, exactly as the generator reads it."""
    dumper = dumper or os.path.join(author_dir, 'tools', 'dump_content.js')
    out = subprocess.run(['node', dumper], capture_output=True, text=True, check=True)
    return json.loads(out.stdout)


def dump_author_at(repo, ref):
    """The same tree as it was at git `ref` (None when the ref is unknown)."""
    tmp = tempfile.mkdtemp(prefix='pw-base-')
    try:
        os.makedirs(os.path.join(tmp, 'tools'))
        for name in SOURCES:
            got = subprocess.run(['git', '-C', repo, 'show', '%s:%s/%s' % (ref, AUTHOR_REL, name)],
                                 capture_output=True)
            if got.returncode:
                return None
            with open(os.path.join(tmp, name), 'wb') as fh:
                fh.write(got.stdout)
        # Today's dumper: it reads the files beside it, whatever their age.
        shutil.copy(os.path.join(repo, DUMPER_REL), os.path.join(tmp, 'tools', 'dump_content.js'))
        return dump_author(tmp)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _is_leaf(v):
    return (isinstance(v, dict) and 'en' in v and set(v) <= {'en', 'vi'}
            and isinstance(v.get('en'), str)
            and (v.get('vi') is None or isinstance(v.get('vi'), str)))


def walk_pairs(node, path=''):
    """(path, {en, vi?}) for every prose pair under `node`, in tree order."""
    if _is_leaf(node):
        yield path, node
        return
    if isinstance(node, dict):
        for k, v in node.items():
            yield from walk_pairs(v, '%s.%s' % (path, k) if path else k)
    elif isinstance(node, list):
        for i, v in enumerate(node):
            # A list of records (answers, scenarios, stations) is addressed by
            # the record's own id / key, so an id survives an insertion.
            tag = i
            if isinstance(v, dict):
                for name in ('id', 'key'):
                    if isinstance(v.get(name), str) and v.get(name):
                        tag = v[name]
                        break
            yield from walk_pairs(v, '%s[%s]' % (path, tag))


def data_units(tree):
    """{id: (en, vi)} of the authoring tree — chrome by key, the rest by path."""
    units = {}
    i18n = tree.get('i18n') or {}

    def chrome(en_tree, vi_tree, pfx=''):
        for k, v in (en_tree or {}).items():
            w = (vi_tree or {}).get(k)
            if isinstance(v, dict):
                chrome(v, w if isinstance(w, dict) else {}, pfx + k + '.')
            elif isinstance(v, str) and v.strip():
                units['chrome:' + pfx + k] = (v, w if isinstance(w, str) else '')
    chrome(i18n.get('en'), i18n.get('vi'))
    for key, node in tree.items():
        if key in ('i18n', 'schemaVersion'):
            continue
        for path, pair in walk_pairs(node, key):
            if (pair.get('en') or '').strip():
                units['data:' + path] = (pair['en'], pair.get('vi') or '')
    return units


# --------------------------------------------------------------- manifests
def manifest_modules(repo):
    return sorted(d for d in os.listdir(repo)
                  if d not in _SKIP_DIRS and not d.startswith('.')
                  and os.path.isfile(os.path.join(repo, d, '__manifest__.py'))
                  and os.path.isfile(os.path.join(repo, d, 'learn_manifest.py')))


def _load_manifests_file(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return getattr(mod, 'MANIFESTS', None) or {}


def _walk_py(node, path):
    if isinstance(node, dict) and isinstance(node.get('en'), str) and 'vi' in node \
            and set(node) <= {'en', 'vi'}:
        yield path, node
        return
    if isinstance(node, dict):
        for k, v in node.items():
            yield from _walk_py(v, '%s.%s' % (path, k))
    elif isinstance(node, (list, tuple)):
        for i, v in enumerate(node):
            tag = v.get('key') if isinstance(v, dict) and isinstance(v.get('key'), str) else i
            yield from _walk_py(v, '%s[%s]' % (path, tag))


def manifest_units_of(mod, manifests):
    units = {}
    for screen, man in manifests.items():
        for path, pair in _walk_py(man, screen):
            if (pair.get('en') or '').strip():
                units['manifest:%s:%s' % (mod, path)] = (pair['en'], pair.get('vi') or '')
    return units


def manifest_units(repo):
    units = {}
    for mod in manifest_modules(repo):
        units.update(manifest_units_of(mod, _load_manifests_file(
            os.path.join(repo, mod, 'learn_manifest.py'), 'pw_lm_%s' % mod)))
    return units


def manifest_units_at(repo, ref):
    units = {}
    tmp = tempfile.mkdtemp(prefix='pw-base-man-')
    try:
        for mod in manifest_modules(repo):
            got = subprocess.run(['git', '-C', repo, 'show', '%s:%s/learn_manifest.py' % (ref, mod)],
                                 capture_output=True)
            if got.returncode:
                continue
            path = os.path.join(tmp, '%s_learn_manifest.py' % mod)
            with open(path, 'wb') as fh:
                fh.write(got.stdout)
            try:
                units.update(manifest_units_of(mod, _load_manifests_file(path, 'pw_base_%s' % mod)))
            except Exception:                                 # noqa: BLE001
                continue
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return units


# ------------------------------------------------------------------ rows
def where_of(uid):
    kind, _sep, rest = uid.partition(':')
    if kind == 'data':
        return '%s/data.js · %s' % (AUTHOR_REL, rest)
    if kind == 'chrome':
        return '%s/data.js · I18N · %s (edit by hand)' % (AUTHOR_REL, rest)
    mod, _sep, path = rest.partition(':')
    return '%s/learn_manifest.py · %s' % (mod, path)


#: The last commit before the PLAINWORDS rewrite: the English whose Vietnamese
#: was still its own translation.
BASE = '60ffe0885ffaf03343424b9e6f0eccc747418196'
#: {id: sha1(English)} of every text translated or reviewed since.
DONE_REL = 'docs/handovers/plainwords/translated.json'


def en_key(en):
    """What `translated.json` stores for a text: sha1 of its folded English."""
    return hashlib.sha1(' '.join(str(en or '').split()).encode('utf-8')).hexdigest()


def load_done(repo=None):
    path = os.path.join(repo or REPO, DONE_REL)
    if not os.path.isfile(path):
        return {}
    with open(path, encoding='utf-8') as fh:
        return json.load(fh)


def save_done(done, repo=None):
    path = os.path.join(repo or REPO, DONE_REL)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8') as fh:
        json.dump(dict(sorted(done.items())), fh, ensure_ascii=False, indent=0)
        fh.write('\n')


def rows_for(current, base, done=None):
    """The rows: no Vietnamese, or English new / changed against `base`.
    `base` None means "no base to compare with": only missing Vietnamese."""
    rows = []
    norm = lambda t: ' '.join(str(t or '').split())             # noqa: E731
    seen = {}
    for _uid, (b_en, b_vi) in (base or {}).items():
        seen.setdefault(norm(b_en), set()).add(norm(b_vi))
    done = done or {}
    for uid, (en, vi) in current.items():
        if not (vi or '').strip():
            reason = 'no_vi'
        elif done.get(uid) == en_key(en):
            # Translated (or reviewed) for exactly this English.
            continue
        elif base is None:
            continue
        elif uid not in base:
            # A new place. The same sentence with the same Vietnamese already
            # in the base (a block that only moved down when an Example was
            # inserted above it) needs no translator.
            if norm(vi) in seen.get(norm(en), ()):
                continue
            reason = 'new'
        elif ' '.join(base[uid][0].split()) != ' '.join(en.split()):
            reason = 'en_changed'
        else:
            continue
        rows.append({'id': uid, 'where': where_of(uid), 'en': en, 'old_vi': vi or '',
                     'reason': reason})
    return rows


def collect(repo=REPO, base_ref=None, scope='all', author_dir=None, done=None):
    """`base_ref` None = the pinned BASE; '' = no base (only missing
    Vietnamese). `done` None = read translated.json of `repo`."""
    if base_ref is None:
        base_ref = BASE
    if done is None:
        done = load_done(repo)
    author_dir = author_dir or os.path.join(repo, AUTHOR_REL)
    current, base = {}, {}
    if scope in ('all', 'data'):
        current.update(data_units(dump_author(author_dir)))
        if base_ref:
            old = dump_author_at(repo, base_ref)
            base = None if old is None else dict(base, **data_units(old))
    if scope in ('all', 'manifests'):
        current.update(manifest_units(repo))
        if base_ref and base is not None:
            base.update(manifest_units_at(repo, base_ref))
    return rows_for(current, base if base_ref else None, done)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--base', default=BASE,
                    help='git ref to compare the English with (default: the pinned commit before '
                         'the rewrite; "" = only rows with no Vietnamese)')
    ap.add_argument('--scope', choices=('all', 'data', 'manifests'), default='all')
    ap.add_argument('--out', default=OUT)
    ap.add_argument('--repo', default=REPO)
    args = ap.parse_args(argv)
    rows = collect(args.repo, args.base, args.scope)
    rows.sort(key=lambda r: r['id'])
    with open(args.out, 'w', encoding='utf-8') as fh:
        json.dump(rows, fh, ensure_ascii=False, indent=1)
        fh.write('\n')
    by = {}
    for r in rows:
        k = (r['id'].split(':')[0], r['reason'])
        by[k] = by.get(k, 0) + 1
    print('%d row(s) → %s' % (len(rows), os.path.relpath(args.out)))
    for (kind, reason), n in sorted(by.items()):
        print('  %-9s %-11s %d' % (kind, reason, n))
    return 0


if __name__ == '__main__':
    sys.exit(main())
