from datetime import datetime, timedelta, timezone
from unittest import TestCase
from odoo.tests.common import TransactionCase, tagged
from odoo.exceptions import UserError, AccessError, ValidationError
from ..engine import calculate
from ..work_rules_engine import apply_rules, validate_group, probation_fraction
from ..models.work_rules import defaults


class TestWorkRulesMath(TestCase):
    def sample(self, first=450, last=1134, group=None, arrangement=None, kind='weekday', week=0, penalty=0, grace=False, template=None):
        base = datetime(2026, 1, 5, tzinfo=timezone.utc)
        at = lambda n: base+timedelta(minutes=n)
        breaks = [(at(690), at(750)), (at(1410), at(1470))]
        bands = [{'category': 'worker', 'minimum': 0, 'maximum': None, 'hours': penalty,
                  'confirmed': True, 'pay_late_minutes': grace}]
        raw = calculate([at(first), at(last)], at(450), at(990), at(1680), breaks, bands, 'worker', kind)
        raw['template_id'] = template
        return apply_rules(raw, dict(defaults()['groups'][0], **(group or {})), at(450), at(990), breaks, arrangement, week)

    def test_exact_and_early_cap(self):
        result = self.sample(first=400, arrangement={'early_limit_hours': .5})
        self.assertAlmostEqual(result['normal_hours'], 8)
        self.assertAlmostEqual(result['overtime_hours'], 2.9)
        self.assertAlmostEqual(result['early_overtime_hours'], .5)
        self.assertAlmostEqual(result['worked_hours'], 11+14/60)

    def test_bands_and_uncovered_interval(self):
        g = {'method': 'bands', 'bands': [{'from': 0, 'to': 30, 'count': 0}, {'from': 120, 'to': 150, 'count': 120}]}
        self.assertEqual(self.sample(last=1015, group=g)['overtime_hours'], 0)
        self.assertEqual(self.sample(group=g)['overtime_hours'], 2)
        missing = self.sample(last=1105, group=g)
        self.assertTrue(missing['overtime_review'])
        self.assertEqual(missing['overtime_hours'], 0)
        self.assertEqual(missing['normal_hours'], 8)

    def test_band_overlap_and_invalid_values(self):
        for value in [float('nan'), float('inf'), True, -1]:
            with self.assertRaises(ValueError): validate_group(dict(defaults()['groups'][0], minimum=value))
        with self.assertRaises(ValueError):
            validate_group(dict(defaults()['groups'][0], bands=[{'from': 0,'to': 120,'count': 0},{'from': 110,'to': 150,'count': 110}]))

    def test_day_finish_rules_do_not_silently_apply_to_other_shifts(self):
        g = {'method': 'bands', 'band_templates': [123], 'bands': [{'from': 120, 'to': 150, 'count': 120}]}
        result = self.sample(group=g)
        self.assertTrue(result['overtime_review'])
        self.assertEqual(result['overtime_hours'], 0)

    def test_finish_rows_can_differ_by_shift_without_leaking(self):
        g = {'method': 'bands', 'bands': [
            {'from': 0, 'to': 180, 'count': 0, 'templates': [20]},
            {'from': 120, 'to': 180, 'count': 120, 'templates': [10, 11]},
            {'from': 180, 'to': 240, 'count': 180, 'templates': [10, 11, 20]},
        ]}
        self.assertEqual(self.sample(group=g, template=10)['overtime_hours'], 2)
        self.assertEqual(self.sample(group=g, template=20)['overtime_hours'], 0)
        self.assertTrue(self.sample(group=g, template=30)['overtime_review'])
        self.assertEqual(self.sample(last=1170, group=g, template=20)['overtime_hours'], 3)
        with self.assertRaises(ValueError):
            validate_group(dict(defaults()['groups'][0], bands=g['bands'] + [
                {'from': 150, 'to': 170, 'count': 120, 'templates': [11]}]))
        with self.assertRaises(ValueError):
            validate_group(dict(defaults()['groups'][0], bands=g['bands'] + [
                {'from': 150, 'to': 170, 'count': 120}]))

    def test_exact_threshold_and_block_grace(self):
        self.assertEqual(self.sample(last=1019, group={'minimum': 30})['overtime_hours'], 0)
        self.assertEqual(self.sample(last=1020, group={'minimum': 30})['overtime_hours'], .5)
        self.assertEqual(self.sample(last=1050, group={'minimum': 30, 'minimum_mode': 'above'})['overtime_hours'], .5)
        self.assertEqual(self.sample(last=1019, group={'method': 'blocks', 'block': 30, 'grace': 1})['overtime_hours'], .5)

    def test_short_day_needs_actual_seven_hours(self):
        a = {'required_work_hours': 7, 'paid_normal_hours': 8}
        full = self.sample(last=930, arrangement=a)
        self.assertEqual(full['normal_hours'], 8)
        self.assertEqual(full['worked_hours'], 7)
        self.assertEqual(full['paid_credit_hours'], 1)
        short = self.sample(first=455, last=930, arrangement=a, grace=True)
        self.assertAlmostEqual(short['normal_hours'], 6+55/60)
        self.assertEqual(short['paid_credit_hours'], 0)
        self.assertEqual(short['late_minutes'], 5)

    def test_lateness_penalty_and_group_eligibility(self):
        r = self.sample(first=460, penalty=4)
        self.assertAlmostEqual(r['normal_hours'], 3+50/60)
        self.assertEqual(self.sample(first=460, penalty=4, group={'required_normal': 8})['overtime_hours'], 0)
        self.assertEqual(self.sample(first=455, group={'allow_late': False})['overtime_hours'], 0)

    def test_daily_weekly_and_rest_day(self):
        self.assertAlmostEqual(self.sample(first=510, group={'basis': 'daily'})['overtime_hours'], 1.4)
        self.assertAlmostEqual(self.sample(group={'basis': 'weekly', 'threshold': 48}, week=44)['overtime_hours'], 6.4)
        r = self.sample(last=990, kind='holiday', group={'basis': 'weekly', 'threshold': 48}, week=0)
        self.assertEqual(r['normal_hours'], 0)
        self.assertEqual(r['overtime_hours'], 8)

    def test_overnight_two_breaks_and_probation(self):
        result = self.sample(last=1680)
        self.assertEqual(result['normal_hours'], 8)
        self.assertEqual(result['overtime_hours'], 10.5)
        self.assertEqual(probation_fraction(4, 8)+5, 5.5)
        self.assertEqual(probation_fraction(12, 8), 1)

    def test_half_hour_blocks_and_both_breaks(self):
        group = {'method': 'blocks', 'block': 30, 'grace': 0}
        for last, hours in [(1015, 0), (1105, 1.5), (1134, 2), (1150, 2.5),
                            (1290, 5), (1320, 5.5), (1380, 6.5), (1680, 10.5)]:
            with self.subTest(last=last):
                result = self.sample(last=last, group=group)
                self.assertEqual(result['normal_hours'], 8)
                self.assertEqual(result['overtime_hours'], hours)

    def test_extra_breaks_overlap_once_and_partial_break(self):
        from ..work_rules_engine import extra_breaks, interval_hours, validate_extra_time
        start = datetime(2026, 1, 5, 7, 30, tzinfo=timezone.utc)
        rows = [{'start': '23:30', 'minutes': 60}]
        validate_extra_time({'capture_after_hours': 12, 'overtime_breaks': rows})
        breaks = extra_breaks(start, rows)
        self.assertEqual(interval_hours(start, start+timedelta(hours=20.5), breaks+breaks), 19.5)
        self.assertEqual(interval_hours(start, start+timedelta(hours=16.5), breaks), 16)
        for values in [{'capture_after_hours': 19}, {'overtime_breaks': [{'start': '25:30', 'minutes': 60}]},
                       {'overtime_breaks': [{'start': '23:30', 'minutes': 0}]}]:
            with self.assertRaises(ValueError): validate_extra_time(values)


