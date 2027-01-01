"""Prepare a draft from matched rows, without executing workbook formulas.

Sources are newest first. Keys are internal, local to a build. The account
keeps one source-column map per month so replay can load the exact same inputs.
"""
from collections import Counter, defaultdict
from decimal import Decimal
from io import BytesIO
import math
import re
import unicodedata
from time import monotonic

from openpyxl import load_workbook
from openpyxl.formula import Tokenizer
from openpyxl.utils import column_index_from_string, get_column_letter, range_boundaries


def normal(label):
    return unicodedata.normalize('NFC', ' '.join(label.casefold().split()))


def number(value):
    decimal = Decimal(str(value))
    return str(int(decimal)) if decimal == decimal.to_integral() else format(decimal, 'f')


def heading_role(label, total=None):
    if total:
        return {'gross': 'earning', 'net': 'net', 'deductions': 'deduction',
                'employer_cost': 'employer_cost'}[total]
    label = normal(label)
    for role, words in [
        ('employer_cost', r'employer|company cost|công ty đóng|doanh nghiệp|pemberi kerja|perusahaan'),
        ('deduction', r'deductions?|withheld|tax|insurance|khấu trừ|thuế|bảo hiểm|potongan|pajak|bpjs'),
        ('earning', r'earnings?|basic|salary|bonus|allowances?|overtime|lương|phụ cấp|thưởng|thu nhập|gaji|tunjangan|lembur'),
    ]:
        if re.search(r'\b(?:' + words + r')\b', label):
            return role
    return 'info'


class NeedsRule(ValueError):
    """A safe reason key. Do not send a parser exception to a browser."""


def align(sources):
    """Match repeated headings by occurrence within their group and origin."""
    items, by_name, rows = {}, {}, []
    for source in sources:
        seen = Counter()
        mapping = source['map'] = {}
        month = source['month']
        columns = {c['column']: c for c in source['columns']}
        totals = {key: role for role, key in source['totals'].items()}
        for view in source['review']:
            col = view['column']
            c = columns.get(col, view)
            kind = c['kind']
            use = view['use']
            if kind in ('private', 'empty', 'text', 'unchecked') or (use == 'pay' and (col not in columns or kind == 'detail')):
                use = 'leave_out'
            identity = (normal(c['label']), normal(c.get('source_sheet', '')), use)
            seen[identity] += 1
            key = by_name.setdefault((identity, seen[identity]), str(len(by_name) + 1))
            if key not in items:
                state = {'pay': 'converted', 'detail': 'detail'}.get(use, 'left')
                items[key] = dict(key=key, label=c['label'], state=state, kind=kind, month=month,
                                  sources={}, typed_rows={}, role=heading_role(c['label'], totals.get(col)),
                                  total=totals.get(col), changed=[], detail=False)
            item = items[key]
            item['sources'][month] = col
            if use == 'pay':
                mapping[col] = key
                if c.get('typed_rows'):
                    item['typed_rows'][month] = c['typed_rows']
        for person in source['rows']:
            rows.append(dict(month=month, person=source.get('matches', {}).get(str(person['row']), person['key']),
                             values={mapping[k]: v for k, v in person['values'].items() if k in mapping}))
    return items, rows


def _ref(token):
    sheet, bang, ref = token.rpartition('!')
    return sheet.strip("'").replace("''", "'") + bang + ref.upper()


