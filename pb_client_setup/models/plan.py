import hashlib
import logging
import re
import secrets
from datetime import timedelta
from email.message import EmailMessage
from email.utils import make_msgid
from hmac import compare_digest
from urllib.parse import urlsplit

from markupsafe import Markup
from psycopg2.errors import UniqueViolation

from odoo import Command, api, fields, models, tools
from odoo.exceptions import AccessDenied, AccessError, ConcurrencyError, UserError, ValidationError
from odoo.tools import email_normalize, format_date, format_datetime

_logger = logging.getLogger(__name__)
_SWITCH_OFF = object()
_SECRET_FIELDS = {'apply_link_hash', 'apply_password_mark'}
_CONFIRMATION = dict(apply_link_hash=False, apply_link_deadline=False, apply_pending_mode=False,
                     apply_link_attempts=0, apply_failures=False, apply_confirmed_at=False, apply_login_epoch=0)


# The client band, progress count and importer share the same destinations.
START_FILL = {
    'people': ('PE-02', 'PE-17', 'WF-08'),
    'calendar': ('WF-05', 'WF-01'),
    'confirmed': ('PE-01', 'PE-03', 'PE-04', 'PE-05', 'PE-06', 'OP-15'),
}
START_KEYS = frozenset(key for keys in START_FILL.values() for key in keys)


class SetupArea(models.Model):
    _name = 'pb.cs.area'
    _description = 'Set-up topic'
    _order = 'sequence, id'

    name = fields.Char(required=True, translate=True)
    description = fields.Char(required=True, translate=True)
    icon = fields.Char(required=True)
    sequence = fields.Integer()
    fixed = fields.Boolean()
    selected_by_default = fields.Boolean()


class SetupQuestion(models.Model):
    _name = 'pb.cs.question'
    _description = 'Set-up question'
    _order = 'sequence, id'

    area_id = fields.Many2one('pb.cs.area', required=True, ondelete='restrict', index=True)
    name = fields.Char(required=True, translate=True)
    example = fields.Text(required=True, translate=True)
    detail = fields.Text(required=True, translate=True)
    sequence = fields.Integer()
    active = fields.Boolean(default=True)
    shape = fields.Selection([('choice', 'Choice'), ('list', 'List'), ('rules', 'Rules'),
                              ('path', 'Approval path'), ('file', 'File'), ('words', 'In your own words')],
                             required=True)
    adapter_key = fields.Char()
    hidden_from_client = fields.Boolean()
    retired_into = fields.Many2one('pb.cs.question', ondelete='restrict')
    bank_key = fields.Char(index=True)
    band = fields.Selection([('files', 'From your files'), ('usual', 'Usual choice ready'),
                             ('own', 'Your answer'), ('later', 'Can wait')],
                            required=True, default='own', string='Question group')
    fill_source = fields.Selection([('basics', 'Company basics'), ('people', 'People'),
                                    ('calendar', 'Calendar'), ('shifts', 'Shifts'),
                                    ('pay', 'Pay'), ('handbook', 'Handbook')], string='Answer source')
    answer_hint = fields.Text(translate=True)
    editor = fields.Selection([('shifts', 'Shifts'), ('late', 'Late arrivals'), ('payday', 'Pay day')])
    process_key = fields.Char(index=True)
    applies_to_id = fields.Many2one('pb.cs.area', ondelete='restrict')
    _bank_key_once = models.Constraint('unique(bank_key)', 'Each catalogue question needs its own place.')

    def _answer_band(self):
        """Client heading and order within a topic. Keep the full band on the Plan."""
        self.ensure_one()
        if self.band == 'files':
            return ('files', 0) if self.bank_key in START_KEYS else ('own', 1)
        if self.band == 'usual':
            return 'own', 2
        if self.band == 'own':
            return 'own', 3
        return 'later', 4

    def _answer_order(self):
        band, rank = self._answer_band()
        return band == 'later', self.area_id.sequence, self.area_id.id, rank, self.sequence, self.id

    def _unavailable_paths(self):
        paths = self.filtered('process_key')
        if not paths or 'biz.approval.process' not in self.env:
            return paths
        available = set(self.env['biz.approval.process'].sudo().search([
            ('key', 'in', paths.mapped('process_key')), ('covered_by_key', '=', False)
        ]).filtered('connected').mapped('key'))
        return paths.filtered(lambda q: q.process_key not in available)

    @api.model
    def _in_plan(self, plan, areas, *, enabled=None):
        questions = self.search([('area_id', 'in', areas.ids), ('retired_into', '=', False),
                                 ('hidden_from_client', '=', False)])
        questions -= questions._unavailable_paths()
        if enabled is None:
            enabled = plan.area_ids.filtered('enabled').area_id
        return questions._for_topics(areas, enabled=enabled)

    def _for_topics(self, topics, *, enabled=None):
        # Editing lists all topics, but approval paths follow the enabled ones.
        if enabled is None:
            enabled = topics
        return self.filtered(lambda q: q.area_id in topics and (
            not q.process_key or not q.applies_to_id or q.applies_to_id in enabled))


class SetupContact(models.Model):
    _name = 'pb.cs.contact'
    _description = 'Set-up contact'
    _order = 'id'

    plan_id = fields.Many2one('pb.cs.plan', required=True, ondelete='cascade', index=True)
    name = fields.Char(required=True)
    email = fields.Char(required=True)
    user_id = fields.Many2one('res.users', ondelete='restrict', copy=False)
    invited_at = fields.Datetime(readonly=True, copy=False)
    _email_once = models.Constraint('unique(plan_id, email)', 'This person is already on the plan.')
    _user_once = models.Constraint('unique(user_id)', 'Each client sign-in belongs to one plan.')

    def write(self, vals):
        from .access import _administrator, _different, _scheduled
        if (self.env['pb.cs.plan']._client_apply_on() and {'email', 'user_id'}.intersection(vals)
                and not _administrator(self.env) and any(_different(c, vals, {'email', 'user_id'}) for c in self.sudo())):
            if _scheduled(self.env):
                _logger.warning('Skipped a scheduled set-up contact change.')
                return False
            raise AccessError(self.env._('Only a Payobook administrator can change the sign-in details of a set-up contact.'))
        return super().write(vals)

    def _make_sign_in(self, destination):
        from .access import _INVITATION
        self.ensure_one()
        users = self.env['res.users'].sudo().with_context({}, no_reset_password=True, _cs_invitation=_INVITATION)
        if self.user_id or users.with_context(active_test=False).search_count([('login', '=ilike', self.email)], limit=1):
            raise UserError(self.env._('This email already has a sign-in. Use a separate email for client set-up.'))
        base = self.plan_id._site_url()
        group = self.env.ref('pb_client_setup.group_cs_client')
        company = self.plan_id.company_id
        user = users.create({'login': self.email, 'email': self.email, 'name': self.name,
                             'company_id': company.id, 'company_ids': [Command.set(company.ids)],
                             'group_ids': [Command.set(group.ids)], 'lang': self.env.lang})
        if not user.share or user._has_group('base.group_user'):
            raise ValidationError(self.env._('The restricted sign-in could not be created.'))
        super().write({'user_id': user.id})
        partner = user.partner_id.with_context(_cs_invitation=_INVITATION)
        partner.signup_prepare(signup_type='signup')
        path = partner.with_context(relative_url=True)._get_signup_url_for_action(url=destination)[partner.id]
        return base + path


