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


DRAFT_FORMAT = 1
_RATE = re.compile(r'\b(?:rate|tỷ lệ|tarif)\b')
_MONEY = re.compile(r'\b(?:tiền|pay|payment|amount|uang|upah|biaya)\b')


def _counts_time(label):
    """A heading such as "Overtime hours (150%)" counts time, not money."""
    label = ' '.join(re.sub(r'\([^)]*\)|\d+(?:[.,]\d+)?\s*%', ' ', label).split())
    return bool(re.search(r'^(?:số |jumlah )?(?:giờ|ngày|jam|hari(?! raya))\b', label) or
                re.search(r'\b(?:hours?|days?)(?: worked| taken)?$', label) and not re.search(r'\bfor\b', label))


def normal(label):
    return unicodedata.normalize('NFC', ' '.join(label.casefold().split()))


def number(value):
    decimal = Decimal(str(value))
    return str(int(decimal)) if decimal == decimal.to_integral() else format(decimal, 'f').rstrip('0')


def value_kind(col, total=None):
    # Explicit choices survive later role changes. A monetary role always
    # wins over clues in the heading or in the workbook's cell styles.
    if col.get('manual_format') in ('hours', 'percentage'):
        return col['manual_format']
    role = col.get('role') or heading_role(col['label'], total)
    if total or col.get('total') or col.get('is_sum') or role in ('earning','deduction','net','employer_cost'):
        return 'currency'
    if col.get('sum_format'):
        return col['sum_format']
    label = normal(col.get('label', ''))
    if _counts_time(label):
        return 'hours'
    if '%' in label or re.search(r'\b(percent|percentage|persen)\b', label):
        return 'percentage'
    style = col.get('cell_format', col.get('number_format'))
    if _RATE.search(label):
        if style == 'percentage':
            return style
        if 'rate_fraction' in col:
            fraction = col['rate_fraction']
        else:
            values = list((col.get('monthly') or {}).values()) or [col.get('value')]
            fraction = all(type(v) in (int, float) and 0 <= v <= 1 for v in values)
        return 'percentage' if fraction else 'currency'
    if not _MONEY.search(label):
        if re.search(r'\b(hours?|giờ|jam|days?|ngày|hari)\b', label):
            return 'hours'
        if re.search(r'\b(count|headcount|số lượng|jumlah)\b', label):
            return 'integer'
    return style if style in ('hours', 'percentage', 'integer') else 'currency'


def heading_role(label, total=None):
    if total:
        return {'gross': 'earning', 'net': 'net', 'deductions': 'deduction',
                'employer_cost': 'employer_cost'}[total]
    label = normal(label)
    # Unit headings describe an input. A percentage beside an amount
    # (such as Insurance 8%) does not make it a rate.
    if _counts_time(label) or re.search(r'\b(?:rate|tỷ lệ|tarif)\s*%$', label):
        return 'info'
    if _RATE.search(label) and re.search(r'\b(?:tax|insurance|thuế|bảo hiểm|pajak|asuransi)\b', label):
        return 'info'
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


