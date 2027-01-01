import logging
from contextlib import nullcontext
from datetime import timedelta

from odoo import SUPERUSER_ID, api, fields, models
from odoo.exceptions import AccessDenied, AccessError, ValidationError
from odoo.http import request
from odoo.tools import email_normalize
from werkzeug.exceptions import Forbidden, abort
from werkzeug.utils import redirect


CLIENT_GROUP = 'pb_client_setup.group_cs_client'
_INVITATION = object()
_OWN_PASSWORD = object()


_TOKEN_SIGNUP = object()
_logger = logging.getLogger(__name__)


def _administrator(env):
    return env.uid != SUPERUSER_ID and env.user._has_group('base.group_system')


def _protected(users):
    users = users.sudo().with_context({}, active_test=False)
    if not users:
        return users
    linked = users.env['pb.cs.contact'].search([('user_id', 'in', users.ids)]).user_id
    group = users.env.ref(CLIENT_GROUP)
    return linked | users.filtered(lambda user: group in user.group_ids or user._has_group(CLIENT_GROUP))


def _trusted(env, users):
    return (_administrator(env) or env.context.get('_cs_invitation') is _INVITATION
            or (env.uid != SUPERUSER_ID and users.ids == [env.uid] and not env.user._is_public()))


def _guard_sign_in(users):
    if not _trusted(users.env, users) and _protected(users):
        raise AccessError(users.env._('Only a Payobook administrator can change the sign-in details of a set-up contact.'))


def _different(row, vals, names):
    for name in names.intersection(vals):
        old = row[name]
        if (old.id if isinstance(old, models.BaseModel) else old or False) != (vals[name] or False):
            return True
    return False


def _scheduled(env):
    # Can only narrow a write to a no-op. Never use context to grant access.
    return bool(env.context.get('cron_id') or env.context.get('lastcall'))


class ContactSignIn(models.Model):
    _inherit = 'pb.cs.contact'

    # Hiring is optional. Bind only on this database's registry class, never
    # on the source class shared by other databases. Registry setup happens
    # before parameters are available, so the check belongs inside the hook.
    def _register_hook(self):
        super()._register_hook()
        if 'pb.vendor' not in self.env:
            return
        vendor = type(self.env['pb.vendor'])
        invite = getattr(vendor, '_pb_invite_agency', None)
        if not invite or hasattr(invite, '_cs_original'):
            return

        def guarded(row, email, name=None):
            if not row.env['pb.cs.plan']._client_apply_on():
                return invite(row, email, name=name)
            address = email_normalize(email or '')
            if address:
                accounts = row.env['res.users'].sudo().with_context({}, active_test=False).search([
                    '|', ('login', '=ilike', address), ('email', '=ilike', address)])
                if _protected(accounts):
                    raise AccessError(row.env._('Use a separate email for the agency. This one is for client set-up.'))
            return invite(row, email, name=name)

        guarded._cs_original = invite
        vendor._pb_invite_agency = guarded

    def _unregister_hook(self):
        if 'pb.vendor' in self.env:
            vendor = type(self.env['pb.vendor'])
            invite = getattr(vendor, '_pb_invite_agency', None)
            if hasattr(invite, '_cs_original'):
                vendor._pb_invite_agency = invite._cs_original
        super()._unregister_hook()

    apply_sign_in_changed = fields.Datetime(string='Last sign-in detail change', copy=False, readonly=True,
                                            prefetch=False, groups='base.group_system')

    def write(self, vals):
        if not self.env['pb.cs.plan']._client_apply_on():
            return super().write(vals)
        watched = {'email', 'user_id'}
        if watched.isdisjoint(vals):
            return super().write(vals)
        changed = self.sudo().filtered(lambda row: _different(row, vals, watched))
        result = super().write(vals)
        if result and changed and not self.env['pb.cs.plan']._is_live():
            changed.write({'apply_sign_in_changed': fields.Datetime.now()})
        return result

    @api.model
    def _note_sign_in_change(self, users):
        if users:
            contacts = self.sudo().with_context({}).search([('user_id', 'in', users.ids)])
            if contacts and not self.env['pb.cs.plan']._is_live():
                contacts.write({'apply_sign_in_changed': fields.Datetime.now()})


