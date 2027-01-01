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

            def lines(node):
                if node.tag.endswith('}tr'):
                    yield ' | '.join(' '.join(t.text or '' for t in cell.iter() if t.tag.endswith('}t'))
                                     for cell in node if cell.tag.endswith('}tc'))
                elif node.tag.endswith('}p') and not any(t.tag.endswith('}tbl') for t in node.iter()):
                    paragraph = ''.join((t.text or '') if t.tag.endswith('}t') else '\t' if t.tag.endswith('}tab') else ''
                                        for t in node.iter())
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
_POLICY = """
is are does do what when how will can the on for in during about please explain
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
_CURRENCY = (r'(?:S\$|HKD|Rp|Rs|IDR|VND|₫|đồng|dong|đ|USD|\$|SGD|MYR|RM|THB|฿|INR|₹|PHP|₱|KHR|AUD|'
             r'EUR|€|GBP|£|ringgit|rupiah|baht|pesos?|dollars?|triệu|tr|ngàn|nghìn|tỷ|củ|juta|jt|ribu|rb|'
             r'k|million|mio|m|lakhs?|crores?)')
_FIGURE = r'\d+(?:[.,]\d+|[ \u00a0]+\d{3}(?!\d)){0,6}'
_SPACE = r'(?:[ \u00a0]*\.)?[ \u00a0]*'
_MONEY = re.compile(rf'(?<!\w){_CURRENCY}{_SPACE}{_FIGURE}|(?<!\d){_FIGURE}{_SPACE}{_CURRENCY}(?![^\W\d_])', re.I)
_PAY = re.compile(r'\b(?:salar(?:y|ies)|wages?|pay|paid|earns?|earned|earning[s]?|gaji|upah|lương|thu nhập|'
                  r'penghasilan|bonuses|bonus|allowances?|tunjangan|phụ cấp)\b', re.I)
_EMAIL = re.compile(r'\b[\w.+-]{1,64}@[\w-]{1,63}\.[\w.]{1,253}\b')
_PHONE = re.compile(r'\+[ \t]*\d(?:[ ()./\u00a0’\x27–‑-]*\d){5,}')
_LONG = re.compile(r'(?<!\d)\d(?:[ .\u00a0/\x27’–‑-]*\d){6,}')
_GROUPED = re.compile(r'(?<!\d)\d{1,3}(?:,\d{2,3})+,\d{3}(?!\d)')
_ID = re.compile(r'(?<![^\W_])[^\W_]+(?:[-–‑][^\W_]+)?(?![^\W_])')
_DATE = re.compile(r'(\d{1,4})([./-])(\d{1,2})\2(\d{1,4})')
_RULE = re.compile(r'(?<!\w)(?:(?:19|20)\d\d[ \u00a0]*[-–][ \u00a0]*(?:19|20)\d\d|FY\d{4}|ISO\d{3,6}|'
                   r'\d{1,3}(?:days?|hours?|minutes?|weeks?|months?|years?|ngày|giờ|hari|jam)|'
                   r'(?:[01]?\d|2[0-3])[:.][0-5]\d(?::[0-5]\d)?)(?!\w)', re.I)


def _values(text):
    for pattern, kind in ((_EMAIL, 'email'), (_MONEY, 'amount'), (_PHONE, 'phone'),
                          (_GROUPED, 'amount'), (_VALUE_SCRUB[2][0], 'record')):
        for m in pattern.finditer(text):
            yield m.start(), m.end(), kind
    # Keep the character positions unchanged when separating adjacent rules.
    plain = _RULE.sub(lambda m: '!' * len(m[0]), text)
    plain = _DATE.sub(lambda m: '!' * len(m[0]) if _date(m[0]) else m[0], plain)
    for m in _LONG.finditer(plain):
        if not (re.fullmatch(r'\d+(?:\.\d+)?', m[0]) and plain.startswith('%', m.end())):
            yield m.start(), m.end(), 'number'
    for m in _ID.finditer(plain):
        value = re.sub('[-–‑]', '', m[0])
        if not re.fullmatch(r'person-\d+', m[0], re.I) and len(value) >= 6 and any(c.isdigit() for c in value) and any(c.isalpha() for c in value):
            yield m.start(), m.end(), 'number'
    for m in re.finditer(r'(?<!\d)\d{1,3}(?:[.,]\d{3})+(?:[.,]\d{2})?(?!\d)|(?<!\d)\d{4,}', plain):
        context = plain[max(0, m.start()-120):m.start()] + ' # ' + plain[m.end():m.end()+120]
        before, _, after = context.partition(' # ')
        if (re.search(r'\b(?:bank|account|id|nik|npwp|rekening|cccd|cmnd|passport|tài khoản)\W*$', before, re.I)
                or any(len(_WORD.findall(before[p.end():])) <= 3 for p in _PAY.finditer(before))
                or any(len(_WORD.findall(after[:p.start()])) <= 3 for p in _PAY.finditer(after))):
            yield m.start(), m.end(), 'amount'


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
        self.originals = {}


@lru_cache(maxsize=2)
def catalogue_terms(language):
    """Only bundled question copy. A language may not yet be installed on this site."""
    if language not in ('vi_VN', 'id_ID'):
        return ()
    path = Path(__file__).resolve().parents[1] / 'i18n' / (language + '.po')
    return tuple(entry.msgstr for entry in polib.pofile(str(path))
                 if not entry.obsolete and any(ref.startswith('model:pb.cs.question,')
                     or ref.endswith('/models/question_editor.py') for ref, _ in entry.occurrences))


_INVISIBLE = re.compile(r'[\u00ad\u200b-\u200f\u2060\ufeff]')
_HONOR = re.compile(r'\b(?:anh|chị|em|cô|chú|bác|ông|bà|mr|mrs|ms|miss|mdm|dr|pak|bapak|bpk|bu|ibu|'
                    r'mas|mbak|sdr|sdri|encik|puan|khun|contact is|contact person is|người liên hệ là|'
                    r'narahubung adalah)\.?[^\S\r\n]+', re.I)
_FAMILY = set('nguyen tran le pham hoang huynh phan vu vo dang bui do ho ngo duong ly'.split())
_CONNECTOR = re.compile(r'[^\S\r\n]+(?:(?:bin|binti|bt|de|dela|de la|da|van|[sd]/o|a/[lp])[^\S\r\n]+)?', re.I)
_KNOWN_GAP = re.compile(r"[\s,.’'|;/_-]+")
_COMMON = {'nam', 'mai', 'an', 'hoa', 'cong', 'ty'}


def _visible(text):
    return _INVISIBLE.sub('', text)


@lru_cache(maxsize=1)
def _policy_phrases():
    return frozenset(_plain(term) for path in (Path(__file__).resolve().parents[1] / 'data/reading').glob('*.json')
                     for term in json.loads(path.read_text(encoding='utf-8')))


@lru_cache(maxsize=1)
def _regional_index():
    index = {}
    for phrase in _policy_phrases():
        words = phrase.split()
        if len(words) > 1:
            index.setdefault(words[0], []).append(words)
    return index


class Masker:
    """Index names once per request. Never use a global cache for company data."""

    def __init__(self, names, vocabulary=(), *, explicit=()):
        self.safe = {word.casefold() for text in (_POLICY, *vocabulary) if text
                     for word in _WORD.findall(nfc(text))}
        self.phrases = _policy_phrases() | {_plain(t) for t in vocabulary if t and len(t) <= 100}
        self.explicit = {_fold(nfc(name.strip())) for name in explicit if name}
        self.parts = {}
        self.joined = set()
        for index, name in enumerate(names):
            if name:
                words = [_fold(w) for w in _WORD.findall(_visible(nfc(name)))]
                for word in words:
                    self.parts.setdefault(word, set()).add(index)
                if len(words) > 1:
                    self.joined.update((''.join(words), ''.join(reversed(words))))
        self.joined_lengths = sorted({len(w) for w in self.joined if 4 <= len(w) <= 100})

    def _safe_heading(self, text, words, folded, start, end):
        if ' '.join(folded[start:end+1]) in self.phrases:
            return True
        # A regional phrase can include punctuation or lower-case connectors.
        # Never treat its individual words as a dictionary of safe names.
        for at in range(max(0, start-12), end+1):
            for phrase in _regional_index().get(folded[at], ()):
                stop = at + len(phrase)
                if stop <= end or folded[at:stop] != phrase:
                    continue
                if at > start and (folded[start] in _FAMILY or any(
                        m[0].casefold() not in self.safe for m in words[start:at])):
                    continue
                if not re.search(r'[\n\r|;\t]', text[words[at].start():words[stop-1].end()]):
                    return True
        return folded[start] not in _FAMILY and all(
            w[0].casefold() in self.safe for w in words[start:end+1])

    def _people(self, text):
        words = list(_WORD.finditer(text))
        folded = [_fold(m[0]) for m in words]
        known = [self.parts.get(w, set()) for w in folded]
        # Known identities can span punctuation in an import. Shape guesses
        # are confined to one cell on one line.
        for i, m in enumerate(words):
            word, part = m[0], folded[i]
            latin = 'LATIN' in unicodedata.name(word[0], '')
            embedded = (m.end() < len(text) and text[m.end()] in '.@' and len(part) <= 255 and
                        any(part[j:j+n] in self.joined for n in self.joined_lengths
                            for j in range(len(part)-n+1)))
            if (part in self.joined or embedded or part not in _COMMON and
                    (part in self.explicit or known[i] and (not latin or len(word) >= 4)
                     and word.casefold() not in self.safe)):
                yield m.start(), m.end(), 'person'
            if not known[i]:
                continue
            for j in range(i+1, min(i+5, len(words))):
                gap = text[m.end():words[j].start()]
                if (j == i+1 and _KNOWN_GAP.fullmatch(gap)) or _CONNECTOR.fullmatch(gap):
                    if (not known[i].isdisjoint(known[j])
                            and (part, folded[j]) not in {('nam', 'nam'), ('cong', 'ty')}):
                        yield m.start(), words[j].end(), 'person'
            for direction in (-1, 1):
                j = i
                while 0 <= j+direction < len(words) and abs(j-i) < 4:
                    k = j+direction
                    if len(words[k][0]) != 1 or not re.fullmatch(
                            r'[. \u00a0]+', text[words[min(k,j)].end():words[max(k,j)].start()]):
                        break
                    j = k
                if j != i:
                    yield words[min(i,j)].start(), words[max(i,j)].end(), 'person'

        for title in _HONOR.finditer(text):
            local = _plain(text[title.start():title.start()+100].splitlines()[0]).split()
            if any(' '.join(local[:n]) in _policy_phrases() for n in range(2, min(len(local), 8)+1)):
                continue
            start = end = title.end()
            contact = len(title[0].strip().split()) > 1
            for _ in range(4):
                match = _WORD.match(text, end)
                if not match or (match[0].casefold() in self.safe and _fold(match[0]) not in self.parts
                                 and not (start == end and (contact or _fold(match[0]) in _COMMON))):
                    break
                yield start, match.end(), 'person'
                end = re.compile(r'[^\S\r\n]*').match(text, match.end()).end()

        i = 0
        while i < len(words):
            if not words[i][0][0].isupper():
                i += 1
                continue
            j = i
            while j+1 < len(words):
                k = j+1
                if not words[k][0][0].isupper():
                    while k < len(words) and k-j <= 3 and folded[k] in (
                            'de', 'la', 'da', 'dela', 'bin', 'binti', 'bt', 'van', 's', 'a', 'd', 'o', 'p', 'l'):
                        k += 1
                if (k >= len(words) or not words[k][0][0].isupper()
                        or not _CONNECTOR.fullmatch(text[words[j].end():words[k].start()])):
                    break
                j = k
            if j > i and not self._safe_heading(text, words, folded, i, j):
                yield words[i].start(), words[j].end(), 'person'
            i = j+1

    def _spans(self, text):
        positions = None
        if _INVISIBLE.search(text):
            positions = [i for i, c in enumerate(text) if not _INVISIBLE.fullmatch(c)]
            text = _visible(text)
        spans = list(self._people(text))
        spans.extend(_values(text))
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
        if positions:
            return [(positions[a], positions[b-1]+1, kind) for a, b, kind in merged]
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
            mapping.originals[' '.join(text[start:end].split())] = token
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
    visible = _visible(line)
    if mapping.covered * 3 > len(line):
        return None
    pay = _PAY.search(visible) or re.search(r'\b(?:gets|receives)\b', visible, re.I)
    if (pay or '[person-' in safe) and re.search(r'\d{3}', visible):
        return None
    if re.search(r'\d', visible) and _HONOR.search(visible):
        if '[person-' in safe:
            return None
        for title in _HONOR.finditer(safe):
            word = _WORD.match(safe, title.end())
            if _MASK.match(safe, title.end()) or word and word[0].casefold() not in masker.safe:
                return None
    return safe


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
    folded = supplied
    for original, token in sorted(getattr(mapping, 'originals', {}).items(), key=lambda p: -len(p[0])):
        if original and original in folded:
            folded = re.sub(r'(?<!\w)' + re.escape(original) + r'(?!\w)', lambda _: token, folded)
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
            if mapping.get(mask[0]) == value:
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
        text = restore_names(statement.strip(), names)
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


def _plain(value):
    return ' '.join(re.findall(r'[^\W\d_]+', _fold(_visible(value))))


def private_file(*labels):
    for label in labels:
        if not label:
            continue
        words = _plain(re.sub(r'(?<=[a-z])(?=[A-Z])', ' ', label))
        if re.search(r'\b(?:people|personnel|employees?|staff|payrolls?|pay|payslips?|wages?|salar(?:y|ies)|'
                     r'stafflist|employeelist|paylist|bankaccounts?|banks?|banking|nhan vien|nhan su|luong|ngan hang|gaji|penggajian|upah|'
                     r'karyawan|pegawai|rekening|pembayaran|tien cong)\b', words):
            return True
    return False


_HEADERS = set("""
name|names|full name|first|last|first name|given name|last name|last first|first last|family name|surname|employee|staff|
person|worker|ho|ten|ho ten|ho va ten|ten day du|nhan vien|ma nhan vien|ma so thue|so tai khoan|
nama|nama lengkap|nama depan|nama belakang|karyawan|pegawai|nik|npwp|ktp|cccd|cmnd|passport|id|
tax|bank|account|acct|rekening|tai khoan|salary|wage|wages|pay|payroll|gaji|upah|luong|net|gross|
amount|so tien|jumlah|penghasilan|thu nhap|pajak|thue|ngan hang|ho chieu|paspor|iban|identity|
identifier|no ktp|ma nv|ten nv|ho dem|ten rieng|ten dem|ho va chu lot|thuong|bonus|nominal
""".strip().replace('\n', '').split('|'))
_COLUMN = re.compile(r'\s*(?:[|;\t]| {2,})\s*')
_MASK = re.compile(r'\[(?:person-\d+|amount|number|email|phone|record)\]')


def _sensitive_header(lines):
    rows = [_COLUMN.split(line.strip()) for line in lines]
    for i, row in enumerate(rows):
        for j, cell in enumerate(row):
            if not cell or len(cell) > 100 or not any(c.isalpha() for c in cell):
                continue
            label = _plain(cell)
            if label in _HEADERS or (len(row) > 1 and len(label.split()) <= 6 and
                                      any(w in _HEADERS for w in label.split())):
                return True
            if re.search(r'\b(?:allowances?|phu cap|tunjangan)\b', label) and any(
                    j < len(r) and re.search(r'\d', r[j]) for r in rows[i+1:]):
                return True
    return False


def _blocks(text):
    run, table = [], False
    for line in text.splitlines():
        columns = bool(_COLUMN.search(line.strip()))
        if not line.strip() or columns != table:
            if run:
                yield run, table
            run = []
        if line.strip():
            run.append(line)
        table = columns
    if run:
        yield run, table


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
    if private_file(filename):
        return None, ['']
    if filename.lower().endswith('.txt'):
        # Fixed-size text chunks are not boundaries between rows or paragraphs.
        places = []
    for label, part in places or [('', text)]:
        if not part.strip():
            continue
        sheet = label.startswith('sheet ') or filename.lower().endswith(('.xlsx', '.csv'))
        if sheet and (private_file(label) or _sensitive_header(part.splitlines())):
            skipped.append(label)
            continue
        for index, (lines, table) in enumerate(_blocks(part), 1):
            block = '\n'.join(lines)
            location = label or 'part %s' % index
            if table and _sensitive_header(lines):
                skipped.append(location)
                continue
            safe, mapping = masker.prepare(block)
            data = safe.splitlines()
            if table and len(lines) >= 3:
                if not re.search(r'\d', lines[0]):
                    data = data[1:]
                hits = sum(bool(_MASK.search(row) or re.search(r'\d{5}', row)) for row in data)
                if not data or hits * 10 > len(data) * 3:
                    skipped.append(location)
                    continue
            if safe.count('[person-') * 1000 > len(block) * 4 or mapping.covered * 4 > len(block):
                skipped.append(location)
                continue
            kept.append((location, block))
            retained = safe, mapping
    if not kept:
        return None, list(dict.fromkeys(skipped))
    original = '\n\n'.join(block for _, block in kept)
    safe, mapping = retained if len(kept) == 1 else masker.prepare(original)
    return dict(text=original, places=kept, safe=safe, mapping=mapping), list(dict.fromkeys(skipped))
