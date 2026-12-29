"""Public installer, employee-only markup and administrator controls."""
import ast
import base64
import io
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

import polib
from lxml import etree, html
from PIL import Image
from werkzeug.exceptions import NotFound
from werkzeug.wrappers import Response

from odoo.addons.pb_me_portal.controllers.alerts import EmployeeAlerts
from odoo.addons.pb_me_portal.tests.test_alerts import subscription
from odoo.addons.pb_me_portal.tests.test_portal_accounts import _make_share, _pin_dbfilter
from odoo.addons.pb_me_portal.tests.test_portal_only import PASSWORD, _make_people
from odoo.exceptions import AccessError, UserError
from odoo.modules.module import get_module_path
from odoo.tests import BaseCase, HttpCase, new_test_user, tagged
from odoo.tools.translate import PoFileReader, xml_translate

from ..controllers import app, login
from ..controllers.app import BUILD, _icon_png, _short_name
from ..models.ir_http import _PUBLIC_ASSETS
from ..models.website import _scan_picture

ROOT = Path(__file__).resolve().parents[1]


def _picture(colour, size=(32, 32)):
    stream = io.BytesIO()
    Image.new('RGBA', size, colour).save(stream, 'PNG')
    return base64.b64encode(stream.getvalue())


@tagged('post_install', '-at_install')
class TestAppAssets(BaseCase):

    def test_public_assets_and_background_check_do_not_save_sessions(self):
        for route in (app.EmployeeApp.start, app.EmployeeApp.worker, app.EmployeeApp.manifest,
                      app.EmployeeApp.icon, app.EmployeeApp.maskable, EmployeeAlerts.state):
            self.assertIs(route.original_routing['save_session'], False)
        self.assertEqual(EmployeeAlerts.state.original_routing['auth'], 'user')

    def test_start_ignores_language_guess_and_return_url(self):
        default = SimpleNamespace(code='en_US', url_code='en')
        other = SimpleNamespace(code='vi_VN', url_code='vi')
        site = SimpleNamespace(default_lang_id=default, language_ids=[default, other])
        for root, expected in [('/my', default.code), ('/vi/my', other.code), ('/made-up/my', None)]:
            future = Response()
            future.set_cookie('frontend_lang', default.code if root != '/my' else other.code)
            req = SimpleNamespace(httprequest=SimpleNamespace(path=root + '/app-start'),
                                  website=SimpleNamespace(sudo=lambda: site), future_response=future,
                                  make_response=Response)
            with patch.object(app, 'request', req):
                start = app.EmployeeApp.start.__wrapped__
                if not expected:
                    with self.assertRaises(NotFound):
                        start(app.EmployeeApp())
                    continue
                response = start(app.EmployeeApp(), next='https://example.org', code='made-up')
                self.assertEqual(response.status_code, 303)
                self.assertEqual(response.headers['Location'], root + '/home?source=app')
                cookie, = future.headers.getlist('Set-Cookie')
                self.assertEqual(cookie.split(';')[0], 'frontend_lang=' + expected)

    def test_short_names(self):
        for name, expected in [('Sample', 'Sample'), ('Sample Works North', 'Sample Works'),
                               ('Sample Factory', 'Sample'), ('abcdefghijklm', 'abcdefghijkl')]:
            self.assertEqual(_short_name(name), expected)

    def test_png_fits_on_white(self):
        for size in (180, 192, 512):
            image = Image.open(io.BytesIO(_icon_png([(None, _picture('red', (80, 40)))], size)))
            self.assertEqual((image.format, image.size, image.mode), ('PNG', (size, size), 'RGB'))
            self.assertEqual(image.getpixel((size // 2, size // 2)), (255, 0, 0))
            self.assertEqual(image.getpixel((size // 2, size // 6)), (255, 255, 255))
        masked = Image.open(io.BytesIO(_icon_png([(None, _picture('blue'))], 512, True)))
        self.assertEqual(masked.getpixel((51, 256)), (255, 255, 255))
        self.assertEqual(masked.getpixel((256, 256)), (0, 0, 255))
        for dimensions in ((1024, 1), (1, 1024)):
            banner = _icon_png([(None, _picture('blue', dimensions))], 180)
            self.assertEqual(Image.open(io.BytesIO(banner)).size, (180, 180))
        for size in (64, 5000):
            with self.assertRaises(NotFound):
                _icon_png([], size)

    def test_default_icons_fill_the_square(self):
        brand = (90, 75, 176)
        for size, maskable in ((512, True), (180, False)):
            image = Image.open(io.BytesIO(_icon_png([], size, maskable)))
            self.assertEqual(image.size, (size, size))
            foreground = 0
            for y in range(size):
                for x in range(size):
                    if image.getpixel((x, y)) != brand:
                        foreground += 1
                        self.assertLessEqual((x - size / 2) ** 2 + (y - size / 2) ** 2, (size * .4) ** 2)
            self.assertGreater(foreground, size * size * .05)

    def test_bad_picture_falls_back(self):
        bad = (None, base64.b64encode(b'broken'))
        logo = (None, _picture('blue'))
        self.assertEqual(_icon_png([bad, logo], 180), _icon_png([logo], 180))
        self.assertEqual(_icon_png([bad], 180), _icon_png([], 180))
        self.assertEqual(Image.open(io.BytesIO(_icon_png([], 512))).getpixel((256, 72)), (90, 75, 176))

    def test_scan_card(self):
        views = etree.parse(str(ROOT / 'views/phone_app.xml'))
        card, = views.xpath('//template[@id="app_scan"]/section')
        self.assertTrue({'d-none', 'd-md-flex'} <= set(card.get('class').split()))
        uri = _scan_picture('https://example.org/my/home')
        self.assertEqual(uri.split(',')[0], 'data:image/png;base64')
        Image.open(io.BytesIO(base64.b64decode(uri.split(',')[1]))).verify()

    def test_settings_words(self):
        directory = get_module_path('pb_settings', display_warning=False)
        if not directory:
            self.skipTest('Guided Settings is optional')
        settings = Path(directory)
        xml = etree.parse(str(settings / 'static/src/xml/settings_inplace.xml'))
        section, = xml.xpath('//section[@class="pbsf-phone-app"]')
        labels = {text.strip() for text in section.itertext() if text.strip()}
        labels.update(section.xpath('.//@label.translate | .//@line.translate'))
        self.assertTrue({'Name under the icon', 'Icon picture', 'Employee phone app'} <= labels)
        for locale in ('vi_VN', 'id_ID'):
            with (settings / f'i18n/{locale}.po').open('rb') as file:
                rows = list(PoFileReader(file))
            web = {r['src'] for r in rows if r['value'] and 'odoo-javascript' in r['comments']}
            self.assertFalse(labels - web, labels - web)
            note = "This is used for %s, the company of your employee website."
            self.assertTrue(any(r['src'] == note and r['value'].count('%s') == 1 for r in rows))

    def test_words(self):
        switch = etree.parse(str(ROOT / 'static/src/xml/alerts_setting.xml'))
        terms = set(switch.xpath('//@label.translate | //@line.translate'))
        xml = etree.parse(str(ROOT / 'views/phone_app.xml'))
        for node in xml.xpath('/odoo/template'):
            xml_translate(lambda s: terms.add(s) or s, etree.tostring(node, encoding='unicode'))
        for source in ('controllers/app.py', 'models/res_company.py'):
            for call in ast.walk(ast.parse((ROOT / source).read_text())):
                if isinstance(call, ast.Call):
                    if isinstance(call.func, ast.Name) and call.func.id == '_':
                        terms.add(call.args[0].value)
                    terms.update(kw.value.value for kw in call.keywords if kw.arg in ('string', 'help'))
        offline = (ROOT / 'static/src/worker/offline.html').read_text()
        lines = [line.strip() for line in html.fromstring(offline).xpath('//body//text()[normalize-space()]')
                 if line.strip()]
        script = (ROOT / 'static/src/worker/offline_clock.js').read_text()
        words = json.loads(script.split('const words = ', 1)[1].split(';\n', 1)[0])
        terms.update(lines)
        terms.update(row[0] for row in words.values())
        self.assertGreaterEqual(len(terms), 27)
        for locale in ('vi_VN', 'id_ID'):
            entries = {e.msgid: e.msgstr for e in polib.pofile(str(ROOT / f'i18n/{locale}.po')) if e.msgstr}
            self.assertFalse(terms - entries.keys(), terms - entries.keys())
            for term in terms:
                self.assertEqual(term.count('%s'), entries[term].count('%s'))
                self.assertNotRegex(term + entries[term], r'(?i)\b(odoo|payobook)\b')
            for line in lines:
                self.assertIn(entries[line], script)
            for row in words.values():
                self.assertEqual(entries[row[0]], row[1 if locale == 'vi_VN' else 2])
        # New labels must come from the reviewed vocabulary, including in script.
        self.assertNotRegex((ROOT / 'static/src/interactions/phone_app.js').read_text(),
                            r'(?i)\b(odoo|payobook)\b')


@tagged('post_install', '-at_install')
class TestEmployeeApp(HttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        _pin_dbfilter(cls)
        cls.site = cls.env.ref('website.default_website')
        cls.company = cls.site.company_id
        cls.employee, _emp = _make_share(cls.env, 'test_phone_app', 'Sample Employee', PASSWORD)

    def _get(self, path):
        response = self.url_open(path, timeout=60, allow_redirects=False)
        self.assertEqual(response.status_code, 200, path)
        return response

    def _second_language(self):
        lang = (self.site.language_ids - self.site.default_lang_id)[:1]
        if not lang:
            code = 'vi_VN' if self.site.default_lang_id.code != 'vi_VN' else 'en_US'
            lang = self.env['res.lang']._activate_lang(code)
            self.site.language_ids |= lang
        return lang

    def test_sign_in_words_in_the_page_language(self):
        for code, email, password, button in [
                ('en_US', 'Enter your email', 'Enter your password', 'Log in'),
                ('fr_FR', None, None, None),
                ('vi_VN', 'Nhập email của bạn', 'Nhập mật khẩu của bạn', 'Đăng nhập'),
                ('id_ID', 'Masukkan email Anda', 'Masukkan kata sandi Anda', 'Masuk')]:
            with self.subTest(language=code):
                # A previous frontend_lang cookie can redirect the unprefixed default page.
                self.opener.cookies.clear()
                lang = self.env['res.lang'].search([('code', '=', code), ('active', '=', True)], limit=1)
                if not lang:
                    self.skipTest(f'{code} is not installed. Enable it before the test upgrade.')
                if code == 'fr_FR':
                    # Compare with the installed base view before our inherited changes.
                    base = etree.fromstring(self.env.ref('web.login').with_context(lang=code).arch_db.encode())
                    email, = base.xpath('//input[@id="login"]/@placeholder')
                    password, = base.xpath('//input[@id="password"]/@placeholder')
                    button, = base.xpath('//button[@type="submit" and not(@name)]/text()')
                    button = button.strip()
                self.site.language_ids |= lang
                prefix = '' if lang == self.site.default_lang_id else '/' + lang.url_code
                doc = html.fromstring(self._get(prefix + '/web/login').text)
                self.assertEqual(doc.xpath('//input[@id="login"]/@placeholder'), [email])
                self.assertEqual(doc.xpath('//input[@id="password"]/@placeholder'), [password])
                self.assertIn(button, [b.text_content().strip() for b in doc.xpath('//button[@type="submit"]')])
                if code == 'vi_VN':
                    self.assertFalse(doc.xpath('//footer//a[normalize-space()="Hợp pháp"]'))

    def test_wrong_sign_in_words_in_the_page_language(self):
        for code, expected in [('id_ID', 'Email atau kata sandi salah'),
                               ('vi_VN', 'Email hoặc mật khẩu không đúng.')]:
            with self.subTest(language=code):
                if not self.env['res.lang']._lang_get(code):
                    self.skipTest(f'Enable {code} before the test upgrade.')
                env = self.env(context=dict(self.env.context, lang=code))
                base = login.code_translations.get_python_translations('web', code)
                values = {'error': base.get('Wrong login/password') or 'Wrong login/password'}
                login._login_words(env, values)
                self.assertEqual(values['error'], expected)
                other = {'error': 'Account locked'}
                login._login_words(env, other)
                self.assertEqual(other['error'], 'Account locked')

    def test_app_languages(self):
        second = self._second_language()
        self.authenticate(self.employee.login, PASSWORD)
        for lang, scope in [(self.site.default_lang_id, '/my'), (second, f'/{second.url_code}/my')]:
            doc = html.fromstring(self._get(scope + '/home').text)
            manifest = scope + '/app.webmanifest'
            self.assertEqual(doc.xpath('//head/link[@rel="manifest"]/@href'), [manifest])
            self.assertEqual(doc.xpath('//*[@id="wrapwrap"]/@data-pbme-scope'), [scope])
            self.assertTrue(doc.xpath('//*[@data-auto="1"]//*[@id="pbme-guide"]'))
            url = (self.site.domain or self.base_url()).rstrip('/') + scope + '/home'
            self.assertEqual(doc.xpath('//img[@data-home-url]/@src'), [_scan_picture(url)])
            data = self._get(manifest).json()
            self.assertEqual((data['id'], data['scope'], data['start_url'], data['lang']),
                             (scope, scope, scope + '/app-start', lang.code.replace('_', '-')))
            for item in data['shortcuts']:
                self.assertTrue(item['url'].startswith(scope + '/'))
            urls = [item['url'] for item in data['shortcuts']]
            self.assertEqual(scope + '/work/leave?source=app' in urls, 'pb.ess.workforce' in self.env)
            self.assertNotIn(scope + '/holidays?source=app', urls)
            for icon in data['icons']:
                self.assertTrue(icon['src'].startswith('/my/app-icon/'))
            self.assertEqual(self._get(scope + '/app-sw.js').headers['Service-Worker-Allowed'], scope)
        self.assertEqual(self._get('/my/app.webmanifest?code=made-up').json()['scope'], '/my')
        for asset in ('app.webmanifest', 'app-sw.js', 'app-start'):
            response = self.url_open('/made-up/my/' + asset, allow_redirects=False)
            self.assertEqual(response.status_code, 404)
        icon = f'/{second.url_code}/my/app-icon/180.png'
        self.assertEqual(self.url_open(icon, allow_redirects=False).status_code, 404)

    def test_public_manifest(self):
        self.authenticate(None, None)
        self.company.pbme_app_name = 'Sample Works North'
        response = self._get('/my/app.webmanifest')
        self.assertEqual(response.headers['Content-Type'].split(';')[0], 'application/manifest+json')
        self.assertEqual(response.headers['Cache-Control'], 'public, max-age=3600')
        data = response.json()
        self.assertEqual(set(data), {'id', 'scope', 'start_url', 'display', 'orientation', 'name',
                                    'short_name', 'theme_color', 'background_color', 'lang', 'icons', 'shortcuts'})
        self.assertEqual((data['id'], data['scope'], data['start_url']), ('/my', '/my', '/my/app-start'))
        self.assertEqual((data['name'], data['short_name']), ('Sample Works North', 'Sample Works'))
        self.assertEqual(data['lang'], self.site.default_lang_id.code.replace('_', '-'))
        self.assertEqual(data['display'], 'standalone')
        self.assertEqual([i['purpose'] for i in data['icons']], ['any', 'any', 'maskable'])
        self.assertNotIn(self.employee.name, response.text)
        self.company.pbme_app_name = False
        self.assertEqual(self._get('/my/app.webmanifest').json()['name'], self.company.name)
        for enabled in (False, True):
            self.env['ir.config_parameter'].sudo().set_param(
                f'pb_ess_workforce.portal_clock.{self.company.id}', '1' if enabled else '0')
            urls = [item['url'] for item in self._get('/my/app.webmanifest').json()['shortcuts']]
            self.assertEqual('/my/work/clock?source=app' in urls, enabled and 'pb.ess.workforce' in self.env)
            self.assertEqual('/my/work/leave?source=app' in urls, 'pb.ess.workforce' in self.env)
            self.assertEqual('/my/payslips?source=app' in urls, 'hr.payslip' in self.env)

    def test_public_icons(self):
        self.authenticate(None, None)
        self.company.logo = _picture('red')
        self.site.logo = _picture('blue')
        self.company.pbme_app_icon = _picture('black')
        paths = [i['src'] for i in self._get('/my/app.webmanifest').json()['icons']]
        touch = self.site._pbme_app_brand()['touch']
        for path, size in zip([touch, *paths], [180, 192, 512, 512], strict=True):
            response = self._get(path)
            image = Image.open(io.BytesIO(response.content))
            self.assertEqual((image.format, image.size), ('PNG', (size, size)))
            self.assertEqual(image.getpixel((size // 2, size // 2)), (0, 0, 0))
            self.assertEqual(response.headers['Cache-Control'], 'public, max-age=31536000, immutable')
            for query in ('', '?v=wrong'):
                unversioned = self._get(urlsplit(path).path + query)
                self.assertEqual(unversioned.headers['Cache-Control'], 'public, max-age=300')
        for size in (64, 5000):
            self.assertEqual(self.url_open(f'/my/app-icon/{size}.png').status_code, 404)
        self.company.pbme_app_icon = False
        self.assertNotEqual(self._get('/my/app.webmanifest').json()['icons'][0]['src'], paths[0])
        self.assertEqual(self._get(paths[0]).headers['Cache-Control'], 'public, max-age=300')
        url = '/my/app-icon/192.png'
        self.assertEqual(Image.open(io.BytesIO(self._get(url).content)).getpixel((96, 96)), (0, 0, 255))
        self.site.logo = self.site._default_logo()
        self.assertEqual(Image.open(io.BytesIO(self._get(url).content)).getpixel((96, 96)), (255, 0, 0))
        self.company.logo = False
        self.assertEqual(self._get(url).content, _icon_png([], 192))

    def test_worker(self):
        self.authenticate(None, None)
        worker = self._get('/my/app-sw.js')
        self.assertEqual(worker.headers['Service-Worker-Allowed'], '/my')
        self.assertEqual(worker.headers['Cache-Control'], 'no-cache')
        self.assertIn(BUILD, worker.text)
        self.assertNotIn('cache.put', worker.text)
        self.assertNotIn('__PBME_', worker.text)
        self.assertIn('No internet', self._get('/pb_me_portal_website/static/src/worker/offline.html').text)

    def _asset_paths(self):
        lang = self._second_language()
        return _PUBLIC_ASSETS | {f'/{lang.url_code}/my/{asset}'
                                 for asset in ('app.webmanifest', 'app-sw.js', 'app-start')}

    def _check_asset(self, path):
        if path.endswith('/app-start'):
            response = self.url_open(path, allow_redirects=False)
            self.assertEqual(response.status_code, 303)
            self.assertEqual(urlsplit(response.headers['Location']).path, path.removesuffix('app-start') + 'home')
        else:
            self._get(path)

    def test_start_pins_language(self):
        second = self._second_language()
        self.authenticate(self.employee.login, PASSWORD)
        for lang, scope in [(second, f'/{second.url_code}/my'), (self.site.default_lang_id, '/my')]:
            response = self.url_open(scope + '/app-start?next=https://example.org', timeout=60)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.url, self.base_url() + scope + '/home?source=app')
            self.assertEqual(response.history[0].cookies.get('frontend_lang'), lang.code)
            self.assertEqual(len(response.history), 1)
        self.authenticate(None, None)
        response = self.url_open('/my/app-start')
        login = urlsplit(response.url)
        self.assertTrue(login.path.endswith('/web/login'))
        self.assertEqual(parse_qs(login.query)['redirect'], ['/my/home?source=app'])
        self.assertNotIn('session_id', response.history[0].cookies)
        doc = html.fromstring(response.text)
        self.assertFalse(doc.xpath('//*[@data-pbme-shell or @data-pbme-unread or @data-pbme-scope or @id="pbme-manifest"]'))

    def test_first_sign_in_after_app_start(self):
        self.authenticate(None, None)
        # Signed out, fresh session. (The cookie is kept: on a server with several databases it
        # is what selects the database for the test request.)
        response = self.url_open('/my/app-start', timeout=60)
        self.assertNotIn('session_id', response.history[0].cookies)
        self.assertTrue(urlsplit(response.url).path.endswith('/web/login'))
        form = html.fromstring(response.text)
        tokens = form.xpath('//form[.//input[@name="login"]]//input[@name="csrf_token"]/@value')
        self.assertTrue(tokens)
        # An installed worker can update while the original sign-in form is open.
        for asset in ('/my/app-sw.js', '/my/app.webmanifest', '/my/app-icon/192.png'):
            self.assertNotIn('session_id', self._get(asset).cookies)
        result = self.url_open('/web/login', data={
            'login': self.employee.login, 'password': PASSWORD, 'csrf_token': tokens[0],
            'redirect': '/my/home?source=app',
        }, timeout=60)
        self.assertEqual(result.status_code, 200)
        self.assertEqual(html.fromstring(result.text).xpath('//*[@id="wrapwrap"]/@data-pbme-user'),
                         [str(self.employee.id)])

    def test_access_doors(self):
        if 'biz_access' not in self.env['ir.module.module']._installed():
            self.skipTest('Sign-in rules are optional')
        from odoo.addons.biz_access.models import two_step_rule

        paths = self._asset_paths()
        self.authenticate(self.employee.login, PASSWORD)
        self.employee.sudo().pb_must_change_password = True
        for path in sorted(paths, key=lambda path: path.startswith('/my/')):
            self._check_asset(path)
        self.assertEqual(urlsplit(self.url_open('/my/home', allow_redirects=False).headers['Location']).path,
                         '/biz_access/first-password')
        self.employee.sudo().pb_must_change_password = False
        with patch.object(two_step_rule, 'read_rule', return_value=True), \
                patch.object(two_step_rule, 'needs_setup', return_value=True):
            for path in sorted(paths, key=lambda path: path.startswith('/my/')):
                self._check_asset(path)
            self.assertEqual(urlsplit(self.url_open('/my/home', allow_redirects=False).headers['Location']).path,
                             '/web/two-step')

    def test_pending_notice_still_gates_home(self):
        if 'pb.privacy.consent' not in self.env:
            self.skipTest('Privacy notices are optional')
        paths = self._asset_paths()
        self.authenticate(self.employee.login, PASSWORD)
        with patch.object(type(self.env['pb.privacy.consent']), '_pb_pending', return_value=(True, None)):
            for path in sorted(paths, key=lambda path: path.startswith('/my/')):
                self._check_asset(path)
            for path in ('/my/home', '/my/account', '/my/more'):
                response = self.url_open(path, allow_redirects=False)
                self.assertEqual(urlsplit(response.headers['Location']).path, '/my/privacy/notice')
            for path in ('/my/app.webmanifest/extra', '/my/app-sw.js2', '/my/app-icon/64.png'):
                self.assertFalse(self.env['ir.http']._pbme_public_asset(path))

    def test_signed_out_alert_tap_keeps_destination(self):
        self.authenticate(None, None)
        for path in ('/my/alerts', '/my/payslips/999999999'):
            login = urlsplit(self.url_open(path).url)
            self.assertTrue(login.path.endswith('/web/login'))
            self.assertEqual(urlsplit(parse_qs(login.query)['redirect'][0]).path, path)
        self.authenticate(self.employee.login, PASSWORD)
        self.assertEqual(self._get('/my/alerts').status_code, 200)

    def test_alerts_page_and_privacy(self):
        other, emp = _make_share(self.env, 'test_alert_peer', 'Another Person')
        self.env.company.sudo().pbme_alerts_on = True
        alerts = self.env['pb.me.alert'].sudo()
        self.authenticate(self.employee.login, PASSWORD)
        self.assertIn('Nothing new. We will tell you here when something happens.', self._get('/my/alerts').text)
        values = dict(company_id=emp.company_id.id, kind='notice', key='notice:sample')
        mine, theirs = alerts.create([dict(values, user_id=user.id, url='/my/notices/' + str(user.id))
                                     for user in (self.employee, other)])
        args = subscription()
        devices = self.env['pb.me.push.device'].with_user(other)
        self.assertTrue(devices._operation('subscribe', **args)['ok'])
        forged = {'user_id': other.id, 'endpoint': args['endpoint']}
        state = self.make_jsonrpc_request('/my/alerts/state', forged)
        self.assertEqual(state, {'unread': 1, 'subscribed': False})
        page = html.fromstring(self._get('/my/home').text)
        self.assertEqual(page.xpath('//a[@class="o_pbme_bell"]/span[last()]/text()'), ['1'])
        self.assertEqual(page.xpath('//*[@id="wrapwrap"]/@data-pbme-unread'), ['1'])
        page = html.fromstring(self._get('/my/alerts?user_id=' + str(other.id)).text)
        self.assertTrue(page.xpath('//div[@class="pbme-hero"]//h1[normalize-space()="Alerts"]'))
        self.assertTrue(page.xpath('//h2[normalize-space()="New"]'))
        self.assertTrue(page.xpath('//*[@class="pbme-unread"]'))
        self.assertEqual(page.xpath('//a[@class="o_pbme_back"]/@href'), ['/my/more'])
        self.assertEqual(page.xpath('//section[@class="pbme-alert-group"]//a/@href'), [mine.url])
        self.assertEqual(self.make_jsonrpc_request('/my/alerts/state'), {'unread': 0})
        self.assertIn('Earlier', self._get('/my/alerts').text)
        self.assertFalse(theirs.read_at)
        self.assertTrue(mine.read_at)
        for op in ('subscribe', 'test', 'unsubscribe'):
            result = self.make_jsonrpc_request('/my/alerts/push', {**args, 'op': op, 'user_id': other.id})
            self.assertEqual(result['ok'], op == 'unsubscribe')
        self.assertTrue(devices._own(emp))
        self.assertFalse(alerts.search_count([('user_id', '=', other.id), ('kind', '=', 'test')]))
        self.env.company.sudo().pbme_alerts_on = False
        for url in ('/my/home', '/my/more', '/my/alerts'):
            page = html.fromstring(self._get(url).text)
            self.assertFalse(page.xpath('//a[@class="o_pbme_bell" or @data-alert-status]'))
        self.assertIn('Alerts are off.', page.text_content())
        self.assertTrue(self.make_jsonrpc_request('/my/alerts/state')['off'])
        for op in ('key', 'subscribe', 'test', 'unsubscribe'):
            self.assertTrue(self.make_jsonrpc_request('/my/alerts/push', {'op': op})['off'])

    def test_employee_pages(self):
        self.company.pbme_app_name = 'Sample & Co'
        self.authenticate(self.employee.login, PASSWORD)
        doc = html.fromstring(self._get('/my/home').text)
        self.assertEqual(doc.xpath('//head/link[@rel="manifest"]/@href'), ['/my/app.webmanifest'])
        for key, expected in [('theme-color', '#5A4BB0'), ('mobile-web-app-capable', 'yes'),
                              ('apple-mobile-web-app-capable', 'yes'), ('apple-mobile-web-app-title', 'Sample & Co'),
                              ('apple-mobile-web-app-status-bar-style', 'default')]:
            self.assertEqual(doc.xpath(f'//head/meta[@name="{key}"]/@content'), [expected])
        touch, = doc.xpath('//head/link[@rel="apple-touch-icon"][contains(@href,"/my/app-icon/")]/@href')
        self.assertTrue(touch.startswith('/my/app-icon/180.png?v='))
        self.assertTrue(doc.xpath('//*[@data-auto="1"]//*[@id="pbme-guide"]'))
        picture, = doc.xpath('//img[@data-home-url]')
        url = (self.site.domain or self.base_url()).rstrip('/') + '/my/home'
        self.assertEqual(picture.get('data-home-url'), url)
        self.assertEqual(picture.get('src'), _scan_picture(url))
        more = html.fromstring(self._get('/my/more').text)
        self.assertEqual(more.xpath(
            '//head/link[@rel="apple-touch-icon"][contains(@href,"/my/app-icon/")]/@href'), [touch])
        self.assertTrue(more.xpath('//section[@class="pbme-app-links"]//a[@aria-controls="pbme-guide"]'))
        self.assertTrue(more.xpath('//*[@id="pbme-guide"]'))
        self.assertFalse(more.xpath('//*[@data-auto="1"]'))
        if 'pb.my.training' in self.env:
            training = html.fromstring(self._get('/my/training').text)
            self.assertNotIn('/my/app.webmanifest', training.xpath('//link[@rel="manifest"]/@href'))
            self.assertFalse(training.xpath('//meta[@name="theme-color" and @content="#5A4BB0"]'))
            self.assertFalse(training.xpath('//link[@rel="apple-touch-icon" and starts-with(@href,"/my/app-icon/")]'))

    def test_other_pages(self):
        self.authenticate(None, None)
        public = self.url_open('/')
        *_, staff = _make_people(self.env, 'test_phone_backend', password=PASSWORD)
        self.authenticate(staff.login, PASSWORD)
        path = '/bizapp' if 'biz_deroute' in self.env['ir.module.module']._installed() else '/odoo'
        backend = self.url_open(path)
        for response in (public, backend):
            self.assertEqual(response.status_code, 200)
            self.assertFalse(urlsplit(response.url).path.startswith('/my'))
            self.assertNotIn('/my/app.webmanifest', response.text)
            self.assertNotIn('/my/app-icon/', response.text)
            self.assertNotIn('pbme-guide-title', response.text)

    def test_settings(self):
        if 'pb.settings' not in self.env:
            self.skipTest('Guided Settings is optional')
        admin = self.env.ref('base.user_admin')
        settings = self.env['pb.settings'].with_user(admin)
        settings.save_phone_app('name', 'Sample')
        settings.save_phone_app('icon', _picture('red', (1300, 1300)).decode())
        self.company.invalidate_recordset()
        self.assertEqual(self.company.pbme_app_name, 'Sample')
        self.assertEqual(Image.open(io.BytesIO(base64.b64decode(self.company.pbme_app_icon))).size, (1024, 1024))
        plain, *_ = _make_people(self.env, 'test_phone_settings')
        for user in (plain, self.employee):
            for field in ('name', 'icon'):
                with self.assertRaises(AccessError):
                    settings.with_user(user).save_phone_app(field, False)
                with self.assertRaises(AccessError):
                    self.company.with_user(user).write({'pbme_app_' + field: False})

        editor = new_test_user(self.env, login='test_phone_editor',
                               groups='base.group_user,pb_settings.group_company_editor')
        self.assertFalse(self.env['pb.company.profile'].with_user(editor).profile()['phone_app'])
        with self.assertRaises(AccessError):
            settings.with_user(editor).save_phone_app('name', 'Sample')

    def test_tenant_admin_phone_settings(self):
        role = self.env.ref('pb_vendor_access.role_tenant_administrator', raise_if_not_found=False)
        if 'pb.settings' not in self.env or not role:
            self.skipTest('Guided Settings and the tenant role are optional')
        role.sudo()._ensure_membership_group()   # created on first use; absent on a fresh database
        admin = new_test_user(self.env, login='test_phone_tenant', groups='base.group_user')
        admin.sudo().write({'group_ids': [(4, group.id) for group in role.group_ids | role.membership_group_id]})
        self.assertFalse(admin.has_group('base.group_system'))
        other = self.env['res.company'].sudo().create({'name': 'Sample Other'})
        admin.sudo().write({'company_ids': [(4, other.id)]})
        settings = self.env['pb.settings'].with_user(admin).with_context(
            allowed_company_ids=[other.id], website_id=-1)
        profile = self.env['pb.company.profile'].with_user(admin)
        self.assertIn(self.company.name, profile.profile()['phone_app']['note'])
        settings.save_phone_app('alerts', False)
        self.assertFalse(profile.profile()['phone_app']['alerts'])
        self.assertTrue(other.pbme_alerts_on)
        settings.save_phone_app('alerts', True)
        self.assertTrue(profile.profile()['phone_app']['alerts'])
        params = self.env['ir.config_parameter'].sudo()
        self.assertFalse(profile.profile()['phone_app']['long_signin'])
        settings.save_phone_app('long_signin', True)
        self.assertEqual(params.get_param('sessions.max_inactivity_seconds'), str(30 * 24 * 60 * 60))
        self.assertTrue(profile.profile()['phone_app']['long_signin'])
        settings.save_phone_app('long_signin', False)
        self.assertFalse(params.get_param('sessions.max_inactivity_seconds'))
        staff = new_test_user(self.env, login='test_phone_signin_staff',
                              groups='base.group_user,hr.group_hr_manager')
        with self.assertRaises(AccessError):
            self.env['pb.settings'].with_user(staff).save_phone_app('long_signin', True)
        self.assertFalse(params.get_param('sessions.max_inactivity_seconds'))
        settings.save_phone_app('name', ' Sample Works ')
        settings.save_phone_app('icon', _picture('red', (512, 512)).decode())
        reopened = profile.profile()['phone_app']
        self.assertEqual(reopened['name'], 'Sample Works')
        self.assertTrue(reopened['custom_icon'])
        self.assertEqual(reopened['preview'], self.site._pbme_app_brand()['touch'])
        self.assertEqual(self.company.pbme_app_name, reopened['name'])
        self.assertFalse(other.pbme_app_name or other.pbme_app_icon)
        with self.assertRaises(UserError):
            settings.save_phone_app('company_id', other.id)
        with self.assertRaises(UserError):
            settings.save_phone_app('icon', base64.b64encode(b'not an image').decode())
        settings.save_phone_app('icon', False)
        settings.save_phone_app('name', '')
        self.assertFalse(profile.profile()['phone_app']['custom_icon'])
        self.assertEqual(self.site._pbme_app_name(), self.company.name)
