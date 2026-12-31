from odoo import http
from odoo.http import request


LEGACY_URLS = ['/demo', '/demo/register', '/demo/register/submit']


class DemoPortal(http.Controller):
    @http.route(LEGACY_URLS + ['/demo/private/submit'], type='http', auth='public',
                website=True, methods=['GET'], sitemap=False)
    def demo_register_form(self, **kw):
        return request.redirect('/demo/private', code=303)

    @http.route('/demo/private', type='http', auth='public', website=True,
                methods=['GET'], sitemap=False)
    def private_demo_form(self, **kw):
        return request.render('pb_demo_portal.private_demo_page')

    # This is a tombstone, not a form. Count even stale requests without a
    # session token. Never use posted fields, cookies or identity for an action.
    @http.route(LEGACY_URLS + ['/demo/private/submit', '/demo/private'], type='http',
                auth='public', methods=['POST'], csrf=False, save_session=False,
                sitemap=False, readonly=False)
    def retired_demo_form(self, **kw):
        request.env['pb.demo.request.limit']._count_closed_form()
        return request.make_response(
            'This form is closed. Email hello@payobook.com for a private demo.',
            headers=[('Content-Type', 'text/plain; charset=utf-8'),
                     ('Cache-Control', 'no-store')], status=410)
