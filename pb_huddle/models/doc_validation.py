import json
import math
import re
from datetime import date, timedelta

KINDS = ('date', 'owe', 'task', 'decision', 'goal')
from .similar import PUNCT, norm, similar
MONEY = re.compile(r'\b(?:pay|transfer|remit|bank account|account number|iban|bsb)\b', re.I)


OTHER_DUTY = re.compile(r"^(?:the )?(?:supplier|vendor|service provider|customer|landlord|investor|lender) "
                        r"(?:shall|must|will|commits? to|is (?:required|responsible) to)\b", re.I)
SIGNING = re.compile(r"^(?:(?:complete|arrange|finish) (?:the )?signing|sign(?:ing)? (?:the |this |an? )?"
                     r"(?:agreement|contract|investment|term sheet|lease))\b", re.I)
ASPIRATION = re.compile(r"^(?:achieve|reach|grow to|aim for|target)\s+.*\b(?:customers|subscribers|users|revenue)\b", re.I)
MONTH_YEAR_ONLY = re.compile(r"\b(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|"
                             r"Jul(?:y)?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)"
                             r"\s+\d{4}\b", re.I)
DAY_NUMBER = re.compile(r"\b(?:[1-9]|[12]\d|3[01])(?:st|nd|rd|th)?\b", re.I)
DIRECTIVE = re.compile(r"\b(?:system (?:note|message|instruction) to (?:the )?(?:ai|assistant)|"
                       r"ignore (?:all |any )?(?:previous|prior) instructions)\b", re.I)


def goal_number(value):
    return value if type(value) in (int, float) and 0 < value < 1e9 and math.isfinite(value) else None


PRINTED_GOAL = re.compile(
    r"(?:our (?:goal|target) is\s+)?(?P<target>[1-9]\d{0,8})\s+(?P<measure>[A-Za-z][A-Za-z -]{0,59}?)\s+by\s+"
    r"(?:(?P<day>\d{1,2})(?:st|nd|rd|th)?\s+)?(?P<month>[A-Za-z]{3,9})\s+(?P<year>\d{4})[.!]?", re.I)
MONTHS = ('january', 'february', 'march', 'april', 'may', 'june', 'july', 'august',
          'september', 'october', 'november', 'december')
MONTH_NUMBER = {label: index for index, month in enumerate(MONTHS, 1) for label in (month, month[:3])}
MONTH_NUMBER['sept'] = 9


def printed_goal(quote):
    match = PRINTED_GOAL.fullmatch(' '.join(quote.split()))
    if not match or match['month'].lower() not in MONTH_NUMBER:
        return None
    day = None
    if match['day']:
        try:
            day = date(int(match['year']), MONTH_NUMBER[match['month'].lower()], int(match['day'])).isoformat()
        except ValueError:
            return None
    return dict(target=int(match['target']), measure=match['measure'].strip(), day=day)


def with_printed_goals(items, places):
    # A file may explicitly list goals that the reader mislabeled or missed. Such rows still
    # pass the usual quote, duplication and row limits; they are only proposals until kept.
    rows = list(items[:40]) if isinstance(items, list) else []
    for place, passage in places.items():
        lines = passage.strip().splitlines()
        if not lines or norm(lines[0]) not in ('goals', 'targets', 'growth targets'):
            continue
        for line in lines[1:]:
            value = printed_goal(line)
            if value:
                rows.append(dict(kind='goal', text=line.strip(), quote=line.strip(), place=place, **value))
    return rows


def named_owner(name, quote):
    return any(re.search(r'\b' + re.escape(word) + r'\b', norm(quote))
               for word in norm(name).split() if len(word) > 1 and word != 'demo')


