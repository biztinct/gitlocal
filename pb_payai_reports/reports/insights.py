"""Explain this report: what is shown to the outside AI, and what may come back.
Written by the orchestrator.

Plain Python, no odoo import, so it is tested without a database.

THE CONTRACT
1. `fact_sheet(doc, ...)` turns a finished report document into numbered FACTS. A fact is a
   label (the title of a table, the name of a row or of a column) or a number (a cell, a total,
   a share, a change). Each has an id and the text the READER sees for it.
2. The AI is shown every fact, so it can reason, but it may not type any of them. Where a name
   or a number belongs it writes the fact's token `{{fig:<id>}}`. `check_items` throws away a
   sentence with a typed digit, a number word, an unknown token or a stated cause (the same
   check as the report commentary, `wording.sentence_is_clean`).
3. PEOPLE AND COMPANIES. A row or column that names an employee or a company is shown to the AI
   under a stand-in ("Employee 3", "Company 1"). The real name is kept in the fact on this
   server only, for this one request, and `fill` puts it back for the person who asked. Every
   other label (a department, a job, a pay item such as "Loan - <somebody>") goes through
   `clean`, which the caller supplies: it takes out the names of the person's companies and
   employees, email addresses and phone numbers. The reader still sees the label as it is.
   A sentence in which the AI typed a row's name itself, or a name `clean` knows, is thrown away.
4. Nothing else about a person exists in a report document: no record id, login, email address
   or bank account is in the sheet, because none is in the document.
"""
import re
import unicodedata
from decimal import Decimal, InvalidOperation

from .rules_planner import (
    CHART_WORDS, DIMENSION_WORDS, FORMAT_WORDS, KIND_WORDS, PERIOD_WORDS, _has, fold)
from .wording import _TOKEN, sentence_is_clean

MAX_ITEMS = 8
MAX_ITEM_CHARS = 460                 # with its tokens; a token is about twenty characters
MAX_TABLES = 8
MAX_ROWS = 50
MAX_SERIES = 7
MAX_FACTS = 900
KINDS = ('finding', 'unusual', 'check')
# "Check this first" orders the reader's work and counts nothing. Every word that states a
# quantity stays forbidden, "one" included: "only one department is above the average" is a count
# the AI made itself.
PLAIN_WORDS = ('first', 'pertama')
# dimensions whose labels are shown under a stand-in
STAND_IN = {'employee': 'Employee %d', 'company': 'Company %d', 'item': 'Item %d'}
# A column of which nobody said what it holds (the labels of a chat chart): a label in which
# `clean` finds a name goes under the stand-in "Item 3"; any other label goes as it is.
UNKNOWN = ('label',)
TIME_KEYS = ('month', 'quarter', 'year')

INSIGHT_WORDS = (
    'insight', 'insights', 'analyse', 'analyze', 'analysis', 'analyses', 'explain', 'interpret',
    'what stands out', 'stands out', 'what does this mean', 'what do you see', 'what should i look at',
    'key takeaways', 'takeaways', 'observations', 'anything unusual', 'anything odd', 'outlier', 'outliers',
    'anomaly', 'anomalies', 'tell me more', 'what is going on', 'findings',
    'recommend', 'recommendation', 'recommendations', 'khuyen nghi', 'de xuat', 'rekomendasi', 'saran',
    'what does it mean', 'what does it show', 'what does it tell', 'y nghia', 'apa arti', 'artinya',
    'phan tich', 'nhan xet', 'giai thich', 'diem noi bat', 'bat thuong',
    'analisis', 'analisa', 'jelaskan', 'wawasan', 'temuan', 'tidak biasa', 'janggal',
)
_INSIGHT = re.compile(r'(?<![a-z])(?:%s)(?![a-z])' % '|'.join(
    re.escape(w) for w in sorted(INSIGHT_WORDS, key=len, reverse=True)))


_BY = r'(?:by|per|split|group|grouped|break|broken|each|every|theo|moi|tung|menurut|berdasarkan|setiap)'
_CHANGE = re.compile(r'(?<![a-z])%s(?: [a-z]+){0,2} (?:%s)(?![a-z])' % (_BY, '|'.join(
    re.escape(p) for p in sorted({p for ps in DIMENSION_WORDS.values() for p in ps}, key=len, reverse=True))))
_CHANGE_WORDS = tuple(p for table in (PERIOD_WORDS, KIND_WORDS, FORMAT_WORDS, CHART_WORDS)
                      for _key, phrases in table for p in phrases if p != 'trend') + (
    'compare', 'compared', 'versus', 'vs', 'so sanh', 'bandingkan', 'pivot', 'chart', 'table', 'bieu do', 'grafik',
    'monthly', 'month by month', 'over time', 'hang thang', 'bulanan', 'year on year', 'year over year', 'yoy',
    'same period last year', 'cung ky') + DIMENSION_WORDS['employee']


