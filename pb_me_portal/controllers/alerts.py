from odoo import http
from odoo.http import request


class EmployeeAlerts(http.Controller):

    @http.route('/my/alerts', type='http', auth='user', methods=['GET'], website=True, sitemap=False)
    def alerts(self, **kw):
        groups = request.env['pb.me.alert']._open_inbox()
        return request.render('pb_me_portal.employee_alerts', {
            'alert_groups': groups, 'no_breadcrumbs': True, 'pbme_alert_page': True,
        }, headers=[('Cache-Control', 'private, no-store')])

    # A background push can arrive while the sign-in form is open. Its
    # account check must never issue or rotate the browser's session cookie.
    @http.route('/my/alerts/state', type='jsonrpc', auth='user', methods=['POST'],
                website=True, multilang=False, save_session=False)
    def state(self, endpoint=None, device=None, **kw):
        return request.env['pb.me.alert']._state(endpoint, device)

    @http.route('/my/alerts/push', type='jsonrpc', auth='user', methods=['POST'],
                website=True, multilang=False)
    def push(self, op=None, endpoint=None, p256dh=None, auth=None, previous=None, **kw):
        return request.env['pb.me.push.device']._operation(
            op, endpoint, p256dh, auth, previous, request.httprequest.headers.get('User-Agent', ''))
