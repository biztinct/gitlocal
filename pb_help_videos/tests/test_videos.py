import json
import re
import secrets
from contextlib import nullcontext
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
from urllib.parse import urlsplit

from lxml import html
from werkzeug.routing import Map, Rule

from odoo.tests import HttpCase, tagged
from odoo.tests.common import BaseCase
from odoo.tools import config

from .. import videos


KEY = 'leave.ask-for-days-off'
MEDIA = '/my/help-videos/media/'
DATA = b'0123456789'


class TestCatalogue(BaseCase):
    def test_screen_notes_in_browser_translations(self):
        from odoo.tools.translate import code_translations

        for lang, text in [('vi_VN', 'Các màn hình trong video này dùng tiếng Indonesia.'),
                           ('id_ID', 'Tampilan di video ini menggunakan bahasa Indonesia.')]:
            bundle = code_translations.get_web_translations('pb_help_videos', lang)
            messages = {m['id']: m['string'] for m in bundle['messages']}
            self.assertEqual(messages['Across areas'], 'Nhiều mục' if lang == 'vi_VN' else 'Lintas bagian')
            self.assertEqual(messages['The screens in this video are in Indonesian.'], text)

    def test_catalogue(self):
        rows = json.loads((Path(videos.__file__).parent / 'data/catalog.json').read_text('utf-8'))
        self.assertTrue(rows)
        self.assertEqual(len(rows), len(videos.catalogue()))
        self.assertEqual([row['order'] for row in rows], sorted({row['order'] for row in rows}))
        for row in rows:
            with self.subTest(key=row['key']):
                self.assertIn(row['role'], ('employee', 'office'))
                employee = row['role'] == 'employee'
                fields = {'pages'} if employee else {'screen', 'access', 'learn'}
                self.assertEqual(set(row), {'key', 'order', 'group', 'role', 'shape', 'langs'} | fields)
                self.assertIs(type(row['order']), int)
                self.assertGreater(row['order'], 0)
                self.assertRegex(row['key'], r'^[a-z0-9-]+(?:\.[a-z0-9-]+)+$')
                self.assertEqual(row['shape'], 'tall' if employee else 'wide')
                self.assertTrue(row['group'].strip())
                if employee:
                    self.assertTrue(row['pages'])
                else:
                    self.assertTrue(row['screen']['tag'])
                    self.assertTrue(row['access']['menu'])
                    if row['screen']['tag'] != 'pb_hiring_hub':
                        self.assertFalse(row['langs']['id']['voices'])
                    elif row['langs']['en']['seconds']:
                        self.assertEqual(row['langs']['id']['voices'], ['en', 'vi', 'id'])
                for path in row.get('pages', ()):
                    self.assertRegex(path, r'^/my(?:/[a-z0-9_-]+)*$')
                self.assertEqual(set(row['langs']), {'en', 'vi', 'id'})
                for text in row['langs'].values():
                    self.assertTrue(text['title'].strip())
                    if text['seconds'] is None:
                        self.assertFalse(employee)
                        self.assertGreater(row['order'], 24)
                        self.assertEqual((text['voices'], text['captions']), ([], []))
                    else:
                        self.assertIs(type(text['seconds']), int)
                        self.assertGreater(text['seconds'], 0)
                    self.assertIsInstance(text['phrases'], list)
                    self.assertTrue(text['phrases'] and all(p.strip() for p in text['phrases']))
                    for kind in ('voices', 'captions'):
                        choices = text[kind]
                        self.assertIsInstance(choices, list)
                        self.assertEqual(len(choices), len(set(choices)))
                        self.assertTrue(set(choices).issubset(row['langs']))

    def test_learn_mapping(self):
        expected = {
            'office.run-a-pay-run': ['runpayroll', 'payruns'],
            'office.close-the-time': ['wfclose'],
            'office.approve-overtime': ['wftime', 'wftoday'],
            'office.fix-a-clock-time': ['wftime'],
            'office.plan-shifts': [],
            'office.send-payslips': ['afterrun'],
            'office.change-pay': ['payreview'],
            'office.record-a-leaver': ['exits'],
            'office.load-pay-data': ['import'],
            'office.check-a-payslip': ['payslips'],
            'office.compare-with-last-month': ['afterrun'],
            'office.send-run-for-approval': ['payruns', 'approvals'],
            'office.download-the-bank-file': ['afterrun'],
            'office.check-final-pay': ['fullfinal'],
            'office.hold-someones-pay': ['payslips'],
            'office.back-pay-and-part-months': ['adjust'],
            'office.pay-a-bonus': ['afterrun'],
            'office.give-a-loan': [],
            'office.see-who-is-late-today': ['wftoday'],
            'office.check-hours-and-download': ['wftime'],
            'office.approve-several-requests': ['approvals'],
            'office.copy-last-weeks-shifts': [],
            'office.ask-overtime-for-someone': ['wftime'],
            'office.make-a-shift-pattern': [],
            'office.reopen-a-locked-week': ['wfclose'],
            'office.upload-a-punch-file': ['wftime'],
            'office.time-clock-stopped': ['wftime'],
            'office.match-a-clock-number': ['wftime'],
            'office.open-a-role': ['hiring'],
            'office.add-a-candidate': ['hiringrole'],
            'office.move-a-candidate-on': ['hiringrole'],
            'office.arrange-an-interview': ['hiringrole'],
            'office.chase-interview-feedback': ['hiringrole'],
            'office.send-an-offer': ['hiringrole'],
            'office.turn-a-candidate-down': ['hiringrole'],
            'office.publish-a-role': ['hiring'],
            'office.confirm-someone-joined': ['hiringrole'],
            'office.ask-for-a-hiring-request': ['hiring'],
            'office.apply-leave-for-someone': ['wftime'],
            'office.check-a-leave-balance': ['wftime'],
            'office.cancel-approved-leave': ['wftime'],
            "office.give-someone-access": ["access"],
            "office.hand-over-access-while-away": ["access"],
            "office.change-a-sign-in": ["access"],
            "office.change-who-approves-something": ["matrix"],
            "office.update-company-details-and-logo": [],
            "office.set-up-shifts-and-working-weeks": [],
            "office.set-up-a-pay-scheme": ["formula"],
            "office.update-an-insurance-rate": ["statutory"],
            "office.change-a-letters-wording": ["docstudio"],
            "office.set-up-the-bank-file": [],
            'office.approve-from-the-inbox': ['approvals'],
            'office.approve-several-from-the-inbox': ['approvals'],
            'office.prepare-a-government-report': ['govreports'],
            'office.download-the-payroll-report': ['afterrun'],
            'office.build-your-own-report': ['reportbuilder'],
            'office.ask-payai-for-a-report': [],
            'office.answer-an-hr-question': [],
            'office.send-an-announcement': [],
            'office.check-an-expense-claim': ['approvals'],
            'office.see-who-changed-something': ['compliancemore'],
            'office.see-who-is-off': ['wftime'],
            'office.add-leave-days': ['wftime'],
            'office.refuse-a-leave-request': ['approvals'],
            'office.download-leave-records': ['wftime'],
            'office.add-public-holidays': [],
            'office.change-who-approves-leave': [],
            'office.add-a-kind-of-leave': [],
            'office.set-leave-rules-for-a-group': [],
            'office.find-someone': ['employees'],
            'office.renew-or-end-a-contract': ['contractends'],
            'office.decide-a-probation': ['probation'],
            'office.promote-or-move-someone': [],
            'office.change-a-manager': ['orgchart'],
            'office.update-people-from-a-file': ['records'],
            'office.ask-a-new-starter-for-details': ['joiners'],
            'office.prepare-for-a-joiner': ['joiners'],
            'office.see-who-reports-to-whom': ['orgchart'],
            'office.keep-a-document-on-file': ['employees'],
            'office.approve-leave': ['wftime'],
            'office.add-an-employee': ['employees'],
        }
        self.assertEqual({key: row['learn'] for key, row in videos.catalogue().items()
                          if row['role'] == 'office'}, expected)

    def test_first_guides_and_group_order(self):
        guides = videos.catalogue()
        groups = list(dict.fromkeys(row['group'] for row in guides.values() if row['role'] == 'employee'))
        self.assertEqual(groups, ['Start here', 'Leave', 'Pay', 'Time', 'Get an answer'])
        for page, first in {
            '/my/work/leave': KEY, '/my/home': 'start.sign-in-and-home',
            '/my/wall': 'start.sign-in-and-home', '/my': 'start.sign-in-and-home',
            '/vi/my/wall/': 'start.sign-in-and-home', '/id_ID/my/': 'start.sign-in-and-home',
            '/my/more': 'start.sign-in-and-home', '/my/work/timesheet': 'time.read-your-timesheet',
            '/my/payslips': 'pay.open-your-payslip',
        }.items():
            with self.subTest(page=page):
                self.assertEqual(next(k for k, row in guides.items() if videos.matches(row, page)), first)

    def test_matching(self):
        row = videos.catalogue()[KEY]
        for path in ('/my/work/leave', '/vi/my/work/leave/', '/id_ID/my/work/leave'):
            self.assertTrue(videos.matches(row, path))
        for path in ('/my/work', '/my/work/leave/new', '/my/work/leave-calendar'):
            self.assertFalse(videos.matches(row, path))
        self.assertTrue(videos.matches({'pages': ['/my/home']}, '/my'))

    def test_index_refresh(self):
        with TemporaryDirectory() as folder, patch.object(videos, 'monotonic', return_value=1) as clock:
            root = Path(folder)
            index = videos._index(root)
            self.assertFalse(index.read(root))
            (root / KEY).mkdir()
            (root / KEY / 'en.mp4').write_bytes(DATA)
            clock.return_value = 60
            self.assertFalse(index.read(root))
            clock.return_value = 61
            self.assertEqual(index.read(root), {
                (KEY, 'en'): {'mp4': {'en': root / KEY / 'en.mp4'}, 'vtt': {}},
            })

    def test_screen_and_voice_fallback(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            directory = root / KEY
            directory.mkdir()
            for name in ('en.en.mp4', 'vi.en.mp4', 'vi.vi.mp4', 'vi.id.mp4', 'vi.en.vtt', 'vi.id.vtt'):
                (directory / name).write_bytes(DATA)
            for ext in ('mp4', 'vtt'):
                self.assertEqual(videos.media_file(root, KEY, 'vi', ext, 'id'), directory / f'vi.id.{ext}')
            self.assertEqual(videos.media_file(root, KEY, 'vi', 'mp4'), directory / 'vi.vi.mp4')
            (directory / 'vi.id.mp4').unlink()
            self.assertEqual(videos.media_file(root, KEY, 'vi', 'mp4', 'id'), directory / 'vi.vi.mp4')
            (directory / 'vi.vi.mp4').unlink()
            self.assertEqual(videos.media_file(root, KEY, 'vi', 'mp4', 'id'), directory / 'vi.en.mp4')
            self.assertIsNone(videos.media_file(root, KEY, 'vi', 'vtt', 'vi', exact=True))
            self.assertEqual(videos.media_file(root, KEY, 'vi', 'vtt', 'id'), directory / 'vi.id.vtt')
            for language in ('fr', '', '..', '../en', 'id.en', 'en%2Fvi'):
                self.assertIsNone(videos.media_file(root, KEY, 'vi', 'mp4', language))
            (directory / 'vi.id.mp4').symlink_to(directory / 'en.en.mp4')
            self.assertIsNone(videos.media_file(root, KEY, 'vi', 'mp4', 'id', exact=True))

    @patch.object(videos, 'is_employee', return_value=True)
    def test_choices_are_for_the_current_screen(self, employee):
        with TemporaryDirectory() as folder, patch.object(videos, 'media_root', return_value=Path(folder)):
            directory = Path(folder) / KEY
            directory.mkdir()
            for name in ('en.en.mp4', 'en.en.vtt', 'vi.id.mp4', 'vi.en.mp4', 'vi.vi.vtt', 'vi.vtt'):
                (directory / name).write_bytes(DATA)
            row, = videos._available_videos(SimpleNamespace(lang='vi_VN'), '/my/work/leave')
            self.assertEqual(row['lang'], 'vi')
            self.assertEqual(row['voices'], ['en', 'id'])
            self.assertEqual(row['captions'], ['vi'])
            self.assertEqual(row['seconds'], videos.catalogue()[KEY]['langs']['vi']['seconds'])
            row, = videos._available_videos(SimpleNamespace(lang='id_ID'), '/my/work/leave')
            self.assertEqual((row['page_lang'], row['lang']), ('id', 'en'))
            self.assertEqual(row['voices'], ['en'])

    def test_private_files(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            (root / KEY).mkdir()
            original = root / KEY / 'en.mp4'
            original.write_bytes(DATA)
            self.assertEqual(videos.media_file(root, KEY, 'vi', 'mp4'), original)
            (root / KEY / 'vi.mp4').write_bytes(b'vi')
            self.assertEqual(videos.media_file(root, KEY, 'vi', 'mp4'), original)
            (root / KEY / 'vi.vtt').write_bytes(b'WEBVTT\n\n')
            for ext in ('mp4', 'vtt'):
                self.assertEqual(videos.media_file(root, KEY, 'vi', ext), root / KEY / f'vi.{ext}')
            for key, lang, ext in [('..', 'en', 'mp4'), ('unknown', 'en', 'mp4'),
                                   (KEY + '%2f..', 'en', 'mp4'), (KEY, 'fr', 'mp4'),
                                   (KEY, '../en', 'mp4'), (KEY, 'en', 'txt')]:
                self.assertIsNone(videos.media_file(root, key, lang, ext))
            (root / KEY / 'en.vtt').symlink_to(original)
            self.assertIsNone(videos.media_file(root, KEY, 'en', 'vtt'))

    @patch.object(videos, 'is_employee', return_value=True)
    def test_page_language_and_missing_recordings(self, employee):
        env = SimpleNamespace(lang='vi_VN')
        def leave():
            return videos._available_videos(env, '/my/work/leave')

        with TemporaryDirectory() as folder, patch.object(videos, 'media_root', return_value=Path(folder)):
            path = Path(folder) / KEY
            path.mkdir()
            (path / 'vi.mp4').write_bytes(DATA)
            self.assertFalse(leave())
            (path / 'en.mp4').write_bytes(DATA)
            videos._index(path.parent).expires = 0
            self.assertEqual(leave()[0]['lang'], 'en')
            self.assertFalse(leave()[0]['captions'])
            (path / 'en.vtt').write_bytes(b'WEBVTT\n\n')
            (path / 'vi.vtt').write_bytes(b'WEBVTT\n\n')
            (path / 'id.vtt').write_bytes(b'WEBVTT\n\n')
            videos._index(path.parent).expires = 0
            for code, language, audio in [('en_US', 'en', 'en'), ('vi_VN', 'vi', 'vi'),
                                          ('id_ID', 'id', 'en'), ('fr_FR', 'en', 'en')]:
                env.lang = code
                row, = leave()
                translations = videos.catalogue()[KEY]['langs']
                self.assertEqual(row['title'], translations[language]['title'])
                self.assertEqual(row['lang'], audio)
                self.assertTrue(row['captions'])
                self.assertEqual(row['seconds'], translations[audio]['seconds'])
            employee.return_value = False
            self.assertFalse(leave())

    def test_library_requires_a_registered_page(self):
        class Env(dict):
            lang = 'en_US'

        routes = Map([Rule('/my/payslips'), Rule('/my/ask-hr/new', methods=['GET']),
                      Rule('/my/work/leave', methods=['POST']), Rule('/<path:other>')])
        env = Env({'ir.http': SimpleNamespace(routing_map=lambda: routes)})
        with TemporaryDirectory() as folder, patch.object(videos, 'is_employee', return_value=True), \
                patch.object(videos, 'media_root', return_value=Path(folder)):
            for key in (KEY, 'pay.open-your-payslip', 'answers.ask-hr', 'time.fix-a-clock-time'):
                (Path(folder) / key).mkdir()
                (Path(folder) / key / 'en.mp4').write_bytes(DATA)
            rows = videos._available_videos(env, None)
            self.assertEqual([row['src'] for row in rows],
                             [MEDIA + 'pay.open-your-payslip/en', MEDIA + 'answers.ask-hr/en'])

    def test_optional_help_fails_closed(self):
        cr = SimpleNamespace(savepoint=lambda flush: nullcontext())
        model = SimpleNamespace(env=SimpleNamespace(cr=cr))
        with patch.object(videos, '_available_videos', side_effect=ValueError('Invalid catalogue')):
            for path in (None, '/my/home'):
                with self.assertLogs(videos.__name__, level='WARNING'):
                    self.assertEqual(videos.HelpVideos._videos(model, path), [])


@tagged('post_install', '-at_install')
class TestHelpRoutes(HttpCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.addClassCleanup(config.__setitem__, 'dbfilter', config['dbfilter'])
        config['dbfilter'] = '^%s$' % re.escape(cls.env.cr.dbname)
        cls.password = secrets.token_urlsafe()
        cls.portal = cls._account('portal')
        cls.internal = cls._account('internal', group='base.group_user')
        cls.visitor = cls._account('visitor', linked=False)

    @classmethod
    def _account(cls, name, group='base.group_portal', linked=True):
        user = cls.env['res.users'].with_context(no_reset_password=True).create({
            'login': 'test_employee_guides_' + name, 'name': 'Test guides ' + name,
            'group_ids': [(6, 0, [cls.env.ref(group).id])],
            'password': cls.password,
        })
        if linked:
            cls.env['hr.employee'].create({'name': user.name, 'user_id': user.id,
                                           'company_id': cls.env.company.id})
        return user

    def setUp(self):
        super().setUp()
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.env['ir.config_parameter'].sudo().set_param('pb_help_videos.media_dir', folder.name)
        self.authenticate(self.portal.login, self.password)

    def _put(self, key=KEY, lang='en'):
        folder = self.root / key
        folder.mkdir(exist_ok=True)
        (folder / f'{lang}.mp4').write_bytes(DATA)
        (folder / f'{lang}.vtt').write_text('WEBVTT\n\n', encoding='utf-8')

    def _page(self, path):
        response = self.url_open(path, timeout=60)
        self.assertEqual(response.status_code, 200, path)
        self.assertEqual(urlsplit(response.url).path, path)
        return html.fromstring(response.text)

    def _check_button(self, path, key, lang='en'):
        doc = self._page(path)
        button, = doc.xpath('//div[contains(@class,"pbhv-hint")]/button')
        self.assertEqual(button.get('data-src'), f'{MEDIA}{key}/{lang}')
        self.assertEqual(button.get('data-lang'), lang)
        self.assertEqual(button.get('data-voices'), lang)
        self.assertEqual(button.get('data-captions'), lang)
        self.assertEqual(button.get('data-page-lang'), lang)
        title = videos.catalogue()[key]['langs'][lang]['title']
        self.assertIn(title, button.text_content())
        self.assertEqual(button.xpath('.//span[@class="visually-hidden"]/text()'), [title])

    def test_wall_help(self):
        if 'pb.wall.post' not in self.env:
            self.skipTest('Wall is optional on this database')
        self._put('start.sign-in-and-home')
        self._put('start.put-on-your-phone')
        self._check_button('/my/wall', 'start.sign-in-and-home')
        wall = self._page('/my/wall')
        self.assertTrue(wall.xpath('//header[contains(@class,"o_pbme_topbar")]/following-sibling::*[1]'
                                   '[contains(@class,"pbhv-hint")]/a[@href="/my/help-videos"]'))
        self.assertEqual(len(wall.xpath('//dialog//div[@class="pbhv-directory"]//button[@data-key]')), 2)

    def test_list_without_a_matching_guide(self):
        self._put('start.sign-in-and-home')
        security = self._page('/my/security')
        strip, = security.xpath('//div[contains(@class,"pbhv-hint")]')
        self.assertFalse(strip.xpath('./button'))
        self.assertTrue(strip.xpath('./a[@href="/my/help-videos"]'))
        self.assertEqual(strip.xpath('.//dialog//button/@data-key'), ['start.sign-in-and-home'])
        self.assertTrue(strip.xpath('.//dialog//input[@type="search"]'))

    def test_portal_leave_button(self):
        if 'pb.ess.workforce' not in self.env:
            self.skipTest('Leave is optional on this database')
        self._put(KEY)
        self._put('leave.add-a-document')
        self._check_button('/my/work/leave', KEY)

    def test_vietnamese_page(self):
        site = self.env.ref('website.default_website')
        lang = self.env['res.lang']._activate_lang('vi_VN')
        site.language_ids |= lang
        if site.default_lang_id == lang:
            english = self.env['res.lang']._activate_lang('en_US')
            site.language_ids |= english
            site.default_lang_id = english
        key = 'pay.open-your-payslip'
        self._put(key)
        self._put(key, 'vi')
        self._check_button('/vi/my/payslips', key, 'vi')

    def test_internal_employee(self):
        key = 'start.sign-in-and-home'
        self._put(key)
        self._put('start.put-on-your-phone')
        self.authenticate(self.internal.login, self.password)
        self._check_button('/my/home', key)
        self.assertTrue(self._page('/my/help-videos').xpath('//button[@data-src]'))
        self.assertEqual(self.url_open(f'{MEDIA}{key}/en.mp4').content, DATA)

    def test_unlinked_visitor(self):
        key = 'start.sign-in-and-home'
        self._put(key)
        self.authenticate(self.visitor.login, self.password)
        more = self._page('/my/more')
        self.assertFalse(more.xpath('//div[contains(@class,"pbhv-hint")]'))
        self.assertFalse(more.xpath('//a[contains(@href,"/my/help-videos")]'))
        self.assertEqual(self.url_open('/my/help-videos').status_code, 404)
        self.assertEqual(self.url_open(f'{MEDIA}{key}/en.mp4').status_code, 404)

    def test_offer_as_portal_and_without_menu(self):
        key = 'office.run-a-pay-run'
        screen = videos.catalogue()[key]['screen']
        self._put(key, 'en.en')
        self._put('start.sign-in-and-home')
        model = self.env['pb.help.videos']
        question = 'How do I run payroll?'
        self.assertFalse(model.with_user(self.portal).offer(question, screen))
        self.assertFalse(model.with_user(self.visitor).offer('How do I sign in?'))
        def portal_offer(text):
            return self.make_jsonrpc_request('/web/dataset/call_kw/pb.help.videos/offer', {
                'model': 'pb.help.videos', 'method': 'offer', 'args': [text, screen], 'kwargs': {},
            })

        self.assertEqual(portal_offer(question), [])
        offered = portal_offer('How do I sign in?')
        self.assertEqual([r['key'] for r in offered], ['start.sign-in-and-home'])
        self.assertNotIn('learn', offered[0])
        self.internal.group_ids |= self.env.ref('om_hr_payroll.group_hr_payroll_manager')
        with patch.object(videos, '_office_visibility', return_value={'items': {}, 'sections': {}}):
            self.assertFalse(model.with_user(self.internal).offer(question, screen))
            self.assertFalse(model.with_user(self.internal).office_guides())

    def test_office_is_private(self):
        key = 'office.run-a-pay-run'
        (self.root / key).mkdir()
        (self.root / key / 'en.id.mp4').write_bytes(DATA)
        path = f'/help-videos/media/{key}/en.id.mp4'
        self.assertFalse(self.env['pb.help.videos'].with_user(self.portal).office_guides())
        self.assertEqual(self.url_open(path).status_code, 404)
        self.assertEqual(self.url_open(f'{MEDIA}{key}/en.id.mp4').status_code, 404)
        self._put()
        self.assertEqual(self.url_open(f'/help-videos/media/{KEY}/en.mp4').status_code, 404)
        self.assertNotIn(key, self.url_open('/my/help-videos').text)
        self.authenticate(None, None)
        self.assertTrue(self.url_open(path, allow_redirects=False).is_redirect)

    def test_office_range(self):
        key = 'office.run-a-pay-run'
        self.internal.group_ids |= self.env.ref('om_hr_payroll.group_hr_payroll_manager')
        (self.root / key).mkdir()
        (self.root / key / 'en.id.mp4').write_bytes(DATA)
        self.authenticate(self.internal.login, self.password)
        model = self.env['pb.help.videos'].with_user(self.internal)
        menu = self.env.ref('pb_payhub.item_pay_run')
        visibility = model.env['pb.sidebar.item'].visibility_for(model.env.user)
        if (visibility['items'].get(menu.id) != 'on' or
                visibility['sections'].get(menu.section_id.id) != 'on'):
            self.skipTest('This database has restricted the Payroll menu')
        self.assertEqual([v['key'] for v in model.office_guides()], [key])
        self.assertEqual(model.office_guides()[0]['learn'], ['runpayroll', 'payruns'])
        self.assertEqual([v['key'] for v in model.offer('How do I run payroll?')], [key])
        path = f'/help-videos/media/{key}/en.id.mp4'
        reply = self.url_open(path, headers={'Range': 'bytes=2-5'})
        self.assertEqual((reply.status_code, reply.content), (206, DATA[2:6]))
        self.assertIn('private', reply.headers['Cache-Control'])
        self.assertEqual(self.url_open(f'{MEDIA}{key}/en.id.mp4').status_code, 404)

    def test_media(self):
        self._put()
        for lang in ('en', 'vi', 'id'):
            url = f'{MEDIA}{KEY}/{lang}'
            response = self.url_open(url + '.mp4', headers={'Range': 'bytes=2-5'})
            self.assertEqual(response.status_code, 206)
            self.assertEqual(response.content, DATA[2:6])
            self.assertEqual(response.headers['Content-Range'], 'bytes 2-5/10')
            self.assertIn('private', response.headers['Cache-Control'])
            captions = self.url_open(url + '.vtt')
            self.assertEqual(captions.content, b'WEBVTT\n\n')
            self.assertIn('text/vtt', captions.headers['Content-Type'])
        self.authenticate(None, None)
        response = self.url_open(f'{MEDIA}{KEY}/en.mp4', allow_redirects=False)
        self.assertTrue(response.is_redirect)
        self.assertIn('/web/login', response.headers['Location'])

    def test_missing_local_captions(self):
        self._put()
        (self.root / KEY / 'vi.mp4').write_bytes(b'Vietnamese recording')
        self.assertEqual(self.url_open(f'{MEDIA}{KEY}/vi.mp4').content, DATA)
        self.assertEqual(self.url_open(f'{MEDIA}{KEY}/vi.vtt?exact=1').status_code, 404)

    def test_media_languages_and_aliases(self):
        folder = self.root / KEY
        folder.mkdir()
        for screen in ('en', 'vi', 'id'):
            for language in ('en', 'vi', 'id'):
                for ext in ('mp4', 'vtt'):
                    name = f'{screen}.{language}.{ext}'
                    (folder / name).write_bytes(name.encode())
                    result = self.url_open(f'{MEDIA}{KEY}/{name}')
                    self.assertEqual(result.status_code, 200)
                    self.assertEqual(result.content, name.encode())
                    self.assertIn('private', result.headers['Cache-Control'])
                    if language == screen:
                        alias = self.url_open(f'{MEDIA}{KEY}/{screen}.{ext}')
                        self.assertEqual(alias.content, result.content)
        url = f'{MEDIA}{KEY}/vi.id.mp4'
        result = self.url_open(url, headers={'Range': 'bytes=0-4'})
        self.assertEqual((result.status_code, result.content), (206, b'vi.id'))
        (folder / 'vi.id.mp4').unlink()
        self.assertEqual(self.url_open(url).content, b'vi.vi.mp4')
        (folder / 'vi.vi.mp4').unlink()
        self.assertEqual(self.url_open(url).content, b'vi.en.mp4')
        self.assertEqual(self.url_open(f'{MEDIA}{KEY}/vi.id.vtt?exact=1').content, b'vi.id.vtt')

    def test_bad_media_languages(self):
        self._put()
        for name in ('fr.en.mp4', 'en.fr.vtt', 'en.xx.mp4', 'en.en.vi.mp4',
                     'en..vtt', 'en.vi.txt', 'en.%2Fvi.mp4'):
            with self.subTest(name=name):
                result = self.url_open(f'{MEDIA}{KEY}/{name}', allow_redirects=False)
                self.assertNotIn(result.status_code, (200, 206))
                self.assertNotIn(DATA, result.content)

    def test_refused(self):
        self._put()
        for suffix in ('missing/en.mp4', f'{KEY}/en.txt', f'{KEY}/fr.mp4', '../en.mp4',
                       f'{KEY}%2Fextra/en.mp4', f'{KEY}/..%2Fen.mp4', f'{KEY}%2Fen.mp4'):
            with self.subTest(path=suffix):
                response = self.url_open(MEDIA + suffix, allow_redirects=False)
                # Some cores answer a dot-segment URL with their own error page (500) before any
                # route runs; what matters is that the file is never served.
                self.assertNotIn(response.status_code, (200, 206))
                self.assertNotIn(DATA, response.content)

    def test_empty(self):
        self.assertFalse(self.env['pb.help.videos']._videos())
        self.assertEqual(self.url_open('/my/help-videos').status_code, 404)
        self.assertEqual(self.url_open(f'{MEDIA}{KEY}/en.mp4').status_code, 404)
        more = self.url_open('/my/more')
        self.assertEqual(more.status_code, 200)
        self.assertNotIn('pbhv-hint', more.text)
        self.assertNotIn('href="/my/help-videos"', more.text)

    def test_more_and_library(self):
        self._put('answers.ask-hr')
        self._put('answers.read-policies')
        self._put(KEY, 'vi')
        more = html.fromstring(self.url_open('/my/more').content)
        self.assertTrue(more.xpath('//section[contains(@class,"pbme-app-links")]//a[@href="/my/help-videos"]'))
        self.assertEqual(len(more.xpath('//dialog//section[@class="pbhv-related"]//button[@data-src]')), 2)
        # Leave has only a Vietnamese file, so it is absent from both directories.
        self.assertEqual(more.xpath('//dialog//div[@class="pbhv-directory"]//button/@data-key'),
                         ['answers.ask-hr', 'answers.read-policies'])
        library = html.fromstring(self.url_open('/my/help-videos').content)
        self.assertEqual(library.xpath('//div[@class="pbhv-directory"]//button/@data-key'),
                         more.xpath('//dialog//div[@class="pbhv-directory"]//button/@data-key'))
        self.assertEqual(len(library.xpath('//dialog')), 1)
        self.assertEqual(len(library.xpath('//div[@class="pbhv-directory"]')), 1)
        self.assertTrue(library.xpath('//video[@controls and @playsinline]/track[@default]'))
        self.assertEqual(library.xpath('//dialog//label/select[@class="pbhv-voice"]/option/@value'),
                         ['en', 'vi', 'id'])
        self.assertEqual(library.xpath('//dialog//label/select[@class="pbhv-captions"]/option/@value'),
                         ['off', 'en', 'vi', 'id'])
        self.assertTrue(library.xpath('//a[@data-tab="more" and @aria-current="page"]'))
