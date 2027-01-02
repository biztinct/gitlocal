"""Integration checks on synthetic companies. Run on the isolated test database."""
import json
import random
from unittest.mock import patch

from odoo import fields
from odoo.exceptions import AccessError, UserError
from odoo.service.model import get_public_method
from odoo.tests import tagged
from odoo.tests.common import TransactionCase

from odoo.addons.pb_payroll_ai_insights import pay_figures

from ..models import report_measures
from ..models.report_access import ReportAccessRefused
from ..reports.plan import PlanError

PERIOD = {'from': '2024-02-01', 'to': '2024-02-29'}
GROSS = dict(type='kpi', measure='payroll_gross')
BY_COMPANY = dict(type='table', measure='payroll_gross', group_by=['company'])


def plan(*items, **filters):
    return dict(version=1, period=PERIOD, items=list(items), filters=filters)


@tagged('post_install', '-at_install', 'payai_reports')
class TestReportEngine(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        cls.a, cls.b = env['res.company'].create([
            dict(name='Sample North', currency_id=env.ref('base.USD').id),
            dict(name='Sample South', currency_id=env.ref('base.EUR').id)])
        env.user.write({'company_ids': [(4, cls.a.id), (4, cls.b.id)]})

        def user(role, groups, companies):
            ids = [env.ref(xml).id for xml in ['base.group_user', *groups]]
            return env['res.users'].with_context(no_reset_password=True).create(dict(
                name='Sample ' + role, login=role + '@reports.invalid', company_id=companies[0].id,
                company_ids=[(6, 0, companies.ids)], group_ids=[(6, 0, ids)], tz='Australia/Sydney'))

        officer = ['om_hr_payroll.group_hr_payroll_user', 'pb_hr_payroll_base.group_payroll_base_officer']
        manager = officer + ['om_hr_payroll.group_hr_payroll_manager',
                             'pb_hr_payroll_base.group_payroll_base_manager']
        cls.employee = user('employee', [], cls.a)
        cls.officer = user('officer', officer, cls.a)
        cls.manager = user('manager', manager, cls.a)
        cls.both = user('both', manager, cls.a | cls.b)
        cls.slips = cls._slip(cls.a, 'One', 120) | cls._slip(cls.a, 'Two', 80)
        cls.other = cls._slip(cls.b, 'Three', 9876)
        env.flush_all()

    @classmethod
    def _slip(cls, company, label, gross):
        env = cls.env
        person = env['hr.employee'].with_company(company).create(dict(
            name='Person ' + label, company_id=company.id))
        contract = env['hr.contract'].with_company(company).create(dict(
            name='Terms ' + label, company_id=company.id, employee_id=person.id, wage=gross,
            state='open', date_start=PERIOD['from']))
        slip = env['hr.payslip'].with_company(company).create(dict(
            name='Pay ' + label, employee_id=person.id, contract_id=contract.id, company_id=company.id,
            date_from=PERIOD['from'], date_to=PERIOD['to']))
        for code, role, amount in [('GROSS', 'earning', gross), ('NET', 'net', gross - 10),
                                   ('DED', 'deduction', -10), ('ERCOST', 'employer_cost', 7)]:
            category = env['hr.salary.rule.category'].create(dict(
                name='Sample ' + code, code=code, company_id=company.id))
            rule = env['hr.salary.rule'].create(dict(
                name='Sample ' + code, code='RPT' + code + label, company_id=company.id, category_id=category.id))
            line = dict(slip_id=slip.id, name=rule.name, code=rule.code, category_id=category.id,
                        employee_id=person.id, contract_id=contract.id, salary_rule_id=rule.id,
                        quantity=1, rate=100, amount=amount)
            if 'pay_role' in env['hr.payslip.line']._fields:
                line['pay_role'] = role
            env['hr.payslip.line'].create(line)
        slip.write({'state': 'done'})
        return slip

    def engine(self, user):
        return self.env['pb.payai.report.engine'].with_user(user).with_context(
            allowed_company_ids=user.company_ids.ids)

    def test_measures_match_slips(self):
        amounts = [slip.pb_pay_totals() for slip in self.slips]
        expected = {'payroll_' + k: sum(v[k] for v in amounts) for k in amounts[0]}
        expected.update(payroll_total_cost=expected['payroll_gross'] + expected['payroll_employer_cost'],
                        payslip_count=len(amounts), average_gross=expected['payroll_gross'] / len(amounts))
        doc = self.engine(self.manager).build(plan(*(dict(type='kpi', measure=k) for k in expected)))['doc']
        self.assertEqual({f['source']['measure']: f['value'] for f in doc['figures'].values()}, expected)
        self.assertEqual(expected['payroll_gross'], 200)

    def test_bulk_totals_match_one_by_one(self):
        """The database's adding-up equals `pb_pay_totals` on every kind of payslip."""
        Line = self.env['hr.payslip.line']
        pick = random.Random(7)
        codes = ['GROSS', 'BASIC', 'ALW', 'DED', 'DEDUCTION', 'COMP', 'NET', 'OTHER', 'net']
        categories = self.env['hr.salary.rule.category'].create([
            dict(name='Shape ' + code, code=code, company_id=self.a.id) for code in codes])
        slips = self.env['hr.payslip']
        # (code, role, amount, detail, back pay): the shapes that differ by rule.
        shapes = [
            [],
            [('GROSS', 'earning', 100), ('DED', 'deduction', 20), ('DED', 'deduction', -5), ('NET', 'net', 85)],
            [('GROSS', 'earning', 100), ('DED', 'deduction', -20), ('DED', 'deduction', 5), ('NET', 'net', 75)],
            [('BASIC', False, 80), ('ALW', False, 20), ('DED', False, -10), ('COMP', False, 15), ('NET', False, 75)],
            [('GROSS', False, 0), ('BASIC', False, 80), ('ALW', False, 20), ('NET', False, 100)],
            [('GROSS', 'earning', 100), ('DED', 'deduction', 20, True), ('DED', 'deduction', 20), ('NET', 'net', 80, True)],
            [('NET', 'deduction', 30, True), ('GROSS', 'info', 9), ('GROSS', 'mixed', 9), ('ALW', 'employer_cost', -7)],
            [('GROSS', 'earning', 100), ('DED', 'deduction', 20), ('DED', 'deduction', -5, False, True), ('NET', 'net', 85)],
        ]
        # Sums that land on a limit of the rule, where the order of adding matters.
        shapes += [
            [('GROSS', 'earning', .1), ('GROSS', 'earning', .2), ('GROSS', 'earning', -.1),
             ('GROSS', 'earning', -.2), ('BASIC', False, 100)],
            [('GROSS', 'earning', 100.01), ('GROSS', 'earning', -50.02), ('GROSS', 'earning', .02),
             ('DED', 'deduction', -10), ('NET', 'net', 60.02)],
            [('GROSS', 'earning', 1e13), *[('GROSS', 'earning', .04)] * 12, ('GROSS', 'earning', -1e13),
             ('DED', 'deduction', -10), ('NET', 'net', 10.48)],
        ]
        for _i in range(40):
            shapes.append([(pick.choice(codes), pick.choice(['earning', 'deduction', 'net', 'employer_cost',
                                                             'info', 'mixed', False, False]),
                            pick.choice([0, 1, -1]) * round(pick.uniform(.01, 9e6), 2),
                            pick.random() < .2, pick.random() < .03) for _j in range(pick.randint(1, 12))])
        by_code = dict(zip(codes, categories))
        rule = self.slips[0].line_ids[0].salary_rule_id
        for shape in shapes:
            slip = self.slips[0].copy({'line_ids': False, 'name': 'Shape'})
            slip.line_ids.unlink()
            for code, role, amount, *more in shape:
                detail, back = (more + [False, False])[:2]
                line = dict(slip_id=slip.id, name=code, code=code, category_id=by_code[code].id,
                            employee_id=slip.employee_id.id, contract_id=slip.contract_id.id,
                            salary_rule_id=rule.id, quantity=1, rate=100, amount=amount)
                if 'pay_role' in Line._fields:
                    line.update(pay_role=role, component_detail=detail)
                if back and 'pb_backpay' in Line._fields:
                    line.update(pb_backpay=True, pb_backpay_band_amount=amount)
                Line.create(line)
            slips |= slip
        self.env.flush_all()
        slips.line_ids.invalidate_recordset()
        Measures = self.env['pb.payai.report.measures'].with_user(self.manager).with_context(
            allowed_company_ids=self.a.ids)
        slips = Measures.env['hr.payslip'].browse(slips.ids)
        bulk = Measures._slip_totals(slips)
        self.assertEqual(set(bulk), set(slips.ids))
        for slip, shape in zip(slips, shapes):
            self.assertEqual(len(slip.line_ids), len(shape))
            one = slip.line_ids.pb_pay_totals()
            for key, value in one.items():
                self.assertAlmostEqual(bulk[slip.id][key], value, 4, msg='%s of %s' % (key, shape))
        # Another module in the chain: back to the one-by-one reading.
        with patch.dict(pay_figures.TOTALS_KNOWN, {'pb_pay_band': set()}), \
                patch.object(type(self.env['hr.payslip.line']), '_read_group',
                             side_effect=AssertionError('the quick way was used')):
            slow = Measures._slip_totals(slips[:3])
        self.assertEqual(slow, {s.id: s.line_ids.pb_pay_totals() for s in slips[:3]})

    def test_company_scope_and_drill(self):
        engine = self.engine(self.manager)
        for filters in ({}, {'company': [self.a.id, self.b.id]}):
            result = engine.build(plan(BY_COMPANY, **filters))
            doc = result['doc']
            self.assertNotIn(self.b.name, json.dumps(doc))
            self.assertNotIn('9876', str(doc['figures']))
            dataset, = doc['datasets'].values()
            self.assertEqual(dataset['rows'], [[self.a.name, 200]])
            source = dataset['source']
            self.assertEqual(source['rows'], 2)
            self.assertEqual(source['filters'], {'company': [self.a.id]} if filters else {})
            page = engine.drill(dict(source, rows=9999))
            self.assertFalse(page['more'])
            rows = page['rows']
            self.assertEqual({r['employee'] for r in rows}, {'Person One', 'Person Two'})
            for currency in ('USD', 'EUR'):
                self.assertEqual(engine.drill(dict(source, filters={'company': [self.b.id]},
                                                   currency=currency)), dict(rows=[], more=False))
        denied = engine.build(plan(BY_COMPANY, company=[self.b.id]))
        self.assertTrue(denied['notes'])
        self.assertFalse(denied['doc']['figures'])
        self.assertFalse(denied['doc']['datasets'])
        other_doc = self.engine(self.both).build(plan(BY_COMPANY))['doc']
        self.assertEqual(engine.drill(other_doc['datasets']['a_EUR']['source']), dict(rows=[], more=False))

    def test_employee_cannot_see_payroll(self):
        engine = self.engine(self.employee)
        with self.assertRaises(ReportAccessRefused):
            engine.build(plan(GROSS))
        # The employee directory exposes the start date to internal users.
        result = engine.build(plan(GROSS, dict(type='kpi', measure='joiners')))
        self.assertTrue(result['notes'])
        self.assertEqual([f['source']['measure'] for f in result['doc']['figures'].values()], ['joiners'])
        source = self.engine(self.manager).build(plan(GROSS))['doc']['figures']['a_USD_total']['source']
        with self.assertRaises(ReportAccessRefused):
            engine.drill(source)

    def test_officer_and_manager(self):
        named = plan(dict(BY_COMPANY, group_by=['employee']))
        officer = self.engine(self.officer)
        with self.assertRaises(ReportAccessRefused):
            officer.build(named)
        doc = self.engine(self.manager).build(named)['doc']
        dataset, = doc['datasets'].values()
        self.assertEqual({r[0] for r in dataset['rows']}, {'Person One', 'Person Two'})
        with self.assertRaises(ReportAccessRefused):
            officer.drill(dataset['source'])
        data, = officer.build(plan(BY_COMPANY))['doc']['datasets'].values()
        rows = officer.drill(data['source'])['rows']
        self.assertEqual(rows, [dict(company=self.a.name, currency='USD', count=2, value=200)])

    def test_superuser(self):
        with self.assertRaises(ReportAccessRefused):
            self.env['pb.payai.report.engine'].sudo().build(plan(GROSS))

    def test_kit_and_currency_split(self):
        engine = self.engine(self.both)
        doc = engine.build(plan(dict(BY_COMPANY, type='chart', chart='bar')))['doc']
        kit = engine.env['biz.report.kit']
        self.assertEqual(doc, kit.validate(doc))
        html = kit.render_html(doc)['html']
        self.assertEqual(html.count('<svg'), 2)
        self.assertIn('USD', html)
        self.assertIn('EUR', html)
        self.assertEqual(len(doc['datasets']), 2)
        self.assertEqual({v['currency']: v['value'] for v in doc['figures'].values()},
                         {'USD': 200, 'EUR': 9876})
        self.assertEqual({d['source']['currency']: d['source']['rows'] for d in doc['datasets'].values()},
                         {'USD': 2, 'EUR': 1})

    def test_limit_counts_distinct_slips_across_items(self):
        with patch.object(report_measures, 'MAX_SLIPS', 2):
            self.engine(self.manager).build(plan(GROSS, BY_COMPANY))
            with self.assertRaisesRegex(UserError, 'shorter period'):
                self.engine(self.both).build(plan(GROSS))

    def test_missing_module(self):
        engine = self.engine(self.manager)
        env_type = type(engine.env)
        original = env_type.__contains__
        with patch.object(env_type, '__contains__', lambda env, key: key != 'hr.leave' and original(env, key)):
            self.assertNotIn('leave_days', engine.catalogue_for_asker())
            with self.assertRaises(PlanError):
                engine.build(plan(dict(type='kpi', measure='leave_days')))

    def test_drill_revalidates(self):
        engine = self.engine(self.manager)
        source = engine.build(plan(GROSS))['doc']['figures']['a_USD_total']['source']
        for attack in [dict(measure='another'), dict(group_by=['job']), dict(filters={'company': [-1]}),
                       dict(currency=''), dict(period={'preset': 'this_year'}), dict(domain=[])]:
            with self.assertRaises(PlanError):
                engine.drill(dict(source, **attack))

    def _scheme(self, company, code):
        if 'hr.formula.config' not in self.env:
            self.skipTest('Pay schemes are not installed.')
        return self.env['hr.formula.config'].with_company(company).create(dict(
            name='Sample scheme ' + code, code='SAMPLE_RPT_' + code, country_code=code, company_id=company.id))

    def test_scheme_access(self):
        domestic = self._scheme(self.a, 'VN')
        foreign = self._scheme(self.b, 'SG')
        self.slips.write({'formula_config_id': domestic.id})
        self.other.write({'formula_config_id': foreign.id})
        engine = self.engine(self.manager)
        self.assertFalse(engine.env.user.has_group('pb_hr_payroll_formula.group_formula_user'))
        self.assertFalse(engine.env['hr.formula.config'].has_access('read'))
        item = dict(BY_COMPANY, group_by=['scheme', 'country'])
        doc = engine.build(plan(item))['doc']
        dataset, = doc['datasets'].values()
        self.assertEqual(dataset['rows'], [[domestic.name, domestic.country_id.name, 200]])
        self.assertEqual(dataset['source']['currency'], 'VND')
        self.assertNotIn(foreign.name, json.dumps(doc))
        self.assertEqual(len(engine.drill(dataset['source'])['rows']), 2)
        self.assertTrue(engine.build(plan(item, country=['VN'], scheme=[domestic.id]))['doc']['datasets'])
        self.assertFalse(engine.build(plan(item, scheme=[foreign.id]))['doc']['datasets'])

    def test_same_names(self):
        north, south, other = self.env['hr.department'].create([
            dict(name='Sales', company_id=self.a.id), dict(name='Sales', company_id=self.b.id),
            dict(name='Service', company_id=self.a.id)])
        for slip, dept in zip([self.slips[0], self.slips[1], self.other], [north, other, south]):
            slip.employee_id.write(dict(name='Sample person', department_id=dept.id))
        engine = self.engine(self.both)
        result = engine.build(plan(dict(type='table', measure='headcount', group_by=['department']),
                                   dict(BY_COMPANY, group_by=['employee'])))['doc']
        rows = result['datasets']['a']['rows']
        self.assertIn(['Sales (Sample North)', 1], rows)
        self.assertIn(['Sales (Sample South)', 1], rows)
        self.assertIn(['Service', 1], rows)
        names = result['datasets']['b_USD']['rows']
        self.assertIn(['Sample person (Sales)', 120], names)
        self.assertIn(['Sample person (Service)', 80], names)
        self.assertEqual(len(engine.drill(result['datasets']['b_USD']['source'])['rows']), 2)

    def test_overtime(self):
        slip = self.slips[0]
        slip.write(dict(formula_config_id=self._scheme(self.a, 'VN').id))
        for code, rule_code, category_code, amount, detail in (
                ('MEAL', 'MEALS', 'ALW', 1000, False),
                ('EXTRA', 'OTWEEK', 'ALW', 100, False),
                ('OTDAY', 'DAY', 'ALW', 50, False),
                ('NIGHT', 'NIGHT', 'OVERTIME', 20, False),
                ('OTPART', 'PART', 'OT', 50, True)):
            category = self.env['hr.salary.rule.category'].create(
                dict(name=category_code, code=category_code, company_id=self.a.id))
            rule = self.env['hr.salary.rule'].create(
                dict(name=rule_code, code=rule_code, category_id=category.id, company_id=self.a.id))
            self.env['hr.payslip.line'].create(dict(
                name=code, code=code, category_id=category.id, salary_rule_id=rule.id,
                slip_id=slip.id, employee_id=slip.employee_id.id, contract_id=slip.contract_id.id,
                amount=amount, quantity=1, rate=100, pay_role='earning', component_detail=detail))
        for code, hours in [('OTNIGHT', 1.25), ('OVERTIME', .5), ('WORK', 8)]:
            self.env['hr.payslip.worked_days'].create(dict(
                payslip_id=slip.id, name=code, code=code, contract_id=slip.contract_id.id, number_of_hours=hours))
        engine = self.engine(self.manager)
        doc = engine.build(plan(dict(GROSS, measure='overtime_pay'), dict(GROSS, measure='overtime_hours')))['doc']
        self.assertEqual(doc['figures']['a_VND_total']['value'], 170)
        hours = doc['figures']['b_total']
        self.assertEqual((hours['value'], hours['decimals'], hours['format']), (1.75, 2, 'number'))
        self.assertNotIn('currency', hours)
        self.assertEqual(sum(r['value'] for r in engine.drill(hours['source'])['rows']), 1.75)

    def test_overtime_shown_as_a_part_of_gross_pay(self):
        """Every demo scheme marks its overtime as a part of gross: the report
        left all of it out."""
        slip = self.slips[0]
        category = self.env['hr.salary.rule.category'].create(dict(name='OT', code='OT', company_id=self.a.id))
        for code, role, amount in (('OTPAYWD', 'earning', 30), ('OTPAYWE', 'earning', 12), ('OTPAYHO', 'info', 7)):
            rule = self.env['hr.salary.rule'].create(
                dict(name=code, code=code, category_id=category.id, company_id=self.a.id))
            self.env['hr.payslip.line'].create(dict(
                name=code, code=code, category_id=category.id, salary_rule_id=rule.id, slip_id=slip.id,
                employee_id=slip.employee_id.id, contract_id=slip.contract_id.id,
                amount=amount, quantity=1, rate=100, pay_role=role, component_detail=True))
        doc = self.engine(self.manager).build(plan(dict(GROSS, measure='overtime_pay')))['doc']
        figure, = doc['figures'].values()
        self.assertEqual(figure['value'], 42)
        self.assertEqual(len(self.engine(self.manager).drill(figure['source'])['rows']), 1)

    def test_visibility(self):
        if 'pb.group.visibility' not in self.env:
            self.skipTest('Who sees what is not installed.')
        engine = self.engine(self.both)
        old = engine.build(plan(BY_COMPANY))['doc']['datasets']
        self.env['pb.group.visibility'].set_for(self.both.id, 'company', self.a.id)
        self.env.invalidate_all()
        result = engine.build(plan(BY_COMPANY))
        self.assertEqual(list(result['doc']['datasets']), ['a_USD'])
        self.assertNotIn(self.b.name, json.dumps(result))
        self.assertEqual(engine.drill(old['a_EUR']['source']), dict(rows=[], more=False))
        self.assertEqual(len(engine.drill(old['a_USD']['source'])['rows']), 2)

    def test_selected_company(self):
        self.other.write({'company_id': False})
        engine = self.engine(self.both)
        # The active company is North. The unassigned slip belongs to South.
        mixed = engine.with_context(allowed_company_ids=[self.a.id, self.b.id])
        source = mixed.build(plan(BY_COMPANY, company=[self.b.id]))['doc']['datasets']['a_EUR']['source']
        self.assertEqual(mixed.drill(source)['rows'][0]['company'], self.b.name)
        one = mixed.with_context(allowed_company_ids=[self.a.id])
        result = one.build(plan(BY_COMPANY, company=[self.a.id, self.b.id]))
        self.assertIn('not selected at the top of the screen', ' '.join(result['notes']))
        self.assertEqual(list(result['doc']['datasets']), ['a_USD'])
        self.assertEqual(one.drill(source), dict(rows=[], more=False))

    def test_private_doors(self):
        for key in ('access', 'engine', 'measures'):
            model = self.env['pb.payai.report.' + key]
            methods = [name for name in dir(type(model)) if name.startswith(('rk_', '_rk_'))]
            self.assertIn('rk_scheme_facts', methods)
            for name in methods:
                with self.subTest(model=key, method=name), self.assertRaises(AccessError):
                    get_public_method(model, name)

    def test_personal_time(self):
        engine = self.engine(self.employee)
        for key in ('attendance_hours', 'leave_days'):
            if key not in engine.catalogue_for_asker():
                continue
            with self.subTest(measure=key), self.assertRaisesRegex(ReportAccessRefused, 'company-wide'):
                engine.build(plan(dict(GROSS, measure=key)))
            with self.assertRaisesRegex(ReportAccessRefused, 'company-wide'):
                engine.drill(dict(measure=key, group_by=[], period=PERIOD, filters={}, currency='', rows=1))

    def test_archived_applicants(self):
        if 'hr.applicant' not in self.env:
            self.skipTest('Hiring is not installed.')
        self.manager.write({'group_ids': [(4, self.env.ref('hr_recruitment.group_hr_recruitment_user').id)]})
        candidate = self.env['hr.applicant'].with_company(self.a).create(dict(
            partner_name='Sample applicant', company_id=self.a.id))
        candidate.write({'active': False})
        engine = self.engine(self.manager)
        day = fields.Datetime.context_timestamp(engine.with_context(tz=self.manager.tz), candidate.create_date).date()
        request = plan(dict(GROSS, measure='applicants'), company=[self.a.id])
        request['period'] = {'from': day.isoformat(), 'to': day.isoformat()}
        figure, = engine.build(request)['doc']['figures'].values()
        self.assertEqual(figure['value'], 1)
        self.assertEqual(len(engine.drill(figure['source'])['rows']), 1)

    def test_historical_headcount(self):
        # The two contracts start in February. A later archive with no known
        # departure must not erase that history. Undated new hires start today.
        person = self.slips[0].employee_id
        person.write({'active': False})
        person.write({'departure_date': False})
        self.env['hr.employee'].with_company(self.a).create(dict(name='Undated', company_id=self.a.id))
        request = plan(dict(GROSS, measure='headcount'), company=[self.a.id])
        engine = self.engine(self.manager)
        self.assertEqual(engine.build(request)['doc']['figures']['a_total']['value'], 2)
        request['period'] = {'from': '2024-01-01', 'to': '2024-01-31'}
        self.assertFalse(engine.build(request)['doc']['figures'])

    def test_drill_limit(self):
        source = self.engine(self.manager).build(plan(BY_COMPANY))['doc']['datasets']['a_USD']['source']
        provider = type(self.env['pb.payai.report.measures'])
        for size in (200, 201):
            rows = [dict(company=(i, 'Group ' + str(i)), value=i, currency='USD') for i in range(size)]
            with patch.object(provider, '_rows', return_value=rows):
                for user in (self.manager, self.officer):
                    page = self.engine(user).drill(source)
                    self.assertEqual(len(page['rows']), 200)
                    self.assertEqual(page['more'], size > 200)

    def test_division_limit(self):
        if 'pb.group.visibility' not in self.env:
            self.skipTest('Who sees what is not installed.')
        engine = self.engine(self.both)
        source = engine.build(plan(BY_COMPANY))['doc']['datasets']['a_USD']['source']
        department = self.env['hr.department'].create(dict(name='Service', company_id=self.a.id))
        self.slips[0].employee_id.write(dict(department_id=department.id))
        division = self.env['pb.division'].create({'name': 'Sample division'})
        self.env['pb.division.link'].create(dict(
            division_id=division.id, department_id=department.id, date_from='2020-01-01'))
        self.env['pb.group.visibility'].set_for(self.both.id, 'division', division.id)
        self.env.invalidate_all()
        dataset, = engine.build(plan(BY_COMPANY))['doc']['datasets'].values()
        self.assertEqual(dataset['rows'], [[self.a.name, 120]])
        self.assertEqual([r['employee'] for r in engine.drill(source)['rows']], ['Person One'])
