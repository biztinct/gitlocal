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

# numbers written as words. Deliberately short: words that are almost never anything else.
NUMBER_WORDS = (
    'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine', 'ten', 'eleven', 'twelve',
    'twenty', 'thirty', 'forty', 'fifty', 'sixty', 'seventy', 'eighty', 'ninety', 'hundred',
    'thousand', 'million', 'billion', 'trillion', 'dozen', 'half', 'halved', 'double', 'doubled',
    'twice', 'triple', 'tripled', 'quarter', 'third', 'thirds', 'percent', 'per cent',
    'trieu', 'nghin', 'ngan', 'tram', 'phan tram', 'gap doi', 'mot nua',
    'juta', 'ribu', 'miliar', 'ratus', 'persen', 'dua kali', 'setengah',
)
_NUMBER_WORD = re.compile(r'(?<![a-z])(?:%s)(?![a-z])' % '|'.join(re.escape(w) for w in NUMBER_WORDS))
_TOKEN = re.compile(r'\{\{fig:([^{}\s]+)\}\}')


def extract_json(text):
    """The first JSON object in a model's answer, or None."""
    if not isinstance(text, str):
        return None
    start = text.find('{')
    while start != -1:
        depth = 0
        for pos in range(start, len(text)):
            if text[pos] == '{':
                depth += 1
            elif text[pos] == '}':
                depth -= 1
                if depth == 0:
                    try:
                        value = json.loads(text[start:pos + 1])
                    except ValueError:
                        break
                    return value if isinstance(value, dict) else None
        start = text.find('{', start + 1)
    return None


def sentence_is_clean(sentence, figure_ids):
    """May this AI-written sentence go into a report?  Pure function, tested offline."""
    if not isinstance(sentence, str):
        return False
    sentence = sentence.strip()
    if not sentence or len(sentence) > MAX_SENTENCE_CHARS or '\n' in sentence:
        return False
    used = _TOKEN.findall(sentence)
    if any(token not in figure_ids for token in used):
        return False
    rest = _TOKEN.sub(' ', sentence)
    if '{' in rest or '}' in rest or '<' in rest or '>' in rest:
        return False
    if any(unicodedata.category(c) in ('Nd', 'Nl', 'No') for c in rest):
        return False
    if any(c in rest for c in '〇一二三四五六七八九十百千万億%‰'):
        return False
    if _NUMBER_WORD.search(fold(rest)):
        return False
    return True
