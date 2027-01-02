"""Plain replay comparisons. Only the private line stores file and rebuilt cells.

Keys are draft column IDs, not workbook letters. A failed rule poisons all
dependants, including totals. Never treat the engine's fallback zero as money.
"""
from collections import defaultdict
from statistics import median
from math import isfinite

TOTALS = ('gross', 'deductions', 'net')


def columns(account):
    return {k:i for k,i in account.items() if 'letter' in i}


def source_values(account, month, person):
    cells = person['values']
    return {k: cells[i['sources'][month]] for k,i in columns(account).items()
            if i['kind'] != 'fixed' and i['sources'].get(month) in cells}


def pasted_values(account, month, values):
    # A blank or dash is zero in a pasted result. Gross, deductions and net
    # still require evidence and must never be inferred from an empty cell.
    blanks = {k:0 for k,i in account.items() if month in i.get('typed_months', ())
              and i.get('total') not in TOTALS and k not in values}
    return {**values, **blanks} if blanks else values


def tolerance(item, comparison, rounding, expected=0, actual=0):
    kind = item.get('number_format', 'currency')
    if kind == 'hours':
        kind = 'percentage'
    if kind == 'currency':
        return min(1, rounding / 2 + 1e-9 * max(abs(expected), abs(actual)))
    limit = comparison.default_tolerance(kind)
    unit = 1 if kind == 'integer' else limit
    return limit + max(unit / 2, 1e-9 * max(abs(expected), abs(actual)))


def difference(result, key):
    expected, rebuilt = result.get('isolated', {}).get(key, result['pairs'][key])
    return expected - rebuilt


def same_difference(original, current, item, rounding):
    unit = {'integer':1, 'hours':.0001, 'percentage':.0001}.get(item.get('number_format'), min(1, rounding))
    return original is not None and original * current >= 0 and (original == current or abs(original - current) < unit)


def carry_notes(old, result, account, rounding):
    # A resolved difference needs neither a note nor a review message.
    kept, changed = {}, 0
    for key in result['roots']:
        item = account.get(key, {})
        ref = item.get('sources', {}).get(result['month'], key)
        if ref in old:
            if same_difference(old[ref].get('difference'), difference(result, key), item, rounding):
                kept[ref] = old[ref]  # Keep the original gap to prevent cumulative drift.
            else:
                changed += 1
    return kept, changed


def total_groups(rules, month):
    # Use exactly these bands for both replay and the signed payslip lines.
    roles = {i['total']:k for k,i in rules.items() if i.get('total') and month in i['sources']}
    groups = {}
    for total, role in (('gross','earning'), ('deductions','deduction')):
        parts = {k for k,i in rules.items() if i['role'] == role and not i.get('detail')
                 and not i.get('total') and month in i['sources']}
        own = roles.get(total)
        # Use the scheme's own worked-out gross. A typed total is a
        # comparison target, never an input to its own reconstruction.
        if own and (rules[own]['column_type'] != 'input' and total == 'gross' or not parts):
            parts = {own}
        groups[total] = parts
    return roles, groups


def payslip_roles(account, month):
    # The product adds every non-detail earning or deduction. Preserve
    # the role on its components but never add both a total and its parts.
    roles, groups = total_groups(account, month)
    for total, role in (('gross','earning'), ('deductions','deduction')):
        own = roles.get(total)
        if own and account[own]['role'] == 'info' and account[own].get('is_sum'):
            account[own]['role'] = role
        for key, item in account.items():
            if item['role'] == role:
                item['detail'] = key not in groups[total]


