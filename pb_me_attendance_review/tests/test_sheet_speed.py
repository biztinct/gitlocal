"""The month list must ask the database the same number of questions however
many days it holds, and must answer exactly what the row-by-row reading did."""
import hashlib
import json
from datetime import datetime, timedelta

import pytz

from odoo import Command, fields
from odoo.tests.common import TransactionCase, tagged
from odoo.addons.pb_attendance_policy.models.work_rules import defaults
from odoo.addons.pb_me_attendance_review import sheet
from odoo.addons.pb_me_attendance_review.review import local

ZONE = 'Asia/Ho_Chi_Minh'


@tagged('post_install', '-at_install')
class TestSheetSpeed(TransactionCase):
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

    def month(self):
        self.env.flush_all()
        self.env.invalidate_all()
        before = self.env.cr.sql_log_count
        result = self.review._handle({'op': 'timesheets', 'from': str(self.first),
                                      'to': str(self.first + timedelta(days=30))})
        return result['rows'], self.env.cr.sql_log_count - before

    def test_queries_do_not_grow_with_rows(self):
        self.staff(4)
        self.month()  # fill the caches that live longer than a request
        few, asked_few = self.month()
        self.staff(8)
        many, asked_many = self.month()
        self.assertEqual((len(few), len(many)), (4 * self.DAYS, 12 * self.DAYS))
        self.assertEqual(asked_many, asked_few, 'The month list asks more questions when it holds more days.')

    def test_queries_past_the_prefetch_limit(self):
        """More days than the ORM reads ahead in one go (1,000 rows)."""
        self.patch(type(self), 'DAYS', 3)
        self.staff(3)
        self.month()
        _few, asked_few = self.month()
        rows = self.env['hr.shift.planning'].sudo().search([('company_id', '=', self.company.id)])
        # Many copies of the same days, straight in: only the reading counts.
        self.env.cr.execute("SELECT column_name FROM information_schema.columns "
                            "WHERE table_name='hr_shift_planning' AND column_name NOT IN ('id', 'ack_token')")
        columns = ', '.join('"%s"' % c for c, in self.env.cr.fetchall())
        self.env.cr.execute(f"INSERT INTO hr_shift_planning ({columns}) SELECT {columns} FROM hr_shift_planning, "
                            f"generate_series(1, 260) WHERE id IN %s", [tuple(rows.ids)])
        many, asked_many = self.month()
        self.assertEqual(len(many), 9 * 261)
        self.assertEqual(asked_many, asked_few)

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
