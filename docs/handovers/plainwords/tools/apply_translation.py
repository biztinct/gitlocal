#!/usr/bin/env python3
"""PLAINWORDS P2b (S6) — write translated Vietnamese back into the source.

    python3 docs/handovers/plainwords/tools/apply_translation.py translated.json
    python3 docs/handovers/plainwords/tools/apply_translation.py translated.json --dry-run

`translated.json` is a JSON list of `{"id": ..., "vi": ...}` rows (the ids of
`to_translate.json`, from export_for_translation.py). A row may carry the
`en` it was translated from; a row without one is checked against the `en` of
the same id in `to_translate.json` (`--from`). Either way:

  * a row whose English NO LONGER MATCHES the source today is REFUSED — the
    sentence changed after it was translated, so the translation is stale;
  * `data:` rows are written into the `B(en, vi)` pair in data.js /
    practice-data.js (`B("en")` becomes `B("en", "vi")`, an existing second
    argument is replaced);
  * `manifest:` rows are written into the `{'en': …, 'vi': …}` dict of that
    module's learn_manifest.py (the `vi` literal is replaced in place);
  * the same English in several pairs: all of them are written when they all
    carry the same Vietnamese today (one sentence, one translation); when they
    differ the row is REFUSED as ambiguous, to be done by hand;
  * `chrome:` rows are refused (I18N.vi is edited by hand).

Afterwards run the generator (`gen_learn_data.py`, then `--check`) and the
truth gate. Exit status 1 when any row was refused.
"""
import argparse
import ast
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import export_for_translation as ex                                   # noqa: E402

REPO = ex.REPO


# ----------------------------------------------------------- JS literals
def _js_string(src, i):
    """(value, end) of the double-quoted JS string literal starting at i."""
    assert src[i] == '"'
    j = i + 1
    out = []
    while True:
        c = src[j]
        if c == '\\':
            nxt = src[j + 1]
            if nxt == 'u':
                out.append(chr(int(src[j + 2:j + 6], 16)))
                j += 6
                continue
            if nxt == 'x':
                out.append(chr(int(src[j + 2:j + 4], 16)))
                j += 4
                continue
            out.append({'n': '\n', 't': '\t', 'r': '\r', '0': '\0', 'b': '\b',
                        'f': '\f', 'v': '\v', '\n': ''}.get(nxt, nxt))
            j += 2
            continue
        if c == '"':
            return ''.join(out), j + 1
        if c == '\n':
            raise ValueError('unterminated string at %d' % i)
        out.append(c)
        j += 1


def _skip(src, j):
    """Past whitespace and comments."""
    while j < len(src):
        if src[j] in ' \t\r\n':
            j += 1
        elif src.startswith('//', j):
            j = src.index('\n', j)
        elif src.startswith('/*', j):
            j = src.index('*/', j) + 2
        else:
            return j
    return j


def b_calls(src):
    """Every `B("en"[, "vi"])` call: dicts with en, vi (None when absent) and
    the spans needed to rewrite the Vietnamese."""
    out = []
    i = 0
    while True:
        i = src.find('B(', i)
        if i < 0:
            return out
        prev = src[i - 1] if i else ' '
        if prev.isalnum() or prev in '_$.':
            i += 2
            continue
        j = _skip(src, i + 2)
        if j >= len(src) or src[j] != '"':
            i += 2
            continue
        en, k = _js_string(src, j)
        k2 = _skip(src, k)
        call = {'start': i, 'en': en, 'en_start': j, 'en_end': k, 'vi': None,
                'vi_start': None, 'vi_end': None}
        if src[k2] == ',':
            k3 = _skip(src, k2 + 1)
            if src[k3] == '"':
                call['vi'], call['vi_end'] = _js_string(src, k3)
                call['vi_start'] = k3
                k2 = _skip(src, call['vi_end'])
                if src[k2] == ',':
                    k2 = _skip(src, k2 + 1)
        if src[k2] != ')':
            i += 2
            continue
        call['end'] = k2 + 1
        out.append(call)
        i = k2 + 1


