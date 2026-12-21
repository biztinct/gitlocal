"""P6B. Exercise the actual navigation payloads and the public list as each audience."""
import json
import re
import secrets
from pathlib import Path

from lxml import etree, html

from odoo.exceptions import AccessError
from odoo.tests import HttpCase, TransactionCase, tagged

from ..learn_manifest import MANIFESTS
from ..models import careers_look as look
from .test_requests_p3 import P3Case


@tagged('post_install', '-at_install', 'rizecall_p6')
class TestCareersDoors(P3Case):
    def test_editor_contract(self):
        writer = self._facade(self.lead)
        data = writer.careers_editor()
        self.assertEqual(data['company_id'], self.co.id)
        self.assertEqual(data['sections'], look.SECTIONS)
        self.assertEqual(data['fixed'], ('roles', 'footer'))
        self.assertEqual((data['first'], data['last']), ('notice', 'footer'))
        self.assertEqual(set(data['stylable']), set(look.SECTIONS) - {'notice', 'banner', 'footer'})
        self.assertEqual(data['limits']['items'], look.ITEM_LIMITS)
        self.assertEqual(data['limits']['fields'], look.ITEM_FIELDS)
        self.assertEqual(data['limits']['blocks'], look.BLOCK_FIELDS)
        self.assertEqual(data['limits']['texts'], look.TEXT_LIMITS)
        self.assertEqual(data['options']['styles'], look.STYLE_OPTIONS)
        self.assertEqual(data['options']['languages'], ('en', 'vi', 'id'))
        self.assertEqual(set(data['sort_labels']), set(data['options']['sort']))
        for field, choices in look.OPTIONS.items():
            self.assertIn(data['values'][field], choices)
            self.assertEqual(data['options'][field], choices)
        values = json.loads(json.dumps(data['values']))
        values['order'] = ['notice', 'roles', 'footer']
        values['blocks']['notice']['text'] = {'en': 'DEMO news', 'vi': 'DEMO tin', 'id': 'DEMO berita'}
        values['styles']['roles'] = dict(data['style_defaults'], bg='own', colour='#123456')
        writer.careers_save(self.co.id, data['revision'], 'draft', values)
        reopened = writer.careers_editor()['values']
        self.assertEqual(reopened, look.checked(values))

    def test_board_step_and_publishing(self):
        role = self._role(title='DEMO Careers editor', state='setup', recruiter_id=self.recruiter.id)
        self.env['pb.hiring.channel']._ensure_for(self.co)
        for person, allowed in ((self.lead, True), (self.recruiter, False), (self.stranger, False)):
            with self.subTest(person=person.id):
                hiring = self._facade(person)
                studio = hiring.env['pb.hiring.role.studio']
                self.assertEqual(hiring.get_board()['can_write'], allowed)
                if not allowed:
                    with self.assertRaises(AccessError):
                        hiring.careers_editor()
                if person == self.stranger:
                    with self.assertRaises(AccessError):
                        studio.load(role.id)
                    with self.assertRaises(AccessError):
                        hiring.get_publish_panel(role.id)
                    continue
                places = studio.load(role.id)['places']
                panel = hiring.get_publish_panel(role.id)
                for payload in (places, panel):
                    self.assertEqual(payload['company_id'], self.co.id)
                    self.assertEqual(payload['can_setup'], allowed)
                    self.assertIn('careers', [row['kind'] for row in payload['rows']])


