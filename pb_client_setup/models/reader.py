"""Local file reading and quote verification. No attachment bytes leave the server."""
import csv
import json
import logging
import re
import unicodedata
from collections import OrderedDict
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import date
from functools import lru_cache
from importlib.util import module_from_spec, spec_from_file_location
from io import BytesIO, StringIO
from pathlib import Path
from threading import Lock
from time import monotonic
from xml.etree import ElementTree
from zipfile import ZipFile

from PIL import Image

from odoo.modules.module import get_module_path


@lru_cache(maxsize=1)
def _reader():
    # The file helper has no application imports. Loading just that helper
    # avoids registering Huddle controllers on sites without that application.
    path = Path(get_module_path('pb_huddle')) / 'models' / 'doc_reader.py'
    spec = spec_from_file_location('_client_setup_local_reader', path)
    reader = module_from_spec(spec)
    spec.loader.exec_module(reader)
    return reader


def picture_text(raw):
    import pytesseract
    with Image.open(BytesIO(raw)) as image:
        if image.width * image.height > 25000000:
            raise WorkbookLimit()
        languages = set(pytesseract.get_languages(config=''))
        lang = '+'.join(item for item in ('eng', 'vie', 'ind') if item in languages)
        return pytesseract.image_to_string(image, lang=lang, timeout=12)


class WorkbookLimit(ValueError):
    """A partial document could change the meaning of a rule."""


def workbook_text(raw, *, departments=False, places=None):
    from openpyxl import load_workbook

    with ZipFile(BytesIO(raw)) as archive:
        entries = archive.infolist()
        if len(entries) > 2000 or sum(e.file_size for e in entries) > 40 * 1024 ** 2:
            raise WorkbookLimit()
    book = load_workbook(BytesIO(raw), read_only=True, data_only=True, keep_links=False)
    try:
        if len(book.worksheets) > 8:
            raise WorkbookLimit()
        lines = []
        names = {}
        left = 80000
        for sheet in book.worksheets:
            # Exporters often format thousands of empty columns. Inspect actual
            # values without padding every row to the declared worksheet width.
            start = len(lines)
            sheet.reset_dimensions()
            column = None
            for number, row in enumerate(sheet.iter_rows(values_only=True), 1):
                if number > 1000 or any(value is not None for value in row[128:]):
                    raise WorkbookLimit()
                if departments:
                    if column is None and number <= 15:
                        hits = [i for i, value in enumerate(row) if str(value).strip().casefold() in
                                ('department', 'department name', 'dept', 'phòng ban', 'bộ phận', 'departemen')]
                        if len(hits) == 1:
                            column = hits[0]
                    elif column is not None and len(row) > column and isinstance(row[column], str):
                        name = ' '.join(row[column].split())
                        if name and len(name) <= 120 and not name.startswith(('=', '+', '-', '@')):
                            names.setdefault(name.casefold(), name)
                        if len(names) > 600:
                            raise WorkbookLimit()
                    continue
                line = nfc(' | '.join('' if v is None else str(v) for v in row[:128]).rstrip(' |'))
                if line:
                    left -= len(line) + bool(lines)
                    if left < 0:
                        raise WorkbookLimit()
                    lines.append(line)
            if places is not None:
                places.append(('sheet ' + nfc(sheet.title), '\n'.join(lines[start:])))
        return list(names.values()) if departments else '\n'.join(lines)
    finally:
        book.close()


def file_text(file, places=None):
    parts = [] if places is not None else None
    body = _file_text(file, parts)
    if parts:
        places.extend((nfc(label), nfc(text)) for label, text in parts)
    return nfc(body)


def _file_text(file, places=None):
    if file.file_size > 10 * 1024 * 1024:
        raise WorkbookLimit()
    suffix = file.name.lower().split('.')[-1]
    raw = file.raw
    if suffix in ('jpeg', 'jpg', 'png', 'webp'):
        return picture_text(raw)
    if suffix == 'pdf':
        # Short text PDFs are still valid sources. Empty scanned pages need
        # a readable copy before the evidence can be checked.
        from PyPDF2 import PdfReader
        pages = PdfReader(BytesIO(raw)).pages
        if len(pages) > 40:
            raise WorkbookLimit()
        content = [page.extract_text() or '' for page in pages]
        if not all(s.strip() for s in content):
            return ''
        if places is not None:
            places.extend(('page %s' % i, text) for i, text in enumerate(content, 1))
        return '\n'.join(content)
    if suffix == 'xlsx':
        return workbook_text(raw, places=places)
    if suffix == 'csv':
        text = raw.decode('utf-8-sig')
        try:
            dialect = csv.Sniffer().sniff(text[:4000], delimiters=',;\t|')
        except csv.Error:
            dialect = 'excel'
        rows = csv.reader(StringIO(text), dialect)
        return '\n'.join(' | '.join(' '.join(cell.split()) for cell in row) for row in rows)
    if suffix in ('docx', 'pptx'):
        # The generic extractor flattens table cells into separate paragraphs.
        # Preserve the row boundaries needed by the local screening step.
        with ZipFile(BytesIO(raw)) as archive:
            if len(archive.infolist()) > 2000 or sum(e.file_size for e in archive.infolist()) > 40 * 1024 ** 2:
                raise WorkbookLimit()
            slides = suffix == 'pptx'
            files = (sorted((int(m[1]), path) for path in archive.namelist()
                            if (m := re.fullmatch(r'ppt/slides/slide(\d+)\.xml', path)))
                     if slides else [(1, 'word/document.xml')])
            if len(files) > 40:
                raise WorkbookLimit()
            parts = []

            def content_of(node):
                return ''.join((t.text or '') if t.tag.endswith('}t') else '\t' if t.tag.endswith('}tab')
                               else '\n' if t.tag.endswith('}br') else '' for t in node.iter())

            def lines(node):
                if node.tag.endswith('}tr'):
                    yield ' | '.join(content_of(cell)
                                     for cell in node if cell.tag.endswith('}tc'))
                elif node.tag.endswith('}p') and not any(t.tag.endswith('}tbl') for t in node.iter()):
                    paragraph = content_of(node)
                    yield paragraph
                    if not _COLUMN.search(paragraph.strip()):
                        yield ''
                elif node.tag.endswith('}t'):
                    yield node.text or ''
                else:
                    for child in node:
                        yield from lines(child)
            for number, path in files:
                content = '\n'.join(lines(ElementTree.fromstring(archive.read(path)))).strip()
                parts.append((('slide ' if slides else 'part ') + str(number), content))
            if places is not None:
                places.extend(parts)
            return '\n'.join(t for _, t in parts)
    if suffix == 'txt':
        kind = 'text'
        _, parts, total = _reader().read_places(kind, raw)
        if len(parts) < total:
            raise WorkbookLimit()
        if places is not None:
            places.extend(parts)
        return ''.join(text for _, text in parts)
    return ''


