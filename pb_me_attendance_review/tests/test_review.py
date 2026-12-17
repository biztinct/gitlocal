from datetime import datetime, timedelta
import pytz
from odoo import Command, fields
from odoo.tests.common import TransactionCase, tagged
from odoo.exceptions import UserError, AccessError


@tagged('post_install', '-at_install')
class TestPortalReview(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        company = cls.env['res.company'].create({'name': 'Attendance policy test company'})
        cls.env = cls.env['res.company'].with_company(company).env
        cls.employee = cls.env['hr.employee'].create({'name': 'Policy test worker', 'barcode': '991234567',
            'company_id': cls.env.company.id, 'pb_attendance_category': 'worker'})
        cls.template = cls.env['hr.shift.template'].create({'name': 'Policy test long day', 'code': 'TEST-REVIEW',
            'company_id': cls.env.company.id, 'start_hour': 7.5, 'end_hour': 20.5, 'break_duration': 1., 'shift_type': 'morning'})
        cls.policy = cls.env['pb.attendance.policy'].create({'name': 'Policy test', 'company_id': cls.env.company.id,
            'tz': 'Asia/Ho_Chi_Minh', 'shift_ids': [Command.create({'template_id': cls.template.id,
            'normal_end_offset': 9., 'break_start_offset': 4., 'break_hours': 1.})],
            'band_ids': [Command.create({'category': category, 'minimum': 0, 'maximum': 10, 'hours': 0, 'confirmed': True}) for category in ('worker','manager')]
            + [Command.create({'category': category, 'minimum': 10, 'open_ended': True, 'hours': hours, 'confirmed': True}) for category,hours in [('worker',4),('manager',1)]]})
        cls.employee.pb_attendance_policy_id = cls.policy
        cls.day = fields.Date.today()-timedelta(days=fields.Date.today().weekday()+7)
        cls.zone = pytz.timezone('Asia/Ho_Chi_Minh')
        cls.start_local = datetime.combine(cls.day, datetime.min.time()).replace(hour=7, minute=30)
        cls.start = cls.zone.localize(cls.start_local).astimezone(pytz.utc).replace(tzinfo=None)
        cls.roster = cls.env['hr.shift.planning'].create({'employee_id': cls.employee.id, 'company_id': cls.env.company.id,
            'shift_template_id': cls.template.id, 'date': cls.day, 'start_datetime': cls.start,
            'end_datetime': cls.start+timedelta(hours=13), 'pb_policy_id': cls.policy.id})
        cls.connector = cls.env['pb.clock.connector'].create({'name': 'Policy test PC', 'company_id': cls.env.company.id,
            'source_group': 'policy-test', 'tz': 'Asia/Ho_Chi_Minh', 'history_from': cls.day})
        for number, dt in enumerate([cls.start_local, cls.start_local+timedelta(hours=13)]):
            cls.env['pb.clock.connector.event'].sudo().create({'connector_id': cls.connector.id,
                'row_hash': 'policy-test-'+str(number), 'state': 'ready', 'user_code': cls.employee.barcode,
                'punch_local': dt, 'raw_json': '{}'})

        cls.policy.action_activate()
        cls.roster.action_publish()
        from odoo.addons.pb_attendance_policy.models.work_rules import defaults
        cls.rule = cls.env['pb.work.rules'].create(dict(name='Test team', date_from=cls.day,
            company_id=company.id, values=defaults()))
        cls.rule.action_activate()
        cls.review = cls.env['pb.team.day.review']
        cls.item = cls.review._queue(cls.roster)
        cls.item.write({'state': 'review', 'note': 'Check the shift'})
        cls.manager = cls.env['res.users'].with_context(no_reset_password=True).create(dict(
            name='Review supervisor', login='team-supervisor-review-qa', company_id=company.id,
            company_ids=[Command.set([company.id])],
            group_ids=[Command.set([cls.env.ref('base.group_portal').id])]))
        cls.employee.parent_id = cls.env['hr.employee'].create(dict(
            name='Review supervisor', user_id=cls.manager.id, company_id=company.id))
        cls.team = cls.review.with_user(cls.manager).with_company(company)

    def detail(self, service):
        return service._handle(dict(op='detail', id=self.roster.id))

    def proposal(self, service):
        day = self.detail(service)
        return dict(id=self.roster.id, version=day['version'], shift=self.template.id,
                    first=day['punches'][0], last=day['punches'][-1], reason='Confirmed at work')

    def test_scope_and_no_direct_rights(self):
        self.assertEqual([r['id'] for r in self.team._handle({'op': 'list'})['days']], [self.roster.id])
        other = self.employee.copy({'name': 'Another worker', 'barcode': '88123456', 'parent_id': False})
        row = self.roster.copy({'employee_id': other.id})
        for action in ('detail', 'preview', 'ask', 'save', 'publish'):
            with self.assertRaises(AccessError):
                self.team._handle({'op': action, 'id': row.id})
        with self.assertRaises(AccessError):
            self.team._handle({'op': 'batch', 'items': [self.proposal(self.team)]})
        self.manager.approval_supervisor_blocked_company_ids = [Command.link(self.env.company.id)]
        with self.assertRaises(AccessError):
            self.detail(self.team)

    def test_preview_suggest_review_and_repeat(self):
        values = self.proposal(self.team)
        original = self.roster.write_date
        preview = self.team._handle(dict(values, op='preview'))
        self.assertEqual((preview['normal'], preview['overtime'], preview['breaks']), (480, 240, 60))
        self.assertFalse(self.roster.pb_attendance_id)
        self.assertEqual(self.roster.write_date, original)
        self.team._handle(dict(values, op='save'))
        self.assertFalse(self.roster.pb_attendance_id)
        self.assertEqual(self.detail(self.review)['proposal']['last'], values['last'])
        with self.assertRaises(UserError):
            self.review._handle(dict(values, op='save'))
        self.review._handle(dict(self.proposal(self.review), op='save'))
        self.assertEqual(self.roster.pb_normal_hours, 8)
        self.assertEqual(self.roster.pb_overtime_hours, 4)
        self.assertEqual(self.item.state, 'done')
        self.assertEqual(self.team._handle({'op': 'list'})['days'][0]['status'], 2)
        self.assertEqual(self.detail(self.team)['punches'], [values['first'], values['last']])

    def test_correction_waits_and_can_be_returned(self):
        values = self.proposal(self.team)
        values['last'] = str(self.start_local+timedelta(hours=11))
        self.assertTrue(self.team._handle(dict(values, op='preview'))['correction'])
        self.team._handle(dict(values, op='save'))
        self.assertFalse(self.roster.pb_attendance_id)
        self.assertFalse(self.roster.pb_corrected_out)
        self.assertFalse(self.detail(self.review)['submitted'])
        self.review._handle(dict(self.proposal(self.review), op='return'))
        self.assertFalse(self.detail(self.team)['pending'])
        self.assertEqual(len(self.detail(self.team)['log']), 2)

    def test_invalid_and_protected(self):
        values = self.proposal(self.review)
        for patch in ({'last': values['first']}, {'shift': -1}, {'extra': 800}, {'reason': '  '}):
            with self.assertRaises(UserError), self.env.cr.savepoint():
                self.review._handle(dict(values, op='save', **patch))
        self.roster.action_complete()
        with self.assertRaises(UserError):
            self.review._handle(dict(self.proposal(self.review), op='save'))
        self.assertFalse(self.roster.pb_attendance_id)

    def test_suggestion_scope_and_overtime(self):
        values = dict(self.proposal(self.team), extra=90)
        self.team._handle(dict(values, op='save'))
        self.assertFalse(self.roster.pb_attendance_id)
        self.assertFalse(self.detail(self.review)['stale'])
        for index, delta in enumerate([timedelta(days=1), timedelta(hours=2)]):
            self.env['pb.clock.connector.event'].sudo().create({
                'connector_id': self.connector.id, 'row_hash': 'policy-add-' + str(index),
                'state': 'ready', 'user_code': self.employee.barcode,
                'punch_local': self.start_local + delta, 'raw_json': '{}'})
            self.assertEqual(self.detail(self.review)['stale'], bool(index))
        self.review._handle(dict(self.proposal(self.review), op='return'))
        self.review._handle(dict(self.proposal(self.review), op='save', extra=90, last=values['last']))
        self.assertEqual(self.roster.pb_overtime_hours, 1.5)
        self.assertEqual(self.roster.pb_normal_hours, 8)

    def test_batch(self):
        self.review._handle(dict(op='batch', items=[self.proposal(self.review)], reason='Checked both times'))
        self.assertEqual(self.roster.pb_normal_hours, 8)

    def sheet(self):
        return self.team._handle({'op': 'timesheets', 'from': str(self.day), 'to': str(self.day)})['rows'][0]

    def test_team_check_is_only_preliminary(self):
        issue = self.sheet()
        self.assertEqual(issue['state'], 'check')
        with self.assertRaises(UserError):
            self.team._handle(dict(op='confirm_days', items=[issue]))
        self.review._handle(dict(self.proposal(self.review), op='save'))
        row = self.sheet()
        self.assertEqual((row['state'], row['normal'], row['ot']), ('ready', 480, 240))
        with self.assertRaises(AccessError):
            self.team._handle(dict(op='confirm_days', items=[row, row]))
        with self.assertRaises(UserError):
            self.team._handle(dict(op='confirm_days', items=[issue]))
        self.team._handle(dict(op='confirm_days', items=[row]))
        self.assertEqual(self.sheet()['state'], 'yes')
        self.assertEqual(self.sheet()['approved'], 0)
        self.assertEqual(self.sheet()['by'], self.manager.name)
        with self.assertRaises(UserError):
            self.team._handle(dict(op='confirm_days', items=[row]))
        self.employee.parent_id = False
        with self.assertRaises(AccessError):
            self.team._handle(dict(op='confirm_days', items=[row]))

    def test_approved_afternoon_keeps_hours(self):
        self.env['pb.work.arrangement'].create(dict(employee_id=self.employee.id, kind='afternoon',
            date_from=self.day, date_to=self.day, reason='Morning off approved'))
        vals = dict(self.proposal(self.review), op='save', first=str(self.start_local+timedelta(hours=5)),
                    last=str(self.start_local+timedelta(hours=9)))
        result = self.review._handle(dict(vals, op='preview'))
        self.assertTrue(result['correction'])
        self.assertEqual((result['normal'], result['deduction'], result['overtime']), (240, 0, 0))
        self.assertFalse(self.roster.pb_attendance_id)

    def test_joining_date(self):
        self.employee.date_of_joining = self.day+timedelta(days=1)
        with self.assertRaises(UserError), self.env.cr.savepoint():
            self.roster.copy({'date': self.day-timedelta(days=1), 'state': 'draft',
                              'start_datetime': self.start-timedelta(days=1), 'end_datetime': self.start-timedelta(hours=11)})
