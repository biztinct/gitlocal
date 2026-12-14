from odoo import http
from odoo.exceptions import AccessError, UserError
from odoo.http import request
from werkzeug.exceptions import Forbidden


class Checks(http.Controller):
    @http.route('/client-setup/checks', type='http', auth='user', methods=['GET', 'POST'], sitemap=False)
    def checks(self, area='', mode='cases', token='', action='', pos='', **kw):
        lang = request.session.get('cs_language') or request.env.user.lang or 'en_US'
        request.update_context(lang=lang)
        service = request.env['pb.cs.plan']
        error = ''
        try:
            plan, person = service._check_actor()
            areas = plan._check_areas()
            if area and area not in areas:
                raise Forbidden()
            area = area or next(iter(areas), '')
            if request.httprequest.method == 'POST':
                try:
                    with request.env.cr.savepoint():
                        q = service._decide_case(area, token, action,
                            int(pos) if str(pos).isdigit() and len(str(pos)) <= 6 else None, mode)
                    if q:
                        return request.redirect_query('/client-setup/answers', query={'question': q}, code=303)
                    return request.redirect_query('/client-setup/checks', query={'area': area, 'mode': mode}, code=303)
                except UserError as exc:
                    error = str(exc)
            summary = plan._check_summary()
            page = plan._check_page(area, 'cases') if area else {}
            languages = request.env['res.lang'].sudo().search([('code', 'in', ['en_US', 'vi_VN', 'id_ID'])])
            response = request.render('pb_client_setup.checks', dict(page=page, area=area, summary=summary,
                error=error, company=plan.company_id.name, person=person, lang=lang, languages=languages,
                locked=not person or plan._is_live(), admin=request.env.user.has_group('base.group_system'),
                ready=bool(summary) and all(row['signed'] for row in summary)))
            response.headers['Cache-Control'] = 'no-store'
            return response
        except AccessError:
            raise Forbidden() from None
