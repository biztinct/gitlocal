"""Excel reports with filterable source tables and live cross-table formulas."""
from io import BytesIO
import re

import xlsxwriter
from xlsxwriter.utility import xl_col_to_name, xl_range_abs
from xlsxwriter.worksheet import Worksheet

from .charts.base import GRID, INK, MUTED, contrast_ink, plain, tint
from .contract import TOKEN, validate
from .formats import format_value
from .office import (Pictures, chart_data, created, finish, label_above, literal_strings,
                     long_date, number_format)
from .pivot import aggregate, axis, pivot
from .raster import svg_to_png

PICTURES = {'waterfall', 'heatmap', 'bullet', 'trend_band'}
CHARTS = {'bar': 'column', 'bar_grouped': 'column', 'bar_stacked': 'column',
          'bar_h': 'bar', 'combo': 'column', 'donut': 'doughnut'}


def _sheet_ref(name):
    return name if name == 'Figures' else "'" + name.replace("'", "''") + "'"


def _unique(value, used, limit, suffix=''):
    # Sheet names and table headings end up inside table column formulas, where the
    # workbook library rewrites every "@" as "this row". The full-width sign reads the same.
    value, suffix = value.replace('@', '\uff20'), suffix.replace('@', '\uff20')
    i = 1
    while True:
        tail = suffix + (f' ({i})' if i > 1 else '')
        name = value[:limit-len(tail)].rstrip("'") + tail
        if name.casefold() not in used:
            used.add(name.casefold())
            return name
        i += 1


def _source(item, doc, _, row_count=None):
    """Show only approved display pairs or a trustworthy row count."""
    source = item.get('source')
    if not isinstance(source, dict):
        source = {}
    if source.get('display'):
        return ' · '.join(plain(label, doc) + ' — ' + value for label, value in source['display'])
    count = source.get('rows')
    if type(count) is not int or count < 0:
        if row_count is None:
            return ''
        count = row_count
    number = format_value(count, {'type': 'integer'}, doc['meta']['lang'])
    return _('Number of rows — %s') % number


def _literal(text):
    # XlsxWriter treats chart names that resemble cell addresses as formulas.
    return '\u200b' + text if re.match(r'^=?[^!]+!\$?[A-Z]+\$?\d+', text) else text


class _TableSheet(Worksheet):
    """XlsxWriter prepares the identical calculated-column formula for every row."""
    _last = None

    def _prepare_formula(self, formula, expand_future_functions=False):
        key = (formula, expand_future_functions)
        if key != self._last:
            self._prepared = super()._prepare_formula(formula, expand_future_functions)
            self._last = key
        return self._prepared


