"""Pay figures for many payslips at once, added up by the database.

PayAI's chat and its reports read a payslip by the same two rules, kept here
so they cannot drift apart. Everything runs as the asker: `read_group(model
name, domain, groupby, aggregates)` is the caller's own way to `_read_group`.
"""
import re

#: The modules whose reading of a payslip's totals `slip_totals` knows. Another
#: one in the chain means the rule changed: then every payslip is read the slow,
#: always-right way (`pb_pay_totals`) until that module is taught here.
TOTALS_KNOWN = {'pb_pay_totals': {'om_hr_payroll', 'pb_payruns', 'pb_retro'},
                'pb_pay_band': {'om_hr_payroll'}, 'pb_counts_in_totals': {'om_hr_payroll'}}
#: Closer than this to a limit in the rule, two ways of adding may disagree.
NEAR = .001
#: Above this size the cents of a sum depend on the order of adding.
HUGE = 1e11


def _reader(env):
    return lambda model, domain, groupby, aggregates: env[model]._read_group(
        domain, groupby=groupby, aggregates=aggregates)


def _owners(Line, name):
    return {c._module for c in type(Line).__mro__ if name in c.__dict__}


def slip_totals(slips, read_group=None):
    """{slip id: pb_pay_totals()} for many payslips.

    The same rule as `hr.payslip.line.pb_pay_totals` (bands from om_hr_payroll,
    signed deductions from pb_payruns), asked through `_read_group` so the
    asker's own access still decides which lines count. Reading the lines one
    by one took minutes for a few thousand payslips. Payslips with back pay,
    and any database where another module changed the rule, go through
    `pb_pay_totals` itself. `test_bulk_totals_match_one_by_one` holds the two
    together.
    """
    env = slips.env
    read_group = read_group or _reader(env)
    Line = env['hr.payslip.line']
    owners = {name: _owners(Line, name) for name in TOTALS_KNOWN}
    if any(owners[name] - known for name, known in TOTALS_KNOWN.items()):
        return {slip.id: slip.line_ids.pb_pay_totals() for slip in slips}
    slips[:1].line_ids      # may the asker open a payslip's lines at all?
    mine = [('slip_id', 'in', slips.ids)]
    special = env['hr.payslip']
    if 'pb_backpay' in Line._fields:
        special = special.union(*(slip for slip, in read_group(
            'hr.payslip.line', mine + [('pb_backpay', '=', True)], ['slip_id'], [])))
    result = {slip.id: slip.line_ids.pb_pay_totals() for slip in special}
    has_role = 'pay_role' in Line._fields
    keys = ['slip_id', 'category_id'] + (['pay_role'] if has_role else []) + (
        ['component_detail'] if 'component_detail' in Line._fields else [])
    # Lines no total counts stay in the database: working figures, and parts
    # of another total (net pay is always counted).
    counted = []
    if has_role:
        counted += [('pay_role', 'not in', ['info', 'mixed'])]
    if 'component_detail' in Line._fields:
        counted += ['|', '|', ('component_detail', '!=', True), ('category_id.code', '=ilike', 'NET'),
                    ('pay_role', '=', 'net') if has_role else (0, '=', 1)]
    bands, signed, by_role, huge = {}, {}, {}, set()
    codes = {}
    for below in (False, True):
        sign = [('total', '<', 0)] if below else ['|', ('total', '>=', 0), ('total', '=', False)]
        for slip, category, *rest, amount in read_group(
                'hr.payslip.line', mine + counted + sign, keys, ['total:sum']):
            slip_id = slip.id
            if slip_id in result:
                continue
            if category.id not in codes:
                codes[category.id] = (category.code or '').upper()
            code = codes[category.id]
            role = rest.pop(0) if has_role else False
            band = (Line._PB_BAND_BY_ROLE.get(role, False) if role
                    else Line._PB_BAND_BY_CATEGORY.get(code, False))
            if not band or (rest and rest[0] and band != 'NET' and code != 'NET'):
                continue
            amount = amount or 0.0
            if abs(amount) > HUGE:
                huge.add(slip_id)
            if band == 'DED':
                signed[slip_id] = signed.get(slip_id, 0.0) + amount
                by_role[slip_id] = by_role.get(slip_id, True) and role == 'deduction'
            if band in ('DED', 'ERCOST'):
                amount = abs(amount)
            mine_bands = bands.setdefault(slip_id, {})
            mine_bands[band] = mine_bands.get(band, 0.0) + amount
    uses_signed = None
    if 'pb_payruns' in owners['pb_pay_totals']:
        # The module is there: its rule is in the chain. PayAI does not need it.
        from odoo.addons.pb_payruns.models.payslip_money import uses_signed_deductions as uses_signed
    for slip, slip_id in zip(slips, slips.ids):
        if slip_id in result:
            continue
        got = bands.get(slip_id, {})
        totals = dict(gross=got.get('GROSS') or (got.get('BASIC', 0.0) + got.get('ALW', 0.0)),
                      deductions=got.get('DED', 0.0), net=got.get('NET', 0.0),
                      employer_cost=got.get('ERCOST', 0.0))
        # The rule asks "is the gross zero?" and "within one cent?". Adding in
        # another order moves a sum by less than a thousandth; where that
        # could change the answer, the payslip is read one line at a time.
        off = signed.get(slip_id, 0.0)
        if slip_id in huge or ('GROSS' in got and abs(got['GROSS']) < NEAR and len(got) > 1) or any(
                abs(abs(gap) - .01) < NEAR for gap in (
                    totals['gross'] - off - totals['net'], off - totals['deductions'])):
            result[slip_id] = slip.line_ids.pb_pay_totals()
            continue
        if uses_signed and uses_signed(
                totals['gross'], totals['net'], off, totals['deductions'],
                by_role.get(slip_id, False), bool({'GROSS', 'BASIC', 'ALW'} & set(got)), 'NET' in got):
            totals['deductions'] = off
        result[slip_id] = totals
    return result


