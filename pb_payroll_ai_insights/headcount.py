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
_COUNT = re.compile(
    r'headcount|(?:employee|staff|people) count|how many (?:active )?(?:employee|staff|people)|'
    r'(?:number|count) of (?:active )?(?:employee|staff|people)')


def headcount_grouping(message):
    """'location' or 'department' when the whole request is only "how many
    people per ...", which needs no outside AI; else None."""
    found = isinstance(message, str) and _HEADCOUNT.fullmatch(' '.join(message.lower().split()))
    return ('location' if found['location'] else 'department') if found else None


def is_headcount_question(text):
    return bool(_COUNT.search(text))
