"""Public drawing entry and the internal path for an already validated document."""
from ..contract import ReportError, validate
from . import bar, combo, heatmap, line, pie, scatter, small, waterfall
from .base import Canvas

DRAWERS = {
    'bar': bar, 'bar_h': bar, 'bar_stacked': bar, 'bar_grouped': bar,
    'line': line, 'area': line, 'trend_band': line, 'combo': combo,
    'pie': pie, 'donut': pie, 'waterfall': waterfall, 'heatmap': heatmap,
    'scatter': scatter, 'sparkline': small, 'bullet': small,
}


def _draw(block, doc, translate, *, target='screen', width=None, height=None, inline=False):
    if inline:
        width, height = (124, 36) if target == 'pdf' else (180, 76)
    elif target == 'pdf':
        # A4 text area at 96 dpi. Paired charts share the landscape width.
        default = {'one_page': (505, 300), 'deck': (1040, 410)}.get(doc['meta']['kind'], (700, 280))
        width, height = width or default[0], height or default[1]
    canvas = Canvas(block, doc, translate, target=target, width=width or 720,
                    height=height or 340, inline=inline)
    canvas.heading()
    if canvas.rows:
        DRAWERS[canvas.kind].draw(canvas)
    else:
        canvas.empty()
    return canvas.svg()


def draw(block, doc, translate=None, *, target='screen', width=None):
    # A caller may supply a chart that isn't already one of the document blocks.
    _ = translate or str
    if target not in ('screen', 'pdf') or (width is not None and
                                          (type(width) is not int or not 320 <= width <= 1400)):
        raise ReportError([_('Choose a supported chart size and layout.')])
    if not isinstance(block, dict) or block.get('type', 'chart') != 'chart':
        raise ReportError([_('Choose a supported chart.')])
    checked = validate(doc, _)
    for index, original in enumerate(doc['blocks']):
        if original == block:
            return _draw(checked['blocks'][index], checked, _, target=target, width=width)
    candidate = validate(dict(checked, blocks=[dict(block, type='chart')]), _)
    return _draw(candidate['blocks'][0], candidate, _, target=target, width=width)