def is_insight_request(text):
    """Does this line ask to be told what a report means (and not to change what it shows)?

    "Show the analysis by department for last year" names a grouping and a period: that is a
    change to the report, and is not for here. The caller also checks that no measure is named."""
    if not isinstance(text, str):
        return False
    text = ' '.join(fold(text[:2000]).split())
    if not _INSIGHT.search(text):
        return False
    return not _CHANGE.search(text) and not any(_has(text, w) for w in _CHANGE_WORDS)


_KIND = r'(?:(?:bar|line|pie|doughnut|donut|column|area|stacked) ){0,2}'
_THE_CHART = re.compile(r'(?<![a-z])(?:this|that|the|my|above|last|previous|same|it|nay|tren|ini|itu|tersebut) '
                        + _KIND + r'(?:chart|graph|bieu do|grafik)(?: above)?(?! of)(?![a-z])'
                        r'|(?<![a-z])(?:bieu do|grafik)(?: (?:cot|duong|tron|batang|garis|lingkaran))? '
                        r'(?:nay|tren|o tren|ini|itu|tersebut|di atas)(?![a-z])')
# "explain how to make this chart" asks for help with the screen, not for what the chart means
# "explain how to make this chart", "create the chart and explain it": about making one, not about this one
_MAKE = re.compile(r'(?<![a-z])(?:create|make|build|draw|generate|plot|change|edit|delete|remove|export|download|save|print|'
                   r'new|another|tao|lap|xoa|sua|luu|xuat|moi|buat|buatkan|membuat|hapus|menghapus|ubah|mengubah|simpan|'
                   r'menyimpan|unduh|mengunduh|cetak|mencetak|baru)(?![a-z])')
_CHART_MEANS = re.compile(r'(?<![a-z])(?:cho thay|noi len|menunjukkan|what does it say|what is it saying|'
                          r'what can you tell me about it|tell me about it)(?![a-z])')
_FILLER = frozenset(
    'a an and any are can could do for give have i is it me more my of on one or out please provide share show some '
    'tell that the there this to us want we what with would you your key main top few here now also too need get '
    'cho toi hay vui long va mot vai co gi nao khong xin '
    'beri berikan saya tolong dan apa ada yang ini itu mohon beberapa'.split())


def is_chart_insight_request(text):
    """Does this chat line ask what a chart ALREADY in the chat means?

    "Explain this chart" and "give me insights" do; "create a chart of pay by department and
    explain it" asks for a new chart first, and is left to the chat."""
    if not isinstance(text, str):
        return False
    text = ' '.join(fold(text[:2000]).split())
    if _MAKE.search(text):
        return False
    if _THE_CHART.search(text):
        return is_insight_request(_CHART_MEANS.sub(' explain ', ' '.join(_THE_CHART.sub(' it ', text).split())))
    # no chart named: only a line that is nothing BUT the request ("give me insights and
    # recommendations"). "Explain my payslip" names another subject and stays with the chat.
    rest = _INSIGHT.sub(' ', text)
    return bool(_INSIGHT.search(text)) and not [w for w in re.findall(r'[a-z0-9]+', rest) if w not in _FILLER]


def _number(value):
    if isinstance(value, bool) or not isinstance(value, (int, float, Decimal)):
        return None
    try:
        number = Decimal(str(value))
    except (InvalidOperation, ValueError):
        return None
    return number if number.is_finite() else None


class Sheet:
    """The facts of one request. `facts[id] = {'real': shown to the person, 'sent': shown to the AI}`."""

    def __init__(self, fmt, hide=(), plain=(), clean=None):
        self.facts = {}
        self.row_names = set()       # what the AI may not type itself: the names of rows
        self._clean = clean
        # labels the report itself wrote for a rest group ("Other", "Total"): not a person
        self._plain = {str(p) for p in plain}
        self.lines = []
        self._fmt = fmt
        self._stand_ins = {}
        # longest first, so "Acme Retail Vietnam" goes before "Acme Retail"
        names = sorted({n.strip() for n in hide if isinstance(n, str) and len(n.strip()) >= 2}, key=len, reverse=True)
        # bounded by anything that is not a letter, so "AB12345" still loses its "AB"
        self._hide = re.compile(r'(?<![^\W\d_])(?:%s)(?![^\W\d_])' % '|'.join(re.escape(n) for n in names),
                                re.IGNORECASE) if names else None

    def full(self):
        return len(self.facts) >= MAX_FACTS

    def scrub(self, text):
        """`text` without the names of the person's companies."""
        # one spelling of every accented letter, so a name typed with loose accents is still found
        text = '' if text is None else unicodedata.normalize('NFC', str(text))
        if self._hide:
            text = self._hide.sub('[company]', text)
        return self._clean(text) if self._clean and text else text

    def stand_in(self, dimension, label):
        if label.rstrip(' *') in self._plain:
            return label
        key = (dimension, label)
        if key not in self._stand_ins:
            count = 1 + sum(1 for d, _l in self._stand_ins if d == dimension)
            self._stand_ins[key] = STAND_IN[dimension] % count
        return self._stand_ins[key]

    def label(self, fid, real, dimension=None):
        real = '' if real is None else str(real)
        sent = self.stand_in(dimension, real) if dimension in STAND_IN and real else self.scrub(real)
        self.facts[fid] = {'real': real, 'sent': sent}
        return '{{fig:%s}} "%s"' % (fid, sent.replace('"', "'"))

    def number(self, fid, value, spec):
        if spec.get('format', spec.get('type')) == 'integer' and _number(value) != _number(value).to_integral_value():
            spec = dict(spec, format='number', type='number', decimals=1)    # the average of whole numbers
        if 'value_decimals' in spec and not fid.endswith('avg'):
            spec = dict(spec, decimals=spec['value_decimals'])    # a chart's own values, as the chart shows them
        text = self._fmt(value, spec)
        self.facts[fid] = {'real': text, 'sent': text}
        return '{{fig:%s}} = %s' % (fid, text)


