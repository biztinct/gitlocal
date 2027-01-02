"""The month list must ask the database the same number of questions however
many days it holds, and must answer exactly what the row-by-row reading did."""
import hashlib
import json
from base64 import b64decode
from datetime import datetime, timedelta

import pytz

from odoo import Command, fields
from odoo.exceptions import AccessError, UserError
from odoo.tests.common import TransactionCase, tagged
from odoo.addons.pb_attendance_policy.models.work_rules import defaults
from odoo.addons.pb_me_attendance_review import sheet
from odoo.addons.pb_me_attendance_review.review import local

ZONE = 'Asia/Ho_Chi_Minh'


def opened(answer):
    """A light answer turned back into rows, the way the page does it (`openLight` in review.js)."""
    first = fields.Date.to_date(answer['first'])
    rows = []
    for record in answer['rows']:
        (number, person, day, state, kind, flags, shift, came, left, normal, ot, breaks, late, ded, seal, leave,
         taps) = record + [None] * (17 - len(record))
        name, code, dep = answer['staff'][person]
        came, left = ('' if m is None else '%02d:%02d' % divmod(m, 60) for m in (came, left))
        rows.append(dict(
            id=number, person=person, name=name, code=code, dep=dep, date=str(first + timedelta(days=day)),
            state=answer['states'][state], k=answer['kinds'][kind], night=bool(flags & 1), next=bool(flags & 2),
            live=bool(flags & 4), mine=bool(flags & 8), shift=answer['shifts'][shift], first=came, last=left,
            normal=normal, ot=ot, breaks=breaks, late=late, ded=ded, leave=leave or '',
            version=b64decode(seal).hex() if seal else None, taps=taps or []))
    return rows


def lightened(row):
    """What a light row must say about a full one."""
    kept = {k: v for k, v in row.items() if k not in ('suggest', 'approved', 'pol', 'cat', 'by')}
    kept['version'] = row['version'] if row['state'] in ('ready', 'yes') else None
    kept['taps'] = [] if row['first'] or row['last'] else [t[:5] for t in row['taps'] if not t.endswith('+1')]
    return kept


