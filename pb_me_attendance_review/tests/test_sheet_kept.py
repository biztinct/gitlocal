"""Days worked out before are kept (kept.py). A kept day may only ever say what
working it out again would say, whatever was written, by whom and how."""
import json
import random
import re
from datetime import datetime, timedelta
from unittest.mock import patch

from odoo.tests.common import tagged
from odoo.addons.pb_clock.models import clock_code
from odoo.addons.pb_attendance_policy.models.work_rules import defaults
from odoo.addons.pb_me_attendance_review import kept, sheet

from . import test_sheet_speed

#: Every table `_day_records` may read. A new one must be added to the key
#: (kept.py: `_day_keys`, `_common_key` or `_staff_book`) before it is added here.
READ = {
    'hr_shift_planning', 'hr_attendance', 'hr_overtime_request', 'pb_team_day_review', 'hr_attendance_correction',
    'pb_work_recalculation', 'hr_leave', 'pb_timesheet_packet', 'pb_wf_lock', 'pb_clock_connector_event',
    'pb_clock_connector', 'pb_clock_punch', 'pb_attendance_policy', 'pb_attendance_policy_shift', 'hr_shift_template',
    'pb_work_rules',
    # people: the values themselves are in the key (`_staff_book`)
    'hr_employee', 'hr_version', 'hr_department', 'resource_resource',
    # read along with a company record, nothing of it is in a day
    'res_company', 'res_partner',
}


