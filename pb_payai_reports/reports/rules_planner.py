"""A question in plain words -> a PLAN, with no AI.  Written by the orchestrator.

Used when the company has no AI connection, when the AI's plan is refused twice, and as the
starting point the AI is asked to improve. It only ever picks from the catalogue, so its plan is
valid by construction; `validate_plan` still has the last word.

Plain Python: no odoo import. English, Vietnamese and Indonesian keywords.
"""
import re
import unicodedata


def fold(text):
    text = unicodedata.normalize('NFD', (text or '').lower().replace('đ', 'd'))
    return re.sub(r'\s+', ' ', ''.join(c for c in text if unicodedata.category(c) != 'Mn')).strip()


# measure key -> phrases (already folded). Longer phrases are tried first.
MEASURE_WORDS = {
    'payroll_total_cost': ('total payroll cost', 'payroll cost', 'total cost', 'cost of payroll', 'staff cost',
                           'chi phi luong', 'tong chi phi', 'biaya gaji', 'biaya penggajian'),
    'payroll_gross': ('gross pay', 'gross salary', 'gross', 'luong gop', 'tong luong', 'gaji kotor'),
    'payroll_net': ('net pay', 'net salary', 'take home', 'thuc linh', 'luong thuc nhan', 'gaji bersih'),
    'payroll_deductions': ('deductions', 'khau tru', 'potongan'),
    'payroll_employer_cost': ('employer contribution', 'employer cost', 'cong ty dong', 'kontribusi perusahaan'),
    'average_gross': ('average gross pay', 'average gross salary', 'average pay', 'average salary', 'average gross', 'luong trung binh', 'gaji rata'),
    'overtime_pay': ('overtime pay', 'overtime cost', 'tien tang ca', 'upah lembur'),
    'overtime_hours': ('overtime hours', 'extra hours', 'overtime', 'gio tang ca', 'tang ca', 'jam lembur', 'lembur'),
    'deduction_by_type': ('deductions by type', 'kinds of deduction', 'insurance and tax'),
    'contract_wage': ('contract pay', 'contract wage', 'contract salary', 'luong hop dong', 'gaji kontrak'),
    'payslip_count': ('payslips', 'payslip count', 'phieu luong', 'slip gaji'),
    'joiners': ('joiners', 'new hires', 'new starters', 'people who joined', 'nhan vien moi', 'karyawan baru'),
    'leavers': ('leavers', 'people who left', 'resignations', 'turnover', 'nghi viec', 'keluar'),
    'headcount': ('headcount', 'head count', 'number of employees', 'how many employees', 'how many people',
                  'staff numbers', 'employees', 'so nhan vien', 'nhan su', 'jumlah karyawan'),
    'leave_days': ('leave days', 'time off', 'leave', 'ngay nghi', 'nghi phep', 'cuti'),
    'attendance_hours': ('hours worked', 'worked hours', 'attendance', 'gio lam', 'cham cong', 'jam kerja'),
    'open_roles': ('open roles', 'open positions', 'vacancies', 'vi tri tuyen', 'lowongan'),
    'applicants': ('applicants', 'candidates', 'applications', 'ung vien', 'pelamar'),
}

DIMENSION_WORDS = {
    'department': ('department', 'team', 'phong ban', 'bo phan', 'departemen'),
    'month': ('month', 'monthly', 'trend', 'over time', 'thang', 'bulan'),
    'company': ('company', 'entity', 'cong ty', 'perusahaan'),
    'country': ('country', 'quoc gia', 'negara'),
    'scheme': ('pay scheme', 'scheme', 'payroll scheme'),
    'job': ('job title', 'job', 'position', 'role', 'chuc danh', 'jabatan'),
    'employee': ('employee by employee', 'per employee', 'by employee', 'by person', 'each person', 'person by person'),
    'employment_type': ('employment type', 'contract type'),
    'gender': ('gender',),
    'leave_type': ('leave type', 'kind of leave', 'loai nghi'),
    'deduction_type': ('deduction type', 'kind of deduction'),
    'stage': ('stage',),
}

PERIOD_WORDS = (
    ('last_12_months', ('last 12 months', 'last twelve months', 'past year', 'last year to date', '12 thang')),
    ('last_6_months', ('last 6 months', 'last six months', 'half year', '6 thang')),
    ('last_3_months', ('last 3 months', 'last three months', '3 thang')),
    ('last_quarter', ('last quarter', 'quy truoc')),
    ('this_quarter', ('this quarter', 'quy nay')),
    ('last_year', ('last year', 'nam truoc', 'nam ngoai', 'tahun lalu')),
    ('this_year', ('this year', 'year to date', 'ytd', 'nam nay', 'tahun ini')),
    ('last_month', ('last month', 'thang truoc', 'bulan lalu')),
    ('this_month', ('this month', 'thang nay', 'bulan ini')),
)

