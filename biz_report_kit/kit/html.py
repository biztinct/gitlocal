"""Escaped HTML fragments and self-contained styles for the page and print frame."""
from base64 import b64encode
from functools import lru_cache
from pathlib import Path

from .charts import _draw
from .charts.base import PDF_FONT, esc, tint
from .contract import TOKEN, ReportError, logo_url, validate
from .formats import figure_text, format_value
from .pivot import aggregate, pivot

STATIC = Path(__file__).resolve().parents[1] / 'static'


@lru_cache(maxsize=2)
def _css(target):
    source = (STATIC / 'src/scss/report_kit.scss').read_text(encoding='utf8')
    common, screen = source.split('/* Screen */')
    if target == 'pdf':
        return common + PDF.replace('PRINT_FONT', PDF_FONT)
    font = b64encode((STATIC / 'fonts/InterVariable.woff2').read_bytes()).decode('ascii')
    css = common + screen
    return "@font-face{font-family:Inter;src:url(data:font/woff2;base64," + font + ") format('woff2');font-weight:100 900}" + css


PDF = """
.brk-report {font-family:PRINT_FONT; font-size:12px; padding:0; max-width:700px;}
.brk-report.brk-one_page, .brk-report.brk-deck {max-width:1040px;}
.brk-report .brk-kpis, .brk-report .brk-chart, .brk-report tr,
.brk-report .brk-findings, .brk-report .brk-finding {page-break-inside:avoid;}
.brk-report thead {display:table-header-group;}
.brk-report tfoot {display:table-row-group;}
.brk-report .brk-break {page-break-before:always; margin:0; padding:0; border:0;}
.brk-report .brk-kpis, .brk-report .brk-pair, .brk-report .brk-findings {
    display:table; table-layout:fixed; width:100%; border-spacing:6px 0;
}
.brk-kpis .brk-card, .brk-pair .brk-chart, .brk-findings .brk-finding {
    display:table-cell; vertical-align:top;
}
.brk-kpis .brk-card {border:1px solid #e2e8f0; border-radius:6px; padding:9px 12px;}
.brk-card .brk-accent {display:block; height:3px; border-radius:0; margin:-5px -8px 7px;}
.brk-report .brk-value {font-size:19px;}
.brk-report .brk-chart {padding:0; margin:12px 0;}
.brk-report .brk-chart svg {margin:0;}
.brk-report .brk-card svg {margin:6px auto 0;}
.brk-report .brk-finding {padding:8px 14px; margin:7px 0;}
.brk-report .brk-title {font-size:24px;}
.brk-report .brk-sub {margin:0 0 14px;}
.brk-report .brk-heading {margin:12px 0 8px; page-break-after:avoid;}
.brk-report .brk-body, .brk-report .brk-note, .brk-report .brk-notes {margin:7px 0;}
.brk-report .brk-commentary {margin:8px 0; padding:8px 12px;}
.brk-report .brk-table {table-layout:fixed; font-size:10px; line-height:1.35;}
.brk-report .brk-table caption {font-size:14px; padding:5px 0; page-break-after:avoid;}
.brk-report .brk-table th, .brk-report .brk-table td {word-wrap:break-word; white-space:normal; padding:3px 6px;}
.brk-report .brk-scroll + .brk-scroll {padding-top:14px;}
.brk-one_page .brk-pair {margin:23px 0 18px;}
.brk-one_page .brk-findings .brk-finding {padding:15px 16px; font-size:13px; vertical-align:middle;}
.brk-one_page .brk-card {padding:13px 14px;}
.brk-one_page .brk-accent {margin:-9px -10px 9px;}
"""


def _figure(doc, key):
    return f'<span class="brk-fig" data-fig="{esc(key)}">{esc(figure_text(doc, key))}</span>'


def _words(doc, text):
    parts = []
    start = 0
    for match in TOKEN.finditer(text):
        parts.extend((esc(text[start:match.start()]), _figure(doc, match[1])))
        start = match.end()
    parts.append(esc(text[start:]))
    return ''.join(parts)


