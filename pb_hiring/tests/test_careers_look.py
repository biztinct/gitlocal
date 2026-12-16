"""RIZECALL P5. Publication boundaries, safe choices and Open a role coverage."""
import base64
import io
from pathlib import Path
import re

from lxml import etree
from PIL import Image

from odoo.exceptions import AccessError, ValidationError
from odoo.tests import TransactionCase, tagged

from ..learn_manifest import MANIFESTS
from ..models.careers_look import LIMIT, PALETTES, checked, contrast, defaults, ink, present


@tagged('post_install', '-at_install', 'rizecall_p5')
class TestCareersLook(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.co, cls.other = cls.env['res.company'].create([
            {'name': 'DEMO Careers'}, {'name': 'DEMO Other company'}])

        def hiring(group, company):
            login = 'DEMO.%s.%s@example.test' % (group, company.id)
            user = cls.env['res.users'].with_context(no_reset_password=True).create({
                'name': 'DEMO ' + group, 'login': login, 'email': login,
                'company_id': company.id, 'company_ids': [(6, 0, [company.id])],
                'group_ids': [(6, 0, [cls.env.ref('base.group_user').id,
                                      cls.env.ref('pb_hiring.group_hiring_' + group).id])],
            })
            return cls.env['pb.hiring'].with_user(user).with_company(company)

        cls.lead = hiring('manager', cls.co)
        cls.staff = hiring('user', cls.co)
        cls.outside = hiring('manager', cls.other)
        cls.visitor = cls.env['pb.hiring'].with_user(cls.env.ref('base.public_user'))

    def save(self, action, title='', version=None):
        ui = self.lead.careers_editor()
        values = dict(ui['values'], heading={'en': title})
        return self.lead.careers_save(self.co.id, ui['revision'], action, values, version)

    def test_original_draft_and_company_boundary(self):
        self.assertFalse(self.visitor._careers_page(self.co, 'en_US'))
        self.assertFalse(self.lead.careers_editor()['versions'])
        for verb in ('careers_editor', 'careers_save'):
            with self.assertRaises(AccessError):
                args = [] if verb == 'careers_editor' else [self.co.id, [0, 0], 'publish', defaults()]
                getattr(self.staff.with_context(is_admin=True), verb)(*args)
        with self.assertRaises(ValidationError):
            self.lead.careers_save(self.other.id, [0, 0], 'publish', defaults())
        draft = self.save('draft', 'DEMO staff only')
        self.assertFalse(self.visitor._careers_page(self.co, 'en_US'))
        self.assertFalse(self.visitor._careers_page(self.co, 'en_US', preview=True))
        self.assertFalse(self.outside._careers_page(self.co, 'en_US', preview=True))
        self.assertEqual(self.staff._careers_page(self.co, 'en_US', preview=True)['heading'], 'DEMO staff only')
        self.assertEqual(self.outside.careers_editor()['revision'], [0, 0])
        with self.assertRaises(ValidationError):
            self.lead.careers_save(self.co.id, [0, 0], 'publish', draft['values'])
        self.save('publish', 'DEMO first')
        self.save('draft', 'DEMO next')
        self.assertEqual(self.visitor._careers_page(self.co, 'en_US')['heading'], 'DEMO first')
        self.assertFalse(self.visitor._careers_page(self.other, 'en_US'))

    def test_history_restore_and_original(self):
        first = self.save('publish', 'DEMO first')
        second = self.save('publish', 'DEMO second')
        history = second['versions']
        self.assertTrue(all(v['who'] and v['when'] for v in history))
        self.assertEqual(history[1]['id'], first['versions'][0]['id'])
        with self.assertRaises(ValidationError):
            self.outside.careers_save(self.other.id, [0, 0], 'restore', version_id=history[1]['id'])
        self.save('restore', version=history[1]['id'])
        self.assertEqual(self.visitor._careers_page(self.co, 'en_US')['heading'], 'DEMO first')
        self.save('restore', version=history[-1]['id'])
        self.assertFalse(self.visitor._careers_page(self.co, 'en_US'))
        for i in range(11):
            page = self.save('publish', 'DEMO %s' % i)
        self.assertEqual(len(page['versions']), 10)
        with self.assertRaises(ValidationError):
            self.save('restore', version=history[1]['id'])

    def test_invalid_choices(self):
        link = dict(url='https://example.test', label={'en': 'DEMO'})
        bad = [
            dict(main='#fff'), dict(background='#ffffff;background:url(x)'), dict(button=42),
            dict(font='serif'), dict(layout='grid'), dict(corners=[]), dict(css='x'),
            dict(facts=['type', 'type']), dict(facts=['salary']), dict(filters='date'),
            dict(filters=['search', 'admin']), dict(links=[link] * 4), dict(heading={'en': '<script>'}),
            dict(about={'fr': 'DEMO'}), dict(line={'en': 'x' * 251}),
            dict(logo='data:image/svg+xml;base64,PHN2Zy8+'), dict(photo='data:image/png;base64,PHN2Zy8+'),
            dict(banner='data:image/webp;base64,' + 'A' * (4 * ((LIMIT + 2) // 3 + 1))),
        ]
        for url in ('javascript:alert(1)', '//example.test', 'https://a@b', 'http://example.test',
                    'https://', 'https://a.test:foo', 'https://a.test/ bad'):
            bad.append(dict(links=[dict(link, url=url)]))
        for change in bad:
            with self.subTest(key=next(iter(change))), self.assertRaises(ValidationError):
                checked(dict(defaults(), **change))

    def test_images(self):
        for fmt in ('PNG', 'JPEG', 'WEBP'):
            buf = io.BytesIO()
            Image.new('RGB', (1500, 600)).save(buf, fmt)
            data = 'data:image/%s;base64,' % fmt.lower() + base64.b64encode(buf.getvalue()).decode()
            result = checked(dict(defaults(), logo=data))['logo']
            with Image.open(io.BytesIO(base64.b64decode(result.split(',')[1]))) as image:
                self.assertEqual(image.format, 'WEBP')
                self.assertEqual(image.size, (600, 240))
            with self.assertRaises(ValidationError):
                checked(dict(defaults(), logo=data.replace(fmt.lower(), 'gif')))

    def test_contrast_and_languages(self):
        self.assertEqual(len(PALETTES), 6)
        for main, button, background in PALETTES:
            checked(dict(defaults(), main=main, button=button, background=background), publish=True)
            for colour in (main, button, background):
                self.assertGreaterEqual(contrast(ink(colour), colour), 4.5)
        weak = checked(dict(defaults(), main='#aaaaaa', background='#ffffff'))
        with self.assertRaises(ValidationError):
            checked(weak, publish=True)
        words = dict(en='DEMO jobs', vi='DEMO việc làm', id='DEMO pekerjaan')
        values = checked(dict(defaults(), heading=words, line={'en': 'DEMO line', 'id': ''},
                              about=words, links=[dict(url='https://example.test/', label=words)]))
        for locale in ('en_US', 'vi_VN', 'id_ID'):
            page = present(values, locale)
            self.assertEqual(page['heading'], words[locale[:2]])
            self.assertEqual(page['links'][0]['label'], page['about'])
            self.assertEqual(page['about'], page['heading'])
            self.assertEqual(page['line'], 'DEMO line')
            self.assertNotIn('DEMO', page['style'])

    def test_every_open_role_field_has_help(self):
        root = etree.parse(str(Path(__file__).resolve().parents[1] / 'static/src/xml/role_studio.xml'))
        cards = {f['key']: f for f in MANIFESTS['hiring_request']['fields']}
        required = set()
        for control in root.xpath('//label//input | //label//select | //label//textarea | //OrPeople'):
            if control.tag == 'OrPeople':
                key = control.get('field').split("'")[1].rstrip('_')
            elif control.get('type') == 'file':
                key = {'pickJd': 'pb_jd_file', 'pickBrief': 'pb_assignment_file'}[control.get('t-on-change')]
            elif control.getparent().get('class') == 'pbor-try':
                key = 'try'
            elif control.get('id'):
                key = control.get('id').removeprefix('pbor-f-')
            else:
                expr = control.attrib['t-att-id']
                key = re.search(r"'([^']+)'", expr)[1].rstrip('_')
                if expr.startswith('pid('):
                    key = 'iv_' + key
            required.add(key)
        required.update({'headcount', 'pb_signoff_path', 'advert_body', 'stages', 'questions', 'places', 'after', 'comments'})
        widgets = {'typeProps': 'reason', 'kindProps': 'kind', 'reachProps': 'pb_reach',
                   'confidentialProps': 'confidential', 'assignmentProps': 'assignment', 'costProps': 'budget_cost'}
        for widget in root.xpath('//GsSwitchRow | //GsBigNumber | //GsChoiceTiles'):
            prop = widget.attrib['t-props']
            if prop == 'tileProps':
                required.add(widget.getprevious().attrib['data-help'])
            else:
                required.add(widgets[prop])
        required.update(root.xpath('//*[@class="pbgs-lab"]/@data-help'))
        self.assertFalse(required - cards.keys())
        for screen in MANIFESTS.values():
            for card in screen['fields']:
                self.assertTrue(card['target'] and card['focus_help'])
                for lang in ('en', 'vi'):
                    parts = [card[key][lang] for key in ('column', 'plain', 'example')]
                    self.assertTrue(all(parts))
                    self.assertLessEqual(len(' '.join(parts).split()), 45)