class SpeedWorld(TransactionCase):
    """A company with calculated days (no tests of its own)."""
    DAYS = 6

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        company = cls.env['res.company'].create({'name': 'Sheet speed test company'})
        cls.env = cls.env['res.company'].with_company(company).env
        cls.company = company
        cls.zone = pytz.timezone(ZONE)
        cls.template = cls.env['hr.shift.template'].create({
            'name': 'Speed day', 'code': 'TEST-SPEED', 'company_id': company.id, 'start_hour': 7.5,
            'end_hour': 16.5, 'break_duration': 1., 'shift_type': 'morning'})
        cls.policy = cls.env['pb.attendance.policy'].create({
            'name': 'Speed policy', 'company_id': company.id, 'tz': ZONE,
            'shift_ids': [Command.create({'template_id': cls.template.id, 'normal_end_offset': 9.,
                                          'break_start_offset': 4., 'break_hours': 1.})],
            'band_ids': [Command.create({'category': c, 'minimum': 0, 'open_ended': True, 'hours': 0,
                                         'confirmed': True}) for c in ('worker', 'manager')]})
        cls.policy.action_activate()
        today = fields.Date.today()
        cls.first = today - timedelta(days=today.weekday() + 14)
        cls.rule = cls.env['pb.work.rules'].create(dict(
            name='Speed rules', date_from=cls.first, company_id=company.id, values=defaults()))
        cls.rule.action_activate()
        cls.connector = cls.env['pb.clock.connector'].create({
            'name': 'Speed PC', 'company_id': company.id, 'source_group': 'speed-test', 'tz': ZONE,
            'history_from': cls.first})
        cls.department = cls.env['hr.department'].create({'name': 'Speed team', 'company_id': company.id})
        cls.made = 0
        cls.review = cls.env['pb.team.day.review']

    def staff(self, count):
        """`count` people with DAYS days each. The days take turns: calculated,
        one clock record, none, calculated with approved overtime, waiting in
        the queue, draft."""
        env = self.env
        people = env['hr.employee'].create([dict(
            name='Speed worker %03d' % n, barcode=str(7700000 + n), company_id=self.company.id,
            department_id=self.department.id, pb_attendance_category='worker', pb_attendance_policy_id=self.policy.id)
            for n in range(self.made, self.made + count)])
        type(self).made += count
        rows, events = [], []
        for person in people:
            for offset in range(self.DAYS):
                day = self.first + timedelta(days=offset)
                start = datetime.combine(day, datetime.min.time()).replace(hour=7, minute=30)
                begin = self.zone.localize(start).astimezone(pytz.utc).replace(tzinfo=None)
                rows.append(dict(employee_id=person.id, company_id=self.company.id, date=day,
                                 shift_template_id=self.template.id, pb_policy_id=self.policy.id,
                                 start_datetime=begin, end_datetime=begin + timedelta(hours=9)))
                for number, stamp in enumerate([start, start + timedelta(hours=9, minutes=20)][:{1: 1, 2: 0}.get(offset, 2)]):
                    events.append(dict(connector_id=self.connector.id, state='ready', raw_json='{}',
                                       row_hash='speed-%s-%s-%s' % (person.id, offset, number),
                                       user_code=person.barcode, punch_local=stamp))
        rows = env['hr.shift.planning'].create(rows)
        env['pb.clock.connector.event'].sudo().create(events)
        rows.filtered(lambda r: (r.date - self.first).days != 5).action_publish()
        env.flush_all()
        # What a calculation leaves behind, written straight in: the engine has
        # its own tests, this one is about reading many days.
        for row in rows:
            offset = (row.date - self.first).days
            if offset in (1, 2):
                env.cr.execute("UPDATE hr_shift_planning SET pb_calculation_status="
                               "'A first and last punch are required.' WHERE id=%s", [row.id])
            if offset not in (0, 3, 4):
                continue
            proof = dict(work_rules_id=self.rule.id, break_hours=1.0, late_minutes=4.0, penalty_hours=0.0,
                         category='worker', overtime_rule={'name': 'Ca ngày' if offset == 3 else 'Day'})
            attendance = env['hr.attendance'].create(dict(
                employee_id=row.employee_id.id, check_in=row.start_datetime,
                check_out=row.end_datetime + timedelta(minutes=20)))
            env.flush_all()
            env.cr.execute("""UPDATE hr_shift_planning SET pb_attendance_id=%s, pb_calculation_status=%s,
                pb_calculation_json=%s, pb_normal_hours=8, pb_overtime_hours=0.33 WHERE id=%s""", [
                attendance.id, sheet.CLEAR, json.dumps(proof, sort_keys=True, ensure_ascii=False), row.id])
        env.invalidate_all()
        queue = env['pb.work.recalculation'].sudo()
        for row in rows:
            job = queue.search([('roster_id', '=', row.id), ('rule_id', '=', self.rule.id)], limit=1)
            state = 'queued' if (row.date - self.first).days == 4 else 'done'
            if job:
                job.state = state
            else:
                queue.create(dict(roster_id=row.id, company_id=self.company.id, rule_id=self.rule.id, state=state))
        env.flush_all()
        env.invalidate_all()
        return rows

    def ask(self, days=31, service=None, **extra):
        self.env.flush_all()
        self.env.invalidate_all()
        service = self.review if service is None else service  # an empty recordset is falsy
        return service._handle(dict({'op': 'timesheets', 'from': str(self.first),
                                     'to': str(self.first + timedelta(days=days - 1))}, **extra))

    def month(self, **extra):
        self.env.flush_all()
        before = self.env.cr.sql_log_count
        result = self.ask(**extra)
        return result['rows'], self.env.cr.sql_log_count - before

    def team_manager(self, people):
        """A portal login whose team is exactly `people`."""
        user = self.env['res.users'].with_context(no_reset_password=True).create(dict(
            name='Speed supervisor', login='speed-supervisor-qa', company_id=self.company.id,
            company_ids=[Command.set([self.company.id])], group_ids=[Command.set([self.env.ref('base.group_portal').id])]))
        boss = self.env['hr.employee'].create(dict(name='Speed supervisor', user_id=user.id, company_id=self.company.id))
        people.write(dict(parent_id=boss.id, **({'leave_manager_id': False} if 'leave_manager_id' in people._fields else {})))
        return self.review.with_user(user).with_company(self.company)