def _row_label(sheet, fid, columns, cells):
    """One label fact for the text cells of a row; people and companies under stand-ins."""
    parts = [(col.get('key'), cell) for col, cell in zip(columns, cells)
             if col.get('type') == 'text' and col.get('key') != 'group' and cell not in (None, '')]
    real = ' / '.join(str(cell) for _key, cell in parts)
    def shown(key, cell):
        cell = str(cell)
        if key in STAND_IN:
            return sheet.stand_in(key, cell)
        if key in UNKNOWN and sheet.scrub(cell) != unicodedata.normalize('NFC', cell):
            return sheet.stand_in('item', cell)
        return sheet.scrub(cell)
    sent = ' / '.join(shown(key, cell) for key, cell in parts)
    sheet.facts[fid] = {'real': real, 'sent': sent}
    for _key, cell in parts:
        if str(cell).rstrip(' *') not in sheet._plain:       # "Other" is an ordinary word
            sheet.row_names.update(n for n in (fold(str(cell)), fold(sheet.scrub(cell))) if len(n) >= 3)
    return '{{fig:%s}} "%s"' % (fid, sent.replace('"', "'"))


def _table(sheet, tid, title, dataset):
    columns = [c for c in dataset.get('columns') or [] if isinstance(c, dict)]
    rows = [r for r in dataset.get('rows') or [] if isinstance(r, (list, tuple)) and len(r) == len(columns)]
    if not rows or not any(c.get('type') != 'text' for c in columns):
        return
    source = dataset.get('source') or {}
    groups = [g for g in source.get('group_by') or [] if isinstance(g, str)]
    texts = [c for c in columns if c.get('type') == 'text']
    numeric = [(i, c) for i, c in enumerate(columns) if c.get('type') != 'text'][:MAX_SERIES]
    # a month in the first column AND nothing else naming the row: only then is the row before
    # this one "the month before" (a table by month and department is not)
    # — and only the month-axis tables, which have every month in order (`series_…` columns); a
    # plain table by month is ranked by value and may skip months
    timeline = (len(texts) == 1 and columns[0].get('key') in TIME_KEYS
                and all(str(c.get('key') or '').startswith('series_') for _i, c in numeric))
    # the columns of a month-by-month table are named after the other grouping
    series_of = next((g for g in groups if g not in TIME_KEYS), None) if timeline else None
    averages = (dataset.get('totals') or {}).get('value') == 'none' or source.get('measure') == 'average_gross'
    sheet.lines.append('TABLE %s%s' % (sheet.label(tid, title), ' (one row per month, oldest first)' if timeline else ''))
    heads = []
    for n, (_i, col) in enumerate(numeric, 1):
        heads.append('column %s' % sheet.label('%sc%d' % (tid, n), col.get('label') or '', series_of))
    sheet.lines.append('  ' + '; '.join(heads))
    if len(numeric) > 1:
        # "Net totals <the total of Gross>": with its name typed, a column escapes the pairing rule
        for _i, col in numeric:
            label = str(col.get('label') or '')
            sheet.row_names.update(n for n in (fold(label), fold(sheet.scrub(label))) if len(n) >= 2)
    every = rows                     # totals, shares and averages are of the WHOLE table
    rows = rows[:MAX_ROWS]
    percent = {'format': 'percent'}
    ratio = {'format': 'number', 'decimals': 1}
    for n, (i, col) in enumerate(numeric, 1):
        values = [_number(r[i]) for r in every]
        real = [v for v in values if v is not None]
        # With several value columns a whole-column figure is too easily said of the wrong
        # column or of a row: they get none. Each value still has its share of its column.
        if not real or averages or len(numeric) > 1:
            continue
        total = sum(real)
        cid = '%sc%d' % (tid, n)
        line = '  column %s: total %s' % ('{{fig:%s}}' % cid, sheet.number(cid + 'sum', total, col))
        if len(real) > 1:
            line += '; average per row %s' % sheet.number(cid + 'avg', total / len(real), col)
        sheet.lines.append(line)
    for r, row in enumerate(rows, 1):
        if sheet.full():
            sheet.lines.append('  (more rows are not shown)')
            break
        rid = '%sr%d' % (tid, r)
        parts = ['  row %s' % _row_label(sheet, rid, columns, row)]
        for n, (i, col) in enumerate(numeric, 1):
            value = _number(row[i])
            if value is None:
                continue
            cid = '%sc%d' % (rid, n)
            bits = ['%s %s' % ('{{fig:%sc%d}}' % (tid, n) if len(numeric) > 1 else 'value',
                               sheet.number(cid, value, col))]
            if not averages:
                values = [_number(x[i]) for x in every]
                real = [v for v in values if v is not None]
                total = sum(real)
                if len(real) > 1 and total > 0 and all(v >= 0 for v in real):
                    bits.append('share of total %s' % sheet.number(cid + 'pct', value / total, percent))
                    mean = total / len(real)
                    if mean > 0:
                        bits.append('times the average %s' % sheet.number(cid + 'xavg', value / mean, ratio))
            if timeline and r > 1:
                before = _number(rows[r - 2][i])
                if before is not None:
                    bits.append('change from the month before %s' % sheet.number(cid + 'chg', value - before, col))
                    if before > 0 and value >= 0:
                        bits.append('change in percent %s' % sheet.number(
                            cid + 'chgpct', (value - before) / before, percent))
            parts.append(', '.join(bits))
        sheet.lines.append('; '.join(parts))
    if len(every) > len(rows):
        sheet.lines.append('  (only the first rows are shown; totals, shares and averages are of the whole table)')