def _column_kind(column, source, newest):
    # One leftover formula cannot turn a mostly pasted older month into a rule.
    # Use the full reading, even if only some people were matched. The newest
    # month keeps its question: only the reviewer may drop its rule.
    if column['kind'] == 'mixed' and not newest:
        full = set(source['person_rows'] if 'person_rows' in source else (p['row'] for p in source['rows']))
        if len(full.intersection(column.get('typed_rows', ()))) * 2 > len(full):
            return 'typed'
    return column['kind']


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
                                  sources={}, typed_rows={}, different_rows={}, role=heading_role(c['label'], totals.get(col)),
                                  number_format=value_kind(c, totals.get(col)), total=totals.get(col), changed=[], detail=False)
                if c.get('manual_format'):
                    items[key]['manual_format'] = c['manual_format']
                if c.get('number_format'):
                    items[key]['cell_format'] = c['number_format']
            item = items[key]
            kind = _column_kind(c, source, item['month'] == month)
            item['sources'][month] = col
            if use == 'pay':
                mapping[col] = key
                if item['kind'] not in ('formula', 'mixed') or kind not in ('formula', 'mixed'):
                    continue
                if c.get('different_rows'):
                    item['different_rows'][month] = c['different_rows']
                if c.get('typed_rows'):
                    item['typed_rows'][month] = c['typed_rows']
        for person in source['rows']:
            rows.append(dict(month=month, person=source.get('matches', {}).get(str(person['row']), person['key']),
                             values={mapping[k]: v for k, v in person['values'].items() if k in mapping}))
    # Keep only the verdict, never a person's rate. All months must agree
    # that a heading without a percent sign contains fractions.
    for key, item in items.items():
        if _RATE.search(normal(item['label'])) and '%' not in item['label']:
            values = (r['values'][key] for r in rows if key in r['values'])
            first = next(values, None)
            item['rate_fraction'] = first is not None and 0 <= first <= 1 and all(0 <= v <= 1 for v in values)
            item['number_format'] = value_kind(item)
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
    """A sum and its parts must never both count towards pay."""
    lookup = {i['letter']: i for i in items.values() if i.get('letter')}
    additions = {}
    for letter, item in lookup.items():
        expr = item.get('formula', '')[1:]
        if re.fullmatch(r'SUM\([A-Z]+(?:,[A-Z]+)+\)', expr):
            expr = expr[4:-1].replace(',', '+')
        if re.fullmatch(r'[A-Z]+(?:[+-][A-Z]+)+', expr):
            additions[letter] = re.findall('([+-]?)([A-Z]+)', expr)
    for letter, parts in additions.items():
        item = lookup[letter]
        if item.get('total') == 'net' or item['role'] == 'net':
            for sign, ref in parts:
                child = lookup[ref]
                if not child.get('manual_role') and not child.get('total') and child['kind'] != 'fixed':
                    child['role'] = 'deduction' if sign == '-' else 'earning'
    for letter, parts in additions.items():
        item = lookup[letter]
        if (item.get('manual_role') or item['role'] == 'net' or
                any(sign == '-' or lookup[ref]['kind'] == 'fixed' for sign, ref in parts)):
            continue
        children = [lookup[ref] for _, ref in parts]
        formats = {value_kind(child) for child in children}
        if (not item.get('total') and formats <= {'hours', 'percentage', 'integer'}
                and not any(c.get('manual_role') and c['role'] != 'info' for c in children)):
            # A count or time total is information, not a second wage.
            item.update(role='info', sum_format=next(iter(formats)) if len(formats) == 1
                        else value_kind(item))
            continue
        item.pop('sum_format', None)
        band = 'deduction' if item.get('total') == 'deductions' or item['role'] == 'deduction' or all(
            lookup[ref]['role'] == 'deduction' for _,ref in parts) else 'earning'
        item.update(role='info', is_sum=True)
        for _, ref in parts:
            child = lookup[ref]
            if not child.get('manual_role') and not child.get('total') and not child.get('is_sum'):
                child.update(role=band, counted_in=item.get('label', letter))
    for item in lookup.values():
        if item.get('manual_role'):
            continue
        # A single tax column can also supply the total deductions.
        # Its pay role is still a deduction, not a second summary line.
        if item.get('total') == 'gross' or (item.get('total') == 'deductions' and
                (item.get('is_sum') or re.search(r'\b(total|tổng)\b', normal(item.get('label',''))))):
            item.update(role='info', is_sum=True)

    for item in lookup.values():
        item['number_format'] = value_kind(item)


def supported(col, source):
    """Never let selecting one person promote a minority formula."""
    full = source.get('person_rows', [p['row'] for p in source['rows']])
    matched = {p['row'] for p in source['rows']}
    main = set(col.get('formula_rows', ()))
    return (len(main) * 2 > len(full) and len(main & matched) >= MIN_PEOPLE
            and len(main & matched) * 2 > len(matched))