@tagged('post_install', '-at_install')
class TestSheetSpeed(SpeedWorld):

    def test_queries_do_not_grow_with_rows(self):
        self.staff(4)
        self.month()  # fill the caches that live longer than a request
        few, asked_few = self.month()
        self.staff(8)
        _new, asked_new = self.month()  # days not seen before: one query more, for all of them
        many, asked_many = self.month()
        self.assertLessEqual(asked_new, asked_few + 1)
        self.assertEqual((len(few), len(many)), (4 * self.DAYS, 12 * self.DAYS))
        self.assertEqual(asked_many, asked_few, 'The month list asks more questions when it holds more days.')

    def test_light_queries_do_not_grow_with_rows(self):
        self.staff(4)
        self.month(light=True)
        few, asked_few = self.month(light=True)
        self.staff(8)
        self.month(light=True)
        many, asked_many = self.month(light=True)
        self.assertEqual((len(few), len(many)), (4 * self.DAYS, 12 * self.DAYS))
        self.assertEqual(asked_many, asked_few)

    def test_light_month_says_the_same(self):
        """Every light day equals the full one, for a manager of attendance
        and for a team manager, with confirmed days and a loose clock record."""
        rows = self.staff(3)
        people = rows.employee_id
        team = self.team_manager(people[:2])
        ready = [r for r in self.ask()['rows'] if r['state'] == 'ready']
        items = [{'id': r['id'], 'version': r['version']} for r in ready]
        own = set(people[:2].ids)
        mine = next(i for i, r in zip(items, ready) if r['person'] in own)
        team._handle({'op': 'confirm_days', 'items': [mine]})
        self.review._handle({'op': 'confirm_days', 'items': [next(i for i in items if i != mine)]})
        device = self.env['pb.clock.device'].sudo().create(dict(name='Speed clock', serial='SPEED-1', company_id=self.company.id))
        loose = datetime.combine(self.first + timedelta(days=10), datetime.min.time()).replace(hour=8)
        self.env['pb.clock.punch'].sudo().create(dict(
            device_id=device.id, company_id=self.company.id, user_code=people[0].barcode, punch_local=loose,
            employee_id=people[0].id, state='matched'))
        for service in (self.review, team):
            full, light = self.ask(service=service), self.ask(service=service, light=True)
            planned = [r for r in full['rows'] if r['k'] != 'unassigned']
            self.assertEqual({r['state'] for r in planned}, {'ready', 'yes', 'check', 'wait'})
            self.assertEqual(opened(light), [lightened(r) for r in planned])
            self.assertEqual(light['gaps'], [r for r in full['rows'] if r['k'] == 'unassigned'])
            self.assertEqual(len(light['gaps']), 1)
            for key in ('people', 'leave', 'rules'):
                self.assertEqual(light[key], full[key])
        self.assertEqual({r['person'] for r in opened(light)}, own)
        self.assertEqual([r['mine'] for r in opened(light) if r['state'] == 'yes'].count(True), 1)

    def test_light_only_when_asked_for_a_long_period(self):
        self.staff(1)
        self.assertNotIn('light', self.ask())
        self.assertNotIn('light', self.ask(days=1, light=True))
        self.assertNotIn('light', self.ask(days=7, light=True))
        self.assertEqual(self.ask(days=7, light=True), self.ask(days=7))
        self.assertTrue(self.ask(days=8, light=True)['light'])

    def test_light_day_can_be_confirmed(self):
        """The version of a light day is the real one, checked as always."""
        rows = self.staff(1)
        day = next(r for r in opened(self.ask(light=True)) if r['id'] == rows[0].id)
        rows[3].sudo().pb_attendance_id.check_out += timedelta(minutes=5)
        old = next(r for r in opened(self.ask(light=True)) if r['id'] == rows[3].id)
        rows[3].sudo().pb_attendance_id.check_out += timedelta(minutes=5)
        self.env.flush_all()
        with self.assertRaises(UserError):
            self.review._handle({'op': 'confirm_days', 'items': [{'id': old['id'], 'version': old['version']}]})
        self.review._handle({'op': 'confirm_days', 'items': [{'id': day['id'], 'version': day['version']}]})
        self.assertEqual(next(r['state'] for r in opened(self.ask(light=True)) if r['id'] == day['id']), 'yes')

    def test_open_days(self):
        """One day, or a few, in full: exactly the rows of the full month, and
        never somebody else's team."""
        people = self.staff(3).employee_id
        team = self.team_manager(people[:2])
        month = self.ask()
        numbers = [r['id'] for r in month['rows']]
        answer = self.review._handle({'op': 'timesheet_days', 'ids': numbers})
        self.assertEqual(answer, {'rows': month['rows'], 'rules': month['rules']})
        for row in month['rows']:
            self.assertEqual(self.review._handle({'op': 'timesheet_days', 'ids': [row['id']]})['rows'], [row])
        ours = [r['id'] for r in month['rows'] if r['person'] in people[:2].ids]
        other = [r['id'] for r in month['rows'] if r['person'] not in people[:2].ids]
        self.assertEqual([r['id'] for r in team._handle({'op': 'timesheet_days', 'ids': ours})['rows']], ours)
        for ids in (other[:1], ours + other[:1], [0], [], [True], [str(ours[0])], 'all', list(range(1, 202))):
            with self.assertRaises(AccessError):
                team._handle({'op': 'timesheet_days', 'ids': ids})

    def test_queries_past_the_prefetch_limit(self):
        """More days than the ORM reads ahead in one go (1,000 rows)."""
        self.patch(type(self), 'DAYS', 3)
        self.staff(3)
        self.month()
        few = {}
        for light in (False, True):
            # Days not worked out before (nothing kept), and the same days again.
            self.env.cr.execute('DELETE FROM pb_team_day_kept')
            few[light] = [self.month(light=light)[1] for _again in range(2)]
        rows = self.env['hr.shift.planning'].sudo().search([('company_id', '=', self.company.id)])
        # Many copies of the same days, straight in: only the reading counts.
        self.env.cr.execute("SELECT column_name FROM information_schema.columns "
                            "WHERE table_name='hr_shift_planning' AND column_name NOT IN ('id', 'ack_token')")
        columns = ', '.join('"%s"' % c for c, in self.env.cr.fetchall())
        self.env.cr.execute(f"INSERT INTO hr_shift_planning ({columns}) SELECT {columns} FROM hr_shift_planning, "
                            f"generate_series(1, 260) WHERE id IN %s", [tuple(rows.ids)])
        for light in (False, True):
            _new, asked_new = self.month(light=light)
            many, asked_many = self.month(light=light)
            self.assertEqual(len(many), 9 * 261)
            self.assertLessEqual(asked_many, few[light][1])
            self.assertLessEqual(asked_new, few[light][0] + 1)

    def test_answer_and_signature(self):
        rows = self.staff(1)
        days = {(fields.Date.to_date(d['date']) - self.first).days: d for d in self.month()[0]}
        self.assertEqual([days[n]['state'] for n in range(6)], ['ready', 'check', 'check', 'ready', 'wait', 'check'])
        self.assertEqual([days[n]['k'] for n in (1, 2, 5)], ['missing', 'missing', 'draft'])
        # An empty day still shows a record from early the next morning.
        self.assertEqual(days[2]['taps'], ['07:30:00 +1'])
        self.assertEqual((days[1]['first'], days[1]['last'], days[1]['taps']), ('07:30', '', ['07:30:00']))
        person = rows.employee_id
        expected = dict(
            id=rows[3].id, person=person.id, name=person.name, code=person.barcode, dep='Speed team',
            date=str(rows[3].date), state='ready', k='shift', night=False, suggest=None, shift='07:30 – 16:30',
            taps=['07:30:00', '16:50:00'], first='07:30', last='16:50', next=False, normal=480, ot=20,
            approved=0, breaks=60, late=4, ded=0, pol=self.policy.id, cat='worker', by='', mine=False,
            live=False, leave='')
        self.assertEqual({k: v for k, v in days[3].items() if k != 'version'}, expected)
        # Saved confirmations carry this hash: written the long way here, so a
        # change to its text cannot slip in and undo them all.
        for number in (0, 1, 2, 3, 4, 5):
            row = rows[number].sudo()
            attendance = row.pb_attendance_id
            first, last = (local(t, self.zone) if t else None for t in (attendance.check_in, attendance.check_out))
            requests = [(o.id, o.state, o.write_date, o.approved_hours, o.bonus_hours)
                        for o in self.env['hr.overtime.request'].sudo().search(
                            [('pb_policy_roster_id', '=', row.id)], order='id')]
            taps = [datetime.combine(row.date + timedelta(days=t.endswith('+1')),
                                     datetime.strptime(t[:8], '%H:%M:%S').time()) for t in days[number]['taps']]
            facts = [self.company.id, person.id, row.date, row.id, row.pb_day_kind, self.template.id,
                     row.start_datetime, row.end_datetime, self.policy.id, self.rule.id, first, last,
                     attendance.id, attendance.write_date, json.loads(row.pb_calculation_json or '{}'),
                     row.pb_normal_hours, row.pb_overtime_hours, requests, taps]
            self.assertEqual(days[number]['version'], hashlib.sha256(
                json.dumps(facts, default=str, sort_keys=True).encode()).hexdigest(), 'day %s' % number)

    def test_kept_days_are_never_stale(self):
        """Days read before are kept in memory: any write to the shift or its
        attendance, also straight into the database, must be seen."""
        row = self.staff(1)[0]
        cr = self.env.cr

        def day(light=False):
            answer = self.ask(light=light)
            return next(r for r in (opened(answer) if light else answer['rows']) if r['id'] == row.id)

        def late(minutes):
            self.env.flush_all()
            cr.execute("UPDATE hr_shift_planning SET pb_calculation_json=(pb_calculation_json::jsonb || "
                       "jsonb_build_object('late_minutes', %s))::text WHERE id=%s", [minutes, row.id])

        first = day()
        self.assertEqual(day(), first)
        seen = {first['version']}
        for minutes in (11, 12):
            late(minutes)
            self.assertEqual((day()['late'], day(light=True)['late']), (minutes, minutes))
            seen.add(day()['version'])
        kept = day()
        try:
            with cr.savepoint():
                late(50)
                self.assertEqual(day()['late'], 50)
                raise ValueError
        except ValueError:
            pass
        self.assertEqual(day(), kept)
        cr.execute("UPDATE hr_attendance SET check_out=check_out + interval '3 minutes' WHERE id=%s", [row.pb_attendance_id.id])
        self.assertEqual(day()['last'], '16:53')
        seen.add(day()['version'])
        # Another set of work rules: the same stored day, another version.
        self.env['pb.work.rules'].create(dict(
            name='Newer rules', date_from=self.first, company_id=self.company.id, values=defaults())).action_activate()
        seen.add(day()['version'])
        self.assertEqual(len(seen), 5)
        sheet._DAYS.clear()
        self.assertIn(day()['version'], seen)

    def test_usual_time_is_suggested(self):
        """One clock record: the missing time comes from the person's own days."""
        rows = self.staff(1)
        person = rows.employee_id
        attendance = self.env['hr.attendance']
        for back in (3, 4, 5):
            old = rows[0].copy({'date': rows[1].date - timedelta(days=back),
                                'start_datetime': rows[1].start_datetime - timedelta(days=back),
                                'end_datetime': rows[1].end_datetime - timedelta(days=back)})
            old.action_publish()
            attendance = attendance.create(dict(
                employee_id=person.id, check_in=old.start_datetime,
                check_out=old.end_datetime + timedelta(minutes=10)))
            self.env.flush_all()
            self.env.cr.execute('UPDATE hr_shift_planning SET pb_attendance_id=%s, pb_calculation_status=%s, '
                                'pb_policy_id=%s WHERE id=%s', [attendance.id, sheet.CLEAR, self.policy.id, old.id])
        day = next(d for d in self.month()[0] if d['id'] == rows[1].id)
        start = datetime.combine(rows[1].date, datetime.min.time())
        self.assertEqual(day['suggest'], dict(
            shift=self.template.id, first=str(start.replace(hour=7, minute=30)),
            last=str(start.replace(hour=16, minute=40)), examples=3, total=4))

    def test_reading_a_calculation(self):
        for text, values in (
                (None, {}), ('', {}), ('not json', {}), ('[1]', {}),
                ('{"break_hours": 1.0, "z": 2}', {'break_hours': 1.0}),
                (json.dumps({'z': 1, 'category': 'Quản lý 😀'}, indent=2, ensure_ascii=False), {'category': 'Quản lý 😀'}),
                (json.dumps({'category': 'Quản lý 😀'}, sort_keys=True, ensure_ascii=False), {'category': 'Quản lý 😀'})):
            try:
                proof = json.loads(text or '{}')
            except ValueError:
                proof = {}
            proof = proof if isinstance(proof, dict) else {}
            for _again in range(2):
                self.assertEqual(sheet.read_proof(text), (json.dumps(proof, sort_keys=True), values))

    def test_local_times_when_clocks_change(self):
        zone = pytz.timezone('Europe/Paris')
        here = sheet.LocalTimes(zone)
        for start in (datetime(2026, 3, 28, 20), datetime(2026, 10, 24, 20), datetime(2026, 7, 1)):
            for step in range(0, 40):
                stamp = start + timedelta(minutes=30 * step)
                self.assertEqual(here(stamp), local(stamp, zone))