def fact_sheet(doc, fmt, figure_text, hide=(), plain=(), clean=None):
    """`Sheet` for a report document.

    `fmt(value, spec)` and `figure_text(doc, id)` are the report kit's own formatters, so a number
    reads here exactly as it reads in the report. `hide` are the names of the person's companies;
    `plain` are the report's own words for a rest group, which are nobody's name."""
    sheet = Sheet(fmt, hide, plain, clean)
    meta = doc.get('meta') if isinstance(doc.get('meta'), dict) else {}
    sheet.lines.append('REPORT: %s — %s' % (sheet.scrub(meta.get('title') or ''), sheet.scrub(meta.get('subtitle') or '')))
    figures = doc.get('figures') if isinstance(doc.get('figures'), dict) else {}
    if figures:
        sheet.lines.append('KEY FIGURES:')
    for fid, figure in figures.items():
        if (sheet.full() or not isinstance(figure, dict) or not figure.get('label') or not isinstance(fid, str)
                or fid.startswith('x_t') or not _FIGURE_ID.fullmatch(fid)):
            continue                 # `x_t…` ids are the tables' own
        if _number(figure.get('value')) is None:
            continue                 # a damaged row: text where a number belongs is not sent
        text = figure_text(doc, fid)
        sheet.facts[fid] = {'real': text, 'sent': text}
        sheet.lines.append('  %s: {{fig:%s}} = %s' % (sheet.scrub(figure['label']), fid, text))
    datasets = doc.get('datasets') if isinstance(doc.get('datasets'), dict) else {}
    seen, count = set(), 0
    for block in doc.get('blocks') if isinstance(doc.get('blocks'), list) else []:
        name = isinstance(block, dict) and block.get('dataset')
        if (not isinstance(name, str) or name in seen or not isinstance(datasets.get(name), dict)
                or count >= MAX_TABLES or sheet.full()):
            continue
        seen.add(name)
        count += 1
        _table(sheet, 'x_t%d' % count, block.get('title') or '', datasets[name])
    return sheet


_FIGURE_ID = re.compile(r'[A-Za-z0-9_]{1,80}')
_CELL = re.compile(r'(x_t\d+)(r\d+)(c\d+)[a-z]*')
_ROW = re.compile(r'(x_t\d+)(r\d+)')
_COLUMN = re.compile(r'(x_t\d+)(c\d+)')
_WHOLE = re.compile(r'(x_t\d+)(c\d+)(?:sum|avg)')