def _cards(doc, items, translate, target):
    cards = []
    for item in items:
        key = item['figure']
        label = _words(doc, item['caption']) if 'caption' in item else esc(doc['figures'][key]['label'])
        value = _figure(doc, key)
        change = ''
        tone = item.get('tone', 'neutral')
        if 'delta' in item or tone != 'neutral':
            delta = item.get('delta', key)
            arrow = '▲' if tone.startswith('up') else '▼' if tone.startswith('down') else ''
            color = tone.split('_')[-1]
            change = f'<span class="brk-{color}">{arrow} {_figure(doc, delta)}</span>'
            if 'delta' not in item:
                value, change = change, ''
        spark = _draw(item['sparkline'], doc, translate, target=target, inline=True) if 'sparkline' in item else ''
        accent = doc['brand']['accent']
        if target == 'pdf':
            top = f'<div class="brk-card"><span class="brk-accent" style="background-color:{accent}"></span>'
        else:
            top = f'<div class="brk-card" style="border-top:3px solid {accent}">'
        cards.append(f'{top}<div class="brk-muted">{label}</div>'
                     f'<div class="brk-value">{value}</div>{change}{spark}</div>')
    return '<div class="brk-kpis">' + ''.join(cards) + '</div>'


def _table(doc, b, _):
    name, opts = b['dataset'], b['options']
    ds = doc['datasets'][name]
    lang = doc['meta']['lang']
    totals = []
    is_pivot = b['type'] == 'pivot'
    if is_pivot:
        ds = pivot(ds, b['rows'], b['cols'], b['value'], b['agg'], opts, _)
        totals = ds['totals']
    elif opts.get('total_row', bool(ds.get('totals'))):
        for i, col in enumerate(ds['columns']):
            how = ds.get('totals', {}).get(col['key'], 'none')
            if how == 'none':
                totals.append(_('Total') if i == 0 else '')
            else:
                totals.append(aggregate((r[i] for r in ds['rows']), how))
    if not ds['rows']:
        return f'<p class="brk-empty">{esc(_("Nothing to show for this period."))}</p>'
    styles = 'brk-table brk-zebra' if opts.get('zebra', True) else 'brk-table'
    html = [f'<div class="brk-scroll" tabindex="0"><table class="{styles}" data-ds="{esc(name)}">']
    caption = b.get('title') or b.get('label')
    if caption:
        html.append('<caption>' + _words(doc, caption) + '</caption>')
    html.append('<thead><tr>')
    for col in ds['columns']:
        cls = 'brk-label' if col['type'] == 'text' else 'brk-num'
        html.append(f'<th class="{cls}" scope="col">{esc(col["label"])}</th>')
    html.append('</tr></thead><tbody>')

    def row(cells, index):
        html.append('<tr>')
        for i, (v, spec) in enumerate(zip(cells, ds['columns'])):
            numeric = spec['type'] != 'text' and not isinstance(v, str)
            cls = 'brk-num' if numeric else 'brk-label'
            tag = 'th' if i == 0 and not numeric else 'td'
            scope = ' scope="row"' if tag == 'th' else ''
            if index == 'total' and not is_pivot and ds.get('totals', {}).get(spec['key']) == 'avg' and spec['type'] == 'integer':
                spec = dict(spec, type='number', decimals=2)
            text = format_value(v, spec, lang) if numeric else ('—' if v is None else v)
            html.append(f'<{tag}{scope} class="{cls}" data-row="{index}" '
                        f'data-col="{esc(spec["key"])}">{esc(text)}</{tag}>')
        html.append('</tr>')

    for index, cells in enumerate(ds['rows']):
        row(cells, index)
    html.append('</tbody>')
    if totals:
        html.append('<tfoot>')
        row(totals, 'total')
        html.append('</tfoot>')
    html.append('</table></div>')
    return ''.join(html)


