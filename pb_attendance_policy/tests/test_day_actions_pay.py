"""TIMESHEETS stage 2 — what the three "person was away" actions do to pay.

One week two weeks ago, four rostered weekdays, punches only on Monday:

  Mon  on time 07:30-16:30              -> worked, 1 day, 8 h
  Tue  no punch, then Mark as absent    -> still an absence, no hours
  Wed  no punch, then Mark as day off   -> no shift any more, no hours
  Thu  no punch, then Convert to leave  -> a paid leave day, as the kind says

Nothing else moves: the absent day stays unpaid exactly as before, the day
off simply has no shift, and the leave day is paid by the leave module's rule
(the kind's pay treatment), not by anything the Exceptions tab decides.
"""
import logging
from datetime import datetime, time, timedelta

import pytz

from odoo import Command, fields
from odoo.tests.common import TransactionCase, tagged

_logger = logging.getLogger(__name__)
TZ = 'Asia/Ho_Chi_Minh'


@tagged('post_install', '-at_install')
class TestDayActionsPay(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        company = cls.env['res.company'].create({'name': 'DEMO TS2 pay company'})
        cls.env = cls.env['res.company'].with_company(company).env
        env = cls.env
        cls.company = env.company
        cls.zone = pytz.timezone(TZ)
        cal = cls.company.resource_calendar_id
        cal.tz = TZ
        cls.employee = env['hr.employee'].create({
            'name': 'DEMO TS2 Pay worker', 'barcode': '0770222', 'company_id': cls.company.id,
            'pb_attendance_category': 'worker', 'resource_calendar_id': cal.id, 'tz': TZ})
        cls.template = env['hr.shift.template'].create({
            'name': 'DEMO TS2 pay day', 'code': 'TEST-TS2PAY', 'company_id': cls.company.id,
            'start_hour': 7.5, 'end_hour': 16.5, 'break_duration': 1., 'shift_type': 'morning'})
        bands = []
        for cat, hours in (('worker', 4.), ('manager', 1.)):
            bands += [Command.create({'category': cat, 'minimum': 0, 'maximum': 10, 'hours': 0, 'confirmed': True}),
                      Command.create({'category': cat, 'minimum': 10, 'open_ended': True, 'hours': hours,
                                      'confirmed': True})]
        cls.policy = env['pb.attendance.policy'].create({
            'name': 'DEMO TS2 pay rules', 'company_id': cls.company.id, 'tz': TZ,
            'capture_before': 2., 'capture_after': 6.,
            'shift_ids': [Command.create({'template_id': cls.template.id, 'normal_end_offset': 9.,
                                          'break_start_offset': 4., 'break_hours': 1.})],
            'band_ids': bands})
        cls.employee.pb_attendance_policy_id = cls.policy
        today = fields.Date.today()
        cls.monday = today - timedelta(days=today.weekday() + 14)
        cls.connector = env['pb.clock.connector'].create({
            'name': 'DEMO TS2 pay PC', 'company_id': cls.company.id, 'source_group': 'ts2-pay-test',
            'tz': TZ, 'history_from': cls.monday - timedelta(days=7)})
        cls._n = 0
        cls.shifts = cls._week(cls.employee, '770222')
        # fix round B1: a second worker whose working days ALSO come from a
        # weekly pattern (Mon-Fri), next to the roster-only worker above
        cls.pat_employee = env['hr.employee'].create({
            'name': 'DEMO TS2 Pattern worker', 'barcode': '0770223', 'company_id': cls.company.id,
            'pb_attendance_category': 'worker', 'resource_calendar_id': cal.id, 'tz': TZ,
            'pb_attendance_policy_id': cls.policy.id})
        pattern = env['pb.shift.pattern'].create({
            'name': 'DEMO TS2 Mon-Fri', 'company_id': cls.company.id, 'cycle_days': 7,
            'start_date': cls.monday - timedelta(days=28),
            'slot_ids': [Command.create({'day_index': i, 'template_id': cls.template.id})
                         for i in range(5)]})
        team = env['pb.shift.pattern.team'].create({
            'pattern_id': pattern.id, 'name': 'DEMO TS2 team', 'offset_days': 0})
        env['pb.shift.pattern.member'].create({'pattern_id': pattern.id, 'team_id': team.id,
                                               'employee_id': cls.pat_employee.id})
        cls.pat_shifts = cls._week(cls.pat_employee, '770223')
        cls.policy.action_activate()
        shifts = env['hr.shift.planning'].browse(
            [s.id for s in cls.shifts.values()] + [s.id for s in cls.pat_shifts.values()])
        shifts.action_publish()
        for s in shifts:
            s.action_recalculate()
        cls.leave_type = env['hr.leave.type'].create({
            'name': 'DEMO TS2 paid leave', 'requires_allocation': False,
            'leave_validation_type': 'no_validation', 'request_unit': 'day',
            'pb_pay_treatment': 'paid', 'pb_pay_funding': 'employer',
            'company_id': cls.company.id})
        cls.hr = env['res.users'].with_context(no_reset_password=True).create({
            'name': 'DEMO TS2 PAY HR', 'login': 'demo_ts2_pay_hr',
            'company_id': cls.company.id, 'company_ids': [(6, 0, [cls.company.id])],
            'group_ids': [(6, 0, [env.ref('base.group_user').id,
                                  env.ref('hr.group_hr_user').id,
                                  env.ref('hr_holidays.group_hr_holidays_user').id,
                                  env.ref('hr_attendance.group_hr_attendance_manager').id])]})

    @classmethod
    def _week(cls, employee, code):
        """Mon-Thu shifts, punches on Monday only."""
        env = cls.env
        out = {}
        for offset in range(4):
            day = cls.monday + timedelta(days=offset)
            start = cls.zone.localize(datetime.combine(day, time(7, 30))).astimezone(pytz.utc).replace(tzinfo=None)
            out[offset] = env['hr.shift.planning'].create({
                'employee_id': employee.id, 'company_id': cls.company.id,
                'shift_template_id': cls.template.id, 'date': day, 'start_datetime': start,
                'end_datetime': start + timedelta(hours=9), 'pb_policy_id': cls.policy.id,
                'pb_day_kind': 'weekday'})
        for t in ((7, 30), (16, 30)):
            cls._n += 1
            env['pb.clock.connector.event'].sudo().create({
                'connector_id': cls.connector.id, 'row_hash': 'ts2-pay-%s' % cls._n, 'state': 'ready',
                'user_code': code, 'punch_local': datetime.combine(cls.monday, time(*t)),
                'raw_json': '{}'})
        return out

    _KEYS = ('clock.paid_days', 'clock.worked_days', 'clock.paid_leave_days',
             'clock.holiday_days', 'clock.paid_normal_hours', 'clock.actual_hours')

    def _numbers(self, employee=None, keys=None):
        employee = employee or self.employee
        out = self.env['pb.clock.payroll'].facts_many(
            employee, self.monday, self.monday + timedelta(days=6))[employee.id]
        keys = keys or ('clock.paid_days', 'clock.worked_days', 'clock.paid_leave_days',
                        'clock.paid_normal_hours', 'clock.actual_hours')
        return ({k.split('.')[1]: out['facts'][k]['value'] for k in keys},
                out['absent'], [b['code'] for b in out['blockers']])

    def _item(self, offset, employee=None, **kw):
        return dict({'employee_id': (employee or self.employee).id, 'kind': 'missing_punch',
                     'date': (self.monday + timedelta(days=offset)).isoformat(),
                     'row_key': 'p%s' % offset}, **kw)

    def _rows(self, employee):
        Flow = self.env['pb.attendance.flow'].with_user(self.hr)
        data = Flow.get_control_data(str(self.monday), str(self.monday + timedelta(days=6)))
        return sorted(r['date'] for r in data['exceptions']
                      if r['employee_id'] == employee.id and r['kind'] == 'missing_punch')

    def _public_holiday(self, offset):
        day = self.monday + timedelta(days=offset)
        lo = self.zone.localize(datetime.combine(day, time.min)).astimezone(pytz.utc).replace(tzinfo=None)
        vals = {'name': 'DEMO TS2 public holiday', 'company_id': self.company.id,
                'resource_id': False, 'calendar_id': False, 'time_type': 'leave',
                'date_from': lo, 'date_to': lo + timedelta(hours=23, minutes=59, seconds=59)}
        Leaves = self.env['resource.calendar.leaves'].sudo()
        if 'pb_holiday_kind' in Leaves._fields:
            vals['pb_holiday_kind'] = 'public'
        return Leaves.create(vals)

    def test_public_holiday_pay_is_safe_from_every_action(self):
        """Fix round B1 (check finding 1): a paid public holiday with no clock
        times is not an exception, and nothing the row offers can cancel its
        shift. Roster-only worker (no weekly pattern): the day is "due" only
        because of the shift, so cancelling it used to lose the holiday."""
        day = lambda o: str(self.monday + timedelta(days=o))  # noqa: E731
        self._public_holiday(2)
        before, absent0, blocks0 = self._numbers(keys=self._KEYS)
        _logger.info('TS2 B1 holiday, roster-only worker BEFORE: %s absent=%s', before, absent0)
        self.assertEqual(before['holiday_days'], 1)
        self.assertEqual(before['paid_days'], before['worked_days'] + 1)
        self.assertEqual(self._rows(self.employee), [day(1), day(3)], 'Wed (holiday) is not a row')
        Flow = self.env['pb.attendance.flow'].with_user(self.hr)
        off = Flow.mark_day_off([self._item(2, reason_code='roster_wrong')])[0]
        self.assertFalse(off['ok'])
        self.assertIn('public holiday', off['message'])
        self.assertEqual(self.shifts[2].state, 'published')
        for res in (Flow.mark_absent([self._item(2, reason_code='no_show')])[0],
                    Flow.convert_to_leave([self._item(2, type_id=self.leave_type.id, part='full')])[0]):
            self.assertFalse(res['ok'], res)
        after, absent1, _b = self._numbers(keys=self._KEYS)
        _logger.info('TS2 B1 holiday, roster-only worker AFTER every action: %s absent=%s',
                     after, absent1)
        self.assertEqual(after, before, 'holiday pay identical')

    def test_day_off_changes_pay_only_by_the_absence(self):
        """Fix round B1: "Mark as day off" on an ORDINARY day removes only that
        day's expected hours / absence — for a roster-only worker and for a
        weekly-pattern worker."""
        Flow = self.env['pb.attendance.flow'].with_user(self.hr)
        day = lambda o: str(self.monday + timedelta(days=o))  # noqa: E731
        for emp, shifts, label in ((self.employee, self.shifts, 'roster-only'),
                                   (self.pat_employee, self.pat_shifts, 'weekly pattern')):
            before, absent0, _b = self._numbers(emp, keys=self._KEYS + (
                'clock.attendance_allowance_factor',))
            res = Flow.mark_day_off([self._item(1, employee=emp, reason_code='swapped')])[0]
            self.assertTrue(res['ok'], res)
            self.assertEqual(shifts[1].state, 'cancelled')
            after, absent1, _b = self._numbers(emp, keys=self._KEYS + (
                'clock.attendance_allowance_factor',))
            _logger.info('TS2 B1 day off Tue, %s worker: BEFORE %s absent=%s | AFTER %s absent=%s',
                         label, before, absent0, after, absent1)
            self.assertIn(day(1), absent0)
            self.assertEqual(sorted(set(absent0) - set(absent1)), [day(1)],
                             'only that day leaves the absences')
            for key in self._KEYS:
                k = key.split('.')[1]
                self.assertEqual(after[k], before[k], '%s: %s unchanged' % (label, k))

    def test_pay_before_and_after(self):
        Flow = self.env['pb.attendance.flow'].with_user(self.hr)
        day = lambda o: str(self.monday + timedelta(days=o))  # noqa: E731
        before, absent0, blocks0 = self._numbers()
        _logger.info('TS2 pay BEFORE: %s absent=%s blockers=%s', before, absent0, blocks0)
        self.assertEqual(blocks0, [])
        self.assertEqual(absent0, [day(1), day(2), day(3)])
        self.assertEqual(before['worked_days'], 1)
        self.assertEqual(before['paid_leave_days'], 0)

        res = Flow.mark_absent([self._item(1, reason_code='no_show')])[0]
        self.assertTrue(res['ok'], res)
        n1, absent1, _b = self._numbers()
        _logger.info('TS2 pay after Mark as absent (Tue): %s absent=%s', n1, absent1)
        self.assertEqual(n1, before, 'marking absent changes no number')
        self.assertIn(day(1), absent1, 'Tuesday is still an absence')

        res = Flow.mark_day_off([self._item(2, reason_code='roster_wrong')])[0]
        self.assertTrue(res['ok'], res)
        n2, absent2, _b = self._numbers()
        _logger.info('TS2 pay after Mark as day off (Wed): %s absent=%s', n2, absent2)
        self.assertEqual(self.shifts[2].state, 'cancelled')
        self.assertNotIn(day(2), absent2, 'no shift, so no absence')
        self.assertEqual(n2, before, 'no hours, no pay for the day off')

        res = Flow.convert_to_leave([self._item(3, type_id=self.leave_type.id, part='full')])[0]
        self.assertTrue(res['ok'], res)
        self.assertEqual(res['outcome'], 'approved', 'the kind needs nobody, as the leave module says')
        n3, absent3, blocks3 = self._numbers()
        _logger.info('TS2 pay after Convert to leave (Thu): %s absent=%s blockers=%s', n3, absent3, blocks3)
        self.assertEqual(blocks3, [])
        # `absent` lists the rostered days with no punch; the leave module's
        # approved leave is what turns that day into a paid leave day
        self.assertEqual(n3['paid_leave_days'], 1, 'paid as the leave kind says')
        self.assertEqual(n3['worked_days'], before['worked_days'])
        self.assertEqual(n3['paid_normal_hours'], before['paid_normal_hours'], 'no hours invented')
        self.assertEqual(n3['actual_hours'], before['actual_hours'])
        self.assertEqual(n3['paid_days'], before['paid_days'] + 1)
