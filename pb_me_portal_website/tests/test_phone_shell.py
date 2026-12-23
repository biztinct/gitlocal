"""Phone navigation and the shared employee directory of pages."""
import re
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from urllib.parse import urlsplit

from lxml import etree, html

from odoo.addons.pb_me_portal.models import pb_me_home
from odoo.addons.pb_me_portal.tests.test_portal_accounts import _make_share, _pin_dbfilter
from odoo.addons.pb_me_portal.tests.test_portal_only import PASSWORD, _make_people
from odoo.modules.module import get_module_path
from odoo.tests import BaseCase, HttpCase, tagged

from ..models import website


class TestShellRules(BaseCase):

    def test_leave_needs_workforce_and_tracks_employee_pages(self):
        class Env(dict):
            _ = staticmethod(lambda value: value)

        env = Env()
        home = SimpleNamespace(env=env, optional=lambda model, fn: True if model == 'hr.employee' else None)
        for model in ('pb.holidays', 'pb.ess.workforce'):
            env.clear()
            env[model] = True
            for path, active in [('/my/work/leave', True), ('/vi/my/work/leave/3/document', True),
                                 ('/my/leave-calendar', True), ('/my/holidays', False),
                                 ('/my/work/leave-other', False)]:
                req = SimpleNamespace(httprequest=SimpleNamespace(path=path))
                with patch.object(pb_me_home, 'request', req):
                    tabs = pb_me_home.PbMeHome.shell_data(home)['tabs']
                self.assertTrue(tabs)
                leave = [(t['url'], t['active']) for t in tabs if t['key'] == 'leave']
                self.assertEqual(leave, [('/my/work/leave', active)] if model == 'pb.ess.workforce' else [])

    def test_only_employee_pages_use_the_slim_bar(self):
        for uid in (None, 7):
            for path in ('/web/login', '/vi/web/login', '/my/home', '/vi/my/alerts'):
                req = SimpleNamespace(httprequest=SimpleNamespace(path=path), session=SimpleNamespace(uid=uid))
                with patch.object(website, 'request', req):
                    self.assertEqual(website.Website._pbme_bare_page(None), '/my/' in path)


