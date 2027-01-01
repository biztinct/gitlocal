"""Local file reading and quote verification. No attachment bytes leave the server."""
from contextlib import contextmanager
from contextvars import ContextVar
from functools import lru_cache
from importlib.util import module_from_spec, spec_from_file_location
from io import BytesIO
from zipfile import ZipFile
import json
import logging
from pathlib import Path
import re

from PIL import Image

from odoo.modules.module import get_module_path
from odoo.addons.pb_payroll_ai_insights.models.ai_redaction import (
    _CURRENCY_AMOUNT, _GROUPED_DIGITS, _VALUE_SCRUB, _name_pattern,
    extend_mapping, redact_text, restore_names,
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
            return ''
        languages = set(pytesseract.get_languages(config=''))
        lang = '+'.join(item for item in ('eng', 'vie', 'ind') if item in languages)
        return pytesseract.image_to_string(image, lang=lang, timeout=12)


class WorkbookLimit(ValueError):
    """A partial sheet could change the meaning of a rule."""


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
                line = ' | '.join('' if v is None else str(v) for v in row[:128]).rstrip(' |')
                if line:
                    left -= len(line) + bool(lines)
                    if left < 0:
                        raise WorkbookLimit()
                    lines.append(line)
            if places is not None:
                places.append(('sheet ' + sheet.title, '\n'.join(lines[start:])))
        return list(names.values()) if departments else '\n'.join(lines)
    finally:
        book.close()


def file_text(file, places=None):
    if file.file_size > 10 * 1024 * 1024:
        return ''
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
            return ''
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
        unit, parts, total = _reader().read_places(kind, raw)
        if len(parts) == total:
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


def prepare(text, names):
    # Only names known on this site. A heading such as Annual Leave is not a person.
    mapping = extend_mapping(sorted(set(filter(None, names))))
    # A known single name can also be the first half of an email address.
    email, token = _VALUE_SCRUB[0]
    safe = redact_text(email.sub(token, text), mapping)
    # Never let a made-up placeholder retrieve an unrelated employee's name.
    return safe, {k: v for k, v in mapping.items() if k in safe and k not in text}


def _quote_source(source, quote):
    """Map a literal masked span back to the same span, never substitute by guess.

    Keep the offsets through the shared scrubber's successive substitutions. If
    two different passages become the same masked quote, require more context.
    """
    safe, text, mapping = source['safe'], source['text'], source['mapping']
    if quote not in safe:
        # Some readers return an already restored excerpt. It must match
        # both texts at the very same span, just like a masked quotation.
        if quote not in text:
            return
        email, token = _VALUE_SCRUB[0]
        masked = redact_text(email.sub(token, quote), mapping)
        if masked != quote and masked in safe and _quote_source(source, masked) == quote:
            return quote
        return
    if safe == text:
        return quote
    if 'offsets' not in source:
        offsets = list(range(len(text) + 1))
        working = text
        names, forms = _name_pattern(mapping)
        patterns = [_VALUE_SCRUB[0]]
        if names:
            patterns.append((names, lambda m: forms.get(m[0].casefold(), m[0])))
        patterns += [*_VALUE_SCRUB, (_CURRENCY_AMOUNT, '[amount]'),
                     (_GROUPED_DIGITS, lambda m: '[amount]' if sum(c.isdigit() for c in m[0]) >= 5 else m[0])]
        for pattern, replacement in patterns:
            chunks, indices, last = [], [], 0
            for match in pattern.finditer(working):
                token = replacement(match) if callable(replacement) else replacement
                if token == match[0]:
                    continue
                chunks.extend([working[last:match.start()], token])
                indices.extend(offsets[last:match.start() + 1])
                indices.extend([None] * (len(token) - 1))
                last = match.end()
            if chunks:
                offsets = indices + offsets[last:]
                working = ''.join(chunks) + working[last:]
        source['offsets'] = offsets if working == safe else []
    offsets = source['offsets']
    if not offsets:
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
        if not original or original not in source['text'] or re.search('odoo', original, re.I):
            continue
        text = restore_names(statement.strip(), source['mapping'])
        if re.search(r'odoo|<[^>]+>|\b[a-z]+\.[a-z]+\.[a-z]+|[\x00-\x08\x0b-\x1f]', text, re.I):
            continue
        if proposal.get('kind') not in ('set', 'draft', 'ask', 'todo'):
            continue
        if not re.fullmatch('[a-z0-9_-]{1,80}', topic):
            continue
        places = source.get('places') or []
        place = next((label for label, part in places if original in part), '')
        if places and not place:
            continue
        rows.append(dict(proposal, statement=text, quote=original, place=place))
    return rows
