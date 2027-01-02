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
    'nought', 'naught', 'zilch', 'duo', 'trio', 'quartet', 'twin', 'twins', 'twofold', 'score',
    # Vietnamese without accents: only words that are numbers whatever their accents were
    'muoi', 'tram', 'nghin', 'trieu', 'phan tram', 'gap doi', 'gap ba', 'mot nua',
    # Indonesian
    'nol', 'satu', 'dua', 'tiga', 'empat', 'lima', 'enam', 'tujuh', 'delapan', 'sembilan', 'sepuluh',
    'sebelas', 'belas', 'puluh', 'puluhan', 'ratus', 'ratusan', 'seratus', 'ribu', 'ribuan', 'seribu',
    'juta', 'jutaan', 'sejuta', 'miliar', 'triliun', 'setengah', 'separuh', 'sepertiga', 'seperempat',
    'persen', 'kali lipat', 'dua kali', 'ganda', 'pertama',
    # a cause the figures cannot prove
    'because', 'due to', 'thanks to', 'caused by', 'as a result of', 'driven by', 'owing to',
    'boi vi', 'nguyen nhan', 'karena', 'sebab', 'akibat', 'disebabkan',
)
# Vietnamese number words WITH their accents (read before folding): "sáu" is six, "sau" is after;
# "tư" is fourth, "từ" is from; "làm" (to do) is not "lăm". "năm" is handled apart.
VI_NUMBER_WORDS = ('một', 'hai', 'ba', 'bốn', 'tư', 'sáu', 'bảy', 'bẩy', 'tám', 'chín', 'mười', 'mươi', 'lăm',
                   'rưỡi', 'rưởi', 'nửa', 'trăm', 'nghìn', 'ngàn', 'triệu', 'tỷ', 'tỉ', 'đôi', 'chục', 'vạn')
_VI_NUMBER = re.compile(r'(?<!\w)(?:%s)(?!\w)' % '|'.join(VI_NUMBER_WORDS))
_VI_NOT_NUMBER = re.compile(r'(?<!\w)(?:tỷ lệ|tỉ lệ|tỷ trọng|tỉ trọng)(?!\w)')
_NUMBER_WORD = re.compile(r'(?<![a-z])(?:%s)(?![a-z])' % '|'.join(
    re.escape(w) for w in sorted(NUMBER_WORDS, key=len, reverse=True)))
# thirteen … nineteen, twentieth …, twofold …, fourteenth …
_NUMBER_SHAPE = re.compile(
    r'(?<![a-z])(?:[a-z]+(?:teen|teenth|tieth|fold)'
    r'|(?:doubl|tripl|trebl|quadrupl|quintupl|sextupl|septupl|octupl|halv)[a-z]*'
    r'|(?:ke|se|seper)-?(?:satu|dua|tiga|empat|lima|enam|tujuh|delapan|sembilan|sepuluh|sebelas|puluh|ratus|ribu)[a-z]*'
    r')(?![a-z])')
# Roman numerals, read on the unfolded text (capitals only, two letters or more)
_ROMAN = re.compile(r'(?<![A-Za-z])[IVXLCDM]{2,}(?![A-Za-z])')
# Vietnamese "năm" is "year" or "five". Kept only next to a word that makes it a year.
_NAM = re.compile(r'(?<![a-z])nam(?![a-z])')
_NAM_UNIT = (r'(?! (?:thang|ngay|tuan|gio|nguoi|nhan|lan|phan|phong|bo|cong|quy|ky|muoi|tram|nghin|ngan|'
             r'trieu|ty|ti|dong|usd|vnd|\{))')
_NAM_YEAR = re.compile(
    r'(?<![a-z])(?:(?:trong|hang|moi|ca|dau|cuoi|giua|cua|theo|qua|tung|so voi) nam' + _NAM_UNIT
    + r'|nam (?:nay|ngoai|truoc|qua))(?![a-z])')
_TOKEN = re.compile(r'\{\{fig:([^{}\s]+)\}\}')
# two figures side by side read as one made-up number ("{{a}}{{b}}", "{{a}}.{{b}}", "{{a}}/{{b}}")
_TOKENS_TOUCH = re.compile(r'\}\}[\s.,:/\\\-–—+*x×]*\{\{')
_TOKEN_GLUED = re.compile(r'[^\W_]\{\{|\}\}[^\W_]')
# a sign typed before a figure turns it round
_TOKEN_SIGNED = re.compile(r'[-−–—+±~≈<>≤≥]\s*\{\{')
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


def _drop(text, words):
    for word in words:
        text = re.sub(r'(?<!\w)%s(?!\w)' % re.escape(word), ' ', text)
    return text


def sentence_is_clean(sentence, figure_ids, max_chars=MAX_SENTENCE_CHARS, allow=()):
    """May this AI-written sentence go into a report?  Pure function, tested offline.

    `allow` are number words the caller lets through ("one", "first"): lower case, and for
    Vietnamese with their accents."""
    if not isinstance(sentence, str):
        return False
    # full-width and other look-alike letters, digits and signs read as the plain ones
    sentence = unicodedata.normalize('NFKC', sentence).strip()
    if not sentence or len(sentence) > max_chars or '\n' in sentence:
        return False
    if _TOKENS_TOUCH.search(sentence) or _TOKEN_GLUED.search(sentence) or _TOKEN_SIGNED.search(sentence):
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
    accented = unicodedata.normalize('NFC', rest.lower())
    if _VI_NUMBER.search(_drop(_VI_NOT_NUMBER.sub(' ', accented), allow)):
        return False
    folded = _drop(fold(rest), [fold(w) for w in allow])
    if any(word in folded for word in FORBIDDEN_TEXT):
        return False
    if _NUMBER_WORD.search(folded) or _NUMBER_SHAPE.search(folded):
        return False
    if _NAM.search(_NAM_YEAR.sub(' ', folded)):
        return False
    return True