@tagged('post_install', '-at_install')
class TestPhoneShell(HttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        _pin_dbfilter(cls)
        cls.share, _employee = _make_share(cls.env, 'test_mobile_share', 'Sample Employee', PASSWORD)
        cls.plain, _, cls.lead, _ = _make_people(cls.env, 'test_mobile', password=PASSWORD)
        cls.unlinked, _ = _make_share(cls.env, 'test_mobile_unlinked', 'Sample Visitor', PASSWORD, employee=False)

    def _page(self, url):
        response = self.url_open(url, timeout=60)
        self.assertEqual(response.status_code, 200, url)
        return html.fromstring(response.text)

    def _tabs(self, doc):
        return doc.xpath('//nav[@class="o_pbme_appbar"]/a')

    def _check_active(self, doc, key, back=False):
        self.assertEqual([a.get('data-tab') for a in self._tabs(doc)
                          if a.get('aria-current') == 'page'], [key] if key else [])
        self.assertEqual(doc.xpath('//a[@class="o_pbme_back"]/@href'), ['/my/more'] if back else [])

    def test_employee_and_roots(self):
        self.authenticate(self.plain.login, PASSWORD)
        doc = self._page('/my')
        keys = ['home', 'pay', 'leave', 'requests', 'more']
        if 'pb.ess.workforce' not in self.env:
            keys.remove('leave')
        self.assertEqual([a.get('data-tab') for a in self._tabs(doc)], keys)
        labels = {'home': 'Home', 'pay': 'Payslips', 'leave': 'Leave',
                  'requests': 'Requests', 'more': 'More'}
        self.assertEqual([a.text_content().strip() for a in self._tabs(doc)], [labels[k] for k in keys])
        self.assertIn('viewport-fit=cover', doc.xpath('//meta[@name="viewport"]/@content')[0])
        self.assertEqual(self._tabs(doc)[0].get('href'), '/my/home')
        if 'leave' in keys:
            self.assertEqual(doc.xpath('//a[@data-tab="leave"]/@href'), ['/my/work/leave'])
        # /my can land on the wall. The Home tab always opens the personal page.
        wall = doc.xpath('//*[@name="pb_me_portal_comm.Wall"]')
        self._check_active(doc, None if wall else 'home')
        for tab in self._tabs(doc):
            with self.subTest(tab=tab.get('data-tab')):
                self._check_active(self._page(tab.get('href')), tab.get('data-tab'))
        security = self._page('/my/security')
        self._check_active(security, None, back=True)
        self.assertEqual(security.xpath('//span[@class="o_pbme_page_title"]/text()'), ['Sign-in and security'])
        self.assertTrue(security.xpath('//a[contains(@class,"pbme-security-back")]'))
        profile = self._page('/my/profile')
        self.assertEqual(profile.xpath('//span[@class="o_pbme_page_title"]/text()'), ['My Profile'])
        self.authenticate(None, None)
        public = self._page('/')
        self.assertFalse(self._tabs(public))
        self.assertNotIn('viewport-fit=cover', public.xpath('//meta[@name="viewport"]/@content')[0])

    def test_manager_waiting_approval(self):
        if 'pb.me.team' not in self.env:
            self.skipTest('The team pages are optional')
        # Use the same generic approval route and seat helper as the team tests.
        from odoo.addons.pb_approval_config.tests.common import MatrixCase

        self.company = self.env.company
        MatrixCase.hold(self, self.env.ref('biz_approval_workflow.role_approver'), self.lead)
        made = self.env['pb.approval.inbox'].with_user(self.plain).ask({'name': 'Sample sign-off'})
        request = self.env['biz.approval.request'].browse(made['request_id'])
        self.assertEqual(request.state, 'pending')
        self.assertIn(self.lead, request.step_ids.seat_ids.acting_user_id)
        self.authenticate(self.lead.login, PASSWORD)
        approval = self._tabs(self._page('/my/home'))[-2]
        self.assertEqual(approval.get('data-tab'), 'approvals')
        self.assertEqual(approval.xpath('.//*[@aria-label="1 waiting"]/text()'), ['1'])
        self._check_active(self._page(approval.get('href')), 'approvals')

    def test_manager_count_zero_and_failure(self):
        if 'pb.me.team' not in self.env:
            self.skipTest('The team pages are optional')
        self.authenticate(self.lead.login, PASSWORD)
        approval = self._tabs(self._page('/my/home'))[-2]
        self.assertEqual(approval.get('data-tab'), 'approvals')
        self.assertFalse(approval.xpath('.//*[@class="o_pbme_count"]'))
        team = type(self.env['pb.me.team'])
        with patch.object(team, 'my_turn_count', side_effect=RuntimeError('count unavailable')):
            self.assertEqual(self._tabs(self._page('/my/home'))[-2].get('data-tab'), 'requests')

    def test_more_uses_the_same_tiles_for_portal_login(self):
        self.authenticate(self.share.login, PASSWORD)
        home = self._page('/my/home')
        more = self._page('/my/more')
        self._check_active(more, 'more')
        self.assertTrue(more.xpath('//input[@type="search" and @aria-label="Search all pages"]'))
        self.assertTrue(more.xpath('//h2[normalize-space()="This app"]'))
        tiles = '//div[contains(@class,"o_portal_index_card") and not(@data-pbme-hidden)]/a/@href'
        apps = more.xpath('//section[@class="pbme-app-links"]//a/@href')
        self.assertEqual(apps, ['/my/alerts', '/my/security', '/my/account', '/web/session/logout?redirect=/'])
        excluded = {urlsplit(a.get('href')).path for a in self._tabs(home)} | set(apps)
        self.assertTrue(home.xpath(tiles))
        # The desktop registry hides tiles whose doors are on a Home card.
        # More shows those too, except the destinations already in the tab bar.
        all_tiles = '//div[contains(@class,"o_portal_index_card")]/a/@href'
        expected = [url for url in home.xpath(all_tiles) if urlsplit(url).path not in excluded]
        if 'pb.wall.post' in self.env:
            expected.append('/my/wall')
            wall, = more.xpath('//div[@data-pbme-group="people"]/a[@href="/my/wall"]')
            self.assertEqual(wall.text_content().strip(), 'The wall')
            page = self._page(wall.get('href'))
            self.assertTrue(page.xpath('//*[@name="pb_me_portal_comm.Wall"]'))
            self._check_active(page, None)
        self.assertCountEqual(more.xpath(tiles), expected)
        if 'pb.pay.apply' in self.env:
            self.assertIn('/my/pay', more.xpath(tiles))
        self.assertFalse(more.xpath('//*[@data-pbme-hidden or @data-pbme-slot]'))
        self.assertFalse({'/my/work/leave', '/my/payslips'} &
                         {urlsplit(href).path for href in more.xpath('//main//a/@href')})

    def test_more_pay_package_uses_home_eligibility(self):
        if 'pb.employee.comp' not in self.env:
            self.skipTest('Pay packages are optional')
        from odoo.addons.pb_comp_ben.controllers.portal import PbCompBenPortal

        self.authenticate(self.share.login, PASSWORD)
        for has_package in (False, True):
            with patch.object(PbCompBenPortal, '_comp_enabled', return_value=True), \
                    patch.object(PbCompBenPortal, '_comp_package', return_value=has_package):
                for url in ('/my/home', '/my/more'):
                    doc = self._page(url)
                    self.assertEqual(bool(doc.xpath('//div[contains(@class,"o_portal_index_card")]/a[@href="/my/compensation"]')), has_package)

    def test_language_prefix(self):
        site = self.env.ref('website.default_website')
        lang = (site.language_ids - site.default_lang_id)[:1]
        if not lang:
            code = 'vi_VN' if site.default_lang_id.code != 'vi_VN' else 'en_US'
            lang = self.env['res.lang']._activate_lang(code)
            site.language_ids |= lang
        self.authenticate(self.share.login, PASSWORD)
        path = f'/{lang.url_code}/my/payslips'
        response = self.url_open(path, timeout=60)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(urlsplit(response.url).path, path)
        self._check_active(html.fromstring(response.text), 'pay')
        for prefix in ('vi', 'id_ID', 'en-US'):
            self.assertEqual(pb_me_home.portal_path(f'/{prefix}/my/requests/2'), '/my/requests/2')

    def test_unlinked_user(self):
        self.authenticate(self.unlinked.login, PASSWORD)
        more = self._page('/my/more')
        self.assertEqual([t.get('data-tab') for t in self._tabs(more)], ['home', 'more'])
        self.assertFalse(more.xpath('//a[@href="/my/wall"]'))
        self.assertFalse(more.xpath('//a[@href="/my/pay"]'))

    def test_navigation_words_and_icons(self):
        portal = Path(get_module_path('pb_me_portal'))
        views = etree.parse(str(portal / 'views/portal_templates.xml'))
        chrome = etree.parse(str(Path(get_module_path('pb_me_portal_website')) / 'views/pbme_chrome.xml'))
        names = set(re.findall(r"icon == '([a-z-]+)'", etree.tostring(
            views.xpath('//template[@id="ess_icon"]')[0], encoding='unicode')))
        icons = set(re.findall(r"add\('[a-z]+', .*?, '/my[^']*', '([a-z-]+)'",
                               (portal / 'models/pb_me_home.py').read_text()))
        self.assertIn('home', icons)
        templates = chrome.xpath('//template[@id="pbme_appbar"]') + views.xpath(
            '//template[starts-with(@id,"pbme_more_") or @id="pbme_tile_sections"]')
        allowed = {'%s waiting', 'Main', 'More', 'Search all pages', 'Search, for example: tax',
                   'Me', 'Time', 'Growth', 'People', 'This app', 'Sign-in and security',
                   'My account', 'Sign out', 'Nothing found. Try another word.'}
        for template in templates:
            for word in template.xpath('.//text() | .//@aria-label | .//@placeholder'):
                if word.strip():
                    self.assertIn(word.strip(), allowed)
            icons.update(x.strip("'") for x in template.xpath('.//t[@t-set="icon"]/@t-value')
                         if x.startswith("'"))
        self.assertFalse(icons - names, icons - names)
