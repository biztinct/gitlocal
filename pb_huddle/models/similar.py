"""Stable text comparisons used for suggestions and member-confirmed merges."""
import re
from calendar import day_abbr, day_name, month_abbr, month_name

PUNCT = str.maketrans({'’': "'", '‘': "'", '“': '"', '”': '"', '–': '-', '—': '-', '‑': '-'})
STOP = set('the a an to of on in at for with and by our we i my today tomorrow tonight am pm vietnam sydney time utc gmt aest aedt ict'.split())
STOP.update(word.lower() for names in (day_name, day_abbr, month_name, month_abbr) for word in names)
DATES = re.compile(r'\b(?:\d{1,4}[-/]\d{1,2}(?:[-/]\d{1,4})?|\d{1,2}:\d{2}(?:\s*[ap]m)?|\d{1,2}\s*[ap]m)\b')
FINISHED = re.compile(r'\b(done|finished|completed|sent|shipped|closed|sorted|submitted|wrapped up)\b')


def norm(text):
    return ' '.join(text.translate(PUNCT).casefold().split())


def tokens(text):
    result = set()
    for word in re.findall(r'[^\W_]+', DATES.sub(' ', norm(text)), flags=re.UNICODE):
        if word in STOP:
            continue
        for ending in ('ing', 'ed', 'es', 's'):
            if word.endswith(ending) and len(word) - len(ending) >= 3:
                word = word[:-len(ending)]
                if ending in ('ing', 'ed') and len(word) > 3 and word[-1] == word[-2] and word[-1] in 'bdgmnprt':
                    word = word[:-1]
                break
        result.add(word)
    return result


def similar(a, b):
    left, right = tokens(a), tokens(b)
    if min(len(left), len(right)) < 2:
        return False
    numbers = [{w for w in words if w.isdigit()} for words in (left, right)]
    if all(numbers) and numbers[0] != numbers[1]:
        return False
    return left <= right or right <= left or len(left & right) / len(left | right) >= .6


def finished(text):
    text = norm(text)
    for match in FINISHED.finditer(text):
        prior = re.findall(r"[\w']+", text[:match.start()])[-3:]
        if not any(w in {'not','never','almost','nearly'} or w.endswith("n't") for w in prior):
            return True
    return False
