"""Public installation assets. Nothing here depends on the signed-in person."""
import base64
import io
import json
from pathlib import Path

from PIL import Image
from werkzeug.exceptions import NotFound

from odoo import http
from odoo.exceptions import UserError
from odoo.http import request
from odoo.modules.module import get_manifest
from odoo.tools.image import ImageProcess

BUILD = get_manifest('pb_me_portal_website')['version']
STATIC = Path(__file__).resolve().parents[1] / 'static'
ICONS = (('192', 192, 'any'), ('512', 512, 'any'), ('maskable-512', 512, 'maskable'))
PUBLIC = dict(type='http', methods=['GET'], auth='public', website=True, multilang=False,
              sitemap=False, save_session=False)


def _short_name(name):
    if len(name) <= 12 or name[12].isspace():
        return name[:12].rstrip()
    words = name[:13].rsplit(None, 1)
    return words[0] if len(words) > 1 else name[:12].rstrip()


def _icon_png(images, size, maskable=False):
    if size not in (180, 192, 512):
        raise NotFound()
    # The maskable safe zone is a circle of diameter 80%, including the corners.
    side = int(size * (0.8 / 2 ** 0.5 if maskable else 0.9))
    background = 'white'
    for _, encoded in images:
        try:
            source = base64.b64decode(encoded)
            image = ImageProcess(source, verify_resolution=True).image
            if not image and source.startswith(b'RIFF'):
                image = Image.open(io.BytesIO(source), formats=['WEBP'])
            if image:
                logo = image.convert('RGBA')
                break
        except (UserError, ValueError, OSError, Image.DecompressionBombError):
            continue
    else:
        with Image.open(STATIC / 'img/person.png') as image:
            # The bundled artwork has white outside its rounded corners.
            # Keep the central drawing at its original scale on full-bleed indigo.
            background = image.convert('RGB').getpixel((image.width // 2, 0))
            inset = image.width // 10
            logo = image.crop((inset, inset, image.width - inset, image.height - inset)).convert('RGBA')
            side = round(size * logo.width / image.width)
    # An unusually thin banner must still have at least one pixel on each axis.
    scale = side / max(logo.size)
    dimensions = tuple(max(1, round(axis * scale)) for axis in logo.size)
    logo = logo.resize(dimensions, Image.Resampling.LANCZOS)
    canvas = Image.new('RGB', (size, size), background)
    canvas.paste(logo, ((size - logo.width) // 2, (size - logo.height) // 2), logo)
    stream = io.BytesIO()
    canvas.save(stream, 'PNG')
    return stream.getvalue()


def _app_language(site):
    # Public assets use explicit, non-redirecting routes. A cookie or query
    # parameter must never change the language of a cached URL.
    scope = request.httprequest.path.rsplit('/', 1)[0]
    if scope == '/my':
        return scope, site.default_lang_id.code
    for lang in site.language_ids:
        if scope == f'/{lang.url_code}/my':
            return scope, lang.code
    raise NotFound()


class EmployeeApp(http.Controller):

    @http.route(['/my/app.webmanifest', '/<string:code>/my/app.webmanifest'], **PUBLIC)
    def manifest(self, **kw):
        site = request.website.sudo()
        scope, lang = _app_language(site)
        brand = site._pbme_app_brand()
        home = request.env['pb.me.home'].with_context(lang=lang)
        _ = home.env._
        shortcuts = []
        if home.optional('pb.ess.workforce', lambda work: work.portal_clock_enabled(site.company_id)):
            shortcuts.append({'name': _('Clock in'), 'url': scope + '/work/clock?source=app'})
        if 'pb.ess.workforce' in home.env:
            shortcuts.append({'name': _('Ask for leave'), 'url': scope + '/work/leave?source=app'})
        if 'hr.payslip' in home.env:
            shortcuts.append({'name': _('Latest payslip'), 'url': scope + '/payslips?source=app'})
        # Permanent install identity. Never change the scope or start URL: doing
        # so can orphan the app already installed on employees' phones.
        manifest = {
            'id': scope, 'scope': scope, 'start_url': scope + '/app-start',
            'name': brand['name'], 'short_name': _short_name(brand['name']),
            'display': 'standalone', 'orientation': 'portrait',
            'theme_color': '#5A4BB0', 'background_color': '#F5F6FA',
            'lang': lang.replace('_', '-'), 'shortcuts': shortcuts,
            'icons': [{'src': f"/my/app-icon/{key}.png?v={brand['version']}",
                       'sizes': f'{size}x{size}', 'type': 'image/png', 'purpose': purpose}
                      for key, size, purpose in ICONS],
        }
        return request.make_response(json.dumps(manifest), headers=[
            ('Content-Type', 'application/manifest+json'), ('Cache-Control', 'public, max-age=3600')])

    @http.route(['/my/app-start', '/<string:code>/my/app-start'], **PUBLIC)
    def start(self, **kw):
        scope, lang = _app_language(request.website.sudo())
        # Replace any language guessed during website dispatch, even on a
        # first launch with no cookies. Never take a return URL from the client.
        headers = request.future_response.headers
        headers.setlist('Set-Cookie', [cookie for cookie in headers.getlist('Set-Cookie')
                                       if not cookie.startswith('frontend_lang=')])
        request.future_response.set_cookie('frontend_lang', lang)
        return request.make_response('', status=303, headers=[
            ('Location', scope + '/home?source=app'), ('Cache-Control', 'no-store')])

    @http.route('/my/app-icon/<int:size>.png', **PUBLIC)
    def icon(self, size, **kw):
        return self._picture(size, False)

    @http.route('/my/app-icon/maskable-512.png', **PUBLIC)
    def maskable(self, **kw):
        return self._picture(512, True)

    @http.route('/<string:code>/my/app-icon/<string:filename>', **PUBLIC)
    def prefixed_icon(self, **kw):
        # Without an explicit match the website router strips a language
        # prefix and serves a second copy of the unprefixed icon.
        raise NotFound()

    def _picture(self, size, maskable):
        data = _icon_png(request.website._pbme_app_images(), size, maskable)
        versions = request.httprequest.args.getlist('v')
        current = versions == [request.website._pbme_app_brand()['version']]
        cache = 'public, max-age=31536000, immutable' if current else 'public, max-age=300'
        return request.make_response(data, headers=[
            ('Content-Type', 'image/png'), ('Cache-Control', cache)])

    @http.route(['/my/app-sw.js', '/<string:code>/my/app-sw.js'], **PUBLIC)
    def worker(self, **kw):
        scope, _lang = _app_language(request.website.sudo())
        version = request.website._pbme_app_brand()['version']
        script = (STATIC / 'src/worker/app_sw.js').read_text()
        script = script.replace('__PBME_BUILD__', BUILD).replace('__PBME_ICON__', version)
        return request.make_response(script, headers=[
            ('Content-Type', 'text/javascript'), ('Service-Worker-Allowed', scope),
            ('Cache-Control', 'no-cache')])
