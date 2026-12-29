"""Paginated Word export. The optional Word library is loaded only on request."""
from copy import deepcopy
from io import BytesIO

from PIL import ImageFont

from .charts.base import INK, MUTED, plain, tint
from .contract import ReportError, validate
from .formats import figure_text
from .office import Pictures, finish, properties, rgb, runs, table_rows
from .raster import svg_to_png


def _face():
    for name in ('Inter-Regular.ttf', 'InterVariable.ttf', 'Inter.ttf', 'Inter-Regular.otf'):
        try:
            ImageFont.truetype(name, 11)
            return 'Inter'
        except OSError:
            continue
    return 'Calibri'


def to_docx(doc, translate=None, png=svg_to_png):
    _ = translate or str
    doc = validate(doc, _)
    try:
        from docx import Document
        from docx.enum.text import WD_ALIGN_PARAGRAPH
        from docx.oxml import OxmlElement
        from docx.oxml.ns import qn
        from docx.shared import Cm, Pt, RGBColor
    except ImportError:
        raise ReportError([_('Word files are not set up on this server yet.')]) from None

    file = Document()
    properties(file, doc)
    meta, primary = doc['meta'], doc['brand']['primary']
    page = file.sections[0]
    page.page_width, page.page_height = Cm(21), Cm(29.7)
    page.top_margin = page.bottom_margin = page.left_margin = page.right_margin = Cm(2)
    face = _face()
    pictures = Pictures(doc, _, png)

    def element(parent, tag, **attrs):
        node = OxmlElement('w:' + tag)
        for k, v in attrs.items():
            node.set(qn('w:' + k), v)
        parent.append(node)
        return node

    def font(obj, size, color):
        obj.font.name = face
        fonts = obj._element.get_or_add_rPr().rFonts
        for key in ('asciiTheme', 'hAnsiTheme', 'eastAsiaTheme'):
            fonts.attrib.pop(qn('w:' + key), None)
        fonts.set(qn('w:eastAsia'), face)
        obj.font.size = Pt(size)
        obj.font.color.rgb = RGBColor.from_string(rgb(color))

    for style, size, color in [('Normal', 11, INK), ('Title', 26, primary), ('Subtitle', 13, MUTED)]:
        font(file.styles[style], size, color)
    for n in range(1, 7):
        font(file.styles[f'Heading {n}'], max(12, 19-n), primary)
    file.styles['Normal'].paragraph_format.space_after = Pt(6)

    def words(p, text):
        for value, emphasis in runs(text, doc):
            run = p.add_run(value)
            if emphasis:
                run.bold = True

    def picture(container, block, small=False):
        width = 124 if small else 644
        data = pictures.draw(block, width, 252, small)
        if not data and small:
            return
        p = container.add_paragraph()
        title = plain(block.get('title', ''), doc)
        if not data:
            label = ' · '.join(filter(None, (title, _('Chart unavailable'))))
            p.add_run(label).bold = True
            return
        p.paragraph_format.keep_together = True
        p.paragraph_format.space_before = Pt(5)
        shape = p.add_run().add_picture(BytesIO(data), width=Cm(3.3 if small else 17))
        shape._inline.docPr.set('descr', title)

    def cards(items):
        for i in range(0, len(items), 4):
            strip = file.add_table(rows=1, cols=4)
            strip.autofit = False
            element(strip.rows[0]._tr.get_or_add_trPr(), 'cantSplit')
            for cell, item in zip(strip.rows[0].cells, items[i:i+4]):
                element(cell._tc.get_or_add_tcPr(), 'shd', fill=rgb(tint(primary, .94)))
                key = item['figure']
                label = (plain(item['caption'], doc) if 'caption' in item else doc['figures'][key]['label'])
                p = cell.paragraphs[0]
                p.paragraph_format.space_before = Pt(6)
                font(p.add_run(label), 10, MUTED)
                text = figure_text(doc, key)
                value = cell.add_paragraph().add_run(text)
                font(value, min(20, max(10, 175 / max(1, len(text)))), primary)
                value.bold = True
                if 'delta' in item:
                    tone = item.get('tone', '')
                    color = '#166534' if tone.endswith('good') else '#991b1b' if tone.endswith('bad') else MUTED
                    font(cell.add_paragraph().add_run(figure_text(doc, item['delta'])), 11, color)
                if 'sparkline' in item:
                    picture(cell, item['sparkline'], True)

    def table(b):
        specs, rows, totals, clipped = table_rows(doc, b, _, limit=500)
        if b.get('title') or b.get('label'):
            p = file.add_paragraph()
            p.paragraph_format.keep_with_next = True
            font(p.add_run(plain(b.get('title') or b['label'], doc)), 13, primary)
            p.runs[0].bold = True
        if not rows:
            file.add_paragraph(_('Nothing to show for this period.'))
            return
        tab = file.add_table(rows=0, cols=len(specs))
        tab.autofit = False

        def add(values, header=False, total=False, shade=False):
            row = tab.add_row()
            if header:
                element(row._tr.get_or_add_trPr(), 'tblHeader')
            for cell, spec, value in zip(row.cells, specs, values):
                if header or total or shade:
                    fill = tint(primary, .84 if header else .92 if total else .975)
                    element(cell._tc.get_or_add_tcPr(), 'shd', fill=rgb(fill))
                p = cell.paragraphs[0]
                p.paragraph_format.space_before = p.paragraph_format.space_after = Pt(3)
                if spec['type'] != 'text':
                    p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
                run = p.add_run(value)
                font(run, 10 if len(specs) <= 6 else 9, INK)
                run.bold = header or total

        add([c['label'] for c in specs], header=True)
        # Reuse the two formatted row layouts. Rebuilding every cell through
        # python-docx repeatedly walks the growing table.
        templates = {}
        for i, row in enumerate(rows):
            shade = bool(i % 2 and b['options'].get('zebra', True))
            if shade not in templates:
                add(row, shade=shade)
                templates[shade] = tab.rows[-1]._tr
            else:
                clone = deepcopy(templates[shade])
                for run, value in zip(clone.xpath('./w:tc/w:p/w:r'), row):
                    run.text = value
                tab._tbl.append(clone)
        if totals:
            add(totals, total=True)
        if clipped:
            file.add_paragraph(_('The full table is in the Excel file.'))

    words(file.add_paragraph(style='Title'), meta['title'])
    if meta['subtitle']:
        words(file.add_paragraph(style='Subtitle'), meta['subtitle'])
    if meta['as_at']:
        font(file.add_paragraph().add_run(meta['as_at']), 10, MUTED)
    pending_break = False
    for b in doc['blocks']:
        kind = b['type']
        if kind == 'page_break':
            pending_break = True
            continue
        if pending_break:
            file.add_page_break()
            pending_break = False
        if kind == 'heading':
            words(file.add_heading(level=b.get('level', 1)), b['text'])
        elif kind == 'text':
            p = file.add_paragraph()
            if b['role'] == 'finding':
                element(p._p.get_or_add_pPr(), 'shd', fill=rgb(tint(primary, .92)))
                p.paragraph_format.left_indent = Cm(.28)
                p.paragraph_format.line_spacing = 1.45
            elif b['role'] == 'commentary':
                p.add_run(_('Commentary') + '  ').bold = True
            words(p, b['text'])
        elif kind == 'kpis':
            cards(b['items'])
        elif kind == 'chart':
            picture(file, b)
        elif kind in ('table', 'pivot'):
            table(b)
        elif kind == 'notes':
            for item in b['items']:
                words(file.add_paragraph(style='List Bullet'), item)

    if pictures.failed:
        file.add_paragraph(pictures.note())
    footer = page.footer.paragraphs[0]
    font(file.styles['Footer'], 9, MUTED)
    line = '  ·  '.join(filter(None, [meta['as_at'], meta['confidentiality'], _('Page')]))
    font(footer.add_run(line + ' '), 9, MUTED)
    field = element(footer._p, 'fldSimple', instr='PAGE')
    run = footer.add_run()
    font(run, 9, MUTED)
    field.append(run._r)
    out = BytesIO()
    file.save(out)
    return finish(out, doc)
