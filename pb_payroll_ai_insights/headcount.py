import re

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