def translate(formula, mapping, fixed):
    """Convert reader references to frozen scheme letters, never drop a key."""
    if not formula or '[' in formula or '&' in formula or '"' in formula:
        raise NeedsRule('text' if formula and ('&' in formula or '"' in formula) else 'reference')
    output, deps = ['='], set()
    for token in Tokenizer(formula).items:
        value = token.value
        if token.type == 'WHITE-SPACE':
            continue
        if token.subtype == 'RANGE':
            ref = _ref(value)
            if ref in fixed:
                value = fixed[ref]
            elif ref in mapping:
                value = mapping[ref]
            elif re.fullmatch('[A-Z]{1,3}:[A-Z]{1,3}', ref) and output[-1] in (
                    'SUM(', 'MIN(', 'MAX(', 'AVERAGE('):
                start, end = [column_index_from_string(k) for k in ref.split(':')]
                if not 0 <= end - start < 300:
                    raise NeedsRule('reference')
                letters = [mapping.get(get_column_letter(j)) for j in range(start, end + 1)]
                if not all(letters):
                    raise NeedsRule('reference')
                value = ','.join(letters)
            else:
                raise NeedsRule('reference')
            deps.update(value.split(','))
        elif token.type == 'FUNC' and token.subtype == 'OPEN':
            value = value.upper()
            if value in ('VLOOKUP(', 'BRACKET(', 'SUMIF(', 'SUMIFS(', 'ROW(', 'SUBTOTAL('):
                raise NeedsRule('lookup' if value == 'VLOOKUP(' else 'function')
        elif token.type == 'OPERAND' and token.subtype != 'NUMBER':
            raise NeedsRule('text')
        elif token.type in ('ARRAY', 'WSPACE') or value == ';':
            raise NeedsRule('function')
        output.append(value)
    return ''.join(output), sorted(deps)


# BRACKET computes a cumulative amount. A single rate lookup is a step
# function, not that amount. Require both rate and quick deduction, from
# the very same table with the very same lookup key, and prove each band.
_PROGRESSIVE = re.compile(
    r"=([A-Z]{1,3})\*VLOOKUP\(\1,((?:'[^']+'|[\w.]+)!\$?[A-Z]{1,3}\$?\d+:\$?[A-Z]{1,3}\$?\d+),2,(?:TRUE|1)\)"
    r"-VLOOKUP\(\1,\2,3,(?:TRUE|1)\)", re.I)


def brackets(formula, raw, mapping, driver_values):
    match = _PROGRESSIVE.fullmatch(formula)
    if not match or match[1] not in mapping or not driver_values or min(driver_values) < 0:
        raise NeedsRule('lookup')
    title, address = match[2].rsplit('!', 1)
    a, b, c, d = range_boundaries(address)
    if c-a != 2 or not 0 <= d-b < 200 or d > 10000:
        raise NeedsRule('lookup')
    book = load_workbook(BytesIO(raw), read_only=True, data_only=True, keep_links=False)
    try:
        sheet = book[title.strip("'")]
        bands = []
        base = 0
        for lower, rate, offset in sheet.iter_rows(min_row=b, max_row=d, min_col=a, max_col=c, values_only=True):
            if not all(type(v) in (float, int) and math.isfinite(v) for v in (lower, rate, offset)):
                raise NeedsRule('lookup')
            if (not 0 <= rate <= 1 or round(rate, 6) != rate or round(lower, 2) != lower
                    or (not bands and lower != 0) or (bands and lower <= bands[-1][0])):
                raise NeedsRule('lookup')
            if bands:
                base += (lower - bands[-1][0]) * bands[-1][1]
            if abs(lower * rate - offset - base) > 0.000001:
                raise NeedsRule('lookup')
            bands.append((lower, rate))
        if len(bands) != d-b+1:
            raise NeedsRule('lookup')
        return mapping[match[1]], bands
    finally:
        book.close()


def suggestion_formula(s, letters):
    args = [letters[k] for k in s['columns']]
    kind = s['kind']
    if kind == 'constant':
        expr = number(s['value'])
    elif kind == 'equal':
        expr = args[0]
    elif kind == 'sum':
        expr = ''.join(('+' if sign > 0 else '-') + col for sign, col in zip(s['signs'], args)).lstrip('+')
    else:
        base = args[0]
        if kind == 'cap':
            base = 'MIN(%s,%s)' % (base, number(s['cap']))
        elif kind == 'floor':
            base = 'MAX(0,%s-(%s))' % (base, number(s['floor']))
        expr = '(%s)*%s' % (number(s['rate']), base)
    rounding = s.get('rounding')
    if rounding:
        function = {'nearest': 'ROUND', 'up': 'ROUNDUP', 'down': 'ROUNDDOWN'}[rounding['mode']]
        expr = '%s(%s,%s)' % (function, expr, -round(math.log10(rounding['unit'])))
    return '=' + expr


def ancestors(key, graph):
    reached, pending = set(), list(graph.get(key, ()))
    while pending:
        node = pending.pop()
        if node not in reached:
            reached.add(node)
            pending.extend(graph.get(node, ()))
    return reached


