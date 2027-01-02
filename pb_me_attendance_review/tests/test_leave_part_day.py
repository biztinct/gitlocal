"""ATTREVIEW V3-B: a half day or some hours from the "On leave" choice."""
import logging
from datetime import datetime, timedelta

from odoo import Command, fields
from odoo.exceptions import AccessError, UserError
from odoo.tests.common import tagged

from . import test_review

_logger = logging.getLogger(__name__)


class PartDayWorld(test_review.TestPortalReview):
    """The fixture of test_review without running its tests again."""


# Only this file's tests run here; test_review.py already runs its own.
for _name in [n for n in dir(test_review.TestPortalReview) if n.startswith('test_')]:
    setattr(PartDayWorld, _name, None)


@tagged('post_install', '-at_install')
class TestLeavePartDay(PartDayWorld):

    def world(self, clocked=None, independent=False):
        """leave_world plus an hour kind and a whole-day kind, on a plain
        08:00-17:00 calendar in the shift's zone. `clocked`: hours of the
        clock records on the day (none by default)."""
        self.leave_world(independent=independent)
        zone = 'Asia/Ho_Chi_Minh'
        calendar = self.env['resource.calendar'].create(dict(
            name='Part day hours', tz=zone, company_id=self.env.company.id,
            attendance_ids=[Command.clear()] + [Command.create(dict(
                name='%s %s' % (day, period), dayofweek=str(day), hour_from=a, hour_to=b, day_period=period))
                for day in range(5) for a, b, period in ((8, 12, 'morning'), (13, 17, 'afternoon'))]))
        self.employee.write(dict(resource_calendar_id=calendar.id, tz=zone))
        Kind = self.env['hr.leave.type']
        self.hours = Kind.create(dict(name='Review hours', requires_allocation=False, request_unit='hour',
                                      leave_validation_type='both', company_id=self.env.company.id))
        self.whole = Kind.create(dict(name='Review whole', requires_allocation=False, request_unit='day',
                                      leave_validation_type='both', company_id=self.env.company.id))
        midnight = datetime.combine(self.day, datetime.min.time())
        for number, hour in enumerate(clocked or []):
            self.env['pb.clock.connector.event'].sudo().create(dict(
                connector_id=self.connector.id, row_hash='part-day-%s' % number, state='ready',
                user_code=self.employee.barcode, punch_local=midnight + timedelta(hours=hour), raw_json='{}'))

    def ask(self, op, kind, service=None, **extra):
        service = self.review if service is None else service  # an empty recordset is falsy
        return service._handle(dict(dict(op=op, id=self.roster.id, type=kind.id, note='',
                                         version=self.leave_detail(service)['version']), **extra))

    def options(self):
        return self.review._handle(dict(op='leave_options', id=self.roster.id))

    def refused(self, code, kind, **extra):
        """Both the preview and the real send say no, with the same key."""
        for op in ('leave_preview', 'leave'):
            with self.assertRaises(UserError) as caught:
                self.ask(op, kind, **extra)
            self.assertEqual(caught.exception.pb_code, code)
            self.assertNotIn('odoo', str(caught.exception).lower())
        self.assertFalse(self.the_leave())

    def half(self, part):
        self.world()
        preview = self.ask('leave_preview', self.kind, part=part)
        self.assertEqual((preview['amount'], preview['unit'], preview['part']),
                         (.5, 'day', part))
        self.assertFalse(self.the_leave(), 'the dry run leaves nothing behind')
        self.ask('leave', self.kind, part=part)
        leave = self.the_leave()
        self.assertEqual((leave.state, leave.employee_id, leave.request_date_from, leave.request_date_to),
                         ('confirm', self.employee, self.day, self.day))
        self.assertEqual((leave.request_date_from_period, leave.request_date_to_period), (part, part))
        self.assertEqual(leave.number_of_days, .5)
        self.assertEqual(leave.approval_request_id.state, 'pending')

    def test_half_day_morning(self):
        self.half('am')

    def test_half_day_afternoon(self):
        self.half('pm')

    def test_hours(self):
        self.world()
        preview = self.ask('leave_preview', self.hours, part='hours', hour_from=13, hour_to=16.25)
        self.assertEqual((preview['amount'], preview['unit'], preview['hours'], preview['waits']),
                         (3.25, 'hour', [13, 16.25], False))
        self.ask('leave', self.hours, part='hours', hour_from=13, hour_to=16.25)
        leave = self.the_leave()
        self.assertEqual((leave.state, leave.request_hour_from, leave.request_hour_to), ('confirm', 13, 16.25))
        self.assertEqual(leave.employee_id, self.employee)

    def test_options_carry_units_and_times(self):
        self.world()
        options = self.options()
        self.assertTrue(options['whole'])
        units = {k['id']: k['unit'] for k in options['kinds']}
        self.assertEqual([units[k.id] for k in (self.kind, self.hours, self.whole)], ['half_day', 'hour', 'day'])
        self.assertEqual(options['times'], dict(shift=[7.5, 20.5], fill=[7.5, 20.5]))

    def test_part_must_fit_the_kind(self):
        self.world()
        self.refused('only_whole', self.whole, part='am')
        self.refused('only_whole', self.whole, part='hours', hour_from=13, hour_to=15)
        self.refused('only_half', self.kind, part='hours', hour_from=13, hour_to=15)
        self.refused('only_hours', self.hours, part='full')
        self.refused('only_hours', self.hours)
        self.refused('only_hours', self.hours, part='pm')
        self.refused('choose_part', self.kind, part='evening')

    def test_hours_are_checked(self):
        self.world()
        for bad in (dict(), dict(hour_from=15, hour_to=13), dict(hour_from=13, hour_to=13),
                    dict(hour_from='13', hour_to=15), dict(hour_from=-1, hour_to=15),
                    dict(hour_from=13, hour_to=25), dict(hour_from=True, hour_to=15),
                    dict(hour_from=13, hour_to=float('nan'))):
            self.refused('bad_hours', self.hours, part='hours', **bad)
        self.refused('quarter', self.hours, part='hours', hour_from=13.1, hour_to=15)
        self.refused('outside_shift', self.hours, part='hours', hour_from=6, hour_to=9)
        self.refused('outside_shift', self.hours, part='hours', hour_from=19, hour_to=21)
        # inside the shift, but the work calendar has no hours then
        self.refused('not_working_part', self.hours, part='hours', hour_from=18, hour_to=19)

    def test_whole_day_stays_as_it_was(self):
        self.world()
        result = self.ask('leave', self.kind)
        self.assertTrue(result['waits'])
        leave = self.the_leave()
        self.assertEqual((leave.request_date_from_period, leave.request_date_to_period), ('am', 'pm'))
        self.assertEqual(self.flags()[0]['lv'], 'wait')
        self.assertEqual(self.leave_detail(self.review)['leave_part'], [])

    def test_hours_over_the_whole_shift_wait_and_clear_the_day(self):
        self.world()
        self.assertTrue(self.ask('leave', self.hours, part='hours', hour_from=7.5, hour_to=20.5)['waits'])
        self.assertEqual(self.flags()[0]['lv'], 'wait')
        leave = self.the_leave()
        self.decide(leave, self.manager, 'approve')
        self.decide(leave, self.officer, 'approve')
        self.assertEqual((leave.state, self.flags()), ('validate', []))

    def test_clocked_day_refuses_every_part(self):
        # A short day, one record, a full day: never offered, always the
        # same refusal as for a whole day.
        self.world(clocked=[7.5])
        for more in (None, 12.1, 20.5):
            if more:
                self.env['pb.clock.connector.event'].sudo().create(dict(
                    connector_id=self.connector.id, row_hash='more-%s' % more, state='ready',
                    user_code=self.employee.barcode, raw_json='{}',
                    punch_local=datetime.combine(self.day, datetime.min.time()) + timedelta(hours=more)))
            self.assertFalse(self.leave_detail(self.review)['can_leave'])
            self.assertEqual(self.options()['problem_code'], 'has_clock')
            for kind, asked in ((self.whole, {}), (self.kind, {}), (self.kind, dict(part='am')),
                                (self.kind, dict(part='pm')),
                                (self.hours, dict(part='hours', hour_from=13, hour_to=15))):
                self.refused('has_clock', kind, **asked)

    def test_day_stays_in_review_and_approval_does_not_excuse_it(self):
        self.world()
        before = self.leave_detail(self.review)
        state = self.sheet()['state']
        self.assertFalse(self.ask('leave', self.kind, part='pm')['waits'])
        flag = self.flags()[0]
        self.assertEqual((flag['status'], flag['lv'], self.sheet()['state']), (0, '', state))
        day = self.leave_detail(self.review)
        self.assertNotEqual(day['version'], before['version'])
        self.assertEqual((day['pending'], day['leave'], day['can_leave']), (False, None, True))
        self.assertEqual(day['leave_part'], [dict(part='pm', kind='Review leave', state='waiting')])
        self.assertEqual((day['log'][0]['action'], day['log'][0]['part']), ('leave', dict(part='pm', kind='Review leave')))
        leave = self.the_leave()
        self.decide(leave, self.manager, 'approve')
        self.decide(leave, self.officer, 'approve')
        self.assertEqual(leave.state, 'validate')
        self.assertFalse(self.roster._pb_excused_dates())
        self.assertEqual(self.flags()[0]['status'], 0)
        self.assertEqual(self.leave_detail(self.review)['leave_part'][0]['state'], 'approved')

    def test_day_can_still_be_saved_after_a_part_request(self):
        # The clock records arrive after the request: the day is saved as usual.
        self.world()
        self.ask('leave', self.kind, part='pm')
        midnight = datetime.combine(self.day, datetime.min.time())
        for hour in (7.5, 12.1):
            self.env['pb.clock.connector.event'].sudo().create(dict(
                connector_id=self.connector.id, row_hash='late-%s' % hour, state='ready',
                user_code=self.employee.barcode, punch_local=midnight + timedelta(hours=hour), raw_json='{}'))
        self.review._handle(dict(self.proposal(self.review), op='save'))
        self.assertEqual(self.flags()[0]['status'], 2)
        day = self.leave_detail(self.review)
        self.assertFalse(day['can_leave'])
        self.assertEqual(day['leave_part'][0]['part'], 'pm')

    def test_refused_part_day(self):
        self.world()
        self.ask('leave', self.hours, part='hours', hour_from=13, hour_to=15)
        self.decide(self.the_leave(), self.manager, 'reject')
        day = self.leave_detail(self.review)
        self.assertEqual(day['leave_part'], [dict(part='hours', hour_from=13, hour_to=15, kind='Review hours',
                                                  state='refused')])
        self.assertEqual([line['action'] for line in day['log']], ['leave_refused', 'leave'])

    def test_part_request_does_not_keep_a_counted_day_in_review(self):
        # The calculator clears the day later: the leave step alone must not
        # hold it on the review list.
        self.world()
        self.ask('leave', self.kind, part='pm')
        self.env.cr.execute("UPDATE hr_shift_planning SET pb_calculation_status = %s WHERE id = %s",
                            ['In timesheets; attendance and overtime approval required', self.roster.id])
        self.item.write({'state': 'done', 'note': False})
        self.roster.invalidate_recordset()
        self.assertEqual(self.flags(), [])

    def test_second_request(self):
        self.world()
        self.ask('leave', self.kind, part='pm')
        # whole days and whole-day kinds are gone; another part is fine
        options = self.options()
        self.assertEqual((options['problem'], options['whole'], options['partly']), ('', False, True))
        self.assertNotIn(self.whole.id, [k['id'] for k in options['kinds']])
        for kind, asked, code in ((self.kind, dict(part='full'), 'overlap'),
                                  (self.kind, dict(part='pm'), 'overlap_part'),
                                  (self.hours, dict(part='hours', hour_from=14, hour_to=15), 'overlap_part')):
            with self.assertRaises(UserError) as caught:
                self.ask('leave', kind, **asked)
            self.assertEqual(caught.exception.pb_code, code)
            self.assertNotIn('\n', str(caught.exception))
        self.ask('leave', self.hours, part='hours', hour_from=8, hour_to=10)
        parts = self.leave_detail(self.review)['leave_part']
        self.assertEqual([p['part'] for p in parts], ['hours', 'pm'])

    def test_not_enough_hours_left(self):
        self.world()
        kind = self.env['hr.leave.type'].create(dict(name='Counted half', requires_allocation=True,
            request_unit='half_day', leave_validation_type='both', company_id=self.env.company.id))
        self.env['hr.leave.allocation'].create(dict(name='Half a day', holiday_status_id=kind.id,
            employee_id=self.employee.id, number_of_days=.5, date_from=self.day.replace(month=1, day=1),
            )).action_approve()
        self.refused('not_enough', kind)
        preview = self.ask('leave_preview', kind, part='am')
        self.assertEqual((preview['amount'], preview['after']), (.5, 0))

    def test_hour_balance_is_in_hours(self):
        self.world()
        kind = self.env['hr.leave.type'].create(dict(name='Counted hours', requires_allocation=True,
            request_unit='hour', leave_validation_type='both', company_id=self.env.company.id))
        self.env['hr.leave.allocation'].create(dict(name='One day', holiday_status_id=kind.id,
            employee_id=self.employee.id, number_of_days=1, date_from=self.day.replace(month=1, day=1),
            )).action_approve()
        left = next(k['left'] for k in self.options()['kinds'] if k['id'] == kind.id)
        self.assertEqual(left, 8)
        preview = self.ask('leave_preview', kind, part='hours', hour_from=13, hour_to=15)
        self.assertEqual((preview['amount'], preview['after'], preview['unit']), (2, left - 2, 'hour'))

    def extra(self, hours, unit='hour'):
        """A kind paid for with extra hours worked, and that many approved
        extra hours for the person."""
        Kind = self.env['hr.leave.type']
        if 'overtime_deductible' not in Kind._fields:
            self.skipTest('Extra hours as time off need hr_holidays_attendance.')
        if hours:
            self.worked(hours)
        return Kind.create(dict(name='Review extra ' + unit, requires_allocation=False, request_unit=unit,
            leave_validation_type='both', company_id=self.env.company.id, overtime_deductible=True))

    def worked(self, hours):
        self.env['hr.attendance.overtime.line'].sudo().create(dict(employee_id=self.employee.id, date=self.day,
            duration=hours, manual_duration=hours, status='approved', compensable_as_leave=True))

    def card(self, kind):
        return next(k for k in self.options()['kinds'] if k['id'] == kind.id)

    def test_extra_hours_kind_with_nothing_left(self):
        # The card used to say "Not counted" and the preview "no days left".
        self.world()
        kind = self.extra(0)
        card = self.card(kind)
        self.assertEqual((card['counted'], card['left'], card['left_unit'], card['unit']), (True, 0, 'hour', 'hour'))
        self.refused('no_hours', kind, part='hours', hour_from=13, hour_to=15)

    def test_extra_hours_kind_with_some_left(self):
        self.world()
        kind = self.extra(3)
        self.assertEqual((self.card(kind)['counted'], self.card(kind)['left']), (True, 3))
        self.refused('not_enough_hours', kind, part='hours', hour_from=13, hour_to=17)
        preview = self.ask('leave_preview', kind, part='hours', hour_from=13, hour_to=15)
        self.assertEqual((preview['amount'], preview['counted'], preview['after'], preview['unit']),
                         (2, True, 1, 'hour'))
        self.ask('leave', kind, part='hours', hour_from=13, hour_to=15)
        self.assertEqual(self.the_leave().number_of_hours, 2)
        self.assertEqual(self.card(kind)['left'], 1, 'a waiting request is already taken out')

    def test_extra_hours_kind_in_days_speaks_in_hours(self):
        self.world()
        kind = self.extra(5, 'day')
        card = self.card(kind)
        self.assertEqual((card['counted'], card['left'], card['left_unit'], card['unit']), (True, 5, 'hour', 'day'))
        self.refused('not_enough_hours', kind)
        self.worked(3)
        self.assertEqual(self.ask('leave_preview', kind)['amount'], 1)

    def test_refusal_of_the_leave_rules_themselves(self):
        # Should the rules refuse although hours were seen just before.
        self.world()
        kind = self.extra(3)
        refusal = UserError('The employee does not have enough extra hours to request this leave.')
        for kind, code in ((kind, 'not_enough_hours'), (self.hours, 'no_hours'), (self.whole, 'no_days')):
            self.assertEqual(self.review._leave_plain(refusal, self.employee, kind).code, code)

    def test_other_kinds_keep_their_card(self):
        self.world()
        cards = {k['id']: (k['counted'], k['left']) for k in self.options()['kinds']}
        self.assertEqual([cards[k.id] for k in (self.kind, self.hours, self.whole)], [(False, None)] * 3)

    def test_hour_allowance_used_up_is_said_in_hours(self):
        self.world()
        kind = self.env['hr.leave.type'].create(dict(name='Counted hours', requires_allocation=True,
            request_unit='hour', leave_validation_type='both', company_id=self.env.company.id))
        self.env['hr.leave.allocation'].create(dict(name='One hour', holiday_status_id=kind.id,
            employee_id=self.employee.id, number_of_days=.125, date_from=self.day.replace(month=1, day=1),
            )).action_approve()
        self.refused('not_enough_hours', kind, part='hours', hour_from=13, hour_to=15)
        self.ask('leave', kind, part='hours', hour_from=13, hour_to=14)
        with self.assertRaises(UserError) as caught:
            self.ask('leave_preview', kind, part='hours', hour_from=15, hour_to=16)
        self.assertEqual(caught.exception.pb_code, 'no_hours')

    def test_out_of_scope_employee(self):
        self.world()
        other = self.employee.copy({'name': 'Another worker', 'barcode': '88123477', 'parent_id': False})
        row = self.roster.copy({'employee_id': other.id})
        for op in ('leave_options', 'leave_preview', 'leave'):
            with self.assertRaises(AccessError):
                self.team._handle(dict(op=op, id=row.id, type=self.kind.id, part='am'))
        self.assertFalse(self.env['hr.leave'].search([('employee_id', '=', other.id)]))

    def test_team_manager_marks_their_own_step(self):
        self.world()
        preview = self.ask('leave_preview', self.kind, self.team, part='pm')
        self.assertEqual((preview['self_step'], preview['names']), (True, 'Leave officer'))
        self.ask('leave', self.kind, self.team, part='pm')
        request = self.the_leave().approval_request_id.sudo()
        self.assertEqual((request.state, request.decision_ids.user_id, request.decision_ids.action),
                         ('pending', self.manager, 'approve'))
        self.assertFalse(request.decision_ids.filtered('exception_grant_id'))

    def test_night_shift_hours_stop_at_midnight(self):
        self.world()
        # 22:00-06:00: move only the planned times of the row.
        start = fields.Datetime.to_datetime(self.start) + timedelta(hours=14.5)
        self.env.cr.execute('UPDATE hr_shift_planning SET start_datetime = %s, end_datetime = %s WHERE id = %s',
                            [start, start + timedelta(hours=8), self.roster.id])
        self.roster.invalidate_recordset()
        self.assertEqual(self.options()['times'], dict(shift=[22, 30], fill=[22, 24]))
        self.refused('after_midnight', self.hours, part='hours', hour_from=1, hour_to=3)

    # ------------------------------------------------ after the second check
    def clock(self, *hours):
        midnight = datetime.combine(self.day, datetime.min.time())
        for hour in hours:
            self.env['pb.clock.connector.event'].sudo().create(dict(
                connector_id=self.connector.id, row_hash='clock-%s' % hour, state='ready',
                user_code=self.employee.barcode, punch_local=midnight + timedelta(hours=hour), raw_json='{}'))

    def move_shift(self, start, hours):
        """Plan the row at `start` (hours on the shift's clock), and give the
        work calendar the same hours."""
        first = self.start + timedelta(hours=start - 7.5)
        self.env.cr.execute('UPDATE hr_shift_planning SET start_datetime = %s, end_datetime = %s WHERE id = %s',
                            [first, first + timedelta(hours=hours), self.roster.id])
        self.roster.invalidate_recordset()
        self.employee.resource_calendar_id.write(dict(attendance_ids=[Command.clear()] + [Command.create(dict(
            name=str(day), dayofweek=str(day), hour_from=start, hour_to=start + hours, day_period='morning'))
            for day in range(5)]))

    def approve(self, leave):
        self.decide(leave, self.manager, 'approve')
        self.decide(leave, self.officer, 'approve')
        self.assertEqual(leave.state, 'validate')

    def midnight_shift(self, start):
        self.world()
        self.move_shift(start, 8)
        fill = self.options()['times']['fill']
        self.assertEqual(fill, [start, start + 8])
        asked = dict(part='hours', hour_from=fill[0], hour_to=fill[1])
        self.assertTrue(self.ask('leave_preview', self.hours, **asked)['waits'])
        self.assertTrue(self.ask('leave', self.hours, **asked)['waits'])
        self.assertEqual((self.flags()[0]['status'], self.flags()[0]['lv']), (1, 'wait'))
        self.approve(self.the_leave())
        self.assertEqual(self.flags(), [])

    def test_shift_ending_at_midnight_clears(self):
        self.midnight_shift(16)

    def test_shift_starting_at_midnight_clears(self):
        self.midnight_shift(0)

    def test_hours_keep_their_instant_in_another_zone(self):
        self.world()
        self.employee.resource_calendar_id.tz = 'Asia/Tokyo'
        self.employee.tz = 'Asia/Tokyo'
        self.ask('leave', self.hours, part='hours', hour_from=10, hour_to=12)
        leave = self.the_leave()
        # 10:00 in Vietnam is 12:00 in Tokyo; the leave says so, at that instant
        self.assertEqual((leave.request_hour_from, leave.request_hour_to), (12, 14))
        midnight = self.start - timedelta(hours=7.5)
        self.assertEqual((leave.date_from, leave.date_to),
                         (midnight + timedelta(hours=10), midnight + timedelta(hours=12)))
        shown = self.leave_detail(self.review)['leave_part'][0]
        self.assertEqual((shown['hour_from'], shown['hour_to']), (10, 12))

    def test_hours_on_two_dates_in_another_zone_are_refused(self):
        self.world()
        self.employee.resource_calendar_id.tz = 'Pacific/Auckland'
        self.employee.tz = 'Pacific/Auckland'
        self.refused('other_zone', self.hours, part='hours', hour_from=17, hour_to=20)

    def test_deleted_part_day_leave_does_not_reopen_the_day(self):
        self.world()
        self.ask('leave', self.kind, part='pm')
        self.env.cr.execute("UPDATE hr_shift_planning SET pb_calculation_status = %s WHERE id = %s",
                            ['In timesheets; attendance and overtime approval required', self.roster.id])
        note = self.item.note
        self.item.write({'state': 'done', 'note': False})
        self.roster.invalidate_recordset()
        self.assertEqual(self.flags(), [])
        self.env.cr.execute('DELETE FROM hr_leave WHERE id = %s', [self.the_leave().id])
        self.env.invalidate_all()
        self.assertFalse(self.review._history(self.roster).leave_id)
        self.assertEqual(self.flags(), [])
        # still flagged for another reason: the line stays, as cancelled
        self.env.cr.execute('UPDATE hr_shift_planning SET pb_calculation_status = NULL WHERE id = %s', [self.roster.id])
        self.roster.invalidate_recordset()
        self.item.write({'state': 'review', 'note': note})
        day = self.leave_detail(self.review)
        self.assertEqual(day['leave'], None)
        self.assertEqual(day['leave_part'], [dict(part='pm', kind='Review leave', state='cancelled')])

    def test_morning_and_afternoon_clear_the_day_together(self):
        self.world()
        self.assertFalse(self.ask('leave', self.kind, part='am')['waits'])
        morning = self.the_leave()
        self.assertEqual(self.flags()[0]['status'], 0)
        self.assertTrue(self.ask('leave', self.kind, part='pm')['waits'])
        afternoon = self.the_leave() - morning

        def waits(person):
            self.assertEqual((self.flags()[0]['status'], self.flags()[0]['lv']), (1, 'wait'))
            self.assertEqual(self.sheet()['state'], 'wait')
            day = self.leave_detail(self.review)
            self.assertEqual((day['pending'], day['can_leave'], day['leave']['state'], day['leave']['waiting_for']),
                             (True, False, 'wait', person))
        waits('Review supervisor')
        self.approve(afternoon)
        waits('Review supervisor')
        self.assertFalse(self.roster._pb_excused_dates())
        self.approve(morning)
        self.assertEqual(self.roster._pb_excused_dates(), {self.roster.id: 'leave'})
        self.assertEqual(self.flags(), [])

    def test_one_of_two_halves_refused_comes_back(self):
        self.world()
        self.ask('leave', self.kind, part='am')
        morning = self.the_leave()
        self.ask('leave', self.kind, part='pm')
        self.decide(morning, self.manager, 'reject')
        self.assertEqual((self.flags()[0]['status'], self.flags()[0]['lv']), (0, ''))
        self.assertTrue(self.leave_detail(self.review)['can_leave'])

    def test_clock_record_between_preview_and_send(self):
        self.world()
        asked = dict(op='leave_preview', id=self.roster.id, type=self.kind.id, part='pm', note='',
                     version=self.leave_detail(self.review)['version'])
        self.assertEqual(self.review._handle(dict(asked))['part'], 'pm')
        self.clock(7.5)
        with self.assertRaises(UserError) as caught:
            self.review._handle(dict(asked, op='leave'))
        self.assertEqual(caught.exception.pb_code, 'has_clock')
        self.assertFalse(self.the_leave())
        self.assertFalse(self.review._history(self.roster))

    def test_list_queries_do_not_grow_with_leave_steps(self):
        self.world()

        def add(number, part):
            person = self.employee.copy(dict(name='Extra %s' % number, barcode='7700%04d' % number))
            row = self.roster.copy(dict(employee_id=person.id))
            # a reason to be on the list whatever its leave step says
            self.env.cr.execute("UPDATE hr_shift_planning SET pb_calculation_status = 'No clock records' WHERE id = %s",
                                [row.id])
            leave = self.env['hr.leave'].create(dict(
                name='Extra', employee_id=person.id, holiday_status_id=self.kind.id,
                request_date_from=self.day, request_date_to=self.day,
                request_date_from_period='pm' if part else 'am', request_date_to_period='pm'))
            self.review._event(row, 'leave', 'Extra', leave=leave, leave_part=dict(part='pm') if part else None)
            return row

        def cost():
            self.env.flush_all()
            self.env.invalidate_all()
            before = self.env.cr.sql_log_count
            found = self.review._flags([])
            return self.env.cr.sql_log_count - before, len(found)
        add(0, True)
        add(1, False)
        cost()
        few, listed = cost()
        for number in range(2, 22):
            add(number, number % 2)
        many, more = cost()
        self.assertEqual(more, listed + 20)
        _logger.info('review list: %s queries for %s days, %s for %s', few, listed, many, more)
        self.assertEqual(many, few, 'the same number of queries for 2 and for 22 leave steps')
