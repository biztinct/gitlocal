#!/usr/bin/env python3
"""PLAINWORDS P2c — write rewritten ENGLISH into the help source, keeping the
Vietnamese exactly as it is.

    python3 docs/handovers/plainwords/tools/apply_english.py spec.json [more.json ...]
    python3 docs/handovers/plainwords/tools/apply_english.py spec.json --dry-run
    python3 docs/handovers/plainwords/tools/apply_english.py spec.json --check

A spec is a JSON list of rows. Ids are the ids of `export_for_translation.py`
(`data:<path>` / `manifest:<module>:<path>`), always as they are in the source
BEFORE this spec is applied (insertions never shift another row's id):

  {"id": "data:lessons.L3.steps[0].look", "old": "<English today>", "en": "<new English>"}
      Replace the English of an existing `B(en, vi)` pair (or manifest
      `{'en', 'vi'}` dict). The Vietnamese is not touched. `old` is optional;
      when given it must match today's English (whitespace folded).

  {"id": "data:lessons.L3.steps[0].eg", "en": "..."}
  {"id": "data:lessons.L3.steps[4].variants.VN.eg", "en": "..."}
  {"id": "data:scenarios[sc_import].steps[pick].say.eg", "en": "..."}
      A NEW Example on a lesson step, a country variant or a walkthrough
      step: written as `eg: B("…")` (English only, PLAINWORDS W30). Refused on
      a field step (its Example comes from the field) and anywhere it exists
      already (then it is a replacement, row kind one).

  {"eg_after": "data:qa[whydiff].blocks[0]", "en": "..."}
  {"eg_after": "data:qa[approve].roleVariants.manager[0]", "en": "..."}
      A NEW Example block `{ k: "eg", v: B("…") }` inserted right after that
      answer block.

No other new key is possible in an English-only phase (W33): it would need
Vietnamese. "Odoo" and "RIZE" are refused in any new text; a `{{token}}` in
the old English must survive in the new.

`--check` applies to a TEMPORARY copy and runs the generator's gates on it
(English-only rule, field steps, the jargon / sentence-length gate, the step
shape and scenario gates, the bilingual guard) without writing anything.
Afterwards (real run): `gen_learn_data.py`, then `--check`, and the truth gate.
"""
import argparse
import ast
import contextlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import export_for_translation as ex                                   # noqa: E402
import apply_translation as at                                        # noqa: E402

REPO = ex.REPO
AUTHOR = os.path.join(REPO, ex.AUTHOR_REL)
DATA = 'data.js'
TOKEN_RE = re.compile(r'\{\{[^}]+\}\}')
BANNED_RE = re.compile(r'odoo|\bRIZE\b', re.IGNORECASE)
EG_ANCHOR_KEYS = ('affects', 'means', 'look', 'title', 'kicker')


def _norm(s):
    return ' '.join(str(s or '').split())


# ------------------------------------------------- data.js, with positions
def positioned(author_dir):
    """{path: call} for every B() pair of data.js: the generator's own parse
    (node VM) of a copy whose every `B(` carries its source offset."""
    with open(os.path.join(author_dir, DATA), encoding='utf-8') as fh:
        src = fh.read()
    calls = at.b_calls(src)
    by_start = {c['start']: c for c in calls}
    out_src = src
    for c in sorted(calls, key=lambda c: c['start'], reverse=True):
        out_src = out_src[:c['start']] + '__BP(%d, ' % c['start'] + out_src[c['start'] + 2:]
    tmp = tempfile.mkdtemp(prefix='pw-pos-')
    try:
        os.makedirs(os.path.join(tmp, 'tools'))
        with open(os.path.join(author_dir, 'practice-data.js'), encoding='utf-8') as fh:
            prac = fh.read()
        prac += '\nconst __BP = (pos, en, vi) => ({ en, vi, __pos: pos });\n'
        with open(os.path.join(tmp, 'practice-data.js'), 'w', encoding='utf-8') as fh:
            fh.write(prac)
        with open(os.path.join(tmp, DATA), 'w', encoding='utf-8') as fh:
            fh.write(out_src)
        shutil.copy(os.path.join(author_dir, 'tools', 'dump_content.js'),
                    os.path.join(tmp, 'tools', 'dump_content.js'))
        tree = ex.dump_author(tmp)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    found = {}

    def walk(node, path):
        if isinstance(node, dict) and '__pos' in node:
            found[path] = by_start[node['__pos']]
            return
        if isinstance(node, dict):
            for k, v in node.items():
                walk(v, '%s.%s' % (path, k) if path else k)
        elif isinstance(node, list):
            for i, v in enumerate(node):
                tag = i
                if isinstance(v, dict):
                    for name in ('id', 'key'):
                        if isinstance(v.get(name), str) and v.get(name):
                            tag = v[name]
                            break
                walk(v, '%s[%s]' % (path, tag))
    for key, node in tree.items():
        if key in ('i18n', 'schemaVersion'):
            continue
        walk(node, key)
    return src, found, tree


