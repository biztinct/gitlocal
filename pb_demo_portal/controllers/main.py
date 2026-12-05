# -*- coding: utf-8 -*-
import hashlib
import re

from markupsafe import Markup

from odoo import _, http
from odoo.http import request
from odoo.tools.misc import str2bool

# Consumer email providers rejected for a business demo.
FREE_EMAIL_DOMAINS = {
    'gmail.com', 'googlemail.com', 'hotmail.com', 'hotmail.co.uk', 'outlook.com',
    'live.com', 'msn.com', 'yahoo.com', 'yahoo.co.uk', 'yahoo.co.in', 'ymail.com',
    'icloud.com', 'me.com', 'mac.com', 'proton.me', 'protonmail.com', 'aol.com',
    'gmx.com', 'gmx.net', 'mail.com', 'zoho.com', 'yandex.com', 'qq.com',
    '163.com', '126.com', 'hotmail.fr', 'live.fr', 'orange.fr', 'rediffmail.com',
}
EMAIL_RE = re.compile(r"[a-zA-Z0-9.!#$%&'*+/=?^_`{|}~-]+@[a-zA-Z0-9-]+(?:\.[a-zA-Z0-9-]+)+")

COMPANY_SIZES = ['1–50', '51–200', '201–500', '501–1,000', '1,001–5,000', '5,000+']
FIELD_LIMITS = {'name': 100, 'company': 160, 'email': 254, 'mobile': 40,
                'country_id': 10, 'company_size': 30, 'message': 1200}


class DemoPortal(http.Controller):
    @http.route(['/demo', '/demo/register', '/demo/register/submit'], type='http',
                auth='public', website=True, methods=['GET', 'POST'], sitemap=False)
    def demo_register_form(self, **kw):
        # A stale form must never provision a user, send mail or replay its POST.
        if request.httprequest.method == 'POST' and not self._allow_submission():
            return self._rate_limit_response()
        return request.redirect('/demo/private', code=303)

    def _allow_submission(self):
        ip = request.httprequest.remote_addr or 'unknown'
        return request.env['pb.demo.request.limit']._allow(hashlib.sha256(ip.encode()).hexdigest())

    def _rate_limit_response(self):
        return self._render_private_form(error=_("Too many requests. Please try again later."), status=429)

    def _captcha_ready(self):
        params = request.env['ir.config_parameter'].sudo()
        return (hasattr(request.env['ir.http'], '_verify_recaptcha_token')
                and str2bool(params.get_param('enable_recaptcha', 'True'))
                and bool(params.get_param('recaptcha_public_key'))
                and bool(params.get_param('recaptcha_private_key')))

    def _render_private_form(self, values=None, error=None, status=200):
        return request.render('pb_demo_portal.private_demo_page', {
            'countries': request.env['res.country'].sudo().search([], order='name'),
            'company_sizes': COMPANY_SIZES,
            'values': values or {},
            'error': error,
            'captcha_ready': self._captcha_ready(),
        }, status=status)

    @http.route('/demo/private', type='http', auth='public', website=True,
                methods=['GET'], sitemap=False)
    def private_demo_form(self, **kw):
        return self._render_private_form()

    @http.route('/demo/private/submit', type='http', auth='public', website=True,
                methods=['POST'], csrf=True)
    def private_demo_submit(self, **post):
        if not self._allow_submission():
            return self._rate_limit_response()
        if not self._captcha_ready():
            return self._render_private_form(status=503)

        values = {key: (post.get(key) or '').strip() for key in FIELD_LIMITS}
        if any(len(values[key]) > limit for key, limit in FIELD_LIMITS.items()):
            return self._render_private_form(error=_("Please shorten the information provided."), status=400)
        if not all(values[key] for key in ('name', 'company', 'email', 'mobile')):
            return self._render_private_form(values, _("Please complete all required fields."), 400)
        email = values['email'].lower()
        if not EMAIL_RE.fullmatch(email) or email.split('@')[-1] in FREE_EMAIL_DOMAINS:
            return self._render_private_form(values, _("Please enter your business email address."), 400)
        if any(re.search(r'(?i)https?://|www\.|[<>\r\n]', values[key]) for key in ('name', 'company', 'mobile')):
            return self._render_private_form(values, _("Please enter a name, company and phone without links or markup."), 400)
        country = values['country_id']
        if country and (not re.fullmatch(r'[0-9]{1,9}', country)
                        or not request.env['res.country'].sudo().browse(int(country)).exists()):
            return self._render_private_form(values, _("Please choose a listed country."), 400)
        if values['company_size'] and values['company_size'] not in COMPANY_SIZES:
            return self._render_private_form(values, _("Please choose a listed company size."), 400)
        token = post.get('recaptcha_token_response')
        if not token or request.env['ir.http']._verify_recaptcha_token(
                request.httprequest.remote_addr, token, 'demo_request') != 'is_human':
            return self._render_private_form(values, _("Please retry the security check or email our team."), 403)

        # Only Sales can approve a walkthrough. Visitor text stays in the CRM.
        team = request.env['crm.team'].sudo()._get_default_team_id()
        description = Markup('<p>{}</p><p>{}</p>').format(values['company_size'], values['message'])
        lead = request.env['crm.lead'].sudo().with_context(
            mail_create_nosubscribe=True, mail_auto_subscribe_no_notify=True).create({
                'name': _('Private demo request — %s', values['company']),
                'type': 'lead', 'contact_name': values['name'], 'partner_name': values['company'],
                'email_from': email, 'phone': values['mobile'], 'description': description,
                'country_id': int(country) if country else False,
                'user_id': team.user_id.id, 'team_id': team.id,
            })
        report = request.env['pb.demo.signup.report']
        recipients = report._notify_recipients()
        if recipients:
            request.env['mail.mail'].sudo().create({
                'subject': _('Private demo request for review'),
                'email_from': report._notify_from(), 'email_to': ', '.join(recipients),
                'body_html': Markup('<p>A private demo request is ready for review in CRM (lead #{}).</p>').format(lead.id),
                'auto_delete': True,
            })
        return request.render('pb_demo_portal.private_demo_done')
