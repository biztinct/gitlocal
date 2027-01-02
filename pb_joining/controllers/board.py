from odoo import http
from odoo.addons.mail.controllers.mail import MailController
from odoo.exceptions import AccessError
from odoo.http import request, content_disposition
from werkzeug.exceptions import NotFound

from ..models.http import HEADERS


def _open_board(joining_id):
    # Only the ID crosses the redirect. The board checks the current user's
    # role and allowed companies before returning any joining details.
    return request.redirect(f'/odoo/{joining_id}/pb_joining_board')


class JoiningMail(MailController):
    @classmethod
    def _redirect_to_record(cls, model, res_id, access_token=None, **kwargs):
        if model == 'pb.joining' and isinstance(res_id, int) and res_id > 0 and request.env.user._is_internal():
            return _open_board(res_id)
        return super()._redirect_to_record(model, res_id, access_token=access_token, **kwargs)


class JoiningRecord(http.Controller):
    @http.route(['/bizapp/pb.joining/<int:joining_id>', '/odoo/pb.joining/<int:joining_id>'],
                type='http', auth='user', methods=['GET'], readonly=True)
    def record(self, joining_id):
        return _open_board(joining_id)


class JoiningFiles(http.Controller):
    @http.route('/pb_joining/file/<int:joining_id>/<int:attachment_id>', type='http', auth='user', methods=['GET'])
    def file(self, joining_id, attachment_id):
        try:
            a = request.env['pb.joining.board']._file(joining_id, attachment_id)
        except AccessError:
            raise NotFound() from None
        return request.make_response(a.raw, headers=list(HEADERS.items()) + [
            ('Content-Type',a.mimetype),('X-Content-Type-Options','nosniff'),
            ('Content-Disposition',content_disposition(a.name,disposition_type='inline')),
            ('Content-Security-Policy',"sandbox; default-src 'none'")])
