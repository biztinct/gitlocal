"""Leave drafts, saved with the administrator's own review service."""
import json
from contextlib import closing
from datetime import date, datetime
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from unittest.mock import patch

from odoo import Command, fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, tagged

from ..models.leave_packs import LeaveKindPack


def table(kind, **values):
    return {'kinds': [dict(id=kind, **values)]}


@tagged('post_install', '-at_install')
class TestLeavePacks(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        if 'pb.leave.setup' not in cls.env:
            return
        cls.env['ir.config_parameter'].sudo().set_param('pb_settings.live', False)
        cls.company = cls.env['res.company'].create(dict(name='Sample workshop', country_id=cls.env.ref('base.in').id))
        cls.service = cls.env['pb.cs.plan'].with_company(cls.company).with_context(lang='en_US')
        cls.plan = cls.service._admin_plan()
        cls.plan.area_ids.write({'enabled': True})
        cls.leave = cls.service.env['pb.leave.setup']
        cls.kind = cls.leave.save_kind(0, dict(
            name='Workshop break', counted=True, unit='day', pay='paid', funding='employer',
            earning='monthly', days_per_year=12, earn_from='2025-01-01',
            hr_only=False, backdate_ok=False, backdate_alert=True, document=False))['id']
        cls.other = cls.leave.save_kind(0, dict(name='Other break', counted=False))['id']

    def setUp(self):
        super().setUp()
        if 'pb.leave.setup' not in self.env:
            self.skipTest('Leave set-up is optional.')

    def question(self, n):
        return self.service.env.ref('pb_client_setup.q_lv_%02d' % n)

    def confirm(self, n, value):
        return self.service._save_answer(self.question(n).id, 0, 'confirm', value)

    def change(self, answer, action='apply', codes=None):
        review = self.service.review_settings()
        data = {'confirm': codes} if codes else None
        result = self.service.change_review(review['token'], action, answer.id, data)
        return next(row for row in result['rows'] if row['id'] == answer.id)

    def test_leave_previews_share_options_and_scoped_kind_names(self):
        cache = {}
        service = type(self.leave)
        with patch.object(service, '_options', autospec=True, side_effect=service._options) as options, \
                patch.object(service, '_ls_kind_domain', autospec=True, side_effect=service._ls_kind_domain) as domain:
            for n in (4, 5, 13):
                pack = self.question(n)._pack()
                pack._usual_cache = cache
                values = pack.usual_current(self.company)
                self.assertTrue(values)
                self.assertIs(pack._columns(self.company), pack._columns(self.company))
                self.assertIn('Workshop break', str(pack.lines(values, self.company)))
            self.assertEqual(options.call_count, 1)
            self.assertEqual(domain.call_count, 1)
        self.assertIsNot(self.question(5)._pack()._columns(self.company), cache[('leave_columns', 'leave_allowance')])

    def test_render_shares_policy_checks_and_keeps_the_same_controls(self):
        kinds = self.env['hr.leave.type'].browse([self.kind, self.other])
        kinds.write({'pb_policy_category': 'annual'})
        service = type(self.leave)
        expected = {n: self.question(n)._pack().choices(self.company) for n in (2, 4, 5, 8, 13)}
        cache = {}
        with patch.object(service, '_policy_bound', autospec=True, side_effect=service._policy_bound) as checks, \
                patch.object(service, 'get_kind', side_effect=AssertionError('Loaded a full drawer')):
            for n, controls in expected.items():
                pack = self.question(n)._pack()
                pack._usual_cache = cache
                pack.usual_current(self.company)
                self.assertEqual(pack.choices(self.company), controls)
            calls = [call for call in checks.call_args_list if call.args[1].company_id == self.company]
            self.assertEqual(len(calls), 1)
        self.assertTrue(self.question(8)._pack().choices(self.company))

    def test_usual_only_includes_editable_cells(self):
        analyst = self.env['res.users'].with_context(no_reset_password=True).create(dict(
            name='Leave analyst', login='leave-analyst@example.invalid', company_id=self.company.id,
            company_ids=[Command.set(self.company.ids)],
            group_ids=[Command.set(self.env.ref('base.group_user').ids)]))
        self.plan.write(dict(mode='analyst', analyst_id=analyst.id))
        service = self.service.with_user(analyst).with_context(allowed_company_ids=self.company.ids)
        for n in (5, 7, 8, 10, 13):
            q = self.question(n)
            choice = self.plan._usual_choices(q, {}, False)[q.id]
            rows = {r['id']: r for r in choice['value']['kinds']}
            self.assertIn(self.kind, rows)
            if n == 10:
                self.assertNotIn('backdate_alert', rows[self.kind])
                self.assertIn(self.other, rows)
            else:
                self.assertNotIn(self.other, rows)
            self.assertEqual(service._keep_usual(q.area_id.id, [choice])['kept'], 1)

    def cases(self):
        # Every row changes its fixture; the last column must fail before save.
        return [
            (2, dict(name='Workshop break', on=True), dict(name='Workshop break', on=1)),
            (3, dict(hr_only=True), dict(hr_only='yes')),
            (4, dict(unit='half_day'), dict(unit='hour')),
            (5, dict(days_per_year=18, waiting_months=2, expire_months=8), dict(waiting_months=1.5)),
            (7, dict(steps=[dict(years=3, days=2), dict(years=5, days=4)]),
             dict(steps=[dict(years=3, days=1), dict(years=3, days=2)])),
            (8, dict(max_balance=25, take_ahead=True), dict(max_balance=-1)),
            (10, dict(backdate_ok=True, backdate_alert=False), dict(backdate_alert=True)),
            (11, dict(document=True), dict(document=0)),
            (13, dict(pay='partial', pay_pct=75, funding='mixed', employer_pct=30),
             dict(pay='partial', pay_pct=50, funding='mixed', employer_pct=60)),
        ]

    def test_each_table_review_undo_mismatch_and_stale_undo(self):
        for n, cells, bad in self.cases():
            with self.subTest(n=n), closing(self.env.cr.savepoint()):
                pack = self.question(n)._pack()
                choices = pack.choices(self.company)
                row = next(r for r in choices['rows'] if r['id'] == self.kind)
                self.assertEqual(row['name'], 'Workshop break')
                self.assertEqual(row['status'], 'Switched off')
                self.assertNotIn('recent', row)
                self.assertEqual(pack.link()['context']['pb_ls_step'], 'kinds')
                with self.assertRaises(UserError):
                    pack.clean(table(self.kind, **bad))
                with self.assertRaises(UserError):
                    pack.clean(table(self.kind, **cells, unknown=True))
                with patch.object(type(self.leave), '_policy_bound', return_value=True):
                    with self.assertRaisesRegex(UserError, 'Leave policies'):
                        pack.apply(table(self.kind, **cells), self.company)
                untouched = self.leave.get_kind(self.other)
                value = pack.clean(table(self.kind, **cells))
                before = pack.current(self.company, value)
                answer = self.confirm(n, value)
                self.assertEqual(pack.current(self.company, value), before)
                codes = [item['code'] for item in pack.confirmation(value, self.company)]
                self.force_mismatch(pack, answer, codes)
                self.assertEqual(pack.current(self.company, value), before)
                saved = self.change(answer, codes=codes)
                self.assertTrue(saved['can_undo'], saved)
                self.assertEqual(pack.current(self.company, value), value)
                self.assertIn('Workshop break', str(saved['read_back']))
                self.assertEqual(self.leave.get_kind(self.other), untouched)
                undo = [item['code'] for item in saved['confirmations']]
                self.change(answer, 'undo', undo)
                self.assertEqual(pack.current(self.company, value), before)
                self.change(answer, codes=codes)
                if n == 2:
                    self.leave.set_active(self.kind, False)
                else:
                    self.leave.save_kind(self.kind, {k: v for k, v in before['kinds'][0].items() if k != 'id'})
                with self.assertRaises(UserError):
                    self.change(answer, 'undo', undo)

    def force_mismatch(self, pack, answer, codes=()):
        verify = type(pack).verify

        def mismatch(instance, *args):
            with patch.object(instance, 'equal', return_value=False):
                return verify(instance, *args)

        with patch.object(type(pack), 'verify', autospec=True, side_effect=mismatch) as check:
            result = self.change(answer, codes=codes)
            check.assert_called_once()
            self.assertTrue(result['save_failed'], result)
            self.assertIn('Nothing was saved', result['issue'])

    def test_shared_change_held_before_ticks_and_at_save(self):
        self.env['res.company'].create({'name': 'Second workshop'})
        reason = 'This kind of leave is shared with another company. Change it in Leave set-up.'
        for n, cells, _bad in self.cases():
            with self.subTest(n=n), closing(self.env.cr.savepoint()):
                pack = self.question(n)._pack()
                value = pack.clean(table(self.kind, **cells))
                self.leave.save_kind(self.kind, {'company_id': False})
                choice = next(row for row in pack.choices(self.company)['rows'] if row['id'] == self.kind)
                self.assertTrue(all(message == reason for message in choice['fixed'].values()))
                self.assertEqual(pack.blocked(self.company, value), reason)
                self.assertFalse(pack.confirmation(value, self.company))
                for action in (lambda: pack.clean(value), lambda: self.confirm(n, value),
                               lambda: pack.apply(value, self.company)):
                    with self.assertRaisesRegex(UserError, 'shared with another company'):
                        action()
                self.assertFalse(self.env['pb.cs.answer'].search([
                    ('plan_id', '=', self.plan.id), ('question_id', '=', self.question(n).id)]))
                with patch.object(type(pack), '_peer_companies', return_value=self.env['res.company']):
                    self.assertFalse(pack.blocked(self.company, value))
                    pack.confirmations = tuple(w['code'] for w in pack.confirmation(value, self.company))
                    pack.apply(value, self.company)
                    self.assertEqual(pack.current(self.company, value), value)

    def test_kind_belonging_to_other_company_is_refused(self):
        company = self.env['res.company'].create({'name': 'Second workshop'})
        other = self.leave.with_company(company).save_kind(0, dict(name='Other company leave'))['id']
        q = self.question(11)
        pack = q._pack()
        self.assertNotIn(other, [row['id'] for row in pack.choices(self.company)['rows']])
        for action in (lambda: pack.clean(table(other, document=True)),
                       lambda: self.confirm(11, table(other, document=True))):
            with self.assertRaisesRegex(UserError, 'Choose a kind of leave on this list'):
                action()
        self.assertFalse(self.env['pb.cs.answer'].search([
            ('plan_id', '=', self.plan.id), ('question_id', '=', q.id)]))

    def test_later_and_stored_answers(self):
        # Other installed modules can supply shared kinds even in a fresh company.
        with patch.object(LeaveKindPack, '_kinds', return_value=self.env['hr.leave.type']):
            for n, _cells, _bad in self.cases():
                if n == 2:
                    continue
                q = self.question(n)
                self.assertNotIn(q, self.plan._question_scope(False))
                self.assertIn(q.id, self.plan._later_questions(q))
                with self.assertRaises(AccessError):
                    self.service._save_answer(q.id, 0, 'save', {})
            self.assertIn(self.question(2), self.plan._question_scope(False))
            q = self.question(4)
            self.env['pb.cs.answer'].create(dict(plan_id=self.plan.id, question_id=q.id,
                                                 value={'choice': 'hours'}, state='open'))
            self.assertIn(q, self.plan._question_scope(False))
        self.company._lp_unadopt()
        q = self.question(15)
        self.assertNotIn(q, self.plan._question_scope(False))
        with self.assertRaises(AccessError):
            self.service._save_answer(q.id, 0, 'save', {})
        self.assertTrue(q._pack().blocked(self.company))

    def test_only_deferred_leave_does_not_block_sign_off(self):
        q = self.question(4)
        self.plan.area_ids.filtered(lambda r: not r.area_id.fixed and r.area_id != q.area_id).write(
            {'enabled': False})
        others = self.plan._assigned_questions(False).filtered(lambda item: item.area_id == q.area_id and item != q)
        self.plan.omitted_ids = others
        with patch.object(LeaveKindPack, '_kinds', return_value=self.env['hr.leave.type']):
            self.assertFalse(self.plan._check_summary())
            self.assertTrue(self.plan._all_signed())
        self.assertIn('leave', self.plan._check_areas())

    def test_used_kind_locks_unit_and_requires_switch_off_tick(self):
        self.leave.set_active(self.kind, True)
        original = type(self.env['hr.leave']).search_count

        def requested(model, domain, *args, **kwargs):
            if domain == [('holiday_status_id', '=', self.kind)]:
                return 1
            return original(model, domain, *args, **kwargs)

        with patch.object(type(self.env['hr.leave']), 'search_count', requested):
            unit = self.question(4)._pack()
            row = next(r for r in unit.choices(self.company)['rows'] if r['id'] == self.kind)
            self.assertIn('already asked', row['fixed']['unit'])
            with self.assertRaisesRegex(UserError, 'already asked'):
                unit.clean(table(self.kind, unit='half_day'))
            value = table(self.kind, name='Workshop break', on=False)
            answer = self.confirm(2, value)
            row = self.change(answer)
            self.assertTrue(row['save_failed'])
            self.assertEqual(self.leave.get_kind(self.kind)['state'], 'on')
            self.assertIn('what was taken stays recorded', row['confirmations'][0]['message'])
            self.change(answer, codes=[row['confirmations'][0]['code']])
            self.assertEqual(self.leave.get_kind(self.kind)['state'], 'off')

    def test_pay_changes_only_the_reviewed_kind_and_preserves_worked_day_mark(self):
        pack = self.question(13)._pack()
        kind = self.leave._kind(self.kind)
        before = kind.unpaid
        answer = self.confirm(13, table(self.kind, pay='unpaid'))
        row = self.service.review_settings()['rows'][0]
        self.assertIn('worked days', str(row['after_lines']))
        self.change(answer)
        self.assertEqual(kind.unpaid, before)
        self.assertEqual(self.leave.get_kind(self.kind)['funding'], 'none')
        self.change(answer, 'undo')
        self.assertEqual(self.leave.get_kind(self.kind)['pay'], 'paid')
        self.assertEqual(pack.current(self.company, table(self.other, pay='paid'))['kinds'][0]['pay'],
                         'unconfigured')

    def test_real_choices_bounds_and_dependencies(self):
        original = self.leave._options()
        for n, key, column in [(4, 'units', 'unit'), (5, 'earning', 'earning'), (13, 'pay', 'pay')]:
            options = dict(original, **{key: original[key] + [dict(key='additional', label='Another option')]})
            with patch.object(type(self.leave), '_options', return_value=options):
                choices = self.question(n)._pack().choices(self.company)
                spec = next(c for c in choices['columns'] if c['key'] == column)
                self.assertIn('additional', spec['choices'])
                self.assertNotIn('unconfigured', spec['choices'])
        for n, cells in [(5, dict(days_per_year=367)), (5, dict(waiting_months=121)),
                         (5, dict(expire_months=-1)), (5, dict(expire_months=61)),
                         (5, dict(earn_from='2026-13')), (7, dict(steps=[dict(years=61, days=1)])),
                         (7, dict(steps=[dict(years=2, days=0)])), (8, dict(take_ahead=3)),
                         (13, dict(pay='paid')), (13, dict(pay='partial', funding='external')),
                         (13, dict(pay='unconfigured')), (13, dict(pay='paid', funding='none'))]:
            with self.subTest(n=n, cells=cells), self.assertRaises(UserError):
                self.question(n)._pack().clean(table(self.kind, **cells))
        for n, cells in [(5, dict(waiting_months=2)), (7, dict(steps=[])), (8, dict(max_balance=4))]:
            with self.assertRaises(UserError):
                self.question(n)._pack().clean(table(self.other, **cells))
        pay = self.question(13)._pack()
        self.assertIn('percentage', pay.next_step(table(self.kind, pay='partial'))['question'])
        self.assertIn('Who pays', pay.next_step(table(self.kind, pay='paid'))['question'])
        self.assertFalse(pay.supported(table(self.kind, pay_pct=50), 'Partly paid'))
        self.assertFalse(self.question(8)._pack().supported(table(self.kind, take_ahead=True), 'Borrow up to 3 days'))
        self.assertFalse(self.question(10)._pack().supported(table(self.kind, backdate_ok=True), 'Tell the manager'))

    def test_starter_steps_share_one_read_per_country(self):
        pack = self.question(1)._pack()
        pack._usual_cache = {}
        service = type(self.leave)
        with patch.object(service, 'starter_list', autospec=True, side_effect=service.starter_list) as read:
            choices = pack.choices(self.company)
            self.assertIn('IN', choices)
            pack.client_steps({'country': 'IN'})
            pack.client_next_step({'country': 'IN'})
            self.assertEqual(read.call_count, len(choices))

    def test_starters_india_switched_off_and_no_undo(self):
        pack = self.question(1)._pack()
        actual = self.leave.starter_list('IN', self.company.id)
        choices = pack.choices(self.company)
        self.assertTrue(choices['IN']['home'])
        self.assertEqual([r['key'] for r in choices['IN']['rows']], [r['key'] for r in actual['rows']])
        key = actual['rows'][0]['key']
        value = dict(country='IN', keys=[key])
        for keys in ([], [key, key], ['unknown']):
            with self.assertRaises(UserError):
                pack.clean(dict(country='IN', keys=keys))
        answer = self.confirm(1, value)
        self.force_mismatch(pack, answer)
        self.assertFalse(pack.current(self.company, value)['keys'])
        row = self.change(answer)
        self.assertFalse(row['can_undo'])
        self.assertIn(actual['warning'], str(row['after_lines']))
        self.assertEqual(pack.current(self.company, value), value)
        self.assertTrue(self.plan._pack_client_view(pack.question, answer)['saved'])
        ident, = pack.target_ids(self.company, value)
        self.assertEqual(self.leave.get_kind(ident)['state'], 'review')
        with self.assertRaises(UserError):
            pack.clean(value)
        with self.assertRaises(UserError):
            self.change(answer, 'undo')

    def test_kinds_match_and_new_remains_off_on_undo(self):
        pack = self.question(2)._pack()
        for key, name in [(False, 'New break'), (self.other, 'Other break')]:
            with self.assertRaisesRegex(UserError, 'Decide pay first'):
                pack.clean(table(key, name=name, on=True))
        value = dict(kinds=[dict(id=False, name=' WORKSHOP BREAK ', on=True),
                            dict(id=False, name='New break', on=False)])
        answer = self.confirm(2, value)
        self.assertEqual(answer.value['kinds'][0]['id'], self.kind)
        self.assertTrue(self.change(answer)['save_failed'])
        self.assertEqual(self.leave.get_kind(self.kind)['state'], 'off')
        row = self.change(answer, codes=['leave_build_up'])
        self.assertTrue(row['can_undo'], row)
        self.assertFalse(row['corrected'] or row.get('correction'))
        old, created = row['value']['kinds']
        self.assertEqual(old['id'], self.kind)
        self.assertTrue(created['id'])
        self.change(answer, 'undo')
        for r in (old, created):
            self.assertEqual(self.leave.get_kind(r['id'])['state'], 'off')

    def test_build_up_requires_acknowledgement_across_tables(self):
        for n, cells in [(2, dict(name='Workshop break', on=True)), (4, dict(unit='day')),
                         (7, dict(steps=[dict(years=3, days=2)])),
                         (8, dict(max_balance=25)), (8, dict(take_ahead=True))]:
            with self.subTest(n=n, cells=cells), closing(self.env.cr.savepoint()):
                if n != 2:
                    self.leave.set_active(self.kind, True)
                if n == 4:
                    self.leave.save_kind(self.kind, dict(unit='hour'))
                pack = self.question(n)._pack()
                value = table(self.kind, **cells)
                before = pack.current(self.company, value)
                answer = self.confirm(n, value)
                review = self.service.review_settings()
                row, = review['rows']
                self.assertEqual([w['code'] for w in row['confirmations']], ['leave_build_up'])
                self.assertIn('Workshop break', row['confirmations'][0]['message'])
                self.assertIn('12 days a year', row['confirmations'][0]['message'])
                self.assertIn('January 2025', row['confirmations'][0]['message'])
                self.assertIn('Days already added stay', str(row['after_lines']))
                batch = self.service.change_review(review['token'], 'update', value=[answer.id])
                self.assertEqual(batch['batch_summary']['saved'], 0)
                with self.assertRaisesRegex(UserError, 'next nightly run'):
                    pack.apply(value, self.company)
                self.assertTrue(self.change(answer)['save_failed'])
                self.assertEqual(pack.current(self.company, value), before)
                saved = self.change(answer, codes=['leave_build_up'])
                self.assertIn('Days already added stay', str(saved['read_back']))
                self.assertEqual(pack.current(self.company, value), value)
                self.assertFalse(pack.confirmation(value, self.company))

    def test_client_leave_summary_contains_only_the_chosen_kind(self):
        value = table(self.kind, pay='partial', pay_pct=50, funding='employer')
        answer = self.confirm(13, value)
        q = self.question(13)
        view = self.plan._pack_client_view(q, answer)
        self.assertIn('Workshop break', str(view['lines']))
        self.assertIn('50%', str(view['lines']))
        self.assertFalse(view['example'])
        self.assertTrue(q._pack().client_help()[1])

    def test_kinds_use_the_owners_pay_decision_and_only_warn_while_off(self):
        pack = self.question(2)._pack()
        def row():
            return next(r for r in pack.choices(self.company)['rows'] if r['id'] == self.other)
        self.assertFalse(self.leave.get_kind(self.other)['pay_decided'])
        self.assertIn('Decide pay first', row()['why'])
        # If the owning module considers this kind ready, the guided screen
        # and server must both follow that decision.
        with patch.object(type(self.leave), '_pay_decided', return_value=True):
            self.assertNotIn('why', row())
            value = pack.clean(table(self.other, name='Other break', on=True))
            pack.apply(value, self.company)
        self.assertEqual(self.leave.get_kind(self.other)['state'], 'on')
        self.assertNotIn('why', row())
        pack.clean(table(self.other, name='Other break', on=True))
        self.leave.set_active(self.other, False)
        self.assertIn('Decide pay first', row()['why'])

    def test_unchanged_kind_is_not_reviewed_written_or_undone(self):
        self.leave.save_kind(self.other, dict(counted=True, earning='monthly', days_per_year=12))
        value = {'kinds': [dict(id=self.kind, days_per_year=18), dict(id=self.other, days_per_year=12)]}
        answer = self.confirm(5, value)
        row, = self.service.review_settings()['rows']
        self.assertEqual(row['value'], table(self.kind, days_per_year=18))
        self.assertNotIn('Other break', str(row['before_lines']) + str(row['after_lines']))
        original = type(self.leave).save_kind
        with patch.object(type(self.leave), 'save_kind', autospec=True, side_effect=original) as save:
            saved = self.change(answer, codes=['leave_build_up'])
            self.assertEqual([call.args[1] for call in save.call_args_list], [self.kind])
        self.assertFalse(saved['corrected'] or saved.get('correction'))
        self.assertEqual(saved['value'], table(self.kind, days_per_year=18))
        self.assertNotIn('Other break', str(saved['read_back']) + str(saved['current_lines']))
        self.assertEqual(answer.value, value)
        # An independent change to the untouched kind cannot obstruct undo.
        self.leave.save_kind(self.other, dict(days_per_year=13))
        self.assertTrue(self.service.review_settings()['rows'][0]['can_undo'])
        self.change(answer, 'undo', ['leave_build_up'])
        self.assertEqual(self.leave.get_kind(self.kind)['days_per_year'], 12)
        self.assertEqual(self.leave.get_kind(self.other)['days_per_year'], 13)

    def test_undo_cannot_restore_undecided_pay_while_on(self):
        answer = self.confirm(13, table(self.other, pay='paid', funding='employer'))
        self.assertTrue(self.change(answer)['can_undo'])
        self.leave.set_active(self.other, True)
        row, = self.service.review_settings()['rows']
        self.assertFalse(row['can_undo'])
        self.assertIn('Switch it off', row['undo_blocked'])
        with self.assertRaisesRegex(UserError, 'Switch it off'):
            self.change(answer, 'undo')
        self.assertEqual(self.leave.get_kind(self.other)['pay'], 'paid')
        self.leave.set_active(self.other, False)
        self.change(answer, 'undo')
        self.assertEqual(self.leave.get_kind(self.other)['pay'], 'unconfigured')

    def test_undo_given_by_hr_keeps_future_month_and_schedule(self):
        self.leave.save_kind(self.kind, dict(earn_from='2099-08-01', waiting_months=2,
            steps=[dict(years=3, days=2)], max_balance=24, take_ahead=True, expire_months=4))
        self.leave.set_active(self.kind, True)
        pack = self.question(5)._pack()
        value = table(self.kind, earning='none')
        original = pack.hidden(self.company, value)
        answer = self.confirm(5, value)
        self.assertEqual(answer.value, value)
        saved = self.change(answer)
        self.assertTrue(saved['can_undo'], saved)
        self.assertIn('August 2099', str(saved['before_lines']))
        self.assertEqual(saved['confirmations'][0]['code'], 'leave_build_up')
        self.change(answer, 'undo', ['leave_build_up'])
        self.assertEqual(pack.hidden(self.company, value), original)
        self.assertEqual(self.leave.get_kind(self.kind)['earn_from'], '2099-08-01')
        self.change(answer)
        self.leave.save_kind(self.kind, dict(earn_from='2099-09-01'))
        with self.assertRaises(UserError):
            self.change(answer, 'undo', ['leave_build_up'])

    def test_implicit_schedule_mismatch_rolls_back(self):
        answer = self.confirm(5, table(self.kind, earning='none'))
        original = type(self.leave).save_kind

        def unexpected(service, ident, vals, **kwargs):
            return original(service, ident, dict(vals, waiting_months=7), **kwargs)

        with patch.object(type(self.leave), 'save_kind', unexpected):
            self.assertTrue(self.change(answer)['save_failed'])
        current = self.leave.get_kind(self.kind)
        self.assertEqual(current['earning'], 'monthly')
        self.assertEqual(current['waiting_months'], 0)

    def test_guided_review_dates_use_the_readers_time_zone(self):
        timestamp = datetime(2026, 12, 23, 20, 57, 55)
        service = self.service.with_context(lang='en_US', tz='Australia/Sydney')
        self.assertEqual(service._review_datetime(timestamp), '24 December 2026, 7:57 am')
        self.assertEqual(service.with_context(tz='UTC')._review_datetime(timestamp),
                         '23 December 2026, 8:57 pm')

    def test_hr_given_days_hide_dormant_values_in_review_sentences(self):
        self.leave.save_kind(self.other, dict(counted=True, earning='none',
                                             days_per_year=0, earn_from='2026-12-01'))
        answer = self.confirm(5, table(self.other, earning='monthly', days_per_year=12))
        row, = self.service.review_settings()['rows']
        self.assertIn('Given by HR', str(row['before_lines']))
        self.assertNotIn('Days each year', str(row['before_lines']))
        self.assertNotIn('First month', str(row['before_lines']))
        # The field that actually changes is still visible in the comparison.
        self.assertTrue(any(cell['label'] == 'Days each year' and cell['before'] == '0' and cell['after'] == '12'
                            for group in row['change_cells'] for cell in group['cells']))
        self.assertIn('a share each month', row['confirmations'][0]['message'])
        saved = self.change(answer, codes=['leave_build_up'])
        self.assertIn('Given by HR', str(saved['before_lines']))
        self.assertNotIn('Days each year', str(saved['before_lines']))
        self.assertNotIn('First month', str(saved['before_lines']))
        self.assertTrue(saved['can_undo'])

    def test_default_month_is_reviewed_and_resolved_at_save(self):
        self.leave.save_kind(self.other, dict(counted=True))
        value = table(self.other, earning='monthly', days_per_year=12)
        with patch.object(fields.Date, 'context_today', return_value=date(2027, 1, 12)):
            answer = self.confirm(5, value)
            self.assertEqual(answer.value, value)
            old = self.service.review_settings()
            self.assertIn('This month (January 2027)', str(old['rows'][0]['after_lines']))
        with patch.object(fields.Date, 'context_today', return_value=date(2027, 3, 12)):
            row, = self.service.review_settings()['rows']
            self.assertIn('This month (March 2027)', str(row['after_lines']))
            self.assertIn('This month (March 2027)', row['confirmations'][0]['message'])
            with self.assertRaisesRegex(UserError, 'changed'):
                self.service.change_review(old['token'], 'apply', answer.id, {'confirm': ['leave_build_up']})
            saved = self.change(answer, codes=['leave_build_up'])
            self.assertIn('March 2027', str(saved['read_back']))
            self.assertNotIn('2027-03', str(saved['read_back']))
            self.assertEqual(self.leave.get_kind(self.other)['earn_from'], '2027-03-01')
            self.assertEqual(answer.value, value)
            self.change(answer, 'undo')
            self.assertEqual(self.leave.get_kind(self.other)['earning'], 'none')

    def test_analyst_without_time_off_sees_answer_only(self):
        answer = self.confirm(4, table(self.kind, unit='half_day'))
        starter = self.leave.starter_list('IN', self.company.id)['rows'][0]
        starter_answer = self.confirm(1, dict(country='IN', keys=[starter['key']]))
        self.leave.set_extras(dict(long_days=17, long_on=True, unpaid_on=False, payrun_on=False))
        extra_answer = self.confirm(15, dict(unpaid_on=True, payrun_on=True))
        user = self.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Example analyst', 'login': 'leave-review@example.invalid',
            'company_id': self.company.id, 'company_ids': [Command.set(self.company.ids)],
            'group_ids': [Command.set(self.env.ref('base.group_user').ids)]})
        self.plan.write({'mode': 'analyst', 'analyst_id': user.id})
        service = self.service.with_user(user)
        self.assertFalse(service.env['pb.leave.setup']._can_read())
        review = service.review_settings()
        rows = {row['id']: row for row in review['rows']}
        for ident, words in ((answer.id, ('Workshop break', 'Half days')),
                             (starter_answer.id, (starter['name'],)),
                             (extra_answer.id, ('Unpaid leave also goes to HR', 'Yes'))):
            row = rows[ident]
            self.assertIn('Time Off access', row['blocked'])
            for word in words:
                self.assertIn(word, row['text'])
            self.assertNotIn('answer this question again', str(row))
            self.assertFalse(row.get('before_lines') or row.get('needs_confirmation') or row['link']['action'])
        self.assertNotIn('17', rows[extra_answer.id]['text'])
        with self.assertRaises(AccessError):
            service.change_review(review['token'], 'apply', answer.id)

    def test_two_own_words_replies_keep_both_kinds(self):
        q = self.question(11)
        config = self.env['payroll.ai.config'].create({
            'company_id': self.company.id, 'provider_type': 'ollama',
            'purpose': 'client_setup', 'is_active': True})
        plan = type(self.plan)
        value = {}
        with patch.object(plan, '_connection', return_value=config), patch.object(plan, '_remaining_reads', return_value=2):
            for ident, words in [(self.kind, 'Remind me for workshop break.'),
                                 (self.other, 'Also remind me for other break.')]:
                reply = json.dumps({'requirements': [dict(source='words', quote=words, statement=words,
                    topic='document', target=q.bank_key, kind='draft', payload=table(ident, document=True))]})
                with patch.object(plan, '_request_reading', return_value=reply):
                    value, accepted = self.plan._read_pack_words(q, q._pack(), value, words)
                    self.assertTrue(accepted)
        self.assertEqual(value['kinds'], [dict(id=key, document=True) for key in (self.kind, self.other)])
        limits = self.question(8)._pack()
        prior = limits.read_parts(table(self.kind, max_balance=25), 'Keep at most 25 days.')
        merged = limits.read_parts(table(self.kind, take_ahead=True), 'Take days early.', prior)
        self.assertEqual(merged, table(self.kind, max_balance=25, take_ahead=True))
        self.assertFalse(limits.read_parts(table(self.kind, max_balance=33), 'Keep fewer days.', merged))

    def test_one_reply_merges_kind_cells_and_rejects_real_conflicts(self):
        q = self.question(8)
        config = self.env['payroll.ai.config'].create({
            'company_id': self.company.id, 'provider_type': 'ollama',
            'purpose': 'client_setup', 'is_active': True})
        # Enable a second kind so both can have a balance limit.
        self.leave.save_kind(self.other, dict(counted=True, earning='monthly',
                                              days_per_year=12, earn_from='2025-01-01'))
        plan = type(self.plan)
        words = 'Workshop break can hold 25 days. Other break can hold 15 days. Take workshop break early.'
        def item(quote, key, **cells):
            return dict(source='words', quote=quote, statement=quote, topic='limits', target=q.bank_key,
                        kind='draft', payload=table(key, **cells))
        proposals = [item('Workshop break can hold 25 days.', self.kind, max_balance=25),
                     item('Other break can hold 15 days.', self.other, max_balance=15),
                     item('Take workshop break early.', self.kind, take_ahead=True)]
        previous = table(self.kind, max_balance=10)
        with patch.object(plan, '_connection', return_value=config), patch.object(plan, '_remaining_reads', return_value=2):
            with patch.object(plan, '_request_reading', return_value=json.dumps({'requirements': proposals})):
                value, accepted = self.plan._read_pack_words(q, q._pack(), previous, words)
                self.assertTrue(accepted)
                self.assertEqual(value, {'kinds': [dict(id=self.kind, max_balance=25, take_ahead=True),
                                                   dict(id=self.other, max_balance=15)]})
            conflict = item('Workshop break can hold 10 days.', self.kind, max_balance=10)
            with patch.object(plan, '_request_reading', return_value=json.dumps({'requirements': proposals + [conflict]})):
                value, accepted = self.plan._read_pack_words(q, q._pack(), previous, words + ' ' + conflict['quote'])
                self.assertFalse(accepted)
                self.assertEqual(value, previous)

    def test_changed_cells_keep_pack_notes(self):
        for n, cells, note in [(11, dict(document=True), 'This reminds the person. It does not stop the request.'),
                               (7, dict(steps=[dict(years=3, days=2)]),
                                'Only the highest number of extra days reached applies. The steps do not add up.')]:
            answer = self.confirm(n, table(self.kind, **cells))
            row = next(row for row in self.service.review_settings()['rows'] if row['id'] == answer.id)
            self.assertTrue(row['change_cells'])
            self.assertIn(['', note], [list(line) for line in row['change_notes']])

    def test_approval_extras_preserve_long_leave_even_on_undo(self):
        pack = self.question(15)._pack()
        self.leave.set_extras(dict(long_days=17, long_on=True, unpaid_on=False, payrun_on=False))
        before = pack.current(self.company)
        self.assertFalse(pack.choices(self.company)['unpaid_on']['value'])
        value = dict(unpaid_on=True, payrun_on=True)
        for bad in (dict(value, long_days=5), dict(value, unpaid_on=1)):
            with self.assertRaises(UserError):
                pack.clean(bad)
        answer = self.confirm(15, value)
        self.force_mismatch(pack, answer)
        self.assertEqual(pack.current(self.company), before)
        row = self.change(answer)
        self.assertTrue(row['can_undo'], row)
        self.assertEqual(self.company.pb_lp_long_days, 17)
        self.assertTrue(self.company.pb_lp_long_on)
        self.leave.set_extras(dict(long_days=23))
        self.change(answer, 'undo')
        self.assertEqual(self.company.pb_lp_long_days, 23)
        self.assertEqual(pack.current(self.company), before)
        self.change(answer)
        self.leave.set_extras(dict(payrun_on=False))
        with self.assertRaises(UserError):
            self.change(answer, 'undo')

    def test_build_up_acknowledgement_and_read_only_example(self):
        pack = self.question(5)._pack()
        self.leave.save_kind(self.other, dict(counted=True))
        value = table(self.other, earning='yearly', days_per_year=18, waiting_months=1)
        answer = self.confirm(5, value)
        review = self.service.review_settings()
        row, = review['rows']
        self.assertIn("this year's days", row['confirmations'][0]['message'])
        self.assertIn('cannot clear', str(row['after_lines']))
        self.assertIn('12 months', self.service.review_example(review['token'], answer.id, {})['text'])
        batch = self.service.change_review(review['token'], 'update', value=[answer.id])
        self.assertEqual(batch['batch_summary']['saved'], 0)
        with self.assertRaises(UserError):
            pack.apply(value, self.company)
        self.assertTrue(self.change(answer)['save_failed'])
        self.assertEqual(self.leave.get_kind(self.other)['earning'], 'none')
        self.assertTrue(self.change(answer, codes=['leave_build_up'])['can_undo'])
        self.change(answer, 'undo')
        self.assertEqual(self.leave.get_kind(self.other)['earning'], 'none')
        self.assertEqual(self.leave.get_kind(self.other)['waiting_months'], 0)

    def test_retirement_and_original_unit_answers(self):
        history_values = {
            6: ({'words': 'Keep my words', 'choice': 'other'}, 'Keep my words'),
            14: ({'rows': [{'kind': 'manager'}]}, 'Their manager'),
            18: ({'rows': [{'0': 'India', '1': 'Local holidays'}]}, 'Local holidays'),
        }
        retired = self.env['pb.cs.answer']
        decisions = self.env['pb.cs.requirement']
        for n, target in [(6, 'lv_05'), (14, 'ap_27'), (18, 'wf_05')]:
            q = self.question(n)
            self.assertEqual(q.retired_into, self.service.env.ref('pb_client_setup.q_' + target))
            self.assertNotIn(q, self.plan._assigned_questions(False))
            old = retired.create(dict(plan_id=self.plan.id, question_id=q.id, revision=2,
                state='answered', value=history_values[n][0]))
            retired |= old
            decisions |= decisions.create(dict(answer_id=old.id, revision=old.revision,
                decision='accepted' if n == 14 else 'updated', reviewed=old.value,
                fingerprint=self.service._fingerprint(old, old.value)))
        pack = self.question(4)._pack()
        for old, label in [('day', 'Whole days'), ('half', 'Half days'), ('hours', 'Hours')]:
            value = dict(choice=old)
            self.assertEqual(pack.preview(value), label)
            with self.assertRaises(UserError):
                pack.clean(value)
        answer = self.env['pb.cs.answer'].create(dict(plan_id=self.plan.id, question_id=pack.question.id,
            state='answered', value={'choice': 'half'}))
        path = Path(__file__).parents[1] / 'migrations/19.0.12.0.0/post-migrate.py'
        spec = spec_from_file_location('leave_migration', path)
        module = module_from_spec(spec)
        spec.loader.exec_module(module)

        def history():
            return (retired.read(['state', 'value', 'revision', 'write_date']),
                    decisions.read(['answer_id', 'revision', 'decision', 'reviewed', 'fingerprint', 'write_date']))

        prior = history()
        module.migrate(self.env.cr, '19.0.11.1.0')
        self.assertEqual(history(), prior)
        first = answer.read(['state', 'value', 'revision', 'write_date'])
        with patch.object(type(answer), 'write', autospec=True, side_effect=AssertionError('Second migration wrote answers')):
            module.migrate(self.env.cr, '19.0.11.1.0')
        self.assertEqual(history(), prior)
        self.assertEqual(answer.read(['state', 'value', 'revision', 'write_date']), first)
        self.assertEqual(answer.value, {'choice': 'half'})
        self.assertEqual(answer.state, 'open')
        review = self.service.review_settings()
        self.assertFalse(review['rows'])
        for n in (6, 14, 18):
            q = self.question(n)
            notice = next(item for item in review['later'] if item['id'] == q.id)
            self.assertIn('Now asked under ' + q.retired_into.name, notice['reason'])
            self.assertIn(history_values[n][1], notice['reason'])
