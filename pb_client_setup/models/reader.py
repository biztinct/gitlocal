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
from odoo.addons.pb_payroll_ai_insights.models.ai_redaction import extend_mapping, redact_text, restore_names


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


def workbook_text(raw, *, departments=False):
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
        return list(names.values()) if departments else '\n'.join(lines)
    finally:
        book.close()


def file_text(file):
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
        return '\n'.join(content) if all(s.strip() for s in content) else ''
    if suffix == 'xlsx':
        return workbook_text(raw)
    if suffix in ('docx', 'txt'):
        kind = {'docx': 'word', 'txt': 'text'}[suffix]
        unit, places, total = _reader().read_places(kind, raw)
        if len(places) == total:
            return '\n'.join(text for _, text in places)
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
    # Never send uploaded images or names of files. Also mask explicit names
    # in the material which are not yet among the company's contacts.
    names = set(filter(None, names))
    names.update(re.findall(r'\b[A-ZÀ-ÝĐ][^\W\d_]+(?:[ \t]+[A-ZÀ-ÝĐ][^\W\d_]+){1,4}\b', text))
    mapping = extend_mapping(sorted(names))
    return redact_text(text, mapping), mapping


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
        if quote not in source['safe']:
            continue
        original = restore_names(quote, source['mapping'])
        if original not in source['text']:
            continue
        text = restore_names(statement.strip(), source['mapping'])
        if re.search(r'odoo|<[^>]+>|\b[a-z]+\.[a-z]+\.[a-z]+|[\x00-\x08\x0b-\x1f]', text, re.I):
            continue
        if proposal.get('kind') not in ('set', 'draft', 'ask', 'todo'):
            continue
        if not re.fullmatch('[a-z0-9_-]{1,80}', topic):
            continue
        rows.append(dict(proposal, statement=text, quote=original))
    return rows