def _owners_match(text, facts):
    """Every value in the sentence follows the name of ITS OWN row (and column).

    "A earned <the value of B>" reads as a fact and is wrong, so:
    - a value of a row may be used only when that row is named in the same sentence and is the
      row named last before the value;
    - when the sentence names several rows of a table, each of them is followed by a value of
      its own before the next row is named ("A at <a> against <a> for B" is refused);
    - in a table with several value columns (one per person, per department), the same holds
      for the column: it is named, and it is the column named last before the value.
    A total or an average of a whole column belongs to no row: it may not be the first figure
    after a row's name ("A has <the total>" is refused; "A has <a>, against a total of <t>" is
    fine). In a table with several value columns it follows the name of its own column."""
    tokens = [(m.start(), m.group(1)) for m in _TOKEN.finditer(text)]
    rows = [(at, m.group(1), m.group(2)) for at, fid in tokens for m in [_ROW.fullmatch(fid)] if m]
    columns = [(at, m.group(1), m.group(2)) for at, fid in tokens for m in [_COLUMN.fullmatch(fid)] if m]
    cells = [(at, m.group(1), m.group(2), m.group(3)) for at, fid in tokens for m in [_CELL.fullmatch(fid)] if m]

    def owner(named, table, at):
        same = [(n_at, key) for n_at, n_table, key in named if n_table == table]
        before = [key for n_at, key in same if n_at < at]
        return before[-1] if before else (same[0][1] if same else None)

    for at, table, row, column in cells:
        if owner(rows, table, at) != row:
            return False
        if table + 'c2' in facts and owner(columns, table, at) != column:
            return False
    for names, part in ((rows, 2), (columns, 3)):
        for table in {t for _at, t, _key in names}:
            named = [(at, key) for at, t, key in names if t == table]
            if len({key for _at, key in named}) < 2:
                continue
            for n, (at, key) in enumerate(named):
                until = named[n + 1][0] if n + 1 < len(named) else len(text)
                if any(cell[1] == table and cell[part] == key and at < cell[0] < until for cell in cells):
                    continue
                # a column may also be followed by its own total or average
                if part == 3 and any(w and w.group(1) == table and w.group(2) == key and at < t_at < until
                                     for t_at, fid in tokens for w in [_WHOLE.fullmatch(fid)]):
                    continue
                return False
    # "<a value> for <B>": a value handed to a row by a word of belonging must be that row's own
    for at, table, row in rows:
        lead = text[:at]
        if not _BELONGS.search(fold(_TOKEN.sub(' ', lead[-24:]))):
            continue
        value = [(t_at, fid) for t_at, fid in tokens if t_at < at and (_CELL.fullmatch(fid) or _WHOLE.fullmatch(fid))]
        # nothing but words between that value and the row (no other name, no full stop)
        if value and not re.search(r'[.;:!?]', _TOKEN.sub('', text[value[-1][0]:at])) and not any(
                value[-1][0] < t_at < at for t_at, _fid in tokens):
            cell = _CELL.fullmatch(value[-1][1])
            if not cell or cell.group(1) != table or cell.group(2) != row:
                return False
    for at, fid in tokens:
        whole = _WHOLE.fullmatch(fid)
        if not whole:
            continue
        # several value columns: "<Net> totals <the total of Gross>" is as wrong as a wrong row
        if whole.group(1) + 'c2' in facts and owner(columns, whole.group(1), at) != whole.group(2):
            return False
        # "<Gross> totals <the total> for <Jan>" says the total of January: a row named in a
        # sentence with a whole-column figure must come with a value of its own
        for _r_at, table, row in rows:
            if table == whole.group(1) and not any(c[1] == table and c[2] == row for c in cells):
                return False
        # an average called a total, or a total called an average
        # the words since the value before this one (names of rows and columns are in between)
        start = max([t_at for t_at, other in tokens
                     if t_at < at and (_CELL.fullmatch(other) or _WHOLE.fullmatch(other))] or [0])
        # — and the few words right after it ("<the total> on average"), up to the next figure,
        # comma or "and"
        here = _TOKEN.match(text, at)
        after = text[here.end():] if here else ''
        nxt = _TOKEN.search(after)
        after = after[:nxt.start()] if nxt else after
        after = ' '.join(re.split(r'[,;.:]| and | va | dan ', ' %s ' % fold(after))[0].split()[:4])
        said = fold(_TOKEN.sub(' ', text[start:at])) + ' | ' + after
        total, mean = bool(_SAYS_TOTAL.search(said)), bool(_SAYS_MEAN.search(said))
        if (fid.endswith('avg') and total) or (fid.endswith('sum') and mean):
            return False
        before = [(r_at, row) for r_at, table, row in rows if table == whole.group(1) and r_at < at]
        if before and not any(c[1] == whole.group(1) and c[2] == before[-1][1] and before[-1][0] < c[0] < at
                              for c in cells):
            return False
    return True


_BELONGS = re.compile(r'(?<![a-z])(?:for|of|in|at|to|by|from|cho|cua|tai|o|trong|untuk|di|pada|milik|dari|oleh) *$')
_SAYS_TOTAL = re.compile(r'(?<![a-z])(?:total|totals|totalled|totaled|sum|sums|add up|adds up|altogether|in all|tong|tong cong|jumlah|berjumlah)(?![a-z])')
_SAYS_MEAN = re.compile(r'(?<![a-z])(?:average|averages|averaged|mean|typical|trung binh|rata|rata rata)(?![a-z])')
_LINK = re.compile(r'[^\W\d_]\.[^\W\d_]{2,}|://|@')