def prepare(sources, start, code_builder, fixed_name, check_time=lambda: None):
    """Plan letters before writing. Never reuse a removed rule's frozen letter."""
    check_time()
    items, rows = align(sources)
    fixed_keys = {}
    for src in sources:
        src['fixed'] = {}
        person_rows = set(src.get('person_rows', [p['row'] for p in src['rows']]))
        for c in src['columns']:
            check_time()
            key = src['map'].get(c['column'])
            if (not key or items[key]['kind'] not in ('formula', 'mixed')
                    or c['kind'] not in ('formula', 'mixed') or not supported(c, src)):
                continue
            for token, cell in c.get('fixed', {}).items():
                if type(cell.get('value')) not in (int, float) or token not in (c.get('relative') or ''):
                    continue
                # An absolute reference can point straight at a person's pay.
                row = int(re.search(r'\d+$', cell['cell'])[0])
                if row in person_rows and not cell.get('sheet'):
                    continue
                # The exact fixed token is part of the majority shape.
                # A neighbour on another sheet can be a person's name.
                label = cell['cell'] if cell.get('sheet') else cell.get('label') or fixed_name
                address = (normal(label), token)
                if address not in fixed_keys:
                    k = 'f' + str(len(fixed_keys) + 1)
                    fixed_keys[address] = k
                    items[k] = dict(key=k, label=label, address=cell['cell'], external=bool(cell.get('sheet')), state='converted',
                                    kind='fixed', monthly={}, value=cell['value'], month=src['month'], sources={},
                                    typed_rows={}, role='info', changed=[], detail=False)
                fixed = items[fixed_keys[address]]
                fixed['monthly'][src['month']] = cell['value']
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

    evidence = defaultdict(list)
    for src in sources:
        mapping = {ref: letters[k] for ref, k in src['map'].items()}
        fixed = {ref: letters[k] for ref, k in src['fixed'].items()}
        for col in src['columns']:
            check_time()
            key = src['map'].get(col['column'])
            if not key:
                continue
            item = items[key]
            if item['kind'] not in ('formula', 'mixed'):
                # The newest input always uses its own value in every month.
                continue
            main = item['month'] == src['month']
            shape = col.get('relative') or ''
            kind = _column_kind(col, src, main)
            if kind in ('formula', 'mixed'):
                try:
                    if not supported(col, src):
                        raise NeedsRule('minority')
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
                        if item.get('formula'):
                            item.setdefault('variants', {})[src['month']] = dict(
                                formula=expression, deps=deps, bands=bands)
                    used = set(col['formula_rows'])
                    for person in src['rows']:
                        pid = src.get('matches', {}).get(str(person['row']), person['key'])
                        evidence[key].append((pid, person['row'] in used, src['month']))
                except Exception as error:
                    if main:
                        item.update(state='needs', reason=str(error) if isinstance(error, NeedsRule) else 'function')
                        item['failed_shape'] = shape
                    elif item.get('failed_shape') != shape:
                        item['changed'].append(src['month'])
                        item.setdefault('unavailable', []).append(src['month'])
            elif not main:
                # Pasted values are evidence against the shared rule. A
                # genuinely unsupported formula is handled separately above.
                item.setdefault('typed_months', []).append(src['month'])
    graph = {i['letter']: i['deps'] for i in rules}
    for item in rules:
        if item['kind'] == 'same':
            # Only the evidence check below may propose a shared amount.
            item['kind'] = 'typed'
        item.pop('failed_shape', None)
        if 'formula' in item:
            facts = evidence[item['key']]
            people = {p for p, ok, m in facts}
            item['evidence'] = dict(people=len(people), matched_people=len(people - {p for p,ok,m in facts if not ok}),
                                    months=len({m for p,ok,m in facts}))
        if item['letter'] in ancestors(item['letter'], graph):
            item.update(state='needs', reason='cycle', deps=[])
            item.pop('formula', None)
            item.pop('evidence', None)
            item.pop('bands', None)
            item.pop('variants', None)
    for src in sources:
        month = src['month']
        local = for_month(items, month)
        graph = {i['letter']:i['deps'] for i in local.values() if 'letter' in i}
        for item in rules:
            if month in item.get('variants', {}) and item['letter'] in ancestors(item['letter'], graph):
                item['variants'].pop(month)
                item.setdefault('unavailable', []).append(month)
    used = dependencies(rules)
    items = {k:i for k,i in items.items() if i['kind'] != 'fixed' or i['letter'] in used}
    return items, rows


def dependencies(items):
    return {d for i in items for rule in [i, *i.get('variants', {}).values()] for d in rule['deps']}


def for_month(account, month):
    # Return independent top-level dictionaries. Never change the stored account.
    local = {}
    for key, item in account.items():
        current = dict(item, **item.get('variants', {}).get(month, {}))
        if 'letter' in item:
            current['number_format'] = value_kind(current)
        if month in item.get('monthly', {}):
            current['value'] = item['monthly'][month]
        if month in item.get('unavailable', ()):
            current.update(state='needs', reason='month')
        local[key] = current
    return local


def fix_months(item, months):
    # Pasted values provided no formula of their own. Follow a change to the
    # newest rule unless an earlier fix gave that month a different one.
    if item['month'] not in months:
        return set(months)
    latest = {k:item.get(k) for k in ('formula','deps','bands')}
    variants = item.get('variants', {})
    return set(months) | {m for m in item.get('typed_months', ())
                          if variants.get(m, latest) == latest}