class AccessDesk(models.AbstractModel):
    _inherit = 'pb.access'

    @api.model
    def _password_refusal(self, user):
        if not self.env['pb.cs.plan']._client_apply_on():
            return super()._password_refusal(user)
        # Shared by single and batch password changes and by _desk_user
        # before change_sign_in and send_invitation can write or send mail.
        why = super()._password_refusal(user)
        if not why and _protected(user) and not _administrator(self.env):
            return self.env._('Only an administrator can change a client set-up sign-in or send another invitation.')
        return why

    @api.model
    def set_account_type(self, user_id, kind, reason=None):
        if not self.env['pb.cs.plan']._client_apply_on():
            return super().set_account_type(user_id, kind, reason)
        if not _administrator(self.env) and _protected(self.env['res.users'].browse(int(user_id or 0)).sudo().exists()):
            if _scheduled(self.env):
                _logger.warning('Skipped a scheduled account type change for a set-up contact.')
                return {'ok': False}
            raise AccessError(self.env._('Only an administrator can change a client set-up sign-in or send another invitation.'))
        return super().set_account_type(user_id, kind, reason)


class Partner(models.Model):
    _inherit = 'res.partner'

    def _setup_users(self):
        return self.env['res.users'].sudo().with_context({}, active_test=False).search([
            ('partner_id', 'in', self.ids)])

    def _check_setup_link(self):
        accounts = self._setup_users()
        if not _trusted(self.env, accounts) and _protected(accounts):
            if _scheduled(self.env):
                _logger.warning('Skipped a scheduled sign-in link for a set-up contact.')
                return False
            raise AccessError(self.env._('Only a Payobook administrator can send a sign-in link to a set-up contact.'))

        return True

    def _get_signup_url_for_action(self, *args, **kwargs):
        if not self.env['pb.cs.plan']._client_apply_on():
            return super()._get_signup_url_for_action(*args, **kwargs)
        if not _scheduled(self.env):
            return super()._get_signup_url_for_action(*args, **kwargs)
        # Scheduled mailers must not get a URL, even one with an empty token.
        blocked = self.filtered(lambda partner: not partner._check_setup_link())
        result = super(Partner, self - blocked)._get_signup_url_for_action(*args, **kwargs)
        return {**result, **dict.fromkeys(blocked.ids, False)}

    def signup_prepare(self, signup_type="signup"):
        if not self.env['pb.cs.plan']._client_apply_on():
            return super().signup_prepare(signup_type=signup_type)
        # Do not even change the type of an outstanding invitation.
        if not self._check_setup_link():
            return False
        return super().signup_prepare(signup_type=signup_type)

    def _generate_signup_token(self, expiration=None):
        if not self.env['pb.cs.plan']._client_apply_on():
            return super()._generate_signup_token(expiration=expiration)
        # Template previews can mint directly, without signup_prepare.
        if not self._check_setup_link():
            return False
        return super()._generate_signup_token(expiration=expiration)

    def write(self, vals):
        if not self.env['pb.cs.plan']._client_apply_on():
            return super().write(vals)
        watched = {'email', 'parent_id', 'type'}
        if watched.isdisjoint(vals):
            return super().write(vals)
        changed = self.sudo().filtered(lambda row: _different(row, vals, watched)).with_env(self.env)
        if not changed:
            return super().write(vals)
        address = changed.sudo().filtered(lambda row: _different(row, vals, {'email'})) if 'email' in vals else None
        try:
            _guard_sign_in(changed._setup_users().with_env(self.env))
            with self.env.cr.savepoint():
                result = super().write(vals)
                _guard_sign_in(changed._setup_users().with_env(self.env))
        except AccessError:
            if not _scheduled(self.env):
                raise
            _logger.warning('Skipped a scheduled sign-in change for a set-up contact.')
            return False
        if address:
            self.env['pb.cs.contact']._note_sign_in_change(address._setup_users())
        self.env['pb.cs.plan']._account_changed('apply_account_id.partner_id', changed.ids)
        return result


