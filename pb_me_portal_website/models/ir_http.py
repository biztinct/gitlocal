from odoo import models
from odoo.http import request


_PUBLIC_ASSETS = frozenset({
    '/my/app-start', '/my/app.webmanifest', '/my/app-sw.js', '/my/app-icon/180.png',
    '/my/app-icon/192.png', '/my/app-icon/512.png', '/my/app-icon/maskable-512.png',
})


class IrHttp(models.AbstractModel):
    _inherit = 'ir.http'

    @classmethod
    def _pbme_public_asset(cls, path):
        if path in _PUBLIC_ASSETS:
            return True
        # Icons have a single, unprefixed address.
        code, _, tail = path.removeprefix('/').partition('/')
        if tail not in ('my/app.webmanifest', 'my/app-sw.js', 'my/app-start'):
            return False
        site = request.env['website'].get_current_website().sudo()
        return code in site.language_ids.mapped('url_code')

    @classmethod
    def _pb_first_password_door(cls, rule):
        if not cls._pbme_public_asset(request.httprequest.path):
            parent = getattr(super(), '_pb_first_password_door', None)
            if parent:
                return parent(rule)

    @classmethod
    def _pb_two_step_door(cls, rule):
        if not cls._pbme_public_asset(request.httprequest.path):
            parent = getattr(super(), '_pb_two_step_door', None)
            if parent:
                return parent(rule)

    @classmethod
    def _post_logout(cls):
        super()._post_logout()
        # A direct sign-out URL may bypass the page's click listener.
        request.future_response.set_cookie('pbme_clear_home', '1', max_age=7 * 86400, samesite='Lax')