def _resolve(tree, path):
    """(node, canonical path) at a dumped path (`a.b[c].d`), or (None, path).
    A list item may be named by its index or its id / key; the canonical path
    names it as the export does (id / key when it has one)."""
    node, canon = tree, ''
    for part in re.findall(r'[^.\[\]]+|\[[^\]]*\]', path):
        if part.startswith('['):
            tag = part[1:-1]
            if not isinstance(node, list):
                return None, path
            hit, name = None, tag
            for i, v in enumerate(node):
                if str(i) == tag or (isinstance(v, dict) and (v.get('id') == tag or v.get('key') == tag)):
                    hit, name = v, i
                    if isinstance(v, dict):
                        for k in ('id', 'key'):
                            if isinstance(v.get(k), str) and v.get(k):
                                name = v[k]
                                break
                    break
            node = hit
            canon += '[%s]' % name
        else:
            node = node.get(part) if isinstance(node, dict) else None
            canon += ('.%s' % part) if canon else part
        if node is None:
            return None, path
    return node, canon


def _skip_ws(src, j):
    return at._skip(src, j)


def _line_indent(src, pos):
    ls = src.rfind('\n', 0, pos) + 1
    k = ls
    while k < len(src) and src[k] == ' ':
        k += 1
    return k - ls


def _insert_after_call(src, call, text_fn):
    """(pos, text) that adds a property right after `call` in its object."""
    indent = ' ' * _line_indent(src, call['start'])
    j = _skip_ws(src, call['end'])
    if src[j] == ',':
        return j + 1, '\n%s%s,' % (indent, text_fn())
    return call['end'], ',\n%s%s' % (indent, text_fn())


def _scan_closers(src, pos, count):
    """Position just after the `count`-th enclosing closer from `pos`."""
    depth, seen, j = 0, 0, pos
    while j < len(src):
        c = src[j]
        if c == '"' or c == "'" or c == '`':
            q = c
            j += 1
            while src[j] != q:
                j += 2 if src[j] == '\\' else 1
        elif src.startswith('//', j):
            j = src.index('\n', j)
            continue
        elif src.startswith('/*', j):
            j = src.index('*/', j) + 2
            continue
        elif c in '{[(':
            depth += 1
        elif c in '}])':
            if depth == 0:
                seen += 1
                if seen == count:
                    return j + 1
            else:
                depth -= 1
        j += 1
    raise ValueError('unbalanced source after %d' % pos)


def plan_data(rows, author_dir):
    """[(start, end, replacement)], refused [(row, why)], applied [row]."""
    src, found, tree = positioned(author_dir)
    edits, refused, applied = [], [], []
    for r in rows:
        en = r.get('en')
        if not isinstance(en, str) or not en.strip():
            refused.append((r, 'no English'))
            continue
        if BANNED_RE.search(en):
            refused.append((r, 'the text says Odoo or RIZE'))
            continue
        lit = json.dumps(' '.join(en.split()), ensure_ascii=False)
        if r.get('eg_after'):
            block = r['eg_after'][len('data:'):]
            block = _resolve(tree, block)[1]
            leaves = sorted((p, c) for p, c in found.items()
                            if p == block or p.startswith(block + '.') or p.startswith(block + '['))
            if not leaves:
                refused.append((r, 'no such answer block with text'))
                continue
            last_path, last = max(leaves, key=lambda pc: pc[1]['end'])
            suffix = last_path[len(block):]
            depth = len(re.findall(r'\.[^.\[\]]+|\[[^\]]*\]', suffix))
            end = _scan_closers(src, last['end'], depth)
            first = min(c['start'] for _p, c in leaves)
            # The block's own indent: its first line for a one-line block, its
            # closing line (`      ] },`) for a list block — the smaller.
            ind = ' ' * min(_line_indent(src, first), _line_indent(src, end - 1))
            blk = '{ k: "eg", v: B(%s) }' % lit
            j = _skip_ws(src, end)
            if src[j] == ',':
                edits.append((j + 1, j + 1, '\n%s%s,' % (ind, blk)))
            else:
                edits.append((end, end, ',\n%s%s' % (ind, blk)))
            applied.append(r)
            continue
        uid = r.get('id') or ''
        if not uid.startswith('data:'):
            refused.append((r, 'not a data: id'))
            continue
        path = uid[len('data:'):]
        node, cpath = _resolve(tree, path)
        if node is not None:
            path = cpath
        if path in found:
            call = found[path]
            if r.get('old') is not None and _norm(r['old']) != _norm(call['en']):
                refused.append((r, 'stale: "old" is not the English today'))
                continue
            want = set(TOKEN_RE.findall(call['en']))
            if not want <= set(TOKEN_RE.findall(en)):
                refused.append((r, 'drops %s' % ', '.join(sorted(want - set(TOKEN_RE.findall(en))))))
                continue
            edits.append((call['en_start'], call['en_end'], lit))
            applied.append(r)
            continue
        holder_path, _dot, key = path.rpartition('.')
        if key != 'eg':
            refused.append((r, 'unknown id; only an Example (eg) may be new'))
            continue
        holder, holder_path = _resolve(tree, holder_path)
        if '%s.eg' % holder_path in found:
            refused.append((r, 'this step has an Example already: replace %s.eg' % holder_path))
            continue
        if not isinstance(holder, dict):
            refused.append((r, 'no such step / variant: %s' % holder_path))
            continue
        if holder.get('field'):
            refused.append((r, 'a field step takes its Example from the field'))
            continue
        anchor = None
        for k in EG_ANCHOR_KEYS:
            if '%s.%s' % (holder_path, k) in found:
                anchor = found['%s.%s' % (holder_path, k)]
                break
        if anchor is None:
            refused.append((r, 'the step has no line to put the Example after'))
            continue
        pos, text = _insert_after_call(src, anchor, lambda: 'eg: B(%s)' % lit)
        edits.append((pos, pos, text))
        applied.append(r)
    return src, edits, refused, applied


