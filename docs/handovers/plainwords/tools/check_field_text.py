#!/usr/bin/env python3
"""PLAINWORDS P2a — check the plain field help written for the 11 screens'
manifests (data only; no database, no server).

    python3 docs/handovers/plainwords/tools/check_field_text.py          # exit 1 on a hard failure
    python3 docs/handovers/plainwords/tools/check_field_text.py pb_clock # one or more modules only

Every `<module>/learn_manifest.py` is plain data and is loaded by file path,
exactly as `docs/tutorial_poc/author/tools/export_manifests.py` loads them.
For every field of the P2a modules it asserts (HARD failures):
  * `plain`, `example`, `note` each have non-empty `en` and `vi`;
  * `note_kind` is one of mistake / know / do;
  * a derived field with `values` has a `values_when` entry for every value,
    in both languages (and names no value it does not have);
  * `choices_when` entries, `example_short` (when present) have both languages;
  * no "Odoo" (any case) in any of the new text, nor in `fill`;
  * no `en` text identical to its `vi`;
  * no sentence longer than MAX_WORDS words (either language);
  * no key written twice in one dict of the manifest file.
It also prints WARNINGS (never a failure) for payroll / system words in the
English that a novice may not know, when the same field does not seem to
explain them — to be reviewed by hand.
"""
import ast
import importlib.util
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(HERE))))

MODULES = ('pb_approval_config', 'pb_clock', 'pb_contracts', 'pb_dashboard', 'pb_formula_studio',
           'pb_govt_reports', 'pb_import', 'pb_new_hire', 'pb_pay', 'pb_payslip_review',
           'pb_records', 'pb_statutory', 'pb_time_hub', 'pb_people', 'pb_payrun_wizard', 'pb_payruns', 'pb_joining', 'pb_payrun_results', 'pb_timeoff', 'pb_hr_workforce', 'pb_mission', 'pb_today')
REQUIRED = ('plain', 'example', 'note')
OPTIONAL = ('example_short',)
NOTE_KINDS = ('mistake', 'know', 'do')
MAX_WORDS = 45
ODOO_RE = re.compile(r'odoo', re.IGNORECASE)
#: word -> regex; a hit in the English with no explanation nearby is a warning.
JARGON = {
    'deduction': r'\bdeductions?\b',
    'approver': r'\bapprovers?\b',
    'component': r'\bcomponents?\b',
    'scheme': r'\bschemes?\b',
    'compute': r'\bcomput(e|es|ed|ing)\b',
    'statutory': r'\bstatutory\b',
    'accrual': r'\baccruals?\b',
    'provision': r'\bprovisions?\b',
}
#: what an explanation of word W looks like, somewhere in the same field.
EXPLAIN = (r'{w}s? (is|are|means|mean) ', r'called (an? |the )?{w}', r'{w}s?, (which|that|meaning|the)',
           r'{w}s? \(', r'{w}s? —', r'{w}s?: ', r'(a|the) {w} is', r'each {w} is', r'{w}s? (here )?(is|are) (one|the|a|what)')


def load(module):
    path = os.path.join(REPO, module, 'learn_manifest.py')
    spec = importlib.util.spec_from_file_location('lm_%s' % module, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.MANIFESTS


def duplicate_keys(module):
    """A dict literal that names one key twice keeps only the last value, so
    an added `choices_when` beside an old one would silently drop text."""
    path = os.path.join(REPO, module, 'learn_manifest.py')
    with open(path, encoding='utf-8') as fh:
        tree = ast.parse(fh.read())
    out = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Dict):
            keys = [k.value for k in node.keys if isinstance(k, ast.Constant)]
            for key in sorted({k for k in keys if keys.count(k) > 1}):
                out.append('%s/learn_manifest.py:%d: the key %r is written twice in one dict'
                           % (module, node.lineno, key))
    return out


