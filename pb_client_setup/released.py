"""Read answers from 19.0.10.0.1 without using today's editable headings."""
import hashlib
import json
import unicodedata
from functools import lru_cache
from pathlib import Path


@lru_cache(maxsize=1)
def labels():
    # Frozen from data/{more_,}questions.xml, question_editor, answers.xml
    # and the two translation catalogues on the released branch.
    return json.loads(Path(__file__).with_name('released_labels.json').read_text(encoding='utf-8'))


def value_key(value):
    """Older files cannot update this mark when replacing a current numbered table."""
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest() if value else False


def numbered(value):
    return isinstance(value, dict) and any(
        isinstance(row, dict) and any(str(k).isdecimal() for k in row)
        for row in value.get('rows') or [])


def role_key(env, options, label):
    """Match a translated role only if all matching names identify one key."""
    def normal(name):
        return unicodedata.normalize('NFC', name.strip().casefold()) if isinstance(name, str) else ''

    wanted = normal(label)
    if not wanted:
        return None
    roles = env['biz.approval.role'].sudo().search([('key', 'in', list(options))])
    matches = {role.key for lang in {'en_US', *dict(env['res.lang'].get_installed())}
               for role in roles.with_context(lang=lang) if normal(role.name) == wanted}
    return next(iter(matches)) if len(matches) == 1 else None


def earlier_text(bank, value, lang):
    if not isinstance(value, dict):
        return ''
    data = labels().get(lang, labels()['en_US'])
    names = data['labels']
    columns = data['columns'].get(bank, [])
    options = {**data['choices']['default'], **data['choices'].get(bank, {})}
    choice = value.get('choice') if isinstance(value.get('choice'), str) else ''
    words = value.get('words')
    if choice in options and words:
        # The old form posted the hidden free-text box even after a switch.
        words = f"{names['other']}: {words}"
    parts = [names['other'] if choice == 'other' else options.get(choice, ''), words]
    if value.get('statement') and value['statement'] != value.get('words'):
        parts.append(value['statement'])
    rows = value.get('rows') or []
    if bank == 'EX-05' and not isinstance(value.get('rows'), list):
        rows = [value]
    for row in rows:
        if not isinstance(row, dict):
            continue
        if bank == 'EX-05':
            # The original table used numbered columns. The later editor
            # also stored record IDs and switches, which are not cost names.
            if 'name' in row or '0' not in row:
                name = row.get('name') or row.get('old')
                if isinstance(name, str) and name.strip():
                    parts.append(f'{columns[0]}: {name.strip()}')
                continue
            row = {str(i): row.get(str(i)) for i in range(len(columns))}
            status = str(row['2']).strip().casefold()
            if status in ('0', '1', 'false', 'true', 'no', 'yes'):
                row['2'] = options['yes' if status in ('1', 'true', 'yes') else 'no']
        cells = []
        if bank == 'WF-01':
            fields = data['shifts']
            if 'break' not in row and 'break_minutes' not in row:
                row = dict(row, **{'break': 0})
        elif bank == 'WF-07':
            fields = {'who': '', 'from': names['from'], 'to': names['to'], 'outcome': ''}
        elif 'kind' in row:
            fields = dict(kind='', name=names['name'], amount=names['amount'], currency=names['currency'])
        elif any(str(k).isdecimal() for k in row):
            fields = {str(i): label for i, label in enumerate(columns)}
        else:
            continue  # Never print internal ids from a current, unfinished draft.
        for key in [*fields, *sorted(row.keys() - fields.keys())]:
            raw = row.get(key)
            if type(raw) not in (str, int, float) or raw == '':
                continue
            if key in ('kind', 'outcome'):
                raw = data[key].get(raw, '')
            if key == 'who':
                raw = names.get(raw, '')
            if raw != '':
                cells.append(f'{fields[key]}: {raw}' if fields.get(key) else str(raw))
        if cells:
            if bank == 'WF-07':
                cells.insert(-1, names['minutes'])
            parts.append(', '.join(cells))
    return ' · '.join(filter(None, parts))


def answer_changed(original, accepted):
    # Earlier choice answers could include a comment beside a fixed choice.
    # The review form submits just that choice. "Other" needs its actual text.
    def meaning(value):
        if value.get('choice') and value['choice'] != 'other':
            return {k: v for k, v in value.items() if k != 'words'}
        if isinstance(value.get('rows'), list) and all(isinstance(r, dict) for r in value['rows']):
            return dict(value, rows=[{k: v for k, v in row.items() if v != ''} for row in value['rows']])
        return value

    return meaning(original or {}) != meaning(accepted or {})


def released_upgrade(version):
    # All migration stages receive the version installed before this upgrade.
    return bool(version and tuple(map(int, version.split('.')[:3])) < (19, 0, 11))