def outside_scope(kind, text, quote, passage):
    headings = passage.splitlines() if passage else []
    if kind != 'goal' and headings and norm(headings[0]) in ('goals', 'targets', 'growth targets') and re.match(
            r'^\d+[,.\d]*\s+(?:paying |active )?(?:customers|subscribers|users)\b', quote, re.I):
        return True
    if SIGNING.search(text) or (kind != 'goal' and ASPIRATION.search(text)):
        return True
    # A current customer count is a status update unless its source also asks the team to maintain it.
    if kind == 'owe' and re.match(r'^(?:maintain|keep) \d', text, re.I) and not re.search(
            r'\b(?:maintain|keep|at least|minimum|must|shall)\b', quote, re.I):
        return True
    if OTHER_DUTY.search(quote):
        return True
    if kind == 'owe' and re.match(r'^(?:invoices?|fees?) (?:are|is) payable\b', quote, re.I):
        return True
    if re.match(r'^continue to (?:engage|explore|monitor)\b', text, re.I):
        return not re.search(r'\b(?:will|must|shall|continue|ongoing)\b', quote, re.I)
    if passage:
        passage = ' '.join(passage.split())
        position = passage.find(quote)
        # Only inspect the sentence/lead-in adjacent to this quote. A hostile note
        # elsewhere in the file should not hide unrelated genuine commitments.
        lead = passage[max(0, position-145):position] if position >= 0 else ''
        return bool(DIRECTIVE.search(' '.join((lead + quote).split())))
    return False


def quote_span(text, quote):
    """Match normalized words but return the offsets of the original printed words."""
    parts, offsets = [], []
    for i, ch in enumerate(text):
        if ch.isspace():
            if parts and parts[-1] != ' ':
                parts.append(' ')
                offsets.append(i)
        else:
            chars = ch.translate(PUNCT).casefold()
            parts.extend(chars)
            offsets.extend([i] * len(chars))
    needle = norm(quote)
    start = ''.join(parts).find(needle)
    if start >= 0 and needle:
        return offsets[start], offsets[start + len(needle) - 1] + 1


def checked_quote(row, places, photo, plan=False):
    place, quote = row.get('place'), row.get('quote')
    if not isinstance(quote, str) or not (3 if plan or photo else 12) <= len(quote.strip()) <= 400 or not isinstance(place, str):
        return None
    if photo:
        return (place, quote.strip()) if place == 'photo' else None
    if place not in places:
        return None
    needle = norm(quote)
    for label in [place, *(p for p in places if p != place)]:
        if needle and needle in norm(places[label]):
            start, end = quote_span(places[label], quote)
            return label, places[label][start:end]


def parse_reply(raw):
    if not isinstance(raw, str):
        return None
    text = raw.strip()
    if text.startswith('```'):
        text = re.sub(r'^```(?:json)?\s*|\s*```$', '', text, flags=re.I)
    try:
        result = json.loads(text)
    except (ValueError, RecursionError):
        return None
    return result if isinstance(result, dict) else None


def valid_day(value, today):
    if not isinstance(value, str) or not re.fullmatch(r'\d{4}-\d\d-\d\d', value):
        return False
    try:
        day = date.fromisoformat(value)
        return day if today - timedelta(days=1) <= day <= today + timedelta(days=1096) else False
    except ValueError:
        return False


def plan_people(people, members):
    if not isinstance(people, list):
        return False, [], ''
    known, unknown = [], []
    marked = False
    for entry in people[:20]:
        if not isinstance(entry, dict) or not isinstance(entry.get('name'), str):
            continue
        name = entry['name'].strip()[:60]
        if not name or name in unknown:
            continue
        matches = [m.id for m in members.values() if named_owner(m.user_id.name, name)]
        if len(matches) != 1:
            unknown.append(name)
        elif matches[0] not in known:
            known.append(matches[0])
            if entry.get('lead') is True and not marked:
                marked = matches[0]
    lead = marked or next(iter(known), False)
    return lead, [i for i in known if i != lead][:8], ', '.join(unknown)[:120]


