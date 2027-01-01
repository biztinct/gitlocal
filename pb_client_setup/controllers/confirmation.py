"""One-use confirmation and a password change inside the restricted client area."""
import logging
import re

from psycopg2 import OperationalError

from odoo import http
from odoo.addons.biz_access.controllers.first_password import FirstPassword
from odoo.exceptions import AccessDenied, ConcurrencyError, UserError
from odoo.http import request
from werkzeug.exceptions import Forbidden

from ..models.access import CLIENT_GROUP


class _HideConfirmation(logging.Filter):
    _path = re.compile(r'(/client-setup/confirm/)[^\s?"\']+')

    def filter(self, record):
        # The HTTP server prints the path even for a failed CSRF check.
        if '/client-setup/confirm/' in str(record.msg) or '/client-setup/confirm/' in str(record.args):
            record.msg = self._path.sub(r'\1[private]', record.getMessage())
            record.args = ()
        return True


for name in ('werkzeug', 'odoo.http', 'odoo.service.server'):
    logging.getLogger(name).addFilter(_HideConfirmation())


def _sign_in(user, password):
    info = request.session.authenticate(request.env, dict(login=user.login, type='password', password=password))
    if info['uid'] != user.id:
        request.session.logout(keep_db=True)
        raise AccessDenied()


def _page(company=None, *, own=False, error=False, first=False, confirmation=False):
    response = request.render('pb_client_setup.client_password', dict(
        company=company, own=own, error=error, first=first, confirmation=confirmation))
    response.headers['Cache-Control'] = 'no-store'
    response.headers['Referrer-Policy'] = 'no-referrer'
    response.headers['Content-Security-Policy'] = "frame-ancestors 'none'; form-action 'self'; base-uri 'none'"
    return response


class SetupFirstPassword(FirstPassword):
    @http.route()
    def first_password(self, new1=None, new2=None, **kw):
        if not request.env['pb.cs.plan']._client_apply_on():
            return super().first_password(new1, new2, **kw)
        user = request.env.user
        if not user.share or not user._has_group(CLIENT_GROUP):
            return super().first_password(new1, new2, **kw)
        # Keep the access desk's validation and session renewal. Its website
        # layout needs permissions the restricted contact does not have.
        response = super().first_password(new1, new2, **kw)
        if getattr(response, 'is_qweb', False):
            return _page(user.sudo().company_id.name, first=True, error=bool(response.qcontext.get('error')))
        return response


class ClientConfirmation(http.Controller):
    @http.route('/client-setup/confirm/<string:token>', type='http', auth='public', methods=['GET', 'POST'],
                csrf=True, sitemap=False)
    def confirm(self, token, **kw):
        if not request.env['pb.cs.plan']._client_apply_on() or token != request.httprequest.path.rsplit('/', 1)[-1]:
            return _page()
        service = request.env['pb.cs.plan']
        uid = request.session.uid
        submitted = request.httprequest.method == 'POST'
        if submitted:
            # Use a fixed path after the first GET. Never accept the secret
            # from the URL or query string on a password submission.
            if token != 'submit':
                return _page()
            form = request.httprequest.form
            token = form.get('confirmation')
            if service._confirm_application(token, uid, form.get('password'), form.get('repeat'), _sign_in):
                # Keep the normal second factor when the site requires it.
                destination = '/client-setup' if request.session.uid else request.env['res.users'].browse(
                    request.session['pre_uid']).sudo()._mfa_url()
                response = request.redirect(destination)
                response.headers['Referrer-Policy'] = 'no-referrer'
                response.headers['Cache-Control'] = 'no-store'
                return response
        plan = service._confirmation_plan(token, uid)
        if not plan:
            return _page()
        request.update_context(lang=plan.apply_account_id.lang or request.env.lang)
        return _page(plan.company_id.name, error=submitted, confirmation=token)

    @http.route('/client-setup/change-password', type='http', auth='user', methods=['GET', 'POST'],
                csrf=True, sitemap=False)
    def change(self, **kw):
        user = request.env.user
        service = request.env['pb.cs.plan']
        if not service._client_apply_on() or not user.share or not user._has_group(CLIENT_GROUP):
            raise Forbidden()
        submitted = request.httprequest.method == 'POST'
        if submitted:
            form = request.httprequest.form
            try:
                # Check the old password before comparing any candidate new
                # password. Keep the shared counter outside the write savepoint.
                for plan in service._password_plans(user.ids):
                    if plan.apply_contact_id.user_id != user:
                        plan._revoke_application('identity')
                        continue
                    plan._verify_apply_password(plan.apply_contact_id, form.get('old_password'))
                with request.env.cr.savepoint():
                    password = form.get('password')
                    if not service._new_password_ok(user, password, form.get('repeat')):
                        raise AccessDenied()
                    request.env['res.users'].change_password(form.get('old_password'), password)
                    request.env.flush_all()
                    request.session.session_token = user._compute_session_token(request.session.sid)
            except (AccessDenied, UserError):
                # A template failure must not erase the failed attempt.
                try:
                    with request.env.cr.savepoint():
                        response = _page(user.sudo().company_id.name, own=True, error=True)
                        response.flatten()
                        return response
                except (ConcurrencyError, OperationalError):
                    raise
                except Exception:
                    return request.make_response(request.env._('Check your password and try again.'), status=409)
            else:
                return request.redirect('/client-setup')
        return _page(user.sudo().company_id.name, own=True, error=submitted)