@tagged('post_install', '-at_install')
class TestSheetKept(test_sheet_speed.SpeedWorld):

    def setUp(self):
        super().setUp()
        self.forget()
        # Kept days for every reader here, however few people they see.
        self.startPatcher(patch.object(kept, 'FEW', 10**9))

    def forget(self):
        self.env.flush_all()
        self.env.cr.execute('DELETE FROM pb_team_day_kept')
        kept._OWNERS.clear()
        sheet._DAYS.clear()

    def pieces(self):
        self.env.cr.execute("SELECT count(*) FROM pb_team_day_kept WHERE kind <> 'numbers'")
        return self.env.cr.fetchone()[0]

    def both(self, service=None):
        return [self.ask(days=days, service=service, light=True) for days in (7, 31)]

    def worked_out(self, service=None):
        """The answers with nothing kept, leaving what is kept as it was."""
        owners = dict(kept._OWNERS)
        try:
            with self.env.cr.savepoint() as savepoint:
                self.forget()
                answers = self.both(service)
                savepoint.rollback()
        finally:
            kept._OWNERS.clear()
            kept._OWNERS.update(owners)
        return answers

    def same(self, step, moved=True):
        """The answers with kept days, after a change."""
        now = self.both()
        self.assertEqual(json.dumps(now), json.dumps(self.worked_out()), step)
        if moved:
            self.assertNotEqual(now, self.before, '%s: nothing changed on screen, this step proves nothing' % step)
        self.before = now

    def test_a_kept_day_is_not_worked_out_again(self):
        self.staff(3)
        first = self.both()
        self.assertTrue(self.pieces())
        amount = self.pieces()
        kept._OWNERS.clear()  # another process, or after a restart
        sheet._DAYS.clear()
        with patch.object(type(self.review), '_day_records', side_effect=AssertionError('worked out again')), \
                patch.object(type(self.env['pb.clock.pairing']), '_code_index', side_effect=AssertionError('numbers again')):
            self.assertEqual(self.both(), first)
        self.assertEqual(self.pieces(), amount)

    def test_only_the_changed_day_is_worked_out(self):
        rows = self.staff(4)
        self.both()
        changed = rows[9]  # the second person, a calculated day
        changed.sudo().pb_attendance_id.check_out += timedelta(minutes=4)
        asked = []
        real = type(self.review)._day_records

        def spy(this, team, shifts, *args, **kw):
            asked.append(shifts.ids)
            return real(this, team, shifts, *args, **kw)
        with patch.object(type(self.review), '_day_records', spy):
            self.ask(light=True)
        same_group = [r.id for r in rows if r.date == changed.date
                      and r.employee_id.id % kept.GROUPS == changed.employee_id.id % kept.GROUPS]
        self.assertEqual([sorted(ids) for ids in asked], [sorted(same_group)])

    def test_every_change_is_seen(self):
        rows = self.staff(2)
        done, single, empty, extra, _queued, _draft = rows[:6]
        other = rows[6]
        person, colleague = done.employee_id, other.employee_id
        cr = self.env.cr

        def sql(query, *args):
            self.env.flush_all()
            cr.execute(query, args)
            self.env.invalidate_all()

        self.before = self.both()
        noon = datetime.combine(empty.date, datetime.min.time()).replace(hour=12)
        event = self.env['pb.clock.connector.event'].sudo().create(dict(
            connector_id=self.connector.id, state='ready', raw_json='{}', row_hash='kept-1',
            user_code='0' + person.barcode, punch_local=noon))
        self.same('clock record added')
        sql("UPDATE pb_clock_connector_event SET punch_local = punch_local - interval '1 day' WHERE id = %s", event.id)
        self.same('clock record moved to the day before')
        sql('DELETE FROM pb_clock_connector_event WHERE id = %s', event.id)
        self.same('clock record removed')
        device = self.env['pb.clock.device'].sudo().create(dict(name='Kept clock', serial='KEPT-1', company_id=self.company.id))
        punch = self.env['pb.clock.punch'].sudo().create(dict(
            device_id=device.id, company_id=self.company.id, user_code='1', punch_local=noon, employee_id=person.id, state='matched'))
        self.same('ledger record added')
        sql("UPDATE pb_clock_punch SET punch_utc = punch_utc + interval '13 hours' WHERE id = %s", punch.id)
        self.same('ledger record after midnight, on the same day in UTC')
        sql("UPDATE pb_clock_punch SET state = 'ignored' WHERE id = %s", punch.id)
        self.same('ledger record ignored')
        person.pb_clock_code = '5550001'
        self.same('another clock number')
        person.pb_clock_code = False
        self.same('the number back')

        Correction = self.env['hr.attendance.correction'].sudo()
        correction = Correction.create(dict(
            employee_id=person.id, date=single.date, reason='Kept', correction_type='create',
            new_check_in=single.start_datetime, new_check_out=single.end_datetime, company_id=self.company.id))
        self.same('correction saved')
        sql("UPDATE hr_attendance_correction SET state = 'refused' WHERE id = %s", correction.id)
        self.same('correction sent back')
        self.review.sudo().create(dict(roster_id=single.id, employee_id=person.id, company_id=self.company.id, day=single.date,
                                       action='submit', reason='Kept', correction_id=correction.id))
        self.same('a step for the correction', moved=False)
        sql("UPDATE hr_attendance_correction SET state = 'submitted' WHERE id = %s", correction.id)
        self.same('correction submitted')
        sql("UPDATE hr_attendance_correction SET date = date + 40, state = 'approved' WHERE id = %s", correction.id)
        self.same('correction approved')

        day = next(r for r in self.ask(days=7)['rows'] if r['id'] == done.id)
        self.review._handle({'op': 'confirm_days', 'items': [{'id': done.id, 'version': day['version']}]})
        self.same('day confirmed')
        self.review._handle({'op': 'unconfirm_days', 'items': [{'id': done.id}]})
        self.same('confirmation undone')

        request = self.env['hr.overtime.request'].sudo().create(dict(
            employee_id=person.id, company_id=self.company.id, date=extra.date, planned_hours=1, reason='Kept',
            overtime_type='weekday'))
        sql('UPDATE hr_overtime_request SET pb_policy_roster_id = %s WHERE id = %s', extra.id, request.id)
        self.same('overtime asked')
        sql("UPDATE hr_overtime_request SET state = 'approved', approved_hours = 1 WHERE id = %s", request.id)
        self.same('overtime approved')

        kind = self.env['hr.leave.type'].create(dict(
            name='Kept leave', requires_allocation=False, request_unit='day', leave_validation_type='both',
            company_id=self.company.id))
        leave = self.env['hr.leave'].sudo().with_context(leave_skip_state_check=True).create(dict(
            name='Kept', employee_id=person.id, holiday_status_id=kind.id, request_date_from=empty.date,
            request_date_to=empty.date))
        sql("UPDATE hr_attendance_correction SET state = 'refused' WHERE id = %s", correction.id)
        sql("UPDATE pb_clock_connector_event SET state = 'historical' WHERE user_code = %s AND punch_local::date IN (%s, %s)",
            person.barcode, empty.date, extra.date)
        self.same('no clock records around the day')
        for state in ('validate', 'refuse', 'validate', 'cancel'):
            sql('UPDATE hr_leave SET state = %s WHERE id = %s', state, leave.id)
            self.same('leave ' + state)
        self.review.sudo().create(dict(roster_id=empty.id, employee_id=person.id, company_id=self.company.id, day=empty.date,
                                       action='leave', reason='Kept', leave_id=leave.id))
        self.same('a step for the leave')
        sql("UPDATE hr_leave SET state = 'confirm' WHERE id = %s", leave.id)
        self.same('leave waits')
        sql('DELETE FROM hr_leave WHERE id = %s', leave.id)
        self.same('leave deleted')

        sql("UPDATE hr_shift_planning SET pb_day_kind = 'holiday' WHERE date = %s", done.date)
        self.same('public holiday')
        sql("UPDATE hr_shift_planning SET date = date + 7, start_datetime = start_datetime + interval '7 days', "
            "end_datetime = end_datetime + interval '7 days' WHERE id = %s", single.id)
        self.same('shift moved')
        sql("UPDATE hr_shift_planning SET state = 'cancelled' WHERE id = %s", single.id)
        self.same('shift cancelled')
        rows[5].action_publish()
        self.same('draft published')
        sql("UPDATE pb_work_recalculation SET state = 'queued' WHERE roster_id = %s", done.id)
        self.same('recalculation waits')
        sql("UPDATE pb_work_recalculation SET state = 'review', note = 'This day is closed' WHERE roster_id = %s", done.id)
        self.same('recalculation needs a check')
        sql("UPDATE pb_work_recalculation SET state = 'done' WHERE roster_id = %s", done.id)
        self.same('recalculation done')

        sql("UPDATE pb_attendance_policy SET state = 'draft' WHERE id = %s", self.policy.id)
        self.same('rules off')
        sql("UPDATE pb_attendance_policy SET state = 'active', tz = 'Asia/Tokyo' WHERE id = %s", self.policy.id)
        self.same('rules in another zone')
        sql("UPDATE pb_clock_connector SET tz = 'Asia/Tokyo' WHERE id = %s", self.connector.id)
        self.same('clock in another zone')
        sql('UPDATE hr_shift_template SET start_hour = 7.25 WHERE id = %s', self.template.id)
        self.same('shift hours')
        self.env['pb.work.rules'].create(dict(
            name='Kept rules', date_from=extra.date, company_id=self.company.id, values=defaults())).action_activate()
        self.same('newer work rules')

        person.name = 'A first name'
        self.same('person renamed')
        self.department.name = 'Kept team'
        self.same('team renamed')
        sql('UPDATE hr_employee SET date_of_joining = %s WHERE id = %s', empty.date + timedelta(days=1), person.id)
        self.same('joined later')
        self.env['pb.timesheet.packet'].sudo().create(dict(
            employee_id=colleague.id, company_id=self.company.id, week_start=other.date - timedelta(days=other.date.weekday())))
        self.same('a week', moved=False)
        sql("UPDATE pb_timesheet_packet SET state = 'approved' WHERE employee_id = %s", colleague.id)
        self.same('week approved')
        sql("UPDATE pb_timesheet_packet SET state = 'draft' WHERE employee_id = %s", colleague.id)
        self.same('week sent back')
        if 'pb.wf.lock' in self.env:
            lock = self.env['pb.wf.lock'].sudo().create({'company_id': self.company.id, 'date': done.date})
            self.same('day locked')
            sql("UPDATE pb_wf_lock SET state = 'open' WHERE id = %s", lock.id)
            self.same('day opened')

    def test_two_people_swap(self):
        """The hash of a day must not be blind to values that change places
        between two people of the same group."""
        rows = self.staff(kept.GROUPS + 1)
        first = rows[0]
        second = next(r for r in rows if r.date == first.date and r != first
                      and r.employee_id.id % kept.GROUPS == first.employee_id.id % kept.GROUPS)
        cr = self.env.cr
        for column, one, two in (('pb_normal_hours', 7, 6), ('pb_overtime_hours', 1, 2), ('pb_day_kind', 'weekend', 'holiday')):
            for a, b in ((one, two), (two, one)):
                cr.execute(f'UPDATE hr_shift_planning SET {column} = CASE id WHEN %s THEN %s ELSE %s END WHERE id IN (%s, %s)',
                           [first.id, a, b, first.id, second.id])
                self.before = None
                self.same('%s: %s and %s' % (column, a, b))
        cr.execute('UPDATE hr_shift_planning a SET employee_id = b.employee_id FROM hr_shift_planning b '
                   'WHERE (a.id, b.id) IN ((%s, %s), (%s, %s))', [first.id, second.id, second.id, first.id])
        self.same('the whole shifts')

    def test_undone_changes_leave_nothing(self):
        row = self.staff(1)[0]
        first = self.both()
        with self.env.cr.savepoint() as savepoint:
            self.env.cr.execute("UPDATE hr_attendance SET check_out = check_out + interval '3 minutes' WHERE id = %s",
                                [row.pb_attendance_id.id])
            self.assertNotEqual(self.both(), first)
            savepoint.rollback()
        self.env.invalidate_all()
        self.assertEqual(self.both(), first)

    def test_who_looks_is_never_kept(self):
        rows = self.staff(3)
        people = rows.employee_id
        team = self.team_manager(people[:2])
        for service in (team, self.review):  # a team manager fills nothing
            self.both(service)
            self.assertEqual(bool(self.pieces()), service is self.review)
        ready = next(r for r in self.ask(days=7, service=team)['rows'] if r['state'] == 'ready')
        team._handle({'op': 'confirm_days', 'items': [{'id': ready['id'], 'version': ready['version']}]})
        for service, mine in ((team, True), (self.review, False)):
            week = self.ask(days=7, service=service)
            row = next(r for r in week['rows'] if r['id'] == ready['id'])
            self.assertEqual((row['state'], row['mine'], row['by']), ('yes', mine, 'Speed supervisor'))
            self.assertEqual(self.both(service), self.worked_out(service))
        ours = set(people[:2].ids)
        self.assertEqual({r['person'] for r in self.ask(days=7, service=team)['rows']}, ours)
        self.assertEqual({r[1] for r in self.ask(service=team, light=True)['rows']}, ours)

    def test_a_small_team_is_read_directly(self):
        """The key covers the whole company: for a few people it costs more
        than their days do. The answer is the same either way."""
        rows = self.staff(9)
        team = self.team_manager(rows.employee_id[:1])
        self.both()  # an attendance manager has filled the kept days
        kept_answer = self.both(team)
        with patch.object(kept, 'FEW', 4), \
                patch.object(type(self.review), '_day_keys', side_effect=AssertionError('key worked out for a small team')):
            self.assertEqual(self.both(team), kept_answer)
            with self.assertRaises(AssertionError):
                self.both()  # who sees everybody still uses them

    def test_the_readers_own_shifts(self):
        """An attendance manager never sees their own days, and the days they
        worked out for the others must still hold them."""
        rows = self.staff(2)
        me = rows[0].employee_id
        manager = self.env['res.users'].with_context(no_reset_password=True).create(dict(
            name='Kept manager', login='kept-manager-qa', company_id=self.company.id, company_ids=[(6, 0, [self.company.id])],
            group_ids=[(6, 0, [self.env.ref('base.group_user').id,
                               self.env.ref('hr_attendance.group_hr_attendance_manager').id])]))
        me.user_id = manager
        service = self.review.with_user(manager).with_company(self.company)
        self.assertNotIn(me.id, {r[1] for r in self.both(service)[1]['rows']})
        self.assertIn(me.id, {r[1] for r in self.both()[1]['rows']})
        self.assertEqual(self.both(), self.worked_out())
        self.assertEqual(self.both(service), self.worked_out(service))

    def test_today_is_not_kept(self):
        rows = self.staff(1)
        today = datetime.now(self.zone).date()
        shift = (today - rows[0].date).days
        self.env.cr.execute("UPDATE hr_shift_planning SET date = date + %s, start_datetime = start_datetime + %s * interval '1 day', "
                            "end_datetime = end_datetime + %s * interval '1 day' WHERE id = %s", [shift, shift, shift, rows[2].id])
        self.env.cr.execute('UPDATE hr_shift_planning SET pb_calculation_status = NULL, date = %s WHERE id = %s', [today, rows[2].id])
        self.env.invalidate_all()
        for _again in range(2):
            live = [r for r in self.ask(light=True)['rows'] if r[0] == rows[2].id]
            self.assertTrue(live[0][5] & 4, 'at work now')
        self.env.cr.execute('SELECT count(*) FROM pb_team_day_kept WHERE day >= %s', [today - timedelta(days=1)])
        self.assertEqual(self.env.cr.fetchone()[0], 0)

    def test_queries_when_everything_is_kept(self):
        self.staff(4)
        self.month(light=True)
        few, asked_few = self.month(light=True)
        self.staff(8)
        self.month(light=True)
        many, asked_many = self.month(light=True)
        self.assertEqual((len(few), len(many)), (4 * self.DAYS, 12 * self.DAYS))
        self.assertEqual(asked_many, asked_few)

    def test_nothing_unknown_is_read(self):
        """A day may only be worked out from tables that are in its key."""
        self.staff(2)
        tables = set()
        real = type(self.env.cr).execute

        def spy(cursor, query, *args, **kw):
            text = getattr(query, 'code', query)
            tables.update(re.findall(r'(?:FROM|JOIN)\s+"?([a-z_]+)"?', text if isinstance(text, str) else ''))
            return real(cursor, query, *args, **kw)
        service = self.review.sudo()
        for days, light in ((7, False), (31, True)):
            self.forget()
            self.env.invalidate_all()
            rows = self.env['hr.shift.planning'].sudo().search(service._domain([]) + [
                ('date', '>=', self.first), ('date', '<', self.first + timedelta(days=days))])
            self.env.invalidate_all()
            with patch.object(type(self.env.cr), 'execute', spy):
                self.assertTrue(service._day_records([], rows, light=light))
        self.assertIn('hr_shift_planning', tables)
        self.assertFalse(tables - READ)

    def test_clock_numbers_do_not_depend_on_the_list(self):
        """For everybody who is not `unsure`, the records found through the
        company's own list of numbers are those found for any list of people."""
        people = self.staff(9).employee_id
        Shift, Pairing = self.env['hr.shift.planning'].sudo(), self.env['pb.clock.pairing'].sudo()
        dice = random.Random(7)
        numbers = ['12', '012', '0012', '00000012', '7', '07', 'A7', '70', ' 12', '7 ', None, None]
        met = 0
        for _round in range(60):
            for person in people:
                self.env.cr.execute('UPDATE hr_employee SET pb_clock_code = %s, active = %s WHERE id = %s',
                                    [dice.choice(numbers), dice.random() > .2, person.id])
                self.env.cr.execute('UPDATE hr_version SET identification_id = %s WHERE employee_id = %s',
                                    [dice.choice(numbers), person.id])
            self.env.cr.execute('UPDATE hr_employee SET barcode = NULL WHERE id IN %s', [tuple(people.ids)])
            for person, number in zip(people, dice.sample(['12', '012', '7', '07', '0007', 'A7', '70', ' 7', '5'], len(people))):
                if dice.random() > .5:
                    self.env.cr.execute('UPDATE hr_employee SET barcode = %s WHERE id = %s', [number, person.id])
            self.env.invalidate_all()
            owners, unsure = Shift._pb_code_owners(self.company)
            for size in (1, 3, 6, 9):
                some = self.env['hr.employee'].sudo().browse(dice.sample(people.ids, size))
                codes = set().union(*map(Shift._pb_own_codes, some))
                found = {}
                for code, person in Pairing._code_index(self.company, codes).items():
                    found.setdefault(person.id, set()).add(code)
                for person in some:
                    if person.id not in unsure:
                        met += 1
                        self.assertEqual(found.get(person.id, set()), set(owners[person.id]))
        self.assertGreater(met, 200)
        self.assertEqual(clock_code.norm(' 12'), '12')

    def test_another_program_works_it_out_again(self):
        self.staff(1)
        first = self.both()
        registry, amount = self.env.registry, self.pieces()
        known = registry.pb_day_program
        del registry.pb_day_program
        self.assertEqual(self.review._program(), known, 'the same program, the same key')
        for model, names in kept._STEPS.items():
            for name in names:
                self.assertTrue(hasattr(type(self.env[model]), name), name)
        real = type(self.review)._leave_mark

        def other(event):
            return real(event) or ''
        with patch.object(type(self.review), '_leave_mark', staticmethod(other)):
            del registry.pb_day_program
            self.assertNotEqual(self.review._program(), known)
            self.assertEqual(self.both(), first)
        registry.pb_day_program = known
        self.assertEqual(self.pieces(), amount, 'written over, not added')

    def keys(self):
        self.env.cr.execute('SELECT id, key FROM pb_team_day_kept ORDER BY id')
        return dict(self.env.cr.fetchall())

    def test_a_changed_day_takes_the_place_of_the_old_one(self):
        row = self.staff(3)[0]
        self.both()
        before = self.keys()
        self.env.cr.execute("UPDATE hr_attendance SET check_out = check_out + interval '3 minutes' WHERE id = %s",
                            [row.pb_attendance_id.id])
        self.both()
        after = self.keys()
        self.assertEqual(set(after), set(before))
        self.assertEqual(sum(after[n] != before[n] for n in after), 2, 'its day in the week and in the month')

    def test_a_step_of_somebody_outside_the_team(self):
        """A shift that changed hands: the team's manager does not see the other
        person's step, an attendance manager does. Kept days may not mix them."""
        rows = self.staff(3)
        mine, stranger = rows[2], rows.employee_id[2]
        person, colleague, day = mine.employee_id, rows.employee_id[1], mine.date
        kind = self.env['hr.leave.type'].create(dict(
            name='Kept leave', requires_allocation=False, request_unit='day', leave_validation_type='both',
            company_id=self.company.id))
        leave = self.env['hr.leave'].sudo().with_context(leave_skip_state_check=True).create(dict(
            name='Kept', employee_id=person.id, holiday_status_id=kind.id, request_date_from=day, request_date_to=day))
        self.env.cr.execute("UPDATE hr_leave SET state = 'confirm' WHERE id = %s", [leave.id])
        team = self.team_manager(person | colleague)

        def step(who, row, **more):
            self.review.sudo().create(dict(roster_id=row.id, employee_id=who.id, company_id=self.company.id, day=row.date,
                                           reason='Kept', **more))

        def states(row):
            self.both()  # an attendance manager fills the kept days
            found = []
            for service in (team, self.review):
                answers = self.both(service)
                with patch.object(kept, 'FEW', 0):  # as without kept days
                    self.assertEqual(json.dumps(answers), json.dumps(self.both(team)) if service is team
                                     else json.dumps(self.worked_out()))
                found.append(next(r for r in answers[0]['rows'] if r['id'] == row.id)['state'])
            return found
        part = dict(action='leave', leave_id=leave.id, leave_part={'part': 'am'})
        step(person, mine, **part)
        self.assertEqual(states(mine), ['wait', 'wait'])
        step(colleague, mine, **part)
        self.assertEqual(states(mine), ['check', 'check'], 'both people are in the team')
        step(person, mine, **part)
        step(stranger, mine, **part)
        self.assertEqual(states(mine), ['wait', 'check'])
        # A shift that is not over, with nothing but the other person's step.
        waiting = rows[1]
        self.env.cr.execute("UPDATE hr_shift_planning SET pb_attendance_id = NULL, pb_calculation_status = %s WHERE id = %s",
                            ['This shift capture window has not finished yet.', waiting.id])
        self.env.invalidate_all()
        self.assertEqual(states(waiting), ['wait', 'wait'])
        step(stranger, waiting, action='ask')
        self.assertEqual(states(waiting), ['wait', 'check'])

    def test_a_failed_write_never_reaches_the_reader(self):
        self.staff(2)
        right, cr = self.worked_out(), self.env.cr
        for step in (
                "CREATE FUNCTION pg_temp.no_keep() RETURNS trigger LANGUAGE plpgsql AS "
                "$$BEGIN RAISE EXCEPTION 'no room'; END$$; CREATE TRIGGER no_keep BEFORE INSERT ON pb_team_day_kept "
                "FOR EACH ROW EXECUTE FUNCTION pg_temp.no_keep()",
                "CREATE FUNCTION pg_temp.no_keep() RETURNS trigger LANGUAGE plpgsql AS "
                "$$BEGIN RAISE serialization_failure; END$$; CREATE TRIGGER no_keep BEFORE INSERT ON pb_team_day_kept "
                "FOR EACH ROW EXECUTE FUNCTION pg_temp.no_keep()",
                'SET TRANSACTION READ ONLY'):
            self.forget()
            with cr.savepoint() as savepoint:
                cr.execute(step)
                with self.assertLogs('odoo.addons.pb_me_attendance_review.kept', 'INFO') as logs:
                    self.assertEqual(self.both(), right)
                self.assertIn('not kept', logs.output[0])
                cr.execute('SELECT count(*) FROM pb_team_day_kept')  # the transaction still works
                self.assertEqual(cr.fetchone()[0], 0)
                savepoint.rollback()
        with patch.object(type(cr), 'readonly', True, create=True):
            self.forget()
            self.assertEqual(self.both(), right)
            self.assertFalse(self.pieces())
        self.assertEqual(self.both(), right)
        self.assertTrue(self.pieces())

    def test_clearing_out(self):
        rows = self.staff(2)
        self.both()
        Kept, cr = self.env['pb.team.day.kept'].sudo(), self.env.cr
        amount = self.pieces()
        self.assertEqual(Kept._gc_kept_days(), (0, False))
        cr.execute("INSERT INTO pb_team_day_kept (company, day, team, kind, key, body, write_date) "
                   "SELECT %s, '2020-01-01', n, 'light', 'old', '[]', now() - interval '61 days' FROM generate_series(1, 5) n",
                   [self.company.id])
        with patch.object(kept, 'GC_AT_ONCE', 3):
            self.assertEqual(Kept._gc_kept_days(), (3, True))
            self.assertEqual(Kept._gc_kept_days(), (2, False))
        self.assertEqual(self.pieces(), amount)
        # A shift that is gone, cancelled, moved or somebody else's: what was
        # kept of it goes at once, though nobody asked for the day again.
        gone, off, moved = rows[0], rows[1], rows[3]
        cr.execute('DELETE FROM hr_overtime_request WHERE pb_policy_roster_id = %s', [gone.id])
        cr.execute('DELETE FROM pb_work_recalculation WHERE roster_id = %s', [gone.id])
        cr.execute('DELETE FROM hr_shift_planning WHERE id = %s', [gone.id])
        cr.execute("UPDATE hr_shift_planning SET state = 'cancelled' WHERE id = %s", [off.id])
        cr.execute('UPDATE hr_shift_planning SET date = date + 20 WHERE id = %s', [moved.id])
        self.env.invalidate_all()
        Kept._gc_kept_days()
        self.assertEqual(self.pieces(), amount - 3 * 2)
        self.assertEqual(self.both(), self.worked_out())
