import json
from pathlib import Path

from werkzeug.exceptions import Forbidden, NotFound

from odoo import http
from odoo.exceptions import AccessError, UserError
from odoo.http import request, content_disposition

from .desk import require

HEADERS = [('Cache-Control', 'private, no-store'), ('X-Content-Type-Options', 'nosniff'),
           ('Referrer-Policy', 'no-referrer'), ('X-Frame-Options', 'SAMEORIGIN')]


def service(cid=None):
    desk = request.env['pb.desk']
    if cid:
        if not str(cid).isdecimal() or int(cid) not in request.env.user.sudo().company_ids.ids:
            raise Forbidden()
        desk = desk.with_context(allowed_company_ids=[int(cid)])
    return desk


class HelpDesk(http.Controller):

    @http.route('/my/helpdesk/access', auth='user', type='http', methods=['GET'])
    def access(self, cid=None, **kwargs):
        return request.make_json_response(service(cid)._rights(), headers=HEADERS)

    @http.route('/my/helpdesk', auth='user', type='http', methods=['GET'])
    def page(self, cid=None, view='', **kwargs):
        rights = service(cid)._rights()
        if view == 'team':
            permitted = rights['team']
        elif view == 'access':
            permitted = rights['configure']
        elif view in ('new', 'report'):
            permitted = rights['raiseTicket']
        else:
            permitted = rights['raiseTicket'] or rights['browse'] or rights['configure']
        if not permitted:
            raise Forbidden()
        page = Path(__file__).with_name('desk.html').read_text(encoding='utf-8')
        page = page.replace('__TOKEN__', request.csrf_token()).replace('__COMPANY__', str(rights['company'])).replace('__USER__', str(request.env.uid))
        page = page.replace('__LANG__', 'vi' if (request.env.user.lang or '').startswith('vi') else 'en')
        return request.make_response(page, headers=HEADERS + [
            ('Content-Type', 'text/html; charset=utf-8'),
            ('Content-Security-Policy', "default-src 'self'; style-src 'self' 'unsafe-inline'; "
             "img-src 'self' data: blob:; object-src 'none'; frame-ancestors 'self'; base-uri 'none'")])

    @http.route('/my/helpdesk/command', auth='user', type='http', methods=['POST'])
    def command(self, cid, payload, **kwargs):
        if len(payload) > 4500000:
            return request.make_json_response({'error': 'Choose a smaller file.'}, headers=HEADERS, status=413)
        try:
            args = json.loads(payload)
            with request.env.cr.savepoint():
                desk = service(cid)
                require(args['uid'] == request.env.uid)
                result = desk._perform(args['team'], args)
            return request.make_json_response(result, headers=HEADERS)
        except UserError as exc:
            return request.make_json_response({'error': str(exc)}, headers=HEADERS,
                                               status=403 if isinstance(exc, AccessError) else 400)
        except (ValueError, KeyError, TypeError, AttributeError, IndexError):
            return request.make_json_response({'error': 'Please check the ticket details.'}, headers=HEADERS, status=400)

    @http.route('/my/helpdesk/file/<int:source>/<int:company>/<int:file_id>',
                auth='user', type='http', methods=['GET'])
    def file(self, source, company, file_id, team='0', **kwargs):
        try:
            name, mime, raw = service(None if team == '1' else company)._download(
                team == '1', source, company, file_id)
        except AccessError as exc:
            raise NotFound() from exc
        disposition = 'inline' if mime.startswith('image/') else content_disposition(name)
        return request.make_response(raw, headers=HEADERS + [('Content-Type', mime),
            ('Content-Disposition', disposition), ('Content-Security-Policy', "default-src 'none'; sandbox")])
