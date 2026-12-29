# Part of Payobook. See LICENSE file for full copyright and licensing details.
"""Website branding shared by the employee top bar and home-screen app."""
import base64
import hashlib
import io
import re
from functools import lru_cache

import qrcode

from odoo import models
from odoo.http import request
from odoo.addons.pb_me_portal.models.pb_me_home import portal_path

#: `/my`, `/my/...`, and the same behind a language prefix (`/vi/my/leave`).
_EMPLOYEE_PAGE = re.compile(r'^(?:/[a-z]{2,3}(?:[_-][A-Za-z0-9@]+)?)?/my(?:/|$)')


@lru_cache(maxsize=32)
def _scan_picture(url):
    # The public barcode controller needs an optional ReportLab PNG renderer.
    # Generate locally from the website URL only, never a sign-in link or token.
    buffer = io.BytesIO()
    qrcode.make(url, box_size=5, border=4).save(buffer, format='PNG')
    return 'data:image/png;base64,' + base64.b64encode(buffer.getvalue()).decode('ascii')


def fix_footer_label(env):
    """Keep the link, its destination and any wording the site owner edited."""
    if not env['res.lang'].search_count([('code', '=', 'vi_VN'), ('active', '=', True)]):
        return
    for view in env['ir.ui.view'].with_context(active_test=False).search([('key', '=', 'website.footer_custom')]):
        english = view.with_context(lang='en_US').arch_db
        current = view.with_context(lang='vi_VN').arch_db
        if not english or not current or current == english:
            continue
        words = view._fields['arch_db'].get_translation_dictionary(english, {'vi_VN': current})
        if words.get('Legal', {}).get('vi_VN') == 'Hợp pháp':
            label = view.with_context(lang='vi_VN').env._('Legal')
            if label and label not in ('Legal', 'Hợp pháp'):
                view.update_field_translations('arch_db', {'vi_VN': {'Legal': label}})


class Website(models.Model):
    _inherit = 'website'

    def _pbme_bare_page(self):
        """True on the employee pages (`/my…`): they get the slim top bar and
        no website footer. Exception-safe — the page can never 500 on it."""
        try:
            return bool(request and _EMPLOYEE_PAGE.match(request.httprequest.path or ''))
        except Exception:               # noqa: BLE001
            return False

    def _pbme_logo_url(self):
        """The tenant's own logo for the employee top bar: the website's logo
        if it was ever changed, else the company's, else False (the bar then
        shows the company name). Never the stock "Your Logo" placeholder."""
        self.ensure_one()
        site = self.sudo()
        for owner in site._pbme_logo_sources():
            if owner == site:
                return site.image_url(site, 'logo')
            return '/logo.png?company=%s' % owner.id
        return False

    def _pbme_logo_sources(self):
        if self.logo and self.logo != self._default_logo():
            yield self
        company = self.company_id
        if company.logo and not company.uses_default_logo:
            yield company

    def _pbme_app_images(self):
        site = self.sudo().with_context(bin_size=False)
        company = site.company_id
        if company.pbme_app_icon:
            yield company.write_date, company.pbme_app_icon
        for owner in site._pbme_logo_sources():
            # The company logo is stored on its contact.
            stamp = owner.write_date if owner == site else owner.partner_id.write_date
            yield stamp, owner.logo

    def _pbme_app_name(self):
        company = self.sudo().company_id
        return (company.pbme_app_name or '').strip() or company.name

    def _pbme_app_brand(self):
        # Include image bytes so a second save in the same second also changes the URL.
        stamp, image = next(self._pbme_app_images(), ('person-full-bleed', b''))
        version = hashlib.sha256(str(stamp).encode() + image).hexdigest()[:16]
        return {'name': self._pbme_app_name(), 'version': version,
                'touch': '/my/app-icon/180.png?v=' + version}

    def _pbme_app_scope(self):
        # The router strips the language from PATH_INFO before rendering.
        # request.lang retains the website language selected for this page.
        lang = request.lang
        return '/my' if lang.code == self.sudo().default_lang_id.code else f'/{lang.url_code}/my'

    def _pbme_app_page(self):
        def page(_website):
            path = portal_path(request.httprequest.path)
            return dict(self._pbme_app_brand(), scope=self._pbme_app_scope(), home=path == '/my/home',
                        training=path.startswith('/my/training'))

        return self.env['pb.me.home'].optional('website', page)

    def _pbme_app_scan(self):
        def scan(_website):
            url = (self.sudo().domain or request.httprequest.host_url).rstrip('/') + self._pbme_app_scope() + '/home'
            return {'name': self._pbme_app_name(), 'url': url, 'picture': _scan_picture(url)}

        return self.env['pb.me.home'].optional('website', scan)
