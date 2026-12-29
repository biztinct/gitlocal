"""The wording check: may an AI-written sentence go into a report?  Written by the orchestrator.

Plain Python, no odoo import, so it is tested without a database.
"""
import json
import re
import unicodedata

from .rules_planner import fold

MAX_QUESTION = 600
MAX_SENTENCES = 4
MAX_SENTENCE_CHARS = 240
MAX_FIGURES_SENT = 40

# Numbers written as words. The list is wide on purpose: a good sentence thrown away costs one
# retry; an invented quantity in a payroll report costs trust. Folded text (no accents).
NUMBER_WORDS = (
    # English
    'zero', 'nil', 'none', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine', 'ten',
    'eleven', 'twelve', 'twenty', 'thirty', 'forty', 'fifty', 'sixty', 'seventy', 'eighty', 'ninety',
    'hundred', 'hundreds', 'thousand', 'thousands', 'million', 'millions', 'billion', 'billions',
    'trillion', 'dozen', 'dozens', 'single', 'pair', 'couple', 'both', 'half', 'halves', 'halved',
    'double', 'doubled', 'doubling', 'twice', 'thrice', 'triple', 'tripled', 'quadruple', 'quadrupled',
    'quarter', 'quarters', 'first', 'second', 'third', 'thirds', 'fourth', 'fourths', 'fifth', 'fifths',
    'sixth', 'seventh', 'eighth', 'ninth', 'tenth', 'eleventh', 'twelfth', 'hundredth', 'thousandth',
    'percent', 'per cent', 'per-cent', 'percentage point', 'percentage points', 'pct', 'noon', 'midnight',
    # Vietnamese ("nam" is handled apart: it is also "year")
    'khong', 'mot', 'hai', 'ba', 'bon', 'tu', 'sau', 'bay', 'tam', 'chin', 'muoi', 'muoi mot', 'lam',
    'ruoi', 'nua', 'tram', 'nghin', 'ngan', 'trieu', 'ty', 'ti', 'phan tram', 'gap doi', 'gap ba',
    'mot nua', 'doi',
    # Indonesian
    'nol', 'satu', 'dua', 'tiga', 'empat', 'lima', 'enam', 'tujuh', 'delapan', 'sembilan', 'sepuluh',
    'sebelas', 'belas', 'puluh', 'puluhan', 'ratus', 'ratusan', 'seratus', 'ribu', 'ribuan', 'seribu',
    'juta', 'jutaan', 'sejuta', 'miliar', 'triliun', 'setengah', 'separuh', 'sepertiga', 'seperempat',
    'persen', 'kali lipat', 'dua kali', 'ganda', 'pertama', 'kedua', 'ketiga',
)
_NUMBER_WORD = re.compile(r'(?<![a-z])(?:%s)(?![a-z])' % '|'.join(
    re.escape(w) for w in sorted(NUMBER_WORDS, key=len, reverse=True)))
# thirteen … nineteen, twentieth …, twofold …, fourteenth …
_NUMBER_SHAPE = re.compile(r'(?<![a-z])[a-z]+(?:teen|teenth|tieth|fold)(?![a-z])')
# Roman numerals, read on the unfolded text (capitals only, two letters or more)
_ROMAN = re.compile(r'(?<![A-Za-z])[IVXLCDM]{2,}(?![A-Za-z])')
# Vietnamese "năm" is "year" or "five". Kept only next to a word that makes it a year.
_NAM = re.compile(r'(?<![a-z])nam(?![a-z])')
_NAM_YEAR = re.compile(
    r'(?<![a-z])(?:(?:trong|hang|moi|ca|dau|cuoi|giua|cua|theo|qua|tung|so voi) nam|nam (?:nay|ngoai|truoc|qua))(?![a-z])')
_TOKEN = re.compile(r'\{\{fig:([^{}\s]+)\}\}')
# two figures side by side read as one made-up number ("{{a}}{{b}}", "{{a}}.{{b}}", "{{a}}/{{b}}")
_TOKENS_TOUCH = re.compile(r'\}\}[\s.,:/\\\-–—+*x×]*\{\{')
_TOKEN_GLUED = re.compile(r'[^\W_]\{\{|\}\}[^\W_]')
FORBIDDEN_MARKS = '〇一二三四五六七八九十百千万億兆%‰％﹪٪‱#@'
FORBIDDEN_TEXT = ('odoo', 'http', 'www.')


def extract_json(text):
    """The first JSON object in a model's answer, or None."""
    if not isinstance(text, str):
        return None
    decoder = json.JSONDecoder()
    start = text.find('{')
    tries = 0
    while start != -1 and tries < 20:
        tries += 1
        try:
            value, _end = decoder.raw_decode(text, start)
        except ValueError:
            start = text.find('{', start + 1)
            continue
        return value if isinstance(value, dict) else None
    return None


def sentence_is_clean(sentence, figure_ids):
    """May this AI-written sentence go into a report?  Pure function, tested offline."""
    if not isinstance(sentence, str):
        return False
    sentence = sentence.strip()
    if not sentence or len(sentence) > MAX_SENTENCE_CHARS or '\n' in sentence:
        return False
    if _TOKENS_TOUCH.search(sentence) or _TOKEN_GLUED.search(sentence):
        return False
    used = _TOKEN.findall(sentence)
    if any(token not in figure_ids for token in used):
        return False
    rest = _TOKEN.sub(' ', sentence)
    if '{' in rest or '}' in rest or '<' in rest or '>' in rest:
        return False
    if any(unicodedata.category(c) in ('Nd', 'Nl', 'No') for c in rest):
        return False
    if any(c in rest for c in FORBIDDEN_MARKS):
        return False
    if _ROMAN.search(rest):
        return False
    folded = fold(rest)
    if any(word in folded for word in FORBIDDEN_TEXT):
        return False
    if _NUMBER_WORD.search(folded) or _NUMBER_SHAPE.search(folded):
        return False
    if _NAM.search(_NAM_YEAR.sub(' ', folded)):
        return False
    return True
