from odoo import http
from odoo.addons.auth_signup.controllers.main import AuthSignupHome
from odoo.addons.biz_access.controllers.first_password import FirstPassword
from odoo.addons.biz_access.controllers.two_step import TwoStepSetup
from odoo.http import request
from odoo.exceptions import AccessError, UserError
from werkzeug.exceptions import Forbidden, abort

from ..models.access import CLIENT_GROUP


class ClientWelcome(http.Controller):
    def _contact(self):
        user = request.env.user
        if not user._has_group(CLIENT_GROUP) or not user.share:
            raise Forbidden()
        # Derive company and membership from the authenticated account only.
        contact = request.env['pb.cs.contact'].sudo().search([('user_id', '=', user.id),
                        ('plan_id.company_id', '=', user.sudo().company_id.id)], limit=1)
        if not contact:
            raise Forbidden()
        return contact

    def _is_current_password(self, password):
        # Compare with the stored hash only. This is not a sign-in and must not count as one.
        password = (password or '').strip()
        if not password or len(password) > 1000:
            return False
        request.env.cr.execute('SELECT password FROM res_users WHERE id = %s', [request.env.uid])
        stored = (request.env.cr.fetchone() or [''])[0]
        return bool(stored) and request.env['res.users'].sudo()._crypt_context().verify(password, stored)

    @http.route('/client-setup/sign-in', auth='user', type='http', website=False,
                methods=['GET', 'POST'], csrf=True, sitemap=False)
    def contact_sign_in(self, new1=None, new2=None, code=None, password=None, **_kw):
        self._contact()
        path = request.httprequest.path
        lang = request.session.get('cs_language') or request.env.user.lang
        request.update_context(lang=lang)
        # The access controllers own all validation, session updates and auditing.
        # Their pages are lazy, so only the contact layout is ever rendered here.
        if path == '/biz_access/first-password':
            given = request.httprequest.method == 'POST' and (
                (new1 or '').strip() == (new2 or '').strip() and self._is_current_password(new1))
            response = FirstPassword().first_password(new1='' if given else new1, new2=new2)
            if response.status_code in (302, 303):
                return request.redirect('/client-setup', 303)
            template = 'pb_client_setup.contact_password'
        elif path == '/web/two-step':
            response = TwoStepSetup().two_step(code=code, password=password, redirect='/client-setup')
            if response.status_code in (302, 303):
                return response
            template = 'pb_client_setup.contact_two_step'
        else:
            raise Forbidden()
        response.template = template
        if template == 'pb_client_setup.contact_password' and given:
            response.qcontext['error'] = request.env._('Choose a different password from the one you were given.')
        heading = request.env._('Getting set up')
        response.qcontext.update(lang=lang, heading=heading, page_title=heading + ' · Payobook')
        response.headers['Cache-Control'] = 'no-store, private'
        return response

    @http.route('/client-setup', auth='user', type='http', methods=['GET'], sitemap=False)
    def welcome(self):
        contact = self._contact()
        lang = request.session.get('cs_language') or request.env.user.lang
        contact = contact.with_context(lang=lang)
        request.update_context(lang=lang)
        data = contact.plan_id._welcome(contact)
        if not contact.plan_id._is_live():
            data['pay'] = contact.plan_id._pay_contact(contact)
            if request.session.pop('cs_pay_saved', None) == contact.id and data['pay']:
                data['pay']['saved'] = True
        return self._render_welcome(data, lang, preview=False)

    @http.route('/client-setup/pay', auth='user', type='http', methods=['GET','POST'], sitemap=False)
    def pay(self, people=None, question=None, answer=None):
        lang = request.session.get('cs_language') or request.env.user.lang
        request.update_context(lang=lang)
        contact = self._contact()
        saving = request.httprequest.method == 'POST'
        if saving and (not question or not question.isdecimal() or len(question) > 10 or not int(question)):
            raise Forbidden()
        try:
            with request.env.cr.savepoint():
                card = contact.plan_id._pay_contact(contact, people == '1',
                    int(question) if saving else None, answer)
        except AccessError:
            if saving and contact.plan_id.mode == 'analyst':
                return request.make_response(request.env._('Your analyst is filling in this plan.'),
                    headers=[('Cache-Control','no-store'),('Content-Type','text/plain; charset=utf-8')],status=403)
            raise Forbidden() from None
        except UserError:
            return request.make_response(request.env._('The draft changed. Check it again.'),
                                         headers=[('Cache-Control','no-store')], status=409)
        if not request.httprequest.headers.get('X-Pay-Card'):
            if saving:
                request.session['cs_pay_saved'] = contact.id
                return request.redirect('/client-setup#client-pay', 303)
            data = contact.plan_id._welcome(contact)
            data['pay'] = card
            return self._render_welcome(data, lang, preview=False)
        response = request.render('pb_client_setup.client_pay', {'pay':card})
        response.headers['Cache-Control'] = 'no-store'
        return response

    @http.route('/client-setup/preview', auth='user', type='http', methods=['GET'], sitemap=False)
    def preview(self):
        plan = request.env['pb.cs.plan']._admin_plan()
        if not plan:
            return request.not_found()
        if plan.main_contact_id:
            data = plan._welcome(plan.main_contact_id)
        else:
            topics = plan._topics()
            data = {**plan._welcome_progress(False), 'name': '', 'company': plan.company_id.name, 'topics': topics, 'has_upload': plan._has_start_files(),
                    'total': sum(t['count'] for t in topics), 'paths': sum(t['paths'] for t in topics)}
        return self._render_welcome(data, request.env.lang, preview=True)

    def _render_welcome(self, data, lang, *, preview):
        languages = request.env['res.lang'].sudo().search([('code', 'in', ['en_US', 'vi_VN', 'id_ID'])])
        response = request.render('pb_client_setup.welcome', {'welcome': data, 'languages': languages, 'lang': lang,
            'preview': preview,
            'page_title': request.env._('Getting set up') + ' · Payobook',
            'icons': {'shield': 'shield', 'building': 'building', 'users': 'users',
                'banknote': 'money', 'clock': 'clock-o', 'calendar': 'calendar', 'fileText': 'file-text-o',
                'briefcase': 'briefcase', 'target': 'bullseye', 'graduationCap': 'graduation-cap', 'link': 'link'}})
        response.headers['Cache-Control'] = 'no-store'
        return response

    @http.route('/client-setup/logout', auth='public', type='http', methods=['GET'], sitemap=False)
    def client_logout(self):
        # The website logout page reads website records before signing out.
        # A restricted onboarding contact must never need that access.
        # An ended sign-in comes here too: asking it to sign in first would only sign it out again.
        if request.session.uid:
            self._contact()
        request.session.logout(keep_db=True)
        return request.redirect('/web/login', 303)

    @http.route('/client-setup/language', auth='user', type='http', methods=['POST'], sitemap=False)
    def language(self, lang=None, stage=None, question=None):
        if stage == 'checks':
            request.env['pb.cs.plan']._check_actor()
        elif stage == 'requirements':
            request.env['pb.cs.plan']._document_actor()
        elif stage in ('answers', 'start'):
            request.env['pb.cs.plan']._answer_actor()
        else:
            self._contact()
        if lang in ('en_US', 'vi_VN', 'id_ID') and request.env['res.lang'].sudo().search_count([('code', '=', lang)]):
            request.session['cs_language'] = lang
        if stage == 'checks':
            return request.redirect('/client-setup/checks', 303)
        if stage == 'requirements':
            return request.redirect('/client-setup/requirements', 303)
        if stage == 'start':
            return request.redirect('/client-setup/start', 303)
        if stage == 'answers':
            return request.redirect_query('/client-setup/answers',
                                          query={'question': int(question)} if str(question).isdigit() else {}, code=303)
        return request.redirect('/client-setup', 303)


class ClientSignup(AuthSignupHome):
    def do_signup(self, qcontext, do_login=True):
        partner = request.env['res.partner'].sudo()._get_partner_from_token(qcontext.get('token') or '')
        result = super().do_signup(qcontext, do_login=do_login)
        if partner:
            # They have just chosen their own password, so do not ask for another one.
            partner.user_ids.filtered(lambda u: u._has_group(CLIENT_GROUP)).pb_must_change_password = False
        if do_login and request.session.uid and request.env.user._has_group(CLIENT_GROUP):
            # The standard form has validated the token, set the password and completed sign-in.
            # Finish before the website account page and its generic welcome email.
            abort(request.redirect('/client-setup', 303))
        return result
