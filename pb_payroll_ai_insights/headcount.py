import re

# Match the entire request so a time period, second metric, or other filter
# cannot silently turn into a chart of today's whole workforce.
_LOCATION_HEADCOUNT = re.compile(
    r'(?:(?:can|could|would) you )?(?:please )?'
    r'(?:(?:(?:create|make|draw|plot|show|give|generate)(?: me)? (?:a |the )?)?'
    r'bar (?:chart|graph)(?: for me)? (?:of |showing |for )?|show(?: me)? )?'
    r'(?:the )?(?:number of (?:active )?employees|(?:active )?employees|'
    r'employee count|headcount|staff count) '
    r'(?:by|per|at each|grouped by) work[- ]locations?[.!?]?'
)


def is_location_headcount_request(message):
    return isinstance(message, str) and bool(
        _LOCATION_HEADCOUNT.fullmatch(' '.join(message.lower().split())))