def check_items(raw, facts, row_names=(), typed_name=None):
    """`(items, refused)` — the `{'kind', 'text'}` entries of a model's answer that may be shown.

    `text` still holds its tokens. `refused` counts entries thrown away. Beyond the wording
    check: nothing that reads as a web address; no row of the report named in typed letters
    (`row_names`, folded); nothing `typed_name(text)` recognises as the name of a person or a
    company. A name the AI made up and that is nobody's cannot be recognised: the prompt forbids
    it, and it was never given one to copy."""
    entries = raw.get('insights') if isinstance(raw, dict) else None
    if not isinstance(entries, list):
        return [], 0
    items, refused = [], 0
    for entry in entries[:MAX_ITEMS]:
        text = entry.get('text') if isinstance(entry, dict) else None
        # before any look-alike letter is folded: the tokens as typed must be this report's own
        # also: no invisible character (it can glue two figures into one), and no look-alike brace
        ok = (isinstance(text, str) and all(t in facts for t in _TOKEN.findall(text))
              and _TOKEN.findall(unicodedata.normalize('NFKC', text)) == _TOKEN.findall(text)
              and not any(unicodedata.category(c) in ('Nd', 'Nl', 'No') for c in _TOKEN.sub(' ', text)))
        if ok:
            # one spelling from here on: the check, the stored text and the fill all see the same
            text = ' '.join(unicodedata.normalize('NFKC', text).split())
            # after that, no mark that stands alone and no invisible character: either can glue
            # two figures into what reads as one number (English, Vietnamese and Indonesian need none)
            ok = (not any(unicodedata.category(c)[0] in 'MC' for c in text)
                  and sentence_is_clean(text, facts, max_chars=MAX_ITEM_CHARS, allow=PLAIN_WORDS)
                  and all(t in facts for t in _TOKEN.findall(text)) and _owners_match(text, facts))
        if ok:
            rest = _TOKEN.sub(' ', text)
            folded = ' '.join(fold(rest).split())
            ok = not _LINK.search(rest) and not any(_has(folded, name) for name in row_names)
            if ok and typed_name is not None:
                ok = not typed_name(rest)
        if not ok:
            refused += 1
            continue
        kind = entry.get('kind')
        items.append({'kind': kind if kind in KINDS else 'finding', 'text': text})
    return items, refused


def fill(text, facts):
    """The sentence for the person who asked: every token replaced by the real name or number."""
    return _TOKEN.sub(lambda m: str((facts.get(m.group(1)) or {}).get('real', '')), text)


def prompt(sheet, language, question='', problems=()):
    parts = [
        "You are a payroll and HR analyst. Read the report below and say what it means, in %s, "
        "in very easy words, for a manager who is not an analyst." % language,
        'Answer with ONE JSON object and nothing else: {"insights": [{"kind": "finding", "text": "..."}]} '
        "— at most %d entries, the most useful first. kind is \"finding\" (what the figures show), "
        "\"unusual\" (a value far from the others or a sharp change) or \"check\" (something the "
        "reader should look into next)." % MAX_ITEMS,
        "HARD RULES. (1) Never type a digit, a number word (not even one, single, both, second, half, "
        "double, twice or none; say \"a\" or \"the\" instead), a Roman numeral, the percent sign or the "
        "word percent. (2) Never type the name of a "
        "table, row, column, person, company or software product. Where a name or a number belongs, "
        "write its token exactly as given, like {{fig:x_t1r2}} for a row and {{fig:x_t1r2c1}} for its "
        "value. A value may be used only in a sentence that names its own row first: write the row "
        "token, then its value token, like \"{{fig:x_t1r2}} is at {{fig:x_t1r2c1}}\"; to compare rows write \"{{fig:x_t1r1}} is at "
        "{{fig:x_t1r1c1}}, while {{fig:x_t1r2}} is at {{fig:x_t1r2c1}}\". In a table with several "
        "columns, name the column token before the value as well. (3) Put words between any two tokens, never only punctuation, and no sign before a "
        "token. (4) Use only tokens from the report below. (5) Compare, rank and point out what is "
        "far from the rest, using the shares, averages and changes given; do not compute new numbers. "
        "(6) Do not state a cause (no because, due to, caused by): say what to check instead. "
        "(7) Each text is one or two short sentences.",
        "Rows named Employee or Company followed by a number are real people and companies under "
        "stand-in names: refer to them by their token only.",
    ]
    parts += sheet.lines
    if problems:
        parts.append("YOUR LAST ANSWER WAS REFUSED: " + ' '.join(problems))
    if question:
        parts.append("WHAT THE READER ASKED: " + question)
    return "\n".join(parts)


