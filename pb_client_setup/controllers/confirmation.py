"""One-use confirmation and a password change inside the restricted client area."""
import logging
import re

from odoo import http
from odoo.exceptions import AccessDenied, UserError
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


def _page(company=None, *, own=False, error=False):
    response = request.render('pb_client_setup.client_password', dict(company=company, own=own, error=error))
    response.headers['Cache-Control'] = 'no-store'
    response.headers['Referrer-Policy'] = 'no-referrer'
    response.headers['Content-Security-Policy'] = "frame-ancestors 'none'; form-action 'self'; base-uri 'none'"
    return response


class ClientConfirmation(http.Controller):
    @http.route('/client-setup/confirm/<string:token>', type='http', auth='public', methods=['GET', 'POST'],
                csrf=True, sitemap=False)
    def confirm(self, token, **kw):
        service = request.env['pb.cs.plan']
        uid = request.session.uid
        if not service._client_apply_on() or token != request.httprequest.path.rsplit('/', 1)[-1]:
            return _page()
        submitted = request.httprequest.method == 'POST'
        if submitted:
            form = request.httprequest.form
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
        return _page(plan.company_id.name, error=submitted)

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
                with request.env.cr.savepoint():
                    password = form.get('password')
                    if not service._new_password_ok(user, password, form.get('repeat')):
                        raise AccessDenied()
                    request.env['res.users'].change_password(form.get('old_password'), password)
                    request.env.flush_all()
                    request.session.session_token = user._compute_session_token(request.session.sid)
            except (AccessDenied, UserError):
                pass
            else:
                return request.redirect('/client-setup')
        return _page(user.sudo().company_id.name, own=True, error=submitted)
