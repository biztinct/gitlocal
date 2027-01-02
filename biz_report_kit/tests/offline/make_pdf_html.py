"""Run with Python from any directory to prepare the four standalone print previews."""
from html import escape
from pathlib import Path
import sys

if __name__ == '__main__' and not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from biz_report_kit.kit.demo import demo_deck, demo_gallery, demo_one_page, demo_report
from biz_report_kit.kit.html import to_html


def _print_preview(doc, page):
    """Mirror the paper margins and the separate footer used by the server."""
    meta = doc['meta']
    landscape = meta['kind'] in ('deck', 'one_page')
    paper = 'landscape; margin:20mm 12mm 16mm' if landscape else 'portrait; margin:22mm 12mm 18mm'
    css = '@page {size:A4 ' + paper + ';} body {margin:0;}'
    body = page['html']
    if meta['kind'] == 'one_page':
        css += """
.brk-preview {position:relative; max-width:1040px; min-height:170mm; margin:0 auto;
    box-sizing:border-box; padding-bottom:36px;}
.brk-preview-foot {position:absolute; bottom:0; left:0; right:0; border-top:1px solid #e2e8f0;
    padding-top:5px; font:10px 'Inter', 'Noto Sans', 'DejaVu Sans', Arial, sans-serif; color:#475569;}
.brk-preview-foot span {display:inline-block; width:33.33%; vertical-align:top;}
"""
        body = (f'<div class="brk-preview">{body}<footer class="brk-preview-foot">'
                f'<span>{escape(meta["as_at"])}<br>{escape(meta["generated_for"])}</span>'
                f'<span style="text-align:center">{escape(meta["confidentiality"])}</span>'
                '<span style="text-align:right">Page 1 of 1</span></footer></div>')
    return {'css': page['css'] + css, 'html': body}


def save_demos(target='pdf', out=None):
    out = out or Path(__file__).with_name('out')
    out.mkdir(exist_ok=True)
    suffix = '_pdf' if target == 'pdf' else ''
    for demo in (demo_report, demo_one_page, demo_deck, demo_gallery):
        doc = demo()
        page = to_html(doc, target=target)
        if target == 'pdf':
            page = _print_preview(doc, page)
        title = escape(doc['meta']['title'])
        (out / f'{demo.__name__}{suffix}.html').write_text(
            '<!doctype html><html lang="en"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>{title}</title><style>{page["css"]}</style></head>'
            f'<body>{page["html"]}</body></html>', encoding='utf8')


if __name__ == '__main__':
    save_demos()