def apply_fix(item, fix):
    # Materialise only the differences from the newest rule. An earlier
    # exact month (or an excluded one) must survive an accepted change.
    rules = {m:dict(formula=item['formula'], deps=item['deps'], bands=item.get('bands'))
             for m in item['sources']}
    rules.update(item.get('variants', {}))
    for m in fix_months(item, fix['months']):
        rules[m] = dict(formula=fix['formula'], deps=fix['deps'], bands=None)
    current = rules[item['month']]
    item.update(current, state='accepted', evidence=fix['evidence'])
    item['variants'] = {m:r for m,r in rules.items() if r != current}
    item['changed'] = sorted(set(item['variants']) | set(item.get('unavailable', ())))
    item.pop('suggestion', None)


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


def suggest(items, rows, fit, deadline=None):
    """Only propose a rule. The reviewer must accept it before it takes effect."""
    rules = [i for i in items.values() if 'letter' in i and i['kind'] != 'fixed']
    graph = {i['letter']: i['deps'] for i in rules}
    targets = [i for i in reversed(rules) if i['state'] == 'needs' or i['kind'] == 'typed']
    targets.sort(key=lambda i: (i['state'] != 'needs', not i.get('total'), i['role'] != 'deduction'))
    deadline = min(deadline or float("inf"), monotonic() + 20)
    for index, item in enumerate(targets):
        if item.get('reason') == 'minority':
            continue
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


def rule_words(item, account, tr, display=number):
    """Render only checked expressions. Never substitute names into executable code."""
    letters = {i['letter']: i for i in account.values() if 'letter' in i}
    if 'value' in item:
        return display(item['value'])
    if not item.get('formula'):
        return ''
    if item.get('bands'):
        return tr('Apply the rates below to %s') % letters[item['deps'][0]]['label']
    tokens = Tokenizer(item['formula']).items
    pos = 0

    def product(parts):
        text = ''.join(parts)
        if text.count(' × ') != 1 or any(op in text for op in (' + ', ' − ', ' ÷ ')):
            return text
        left, right = text.split(' × ')
        for rate, base in ((left, right), (right, left)):
            raw = rate.strip('()')
            if re.fullmatch(r'(?:0?\.\d+|\d+(?:\.\d+)?%)', raw):
                percent = number(Decimal(raw[:-1]) if raw.endswith('%') else Decimal(raw)*100)+'%'
                return tr('%s of %s') % (percent, base)
            if re.fullmatch(r'[1-9]\d*(?:\.\d+)?', raw):
                return tr('%s times %s') % (raw, base)
        return text

    def group():
        nonlocal pos
        args, parts = [], []
        while pos < len(tokens):
            t = tokens[pos]
            pos += 1
            if t.type == 'SEP' or t.subtype == 'CLOSE':
                args.append(product(parts))
                parts = []
                if t.subtype == 'CLOSE':
                    return args
            elif t.subtype == 'OPEN':
                a = group()
                f = t.value[:-1]
                if f == 'SUM':
                    parts.append('(' + ' + '.join(a) + ')' if len(tokens) > pos else ' + '.join(a))
                elif f in ('ROUND', 'ROUNDUP', 'ROUNDDOWN') and len(a) == 2:
                    digits = a[1].replace('−', '-').replace(' ', '')
                    how = {'ROUND': tr('rounded to'), 'ROUNDUP': tr('rounded up to'),
                           'ROUNDDOWN': tr('rounded down to')}[f]
                    unit = tr('whole numbers') if digits == '0' else (
                        display(10 ** -int(digits)) if re.fullmatch(r'-?\d', digits) else tr('%s decimal places') % digits)
                    parts.append('%s, %s %s' % (a[0], how, unit))
                elif f == 'IF' and len(a) == 3:
                    parts.append(tr('If %s, use %s, otherwise use %s') % tuple(a))
                elif f == 'MIN' and len(a) == 2:
                    parts.append(tr('the smaller of %s and %s') % tuple(a))
                elif f == 'MAX' and len(a) == 2:
                    parts.append(tr('the larger of %s and %s') % tuple(a))
                else:
                    parts.append(f + '(' + ', '.join(a) + ')')
            elif t.subtype == 'RANGE':
                ref = letters[t.value]
                parts.append(number(ref['value']) if ref['kind'] == 'fixed' else ref['label'])
            else:
                parts.append({'+': ' + ', '-': ' − ', '*': ' × ', '/': ' ÷ '}.get(t.value, t.value))
        return [product(parts)]

    try:
        result = group()[0]
        return re.sub(r'(?<![\w.])\d+(?:\.\d+)?(?![\w.])', lambda m: display(m[0]), result)
    except (KeyError, IndexError, ValueError, RecursionError):
        return tr('Check this rule with the formula team.')