class Employee(models.Model):
    _inherit = 'hr.employee'

    @api.model
    def _guard_employee_links(self, vals, employee=None):
        if _administrator(self.env):
            return
        for key in ('user_id', 'pb_portal_user_id', 'work_contact_id'):
            if not vals.get(key) or (employee and employee[key].id == vals[key]):
                continue
            if key == 'work_contact_id':
                users = self.env['res.partner'].browse(vals[key])._setup_users()
            else:
                users = self.env['res.users'].browse(vals[key])
            if _protected(users):
                raise AccessError(self.env._('Only a Payobook administrator can change the sign-in details of a set-up contact.'))

    @api.model_create_multi
    def create(self, vals_list):
        if not self.env['pb.cs.plan']._client_apply_on():
            return super().create(vals_list)
        try:
            for vals in vals_list:
                self._guard_employee_links(vals)
            with self.env.cr.savepoint():
                rows = super().create(vals_list)
                for row in rows.sudo():
                    self._guard_employee_links({k: row[k].id for k in ('user_id', 'work_contact_id', 'pb_portal_user_id')
                                                if k in row._fields})
                return rows
        except AccessError:
            if not _scheduled(self.env):
                raise
            _logger.warning('Skipped a scheduled account or employee creation for a set-up contact.')
            return self.browse()

    def write(self, vals):
        if not self.env['pb.cs.plan']._client_apply_on():
            return super().write(vals)
        if {'user_id', 'pb_portal_user_id', 'work_contact_id', 'work_email'}.isdisjoint(vals):
            return super().write(vals)
        skipped = self.browse()
        for row in self.sudo():
            try:
                self._guard_employee_links(vals, row)
            except AccessError:
                if not _scheduled(self.env):
                    raise
                _logger.warning('Skipped a scheduled employee link to a set-up contact.')
                return False
            if ('work_email' in vals and row.work_contact_id and row.work_email != vals['work_email']
                    and _protected(row.work_contact_id._setup_users())):
                if self.env.uid == SUPERUSER_ID or self.env.user._is_public() or _scheduled(self.env):
                    skipped |= self.browse(row.id)
                else:
                    _guard_sign_in(row.work_contact_id._setup_users().with_env(self.env))
        if skipped:
            _logger.warning('Skipped an email update for a set-up contact during staff sync.')
            other = {k: v for k, v in vals.items() if k != 'work_email'}
            if other:
                super(Employee, skipped).write(other)
        remaining = self - skipped
        return super(Employee, remaining).write(vals) if remaining else True

    # Dependencies are fixed when the registry is built. Keep these across
    # live switches so a cached link cannot cross viewers or account changes.
    @api.depends_context('uid')
    @api.depends('pb_portal_user_id')
    def _compute_pb_portal_signup_url(self):
        if not self.env['pb.cs.plan']._client_apply_on():
            return super()._compute_pb_portal_signup_url()
        # The optional bridge's field is per viewer. Skip protected rows before
        # its compute tries to prepare a link, including on mixed lists.
        allowed = self
        if not _administrator(self.env):
            hidden = self.filtered(lambda e: e.pb_portal_user_id and _protected(e.pb_portal_user_id))
            hidden.pb_portal_signup_url = False
            allowed -= hidden
        if allowed:
            super(Employee, allowed)._compute_pb_portal_signup_url()