def compare(account, month, row, expected, results, errors, comparison, local,
            signed_rule, rounding=1):
    """local contains rule results on the file's own inputs, by column key.
    Keep actual results for the payroll totals and isolated results for diagnosis.
    """
    rules = columns(account)
    original = expected
    expected = pasted_values(rules, month, original)
    blank_results = expected.keys() - original.keys()
    letters = {i['letter']: k for k,i in rules.items()}
    deps = {k:{letters[d] for d in i['deps']} for k,i in rules.items()}
    failures = set(errors)
    amounts = {}
    for k, i in rules.items():
        v = results.get(i['code'])
        if type(v) not in (float, int) or not isfinite(v):
            failures.add(k)
        else:
            amounts[k] = v
        if (i['state'] == 'needs' or i['state'] == 'waiting' and i.get('reason')) and month in i['sources']:
            failures.add(k)
    wanted = {k:v for k,v in expected.items() if rules[k]['column_type'] != 'input'}
    roles, groups = total_groups(rules, month)
    deps.update(groups)
    gross, _, net = (roles.get(k) for k in TOTALS)
    net_rule = next((k for k,i in rules.items() if i['role'] == 'net' and
                    i['column_type'] != 'input' and month in i['sources']), None)
    deps['net'] = {net_rule} if net_rule else {'gross', 'deductions'}
    parts = groups['deductions']
    file_parts = [expected.get(k, 0) for k in parts]
    signed = signed_rule(expected.get(gross, 0), expected.get(net, 0),
                         sum(file_parts), sum(map(abs, file_parts)), bool(parts),
                         gross in expected, net in expected)

    def deductions(values):
        vals = [values.get(k, 0) for k in parts]
        return sum(vals) if signed else sum(map(abs, vals))

    amounts['gross'] = sum(amounts.get(k, 0) for k in groups['gross'])
    amounts['deductions'] = deductions(amounts)
    amounts['net'] = amounts.get(net_rule, 0) if net_rule else amounts['gross'] - amounts['deductions']
    for name in TOTALS:
        key = roles.get(name)
        if key in expected:
            wanted[name] = abs(expected[key]) if name == 'deductions' and not signed else expected[key]
        elif key:
            failures.add(key)
        elif name == 'deductions' and parts and parts <= expected.keys():
            wanted[name] = deductions(expected)
        elif name == 'deductions' and gross in expected and net in expected:
            wanted[name] = expected[gross] - expected[net]
    # A total backed by one calculated column already has a check on that
    # column. Other totals must reconcile independently with the file parts.
    file_inputs = dict(amounts, **expected)
    isolated = dict(amounts, **local)
    isolated['gross'] = sum(file_inputs[k] for k in groups['gross'] if k in file_inputs)
    isolated['deductions'] = deductions(file_inputs)
    isolated['net'] = (file_inputs.get(net_rule, 0) if net_rule else
                       wanted.get('gross', isolated['gross']) - wanted.get('deductions', isolated['deductions']))
    blocked = set(failures)
    while True:
        more = {k for k, inputs in deps.items() if inputs & blocked} - blocked
        if not more:
            break
        blocked.update(more)
    pairs = {k:[v, amounts[k]] for k,v in wanted.items() if k not in blocked}
    targets = {k:v[0] for k,v in pairs.items()}

    def differences(values):
        # A blank is zero; allow only binary noise.
        limits = {k:1e-6 if k in blank_results else tolerance(rules.get(k, {}), comparison, rounding, v, values[k])
                  for k,v in targets.items()}
        return comparison.compare_values(targets, values, limits)

    diffs = differences(amounts)
    roots = {d['code'] for d in differences(isolated)}
    # A missing upstream check must never leave an unexplained difference
    # with no way for the reviewer to inspect it.
    if diffs and not roots:
        roots.update(d['code'] for d in diffs)
    # Do not require two notes for one total that is also a formula column.
    for name, key in roles.items():
        if name in roots and key in roots and isolated[name] == isolated[key] and targets[name] == targets[key]:
            roots.remove(name)
    complete = set(TOTALS) <= pairs.keys()
    pasted = {k for k,i in rules.items() if month in i.get('typed_months', ())}
    proven = (pasted & pairs.keys()) - roots - {d['code'] for d in diffs}
    return dict(typed_matches=sorted(proven), pairs=pairs, isolated={k:[a, isolated[k]] for k,a in targets.items()
                                       if isolated[k] != amounts[k]}, roots=sorted(roots),
                errors=sorted(failures), matched=complete and not (roots or diffs or failures), complete=complete)


def checklist(rows, months, unreviewed, errors, complete):
    matches = sum(state == 'match' for _,state,_ in rows)
    exceptions = sum(state == 'exception' and bool(note) for _,state,note in rows)
    left = [p for p,s,n in rows if s != 'match' and not (s == 'exception' and n)]
    return dict(people=len(rows), matched=matches, exceptions=exceptions,
                left=len(left), leftPeople=len(set(left)), unreviewed=unreviewed,
                rules_ok=not errors, totals_ok=complete, months=months,
                ready=bool(months and rows and complete and not (errors or left or unreviewed)))