def _js_literal(text):
    return json.dumps(text, ensure_ascii=False)


def _norm(s):
    return ' '.join(str(s or '').split())


def plan_data(sources, en, vi):
    """[(path, start, end, replacement)] for a data row, or an error string."""
    hits = []
    for path, src in sources.items():
        for c in b_calls(src):
            if _norm(c['en']) == _norm(en):
                hits.append((path, src, c))
    if not hits:
        return 'no B(...) pair in the source has this English'
    olds = {_norm(c['vi'] or '') for _p, _s, c in hits}
    if len(olds) > 1:
        return ('ambiguous: %d pairs share this English with different Vietnamese '
                'today — translate them by hand' % len(hits))
    edits = []
    for path, src, c in hits:
        if c['vi_start'] is not None:
            edits.append((path, c['vi_start'], c['vi_end'], _js_literal(vi)))
        else:
            line_start = src.rfind('\n', 0, c['en_start']) + 1
            indent = ' ' * (c['en_start'] - line_start)
            edits.append((path, c['en_end'], c['en_end'], ',\n%s%s' % (indent, _js_literal(vi))))
    return edits


# ------------------------------------------------------------- manifests
def _py_literal(text, indent, width=96):
    """`text` as a Python string literal, wrapped into implicit
    concatenation lines of at most `width` characters."""
    words = text.split(' ')
    chunks, cur = [], ''
    room = max(40, width - indent - 2)
    for w in words:
        nxt = (cur + ' ' + w) if cur else w
        if cur and len(json.dumps(nxt, ensure_ascii=False)) > room:
            chunks.append(cur + ' ')
            cur = w
        else:
            cur = nxt
    chunks.append(cur)
    lits = [json.dumps(c, ensure_ascii=False) for c in chunks]
    return ('\n' + ' ' * indent).join(lits)


def _offsets(src):
    starts = [0]
    for line in src.split('\n'):
        starts.append(starts[-1] + len(line) + 1)
    return starts


def literal_span(src, offsets, node):
    """AST columns count UTF-8 bytes. Python slices count characters."""
    def position(line, column):
        start = offsets[line - 1]
        raw = src[start:offsets[line]].encode('utf-8')
        return start + len(raw[:column].decode('utf-8'))

    start = position(node.lineno, node.col_offset)
    return start, position(node.end_lineno, node.end_col_offset), start - offsets[node.lineno - 1]


def plan_manifest(path, src, en, vi):
    tree = ast.parse(src)
    off = _offsets(src)
    hits = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Dict):
            continue
        keys = {}
        for k, v in zip(node.keys, node.values):
            if isinstance(k, ast.Constant) and k.value in ('en', 'vi'):
                keys[k.value] = v
        if 'en' not in keys or 'vi' not in keys:
            continue
        try:
            got = ast.literal_eval(keys['en'])
        except Exception:                                     # noqa: BLE001
            continue
        if isinstance(got, str) and _norm(got) == _norm(en):
            hits.append(keys['vi'])
    if not hits:
        return 'no {en, vi} dict in %s has this English' % path
    olds = set()
    for v in hits:
        try:
            olds.add(_norm(ast.literal_eval(v)))
        except Exception:                                     # noqa: BLE001
            return 'the Vietnamese in %s is not a plain literal' % path
    if len(olds) > 1:
        return 'ambiguous: %d dicts share this English with different Vietnamese' % len(hits)
    edits = []
    for v in hits:
        if ast.literal_eval(v) == vi:
            continue
        start, end, indent = literal_span(src, off, v)
        edits.append((path, start, end, _py_literal(vi, indent)))
    return edits