class Workbook:
    def __init__(self, doc, translate):
        self.doc, self._ = doc, translate
        self.meta, self.brand = doc['meta'], doc['brand']
        self.primary = self.brand['primary']
        self.stream = BytesIO()
        self.book = xlsxwriter.Workbook(self.stream, {'in_memory': True, 'strings_to_formulas': False,
                                                      'strings_to_urls': False})
        self.book.set_properties({'title': plain(self.meta['title'], doc), 'author': self.brand['name'],
                                  'company': self.brand['name'], 'created': created(doc)})
        self.styles = {}
        self.title = self.style(font_size=20, font_color=self.primary, bold=True)
        self.header = self.style(bg_color=self.primary, font_color=contrast_ink(self.primary), bold=True)
        self.muted = self.style(font_color=MUTED)
        self.names = {'history'}
        self.tables = {}
        self.group_refs = {}
        self.figure_rows = {}
        self.next_column = {}
        self.pictures = Pictures(doc, translate, svg_to_png)

    def style(self, **options):
        key = tuple(sorted(options.items()))
        if key not in self.styles:
            self.styles[key] = self.book.add_format({'font_name': 'Inter', 'font_size': 11,
                                                      'valign': 'vcenter', 'font_color': INK, **options})
        return self.styles[key]

    def name(self, title, suffix=''):
        clean = re.sub(r"[\[\]:*?/\\\x00-\x1f]", '', title).strip(" '") or self._('Data')
        suffix = re.sub(r"[\[\]:*?/\\\x00-\x1f]", '', suffix).rstrip("'")[:22]
        return _unique(clean, self.names, 31, suffix)

    def sheet(self, name, cls=None):
        sheet = self.book.add_worksheet(name, worksheet_class=cls)
        sheet.hide_gridlines(2)
        sheet.set_tab_color(self.primary)
        sheet.set_default_row(21)
        sheet.fit_to_pages(1, 0)
        return literal_strings(sheet)

    def build(self):
        _ = self._
        self.summary = self.sheet(self.name(_('Summary')))
        if self.meta['kind'] == 'one_page':
            self.summary.fit_to_pages(1, 1)
        self.figures = self.sheet(self.name(_('Figures')))
        about = self.name(_('About'))
        self.write_figures()
        blocks = self.doc['blocks']
        sheets = {}
        for key in self.doc['datasets']:
            first = next((b for b in blocks if b.get('dataset') == key), {})
            name = plain(first.get('title', ''), self.doc) or key
            sheets[key] = self.sheet(self.name(name), _TableSheet)
        pivots = []
        for b in blocks:
            if b['type'] == 'pivot':
                title = plain(b.get('title') or b.get('label') or b['dataset'], self.doc)
                pivots.append((b, self.sheet(self.name(title, ' ' + _('(pivot)'))), title))
        for i, (key, ds) in enumerate(self.doc['datasets'].items(), 1):
            self.dataset(key, ds, sheets[key], f'DataTable{i}', pivots)
        for b, sheet, title in pivots:
            self.cross_table(b, sheet, title)
        self.write_summary()
        self.about(self.sheet(about))
        self.book.close()
        return finish(self.stream, self.doc)

    def write_figures(self):
        ws, _ = self.figures, self._
        ws.write_row(0, 0, [_('ID'), _('Figure'), _('Value'), _('Source')], self.header)
        ws.freeze_panes(1, 0)
        for j, width in enumerate((18, 36, 25, 50)):
            ws.set_column(j, j, width)
        for i, (key, spec) in enumerate(self.doc['figures'].items(), 1):
            self.figure_rows[key] = i + 1
            ws.write_string(i, 0, key)
            ws.write_string(i, 1, spec['label'])
            ws.write_number(i, 2, spec['value'], self.style(bold=True, num_format=number_format(spec)))
            source = _source(spec, self.doc, _)
            ws.write_string(i, 3, source, self.style(text_wrap=True, font_color=MUTED))
            ws.set_row(i, min(400, 21 * (1 + len(source)//43)))

    def dataset(self, key, ds, ws, table, pivots):
        rows, columns = ds['rows'], ds['columns']
        totals = bool(rows) and any(fn != 'none' for fn in ds.get('totals', {}).values())
        used, definitions, headers = set(), [], {}
        for j, spec in enumerate(columns):
            field = spec['key']
            name = _unique(spec['label'] or field, used, 255)
            headers[field] = name
            fn = ds.get('totals', {}).get(field, 'none')
            definition = {'header': name, 'format': self.style(num_format=number_format(spec))}
            if fn != 'none' and rows:
                definition.update(total_function='average' if fn == 'avg' else fn,
                                  total_value=aggregate((r[j] for r in rows), fn))
            elif totals and not j:
                definition['total_string'] = self._('Total')
            definitions.append(definition)
            width = max((len(format_value(r[j], spec, self.meta['lang'])) for r in rows), default=0)
            ws.set_column(j, j, min(49, max(13, len(name) + 6, width + 4)))
        # Table calculated columns auto-fill on insert. Only one per distinct
        # grouping, even when other summaries aggregate different measures.
        if rows:
            for block, sheet, _title in pivots:
                if block['dataset'] != key:
                    continue
                for side in ('rows', 'cols'):
                    keys = tuple(block[side])
                    if not keys or (key, keys) in self.group_refs:
                        continue
                    name = _unique(self._('Group'), used, 255)
                    formula = self.group_formula(ds, table, headers, block, sheet, keys, side)
                    col = len(definitions)
                    ws.set_column(col, col, None, None, {'hidden': True})
                    definitions.append({'header': name, 'formula': formula})
                    self.group_refs[key, keys] = self.ref(table, name)
        # An Excel table needs at least one (possibly blank) data row.
        end = max(1, len(rows)) + int(totals)
        ws.add_table(0, 0, end, len(definitions)-1, {'name': table, 'style': 'Table Style Medium 2',
                     'data': rows, 'columns': definitions, 'total_row': totals, 'autofilter': True})
        for j, spec in enumerate(columns):
            definition = definitions[j]
            if 'total_function' not in definition:
                continue
            # Qualify the structured reference so readers also resolve headings with spaces.
            average = definition['total_function'] == 'average'
            fmt = definition['format']
            if average and spec['type'] == 'integer':
                fmt = self.style(num_format=number_format({'type': 'number'}))
            ref = self.ref(table, definition['header'])
            ws.write_formula(end, j, f'=SUBTOTAL({101 if average else 109},{ref})',
                             fmt, definition['total_value'])
        ws.freeze_panes(1, 0)
        ws.set_row(0, 26)
        self.tables[key] = ws, table, headers
        self.next_column[key] = len(definitions) + 1

    def helper(self, key):
        ws = self.tables[key][0]
        col = self.next_column[key]
        self.next_column[key] += 1
        ws.set_column(col, col, None, None, {'hidden': True})
        return col

    def group_formula(self, ds, table, headers, block, sheet, keys, side):
        """Look up the group's first-seen ordinal, independent of its sheet position."""
        top, left = max(4, len(block['cols'])+3), len(block['rows'])
        indexes = [list(headers).index(k) for k in keys]
        length = len({axis(r, indexes) for r in ds['rows']})
        factors = []
        for n, j in enumerate(indexes):
            if side == 'cols':
                r = top-len(keys)+n
                span = xl_range_abs(r, left, r, left+length-1)
            else:
                span = xl_range_abs(top, n, top+length-1, n)
            labels = _sheet_ref(sheet.name) + '!' + span
            ref = self.ref(table, headers[keys[n]])
            # this row's cell, counted from the table's own first row: rows added above the table do not matter
            cell = f'INDEX({ref},ROW()-ROW(INDEX({ref},1))+1)'
            if ds['columns'][j]['type'] == 'text':
                factors.append(f'--EXACT({labels}&"",{cell}&"")')
            else:
                factors.append(f'--({labels}={cell})')
        weight = f'COLUMN({labels})-{left}' if side == 'cols' else f'ROW({labels})-{top}'
        return 'SUMPRODUCT(' + ','.join([*factors, weight]) + ')'

    @staticmethod
    def ref(table, label):
        return table + '[' + re.sub(r"['#@\[\]]", lambda m: "'" + m[0], label) + ']'

    def cross_table(self, b, ws, title):
        _, key = self._, b['dataset']
        ds = self.doc['datasets'][key]
        data = pivot(ds, b['rows'], b['cols'], b['value'], b['agg'], b['options'], _)
        table, headers = self.tables[key][1:]
        refs = {k: self.ref(table, label) for k, label in headers.items()}
        ci = [list(headers).index(k) for k in b['cols']]
        groups = list(dict.fromkeys(axis(r, ci) for r in ds['rows']))
        left, top = len(b['rows']), max(4, len(ci) + 3)
        last = max(4, len(data['columns']) - 1)
        ws.set_column(0, last, 21)
        ws.merge_range(0, 0, 0, last, title, self.title)
        ws.set_row(0, 34)
        note = self._('This table recalculates when you change the data. For a drag-and-drop pivot, '
                      'select the data table and choose Insert > PivotTable.')
        ws.merge_range(1, 0, 1, last, note, self.style(text_wrap=True, font_color=MUTED))
        ws.set_row(1, 42)
        ws.freeze_panes(top, left)
        for j, col in enumerate(data['columns']):
            if ci and left <= j < left + len(groups):
                for level, v in enumerate(groups[j-left]):
                    spec = ds['columns'][ci[level]]
                    ws.write(top-len(ci)+level, j, v, self.style(bold=True, bg_color=self.primary,
                             font_color=contrast_ink(self.primary), num_format=number_format(spec)))
            else:
                ws.write_string(top-1, j, col['label'], self.header)
        if not data['rows']:
            ws.write(top, 0, self._('Nothing to show for this period.'), self.muted)
            return
        row_ref = self.group_refs[key, tuple(b['rows'])]
        if ci:
            col_ref = self.group_refs[key, tuple(b['cols'])]
        rows = data['rows'] + ([data['totals']] if data['totals'] else [])
        for i, row in enumerate(rows, top):
            total = i == top + len(data['rows'])
            for j, (v, spec) in enumerate(zip(row, data['columns'])):
                bold = total or j >= left + len(groups)
                fmt = self.style(bold=bold, num_format=number_format(spec),
                                 bg_color=tint(self.primary, .91) if bold else '#ffffff')
                if j < left:
                    ws.write(i, j, v, fmt)
                    continue
                criteria, exact = [], []
                if not total:
                    criteria.extend([row_ref, f'ROW($A{i+1})-{top}'])
                    for n, k in enumerate(b['rows']):
                        exact.append(self.match(refs[k], f'${xl_col_to_name(n)}{i+1}', row[n]))
                if ci and j-left < len(groups):
                    criteria.extend([col_ref, f'COLUMN({xl_col_to_name(j)}${top})-{left}'])
                    for n, k in enumerate(b['cols']):
                        cell = f'{xl_col_to_name(j)}${top-len(ci)+n+1}'
                        exact.append(self.match(refs[k], cell, groups[j-left][n]))
                formula = self.pivot_formula(b['agg'], refs[b['value']], criteria, exact)
                # Count can only be zero for an absent pair. Preserve genuine zero amounts.
                missing = v is None or (b['agg'] == 'count' and v == 0)
                ws.write_formula(i, j, formula, fmt, '' if missing else v)

    @staticmethod
    def match(ref, cell, label):
        if isinstance(label, str):
            return f'--EXACT({ref}&"",{cell}&"")'
        return f'--({ref}={cell})'

    @staticmethod
    def pivot_formula(agg, value, criteria, exact):
        fn = {'sum': 'SUM', 'avg': 'AVERAGE', 'count': 'COUNT', 'min': 'MIN', 'max': 'MAX'}[agg]
        if not criteria:
            return f'=ROWS({value})' if agg == 'count' else f'={fn}({value})'
        if agg in ('min', 'max'):
            fn = '_xlfn.' + fn
        args = criteria if agg == 'count' else [value, *criteria]
        expr = f'{fn}IFS({",".join(args)})'
        grouped = f'IF(COUNTIFS({",".join(criteria)})=0,"",{expr})'
        # Some editors extend the table without copying calculated columns.
        # Only in that case, compare the original labels directly.
        missing = '+'.join(f'COUNTBLANK({ref})' for ref in criteria[::2])
        mask = '*'.join(exact)
        count = f'SUMPRODUCT({mask})'
        if agg in ('min', 'max'):
            rank = 15 if agg == 'min' else 14
            direct = f'_xlfn.AGGREGATE({rank},6,{value}/({mask}),1)'
        elif agg == 'count':
            direct = count
        else:
            direct = f'SUMPRODUCT({mask},{value})'
            if agg == 'avg':
                direct += '/' + count
        return f'=IF({missing},IF({count}=0,"",{direct}),{grouped})'

    def link(self, i, j, key, **opts):
        spec = self.doc['figures'][key]
        fmt = self.style(num_format=number_format(spec), **opts)
        self.summary.write_formula(i, j, f'={_sheet_ref(self.figures.name)}!C{self.figure_rows[key]}',
                                   fmt, spec['value'])

    def cards(self, i, items):
        ws = self.summary
        for n in range(0, len(items), 4):
            ws.set_row(i+1, 32)
            for j, item in enumerate(items[n:n+4]):
                key = item['figure']
                label = (plain(item['caption'], self.doc) if 'caption' in item
                         else self.doc['figures'][key]['label'])
                opts = dict(bg_color=tint(self.primary, .94), align='center')
                ws.write_string(i, j, label, self.style(**opts, font_color=MUTED, top=2, top_color=self.primary))
                self.link(i+1, j, key, **opts, bold=True, font_size=18, font_color=self.primary)
                if 'delta' in item:
                    self.link(i+2, j, item['delta'], **opts)
                if 'sparkline' in item:
                    self.sparkline(i+2, j, item['sparkline'])
            i += 4
        return i

    def sparkline(self, i, j, b):
        c = chart_data(self.doc, b, self._)
        if c.n:
            self.summary.add_sparkline(i, j, {'range': self.ranges(c)[1], 'series_color': self.primary,
                                             'weight': 2, 'last_point': True})

    def write_summary(self):
        ws, _ = self.summary, self._
        ws.set_column(0, 3, 26)
        for i, field in enumerate(('title', 'subtitle', 'as_at')):
            ws.merge_range(i, 0, i, 3, plain(self.meta[field], self.doc), self.title if not i else self.muted)
        ws.set_row(0, 38)
        i = 4
        for b in self.doc['blocks']:
            kind = b['type']
            if kind == 'kpis':
                i = self.cards(i, b['items'])
            elif kind in ('text', 'heading'):
                if b.get('role') == 'commentary':
                    ws.write_string(i, 0, _('Commentary'), self.style(bold=True))
                    i += 1
                finding = b.get('role') == 'finding'
                style = dict(text_wrap=True, bold=finding or kind == 'heading', indent=1,
                             bg_color=tint(self.primary, .93) if finding else '#ffffff')
                token = TOKEN.fullmatch(b['text'].strip())
                text = plain(b['text'], self.doc)
                ws.merge_range(i, 0, i, 3, '' if token else text, self.style(**style))
                if token:
                    self.link(i, 0, token[1], **style)
                ws.set_row(i, 16 * (2 + len(text)//88 + text.count('\n')))
                i += 1
            elif kind == 'chart':
                if b['chart'] == 'sparkline':
                    ws.merge_range(i, 0, i, 3, plain(b.get('title', ''), self.doc), self.style(bold=True))
                    ws.set_row(i+1, 52)
                    self.sparkline(i+1, 0, b)
                    i += 3
                elif b['chart'] in PICTURES:
                    image = self.pictures.draw(b, 720, 320)
                    title = plain(b.get('title', ''), self.doc)
                    if image:
                        from PIL import Image
                        with Image.open(BytesIO(image)) as picture:
                            height = picture.height / 2
                        ws.insert_image(i, 0, 'chart.png', {'image_data': BytesIO(image), 'x_scale': .5,
                                                           'y_scale': .5, 'description': title})
                        i += int(height // 28) + 2
                    else:
                        label = ' · '.join(filter(None, (title, _('Chart unavailable'))))
                        ws.merge_range(i, 0, i, 3, label, self.style(bold=True))
                        i += 1
                else:
                    c = chart_data(self.doc, b, _)
                    if c.message:
                        ws.merge_range(i, 0, i, 3, c.title + ' · ' + c.message, self.muted)
                        i += 1
                    if c.n or c.ds['rows']:
                        ws.insert_chart(i, 0, self.chart(c))
                        i += 13

    def ranges(self, c):
        """Use direct references. Sorted charts use helper ranges and a live total for Other."""
        ws = self.tables[c.block['dataset']][0]
        sheet = _sheet_ref(ws.name) + '!'
        keys = [c.xkey, *c.keys]
        if not c.n:
            return [sheet + xl_range_abs(len(c.ds['rows'])+2, j, len(c.ds['rows'])+2, j)
                    for j in range(len(keys))]
        indices = [r[0]+1 for r in c.rows if r is not c.other]
        if c.other:
            # Keep the roll-up outside the source table, so filtering and totals stay independent.
            extra = len(c.ds['rows']) + 3 + self.doc['blocks'].index(c.block)
            ws.set_row(extra, None, None, {'hidden': True})
            ws.write_string(extra, c.index[c.xkey], self._('Other'))
            for k in c.keys:
                col = c.index[k]
                # Include only the rows R1 grouped, even when a top limit was supplied.
                members = sorted(int(i)+1 for i in c.other_ids.split(','))
                spans = []
                start = end = members[0]
                for r in members[1:]:
                    if r != end + 1:
                        spans.append(xl_range_abs(start, col, end, col))
                        start = r
                    end = r
                spans.append(xl_range_abs(start, col, end, col))
                ws.write_formula(extra, col, '=SUM(' + ','.join(spans) + ')', None, c.val(c.other, k))
            indices.append(extra)
        result = []
        for k in keys:
            j = c.index[k]
            if indices == list(range(indices[0], indices[0]+len(indices))):
                result.append(sheet + xl_range_abs(indices[0], j, indices[-1], j))
            else:
                # A long union exceeds Excel's formula limit. A contiguous
                # set of links also works in sparklines, which reject unions.
                helper = self.helper(c.block['dataset'])
                for i, (r, row) in enumerate(zip(indices, c.rows), 1):
                    value = c.category(row) if row is c.other and k == c.xkey else c.val(row, k)
                    ws.write_formula(i, helper, f'={xl_col_to_name(j)}{r+1}', None, value)
                result.append(sheet + xl_range_abs(1, helper, len(indices), helper))
        return result

    def chart(self, c):
        opts = {'type': CHARTS.get(c.kind, c.kind)}
        if c.kind == 'bar_stacked':
            opts['subtype'] = 'stacked'
        chart = self.book.add_chart(opts)
        chart.set_size({'width': 720, 'height': 336})
        chart.set_title({'name': _literal(c.title), 'name_font': {'name': 'Inter', 'size': 14, 'color': INK}})
        chart.set_chartarea({'border': {'none': True}})
        chart.set_legend({'position': 'bottom'} if len(c.keys) > 1 else {'none': True})
        chart.show_hidden_data()
        line = self.book.add_chart({'type': 'line'}) if c.kind == 'combo' else None
        ranges = self.ranges(c)
        for j, key in enumerate(c.keys):
            color = c.color(j)
            series = {'name': _literal(c.series_label(j)), 'categories': ranges[0], 'values': ranges[j+1],
                      'categories_data': [c.category(r) if r is c.other else c.val(r, c.xkey) for r in c.rows],
                      'values_data': [c.val(r, key) for r in c.rows], 'fill': {'color': color},
                      'border': {'none': True}}
            if c.n * len(c.keys) <= 12:
                series['data_labels'] = {'value': True, 'num_format': number_format(c.spec[key]),
                                         'category': c.kind in ('pie', 'donut')}
                if c.kind == 'line':
                    series['data_labels']['custom'] = [
                        {'position': 'above' if label_above(c, row, j) else 'below'} for row in c.rows]
                elif line and j:
                    series['data_labels']['position'] = 'above'
            if c.kind in ('line', 'scatter', 'area') or (line and j):
                series['line'] = {'none': True} if c.kind == 'scatter' else {'color': color, 'width': 1.5}
                if c.kind == 'area':
                    series['fill']['transparency'] = 48
                elif c.n <= 24 or c.kind == 'scatter':
                    series['marker'] = {'type': 'circle', 'size': 5, 'fill': {'color': color},
                                        'border': {'color': color}}
            if len(c.keys) == 1 and (c.kind.startswith('bar') or c.kind in ('pie', 'donut')):
                series['points'] = [{'fill': {'color': c.color(n)}} for n in range(c.n)]
            if line and j:
                line.add_series(dict(series, y2_axis=True))
            else:
                chart.add_series(series)
        value_axis = {'major_gridlines': {'visible': True, 'line': {'color': GRID}},
                      'num_format': number_format(c.spec[c.keys[0]])}
        category_axis = {'major_gridlines': {'visible': False}, 'reverse': c.kind == 'bar_h'}
        for axis, field in ((value_axis, 'y_title'), (category_axis, 'x_title')):
            label = c.block.get(field) or c.options.get(field)
            if label:
                axis['name'] = _literal(plain(label, self.doc))
        chart.set_y_axis(category_axis if c.kind == 'bar_h' else value_axis)
        chart.set_x_axis(value_axis if c.kind == 'bar_h' else category_axis)
        if line:
            line.set_y2_axis({'num_format': number_format(c.spec[c.keys[1]])})
            chart.combine(line)
        return chart

    def about(self, ws):
        _ = self._
        ws.set_column(0, 0, 35)
        ws.set_column(1, 1, 75)
        ws.write_row(0, 0, [_('About'), self.brand['name']], self.header)
        items = [(_('Generated for'), self.meta['generated_for']), (_('Generated at'), long_date(self.meta['generated_at'], _)),
                 (_('Confidentiality'), self.meta['confidentiality'])]
        if self.pictures.failed:
            items.append((_('Notes'), self.pictures.note()))
        items.extend((_('Notes'), plain(note, self.doc)) for b in self.doc['blocks']
                     if b['type'] == 'notes' for note in b['items'])
        items.extend((self.tables[key][0].name, _source(ds, self.doc, _, len(ds['rows'])))
                     for key, ds in self.doc['datasets'].items())
        for i, (label, text) in enumerate(items, 1):
            ws.write_string(i, 0, label, self.style(bold=True))
            ws.write_string(i, 1, text, self.style(text_wrap=True))
            ws.set_row(i, min(400, 21 * (1 + len(text)//65)))


def to_xlsx(doc, translate=None):
    return Workbook(validate(doc, translate), translate or str).build()