_active = ContextVar('setup_provider', default=False)


class _Private(logging.Filter):
    def filter(self, record):
        return not _active.get()


@contextmanager
def private_provider():
    guard = _Private()
    loggers = [logging.getLogger('odoo.addons.pb_payroll_ai_insights.ai_providers.' + name)
               for name in ('openai_provider', 'anthropic_provider', 'ollama_provider', 'provider_factory')]
    token = _active.set(True)
    for logger in loggers:
        logger.addFilter(guard)
    try:
        yield
    finally:
        for logger in loggers:
            logger.removeFilter(guard)
        _active.reset(token)


def nfc(text):
    return unicodedata.normalize('NFC', text)


def _fold(word):
    return ''.join(c for c in unicodedata.normalize('NFD', word.casefold().replace('đ', 'd'))
                   if not unicodedata.combining(c))


_WORD = re.compile(r'[^\W\d_]+')
_DIR = Path(__file__).resolve().parents[1] / 'data/reading'
_MASK = re.compile(r'\[(?:(?:person|name)-\d+|word|amount|number|email|phone|record|file|link)\]')
_COLUMN = re.compile(r'[|\t]| {2,}')
_INVISIBLE = re.compile(r'[\u00ad\u200b-\u200f\u2060\ufeff]')
_CONNECT = re.compile(r"[\s,.’'|;/_-]+(?:(?:bin|binti|bt|de|dela|de la|da|van|[sd]/o|a/[lp])\s+)?", re.I)
_CURRENCY = (r'(?:S\$|HKD|Rp|Rs|IDR|VND|₫|đồng|dong|đ|USD|\$|SGD|MYR|RM|THB|฿|INR|₹|PHP|₱|KHR|AUD|'
             r'EUR|€|GBP|£|ringgit|rupiah|baht|pesos?|dollars?|triệu|tr|ngàn|nghìn|tỷ|củ|juta|jt|ribu|rb|'
             r'k|million|mio|m|lakhs?|crores?|lpa)')
_FIGURE = r'\d+(?:[.,]\d+|[ \u00a0]+\d{3}(?!\d)){0,6}'
_SPACE = r'(?:[ \u00a0]*\.)?[ \u00a0]*'
_MONEY = re.compile(rf'(?<!\w){_CURRENCY}{_SPACE}{_FIGURE}|(?<!\d){_FIGURE}{_SPACE}{_CURRENCY}(?![^\W\d_])', re.I)
_PAY = re.compile(r'\b(?:salary|wages?|earns?|earnings?|allowance|pay|gaji|upah|lương|thu nhập|penghasilan|bonus|amount|tunjangan|phụ cấp)\b', re.I)
_BIRTH = re.compile(r'\b(?:birth(?:day|date)?|born|d\.? ?o\.? ?b|sinh|lahir|kelahiran|ulang tahun|ttl)\b', re.I)
_LEAVE_EVENT = re.compile(r'\b(?:leave|days? off|birth of|nghỉ|sinh (?:con|nhật|thường|mổ|đôi)|'
                          r'cuti|izin|libur|melahirkan|anak|ulang tahun)\b', re.I)
_PERSONAL_DATE = re.compile(r'\b(?:born|dob|date of birth|birth date|ngày sinh(?! con\b)|năm sinh|'
                            r'(?:tanggal|tahun|tgl\.?) lahir(?! anak\b))\b|\bbirthday\s*:', re.I)
_AGE = re.compile(r'\b(?:age|umur|usia|tuổi)\b', re.I)
_AGE_LIMIT = re.compile(r'\b(?:(?:under|over|below|above)(?: (?:the )?age of)?|at least|younger than|older than|'
                        r'retirement age|minimum age|maximum age|dưới|trên|từ|tuổi nghỉ hưu|'
                        r'di bawah|di atas|usia pensiun|umur pensiun)(?: is| of| là)?[ :=]*$', re.I)
