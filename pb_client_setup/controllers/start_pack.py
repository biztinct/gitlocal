from werkzeug.exceptions import BadRequest, Forbidden

from odoo import http
from odoo.exceptions import AccessError, UserError
from odoo.http import content_disposition, request

from .answers import ClientAnswers
from ..models.start_files import MAX_SIZE


class StartPack(http.Controller):
    _start = ClientAnswers._start
    _integer = ClientAnswers._integer

    def _page(self, error='', status=200):
        try:
            values = self._start()._start_page()
        except AccessError:
            raise Forbidden() from None
        except UserError:
            if request.httprequest.method == 'POST':
                raise Forbidden() from None
            return request.redirect('/client-setup/answers', 303)
        values.update(pay_removed=request.session.pop('cs_pay_removed', ''), error=error, lang=request.env.lang, languages=request.env['res.lang'].sudo().search([
            ('code', 'in', ['en_US', 'vi_VN', 'id_ID'])]))
        response = request.render('pb_client_setup.start_pack', values, status=status)
        response.headers['Cache-Control'] = 'no-store'
        return response

    @http.route('/client-setup/start', type='http', auth='user', methods=['GET'], sitemap=False)
    def start(self):
        return self._page()

    @http.route('/client-setup/start/template', type='http', auth='user', methods=['GET'], sitemap=False)
    def template(self, kind=''):
        try:
            data = self._start()._start_template(kind)
        except AccessError:
            raise Forbidden() from None
        except UserError:
            raise BadRequest() from None
        title = request.env._('People file') if kind == 'people' else request.env._('Calendar and shifts')
        return self._download(data, title + '.xlsx',
            'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')

    @staticmethod
    def _download(data, name, mime):
        return request.make_response(data, headers=[('Content-Type', mime),
            ('Content-Disposition', content_disposition(name)), ('Cache-Control', 'no-store'),
            ('Content-Security-Policy', "default-src 'none'; sandbox"), ('X-Content-Type-Options', 'nosniff')])

    @http.route('/client-setup/start/file', type='http', auth='user', methods=['GET'], sitemap=False)
    def file(self, item=0, company=0, handbook=''):
        try:
            service = self._start()
            if company and not service.env.user.share:
                # Browser downloads do not carry the review RPC's company context.
                company_id = self._integer(company)
                if company_id not in service.env.user.company_ids.ids:
                    raise Forbidden()
                service = service.with_context(allowed_company_ids=[company_id])
            file = service._start_download(self._integer(item), handbook=handbook == '1')
        except (AccessError, UserError):
            raise Forbidden() from None
        return self._download(file.raw, file.name, file.mimetype)

    @http.route('/client-setup/start/upload', type='http', auth='user', methods=['POST'], sitemap=False,
                max_content_length=11 * 1024 * 1024)
    def upload(self, kind='', file=None):
        service = self._start()
        try:
            with request.env.cr.savepoint():
                if not file or not hasattr(file, 'read'):
                    raise UserError(request.env._('Choose a file first.'))
                service._start_upload(kind, file.filename, file.read(MAX_SIZE + 1))
        except AccessError:
            raise Forbidden() from None
        except UserError as error:
            return self._page(str(error), 409)
        return request.redirect('/client-setup/start#' + kind, 303)

    @http.route('/client-setup/start/check', type='http', auth='user', methods=['POST'], sitemap=False)
    def check(self, item=0, revision=0, action='', **kw):
        service = self._start()
        item, revision = self._integer(item), self._integer(revision)
        try:
            # Persist a valid choice even when the following transaction is refused.
            if action == 'confirm' or (action == 'match' and kw.get('removals')):
                selected = [self._integer(v) for v in request.httprequest.form.getlist('remove')]
                service._start_removals(item, revision, selected)
            with request.env.cr.savepoint():
                if action == 'match':
                    plan, person = service._start_scope()
                    upload = plan._start_item(person, item, revision)
                    mapping = {name: kw.get('column_%s' % i, '') for i, name in enumerate(upload._ordered_columns())}
                    merge = [self._integer(v) for v in request.httprequest.form.getlist('merge')]
                    service._start_rematch(item, revision, mapping, merge)
                elif action == 'pay_month':
                    service._start_pay_month(item, revision, kw.get('month'))
                elif action in ('confirm', 'remove_pay'):
                    if action == 'remove_pay':
                        plan, person = service._start_scope(changing=True)
                        upload = plan._start_item(person, item, revision)
                        affected = upload._in_pay_draft()
                        if (kw.get('remove_check') != ('draft' if affected else 'file')
                                or affected and kw.get('remove_notes', '0') != str(upload._pay_note_count())):
                            raise UserError(request.env._('Check what will be removed and choose Remove again.'))
                    if not service.start_pack_action(item, revision, action):
                        return self._page(status=409)
                    if action == 'remove_pay':
                        request.session['cs_pay_removed'] = 'draft' if affected else 'file'
                else:
                    raise BadRequest()
        except AccessError as error:
            return self._page(str(error), 403)
        except UserError as error:
            return self._page(str(error), 409)
        return request.redirect('/client-setup/start#' + ('pay' if action in ('remove_pay', 'pay_month') else 'people'), 303)
