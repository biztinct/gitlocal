from odoo import http
from odoo.http import request
from odoo.addons.pb_me_portal.controllers.ess_landing import EssLandingHome, _APP_ROOTS
from odoo.addons.portal.controllers.portal import CustomerPortal
from odoo.addons.web.controllers.session import Session


def _huddle_only(user):
    return (user.share and not user.employee_ids and user.has_group('pb_huddle.group_huddle_member')
            and bool(request.env['pb.huddle.member'].sudo().search_count([('user_id', '=', user.id)])))


class HuddleLanding(EssLandingHome):
    def _login_redirect(self, uid, redirect=None):
        if (redirect or '').split('?')[0].rstrip('/') in _APP_ROOTS:
            if _huddle_only(request.env['res.users'].sudo().browse(uid)):
                redirect = '/huddle'
        return super()._login_redirect(uid, redirect=redirect)


class HuddlePortal(CustomerPortal):
    @http.route()
    def home(self, **kw):
        if _huddle_only(request.env.user.sudo()):
            return request.redirect('/huddle', 303)
        return super().home(**kw)


class HuddleSession(Session):
    """Tell this browser to discard local Huddle data on an explicit sign-out."""

    @http.route()
    def logout(self, redirect=None):
        response = super().logout(redirect=redirect) if redirect else super().logout()
        response.set_cookie('pb_huddle_signed_out', '1', path='/', samesite='Lax')
        return response

    @http.route()
    def destroy(self):
        result = super().destroy()
        request.future_response.set_cookie('pb_huddle_signed_out', '1', path='/', samesite='Lax')
        return result
