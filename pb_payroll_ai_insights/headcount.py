import calendar
import re
from datetime import date, timedelta

# Match the entire request so a time period, second metric, or other filter
# cannot silently turn into a chart of today's whole workforce.
_HEADCOUNT = re.compile(
    r'(?:(?:can|could|would) you )?(?:please )?'
    r'(?:(?:(?:create|make|draw|plot|show|give|generate)(?: me)? (?:a |the )?)?'
    r'(?:bar )?(?:chart|graph)(?: for me)? (?:of |showing |for |with )?|show(?: me)? )?'
    r'(?:the )?(?:(?:number|count) of (?:active )?(?:employees|staff|people)|(?:active )?employees|'
    r'(?:employee|staff|people) count|headcount) '
    r'(?:by|per|at each|in each|grouped by) (?:(?P<location>work[- ]locations?)|departments?)[.!?]?'
)
# A question about how many people there are, in any other words: it is never
# answered from the pay table.
_COUNT = re.compile(r'headcount|(?:employee|staff) count|how many employee|number of employee')
# These wordings count people too, but only when every other word is a plain
# counting word. "Count of employees with insurance" or "how many staff worked
# extra hours" is another question, and today's whole workforce would be a wrong
# answer to it.
_COUNT_PLAIN = re.compile(
    r'people count|how many (?:active )?(?:employees?|staff|people)|'
    r'(?:number|count) of (?:active )?(?:employees?|staff|people)')
_PLAIN_WORDS = frozenset(
    'a an the of by per in at each every and for me us we you i do does have has there are is what whats '
    'can could would please show give create make draw plot generate tell chart graph bar pie line table '
    'total active current currently now today grouped split broken down count number how many '
    'employee employees staff people work location locations department departments gender job jobs '
    'position positions title titles company companies country countries'.split())


def headcount_grouping(message):
    """'location' or 'department' when the whole request is only "how many
    people per ...", which needs no outside AI; else None."""
    found = isinstance(message, str) and _HEADCOUNT.fullmatch(' '.join(message.lower().split()))
    return ('location' if found['location'] else 'department') if found else None


def is_headcount_question(text):
    return bool(_COUNT.search(text) or (
        _COUNT_PLAIN.search(text) and _PLAIN_WORDS.issuperset(re.findall(r"[^\W_]+(?:['\u2019]\w+)?", text))))


_MONTHS = {name.lower(): number for names in (calendar.month_name, calendar.month_abbr)
           for number, name in enumerate(names) if name}
_MONTHS['sept'] = 9


def asked_months(text, today):
    """`(first day, last day, words)` of the months a question names; the last
    three months and this one when it names none."""
    def month_end(year, month):
        return date(year, month, calendar.monthrange(year, month)[1])

    def back(count):
        number = today.year * 12 + today.month - 1 - count
        return date(number // 12, number % 12 + 1, 1)

    text = ' '.join(text.lower().split())
    this_month, this_end = today.replace(day=1), month_end(today.year, today.month)
    names = '|'.join(_MONTHS)
    # "may" is a month only beside "in", "for" … or a year: "may I see" is not.
    # A list ("June, July and August") is read as its first to its last month.
    span = re.search(r'\b(%s)(?: (20\d\d))?(?:(?:,|,? and|&) ?(?:%s))*'
                     r'(?:,| ?(?:to|until|till|through|,? ?and|&|-|\u2013)) ?(%s)\b(?: (20\d\d))?' % (
                         names, names, names), text)
    named = re.search(r'\b(%s)\.?,? (20\d\d)\b' % names, text) or re.search(
        r'\b(?:in|for|during|of|last|past|previous) (%s)\b()' % names, text)

    def latest(month):
        # No year: the latest one that has begun; "last January" has also ended.
        over = re.search(r'\b(?:last|past|previous) (?:%s)\b' % names, text)
        return today.year - (month > today.month or bool(over) and month == today.month)

    if span:
        first, last = _MONTHS[span[1]], _MONTHS[span[3]]
        year = int(span[4] or span[2] or latest(last))
        if span[2] and not span[4]:
            year += last < first
        start, end = date(int(span[2] or year - (first > last)), first, 1), month_end(year, last)
    elif named:
        month = _MONTHS[named[1]]
        year = int(named[2] or latest(month))
        start, end = date(year, month, 1), month_end(year, month)
    elif re.search(r'\b(?:last|previous|past) month\b', text):
        start, end = back(1), this_month - timedelta(days=1)
    elif re.search(r'\b(?:this|current) month\b', text):
        start, end = this_month, this_end
    elif (some := re.search(r'\b(?:last|previous|past) (\d{1,2}) months\b', text)) and 0 < int(some[1]) <= 24:
        start, end = back(int(some[1])), this_month - timedelta(days=1)
    elif re.search(r'\blast year\b', text):
        start, end = date(today.year - 1, 1, 1), date(today.year - 1, 12, 31)
    elif re.search(r'\bthis year\b', text):
        start, end = date(today.year, 1, 1), date(today.year, 12, 31)
    elif (year := re.search(r'\b(?:in|for|during) (20\d\d)\b', text)):
        start, end = date(int(year[1]), 1, 1), date(int(year[1]), 12, 31)
    else:
        start, end = back(3), this_end
    first, last = ('%s %s' % (calendar.month_abbr[d.month], d.year) for d in (start, end))
    return start, end, first if first == last else '%s to %s' % (first, last)