def _apply_edits(src, edits):
    seen = set()
    for s, e, rep in sorted(edits, key=lambda t: (t[0], t[1]), reverse=True):
        if (s, e) in seen and s != e:
            raise ValueError('two rows write the same text at %d' % s)
        seen.add((s, e))
        src = src[:s] + rep + src[e:]
    return src


# ----------------------------------------------------------------- manifests
def plan_manifest_rows(rows, repo):
    """{path: new source}, refused, applied — English replaced in place."""
    units = ex.manifest_units(repo)
    texts, refused, applied = {}, [], []
    for r in rows:
        uid = r['id']
        en = r.get('en')
        if not isinstance(en, str) or not en.strip():
            refused.append((r, 'no English'))
            continue
        if BANNED_RE.search(en):
            refused.append((r, 'the text says Odoo or RIZE'))
            continue
        if uid not in units:
            refused.append((r, 'unknown manifest id (only existing text can be rewritten)'))
            continue
        now = units[uid][0]
        if r.get('old') is not None and _norm(r['old']) != _norm(now):
            refused.append((r, 'stale: "old" is not the English today'))
            continue
        mod = uid.split(':')[1]
        path = os.path.join(repo, mod, 'learn_manifest.py')
        if path not in texts:
            with open(path, encoding='utf-8') as fh:
                texts[path] = fh.read()
        src = texts[path]
        tree = ast.parse(src)
        off = at._offsets(src)
        hits = []
        for node in ast.walk(tree):
            if not isinstance(node, ast.Dict):
                continue
            keys = {k.value: v for k, v in zip(node.keys, node.values)
                    if isinstance(k, ast.Constant) and k.value in ('en', 'vi')}
            if 'en' not in keys or 'vi' not in keys:
                continue
            try:
                got = ast.literal_eval(keys['en'])
            except Exception:                                 # noqa: BLE001
                continue
            if isinstance(got, str) and _norm(got) == _norm(now):
                hits.append(keys['en'])
        if not hits:
            refused.append((r, 'the English literal was not found in %s' % mod))
            continue
        for v in sorted(hits, key=lambda v: (v.lineno, v.col_offset), reverse=True):
            s = off[v.lineno - 1] + v.col_offset
            e = off[v.end_lineno - 1] + v.end_col_offset
            src = src[:s] + at._py_literal(' '.join(en.split()) if '\n' not in en else en,
                                           v.col_offset) + src[e:]
        ast.parse(src)
        texts[path] = src
        r = dict(r, _literals=len(hits))
        applied.append(r)
    return texts, refused, applied