CHART_WORDS = (
    ('pie', ('pie',)), ('donut', ('donut', 'doughnut')), ('line', ('line chart', 'line graph', 'trend')),
    ('bar_stacked', ('stacked',)), ('waterfall', ('waterfall', 'bridge')), ('heatmap', ('heat map', 'heatmap')),
    ('area', ('area chart',)), ('bar_h', ('horizontal bar',)), ('bar', ('bar chart', 'bar graph', 'column chart')),
)

KIND_WORDS = (
    ('one_page', ('one page', 'one-page', 'single page', 'summary page', 'board summary', 'mot trang')),
    ('deck', ('slides', 'slide deck', 'deck', 'presentation', 'powerpoint')),
)

FORMAT_WORDS = (
    ('pptx', ('powerpoint', 'pptx', 'slides', 'deck')), ('xlsx', ('excel', 'xlsx', 'spreadsheet')),
    ('docx', ('word', 'docx')), ('pdf', ('pdf',)),
)


def _has(text, phrase):
    return re.search(r'(?<![a-z])' + re.escape(phrase) + r'(?![a-z])', text) is not None


def _first(text, table):
    for key, phrases in table:
        if any(_has(text, p) for p in phrases):
            return key
    return None


def find_measures(text, catalogue):
    # the longest phrase of ANY measure first: "average gross pay" is not "gross pay",
    # "deductions by type" is not "deductions", "overtime pay" is not "overtime"
    pairs = sorted(((phrase, key) for key, phrases in MEASURE_WORDS.items() if key in catalogue
                    for phrase in phrases), key=lambda pair: len(pair[0]), reverse=True)
    found, rest = [], text
    for phrase, key in pairs:
        if _has(rest, phrase):
            rest = re.sub(r'(?<![a-z])' + re.escape(phrase) + r'(?![a-z])', ' ', rest)
            if key not in found:
                found.append(key)
    order = list(MEASURE_WORDS)
    return sorted(found, key=order.index)


def find_dimensions(text, allowed):
    return [key for key, phrases in DIMENSION_WORDS.items()
            if key in allowed and any(_has(text, p) for p in phrases)]


def wanted_format(question):
    """'pdf' | 'xlsx' | 'docx' | 'pptx' | None — a file the person asked for by name."""
    return _first(fold(question), FORMAT_WORDS)


HOW_TO = re.compile(
    r'\W*(?:(?:hi|hello|please|chao|halo)\W+)?(?:how (?:do|can|should|would) (?:i|we|you)|how to|where (?:do|can) (?:i|we)|show me how|'
    r'(?:toi )?(?:lam the nao|lam sao|cach)|bagaimana(?: cara)?|cara)(?![a-z])')


def is_report_request(question):
    """Does this message ask for a report (as opposed to a chat answer)?"""
    text = fold(question)
    # "How do I build a report?" asks for help with the product, not for figures.
    # "How do I get a report on overtime?" names a figure, so it stays a report.
    if HOW_TO.match(text) and not find_measures(text, MEASURE_WORDS):
        return False
    return any(_has(text, w) for w in (
        'report', 'one page', 'one-page', 'summary page', 'slides', 'deck', 'presentation', 'powerpoint',
        'excel', 'spreadsheet', 'word document', 'word file', 'pdf', 'xlsx', 'docx', 'pptx',
        'pivot', 'dashboard', 'bao cao', 'laporan'))


