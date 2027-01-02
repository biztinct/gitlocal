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
            if mode not in ('cases', 'past') or (area and area not in areas):
                raise Forbidden()
            area = area or next(iter(areas), '')
            if request.httprequest.method == 'POST':
                try:
                    with request.env.cr.savepoint():
                        q = False
                        if mode == 'past' and action == 'upload':
                            upload = request.httprequest.files.get('file')
                            service._past_import(area, token, raw=upload.read(2097153) if upload else b'')
                        elif mode == 'past' and action == 'match':
                            vals = request.httprequest.form.getlist('column')
                            service._past_import(area, token, mapping=[
                                int(v) if v.isascii() and v.isdigit() and len(v) <= 2 else -1 for v in vals])
                        else:
                            q = service._decide_case(area, token, action,
                                int(pos) if str(pos).isascii() and str(pos).isdigit() and len(str(pos)) <= 6 else None, mode)
                    if q:
                        return request.redirect_query('/client-setup/answers', query={'question': q}, code=303)
                    return request.redirect_query('/client-setup/checks', query={'area': area, 'mode': mode}, code=303)
                except UserError as exc:
                    error = str(exc)
            summary = plan._check_summary()
            later = plan._payday_later()
            page = plan._check_page(area, mode) if area else {}
            languages = request.env['res.lang'].sudo().search([('code', 'in', ['en_US', 'vi_VN', 'id_ID'])])
            response = request.render('pb_client_setup.checks', dict(page=page, area=area, summary=summary, mode=mode,
                journey=plan._journey('checks', person), error=error, company=plan.company_id.name, person=person, lang=lang, languages=languages,
                locked=not person or (plan._is_live() and not plan._live_round(area)), admin=request.env.user.has_group('base.group_system'),
                deferred=later and dict(name=request.env._('Payroll'), status=request.env._('Later'), later=later),
                ready=not plan._is_live() and plan._all_signed(summary)))
            response.headers['Cache-Control'] = 'no-store'
            return response
        except AccessError:
            raise Forbidden() from None