def arithmetic_roles(items):
    """Only infer from direct, signed additions, never a multiplier or divisor."""
    lookup = {i['letter']: i for i in items.values() if i.get('letter')}
    for item in items.values():
        role = item.get('total')
        expression = item.get('formula', '')[1:]
        if not role:
            continue
        if re.fullmatch(r'SUM\([A-Z]+(?:,[A-Z]+)*\)', expression):
            expression = expression[4:-1].replace(',', '+')
        if not re.fullmatch(r'[A-Z]+(?:[+-][A-Z]+)*', expression):
            continue
        for sign, letter in re.findall('([+-]?)([A-Z]+)', expression):
            child = lookup.get(letter)
            if not child or child.get('total') or child.get('manual_role') or child['kind'] == 'fixed':
                continue
            if role == 'net':
                child['role'] = 'deduction' if sign == '-' else 'earning'
            elif sign != '-':
                child['role'] = item['role']
                child['detail'] = True


def prepare(sources, start, code_builder, fixed_name):
    """Plan letters before writing. Never reuse a removed rule's frozen letter."""
    items, rows = align(sources)
    fixed_keys = {}
    for src in sources:
        src['fixed'] = {}
        person_rows = set(src.get('person_rows', [p['row'] for p in src['rows']]))
        for c in src['columns']:
            key = src['map'].get(c['column'])
            if not key or c['kind'] not in ('formula', 'mixed'):
                continue
            for token, cell in c.get('fixed', {}).items():
                if type(cell.get('value')) not in (int, float) or token not in (c.get('relative') or ''):
                    continue
                # An absolute reference can point straight at a person's pay.
                row = int(re.search(r'\d+$', cell['cell'])[0])
                if row in person_rows and not cell.get('sheet'):
                    continue
                address = (normal(cell.get('label') or ''), token)
                if address not in fixed_keys:
                    k = 'f' + str(len(fixed_keys) + 1)
                    fixed_keys[address] = k
                    items[k] = dict(key=k, label=cell.get('label') or fixed_name, state='converted',
                                    kind='fixed', value=cell['value'], month=src['month'], sources={},
                                    typed_rows={}, role='info', changed=[], detail=False)
                fixed = items[fixed_keys[address]]
                fixed['sources'][src['month']] = token
                if fixed['value'] != cell['value'] and src['month'] not in fixed['changed']:
                    fixed['changed'].append(src['month'])
                src['fixed'][token] = fixed['key']
    rules = [i for i in items.values() if i['state'] == 'converted']
    letters = {}
    for item in rules:
        start += 1
        letter = get_column_letter(start)
        # The scheme editor reserves ZA, ZB and the rest of Z* for constants.
        while len(letter) > 1 and letter.startswith('Z'):
            start += 1
            letter = get_column_letter(start)
        letters[item['key']] = letter
    codes = set()
    for item in rules:
        key = item['key']
        code = code_builder(item['label'], codes, reserved=letters.values())
        item.update(letter=letters[key], code=code, deps=[])
        codes.add(code)

    for src in sources:
        mapping = {ref: letters[k] for ref, k in src['map'].items()}
        fixed = {ref: letters[k] for ref, k in src['fixed'].items()}
        for col in src['columns']:
            key = src['map'].get(col['column'])
            if not key:
                continue
            item = items[key]
            main = item['month'] == src['month']
            shape = col.get('relative') or ''
            kind = col['kind']
            if kind in ('formula', 'mixed'):
                try:
                    if 'VLOOKUP(' in shape:
                        driver = shape[1:].partition('*')[0]
                        values = [p['values'][driver] for p in src['rows'] if driver in p['values']]
                        letter, bands = brackets(shape, src['raw'](), mapping, values)
                        expression, deps = '=BRACKET(BAND%s,%s)' % (key, letter), [letter]
                        if main:
                            item['bands'] = bands
                    else:
                        expression, deps = translate(shape, mapping, fixed)
                        bands = None
                    if not set(deps).intersection(mapping.values()):
                        # A literal or a fixed cell alone can be one person's
                        # pay. Test the saved results like other typed inputs.
                        raise NeedsRule('reference')
                    if main:
                        item.update(formula=expression, deps=deps)
                    elif expression != item.get('formula') or bands != item.get('bands'):
                        item['changed'].append(src['month'])
                except Exception as error:
                    if main:
                        item.update(state='needs', reason=str(error) if isinstance(error, NeedsRule) else 'function')
                        item['failed_shape'] = shape
                    elif item.get('failed_shape') != shape:
                        item['changed'].append(src['month'])
            elif not main and item['kind'] in ('formula', 'mixed'):
                item['changed'].append(src['month'])
            elif not main and item['kind'] == 'same' and kind != 'same':
                item['changed'].append(src['month'])
    graph = {i['letter']: i['deps'] for i in rules}
    for item in rules:
        if item['kind'] == 'same':
            # Only the evidence check below may propose a shared amount.
            item['kind'] = 'typed'
        item.pop('failed_shape', None)
        if item['letter'] in ancestors(item['letter'], graph):
            item.update(state='needs', reason='cycle', deps=[])
            item.pop('formula', None)
            item.pop('bands', None)
    # Do not retain a value used only by a rejected or older formula.
    used = {dep for i in rules for dep in i['deps']}
    items = {k:i for k,i in items.items() if i['kind'] != 'fixed' or i['letter'] in used}
    return items, rows


