"""Bounded, read-only suggestions from pay amounts. No database required.

suggest_rule(rows, target, columns=None, *, labels=None, number_format="currency", seconds=5, deadline=None)
takes reader rows with an optional "month" on each, or flat numeric dictionaries
with an optional "month". Align columns across months first. Pass only eligible
source columns (in priority order) to avoid downstream dependencies. labels maps
column keys to display headings. No code is generated or executed.

Returns {"suggestion": None or a dict, "problems": [sentences]}. A suggestion
contains kind, columns, optional value/rate/cap/floor/signs, rounding (None or
{mode, unit}), and evidence: matched, total, unmatched, months and description.
Counts are people per month, not distinct employees. Missing inputs and missing
targets count against the 95% threshold, except blank inputs in signed sums.
At least ten distinct value patterns and five distinct non-zero matches
are required for a variable rule. A per-unit rate (magnitude above 10) can
also qualify with 30 exact paid matches across at least six inputs. Identical
inputs in the search sample are flagged in warnings.
A batch shares time fairly, then retries timed-out targets once within the original deadline. Pass a monotonic deadline
shared across calls or use suggest_rules for a batch with one total budget.
An expired budget adds status "not searched: out of time". Descriptions are private pay data.

At most 30,000 rows, 300 source columns, 12 for signed sums. Estimate parameters
on up to 96 observations within a spread sample of at most 400. For large
tables, screen signed sums on five paid rows and stop after six fully
matching rate candidates. Confirm the winning rule on every row, including
any simpler threshold. The search is approximate, never automatic.
"""
from bisect import bisect_left, bisect_right
from collections import Counter
from importlib.util import module_from_spec, spec_from_file_location
from itertools import combinations, product
from math import isfinite
from pathlib import Path
from random import Random
from statistics import median
from time import monotonic


def _engine(name):
    # Load these two pure files directly so importing the add-on package
    # does not initialise its database models in a stand-alone process.
    path = Path(__file__).resolve().parents[2] / "pb_hr_payroll_formula" / "formula_engine"
    spec = spec_from_file_location(name, path / (name + ".py"))
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_default_tolerance = _engine("comparison").default_tolerance
_excel = _engine("excel_semantics")
_ROUND = {"nearest": _excel.excel_round, "up": _excel.excel_roundup, "down": _excel.excel_rounddown}


def _number(value):
    if type(value) in (int, float) and isfinite(value):
        return value
    return None


def _estimates(values):
    """Robust centre, common exact ratio and nearby simple payroll rates."""
    if not values:
        return []
    centre = median(values)
    mode, count = Counter(round(x, 12) for x in values).most_common(1)[0]
    simple = [round(centre, digits) for digits in range(1, 9)]
    choices = ([mode] if count > 1 else []) + simple + [round(centre, 12), centre]
    return list(dict.fromkeys(v for v in choices if isfinite(v)))


def _interval_choices(intervals):
    """Find a region consistent with the most rounded observations.

    Try simple decimal parameters inside it before its midpoint. Final
    verification handles open boundaries, negative numbers and exact ties.
    """
    if not intervals:
        return []
    edges = Counter()
    for a, b in intervals:
        edges[min(a, b)] += 1
        edges[max(a, b)] -= 1
    count = best = 0
    low = high = 0
    ordered = sorted(edges)
    for a, b in zip(ordered, ordered[1:]):
        count += edges[a]
        if count > best:
            low, high, best = a, b, count
    mid = (low + high) / 2
    choices = [round(mid, places) for places in range(-6, 13)]
    return list(dict.fromkeys([v for v in choices if low <= v <= high] + [mid, low, high]))


def _rates(points, mode, unit):
    ratios = [y / x for x, y in points if x]
    if not mode:
        return _estimates(ratios)
    intervals = []
    for x, y in points:
        if not x or not y:
            continue
        shift = {"down": 0.5, "up": -0.5, "nearest": 0}[mode] * (1 if y > 0 else -1)
        intervals.append(((y + unit * (shift - 0.5)) / x, (y + unit * (shift + 0.5)) / x))
    return list(dict.fromkeys(_interval_choices(intervals) + _estimates(ratios)))


