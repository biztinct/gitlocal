"""ATTREVIEW V4-A part 2 — late minutes of the weekly Close follow the
day's saved result when approved time off covers the start of the shift.

Shift 08:00-17:00, break 12:00-13:00. The company allows 15 minutes on the
Close. The tests live here because the Close (`pb_time_pay`) does not need the
attendance rules to be installed.
"""
import json
import logging
from datetime import timedelta
from unittest.mock import patch

from odoo.tests.common import tagged

from ..models.policy import _CALC_TOKEN
from .test_part_day_leave import PartDayLeaveCase

_logger = logging.getLogger(__name__)


@tagged('post_install', '-at_install', 'attreview_v4a')
class TestCloseAfterLeave(PartDayLeaveCase):

    def setUp(self):
        super().setUp()
        if 'pb.time.pay' not in self.env:
            self.skipTest('The weekly Close needs pb_time_pay.')
        Rule = self.env['pb.attendance.rule'].sudo()
        Rule.search([]).write({'active': False})
        Rule.create({'name': 'DEMO grace', 'company_id': self.company.id, 'grace_in_minutes': 15,
                     'grace_out_minutes': 15, 'open_checkout_hours': 16})
        self.department = self.env['hr.department'].create({'name': 'DEMO floor', 'company_id': self.company.id})
        (self.employee | self.other).department_id = self.department
        monday = self.day - timedelta(days=self.day.weekday())
        self.ctx = (self.department.id, monday.isoformat(), '')

    def _saved(self, row):
        return row.pb_attendance_id._pb_policy_values()['late_minutes']

    def _close(self, employee=None):
        self.payload = self.env['pb.time.pay']._close_payload(*self.ctx)
        return [(r['kind'], r['minutes'], r['expected'], r['actual'], r['state'])
                for r in self.payload['late'] if r['employee_id'] == (employee or self.employee).id]

    def _open(self):
        return self.payload['late_stats']['open']

    def _confirm(self, key=None):
        key = key or '%s:%s:late' % (self.employee.id, self.day.isoformat())
        return self.env['pb.time.pay'].decide_late([key], 'confirmed', False, *self.ctx)['decided']

    def _confirmed_minutes(self):
        """What the late-minutes pay item can take."""
        return sum(self.env['pb.time.late'].sudo().search([
            ('employee_id', '=', self.employee.id), ('state', '=', 'confirmed')]).mapped('minutes'))

    def _reopen(self, packet):
        packet.write({'state': 'returned'})

    MORNING = [('late', 20, '13:00', '13:20', 'open')]

    # ------------------------------------------------------------ open week
    def test_morning_off_then_twenty_minutes_late(self):
        self._leave('am')
        row = self._clocked('13:20', '17:00')
        self.assertEqual((self._saved(row), row.pb_deduction_hours), (20, 1))
        self.assertEqual((self._close(), self._open()), (self.MORNING, 1))
        self.assertEqual(self._confirm(), 1)
        self.assertEqual(self._confirmed_minutes(), 20)
        self.assertEqual((self._close(), self._open()), ([('late', 20, '13:00', '13:20', 'confirmed')], 0))
        late = self.env['pb.time.late'].sudo().search([('employee_id', '=', self.employee.id)])
        self.assertEqual((late.expected_at, late.actual_at, late.from_day_result),
                         (self._at(self.day, '13:00'), self._at(self.day, '13:20'), True))

    def test_on_time_or_within_the_minutes_allowed(self):
        self._leave('am')
        self._clocked('13:00', '17:00')
        self._leave('am', employee=self.other)
        row = self._clocked('13:10', '17:00', self.other)
        self.assertEqual(self._saved(row), 10)
        self.assertEqual((self._close(), self._close(self.other), self._open()), ([], [], 0))

    def test_time_off_between_the_start_and_the_clock_in(self):
        # V5-B: the saved minutes no longer hold the time off, so the Close
        # shows them. Five minutes are within the minutes allowed.
        cases = [((9., 12.), '13:00', 60), ((8 + 5 / 60, 12.), '13:00', 5), ((10., 12.), '13:20', 140),
                 ((9., 11.), '11:10', 70)]
        for n, (part, arrived, saved) in enumerate(cases):
            day = self.day + timedelta(days=n)
            self._leave(part, day=day)
            self.assertAlmostEqual(self._saved(self._clocked(arrived, '17:00', day=day)), saved, msg=part)
        self.assertEqual((self._close(), self._open()), ([
            ('late', 60, '08:00', '13:00', 'open'), ('late', 140, '08:00', '13:20', 'open'),
            ('late', 70, '08:00', '11:10', 'open')], 3))

    def test_time_off_between_is_confirmed_and_paid_once(self):
        self._leave((9., 11.))
        row = self._clocked('11:10', '17:00')
        self.assertEqual((self._confirm(), self._confirm()), (1, 1))
        for close in (lambda: None, self._close_week):
            close()
            self.assertEqual(self._close(), [('late', 70, '08:00', '11:10', 'confirmed')])
            self.assertFalse(self.payload['late'][0]['changed'])
        slip = self.env['hr.payslip'].new({'employee_id': self.employee.id, 'date_from': self.day,
                                           'date_to': self.day + timedelta(days=6)})
        self.assertEqual(slip._pb_tp_late_rows({'late'}).mapped('minutes'), [self._saved(row)])

    def test_result_from_before_the_time_off_was_taken_out(self):
        self._leave((9., 11.))
        row = self._clocked('11:10', '17:00')
        proof = row.pb_attendance_id._pb_policy_values()
        proof.pop('leave_times')
        raw = json.dumps(dict(proof, late_minutes=190), sort_keys=True, ensure_ascii=False)
        row.with_context(_attendance_calc=_CALC_TOKEN).write({'pb_calculation_json': raw})
        row.pb_attendance_id.with_context(_attendance_calc=_CALC_TOKEN).write({'pb_policy_proof': raw})
        self.assertEqual((self._saved(row), self._close()), (190, []))
        self._cron()
        self.assertEqual(self._close(), [('late', 70, '08:00', '11:10', 'open')])

    def test_time_off_after_midnight_of_a_night_shift(self):
        night = self._evening(True, 22., 6., (4., 1.), 8., 'night')
        tomorrow = self.day + timedelta(days=1)
        leave = self._leave((.01, 1.), day=tomorrow)
        row = self._on(night, '22:00', '+06:00')
        self._tap('01:20', day=tomorrow)
        self._tap('06:00', day=tomorrow)
        row.action_recalculate()
        self.assertAlmostEqual(self._saved(row), 140)
        self.assertEqual(self._close(), [('late', 140, '22:00', '01:20', 'open')])
        self._decide(leave, 'refuse')
        self.assertNotIn(('late', 140, '22:00', '01:20', 'open'), self._close())

    AFTER = [('pm', '08:20', '12:00', 20), ((15., 17.), '08:20', '15:00', 20), ((9., 11.), '08:50', '17:00', 50),
             ((9., 11.), '08:59', '17:00', 59), ((9., 11.), '09:01', '17:00', 60)]

    def _after(self, employee=None, approve=True):
        leaves = self.env['hr.leave']
        for n, (part, first, last, saved) in enumerate(self.AFTER):
            day = self.day + timedelta(days=n)
            leaves |= self._leave(part, employee, day, approve=approve)
            row = self._clocked(first, last, employee, day)
            if approve:
                self.assertEqual(self._saved(row), saved, part)
        return leaves

    def test_time_off_after_the_clock_in_shows_the_minutes_of_the_day(self):
        self._after()
        self.assertEqual([r[1:4] for r in self._close() if r[0] == 'late'],
                         [(saved, '08:00', first) for _p, first, _l, saved in self.AFTER])
        self.assertEqual(self._open(), 5)
        self.assertFalse([r for r in self.payload['late'] if r['kind'] == 'early'], 'as before')

    def test_approved_week_gains_no_row_for_time_off_after_the_clock_in(self):
        self._after()
        packet = self._close_week()
        self.assertEqual((self._close(), self._open(), self._confirm()), ([], 0, 0))
        self._reopen(packet)
        self.assertEqual((len(self._close()), self._open()), (5, 5))

    def test_time_off_after_the_clock_in_that_is_not_approved(self):
        leaves = self._after(approve=False)
        first = [r[1:4] for r in self._close() if r[0] == 'late']
        self.assertEqual(first, [(m, '08:00', at) for m, at in ((20, '08:20'), (20, '08:20'), (50, '08:50'),
                                                                 (59, '08:59'), (61, '09:01'))])
        self.assertFalse([r for r in self.payload['late'] if 'from_day_result' in r])
        for leave in leaves:
            self._decide(leave, 'refuse')
        self.assertEqual([r[1:4] for r in self._close() if r[0] == 'late'], first)

    def test_time_off_after_the_clock_in_is_paid_once(self):
        self._leave((9., 11.))
        self._clocked('08:59', '17:00')
        self.assertEqual((self._confirm(), self._confirm(), self._confirmed_minutes()), (1, 1, 59))
        self._close_week()
        self.assertEqual(self._close(), [('late', 59, '08:00', '08:59', 'confirmed')])
        slip = self.env['hr.payslip'].new({'employee_id': self.employee.id, 'date_from': self.day,
                                           'date_to': self.day + timedelta(days=6)})
        self.assertEqual(slip._pb_tp_late_rows({'late'}).mapped('minutes'), [59])

    def test_night_shift_with_leave_after_midnight_and_the_clock_in(self):
        # The leave is on the next date; both rows of the evening stay.
        night = self._evening(True, 22., 6., (4., 1.), 8., 'night')
        tomorrow = self.day + timedelta(days=1)
        row = self._on(night, '22:00', '+06:00')
        self._tap('22:20')
        self._tap('05:00', day=tomorrow)
        row.action_recalculate()
        rows = [('early', 60, '06:00', '05:00', 'open'), ('late', 20, '22:00', '22:20', 'open')]
        self.assertEqual(self._close(), rows)
        self._leave((.01, 1.), day=tomorrow)
        self.assertEqual(self._close(), rows)

    def test_second_time_off_before_the_clock_in_is_not_lateness(self):
        self._leave((8., 9.))
        self._leave((10., 12.))
        row = self._clocked('13:00', '17:00')
        self.assertEqual(self._saved(row), 60)
        self.assertEqual((self._close(), self._open()), ([('late', 60, '09:00', '13:00', 'open')], 1))

    def test_second_time_off_after_the_clock_in_changes_nothing(self):
        self._leave((8., 9.))
        self._leave((15., 17.))
        self.assertEqual(self._saved(self._clocked('09:20', '15:00')), 20)
        self.assertEqual(self._close(), [('late', 20, '09:00', '09:20', 'open')])

    def _late(self):
        rows = [r for r in self._close() if r[0] == 'late']
        return rows, [r['changed'] for r in self.payload['late'] if r['kind'] == 'late']

    def test_minutes_confirmed_before_the_leave_was_approved(self):
        # Asked once more, though the minutes are the same: the decision then
        # stands when the week is approved.
        self._clocked('08:20', '12:00')
        self._confirm()
        self._leave('pm')
        self._cron()
        row = [('late', 20, '08:00', '08:20', 'confirmed')]
        self.assertEqual(self._late(), (row, [True]))
        self._confirm()
        for close in (lambda: None, self._close_week):
            close()
            self.assertEqual(self._late(), (row, [False]))

    def _slip_minutes(self):
        slip = self.env['hr.payslip'].new({'employee_id': self.employee.id, 'date_from': self.day,
                                           'date_to': self.day + timedelta(days=6)})
        return slip._pb_tp_late_rows({'late'}).mapped('minutes')

    def _raw(self):
        """The stored decisions, as the database holds them."""
        self.env['pb.time.late'].flush_model()
        self.env.cr.execute('SELECT * FROM pb_time_late WHERE employee_id=%s ORDER BY id', (self.employee.id,))
        return [{k: v for k, v in row.items() if k not in ('held_since_frozen', 'write_date', 'write_uid')}
                for row in self.env.cr.dictfetchall()]

    # ATTREVIEW V6: time off approved after the week was closed
    CONFIRMED = [('late', 20, '08:00', '08:20', 'confirmed')]
    KINDS = ('open', 'waiting', 'approved', 'locked')

    def _shut(self, kind):
        if kind == 'locked':
            return self._lock()
        if kind == 'open':
            return None
        packet = self._close_week()
        if kind == 'waiting':
            packet.write({'state': 'pending'})
        return packet

    def _each(self, kinds=KINDS):
        """Every kind of week, each from a clean start."""
        for kind in kinds:
            with self.env.cr.savepoint() as point:
                yield kind
                point.rollback()
            self.env.invalidate_all()
            self.kinds.clear()

    def _stands(self, rows=None):
        """The row reads as it was decided and is not open."""
        self.assertEqual((self._late(), self._open()), ((rows or self.CONFIRMED, [False]), 0))
        self.assertEqual(self.payload['late'][0]['decided_minutes'], (rows or self.CONFIRMED)[0][1])

    def _late_and_confirmed(self):
        row = self._clocked('08:20', '17:00')
        self._confirm()
        return row

    def test_leave_approved_after_the_week_was_closed(self):
        for part in ('am', 'pm', 'day', (8., 9.), (8.25, 10.)):
            for kind in self._each(('waiting', 'approved', 'locked')):
                self._late_and_confirmed()
                self._shut(kind)
                before = self._raw()
                self._leave(part)
                self._cron()
                self._stands()
                self.assertEqual((self._raw(), self._slip_minutes()), (before, [20]), part)

    def test_open_week_is_asked_once_more(self):
        self._late_and_confirmed()
        self._leave('am')
        self._cron()
        self.assertEqual((self._late()[1], self._open()), ([True], 1))
        self.assertEqual(self._confirm(), 1)
        self.assertNotEqual(self._confirmed_minutes(), 20)

    CLOSED = ('waiting', 'approved', 'locked')

    def _asked(self, msg=None, open_rows=1):
        """Shown as changed, counted open: the week cannot be locked."""
        changed = self._late()[1] or [r['changed'] for r in self.payload['late']]
        self.assertEqual((changed, self._open()), ([True], open_rows), msg)

    def _marked(self):
        return self.env['pb.time.late'].sudo().search([('employee_id', '=', self.employee.id)]).mapped('held_since_frozen')

    def test_leave_approved_while_the_week_was_open(self):
        # Nobody answers again and the week is sent in: it still asks.
        for part in ('am', 'pm', 'day', (8., 9.)):
            for cron in (True, False):
                with self.env.cr.savepoint() as point:
                    self._late_and_confirmed()
                    self._leave(part)
                    if cron:
                        self._cron()
                    self._asked(part)
                    packet = self._shut('waiting')
                    self._asked(part)
                    packet.write({'state': 'approved'})
                    self._asked(part)
                    self._shut('locked')
                    self._asked(part)
                    self.assertEqual(self._marked(), [False])
                    point.rollback()
                self.env.invalidate_all()
                self.kinds.clear()

    def test_open_leave_then_another_after_closing(self):
        # The first one was never answered; the second does not hide that.
        for kind in self._each(self.CLOSED):
            self._late_and_confirmed()
            self._leave((8., 9.))
            self._shut(kind)
            self._leave((9., 10.))
            self._asked()
            self.assertEqual(self._marked(), [False])

    def test_two_leaves_after_closing(self):
        for kind in self._each(self.CLOSED):
            self._late_and_confirmed()
            self._shut(kind)
            self._leave((8., 9.))
            self._leave('pm')
            self._stands()

    def test_reopened_and_sent_in_again(self):
        for kind in self._each(('waiting', 'approved')):
            self._late_and_confirmed()
            packet = self._shut(kind)
            self._leave('am')
            self._stands()
            packet.write({'state': 'returned'})
            self._asked('sent back')
            for state in ('pending', 'approved'):
                packet.write({'state': state})
                self._asked(state)

    def test_day_unlocked_and_locked_again(self):
        self._late_and_confirmed()
        lock = self._lock()
        self._leave('am')
        self._stands()
        lock.write({'state': 'open'})
        self._asked('unlocked')
        lock.write({'state': 'locked'})
        self._asked('locked again')
        lock.unlink()
        self._lock()
        self._asked('a new lock')

    def test_locked_while_the_week_is_with_somebody(self):
        # Closed all the time by one or the other: the decision stands.
        self._late_and_confirmed()
        packet = self._shut('approved')
        self._leave('am')
        lock = self._lock()
        self._stands()
        packet.write({'state': 'returned'})
        self._stands()
        packet.write({'state': 'approved'})
        lock.write({'state': 'open'})
        self._stands()
        packet.unlink()
        self._asked('nothing closes the day now')

    def test_leave_refused_after_it_was_held(self):
        for kind in self._each(self.CLOSED):
            self._late_and_confirmed()
            self._shut(kind)
            leave = self._leave('am')
            self._stands()
            self._decide(leave, 'refuse')
            self._stands()
        for kind in self._each(self.CLOSED):
            leave = self._leave((8., 12.))
            self._clocked('13:20', '17:00')
            self._confirm()
            self._shut(kind)
            self._leave((13., 13.25))
            self._stands([('late', 20, '13:00', '13:20', 'confirmed')])
            self._decide(leave, 'refuse')
            self._asked('the leave it was decided with is gone')

    def test_early_minutes_and_leave_from_an_open_week(self):
        for when in ('before', 'after'):
            for kind in self._each(self.CLOSED):
                self._clocked('08:00', '15:00')
                self._confirm('%s:%s:early' % (self.employee.id, self.day.isoformat()))
                if when == 'before':
                    self._leave('pm')
                self._shut(kind)
                if when == 'after':
                    self._leave('pm')
                rows = self._close()
                self.assertEqual((rows[0][:2], self.payload['late'][0]['changed'], self._open()),
                                 (('early', 0), True, 1) if when == 'before' else (('early', 120), False, 0))

    def test_leave_after_midnight_marks_the_evening_before(self):
        night = self._evening(True, 22., 6., (4., 1.), 8., 'night')
        tomorrow = self.day + timedelta(days=1)
        for kind in self._each(self.CLOSED):
            row = self._on(night, '22:00', '+06:00')
            self._tap('22:20')
            self._tap('06:00', day=tomorrow)
            row.action_recalculate()
            self.assertEqual(self._confirm(), 1)
            before = self._close()
            self.assertIn(('late', 20, '22:00', '22:20', 'confirmed'), before)
            self._shut(kind)
            self._leave((.01, 1.), day=tomorrow)
            self.assertEqual(self._marked(), [True])
            self.assertEqual((self._close(), self._late()[1]), (before, [False]))

    def test_leave_approved_as_it_is_created(self):
        for kind in self._each(('open',) + self.CLOSED):
            self._late_and_confirmed()
            self._shut(kind)
            self.env['hr.leave'].with_context(leave_skip_state_check=True).sudo().create({
                'employee_id': self.employee.id, 'holiday_status_id': self._kind('half_day').id, 'state': 'validate',
                'request_date_from': self.day, 'request_date_to': self.day,
                'request_date_from_period': 'am', 'request_date_to_period': 'am'})
            self.assertEqual(self._marked(), [kind != 'open'])
            if kind == 'open':
                self._asked()
            else:
                self._stands()

    def test_leave_that_was_split_is_not_a_new_approval(self):
        self._late_and_confirmed()
        first = self.day - timedelta(days=1) if self.day.weekday() else self.day
        leave = self._leave('day', day=first, last=self.day + timedelta(days=1))
        self._shut('approved')
        self._asked()
        leave._split_leaves(self.day, self.day + timedelta(days=1)) if first < self.day else leave._split_leaves(
            self.day + timedelta(days=1), self.day + timedelta(days=2))
        self.assertEqual(self._marked(), [False])

    def test_a_failure_never_stops_the_leave(self):
        self._late_and_confirmed()
        self._shut('approved')

        def broken(*_args):
            raise ValueError('DEMO')
        with patch.object(type(self.env['pb.time.pay']), '_reads_as_decided', broken), \
                self.assertLogs('odoo.addons.pb_time_pay.models.leave_hold', 'ERROR'):
            self.assertEqual(self._leave('am').state, 'validate')
        self._asked('shown as changed instead')

    def test_paid_minutes_can_be_marked(self):
        self._late_and_confirmed()
        self._shut('approved')
        with patch.object(type(self.env['pb.time.late']), '_compute_pay_state',
                          lambda rows: rows.update({'pay_state': 'paid'})):
            self.env.invalidate_all()
            self._leave('am')
            self.assertEqual(self._marked(), [True])

    def test_early_leave_and_a_later_afternoon_off(self):
        self._clocked('08:00', '15:00')
        self._confirm('%s:%s:early' % (self.employee.id, self.day.isoformat()))
        self._close_week()
        self._leave('pm')
        self.assertEqual((self._close(), self._open(), self.payload['late'][0]['changed']),
                         ([('early', 120, '17:00', '15:00', 'confirmed')], 0, False))

    def test_a_second_leave_after_minutes_decided_with_leave(self):
        for part in ((13., 13.5), (13., 15.), (15., 17.)):
            for kind in self._each(('waiting', 'approved', 'locked')):
                self._leave((8., 12.))
                self._clocked('13:20', '17:00')
                self._confirm()
                self._stands([('late', 20, '13:00', '13:20', 'confirmed')])
                self._shut(kind)
                self._leave(part)
                self._cron()
                self._stands([('late', 20, '13:00', '13:20', 'confirmed')])
                self.assertEqual(self._slip_minutes(), [20])

    def _correct(self, row, clock):
        """The clock time itself was corrected."""
        attendance = row.pb_attendance_id
        self.env.cr.execute('UPDATE hr_attendance SET check_in=%s WHERE id=%s',
                            (self._at(self.day, clock), attendance.id))
        attendance.invalidate_recordset(['check_in'])

    CORRECTED = {'09:00': ('late', 60, '08:00', '09:00', 'confirmed'), '08:00': ('late', 0, '', '', 'confirmed')}

    def test_a_corrected_clock_time_is_always_asked(self):
        for clock, seen in self.CORRECTED.items():
            for kind in self._each():
                self._correct(self._late_and_confirmed(), clock)
                self._shut(kind)
                self.assertEqual((self._late(), self._open()), (([seen], [True]), 1), clock)
                answered = self._confirm()
                if kind == 'locked':
                    self.assertEqual((answered, self._confirmed_minutes()), (0, 20))
                else:
                    self.assertEqual((answered, self._confirmed_minutes()), (1, seen[1]), 'the corrected minutes')

    def test_a_corrected_clock_time_and_later_leave_is_asked(self):
        for clock in self.CORRECTED:
            for part in ('am', 'pm'):
                for kind in self._each():
                    row = self._late_and_confirmed()
                    self._shut(kind)
                    self._correct(row, clock)
                    self._leave(part)
                    self.assertEqual((self._late()[1], self._open()), ([True], 1), (clock, part))

    def test_a_corrected_clock_time_after_minutes_decided_with_leave(self):
        for kind in self._each(('waiting', 'approved', 'locked')):
            self._leave((8., 12.))
            row = self._clocked('13:20', '17:00')
            self._confirm()
            self._shut(kind)
            self._correct(row, '14:00')
            self._leave((13., 13.5))
            self.assertEqual((self._late()[1], self._open()), ([True], 1))

    def test_other_minutes_allowed_and_later_leave_is_asked(self):
        self._late_and_confirmed()
        self._close_week()
        self.env['pb.attendance.rule'].sudo().search([]).grace_in_minutes = 30
        self._leave('am')
        self.assertEqual((self._late()[1], self._open()), ([True], 1))

    def test_a_deliberate_answer_in_a_closed_week_is_as_before(self):
        for leave in (False, True):
            for kind in self._each(('waiting', 'approved')):
                self._late_and_confirmed()
                self._shut(kind)
                if leave:
                    self._leave('am')
                    self._cron()
                key = '%s:%s:late' % (self.employee.id, self.day.isoformat())
                for state in ('excused', 'confirmed', 'confirmed'):
                    done = self.env['pb.time.pay'].decide_late([key], state, False, *self.ctx)
                    self.assertEqual((done['decided'], [(r['minutes'], r['state']) for r in self._raw()]),
                                     (1, [(20, state)]), 'never cleared to nothing')
                    self.assertEqual((self._late()[1], self._open()), ([False], 0))

    def test_undecided_minutes_of_an_approved_week_can_still_be_answered(self):
        self._clocked('08:20', '17:00')
        self._close_week()
        self.assertEqual((self._late(), self._open()), (([('late', 20, '08:00', '08:20', 'open')], [False]), 1))
        self.assertEqual((self._confirm(), self._confirmed_minutes()), (1, 20))
        self.assertEqual((self._late(), self._open()), ((self.CONFIRMED, [False]), 0))

    def test_day_without_leave_stays_as_it_was(self):
        self._clocked('08:20', '16:40')
        self.assertEqual(self._close(), [('early', 20, '17:00', '16:40', 'open'),
                                         ('late', 20, '08:00', '08:20', 'open')])
        self.assertFalse([r for r in self.payload['late'] if 'from_day_result' in r])
        self._confirm()
        self.assertFalse(self.env['pb.time.late'].sudo().search([
            ('employee_id', '=', self.employee.id)]).from_day_result)

    def test_night_shift_with_leave_until_midnight(self):
        night = self._evening(True, 22., 6., (4., 1.), 8., 'night')
        self._leave((22., 24.))
        row = self._on(night, '22:00', '+06:00')
        self._tap('00:20', day=self.day + timedelta(days=1))
        self._tap('06:00', day=self.day + timedelta(days=1))
        row.action_recalculate()
        self.assertEqual(self._saved(row), 20)
        # the clock-out in the morning belongs to the next day, as before
        self.assertEqual(self._close(), [('late', 20, '00:00', '00:20', 'open'),
                                         ('early', 660, '17:00', '06:00', 'open')])
        self.assertEqual([r['date'] for r in self.payload['late']],
                         [str(self.day), str(self.day + timedelta(days=1))])

    # ------------------------------------------- days that are not lateness
    def test_whole_day_off_in_hours_is_a_clash_not_lateness(self):
        self._leave((8., 17.))
        row = self._clocked('13:20', '17:00')
        self.assertEqual(self._saved(row), 320)
        self.assertEqual(self._close(), [])

    def test_public_holiday_shows_nothing(self):
        self.env['resource.calendar.leaves'].create({
            'name': 'DEMO holiday', 'company_id': self.company.id, 'calendar_id': False, 'time_type': 'leave',
            'date_from': self._at(self.day, '00:00'), 'date_to': self._at(self.day, '23:59')})
        self._leave('am')
        row = self._clocked('13:20', '17:00')
        self.assertEqual(self._saved(row), 320)
        self.assertEqual(self._close(), [])

    # -------------------------------------------- 1. signed-off or locked
    def test_approved_week_gains_no_row_for_time_off_after_the_start(self):
        self._leave((9., 11.))
        self._clocked('11:10', '17:00')
        packet = self._close_week()
        self.assertEqual((self._close(), self._open(), self._confirm()), ([], 0, 0))
        self._reopen(packet)
        self.assertEqual(self._close(), [('late', 70, '08:00', '11:10', 'open')])

    def _closed_day_gains_nothing(self, close, reopen):
        self._leave('am')
        self.assertEqual(self._saved(self._clocked('13:20', '17:00')), 20)
        state = close()
        self.assertEqual((self._close(), self._open()), ([], 0))
        self.assertEqual((self._confirm(), self._confirmed_minutes()), (0, 0))
        reopen(state)
        self.assertEqual((self._close(), self._open()), (self.MORNING, 1))

    def _lock(self):
        return self.env['pb.wf.lock'].sudo().create({'company_id': self.company.id, 'date': self.day})

    def test_approved_week_gains_no_row(self):
        self._closed_day_gains_nothing(self._close_week, self._reopen)

    def test_locked_day_gains_no_row(self):
        self._closed_day_gains_nothing(self._lock, lambda lock: lock.write({'state': 'open'}))

    def test_week_waiting_for_approval_gains_no_row(self):
        def close():
            packet = self._close_week()
            self.env.cr.execute("UPDATE pb_timesheet_packet SET state='pending' WHERE id=%s", (packet.id,))
            packet.invalidate_recordset()
            return packet
        self._closed_day_gains_nothing(close, self._reopen)

    def test_minutes_confirmed_while_open_stay_confirmed(self):
        self._leave('am')
        self._clocked('13:20', '17:00')
        self._confirm()
        for close in (self._close_week, self._lock):
            close()
            self.assertEqual((self._close(), self._open()), ([('late', 20, '13:00', '13:20', 'confirmed')], 0))
            self.assertFalse(self.payload['late'][0]['changed'])
            self.assertEqual(self._confirmed_minutes(), 20)

    # ------------------------------------- 2. a result that no longer fits
    FROM_START = [('late', 320, '08:00', '13:20', 'open')]

    def test_leave_approved_after_the_calculation(self):
        leave = self._leave('am', approve=False)
        row = self._clocked('13:20', '17:00')
        self.assertEqual(self._close(), self.FROM_START)
        self._decide(leave)
        self.assertEqual((self._saved(row), self._close()), (320, []))
        self._cron()
        self.assertEqual((self._saved(row), self._close()), (20, self.MORNING))

    def test_leave_refused_or_cancelled_after_the_calculation(self):
        for state in ('refuse', 'cancel'):
            leave = self._leave('am')
            row = self._clocked('13:20', '17:00') if state == 'refuse' else row
            self._cron()
            self.assertEqual((self._saved(row), self._close()), (20, self.MORNING))
            self._decide(leave, state)
            self.assertEqual((self._saved(row), self._close()), (20, self.FROM_START), state)
            self._cron()
            self.assertEqual((self._saved(row), self._close()), (320, self.FROM_START), state)

    def test_leave_refused_after_the_week_was_approved(self):
        leave = self._leave('am')
        row = self._clocked('13:20', '17:00')
        self._close_week()
        self._decide(leave, 'refuse')
        self.assertEqual((self._saved(row), self._close()), (20, self.FROM_START))

    def test_leave_made_shorter_after_the_calculation(self):
        leave = self._leave((8., 12.))
        row = self._clocked('13:20', '17:00')
        self.assertEqual((self._saved(row), self._close()), (20, self.MORNING))
        self._change(leave, request_hour_to=10.)
        self.assertEqual((self._saved(row), self._close()), (20, []))
        self._cron()
        self.assertEqual((self._saved(row), self._close()), (200, [('late', 200, '10:00', '13:20', 'open')]))

    # ---------------------------------------------------------- 4. queries
    def _queries(self):
        self.env.flush_all()
        self.env.invalidate_all()
        before = self.env.cr.sql_log_count
        _rows, late = self.env['pb.time.pay']._week(self.employee | self.other, self.day, self.day + timedelta(days=6))
        return self.env.cr.sql_log_count - before, sum(1 for r in late if r.get('from_day_result'))

    def test_queries_do_not_grow_with_the_days(self):
        days = [(person, self.day + timedelta(days=n)) for n in range(5) for person in (self.employee, self.other)]
        rows = {}
        for person, day in days:
            rows[person, day] = self._clocked('13:20', '17:00', person, day)
        self._queries()         # fills what is read once per server
        counts = {}
        for number, (person, day) in enumerate(days, 1):
            self._leave('am' if number % 4 else (8., 12.), employee=person, day=day)
            rows[person, day].action_recalculate()
            counts[number], found = self._queries()
            self.assertEqual(found, number)
        self.assertEqual(len({counts[n] for n in range(2, 11)}), 1, counts)
        self.assertLessEqual(counts[10] - counts[1], 1, counts)
        _logger.info('Close queries by days with part-day leave: %s', counts)

    def test_queries_do_not_grow_with_the_held_rows(self):
        days = [(person, self.day + timedelta(days=n)) for n in range(5) for person in (self.employee, self.other)]
        for person, day in days:
            self._clocked('08:20', '17:00', person, day)
            self._confirm('%s:%s:late' % (person.id, day.isoformat()))
        for person in (self.employee, self.other):
            self._close_week(person)
        counts = {}
        for number, (person, day) in enumerate(days, 1):
            self._leave('am', employee=person, day=day)
            self.env['pb.time.pay']._close_payload(*self.ctx)
            self.env.flush_all()
            self.env.invalidate_all()
            before = self.env.cr.sql_log_count
            stats = self.env['pb.time.pay']._close_payload(*self.ctx)['late_stats']
            counts[number] = self.env.cr.sql_log_count - before
            self.assertEqual((stats['open'], stats['minutes_confirmed']), (0, 200))
        self.assertEqual(len({counts[n] for n in range(2, 11)}), 1, counts)

    def test_same_answer_as_the_attendance_rules(self):
        """The batched check gives what `_pb_leave_now` gives per day."""
        # a second break 13:00-13:30 from the work rules moves the due time
        self._rules(capture_after_hours=2, overtime_breaks=[{'start': '13:00', 'minutes': 30}])
        TP, seen = type(self.env['pb.time.pay']), []
        fits = TP._leave_fits

        def spy(model, shift, leaves, saved, rules):
            answer = fits(model, shift, leaves, saved, rules)
            self.assertEqual(len(rules), 1)
            now = shift._pb_leave_now(saved['first'])
            self.assertEqual(answer[0], now == shift._pb_leave_saved(saved))
            seen.append(answer[0])
            return answer
        parts = ('am', 'pm', (8., 10.), (10., 12.), (8., 12.))
        rows = []
        for n, part in enumerate(parts):
            day = self.day + timedelta(days=n)
            for person in (self.employee, self.other):
                # one leave approved before the calculation, one after
                leave = self._leave(part, person, day, approve=person == self.employee)
                rows.append(self._clocked('13:20', '17:00', person, day))
                if person == self.other:
                    self._decide(leave)
        with patch.object(TP, '_leave_fits', spy):
            self._close()
        # fits, approved before the calculation: am, pm (the clock-in is after
        # the break, inside the afternoon off), 8-10, 10-12 and 8-12
        self.assertEqual((len(seen), seen.count(True), seen.count(False)), (10, 5, 5))