class LoginAttempts(models.Model):
    # Private, no access rules grant direct read or write. Integer keys avoid
    # foreign-key locks on the account being authenticated in another cursor.
    _name = 'pb.cs.login.attempts'
    _description = 'Failed client sign-ins'
    _log_access = False

    account = fields.Integer(required=True)
    grant = fields.Integer(required=True)
    failures = fields.Json(required=True)
    _one_account = models.Constraint('unique(account)', 'This account already has a sign-in count.')

    @api.model
    def _blocked(self, account, grant, *, failed=False):
        # The first read can refuse without locking. Verification and
        # counting always run under the plan lock.
        # Commit before raising AccessDenied, independent of the HTTP rollback.
        with self.env.registry.cursor() as cr:
            counter = api.Environment(cr, SUPERUSER_ID, {})[self._name]
            row = counter.search([('account', '=', account)], limit=1)
            attempts = row.failures if row and row.grant == grant else []
            now = fields.Datetime.now()
            cutoff = fields.Datetime.to_string(now - timedelta(minutes=15))
            if len(attempts) >= 5 and attempts[-1] > cutoff:
                return True
            if not failed:
                return False
            attempts = [stamp for stamp in attempts if stamp > cutoff]
            attempts.append(fields.Datetime.to_string(now))
            values = dict(grant=grant, failures=attempts)
            if row:
                row.write(values)
            else:
                counter.create(dict(values, account=account))
            return len(attempts) >= 5