_BIRTH_LABEL = re.compile(r'(?:date of birth|birth(?: date|day)?|born|dob|ngày sinh|năm sinh|'
                          r'(?:tanggal|tahun|tgl\.?) lahir|kelahiran)', re.I)
_ACCOUNT = re.compile(r'\b(?:account|acct|bank|dbs|rekening|tài khoản|phone|mobile|tel|nik|cccd|passport|id)\b', re.I)
_YEAR = r'(?:19\d\d|20\d\d|2100)'
_TIME = (r'(?:(?:[01]?\d|2[0-3])(?:[:.][0-5]\d(?::[0-5]\d)?|h(?:[0-5]\d)?)|'
         r'(?:0?[1-9]|1[012])(?:[:.][0-5]\d)?(?:am|pm))')
_UNIT = r'(?:days?|hours?|hrs?|minutes?|mins?|weeks?|months?|years?|ngày|giờ|phút|tuần|tháng|năm|hari|jam|menit|minggu|bulan|tahun)'
_MONTH = (r'(?:january|february|march|april|may|june|july|august|september|october|november|december|'
          r'januari|februari|maret|mei|juni|juli|agustus|oktober|desember)')
_DAY = r'(?:0?[1-9]|[12]\d|3[01])'
_WRITTEN_MONTH = rf'(?:{_MONTH}|(?:jan|feb|mar|apr|jun|jul|aug|agu|agt|sept?|oct|okt|nov|dec|des)\.?)'
_ORDINAL = rf'{_DAY}(?:st|nd|rd|th)?'
_SEP = r'(?:[ \u00a0]*[./–‑,-][ \u00a0]*|[ \u00a0]+)'
_NAMED_DATE = (rf'(?:{_ORDINAL}{_SEP}(?:of +)?{_WRITTEN_MONTH}|{_WRITTEN_MONTH}{_SEP}{_ORDINAL}|'
               rf'{_DAY} +(?:tháng|thg) +{_DAY}(?: +năm)?)')
_DAY_MONTH = rf'(?:{_DAY}{_SEP}{_DAY}|{_NAMED_DATE})'
_FULL_DATE = re.compile(
    rf'(?<!\d)(?=(?P<value>(?P<first>\d{{4}}){_SEP}{_DAY_MONTH}|{_DAY_MONTH}{_SEP}(?P<last>\d{{4}})|'
    rf'(?:{_NAMED_DATE}{_SEP}|{_DAY}(?P<sep>[./-]){_DAY}(?P=sep))\d{{2}})(?!\d))', re.I)
_DATE_CELL = re.compile(rf'\d{{4}}|\d[ ./–‑-]+\d|\b{_WRITTEN_MONTH}\b|\d+ +tháng +\d', re.I)
_DATE = re.compile(r'(\d{1,4})([./-])(\d{1,2})\2(\d{1,4})')
_RULE = re.compile(rf'(?:{_YEAR}(?:\s*[-–]\s*{_YEAR})?|{_TIME}(?:\s*[-–]\s*{_TIME})?|'
                   rf'\d{{1,3}}(?:\.\d{{1,2}}){{2,4}}|\d+(?:[.,]\d+)?(?:%|x)|x\d+(?:[.,]\d+)?|'
                   rf'\d{{1,3}}(?:[.,]5)?-?{_UNIT}|\d{{1,3}}(?:[.,]5)?\s*[-–]\s*\d{{1,3}}(?:[.,]5)?)', re.I)
# Match a complete run before considering any of its digits as a rule.
_LEX = re.compile(
    r'(?P<link>(?:https?://|www\.)[^\s<>]+)|(?P<email>\b[\w.+-]{1,64}@[\w-]{1,63}\.[\w.]{1,253}\b)|'
    r'(?P<file>[\w.-]{1,120}\.(?:xlsx?|csv|docx?|pptx?|pdf|txt|jpe?g|png|webp)\b)|'
    rf'(?P<calendar>(?:{_DAY}(?:st|nd|rd|th)? +{_MONTH}|{_MONTH} +{_DAY},?)(?: +{_YEAR})?(?!\w))|'
    r'(?P<record>#\d+)|(?P<phone>\(?\+\s*\d(?:[ ()./\u00a0’\x27–‑-]*\d){5,}|\(\d{2,4}\) *\d{2,4}[ -]\d{3,5}|'
    r'\d(?:[ -]\d){6,})|(?P<account>\(?\d{2,4}\)?[ .‑-]+\d[ .‑-]+\d{5,}|(?:\(\d{2,4}\) *)?\d{2,4}(?:[ -]\d{3,4}){2,})|'
    rf'(?P<amount>{_MONEY.pattern})|(?P<time>{_TIME}(?:[ ]*[-–][ ]*{_TIME})?(?![\w./-]\d|\w))|'
    r'(?P<code>x\d+(?:[.,]\d+)?(?![\w-])|[^\W\d_]+[-_]?\d[\w-]*(?:[./_]\w+)*)|'
    r'(?P<figure>\d+(?:[.,:/\x27’–‑-]\d+|[ ]+[-–][ ]+\d+|[ \u00a0]+\d{2,}(?![:.]\d)){0,12}(?:%|-?[^\W\d_]+\w*)?)|'
    r'(?P<word>[\u0e00-\u0e7f\u1780-\u17ff]+|[^\W\d_]+)', re.I)


