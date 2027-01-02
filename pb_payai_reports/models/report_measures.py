"""Read only through the report access model, using the asker's environment."""
from datetime import datetime, time, timedelta, timezone
from decimal import Decimal
from zoneinfo import ZoneInfo

from odoo import models
from odoo.exceptions import AccessError, UserError

from odoo.addons.pb_payruns.models.payslip_money import uses_signed_deductions

from .report_access import ReportAccessRefused
from ..reports.catalogue import MEASURES
from ..reports.periods import bounds, buckets

MAX_SLIPS = 20_000
BATCH = 250


#: The modules whose reading of a payslip's totals `_slip_totals` knows. Another
#: one in the chain means the rule changed: then every payslip is read the slow,
#: always-right way (`pb_pay_totals`) until that module is taught here.
TOTALS_KNOWN = {'pb_pay_totals': {'om_hr_payroll', 'pb_payruns', 'pb_retro'},
                'pb_pay_band': {'om_hr_payroll'}, 'pb_counts_in_totals': {'om_hr_payroll'}}


#: Groupings that depend on the person alone, whatever the payslip.
PERSON_KEYS = ('department', 'job', 'employee', 'employment_type', 'gender')


class Budget(dict):
    """One report's payslips: {slip id: totals or None}, and in `facts` what was
    already read about them. Every table, chart and comparison of the report asks
    about the same payslips, for the same asker; each is read once."""

    def __init__(self):
        super().__init__()
        self.facts = {}


#: Closer than this to a limit in the rule, two ways of adding may disagree.
NEAR = .001
#: Above this size the cents of a sum depend on the order of adding.
HUGE = 1e11


def _between(field, start, end):
    return [(field, '>=', start), (field, '<=', end)]


def _matches(filters, scheme, country):
    # Compare only attributes of already authorised records. Never resolve a
    # scheme id supplied by the caller into a record.
    return ((not filters.get('scheme') or (scheme and scheme['id'] in filters['scheme']))
            and (not filters.get('country') or (country and country[0] in filters['country'])))


