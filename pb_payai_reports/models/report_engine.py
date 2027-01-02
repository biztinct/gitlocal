"""The only boundary between an untrusted plan and a finished report."""
from datetime import timezone
from itertools import islice
import re

from odoo import api, fields, models
from odoo.tools.misc import format_date

from .report_access import REACH_PATHS, ReportAccessRefused
from .report_measures import Budget
from ..reports.assemble import aggregate, assemble, detail_page
from ..reports.catalogue import MEASURES, describe
from ..reports.periods import local_time, period_of
from ..reports.plan import COMPARISONS, PlanError, grouping, validate_plan


class ReportEngine(models.AbstractModel):
    _name = 'pb.payai.report.engine'
    _description = 'PayAI reports'
    _inherit = 'pb.payai.report.access'

    def _labels(self):
        return {
            'headcount': self.env._('Headcount'),
            'joiners': self.env._('People who joined'),
            'leavers': self.env._('People who left'),
            'payroll_gross': self.env._('Gross pay'),
            'payroll_net': self.env._('Net pay'),
            'payroll_deductions': self.env._('Deductions'),
            'payroll_employer_cost': self.env._('Employer contributions'),
            'payroll_total_cost': self.env._('Total payroll cost'),
            'payslip_count': self.env._('Payslips'),
            'average_gross': self.env._('Average gross pay'),
            'overtime_pay': self.env._('Overtime pay'),
            'overtime_hours': self.env._('Overtime hours'),
            'deduction_by_type': self.env._('Deductions by type'),
            'contract_wage': self.env._('Current contract pay'),
            'leave_days': self.env._('Approved leave days'),
            'attendance_hours': self.env._('Hours worked'),
            'open_roles': self.env._('Open positions'),
            'applicants': self.env._('Applicants'),
            'company': self.env._('Company'),
            'department': self.env._('Department'),
            'job': self.env._('Job title'),
            'country': self.env._('Country'),
            'employment_type': self.env._('Employment type'),
            'gender': self.env._('Gender'),
            'scheme': self.env._('Pay scheme'),
            'month': self.env._('Month'),
            'employee': self.env._('Employee'),
            'deduction_type': self.env._('Deduction type'),
            'leave_type': self.env._('Leave type'),
            'stage': self.env._('Stage'),
            'overtime_pay_help': self.env._('Pay for extra hours.'),
        }

    @api.private
    @api.model
    def catalogue_for_asker(self):
        self._rk_not_super()
        available = describe()
        labels = self._labels()
        for key, spec in list(available.items()):
            model = spec['model']
            if model not in self.env or model not in REACH_PATHS or (
                    key == 'open_roles' and 'hr.applicant' not in self.env):
                del available[key]
                continue
            spec['label'] = labels[key]
            if spec['help']:
                spec['help'] = labels[key + '_help']
            dims = spec['dimensions']
            if 'gender' in dims and not {'sex', 'gender'}.intersection(self.env[model]._fields):
                dims.remove('gender')
            if 'stage' in dims and 'stage_id' not in self.env[model]._fields:
                dims.remove('stage')
        return available

    def _clean(self, filters):
        clean, dropped = self.rk_guard(lambda: self.rk_filters(filters), self.env._('these filters'))
        # These two are predicates on authorised rows only. Do not look up
        # scheme records or convert an unknown country into a broader query.
        for key in ('scheme', 'country'):
            if key in filters:
                clean[key] = filters[key]
        notes = []
        if 'company' in dropped:
            removed = set(filters['company']) - set(clean['company'])
            unticked = set(self.env.user.company_ids.ids) - set(self.env.companies.ids)
            if removed & unticked:
                notes.append(self.env._('I left out a company that is not selected at the top of the screen.'))
            if removed - unticked:
                notes.append(self.env._('I left out a company you cannot open.'))
        if 'department' in dropped:
            notes.append(self.env._('I left out a department you cannot open.'))
        return clean, notes

    def _brand(self):
        company = self.env.company
        brand = {'name': company.name}
        logo = company.with_context(bin_size=False).logo
        if logo and len(logo) <= 1398104:
            logo = logo.decode('ascii') if isinstance(logo, bytes) else logo
            if logo.startswith(('iVBOR', '/9j/')):
                brand['logo_png_b64'] = logo
        primary = company.primary_color if 'primary_color' in company._fields else None
        if primary and re.fullmatch('#[0-9a-fA-F]{6}', primary):
            brand['primary'] = primary
        return brand

    @api.private
    @api.model
    def build(self, plan):
        self._rk_not_super()
        catalogue = self.catalogue_for_asker()
        asker = self.with_context(tz=self.env.user.tz or 'UTC')
        now = fields.Datetime.now()
        local = fields.Datetime.context_timestamp(asker, now)
        today = local.date()
        plan = validate_plan(plan, catalogue, today, self.env._)
        clean, notes = self._clean(plan['filters'])
        plan['filters'] = clean
        notes.extend(plan['notes'])
        results, budget = {}, Budget()
        provider = self.env['pb.payai.report.measures']

        def read(measure, groups, period):
            # Consume lazy providers inside the guard, including label reads.
            return self.rk_guard(lambda: aggregate(
                provider._rows(measure, groups, period, clean, budget=budget), groups),
                catalogue[measure]['label'])

        for index, item in enumerate(plan['items']):
            if item['type'] == 'findings':
                continue
            key, groups = item['measure'], grouping(item)
            try:
                period = period_of(today, today) if key == 'contract_wage' else plan['period']
                current = read(key, groups, period)
                previous = {}
                if item.get('compare'):
                    previous = read(key, groups, COMPARISONS[item['compare']](plan['period']))
                results[index] = (current, previous)
            except ReportAccessRefused as exc:
                notes.append(str(exc))
        if not results:
            raise ReportAccessRefused(' '.join(notes))

        def format_day(day):
            return format_date(self.env, day, lang_code=self.env.user.lang, date_format='d MMMM y')

        meta = dict(lang=self.env.user.lang or 'en_US', generated_for=self.env.user.display_name,
                    generated_at=now.replace(tzinfo=timezone.utc).isoformat(),
                    as_at=self.env._('Figures as at %(time)s', time=local_time(local, self.env._, format_day)))
        doc = assemble(plan, results, meta=meta, brand=self._brand(), translate=self.env._,
                       format_day=format_day, today=today)
        checked = self.env['biz.report.kit'].validate(doc)
        return dict(doc=checked, notes=list(dict.fromkeys(notes)),
                    log=dict(measures=[plan['items'][i]['measure'] for i in results],
                             period=plan['period']))

    @api.private
    @api.model
    def drill(self, source):
        self._rk_not_super()
        required = {'measure', 'group_by', 'period', 'filters', 'currency', 'rows'}

        def invalid():
            raise PlanError([self.env._('Please check which figure to open.')],
                            [self.env._('Make the report again.')])

        if not isinstance(source, dict) or set(source) - {'display'} != required:
            invalid()
        groups, currency = source['group_by'], source['currency']
        if (not isinstance(groups, list) or not isinstance(currency, str)
                or not re.fullmatch('(?:[A-Z]{3})?', currency)
                or not isinstance(source['period'], dict) or set(source['period']) != {'from', 'to'}
                or type(source['rows']) is not int or source['rows'] < 0
                or not isinstance(source['filters'], dict)):
            invalid()
        item = dict(type='kpi', measure=source['measure'])
        if groups:
            item.update(type='table', group_by=groups)
        plan = validate_plan(dict(version=1, period=source['period'], filters=source['filters'], items=[item]),
                             self.catalogue_for_asker(), fields.Date.context_today(self), self.env._)
        clean, _notes = self._clean(plan['filters'])
        key = item['measure']
        pay = MEASURES[key]['is_pay']
        if bool(currency) != (pay and key != 'overtime_hours'):
            invalid()

        def read():
            self.rk_check_person_grouping(pay, groups)
            detail = not pay or self.rk_may_name_people()
            rows = self.env['pb.payai.report.measures']._rows(key, groups, plan['period'], clean, detail=detail)
            matching = (row for row in rows if row.get('currency', '') == currency)
            if detail:
                return detail_page(matching, groups)
            authorised = aggregate(matching, groups)
            if currency not in authorised:
                return dict(rows=[], more=False)
            data = authorised[currency][2]
            page = [dict(zip(groups, labels), value=float(bucket.value(key == 'average_gross')),
                         count=bucket.count, currency=currency)
                    for labels, bucket in islice(data.items(), 200)]
            return dict(rows=page, more=len(data) > 200)

        return self.rk_guard(read, self.env._(MEASURES[key]['label']))