def _rule(raw, before, after):
    if _ACCOUNT.search(before[-18:]) and not re.search(r'[|;\n]', before[-10:]):
        return False
    if _DATE.fullmatch(raw) and len(raw) >= 8:
        a, _, b, c = _DATE.fullmatch(raw).groups()
        y, m, d = (a, b, c) if len(a) == 4 else (c, b, a)
        try:
            if int(m) > 12 and len(a) != 4:
                m, d = d, m
            date(int(y), int(m), int(d))
            return bool(re.fullmatch(_YEAR, y)) and not _BIRTH.search(before[-28:] + ' ' + after[:15])
        except ValueError:
            return False
    context = re.split(r'[;\n!?]|\.\s+(?=[A-Z])', before)[-1]
    if _PERSONAL_DATE.search(context):
        return False
    if not _AGE_LIMIT.search(context):
        if re.match(r'\s*(?:years? old|tuổi)\b', after, re.I):
            return False
        if age := _AGE.search(context):
            # A later duration can be part of the rule, even on the same line.
            earlier = re.search(r'\d', context[age.end():]) or re.search(r'\d +(?:tuổi|years? of age)\b', context, re.I)
            if not earlier or not re.match(rf'\s*{_UNIT}\b', after, re.I):
                return False
    if _BIRTH.search(context):
        duration = re.match(rf'\s*{_UNIT}\b', after, re.I) and re.search(
            r'\b(?:after birth|sau sinh|setelah kelahiran)\b', context, re.I)
        if not (_LEAVE_EVENT.search(context) or duration) or not re.fullmatch(r'\d{1,3}(?:[.,][05])?', raw):
            return False
    if re.fullmatch(r'[1-9]\d?(?:st|nd|rd|th)', raw, re.I):
        return int(raw[:-2]) <= 31
    if _RULE.fullmatch(raw):
        if re.fullmatch(r'[\d., –-]+', raw) and not re.match(_YEAR, raw) and re.search('[-–]', raw):
            return all(_rule(n.strip(), '', '') for n in re.split('[-–]', raw))
        return True
    return bool(re.fullmatch(r'(?:0[1-9]?|[1-9]\d{0,2})(?:[.,][05])?', raw) and float(raw.replace(',', '.')) <= 366)


@lru_cache(maxsize=1)
def _dictionary():
    def read(name):
        return frozenset((_DIR / (name + '.txt')).read_text(encoding='utf-8').splitlines())
    en, vi, ind = (read('words_' + lang) for lang in ('en', 'vi', 'id'))
    return en | vi | ind, vi - en - ind, read('given_names')


@lru_cache(maxsize=1)
def _policy_phrases():
    return frozenset(term.casefold() for path in _DIR.glob('*.json') for term in json.loads(path.read_text()))


class _ProofMap(dict):
    def __init__(self):
        super().__init__()
        self.offsets, self.originals, self.spans = [0], {}, []


_GATE = object()
# These words also occur as everyday headings and in policy sentences.
_DUAL = frozenset('bank film max grant bill job first new note view top gift loan page '
                  'học định kỳ quý sáng thông quyền lương chương luật lễ tuyển tham quy hoàn thuận trọng '
                  'thương đại tám lợi tim pagi'.split())
_EXEMPT = {('nam', 'nam'), ('cong', 'ty')}
_CELL_BREAK = re.compile(r' *[|\t] *| {2,}')
_NAME_LEFT = re.compile(r'(\[(?:person|name)-\d+\]|[^\W\d_]+)[ \u00a0-]+$')
_NAME_RIGHT = re.compile(r'[ \u00a0-]+(\[(?:person|name)-\d+\]|[^\W\d_]+)')


def _columns(text, sheet):
    short, labels, private = set(), set(), []
    offset, birth, events = 0, set(), set()
    for line in text.splitlines(keepends=True):
        row = line.rstrip('\r\n')
        if not row.strip():
            birth.clear()
            events.clear()
        elif (sheet or _COLUMN.search(row.strip()) or birth or events
              or _BIRTH.search(row) and len(row.split()) <= 5 and not re.search(r'\d', row)):
            header = offset == 0 and re.search(r'\b(?:probation|department|grade|days|hours)\b', row, re.I)
            start = 0
            for index, sep in enumerate([*_CELL_BREAK.finditer(row), None]):
                end = sep.start() if sep else len(row)
                cell = row[start:end]
                a = offset + start + len(cell) - len(cell.lstrip())
                cell = cell.strip()
                if cell:
                    if index in birth or index in events and _DATE_CELL.search(cell):
                        private.append((a, a + len(cell), 'number'))
                    elif (_BIRTH.search(cell) and not _LEAVE_EVENT.search(cell)
                          and not re.search(r'\d', cell) and len(cell.split()) <= 5
                          and (_BIRTH_LABEL.fullmatch(cell) or cell.casefold() not in _policy_phrases())):
                        birth.add(index)
                    elif _BIRTH.search(cell) and not re.search(r'\d', cell):
                        events.add(index)
                    if len(cell.split()) <= 3 and not (header and cell.casefold() == 'job'):
                        short.update(a + w.start() for w in _WORD.finditer(cell))
                    if (offset == 0 and cell.casefold() == 'hari' and not re.search(r'\d', row)
                            and re.search(r'\b(?:jenis|cuti|jumlah|masa|kerja|jam|izin|libur|keterangan|leave|type)\b', row, re.I)):
                        labels.add(a)
                    if re.fullmatch(r'[A-Za-z]\d{1,2}', cell):
                        labels.add(a)
                if sep:
                    start = sep.end()
        offset += len(line)
    return short, labels, private


