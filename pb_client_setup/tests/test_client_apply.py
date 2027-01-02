"""Main-contact boundary and real company leave changes, including rollback."""
import logging
from datetime import timedelta
from contextlib import closing, contextmanager
from secrets import token_urlsafe
from types import SimpleNamespace
from unittest.mock import Mock, patch

from psycopg2 import IntegrityError, OperationalError

from odoo import Command, fields
from odoo.exceptions import AccessDenied, AccessError, ConcurrencyError, UserError
from odoo.tests import TransactionCase, tagged
from odoo.tools import mute_logger

from ..models import access
from ..models.packs import Pack
from .test_leave_packs import table


@tagged('post_install', '-at_install')
class TestClientApply(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env['ir.config_parameter'].sudo().set_param('pb_settings.live', False)
        cls.company = cls.env['res.company'].create(dict(name='Example garden', country_id=cls.env.ref('base.in').id))
        cls.admin = cls.env['pb.cs.plan'].with_company(cls.company).with_context(lang='en_US')
        cls.plan = cls.admin._admin_plan()
        cls.plan.area_ids.write({'enabled': True})
        users = cls.env['res.users'].with_context(no_reset_password=True)
        cls.grantor, cls.replacement = users.create([
            dict(name=name, login=login + '@example.invalid', lang='en_US',
                 company_id=cls.company.id, company_ids=[Command.set(cls.company.ids)],
                 group_ids=[Command.set([cls.env.ref('base.group_user').id, cls.env.ref('base.group_system').id])])
            for name, login in [('Eve Bell', 'apply-first'), ('Sam Day', 'apply-next')]])
        cls.owner = cls.admin.with_user(cls.grantor).with_context(allowed_company_ids=cls.company.ids)
        cls.next_owner = cls.owner.with_user(cls.replacement)
        cls.user, other, staff = users.create([
            dict(name=name, login=login + '@example.invalid', email=login + '@example.invalid',
                 lang='en_US', company_id=cls.company.id,
                 company_ids=[Command.set(cls.company.ids)], group_ids=[Command.set(cls.env.ref(group).ids)])
            for name, login, group in [('Ari Lake', 'apply-main', 'pb_client_setup.group_cs_client'),
                                       ('Bo Green', 'apply-other', 'pb_client_setup.group_cs_client'),
                                       ('Kim Hill', 'apply-staff', 'base.group_user')]])
        cls.password, cls.other_password = token_urlsafe(28), token_urlsafe(28)
        for account in (cls.user, other):
            account.password = cls.password if account == cls.user else cls.other_password
            account.with_user(account)._update_last_login()
        cls.contact, _ = cls.env['pb.cs.contact'].create([
            dict(plan_id=cls.plan.id, user_id=u.id, name=u.name, email=u.login) for u in (cls.user, other)])
        cls.plan.main_contact_id = cls.contact
        cls.client, cls.other, cls.staff = [cls.admin.with_user(u).with_context(allowed_company_ids=cls.company.ids)
                                           for u in (cls.user, other, staff)]
        cls.q = cls.admin.env.ref('pb_client_setup.q_lv_11')
        cls.answer = cls.admin.env['pb.cs.answer'].create(dict(
            plan_id=cls.plan.id, question_id=cls.q.id, state='answered', revision=1, answered_by=other.id))

        cls.env['ir.config_parameter'].sudo().set_param('pb_client_setup.client_apply', '1')

    def choose(self, mode, owner=None):
        from .common import confirm_application
        return confirm_application(self, self.owner if owner is None else owner, mode)

    def prepare(self):
        if 'pb.leave.setup' not in self.env:
            self.skipTest('Leave set-up is optional.')
        self.choose('everyday')
        self.leave = self.admin.env['pb.leave.setup']
        self.kind = self.leave.save_kind(0, dict(name='Study break', counted=False, document=False))['id']
        self.answer.value = table(self.kind, document=True)
        self.pack = self.q._pack()
        return self.answer

    def apply(self, ticks=None):
        return self.client._client_apply(self.answer.id, self.answer.revision, [] if ticks is None else ticks,
                                         self.card().get('token'), password=self.password)

    def snapshot(self):
        # Include existing rows as well as creations. Do not let a test
        # savepoint roll back the attempted action before checking its effects.
        result = [self.plan.read(['mode', 'main_contact_id', 'apply_mode', 'apply_mode_user_id',
                                  'apply_mode_date', 'apply_contact_id', 'apply_reset_reason', 'apply_reset_name',
                                  'apply_account_id', 'apply_identity', 'apply_password_mark', 'write_date'])]
        for model, names in [
                ('pb.cs.answer', ['revision', 'value', 'state', 'answered_by', 'write_date']),
                ('pb.cs.requirement', ['decision', 'reviewed', 'applied_by', 'before', 'write_date']),
                ('pb.settings.source', ['author_id', 'sentence', 'write_date'])]:
            result.append(self.env[model].sudo().search([], order='id').read(names))
        if hasattr(self, 'kind'):
            info = self.leave.get_kind(self.kind)
            result.append((info['document'], info['hr_only']))
        result.append(self.company.read(['phone', 'email', 'website', 'write_date']))
        result.append(self.plan.sudo().apply_password_mark)
        return result

    @contextmanager
    def refused(self, error, message):
        self.assertTrue(message)
        before = self.snapshot()
        try:
            yield
        except error as exc:
            self.assertRegex(str(exc), message)
        else:
            self.fail('The request was not refused')
        self.assertEqual(self.snapshot(), before)

    def card(self):
        plan, person = self.client._answer_actor()
        return plan._application_card(self.answer, person)

    def account_offer(self, mode='all'):
        from .common import application_offer
        manager = self.env['res.users'].browse(self.staff.env.uid)
        manager.write({'group_ids': [Command.link(self.env.ref('biz_access.group_access_manager').id)]})
        self.desk = self.staff.env['pb.access']
        self.assertTrue(self.desk.can_manage())
        self.assertFalse(manager._has_group('base.group_system'))
        self.choose(mode)
        self.answer, self.offer = application_offer(
            self.client, self.admin.env.ref('pb_client_setup.q_co_03'),
            dict(phone='123456', email='', website=''))
        self.assertIn('token', self.offer)
        self.codes = [tick['code'] for tick in self.offer['ticks']]

    def press_offer(self, actor=None):
        service = self.client if actor is None else actor
        return service._client_apply(self.answer.id, self.offer['revision'], self.codes, self.offer['token'], password=self.password)

    def fresh_user(self, group='pb_client_setup.group_cs_client'):
        return self.env['res.users'].with_env(self.owner.env).sudo().with_context(no_reset_password=True).create(dict(
            name='New contact', login='new-contact@example.invalid', email='new-contact@example.invalid',
            company_id=self.company.id, company_ids=[Command.set(self.company.ids)],
            group_ids=[Command.set(self.env.ref(group).ids)]))

    def operator(self, *groups):
        user = self.env['res.users'].browse(self.staff.env.uid)
        if groups:
            user.write({'group_ids': [Command.link(self.env.ref(group).id) for group in groups]})
        self.assertFalse(self.staff.env.su)
        self.assertTrue(user._has_group('base.group_user'))
        self.assertFalse(user._has_group('base.group_system'))
        return self.staff.env

    def test_upgrade_does_not_read_unready_tables(self):
        with patch.object(self.env.registry, 'ready', False), \
                patch.object(type(self.env['ir.config_parameter']), 'get_param', side_effect=AssertionError):
            self.assertFalse(self.plan._client_apply_on())
        self.assertTrue(self.plan.with_context(install_mode=True)._client_apply_on())

    def test_master_switch_is_exact_and_hides_an_existing_grant(self):
        self.account_offer()
        params = self.env['ir.config_parameter'].sudo()
        for value in (False, '0', 'true', 'yes', '2', ' 1'):
            params.set_param('pb_client_setup.client_apply', value)
            page = self.owner.read_plan()
            self.assertFalse([k for k in page if k.startswith('apply_') or k == 'can_change_apply_mode'])
            self.assertFalse(self.card())
            with self.refused(UserError, 'not available'):
                self.choose('all')
            with self.refused(AccessError, 'not available'):
                self.press_offer()
            self.assertEqual(self.plan.apply_mode, 'all')

    def test_off_restores_partner_import_and_desk_without_tripwire(self):
        self.account_offer()
        self.env['ir.config_parameter'].sudo().set_param('pb_client_setup.client_apply', False)
        env = self.operator('base.group_partner_manager', 'hr.group_hr_user')
        partner = self.user.partner_id.with_env(env)
        with patch.object(type(self.plan), '_account_changed', side_effect=AssertionError), \
                patch.object(access, '_guard_sign_in', side_effect=AssertionError), \
                patch.object(access, '_protected', side_effect=AssertionError):
            partner.write(dict(email='changed@example.invalid', phone='123'))
            result = env['res.partner'].load(['.id', 'email', 'phone'],
                                             [[str(partner.id), 'import@example.invalid', '456']])
            self.assertEqual(result['ids'], partner.ids, result)
            self.assertEqual(partner.email, 'import@example.invalid')
            before = self.plan._password_mark(self.user)
            self.desk.set_user_password(self.user.id, token_urlsafe(28), must_change=False)
            self.assertNotEqual(before, self.plan._password_mark(self.user))
        self.assertEqual(self.plan.apply_mode, 'all')

    def test_off_does_not_intercept_link_group_employee_or_live_changes(self):
        self.account_offer()
        params = self.env['ir.config_parameter'].sudo()
        params.set_param('pb_client_setup.client_apply', '0')
        env = self.operator('hr.group_hr_user')
        partner = self.user.partner_id.with_env(env).sudo()
        with patch.object(access, '_protected', side_effect=AssertionError), \
                patch.object(type(self.plan), '_revoke_application', side_effect=AssertionError):
            partner.signup_prepare(signup_type='reset')
            self.assertTrue(partner._generate_signup_token())
            employee = env['hr.employee'].create(dict(name='Example employee', company_id=self.company.id))
            employee.write({'work_contact_id': partner.id})
            self.assertEqual(employee.work_contact_id, partner)
            env.ref('base.group_portal').sudo().write({'user_ids': [Command.link(self.user.id)]})
            self.assertTrue(self.user._has_group('base.group_portal'))
            params.set_param('pb_settings.live', '1')
        self.assertEqual(self.plan.apply_mode, 'all')

    def test_off_partner_write_query_cost_matches_parent(self):
        self.env['ir.config_parameter'].sudo().set_param('pb_client_setup.client_apply', '0')
        partner = self.user.partner_id.with_env(self.operator('base.group_partner_manager', 'hr.group_hr_user'))
        values = dict(phone='123', email=partner.email)
        def count(write):
            self.env.flush_all()
            start = self.env.cr.sql_log_count
            write(values)
            self.env.flush_all()
            return self.env.cr.sql_log_count - start
        count(partner.write)
        baseline = count(super(access.Partner, partner).write)
        self.assertEqual(count(partner.write), baseline)

    def request_link(self):
        return self.owner.change_plan('apply_mode', key=self.owner.read_plan()['apply_target'], value='all')

    def submit_link(self, token, password=None, *, uid=None, repeat=None, login=None):
        password = password or token_urlsafe(28)
        public = self.env['pb.cs.plan'].with_user(self.env.ref('base.public_user'))
        return public._confirm_application(token, uid, password, password if repeat is None else repeat,
                                           login or Mock())

    def test_confirmation_private_once_no_message_no_password_reuse(self):
        self.operator('pb_client_setup.group_cs_manager')
        old = self.plan._password_mark(self.user)
        with self.assertLogs('werkzeug', level='INFO') as logs:
            page = self.request_link()
            link = page['apply_link']
            token = link.rsplit('/', 1)[-1]
            logging.getLogger('werkzeug').info('GET %s HTTP/1.1', link)
        self.assertNotIn(token, str(logs.output))
        self.assertEqual(len(token), 43)
        self.assertTrue(self.plan.apply_link_hash)
        self.assertNotEqual(self.plan.apply_link_hash, token)
        self.assertNotIn(self.plan.apply_link_hash, str(page))
        self.assertNotIn('apply_link', self.owner.read_plan())
        self.assertNotIn('apply_link', self.next_owner.read_plan())
        self.assertNotIn('apply_link', self.staff.read_plan())
        with self.assertRaises(AccessError):
            self.plan.with_env(self.staff.env).read(['apply_link_hash'])
        self.assertFalse(self.plan._fields['apply_link_hash'].exportable)
        with self.assertRaises(AccessError):
            self.plan.with_env(self.owner.env).export_data(['apply_link_hash'])
        self.assertEqual(self.plan.apply_mode, 'team')
        self.assertIn('Waiting for Ari Lake', page['apply_notice'])
        self.assertFalse(self.plan.apply_password_mark)
        self.assertNotIn('token', self.card())
        self.assertFalse(self.submit_link(token, self.password))
        self.assertFalse(self.submit_link(token, repeat=token_urlsafe(28)))
        self.assertEqual(self.plan._password_mark(self.user), old)
        login = Mock()
        self.assertTrue(self.submit_link(token, login=login))
        self.assertEqual(login.call_args.args[0].id, self.user.id)
        self.assertEqual(self.plan.apply_mode, 'all')
        self.assertIn('confirmed by Ari Lake', self.owner.read_plan()['apply_notice'])
        self.assertNotEqual(self.plan.apply_password_mark, old)
        self.assertFalse(self.plan.apply_link_hash)
        before = self.sign_in_state(self.user)
        self.assertFalse(self.submit_link(token))
        self.assertEqual(self.sign_in_state(self.user), before)
        for name, field in [('mail.message', 'body'), ('mail.mail', 'body_html')]:
            self.assertFalse(self.env[name].sudo().search_count([(field, 'like', token)]))

    def test_confirmation_mail_delivery_is_private_and_after_commit(self):
        servers = type(self.env['ir.mail_server'])
        sender = 'sender@example.invalid'
        callbacks = []
        add = type(self.env.cr.postcommit).add

        def collect(queue, callback):
            if queue is self.env.cr.postcommit and getattr(callback, '__name__', '') == 'deliver':
                callbacks.append(callback)
                return callback
            return add(queue, callback)

        with patch.object(servers, '_find_mail_server', return_value=(None, sender)), \
                patch.object(type(self.env.cr.postcommit), 'add', collect), \
                patch.object(servers, 'send_email') as send:
            page = self.request_link()
            send.assert_not_called()
            self.assertEqual(len(callbacks), 1)
            callbacks[0]()
            send.assert_called_once()
        message = send.call_args.args[0]
        self.assertEqual(str(message['To']), self.user.email)
        self.assertFalse(message['Cc'] or message['Bcc'])
        self.assertIn(page['apply_link'], message.get_content())
        for model, field in [('mail.message', 'body'), ('mail.mail', 'body_html')]:
            self.assertFalse(self.env[model].sudo().search_count([(field, 'like', page['apply_link'])]))

    def test_confirmation_respects_site_password_policy(self):
        if not hasattr(self.user, '_check_password_policy'):
            self.skipTest('The additional password policy is optional.')
        token = self.request_link()['apply_link'].rsplit('/', 1)[-1]
        before = self.plan._password_mark(self.user)
        self.env['ir.config_parameter'].sudo().set_param('auth_password_policy.minlength', '48')
        self.assertFalse(self.submit_link(token, token_urlsafe(18)))
        self.assertEqual(self.plan._password_mark(self.user), before)
        self.assertEqual(self.plan.apply_mode, 'team')
        self.assertTrue(self.submit_link(token, token_urlsafe(48)))

    def test_confirmation_expiry_resend_cancel_live_and_wrong_contact(self):
        token = self.request_link()['apply_link'].rsplit('/', 1)[-1]
        self.assertEqual(self.plan.apply_link_deadline, self.plan.apply_mode_date + timedelta(hours=72))
        before = self.sign_in_state(self.user)
        for bad, uid in [(token, self.other.env.uid), (token_urlsafe(32), None), ('', None)]:
            self.assertFalse(self.submit_link(bad, uid=uid))
            self.assertEqual(self.sign_in_state(self.user), before)
        with patch.object(fields.Datetime, 'now', return_value=self.plan.apply_link_deadline):
            self.assertFalse(self.submit_link(token))
        self.assertEqual(self.sign_in_state(self.user), before)
        second = self.request_link()['apply_link'].rsplit('/', 1)[-1]
        self.assertFalse(self.submit_link(token))
        self.choose('team')
        self.assertFalse(self.submit_link(second))
        third = self.request_link()['apply_link'].rsplit('/', 1)[-1]
        self.env['ir.config_parameter'].sudo().set_param('pb_settings.live', '1')
        self.assertFalse(self.plan.apply_link_hash)
        self.assertFalse(self.submit_link(third))
        self.assertEqual(self.plan.apply_mode, 'team')

    def test_confirmation_bound_to_displayed_identity(self):
        for change in ({'login': 'different@example.invalid'}, {'email': 'different@example.invalid'}):
            with closing(self.env.cr.savepoint()):
                shown = self.owner.read_plan()['apply_target']
                token = self.request_link()['apply_link'].rsplit('/', 1)[-1]
                self.user.with_env(self.owner.env).sudo().write(change)
                before = self.sign_in_state(self.user)
                self.assertFalse(self.submit_link(token))
                with self.refused(UserError, 'main contact changed'):
                    self.owner.change_plan('apply_mode', key=shown, value='all')
                self.assertEqual(self.sign_in_state(self.user), before)

    def test_five_wrong_confirmations_and_failed_login_roll_back(self):
        token = self.request_link()['apply_link'].rsplit('/', 1)[-1]
        old = self.plan._password_mark(self.user)
        for attempt in range(5):
            self.assertFalse(self.submit_link(token, login=Mock(side_effect=AccessDenied())))
            self.assertEqual(self.plan._password_mark(self.user), old)
            self.assertEqual(self.plan.apply_mode, 'team')
            self.assertEqual(bool(self.plan.apply_link_hash), attempt < 4)
        self.assertFalse(self.submit_link(token))
        self.assertEqual(self.plan.apply_reset_reason, 'tries')

    def wrong_press(self, password, message, *, answer_id=None):
        before = self.snapshot()
        try:
            self.client._client_apply(self.answer.id if answer_id is None else answer_id,
                                      self.offer['revision'], self.codes, self.offer['token'], password=password)
        except UserError as exc:
            self.assertIn(message, str(exc))
        else:
            self.fail('A wrong password worked')
        after = self.snapshot()
        self.assertEqual(after[1:3], before[1:3])
        self.assertEqual(self.company.phone, before[-2][0]['phone'])
        self.assertFalse(self.answer._current_requirement())

    def test_staff_password_change_ends_permission_even_if_route_guards_are_missed(self):
        self.account_offer()
        target = self.user.with_env(self.desk.env).sudo()
        new = token_urlsafe(28)
        with patch.object(access, '_guard_sign_in'), patch.object(type(self.plan), '_account_changed'):
            target.write({'password': new})
        self.assert_password_revoked(self.desk.env.user)
        self.password = new
        with self.refused(UserError, 'Your password changed'):
            self.press_offer()

    def test_prepared_password_and_passwordless_session_cannot_apply(self):
        env = self.operator('biz_access.group_access_manager')
        params = self.env['ir.config_parameter'].sudo()
        params.set_param('pb_client_setup.client_apply', False)
        prepared = token_urlsafe(28)
        env['pb.access'].set_user_password(self.user.id, prepared, must_change=False)
        old = self.plan._password_mark(self.user)
        params.set_param('pb_client_setup.client_apply', '1')
        self.account_offer()
        self.assertNotEqual(old, self.plan.apply_password_mark)
        self.wrong_press(prepared, 'Check your password')
        self.wrong_press(None, 'Check your password', answer_id=0)
        self.wrong_press(token_urlsafe(32), 'Check your password')
        with self.assertRaises(AccessDenied):
            self.client.env.user._check_credentials(dict(type='oauth_token', token=token_urlsafe(32)),
                                                    {'interactive': True})
        self.press_offer()
        self.assertEqual(self.company.phone, '123456')

    def test_guard_failure_cannot_apply_or_expose_details(self):
        self.account_offer()
        with patch.object(type(self.plan), '_verify_apply_password', side_effect=RuntimeError('private detail')), \
                self.assertLogs('odoo.addons.pb_client_setup.models.client_apply', level='WARNING') as logs, \
                self.refused(AccessError, 'team needs to help'):
            self.press_offer()
        self.assertNotIn('private detail', str(logs.output))

    def test_password_required_each_time_and_failure_window(self):
        self.account_offer()
        with self.refused(UserError, 'Choose an answer'):
            self.client._client_apply(0, 0, [], password=self.password)
        self.wrong_press(None, 'Check your password')
        future = fields.Datetime.now() + timedelta(minutes=16)
        with patch.object(fields.Datetime, 'now', return_value=future):
            for index in range(5):
                message = ('Check your password' if index < 3 else
                           'One more incorrect' if index == 3 else 'Five incorrect')
                self.wrong_press(None, message)
                self.assertEqual(self.plan.apply_mode, 'all' if index < 4 else 'team')
        self.assertEqual(self.plan.apply_reset_reason, 'attempts')
        self.assertIn('Five incorrect', self.card()['status'])
        history = self.env['pb.settings.source'].sudo().search([
            ('company_id', '=', self.company.id), ('step_ref', '=', 'client_setup/apply_mode')], order='id desc', limit=1)
        self.assertIn('Five incorrect', history.sentence)
        with self.refused(UserError, 'Five incorrect'):
            self.press_offer()

    def test_interactive_rehash_preserves_only_a_matching_grant(self):
        self.account_offer()
        user = self.client.env.user
        old = self.plan.apply_password_mark
        context = user._crypt_context()
        replacement = context.hash(self.password)
        # The test harness returns a fresh checker on every call and
        # suppresses replacements. Bind the actual checker used by login.
        with patch.object(type(user), '_crypt_context', return_value=context), \
                patch.object(context, 'verify_and_update', return_value=(True, replacement)) as verify:
            user._check_credentials(dict(type='password', password=self.password), {'interactive': True})
            verify.assert_called_once()
        self.assertNotEqual(old, self.plan.apply_password_mark)
        self.assertTrue(self.plan._password_matches())
        self.assertEqual(self.plan.apply_mode, 'all')
        self.offer = self.card()
        self.press_offer()

    def test_manager_cannot_strip_or_restore_group_or_switch_account_type(self):
        env = self.operator('biz_access.group_access_manager')
        user = self.user.with_env(env).sudo()
        group = env.ref(access.CLIENT_GROUP).sudo()
        for action in (lambda: env['pb.access'].set_account_type(user.id, 'staff'),
                       lambda: env['res.groups'].sudo().create(dict(name='Example role', user_ids=[Command.link(user.id)])),
                       lambda: user.write({'group_ids': [Command.unlink(group.id)]}),
                       lambda: group.write({'user_ids': [Command.unlink(user.id)]})):
            before = self.sign_in_state(self.user)
            groups = set(user.group_ids.ids)
            with self.assertRaises(AccessError):
                action()
            self.assertEqual(set(user.group_ids.ids), groups)
            self.assertEqual(self.sign_in_state(self.user), before)
        self.user.with_env(self.owner.env).sudo().write({'group_ids': [Command.set(self.env.ref('base.group_portal').ids)]})
        self.assertFalse(user._has_group(access.CLIENT_GROUP))
        before = self.sign_in_state(self.user)
        for action in (lambda: user.write({'password': token_urlsafe(28)}),
                       lambda: group.write({'user_ids': [Command.link(user.id)]}),
                       lambda: user.write({'group_ids': [Command.link(group.id)]})):
            with self.assertRaises(AccessError):
                action()
            self.assertFalse(user._has_group(access.CLIENT_GROUP))
            self.assertEqual(self.sign_in_state(self.user), before)

    def test_newly_protected_group_write_rolls_back_and_token_marker_cannot_be_forged(self):
        env = self.operator('biz_access.group_access_manager')
        ordinary = self.fresh_user('base.group_portal').with_env(env).sudo()
        group = env.ref(access.CLIENT_GROUP).sudo()
        before = set(ordinary.group_ids.ids)
        for action in (lambda: group.write({'user_ids': [Command.link(ordinary.id)]}),
                       lambda: ordinary.write({'group_ids': [Command.link(group.id)]})):
            with self.assertRaises(AccessError):
                action()
            self.assertEqual(set(ordinary.group_ids.ids), before)
        before = self.sign_in_state(self.user)
        for user in (self.env.ref('base.public_user'), self.env.ref('base.user_root'), ordinary):
            target = self.user.with_user(user).sudo().with_context(_cs_token_signup=True, install_mode=True)
            with self.assertRaises(AccessError):
                target.write({'password': token_urlsafe(28)})
            self.assertEqual(self.sign_in_state(self.user), before)
            for field in ('oauth_uid', 'oauth_provider_id'):
                if field in target._fields:
                    with self.assertRaises(AccessError):
                        target.write({field: 1 if field.endswith('_id') else token_urlsafe(8)})
                    self.assertEqual(self.sign_in_state(self.user), before)

    def test_partner_parent_portal_public_and_unchanged_import(self):
        env = self.operator('base.group_partner_manager')
        portal = self.fresh_user('base.group_portal')
        partner = self.user.partner_id
        for actor, vals in [(env.user, dict(parent_id=portal.partner_id.id)), (env.user, dict(type='invoice')),
                            (portal, dict(email='other@example.invalid')),
                            (self.env.ref('base.public_user'), dict(email='other@example.invalid'))]:
            before = self.sign_in_state(self.user)
            parent, kind = partner.parent_id, partner.type
            with self.assertRaises(AccessError):
                partner.with_user(actor).sudo().write(vals)
            self.assertEqual((partner.parent_id, partner.type), (parent, kind))
            self.assertEqual(self.sign_in_state(self.user), before)
        self.choose('all')
        partner.with_env(env).write(dict(phone='123', email=partner.email))
        result = env['res.partner'].load(['.id', 'email', 'phone'], [[str(partner.id), partner.email, '456']])
        self.assertEqual(result['ids'], partner.ids, result)
        self.assertEqual(partner.phone, '456')
        self.assertTrue(self.plan._password_matches())

    def test_daily_employee_message_gets_no_link_even_as_root(self):
        if 'pb.new.hire.invite' not in self.env or 'pb_portal_user_id' not in self.env['hr.employee']._fields:
            self.skipTest('Welcome links are optional.')
        user = self.fresh_user()
        employee = self.owner.env['hr.employee'].sudo().create(dict(
            name='Example worker', company_id=self.company.id, pb_portal_user_id=user.id))
        service = self.env['pb.new.hire.invite'].with_user(self.env.ref('base.user_root')).sudo()
        before = self.sign_in_state(user)
        with self.assertLogs(access._logger, level='WARNING'):
            self.assertFalse(service.with_context(cron_id=1)._link(employee.with_env(service.env).with_context(cron_id=1)))
        self.assertEqual(self.sign_in_state(user), before)

    def test_non_password_provider_cannot_override_the_login_result(self):
        env = self.operator()
        users = env['res.users']
        before = self.sign_in_state(self.user)
        info = dict(auth_method='external', uid=self.user.id, mfa='skip')
        with patch.object(type(users), '_check_credentials', return_value=info), self.assertRaises(AccessDenied):
            users._login(dict(type='external', login=self.user.login), {'interactive': True})
        self.assertEqual(self.sign_in_state(self.user), before)

    def test_employee_links_sync_and_scheduled_link(self):
        env = self.operator('hr.group_hr_user')
        employee = self.env['hr.employee'].create(dict(name='Example worker', company_id=self.company.id))
        for name in ('work_contact_id', 'user_id', 'pb_portal_user_id'):
            if name not in employee._fields:
                continue
            value = self.user.partner_id.id if name == 'work_contact_id' else self.user.id
            before = self.sign_in_state(self.user)
            previous = employee[name]
            with self.assertRaises(AccessError):
                employee.with_env(env).write({name: value})
            self.assertEqual(employee[name], previous)
            self.assertEqual(self.sign_in_state(self.user), before)
        employee.with_env(self.owner.env).sudo().work_contact_id = self.user.partner_id
        for actor in (self.env.ref('base.public_user'), self.env.ref('base.user_root')):
            with self.assertLogs(access._logger, level='WARNING'):
                employee.with_user(actor).sudo().write(dict(work_email='sync@example.invalid', work_phone='456'))
            self.assertEqual(self.user.email, 'apply-main@example.invalid')
            self.assertEqual(employee.work_email, self.user.email)
        root = self.user.partner_id.with_user(self.env.ref('base.user_root')).sudo()
        before = self.sign_in_state(self.user)
        with self.assertRaises(AccessError):
            root._generate_signup_token()
        with self.assertLogs(access._logger, level='WARNING'):
            self.assertFalse(root.with_context(cron_id=1).signup_prepare())
            self.assertFalse(root.with_context(cron_id=1)._generate_signup_token())
        self.assertEqual(self.sign_in_state(self.user), before)

    def sign_in_state(self, user):
        return (user.read(['login', 'email', 'partner_id', 'active', 'write_date']),
                user.partner_id.read(['email', 'signup_type', 'write_date']),
                self.plan._password_mark(user), self.env['mail.mail'].sudo().search([]).ids,
                self.snapshot())

    @mute_logger('odoo.addons.mail.models.mail_render_mixin')
    def test_template_preview_cannot_mint_or_forge_the_invitation_exception(self):
        self.choose('all')
        env = self.operator()
        self.assertFalse(env.user._has_group('biz_access.group_access_manager'))
        before = self.sign_in_state(self.user)
        template = self.env.ref('auth_signup.portal_set_password_email')
        preview = env['mail.template.preview'].with_context(
            signup_force_type_in_url='reset', _cs_invitation=True).create({
                'mail_template_id': template.id, 'resource_ref': 'res.users,%s' % self.user.id})
        self.assertEqual(preview.resource_ref.id, self.user.id)
        partner = type(self.user.partner_id)
        with patch.object(partner, '_generate_signup_token', autospec=True,
                          side_effect=partner._generate_signup_token) as mint:
            self.assertNotIn('token=', str(preview.body_html or ''))
            self.assertTrue(preview.error_msg)
            self.assertTrue(any(c.args[0].env.uid == env.uid for c in mint.call_args_list))
        self.assertEqual(self.sign_in_state(self.user), before)
        self.assertEqual(self.plan.apply_mode, 'all')

    def test_employee_list_hides_only_contact_links(self):
        if 'pb_portal_signup_url' not in self.env['hr.employee']._fields:
            self.skipTest('Employee sign-in links are optional.')
        env = self.operator('hr.group_hr_user')
        ordinary = self.fresh_user('base.group_portal')
        employee, colleague = self.env['hr.employee'].create([
            dict(name=name, company_id=self.company.id) for name in ('First worker', 'Second worker')])
        employee.with_env(self.owner.env).sudo().write({'pb_portal_user_id': self.user.id})
        colleague.with_env(env).write({'pb_portal_user_id': ordinary.id})
        self.assertTrue(employee.with_env(self.owner.env).sudo().pb_portal_signup_url)
        before = self.sign_in_state(self.user)
        rows = (employee | colleague).with_env(env).read(['pb_portal_signup_url'])
        self.assertFalse(rows[0]['pb_portal_signup_url'])
        self.assertIn('token=', rows[1]['pb_portal_signup_url'])
        self.assertEqual(self.sign_in_state(self.user), before)

    def test_agency_invite_cannot_send_contact_link(self):
        if 'pb.hiring' not in self.env or 'pb.vendor' not in self.env:
            self.skipTest('Agency invitations are optional.')
        env = self.operator('pb_vendor_access.group_vendor_manager')
        agency = self.env['pb.vendor'].create(dict(
            name='Example agency', vendor_type='recruitment', company_id=self.company.id,
            contact_email=self.user.email, contact_name='Ari', responsible_user_id=env.uid))
        before = self.sign_in_state(self.user)
        linked = agency.portal_user_ids.ids
        with self.assertRaises(AccessError) as caught:
            env['pb.hiring'].act('p7_agency_invite', dict(vendor_id=agency.id, email=self.user.email))
        self.assertIn('Only a Payobook administrator can send', str(caught.exception))
        self.assertEqual(agency.portal_user_ids.ids, linked)
        self.assertEqual(self.sign_in_state(self.user), before)

    def test_new_hire_copy_link_refuses_before_first_login(self):
        if 'pb.new.hire.invite' not in self.env:
            self.skipTest('Welcome links are optional.')
        env = self.operator('hr.group_hr_manager')
        account = self.fresh_user()
        self.contact.with_env(self.owner.env).sudo().user_id = account
        self.assertFalse(account.login_date)
        employee = self.env['hr.employee'].create(dict(name='New worker', company_id=self.company.id))
        field = 'pb_portal_user_id' if 'pb_portal_user_id' in employee._fields else 'user_id'
        employee.with_env(self.owner.env).sudo().write({field: account.id})
        self.assertEqual(env['pb.new.hire.invite']._user(employee), account)
        before = self.sign_in_state(account)
        with self.assertRaises(AccessError) as caught:
            env['pb.new.hire.invite'].copy_link(employee.id)
        self.assertIn('Only a Payobook administrator can send', str(caught.exception))
        self.assertFalse(employee.nh_copied_at)
        self.assertEqual(self.sign_in_state(account), before)

    def test_portal_invite_again_refuses_after_portal_grant(self):
        if 'portal.wizard' not in self.env:
            self.skipTest('Portal invitations are optional.')
        env = self.operator('base.group_partner_manager')
        self.user.with_env(self.owner.env).sudo().write({'group_ids': [Command.link(self.env.ref('base.group_portal').id)]})
        wizard = env['portal.wizard'].with_context(active_ids=self.user.partner_id.ids).create({})
        line = wizard.user_ids.filtered(lambda row: row.partner_id == self.user.partner_id)
        self.assertTrue(line.is_portal)
        before = self.sign_in_state(self.user)
        with self.assertRaises(AccessError) as caught:
            line.action_invite_again()
        self.assertIn('Only a Payobook administrator can send', str(caught.exception))
        self.assertEqual(self.sign_in_state(self.user), before)

    def test_link_guard_in_every_mode_and_archived_accounts(self):
        env = self.operator()
        partner = self.user.partner_id.with_env(env).sudo()
        for mode in ('team', 'everyday', 'all'):
            self.choose(mode)
            for archived in (False, True):
                with self.subTest(mode=mode, archived=archived), closing(self.env.cr.savepoint()):
                    if archived:
                        self.user.with_env(self.owner.env).sudo().active = False
                    before = self.sign_in_state(self.user)
                    with self.refused(AccessError, 'Only a Payobook administrator can send'):
                        partner.with_context(_cs_invitation='yes')._generate_signup_token(expiration=1)
                    self.assertEqual(self.sign_in_state(self.user), before)

    def test_contact_and_administrator_can_still_request_links(self):
        for env in (self.client.env, self.owner.env):
            partner = self.user.partner_id.with_env(env).sudo()
            partner.signup_prepare(signup_type='reset')
            self.assertTrue(partner._generate_signup_token())

    def test_manager_can_invite_a_new_contact_only(self):
        env = self.operator('pb_client_setup.group_cs_manager')
        self.staff.change_plan('contact', 'New contact', 'invite@example.invalid')
        contact = self.plan.contact_ids.filtered(lambda c: c.email == 'invite@example.invalid')
        self.assertIn('token=', contact.with_env(env).sudo()._make_sign_in('/client-setup'))
        self.assertTrue(contact.user_id._has_group('pb_client_setup.group_cs_client'))
        with self.refused(AccessError, 'Only a Payobook administrator can change'):
            contact.with_env(env).sudo().write({'email': 'replacement@example.invalid'})
        self.assertEqual(contact.email, 'invite@example.invalid')

    def test_partner_manager_and_hr_cannot_prepare_or_change_an_account(self):
        env = self.operator('base.group_partner_manager', 'hr.group_hr_user')
        employee = self.env['hr.employee'].create(dict(name='Example worker', company_id=self.company.id))
        employee.with_env(self.owner.env).sudo().work_contact_id = self.user.partner_id
        self.assertEqual(employee.work_email, self.user.email)
        for mode in ('team', 'everyday', 'all'):
            self.choose(mode)
            before = self.sign_in_state(self.user)
            for target, values in [
                    (self.user.partner_id.with_env(env), {'email': 'replacement@example.invalid'}),
                    (employee.with_env(env), {'work_email': 'replacement@example.invalid'}),
                    (self.user.with_env(env).sudo(), {'login': 'replacement@example.invalid'}),
                    (self.user.with_env(env).sudo(), {'active': False}),
                    (self.user.with_env(env).sudo(), {'partner_id': employee.address_id.id}),
                    (self.user.with_env(env).sudo(), {'password': token_urlsafe(28)})]:
                with self.subTest(mode=mode, field=list(values)), self.assertRaises(AccessError) as caught:
                    target.write(values)
                self.assertIn('Only a Payobook administrator can change', str(caught.exception))
                self.assertEqual(self.sign_in_state(self.user), before)
                self.assertEqual(self.plan.apply_mode, mode)
                self.assertEqual(employee.work_email, self.user.email)

    def test_desk_refuses_password_login_invitation_and_batch(self):
        self.account_offer()

        def account():
            return (self.user.read(['login', 'email', 'partner_id', 'active', 'write_date']),
                    self.user.partner_id.read(['email', 'signup_type', 'write_date']),
                    self.env['mail.mail'].sudo().search([]).ids, self.snapshot())

        before = account()
        with patch.object(type(self.user), 'action_reset_password') as invite, \
                patch.object(type(self.user), '_change_password') as change:
            for action in (lambda: self.desk.set_user_password(self.user.id, token_urlsafe(28), must_change=False),
                           lambda: self.desk.change_sign_in(self.user.id, 'desk@example.invalid'),
                           lambda: self.desk.send_invitation(self.user.id)):
                with self.refused(UserError, 'Only an administrator'):
                    action()
                self.assertEqual(account(), before)
            result = self.desk.reissue_sign_in_slips(user_ids=self.user.ids)
            self.assertFalse(result['created'])
            self.assertIn('Only an administrator', result['skipped'][0]['why'])
            self.assertEqual(account(), before)
            invite.assert_not_called()
            change.assert_not_called()
        self.assertEqual(self.card(), self.offer)

    def assert_switched_off(self):
        self.assertEqual(self.plan.apply_mode, 'team')
        self.assertFalse(self.plan.apply_account_id or self.plan.apply_identity or self.plan.apply_contact_id
                         or self.plan.apply_mode_user_id or self.plan.apply_mode_date or self.plan.apply_password_mark)
        self.assertEqual(self.owner.read_plan()['apply_notice'],
                         "Client applying was switched off because the main contact's sign-in was changed by "
                         + self.staff.env.user.name + ". Choose it again.")
        events = self.env['pb.settings.source'].sudo().search([
            ('company_id', '=', self.company.id), ('step_ref', '=', 'client_setup/apply_mode')], order='id')
        self.assertEqual(len(events), 2)
        self.assertEqual(events[-1].author_id.id, self.desk.env.uid)
        self.assertNotIn('token', self.card())
        with self.refused(UserError, 'The Payobook team will check'):
            self.press_offer()
        self.assertFalse(self.answer._current_requirement())
        self.assertNotEqual(self.company.phone, '123456')

    def test_account_writes_trip_even_if_desk_check_is_bypassed(self):
        self.account_offer()
        partner = self.env['res.partner'].create(dict(name='Example person', email=self.user.email))
        target = self.user.with_env(self.desk.env).sudo()
        old, new = self.password, token_urlsafe(28)
        actions = [(new, lambda: self.desk.set_user_password(target.id, new, must_change=False)),
                   (old, lambda: self.desk.change_sign_in(target.id, 'desk@example.invalid')),
                   (old, lambda: target.write({'partner_id': partner.id})),
                   (old, lambda: target.write({'active': False})),
                   (new, lambda: target.write({'password': new}))]
        with patch.object(type(self.desk), '_password_refusal', return_value=''), \
                patch.object(access, '_guard_sign_in'):
            for password, action in actions:
                with self.subTest(action=action), closing(self.env.cr.savepoint()):
                    action()
                    self.password = password
                    self.assert_switched_off()

    def reset_by_email(self):
        public = self.env['res.users'].with_user(self.env.ref('base.public_user')).sudo()
        partner = self.user.partner_id.with_env(self.owner.env).sudo()
        partner.signup_prepare(signup_type='reset')
        token = partner._generate_signup_token(expiration=1)
        self.password = token_urlsafe(28)
        public.signup({'login': self.user.login, 'password': self.password}, token)

    def test_partner_email_then_public_password_reset_cannot_restore_permission(self):
        self.account_offer('everyday')
        with patch.object(access, '_guard_sign_in'):
            self.user.partner_id.with_env(self.desk.env).sudo().write({'email': 'desk@example.invalid'})
        self.assert_switched_off()
        self.reset_by_email()
        self.assert_switched_off()

    def assert_password_revoked(self, author):
        self.assertEqual((self.plan.apply_mode, self.plan.apply_reset_reason), ('team', 'password'))
        self.assertFalse(self.plan.apply_password_mark or self.plan.apply_account_id or self.plan.apply_contact_id)
        reason = "The contact's password changed after this was switched on."
        self.assertEqual(self.owner.read_plan()['apply_notice'], reason)
        history = self.env['pb.settings.source'].sudo().search([
            ('company_id', '=', self.company.id), ('step_ref', '=', 'client_setup/apply_mode')], order='id')
        self.assertEqual(len(history), 2)
        self.assertEqual(history[-1].author_id, author)
        self.assertIn(reason, history[-1].sentence)
        message = 'Your password changed. For your safety, the Payobook team must switch this on again.'
        card = self.card()
        self.assertNotIn('token', card)
        self.assertEqual(card['status'], message)
        with self.refused(UserError, 'Your password changed'):
            self.press_offer()
        self.assertFalse(self.answer._current_requirement())
        self.assertNotEqual(self.company.phone, '123456')

    def test_public_link_reset_ends_permission(self):
        self.account_offer()
        self.reset_by_email()
        self.assert_password_revoked(self.env.ref('base.public_user'))

    def test_admin_password_change_ends_permission(self):
        self.account_offer()
        self.owner.env['pb.access'].set_user_password(self.user.id, token_urlsafe(28), must_change=False)
        self.assert_password_revoked(self.grantor)

    def test_contact_without_old_password_cannot_refresh_the_mark(self):
        self.account_offer()
        self.user.with_env(self.client.env).sudo().with_context(_cs_own_password=True)._change_password(token_urlsafe(28))
        self.assert_password_revoked(self.user)

    def test_old_password_without_a_signed_in_session_cannot_restamp(self):
        self.account_offer()
        with patch.object(access, 'request', None):
            self.client.env['res.users'].change_password(self.password, token_urlsafe(28))
        self.assert_password_revoked(self.user)

    def contact_session(self):
        return patch.object(access, 'request', SimpleNamespace(
            session=SimpleNamespace(uid=self.user.id), env=self.client.env))

    def test_signed_in_change_requires_old_password_and_invalidates_old_cards(self):
        self.account_offer()
        mark = self.plan.apply_password_mark
        users = self.client.env['res.users']
        with self.contact_session():
            with self.assertRaises(AccessDenied):
                users.change_password(token_urlsafe(28), token_urlsafe(28))
            self.assertEqual(self.plan.apply_password_mark, mark)
            previous, self.password = self.password, token_urlsafe(28)
            self.assertTrue(users.change_password(previous, self.password))
        self.assertTrue(self.plan._password_matches())
        self.assertNotEqual(mark, self.plan.apply_password_mark)
        self.assertEqual(self.plan.apply_mode, 'all')
        with self.refused(UserError, 'changed while'):
            self.press_offer()
        self.offer = self.card()
        self.press_offer()
        self.assertEqual(self.company.phone, '123456')

    def test_password_check_independent_of_write_hook(self):
        self.account_offer()
        for first in ('card', 'press', 'own_change'):
            with self.subTest(first=first), closing(self.env.cr.savepoint()):
                new = token_urlsafe(28)
                with patch.object(type(self.plan), '_password_changed'):
                    self.user.with_env(self.owner.env).sudo().password = new
                self.assertFalse(self.plan._password_matches())
                before = self.snapshot()[1:3]
                if first == 'card':
                    self.assertIn('Your password changed', self.card()['status'])
                elif first == 'press':
                    try:
                        self.press_offer()
                    except UserError as error:
                        self.assertIn('Your password changed', str(error))
                    else:
                        self.fail('An earlier card still worked')
                else:
                    with self.contact_session():
                        self.client.env['res.users'].change_password(new, token_urlsafe(28))
                self.assertEqual(self.snapshot()[1:3], before)
                self.assert_password_revoked(self.user)

    def test_mark_excluded_from_pages_exports_copy_and_import(self):
        self.account_offer()
        mark = self.plan.apply_password_mark
        self.assertTrue(mark)
        for page in (self.owner.read_plan(), self.offer, self.plan._welcome(self.contact)):
            self.assertNotIn(mark, str(page))
            self.assertNotIn('apply_password_mark', str(page))
        self.assertNotIn('apply_password_mark', self.plan.copy_data()[0])
        self.assertFalse(self.plan.with_env(self.owner.env).read(['apply_password_mark'])[0]['apply_password_mark'])
        self.assertFalse(self.plan._fields['apply_password_mark'].exportable)
        with self.assertRaises(AccessError):
            self.plan.with_env(self.owner.env).export_data(['apply_password_mark'])
        with self.assertRaises(AccessError):
            self.plan.with_env(self.staff.env).read(['apply_password_mark'])
        result = self.plan.with_env(self.owner.env).load(['.id', 'apply_password_mark'], [[str(self.plan.id), 'forged']])
        self.assertTrue(result['messages'])
        self.assertEqual(self.plan.apply_password_mark, mark)
        self.assertEqual(self.card(), self.offer)

    def test_requires_password_and_first_sign_in(self):
        account = self.fresh_user()
        self.contact.with_env(self.owner.env).sudo().user_id = account
        self.assertFalse(self.plan._password_mark(account))
        with closing(self.env.cr.savepoint()):
            account.with_user(account)._update_last_login()
            account.invalidate_recordset(['login_date', 'log_ids'])
            self.assertTrue(account.login_date)
            with self.refused(UserError, 'Ask Ari Lake to sign in once first'):
                self.choose('all')
        account.password = token_urlsafe(28)
        self.assertFalse(account.login_date)
        with self.refused(UserError, 'Ask Ari Lake to sign in once first'):
            self.choose('all')
        account.with_user(account)._update_last_login()
        account.invalidate_recordset(['login_date', 'log_ids'])
        self.choose('everyday')
        self.assertTrue(self.plan._password_matches())

    def test_stale_or_missing_contact_details_cannot_enable(self):
        shown = self.owner.read_plan()['apply_target']
        self.assertEqual(shown, [self.contact.id, self.user.email, self.user.id, self.user.login, self.user.partner_id.id])
        with self.refused(UserError, 'The main contact changed'):
            self.owner.change_plan('apply_mode', value='all')
        self.user.partner_id.with_env(self.owner.env).sudo().email = 'updated@example.invalid'
        with self.refused(UserError, 'The main contact changed'):
            self.owner.change_plan('apply_mode', key=shown, value='all')
        self.user.partner_id.with_env(self.owner.env).sudo().email = shown[1]
        self.plan.main_contact_id = self.plan.contact_ids - self.contact
        self.plan.main_contact_id.user_id.partner_id.with_env(self.owner.env).sudo().email = shown[1]
        with self.refused(UserError, 'The main contact changed'):
            self.owner.change_plan('apply_mode', key=shown, value='all')
        self.assertEqual(self.plan.apply_mode, 'team')

    def test_going_live_then_back_does_not_restore_permission(self):
        self.account_offer()
        parameters = self.owner.env['ir.config_parameter'].sudo()
        parameters.set_param('pb_settings.live.pay', 'yes')
        self.assertEqual(self.plan.apply_mode, 'all')
        parameters.set_param('pb_settings.live', 'yes')
        self.assertEqual(self.plan.apply_mode, 'team')
        self.assertFalse(self.plan.apply_password_mark or self.plan.apply_mode_user_id)
        parameters.set_param('pb_settings.live', False)
        self.assertEqual(self.plan.apply_reset_reason, 'live')
        event = self.env['pb.settings.source'].sudo().search([
            ('company_id', '=', self.company.id), ('step_ref', '=', 'client_setup/apply_mode')], order='id desc', limit=1)
        self.assertIn('site went live', event.sentence)
        self.assertEqual(event.author_id, self.grantor)
        with self.refused(UserError, 'The Payobook team will check'):
            self.press_offer()

    def test_existing_live_flag_is_covered_on_update(self):
        param = self.owner.env['ir.config_parameter'].sudo().create({'key': 'pb_settings.live.example', 'value': 'yes'})
        self.account_offer('everyday')
        param.write({'key': 'pb_settings.live'})
        self.assertEqual(self.plan.apply_mode, 'team')
        self.assertFalse(self.plan.apply_password_mark)
        self.assertEqual(self.plan.apply_reset_reason, 'live')

    def test_identity_pauses_even_if_both_earlier_checks_are_bypassed(self):
        self.account_offer()
        self.assertEqual(self.plan.apply_account_id, self.user)
        self.assertEqual(self.plan.apply_identity, dict(
            login=self.user.login, partner=self.user.partner_id.id, email=self.user.email))
        alternate = (self.plan.contact_ids - self.contact).user_id
        other_password = token_urlsafe(28)
        alternate.with_env(self.owner.env).sudo().password = other_password
        partner = self.env['res.partner'].create(dict(name='Other person', email=self.user.email))
        with patch.object(type(self.desk), '_password_refusal', return_value=''), \
                patch.object(access, '_guard_sign_in'), patch.object(type(self.plan), '_account_changed'):
            original = self.password
            for change in ('login', 'email', 'partner', 'user'):
                with self.subTest(change=change), closing(self.env.cr.savepoint()):
                    actor = self.client
                    self.password = original
                    if change == 'login':
                        self.desk.change_sign_in(self.user.id, 'another@example.invalid', also_email=False)
                    elif change == 'email':
                        self.user.partner_id.with_env(self.owner.env).sudo().email = 'another@example.invalid'
                    elif change == 'partner':
                        self.user.partner_id = partner
                    else:
                        other = self.plan.contact_ids - self.contact
                        account = other.user_id
                        other.with_env(self.owner.env).sudo().user_id = False
                        # Release the unique link before assigning the lower-id row.
                        other.flush_recordset(['user_id'])
                        self.contact.with_env(self.owner.env).sudo().user_id = account
                        actor = self.other
                        self.password = other_password
                    self.assertEqual(self.plan.apply_mode, 'all')
                    self.assertIn('sign-in changed', self.owner.read_plan()['apply_notice'])
                    plan, person = actor._answer_actor()
                    card = plan._application_card(self.answer, person)
                    self.assertTrue(card['help_needed'])
                    self.assertNotIn('token', card)
                    # The only permitted write here is the persistent pause.
                    before = self.snapshot()[1:]
                    try:
                        self.press_offer(actor)
                    except UserError as error:
                        self.assertEqual(str(error), 'The Payobook team needs to help with this one.')
                    else:
                        self.fail('A different sign-in used the permission')
                    self.assertEqual(self.snapshot()[1:], before)
                    self.assertEqual(self.plan.apply_reset_reason, 'identity')
                    if change == 'login':
                        self.user.with_env(self.owner.env).sudo().login = self.contact.email
                        with self.refused(UserError, 'team needs to help'):
                            self.press_offer()
                        self.choose('all')
                        self.assertIn('token', self.card())

    def test_admin_sees_the_actual_address_before_and_after_choosing(self):
        self.user.partner_id.with_env(self.owner.env).sudo().email = 'actual@example.invalid'
        for page in (self.owner.read_plan(), self.choose('all')):
            self.assertEqual(page['apply_contact'], 'Main contact: Ari Lake, actual@example.invalid')
            person = next(p for p in page['people'] if p['id'] == self.contact.id)
            self.assertEqual(person['email'], 'actual@example.invalid')
        self.assertIn('Main contact: Ari Lake, actual@example.invalid.', page['apply_notice'])
        self.assertEqual(page['apply_warning'], 'Anyone who can sign in as Ari Lake will be able to change '
                         'these settings. Switch it on only for a contact you trust, after checking this is their address: actual@example.invalid.')
        self.user.partner_id.with_env(self.owner.env).sudo().email = 'new@example.invalid'
        self.assertIn('paused', self.owner.read_plan()['apply_notice'])
        page = self.choose('all')
        self.assertIn('Main contact: Ari Lake, new@example.invalid.', page['apply_notice'])
        self.assertEqual(self.plan.apply_identity['email'], 'new@example.invalid')
        self.user.partner_id.with_env(self.owner.env).sudo().email = 'new@EXAMPLE.INVALID'
        self.assertTrue(self.plan._identity_matches())
        self.contact.with_env(self.owner.env).sudo().user_id = False
        with self.refused(UserError, 'invite them'):
            self.choose('all')

    def test_modes_admin_only_and_history(self):
        self.assertEqual(self.admin.read_plan()['apply_mode'], 'team')
        for actor in (self.client, self.staff):
            with self.refused(AccessError, 'Only an administrator'):
                actor.change_plan('apply_mode', value='all')
        with self.refused(UserError, 'Choose who'):
            self.choose('other')
        for value in ('everyday', 'all'):
            self.assertEqual(self.choose(value)['apply_mode'], value)
        history = self.env['pb.settings.source'].sudo().search([
            ('company_id', '=', self.company.id), ('step_ref', '=', 'client_setup/apply_mode')], order='id')
        self.assertEqual(len(history), 2)
        self.assertEqual(history.author_id, self.user)
        self.assertIn(self.grantor.name, history[0].sentence)
        self.assertTrue(all(history.mapped('create_date')))
        self.assertIn('Our team checks everything', history[0].sentence)
        self.assertIn('Client applies everyday settings', history[0].sentence)
        self.assertIn('Client applies everything', history[1].sentence)
        self.env['ir.config_parameter'].sudo().set_param('pb_settings.live', 'yes')
        with self.refused(UserError, 'Make changes to live settings'):
            self.choose('team')
        self.assertEqual(self.plan.apply_mode, 'team')
        with self.refused(AccessError, 'Only an administrator'):
            self.plan.write({'apply_mode': 'team'})

    def test_direct_writes_and_forged_defaults(self):
        company = self.env['res.company'].create({'name': 'Plan test office'})
        plan = self.admin.with_company(company).with_context(
            default_apply_mode='all', default_apply_mode_user_id=self.user.id,
            default_apply_mode_date='2025-01-01 00:00:00', default_apply_contact_id=self.contact.id,
            default_apply_reset_reason='contact', default_apply_reset_name='Example',
            default_apply_account_id=self.user.id, default_apply_password_mark='forged',
            default_apply_identity={'login': self.user.login})._admin_plan()
        self.assertFalse(plan.apply_account_id or plan.apply_identity or plan.apply_reset_name or plan.apply_password_mark)
        self.assertEqual(plan.apply_mode, 'team')
        self.assertFalse(plan.apply_mode_user_id or plan.apply_mode_date or plan.apply_contact_id or plan.apply_reset_reason)
        for field, forged in [('apply_contact_id', self.contact.id), ('apply_reset_reason', 'contact'),
                              ('apply_account_id', self.user.id), ('apply_identity', {'partner': 1}),
                              ('apply_reset_name', 'Example'), ('apply_password_mark', 'forged')]:
            with self.refused(AccessError, 'Only an administrator'):
                self.admin.create({'company_id': company.id, field: forged})
        for actor in (self.admin, self.client, self.staff):
            for vals in [dict(apply_mode='all'), dict(apply_mode_user_id=self.user.id), dict(apply_mode_date=False),
                         dict(apply_contact_id=self.contact.id), dict(apply_reset_reason='mode'),
                         dict(apply_account_id=False), dict(apply_identity={}), dict(apply_reset_name=False),
                         dict(apply_password_mark='forged')]:
                with self.refused(AccessError, 'Only an administrator'):
                    self.plan.with_env(actor.env).write(vals)
        with self.refused(AccessError, 'Only an administrator'):
            self.client.change_plan('apply_mode', value='everyday')
        with self.refused(TypeError, 'apply_mode_user_id'):
            self.owner.change_plan('apply_mode', key=self.plan._apply_target(), value='everyday', apply_mode_user_id=self.user.id)

    def test_same_choice_transfers_permission_and_team_clears(self):
        page = self.choose('everyday')
        self.assertIn('Switched on by ' + self.grantor.name, page['apply_notice'])
        self.assertEqual(self.plan.apply_mode_user_id, self.grantor)
        self.assertTrue(self.plan.apply_mode_date)
        self.assertEqual(self.plan.apply_contact_id, self.contact)
        page = self.choose('everyday', self.next_owner)
        self.assertIn(self.replacement.name, page['apply_notice'])
        self.assertEqual(self.plan.apply_mode_user_id, self.replacement)
        self.assertEqual(self.env['pb.settings.source'].sudo().search_count([
            ('company_id', '=', self.company.id), ('step_ref', '=', 'client_setup/apply_mode')]), 2)
        page = self.choose('team', self.next_owner)
        self.assertFalse(self.plan.apply_mode_user_id or self.plan.apply_mode_date or self.plan.apply_contact_id
                         or self.plan.apply_account_id or self.plan.apply_identity or page['apply_notice'])

    def test_paused_until_another_administrator_takes_over(self):
        self.prepare()
        original = self.password
        for change in [dict(active=False), dict(group_ids=[Command.set(self.env.ref('base.group_user').ids)]),
                       dict(company_id=self.env.company.id, company_ids=[Command.set(self.env.company.ids)])]:
            with self.subTest(change=change), closing(self.env.cr.savepoint()):
                self.password = original
                self.grantor.write(change)
                self.assertIn('Client applying is paused', self.next_owner.read_plan()['apply_notice'])
                self.assertTrue(self.card()['help_needed'])
                with self.refused(UserError, 'The Payobook team needs to help'):
                    self.apply()
                self.assertFalse(self.answer._current_requirement() or self.leave.get_kind(self.kind)['document'])
                self.choose('everyday', self.next_owner)
                self.apply()
                self.assertEqual(self.answer._current_requirement().permission_user_id, self.replacement)

    def test_all_visible_packs_in_each_mode(self):
        everyday = set('''
            agency_wait certificate_reminders company_details country_courses course_feedback course_limit
            course_reminders job_levels joiner_note joining_list joining_papers learning_guide
            leave_allowance leave_document leave_kinds leave_limits leave_past_dates leave_service_steps
            leave_starters leave_unit repeating_roster schedule_budget shift_cover
            trip_cost_types week_people work_weeks workforce_menu
        '''.split())
        team = set('''clock_handling hours_for_pay interview_rules other_name_account pay_change_alert
                      sheet_details site_brand'''.split())
        questions = self.admin.env['pb.cs.question'].search([
            ('hidden_from_client', '=', False), ('retired_into', '=', False)])
        for mode in ('team', 'everyday', 'all'):
            self.choose(mode)
            seen = set()
            count = 0
            for q in questions:
                pack = q._pack()
                if not pack:
                    self.assertFalse(self.plan._allows_application(q, pack))
                    continue
                count += 1
                seen.add(pack.name)
                self.assertIn('sensitivity', type(pack).__dict__, q.bank_key)
                allowed = mode == 'everyday' and pack.name in everyday or mode == 'all' and pack.name not in team
                allowed = allowed and not pack.private_current
                self.assertEqual(self.plan._allows_application(q, pack), allowed and not pack.shared, (mode, q.bank_key))
                with patch.object(pack, 'shared', False):
                    self.assertEqual(self.plan._allows_application(q, pack), allowed, (mode, q.bank_key))
            self.assertTrue((everyday | team) <= seen)
            self.assertEqual((len(seen), count), (71, 130))
        self.assertEqual(Pack.sensitivity, 'team')

    def test_cannot_enable_without_a_main_contact(self):
        self.plan.main_contact_id = False
        with self.refused(UserError, 'Add the main contact first'):
            self.choose('all')
        self.assertEqual(self.plan.apply_mode, 'team')
        self.assertFalse(self.plan.apply_contact_id or self.plan.apply_mode_user_id or self.plan.apply_mode_date)

    def test_manager_cannot_transfer_or_restore_the_grant(self):
        self.prepare()
        self.env['res.users'].browse(self.staff.env.uid).write(dict(
            group_ids=[Command.link(self.env.ref('pb_client_setup.group_cs_manager').id)]))
        for action, reason in [('main', 'main contact changed'), ('mode', 'who answers changed')]:
            self.choose('all')
            old = self.card()
            if action == 'main':
                replacement = self.plan.contact_ids - self.contact
                self.staff.change_plan('main', replacement.id)
                with self.refused(AccessError, 'Only the main contact'):
                    self.client._client_apply(self.answer.id, 1, [], old['token'], password=self.password)
                actor = self.other
            else:
                self.staff.change_plan('mode', value='analyst')
                self.staff.change_plan('mode', value='client')
                actor = self.client
            self.assertEqual(self.plan.apply_mode, 'team')
            self.assertFalse(self.plan.apply_contact_id or self.plan.apply_mode_date or self.plan.apply_mode_user_id)
            self.assertIn(reason, self.owner.read_plan()['apply_notice'])
            with self.refused(UserError, 'The Payobook team will check'):
                actor._client_apply(self.answer.id, 1, [], old['token'],
                                    password=self.other_password if actor is self.other else self.password)
            with self.refused(AccessError, 'Only an administrator'):
                self.staff.change_plan('apply_mode', value='all')
            self.staff.change_plan('main', self.contact.id)
            self.assertEqual(self.plan.apply_mode, 'team')
            with self.refused(UserError, 'The Payobook team will check'):
                self.client._client_apply(self.answer.id, 1, [], old['token'], password=self.password)

    def test_direct_changes_also_revoke_and_old_cards_do_not_transfer(self):
        self.prepare()
        old = self.card()
        self.plan.write(dict(mode='client', main_contact_id=self.contact.id))
        self.assertEqual(self.plan.apply_contact_id, self.contact)
        self.plan.main_contact_id = self.plan.contact_ids - self.contact
        self.assertFalse(self.plan.apply_contact_id or self.plan.apply_mode_user_id or self.plan.apply_mode_date)
        self.choose('everyday')
        with self.refused(UserError, 'changed while'):
            self.other._client_apply(self.answer.id, 1, [], old['token'], password=self.password)
        self.plan.mode = 'analyst'
        self.assertEqual(self.plan.apply_mode, 'team')
        self.assertFalse(self.plan.apply_contact_id or self.plan.apply_mode_user_id or self.plan.apply_mode_date)
        with self.refused(UserError, 'Your analyst'):
            self.other._client_apply(self.answer.id, 1, [], old['token'], password=self.password)

    def test_real_shared_setting_stays_with_team(self):
        self.prepare()
        self.choose('all')
        q = self.admin.env.ref('pb_client_setup.q_wf_20')
        pack = q._pack()
        if pack.model not in self.env:
            self.skipTest('Workforce is optional.')
        before = pack.current(self.company)
        value = dict(on=not (before or {}).get('on'))
        row = self.client._save_answer(q.id, 0, 'confirm', value)
        plan, person = self.client._answer_actor()
        self.assertTrue(plan._application_card(row, person)['team'])
        with self.refused(UserError, 'The Payobook team will check'):
            self.client._client_apply(row.id, row.revision, ['shared'], 'forged', password=self.password)
        self.assertEqual(pack.current(self.company), before)

    def test_only_main_contact_before_answer_lookup(self):
        for actor in (self.other, self.staff, self.admin):
            with self.refused(AccessError, 'Only the main contact'):
                actor._client_apply(0, 0, [], password=self.password)
        with self.refused(AccessError, 'Only a platform administrator'):
            self.staff.change_review('', 'apply', self.answer.id)

    def test_foreign_or_omitted_answer_before_mode(self):
        foreign = self.env['pb.cs.plan']._admin_plan()
        question = self.q.copy({'bank_key': False})
        row = self.env['pb.cs.answer'].create(dict(plan_id=foreign.id, question_id=question.id))
        self.plan.omitted_ids = [Command.link(self.q.id)]
        for key in (row.id, self.answer.id, False):
            with self.refused(UserError, 'Choose an answer on your plan'):
                self.client._client_apply(key, 1, [], password=self.password)

    def test_live_before_analyst(self):
        self.plan.mode = 'analyst'
        self.env['ir.config_parameter'].sudo().set_param('pb_settings.live', 'yes')
        with self.refused(UserError, 'Your site is live'):
            self.apply()

    def test_analyst_before_permission(self):
        self.plan.mode = 'analyst'
        with self.refused(UserError, 'Your analyst is filling'):
            self.apply()

    def test_team_and_plain_before_confirmation(self):
        self.answer.state = 'open'
        with self.refused(UserError, 'The Payobook team will check'):
            self.apply()
        self.choose('all')
        for key in ('ws_19', 'co_05', 'pe_02'):
            self.answer.question_id = self.env.ref('pb_client_setup.q_' + key)
            with self.refused(UserError, 'The Payobook team will check'):
                self.apply()

    def test_shared_override_and_service_rights(self):
        self.prepare()
        self.assertNotEqual(self.company, self.env.company)
        with patch.object(type(self.pack), 'shared', True):
            with self.refused(UserError, 'The Payobook team will check'):
                self.apply()
        with patch.object(type(self.pack), 'own_rights', True):
            self.assertIn('ticks', self.card())

    def test_hiring_rights_still_required_for_an_administrator(self):
        self.prepare()
        q = self.admin.env.ref('pb_client_setup.q_hi_13')
        if not q._pack().available():
            self.skipTest('Hiring is optional.')
        self.choose('all')
        row = self.client._save_answer(q.id, 0, 'confirm', dict(people=[self.staff.env.uid]))
        self.assertTrue(q.with_env(self.owner.env)._pack().review_access(self.company))
        plan, person = self.client._answer_actor()
        self.assertFalse(plan._application_card(row, person))
        before = self.company.pb_budget_flag_user_ids
        with self.refused(UserError, 'The Payobook team will check'):
            self.client._client_apply(row.id, 1, ['budget'], password=self.password)
        self.assertEqual(self.company.pb_budget_flag_user_ids, before)
        self.assertFalse(row._current_requirement())
        self.grantor.write(dict(group_ids=[Command.link(self.env.ref('pb_hiring.group_hiring_manager').id)]))
        self.assertFalse(q.with_env(self.owner.env)._pack().review_access(self.company))
        with self.refused(UserError, 'The Payobook team will check'):
            self.client._client_apply(row.id, 1, ['budget'], password=self.password)
        self.assertEqual(self.company.pb_budget_flag_user_ids, before)
        review = self.owner.review_settings()
        self.owner.change_review(review['token'], 'apply', row.id, {'confirm': ['budget']})
        self.assertEqual(row._current_requirement().decision, 'updated')
        self.assertFalse(plan._application_card(row, person))
        self.assertFalse(plan._application_card(row, self.other._answer_actor()[1]))
        with self.refused(UserError, 'The Payobook team will check'):
            self.client._client_apply(row.id, 1, ['budget'], password=self.password)
        self.assertEqual(self.company.pb_budget_flag_user_ids, self.staff.env.user)
        self.apply()
        self.assertTrue(self.leave.get_kind(self.kind)['document'])

    def test_missing_right_blocks_only_that_pack(self):
        self.prepare()
        other = self.admin.env.ref('pb_client_setup.q_lv_03')
        self.choose('all')
        second = self.admin.env['pb.cs.answer'].create(dict(plan_id=self.plan.id,
            question_id=other.id, state='answered', revision=1, answered_by=self.user.id, value=table(self.kind, hr_only=True)))
        seen = []

        def denied(pack, company, payload, undo=False):
            seen.append((pack.env.uid, pack.env.su, pack.env.companies.ids, pack.env.lang,
                         pack.env.context.get('forged')))
            return 'Restricted'

        with patch.object(type(self.pack), 'save_access', denied):
            self.assertTrue(self.card()['help_needed'])
            with self.refused(UserError, 'The Payobook team needs to help'):
                self.client.with_context(forged=True)._client_apply(self.answer.id, 1, [], password=self.password)
            self.assertEqual(seen, [(self.grantor.id, False, self.company.ids, 'en_US', None)] * 2)
            self.assertFalse(self.answer._current_requirement() or self.leave.get_kind(self.kind)['document'])
            plan, person = self.client._answer_actor()
            card = plan._application_card(second, person)
            self.client._client_apply(second.id, 1, [t['code'] for t in card['ticks']], card['token'], password=self.password)
            self.assertTrue(self.leave.get_kind(self.kind)['hr_only'])

    def test_unchecked_before_revision(self):
        self.choose('everyday')
        for state, sheet in [('open', 0), ('answered', 1)]:
            self.answer.write(dict(state=state, sheet_revision=sheet))
            with self.refused(UserError, 'Check and confirm'):
                self.client._client_apply(self.answer.id, 0, [], password=self.password)

    def test_stale_before_block(self):
        self.choose('everyday')
        with patch.object(type(self.q._pack()), 'blocked', side_effect=AssertionError):
            for revision in (0, True):
                with self.refused(UserError, 'This answer changed. Read it again.'):
                    self.client._client_apply(self.answer.id, revision, [], password=self.password)

    def test_blocked_before_ticks_and_permissions_preserved(self):
        self.prepare()
        for method in ('blocked', 'review_access', 'save_access'):
            with patch.object(type(self.pack), method, return_value='Ask HR first.'):
                card = self.card()
                self.assertTrue(card['help_needed'])
                self.assertNotIn('Ask HR first.', str(card))
                self.assertNotIn('ticks', card)
                with self.refused(UserError, 'The Payobook team needs to help'):
                    self.apply(['extra'])
        self.assertFalse(self.answer._current_requirement())

    def test_exact_ticks_and_private_preview(self):
        self.prepare()
        ticks = [dict(code='one', message='Check one.'), dict(code='two', message='Check two.')]
        with patch.object(type(self.pack), 'confirmation', return_value=ticks):
            with patch.object(type(self.pack), 'private_current', True):
                card = self.card()
                self.assertFalse(card)
                with self.refused(UserError, 'The Payobook team will check'):
                    self.apply(['one', 'two'])
            for invalid in ([], ['one'], ['one', 'two', 'two'], ['one', 'two', 'extra'], [True], 'one'):
                with self.refused(UserError, 'Read the changes and tick each box'):
                    self.apply(invalid)
            self.assertFalse(self.answer._current_requirement())
            self.apply(['two', 'one'])
            self.assertTrue(self.leave.get_kind(self.kind)['document'])

    def test_current_value_tick_wording_and_revision_key_are_bound(self):
        self.prepare()
        old = self.card()
        for token in (None, False, 'wrong', 'ö'):
            with self.refused(UserError, 'changed while'):
                self.client._client_apply(self.answer.id, 1, [], token, password=self.password)
        with patch.object(type(self.pack), 'confirmation', return_value=[dict(code='people', message='One person')]) as ticks:
            first = self.card()
            ticks.return_value = [dict(code='people', message='300 people')]
            self.assertNotEqual(first['token'], self.card()['token'])
            with self.refused(UserError, 'changed while'):
                self.client._client_apply(self.answer.id, 1, ['people'], first['token'], password=self.password)
        compare = type(self.pack).compare
        with patch.object(type(self.pack), 'compare', lambda pack, *args: dict(compare(pack, *args), revision_key='new')):
            with self.refused(UserError, 'changed while'):
                self.client._client_apply(self.answer.id, 1, [], old['token'], password=self.password)
        self.leave.save_kind(self.kind, dict(document=True))
        with self.refused(UserError, 'changed while'):
            self.client._client_apply(self.answer.id, 1, [], old['token'], password=self.password)
        self.assertTrue(self.card()['already'])
        self.assertNotIn('ticks', self.card())
        self.assertFalse(self.answer._current_requirement())
        review = self.owner.review_settings()
        self.assertTrue(next(r for r in review['rows'] if r['id'] == self.answer.id)['already'])
        self.assertFalse(self.env['pb.settings.source'].sudo().search_count([
            ('company_id', '=', self.company.id), ('origin', '=', 'form')]))

    def test_staff_change_needs_client_confirmation(self):
        self.prepare()
        self.answer.answered_by = self.grantor
        plan, person, _, q, answer = self.client._answer_for(self.q.id)
        self.assertTrue(answer._awaiting_confirmation())
        self.assertFalse(plan._pack_client_view(q, answer)['confirmed'])
        self.assertNotIn('ticks', self.card())
        with self.refused(UserError, 'Check and confirm'):
            self.apply()
        self.client._attach_answer_file(q.id, answer.revision, 'note.txt', b'Check the document')
        self.assertTrue(answer.staff_entered)
        with self.refused(UserError, 'Check and confirm'):
            self.apply()
        self.client._save_answer(q.id, answer.revision, 'confirm', answer.value)
        self.assertFalse(answer._awaiting_confirmation() or answer.staff_entered)
        self.apply()
        self.assertTrue(self.leave.get_kind(self.kind)['document'])

    def test_admin_progress_never_becomes_a_client_status(self):
        self.prepare()
        self.choose('team')
        data = self.admin.review_settings()
        self.admin.change_review(data['token'], 'apply', self.answer.id, {'confirm': []})
        self.assertTrue(self.leave.get_kind(self.kind)['document'])
        for actor in (self.client, self.other):
            plan, person = actor._answer_actor()
            self.assertFalse(plan._application_card(self.answer, person))
        with self.refused(UserError, 'The Payobook team will check'):
            self.apply()
        self.choose('everyday')
        self.assertFalse(self.card())
        with self.refused(UserError, 'Check and confirm'):
            self.apply()

    def test_retriable_errors_escape_without_a_failed_decision(self):
        self.prepare()
        for error in (OperationalError, ConcurrencyError):
            with patch.object(Pack, 'apply', side_effect=error('retry')), self.refused(error, 'retry'):
                self.apply()

    def test_apply_edit_apply_undo_and_attribution(self):
        answer = self.prepare()
        self.assertTrue(self.card()['before'])
        self.apply()
        saved = answer._current_requirement()
        self.assertEqual(saved.applied_by, self.user)
        self.assertTrue(saved.applied_by_client and saved.applied_at)
        source = self.env['pb.settings.source'].sudo().search([('requirement_id', '=', saved.id)])
        self.assertEqual(source.author_id, self.user)
        self.assertEqual(saved.permission_user_id, self.grantor)
        self.assertEqual(source.permission_user_id, self.grantor)
        self.assertIn('Permission given by ' + self.grantor.name, source.sentence)
        self.assertIn(self.user.name, source.sentence)
        self.assertIn(self.user.name, self.card()['status'])
        plan, other = self.other._answer_actor()
        self.assertFalse(plan._application_card(answer, other))
        with self.refused(AccessError, 'Only the main contact'):
            self.other._client_apply(answer.id, answer.revision, [], 'forged', password=self.password)
        with self.refused(UserError, 'Check and confirm'):
            self.apply()
        self.client._save_answer(self.q.id, answer.revision, 'confirm', table(self.kind, document=False))
        self.assertTrue(self.card()['changed'])
        self.apply()
        self.assertFalse(self.leave.get_kind(self.kind)['document'])
        data = self.admin.review_settings()
        row = next(r for r in data['rows'] if r['id'] == answer.id)
        self.assertIn('Applied by the client: ' + self.user.name, row['client_application'])
        self.assertIn('Permission given by ' + self.grantor.name, row['client_application'])
        self.assertTrue(row['can_undo'])
        self.admin.change_review(data['token'], 'undo', answer.id,
                                 {'confirm': [tick['code'] for tick in row['confirmations']]})
        self.assertTrue(self.leave.get_kind(self.kind)['document'])
        self.assertEqual(self.card()['undone'], 'This change was undone.')
        self.assertFalse(answer._current_requirement().applied_by_client)

    def test_forged_flags_do_not_bypass_either_guard(self):
        forged = self.client.with_context(client_grant=True, _contact_grant=True, apply_mode='all')
        with self.refused(UserError, 'The Payobook team will check'):
            forged._client_apply(self.answer.id, 1, [], password=self.password)
        with self.refused(AccessError, 'You cannot open this review'):
            forged.change_review('', 'apply', self.answer.id)
        with self.refused(TypeError, 'client_grant'):
            forged.change_review('', 'apply', self.answer.id, None, client_grant=True)
        pack = self.q.with_env(forged.sudo().env)._pack()
        with self.refused(AccessError, 'Only a platform administrator'):
            pack.apply({}, pack.env.company)
        with self.refused(TypeError, 'client_grant'):
            pack.apply({}, pack.env.company, client_grant=True)
        with self.refused(TypeError, 'pressed_by'):
            forged.change_review('', 'apply', self.answer.id, None, pressed_by=self.user.id)
        with self.refused(TypeError, 'pressed_by'):
            pack.apply({}, pack.env.company, pressed_by=self.user.id)
        self.assertFalse(hasattr(pack, '_apply_for_contact'))
        self.assertFalse(self.answer._current_requirement())

    def test_administrator_can_still_apply_in_every_mode(self):
        self.prepare()
        for mode in ('team', 'everyday', 'all'):
            with self.subTest(mode=mode), closing(self.env.cr.savepoint()):
                self.choose(mode)
                data = self.admin.review_settings()
                result = self.admin.change_review(data['token'], 'apply', self.answer.id, {'confirm': []})
                row = next(r for r in result['rows'] if r['id'] == self.answer.id)
                self.assertEqual(row['kind'], 'updated')
                self.assertNotIn('client_application', row)
                self.assertTrue(self.leave.get_kind(self.kind)['document'])
                self.assertFalse(self.answer._current_requirement().applied_by_client)

    def test_confirmed_edit_invalidates_the_previous_page(self):
        self.prepare()
        old = self.card()
        self.client._save_answer(self.q.id, old['revision'], 'confirm', table(self.kind, document=False))
        self.assertTrue(self.answer._current_requirement().before['already'])
        self.assertGreater(self.answer.revision, old['revision'])
        with self.refused(UserError, 'This answer changed. Read it again.'):
            self.client._client_apply(old['id'], old['revision'], [], old['token'], password=self.password)
        self.assertFalse(self.leave.get_kind(self.kind)['document'])

    def test_failure_after_real_write_rolls_everything_back(self):
        self.prepare()
        original = Pack.apply
        writes = []

        def fail(pack, *args, **kwargs):
            self.assertEqual(pack.env.uid, self.grantor.id)
            self.assertFalse(pack.env.su)
            self.assertEqual(pack.env.companies, self.company)
            original(pack, *args, **kwargs)
            writes.append(self.leave.get_kind(self.kind)['document'])
            raise failure('Private setting detail')

        for failure in (UserError, IntegrityError):
            with patch.object(Pack, 'apply', fail), self.refused(
                    UserError, r'^The Payobook team needs to help with this one\.$'):
                self.apply()
        self.assertEqual(writes, [True, True])
        self.assertFalse(self.leave.get_kind(self.kind)['document'])
        self.assertFalse(self.answer._current_requirement())
        self.assertFalse(self.env['pb.settings.source'].sudo().search_count([
            ('company_id', '=', self.company.id), ('origin', '=', 'form')]))