def fixes(item, lines, fit, scheme, account):
    """Find a common change from all checked rows, not a single example."""
    key = item['key']
    expr = item.get('formula')
    if not expr or item.get('bands'):
        return None
    pairs = [line['pairs'][key] for line in lines if key in line['pairs']]
    limit = item.get('tolerance', fit._default_tolerance('currency'))
    def matches(a, b):
        if 'rounding_unit' in item and item.get('number_format', 'currency') == 'currency':
            return abs(a-b) <= min(1, limit + 1e-9 * max(abs(a), abs(b)))
        if 'rounding_unit' in item:
            unit = item['rounding_unit']
            return abs(a-b) <= limit + max(0, 1e-9 * max(abs(a), abs(b)) - unit / 2)
        return abs(a-b) <= limit

    gaps = [b-a for a,b in pairs if not matches(a,b)]
    if not gaps:
        return None
    if max(map(abs, gaps)) < 1000:
        for digits in (2, 0, -1, -2, -3):
            for mode, fn in (('nearest','ROUND'), ('up','ROUNDUP'), ('down','ROUNDDOWN')):
                if all(matches(a,fit._ROUND[mode](b, digits)) for a,b in pairs):
                    return dict(kind='round', mode=mode, unit=10**-digits,
                                formula='=%s(%s,%s)' % (fn, expr[1:], digits), deps=item['deps'])
    letters = {k:i['letter'] for k,i in columns(account).items()}
    drivers = [k for k,v in letters.items() if v in item['deps'] and account[k]['kind'] != 'fixed']
    if not drivers:
        return None
    rows = [dict(values=l['source'], month=l['month'], person=l['employee']) for l in lines if key in l['source']]
    answer = fit.suggest_rule(rows, key, columns=drivers, seconds=.4).get('suggestion')
    if answer and answer['kind'] in ('cap', 'floor'):
        flags = list(fit.matching_rows(answer, rows, key, limit=limit))
        if all(flags) and scheme._evidence(rows, flags):
            return dict(kind='limit', formula=scheme.suggestion_formula(answer, letters),
                        deps=[letters[k] for k in answer['columns']])
    return None


def causes(key, lines, account, fit, scheme):
    buckets = defaultdict(list)
    item = account.get(key, {})
    regular = []
    for line in lines:
        typed = line['row'] in item.get('typed_rows', {}).get(line['month'], ())
        different = line['row'] in item.get('different_rows', {}).get(line['month'], ())
        pasted = line['month'] in item.get('typed_months', ())
        if not pasted and not typed and not different and not line['partial']:
            regular.append(line)
        if key in line['roots']:
            kind = ('pasted' if pasted else 'typed' if typed else 'different' if different
                    else 'partial' if line['partial'] else 'unknown')
            buckets[kind, line['month'] if pasted else None].append(line)
    for (kind, _), members in buckets.items():
        fix = None
        covered = regular
        if kind == 'unknown' and item:
            # Preserve exact months on either side of the affected period.
            first = min(l['month'] for l in members)
            last = max(l['month'] for l in members)
            covered = [l for l in regular if first <= l['month'] <= last]
            months = sorted({l['month'] for l in covered})
            local = [scheme.for_month(account, m)[key] for m in months]
            if local and all(i.get('formula') == local[0].get('formula') and not i.get('bands')
                             for i in local) and all(key in l['pairs'] for l in covered):
                fix = fixes(local[0], covered, fit, scheme, account)
                if fix:
                    fix['months'] = sorted(scheme.fix_months(item, months))
                    first, last = fix['months'][0], fix['months'][-1]
                    if any(l['month'] < first for l in lines):
                        fix['from_month'] = first
                    if any(l['month'] > last for l in lines):
                        fix['until_month'] = last
        def size(line):
            a,b = line['pairs'][key]
            return abs(a-b)
        if fix:
            checked = [l for l in covered if key in l['pairs']]
            people = len({l['employee'] for l in checked})
            fix['evidence'] = dict(people=people, matched_people=people, months=len({l['month'] for l in checked}))
        bulk = kind == 'typed' or (kind == 'pasted' and item.get('number_format', 'currency') == 'currency'
                                   and all(size(line) <= 2 for line in members))
        yield dict(component=key, kind=fix['kind'] if fix else kind, fix=fix, bulk_allowed=bulk,
                   members=[l['id'] for l in sorted(members, key=size, reverse=True)],
                   people=len({l['employee'] for l in members}), months=sorted({l['month'] for l in members}),
                   gap_range=[min(map(size, members)), max(map(size, members))] if len({l['employee'] for l in members}) > 1 else [],
                   typical=median(map(size, members)) if len({l['employee'] for l in members}) > 1 else None)