def _near_name(before, after, rules):
    if re.search(r'\b(?:chị|anh|ông|bà)[ \u00a0-]+$', before, re.I):
        return True
    for m in (_NAME_LEFT.search(before), _NAME_RIGHT.match(after)):
        if m:
            w = m[1]
            key = w.casefold()
            if w.startswith('[') or w[0].isupper() and (
                    key in rules.given or _fold(w) in rules.parts or key not in rules.safe and key not in rules.phrases):
                return True
    return False


class _Checked(str):
    """Text returned by the local gate, with the proof map kept separately."""

    def __new__(cls, value, token):
        if token is not _GATE:
            raise TypeError('Expected checked text')
        return super().__new__(cls, value)


def gate(text, rules, *, sheet=False):
    """Pure classification in original coordinates, shared by every reader."""
    visible = _INVISIBLE.sub('', text)
    positions = [i for i, c in enumerate(text) if not _INVISIBLE.fullmatch(c)] if visible != text else None
    short, labels, private = _columns(visible, sheet)
    if private:
        chars = list(visible)
        for a, b, _ in private:
            chars[a:b] = ':' * (b - a)
        visible = ''.join(chars)
    words = list(_WORD.finditer(visible))
    known = {}
    for i, j in rules.people(visible, words):
        known[i] = max(j, known.get(i, 0))
    spans, stop = [], 0
    for match in _LEX.finditer(visible):
        a, b = match.span()
        if a < stop:
            continue
        raw, kind = match[0], match.lastgroup
        before, after = visible[max(0, a-32):a], visible[b:b+32]
        if kind == 'calendar':
            if not _BIRTH.search(before + ' ' + after):
                continue
            kind = 'number'
        elif kind == 'account':
            kind = 'number'
        elif kind == 'word':
            word = raw.casefold()
            phrase = rules.phrases.get(word)
            hit = phrase and phrase.match(visible, a)
            if a in known:
                b, kind = known[a], 'person'
            elif hit and not any(i in known for i in range(a+1, hit.end())):
                if _near_name(before, visible[hit.end():hit.end()+32], rules):
                    b, kind = hit.end(), 'name'
                else:
                    stop = hit.end()
                    continue
            elif word == 'x' and re.search(r'\d\s+$', before):
                continue
            elif raw in ('s', 'S') and before.endswith(("'", "’")) and (prev := _WORD.findall(before)):
                if prev[-1].casefold() in rules.safe or prev[-1].casefold() in rules.phrases:
                    continue
            elif re.fullmatch('[A-Z]', raw) and re.match(r'\s*[|\t]', after):
                continue
            elif a in labels:
                continue
            elif (word == 'ai' and re.search(r'(?:^|[.!?\n])[^\S\n]*\Z', before)
                  and re.match(r' +[^\W\d_]', after) and not _near_name(before, after, rules)):
                continue
            elif word in _DUAL and a not in short and not _near_name(before, after, rules):
                continue
            elif any(c.isupper() for c in raw) and (word in rules.given or word not in rules.safe or
                    word in rules.vi and re.search(r'[\w,][^\S\n]*\Z', before)):
                kind = 'name'
            elif word in rules.safe:
                continue
        elif kind in ('code', 'figure', 'time'):
            if kind == 'code' and (a in labels or re.search(r'\bgrade\s+$', before, re.I)
                                   and re.fullmatch(r'[a-zA-Z]\d{1,2}', raw)):
                continue
            left = re.split(r'[|\n;]', before)[-1]
            right = re.split(r'[|\n;]', after)[0]
            adjacent = re.search(_PAY.pattern + r'(?: is| of| là| sebesar)?[ :=]*$', left, re.I) or _PAY.match(right.lstrip())
            if _rule(raw, before, after) and not (adjacent and re.fullmatch(r'\d+(?:[,.]\d+)?', raw)
                    and not re.match(rf'\s+(?:{_UNIT}|times|x|lần|kali)\b', after, re.I)):
                continue
            money = _PAY.search(left) or _PAY.search(right)
            kind = 'amount' if money or re.fullmatch(r'\d{1,3}(?:,\d{2,3}){2,}', raw) else 'number'
        stop = b
        if spans and kind in ('name', 'person') and spans[-1][2] in ('name', 'person') and _CONNECT.fullmatch(
                visible[spans[-1][1]:a]):
            a, _, prev = spans.pop()
            kind = 'person' if 'person' in (prev, kind) else 'name'
        spans.append((a, b, kind))
    # Check complete dates independently of table layout and recognised phrases.
    # Keep a longer mask intact if the date is part of a private identifier.
    for match in _FULL_DATE.finditer(visible):
        year = match['first'] or match['last']
        if not year or int(year) <= rules.today.year - 14:
            private.append((*match.span('value'), 'number'))
    if private:
        merged = []
        for a, b, kind in sorted(spans + private):
            if merged and a < merged[-1][1]:
                start, end, _ = merged.pop()
                a, b, kind = start, max(end, b), 'number'
            merged.append((a, b, kind))
        spans = merged
    return [(positions[a], positions[b-1]+1, k) for a, b, k in spans] if positions else spans