class Users(models.Model):
    _inherit = 'res.users'

    @api.model
    def signup(self, values, token=None):
        if not self.env['pb.cs.plan']._client_apply_on():
            return super().signup(values, token)
        if token and self.env.user._is_public():
            partner = self.env['res.partner']._signup_retrieve_partner(token, check_validity=True, raise_exception=True)
            if _protected(partner._setup_users()):
                if not values.get('password'):
                    raise AccessDenied()
                scoped = self.with_context(_cs_token_signup=_TOKEN_SIGNUP)
                return super(Users, scoped).signup({'password': values['password']}, token)
        return super().signup(values, token)

    def reset_password(self, login):
        if not self.env['pb.cs.plan']._client_apply_on():
            return super().reset_password(login)
        if (self.env.user._is_public() and request and request.httprequest.path == '/web/reset_password'
                and request.httprequest.method == 'POST'):
            return super(Users, self.with_context(_cs_invitation=_INVITATION)).reset_password(login)
        return super().reset_password(login)

    @api.model_create_multi
    def create(self, vals_list):
        if not self.env['pb.cs.plan']._client_apply_on():
            return super().create(vals_list)
        try:
            with self.env.cr.savepoint():
                # Only the initial creation may complete the framework's own
                # group adjustments. Do not return this scope to the caller.
                creating = self
                if self.env.context.get('_cs_invitation') is _INVITATION:
                    creating = self.with_context(_cs_new_contact=_INVITATION)
                rows = super(Users, creating).create(vals_list).with_env(self.env)
                _guard_sign_in(rows)
                self.env['pb.cs.plan']._end_ineligible_applications()
                return rows
        except AccessError:
            if not _scheduled(self.env):
                raise
            _logger.warning('Skipped a scheduled account or employee creation for a set-up contact.')
            return self.browse()

    def write(self, vals):
        if not self.env['pb.cs.plan']._client_apply_on():
            return super().write(vals)
        watched = {'login', 'partner_id', 'active', 'email', 'oauth_uid', 'oauth_provider_id', 'oauth_access_token'}
        passwords = {'password', 'new_password'}.intersection(vals)
        membership = {'group_ids', 'all_group_ids'}.intersection(vals)
        site_change = membership or {'share', 'active'}.intersection(vals)
        if not passwords and not site_change and watched.isdisjoint(vals):
            return super().write(vals)
        signup = set(vals) == {'password'} and self.env.context.get('_cs_token_signup') is _TOKEN_SIGNUP
        changed = self if passwords else self.sudo().filtered(lambda u: _different(u, vals, watched)).with_env(self.env)
        sign_in = {'login', 'partner_id'}.intersection(vals)
        renamed = changed.sudo().filtered(lambda row: _different(row, vals, sign_in)) if sign_in else None
        before = {u.id: set(u.group_ids.ids) for u in self.sudo()} if membership else {}
        protected = _protected(self).ids if membership else []
        try:
            with self.env.cr.savepoint():
                if (protected and not _administrator(self.env)
                        and self.env.context.get('_cs_new_contact') is not _INVITATION):
                    raise AccessError(self.env._('Only a Payobook administrator can change the sign-in details of a set-up contact.'))
                if not signup and changed:
                    _guard_sign_in(changed)
                result = super().write(vals)
                if membership:
                    for user in self.sudo():
                        if before[user.id] != set(user.group_ids.ids):
                            if user.id in protected and not _trusted(self.env, user):
                                raise AccessError(self.env._('Only a Payobook administrator can change the sign-in details of a set-up contact.'))
                            changed |= self.browse(user.id)
                if not signup and changed:
                    _guard_sign_in(changed)
        except AccessError:
            if membership:
                self.env.registry.clear_cache('default', 'groups')
            if not _scheduled(self.env):
                raise
            _logger.warning('Skipped a scheduled account change for a set-up contact.')
            return False
        if changed:
            if renamed:
                self.env['pb.cs.contact']._note_sign_in_change(renamed)
            self.env['pb.cs.plan']._account_changed('apply_account_id', changed.ids)
        if passwords and self.env.context.get('_cs_own_password') is not _OWN_PASSWORD:
            self.env['pb.cs.plan']._password_changed(self.ids)
        if site_change:
            self.env['pb.cs.plan']._end_ineligible_applications()
        return result

    @api.model
    def change_password(self, old_passwd, new_passwd):
        if not self.env['pb.cs.plan']._client_apply_on():
            return super().change_password(old_passwd, new_passwd)
        # Only the authenticated session can preserve an existing, still
        # valid grant. The framework verifies the old password before writing.
        if not (request and request.session.uid == self.env.uid == request.env.uid
                and not self.env.su and self.env.user._has_group(CLIENT_GROUP)):
            return super().change_password(old_passwd, new_passwd)
        plans = self.env['pb.cs.plan']._password_plans([self.env.uid])
        valid = plans.filtered(lambda p: p._identity_matches() and p._password_matches())
        result = super(Users, self.with_context(_cs_own_password=_OWN_PASSWORD)).change_password(
            old_passwd, new_passwd)
        if result:
            for plan in valid:
                plan._restamp_password()
            for plan in plans - valid:
                plan._revoke_application('password')
        return result

    def _change_password(self, new_passwd):
        if not self.env['pb.cs.plan']._client_apply_on():
            return super()._change_password(new_passwd)
        try:
            _guard_sign_in(self)
        except AccessError:
            if not _scheduled(self.env):
                raise
            _logger.warning('Skipped a scheduled password change for a set-up contact.')
            return False
        result = super()._change_password(new_passwd)
        # Also cover password backends that bypass the normal field write.
        self.env['pb.cs.plan']._account_changed('apply_account_id', self.ids)
        return result

    @api.constrains('group_ids')
    def _check_setup_account(self):
        for user in self.sudo():
            if user._has_group(CLIENT_GROUP) and user._has_group('base.group_user'):
                raise ValidationError(self.env._('Use a separate sign-in for client set-up and staff work.'))

    def _login(self, credential, user_agent_env):
        if not self.env['pb.cs.plan']._client_apply_on():
            return super()._login(credential, user_agent_env)
        # Some identity providers catch AccessDenied and supply a different
        # credential. Check the final result before a session can be created.
        # Keep the support service's refusal audit for ordinary accounts.
        login = credential.get('login')
        account = (self.sudo().search(self._get_login_domain(login), order=self._get_login_order(), limit=1)
                   if login else self.browse())
        protected = bool(account and _protected(account))
        grant = None
        if protected and credential.get('type') == 'password':
            plans = self.env['pb.cs.plan']._password_plans(account.ids, lock=False)
            # A paused old plan may still refer to an account that has
            # moved. Only the contact's current confirmation counts.
            current = plans.filtered(lambda plan: plan.apply_confirmed_at and plan.apply_contact_id.user_id == account)
            if current:
                grant = current.ensure_one().apply_login_epoch
                attempts = self.env['pb.cs.login.attempts']
                blocked = self.env._('Too many wrong passwords. Please wait 15 minutes before signing in again.')
                if attempts._blocked(account.id, grant):
                    raise AccessDenied(blocked)
                current._lock_for_change()
                # A previous sign-in may have reached the limit while we waited.
                if attempts._blocked(account.id, grant):
                    raise AccessDenied(blocked)
        try:
            # A passkey provider can resolve the login inside super().
            with self.env.cr.savepoint() if protected or not login else nullcontext():
                info = super()._login(credential, user_agent_env)
                if (info.get('auth_method') != 'password' or credential.get('type') != 'password') and _protected(
                        self.browse(info['uid'])):
                    raise AccessDenied()
                return info
        except AccessDenied as error:
            # A provider's explicit refusal (e.g. an IP cooldown) is not
            # a failed password check. Never clear failures on success.
            if (grant is not None and error.args == AccessDenied().args
                    and attempts._blocked(account.id, grant, failed=True)):
                raise AccessDenied(blocked) from None
            raise

    def _check_credentials(self, credential, env):
        enabled = self.env['pb.cs.plan']._client_apply_on()
        # The restricted account's existing interactive-only rule predates Apply.
        if self._has_group(CLIENT_GROUP) and not env.get('interactive'):
            raise AccessDenied()
        if not enabled:
            return super()._check_credentials(credential, env)
        account = self.env.user
        if not env.get('interactive') or credential.get('type') != 'password':
            if _protected(account):
                raise AccessDenied()
            return super()._check_credentials(credential, env)
        try:
            with self.env.cr.savepoint():
                plans = self.env['pb.cs.plan']._password_plans(account.ids) if _protected(account) else self.env['pb.cs.plan']
                valid = plans.filtered(lambda p: p._password_matches())
        except Exception:
            _logger.warning('Could not check a set-up permission at sign-in.')
            valid = self.env['pb.cs.plan']
        info = super()._check_credentials(credential, env)
        if valid and (info.get('auth_method') != 'password' or info.get('uid') != account.id):
            raise AccessDenied()
        # Only a successful password verification can upgrade a matching old
        # mark. A password replaced outside this check must never be blessed.
        if valid:
            try:
                with self.env.cr.savepoint():
                    for plan in valid:
                        if (not plan._password_matches()
                                and plan._matches_stored_password(account, credential.get('password'))):
                            plan._restamp_password()
            except Exception:
                _logger.warning('Could not update a set-up permission after sign-in.')
        return info