@tagged('post_install', '-at_install', 'rizecall_p6')
class TestCareersEditBar(HttpCase):
    def test_list_bar_only_for_company_writers(self):
        site = self.env['website'].search([], order='id', limit=1)
        company = site.company_id
        other = self.env['res.company'].create({'name': 'DEMO Other website'})
        password = secrets.token_urlsafe(18)

        def account(name, groups, co=company):
            return self.env['res.users'].with_context(no_reset_password=True).create({
                'name': 'DEMO ' + name, 'login': 'demo.editor.%s@example.test' % name,
                'password': password, 'company_id': co.id, 'company_ids': [(6, 0, co.ids)],
                'group_ids': [(6, 0, [self.env.ref(group).id for group in groups])],
            })

        staff = ['base.group_user']
        managers = staff + ['pb_hiring.group_hiring_manager']
        writer = account('writer', managers)
        denied = [None, account('portal', ['base.group_portal']), account('staff', staff),
                  account('reader', staff + ['pb_hiring.group_hiring_user']), account('outside', managers, other)]
        hiring = self.env['pb.hiring'].with_user(writer).with_company(company)
        for published in (False, True):
            if published:
                data = hiring.careers_editor()
                hiring.careers_save(company.id, data['revision'], 'publish', look.defaults())
            for person in [*denied, writer]:
                with self.subTest(person=person and person.id, published=published):
                    if person:
                        self.authenticate(person.login, password)
                    else:
                        self.authenticate(None, None)
                    response = self.url_open('/jobs')
                    self.assertEqual(response.status_code, 200)
                    links = html.fromstring(response.content).xpath('//*[@class="pc-edit-bar"]/a')
                    if person == writer:
                        self.assertEqual(len(links), 1)
                        self.assertEqual(links[0].get('href'), '/bizapp/action-%s?careers_company=%s' % (
                            self.env.ref('pb_hiring.action_pb_hiring_careers').id, company.id))
                        self.assertIn('no-store', response.headers.get('Cache-Control', ''))
                    else:
                        self.assertNotIn('pc-edit-bar', response.text)
                        self.assertNotIn('data-career="public"', response.text)


@tagged('post_install', '-at_install', 'rizecall_p6')
class TestCareersEditorStatic(TransactionCase):
    def test_sections_and_safe_preview(self):
        root = Path(__file__).resolve().parents[1] / 'static/src'
        js = (root / 'js/careers_editor.js').read_text()
        xml = etree.parse(str(root / 'xml/careers_editor.xml'))
        forms = re.findall(r'^        (\w+): \[_t\("([^"]+)"\), _t\("([^"]+)"\),\s*(\[[^\]]+\])', js, re.M)
        self.assertEqual([row[0] for row in forms], list(look.SECTIONS))
        cards = {f['key'] for f in MANIFESTS['hiringsetup']['fields']}
        self.assertTrue(xml.xpath('//*[@t-name="pb_hiring.CareersContent"]//*[@t-foreach="forms[part][2]"]'))
        for key, name, explanation, fields in forms:
            self.assertTrue(name and explanation and json.loads(fields), key)
            self.assertIn('careers_' + key, cards)
            if key in look.defaults()['blocks']:
                self.assertEqual(set(json.loads(fields)), set(look.defaults()['blocks'][key]))
        self.assertFalse(set(xml.xpath('//@t-as')) & {'lt', 'gt', 'and', 'or'})
        self.assertNotIn('markup(', js)
        self.assertIn('this.icons.has(name)', js)
        self.assertEqual(xml.xpath('//iframe/@sandbox'), ['allow-same-origin'])
        self.assertNotIn('allow-scripts', js)
        self.assertTrue(xml.xpath('//*[@data-row or @t-att-data-row]//button[@t-att-aria-label]'))

    def test_link_flags_and_return_paths(self):
        root = Path(__file__).resolve().parents[1] / 'static/src'
        for template, source, flag in [('role_studio', 'studio', 'pl.can_setup'),
                                       ('hiring_p7', 'publish', 'state.p7.can_setup'),
                                       ('hiring_board', 'home', 'state.canWrite')]:
            tree = etree.parse(str(root / 'xml' / (template + '.xml')))
            links = tree.xpath('//button[@data-career=$source]', source=source)
            self.assertTrue(links)
            for link in links:
                self.assertIn(flag, ' '.join(link.xpath('ancestor-or-self::*/@t-if')))
        studio = (root / 'js/role_studio.js').read_text().split('async designPage()', 1)[1]
        self.assertLess(studio.index('await this.leaveStep("places")'), studio.index('tag: "pb_hiring_careers"'))
        js = (root / 'js/careers_editor.js').read_text()
        self.assertIn('pb_role_step: "places"', js)
        self.assertIn('pb_publish: true', js)
