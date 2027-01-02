"""Signed-in company administrator, review and direct method boundaries."""
from base64 import b32encode
from datetime import timedelta
from pathlib import Path
from runpy import run_path
from secrets import token_bytes, token_urlsafe
from unittest.mock import patch

from psycopg2.errors import SerializationFailure

from odoo import Command, fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, tagged

from ..models import access, client_apply
from ..models.packs import Pack
from ..models.plan import _TEAM
from .common import application_client, application_offer, apply_offer, preview


@tagged('post_install', '-at_install')
class TestClientApply(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.params = cls.env['ir.config_parameter'].sudo()
        cls.params.set_param('pb_settings.live', False)
        cls.company, cls.other = cls.env['res.company'].create([
            dict(name='Example garden'), dict(name='Example nursery')])
        cls.manager_group = cls.env.ref('pb_client_setup.group_cs_manager')
        cls.system = cls.env.ref('base.group_system')
        cls.grantor = cls.person('owner', cls.system)
        cls.service = cls.env['pb.cs.plan'].with_user(cls.grantor).with_context(
            allowed_company_ids=cls.company.ids, lang='en_US')
        cls.plan = cls.service._admin_plan()
        cls.plan.area_ids.write({'enabled': True})
        cls.backup = cls.person('backup', cls.manager_group)
        cls.backup.password = token_urlsafe(28)
        cls.without_password = cls.person('no-password', cls.manager_group)
        cls.hr = cls.person('hr', cls.env.ref('hr.group_hr_manager'))
        cls.foreign = cls.person('foreign', cls.manager_group, cls.other)
        cls.new = cls.person('new', cls.manager_group, login=False)
        cls.q = cls.service.env.ref('pb_client_setup.q_co_03')

    @classmethod
    def person(cls, name, group, company=None, login=True):
        company = company or cls.company
        user = cls.env['res.users'].with_context(no_reset_password=True).create(dict(
            name=name, login=name + '-apply@example.invalid', lang='en_US',
            company_id=company.id, company_ids=[Command.set(company.ids)],
            group_ids=[Command.set([cls.env.ref('base.group_user').id, group.id])]))
        if login:
            user.with_user(user)._update_last_login()
            user.invalidate_recordset(['login_date', 'log_ids'])
        return user

    def setUp(self):
        super().setUp()
        self.contact = application_client(self, 'everyday')
        self.chosen = self.env['res.users'].browse(self.reviewer.env.uid)
        self.answer, self.card = application_offer(self, self.contact, self.q, dict(phone='123456', email='', website=''))
        self.assertIn('token', self.card)
        self.args = [self.answer.id, self.answer.revision, [t['code'] for t in self.card['confirmations']], self.card['token']]

    def test_people_and_direct_choices(self):
        page = self.service.read_plan()
        self.assertCountEqual([p['id'] for p in page['apply_people']], [self.chosen.id, self.backup.id])
        self.assertIn(self.chosen.name, page['apply_notice'])
        self.assertIn(self.grantor.name, page['apply_notice'])
        self.assertFalse(self.reviewer.read_plan()['apply_people'])
        for key in (False, True, str(self.chosen.id), self.new.id, self.without_password.id, self.hr.id, self.foreign.id,
                    self.grantor.id, self.contact.env.uid):
            with self.assertRaises(UserError):
                self.service.change_plan('apply_mode', key, 'all')
        self.assertEqual(self.plan.apply_user_id, self.chosen)

    def test_direct_methods_as_unselected_accounts(self):
        for user in (self.backup, self.hr, self.foreign, self.contact.env.user):
            actor = self.service.with_user(user).with_context(allowed_company_ids=user.sudo().company_id.ids,
                apply_mode='all', default_apply_user_id=user.id, client_grant=True)
            with self.subTest(user=user.id):
                with self.assertRaises(AccessError):
                    actor.change_plan('apply_mode', user.id, 'all')
                with self.assertRaises(AccessError):
                    actor.change_plan('stop_apply')
                self.assertIn('error', actor.use_answer(*self.args, password=self.password))
                with self.assertRaises(AccessError):
                    actor.change_review('', 'apply', self.answer.id)
                if user in (self.hr, self.contact.env.user):
                    with self.assertRaises(AccessError):
                        actor.read_plan()
                    with self.assertRaises(AccessError):
                        actor.review_settings(self.answer.id)
                else:
                    self.assertFalse(actor.read_plan().get('can_stop'))
                    self.assertFalse(actor.review_settings(self.answer.id).get('manager'))
        self.assertFalse(self.answer._current_requirement())

    def test_generic_writes_import_defaults_and_copy(self):
        for key in _TEAM:
            with self.assertRaises(AccessError):
                self.plan.write({key: False})
            with self.assertRaises(AccessError):
                self.service.create({'company_id': self.other.id, key: 'all'})
        model = self.env['pb.cs.plan'].with_context(default_apply_mode='all',
            default_apply_user_id=self.chosen.id, default_apply_guard={'grant': 'forged'})
        self.assertFalse(set(model.default_get(list(_TEAM))) & _TEAM.keys())
        copy = self.plan.sudo().with_context(model.env.context).copy({
            'company_id': self.other.id, 'main_contact_id': False, 'analyst_id': False})
        self.assertEqual(copy.apply_mode, 'team')
        self.assertFalse(copy.apply_user_id or copy.apply_guard)
        result = self.service.load(['.id', 'apply_mode'], [[str(self.plan.id), 'all']])
        self.assertTrue(result['messages'])
        self.assertEqual(self.plan.apply_mode, 'everyday')

    def test_manager_may_only_stop(self):
        with self.assertRaises(AccessError):
            self.reviewer.change_plan('apply_mode', self.backup.id, 'all')
        page = self.reviewer.change_plan('stop_apply', self.backup.id, 'all')
        self.assertFalse(page['can_stop'])
        self.assertEqual(self.plan.apply_reset_reason, 'stop')
        self.assertIn('gave up', page['apply_notice'])
        self.assertIn('error', self.reviewer.use_answer(*self.args, password=self.password))

    def test_revocation_and_restore_does_not_reinstate(self):
        def check(reason):
            self.assertEqual(self.plan.apply_mode, 'team')
            self.assertFalse(self.plan.apply_user_id)
            self.assertEqual(self.plan.apply_reset_reason, reason)
            self.assertTrue(self.plan.apply_ended_at)
            self.assertIn('Permission ended', self.service.read_plan()['apply_notice'])
            self.assertIn('error', self.reviewer.use_answer(*self.args, password=self.password))
            self.service.change_plan('apply_mode', self.chosen.id, 'everyday')
            self.assertIn('changed while', self.reviewer.use_answer(*self.args, password=self.password)['error'])

        self.chosen.active = False
        self.chosen.active = True
        check('archived')
        self.chosen.write({'group_ids': [Command.unlink(self.manager_group.id)]})
        self.chosen.write({'group_ids': [Command.link(self.manager_group.id)]})
        check('role')
        self.manager_group.write({'user_ids': [Command.unlink(self.chosen.id)]})
        self.manager_group.write({'user_ids': [Command.link(self.chosen.id)]})
        check('role')
        self.chosen.write({'group_ids': [Command.link(self.system.id)]})
        self.chosen.write({'group_ids': [Command.unlink(self.system.id)]})
        check('full')
        for company in (self.other, self.company):
            self.chosen.write(dict(company_id=company.id, company_ids=[Command.set(company.ids)]))
        check('company')
        self.reviewer.change_plan('mode', value='analyst')
        self.reviewer.change_plan('mode', value='client')
        check('mode')
        self.params.set_param('pb_settings.live', '1')
        self.params.set_param('pb_settings.live', False)
        check('live')

    def _ending(self, result, reason):
        self.assertTrue(result['stopped'])
        self.assertEqual(self.plan.apply_mode, 'team')
        self.assertEqual(self.plan.apply_reset_reason, reason)
        self.assertFalse(self.plan.apply_user_id or self.plan.sudo().apply_guard)
        self.assertTrue(self.plan.apply_ended_at)
        log = self.env['pb.settings.source'].sudo().search([
            ('company_id', '=', self.company.id), ('step_ref', '=', 'client_setup/apply_mode')],
            order='id desc', limit=1)
        self.assertIn(result['error'], log.sentence)
        self.assertFalse(self.answer._current_requirement())

    def test_sign_in_details_changed(self):
        message = 'Your sign-in details changed. Ask the Payobook team to switch this on again.'
        self.chosen.partner_id.email = 'new-details@example.invalid'
        result = self.reviewer.review_settings(self.answer.id)
        self.assertEqual(result['error'], message)
        self._ending(result, 'sign-in')
        self.chosen.partner_id.email = False
        self.assertFalse(self.reviewer.review_settings().get('manager'))
        self.service.change_plan('apply_mode', self.chosen.id, 'everyday')
        self.chosen.login = 'revised-login@example.invalid'
        self._ending(self.reviewer.use_answer(*self.args), 'sign-in')
        self.service.change_plan('apply_mode', self.chosen.id, 'everyday')
        page = self.reviewer.review_settings()
        self.chosen.password = token_urlsafe(28)
        self._ending(self.reviewer.change_review(page['token'], 'send_back', self.answer.id,
                                                {'reason': 'Check this'}), 'sign-in')
        self.assertEqual(self.answer.state, 'answered')

    def test_opening_plan_shows_why_permission_ended(self):
        self.chosen.partner_id.email = 'changed@example.invalid'
        page = self.service.read_plan()
        self.assertEqual(page['apply_mode'], 'team')
        self.assertFalse(page['apply_person'] or page['can_stop'])
        self.assertEqual(self.plan.apply_reset_reason, 'sign-in')
        self.assertIn('sign-in details changed', page['apply_notice'])

    def test_team_review_also_checks_the_current_account(self):
        partner = self.env['res.partner'].create({'name': 'Example account', 'email': self.chosen.partner_id.email})
        self.chosen.partner_id = partner
        self.assertIn('rows', self.service.review_settings())
        self.assertEqual(self.plan.apply_reset_reason, 'sign-in')
        self.assertFalse(self.plan.apply_user_id)

    def test_new_sign_in_details_need_a_new_choice(self):
        if 'totp_secret' not in self.chosen._fields:
            self.skipTest('Two-step sign-in is not installed.')
        self.chosen.sudo().write({'totp_secret': b32encode(token_bytes(20)).decode()})
        self._ending(self.reviewer.use_answer(*self.args, password=self.password), 'sign-in')

    def test_private_check_stays_on_the_server(self):
        self.assertTrue(self.plan.apply_guard.get('check'))
        self.assertFalse(self.plan.read(['apply_guard'])[0]['apply_guard'])
        self.assertNotIn('apply_guard', self.plan.copy_data()[0])
        for operation in (lambda: self.plan.export_data(['apply_guard']),
                          lambda: self.plan._read_group([], ['apply_guard']),
                          lambda: self.plan._read_group([], [], ['apply_guard:array_agg']),
                          lambda: self.plan._read_grouping_sets([], [[], ['company_id', 'apply_guard']]),
                          lambda: self.plan._read_grouping_sets([], [[]], ['apply_guard:array_agg']),
                          lambda: self.plan.formatted_read_grouping_sets([], [['apply_guard']])):
            with self.assertRaises(AccessError):
                operation()
        for page in (self.service.read_plan(), self.reviewer.read_plan(),
                     self.reviewer.review_settings(self.answer.id)):
            self.assertFalse(self.plan.apply_guard['check'] in str(page))

    def test_manager_must_choose_their_own_password(self):
        if 'pb_must_change_password' not in self.chosen._fields:
            self.skipTest('The first password rule is not installed.')
        self.backup.pb_must_change_password = True
        self.assertNotIn(self.backup.id, [p['id'] for p in self.service.read_plan()['apply_people']])
        with self.assertRaisesRegex(UserError, 'choose their own password'):
            self.service.change_plan('apply_mode', self.backup.id, 'all')
        for check in (self.reviewer.review_settings, lambda: self.reviewer.use_answer(*self.args, password=self.password)):
            self.chosen.pb_must_change_password = True
            self._ending(check(), 'own-password')
            self.assertIn('choose their own password', self.service.read_plan()['apply_notice'])
            self.chosen.pb_must_change_password = False
            self.assertFalse(self.plan.apply_user_id)
            self.service.change_plan('apply_mode', self.chosen.id, 'everyday')

    def test_eligibility_checked_when_opening_and_saving(self):
        for review in (True, False):
            with patch.object(access, '_check_grants'):
                self.chosen.write({'group_ids': [Command.unlink(self.manager_group.id)]})
            result = self.reviewer.review_settings() if review else self.reviewer.use_answer(*self.args)
            self._ending(result, 'role')
            self.chosen.write({'group_ids': [Command.link(self.manager_group.id)]})
            self.assertFalse(self.reviewer.review_settings().get('manager'))
            self.service.change_plan('apply_mode', self.chosen.id, 'everyday')

    def test_person_giving_permission_must_still_qualify(self):
        with patch.object(access, '_check_grants'):
            self.grantor.active = False
        self._ending(self.reviewer.review_settings(), 'giver')
        self.grantor.active = True
        notice = self.service.read_plan()['apply_notice']
        self.assertIn('can no longer manage this site', notice)
        self.service.change_plan('apply_mode', self.chosen.id, 'everyday')
        with patch.object(access, '_check_grants'):
            self.grantor.write({'group_ids': [Command.unlink(self.system.id)]})
        self._ending(self.reviewer.use_answer(*self.args, password=self.password), 'giver')
        self.grantor.write({'group_ids': [Command.link(self.system.id)]})
        self.assertFalse(self.plan.apply_user_id)

    def test_team_reviews_access_roles_and_cover(self):
        keys = {'AP-50', 'AP-56', 'AP-57', 'AR-03', 'AR-04'}
        questions = self.env['pb.cs.question'].search([('bank_key', 'in', list(keys))])
        self.assertEqual(set(questions.mapped('bank_key')), keys)
        for mode in ('team', 'everyday', 'all'):
            self.service.change_plan('apply_mode', self.chosen.id, mode)
            for question in questions:
                self.assertFalse(self.plan._allows_application(question, question._pack()), question.bank_key)

    def test_history_uses_the_team_name_for_other_readers(self):
        apply_offer(self, self.answer, self.card)
        saved = self.answer._current_requirement()
        for switch in ('1', '0'):
            self.params.set_param('pb_client_setup.client_apply', switch)
            self.assertIn(self.grantor.name, self.service._application_history(saved))
            for actor in (self.reviewer, self.contact, self.service.with_user(self.hr)):
                sentence = actor._application_history(saved)
                self.assertIn('Payobook team', sentence)
                self.assertNotIn(self.grantor.name, sentence)

    def test_busy_request_has_a_plain_last_reply(self):
        with patch.object(type(self.plan), '_lock_for_change', side_effect=SerializationFailure('busy')):
            for _ in range(client_apply.MAX_TRIES_ON_CONCURRENCY_FAILURE - 1):
                with self.assertRaises(SerializationFailure):
                    self.reviewer.use_answer(*self.args, password=self.password)
            result = self.reviewer.use_answer(*self.args, password=self.password)
        self.assertEqual(result, {'error': 'This changed while you were reading. Read it again.'})
        self.assertFalse(self.answer._current_requirement())

    def test_send_back_requires_the_current_review(self):
        page = self.reviewer.review_settings(self.answer.id)
        self.contact._save_answer(self.q.id, self.answer.revision, 'confirm',
                                  dict(phone='654321', email='', website=''))
        result = self.reviewer.change_review(page['token'], 'send_back', self.answer.id, {'reason': 'Check'})
        self.assertEqual(result, {'error': 'This changed while you were reading. Read it again.'})
        self.assertEqual(self.answer.state, 'answered')

    def test_upgrade_records_each_ending_once(self):
        upgrade = Path(__file__).resolve().parents[1] / 'migrations' / '19.0.22.0.0' / 'pre-migration.py'
        end = run_path(str(upgrade))['_end_permissions']
        other = self.env['pb.cs.plan'].create({'company_id': self.other.id})
        self.env.flush_all()
        self.env.cr.execute("UPDATE pb_cs_plan SET apply_mode = 'all' WHERE id = %s", [other.id])
        for _ in range(2):
            end(self.env.cr)
        for plan in (self.plan, other):
            plan.invalidate_recordset()
            self.assertEqual(plan.apply_mode, 'team')
            self.assertFalse(plan.apply_mode_user_id)
            self.assertEqual(self.env['pb.settings.source'].sudo().search_count([
                ('company_id', '=', plan.company_id.id), ('step_ref', '=', 'client_setup/apply_mode'),
                ('sentence', '=', 'Permission ended when Client set-up was updated.'),
                ('reader_group_id', '=', self.system.id)]), 1)

    def test_session_and_company_cannot_be_forged(self):
        with patch.object(client_apply, 'request', None):
            self.assertIn('error', self.reviewer.use_answer(*self.args, password=self.password))
        self.assertIn('error', self.reviewer.with_context(allowed_company_ids=self.other.ids).use_answer(
            *self.args, password=self.password))
        with self.assertRaises(AccessError):
            self.reviewer.change_review('', 'apply', self.answer.id)
        with self.assertRaises(TypeError):
            self.reviewer.use_answer(*self.args, pressed_by=self.grantor.id)
        self.assertFalse(self.answer._current_requirement())

    def test_exact_answer_scope_and_revision(self):
        for ident in (False, True, self.answer.id + 10000, -1, [self.answer.id], str(self.answer.id)):
            self.assertIn('error', self.reviewer.use_answer(ident, *self.args[1:], password=self.password))
        for revision in (True, 0, self.answer.revision + 1):
            self.assertIn('changed while', self.reviewer.use_answer(self.answer.id, revision,
                          *self.args[2:], password=self.password)['error'])
        self.plan.omitted_ids = [Command.link(self.q.id)]
        self.assertIn('changed while', self.reviewer.use_answer(*self.args, password=self.password)['error'])
        self.plan.omitted_ids = [Command.unlink(self.q.id)]
        self.contact._save_answer(self.q.id, self.answer.revision, 'confirm', dict(phone='987654', email='', website=''))
        self.assertIn('changed while', self.reviewer.use_answer(*self.args, password=self.password)['error'])
        self.assertFalse(self.company.phone)

    def test_every_pack_respects_its_own_declaration(self):
        for mode in ('team', 'everyday', 'all'):
            self.service.change_plan('apply_mode', self.chosen.id, mode)
            for question in self.plan._plan_questions():
                pack = question._pack()
                allowed = bool(pack and not pack.private_current and not pack.shared
                    and question.bank_key not in ('WS-19', 'CO-05', 'AP-50', 'AP-56', 'AP-57', 'AR-03', 'AR-04')
                    and question.process_key not in ('roles', 'support', 'tenant', 'hiring_cover')
                    and pack.name not in ('self_service_time', 'approval_holders', 'approval_cover')
                    and (mode == 'everyday' and type(pack).__dict__.get('sensitivity') == 'everyday'
                         or mode == 'all' and type(pack).__dict__.get('sensitivity') in ('everyday', 'access', 'pay', 'approvals')))
                self.assertEqual(self.plan._allows_application(question, pack), allowed, question.bank_key)

    def test_review_count_matches_the_clients_plan(self):
        page = self.service.read_plan()
        count = self.reviewer.review_settings()['total']
        self.assertEqual(count, page['total'])
        self.assertEqual(count, page['welcome']['total'])

    def test_unconfirmed_edit_has_no_review_action(self):
        edit = self.env['pb.cs.answer.edit'].create(dict(
            answer_id=self.answer.id, user_id=self.contact.env.uid, base_revision=self.answer.revision,
            value=dict(phone='654321', email='', website='')))
        for service in (self.reviewer, self.service):
            data = service.review_settings(self.answer.id)
            row = next(r for r in data['rows'] if r['id'] == self.answer.id)
            self.assertTrue(row['waiting_confirmation'])
            self.assertFalse(row.get('team') or row.get('token') or row.get('can_send_back'))
            self.assertEqual(row['blocked'], 'Waiting for the contact to confirm')
            if not data.get('manager'):
                self.assertTrue(row['read_only'])
        edit.unlink()
        self.assertIn('token', preview(self, self.answer))

    def test_keep_and_remove_empty_fields_are_unchanged(self):
        self.company.write(dict(phone=False, email='kept@example.invalid', website=False))
        answer = self.contact._save_answer(self.q.id, self.answer.revision, 'confirm',
                                           dict(phone='654321', email='', website={'remove': True}))
        card = preview(self, answer)
        self.assertEqual([text for _, text in card['after_lines']], ['654321', 'Keep as it is', 'Remove'])
        self.assertEqual(card['unchanged'], [1, 2])
        self.assertEqual(card['before_lines'][0][1], 'Not set yet')
        self.company.website = 'https://example.invalid'
        self.assertEqual(preview(self, answer)['unchanged'], [1])

    def test_only_confirmed_answers_with_exact_ticks(self):
        self.answer.staff_entered = True
        self.assertIn('changed while', self.reviewer.use_answer(*self.args, password=self.password)['error'])
        self.answer.staff_entered = False
        with patch.object(type(self.q._pack()), 'confirmation', return_value=[dict(code='private-123', message='One person')]) as tick:
            card = preview(self, self.answer)
            self.assertNotIn('private-123', str(card))
            for ticks in ([], ['0', '0'], [True], '0', ['private-123']):
                result = self.reviewer.use_answer(self.answer.id, self.answer.revision, ticks, card['token'], self.password)
                self.assertIn('tick each box', result['error'])
            tick.return_value = [dict(code='private-123', message='Many people')]
            result = self.reviewer.use_answer(self.answer.id, self.answer.revision, ['0'], card['token'], self.password)
            self.assertIn('changed while', result['error'])

    def test_password_window_and_other_session(self):
        self.assertTrue(self.reviewer.use_answer(*self.args)['password'])
        self.assertTrue(self.reviewer.use_answer(*self.args, password=self.password)['saved'])
        now = fields.Datetime.now()
        plan = self.reviewer._review_plan()
        self.assertFalse(plan._needs_password())
        self.session['cs_last_press']['at'] = str(now - timedelta(minutes=15))
        self.assertTrue(plan._needs_password())
        self.session.clear()
        self.assertTrue(plan._needs_password())

    def test_fifth_wrong_password_commits_the_stop(self):
        for i in range(5):
            result = self.reviewer.use_answer(*self.args, password=token_urlsafe(16))
            self.assertIn('error', result)
            if i < 4:
                self.assertEqual(len(self.plan.apply_guard['failures']), i + 1)
        self.assertTrue(result['stopped'])
        self.assertEqual(self.plan.apply_reset_reason, 'attempts')
        self.assertFalse(self.answer._current_requirement())

    def test_private_preview_apply_attribution_and_team_undo(self):
        data = self.reviewer.review_settings(self.answer.id)
        row = next(row for row in data['rows'] if row['id'] == self.answer.id)
        self.assertTrue(data['manager'] and data['password'])
        self.assertNotIn(self.grantor.name, str(data))
        self.assertFalse({'link', 'value', 'before', 'records', 'hidden'} & row.keys())
        self.assertEqual(self.plan._review_note(self.answer, self.plan.main_contact_id), 'Your administrator will check this')
        apply_offer(self, self.answer, row)
        self.assertEqual(self.company.phone, '123456')
        self.assertFalse(self.plan._review_note(self.answer, self.plan.main_contact_id))
        page = self.service.review_settings()
        item = next(r for r in page['rows'] if r['id'] == self.answer.id)
        self.assertIn(self.chosen.name, item['client_application'])
        self.assertTrue(item['can_undo'])
        self.service.change_review(page['token'], 'undo', self.answer.id,
                                   {'confirm': [w['code'] for w in item.get('confirmations', [])]})
        self.assertFalse(self.company.phone)

    def test_manager_sends_answer_back_with_note(self):
        data = self.reviewer.review_settings(self.answer.id)
        self.reviewer.change_review(data['token'], 'send_back', self.answer.id, {'reason': 'Check this number'})
        self.assertEqual(self.answer.state, 'talk')
        self.assertEqual(self.answer.guided_input['return_reason'], 'Check this number')
        self.assertIn('changed while', self.reviewer.use_answer(*self.args, password=self.password)['error'])

    def test_failure_after_write_undoes_the_entire_change(self):
        original = Pack.apply
        writes = []

        def fail(pack, *args, **kwargs):
            self.assertFalse(pack.env.su)
            self.assertEqual(pack.env.uid, self.grantor.id)
            original(pack, *args, **kwargs)
            writes.append(self.company.phone)
            raise UserError('private company detail')

        with patch.object(Pack, 'apply', fail):
            result = self.reviewer.use_answer(*self.args, password=self.password)
        self.assertEqual(writes, ['123456'])
        self.assertEqual(result, {'error': 'The Payobook team needs to help with this one.'})
        self.assertFalse(self.company.phone or self.answer._current_requirement())

    def test_upgrade_does_not_read_unready_tables(self):
        with patch.object(self.env.registry, 'ready', False), \
                patch.object(type(self.params), 'get_param', side_effect=AssertionError):
            self.assertFalse(self.plan._client_apply_on())

    def test_master_switch_is_exact_and_hides_an_existing_grant(self):
        for value in (False, '0', 'true', 'yes', '2', ' 1'):
            self.params.set_param('pb_client_setup.client_apply', value)
            self.assertNotIn('apply_mode', self.service.read_plan())
            self.assertNotIn('manager', self.reviewer.review_settings())
            self.assertFalse(self.plan._review_note(self.answer, self.plan.main_contact_id))
            self.assertIn('error', self.reviewer.use_answer(*self.args, password=self.password))
            with self.assertRaises(UserError):
                self.service.change_plan('apply_mode', self.chosen.id, 'all')

    def test_off_no_extra_queries(self):
        self.params.set_param('pb_client_setup.client_apply', '0')

        def count(call):
            self.env.flush_all()
            start = self.env.cr.sql_log_count
            call()
            self.env.flush_all()
            return self.env.cr.sql_log_count - start

        for call in (self.service.read_plan, self.reviewer.review_settings,
                     lambda: self.plan._review_note(self.answer, self.plan.main_contact_id)):
            call()
            with patch.object(type(self.plan), '_client_apply_on', return_value=False):
                baseline = count(call)
            self.assertEqual(count(call), baseline)
        values = {'active': True}
        self.chosen.write(values)
        baseline = count(lambda: super(access.Users, self.chosen).write(values))
        self.assertEqual(count(lambda: self.chosen.write(values)), baseline)