class Groups(models.Model):
    _inherit = 'res.groups'

    @api.model_create_multi
    def create(self, vals_list):
        if not self.env['pb.cs.plan']._client_apply_on():
            return super().create(vals_list)
        try:
            with self.env.cr.savepoint():
                groups = super().create(vals_list)
                members = groups.sudo().with_context(active_test=False).user_ids
                _guard_sign_in(members.with_env(self.env))
                self.env['pb.cs.plan']._end_ineligible_applications()
                return groups
        except AccessError:
            self.env.registry.clear_cache('default', 'groups')
            if not _scheduled(self.env):
                raise
            _logger.warning('Skipped a scheduled group creation for a set-up contact.')
            return self.browse()

    def write(self, vals):
        if not self.env['pb.cs.plan']._client_apply_on():
            return super().write(vals)
        if {'user_ids', 'all_user_ids', 'implied_ids', 'implied_by_ids'}.isdisjoint(vals):
            return super().write(vals)
        if _administrator(self.env) or {'user_ids', 'all_user_ids'}.isdisjoint(vals):
            result = super().write(vals)
            self.env['pb.cs.plan']._end_ineligible_applications()
            return result
        groups = self.sudo().with_context(active_test=False)
        previous = {g.id: g.user_ids for g in groups}
        protected = set(_protected(groups.user_ids).ids)
        try:
            with self.env.cr.savepoint():
                result = super().write(vals)
                for group in groups:
                    removed = previous[group.id] - group.user_ids
                    added = group.user_ids - previous[group.id]
                    if protected.intersection(removed.ids) or _protected(added):
                        raise AccessError(self.env._('Only a Payobook administrator can change the sign-in details of a set-up contact.'))
                self.env['pb.cs.plan']._end_ineligible_applications()
                return result
        except AccessError:
            # The ORM rolls back field values, but _has_group also uses the
            # registry cache populated while the temporary membership existed.
            self.env.registry.clear_cache('default', 'groups')
            if not _scheduled(self.env):
                raise
            _logger.warning('Skipped a scheduled group change for a set-up contact.')
            return False

    def unlink(self):
        if not self.env['pb.cs.plan']._client_apply_on():
            return super().unlink()
        result = super().unlink()
        self.env['pb.cs.plan']._end_ineligible_applications()
        return result


