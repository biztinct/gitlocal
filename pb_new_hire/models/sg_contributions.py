"""CPF Board private-sector tables effective January 2026 and January 2027.

Offer estimates use a steady full year at the quoted month's rates. Actual
payroll takes the approved amounts for the pay period, including any true-up.
"""
from datetime import date
from decimal import Decimal, ROUND_HALF_UP

FULL = {
    2026: [(17, 20), (16, 18), (12.5, 12.5), (9, 7.5), (7.5, 5)],
    2027: [(17, 20), (16.5, 19), (13, 13), (9, 7.5), (7.5, 5)],
}
GRADUATED = {
    1: [(4, 5), (4, 5), (3.5, 5), (3.5, 5), (3.5, 5)],
    2: [(9, 15), (6, 12.5), (3.5, 7.5), (3.5, 5), (3.5, 5)],
}
FUNDS = {
    'cdac': [(2000,.5),(3500,1),(5000,1.5),(7500,2),(float('inf'),3)],
    'ecf': [(1000,2),(1500,4),(2500,6),(4000,9),(7000,12),(10000,16),(float('inf'),20)],
    'mbmf': [(1000,3),(2000,4.5),(3000,6.5),(4000,15),(6000,19.5),(8000,22),(10000,24),(float('inf'),26)],
    'sinda': [(1000,1),(1500,3),(2500,5),(4500,7),(7500,9),(10000,12),(15000,18),(float('inf'),30)],
}
STATUSES = [('citizen', 'Singapore citizen'), ('pr', 'Permanent resident'),
            ('ep', 'Employment Pass'), ('sp', 'S Pass'), ('wp', 'Work Permit'),
            ('ltvp', 'Long-Term Visit Pass with permission to work')]
EE, FUND, ER = 'SGEMPCPFSGD', 'SGEMPSELFSGD', 'SGERCPFSGD'


def month_number(day):
    return day.year * 12 + day.month


def parse_day(value, message):
    try:
        return date.fromisoformat(str(value))
    except ValueError:
        raise ValueError(message) from None


def rates(profile, day):
    status = profile.get('status')
    if status not in dict(STATUSES):
        raise ValueError('Choose the employee’s citizenship or work pass.')
    if day.year not in FULL:
        raise ValueError('Payroll needs to review the CPF rates for this year.')
    if status in ('ep', 'sp', 'wp', 'ltvp'):
        return 0, 0
    born = parse_day(profile.get('birthday'), 'Enter the date of birth to calculate CPF.')
    if born >= day:
        raise ValueError('Check the date of birth.')
    months = month_number(day) - month_number(born)
    band = sum(months > years * 12 for years in (55, 60, 65, 70))
    er, ee = FULL[day.year][band]
    if status == 'pr':
        since = parse_day(profile.get('pr_date'), 'Enter the date permanent residency started.')
        if since > day or (since.day != 1 and since.replace(day=1) == day.replace(day=1)):
            raise ValueError('Payroll must review the wages earned after the PR conversion date for this month.')
        elapsed = month_number(day) - month_number(since)
        year = 1 + (elapsed > 12) + (elapsed > 24)
        plan = profile.get('pr_plan') or 'graduated'
        if plan not in ('graduated', 'full_er', 'full'):
            raise ValueError('Choose the approved PR contribution rates.')
        if year < 3 and plan != 'full':
            graduated_er, ee = GRADUATED[year][band]
            if plan == 'graduated':
                er = graduated_er
    return er, ee


def contributions(profile, day, ordinary, additional=0, aw_room=0):
    er, ee = rates(profile, day)
    ow, aw = (Decimal(str(n)) for n in (ordinary, additional))
    wages = ow + aw
    liable = min(ow, 8000) + min(aw, max(0, aw_room))
    employee = Decimal(str(ee)) / 100
    employer = Decimal(str(er)) / 100
    personal = employee * liable if wages > 750 else employee * 3 * max(0, wages - 500)
    combined = personal + employer * liable if wages > 50 else Decimal(0)
    total = int(combined.quantize(Decimal(1), rounding=ROUND_HALF_UP))
    fund = profile.get('fund')
    if fund not in {*FUNDS, 'none'}:
        raise ValueError('Choose the declared self-help fund, or select None if confirmed.')
    if profile.get('status') in ('ep', 'sp', 'wp', 'ltvp') and fund in ('cdac', 'ecf'):
        raise ValueError('Check the declared fund. CDAC and ECF cover citizens and permanent residents.')
    if profile.get('status') in ('sp','wp','ltvp') and fund == 'sinda':
        raise ValueError('Check the declared fund. SINDA covers citizens, PRs and Employment Pass holders.')
    deduction = next((v for cap, v in FUNDS.get(fund, []) if wages <= cap), 0) if wages > 0 else 0
    if profile.get('fund_override') not in ('', None):
        deduction = float(profile['fund_override'])
        if not 0 <= deduction < float('inf'):
            raise ValueError('Enter a valid approved monthly fund amount.')
    return {EE: int(personal), ER: total - int(personal), FUND: deduction}