_NOT_A_SUM = re.compile(r'average|avg|mean|median|rate|ratio|percent|%|per |trung binh|ty le|rata|persen|rasio')
# a count of people at a point in time: adding the months up gives nothing
_STOCK = re.compile(r'headcount|head count|count|number of|employees|staff|people|balance|nhan vien|nhan su|so luong|so du|karyawan|pegawai|jumlah|saldo')
_TIME_WORDS = frozenset(
    'january february march april may june july august september october november december '
    'jan feb mar apr jun jul aug sep sept oct nov dec '
    'januari februari maret mei juni juli agustus oktober desember agu okt des '
    'thang quy tuan week minggu bulan month quarter year nam tahun'.split())
_DAY_WORDS = frozenset(
    'mon tue tues wed thu thur thurs fri sat sun monday tuesday wednesday thursday friday saturday sunday '
    'thu cn senin selasa rabu kamis jumat sabtu minggu today yesterday hom nay qua hari'.split())
_TIME_CODE = re.compile(r'[qtw]\d{1,2}')
_CHUNK = re.compile(r'[^\W_]+')
# a label that is nothing but a date, a year or a band of small numbers ("2026-01", "20-29", "60+")
_DATE = re.compile(r'\d{4}|\d{1,2}[/\-.]\d{4}|\d{4}[/\-.]\d{1,2}(?:[/\-.]\d{1,2})?|\d{1,2}[/\-.]\d{1,2}[/\-.]\d{4}')
_BAND = re.compile(r'\d{1,2}(?: ?[-–] ?\d{1,2})?\+?')


def _dated(name):
    """Does this label name a point in time ("Jan 2026", "2026-01", "T1/2026", "Q2")?"""
    chunks = _CHUNK.findall(fold(name))
    return (any(c in _TIME_WORDS or _TIME_CODE.fullmatch(c) for c in chunks)
            or bool(chunks and chunks[0].isascii() and chunks[0].isdigit() and len(chunks[0]) == 4)
            or bool(_DATE.fullmatch(name.strip())))


def _decimals(values):
    """How many decimals show these numbers apart (0 to 4)."""
    most = 0
    for value in values:
        if value is not None:
            most = max(most, min(4, max(0, -value.normalize().as_tuple().exponent)))
    return most


def chart_document(chart, lang='en_US'):
    """A report-shaped document for one chat chart (a Chart.js configuration), or None.

    One table: the chart's labels down the side, one value column per data set. None also for a
    chart that cannot be read WHOLE (a point that is not a plain number, a label that is not a
    text, too many points or data sets): half a chart would give wrong shares and totals.
    Totals and shares are offered only when the numbers read as amounts or counts that add up:
    not for averages or rates, and not for a head count month after month."""
    data = chart.get('data') if isinstance(chart, dict) else None
    labels = data.get('labels') if isinstance(data, dict) else None
    sets = data.get('datasets') if isinstance(data, dict) else None
    if (not isinstance(labels, list) or not labels or not isinstance(sets, list) or not sets
            # every point must fit on the fact sheet: a chart shown in part hides its odd point
            or len(labels) > MAX_ROWS or len(sets) > MAX_SERIES or len(labels) * (1 + 4 * len(sets)) > MAX_FACTS - 60
            or not all(isinstance(one, dict) for one in sets)):
        return None
    names = []
    for label in labels:
        if isinstance(label, list) and label and all(isinstance(part, str) for part in label):
            label = ' '.join(label)                          # a label written on two lines
        if isinstance(label, bool) or not isinstance(label, (str, int)) or str(label).strip() == '':
            return None
        names.append(' '.join(str(label).split())[:120])
    options = chart.get('options') if isinstance(chart.get('options'), dict) else {}
    plugins = options.get('plugins') if isinstance(options.get('plugins'), dict) else {}
    title = plugins.get('title') if isinstance(plugins.get('title'), dict) else {}
    title = title.get('text')
    if isinstance(title, list) and all(isinstance(part, str) for part in title):
        title = ' '.join(title)                              # a title written on two lines
    title = ' '.join(title.split()) if isinstance(title, str) else ''
    title = (title or (chart.get('title') if isinstance(chart.get('title'), str) else '') or 'Chart')[:200]
    columns, series, seen = [{'key': 'label', 'type': 'text', 'label': ''}], [], set()
    for n, one in enumerate(sets):
        values = one.get('data')
        if not isinstance(values, list) or len(values) != len(names):
            return None
        values = [_number(v) for v in values]
        if any(v is None for v in values):
            return None                                      # a gap, an {x, y} point, a text: not a number
        if any(v is not None and (abs(v) > 10 ** 15 or v.normalize().as_tuple().exponent < -4) for v in values):
            return None                                      # would not read true: too long, or too fine
        name = ' '.join(one['label'].split())[:200] if isinstance(one.get('label'), str) else ''
        if len(sets) > 1 and (not name or fold(name) in seen):
            return None                                      # two data sets nobody can tell apart
        seen.add(fold(name))
        # one more decimal than the values need, so an average of whole numbers reads true
        columns.append({'key': 'v%d' % n, 'type': 'number', 'format': 'number',
                        'decimals': min(4, _decimals(values) + 1), 'value_decimals': _decimals(values),
                        'label': (name or title)[:200]})
        series.append(values)
    rows = [[name] + [None if s[i] is None else float(s[i]) for s in series] for i, name in enumerate(names)]
    if len(sets) > 1 and fold(title) in seen:
        title = 'Chart'                                      # the title is not one of the data sets
    words = fold(' '.join([title] + [c['label'] for c in columns]))
    # a count of people adds up across departments, never across points in time: with any
    # label that holds a number or a time word, it gets no total
    timed = any(_dated(name) or re.search(r'\d', name) or _DAY_WORDS.intersection(_CHUNK.findall(fold(name)))
                for name in names)
    adds_up = not _NOT_A_SUM.search(words) and not (timed and _STOCK.search(words))
    return {'meta': {'title': title, 'subtitle': '', 'lang': lang}, 'figures': {},
            'datasets': {'chart': {'columns': columns, 'rows': rows, 'source': {'group_by': ['label']},
                                   'totals': {'value': 'sum' if adds_up else 'none'}}},
            'blocks': [{'type': 'chart', 'dataset': 'chart', 'title': title}]}