class ModelAccess(models.Model):
    _inherit = 'ir.model.access'

    # A group with existing members can also become an editor group.
    @api.model_create_multi
    def create(self, vals_list):
        if not self.env['pb.cs.plan']._client_apply_on():
            return super().create(vals_list)
        rules = super().create(vals_list)
        if any(rule.perm_write for rule in rules.sudo()):
            self.env['pb.cs.plan']._end_ineligible_applications()
        return rules

    def write(self, vals):
        if not self.env['pb.cs.plan']._client_apply_on():
            return super().write(vals)
        result = super().write(vals)
        if {'active', 'model_id', 'group_id', 'perm_write'}.intersection(vals):
            self.env['pb.cs.plan']._end_ineligible_applications()
        return result

    @api.model
    def check(self, model, mode='read', raise_exception=True):
        # The client has no generic write access, including group-less ACLs.
        # Future client form updates go through identity-scoped application operations.
        if not self.env.su and mode != 'read' and self.env.user._has_group(CLIENT_GROUP):
            if raise_exception:
                raise AccessError(self.env._('Use your set-up page to make changes.'))
            return False
        return super().check(model, mode, raise_exception)


class Routing(models.AbstractModel):
    _inherit = 'ir.http'

    @classmethod
    def _check_client_route(cls, uid, path):
        method = request.httprequest.method
        if path in ('/client-setup', '/client-setup/language', '/client-setup/logout', '/web/session/logout', '/pb_tenancy/paused'):
            return
        if (method in ('GET', 'POST', 'HEAD') and (
                path in ('/biz_access/first-password', '/client-setup/change-password', '/web/two-step')
                or path.startswith('/client-setup/confirm/')) and request.env['pb.cs.plan']._client_apply_on()):
            return
        if path == '/client-setup/answers/apply' and method == 'POST':
            return
        if path in ('/client-setup/start', '/client-setup/start/template', '/client-setup/start/file',
                    '/client-setup/start/upload', '/client-setup/start/check',
                    '/client-setup/follow-up', '/client-setup/answers', '/client-setup/answers/save', '/client-setup/answers/file',
                    '/client-setup/answers/departments', '/client-setup/answers/pass',
                    '/client-setup/requirements', '/client-setup/source',
                    '/client-setup/checks', '/client-setup/collect', '/client-setup/document', '/client-setup/requirements.docx',
                    '/client-setup/read', '/client-setup/proposal'):
            return
        if path.startswith('/web/assets/') and method in ('GET', 'HEAD'):
            return
        if uid and request.env['res.users'].sudo().browse(uid)._has_group(CLIENT_GROUP):
            if method in ('GET', 'HEAD'):
                abort(redirect('/client-setup', code=303))
            raise Forbidden()

    @classmethod
    def _match(cls, path):
        # Website routing reads language and site data before dispatch. Redirect
        # restricted sessions here, without granting access to either model.
        cls._check_client_route(request.session.uid, request.httprequest.path)
        if (path == '/biz_access/first-password' and request.env['pb.cs.plan']._client_apply_on()
                and request.session.uid and request.env['res.users'].sudo().browse(request.session.uid)._has_group(CLIENT_GROUP)):
            # Match this request as a standalone form. The shared route's
            # website language and layout require access the client lacks.
            request.is_frontend = request.is_frontend_multilang = False
        return super()._match(path)

    @classmethod
    def _pre_dispatch(cls, rule, args):
        if request.env.uid != request.session.uid:
            cls._check_client_route(request.env.uid, request.httprequest.path)
        return super()._pre_dispatch(rule, args)


