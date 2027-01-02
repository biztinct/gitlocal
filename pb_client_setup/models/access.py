from odoo import api, models
from odoo.exceptions import AccessDenied, AccessError, ValidationError
from odoo.http import request
from werkzeug.exceptions import Forbidden, abort
from werkzeug.utils import redirect


CLIENT_GROUP = 'pb_client_setup.group_cs_client'
SIGN_IN_PAGES = ('/biz_access/first-password', '/web/two-step')


def _check_grants(env, reason=None):
    plans = env['pb.cs.plan'].sudo().with_context({})
    if not plans._client_apply_on():
        return
    # Lock even team plans. A concurrent grant must retry against the new
    # memberships, including changes through the other side of a relation.
    for plan in plans.search([], order='id'):
        plan._lock_for_change()
        if plan.apply_user_id:
            why = reason or plan._ineligible(plan.apply_user_id)
            if not why and not plan._giver_eligible():
                why = 'giver'
            if why:
                plan._revoke_application(why)


class Users(models.Model):
    _inherit = 'res.users'

    def write(self, vals):
        result = super().write(vals)
        if {'active', 'share', 'company_ids', 'company_id', 'group_ids', 'all_group_ids'}.intersection(vals):
            _check_grants(self.env)
        return result

    @api.constrains('group_ids')
    def _check_setup_account(self):
        for user in self.sudo():
            if user._has_group(CLIENT_GROUP) and user._has_group('base.group_user'):
                raise ValidationError(self.env._('Use a separate sign-in for client set-up and staff work.'))

    def _check_credentials(self, credential, env):
        if self._has_group(CLIENT_GROUP) and not env.get('interactive'):
            raise AccessDenied()
        return super()._check_credentials(credential, env)


class Groups(models.Model):
    _inherit = 'res.groups'

    @api.model_create_multi
    def create(self, vals_list):
        groups = super().create(vals_list)
        if any({'user_ids', 'implied_ids', 'implied_by_ids'}.intersection(vals) for vals in vals_list):
            _check_grants(self.env)
        return groups

    def write(self, vals):
        result = super().write(vals)
        if {'user_ids', 'all_user_ids', 'implied_ids', 'implied_by_ids'}.intersection(vals):
            _check_grants(self.env)
        return result

    def unlink(self):
        result = super().unlink()
        _check_grants(self.env)
        return result


class Company(models.Model):
    _inherit = 'res.company'

    def write(self, vals):
        result = super().write(vals)
        if 'user_ids' in vals:
            _check_grants(self.env)
        return result


class ModelAccess(models.Model):
    _inherit = 'ir.model.access'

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
        if method in ('GET', 'POST', 'HEAD') and path in SIGN_IN_PAGES:
            return
        if path == '/client-setup/payai' and method == 'POST':
            return
        if method in ('GET', 'HEAD') and path == '/web/two-step/qr':
            return
        if path in ('/client-setup/start', '/client-setup/start/template', '/client-setup/start/file',
                    '/client-setup/pay',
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
        uid = request.session.uid
        cls._check_client_route(uid, request.httprequest.path)
        if (uid and path in SIGN_IN_PAGES and path == request.httprequest.path
                and request.env['res.users'].sudo().browse(uid)._has_group(CLIENT_GROUP)):
            # Match a non-website rule before frontend preparation. Keep the
            # actual URL and POST intact for the sign-in rules and CSRF check.
            return super()._match('/client-setup/sign-in')
        if (uid and path == '/web/session/logout' and path == request.httprequest.path
                and request.httprequest.method == 'GET'
                and request.env['res.users'].sudo().browse(uid)._has_group(CLIENT_GROUP)):
            # The usual sign-out page reads website records a contact may not open.
            return super()._match('/client-setup/logout')
        return super()._match(path)

    @classmethod
    def _pre_dispatch(cls, rule, args):
        if request.env.uid != request.session.uid:
            cls._check_client_route(request.env.uid, request.httprequest.path)
        return super()._pre_dispatch(rule, args)


class Parameters(models.Model):
    _inherit = 'ir.config_parameter'

    def _end_setup_permissions(self):
        if any(p.key == 'pb_settings.live' and p.value for p in self):
            _check_grants(self.env, 'live')

    @api.model_create_multi
    def create(self, vals_list):
        if not self.env['pb.cs.plan']._client_apply_on():
            return super().create(vals_list)
        records = super().create(vals_list)
        if any(vals.get('key') == 'pb_settings.live' for vals in vals_list):
            records._end_setup_permissions()
        return records

    def _before_switch_off(self):
        if self.env['pb.cs.plan']._client_apply_on() and any(
                p.key == 'pb_client_setup.client_apply' for p in self):
            _check_grants(self.env, 'off')

    def write(self, vals):
        if not self.env['pb.cs.plan']._client_apply_on():
            return super().write(vals)
        if 'key' in vals or ('value' in vals and vals['value'] != '1'):
            self._before_switch_off()
        result = super().write(vals)
        if 'value' in vals or 'key' in vals:
            self._end_setup_permissions()
        return result

    def unlink(self):
        self._before_switch_off()
        return super().unlink()
