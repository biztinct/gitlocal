"""Bounded readers for the file formats accepted by Huddle."""
import io
import re
import zipfile
from xml.etree import ElementTree

TEXT_LIMIT = 120_000
UNITS = dict(pdf='page', word='part', slides='slide', sheet='sheet', text='part', photo='photo')
W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
A = '{http://schemas.openxmlformats.org/drawingml/2006/main}'


def _parts(text):
    return [text[i:i + 3000] for i in range(0, len(text), 3000)]


def _office(kind, raw):
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        entries = archive.infolist()
        if len(entries) > 2000 or sum(entry.file_size for entry in entries) > 40 * 1024 ** 2:
            raise ValueError('Archive size')
        if kind == 'slides':
            names = [(int(m[1]), entry.filename) for entry in entries
                     if (m := re.fullmatch(r'ppt/slides/slide(\d+)\.xml', entry.filename))]
            return [('slide %s' % n, '\n'.join(t.text or '' for t in
                     ElementTree.fromstring(archive.read(name)).iter(A + 't'))) for n, name in sorted(names)], len(names)
        if kind == 'word':
            sections, paragraphs = [], []
            has_heading = False
            for para in ElementTree.fromstring(archive.read('word/document.xml')).iter(W + 'p'):
                style = para.find('./' + W + 'pPr/' + W + 'pStyle')
                if style is not None and style.get(W + 'val', '').lower().startswith('heading'):
                    has_heading = True
                    if paragraphs:
                        sections.append('\n'.join(paragraphs))
                        paragraphs = []
                paragraphs.append(''.join(node.text or '' for node in para.iter(W + 't')))
            sections.append('\n'.join(paragraphs))
            parts = sections if has_heading else _parts(sections[0])
            return [('part %s' % i, t) for i, t in enumerate(parts, 1)], len(parts)
    from openpyxl import load_workbook
    book = load_workbook(io.BytesIO(raw), read_only=True, data_only=True, keep_links=False)
    try:
        result = []
        for sheet in book.worksheets[:8]:
            lines = [' | '.join('' if v is None else str(v) for v in row).rstrip(' |')
                     for row in sheet.iter_rows(max_row=200, max_col=30, values_only=True)]
            result.append(('sheet ' + sheet.title, '\n'.join(line for line in lines if line)))
        return result, len(book.worksheets)
    finally:
        book.close()


def read_places(kind, raw, progress=None):
    unit = UNITS[kind]
    try:
        if kind == 'pdf':
            from PyPDF2 import PdfReader
            pages = PdfReader(io.BytesIO(raw)).pages
            total = len(pages)
            entries = []
            for index in range(min(40, total)):
                entries.append(('page %s' % (index + 1), pages[index].extract_text() or ''))
                if progress:
                    progress(index + 1, total)
            if sum(len(t.strip()) for _, t in entries) < 200:
                return unit, [], total
        elif kind == 'text':
            parts = _parts(raw.decode('utf-8', errors='replace'))
            entries, total = [('part %s' % i, t) for i, t in enumerate(parts, 1)], len(parts)
        elif kind == 'photo':
            return unit, [], 1
        else:
            entries, total = _office(kind, raw)
        kept, left = [], TEXT_LIMIT
        for label, text in entries:
            if len(text) > left and kept:
                break
            kept.append((label, text[:left]))
            left -= len(kept[-1][1])
            if left <= 0:
                break
        return unit, kept if any(t.strip() for _, t in kept) else [], total
    except Exception:
        return unit, [], 0


def photo_image(raw):
    import base64
    from PIL import Image, ImageOps
    try:
        with Image.open(io.BytesIO(raw)) as image:
            if image.width * image.height > 48_000_000:
                return None
            image.thumbnail((1600, 1600))
            output = io.BytesIO()
            ImageOps.exif_transpose(image).convert('RGB').save(output, format='JPEG', quality=85)
        return {'mime': 'image/jpeg', 'data_b64': base64.b64encode(output.getvalue()).decode('ascii')}
    except (ValueError, OSError, Image.DecompressionBombError):
        return None