@tagged('post_install', '-at_install')
class TestWorkRulesSettings(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        company = cls.env['res.company'].create({'name': 'Working rules test company'})
        cls.env = cls.env['res.company'].with_company(company).env

    def test_dated_versions_and_stale_save(self):
        model = self.env['pb.work.rules']
        original = model.load_settings()
        payload = {'name': 'Test working rules', 'date_from': '2026-01-01', 'values': defaults()}
        saved = model.save_settings(self.env.company.id, original['revision'], payload, True)
        self.assertEqual(saved['state'], 'active')
        self.assertEqual(model._for_day(self.env.company, '2025-12-31').id, False)
        self.assertEqual(model._for_day(self.env.company, '2026-01-01').id, saved['id'])
        with self.assertRaises(UserError): model.save_settings(self.env.company.id, original['revision'], payload)
        with self.assertRaises(UserError): model.browse(saved['id']).write({'name': 'Change history'})

    def test_backdated_save_returns_the_saved_version(self):
        model = self.env['pb.work.rules']
        future = model.save_settings(self.env.company.id, model.load_settings()['revision'],
            {'name': 'Future rules', 'date_from': '2027-01-01', 'values': defaults()}, True)
        saved = model.save_settings(self.env.company.id, future['revision'],
            {'name': 'Earlier rules', 'date_from': '2026-01-01', 'values': defaults()}, True)
        self.assertEqual(saved['name'], 'Earlier rules')
        self.assertEqual(model._for_day(self.env.company, '2026-01-01').id, saved['id'])
        self.assertEqual(model.load_settings()['id'], future['id'])

    def test_company_scope_and_uncovered_group(self):
        other = self.env['res.company'].create({'name': 'Other work rules test'})
        with self.assertRaises(AccessError):
            self.env['pb.work.rules'].create({'name': 'Wrong company', 'company_id': other.id, 'date_from': '2026-01-01', 'values': defaults()})

    def test_arrangement_dates_overlap(self):
        emp = self.env['hr.employee'].create({'name': 'Arrangement test person', 'company_id': self.env.company.id})
        model = self.env['pb.work.arrangement']
        row = model.create({'employee_id': emp.id, 'kind': 'short_day', 'date_from': '2026-01-01', 'date_to': '2026-01-31', 'reason': 'Reviewed schedule'})
        with self.assertRaises(ValidationError), self.cr.savepoint():
            row.copy({'date_from': '2026-01-15'})
        row.copy({'date_from': '2026-02-01', 'date_to': '2026-02-28'})
        with self.assertRaises(UserError): row.unlink()

    def test_blocks_do_not_require_unused_finish_time_shifts_to_stay_active(self):
        template = self.env['hr.shift.template'].create({'name': 'Former long shift', 'code': 'FORMER-LONG',
            'company_id': self.env.company.id, 'start_hour': 7.5, 'end_hour': 20.5})
        template.active = False
        values = defaults()
        values['groups'][0].update(method='blocks', band_templates=template.ids)
        model = self.env['pb.work.rules']
        model.save_settings(self.env.company.id, model._revision(),
            {'name': 'Full blocks', 'date_from': '2026-01-01', 'values': values}, True)
        values['groups'][0]['method'] = 'bands'
        with self.assertRaisesRegex(ValidationError, 'active shifts'), self.cr.savepoint():
            model.save_settings(self.env.company.id, model._revision(),
                {'name': 'Finish times', 'date_from': '2026-01-01', 'values': values}, True)