class Masker:
    """Request-local numbering, shared across sources but never across readers."""

    def __init__(self, names, vocabulary=(), *, explicit=(), today=None):
        self.today = today or date.today()
        self.safe, self.vi, self.given = _dictionary()
        self.tokens = {'person': {}, 'name': {}}
        self.parts, self.joined = {}, set()
        self.explicit = {_fold(nfc(w.strip())) for w in explicit if w}
        self.phrases, self.extra = _fixed_phrases().copy(), {}
        self.add_phrases(vocabulary)
        for index, name in enumerate(names):
            if name:
                words = [_fold(w) for w in _WORD.findall(_INVISIBLE.sub('', nfc(name)))]
                for w in words:
                    self.parts.setdefault(w, set()).add(index)
                if len(words) == 1:
                    self.explicit.update(words)
                elif words:
                    self.joined.update((''.join(words), ''.join(reversed(words))))

    def add_phrases(self, vocabulary, *, company=True):
        if company:
            vocabulary = [phrase for phrase in vocabulary if phrase and all(
                w.casefold() not in self.given and (not any(c.isupper() for c in w) or w.casefold() in self.safe)
                for w in _WORD.findall(phrase))]
        for key, phrases in _groups(vocabulary, self.given, local=True).items():
            current = self.extra.setdefault(key, set())
            if not phrases.issubset(current):
                current.update(phrases)
                self.phrases[key] = _compile(current | _fixed_groups().get(key, set()))

    def people(self, text, words):
        parts = [_fold(w[0]) for w in words]
        known = [self.parts.get(w, set()) for w in parts]
        for i, m in enumerate(words):
            part = parts[i]
            if not known[i] and part not in self.joined and part not in self.explicit:
                continue
            exempt = any((parts[k], parts[k+1]) in _EXEMPT and
                         text[words[k].end():words[k+1].start()].isspace()
                         for k in (i-1, i) if 0 <= k < len(words)-1)
            if exempt:
                continue
            if part in self.joined or part in self.explicit or (known[i] and any(c.isupper() for c in m[0])) or (
                    known[i] and m[0].casefold() not in self.safe
                    and (len(part) >= 4 or 'LATIN' not in unicodedata.name(part[0], ''))):
                yield m.span()
            if not known[i]:
                continue
            for j in range(i+1, min(i+5, len(words))):
                if not _CONNECT.fullmatch(text[words[j-1].end():words[j].start()]) or known[i].isdisjoint(known[j]):
                    break
                if (part, parts[j]) not in _EXEMPT:
                    yield m.start(), words[j].end()
            for j in range(i+2, min(i+5, len(words))):
                if (not known[i].isdisjoint(known[j]) and _CONNECT.fullmatch(text[m.end():words[j].start()])
                        and (part, parts[j]) not in _EXEMPT):
                    yield m.start(), words[j].end()
            for direction in (-1, 1):
                j = i
                while 0 <= j+direction < len(words) and abs(j-i) < 4:
                    k = j+direction
                    if len(words[k][0]) != 1 or not re.fullmatch(r'[. \u00a0]+', text[words[min(k,j)].end():words[max(k,j)].start()]):
                        break
                    j = k
                if j != i:
                    yield words[min(i,j)].start(), words[max(i,j)].end()

    def prepare(self, text, *, sheet=False):
        text = nfc(text)
        return self._render(text, gate(text, self, sheet=sheet))

    def _render(self, text, spans):
        mapping, chunks, last = _ProofMap(), [], 0
        mapping.spans = spans
        for start, end, kind in mapping.spans:
            original = text[start:end]
            token = '[' + kind + ']'
            if kind in self.tokens:
                names = self.tokens[kind]
                key = ' '.join(_WORD.findall(_INVISIBLE.sub('', original).casefold()))
                token = names.setdefault(key, '[%s-%s]' % (kind, len(names)+1))
                mapping[token] = original
            mapping.originals[' '.join(original.split())] = token
            chunks.extend((text[last:start], token))
            mapping.offsets.extend(range(last + 1, start + 1))
            mapping.offsets.extend([None] * (len(token) - 1) + [end])
            last = end
        mapping.offsets.extend(range(last + 1, len(text) + 1))
        return _Checked(''.join(chunks) + text[last:], _GATE), mapping

    def request(self, instructions, body):
        clean = self.clean(body, protocol=True)
        if body.get('people') in ('1–50', '51–200', '201–1,000', 'over 1,000'):
            clean['people'] = body['people']
        if re.fullmatch('[A-Z]{2}', body.get('country', '')):
            clean['country'] = body['country']
        return ReadingRequest(instructions, clean, _GATE)

    def clean(self, value, *, protocol=False, parent=None):
        if type(value) is _Checked:
            return value
        if isinstance(value, str):
            if protocol and parent == 'target' and re.fullmatch(r'question_[1-9]\d*', value):
                return value
            return self.prepare(value)[0]
        if isinstance(value, dict):
            result = {}
            # These few keys are generated locally from the request schema.
            alias = {'sources': 'document', 'targets': 'question', 'choice': 'option'}.get(parent)
            for key, item in value.items():
                generated = protocol and isinstance(key, str) and (
                    alias and re.fullmatch(alias + r'_[1-9]\d*', key)
                    or parent == 'who' and key == 'manager2')
                checked = key if generated else self.clean(key)
                result[checked] = self.clean(item, protocol=protocol, parent=key)
            return result
        if isinstance(value, (tuple, list)):
            return [self.clean(item, protocol=protocol) for item in value]
        if type(value) in (int, float):
            number = int(value) if isinstance(value, float) and value.is_integer() else value
            if not _rule(str(number), '', ''):
                return '[number]'
        return value