class PlanArea(models.Model):
    _name = 'pb.cs.plan.area'
    _description = 'Topic in a set-up plan'
    _order = 'id'

    plan_id = fields.Many2one('pb.cs.plan', required=True, ondelete='cascade', index=True)
    area_id = fields.Many2one('pb.cs.area', required=True, ondelete='restrict')
    enabled = fields.Boolean()
    review_round = fields.Integer(copy=False, default=0)
    owner_id = fields.Many2one('pb.cs.contact', ondelete='restrict')
    _area_once = models.Constraint('unique(plan_id, area_id)', 'A topic can appear only once in a plan.')

    @api.constrains('plan_id', 'area_id', 'enabled', 'owner_id')
    def _check_scope(self):
        for row in self:
            if row.area_id.fixed and not row.enabled:
                raise ValidationError(self.env._('This topic is always needed.'))
            if row.owner_id and row.owner_id.plan_id != row.plan_id:
                raise ValidationError(self.env._('Choose a person on this plan.'))


class SetupPlan(models.Model):
    _name = 'pb.cs.plan'
    _description = 'Client set-up plan'
    _rec_name = 'company_id'

    company_id = fields.Many2one('res.company', required=True, ondelete='cascade', index=True)
    mode = fields.Selection([('client', 'The client'), ('analyst', 'Our analyst')], required=True, default='client')
    apply_mode = fields.Selection([
        ('team', 'Our team checks everything'),
        ('everyday', 'Client applies everyday settings'),
        ('all', 'Client applies everything'),
    ], required=True, default='team', copy=False)
    apply_mode_user_id = fields.Many2one('res.users', ondelete='restrict', copy=False)
    apply_mode_date = fields.Datetime(copy=False)
    apply_contact_id = fields.Many2one('pb.cs.contact', ondelete='restrict', copy=False)
    apply_account_id = fields.Many2one('res.users', ondelete='restrict', copy=False, index=True)
    apply_identity = fields.Json(copy=False)
    apply_password_mark = fields.Char(groups='base.group_system', copy=False, exportable=False, prefetch=False)
    apply_link_hash = fields.Char(groups='base.group_system', copy=False, exportable=False, prefetch=False, index=True)
    apply_pending_mode = fields.Char(copy=False)
    apply_link_deadline = fields.Datetime(copy=False)
    apply_link_attempts = fields.Integer(copy=False)
    apply_failures = fields.Json(copy=False, groups='base.group_system')
    apply_confirmed_at = fields.Datetime(copy=False)
    apply_login_epoch = fields.Integer(string='Client permission record', copy=False, prefetch=False, groups='base.group_system')
    apply_reset_reason = fields.Char(copy=False)
    apply_reset_name = fields.Char(copy=False)
    analyst_id = fields.Many2one('res.users', ondelete='restrict')
    notified_analyst_id = fields.Many2one('res.users', ondelete='set null', copy=False)
    main_contact_id = fields.Many2one('pb.cs.contact', ondelete='restrict')
    contact_ids = fields.One2many('pb.cs.contact', 'plan_id')
    area_ids = fields.One2many('pb.cs.plan.area', 'plan_id')
    omitted_ids = fields.Many2many('pb.cs.question', string='Questions left out')
    _company_once = models.Constraint('unique(company_id)', 'This company already has a set-up plan.')

    @api.model
    def _client_apply_on(self, *, after_load=False, refresh=False):
        # Only the final registry hook runs on the complete schema before
        # ready is set. Never take this decision from the request context.
        if not (self.env.registry.ready or after_load):
            return False
        # Group changes during user creation repeatedly clear the framework's
        # stable cache, including get_param. Remember only OFF for this
        # transaction. Parameter edits refresh it and rollback clears it.
        cache = self.env.cr.cache
        if refresh or after_load:
            cache.pop(_SWITCH_OFF, None)
        elif _SWITCH_OFF in cache:
            return False
        if self.env['ir.config_parameter'].sudo().get_param('pb_client_setup.client_apply') == '1':
            return True
        cache[_SWITCH_OFF] = True
        return False

    def _register_hook(self):
        if not self._client_apply_on(after_load=True):
            return super()._register_hook()
        result = super()._register_hook()
        self._end_ineligible_applications(after_load=True)
        return result

    @api.model
    def _site_url(self):
        # Website editors control the website domain. Only the system URL
        # may receive a credential, including when the link is copied.
        base = self.env['ir.config_parameter'].sudo().get_param('web.base.url', '').rstrip('/')
        try:
            url = urlsplit(base)
            if (url.scheme not in ('http', 'https') or not url.hostname or url.username is not None
                    or url.query or url.fragment or '\\' in base or any(c.isspace() for c in base)):
                raise ValueError()
            url.port  # Validate the optional port.
        except ValueError:
            raise UserError(self.env._('Ask your administrator to check the site address.')) from None
        return base

    @api.model
    def _apply_staff_logins(self):
        users = self.env['res.users'].sudo().with_context({})
        system = users.env.ref('base.group_system')
        domain = [('active', '=', True), ('group_ids', 'not in', system.all_implied_by_ids.ids)]
        rules = users.env['ir.model.access'].search([
            ('active', '=', True), ('perm_write', '=', True),
            ('model_id.model', 'in', ['ir.ui.view', 'ir.asset', 'mail.template', 'ir.actions.server'])])
        # A rule without a group gives everyone the right to edit.
        if not any(not rule.group_id for rule in rules):
            editors = rules.group_id
            for key in ('website.group_website_designer', 'website.group_website_restricted_editor',
                        'mail.group_mail_template_editor'):
                group = users.env.ref(key, raise_if_not_found=False)
                if group:
                    editors |= group
            domain.extend(['|', ('share', '=', False), ('group_ids', 'in', editors.all_implied_by_ids.ids)])
        return users.search(domain)

    @api.model
    def _address_kept(self):
        value = self.env['ir.config_parameter'].sudo().get_param('web.base.url.freeze', '')
        return value.strip().lower() in ('1', 'true', 'yes', 'on')

    @api.model
    def _client_apply_site_ok(self, *, after_load=False):
        if not self._client_apply_on(after_load=after_load):
            return False, 'switch'
        if self._is_live():
            return False, 'live'
        if self._apply_staff_logins():
            return False, 'staff'
        if not self._address_kept():
            return False, 'address'
        return True, ''

    @api.model
    def _end_ineligible_applications(self, *, after_load=False):
        ok, reason = self._client_apply_site_ok(after_load=after_load)
        if ok or reason == 'switch':
            return
        # On a normal edit lock even team plans so concurrent grants retry.
        # Registry loading only needs outstanding links and existing grants.
        domain = ['|', ('apply_mode', '!=', 'team'), ('apply_pending_mode', '!=', False)] if after_load else []
        for plan in self.sudo().with_context({}).search(domain, order='id'):
            plan._lock_for_change()
            plan._revoke_application(reason, fields.Date.to_string(fields.Date.today()))

    def _site_refusal(self, reason):
        if reason == 'staff':
            count = len(self._apply_staff_logins())
            if count == 1:
                return self.env._('Only administrators can have staff logins while the client applies answers. There is 1 other staff login. Check the list or let the team apply answers.')
            return self.env._('Only administrators can have staff logins while the client applies answers. There are %(count)s other staff logins. Check the list or let the team apply answers.', count=count)
        if reason == 'address':
            return self.env._('Check the site address and choose “Keep this address” first.')
        if reason == 'live':
            return self.env._('Make changes to live settings in Settings.')
        return self.env._('This is not available on this site yet.')

    def _keep_site_address(self, address):
        self.ensure_one()
        self._lock_for_change()
        params = self.env['ir.config_parameter'].sudo()
        # Do not freeze an address different from the one the admin saw.
        params.flush_model(['key', 'value'])
        self.env.cr.execute("SELECT value FROM ir_config_parameter WHERE key = 'web.base.url' FOR UPDATE")
        current = self.env.cr.fetchone()
        if not current or current[0].rstrip('/') != address or address != self._site_url():
            raise UserError(self.env._('The site address changed. Open the plan again to check it.'))
        if not self._address_kept():
            params.set_param('web.base.url.freeze', 'True')
            self.env['pb.settings.source'].with_context({}).sudo().create(dict(
                company_id=self.company_id.id, step_ref='client_setup/apply_mode', origin='manual',
                author_id=self.env.uid, answered_on=fields.Date.today(),
                reader_group_id=self.env.ref('base.group_system').id,
                sentence=self.env._('%(name)s chose to keep %(address)s for links in emails.',
                                    name=self.env.user.name, address=address)))
        return self._snapshot()

    @api.model
    def default_get(self, fields_list):
        values = super().default_get(fields_list)
        for key in _SECRET_FIELDS:
            values.pop(key, None)
        return values

    def _read_format(self, fnames, load='_classic_read'):
        # Even an administrator's generic page read gets no credential mark.
        rows = super()._read_format(fnames, load=load)
        for key in _SECRET_FIELDS.intersection(fnames):
            for row in rows:
                row[key] = False
        return rows

    def _export_rows(self, fields, *, _is_toplevel_call=True):
        if any(path and path[0] in _SECRET_FIELDS for path in fields):
            raise AccessError(self.env._('This sign-in check cannot be exported.'))
        return super()._export_rows(fields, _is_toplevel_call=_is_toplevel_call)

    @api.model_create_multi
    def create(self, vals_list):
        if any(_CONFIRMATION.keys() & vals.keys() or 'apply_password_mark' in vals
               or vals.get('apply_mode', 'team') != 'team' or vals.get('apply_mode_user_id')
               or vals.get('apply_mode_date') or vals.get('apply_contact_id') or vals.get('apply_reset_reason')
               or vals.get('apply_account_id') or vals.get('apply_identity') or vals.get('apply_reset_name')
               for vals in vals_list):
            raise AccessError(self.env._('Only an administrator can choose who applies answers.'))
        return super().create([dict(vals, **_CONFIRMATION, apply_mode='team', apply_mode_user_id=False, apply_mode_date=False,
                                    apply_contact_id=False, apply_reset_reason=False, apply_reset_name=False,
                                    apply_account_id=False, apply_identity=False)
                               for vals in vals_list])

    def write(self, vals):
        if _CONFIRMATION.keys() & vals.keys() or {'apply_mode', 'apply_mode_user_id', 'apply_mode_date', 'apply_contact_id',
                'apply_reset_reason', 'apply_reset_name', 'apply_account_id', 'apply_identity',
                'apply_password_mark'}.intersection(vals):
            raise AccessError(self.env._('Only an administrator can choose who applies answers.'))
        if not self._client_apply_on() or not {'mode', 'main_contact_id'}.intersection(vals):
            return super().write(vals)
        self.check_access('write')
        for plan in self.sorted('id'):
            plan._lock_for_change()
            reason = False
            if 'main_contact_id' in vals and (vals['main_contact_id'] or False) != plan.main_contact_id.id:
                reason = 'contact'
            elif 'mode' in vals and vals['mode'] != plan.mode:
                reason = 'mode'
            if reason:
                # A manager may change the plan, but only this fixed reset
                # may clear the administrator-only field with elevated rights.
                plan._revoke_application(reason)
            super(SetupPlan, plan).write(vals)
        return True

    def _reset_application_values(self, reason, name=False):
        self._log_apply_mode('team', reason)
        return dict(**_CONFIRMATION, apply_mode='team', apply_contact_id=False, apply_mode_user_id=False,
                    apply_mode_date=False, apply_reset_reason=reason, apply_reset_name=name,
                    apply_account_id=False, apply_identity=False, apply_password_mark=False)

    def _revoke_application(self, reason, name=False):
        self.ensure_one()
        if self.apply_mode != 'team' or self.apply_pending_mode:
            super(SetupPlan, self.sudo()).write(self._reset_application_values(reason, name))

    def _switch_off_application(self):
        # The dormant plan retains only its last selection. Remove every part
        # of the grant now, including pending links, and record the reset once.
        self.ensure_one()
        values = self._reset_application_values('switch')
        values.pop('apply_mode')
        super(SetupPlan, self.sudo()).write(values)

    def _finish_switch_reset(self):
        # A later confirmation must never be touched by an old callback.
        for plan in self.exists():
            if plan.apply_reset_reason == 'switch' and plan.apply_mode != 'team':
                plan._lock_for_change()
                super(SetupPlan, plan).write({'apply_mode': 'team'})

    @api.model
    def _password_plans(self, ids, *, lock=True):
        plans = self.sudo().with_context({}).search([
            ('apply_mode', '!=', 'team'), ('apply_account_id', 'in', ids)], order='id')
        if lock:
            for plan in plans:
                plan._lock_for_change()
        return plans

    @api.model
    def _password_changed(self, ids):
        for plan in self._password_plans(ids):
            if not plan._password_matches():
                plan._revoke_application('password')

    def _password_mark(self, user, *, lock=False):
        user.ensure_one()
        # Never load the stored password into a record, log or page.
        query = 'SELECT password FROM res_users WHERE id = %s'
        if lock:
            query += ' FOR SHARE'
        self.env.cr.execute(query, [user.id])
        row = self.env.cr.fetchone()
        return tools.hmac(self.sudo().env, 'client-setup-password', row[0]) if row and row[0] else False

    def _password_matches(self, *, lock=False):
        self.ensure_one()
        mark = self.sudo().apply_password_mark
        current = self._password_mark(self.apply_account_id, lock=lock) if self.apply_account_id else False
        return bool(mark and current and compare_digest(mark, current))

    def _restamp_password(self):
        self.ensure_one()
        mark = self._password_mark(self.apply_account_id)
        if mark:
            super(SetupPlan, self.sudo()).write({'apply_password_mark': mark})
        else:
            self._revoke_application('password')

    def _password_refusal(self, *, locked=False):
        self.ensure_one()
        if self.apply_mode != 'team' and self.apply_account_id and not self._password_matches(lock=locked):
            if not locked:
                self._lock_for_change()
            self._revoke_application('password')
        if self.apply_reset_reason in ('attempts', 'daily'):
            return self._reset_explanation(self.apply_reset_reason)
        if self.apply_reset_reason == 'password':
            return self.env._('Your password changed. For your safety, the Payobook team must switch this on again.')
        return ''

    @api.model
    def _account_changed(self, field, ids):
        # sudo retains the desk operator's uid. Do not trust flags in the
        # caller's context or mistake a privileged write for an administrator.
        if not self._client_apply_on() or not ids:
            return
        plans = self.with_context({}, active_test=False).sudo()
        actor = plans.env.user
        if (not actor._has_group('base.group_user') or actor._has_group('base.group_system')
                or plans._is_live()):
            return
        for plan in plans.search([('apply_account_id', '!=', False), (field, 'in', ids)], order='id'):
            plan._lock_for_change()
            plan._revoke_application('account', actor.name)

    def _contact_identity(self):
        self.ensure_one()
        user = self.main_contact_id.sudo().user_id
        if (not user or not user.active or not user.share or not user._has_group('pb_client_setup.group_cs_client')
                or user.company_id != self.company_id):
            return False
        email = email_normalize(user.partner_id.email or '')
        return dict(login=user.login, partner=user.partner_id.id, email=email) if email else False

    def _identity_matches(self):
        return bool(not self.apply_reset_reason and self.apply_account_id
                    and self.apply_account_id == self.main_contact_id.user_id
                    and self.apply_identity and self.apply_identity == self._contact_identity())

    def _pause_application(self):
        # The controller catches the refusal. Keep this pause outside the
        # setting savepoint so restoring the old address cannot revive a grant.
        if self.apply_reset_reason != 'identity':
            super().write({'apply_reset_reason': 'identity'})

    def _application_admin(self, *, pending=False):
        self.ensure_one()
        if not self._client_apply_on():
            return
        user = self.apply_mode_user_id
        if ((not pending and (self.apply_mode == 'team' or not self.apply_confirmed_at))
                or not self.apply_contact_id or self.apply_contact_id != self.main_contact_id
                or not self.apply_mode_date or not user or not user.active or user.share
                or self.company_id not in user.company_ids or not self._identity_matches()):
            return
        admin = self.with_context({}, allowed_company_ids=self.company_id.ids, lang=self.env.lang).with_user(user.id)
        if (not admin.env.su and admin.env.user.has_group('base.group_user')
                and admin.env.user.has_group('base.group_system')):
            return admin

    def _application_notice(self):
        if not self.env.user.has_group('base.group_system'):
            return ''
        if self.apply_pending_mode and not self._identity_matches():
            return self.env._("Client applying is paused because the main contact's sign-in changed. Check the email and choose again.")
        if self.apply_pending_mode:
            return self.env._('Waiting for %(name)s to confirm (link sent %(sent)s, valid until %(until)s)',
                              name=self.main_contact_id.name, sent=format_datetime(self.env, self.apply_mode_date),
                              until=format_datetime(self.env, self.apply_link_deadline))
        if self.apply_reset_reason in ('staff', 'address'):
            return self._reset_explanation(self.apply_reset_reason, self.apply_reset_name)
        if self.apply_reset_reason in ('password', 'live', 'attempts', 'daily', 'tries', 'switch'):
            return self._reset_explanation(self.apply_reset_reason)
        if self.apply_reset_reason == 'account':
            return self.env._("Client applying was switched off because the main contact's sign-in was changed by %(name)s. Choose it again.",
                              name=self.apply_reset_name)
        if self.apply_reset_reason == 'contact':
            return self.env._('Client applying was switched off because the main contact changed. Choose it again.')
        if self.apply_reset_reason == 'mode':
            return self.env._('Client applying was switched off because who answers changed. Choose it again.')
        if self.apply_mode == 'team':
            return ''
        if not self.apply_contact_id or self.apply_contact_id != self.main_contact_id:
            return self.env._('Client applying was switched off because the main contact changed. Choose it again.')
        if not self._identity_matches():
            return self.env._("Client applying is paused because the main contact's sign-in changed. Check the email and choose again.")
        name = self.apply_mode_user_id.name or self.env._('The previous administrator')
        if not self._application_admin() or not self.apply_mode_date:
            return self.env._('Client applying is paused: %(name)s can no longer change settings. Choose the setting again to take over.',
                              name=name)
        confirmed = self.env._('On since %(date)s, confirmed by %(name)s',
                               date=format_datetime(self.env, self.apply_confirmed_at), name=self.main_contact_id.name)
        return confirmed + '. ' + self.env._('Switched on by %(name)s on %(date)s. The client can turn on what %(name)s can turn on. Main contact: %(contact)s, %(email)s.',
                          name=name, contact=self.main_contact_id.name, email=self.apply_identity['email'],
                          date=format_date(self.env, fields.Datetime.context_timestamp(
                              self, self.apply_mode_date).date()))

    def _apply_target(self):
        contact = self.main_contact_id
        user = contact.sudo().user_id
        return [contact.id, user.partner_id.email or contact.email, user.id, user.login, user.partner_id.id]

    def _set_apply_mode(self, value, target):
        self.ensure_one()
        if self.env.user.share or not self.env.user.has_group('base.group_system'):
            raise AccessError(self.env._('Only an administrator can choose who applies answers.'))
        modes = dict(self._fields['apply_mode']._description_selection(self.env))
        if not isinstance(value, str) or value not in modes:
            raise UserError(self.env._('Choose who turns answers into settings.'))
        self.check_access('write')
        self._lock_for_change()
        enabled = value != 'team'
        if enabled:
            ok, reason = self._client_apply_site_ok()
            if not ok:
                raise UserError(self._site_refusal(reason))
        uid = self.env.uid if enabled else False
        if enabled and not self.main_contact_id:
            raise UserError(self.env._('Add the main contact first.'))
        if not isinstance(target, list) or len(target) != 5 or (
                self.main_contact_id and type(target[0]) is not int) or target != self._apply_target():
            raise UserError(self.env._('The main contact changed. Check and choose again.'))
        identity = self._contact_identity() if enabled else False
        if enabled and not identity:
            raise UserError(self.env._('Check the main contact’s email and invite them before switching this on.'))
        account = self.main_contact_id.user_id.sudo()
        mark = self._password_mark(account, lock=True) if enabled else False
        if enabled and (not mark or not account.login_date):
            raise UserError(self.env._('Ask %(name)s to sign in once first. Then switch this on.',
                                       name=self.main_contact_id.name))
        if not enabled:
            self._revoke_application(False)
            return
        if self.mode != 'client':
            raise UserError(self.env._('Your analyst is filling in this plan.'))
        base = self._site_url()
        raw = secrets.token_urlsafe(32)
        now = fields.Datetime.now()
        values = dict(_CONFIRMATION, apply_pending_mode=value, apply_mode_user_id=uid,
                      apply_mode='team', apply_contact_id=self.main_contact_id.id,
                      apply_mode_date=now, apply_account_id=account.id, apply_identity=identity,
                      apply_password_mark=False, apply_reset_reason=False, apply_reset_name=False,
                      apply_link_hash=hashlib.sha256(raw.encode()).hexdigest(),
                      apply_link_deadline=now + timedelta(hours=72))
        super().write(values)
        link = base + '/client-setup/confirm/' + raw
        try:
            with self.env.cr.savepoint():
                self.with_context(lang=account.lang or self.env.lang)._mail_confirmation(link)
        except Exception:
            # Copy link must still work when mail is unavailable.
            _logger.warning('Could not prepare the client confirmation email.')
        return link

    def _mail_confirmation(self, link):
        # Deliver after commit without a mail queue, template or message record.
        servers = self.env['ir.mail_server'].sudo().with_context({})
        sender = self.company_id.email or self.env.user.email or servers._get_default_from_address()
        server, sender = servers._find_mail_server(sender)
        if not sender or (server and server.smtp_debug) or (not server and not tools.config.get('smtp_server')):
            return
        message = EmailMessage()
        message['Message-ID'] = make_msgid()
        message['From'] = sender
        message['To'] = self.apply_identity['email']
        message['Subject'] = self.env._('Confirm your permission to change settings')
        message.set_content(self.env._('Choose a new password within 72 hours to start changing settings for %(company)s.',
                                        company=self.company_id.name) + '\n\n' + link)
        registry, uid, server_id = self.env.registry, self.env.uid, server.id if server else None

        @self.env.cr.postcommit.add
        def deliver():
            try:
                with registry.cursor() as cr:
                    servers = api.Environment(cr, uid, {})['ir.mail_server'].sudo()
                    if not server_id:
                        servers.send_email(message, smtp_server=tools.config.get('smtp_server'))
                    elif servers.search_count([('id', '=', server_id), ('smtp_debug', '=', False)]):
                        servers.send_email(message, mail_server_id=server_id)
            except Exception:
                _logger.warning('Could not send the client confirmation email.')

    @api.model
    def _confirmation_plan(self, token, session_uid=None, *, lock=False):
        plans = self.sudo().with_context({}, lang=self.env.lang)
        if not self._client_apply_on() or not isinstance(token, str) or not re.fullmatch(r'[A-Za-z0-9_-]{43}', token):
            return plans.browse()
        digest = hashlib.sha256(token.encode()).hexdigest()
        plan = plans.search([('apply_link_hash', '=', digest)], limit=1)
        if plan and lock:
            plan._lock_for_change()
        if (not plan or not compare_digest(plan.apply_link_hash or '', digest)
                or not plan.apply_link_deadline or plan.apply_link_deadline <= fields.Datetime.now()
                or plan.mode != 'client' or not plan._client_apply_site_ok()[0] or plan.apply_pending_mode not in ('all', 'everyday')
                or (session_uid and session_uid != plan.apply_account_id.id)
                or not plan._application_admin(pending=True)):
            return plans.browse()
        return plan

    @api.model
    def _new_password_ok(self, account, password, repeat):
        if (not isinstance(password, str) or password != repeat or password.strip() != password
                or not 8 <= len(password) <= 1024
                or password.casefold() in (account.login.casefold(), account.name.strip().casefold())):
            return False
        return not self._matches_stored_password(account, password)

    @api.model
    def _matches_stored_password(self, account, password):
        self.env.cr.execute('SELECT password FROM res_users WHERE id = %s FOR UPDATE', [account.id])
        current = self.env.cr.fetchone()[0]
        return bool(current and account._crypt_context().verify(password, current))

    @api.model
    def _confirm_application(self, token, session_uid, password, repeat, sign_in):
        plan = self._confirmation_plan(token, session_uid, lock=True)
        if not plan:
            return False
        user = plan.apply_account_id
        try:
            with self.env.cr.savepoint():
                if not plan._new_password_ok(user, password, repeat):
                    raise AccessDenied()
                contact = user.with_user(user).sudo()
                # While pending there is no active permission to preserve.
                contact._change_password(password)
                mark = plan._password_mark(user)
                if not mark or not plan._identity_matches():
                    raise AccessDenied()
                mode = plan.apply_pending_mode
                history = plan.with_user(user).sudo()._log_apply_mode(mode, 'confirmed')
                super(SetupPlan, plan).write(dict(_CONFIRMATION, apply_login_epoch=history.id,
                                                  apply_mode=mode, apply_password_mark=mark,
                                                  apply_confirmed_at=fields.Datetime.now()))
                sign_in(contact, password)
        except (AccessDenied, UserError):
            # Return a result so failed attempts survive the HTTP transaction.
            attempts = plan.apply_link_attempts + 1
            if attempts >= 5:
                plan._revoke_application('tries')
                return False
            super(SetupPlan, plan).write({'apply_link_attempts': attempts})
            return False
        return True

    def _verify_apply_password(self, person, password):
        self.ensure_one()
        error = self._password_refusal(locked=True)
        if error:
            raise UserError(error)
        user = person.user_id.with_user(person.user_id)
        try:
            if not isinstance(password, str) or not password or len(password) > 1024:
                raise AccessDenied()
            result = user._check_credentials(dict(type='password', login=user.login, password=password),
                                             {'interactive': True})
            if result.get('auth_method') != 'password' or result.get('uid') != user.id:
                raise AccessDenied()
        except AccessDenied:
            if self.apply_mode == 'team':
                raise UserError(self.env._('Check your password and try again.')) from None
            now = fields.Datetime.now()
            day = fields.Datetime.to_string(now - timedelta(hours=24))
            since = fields.Datetime.to_string(now - timedelta(minutes=15))
            failures = [t for t in self.apply_failures or [] if t > day]
            failures.append(fields.Datetime.to_string(now))
            recent = sum(t > since for t in failures)
            if recent >= 5 or len(failures) >= 10:
                reason = 'attempts' if recent >= 5 else 'daily'
                self._revoke_application(reason)
                raise UserError(self._reset_explanation(reason)) from None
            super().write({'apply_failures': failures})
            if recent == 4 or len(failures) == 9:
                raise UserError(self.env._('One more incorrect password will turn off your permission.')) from None
            raise UserError(self.env._('Check your password and try again.')) from None

    def _reset_explanation(self, reason, ended=None):
        if reason in ('staff', 'address'):
            date = format_date(self.env, fields.Date.to_date(ended) if ended else fields.Date.today())
            if reason == 'staff':
                return self.env._('On %(date)s, someone other than an administrator got a staff login. Your team now checks and applies answers.', date=date)
            return self.env._('The site address was unlocked on %(date)s. Your team now checks and applies answers.', date=date)
        if reason == 'switch':
            return self.env._('Client permission ended because the site switch was turned off.')
        if reason == 'daily':
            return self.env._('Ten incorrect passwords in 24 hours. Ask the Payobook team to switch this on again.')
        if reason == 'attempts':
            return self.env._('Five incorrect passwords. Ask the Payobook team to switch this on again.')
        if reason == 'tries':
            return self.env._('This link was cancelled after five attempts. Send a new link.')
        if reason == 'password':
            return self.env._("The contact's password changed after this was switched on.")
        if reason == 'live':
            return self.env._('Client applying was switched off because the site went live.')
        return ''

    def _log_apply_mode(self, value, reason=None):
        modes = dict(self._fields['apply_mode']._description_selection(self.env))
        reason_text = self._reset_explanation(reason)
        if reason == 'confirmed':
            reason_text = self.env._('Confirmed by %(name)s with permission from %(admin)s.',
                                     name=self.main_contact_id.name, admin=self.apply_mode_user_id.name)
        return self.env['pb.settings.source'].with_context({}).sudo().create(dict(
            company_id=self.company_id.id, step_ref='client_setup/apply_mode', origin='manual',
            author_id=self.env.uid, answered_on=fields.Date.today(),
            reader_group_id=self.env.ref('base.group_system').id,
            sentence=self.env._('Changed from “%(old)s” to “%(new)s”.',
                                old=modes[self.apply_mode], new=modes[value]) + (' ' + reason_text if reason_text else '')))

    @api.constrains('main_contact_id', 'analyst_id', 'company_id')
    def _check_people(self):
        for plan in self:
            if plan.main_contact_id and plan.main_contact_id.plan_id != plan:
                raise ValidationError(self.env._('Choose a person on this plan.'))
            if plan.analyst_id and (plan.analyst_id.share or not plan.analyst_id.active
                                    or plan.company_id not in plan.analyst_id.company_ids):
                raise ValidationError(self.env._('Choose a member of staff who can work in this company.'))

    @api.model
    def _can_manage_plan(self):
        user = self.env.user
        return user.has_group('base.group_system') or (
            not user.share and user.has_group('base.group_user')
            and user.has_group('pb_client_setup.group_cs_manager'))

    @api.model
    def _admin_plan(self, *, edit=False):
        if not self._can_manage_plan():
            raise AccessError(self.env._('Ask a Client Set-up Manager to open this plan.'))
        # Validate the caller's company before elevating only the plan operation.
        # No generic write ACL on plans, contacts, answers or settings.
        company = self.env.company
        if not self.env.user.has_group('base.group_system'):
            self = self.with_context({'allowed_company_ids': [company.id], 'lang': self.env.lang}).sudo()
        plan = self.search([('company_id', '=', company.id)], limit=1)
        if edit and self._is_live():
            raise UserError(self.env._('Make changes to live settings in Settings.'))
        if not plan:
            try:
                with self.env.cr.savepoint():
                    plan = self.create({'company_id': company.id})
            except UniqueViolation as error:
                if error.diag.constraint_name != 'pb_cs_plan_company_once':
                    raise
                # The winning insert may be newer than this request's snapshot.
                raise ConcurrencyError('A set-up plan was opened concurrently.') from error
        missing = self.env['pb.cs.area'].search([]) - plan.area_ids.area_id
        if missing:
            plan._lock_for_change()
            self.env['pb.cs.plan.area'].create([{'plan_id': plan.id, 'area_id': area.id,
                                                'enabled': area.fixed or area.selected_by_default} for area in missing])
        return plan

    @api.model
    def _is_live(self):
        return bool(self.env['ir.config_parameter'].sudo().get_param('pb_settings.live'))

    def _lock_for_change(self):
        # With repeatable reads a concurrent change now retries the entire request.
        self.ensure_one()
        self.env.cr.execute('UPDATE pb_cs_plan SET id = id WHERE id = %s', [self.id])

    def _question_counts(self, selected):
        can_wait = sum(q._answer_band()[0] == 'later' for q in selected)
        count = len(selected) - can_wait
        if not self._is_live():
            count -= max(0, len(selected.filtered(lambda q: q.adapter_key == 'approval_path')) - 1)
        return count, can_wait

    def _topics(self, contact=None, *, editing=False):
        self.ensure_one()
        areas = self.area_ids.sorted(lambda row: (row.area_id.sequence, row.id))
        if not editing:
            areas = areas.filtered('enabled')
        questions = (self.env['pb.cs.question']._in_plan(self, areas.area_id) if editing
                     else self._question_scope(contact))
        if editing:
            questions -= self._unavailable_questions(questions)
        if contact and not editing and contact != self.main_contact_id:
            areas = areas.filtered(lambda row: (self.mode == 'client' and row.owner_id == contact)
                                   or row.area_id in questions.area_id)
        omitted = set(self.omitted_ids.ids)
        grouped = questions.grouped('area_id')
        approvals = self.env.ref('pb_client_setup.area_approvals')
        topics = []
        for row in areas:
            area = row.area_id
            items = grouped.get(area, questions.browse())
            selected = items.filtered(lambda item: item.id not in omitted)
            count, can_wait = (len(selected), 0) if editing else self._question_counts(selected)
            owner = self.analyst_id if self.mode == 'analyst' else row.owner_id
            topic = {'id': area.id, 'name': area.name, 'description': area.description, 'icon': area.icon,
                     'count': count, 'can_wait': can_wait, 'approvals': area == approvals,
                     'paths': len(selected.filtered('process_key')),
                     'owner': owner.name or '', 'enabled': row.enabled}
            if editing:
                topic.update(fixed=area.fixed, owner_id=row.owner_id.id,
                             questions=[{'id': q.id, 'name': q.name, 'example': q.example, 'detail': q.detail,
                                         'band': q.band, 'removed': q.id in omitted} for q in items])
            topics.append(topic)
        return topics

    def _welcome(self, contact):
        self.ensure_one()
        if not contact or contact.plan_id != self:
            raise AccessError(self.env._('This invitation is not available.'))
        topics = self._topics(contact)
        return {**self._welcome_progress(contact), 'has_upload': self._has_start_files(), 'checks': contact == self.main_contact_id, 'name': contact.name.split()[0], 'company': self.company_id.name, 'topics': topics,
                'total': sum(t['count'] for t in topics), 'paths': sum(t['paths'] for t in topics)}

    @api.model
    def read_plan(self):
        user = self.env.user
        if not self._can_manage_plan() and not user.share and user.has_group('pb_client_setup.group_cs_viewer'):
            company = self.env.company
            plan = self.sudo().search([('company_id', '=', company.id)], limit=1)
            topics = [{'id': row.id, 'name': row.area_id.name, 'enabled': True,
                       'owner': (plan.analyst_id if plan.mode == 'analyst' else row.owner_id).name or '',
                       'questions': []} for row in plan.area_ids if row.enabled]
            preview = plan or self.sudo().new({'company_id': company.id})
            return {'company': company.name, 'readonly': True, 'topics': topics, **preview._set_snapshot()}
        plan = self._admin_plan()
        return plan._snapshot()

    def _journey(self, stage, person=None):
        steps = []
        if not person and self._can_manage_plan():
            steps.append(('plan', self.env._('Plan'), '/bizapp/client-setup-plan'))
        if not self._is_live():
            steps.append(('start', self.env._('Start pack'), '/client-setup/start'))
        steps.extend([
            ('answers', self.env._('My answers') if person else self.env._('Answers'), '/client-setup/answers'),
            ('files', self.env._('Files') if person else self.env._('Requirements'), '/client-setup/requirements'),
        ])
        if person:
            steps.append(('document', self.env._('Review answers'), '/client-setup/requirements?view=document'))
        else:
            steps.append(('configure', self.env._('Configure'), '/bizapp/client-setup-review'))
        if not person or person == self.main_contact_id:
            steps.append(('checks', self.env._('Check examples'), '/client-setup/checks'))
        index = [key for key, _, _ in steps].index(stage)
        links = [dict(label=label, url=url, current=key == stage, number=i + 1)
                 for i, (key, label, url) in enumerate(steps)]
        return dict(steps=links, previous=links[index - 1] if index else None,
                    following=links[index + 1] if index + 1 < len(links) else None)

    def _snapshot(self):
        self.ensure_one()
        topics = self._topics(editing=True)
        if self._is_live():
            self._live_topics(topics)
        # Keep the editable list complete. Its headline follows the client's openable questions.
        welcome = self._welcome(self.main_contact_id) if self.main_contact_id else False
        visible = welcome['topics'] if welcome else self._topics()
        editable = not self._is_live() and self.env.user.has_group('base.group_system')
        if editable and self._client_apply_on() and self.apply_mode != 'team' and self._identity_matches():
            self._password_refusal()
        return {**self._set_snapshot(editable=editable), 'journey': self._journey('plan'),
                'company': self.company_id.name, 'live': self._is_live(), 'mode': self.mode,
                **self._application_snapshot(editable),
                'analyst': self.analyst_id.name or '',
                'topics': topics, 'main': self.main_contact_id.id,
                'people': [{'id': c.id, 'name': c.name, 'sent': bool(c.invited_at),
                            'email': (c.user_id.partner_id.email or c.email) if editable else ''}
                           for c in self.contact_ids],
                'welcome': welcome, 'total': sum(t['count'] for t in visible),
                'can_wait': sum(t['can_wait'] for t in visible)}

    def _recent_sign_in_change(self, contact):
        # The account's general write date also changes for unrelated reasons.
        # Mail tracking, where installed, can include edits made while OFF.
        since = fields.Datetime.now() - timedelta(days=30)
        dates = [contact.apply_sign_in_changed] if contact.apply_sign_in_changed else []
        user = contact.user_id
        for row, field in ((user, 'login'), (user.partner_id, 'email')):
            if not row or not getattr(row._fields[field], 'tracking', False):
                continue
            change = self.env['mail.tracking.value'].sudo().with_context({}).search([
                ('mail_message_id.model', '=', row._name), ('mail_message_id.res_id', '=', row.id),
                ('field_id.model', '=', row._name), ('field_id.name', '=', field),
                ('create_date', '>=', since)], order='create_date desc', limit=1)
            if change:
                dates.append(change.create_date)
        return max((date for date in dates if date >= since), default=False)

    def _application_snapshot(self, editable):
        if not self._client_apply_on():
            return {}
        checks = []
        site = {}
        if editable:
            ok, reason = self._client_apply_site_ok()
            site['apply_block'] = '' if ok else self._site_refusal(reason)
            if reason == 'staff':
                site['apply_staff'] = self._apply_staff_logins().ids
            try:
                site['apply_address'] = self._site_url()
                site['apply_frozen'] = self._address_kept()
            except UserError as error:
                site['apply_block'] = str(error)
        if editable and self.main_contact_id:
            contact = self.main_contact_id.sudo()
            current = contact.user_id.partner_id.email
            if current and email_normalize(current) != email_normalize(contact.email):
                checks.append(self.env._('The email on the plan is different. It is %(email)s.', email=contact.email))
            changed = self._recent_sign_in_change(contact)
            if changed:
                checks.append(self.env._('The email or sign-in changed on %(date)s. Check with the contact before sending a link.',
                                         date=format_datetime(self.env, changed)))
            elif contact.user_id:
                checks.append(self.env._('We cannot tell if the email or sign-in changed in the last 30 days. Check with the contact before sending a link.'))
        return {**site, 'apply_checks': checks, 'apply_mode': self.apply_mode, 'can_change_apply_mode': editable,
                'apply_notice': self._application_notice(),
                'apply_pending': self.apply_pending_mode if editable else False,
                'apply_target': self._apply_target() if editable else False,
                'apply_warning': self.env._('Anyone who can sign in as %(name)s will be able to change these settings. Switch it on only for a contact you trust, after checking this is their address: %(email)s.',
                                            name=self.main_contact_id.name, email=self._apply_target()[1])
                                 if editable and self.main_contact_id else '',
                'apply_contact': self.env._('Main contact: %(name)s, %(email)s', name=self.main_contact_id.name,
                                            email=self.main_contact_id.user_id.partner_id.email or self.main_contact_id.email)
                                 if editable and self.main_contact_id else ''}

    @api.model
    def change_plan(self, action, key=False, value=False):
        changing_set = action in ('apply_set', 'save_set', 'rename_set', 'delete_set')
        changing_mode = action in ('apply_mode', 'keep_address')
        if changing_mode and (self.env.user.share or not self.env.user.has_group('base.group_system')):
            raise AccessError(self.env._('Only an administrator can choose who applies answers.'))
        if changing_set and (self.env.user.share or not self.env.user.has_group('base.group_system')):
            raise AccessError(self.env._('Only an administrator can change question sets.'))
        if changing_mode and not self._client_apply_on():
            if action == 'keep_address' or value != 'team':
                raise UserError(self.env._('This is not available on this site yet.'))
            return self._admin_plan()._snapshot()
        plan = self._admin_plan(edit=changing_set or changing_mode)
        if action == 'keep_address':
            return plan._keep_site_address(key)
        if changing_mode:
            link = plan._set_apply_mode(value, key)
            page = plan._snapshot()
            if link:
                page['apply_link'] = link
                page['apply_host'] = urlsplit(link).netloc
            return page
        plan._lock_for_change()
        if changing_set:
            confirm = plan._change_set(action, key, value)
            return dict(plan._snapshot(), confirm_set=confirm)
        if action in ('include_area', 'assign'):
            row = plan.area_ids.filtered(lambda line: line.area_id.id == key)
            if not row:
                raise UserError(self.env._('This topic is not on the plan.'))
            if action == 'include_area':
                if value and not row.enabled and plan._is_live():
                    row.review_round += 1
                row.enabled = bool(value)
            else:
                person = plan.contact_ids.filtered(lambda contact: contact.id == value)
                if value and not person:
                    raise UserError(self.env._('Choose a person on this plan.'))
                row.owner_id = person
        elif action == 'review_area' and plan._is_live():
            plan._review_area(key)
        elif action == 'remind' and plan._is_live():
            plan._remind_people()
        elif action == 'include_question':
            question = plan.env['pb.cs.question'].search([('id', '=', key), ('area_id', 'in', plan.area_ids.area_id.ids)], limit=1)
            if not question or question not in plan.env['pb.cs.question']._in_plan(plan, plan.area_ids.area_id):
                raise UserError(self.env._('This question is not on the plan.'))
            plan.omitted_ids = [Command.unlink(key) if value else Command.link(key)]
        elif action == 'mode' and value in ('client', 'analyst'):
            plan.write({'mode': value, 'analyst_id': (plan.analyst_id or self.env.user).id if value == 'analyst' else False})
        elif action == 'analyst':
            plan.analyst_id = self.env['res.users'].search([('login', '=ilike', str(value).strip()),
                                                           ('share', '=', False), ('company_ids', 'in', plan.company_id.ids)], limit=1)
            if not plan.analyst_id:
                raise UserError(self.env._('Enter the work login of a staff member in this company.'))
        elif action == 'main':
            person = plan.contact_ids.filtered(lambda contact: contact.id == key)
            if not person:
                raise UserError(self.env._('Choose a person on this plan.'))
            plan.main_contact_id = person
        elif action == 'contact':
            name = str(key or '').strip()
            email = email_normalize(value or '')
            if not name or not email:
                raise UserError(self.env._('Enter a name and a valid work email.'))
            person = plan.env['pb.cs.contact'].create({'plan_id': plan.id, 'name': name, 'email': email})
            if not plan.main_contact_id:
                plan.main_contact_id = person
        else:
            raise UserError(self.env._('Please choose an action on the plan.'))
        return plan._snapshot()

    @api.model
    def send_invitations(self):
        plan = self._admin_plan()
        plan._lock_for_change()
        if not plan.main_contact_id:
            raise UserError(self.env._('Add the main contact first.'))
        topics = plan.area_ids.filtered('enabled')
        if plan.mode == 'client' and any(not row.owner_id for row in topics):
            raise UserError(self.env._('Choose a person for each selected topic.'))
        if not any(topic['count'] or topic['can_wait'] for topic in plan._topics()):
            raise UserError(self.env._('Add questions to the plan before sending it.'))
        people = plan.main_contact_id
        if plan.mode == 'client':
            people |= topics.owner_id
        for contact in people.filtered(lambda c: not c.invited_at):
            link = contact._make_sign_in('/client-setup')
            user = contact.user_id
            recipient = contact.with_context(lang=user.lang)
            welcome = plan.with_context(lang=user.lang)._welcome(recipient)
            body = Markup('<p>%s</p><p>%s</p><ul>%s</ul><p><a href="%s">%s</a></p>') % (
                self.env._('Hello %(name)s,', name=contact.name),
                self.env._('Please help set up Payobook for %(company)s. These are your topics:', company=plan.company_id.name),
                Markup('').join(Markup('<li>%s</li>') % t['name'] for t in welcome['topics']),
                link, self.env._('Choose a password and open your welcome page'))
            plan.env['mail.mail'].sudo().create({'subject': self.env._('Your Payobook set-up invitation'),
                                                 'body_html': body, 'email_to': contact.email, 'auto_delete': True})
            contact.invited_at = fields.Datetime.now()
        if plan.mode == 'analyst' and plan.analyst_id != plan.notified_analyst_id:
            analyst = plan.analyst_id
            if not analyst.email:
                raise UserError(self.env._('Add a work email for the analyst before sending the plan.'))
            link = plan._site_url() + '/client-setup/answers'
            translated = self.with_context(lang=analyst.lang).env
            body = Markup('<p>%s</p><p><a href="%s">%s</a></p>') % (
                translated._('Please fill in the set-up questions with %(company)s.', company=plan.company_id.name),
                link, translated._('Open my questions'))
            self.env['mail.mail'].sudo().create({'subject': translated._('Your client set-up questions'),
                                                 'email_to': analyst.email, 'body_html': body, 'auto_delete': True})
            plan.notified_analyst_id = analyst
        return plan._snapshot()