# -------------------------------------------------------------------- check
def run_gates(author_dir):
    """The generator's gates on the authoring source in `author_dir`:
    (ok, printed output)."""
    tools = os.path.join(AUTHOR, 'tools')
    sys.path.insert(0, tools)
    import gen_learn_data as gen                                      # noqa: E402
    import jargon                                                     # noqa: E402
    import export_manifests                                           # noqa: E402
    buf = io.StringIO()
    ok = True
    with contextlib.redirect_stdout(buf):
        data = ex.dump_author(author_dir)
        for p in gen.english_only_problems(data):
            ok = False
            print('ENGLISH ONLY  %s' % p)
        for p in gen.fill_field_steps(data, export_manifests.export(REPO)):
            ok = False
            print('FIELD STEP    %s' % p)
        fails, _warns, _read, _stats = jargon.lint(data)
        for f in fails:
            ok = False
            print('LANGUAGE      %s' % f)
        bi, live = gen.Bi(), gen.Live()
        try:
            gen.gen_content(data, bi, live)
        except SystemExit as exc:
            ok = False
            print('GENERATOR     stopped (exit %s)' % exc.code)
        for where, en in bi.untranslated:
            ok = False
            print('NO VIETNAMESE %s — %s' % (where, en[:80]))
        for p in live.problems:
            ok = False
            print('LIVE TOKEN    %s' % p)
    return ok, buf.getvalue()


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('specs', nargs='*')
    ap.add_argument('--list', action='append', default=[], metavar='PREFIX',
                    help='print skeleton rows (id + old English) of every text under an id prefix, '
                         'e.g. data:lessons.L3, "data:qa[whydiff]", data:screenCtx.import, manifest:pb_import')
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--check', action='store_true',
                    help='apply to a temporary copy and run the generator gates')
    ap.add_argument('--repo', default=REPO)
    ap.add_argument('--out', help='write the new data.js here instead (for a diff)')
    args = ap.parse_args(argv)
    if args.list:
        author_dir = os.path.join(args.repo, ex.AUTHOR_REL)
        _src, found, tree = positioned(author_dir)
        units = ex.manifest_units(args.repo) if any(p.startswith('manifest:') for p in args.list) else {}
        out = []
        for pfx in args.list:
            if pfx.startswith('data:'):
                want = pfx[len('data:'):]
                for path, call in sorted(found.items(), key=lambda pc: pc[1]['start']):
                    if path == want or path.startswith(want + '.') or path.startswith(want + '['):
                        out.append({'id': 'data:' + path, 'old': call['en'], 'en': ''})
            else:
                for uid, (en, _vi) in units.items():
                    if uid.startswith(pfx):
                        out.append({'id': uid, 'old': en, 'en': ''})
        json.dump(out, sys.stdout, ensure_ascii=False, indent=1)
        print()
        return 0
    rows = []
    for p in args.specs:
        with open(p, encoding='utf-8') as fh:
            got = json.load(fh)
        for r in got:
            r['_spec'] = os.path.basename(p)
        rows += got
    # A skeleton row left empty (or unchanged) means "keep this line".
    kept = [r for r in rows if not (r.get('en') or '').strip()
            or (r.get('old') is not None and _norm(r['old']) == _norm(r['en']))]
    rows = [r for r in rows if r not in kept]
    if kept:
        print('kept as it is: %d row(s) with no new English' % len(kept))
    data_rows = [r for r in rows if r.get('eg_after') or (r.get('id') or '').startswith('data:')]
    man_rows = [r for r in rows if (r.get('id') or '').startswith('manifest:')]
    other = [r for r in rows if r not in data_rows and r not in man_rows]
    author_dir = os.path.join(args.repo, ex.AUTHOR_REL)
    src, edits, refused, applied = plan_data(data_rows, author_dir)
    refused += [(r, 'unknown id kind') for r in other]
    texts, m_ref, m_app = plan_manifest_rows(man_rows, args.repo)
    refused += m_ref
    new_src = _apply_edits(src, edits)
    print('data rows: %d applied, manifest rows: %d applied, refused %d'
          % (len(applied), len(m_app), len(refused)))
    shared = [r for r in m_app if r.get('_literals', 1) > 1]
    for r in shared:
        print('  note: %s wrote %d identical literals' % (r['id'], r['_literals']))
    for r, why in refused:
        print('  REFUSED [%s] %s — %s' % (r.get('_spec'), r.get('id') or r.get('eg_after'), why))
    if args.check:
        tmp = tempfile.mkdtemp(prefix='pw-check-')
        try:
            os.makedirs(os.path.join(tmp, 'tools'))
            for n in ex.SOURCES:
                shutil.copy(os.path.join(author_dir, n), os.path.join(tmp, n))
            with open(os.path.join(tmp, DATA), 'w', encoding='utf-8') as fh:
                fh.write(new_src)
            shutil.copy(os.path.join(author_dir, 'tools', 'dump_content.js'),
                        os.path.join(tmp, 'tools', 'dump_content.js'))
            ok, out = run_gates(tmp)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        print(out.rstrip() or '(no gate output)')
        print('GATES: %s' % ('pass' if ok else 'FAIL'))
        return 0 if ok and not refused else 1
    if args.out:
        with open(args.out, 'w', encoding='utf-8') as fh:
            fh.write(new_src)
        return 1 if refused else 0
    if not args.dry_run:
        with open(os.path.join(author_dir, DATA), 'w', encoding='utf-8') as fh:
            fh.write(new_src)
        for path, text in texts.items():
            with open(path, 'w', encoding='utf-8') as fh:
                fh.write(text)
    return 1 if refused else 0


if __name__ == '__main__':
    sys.exit(main())