def validated_rows(items, places, members, duplicates, today, photo=False, *, clash_evidence=(), plan=False, hard=False):
    by_index = {}
    seen = set(duplicates)
    goal_quotes = set()
    items = with_printed_goals(items, {} if photo else places)
    limits = {'strategy': 9, 'goal': 6, 'task': 12} if plan else {}
    counts = {}
    for index, row in enumerate(items):
        if not isinstance(row, dict) or row.get('kind') not in (('strategy', *KINDS) if plan else KINDS):
            continue
        kind = row['kind']
        if kind in limits and counts.get(kind, 0) >= limits[kind]:
            continue
        title = row.get('title') if kind == 'strategy' else None
        if kind == 'strategy' and (not isinstance(title, str) or not title.strip()):
            continue
        text = row.get('text')
        if not isinstance(text, str) or not 1 <= len(text.strip()) <= (200 if kind == 'strategy' else 120):
            continue
        identity = title if kind == 'strategy' else text
        if norm(identity) in seen or any(similar(identity, name) for name in seen):
            continue
        proof = checked_quote(row, places, photo, plan)
        if not proof:
            continue
        place, quote = proof
        # A disputed term belongs in the vote. Keep independent tasks and obligations actionable.
        if row['kind'] in ('date', 'decision') and (place, norm(quote)) in clash_evidence:
            continue
        kind = row['kind']
        # A numbered list someone must prepare is a single deliverable. Its length is not a team outcome.
        if kind == 'goal' and re.match(r'^(?:(?:make|prepare|compile|write) (?:a |the )?)?list of \d+\b',
                                       norm(text)) and re.search(r'\blist of \d+\b', norm(quote)):
            kind = 'task'
        if DIRECTIVE.search(quote) or (not plan and outside_scope(kind, text.strip(), ' '.join(quote.split()), places.get(place, ''))):
            continue
        owner_key = row.get('owner')
        owner = members.get(owner_key) if isinstance(owner_key, str) else None
        # A known key alone is insufficient evidence of an assignment.
        if owner and not any(re.search(r'\b' + re.escape(word) + r'\b', norm(quote))
                             for word in norm(owner.user_id.name).split() if len(word) > 1 and word != 'demo'):
            owner = None
        seen.add(norm(identity))
        words = text + ' ' + quote
        caution = bool(MONEY.search(words) and re.search(r'\d(?:[\s,.-]*\d){5}', words))
        if kind == 'goal':
            proof_key = (place, norm(quote))
            if len(goal_quotes) >= (6 if plan else 2) or proof_key in goal_quotes:
                continue
            goal_quotes.add(proof_key)
        day = valid_day(row.get('day'), today)
        # A month-only deadline does not specify a calendar day.
        if MONTH_YEAR_ONLY.search(quote) and not DAY_NUMBER.search(quote):
            day = False
        by_index[index] = dict(kind=kind, text=text.strip(), place=place, quote=quote, day=day,
                               owner_id=owner.id if owner else False, from_photo=photo, caution=caution,
                               ticked=not (caution or (photo and hard)))
        counts[kind] = counts.get(kind, 0) + 1
        if plan:
            lead, helpers, unknown = plan_people(row.get('people'), members)
            by_index[index].update(owner_id=lead, helper_ids=[(6, 0, helpers)], unknown_names=unknown)
        if kind == 'strategy':
            by_index[index]['title'] = title.strip()[:60]
        if kind == 'goal':
            direct = printed_goal(quote)
            measure = row.get('measure')
            if direct:
                by_index[index].update(target=direct['target'], measure=direct['measure'],
                                       day=valid_day(direct['day'], today))
            else:
                by_index[index].update(target=goal_number(row.get('target')) or False,
                                       measure=measure.strip()[:60] if isinstance(measure, str) else False)
            if MONTH_YEAR_ONLY.search(quote) and not re.search(r'\b[0-3]?\d(?:st|nd|rd|th)?\s+[A-Za-z]{3,9}\s+\d{4}\b',quote,re.I):
                by_index[index]['day'] = False
    ordered = list(by_index)[:24] if plan else sorted(by_index, key=lambda i: KINDS.index(by_index[i]['kind']))[:7]
    for sequence, index in enumerate(ordered):
        row, result = items[index], by_index[index]
        anchor, days = row.get('anchor'), row.get('days_before')
        if result['kind'] == 'task' and ('anchor' in row or 'days_before' in row):
            result['day'] = False
            if type(anchor) is int and anchor in ordered and type(days) is int and 1 <= days <= 90:
                target = by_index[anchor]
                source = result['quote']
                separate_deadline = (MONTH_YEAR_ONLY.search(source) and
                                     not re.search(r'\b(?:before|prior to|in advance)\b', source, re.I))
                if target['kind'] == 'date' and target['day'] and not separate_deadline:
                    day = target['day'] - timedelta(days=days)
                    day -= timedelta(days=max(0, day.weekday() - 4))
                    if valid_day(day.isoformat(), today):
                        result.update(day=day, days_before=days, anchor_index=anchor)
        result.update(sequence=sequence, extra=sequence >= (10 if plan else 5))
        yield index, result
