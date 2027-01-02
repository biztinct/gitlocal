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
        self.assertEqual(data['limits']['blocks']['stats']['title'], 80)
        self.assertEqual(data['limits']['alt'], 120)
        tenant_frame = self.env.ref('rize_website.rz_jobs_index', raise_if_not_found=False)
        self.assertIs(data['menu_available'], not tenant_frame)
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
    def test_sample_for_second_company(self):
        site = self.env['website'].search([], order='id', limit=1)
        other = self.env['res.company'].create({'name': 'DEMO Primary company'})
        password = secrets.token_urlsafe(18)
        writer = self.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'DEMO Two companies', 'login': 'demo.editor.two@example.test',
            'password': password, 'company_id': other.id,
            'company_ids': [(6, 0, [other.id, site.company_id.id])],
            'group_ids': [(6, 0, [self.env.ref('base.group_user').id,
                                  self.env.ref('pb_hiring.group_hiring_manager').id])],
        })
        self.authenticate(writer.login, password)
        self.assertNotEqual(writer.company_id, site.company_id)
        sample = self.make_jsonrpc_request('/hiring/careers/sample', {
            'context': {'allowed_company_ids': [site.company_id.id]},
            'company_id': site.company_id.id, 'language': 'en',
            'values': dict(look.defaults(), heading={'en': 'DEMO Secondary company careers'}),
        })
        self.assertIn('DEMO Secondary company careers', html.fromstring(sample).text_content())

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
    STYLES = tuple(Path(__file__).resolve().parents[1] / 'static/src/scss' / name
                   for name in ('careers_editor.scss', 'careers_page.scss'))
    # The tenant theme is optional on shared-only installations.
    THEME = Path(__file__).resolve().parents[2] / 'rize_website/static/src/scss/careers.scss'
    if THEME.is_file():
        STYLES += (THEME,)

    def test_careers_scss_compiles(self):
        try:
            import sass
        except ImportError:
            self.skipTest('Python sass is unavailable')
        for path in self.STYLES:
            with self.subTest(file=path.name):
                self.assertTrue(sass.compile(filename=str(path)).strip())

    def test_no_bare_mixed_unit_min_max(self):
        def unsafe(source):
            # Ignore quoted CSS (including interpolation) and both comment forms.
            source = re.sub(r"""/\*.*?\*/|//[^\n]*|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'""",
                            '', source, flags=re.S)
            for match in re.finditer(r'\b(?:min|max)\s*\(', source, re.I):
                depth = 1
                for i in range(match.end(), len(source)):
                    depth += (source[i] == '(') - (source[i] == ')')
                    if not depth:
                        call = source[match.start():i + 1]
                        if len(set(re.findall(r'[\d.]([a-zA-Z]+|%)', call))) > 1:
                            yield call
                        break

        self.assertEqual(len(list(unsafe('max(340px, calc(100vh - 210px)); min(20%, 4rem)'))), 2)
        self.assertFalse(list(unsafe('#{"max(340px, calc(100vh - 210px))"}; min(1px, 2px)')))
        for path in self.STYLES:
            with self.subTest(file=path.name):
                self.assertFalse(list(unsafe(path.read_text())))

    def test_editor_feedback_and_controls(self):
        root = Path(__file__).resolve().parents[1] / 'static/src'
        xml = etree.parse(str(root / 'xml/careers_editor.xml'))
        self.assertTrue(xml.xpath('//*[@aria-live="polite" and @t-esc="state.announcement"]'))
        addresses = xml.xpath('//input[contains(@t-on-input, "this.address(")]')
        self.assertEqual(len(addresses), 3)
        for field in addresses:
            self.assertIn('true', field.attrib['t-att-aria-invalid'])
        self.assertTrue(xml.xpath('//*[@t-if="data.stylable.includes(part)"]/button[.="Content"]'))
        self.assertTrue(xml.xpath('//*[contains(@t-if, "data.menu_available")]'))
        self.assertTrue(xml.xpath('//*[@t-if="row_first" and .="Live"]/following-sibling::button'
                                  '[@t-else and .="Use this version"]'))

    def test_choice_buttons_and_safe_dialog_focus(self):
        root = Path(__file__).resolve().parents[1] / 'static/src'
        xml = etree.parse(str(root / 'xml/careers_editor.xml'))
        self.assertFalse(xml.xpath('//select'))
        for template in ('CareersSetting', 'CareersSectionStyle', 'CareersEditor'):
            groups = xml.xpath('//*[@t-name=$template]//*[@role="group"]',
                               template='pb_hiring.' + template)
            self.assertTrue(groups)
            for group in groups:
                self.assertTrue(group.xpath('@aria-label | @t-att-aria-label'))
                self.assertTrue(group.xpath('button[@t-att-aria-pressed and @t-on-click]'))
        self.assertTrue(xml.xpath('//Dialog//*[@t-set-slot="footer"]/button[1]'
                                  '[@t-ref="safe" and @t-on-click="_cancel" and contains(@class,"btn-primary")]'))
        self.assertTrue(xml.xpath('//*[@t-ref="addButton" and @t-att-aria-expanded]'))
        self.assertTrue(xml.xpath('//section[@t-on-keydown]//button[@t-ref="closeChooser"]'))
        self.assertTrue(xml.xpath('//header[@data-learn-sticky-header]//*[@role="alert"]'))

    def test_editor_phone_header_and_preview_feedback(self):
        root = Path(__file__).resolve().parents[1] / 'static/src'
        xml = etree.parse(str(root / 'xml/careers_editor.xml'))
        # The default dialog header replaces Close with a back arrow on phones.
        header, = xml.xpath('//Dialog/*[@t-set-slot="header"]')
        self.assertEqual(header[0].get('t-esc'), 'props.title')
        self.assertEqual(header.xpath('button[@aria-label="Close"]/@t-on-click'), ['_cancel'])
        self.assertTrue(xml.xpath('//*[@role="status"]/*[@t-if="state.updating"]'))
        self.assertTrue(xml.xpath('//button[@t-ref="addButton" and contains(@class,"pbce-add")]'))
        for field in xml.xpath('//textarea | //input[@type="text" or @type="url" or @type="color"]'):
            self.assertIn('pbce-input', field.get('class', '').split())

    def test_only_the_editor_prompts_for_a_missing_announcement(self):
        root = Path(__file__).resolve().parents[1]
        xml = etree.parse(str(root / 'views/careers_templates.xml'))
        notice = xml.xpath('//section[@id="notice"]')[0]
        self.assertIn("pc.get('sample')", notice.get('t-if'))
        self.assertTrue(notice.xpath('div[@class="pc-inner"]/h2[@t-else and @class="pc-sample-notice"]'))
        for heading in xml.xpath('//h2[@t-esc]'):
            if heading.get('t-esc') == "block['title']":
                self.assertEqual(heading.get('t-if'), heading.get('t-esc'))

    def test_sections_and_safe_preview(self):
        root = Path(__file__).resolve().parents[1] / 'static/src'
        js = (root / 'js/careers_editor.js').read_text()
        xml = etree.parse(str(root / 'xml/careers_editor.xml'))
        forms = re.findall(r'^        (\w+): \[_t\("([^"]+)"\), _t\("([^"]+)"\),\s*(\[[^\]]+\])', js, re.M)
        self.assertEqual([row[0] for row in forms], list(look.SECTIONS))
        setup = {f['key'] for f in MANIFESTS['hiringsetup']['fields']}
        cards = {f['key'] for f in MANIFESTS['hiringcareers']['fields']}
        self.assertIn('careers', setup)
        self.assertTrue(cards.isdisjoint(setup))
        self.assertEqual(MANIFESTS['hiringcareers']['path']['xmlid'], 'pb_hiring.action_pb_hiring_careers')
        self.assertNotIn('careers_public', cards)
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
        self.assertTrue(xml.xpath('//iframe/following-sibling::button[@t-att-data-hit]'))
        self.assertIn('context: this.callOptions.context', js.split('rpc("/hiring/careers/sample"', 1)[1].split('});', 1)[0])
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
        self.assertIn('this.action.restore(previous.jsId)', js)