class Parameters(models.Model):
    _inherit = 'ir.config_parameter'

    def _switch_off(self):
        plans = self.env['pb.cs.plan'].sudo().with_context({})
        reset = []
        for plan in plans.search([], order='id'):
            plan._lock_for_change()
            if plan.apply_mode != 'team' or plan.apply_pending_mode:
                plan._switch_off_application()
                if plan.apply_mode != 'team':
                    reset.append(plan.id)
        if not reset:
            return
        # The OFF transaction retains the previous selection for its readers.
        # No authority survives that transaction. Finish the label separately.
        registry, uid = self.env.registry, self.env.uid

        @self.env.cr.postcommit.add
        def finish_modes():
            try:
                with registry.cursor() as cr:
                    api.Environment(cr, uid, {})['pb.cs.plan'].sudo().browse(reset)._finish_switch_reset()
            except Exception:
                # Re-enabling also completes any interrupted label cleanup.
                _logger.warning('Could not finish the client permission display reset.')

    @api.constrains('key', 'value')
    def _finish_switch_reset(self):
        if not self.env['pb.cs.plan']._client_apply_on(refresh=True):
            return
        if any(p.key == 'pb_client_setup.client_apply' and p.value == '1' for p in self):
            # A re-enable, including delete then create in one transaction,
            # must start in team mode before any caller can use the feature.
            self.env['pb.cs.plan'].sudo().with_context({}).search([
                ('apply_reset_reason', '=', 'switch'), ('apply_mode', '!=', 'team')
            ], order='id')._finish_switch_reset()

    def unlink(self):
        if not self.env['pb.cs.plan']._client_apply_on():
            return super().unlink()
        keys = self.mapped('key')
        result = super().unlink()
        if 'pb_client_setup.client_apply' in keys:
            self._switch_off()
        elif 'web.base.url.freeze' in keys:
            self.env['pb.cs.plan']._end_ineligible_applications()
        return result

    def _end_setup_permissions(self):
        if any(p.key in ('pb_settings.live', 'web.base.url.freeze') for p in self):
            self.env['pb.cs.plan']._end_ineligible_applications()

    @api.model_create_multi
    def create(self, vals_list):
        if not self.env['pb.cs.plan']._client_apply_on():
            return super().create(vals_list)
        records = super().create(vals_list)
        if any(vals.get('key') in ('pb_settings.live', 'web.base.url.freeze') for vals in vals_list):
            records._end_setup_permissions()
        return records

    def write(self, vals):
        if not self.env['pb.cs.plan']._client_apply_on():
            return super().write(vals)
        keys = self.mapped('key')
        switching_off = ('pb_client_setup.client_apply' in keys
                         and (vals.get('key', 'pb_client_setup.client_apply') != 'pb_client_setup.client_apply'
                              or str(vals.get('value', '1')) != '1'))
        result = super().write(vals)
        if switching_off:
            self._switch_off()
        elif 'web.base.url.freeze' in keys:
            self.env['pb.cs.plan']._end_ineligible_applications()
        elif 'value' in vals or 'key' in vals:
            self._end_setup_permissions()
        return result
