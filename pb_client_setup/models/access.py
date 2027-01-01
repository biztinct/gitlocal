from odoo import api, models
from odoo.exceptions import AccessDenied, AccessError, ValidationError
from odoo.http import request
from werkzeug.exceptions import Forbidden, abort
from werkzeug.utils import redirect


CLIENT_GROUP = 'pb_client_setup.group_cs_client'


class Users(models.Model):
    _inherit = 'res.users'

    @api.constrains('group_ids')
    def _check_setup_account(self):
        for user in self.sudo():
            if user._has_group(CLIENT_GROUP) and user._has_group('base.group_user'):
                raise ValidationError(self.env._('Use a separate sign-in for client set-up and staff work.'))

    def _check_credentials(self, credential, env):
        if self._has_group(CLIENT_GROUP) and not env.get('interactive'):
            raise AccessDenied()
        return super()._check_credentials(credential, env)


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
        return super()._match(path)

    @classmethod
    def _pre_dispatch(cls, rule, args):
        if request.env.uid != request.session.uid:
            cls._check_client_route(request.env.uid, request.httprequest.path)
        return super()._pre_dispatch(rule, args)