MIN_PEOPLE = 10


def _evidence(rows, flags):
    """Repeated months cannot turn a small group into ten people.

    Count a person as a match only when all of their checked rows agree.
    Require at least one month with ten distinct successful matches too.
    """
    people, missed = set(), set()
    matches = defaultdict(set)
    for row, ok in zip(rows, flags):
        person = row['person']
        people.add(person)
        if ok:
            matches[row['month']].add(person)
        else:
            missed.add(person)
    if max(map(len, matches.values()), default=0) < MIN_PEOPLE or len(people - missed) < MIN_PEOPLE:
        return None
    return dict(people=len(people), matched_people=len(people - missed))


def suggest(items, rows, fit):
    """Only propose a rule. The reviewer must accept it before it takes effect."""
    rules = [i for i in items.values() if 'letter' in i and i['kind'] != 'fixed']
    graph = {i['letter']: i['deps'] for i in rules}
    targets = [i for i in reversed(rules) if i['state'] == 'needs' or i['kind'] == 'typed']
    targets.sort(key=lambda i: (i['state'] != 'needs', not i.get('total'), i['role'] != 'deduction'))
    deadline = monotonic() + 20
    for index, item in enumerate(targets):
        key = item['key']
        relevant = [r for r in rows if r['month'] in item['sources']]
        by_month = defaultdict(set)
        amounts = set()
        for row in relevant:
            if key in row['values']:
                by_month[row['month']].add(row['person'])
                amounts.add(row['values'][key])
        largest = max(map(len, by_month.values()), default=0)
        if largest < MIN_PEOPLE:
            item['too_few'] = largest
            continue
        if len(amounts) == 1:
            if not all(key in r['values'] for r in relevant):
                continue
            proposal = dict(kind='constant', value=next(iter(amounts)), columns=[], rounding=None,
                            total=len(relevant), matched=len(relevant), unmatched=0, months=len(by_month))
            flags = [True] * len(relevant)
        else:
            # Prefer likely results over inputs and avoid circular suggestions.
            inputs = [i['key'] for i in rules if i != item and item['letter'] not in ancestors(i['letter'], graph)
                      and (not i.get('total') or item.get('total') == 'net')]
            share = (deadline - monotonic()) / (len(targets) - index)
            if share <= 0:
                item['timeout'] = True
                continue
            answer = fit.suggest_rule(relevant, key, columns=inputs, seconds=min(5, share), deadline=deadline)
            if answer.get('status'):
                item['timeout'] = True
            proposal = answer.get('suggestion')
            # A 95% fit is insufficient for a shared amount. Never copy a
            # frequent individual amount over an exception in another month.
            if not proposal or proposal['kind'] == 'constant':
                continue
            proposal.pop('description', None)
            item['ambiguous'] = bool(answer.get('warnings'))
            flags = fit.matching_rows(proposal, relevant, key)
        evidence = _evidence(relevant, flags)
        if evidence:
            graph[item['letter']] = [items[k]['letter'] for k in proposal['columns']]
            item.update(state='waiting', suggestion=dict(proposal, **evidence))
