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


def compare(account, month, row, expected, results, errors, comparison):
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
        vals = [amounts.get(k, 0) for k in parts]
        amounts[total] = sum(map(abs, vals)) if total == 'deductions' else sum(vals)
    net = next((k for k,i in rules.items() if i['role'] == 'net' and
                i['column_type'] != 'input' and month in i['sources']), None)
    deps['net'] = {net} if net else {'gross', 'deductions'}
    amounts['net'] = amounts.get(net, 0) if net else amounts['gross'] - amounts['deductions']
    for name in TOTALS:
        key = roles.get(name)
        if key in expected:
            wanted[name] = abs(expected[key]) if name == 'deductions' else expected[key]
        elif key:
            failures.add(key)
        elif name == 'deductions' and groups[name] and groups[name] <= expected.keys():
            wanted[name] = sum(abs(expected[k]) for k in groups[name])
        elif name == 'deductions' and roles.get('gross') in expected and roles.get('net') in expected:
            wanted[name] = expected[roles['gross']] - expected[roles['net']]
        # Never manufacture a missing file gross or net from the same
        # arithmetic used on the rebuilt side. Leave that check open.
    blocked = set(failures)
    while True:
        more = {k for k, inputs in deps.items() if inputs & blocked} - blocked
        if not more:
            break
        blocked.update(more)
    pairs = {k:[v, amounts[k]] for k,v in wanted.items() if k not in blocked}
    tol = comparison.default_tolerance('currency')
    diffs = {d['code'] for d in comparison.compare_values(
        {k:v[0] for k,v in pairs.items()}, amounts, {'*':tol})}
    # A difference can cross intermediate columns that happen to round to
    # the right value. Fold the whole dependency chain, not just one hop.
    downstream = set()
    while True:
        more = {k for k, inputs in deps.items() if inputs & (diffs | downstream)} - downstream
        if not more:
            break
        downstream.update(more)
    roots = sorted(diffs - downstream)
    complete = set(TOTALS) <= pairs.keys()
    return dict(pairs=pairs, roots=roots, errors=sorted(failures),
                matched=complete and not (diffs or failures), complete=complete)


def checklist(rows, months, unreviewed, errors, complete):
    people, matches, exceptions = set(), set(), set()
    for person, state, noted in rows:
        people.add(person)
        if state == 'match':
            matches.add(person)
        if state == 'exception' and noted:
            exceptions.add(person)
    left = people - matches - exceptions
    return dict(people=len(people), matched=len(matches), exceptions=len(exceptions - matches),
                left=len(left), unreviewed=unreviewed, rules_ok=not errors, totals_ok=complete,
                months=months, ready=bool(months and people and complete and not (errors or left or unreviewed)))


def fixes(item, lines, fit, scheme, account):
    """Find a common change from all checked rows, not a single example."""
    key = item['key']
    expr = item.get('formula')
    if not expr or item.get('bands'):
        return None
    pairs = [line['pairs'][key] for line in lines if key in line['pairs']]
    gaps = [b-a for a,b in pairs if abs(b-a) > fit._default_tolerance('currency')]
    if not gaps:
        return None
    if max(map(abs, gaps)) < 1000 and max(sum(v>0 for v in gaps), sum(v<0 for v in gaps)) >= .75*len(gaps):
        for digits in (2, 0, -1, -2, -3):
            for mode, fn in (('nearest','ROUND'), ('up','ROUNDUP'), ('down','ROUNDDOWN')):
                if all(abs(fit._ROUND[mode](b, digits)-a) <= 1 for a,b in pairs):
                    return dict(kind='round', mode=mode, unit=10**-digits,
                                formula='=%s(%s,%s)' % (fn, expr[1:], digits), deps=item['deps'])
    letters = {k:i['letter'] for k,i in columns(account).items()}
    drivers = [k for k,v in letters.items() if v in item['deps'] and account[k]['kind'] != 'fixed']
    if not drivers:
        return None
    rows = [dict(values=l['source'], month=l['month'], person=l['employee']) for l in lines if key in l['source']]
    answer = fit.suggest_rule(rows, key, columns=drivers, seconds=.4).get('suggestion')
    if answer and answer['kind'] in ('cap', 'floor'):
        flags = list(fit.matching_rows(answer, rows, key))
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
        if not typed and not line['partial']:
            regular.append(line)
        if key in line['roots']:
            buckets['typed' if typed else 'partial' if line['partial'] else 'unknown'].append(line)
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
                   typical=median(map(size, members)) if len({l['employee'] for l in members}) > 1 else None)