def _groups(vocabulary, given, local=False):
    groups = {}
    for phrase in filter(None, vocabulary):
        phrase = ' '.join(nfc(phrase).casefold().split())
        start = _LEX.match(phrase)
        if not start or start.lastgroup != 'word' or phrase in given:
            continue
        if local and (re.search(r'[@<>\\]', phrase) or any(
                m.lastgroup != 'word' and not (m.lastgroup in ('figure', 'time') and _rule(m[0], '', ''))
                for m in _LEX.finditer(phrase))):
            continue
        groups.setdefault(start[0], set()).add(phrase)
    return groups


def _compile(phrases):
    parts = [re.escape(t).replace(r'\ ', r'[ \u00a0]+') for t in sorted(phrases, key=lambda t: (-len(t), t))]
    return re.compile('(?:' + '|'.join(parts) + r')(?!\w)', re.I)


@lru_cache(maxsize=1)
def _fixed_groups():
    return _groups(_policy_phrases(), _dictionary()[2])


@lru_cache(maxsize=1)
def _fixed_phrases():
    return {key: _compile(phrases) for key, phrases in _fixed_groups().items()}


def prepare(text, names, vocabulary=(), *, today=None):
    return Masker(names, vocabulary, today=today).prepare(text)


def follow_up(masker, text):
    safe = masker.prepare(text.strip())[0]
    tokens = len(_MASK.findall(safe))
    words = _WORD.findall(_MASK.sub(' ', safe.casefold()))
    small = set('i a the an of to is for on at from and or in he she my his her it this that we do does are can '
                'và là của cho có tôi về ở này các được yang di ke dan atau saya ini itu untuk dari'.split())
    if tokens > len(words) or not set(words) - small:
        return None
    return safe


def restore_deep(value, names):
    if isinstance(value, str):
        return _MASK.sub(lambda m: names.get(m[0], m[0]), value)
    if isinstance(value, dict):
        return {k: restore_deep(v, names) for k, v in value.items()}
    if isinstance(value, list):
        return [restore_deep(v, names) for v in value]
    return value


class ReadingRequest(tuple):
    """Immutable messages. Construction always passes the user body through the gate."""

    __slots__ = ()

    def __new__(cls, instructions, clean, token, *, indent=None):
        if token is not _GATE:
            raise TypeError('Expected a checked reading request')
        return super().__new__(cls, (instructions, json.dumps(clean, ensure_ascii=False, indent=indent)))

    @classmethod
    def for_pay(cls, *args, **kwargs):
        # Numeric samples have different rules from question text. Only the
        # pay builder may supply them, never a caller-supplied message body.
        from .pay_package import build_package
        instructions, body = build_package(*args, **kwargs)
        return cls(instructions, body, _GATE, indent=2)

    def __getitem__(self, index):
        return self.messages()[index]

    def messages(self):
        return [dict(role='system', content=tuple.__getitem__(self, 0)),
                dict(role='user', content=tuple.__getitem__(self, 1))]


def _proof(source, quote):
    safe, text = source['safe'], nfc(source['text'])
    mapping = source['mapping']
    offsets = getattr(mapping, 'offsets', None)
    if safe == text:
        offsets = range(len(text)+1)
    if not offsets or len(offsets) != len(safe)+1:
        return
    # Normalise the supplied excerpt using only whole masks from this source.
    # Recheck each match against the actual originals at that position below.
    supplied = ' '.join(nfc(quote).split())
    if not supplied:
        return
    pieces = re.split('(' + _MASK.pattern + ')', supplied)
    for original, token in sorted(getattr(mapping, 'originals', {}).items(), key=lambda p: -len(p[0])):
        if original and original in supplied:
            for i in range(0, len(pieces), 2):
                pieces[i] = re.sub(r'(?<!\w)' + re.escape(original) + r'(?!\w)', lambda _: token, pieces[i])
    folded = ''.join(pieces)
    pattern = r'\s+'.join(re.escape(w) for w in folded.split(' '))
    found = None
    for match in re.finditer('(?=(' + pattern + '))', safe):
        start, end = match.span(1)
        a, b = offsets[start], offsets[end]
        if a is None or b is None:
            continue
        candidate = text[a:b]
        names = {}
        pos = 0
        at = start
        for mask in _MASK.finditer(safe, start, end):
            left, right = offsets[mask.start()], offsets[mask.end()]
            if left is None or right is None:
                break
            prefix = re.sub(r'\s+', ' ', safe[at:mask.start()])
            if not supplied.startswith(prefix, pos):
                break
            pos += len(prefix)
            value = text[left:right]
            original = ' '.join(value.split())
            if supplied.startswith(mask[0], pos):
                pos += len(mask[0])
            elif supplied.startswith(original, pos):
                pos += len(original)
            else:
                break
            if mask[0] in mapping and mapping.originals.get(original) == mask[0]:
                names[mask[0]] = value
            at = mask.end()
        else:
            if supplied[pos:] != re.sub(r'\s+', ' ', safe[at:end]):
                continue
            if found and found[0] != candidate:
                return
            found = candidate, folded, names
    return found