# Words that may go out in a chart's title or the name of a data set. Anything else is replaced.
CHART_WORDS_OK = frozenset((
    'a all absence absent age allowance allowances amount and annual attendance average avg basic benefit benefits '
    'bonus bottom breakdown by category chart comparison compared contract contribution contributions cost costs '
    'count country current day days deduction deductions department departments distribution each employee '
    'employees employer female for from full gender grade gross group headcount highest hire hires hours in income '
    'insurance job joiners last late leave leavers level location lowest male month monthly months net new number '
    'of on other over overtime paid part pay payroll payslip payslips people per percent percentage period position '
    'positions present previous quarter quarterly range rate role run runs salaries salary share sick social staff '
    'status structure summary tax taxes team tenure the this time to top total totals trend turnover type unpaid '
    'value versus vs wage wages week weekly with worked year yearly years '
    'bao ban bien binh cap chi cong cua dong gio gioi hiem hop khau luong moi nam ngay nghi nhan nhap phan phep phi '
    'phong quy so thang theo thu thue thuc tinh tong tru trung tuan va vien viec vi tri '
    'bersih biaya bruto bulan bulanan cuti dan departemen gaji hari jabatan jam jumlah karyawan kotor lembur menurut '
    'pajak pegawai per potongan rata tahun tahunan total tunjangan untuk').split())
def strict_cleaner(clean, known=(), words=(), people=()):
    """A cleaner for text nobody vouches for (the labels, title and data set names of a chat chart).

    Closed by default: a label goes out as it is only when the whole of it is `known` (folded
    names of departments, jobs and the like, which the caller read from the database), or when
    every word of it is an ordinary chart word, one of `words`, a month or a year. Every other
    word is replaced by "…" — which also makes the label different from what it was, and a row
    label that differs goes out under "Item 3".

    `people` (folded words of employees' names, sign-in names) are never ordinary words here,
    whatever the lists say: "Bảo Chi" stays home although "bảo" and "chi" are payroll words.
    A number goes out only in a label that is nothing but a date, a year or a band ("Jan 2026",
    "2026-01", "20-29"): "Staff 42" and "Staff 73 in June" lose their numbers. A known name goes
    out whole only when no word of it is a person's. Text with an "@" loses
    every word."""
    known, words, people = frozenset(known), frozenset(words), frozenset(people)

    def strict(text):
        if not text:
            return text
        chunks = [fold(c) for c in _CHUNK.findall(text)]
        if '@' in text:                                      # before anything cuts the address up
            return _CHUNK.sub('…', text)
        personal = any(c in people for c in chunks)
        cleaned = clean(text) if clean else text
        if not personal and cleaned == text and fold(text) in known:
            return text
        # a date label is NOTHING but time words and date numbers: "Staff 73 in June" is not one
        numbers = [c for c in chunks if c.isascii() and c.isdigit()]
        dated = not personal and (bool(_DATE.fullmatch(text.strip())) or bool(_BAND.fullmatch(text.strip())) or (
            len(numbers) <= 2 and not re.search(r'[$€£¥₫%#]|\d[.,]\d', text)
            and any(c in _TIME_WORDS or _TIME_CODE.fullmatch(c) for c in chunks)
            and all(c in _TIME_WORDS or _TIME_CODE.fullmatch(c) or (
                c.isascii() and c.isdigit() and (len(c) <= 2 or (len(c) == 4 and 1900 <= int(c) <= 2100)))
                for c in chunks)))

        def safe(chunk):
            if chunk in people:
                return False
            if not chunk.isalpha():
                return dated
            return chunk in CHART_WORDS_OK or chunk in words or chunk in _TIME_WORDS
        return _CHUNK.sub(lambda m: m.group(0) if safe(fold(m.group(0))) else '…', cleaned)
    return strict
