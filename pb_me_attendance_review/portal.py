import json

from odoo import http
from odoo.exceptions import AccessError, UserError
from odoo.http import request
from werkzeug.exceptions import Forbidden

PRIVATE = {'Cache-Control': 'private, no-store', 'X-Frame-Options': 'SAMEORIGIN'}


class AttendanceReview(http.Controller):
    @http.route('/my/team/attendance', type='http', auth='user', methods=['GET'])
    def review(self):
        try:
            request.env['pb.team.day.review']._scope()
        except AccessError:
            raise Forbidden() from None
        return request.render('pb_me_attendance_review.review', {}, headers=PRIVATE)

    @http.route('/my/team/attendance/data', type='http', auth='user', methods=['POST'], csrf=True)
    def data(self, payload='', page_lang='', **kw):
        # The standalone page can change language without changing the account.
        lang = {'vi': 'vi_VN', 'id': 'id_ID', 'en': 'en_US'}.get(page_lang)
        if lang and lang in dict(request.env['res.lang'].get_installed()):
            request.update_context(lang=lang)
        try:
            with request.env.cr.savepoint():
                if len(payload) > 2600000:
                    raise ValueError()
                values = json.loads(payload)
                # Confirm and its Undo carry one small item per selected day.
                if not isinstance(values, dict) or (len(payload) > 24000 and values.get('op') not in (
                        'confirm_days', 'unconfirm_days')):
                    raise ValueError()
                result = request.env['pb.team.day.review']._handle(values)
        except AccessError:
            result = {'error': request.env._('You cannot review this day. Refresh your list.')}
        except UserError as exc:
            # `code`: a stable key for sentences the page can say in the
            # reader's language (the English text is the fallback).
            result = {'error': str(exc), 'code': getattr(exc, 'pb_code', '') or ''}
        except (TypeError, KeyError, ValueError, OverflowError):
            result = {'error': request.env._('Check the dates, shift and times, then try again.')}
        if result.get('light'):
            # Thousands of short lists: the space after every comma adds up.
            return request.make_response(json.dumps(result, ensure_ascii=False, separators=(',', ':')), headers=[
                ('Content-Type', 'application/json; charset=utf-8'), *PRIVATE.items()])
        return request.make_json_response(result, headers=PRIVATE)
