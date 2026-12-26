from datetime import datetime, timedelta
from unittest.mock import patch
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
        supervisor = cls.env['hr.employee'].create(dict(
            name='Review supervisor', user_id=cls.manager.id, company_id=company.id))
        # When leave approvals are installed, a new manager also becomes the
        # leave approver, which needs an internal user. Keep the portal login.
        cls.employee.write(dict(parent_id=supervisor.id, **(
            {'leave_manager_id': False} if 'leave_manager_id' in cls.employee._fields else {})))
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

    def ready_and_confirmed(self, service):
        self.review._handle(dict(self.proposal(self.review), op='save'))
        row = self.sheet()
        self.assertEqual(row['state'], 'ready')
        service._handle(dict(op='confirm_days', items=[row]))
        self.assertEqual(self.sheet()['state'], 'yes')
        return row

    def test_unconfirm_days(self):
        row = self.ready_and_confirmed(self.team)
        undo = dict(op='unconfirm_days', items=[{'id': row['id']}])
        # Reopen is offered per row: mine only for the person who confirmed.
        self.assertTrue(self.sheet()['mine'])
        admin_row = self.review._handle({'op': 'timesheets', 'from': str(self.day), 'to': str(self.day)})['rows'][0]
        self.assertEqual((admin_row['state'], admin_row['mine']), ('yes', False))
        # A team manager can undo their own check; the day is Ready again.
        self.assertEqual(self.team._handle(undo), {'count': 1})
        self.assertEqual(self.sheet()['state'], 'ready')
        with self.assertRaises(UserError):
            self.team._handle(undo)
        # An attendance manager may undo a team manager's check.
        self.team._handle(dict(op='confirm_days', items=[row]))
        self.review._handle(undo)
        self.assertEqual(self.sheet()['state'], 'ready')
        # A team manager may not undo someone else's check.
        self.review._handle(dict(op='confirm_days', items=[row]))
        self.assertFalse(self.sheet()['mine'])
        with self.assertRaises(UserError):
            self.team._handle(undo)
        self.assertEqual(self.sheet()['state'], 'yes')
        # Duplicates and days outside the team are refused.
        with self.assertRaises(AccessError):
            self.review._handle(dict(op='unconfirm_days', items=[{'id': row['id']}, {'id': row['id']}]))
        self.employee.parent_id = False
        with self.assertRaises(AccessError):
            self.team._handle(undo)

    def test_unconfirm_refused_on_closed_day(self):
        row = self.ready_and_confirmed(self.review)
        # Close the day as payroll would (the roster refuses a direct state write once hours exist).
        self.env.cr.execute("UPDATE hr_shift_planning SET state = 'completed' WHERE id = %s", [self.roster.id])
        self.roster.invalidate_recordset(['state'])
        with self.assertRaises(UserError):
            self.review._handle(dict(op='unconfirm_days', items=[{'id': row['id']}]))
        self.assertTrue(self.env['pb.team.day.confirmation'].search([('roster_id', '=', self.roster.id)]))

    def test_rows_carry_late_and_rules(self):
        self.review._handle(dict(self.proposal(self.review), op='save'))
        res = self.team._handle({'op': 'timesheets', 'from': str(self.day), 'to': str(self.day)})
        row = res['rows'][0]
        self.assertEqual((row['late'], row['ded'], row['pol'], row['cat']), (0, 0, self.policy.id, 'worker'))
        self.assertFalse(row['live'])  # a past, counted day is never "At work"
        book = res['rules'][str(self.policy.id)]
        self.assertEqual(book['name'], 'Policy test')
        self.assertEqual(book['bands']['worker'], [
            dict(min=0, max=10, hours=0, pay_late=False), dict(min=10, max=None, hours=4, pay_late=False)])
        self.assertEqual([b['hours'] for b in book['bands']['manager']], [0, 1])
        shift = book['shifts'][0]
        self.assertEqual((shift['name'], shift['break_start'], shift['break_hours'], shift['normal_end']),
                         ('Policy test long day', 4, 1, 9))
        self.assertEqual(set(shift), {'name', 'start', 'end', 'break_start', 'break_hours', 'second_break_start',
                                      'second_break_hours', 'normal_hours', 'normal_end'})

    def test_row_shows_late_deduction(self):
        # The clock-in itself is 15 min late (not a typed correction).
        self.env['pb.clock.connector.event'].sudo().search([('row_hash', '=', 'policy-test-0')]).write(
            {'punch_local': self.start_local+timedelta(minutes=15)})
        self.review._handle(dict(self.proposal(self.review), op='save'))
        row = self.sheet()
        # 15 min late is in the 10+ min step: 4 h taken off the time worked.
        self.assertEqual((row['state'], row['late'], row['ded']), ('ready', 15, 240))
        self.assertFalse(row['mine'])

    def test_preview_lights_the_late_step(self):
        values = dict(self.proposal(self.review), first=str(self.start_local+timedelta(minutes=15)))
        preview = self.review._handle(dict(values, op='preview'))
        self.assertEqual((preview['late'], preview['step'], preview['pol'], preview['cat']),
                         (15, 1, self.policy.id, 'worker'))
        self.assertEqual(preview['deduction'], 240)
        self.assertEqual(len(preview['steps']), 2)
        on_time = self.review._handle(dict(self.proposal(self.review), op='preview'))
        self.assertEqual((on_time['late'], on_time['step'], on_time['deduction']), (0, 0, 0))

    def test_bounded_flags_match_full_history(self):
        other = self.roster.copy({'date': self.day-timedelta(days=2), 'state': 'draft',
                                  'start_datetime': self.start-timedelta(days=2),
                                  'end_datetime': self.start-timedelta(days=2, hours=-13)})
        self.review.sudo().create(dict(roster_id=other.id, company_id=self.env.company.id,
            employee_id=self.employee.id, day=other.date, action='ask', reason='Outside the range'))
        full = self.review._flags([])
        self.assertEqual({d['id'] for d in full}, {self.roster.id, other.id})
        rows = self.env['hr.shift.planning'].search(self.review._domain([]) + [('date', '=', self.day)])
        bounded = self.review._flags([], rows)
        self.assertEqual(bounded, [d for d in full if d['id'] in rows.ids])
        self.assertEqual([d['id'] for d in bounded], [self.roster.id])
        self.assertEqual(self.team._handle({'op': 'timesheets', 'from': str(self.day), 'to': str(self.day)})['rows'][0]['id'],
                         self.roster.id)

    # ------------------------------------------------ ATTREVIEW-V2 P2: On leave
    def leave_world(self, independent=False, paths=False):
        """A past no-punch day, an HR lead, two kinds of leave and the
        company's time-off route (their manager, then the HR lead). With
        `paths`, the company follows its leave approval paths (LEAVESETUP)
        where that module is installed; else the standard time-off route."""
        import copy
        from odoo.addons.pb_timeoff.models.hr_leave_approval import LEAVE_PROCESS_KEY
        company = self.env.company
        if 'pb_lp_adopted' in company._fields:
            company.sudo().pb_lp_adopted = paths
        self.env['pb.clock.connector.event'].sudo().search([('connector_id', '=', self.connector.id)]).unlink()
        self.officer = self.env['res.users'].with_context(no_reset_password=True).create(dict(
            name='Leave officer', login='review-leave-officer', company_id=company.id,
            company_ids=[Command.set([company.id])],
            group_ids=[Command.set([self.env.ref('base.group_user').id,
                                    self.env.ref('hr_holidays.group_hr_holidays_user').id])]))
        self.env['hr.leave']._approval_seed_default(company)
        role = self.env['biz.approval.role'].search([('key', '=', 'hr_lead')], limit=1)
        Resp = self.env['biz.approval.responsibility'].sudo().with_context(active_test=False)
        held = Resp.search([('company_id', '=', company.id), ('role_id', '=', role.id), ('scope_key', '=', '')])
        if held:
            held.write(dict(user_id=self.officer.id, backup_user_id=False, active=True))
        else:
            Resp.create(dict(company_id=company.id, role_id=role.id, scope_key='', user_id=self.officer.id))
        process = self.env['biz.approval.process']._by_key(LEAVE_PROCESS_KEY)
        flow = self.env['biz.approval.workflow'].sudo().search([
            ('company_id', '=', company.id), ('process_id', '=', process.id), ('managed_by', '=', False)], limit=1)
        live = flow.published_version_id
        if live.definition['safeguards']['independent'] != independent:
            definition = copy.deepcopy(live.definition)
            definition['safeguards']['independent'] = independent
            draft = self.env['biz.approval.workflow.version'].sudo().create(dict(
                workflow_id=flow.id, revision=live.revision + 1, status='draft', definition=definition))
            engine = self.env['biz.approval.engine'].with_context(approval_skip_coverage=True)
            checks = engine.validate_for_publish(draft.id)
            engine.publish(draft.id, confirmations=[w['code'] for w in checks['warnings']])
        Kind = self.env['hr.leave.type']
        self.kind = Kind.create(dict(name='Review leave', requires_allocation=False, request_unit='half_day',
                                     leave_validation_type='both', company_id=company.id))
        self.counted = Kind.create(dict(name='Review counted', requires_allocation=True, request_unit='day',
                                        leave_validation_type='both', company_id=company.id))
        self.item.write({'state': 'review', 'note': 'No clock records'})

    def leave_detail(self, service):
        return service._handle(dict(op='detail', id=self.roster.id))

    def send_leave(self, service, kind=None, note='Called in sick'):
        day = self.leave_detail(service)
        return service._handle(dict(op='leave', id=self.roster.id, version=day['version'],
                                    type=(kind or self.kind).id, note=note))

    def the_leave(self):
        return self.env['hr.leave'].search([('employee_id', '=', self.employee.id),
                                            ('request_date_from', '=', self.day)])

    def flags(self):
        return [d for d in self.review._flags([]) if d['id'] == self.roster.id]

    def test_leave_by_attendance_manager(self):
        self.leave_world()
        day = self.leave_detail(self.review)
        self.assertTrue(day['can_leave'])
        options = self.review._handle(dict(op='leave_options', id=self.roster.id))
        self.assertFalse(options['problem'])
        names = [k['name'] for k in options['kinds']]
        self.assertIn('Review leave', names)
        counted = next(k for k in options['kinds'] if k['id'] == self.counted.id)
        self.assertEqual((counted['counted'], counted['left']), (True, 0))
        preview = self.review._handle(dict(op='leave_preview', id=self.roster.id, type=self.kind.id))
        self.assertEqual((preview['amount'], preview['self_step'], preview['names']), (1, False, 'Review supervisor'))
        self.assertFalse(self.the_leave(), 'the dry run leaves nothing behind')
        # no balance: a plain sentence, nothing sent
        with self.assertRaisesRegex(UserError, 'no days left'):
            self.send_leave(self.review, self.counted)
        self.send_leave(self.review)
        leave = self.the_leave()
        self.assertEqual((leave.state, leave.holiday_status_id, leave.employee_id), ('confirm', self.kind, self.employee))
        self.assertEqual((leave.request_date_from, leave.request_date_to), (self.day, self.day))
        self.assertTrue(leave.pb_backdated)
        self.assertIn('Marked as leave by', leave.name)
        self.assertIn('Called in sick', leave.name)
        request = leave.approval_request_id
        self.assertEqual(request.state, 'pending')
        # the day waits, with the leave pill, and only one request can be sent
        listed = [d for d in self.review._handle({'op': 'list'})['days'] if d['id'] == self.roster.id]
        self.assertEqual([(d['status'], d['lv']) for d in listed], [(1, 'wait')])
        self.assertEqual(self.flags()[0]['status'], 1)
        self.assertEqual(self.flags()[0]['lv'], 'wait')
        row = self.sheet()
        self.assertEqual((row['state'], row['leave']), ('wait', 'wait'))
        day = self.leave_detail(self.review)
        self.assertEqual((day['leave']['state'], day['leave']['kind'], day['leave']['waiting_for']),
                         ('wait', 'Review leave', 'Review supervisor'))
        self.assertFalse(day['can_leave'])
        with self.assertRaises(UserError):
            self.send_leave(self.review)
        with self.assertRaises(UserError):
            self.review._handle(dict(op='return', id=self.roster.id, version=day['version'], reason='Back'))
        self.assertEqual(len(self.the_leave()), 1)
        return leave

    def decide(self, leave, user, action):
        request = leave.approval_request_id.sudo()
        step = request.step_ids.filtered(lambda s: s.status == 'active')[:1]
        self.env['biz.approval.engine'].with_user(user).sudo().decide(request.id, step.key, action, 'Checked by test')

    def test_leave_approved_excuses_the_day(self):
        leave = self.test_leave_by_attendance_manager()
        self.decide(leave, self.manager, 'approve')
        self.decide(leave, self.officer, 'approve')
        self.assertEqual(leave.state, 'validate')
        # the day has review history (the leave step itself) and still leaves the lists
        self.assertTrue(self.review._history(self.roster))
        self.assertEqual(self.flags(), [])
        self.assertEqual(self.team._handle({'op': 'timesheets', 'from': str(self.day), 'to': str(self.day)})['rows'], [])

    def test_leave_refused_comes_back(self):
        leave = self.test_leave_by_attendance_manager()
        self.decide(leave, self.manager, 'reject')
        self.assertEqual(leave.state, 'refuse')
        flag = self.flags()[0]
        self.assertEqual((flag['status'], flag['lv']), (0, 'back'))
        self.assertEqual(self.sheet()['state'], 'check')
        day = self.leave_detail(self.review)
        self.assertEqual(day['log'][0]['action'], 'leave_refused')
        self.assertTrue(day['can_leave'])
        # Sent again: the earlier refusal stays in the history.
        self.send_leave(self.review)
        day = self.leave_detail(self.review)
        self.assertEqual([line['action'] for line in day['log']][:3], ['leave', 'leave_refused', 'leave'])

    def test_leave_by_team_manager_counts_as_manager_step(self):
        self.leave_world(independent=False)
        preview = self.team._handle(dict(op='leave_preview', id=self.roster.id, type=self.kind.id))
        self.assertEqual((preview['self_step'], preview['names']), (True, 'Leave officer'))
        self.assertFalse(self.the_leave())
        self.send_leave(self.team)
        leave = self.the_leave()
        request = leave.approval_request_id.sudo()
        self.assertEqual(request.state, 'pending')
        done = request.decision_ids
        self.assertEqual((done.user_id, done.action), (self.manager, 'approve'))
        self.assertEqual(request.step_ids.filtered(lambda s: s.status == 'active').seat_ids.acting_user_id, self.officer)
        self.assertEqual(self.leave_detail(self.team)['leave']['waiting_for'], 'Leave officer')
        self.assertTrue(self.leave_detail(self.team)['leave']['request'])

    def test_leave_team_manager_blocked_by_independence(self):
        # Independence on and no backup: nobody could approve the manager
        # step, so nothing is sent and the screen says why.
        self.leave_world(independent=True)
        Requests = self.env['biz.approval.request'].sudo()
        before = Requests.search_count([('res_model', '=', 'hr.leave')])
        with self.assertRaisesRegex(UserError, 'add another approver'):
            self.team._handle(dict(op='leave_preview', id=self.roster.id, type=self.kind.id))
        with self.assertRaisesRegex(UserError, 'add another approver'):
            self.send_leave(self.team)
        self.assertFalse(self.the_leave())
        self.assertFalse(self.review._history(self.roster))
        # no approval request is left behind either
        self.assertEqual(Requests.search_count([('res_model', '=', 'hr.leave')]), before)

    def test_leave_never_reported_approved_when_not_applied(self):
        # The only step says yes but the leave itself cannot be approved:
        # refused in plain words, nothing saved.
        self.leave_world(independent=False)
        only = self.env['hr.leave.type'].create(dict(name='Manager only apply', requires_allocation=False,
            request_unit='day', leave_validation_type='manager', company_id=self.env.company.id))
        Requests = self.env['biz.approval.request'].sudo()
        before = Requests.search_count([('res_model', '=', 'hr.leave')])
        def broken(leave, request):
            raise UserError('Apply failed')
        with patch.object(type(self.env['hr.leave']), '_approval_apply', broken):
            with self.assertRaisesRegex(UserError, 'could not be made') as caught:
                self.send_leave(self.team, only)
        self.assertEqual(caught.exception.pb_code, 'cannot')
        self.assertFalse(self.the_leave())
        self.assertFalse(self.review._history(self.roster))
        self.assertEqual(Requests.search_count([('res_model', '=', 'hr.leave')]), before)

    def test_leave_not_offered_on_a_reviewed_day(self):
        self.leave_world()
        # A reviewed day (status 2): saved, and the calculation cleared it.
        self.review.sudo().create(dict(roster_id=self.roster.id, company_id=self.env.company.id,
            employee_id=self.employee.id, day=self.day, action='save', reason='Checked'))
        self.env.cr.execute("UPDATE hr_shift_planning SET pb_calculation_status = %s WHERE id = %s",
                            ['In timesheets; attendance and overtime approval required', self.roster.id])
        self.item.write({'state': 'done'})
        self.roster.invalidate_recordset()
        self.assertEqual(self.flags()[0]['status'], 2)
        self.assertFalse(self.leave_detail(self.review)['can_leave'])
        options = self.review._handle(dict(op='leave_options', id=self.roster.id))
        self.assertEqual(options['problem_code'], 'reviewed')
        with self.assertRaisesRegex(UserError, 'already reviewed'):
            self.send_leave(self.review)
        self.assertFalse(self.the_leave())

    def test_leave_history_line_is_built_on_the_screen(self):
        # The page writes "Marked as leave by <name>" in its own language: the
        # history carries only the note, and a date it can format.
        self.leave_world()
        self.send_leave(self.review, note='Phoned in sick')
        line = self.leave_detail(self.review)['log'][0]
        self.assertEqual((line['action'], line['reason']), ('leave', 'Phoned in sick'))
        self.assertRegex(line['when'], r'^\d{4}-\d{2}-\d{2} \d{2}:\d{2}$')
        self.assertIn('Marked as leave by', self.the_leave().name)

    def test_leave_team_manager_never_uses_an_exception(self):
        # Independence on, an approval exception arranged for the team
        # manager, no backup: this screen never uses the exception. Nothing
        # is sent and nothing is left behind.
        self.leave_world(independent=True)
        from odoo.addons.pb_timeoff.models.hr_leave_approval import LEAVE_PROCESS_KEY
        grant = self.env['biz.approval.exception.grant'].sudo().create(dict(
            company_id=self.env.company.id, process_id=self.env['biz.approval.process']._by_key(LEAVE_PROCESS_KEY).id,
            user_ids=[Command.set([self.manager.id])], conflicts=['maker', 'submitter', 'subject'],
            reason='Small team cover'))
        Decision = self.env['biz.approval.decision'].sudo()
        before = Decision.search_count([])
        with self.assertRaisesRegex(UserError, 'do not let you approve leave that you send'):
            self.team._handle(dict(op='leave_preview', id=self.roster.id, type=self.kind.id))
        with self.assertRaisesRegex(UserError, 'do not let you approve leave that you send'):
            self.send_leave(self.team)
        self.assertFalse(self.the_leave())
        self.assertFalse(self.review._history(self.roster))
        self.assertEqual(Decision.search_count([]), before)
        self.assertFalse(Decision.search_count([('exception_grant_id', '=', grant.id)]))

    def test_leave_team_manager_one_step_route_approves(self):
        # A kind that only needs the manager: the team manager's choice is
        # the whole approval, and the preview says so before sending.
        self.leave_world(independent=False)
        only = self.env['hr.leave.type'].create(dict(name='Manager only', requires_allocation=False,
            request_unit='day', leave_validation_type='manager', company_id=self.env.company.id))
        preview = self.team._handle(dict(op='leave_preview', id=self.roster.id, type=only.id))
        self.assertEqual((preview['self_step'], preview['approved']), (True, True))
        self.assertFalse(self.the_leave())
        self.send_leave(self.team, only)
        self.assertEqual(self.the_leave().state, 'validate')
        self.assertEqual(self.flags(), [])

    def test_leave_team_manager_on_approval_paths(self):
        # Leave approval paths in use: the person who entered the leave is
        # never asked to approve it, so the team manager's step is left out
        # by the path itself and the request goes on to HR.
        if 'pb_lp_adopted' not in self.env.company._fields:
            self.skipTest('leave approval paths are not installed')
        self.leave_world(independent=False, paths=True)
        preview = self.team._handle(dict(op='leave_preview', id=self.roster.id, type=self.kind.id))
        self.assertEqual((preview['self_step'], preview['approved'], preview['names']), (False, False, 'Leave officer'))
        self.send_leave(self.team)
        request = self.the_leave().approval_request_id.sudo()
        self.assertEqual(request.state, 'pending')
        self.assertFalse(request.decision_ids)

    def am_user(self, backup=None):
        """An attendance manager who is also the company's HR lead."""
        am = self.env['res.users'].with_context(no_reset_password=True).create(dict(
            name='Lead attendance manager', login='review-leave-am', company_id=self.env.company.id,
            company_ids=[Command.set([self.env.company.id])],
            group_ids=[Command.set([self.env.ref('base.group_user').id,
                                    self.env.ref('hr_attendance.group_hr_attendance_manager').id])]))
        role = self.env['biz.approval.role'].search([('key', '=', 'hr_lead')], limit=1)
        self.env['biz.approval.responsibility'].sudo().search([
            ('company_id', '=', self.env.company.id), ('role_id', '=', role.id), ('scope_key', '=', '')]).write(
            # HR lead is a group role: a second person in the group is its
            # backup (the engine never reads a group's stored backup).
            dict(user_id=am.id, **({'pool_user_ids': [Command.set((am | backup).ids if backup else am.ids)]}
                                   if role.is_pool else {'backup_user_id': backup.id if backup else False})))
        return self.review.with_user(am).with_company(self.env.company)

    def test_leave_attendance_manager_own_entry(self):
        # Independence on and the sender is the HR lead with no backup: the
        # refusal says why in plain words, and nothing is sent.
        self.leave_world(independent=True)
        service = self.am_user()
        with self.assertRaisesRegex(UserError, 'do not let you approve leave that you send') as caught:
            service._handle(dict(op='leave_preview', id=self.roster.id, type=self.kind.id))
        self.assertEqual(caught.exception.pb_code, 'own_entry')
        self.assertFalse(self.the_leave())

    def test_leave_independence_with_backup(self):
        # Independence on and a backup named for the HR lead: the request
        # goes ahead and the backup takes the HR lead's step.
        self.leave_world(independent=True)
        service = self.am_user(backup=self.officer)
        preview = service._handle(dict(op='leave_preview', id=self.roster.id, type=self.kind.id))
        self.assertEqual((preview['self_step'], preview['names']), (False, 'Review supervisor'))
        self.send_leave(service)
        request = self.the_leave().approval_request_id.sudo()
        self.assertEqual(request.state, 'pending')
        lead = request.step_ids.filtered(lambda s: s.status == 'pending')
        self.assertEqual(lead.seat_ids.acting_user_id, self.officer)

    def test_leave_past_day_tells_hr(self):
        # D2: a person who is not HR marks a past day; HR is told once.
        self.leave_world(independent=False)
        self.kind.pb_backdate_alert = True
        self.send_leave(self.team)
        leave = self.the_leave()
        self.assertTrue(leave.pb_backdated)
        todo = leave.sudo().activity_ids.filtered(lambda a: a.user_id == self.officer)
        self.assertEqual(len(todo), 1)

    def test_leave_kind_must_be_one_they_can_use(self):
        self.leave_world()
        other = self.env['res.company'].create(dict(name='Other review company'))
        foreign = self.env['hr.leave.type'].create(dict(name='Other company leave', requires_allocation=False,
                                                        company_id=other.id))
        bad = [foreign]
        if 'pb_ls_hr_only' in self.kind._fields:
            bad.append(self.env['hr.leave.type'].create(dict(name='HR only leave', requires_allocation=False,
                                                             company_id=self.env.company.id, pb_ls_hr_only=True)))
        offered = {k['id'] for k in self.review._handle(dict(op='leave_options', id=self.roster.id))['kinds']}
        for kind in bad:
            self.assertNotIn(kind.id, offered)
            with self.assertRaisesRegex(UserError, 'Choose a kind of leave'):
                self.send_leave(self.review, kind)
        self.assertFalse(self.the_leave())

    def test_leave_not_offered_before_joining(self):
        self.leave_world()
        self.employee.date_of_joining = self.day + timedelta(days=1)
        self.assertFalse(self.leave_detail(self.review)['can_leave'])
        options = self.review._handle(dict(op='leave_options', id=self.roster.id))
        self.assertIn('before Policy test worker joined', options['problem'])
        self.assertEqual(options['problem_code'], 'before_joining')
        with self.assertRaisesRegex(UserError, 'joined') as caught:
            self.send_leave(self.review)
        self.assertEqual(caught.exception.pb_code, 'before_joining')

    def test_leave_refusals(self):
        self.leave_world()
        other = self.employee.copy({'name': 'Another worker', 'barcode': '88123499', 'parent_id': False})
        row = self.roster.copy({'employee_id': other.id})
        for op in ('leave_options', 'leave_preview', 'leave'):
            with self.assertRaises(AccessError):
                self.team._handle(dict(op=op, id=row.id, type=self.kind.id))
        # existing leave on the day: one plain sentence, nothing to send
        self.env['hr.leave'].create(dict(name='Own request', employee_id=self.employee.id,
            holiday_status_id=self.kind.id, request_date_from=self.day, request_date_to=self.day))
        options = self.review._handle(dict(op='leave_options', id=self.roster.id))
        self.assertEqual(options['problem'], 'Policy test worker already has leave on this day.')
        # a stable key travels with every sentence, so the page can say it in Vietnamese
        self.assertEqual(options['problem_code'], 'overlap')
        self.assertNotIn('suggest', options)
        with self.assertRaisesRegex(UserError, 'already has leave on this day') as caught:
            self.send_leave(self.review)
        self.assertEqual(caught.exception.pb_code, 'overlap')

    def test_leave_refused_on_a_day_with_clock_records(self):
        # the fixture's day has both clock records
        self.assertFalse(self.leave_detail(self.review)['can_leave'])
        options = self.review._handle(dict(op='leave_options', id=self.roster.id))
        self.assertIn('clock records', options['problem'])
        self.assertEqual(options['problem_code'], 'has_clock')
        with self.assertRaisesRegex(UserError, 'clock records'):
            self.review._handle(dict(op='leave', id=self.roster.id, version=self.leave_detail(self.review)['version'],
                                     type=1, note=''))


    def test_unplanned_day_review_and_scope(self):
        emp = self.employee
        tomorrow = fields.Date.today()+timedelta(days=10)
        pick = dict(person=emp.id, date=str(tomorrow), end=str(tomorrow),
                    kind='assign', shift=self.template.id, reason='Workshop confirmed')
        with self.assertRaises(AccessError):
            self.team._handle(dict(pick, op='day_view', person=emp.parent_id.id))
        plan = self.team._handle(dict(pick, op='day_preview'))
        self.assertEqual(plan['changed'], [str(tomorrow)])
        result = self.team._handle(dict(pick, op='day_send', signature=plan['signature']))
        self.assertEqual(result['state'], 'waiting')
        check = dict(person=emp.id, date=str(tomorrow), op='day_view')
        request = self.review._handle(check)['history'][0]
        decision = dict(check, op='day_decide', request=request['id'], decision='apply')
        with self.assertRaises(AccessError):
            self.team._handle(decision)
        self.assertEqual(self.review._handle(decision)['state'], 'applied')
        with self.assertRaises(UserError):
            self.review._handle(decision)
        calendar = self.team._handle(check)['days']
        self.assertEqual(calendar[tomorrow.day-1]['shifts'][0]['state'], 'published')
        with self.assertRaises(UserError):
            self.review._handle(dict(pick, op='day_send', signature=plan['signature']))
        remove = dict(pick, kind='remove')
        preview = self.review._handle(dict(remove, op='day_preview'))
        self.review._handle(dict(remove, op='day_send', signature=preview['signature']))
        self.assertFalse(self.team._handle(check)['days'][tomorrow.day-1]['shifts'])

    def test_protect_punches_and_route_leave(self):
        pick = dict(person=self.employee.id, date=str(self.day), end=str(self.day),
                    kind='remove', reason='Check attendance')
        preview = self.review._handle(dict(pick, op='day_preview'))
        self.assertFalse(preview['changed'])
        self.assertTrue(preview['skipped'])
        for kind in ('leave', 'reopen', 'other'):
            item = dict(pick, kind=kind, part='morning')
            plan = self.review._handle(dict(item, op='day_preview'))
            sent = self.review._handle(dict(item, op='day_send', signature=plan['signature']))
            self.assertEqual(sent['state'], 'waiting')
        self.assertEqual(self.roster.state, 'published')


    def test_pause_and_resume_roster_generation(self):
        first = fields.Date.today() + timedelta(days=30)
        pattern = self.env['pb.shift.pattern'].create(dict(
            name='Daily test', start_date=first, cycle_days=1,
            slot_ids=[(0, 0, dict(day_index=0, template_id=self.template.id))],
            team_ids=[(0, 0, dict(name='A'))]))
        self.env['pb.shift.pattern.member'].create(dict(
            employee_id=self.employee.id, team_id=pattern.team_ids.id, pattern_id=pattern.id))
        engine = self.env['pb.shift.pattern.engine']
        last = first + timedelta(days=1)

        def wanted():
            return list(engine._pb_wanted(pattern, first, last, first)[0])

        def send(kind, day):
            payload = dict(kind=kind, person=self.employee.id, date=str(day),
                           end=str(day), reason='Change in workshop schedule')
            preview = self.review._handle(dict(payload, op='day_preview'))
            self.review._handle(dict(payload, op='day_send', signature=preview['signature']))

        self.assertEqual(len(wanted()), 2)
        send('pause', first)
        self.assertFalse(wanted())
        send('resume', last)
        self.assertEqual(wanted(), [(self.employee.id, str(last))])