def rules_plan(question, catalogue, current=None):
    """A valid plan for `question`, or None when no measure can be recognised.

    `current` is the plan on screen: a follow-up ("split by month", "make it slides", "last year")
    changes only what it names.
    """
    text = fold(question)
    measures = find_measures(text, catalogue)
    kind = _first(text, KIND_WORDS)
    chart = _first(text, CHART_WORDS)
    yearly = ('year on year', 'year over year', 'same period last year', 'same time last year',
              'same months last year', 'yoy', 'cung ky nam truoc', 'cung ky nam ngoai', 'periode yang sama tahun lalu')
    compare = ('same_period_last_year' if any(_has(text, p) for p in yearly)
               else 'previous_period' if any(_has(text, p) for p in (
                   'compare', 'compared', 'change', 'versus', 'vs', 'so voi', 'so sanh', 'bandingkan', 'dibandingkan'))
               else None)
    without = text
    for phrase in yearly:                        # "same period last year" is not the period "last year"
        without = without.replace(phrase, ' ')
    period = _first(without, PERIOD_WORDS)
    bare = without                               # "last month" is a period, not "month by month"
    for _key, phrases in PERIOD_WORDS:
        for phrase in sorted(phrases, key=len, reverse=True):
            bare = re.sub(r'(?<![a-z])' + re.escape(phrase) + r'(?![a-z])', ' ', bare)
    pivot = _has(text, 'pivot')

    if not measures and current:
        # a follow-up about the report on screen
        plan = {k: v for k, v in current.items() if k in ('version', 'kind', 'period', 'filters', 'items')}
        plan['items'] = [dict(i) for i in plan.get('items', [])]
        charts = [i for i in plan['items'] if i.get('type') in ('chart', 'table', 'pivot')]
        allowed = set()
        for item in charts:
            allowed |= set(catalogue.get(item.get('measure'), {}).get('dimensions', []))
        dims = find_dimensions(bare, allowed)
        changed = False
        if kind:
            plan['kind'], changed = kind, True
        if period:
            plan['period'], changed = {'preset': period}, True
        if compare:
            for item in plan['items']:
                if item.get('type') == 'kpi' and item.get('measure') not in ('contract_wage', 'open_roles'):
                    item['compare'], changed = compare, True
        for item in charts:
            own = catalogue.get(item.get('measure'), {}).get('dimensions', [])
            fit = [d for d in dims if d in own]
            if fit and item.get('measure') == 'deduction_by_type' and 'deduction_type' not in fit:
                fit.insert(0, 'deduction_type')           # this measure IS its breakdown
            fit = fit[:2]
            if fit and item['type'] == 'chart':
                item['group_by'], changed = fit, True
                item.pop('chart', None)
            elif fit and item['type'] == 'table':
                item['group_by'], changed = fit, True     # the table follows its chart
            elif len(fit) == 2 and item['type'] == 'pivot':
                item['rows'], item['cols'], changed = [fit[0]], [fit[1]], True
            elif fit and item['type'] == 'pivot' and fit[0] not in (item.get('cols') or []):
                item['rows'], changed = [fit[0]], True
            if chart and item['type'] == 'chart':
                item['chart'], changed = chart, True
        seen, kept, moved = [], [], {}
        for index, item in enumerate(plan['items']):     # two charts made the same: keep one
            mark = repr(sorted(item.items())) if item.get('type') == 'chart' else None
            if mark is not None and mark in seen:
                continue
            if mark is not None:
                seen.append(mark)
            moved[index] = len(kept)
            kept.append(item)
        for item in kept:
            if item.get('type') == 'findings':
                item['about'] = sorted({moved[i] for i in item.get('about', []) if i in moved})
        plan['items'] = [i for i in kept if i.get('type') != 'findings' or i['about']]
        return plan if changed else None

    if not measures:
        return None

    items = []
    for key in measures[:3]:
        spec = catalogue[key]
        dims = find_dimensions(bare, set(spec['dimensions']))
        if key == 'deduction_by_type' and 'deduction_type' not in dims:
            dims.insert(0, 'deduction_type')
        dims = dims[:2]
        kpi = {'type': 'kpi', 'measure': key}
        if compare and key not in ('contract_wage', 'open_roles'):
            kpi['compare'] = compare
        items.append(kpi)
        if not dims:
            dims = [d for d in ('deduction_type', 'leave_type', 'stage', 'department', 'month')
                    if d in spec['dimensions']][:1]
        if 'month' in spec['dimensions'] and 'month' not in dims and len(measures) == 1:
            items.append({'type': 'chart', 'measure': key, 'group_by': ['month'], 'chart': 'line'})
        if dims:
            block = {'type': 'chart', 'measure': key, 'group_by': dims}
            if chart:
                block['chart'] = chart
            items.append(block)
            if pivot and len(dims) == 2:
                items.append({'type': 'pivot', 'measure': key, 'rows': [dims[0]], 'cols': [dims[1]]})
            elif len(measures) == 1:
                items.append({'type': 'table', 'measure': key, 'group_by': dims})
    charts = [n for n, i in enumerate(items) if i['type'] == 'chart']
    if charts:
        items.append({'type': 'findings', 'about': charts[:3]})
    return {'version': 1, 'kind': kind or 'report',
            'period': {'preset': period or 'last_6_months'}, 'filters': {}, 'items': items[:12]}