def _layout(doc):
    blocks = doc['blocks']
    if doc['meta']['kind'] != 'one_page':
        visible = []
        for block in blocks:
            if block['type'] == 'page_break' and (not visible or visible[-1]['type'] == 'page_break'):
                continue
            visible.append(block)
        if visible and visible[-1]['type'] == 'page_break':
            visible.pop()
        return visible
    items = [item for b in blocks if b['type'] == 'kpis' for item in b['items']][:4]
    charts = [b for b in blocks if b['type'] == 'chart'][:2]
    findings = [b for b in blocks if b['type'] == 'text' and b['role'] == 'finding'][:3]
    layout = [{'type': 'kpis', 'items': items}]
    if charts:
        layout.append({'type': 'pair', 'charts': charts})
    if findings:
        layout.append({'type': 'findings', 'items': findings})
    return layout


def _body(doc, _, target):
    meta, brand = doc['meta'], doc['brand']
    title = _words(doc, meta['title'])
    parts = [f'<article class="brk-report brk-{meta["kind"]}" lang="{esc(meta["lang"].replace("_", "-"))}" '
             f'style="border-color:{brand["primary"]}">']
    if target == 'screen':
        logo = logo_url(brand['logo_png_b64'], _)
        if logo:
            parts.append(f'<img class="brk-logo" src="{logo}" alt="{esc(brand["name"])}"/>')
        elif brand['name']:
            parts.append(f'<div class="brk-brand">{esc(brand["name"])}</div>')
    parts.append(f'<h1 class="brk-title">{title}</h1>')
    if meta['subtitle']:
        parts.append(f'<p class="brk-sub">{_words(doc, meta["subtitle"])}</p>')

    def chart(b, paired=False):
        if target == 'screen':
            return '<figure class="brk-chart" tabindex="0">' + _draw(b, doc, _, width=720) + '</figure>'
        width = 700 if meta['kind'] == 'report' else (505 if paired else 1040)
        svg = _draw(b, doc, _, target='pdf', width=width)
        return '<figure class="brk-chart">' + svg + '</figure>'

    def paragraph(b):
        role = b['role']
        label = f'<strong>{esc(_("Commentary"))}</strong> ' if role == 'commentary' else ''
        style = ''
        if role == 'finding':
            primary = brand['primary']
            style = f' style="border-left-color:{primary};background-color:{tint(primary, .93)}"'
        return f'<p class="brk-{role}"{style}>{label}{_words(doc, b["text"])}</p>'

    level = 1
    for b in _layout(doc):
        kind = b['type']
        if kind == 'heading':
            if b['text'] == meta['title'] and b.get('level', 1) == 1:
                continue
            level = min(6, level + 1, b.get('level', 1) + 1)
            parts.append(f'<h{level} class="brk-heading">{_words(doc,b["text"])}</h{level}>')
        elif kind == 'kpis':
            items = b['items']
            for i in range(0, len(items), 4):
                parts.append(_cards(doc, items[i:i + 4], _, target))
        elif kind == 'text':
            parts.append(paragraph(b))
        elif kind == 'findings':
            parts.append('<div class="brk-findings">' + ''.join(map(paragraph, b['items'])) + '</div>')
        elif kind == 'chart':
            parts.append(chart(b))
        elif kind == 'pair':
            if len(b['charts']) == 1:
                parts.append(chart(b['charts'][0]))
            else:
                parts.append('<div class="brk-pair">' + ''.join(chart(c, paired=True) for c in b['charts']) + '</div>')
        elif kind in ('table', 'pivot'):
            parts.append(_table(doc, b, _))
        elif kind == 'notes':
            parts.append('<ul class="brk-notes">' + ''.join(
                '<li>' + _words(doc, n) + '</li>' for n in b['items']) + '</ul>')
        elif kind == 'page_break':
            parts.append('<div class="brk-break"></div>')
            level = 1
    if target == 'screen':
        footer = [meta[k] for k in ('as_at', 'generated_for', 'confidentiality') if meta[k]]
        parts.append(f'<footer class="brk-footer">{esc(" · ".join(footer))}</footer>')
    parts.append('</article>')
    return ''.join(parts)


def to_html(doc, translate=None, target='screen'):
    _ = translate or str
    checked = validate(doc, _)
    if target not in ('screen', 'pdf'):
        raise ReportError([_('Choose a screen or print layout.')])
    return {'html': _body(checked, _, target), 'css': _css(target)}
