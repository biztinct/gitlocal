"""Local file reading and quote verification. No attachment bytes leave the server."""
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import date
from functools import lru_cache
import unicodedata
from importlib.util import module_from_spec, spec_from_file_location
from io import BytesIO
from zipfile import ZipFile
import json
import logging
from pathlib import Path
import re

from PIL import Image
import polib

from odoo.modules.module import get_module_path
from odoo.addons.pb_payroll_ai_insights.models.ai_redaction import (
    _VALUE_SCRUB, restore_names,
)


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
    if suffix in ('docx', 'txt', 'pptx'):
        kind = {'docx': 'word', 'txt': 'text', 'pptx': 'slides'}[suffix]
        _, parts, total = _reader().read_places(kind, raw)
        if len(parts) < total:
            raise WorkbookLimit()
        if places is not None:
            places.extend(parts)
        return '\n'.join(text for _, text in parts)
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
_POLICY = """
annual leave head office sick paid unpaid parental maternity paternity compassionate casual
holiday public holidays personal medical time off work working hours days weeks months years
standard normal base basic gross net salary pay payment allowance overtime rate regular shift bonus contribution
day night breaks break rest lunch meal transport travel business expenses insurance tax income
social health department human resources job level title cost centre center place payroll
employee staff policy rules contract probation period start end date manager approval balance
carry over forward request requests calendar weekend weekends flexible training full part
january february march april may june july august september october november december
monday tuesday wednesday thursday friday saturday sunday
nghỉ phép năm ngày lễ tết tuần làm việc giờ hành chính văn phòng trụ sở chính
lương cơ bản mức tối thiểu phụ cấp ăn trưa đi lại chức vụ công tác phí bảo hiểm xã hội y tế
thất nghiệp thuế thu nhập cá nhân nhân sự bảng chấm công tháng tăng ca đêm thêm giờ
nghỉ ốm thai sản không hưởng có hưởng chế độ thời gian thử việc hợp đồng lao động
phòng ban địa điểm làm việc quy định chính sách thứ hai ba tư năm sáu bảy chủ nhật
một hai bốn tám chín mười mươi
cuti tahunan sakit bersama melahirkan berbayar tanpa gaji hari libur nasional kantor pusat
jam kerja lembur upah pokok tunjangan makan transportasi perjalanan dinas asuransi kesehatan
pajak penghasilan waktu istirahat karyawan departemen jabatan masa percobaan jadwal malam
minggu akhir pekan kebijakan peraturan persetujuan pembayaran penggajian manusia sumber daya
januari februari maret april mei juni juli agustus september oktober november desember
senin selasa rabu kamis jumat sabtu minggu
"""
_CURRENCY = r'(?:S\$|Rp|IDR|VND|₫|đ|USD|\$|SGD|MYR|RM|THB|฿|INR|₹|PHP|₱|KHR|AUD|EUR|€|GBP|£)'
_UNIT = r'(?:triệu|tr|nghìn|juta|jt|ribu|rb|k|million|lakh|crore)'
# Bound the grouped suffix so a long column of three-digit cells is linear.
_FIGURE = r'\d+(?:[.,]\d+|\s+\d{3}(?!\d)){0,6}'
_MONEY = re.compile(rf'(?<![^\W\d_]){_CURRENCY}\s*{_FIGURE}|(?<!\d){_FIGURE}\s*(?:{_CURRENCY}|{_UNIT})(?![^\W\d_])', re.I)
_PHONE = re.compile(r'\+\s*\d(?:[\s().-]*\d){5,}')
_LONG = re.compile(r'\d(?:[.\s-]*\d){6,}')
_GROUPED = re.compile(r'(?<!\d)\d{1,3}(?:,\d{3}){2,}(?!\d)')
_ID = re.compile(r'(?<![^\W_])(?=[^\W_]{6,}(?![^\W_]))(?=[^\W_]*\d)(?=[^\W_]*[^\W\d_])[^\W_]+')
_DATE = re.compile(r'(\d{1,4})([.-])(\d{1,2})\2(\d{1,4})')


def _date(value):
    match = _DATE.fullmatch(value)
    if not match:
        return False
    a, _, b, c = match.groups()
    try:
        if len(a) == 4:
            date(int(a), int(b), int(c))
        elif len(c) == 4:
            if int(b) > 12:
                date(int(c), int(a), int(b))
            else:
                date(int(c), int(b), int(a))
        else:
            return False
        return True
    except ValueError:
        return False


class _ProofMap(dict):
    """Names and positions for this source only. Never included in the prompt."""

    def __init__(self):
        super().__init__()
        self.offsets = [0]
        self.covered = 0


@lru_cache(maxsize=2)
def catalogue_terms(language):
    """Only bundled question copy. A language may not yet be installed on this site."""
    if language not in ('vi_VN', 'id_ID'):
        return ()
    path = Path(__file__).resolve().parents[1] / 'i18n' / (language + '.po')
    return tuple(entry.msgstr for entry in polib.pofile(str(path))
                 if not entry.obsolete and any(ref.startswith('model:pb.cs.question,')
                     or ref.endswith('/models/question_editor.py') for ref, _ in entry.occurrences))


