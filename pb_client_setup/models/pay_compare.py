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


def tolerance(item, comparison, rounding):
    kind = item.get('number_format', 'currency')
    if kind == 'hours':
        kind = 'percentage'
    limit = comparison.default_tolerance(kind)
    return min(limit, rounding) if kind == 'currency' else limit


def compare(account, month, row, expected, results, errors, comparison, local,
            signed_rule, rounding=1):
    """local contains rule results on the file's own inputs, by column key.
    Keep actual results for the payroll totals and isolated results for diagnosis.
    """
    rules = columns(account)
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
        deps[total] = parts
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
    limits = {k:tolerance(rules.get(k, {}), comparison, rounding) for k in pairs}
    targets = {k:v[0] for k,v in pairs.items()}
    diffs = comparison.compare_values(targets, amounts, limits)
    roots = {d['code'] for d in comparison.compare_values(targets, isolated, limits)}
    # A missing upstream check must never leave an unexplained difference
    # with no way for the reviewer to inspect it.
    if diffs and not roots:
        roots.update(d['code'] for d in diffs)
    # Do not require two notes for one total that is also a formula column.
    for name, key in roles.items():
        if name in roots and key in roots and isolated[name] == isolated[key] and targets[name] == targets[key]:
            roots.remove(name)
    complete = set(TOTALS) <= pairs.keys()
    return dict(pairs=pairs, isolated={k:[a, isolated[k]] for k,a in targets.items()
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
    gaps = [b-a for a,b in pairs if abs(b-a) > limit]
    if not gaps:
        return None
    if max(map(abs, gaps)) < 1000:
        for digits in (2, 0, -1, -2, -3):
            for mode, fn in (('nearest','ROUND'), ('up','ROUNDUP'), ('down','ROUNDDOWN')):
                if all(abs(fit._ROUND[mode](b, digits)-a) <= limit for a,b in pairs):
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
        if not typed and not different and not line['partial']:
            regular.append(line)
        if key in line['roots']:
            buckets['typed' if typed else 'different' if different else 'partial' if line['partial'] else 'unknown'].append(line)
    for kind, members in buckets.items():
        fix = fixes(item, regular, fit, scheme, account) if kind == 'unknown' and item else None
        def size(line):
            a,b = line['pairs'][key]
            return abs(a-b)
        if fix:
            checked = [l for l in regular if key in l['pairs']]
            people = len({l['employee'] for l in checked})
            fix['evidence'] = dict(people=people, matched_people=people, months=len({l['month'] for l in checked}))
        yield dict(component=key, kind=fix['kind'] if fix else kind, fix=fix,
                   members=[l['id'] for l in sorted(members, key=size, reverse=True)],
                   people=len({l['employee'] for l in members}), months=sorted({l['month'] for l in members}),
                   gap_range=[min(map(size, members)), max(map(size, members))] if len({l['employee'] for l in members}) > 1 else [],
                   typical=median(map(size, members)) if len({l['employee'] for l in members}) > 1 else None)