_OVERTIME_CATEGORIES = ('OT', 'OVERTIME')
#: "OTHER" only starts with the same letters; "OTHOL" is overtime on a holiday,
#: "OTHOURSAMT" the amount for overtime hours.
_OVERTIME_CODE = re.compile(r'^OT(?!H)|^OTH(?:OL|OUR|RS?(?![A-Z]))|OVERTIME|OTPAY')
#: Hours, not money, unless the code says it is the amount for them.
_HOURS = re.compile(r'HOUR|HRS|HR(?![A-Z])')
_MONEY = re.compile(r'AMT|AMOUNT|PAY')
#: The taxable or tax-free share of overtime is a working figure.
_BASIS = re.compile(r'TAX|EXEMP')


def pays_overtime(category, *codes):
    """Is a line of this category and these codes (its own, its rule's) overtime pay?"""
    codes = [(code or '').upper() for code in codes]
    if any(_HOURS.search(code) and not _MONEY.search(code) or _BASIS.search(code) for code in codes):
        return False
    return (category or '').upper() in _OVERTIME_CATEGORIES or any(map(_OVERTIME_CODE.search, codes))


def overtime_domain(Line):
    """The payslip lines that may pay overtime; `pays_overtime` has the last word.

    An allowance is not overtime. A line the scheme calls `info` is a working
    figure: a mid-month advance shows the month's overtime that the
    end-of-month payslip pays.
    """
    domain = ['|'] * 6 + [('category_id.code', 'in', list(_OVERTIME_CATEGORIES))] + [
        (field, operator, value) for field in ('code', 'salary_rule_id.code')
        for operator, value in (('=ilike', 'OT%'), ('ilike', 'OVERTIME'), ('ilike', 'OTPAY'))]
    if 'pay_role' in Line._fields:
        domain = ['&', '|', ('pay_role', '=', False), ('pay_role', '=', 'earning')] + domain
    return domain


def _once(lines):
    """Overtime lines of one payslip, added without counting a total and its
    parts twice. `lines` is [(amount, is a part of some other total, is called
    a total)]. Being a part says nothing alone: most schemes show every
    overtime item as a part of gross pay. A total is known by its name, or by
    standing on its own with exactly what the parts add up to. Three parts of
    gross where one happens to equal the other two are three payments."""
    called = [amount for amount, _part, total in lines if total]
    if called:
        # A total of totals holds the others; totals of different kinds add up.
        biggest = max(called, key=abs)
        whole = sum(called)
        return biggest if len(called) > 1 and abs(whole - 2 * biggest) < .01 else whole
    whole = sum(amount for amount, _part, _total in lines)
    parts = [amount for amount, part, _total in lines if part]
    if parts and any(not part and abs(sum(parts) - amount) < .01 for amount, part, _total in lines):
        return whole - sum(parts)
    return whole


def overtime_by_slip(Line, domain, read_group=None):
    """{payslip: overtime pay} for the payslips with any, in `domain` of lines."""
    read_group = read_group or _reader(Line.env)
    detail = ['component_detail'] if 'component_detail' in Line._fields else []
    found = {}
    for slip, rule, category, code, *part, amount in read_group(
            'hr.payslip.line', overtime_domain(Line) + [('total', '!=', 0)] + list(domain),
            ['slip_id', 'salary_rule_id', 'category_id', 'code'] + detail, ['total:sum']):
        if pays_overtime(category.code, code, rule.code):
            found.setdefault(slip, []).append(
                (amount or 0.0, bool(part and part[0]), 'TOTAL' in (rule.code or '').upper()))
    return {slip: _once(lines) for slip, lines in found.items()}