def _limits(points, kind, mode, unit):
    """Estimate the sloped part separately from a flat cap or a zero base."""
    nonzero = [(x, y) for x, y in points if y]
    if len(nonzero) < 2:
        return
    # Midpoints of the intervals producing a rounded value.
    offset = {"down": 0.5, "up": -0.5}.get(mode, 0) * unit

    def midpoint(y):
        return y + (offset if y > 0 else -offset)

    if kind == "cap":
        plateau, frequency = Counter(y for _, y in nonzero).most_common(1)[0]
        if frequency < 2:
            return
        rising = [(x, y) for x, y in nonzero if y != plateau]
        for rate in _rates(rising, mode, unit):
            if rate:
                for limit in _estimates([midpoint(plateau) / rate]) + [plateau / rate]:
                    if limit > 0:
                        yield rate, limit
    else:
        # Pair opposite ends to avoid estimating a slope from near-equal pay.
        ordered = sorted(nonzero)
        step = len(ordered) // 2
        slopes = [(midpoint(b) - midpoint(a)) / (v - u)
                  for (u, a), (v, b) in zip(ordered, ordered[step:]) if v != u]
        rates = _estimates(slopes)
        if mode:
            # A rounded difference can be off by one unit. Intersect the
            # implied slopes of at most 24 observations, allowing outliers.
            subset = ordered[::(len(ordered) + 23) // 24]
            intervals = [((b - a - unit) / (v - u), (b - a + unit) / (v - u))
                         for (u, a), (v, b) in combinations(subset, 2) if v != u]
            rates = _interval_choices(intervals) + rates
        for rate in dict.fromkeys(rates):
            if rate:
                floors = [x - midpoint(y) / rate for x, y in nonzero]
                limits = _estimates(floors)
                if mode:
                    half = unit / (2 * abs(rate))
                    limits = _interval_choices([(v - half, v + half) for v in floors]) + limits
                for limit in limits:
                    if limit > 0:
                        yield rate, limit


def _sum_options(keys, probes, reach):
    """Join one- and two-term partial sums instead of replaying every sign combination."""
    options = Counter()
    for row, y in probes:
        terms = [(sign*(row.get(k) or 0), (i,), (sign,)) for i,k in enumerate(keys[:12]) for sign in (1,-1)]
        terms += [(a+b, left+right, sa+sb) for (a,left,sa),(b,right,sb) in combinations(terms, 2)
                  if left < right]
        ordered = sorted(terms)
        amounts = [t[0] for t in ordered]
        for a, left, sa in terms:
            low = bisect_left(amounts, y-a-reach)
            high = bisect_right(amounts, y-a+reach)
            for _, right, sb in ordered[low:high]:
                if left[-1] < right[0] and len(left) >= len(right):
                    options[left+right, sa+sb] += 1
    likely = [k for k, count in options.items() if count*2 >= len(probes)]
    for indices, signs in sorted(likely, key=lambda x: (len(x[0]), x[0], x[1])):
        yield [keys[i] for i in indices], list(signs)


def _proposals(keys, sample, modes=(None,), unit=1, probes=None, tolerance=0, sums=None):
    for key in keys:
        for mode in modes:
            yield dict(kind="equal", columns=[key]), mode
    for key, points in sample.items():
        for mode in modes:
            for rate in _rates(points, mode, unit):
                if rate and rate != 1:
                    yield dict(kind="rate", columns=[key], rate=rate), mode
    for kind in ("cap", "floor"):
        for key, points in sample.items():
            if probes is not None and kind == "floor" and not any(y == 0 for x,y in points):
                continue
            for mode in modes:
                for rate, limit in _limits(points, kind, mode, unit):
                    yield dict(kind=kind, columns=[key], rate=rate, **{kind: limit}), mode
    if probes is not None:
        reach = tolerance + (unit if None not in modes else 0) + 1e-7
        for subset, signs in (sums or _sum_options)(keys, probes, reach):
            for mode in modes:
                yield dict(kind="sum", columns=subset, signs=signs), mode
        return
    for size in range(2, 5):
        for subset in combinations(keys[:12], size):
            for signs in product((1, -1), repeat=size):
                for mode in modes:
                    yield dict(kind="sum", columns=list(subset), signs=list(signs)), mode


def _prediction(rule, row):
    kind = rule["kind"]
    if kind == "constant":
        return rule["value"]
    if kind == "sum":
        total = 0
        for key, sign in zip(rule["columns"], rule["signs"]):
            value = row.get(key)
            total += sign * (value or 0)
        return total
    x = row.get(rule["columns"][0])
    if x is None or kind == "equal":
        return x
    if kind == "cap":
        x = min(x, rule["cap"])
    elif kind == "floor":
        x = max(0, x - rule["floor"])
    return rule["rate"] * x


class _Expired(Exception):
    pass


def _check_time(end):
    if monotonic() >= end:
        raise _Expired


def _score(rule, pairs, allowed, tolerance, mode, digits, end, screen=False):
    exact = missed = active = active_misses = below = above = 0
    error = 0
    patterns, paid, exact_inputs = set(), set(), set()
    limit = rule.get("cap", rule.get("floor"))
    reach = tolerance + 10 ** -digits if mode else tolerance
    for i, (row, expected) in enumerate(pairs):
        if not i % 256:
            _check_time(end)
        actual = _prediction(rule, row)
        if mode and actual and expected is not None and abs(expected - actual) <= reach:
            # All three rounding modes leave a whole unit unchanged.
            if digits == 0 and type(actual) is int and abs(actual) < 2**53:
                actual = float(actual)
            else:
                actual = _ROUND[mode](actual, digits)
        delta = abs(expected - actual) if expected is not None and actual is not None else float("inf")
        if not screen and len(patterns) < 10:
            patterns.add(tuple(row.get(k) for k in rule["columns"]))
        if expected:
            active += 1
        if delta > tolerance:
            missed += 1
            active_misses += bool(expected)
            if missed > allowed:
                return None
        else:
            if not screen and delta == 0 and expected and rule["kind"] == "rate":
                exact += 1
                if len(exact_inputs) < 6:
                    exact_inputs.add(row[rule["columns"][0]])
            error += delta
            if not screen and expected and actual and len(paid) < 5:
                paid.add(tuple(row.get(k) for k in rule["columns"]))
            if limit is not None:
                base = row[rule["columns"][0]]
                below += base < limit
                above += base > limit
    if not screen:
        per_unit = rule["kind"] == "rate" and abs(rule["rate"]) > 10 and exact >= 30 and len(exact_inputs) >= 6
        if rule["kind"] != "constant" and ((len(patterns) < 10 and not per_unit) or len(paid) < 5):
            return None
        # A match on blanks or zero amounts alone says nothing about an
        # advance. Check sparse payments separately, including a single one.
        if active <= len(pairs) / 2 and active_misses * 20 > active:
            return None
        if limit is not None and min(below, above) < 3:
            return None
    return missed, error


def _format(value):
    return f"{value:,.12f}".rstrip("0").rstrip(".")


def _describe(rule, labels):
    names = [labels.get(key, key) for key in rule["columns"]]
    kind = rule["kind"]
    if kind == "constant":
        text = _format(rule["value"]) + " for everyone"
    elif kind == "equal":
        text = "Same as " + names[0]
    elif kind == "sum":
        terms = [("plus " if s > 0 else "minus ") + k for s, k in zip(rule["signs"], names)]
        text = " ".join(terms).removeprefix("plus ")
    else:
        rate = _format(100 * rule["rate"]) + "%"
        if abs(rule["rate"]) > 10:
            text = f"{_format(rule['rate'])} for each 1 of {names[0]}"
            if kind == "cap":
                text += f", using up to {_format(rule['cap'])}"
            if kind == "floor":
                text += f" above {_format(rule['floor'])}"
        elif kind == "floor":
            text = f"{rate} of the part of {names[0]} above {_format(rule['floor'])}"
        elif kind == "cap":
            text = f"{rate} of {names[0]}, using up to {_format(rule['cap'])}"
        else:
            text = f"{rate} of {names[0]}"
    if rule["rounding"]:
        mode = rule["rounding"]["mode"]
        how = {"up": "up to", "down": "down to", "nearest": "to the nearest"}[mode]
        text += f", rounded {how} {_format(rule['rounding']['unit'])}"
    month_count = rule["months"]
    period = f" in {month_count} month" + ("s" if month_count != 1 else "") if month_count else ""
    return (f"{text}. Matches {rule['matched']} of {rule['total']} pay rows{period}. "
            f"{rule['unmatched']} did not match.")


def _possible_curve(points, allowance, tolerance):
    # Rate, cap and floor are monotone even after rounding. Each reversed
    # disjoint pair requires at least one miss. Allow either sign of rate.
    ordered = sorted(points)
    for left, right in ((ordered[::2], ordered[1::2]),
                        (ordered[:len(ordered)//2], ordered[(len(ordered)+1)//2:])):
        rises = falls = 0
        for (x, y), (u, z) in zip(left, right):
            # Equal inputs cannot give two incompatible amounts in either direction.
            rises += z-y > 2*tolerance or (x==u and y-z > 2*tolerance)
            falls += y-z > 2*tolerance or (x==u and z-y > 2*tolerance)
        if min(rises, falls) > allowance:
            return False
    return True


def _tolerance(ordered, tolerance):
    nonzero = [abs(v) for v in ordered if v]
    spread = ordered[-1-len(ordered)//20] - ordered[len(ordered)//20]
    if nonzero:
        tolerance = min(tolerance, median(nonzero)*0.005)
    return min(tolerance, spread*.005) if spread else tolerance


def _search(pairs, keys, months, labels, tolerance, end, sampled=False):
    size = len(pairs)
    allowed = size // (10 if sampled else 20)
    values = [y for _, y in pairs if y is not None]
    if size - len(values) > allowed:
        return None
    ordered = sorted(values)
    tolerance = _tolerance(ordered, tolerance)

    rng = Random(19)
    sample = pairs if size <= 96 else [pairs[rng.randrange(i*size//96, (i+1)*size//96)] for i in range(96)]
    screen_limit = min(allowed, 12 if sampled else 19)
    probes = None
    if sampled and len(keys) > 5:
        paid = [(row, y) for row,y in pairs if y]
        probes = rng.sample(paid, min(len(paid), 5))
    active_rows = [(row, y) for row,y in pairs if y]
    sparse = len(active_rows) <= size//2
    points = {}
    for key in keys:
        if sparse and sampled and sum(not row.get(key) for row,y in active_rows) > len(active_rows)//10:
            continue
        observed = [(row[key], y) for row, y in sample if y is not None and row.get(key) is not None]
        slack = screen_limit - (len(sample) - len(observed))
        if slack >= 0 and _possible_curve(observed, slack, tolerance):
            points[key] = observed

    # For sparse additions, count provable misses before doing thousands
    # of full replays. Where every other term is zero the sum must equal
    # its one remaining term. One byte per observation keeps the masks
    # cheap to build and bit_count counts exactly one bit per failing row.
    zero_masks, mismatch_masks = {}, {}

    def sampled_sums(keys, probes, reach):
        # A sum cannot exceed the sum of the absolute inputs plus rounding.
        # A simpler rule with zero error on its matches wins a tie.
        if best_rank and not best_rank[1] and best_rank[2] < 4:
            missed = 0
            for row, y in pairs:
                upper = sum(abs(row.get(k) or 0) for k in keys[:12])
                if y is None or abs(y) > upper + reach + upper * 1e-12:
                    missed += 1
                    if missed >= best_rank[0]:
                        return
        if not sparse:
            yield from _sum_options(keys, probes, reach)
            return
        # Zero terms always give zero. Apply the paid-row screen once
        # per subset before trying its rounding modes.
        required = sum(1 << n for n, (_, y) in enumerate(active_rows) if abs(y) > tolerance)
        present = {k:sum(1 << n for n, (row, _) in enumerate(active_rows) if row.get(k)) for k in keys[:12]}
        for subset, signs in _sum_options(keys, probes, reach):
            missing = required
            for key in subset:
                missing &= ~present[key]
            if missing.bit_count() <= len(active_rows)//10:
                yield subset, signs

    def impossible_sum(rule, reach):
        for key, sign in zip(rule["columns"], rule["signs"]):
            alone = None
            for other in rule["columns"]:
                if other == key:
                    continue
                if other not in zero_masks:
                    zero_masks[other] = int.from_bytes(bytes(not row.get(other) for row, _ in pairs), "little")
                mask = zero_masks[other]
                alone = mask if alone is None else alone & mask
                if not alone:
                    break
            if not alone or alone.bit_count() <= allowed:
                continue
            if (key, sign, reach) not in mismatch_masks:
                mismatch_masks[key, sign, reach] = int.from_bytes(bytes(
                    y is None or abs(sign * (row.get(key) or 0) - y) > reach for row, y in pairs
                ), "little")
            if (mismatch_masks[key, sign, reach] & alone).bit_count() > allowed:
                return True
        return False

    def check(rule, mode=None, digits=0):
        _check_time(end)
        reach = tolerance + 10 ** -digits if mode else tolerance
        if sparse and sampled and rule["kind"] != "constant":
            if _score(rule, active_rows, len(active_rows)//10, tolerance, mode, digits, end, True) is None:
                return None
        if size > 96 and rule["kind"] == "sum" and impossible_sum(rule, reach):
            return None
        if size > 96 and _score(rule, sample, screen_limit, tolerance, mode, digits, end, True) is None:
            return None
        score = _score(rule, pairs, allowed, tolerance, mode, digits, end)
        if score is None:
            return None
        missed, error = score
        rounding = dict(mode=mode, unit=10 ** -digits) if mode else None
        rule.update(rounding=rounding, matched=size-missed, total=size, unmatched=missed, months=months)
        rule["description"] = _describe(rule, labels)
        return score

    needed = size - allowed
    best = best_rank = None

    def consider(rule, mode=None, digits=0):
        nonlocal best, best_rank
        score = check(rule, mode, digits)
        if score is None:
            return
        # Unmatched rows do not vote for a slightly different rate.
        # Compare like shapes by simplicity, then their matched-row error.
        missed, error = score
        precision = len(_format(rule.get("rate", 1)).partition(".")[2])
        complexity = {"constant": 0, "equal": 1, "rate": 2, "cap": 3, "floor": 3, "sum": 4}
        rank = (missed, bool(error > 1e-8), complexity[rule["kind"]], precision, error, bool(mode))
        if best and rule["kind"] == best["kind"] == "rate":
            # A slightly different high-precision rate can move a single
            # half-unit tie. Prefer the simplest rate with the same coverage.
            better = (missed, precision, error, bool(mode)) < (
                best_rank[0], best_rank[3], best_rank[4], best_rank[5])
        else:
            better = best_rank is None or rank < best_rank
        if better:
            best, best_rank = rule, rank

    for i in range(len(ordered) - needed + 1):
        low, high = ordered[i], ordered[i + needed - 1]
        if high - low <= 2 * tolerance:
            centre = min(low + tolerance, max(high - tolerance, median(values)))
            consider(dict(kind="constant", columns=[], value=centre))
            if best and best["matched"] == size:
                return best
            break

    whole = sum(y == int(y) for y in values) >= needed
    cents = not whole and sum(abs(y*100-round(y*100)) < 1e-6 for y in values) >= needed
    if sampled and len(points) > 12:
        # With many correlated columns, try simple rates with the smallest
        # sample errors first, before rounding many nearly identical ratios.
        def rate_order(key):
            observed = points[key]
            ratios = [y/x for x,y in observed if x and y]
            if not ratios:
                return float("inf")
            rate = round(median(ratios), 5)
            return median(abs(y-rate*x) for x,y in observed)
        points = {k:points[k] for k in sorted(points, key=rate_order)}
    complete_rates = 0
    for rule, _ in _proposals(keys, points, probes=probes, tolerance=tolerance, sums=sampled_sums):
        consider(rule)
        if sampled and best_rank and best_rank[:2] == (0, False):
            return best
        if rule["kind"] == "rate" and (whole or cents) and "matched" in rule:
            consider(dict(rule), "nearest", 0 if whole else 2)
            if sampled and rule["matched"] == size:
                complete_rates += 1
                if complete_rates >= 6:
                    return best
        if best_rank and best_rank[:2] == (0, False) and (sampled or best["kind"] != "rate"):
            return best
        if best_rank and best_rank[:2] == (0, False) and rule["kind"] not in ("rate", "equal"):
            return best
    if best and best["matched"] == size:
        return best
    for digits in (0, -1, -2, -3):
        unit = 10 ** -digits
        if sparse and sum(abs(y - round(y / unit) * unit) > tolerance for _,y in active_rows) > len(active_rows)//10:
            continue
        if sum(abs(y - round(y / unit) * unit) <= tolerance for y in values) < needed:
            continue
        for rule, mode in _proposals(keys, points, _ROUND, unit, probes, tolerance, sampled_sums):
            consider(rule, mode, digits)
            if best_rank and best_rank[:2] == (0, False):
                return best
    return best


def _confirm(rule, pairs, months, labels, tolerance, end):
    """Only a full-file check may approve a proposal or simplify a limit."""
    values = sorted(y for _,y in pairs if y is not None)
    if not values:
        return None
    tolerance = _tolerance(values, tolerance)
    allowed = len(pairs)//20
    rounding = rule["rounding"]
    mode = rounding and rounding["mode"]
    digits = {1:0, 10:-1, 100:-2, 1000:-3, .01:2}.get(rounding["unit"], 0) if rounding else 0
    score = _score(rule, pairs, allowed, tolerance, mode, digits, end)
    kind = rule["kind"]
    if kind in ("floor", "cap"):
        # Coarse to fine. A simpler threshold must retain coverage and
        # cannot spoil an exact fit. Check nearest rounding for whole pay.
        modes = [(mode, digits)]
        if not mode and all(y==int(y) for y in values):
            modes.append(("nearest", 0))
        for places in range(-12, 7):
            limit = round(rule[kind], places)
            if limit <= 0:
                continue
            choices = []
            for how, precision in modes:
                option = dict(rule, **{kind:limit})
                check = _score(option, pairs, allowed, tolerance, how, precision, end)
                if check is not None and (score is None or check[0] <= score[0] and
                                          (score[1] > 1e-8 or check[1] <= 1e-8)):
                    choices.append((check, how, precision, option))
            if choices:
                score, mode, digits, rule = min(choices, key=lambda x:x[0])
                break
    if score is None:
        return None
    missed = score[0]
    rule.update(total=len(pairs), matched=len(pairs)-missed, unmatched=missed, months=months,
                rounding=dict(mode=mode, unit=10**-digits) if mode else None)
    rule["description"] = _describe(rule, labels)
    if missed >= 2 and len(rule["columns"]) == 1:
        matched, outside = [], []
        key = rule["columns"][0]
        for row, y in pairs:
            predicted = _prediction(rule, row)
            if y is None or predicted is None:
                break
            if mode:
                predicted = _ROUND[mode](predicted, digits)
            (outside if abs(predicted-y)>tolerance else matched).append(row[key])
        else:
            if outside and matched and min(outside)>max(matched):
                rule["description"] = rule["description"].rsplit(". ", 1)[0] + (f". This rule does not fit {missed} people, all above "
                                        f"{_format(max(matched))}. Check for another rate.")
    return rule


def matching_rows(rule, rows, target, *, limit=None):
    """Yield only match flags, using the same tolerance and rounding as _confirm."""
    values = sorted(r["values"][target] for r in rows if target in r["values"])
    if not values:
        return
    tolerance = _tolerance(values, _default_tolerance("currency"))
    if limit is not None:
        tolerance = min(limit, tolerance)
    rounding = rule.get("rounding")
    for row in rows:
        expected = row["values"].get(target)
        actual = _prediction(rule, row["values"])
        if expected is None or actual is None:
            yield False
            continue
        if rounding:
            digits = {1: 0, 10: -1, 100: -2, 1000: -3, .01: 2}[rounding["unit"]]
            actual = _ROUND[rounding["mode"]](actual, digits)
        yield abs(actual - expected) <= tolerance


def _timeout():
    return {"suggestion": None, "status": "not searched: out of time",
            "problems": ["We ran out of time. Choose fewer pay columns and try again."]}


def suggest_rule(rows, target, columns=None, *, labels=None, number_format="currency", seconds=5, deadline=None):
    """Check one target. deadline is an optional absolute monotonic time."""
    try:
        end = monotonic() + seconds
        if deadline is not None:
            end = min(end, deadline)
        _check_time(end)
        if not rows or len(rows) > 30000 or not isinstance(target, str):
            return {"suggestion": None, "problems": ["Choose a pay column and 1 to 30,000 pay rows."]}
        months, pairs, observations = set(), [], set()
        sources = dict.fromkeys(columns or ())
        size = len(rows)
        sampled = size > 400
        rng = Random(23)
        indices = [rng.randrange(i*size//400, (i+1)*size//400) for i in range(400)] if sampled else range(size)
        for i, index in enumerate(indices):
            item = rows[index]
            if i % 64 == 0:
                _check_time(end)
            if item.get("month") is not None:
                months.add(str(item["month"]))
            raw = item.get("values", item)
            row = {k: v for k, v in raw.items() if isinstance(k, str) and k not in (target, "month", "row", "key")
                   and _number(v) is not None and (columns is None or k in sources)}
            if columns is None:
                sources.update(dict.fromkeys(row))
            if len(sources) > 300:
                return {"suggestion": None, "problems": ["Choose up to 300 pay columns."]}
            y = _number(raw.get(target))
            if len(observations) < 10 and y is not None:
                observations.add((frozenset(row.items()), y))
            pairs.append((row, y))
        if len(observations) < 10 and not (len(observations) >= 6 and size >= 30):
            return {"suggestion": None, "problems": ["We need at least 10 different pay rows with amounts to suggest a rule."]}
        keys, seen, duplicates = [], {}, {}
        for key in sources:
            _check_time(end)
            if key == target or not isinstance(key, str):
                continue
            vector = tuple(row.get(key) for row, _ in pairs)
            if vector in seen:
                duplicates.setdefault(seen[vector], []).append(key)
            elif any(v is not None for v in vector):
                keys.append(key)
                seen[vector] = key
        tolerance = _default_tolerance(number_format)
        result = _search(pairs, keys, len(months), labels or {}, tolerance, end, sampled)
        if result:
            if sampled:
                pairs = []
                for i,item in enumerate(rows):
                    if i%128==0:
                        _check_time(end)
                    if item.get("month") is not None:
                        months.add(str(item["month"]))
                    raw = item.get("values", item)
                    pairs.append(({k:_number(raw.get(k)) for k in result["columns"]}, _number(raw.get(target))))
            result = _confirm(result, pairs, len(months), labels or {}, tolerance, end)
        _check_time(end)
        answer = {"suggestion": result, "problems": []}
        if duplicates:
            answer["warnings"] = [
                ("These columns have identical amounts in the sample. " if sampled else "These columns have identical amounts. ") +
                "Check which one to use. " +
                ", ".join((labels or {}).get(k, k) for k in [key] + others) + "."
                for key, others in duplicates.items()]
        return answer
    except _Expired:
        return _timeout()
    except Exception:
        return {"suggestion": None, "problems": ["We could not compare these amounts. Check the pay rows and column names."]}


def suggest_rules(rows, targets, *, seconds=30, per_column=5, **options):
    """Map target keys to individual results within a shared search budget."""
    try:
        end = monotonic() + seconds
        targets = list(dict.fromkeys(targets))
        results = {}
        for i, target in enumerate(targets):
            share = max(0, end - monotonic()) / (len(targets) - i)
            results[target] = suggest_rule(rows, target, seconds=min(share, per_column), deadline=end, **options)
        # Some early targets need longer than their first share. Reuse time
        # saved by cheaper columns, without moving the original deadline.
        retry = [k for k,v in results.items() if v.get("status") == "not searched: out of time"]
        for i,target in enumerate(retry):
            remaining = end - monotonic()
            if remaining <= 0:
                break
            share = remaining / (len(retry)-i)
            results[target] = suggest_rule(rows, target, seconds=min(share, per_column), deadline=end, **options)
        return results
    except Exception:
        return {"problems": ["Choose the pay columns to compare."]}