class Masker:
    """Index names once per request. Never use a global cache for company data."""

    def __init__(self, names, vocabulary=(), *, explicit=()):
        self.safe = {word.casefold() for text in (_POLICY, *vocabulary) if text
                     for word in _WORD.findall(nfc(text))}
        # An explicitly supplied one-word approver or message author is a
        # complete identity, even if their spelling also occurs in guidance.
        self.explicit = {_fold(nfc(name.strip())) for name in explicit if name}
        self.parts = {}
        for index, name in enumerate(names):
            if name:
                for word in _WORD.findall(nfc(name)):
                    self.parts.setdefault(_fold(word), set()).add(index)

    def _people(self, text):
        # Consecutive parts from the same person cover any order, including
        # omitted middle names. Test the original spans, not folded offsets.
        previous = None
        run = []
        unsafe = False
        for match in _WORD.finditer(text):
            word = match[0]
            folded = _fold(word)
            ids = self.parts.get(folded)
            safe = word.casefold() in self.safe
            if folded in self.explicit or (ids and len(word) >= 4 and not safe):
                yield match.start(), match.end(), 'person'
            gap = text[previous.end():match.start()] if previous else ''
            if (previous and ids and re.fullmatch(r'[\s,\u2019\x27-]+', gap)
                    and not ids.isdisjoint(self.parts.get(_fold(previous[0]), ()))):
                yield previous.start(), match.end(), 'person'
            capital = word[0].isupper()
            if not capital or not gap.isspace():
                if len(run) >= 2 and unsafe:
                    yield run[0].start(), run[-1].end(), 'person'
                run, unsafe = [], False
            if capital:
                run.append(match)
                unsafe |= not safe
            previous = match
        if len(run) >= 2 and unsafe:
            yield run[0].start(), run[-1].end(), 'person'

    def _spans(self, text):
        spans = list(self._people(text))
        for pattern, kind in [(_VALUE_SCRUB[0][0], 'email'), (_PHONE, 'phone'), (_MONEY, 'amount'),
                              (_GROUPED, 'amount'), (_LONG, 'number'), (_ID, 'number'), (_VALUE_SCRUB[2][0], 'record')]:
            for m in pattern.finditer(text):
                if pattern is _LONG and (_date(m[0]) or (
                        re.fullmatch(r'\d+(?:\.\d+)?', m[0]) and text.startswith('%', m.end()))):
                    continue
                spans.append((m.start(), m.end(), kind))
        # Overlapping masks must never leave a prefix or tail exposed. A
        # number/email is never restorable through a person placeholder.
        merged = []
        priority = ['person', 'record', 'number', 'amount', 'phone', 'email']
        for start, end, kind in sorted(spans):
            if merged and start < merged[-1][1]:
                start, last, prior = merged.pop()
                end = max(end, last)
                kind = max(prior, kind, key=priority.index)
            merged.append((start, end, kind))
        return merged

    def prepare(self, text):
        text = nfc(text)
        mapping = _ProofMap()
        chunks, last = [], 0
        tokens = {}
        reserved = set(re.findall(r'\[person-\d+\]', text, re.I))
        index = 0
        for start, end, kind in self._spans(text):
            token = '[' + kind + ']'
            if kind == 'person':
                original = text[start:end]
                if original not in tokens:
                    index += 1
                    while f'[person-{index}]' in reserved:
                        index += 1
                    tokens[original] = f'[person-{index}]'
                    mapping[tokens[original]] = original
                token = tokens[original]
            chunks.extend((text[last:start], token))
            mapping.covered += end - start
            mapping.offsets.extend(range(last + 1, start + 1))
            mapping.offsets.extend([None] * (len(token) - 1))
            mapping.offsets.append(end)
            last = end
        mapping.offsets.extend(range(last + 1, len(text) + 1))
        return ''.join(chunks) + text[last:], mapping

    def clean(self, value):
        if isinstance(value, str):
            return self.prepare(value)[0]
        if isinstance(value, dict):
            return {self.clean(k): self.clean(v) for k, v in value.items()}
        if type(value) in (int, float) and abs(value) >= 1_000_000:
            return '[number]'
        if isinstance(value, (tuple, list)):
            return [self.clean(item) for item in value]
        return value


def prepare(text, names, vocabulary=()):
    return Masker(names, vocabulary).prepare(text)


def follow_up(masker, text):
    line = nfc(text.strip())
    safe, mapping = masker.prepare(line)
    return None if mapping.covered * 3 > len(line) else safe


def _quote_source(source, quote):
    # Use the very same offsets that produced the prompt. A partial token
    # can never prove a quote, even when its apparent spelling is plausible.
    safe, text = source['safe'], nfc(source['text'])
    quote = nfc(quote)
    if safe == text:
        return quote if quote in text else None
    offsets = getattr(source['mapping'], 'offsets', None)
    if not offsets or len(offsets) != len(safe) + 1:
        return
    if quote not in safe:
        # Also accept an exact restored quote at complete mask boundaries.
        if quote not in text:
            return
        inverse = {offset: i for i, offset in enumerate(offsets) if offset is not None}
        a = text.index(quote)
        b = a + len(quote)
        if a in inverse and b in inverse:
            masked = safe[inverse[a]:inverse[b]]
            if masked and _quote_source(source, masked) == quote:
                return quote
        return
    original = None
    start = safe.find(quote)
    while start >= 0:
        a, b = offsets[start], offsets[start + len(quote)]
        if a is not None and b is not None:
            candidate = text[a:b]
            if original is not None and original != candidate:
                return
            original = candidate
        start = safe.find(quote, start + 1)
    return original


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
        original = _quote_source(source, quote)
        if not original or len(original) > 800 or original not in nfc(source['text']) or re.search('odoo', original, re.I):
            continue
        text = restore_names(statement.strip(), source['mapping'])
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
        rows.append(dict(proposal, statement=text, quote=original, place=place))
    return rows
