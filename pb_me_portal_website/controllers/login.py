"""Use the same words for the sign-in fields and the standard sign-in error."""

from odoo import http
from odoo.addons.website.controllers.main import Website
from odoo.http import request
from odoo.tools.translate import code_translations


def _login_words(env, values):
    lang = env.lang
    if lang not in ('vi_VN', 'id_ID') or not values or not values.get('error'):
        return
    source = 'Wrong login/password'
    base = code_translations.get_python_translations('web', lang).get(source) or source
    if values['error'] == base:
        values['error'] = env._('Wrong email or password')


class EmployeeLogin(Website):
    @http.route()
    def web_login(self, *args, **kwargs):
        response = super().web_login(*args, **kwargs)
        if request.httprequest.method == 'POST':
            _login_words(request.env, getattr(response, 'qcontext', None))
        return response