def _quote_source(source, quote):
    match = _proof(source, quote)
    return match[0] if match else None


def validated(reply, sources, stats=None):
    """Return only statements supported by literal excerpts of the supplied material."""
    if not isinstance(reply, str) or len(reply) > 100000:
        return None
    try:
        result = json.loads(reply.strip().removeprefix('```json').removesuffix('```').strip())
    except (ValueError, RecursionError):
        return None
    if not isinstance(result, dict) or not isinstance(result.get('requirements'), list):
        return None
    if stats is not None:
        stats['suggested'] = len(result['requirements'])
    rows = []
    for proposal in result['requirements'][:80]:
        if not isinstance(proposal, dict):
            continue
        quote, statement, key, topic = [proposal.get(field) for field in ('quote', 'statement', 'source', 'topic')]
        if not all(isinstance(v, str) and v.strip() and '\x00' not in v for v in (quote, statement, key, topic)):
            continue
        if key not in sources or not 3 <= len(quote.strip()) <= 800 or len(statement) > 1500:
            continue
        source = sources[key]
        proof = _proof(source, quote)
        if not proof:
            continue
        original, folded, names = proof
        if len(_WORD.findall(_MASK.sub(' ', folded))) < 3:
            continue
        if not original or len(original) > 800 or original not in nfc(source['text']) or re.search('odoo', original, re.I):
            continue
        text = restore_deep(statement.strip(), names)
        if re.search(r'odoo|<[^>]+>|\b[a-z]+\.[a-z]+\.[a-z]+|[\x00-\x08\x0b-\x1f]', text, re.I):
            continue
        if proposal.get('kind') not in ('set', 'draft', 'ask', 'todo'):
            continue
        if not re.fullmatch('[a-z0-9_-]{1,80}', topic):
            continue
        places = source.get('places') or []
        place = next((label for label, part in places if original in nfc(part)), '')
        if places and not place:
            continue
        rows.append(dict(proposal, statement=text, quote=original, place=place, quoted_names=names))
    return rows


class DocumentCache:
    """Small worker-local cache. The caller must check file access on every hit."""

    def __init__(self):
        self.entries = OrderedDict()
        self.lock = Lock()

    def get(self, key):
        with self.lock:
            now = monotonic()
            while self.entries and next(iter(self.entries.values()))[0] <= now:
                self.entries.popitem(last=False)
            return self.entries.get(key, (None, None))[1]

    def put(self, key, result):
        with self.lock:
            self.entries.pop(key, None)
            self.entries[key] = (monotonic() + 300, result)
            while len(self.entries) > 12:
                self.entries.popitem(last=False)


def screen_document(masker, text, places=(), filename=''):
    """Only retained blocks can be used for the prompt or local proof."""
    kept, skipped = [], []
    if filename.lower().endswith('.txt'):
        places = []
    for label, part in places or [('', text)]:
        sheet = label.startswith('sheet ') or filename.lower().endswith(('.xlsx', '.csv'))
        for index, (lines, structured) in enumerate(_blocks(part, sheet), 1):
            block = '\n'.join(lines)
            location = label or 'part %s' % index
            safe, mapping = masker.prepare(block, sheet=sheet)
            if structured:
                # A single name may occupy several cells. Count them before merging.
                marked = list(block)
                for start, end, _ in mapping.spans:
                    marked[start:end] = re.sub(r'[^\s|]+', lambda m: '~' * len(m[0]), block[start:end])
                marked = ''.join(marked)
                cells = [c for c in _COLUMN.split(marked.replace('\n', '|')) if c.strip()]
                hidden = sum('~' in c and not re.search(r'\w', c) for c in cells)
                tokens = len(_MASK.findall(safe))
                words = len(re.findall(r'\w+', marked))
                if tokens * 5 > (tokens + words) * 2 or hidden * 5 > len(cells) * 2:
                    skipped.append(location)
                    continue
            kept.append((location, block))
            retained = safe, mapping
    if not kept:
        return None, list(dict.fromkeys(skipped))
    original = '\n\n'.join(block for _, block in kept)
    safe, mapping = retained if len(kept) == 1 else masker.prepare(
        original, sheet=filename.lower().endswith(('.xlsx', '.csv')))
    return dict(text=original, places=kept, safe=safe, mapping=mapping), list(dict.fromkeys(skipped))


def _blocks(text, sheet):
    if sheet:
        if text.strip():
            yield text.splitlines(), True
        return
    run, current = [], None
    for line in [*text.splitlines(), '']:
        mode = 'table' if _COLUMN.search(line.strip()) else 'short' if len(line) < 48 else 'paragraph'
        if run and (not line.strip() or current != mode):
            yield run, current == 'table' or current == 'short' and len(run) >= 4
            run = []
        if line.strip():
            run.append(line)
        current = mode