# ------------------------------------------------------------------ apply
def apply_rows(rows, repo=REPO, author_dir=None, exported=None, dry_run=False):
    """(applied ids, refused [(id, reason)]). Reads today's source, checks
    each row's English against it, writes all edits at the end."""
    author_dir = author_dir or os.path.join(repo, ex.AUTHOR_REL)
    exported = exported or {}
    current = {}
    if any(r.get('id', '').startswith(('data:', 'chrome:')) for r in rows):
        current.update(ex.data_units(ex.dump_author(author_dir)))
    if any(r.get('id', '').startswith('manifest:') for r in rows):
        current.update(ex.manifest_units(repo))
    files = {}

    def text(path):
        if path not in files:
            with open(path, encoding='utf-8') as fh:
                files[path] = fh.read()
        return files[path]

    js = {os.path.join(author_dir, n): None for n in ex.SOURCES}
    applied, refused, edits = [], [], []
    for r in rows:
        uid = r.get('id') or ''
        vi = (r.get('vi') or '').strip()
        en = r.get('en') if r.get('en') is not None else (exported.get(uid) or {}).get('en')
        if not vi:
            refused.append((uid, 'no Vietnamese in the row'))
            continue
        if uid not in current:
            refused.append((uid, 'unknown id (the text has moved or gone)'))
            continue
        if en is None:
            refused.append((uid, 'no English to check against (give "en" or --from)'))
            continue
        now_en = current[uid][0]
        if _norm(now_en) != _norm(en):
            refused.append((uid, 'stale: the English changed after it was translated'))
            continue
        if uid.startswith('chrome:'):
            refused.append((uid, 'chrome words are edited by hand in I18N.vi'))
            continue
        if uid.startswith('data:'):
            plan = plan_data({p: text(p) for p in js}, now_en, vi)
        else:
            mod = uid.split(':')[1]
            path = os.path.join(repo, mod, 'learn_manifest.py')
            plan = plan_manifest(path, text(path), now_en, vi)
        if isinstance(plan, str):
            refused.append((uid, plan))
            continue
        edits.extend(plan)
        applied.append(uid)
    # Apply per file from the end, so earlier offsets stay valid; one span
    # written twice (two rows, same English) keeps the last row's text.
    by_file = {}
    for path, s, e, rep in edits:
        by_file.setdefault(path, {})[(s, e)] = rep
    for path, spans in by_file.items():
        src = text(path)
        for (s, e), rep in sorted(spans.items(), reverse=True):
            src = src[:s] + rep + src[e:]
        if path.endswith('.py'):
            ast.parse(src)                                    # never write a broken file
        if not dry_run:
            with open(path, 'w', encoding='utf-8') as fh:
                fh.write(src)
    return applied, refused


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('rows', help='JSON list of {id, vi[, en]}')
    ap.add_argument('--from', dest='exported', default=ex.OUT,
                    help='the exported to_translate.json (for rows without "en")')
    ap.add_argument('--repo', default=REPO)
    ap.add_argument('--dry-run', action='store_true')
    args = ap.parse_args(argv)
    with open(args.rows, encoding='utf-8') as fh:
        rows = json.load(fh)
    exported = {}
    if os.path.isfile(args.exported):
        with open(args.exported, encoding='utf-8') as fh:
            exported = {r['id']: r for r in json.load(fh)}
    applied, refused = apply_rows(rows, args.repo, exported=exported, dry_run=args.dry_run)
    if applied and not args.dry_run:
        # Record what is now translated, so the export does not list it again
        # until its English changes (export_for_translation.py, "WHAT COUNTS
        # AS DONE").
        now = dict(ex.manifest_units(args.repo))
        now.update(ex.data_units(ex.dump_author(os.path.join(args.repo, ex.AUTHOR_REL))))
        done = ex.load_done(args.repo)
        for uid in applied:
            if uid in now:
                done[uid] = ex.en_key(now[uid][0])
        ex.save_done(done, args.repo)
    print('%s %d row(s); refused %d' % ('would apply' if args.dry_run else 'applied',
                                         len(applied), len(refused)))
    for uid, why in refused:
        print('  REFUSED %s — %s' % (uid, why))
    return 1 if refused else 0


if __name__ == '__main__':
    sys.exit(main())