class ReportMeasures(models.AbstractModel):
    _name = 'pb.payai.report.measures'
    _description = 'PayAI report figures'
    _inherit = 'pb.payai.report.access'

    def _rows(self, measure, group_by, period, clean_filters, *, budget=None, detail=False):
        self._rk_not_super()
        spec = MEASURES[measure]
        self.rk_check_person_grouping(spec['is_pay'], group_by)
        # Some sites grant every employee read access to their OWN payslip.
        # That is not permission to use payroll reporting.
        if spec['is_pay'] and not (self.rk_may_name_people() or any(self.env.user.has_group(role) for role in (
                'pb_hr_payroll_base.group_payroll_base_officer', 'om_hr_payroll.group_hr_payroll_user'))):
            raise AccessError(self.env._('Your role cannot see pay reports.'))
        if spec['is_pay'] and detail:
            self.rk_check_person_grouping(True, ['employee'])
        # The basic and assigned-team roles can read only part of the workforce.
        # Require the group that grants full read access on the underlying model.
        if measure == 'leave_days' and not self.env.user.has_group('hr_holidays.group_hr_holidays_user'):
            raise ReportAccessRefused(self.env._('I can only show company-wide leave to HR or payroll roles.'))
        if measure == 'attendance_hours' and not self.env.user.has_group('hr_attendance.group_hr_attendance_user'):
            raise ReportAccessRefused(self.env._('I can only show company-wide attendance to attendance officers.'))
        domain = self.rk_filter_domain(spec['model'], clean_filters)
        providers = {
            'headcount': self._measure_headcount,
            'joiners': self._measure_joiners,
            'leavers': self._measure_leavers,
            'payroll_gross': self._measure_payroll_gross,
            'payroll_net': self._measure_payroll_net,
            'payroll_deductions': self._measure_payroll_deductions,
            'payroll_employer_cost': self._measure_payroll_employer_cost,
            'payroll_total_cost': self._measure_payroll_total_cost,
            'payslip_count': self._measure_payslip_count,
            'average_gross': self._measure_average_gross,
            'overtime_pay': self._measure_overtime_pay,
            'overtime_hours': self._measure_overtime_hours,
            'deduction_by_type': self._measure_deduction_by_type,
            'contract_wage': self._measure_contract_wage,
            'leave_days': self._measure_leave_days,
            'attendance_hours': self._measure_attendance_hours,
            'open_roles': self._measure_open_roles,
            'applicants': self._measure_applicants,
        }
        return providers[measure](
            group_by, period, clean_filters, domain, detail, Budget() if budget is None else budget)

    def _company_country(self, company, scheme):
        if scheme and scheme['country_code']:
            return scheme['country_code'], scheme['country']
        return self._country(company.country_id)

    def _country(self, country):
        return country.code or '', country.name or self.env._('Unassigned')

    def _facts(self, linked):
        """Resolve only schemes supplied by authorised slips or employees."""
        if not linked:
            return {}
        records = self.env['hr.formula.config'].union(*linked.values())
        facts = self.rk_scheme_facts(records)
        return {key: facts[record.id] for key, record in linked.items()}

    def _schemes(self, employees):
        return self._facts(self.env['payroll.data.query']._sc_schemes_for(employees))

    def _slip_facts(self, slips):
        query = self.env['payroll.data.query']
        return self._facts({s.id: linked for s in slips if (linked := query._sc_slip_scheme(s))})

    def _member(self, row, key, record):
        missing = self.env._('Unassigned')
        row[key] = (record.id or 0, record.name or missing)
        if key in ('department', 'job', 'employee') and record:
            parent = record.department_id if key == 'employee' else record.company_id
            row.setdefault('_context', {})[key] = parent.name or missing

    def _observation(self, groups, employee, company, day, *, value=1, scheme=None, country=None,
                     paid=False, record=None, detail=False, **extra):
        row = dict(value=value)
        missing = self.env._('Unassigned')
        if paid:
            if scheme and scheme['currency']:
                row.update(currency=scheme['currency'], decimals=scheme['decimals'])
            else:
                currency = company.currency_id
                row.update(currency=currency.name, decimals=currency.decimal_places)
        for key in groups:
            if key == 'month':
                row[key] = day.strftime('%Y-%m')
            elif key == 'company':
                self._member(row, key, company)
            elif key in ('department', 'job'):
                self._member(row, key, employee[key + '_id'])
            elif key == 'scheme':
                row[key] = (scheme['id'], scheme['name'] or missing) if scheme else (0, missing)
            elif key == 'country':
                row[key] = country or ('', missing)
            elif key == 'employee':
                self._member(row, key, employee)
            elif key in ('employment_type', 'gender'):
                field = 'employee_type' if key == 'employment_type' else (
                    'sex' if 'sex' in employee._fields else 'gender')
                choices = dict(employee._fields[field]._description_selection(self.env))
                row[key] = (employee[field] or '', choices.get(employee[field]) or missing)
            else:
                row[key] = extra[key]
        if detail:
            self._member(row, 'employee', employee)
            row['date'] = day.isoformat() if day else ''
            if record:
                row['record'] = record.display_name
        return row

    def _employee_rows(self, event, groups, period, filters, domain, detail, budget):
        start, end = bounds(period)
        reader = self.with_context(active_test=False)
        employee = self.env['hr.employee']
        joined = 'first_contract_date' if 'first_contract_date' in employee._fields else 'contract_date_start'
        if event == 'headcount':
            cutoff = self._utc(end + timedelta(days=1))
            domain += ['|', (joined, '<=', end),
                       '&', (joined, '=', False), ('create_date', '<', cutoff),
                       '|', ('departure_date', '>', end),
                       '&', ('departure_date', '=', False),
                       '|', ('active', '=', True), ('write_date', '>=', cutoff)]
        else:
            domain += _between(joined if event == 'joiners' else 'departure_date', start, end)
        needs_scheme = 'scheme' in groups or filters.get('scheme')
        if not detail and not needs_scheme and not filters.get('country'):
            if not groups:
                count = reader.rk_count('hr.employee', domain)
                if count:
                    yield dict(value=count, count=count)
                return
            # Only group columns that are actually stored on this installation.
            fields = [g + '_id' for g in groups]
            if (set(groups) <= {'department', 'job', 'company'}
                    and all(employee._fields[f].store for f in fields)):
                for result in reader.rk_read_group('hr.employee', domain, fields, ['__count']):
                    row = dict(value=result[-1], count=result[-1])
                    for key, record in zip(groups, result):
                        self._member(row, key, record)
                    yield row
                return
        employees = reader.rk_search('hr.employee', domain)
        schemes = self._schemes(employees) if needs_scheme else {}
        for person in employees:
            scheme = schemes.get(person.id)
            country = None
            if 'country' in groups or filters.get('country'):
                country = self._country(person.address_id.country_id or person.company_id.country_id)
            if not _matches(filters, scheme, country):
                continue
            day = end if event == 'headcount' else person[joined if event == 'joiners' else 'departure_date']
            yield self._observation(groups, person, person.company_id, day, scheme=scheme,
                                    country=country, detail=detail)

    def _measure_headcount(self, *args):
        return self._employee_rows('headcount', *args)

    def _measure_joiners(self, *args):
        return self._employee_rows('joiners', *args)

    def _measure_leavers(self, *args):
        return self._employee_rows('leavers', *args)

    def _slip_batches(self, period, filters, budget):
        domain = self.rk_filter_domain('hr.payslip', filters) + [('state', 'in', ['done', 'paid'])]
        for start, end in buckets(period):
            slips = self.rk_search('hr.payslip', domain + _between('date_from', start, end),
                                   order='id', limit=MAX_SLIPS + 1)
            for slip_id in slips.ids:
                budget.setdefault(slip_id, None)
                if len(budget) > MAX_SLIPS:
                    raise UserError(self.env._('Please choose a shorter period or one company.'))
            for pos in range(0, len(slips), BATCH):
                yield slips[pos:pos + BATCH]

    def _slip_totals(self, slips):
        """{slip id: pb_pay_totals()} for many payslips, added up by the database.

        The same rule as `hr.payslip.line.pb_pay_totals` (bands from om_hr_payroll,
        signed deductions from pb_payruns), asked through `_read_group` so the
        asker's own access still decides which lines count. Reading the lines one
        by one took minutes for a few thousand payslips. Payslips with back pay,
        and any database where another module changed the rule, go through
        `pb_pay_totals` itself. `test_bulk_totals_match_one_by_one` holds the two
        together.
        """
        Line = self.env['hr.payslip.line']
        owners = {name: {c._module for c in type(Line).__mro__ if name in c.__dict__}
                  for name in TOTALS_KNOWN}
        if any(owners[name] - known for name, known in TOTALS_KNOWN.items()):
            return {slip.id: slip.line_ids.pb_pay_totals() for slip in slips}
        slips[:1].line_ids      # may the asker open a payslip's lines at all?
        mine = [('slip_id', 'in', slips.ids)]
        special = self.env['hr.payslip']
        if 'pb_backpay' in Line._fields:
            special = special.union(*(slip for slip, in self.rk_read_group(
                'hr.payslip.line', mine + [('pb_backpay', '=', True)], ['slip_id'], [])))
        result = {slip.id: slip.line_ids.pb_pay_totals() for slip in special}
        has_role = 'pay_role' in Line._fields
        keys = ['slip_id', 'category_id'] + (['pay_role'] if has_role else []) + (
            ['component_detail'] if 'component_detail' in Line._fields else [])
        bands, signed, by_role, huge = {}, {}, {}, set()
        codes = {}
        for below in (False, True):
            sign = [('total', '<', 0)] if below else ['|', ('total', '>=', 0), ('total', '=', False)]
            for slip, category, *rest, amount in self.rk_read_group(
                    'hr.payslip.line', mine + sign, keys, ['total:sum']):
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
        signed_rule = 'pb_payruns' in owners['pb_pay_totals']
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
            if signed_rule and uses_signed_deductions(
                    totals['gross'], totals['net'], off, totals['deductions'],
                    by_role.get(slip_id, False), bool({'GROSS', 'BASIC', 'ALW'} & set(got)), 'NET' in got):
                totals['deductions'] = off
            result[slip_id] = totals
        return result

    def _pay_rows(self, kind, groups, period, filters, domain, detail, budget):
        for slips in self._slip_batches(period, filters, budget):
            facts = budget.facts
            unread = slips.filtered(lambda s: s.id not in facts)
            schemes = self._slip_facts(unread)
            for slip in unread:
                person = slip.employee_id
                facts[slip.id] = (schemes.get(slip.id), slip.company_id or person.company_id,
                                  person, slip.date_from)
            if kind not in ('count', 'hours'):
                budget.update(self._slip_totals(slips.filtered(lambda s: budget[s.id] is None)))
            for slip, slip_id in zip(slips, slips.ids):
                scheme, company, person, day = facts[slip_id]
                country = self._company_country(company, scheme) if (
                    'country' in groups or filters.get('country')) else None
                if not _matches(filters, scheme, country):
                    continue
                if kind == 'count':
                    value = 1
                elif kind == 'hours':
                    value = sum(line.number_of_hours for line in slip.worked_days_line_ids
                                if (line.code or '').upper().startswith('OT') or (line.code or '').upper() == 'OVERTIME')
                else:
                    totals = budget[slip_id]
                    value = (Decimal(str(totals['gross'])) + Decimal(str(totals['employer_cost']))
                             if kind == 'total_cost' else totals[kind])
                known = dict(scheme=scheme, country=country, paid=kind != 'hours')
                if detail:
                    yield self._observation(groups, person, company, day, value=value,
                                            record=slip, detail=True, **known)
                    continue
                row = {}
                # The currency, then one column per grouping: each read once.
                for key in (None, *groups):
                    place = (key, known['paid'], slip_id)
                    if key in PERSON_KEYS:
                        place = (key, person.id)
                    part = facts.get(place)
                    if part is None:
                        part = facts[place] = self._observation(
                            [key] if key else [], person, company, day, **known)
                    if '_context' in part:
                        row.setdefault('_context', {}).update(part['_context'])
                    row.update((k, v) for k, v in part.items()
                               if k == key or (not key and k != 'value'))
                row['value'] = value
                yield row

    def _measure_payroll_gross(self, *args):
        return self._pay_rows('gross', *args)

    def _measure_payroll_net(self, *args):
        return self._pay_rows('net', *args)

    def _measure_payroll_deductions(self, *args):
        return self._pay_rows('deductions', *args)

    def _measure_payroll_employer_cost(self, *args):
        return self._pay_rows('employer_cost', *args)

    def _measure_payroll_total_cost(self, *args):
        return self._pay_rows('total_cost', *args)

    def _measure_payslip_count(self, *args):
        return self._pay_rows('count', *args)

    def _measure_average_gross(self, *args):
        return self._pay_rows('gross', *args)

    def _measure_overtime_hours(self, *args):
        return self._pay_rows('hours', *args)

    def _line_rows(self, deductions, groups, period, filters, domain, detail, budget):
        domain += (self.env['hr.payslip.line'].pb_band_domain('deductions') if deductions
                   else ['|', '|', ('category_id.code', 'in', ['OT', 'OVERTIME']),
                         ('code', '=ilike', 'OT%'), ('salary_rule_id.code', '=ilike', 'OT%')])
        for slips in self._slip_batches(period, filters, budget):
            schemes = self._slip_facts(slips)
            lines = self.rk_search('hr.payslip.line', domain + [('slip_id', 'in', slips.ids)])
            for line in lines:
                if not line.pb_counts_in_totals():
                    continue
                slip = line.slip_id
                scheme = schemes.get(slip.id)
                company = slip.company_id or slip.employee_id.company_id
                country = self._company_country(company, scheme) if filters.get('country') else None
                if not _matches(filters, scheme, country):
                    continue
                name = (line.salary_rule_id.name or line.name or self.env._('Other')
                        if 'deduction_type' in groups else None)
                yield self._observation(groups, slip.employee_id, company, slip.date_from,
                                        value=abs(line.total) if deductions else line.total, scheme=scheme,
                                        deduction_type=(line.salary_rule_id.id or 0, name), paid=True, record=slip, detail=detail)

    def _measure_overtime_pay(self, *args):
        return self._line_rows(False, *args)

    def _measure_deduction_by_type(self, *args):
        return self._line_rows(True, *args)

    def _measure_contract_wage(self, groups, period, filters, domain, detail, budget):
        contracts = self.rk_search('hr.contract', domain + [('state', '=', 'open')])
        schemes = self._schemes(contracts.mapped('employee_id'))
        for contract in contracts:
            person = contract.employee_id
            scheme = schemes.get(person.id)
            country = self._company_country(contract.company_id, scheme) if filters.get('country') else None
            if _matches(filters, scheme, country):
                yield self._observation(groups, person, contract.company_id, contract.date_start,
                                        value=contract.wage, scheme=scheme, paid=True,
                                        record=contract, detail=detail)

    def _employee_filter(self, records, filters):
        if not (filters.get('scheme') or filters.get('country')):
            return records
        employees = records.mapped('employee_id')
        schemes = self._schemes(employees) if filters.get('scheme') else {}
        return (r for r in records if _matches(
            filters, schemes.get(r.employee_id.id),
            self._country(r.employee_id.address_id.country_id or r.employee_id.company_id.country_id)
            if filters.get('country') else None))

    def _leave_parts(self, leave, start, end, monthly):
        first, last = leave.request_date_from, leave.request_date_to
        if start <= first <= last <= end and (not monthly or first.replace(day=1) == last.replace(day=1)):
            yield first, leave.number_of_days
            return
        # Split only spanning requests, using the same calendar and holiday
        # exclusions as the leave duration calculation.
        employee = leave.employee_id
        calendar = leave.resource_calendar_id
        work = employee.with_context(
            compute_leaves=not leave.holiday_status_id.include_public_holidays_in_duration
        )._list_work_time_per_day(
            leave.date_from, leave.date_to, calendar=calendar,
            domain=[('time_type', '=', 'leave'), ('company_id', 'in', [employee.company_id.id]),
                    '|', ('holiday_id', '=', False), ('holiday_id', '!=', leave.id)])
        days = [day for day, hours in work.get(employee.id, []) if hours and first <= day <= last]
        if not days:
            days = [first + timedelta(days=i) for i in range((last - first).days + 1)]
        for day in days:
            if start <= day <= end:
                yield day, leave.number_of_days / len(days)

    def _measure_leave_days(self, groups, period, filters, domain, detail, budget):
        start, end = bounds(period)
        leaves = self.rk_search('hr.leave', domain + [('state', '=', 'validate'),
                                ('request_date_from', '<=', end), ('request_date_to', '>=', start)])
        for leave in self._employee_filter(leaves, filters):
            for day, value in self._leave_parts(leave, start, end, 'month' in groups):
                yield self._observation(groups, leave.employee_id, leave.company_id, day, value=value,
                                        leave_type=(leave.holiday_status_id.id, leave.holiday_status_id.name),
                                        detail=detail)

    def _utc(self, day):
        tz = ZoneInfo(self.env.user.tz or 'UTC')
        return datetime.combine(day, time.min, tz).astimezone(timezone.utc).replace(tzinfo=None)

    def _measure_attendance_hours(self, groups, period, filters, domain, detail, budget):
        for start, end in buckets(period):
            lo, hi = self._utc(start), self._utc(end + timedelta(days=1))
            overlaps = domain + [('check_in', '<', hi), ('check_out', '>', lo)]
            if not detail and 'department' not in groups and not (filters.get('scheme') or filters.get('country')):
                # Sum complete shifts in the database. Only boundary shifts
                # need the calendar's lunch and partial-day calculation.
                whole = domain + [('check_in', '>=', lo), ('check_out', '<=', hi),
                                  ('check_out', '!=', False)]
                for value, count in self.rk_read_group('hr.attendance', whole, [], ['worked_hours:sum', '__count']):
                    if count:
                        yield dict(value=value or 0, count=count, month=start.strftime('%Y-%m'))
                overlaps += ['|', ('check_in', '<', lo), ('check_out', '>', hi)]
            records = self.rk_search('hr.attendance', overlaps)
            for entry in self._employee_filter(records, filters):
                hours = (entry.worked_hours if lo <= entry.check_in and entry.check_out <= hi
                         else entry._get_worked_hours_in_range(lo, hi))
                day = max(entry.check_in, lo).replace(tzinfo=timezone.utc).astimezone(
                    ZoneInfo(self.env.user.tz or 'UTC')).date()
                yield self._observation(groups, entry.employee_id, entry.employee_id.company_id,
                                        day, value=hours, detail=detail)

    def _recruitment(self, model, groups, period, filters, domain, detail, budget):
        if filters.get('scheme'):
            raise ReportAccessRefused(self.env._('Remove the pay scheme filter to see hiring figures.'))
        if filters.get('country'):
            domain.append(('company_id.country_id.code', 'in', filters['country']))
        if model == 'hr.applicant':
            self = self.with_context(active_test=False)
            start, end = bounds(period)
            domain += [('create_date', '>=', self._utc(start)),
                       ('create_date', '<', self._utc(end + timedelta(days=1)))]
            aggregate = '__count'
        else:
            domain.append(('no_of_recruitment', '>', 0))
            aggregate = 'no_of_recruitment:sum'
        fields = [g + '_id' for g in groups]
        if detail:
            for record in self.rk_search(model, domain, order='id', limit=201):
                labels = {}
                for g in groups:
                    self._member(labels, g, record[g + '_id'])
                yield dict(labels, record=record.display_name,
                           value=1 if model == 'hr.applicant' else record.no_of_recruitment)
            return
        for result in self.rk_read_group(model, domain, fields, [aggregate, '__count']
                                         if aggregate != '__count' else ['__count']):
            if result[-1]:
                labels = {}
                for g, rec in zip(groups, result):
                    self._member(labels, g, rec)
                yield dict(labels, value=result[len(groups)], count=result[-1])

    def _measure_open_roles(self, *args):
        return self._recruitment('hr.job', *args)

    def _measure_applicants(self, *args):
        return self._recruitment('hr.applicant', *args)
