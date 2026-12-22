"""Guided answers use the real settings services, including on undo."""
from unittest.mock import patch

from odoo import Command
from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, tagged

from ..models.packs import Shifts
from ..models.setting_adapters import adapter_for


def shift(name='Night', start='20:00', end='04:00', minutes=30):
    return dict(name=name, start=start, end=end, break_minutes=minutes)


def band(start=1, end=None, hours=.75, paid=True):
    return {'from': start, 'to': end, 'hours': hours, 'pay_late_minutes': paid}


def bands(*rows):
    return {'mode': 'bands', 'groups': {'all': list(rows)}}


def route(*keys, scope='all', **extra):
    return dict(scope=scope, steps=[dict(kind=k) for k in keys], **extra)


@tagged('post_install', '-at_install')
class TestQuestionPacks(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env['ir.config_parameter'].sudo().set_param('pb_settings.live', False)
        cls.company = cls.env['res.company'].create({'name': 'Sample Workshop'})
        cls.service = cls.env['pb.cs.plan'].with_company(cls.company).with_context(lang='en_US')
        cls.plan = cls.service._admin_plan()
        cls.plan.area_ids.write({'enabled': True})

    def pack(self, key):
        q = self.service.env.ref('pb_client_setup.q_' + key)
        pack = adapter_for(self.service.env, q)
        self.assertEqual(pack.name, q.adapter_key)
        if pack.model not in self.env:
            self.skipTest('The owning app is optional.')
        return pack

    def confirm(self, pack, payload):
        _, _, _, q, prior = self.service._answer_for(pack.question.id)
        return self.service._save_answer(q.id, prior.revision or 0, 'confirm', payload)

    def change(self, action, answer, value=None):
        review = self.service.review_settings()
        return self.service.change_review(review['token'], action, answer.id, value)['rows'][0]

    def round_trip(self, pack, payload, elsewhere, expected):
        company = self.company
        value = pack.clean(payload)
        before = pack.current(company, value)
        self.assertIsNotNone(before)
        self.assertEqual(pack.lines(before, company), expected)
        self.assertFalse(pack.equal(before, value))
        answer = self.confirm(pack, payload)
        row = self.service.review_settings()['rows'][0]
        self.assertEqual(row['kind'], 'draft', row)
        self.assertEqual(before, pack.current(company, value))
        row = self.change('apply', answer)
        self.assertTrue(row['can_undo'], row)
        self.assertTrue(pack.equal(pack.current(company, value), value))
        self.assertEqual(row['read_back'], pack.lines(value, company))
        self.assertEqual(self.change('undo', answer)['kind'], 'draft')
        self.assertEqual(pack.current(company, value), before)
        row = self.change('apply', answer)
        self.assertTrue(row['can_undo'], row)
        pack.apply(elsewhere, company)
        with self.assertRaisesRegex(UserError, 'This setting has been changed since'):
            self.change('undo', answer)
        self.confirm(pack, elsewhere)
        row = self.service.review_settings()['rows'][0]
        self.assertTrue(row['already'], row)
        self.assertFalse(row['can_undo'])
        requirement = self.plan._check_inputs(pack.question.area_id)[1][pack.key]
        self.assertEqual(requirement.reviewed, pack.clean(elsewhere))
        self.assertEqual(requirement.records, pack.target_ids(company, elsewhere))
        with self.assertRaises(UserError):
            self.change('undo', answer)

    def scheme(self, name):
        studio = self.service.env['pb.blueprint.studio']
        result = studio.bp_start(dict(name=name, country_code='VN', cycle_type='regular',
                                      template_key='blank', situations={}), 'guided-' + name.lower())
        self.assertTrue(result.get('ok'), result)

    def test_payday_rules_dates_and_single_draft(self):
        p = self.pack('py_02')
        from odoo.addons.pb_blueprint.models import payday
        with patch.object(payday, 'PAYDAY_RULES', payday.PAYDAY_RULES + ('another_rule',)):
            self.assertIn('another_rule', p.choices(self.company)['rule'])
        for bad in [dict(rule='next_5'), dict(rule='fixed'), dict(rule='fixed', day=True),
                    dict(rule='fixed', day=32), dict(rule='last_working', day=1)]:
            with self.assertRaises(UserError):
                p.clean(bad)
        title = self.env.ref(p.review_link(self.company, {})['action']).name
        self.assertEqual(p.blocked(self.company), 'There is no draft pay scheme. Open %s to fix it.' % title)
        self.scheme('Monthly')
        self.assertFalse(p.blocked(self.company))
        fixed = dict(rule='fixed', day=31)
        for value in [fixed, dict(rule='second_last_working'), dict(rule='last_working')]:
            p.apply(value, self.company)
            self.assertEqual(p.current(self.company), value)
        self.assertIn('previous working day', str(p.lines(fixed, self.company)))
        self.assertIn('Next three pay dates', p.example(fixed, self.company, {}))
        self.round_trip(p, fixed, dict(rule='second_last_working'), [('Payday', 'Last working day')])
        self.assertNotIn('No rule was given', str(self.plan._check_page('payroll')['rows']))
        self.scheme('Weekly')
        self.assertTrue(p.blocked(self.company))
        with self.assertRaises(UserError):
            p.apply(fixed, self.company)

    def test_shifts_match_create_and_preserve(self):
        p = self.pack('wf_01')
        self.assertEqual(p.prefill(self.company)['rows'], [dict.fromkeys(p.columns, '')])
        self.assertFalse(p.choices(self.company)['rows'])
        ident = p.studio.save_shift(shift())['id']
        other = p.studio.save_shift(shift('Early', '06:00', '14:00'))['id']
        self.assertEqual(len(p.choices(self.company)['rows']), 2)
        previous = p.current(self.company)
        value = {'rows': [shift('  NIGHT ', '19:30'), shift('Dusk', '14:00', '22:00')]}
        self.assertIn('ends the next day', str(p.lines(p.clean(value), self.company)))
        self.assertIn('8 hours', p.example(value, self.company, {}))
        self.round_trip(p, value, {'rows': [shift('Night', '21:00')]}, [
            ('Night', '20:00 to 04:00 (ends the next day) · 30 minutes unpaid'),
            ('', 'Shifts you did not list stay as they are.')])
        records = self.env['hr.shift.template']
        self.assertEqual(records.browse(ident).start_hour, 21)
        self.assertTrue(records.browse(ident).is_overnight)
        self.assertEqual(records.browse(other).start_hour, 6)
        self.assertIn(previous['rows'][1], p.current(self.company)['rows'])
        for rows in [[shift(), shift(' night ')], [shift(minutes=481)], [shift(minutes=480)],
                     [shift(start='24:00')], [shift(' ')], [shift(end='20:00')]]:
            with self.assertRaises(UserError):
                p.clean({'rows': rows})

    def test_late_owner_groups_engine_and_none(self):
        p = self.pack('wf_07')
        half = bands(band(30, hours=.5))
        self.assertFalse(p.supported(half, 'From 30 minutes late, deduct time.'))
        self.assertTrue(p.supported(half, 'From 30 minutes late, deduct 30 minutes.'))
        from odoo.addons.pb_workforce_setup.models import rules
        with patch.object(rules, 'GROUPS', rules.GROUPS + ('extra',)):
            self.assertIn('extra', p.choices(self.company)['groups'])
        for bad in [bands(band(0)), bands(band(1, 10), band(10)), bands(band(1, 9), band(11)),
                    bands(band(hours=.3)), bands(band(hours=25)), bands(band(1, 9)),
                    dict(mode='bands', groups={'unknown': [band()]})]:
            with self.assertRaises(UserError):
                p.clean(bad)
        ident = p.studio.save_shift(shift('Early', '06:00', '14:00'))['id']
        p.studio.save_week(dict(name='Week', weeks=[[ident] * 5 + [False, False]]))
        none = dict(mode='none')
        p.apply(none, self.company)
        self.assertEqual(p.current(self.company), p.clean(none))
        value = bands(band(1, 15, 0), band(16, hours=1.25))
        self.assertIn('No extra time', p.example(value, self.company, {'minutes': 15}))
        self.assertIn('1.25 extra', p.example(value, self.company, {'minutes': 16}))
        self.round_trip(p, value, bands(band(5, hours=.5, paid=False)),
                        [('Late arrival', 'Nothing is taken off')])

    def kinds(self):
        return self.service.env['hr.leave.type'].create([
            dict(name=name, requires_allocation=False, leave_validation_type=validation,
                 company_id=self.company.id, pb_pay_treatment='paid', pb_pay_funding='employer')
            for name, validation in [('Annual leave', 'manager'), ('Study leave', 'hr')]])

    def test_leave_main_path_reuse_exceptions_and_long_leave(self):
        p = self.pack('ap_27')
        from odoo.addons.pb_leave_setup.models import leave_path
        with patch.object(leave_path, 'STEP_KINDS', [('manager', 'Supervisor')]):
            self.assertEqual(p.choices(self.company)['steps'], {'manager': 'Supervisor'})
        annual, study = self.kinds()
        self.company._lp_adopt()
        studio = self.service.env[p.model]
        scope = annual.ids
        main = lambda kind: studio._ls_main(kind, self.company).path_id
        other = main(study)
        mixed = route('manager', scope=[annual.id, study.id])
        self.assertIsNone(p.current(self.company, mixed))
        lines = p.unreadable(self.company, mixed)
        self.assertEqual({label for label, _ in lines if label}, {annual.name, study.name}, lines)
        for bad in [dict(scope='all'), route('person'), route('manager', 'manager'), route('hr', scope=[-1]),
                    route('manager', long_days=0), route('hr', scope=[])]:
            with self.assertRaises(UserError):
                p.clean(bad)
        self.assertEqual(p.clean(route())['steps'], [])
        division = self.env['pb.division'].create({'name': 'Example unit'})
        result = studio.save_path(False, dict(name='Unit check', division_id=division.id, steps=[dict(kind='head')]))
        self.assertTrue(result['ok'], result)
        studio.set_kind_path(annual.id, result['path']['id'], division.id)
        exception = studio._ls_uses(self.company).filtered(lambda u: u.leave_type_id == annual and u.unit_key)
        self.assertTrue(exception)
        self.assertTrue(p.blocked(self.company, route(scope=scope)))
        prior = exception.path_id
        studio.set_extras(dict(long_on=True, long_days=9))
        p.apply(route('manager', 'hr', scope=scope), self.company)
        self.assertEqual(main(annual).ready_key, 'both')
        self.assertEqual(self.company.pb_lp_long_days, 9)
        custom = route('manager', 'manager2', scope=scope, long_days=4)
        self.assertIn('for every kind of leave', str(p.lines(custom, self.company)))
        self.round_trip(p, custom, route('hr', scope=scope, long_days=7), [
            ('Applies to', 'Annual leave'), ('Step 1', 'Their manager'), ('Step 2', 'The HR team'),
            ('Long leave', 'HR also checks leave longer than 9 days for every kind of leave')])
        self.assertEqual(main(study), other)
        self.assertEqual(exception.exists().path_id, prior)
        paths = self.env['pb.leave.path'].search([('company_id', '=', self.company.id), ('unit_key', '=', False)])
        self.assertEqual(len(paths.filtered(lambda path: p._path_steps(path) == custom['steps'])), 1)

    def test_leave_draft_example_has_no_writes(self):
        p = self.pack('ap_27')
        annual, study = self.kinds()
        self.company._lp_adopt()
        employee = self.env['hr.employee'].create(dict(name='Sample person', company_id=self.company.id))
        value = route('payroll', scope=annual.ids, long_days=2)
        before = p.current(self.company, value)
        Path = self.env['pb.leave.path']
        domain = [('company_id', '=', self.company.id)]
        count = Path.search_count(domain)
        result = p.example(value, self.company, dict(employee_id=employee.id, kind_id=annual.id, days=3))
        self.assertIn('payroll', result.lower())
        self.assertIn('Over 2 days', result)
        self.assertEqual(Path.search_count(domain), count)
        self.assertEqual(before, p.current(self.company, value))
        self.assertFalse(p.warnings(value, self.company))
        self.assertIn('department head', str(p.warnings(route('head'), self.company)))
        with self.assertRaises(UserError):
            p.example(value, self.company, dict(employee_id=employee.id, kind_id=study.id))
        answer = self.confirm(p, value)
        review = self.service.review_settings(check_id=answer.id)
        row = next(row for row in review['rows'] if row['id'] == answer.id)
        fields = {field['key']: field for field in row['example_fields']}
        self.assertEqual(fields['kind_id']['choices'], {annual.id: annual.name})
        people = self.service.review_example(review['token'], answer.id, {'search': employee.name})
        self.assertIn(employee.id, [person['id'] for person in people['employees']])
        inputs = dict(employee_id=employee.id, kind_id=annual.id, days=3)
        self.assertEqual(self.service.review_example(review['token'], answer.id, inputs)['text'], result)
        with self.assertRaises(UserError):
            self.service.review_example(review['token'], answer.id, dict(inputs, kind_id=study.id))
        self.assertEqual(Path.search_count(domain), count)
        self.assertEqual(before, p.current(self.company, value))

    def test_leave_company_route_never_adopts(self):
        p = self.pack('ap_27')
        self.company._lp_unadopt()
        if not self.company._lp_legacy_workflow():
            self.env['hr.leave']._approval_seed_default(self.company)
        annual, study = self.kinds()
        original = self.company._lp_legacy_workflow().published_version_id
        for value in [route('manager', scope=annual.ids), route('head'), route('manager', long_days=4)]:
            answer = self.confirm(p, value)
            row = self.service.review_settings()['rows'][0]
            title = self.env.ref(p.review_link(self.company, value)['action']).name
            self.assertEqual(row['blocked'],
                'This needs approval paths. Turn on Use approval paths in Who approves. Open %s to fix it.' % title)
            with self.assertRaisesRegex(UserError, 'This needs approval paths'):
                self.change('apply', answer)
            self.assertFalse(self.company.pb_lp_adopted)
            self.assertEqual(original, self.company._lp_legacy_workflow().published_version_id)
        # The seeded conditional workflow cannot fit one answer. Establish a
        # readable prior value through the same administrator flow.
        answer = self.confirm(p, route('manager'))
        review = self.service.review_settings()
        batch = self.service.change_review(review['token'], 'update', value=[answer.id])
        self.assertEqual(batch['rows'][0]['kind'], 'draft')
        self.assertEqual(batch['batch_skipped'], [{'name': review['rows'][0]['name'],
            'reason': '\n'.join(w['message'] for w in review['rows'][0]['confirmations'])}])
        self.assertEqual(original, self.company._lp_legacy_workflow().published_version_id)
        refused = self.change('apply', answer)
        self.assertEqual(refused['kind'], 'draft', refused.get('issue') or refused)
        self.assertIn('Only one person', refused['issue'], refused.get('issue') or refused)
        codes = [w['code'] for w in refused['confirmations']]
        self.assertIn('single_person', codes)
        self.assertEqual(original, self.company._lp_legacy_workflow().published_version_id)
        self.assertFalse(self.company._lp_legacy_workflow().draft_version_id)
        saved = self.change('apply', answer, {'confirm': codes})
        self.assertEqual(saved['kind'], 'updated', saved.get('issue') or saved.get('blocked') or saved)
        self.assertEqual(p.current(self.company), route('manager'))
        version = self.company._lp_legacy_workflow().published_version_id
        self.assertEqual({item['code'] for item in version.confirmations}, set(codes))
        self.confirm(p, route('manager', 'manager2'))
        review = self.service.review_settings()['rows'][0]
        saved = self.change('apply', answer, {'confirm': [w['code'] for w in review['confirmations']]})
        self.assertEqual(saved['kind'], 'updated', saved.get('issue') or saved.get('blocked') or saved)
        self.assertTrue(saved['can_undo'], saved)
        self.assertEqual(p.current(self.company), route('manager', 'manager2'))
        codes = [w['code'] for w in saved['confirmations']]
        self.assertIn('single_person', codes)
        undone = self.change('undo', answer, {'confirm': codes})
        self.assertEqual(undone['kind'], 'draft', undone.get('issue') or undone)
        self.assertEqual(p.current(self.company), route('manager'))
        self.assertFalse(self.company.pb_lp_adopted)

    def test_steps_and_edit(self):
        pay = self.pack('py_02')
        self.assertEqual(pay.next_step({})['id'], 'rule')
        self.assertEqual(pay.next_step({'rule': 'fixed'})['id'], 'day')
        self.assertEqual(pay.edit(dict(rule='fixed', day=5), dict(rule='last_working')), dict(rule='last_working'))
        shifts = self.pack('wf_01')
        self.assertEqual(shifts.next_step({'rows': [{'name': 'Night'}]})['id'], 'rows')
        late = self.pack('wf_07')
        self.assertEqual(late.next_step({})['id'], 'mode')
        self.assertEqual(late.next_step({'mode': 'bands'})['id'], 'groups')
        self.assertEqual(late.edit(bands(band()), dict(mode='none')), dict(mode='none'))
        changed = late.edit(bands(band()), {'groups': {'worker': [band(hours=1)]}})
        self.assertEqual(changed['groups']['manager'], [band()])
        self.assertEqual(changed['groups']['worker'], [band(hours=1)])
        leave = self.pack('ap_27')
        partial = leave.edit({'long_days': 5}, {'steps': 'two'})
        self.assertEqual(leave.next_step(partial)['control'], 'ordered')
        partial = leave.edit(partial, {'steps': 'both'})
        self.assertEqual(leave.next_step(partial)['id'], 'scope')
        self.assertEqual(partial['long_days'], 5)
        self.assertIsNone(leave.next_step(leave.edit(partial, {'scope': 'all'})))

    def test_confirmation_permissions_stale_token_and_rollback(self):
        p = self.pack('wf_01')
        payload = {'rows': [shift()]}
        answer = self.service._save_answer(p.question.id, 0, 'save', payload)
        self.assertFalse(self.service.review_settings()['rows'])
        self.confirm(p, payload)
        stale = self.service.review_settings()['token']
        self.confirm(p, payload)
        with self.assertRaises(UserError):
            self.service.change_review(stale, 'apply', answer.id)
        original = Shifts.current

        def wrong_after_save(pack, company, payload=None):
            result = original(pack, company, payload)
            return {'rows': []} if result['rows'] else result

        with patch.object(Shifts, 'current', wrong_after_save):
            result = self.change('apply', answer)
            self.assertIn('Nothing was saved', result['issue'])
        self.assertFalse(p.current(self.company)['rows'])
        admin = self.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Sample administrator', 'login': 'packs-admin@example.invalid',
            'company_id': self.company.id, 'company_ids': [Command.set(self.company.ids)],
            'group_ids': [Command.set([self.env.ref('base.group_system').id,
                                       self.env.ref('hr_attendance.group_hr_attendance_manager').id])]})
        self.service = self.service.with_user(admin).with_context(allowed_company_ids=self.company.ids)
        self.assertFalse(self.service.env.su)
        self.assertTrue(self.change('apply', answer)['can_undo'])
        self.assertEqual(p.current(self.company), payload)
        self.assertEqual(self.change('undo', answer)['kind'], 'draft')
        self.assertEqual(p.current(self.company), {'rows': []})
        self.assertTrue(self.change('apply', answer)['can_undo'])
        for group in ('base.group_user', 'pb_client_setup.group_cs_client'):
            user = self.env['res.users'].with_context(no_reset_password=True).create({
                'name': 'Example user', 'login': group + '@example.invalid', 'company_id': self.company.id,
                'company_ids': [Command.set(self.company.ids)], 'group_ids': [Command.set(self.env.ref(group).ids)]})
            if not user.share:
                self.plan.write({'mode': 'analyst', 'analyst_id': user.id})
                self.assertTrue(self.service.with_user(user).review_settings()['rows'])
            for action in ('apply', 'undo'):
                with self.assertRaises(AccessError):
                    self.service.with_user(user).change_review(self.service.review_settings()['token'], action, answer.id)
        self.env['ir.config_parameter'].sudo().set_param('pb_settings.live', 'yes')
        for action in ('apply', 'undo'):
            with self.assertRaises(UserError):
                self.change(action, answer)

    def test_sheet_clean_and_selected_batch(self):
        p = self.pack('wf_01')
        with self.assertRaises(UserError):
            self.plan._sheet_value(p.question, 'Day | 09:00 | 09:00 | 0')
        payload = self.plan._sheet_value(p.question, 'Day | 09:00 | 17:00 | 30')
        self.assertEqual(payload['rows'][0]['break_minutes'], 30)
        answer = self.confirm(p, payload)
        pay = self.pack('py_02')
        blocked = self.confirm(pay, dict(rule='last_working'))
        response = self.service.change_review(self.service.review_settings()['token'], 'update',
                                              value=[blocked.id, answer.id])
        rows = response['rows']
        self.assertEqual(response['batch_skipped'], [{'name': next(r['name'] for r in rows if r['id'] == blocked.id),
            'reason': next(r['blocked'] for r in rows if r['id'] == blocked.id)}])
        self.assertEqual(next(r for r in rows if r['id'] == answer.id)['kind'], 'updated')
        self.assertTrue(next(r for r in rows if r['id'] == blocked.id)['blocked'])

    def test_system_administrator_saves_and_undoes_leave(self):
        p = self.pack('ap_27')
        annual = self.kinds()[:1]
        self.company._lp_adopt()
        value = route('hr', scope=annual.ids)
        before = p.current(self.company, value)
        answer = self.confirm(p, value)
        admin = self.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Review administrator', 'login': 'review-admin@example.invalid',
            'company_id': self.company.id, 'company_ids': [Command.set(self.company.ids)],
            'group_ids': [Command.set(self.env.ref('base.group_system').ids)]})
        self.service = self.service.with_user(admin).with_context(allowed_company_ids=self.company.ids)
        self.assertFalse(self.service.env.su)
        self.assertTrue(self.change('apply', answer)['can_undo'])
        self.assertEqual(p.current(self.company, value), value)
        self.assertEqual(self.change('undo', answer)['kind'], 'draft')
        self.assertEqual(p.current(self.company, value), before)

    def test_mixed_leave_paths_have_no_undo(self):
        p = self.pack('ap_27')
        annual, study = self.kinds()
        self.company._lp_adopt()
        answer = self.confirm(p, route('payroll', scope=[annual.id, study.id]))
        row = self.service.review_settings()['rows'][0]
        self.assertFalse(row['undo_available'])
        self.assertTrue({annual.name, study.name} <= {label for label, _ in row['before_lines']})
        saved = self.change('apply', answer)
        self.assertFalse(saved['can_undo'])
        self.assertEqual([tuple(line) for line in saved['before_lines']], row['before_lines'])
        with self.assertRaisesRegex(UserError, 'This setting has been changed since'):
            self.change('undo', answer)

    def migrate(self):
        from pathlib import Path
        import runpy
        script = Path(__file__).parents[1] / 'migrations' / '19.0.11.0.0' / 'post-migrate.py'
        runpy.run_path(str(script))['migrate'](self.env.cr, '19.0.10.0.0')

    def test_legacy_autosave_is_reopened_without_losing_the_answer(self):
        p = self.pack('wf_01')
        answer = self.confirm(p, {'rows': [shift()]})
        original = answer.value
        self.migrate()
        self.assertEqual(answer.state, 'open')
        self.assertEqual(answer.value, original)
        self.assertFalse(self.service.review_settings()['rows'])

    def test_workbook_invalid_pack_answer_needs_review(self):
        import base64
        from io import BytesIO
        from openpyxl import load_workbook

        p = self.pack('wf_01')
        pay = self.pack('py_02')
        book = load_workbook(BytesIO(base64.b64decode(self.service.download_questions()['file_b64'])))
        for sheet in book.worksheets[1:]:
            for cells in sheet.iter_rows(min_row=2):
                if cells[0].value == p.question.name:
                    cells[1].value = 'Night | 20:00 | 04:00 | 480'
                elif cells[0].value == pay.question.name:
                    cells[1].value = pay.choices(self.company)['rule']['last_working']
        data = BytesIO()
        book.save(data)
        result = self.service.import_questions(base64.b64encode(data.getvalue()).decode())
        self.assertEqual((result['matched'], result['unclear']), (1, 1), result)
        self.assertFalse(self.service._answer_for(p.question.id)[-1])
        imported = self.service._answer_for(pay.question.id)[-1]
        self.assertEqual(imported.value, {'rule': 'last_working'})
        with self.assertRaisesRegex(UserError, 'confirm this answer'):
            self.change('apply', imported)

    def test_hidden_payday_and_long_leave_values_survive_undo(self):
        p = self.pack('py_02')
        self.scheme('Monthly')
        p.apply(dict(rule='fixed', day=17), self.company)
        p.apply(dict(rule='last_working'), self.company)
        with patch.object(type(p), '_save', side_effect=AssertionError('Unexpected settings write')):
            answer = self.confirm(p, dict(rule='last_working'))
            self.assertTrue(self.service.review_settings()['rows'][0]['already'])
            self.assertIn('PY-02', self.plan._check_inputs(p.question.area_id)[1])
        self.confirm(p, dict(rule='fixed', day=31))
        self.assertTrue(self.change('apply', answer)['can_undo'])
        self.change('undo', answer)
        scheme = p._schemes(self.company)
        self.assertEqual(p.current(self.company), dict(rule='last_working'))
        self.assertEqual(self.service.env[p.model]._calendar_prefs(scheme)[0]['payday_day'], 17)
        leave = self.pack('ap_27')
        annual, study = self.kinds()
        self.company._lp_adopt()
        self.service.env[leave.model].set_extras(dict(long_on=False, long_days=19))
        answer = self.confirm(leave, route('hr', scope=annual.ids, long_days=3))
        for action in ('apply', 'undo'):
            rows = self.service.change_review(self.service.review_settings()['token'], action, answer.id)['rows']
            row = next(r for r in rows if r['id'] == answer.id)
            self.assertEqual(row['kind'], 'updated' if action == 'apply' else 'draft', row)
        self.assertFalse(self.company.pb_lp_long_on)
        self.assertEqual(self.company.pb_lp_long_days, 19)

    def test_missing_break_and_confirmed_example(self):
        shifts = self.pack('wf_01')
        late = self.pack('wf_07')
        raw = {'rows': [shift('Day', '08:00', '16:00'), dict(name='Early', start='06:00', end='14:00')]}
        self.assertEqual(shifts.next_step(raw)['id'], 'break_minutes')
        self.assertEqual(shifts.question._next_detail(raw)['row'], 1)
        with self.assertRaises(UserError):
            shifts.from_answer(raw)
        value = shifts.edit(raw, {'break_minutes': 0})
        self.assertEqual(shifts.from_answer(value)['rows'][1]['break_minutes'], 0)
        self.assertFalse(shifts.next_step(value))
        rows = {shifts.question.id: self.confirm(shifts, value),
                late.question.id: self.confirm(late, bands(band(hours=.75)))}
        self.assertIn('6.75 hours', self.plan._worked_example(late.question, rows)['text'])
        self.confirm(late, dict(mode='none'))
        self.assertIn('7.5 hours', self.plan._worked_example(shifts.question, rows)['text'])

    def test_shared_leave_single_company_saves_immediate_approval_and_back(self):
        p = self.pack('ap_27')
        # Seed privately, then share. This gives the kinds exactly the main
        # rows of a single-company installation even on a populated database.
        kinds = self.kinds()
        kinds.company_id = False
        self.company._lp_adopt()
        mains = self.env['pb.leave.path.use'].sudo().search([
            ('leave_type_id', 'in', kinds.ids), ('unit_key', '=', False)])
        self.assertEqual(mains.company_id, self.company)
        self.assertEqual(len(mains), len(kinds))
        for value in (route(scope=kinds.ids), route('manager', scope=kinds.ids)):
            p.apply(value, self.company)
            self.assertEqual(p.current(self.company, value), value)

    def test_shared_kinds_and_employee_counts_are_company_scoped(self):
        p = self.pack('ap_27')
        other = self.env['res.company'].create({'name': 'Second workshop'})
        peer = adapter_for(self.service.with_company(other).env, p.question)
        common, immediate = self.kinds()
        immediate.leave_validation_type = 'no_validation'
        (common | immediate).company_id = False
        private = self.env['hr.leave.type'].create(dict(
            name='Second workshop days', requires_allocation=False, leave_validation_type='manager',
            company_id=other.id, pb_pay_treatment='paid', pb_pay_funding='employer'))
        self.company._lp_adopt()
        other._lp_adopt()
        mains = self.env['pb.leave.path.use'].sudo().search([
            ('leave_type_id', 'in', [common.id, immediate.id]), ('unit_key', '=', False)])
        self.assertEqual(mains.company_id, self.company | other)
        self.assertEqual(len(mains), 4)
        studio = self.service.env[p.model]
        kinds = studio._Kind().search(studio._ls_kind_domain(self.company))
        self.assertEqual(set(p.choices(self.company)['scope']), set(kinds.ids))
        self.assertIn(common.id, kinds.ids)
        self.assertNotIn(private.id, kinds.ids)
        self.assertIn(private.id, peer.choices(other)['scope'])
        self.assertFalse(p.blocked(self.company))
        with self.assertRaises(UserError):
            p.clean(route('hr', scope=private.ids))
        with self.assertRaises(AccessError):
            p.apply(route('hr', scope=common.ids), other)
        value = route('hr', scope=common.ids)
        original = peer.current(other, value)
        self.assertEqual(original, route('manager', scope=common.ids))
        p.apply(value, self.company)
        self.assertEqual(p.current(self.company, value), value)
        self.assertEqual(peer.current(other, value), original)
        with self.assertRaisesRegex(UserError, 'another company'):
            p.apply(route(scope=common.ids), self.company)
        self.assertEqual(p.current(self.company, value), value)
        self.assertEqual(peer.current(other, value), original)
        automatic = route(scope=immediate.ids)
        with self.assertRaisesRegex(UserError, 'another company'):
            p.apply(route('manager', scope=immediate.ids), self.company)
        self.assertEqual(p.current(self.company, automatic), automatic)
        self.assertEqual(peer.current(other, automatic), automatic)
        self.env['hr.employee'].create([
            dict(name='Example employee %s' % i, company_id=company.id)
            for i, company in enumerate([self.company, self.company, other])])
        draft = route('manager', 'manager2', 'head', scope=common.ids)
        answer = self.confirm(p, draft)
        with patch.object(type(p), 'warnings', autospec=True, side_effect=type(p).warnings) as warnings:
            self.service.review_settings()
            warnings.assert_not_called()
            row = self.service.review_settings(check_id=answer.id)['rows'][0]
            warnings.assert_called_once()
            self.assertEqual(len(row['warnings']), 3)
            self.assertTrue(all(message.startswith('2 people') for message in row['warnings']), row)
            warnings.reset_mock()
            self.assertEqual(self.change('apply', answer)['kind'], 'updated')
            warnings.assert_called_once()
        self.assertEqual(peer.current(other, value), original)
        other_messages = peer.warnings(draft, other)
        self.assertEqual(len(other_messages), 3)
        self.assertTrue(all(msg.startswith('1 person') for msg in other_messages))

    def test_setting_becomes_equal_after_confirmation(self):
        p = self.pack('wf_01')
        answer = self.confirm(p, {'rows': [shift()]})
        self.assertFalse(self.plan._check_inputs(p.question.area_id)[1])
        ident = p.studio.save_shift(shift())['id']
        with patch.object(Shifts, '_save', side_effect=AssertionError('Unexpected settings write')):
            review = self.service.review_settings()
            self.assertEqual(self.service.review_settings()['token'], review['token'])
            self.assertTrue(review['rows'][0]['already'])
            decision = self.plan._check_inputs(p.question.area_id)[1]['WF-01']
            self.assertEqual(decision.records, [ident])
            self.assertEqual(decision.answer_id, answer)
            self.assertFalse(review['rows'][0]['can_undo'])

    def test_legacy_answers_and_proposals_on_live_database(self):
        pay, shifts, late, leave = [self.pack(k) for k in ('py_02', 'wf_01', 'wf_07', 'ap_27')]

        def old(pack, value):
            return self.plan.env['pb.cs.answer'].create(dict(
                plan_id=self.plan.id, question_id=pack.question.id, value=value, revision=1, state='answered'))

        previous = {'rows': [dict(kind='manager', name='', amount='', currency=''), dict(kind='manager2')]}
        self.assertEqual(leave.read_answer(previous), route('manager', 'manager2'))
        saved = old(leave, previous)
        self.plan._save_review(saved, self.plan.env['pb.cs.requirement'], dict(decision='updated', reviewed=previous))
        payday = old(pay, dict(choice='next_5', words=''))
        bonus = old(late, {'rows': [{'from': '10', 'who': 'all', 'outcome': 'bonus'}]})
        night = old(shifts, {'rows': [dict(name='Night', start='20:00', end='04:00', **{'break': '30'})]})
        lines = self.plan.env['pb.cs.line'].create([
            dict(plan_id=self.plan.id, area_id=p.question.area_id.id, author_id=self.env.uid,
                 target_id=p.question.id, proposal=proposal, source='own', statement='Old suggestion',
                 quote='Original wording', kind='manual')
            for p, proposal in [(leave, previous), (pay, payday.value)]])
        self.env['ir.config_parameter'].sudo().set_param('pb_settings.live', 'yes')
        self.migrate()
        self.assertEqual(saved.value, route('manager', 'manager2'))
        self.assertEqual(night.value, {'rows': [shift()]})
        self.assertEqual(payday.state, 'open')
        self.assertEqual(bonus.state, 'open')
        self.assertIn('5th of the next month', payday._explanation())
        self.assertIn('attendance bonus', bonus._explanation())
        self.assertEqual(pay.read_answer(payday.value), {})
        self.assertEqual(late.read_answer(bonus.value), {})
        self.assertEqual(lines[0].proposal, saved.value)
        self.assertTrue(lines[1].dropped)
        self.assertEqual(lines[1].quote, 'Original wording')
        row = next(r for r in self.service.review_settings()['rows'] if r['id'] == saved.id)
        self.assertEqual(row['kind'], 'updated')
        self.assertFalse(row['issue'] or row['can_undo'] or row['blocked'])
        self.assertIn('Their manager', row['text'])

    def test_legacy_proposal_accepted_without_upgrading_first(self):
        p = self.pack('ap_27')
        entry = self.plan.env['pb.cs.line'].create(dict(
            plan_id=self.plan.id, area_id=p.question.area_id.id, author_id=self.env.uid,
            target_id=p.question.id, proposal={'rows': [{'kind': 'manager'}]}, source='own',
            statement='Their manager', quote='Their manager', kind='manual',
            evidence=[dict(key='s1', quote='Their manager', revision=1)]))
        self.plan._accept_proposal(entry, False)
        self.assertEqual(entry.accepted_id.value, route('manager'))
        with self.assertRaisesRegex(UserError, 'confirm this answer'):
            self.change('apply', entry.accepted_id)
        obsolete = entry.copy(dict(accepted_id=False, target_id=self.pack('py_02').question.id,
                                   proposal={'choice': 'next_5'}, quote='5th of the next month'))
        self.plan._accept_proposal(obsolete, False)
        self.assertTrue(obsolete.dropped)
        self.assertFalse(obsolete.accepted_id)
        self.assertEqual(obsolete.quote, '5th of the next month')

    def test_review_example_uses_draft_without_saving(self):
        pack = self.pack('wf_01')
        answer = self.confirm(pack, {'rows': [shift()]})
        review = self.service.review_settings(check_id=answer.id)
        row = next(row for row in review['rows'] if row['id'] == answer.id)
        self.assertEqual(row['question_name'], pack.question.name)
        before = pack.current(self.company)
        example = self.service.review_example(review['token'], answer.id, {})
        self.assertIn('7 hours and 30 minutes paid', example['text'])
        self.assertEqual(pack.current(self.company), before)
        self.confirm(pack, {'rows': [shift(minutes=60)]})
        with self.assertRaises(UserError):
            self.service.review_example(review['token'], answer.id, {})

    def test_batch_reports_rolled_back_failure_and_keeps_success(self):
        shifts = self.pack('wf_01')
        pay = self.pack('py_02')
        self.scheme('Monthly')
        pay.apply({'rule': 'last_working'}, self.company)
        pay_answer = self.confirm(pay, {'rule': 'fixed', 'day': 23})
        shift_answer = self.confirm(shifts, {'rows': [shift()]})
        before = shifts.current(self.company)
        original = Shifts._save

        def failing_save(pack, payload):
            original(pack, payload)
            raise UserError('The shift could not be checked.')

        with patch.object(Shifts, '_save', failing_save):
            result = self.service.change_review(self.service.review_settings()['token'], 'update',
                                                value=[pay_answer.id, shift_answer.id])
        self.assertEqual(result['batch_summary'], {'saved': 1, 'not_saved': 1})
        row = next(row for row in result['rows'] if row['id'] == shift_answer.id)
        self.assertTrue(row['save_failed'])
        self.assertEqual(row['issue'], 'The shift could not be checked.')
        self.assertEqual(result['batch_skipped'], [{'name': row['name'], 'reason': row['issue']}])
        self.assertEqual(shifts.current(self.company), before)
        self.assertEqual(pay.current(self.company), {'rule': 'fixed', 'day': 23})
        reopened = next(row for row in self.service.review_settings()['rows'] if row['id'] == shift_answer.id)
        self.assertTrue(reopened['save_failed'])
        self.confirm(shifts, {'rows': [shift(minutes=60)]})
        changed = next(row for row in self.service.review_settings()['rows'] if row['id'] == shift_answer.id)
        self.assertFalse(changed['save_failed'])
        with patch.object(Shifts, '_save', failing_save):
            self.service.change_review(self.service.review_settings()['token'], 'apply', shift_answer.id)
        saved = self.service.change_review(self.service.review_settings()['token'], 'apply', shift_answer.id)
        self.assertFalse(next(row for row in saved['rows'] if row['id'] == shift_answer.id)['save_failed'])

    def test_legacy_leave_acknowledges_exact_publication_warnings_on_save_and_undo(self):
        from ..models.setting_adapters import Approval
        pack = self.pack('ap_27')
        self.company._lp_unadopt()
        if not self.company._lp_legacy_workflow():
            self.env['hr.leave']._approval_seed_default(self.company)
        workflow = self.company._lp_legacy_workflow()
        approval = Approval(self.service.env, pack.question)
        engine = self.service.env['biz.approval.engine']
        draft = workflow.action_new_draft()
        definition = approval._proposed_definition(draft.definition, {'rows': route('manager')['steps']})
        definition['safeguards']['independent'] = False
        draft.write({'definition': definition})
        warnings = engine.validate_for_publish(draft.id)['warnings']
        engine.publish(draft.id, draft.draft_revision, confirmations=[w['code'] for w in warnings])

        answer = self.confirm(pack, route('manager', 'manager2'))
        count = len(workflow.version_ids)
        row = self.service.review_settings(check_id=answer.id)['rows'][0]
        expected = approval.publication_checks({'rows': route('manager', 'manager2')['steps']}, workflow)['warnings']
        self.assertEqual(row['confirmations'], expected)
        self.assertEqual(len(workflow.version_ids), count)
        self.assertFalse(workflow.draft_version_id)
        self.assertIn('independence_off', {w['code'] for w in expected})
        saved = self.change('apply', answer, {'confirm': [w['code'] for w in expected]})
        self.assertEqual(saved['kind'], 'updated', saved)
        self.assertEqual({w['code'] for w in workflow.published_version_id.confirmations}, {w['code'] for w in expected})
        restore = approval.publication_checks({'rows': route('manager')['steps']}, workflow)['warnings']
        self.assertEqual(saved['confirmations'], restore)
        self.assertTrue({'single_person', 'independence_off'} <= {w['code'] for w in restore})
        with self.assertRaises(UserError):
            self.change('undo', answer, {'confirm': ['single_person']})
        self.assertEqual(pack.current(self.company), route('manager', 'manager2'))
        undone = self.change('undo', answer, {'confirm': [w['code'] for w in restore]})
        self.assertEqual(undone['kind'], 'draft')
        self.assertEqual(pack.current(self.company), route('manager'))
        self.assertEqual({w['code'] for w in workflow.published_version_id.confirmations}, {w['code'] for w in restore})

    def test_blocked_leave_route_links_to_its_owning_screen(self):
        pack = self.pack('ap_27')
        self.company._lp_unadopt()
        if not self.company._lp_legacy_workflow():
            self.env['hr.leave']._approval_seed_default(self.company)
        self.company._lp_legacy_workflow().action_new_draft()
        answer = self.confirm(pack, route('manager'))
        row = self.service.review_settings(check_id=answer.id)['rows'][0]
        self.assertIn(self.env.ref('pb_approval_config.action_pb_approval_matrix').name, row['blocked'])
        self.assertEqual(row['link']['action'], 'pb_approval_config.action_pb_approval_matrix')
        self.confirm(pack, route('head'))
        row = self.service.review_settings(check_id=answer.id)['rows'][0]
        self.assertIn('Leave set-up', row['blocked'])
        self.assertEqual(row['link']['action'], 'pb_leave_setup.action_pb_leave_set_up')

    def test_analyst_cannot_send_back_draft(self):
        pack = self.pack('wf_01')
        answer = self.confirm(pack, {'rows': [shift()]})
        user = self.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Example analyst', 'login': 'review-analyst@example.invalid',
            'company_id': self.company.id, 'company_ids': [Command.set(self.company.ids)],
            'group_ids': [Command.set(self.env.ref('base.group_user').ids)]})
        self.plan.write({'mode': 'analyst', 'analyst_id': user.id})
        service = self.service.with_user(user)
        review = service.review_settings()
        revision = answer.revision
        with self.assertRaises(AccessError):
            service.change_review(review['token'], 'send_back', answer.id)
        self.assertEqual(answer.revision, revision)
        self.assertEqual(answer.state, 'answered')

    def test_example_never_records_a_new_match(self):
        pack = self.pack('wf_01')
        answer = self.confirm(pack, {'rows': [shift()]})
        domain = [('answer_id.plan_id', '=', self.plan.id)]
        decisions = self.env['pb.cs.requirement']
        review = self.service.review_settings(check_id=answer.id)
        count = decisions.search_count(domain)
        self.service.review_example(review['token'], answer.id, {})
        self.assertEqual(decisions.search_count(domain), count)
        pack.studio.save_shift(shift())
        with self.assertRaises(UserError):
            self.service.review_example(review['token'], answer.id, {})
        self.assertEqual(decisions.search_count(domain), count)
        self.assertTrue(self.service.review_settings()['rows'][0]['already'])
        self.assertEqual(decisions.search_count(domain), count + 1)

    def test_platform_administrator_needs_own_payroll_and_attendance_rights(self):
        shifts = self.pack('wf_01')
        late = self.pack('wf_07')
        payday = self.pack('py_02')
        self.scheme('Monthly')
        payday.apply({'rule': 'last_working'}, self.company)
        ident = shifts.studio.save_shift(shift('Early', '06:00', '14:00'))['id']
        shifts.studio.save_week(dict(name='Week', weeks=[[ident] * 5 + [False, False]]))
        answers = {
            'shifts': self.confirm(shifts, {'rows': [shift()]}),
            'late': self.confirm(late, bands(band(hours=.5))),
            'payday': self.confirm(payday, {'rule': 'fixed', 'day': 23}),
        }
        admin = self.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Restricted administrator', 'login': 'restricted-review@example.invalid',
            'company_id': self.company.id, 'company_ids': [Command.set(self.company.ids)],
            'group_ids': [Command.set(self.env.ref('base.group_system').ids)]})
        service = self.service.with_user(admin).with_context(allowed_company_ids=self.company.ids)
        self.assertFalse(service.env.su)
        review = service.review_settings()
        rows = {row['pack']: row for row in review['rows']}
        for key in ('shifts', 'late', 'payday'):
            self.assertTrue(rows[key]['blocked'], rows[key])
            self.assertFalse(rows[key]['link']['action'], rows[key])
            with self.assertRaises(UserError):
                service.change_review(review['token'], 'apply', answers[key].id)
        self.assertIn('Attendance manager', rows['shifts']['blocked'])
        self.assertIn('Attendance manager', rows['late']['blocked'])
        self.assertIn('Payroll configuration manager', rows['payday']['blocked'])
        admin.write({'group_ids': [Command.link(self.env.ref('hr_attendance.group_hr_attendance_officer').id),
                                    Command.link(self.env.ref('pb_hr_payroll_formula.group_formula_user').id)]})
        review = service.review_settings()
        for row in review['rows']:
            self.assertTrue(row['blocked'], row)
            self.assertTrue(row['link']['action'], row)
        admin.write({'group_ids': [Command.link(self.env.ref('hr_attendance.group_hr_attendance_manager').id),
                                    Command.link(self.env.ref('pb_hr_payroll_formula.group_formula_manager').id)]})
        for row in service.review_settings()['rows']:
            self.assertFalse(row['blocked'], row)
            self.assertTrue(row['link']['action'], row)

    def test_legacy_leave_requires_the_owning_publish_permission(self):
        pack = self.pack('ap_27')
        self.company._lp_unadopt()
        if not self.company._lp_legacy_workflow():
            self.env['hr.leave']._approval_seed_default(self.company)
        target = route('manager') if pack.current(self.company) != route('manager') else route('manager', 'manager2')
        answer = self.confirm(pack, target)
        matrix = self.service.env['pb.approval.matrix']
        with patch.object(type(matrix), '_can_publish', return_value=False):
            row = self.service.review_settings()['rows'][0]
            self.assertIn('permission to set up and publish', row['blocked'])
            self.assertEqual(row['link']['action'], 'pb_approval_config.action_pb_approval_matrix')
            with self.assertRaises(UserError):
                self.change('apply', answer)
        with patch.object(type(matrix), '_can_config', return_value=False):
            row = self.service.review_settings()['rows'][0]
            self.assertTrue(row['blocked'])
            self.assertFalse(row['link']['action'])

    def test_unreadable_settings_give_the_precise_admin_reason_and_fix_link(self):
        pay = self.pack('py_02')
        late = self.pack('wf_07')
        leave = self.pack('ap_27')
        self.confirm(pay, {'rule': 'fixed', 'day': 23})
        self.confirm(late, bands(band(hours=.5)))
        self.company._lp_unadopt()
        empty_policy = self.service.env['pb.attendance.policy']
        empty_binding = self.service.env['biz.approval.binding']
        with patch.object(type(late.studio), '_rules_state', return_value=('advanced', empty_policy, empty_policy)), patch.object(
                type(leave), '_route', return_value=empty_binding):
            self.confirm(leave, route('manager'))
            rows = {row['pack']: row for row in self.service.review_settings()['rows']}
            for name in ('payday', 'late', 'leave_approval'):
                row = rows[name]
                self.assertTrue(row['blocked'], row)
                self.assertEqual(row['before_lines'], [('', row['blocked'])])
            self.assertIn('no draft pay scheme', rows['payday']['blocked'])
            self.assertIn('more than one set of rules', rows['late']['blocked'])
            self.assertIn(self.env.ref('pb_approval_config.action_pb_approval_matrix').name, rows['leave_approval']['blocked'])
            self.assertEqual(rows['leave_approval']['link']['action'], 'pb_approval_config.action_pb_approval_matrix')

    def test_returned_review_token_allows_immediate_undo_and_resave(self):
        pack = self.pack('py_02')
        self.scheme('Monthly')
        pack.apply({'rule': 'fixed', 'day': 21}, self.company)
        answer = self.confirm(pack, {'rule': 'fixed', 'day': 29})
        initial = self.service.review_settings(check_id=answer.id)
        saved = self.service.change_review(initial['token'], 'apply', answer.id)
        self.assertTrue(saved['rows'][0]['can_undo'])
        # The next browser RPC has a fresh ORM cache, including JSONB values.
        self.env.invalidate_all()
        undone = self.service.change_review(saved['token'], 'undo', answer.id)
        self.assertEqual(undone['rows'][0]['kind'], 'draft')
        self.assertEqual(pack.current(self.company), {'rule': 'fixed', 'day': 21})
        self.env.invalidate_all()
        saved_again = self.service.change_review(undone['token'], 'apply', answer.id)
        self.assertEqual(saved_again['rows'][0]['kind'], 'updated')
        self.assertEqual(pack.current(self.company), {'rule': 'fixed', 'day': 29})
        self.env.invalidate_all()
        undone_again = self.service.change_review(saved_again['token'], 'undo', answer.id)
        self.env.invalidate_all()
        batch = self.service.change_review(undone_again['token'], 'update', value=[answer.id])
        self.assertEqual(batch['batch_summary'], {'saved': 1, 'not_saved': 0})
        self.env.invalidate_all()
        final = self.service.change_review(batch['token'], 'undo', answer.id)
        self.assertEqual(final['rows'][0]['kind'], 'draft')
        self.assertEqual(pack.current(self.company), {'rule': 'fixed', 'day': 21})

    def test_review_token_is_independent_of_json_object_key_order(self):
        pack = self.pack('py_02')
        self.scheme('Monthly')
        pack.apply({'rule': 'last_working'}, self.company)
        self.confirm(pack, {'rule': 'fixed', 'day': 29})
        lines, _ = self.service._review_lines(self.plan)
        token = self.service._review_token(self.plan, lines)
        row = lines[0][0]
        row['value'] = dict(reversed(list(row['value'].items())))
        self.assertEqual(token, self.service._review_token(self.plan, lines))
        row['value']['day'] = 28
        self.assertNotEqual(token, self.service._review_token(self.plan, lines))

    def test_blocked_draft_clears_an_earlier_failure(self):
        pack = self.pack('py_02')
        self.scheme('Monthly')
        pack.apply({'rule': 'last_working'}, self.company)
        answer = self.confirm(pack, {'rule': 'fixed', 'day': 23})
        with patch.object(type(pack), '_save', side_effect=UserError('An earlier save failed.')):
            result = self.service.change_review(self.service.review_settings()['token'], 'update', value=[answer.id])
        self.assertTrue(result['rows'][0]['save_failed'])
        blocker = 'Finish the current pay setup first.'
        with patch.object(type(pack), 'blocked', return_value=blocker):
            review = self.service.review_settings()
            self.assertEqual(review['rows'][0]['issue'], blocker)
            self.assertFalse(review['rows'][0]['save_failed'])
            result = self.service.change_review(review['token'], 'update', value=[answer.id])
            self.assertEqual(result['batch_skipped'][0]['reason'], blocker)
            self.assertFalse(result['rows'][0]['save_failed'])
        row = self.service.review_settings()['rows'][0]
        self.assertFalse(row['blocked'])
        self.assertFalse(row['save_failed'])
        self.assertFalse(row['issue'])