def sentences(text):
    for para in re.split(r'\n\s*\n', text or ''):
        # a full stop that ends a sentence: followed by a space and a capital,
        # a quote or a digit; "e.g." style abbreviations are rare here.
        for s in re.split(r'(?<=[.!?])["”)]?\s+(?=["“(]?[A-ZĐÀ-Ỹ0-9])', para.strip()):
            if s.strip():
                yield s.strip()


def texts(f):
    """Every new {en, vi} pair of one field, with its key path."""
    for key in REQUIRED + OPTIONAL:
        if isinstance(f.get(key), dict):
            yield key, f[key]
    for group in ('values_when', 'choices_when'):
        for value, pair in (f.get(group) or {}).items():
            yield '%s.%s' % (group, value), pair


def check_field(where, f):
    hard, warn = [], []
    for key in REQUIRED:
        pair = f.get(key)
        if not isinstance(pair, dict):
            hard.append('%s: %s is missing' % (where, key))
            continue
    if f.get('note_kind') not in NOTE_KINDS:
        hard.append('%s: note_kind %r is not one of %s' % (where, f.get('note_kind'), NOTE_KINDS))
    if f.get('derived') and f.get('values'):
        vw = f.get('values_when') or {}
        for value in f['values']:
            if value not in vw:
                hard.append('%s: values_when has no entry for "%s"' % (where, value))
        for value in vw:
            if value not in f['values']:
                hard.append('%s: values_when names "%s", which is not one of its values' % (where, value))
    if 'values_when' in f and not f.get('derived'):
        hard.append('%s: values_when on a non-derived field (use choices_when)' % where)
    for path, pair in texts(f):
        if not isinstance(pair, dict):
            hard.append('%s: %s must be {en, vi}' % (where, path))
            continue
        en, vi = pair.get('en'), pair.get('vi')
        for lang, v in (('en', en), ('vi', vi)):
            if not isinstance(v, str) or not v.strip():
                hard.append('%s: %s has no %s text' % (where, path, lang))
                continue
            if ODOO_RE.search(v):
                hard.append('%s: %s (%s) says "Odoo"' % (where, path, lang))
            for s in sentences(v):
                n = len(s.split())
                if n > MAX_WORDS:
                    hard.append('%s: %s (%s) has a %d-word sentence: "%s…"'
                                % (where, path, lang, n, s[:70]))
        if isinstance(en, str) and isinstance(vi, str) and en.strip() == vi.strip():
            hard.append('%s: %s has the same text in en and vi' % (where, path))
    if 'fill' in f and (not isinstance(f['fill'], str) or ODOO_RE.search(f['fill'])):
        hard.append('%s: fill must be a plain string without the brand word' % where)
    # jargon: warn when the English uses a word the field never explains
    en_all = ' '.join(p.get('en') or '' for _k, p in texts(f) if isinstance(p, dict))
    low = en_all.lower()
    for word, rx in JARGON.items():
        if re.search(rx, low):
            explained = any(re.search(pat.format(w=word), low) for pat in EXPLAIN)
            if not explained:
                warn.append('%s: uses "%s" — check it is explained in plain words' % (where, word))
    return hard, warn


def main(argv):
    modules = [m for m in argv if m in MODULES] or list(MODULES)
    hard, warn, count = [], [], 0
    per = []
    for module in modules:
        n = 0
        hard += duplicate_keys(module)
        for screen, man in load(module).items():
            for f in man.get('fields') or ():
                n += 1
                h, w = check_field('%s/%s.%s' % (module, screen, f.get('key')), f)
                hard += h
                warn += w
        per.append('%-20s %3d fields' % (module, n))
        count += n
    for line in per:
        print(line)
    for w in warn:
        print('WARNING', w)
    for h in hard:
        print('FAIL', h)
    print('%d fields in %d modules: %d hard failure(s), %d warning(s)'
          % (count, len(modules), len(hard), len(warn)))
    return 1 if hard else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
