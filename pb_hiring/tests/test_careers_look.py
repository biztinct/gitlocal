"""RIZECALL P5. Publication boundaries, safe choices and Open a role coverage."""
import base64
import io
from datetime import timedelta
import random
import re
from pathlib import Path
from unittest.mock import patch

from lxml import etree
from PIL import Image

from odoo import fields
from odoo.addons.http_routing.tests.common import MockRequest
from odoo.exceptions import AccessError, ValidationError
from odoo.http import Response
from odoo.tests import TransactionCase, tagged

from ..controllers.application import HiringApplications
from ..learn_manifest import MANIFESTS
from ..models.careers_look import (
    CONTRAST_PAIRS, LIMIT, PALETTES, checked, colour_tokens, contrast, defaults, ink, present,
)


@tagged('post_install', '-at_install', 'rizecall_p5')
class TestCareersLook(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.co, cls.other = cls.env['res.company'].create([
            {'name': 'DEMO Careers'}, {'name': 'DEMO Other company'}])

        def hiring(group, company):
            login = 'DEMO.%s.%s@example.test' % (group, company.id)
            groups = cls.env.ref('base.group_user')
            if group != 'employee':
                groups |= cls.env.ref('pb_hiring.group_hiring_' + group)
            user = cls.env['res.users'].with_context(no_reset_password=True).create({
                'name': 'DEMO ' + group, 'login': login, 'email': login,
                'company_id': company.id, 'company_ids': [(6, 0, [company.id])],
                'group_ids': [(6, 0, groups.ids)],
            })
            return cls.env['pb.hiring'].with_user(user).with_company(company)

        cls.lead = hiring('manager', cls.co)
        cls.staff = hiring('user', cls.co)
        cls.employee = hiring('employee', cls.co)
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
        self.assertFalse(self.employee._careers_page(self.co, 'en_US', preview=True))
        self.assertTrue(draft['unpublished'])
        self.assertEqual(draft['preview_url'], '/jobs?careers_preview=1')
        self.assertEqual(self.staff._careers_page(self.co, 'en_US', preview=True)['heading'], 'DEMO staff only')
        self.assertEqual(self.outside.careers_editor()['revision'], [0, 0])
        with self.assertRaises(ValidationError):
            self.lead.careers_save(self.co.id, [0, 0], 'publish', draft['values'])
        self.save('publish', 'DEMO first')
        self.save('draft', 'DEMO next')
        self.assertEqual(self.visitor._careers_page(self.co, 'en_US')['heading'], 'DEMO first')
        self.assertFalse(self.visitor._careers_page(self.other, 'en_US'))
        for reader in (self.visitor, self.employee, self.outside):
            page = reader._careers_page(self.co, 'en_US', preview=True)
            self.assertEqual(page['heading'], 'DEMO first')
            self.assertFalse(page['preview'])
        preview = self.staff._careers_page(self.co, 'en_US', preview=True)
        self.assertEqual(preview['heading'], 'DEMO next')
        self.assertTrue(preview['preview'])

    def test_history_restore_and_original(self):
        first = self.save('publish', 'DEMO first')
        second = self.save('publish', 'DEMO second')
        history = second['versions']
        self.assertTrue(all(v['who'] and v['when'] for v in history))
        self.assertEqual(history[1]['id'], first['versions'][0]['id'])
        with self.assertRaises(ValidationError):
            self.outside.careers_save(self.other.id, [0, 0], 'restore', version_id=history[1]['id'])
        restored = self.save('restore', version=history[1]['id'])
        self.assertEqual(self.visitor._careers_page(self.co, 'en_US')['heading'], 'DEMO first')
        self.assertEqual(restored['versions'][1]['id'], history[0]['id'])
        self.assertNotEqual(restored['versions'][0]['id'], history[1]['id'])
        self.save('restore', version=restored['versions'][1]['id'])
        self.assertEqual(self.visitor._careers_page(self.co, 'en_US')['heading'], 'DEMO second')
        self.save('restore', version=history[-1]['id'])
        self.assertFalse(self.visitor._careers_page(self.co, 'en_US'))
        for i in range(11):
            page = self.save('publish', 'DEMO %s' % i)
        self.assertEqual(len(page['versions']), 11)
        self.assertEqual(page['versions'][-1]['id'], history[-1]['id'])
        self.save('restore', version=history[-1]['id'])
        self.assertFalse(self.visitor._careers_page(self.co, 'en_US'))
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

    def test_save_uploaded_pictures(self):
        for fmt, key in (('PNG', 'logo'), ('JPEG', 'photo'), ('WEBP', 'banner')):
            buf = io.BytesIO()
            Image.new('RGB', (90, 55)).save(buf, fmt)
            ui = self.lead.careers_editor()
            raw = 'data:image/%s;base64,' % fmt.lower() + base64.b64encode(buf.getvalue()).decode()
            if fmt == 'PNG':
                png = raw
            self.lead.careers_save(self.co.id, ui['revision'], 'draft', {**ui['values'], key: raw})
            saved = self.lead.careers_editor()['values'][key]
            self.assertTrue(saved.startswith('data:image/webp;base64,'))
            with Image.open(io.BytesIO(base64.b64decode(saved.split(',')[1]))) as image:
                self.assertEqual(image.size, (90, 55))
        ui = self.lead.careers_editor()
        with patch.object(Image.Image, 'save', side_effect=KeyError('WEBP')), self.assertRaisesRegex(
                ValidationError, 'This picture could not be read'):
            # A different source forces another decode.
            self.lead.careers_save(self.co.id, ui['revision'], 'draft',
                                   dict(ui['values'], banner=png))

    def test_all_public_colour_pairs(self):
        rng = random.Random(51)
        palettes = list(PALETTES)
        while len(palettes) < len(PALETTES) + 50:
            colours = ['#%06x' % rng.randrange(0x1000000) for _ in range(3)]
            if contrast(colours[0], colours[2]) >= 4.5:
                palettes.append(colours)
        for main, button, bg in palettes:
            values = checked(dict(defaults(), main=main, button=button, background=bg), publish=True)
            tokens = colour_tokens(values)
            style = present(values, 'en_US')['style']
            for fg, surface in CONTRAST_PAIRS:
                with self.subTest(bg=bg, fg=fg, surface=surface):
                    self.assertIn('--pc-%s:%s' % (fg, tokens[fg]), style)
                    self.assertGreaterEqual(contrast(tokens[fg], tokens[surface]), 4.5)
        self.assertIn(('#192d06', '#cc9900', '#f6efdf'), PALETTES)
        for button in ('#cc9900', '#f6efdf'):
            brand = dict(defaults(), button=button, background='#f6efdf')
            tokens = colour_tokens(checked(brand, publish=True))
            self.assertLess(contrast(button, tokens['bg']), 4.5)
            self.assertEqual(tokens['on-button'], '#000000')
            with self.assertRaises(ValidationError):
                checked(dict(brand, main=button), publish=True)

    def test_public_templates_use_supported_field_tags(self):
        for path in (Path(__file__).resolve().parents[1] / 'views').glob('*.xml'):
            root = etree.parse(str(path))
            for node in root.xpath('//template//*[@t-field]'):
                self.assertNotIn(node.tag, ('dd', 'dt', 'li', 'tr', 'td'), (path.name, node.sourceline))

    def test_offer_and_role_help(self):
        cards = {f['key']: f['target'] for f in MANIFESTS['hiringrole']['fields']}
        for name in ('requisition_id', 'applicant_id', 'job_title', 'start_date', 'currency_id',
                     'letter_template_id', 'pbds_letter_lang', 'pb_cost_result', 'candidate_email'):
            self.assertIn(name + '_', cards['offer_' + name])
        self.assertTrue({'stats', 'flag', 'department', 'seats'} <= cards.keys())
        views = etree.parse(str(Path(__file__).resolve().parents[1] / 'views/premium_views.xml'))
        offer, = views.xpath('//record[@id="premium_offer"]')
        for name in ('start_date', 'signed_on', 'sent_on', 'decided_on', 'closed_on', 'pb_cost_at', 'pb_sign_checked_at'):
            widget = 'pb_offer_date' if name in ('start_date', 'signed_on') else 'pb_offer_datetime'
            self.assertEqual(offer.xpath('.//xpath[@expr=$expr]/attribute[@name="widget"]/text()',
                                        expr="//field[@name='%s']" % name), [widget])
        targets = {f['key']: f['target'] for f in MANIFESTS['hiringsetup']['fields']}
        self.assertIn('> button', targets['save'])
        self.assertTrue(targets['add'].endswith('.pbhr-rate-select > select'))
        studio = etree.parse(str(Path(__file__).resolve().parents[1] / 'static/src/xml/role_studio.xml'))
        self.assertTrue(studio.xpath('//h3[@data-help-inline and text()="The advert"]'))
        for rows in ('rows', 'hidden', 'nowRows', 'readyRows', 'notReady'):
            self.assertTrue(studio.xpath('//*[@t-foreach=$rows and @data-help-region]', rows=rows))

    def test_jobs_queries_and_old_filter_links(self):
        # Keep the search result identical across runs. Measure both real list
        # controllers up to the point where they hand the rows to the template.
        site = self.env['website'].sudo().create({
            'name': 'DEMO careers', 'company_id': self.co.id, 'domain': 'https://careers.example.test'})
        dept = self.env['hr.department'].create({'name': 'DEMO team', 'company_id': self.co.id})
        vn, other = self.env.ref('base.vn'), self.env.ref('base.id')
        office = self.env['res.partner'].create({'name': 'DEMO office', 'country_id': vn.id})
        jobs = self.env['hr.job'].sudo().create([
            dict(name='DEMO public role %d' % i, company_id=self.co.id, department_id=dept.id,
                 address_id=office.id, website_id=site.id, is_published=True) for i in range(64)])
        self.env['pb.hiring.requisition'].sudo().with_context(tracking_disable=True).create([
            dict(title=j.name, company_id=self.co.id, department_id=dept.id, job_id=j.id,
                 state='open', country_id=vn.id, pb_reach='several',
                 pb_reach_country_ids=[(6, 0, [vn.id, other.id])]) for j in jobs])
        jobs.flush_recordset(['published_date'])
        jobs.write({'published_date': '2026-12-16'})
        self.save('publish', 'DEMO jobs')
        controllers = [HiringApplications()]
        if self.env['ir.module.module'].sudo().search_count([('name', '=', 'rize_website'), ('state', '=', 'installed')]):
            from odoo.addons.rize_website.controllers.careers import RizeCareers
            controllers.append(RizeCareers())

        with MockRequest(self.env, website=site, path='/jobs', url_root=site.domain,
                         context={'lang': 'en_US'}) as request:
            request.httprequest.args = {}
            request.render = lambda view, values: Response(template=view, qcontext=values)

            def run(controller, n, **kw):
                self.env.invalidate_all()
                result = (n, [{'results': jobs[:n]}], None)
                with patch.object(type(site), '_search_with_fuzzy', return_value=result):
                    count = self.env.cr.sql_log_count
                    data = controller.jobs.original_endpoint(controller, **kw).qcontext
                    return self.env.cr.sql_log_count - count, data

            for controller in controllers:
                with self.subTest(controller=type(controller).__name__):
                    with patch.object(controller, '_careers', return_value=False):
                        run(controller, 8)
                        stock, _ = run(controller, 64)
                    run(controller, 8)
                    few, _ = run(controller, 8)
                    many, data = run(controller, 64)
                    self.assertTrue(data['pc'])
                    if 'rows' in data:
                        self.assertEqual(data['legacy'], {})
                        self.assertEqual(len(data['rows']), 20)
                        self.assertEqual(data['rows'][0]['date'], '16 Dec 2026')
                        self.assertEqual(data['pager']['page_count'], 4)
                    else:
                        self.assertEqual(data['rz_total'], 64)
                        self.assertEqual(data['rz_cards'][jobs[0].id]['date_label'], '16 Dec 2026')
                    self.assertLessEqual(many, stock + 10)
                    self.assertLessEqual(many, few)
            invalid = dict(country_id='', office_id=None, department_id='not a number', contract_type_id='１')
            self.assertEqual(run(controllers[0], 8, **invalid)[1]['legacy'], {})
            for key, value in [('country_id', vn.id), ('department_id', dept.id), ('office_id', office.id)]:
                data = run(controllers[0], 8, **{key: str(value)})[1]
                self.assertEqual(data['legacy'], {key: value})
                self.assertTrue(data['rows'])
                self.assertFalse(run(controllers[0], 8, **{key: '99999999'})[1]['rows'])

            # The same numeric links survive custom page sizes on either site.
            today = fields.Date.context_today(site)
            jobs.write({'published_date': today - timedelta(days=8)})
            jobs[0].write({'published_date': today - timedelta(days=7)})
            for size, page, count in [(10, 7, 4), (0, 1, 64)]:
                ui = self.lead.careers_editor()
                self.lead.careers_save(self.co.id, ui['revision'], 'publish',
                                       dict(ui['values'], per_page=size, mark_new=True))
                for controller in controllers:
                    data = run(controller, 64, department_id=str(dept.id), page=page)[1]
                    self.assertEqual(data['legacy'], {'department_id': dept.id})
                    self.assertEqual(len(data['rows'] if 'rows' in data else data['jobs']), count)
                    if not size:
                        cards = data['rows'] if 'rows' in data else list(data['rz_cards'].values())
                        self.assertEqual(sum(r['is_new'] for r in cards), 1)

    def test_rize_filters_and_preview_links(self):
        index = self.env.ref('rize_website.rz_jobs_index', raise_if_not_found=False)
        if not index:
            self.skipTest('This website uses the plain jobs list')
        tree = etree.fromstring(index.arch_db.encode())
        toggle, = tree.xpath('//input[@id="rz-cx-filters"]')
        self.assertEqual(toggle.get('type'), 'checkbox')
        self.assertNotIn('hidden', toggle.attrib)
        self.assertNotEqual(toggle.get('tabindex'), '-1')
        self.assertEqual(toggle.getnext().get('for'), toggle.get('id'))
        detail = etree.fromstring(self.env.ref('rize_website.rz_job_detail').arch_db.encode())
        for name in ('rz-back', 'rz-cx-mini', 'rz-cx-more__all'):
            link, = detail.xpath('//a[@class=$name]', name=name)
            url = link.get('t-attf-href')
            self.assertIn("?careers_preview=1' if pc and pc['preview'] else ''", url)
            self.assertNotIn('#find?', url)

    def test_careers_source_label(self):
        channels = self.env['pb.hiring.channel'].sudo()
        channels._ensure_for(self.co)
        channel = channels.search([('company_id', '=', self.co.id), ('key', '=', 'careers')], limit=1)
        self.assertTrue(channel)
        for lang, expected in [('en_US', 'Careers page'), ('vi_VN', 'Trang tuyển dụng'),
                               ('id_ID', 'Halaman karier')]:
            reader = self.lead.with_context(lang=lang)
            self.assertEqual(reader._source_label('Careers page'), expected)
            self.assertEqual(reader._source_label('DEMO source'), 'DEMO source')
            self.assertEqual(channel.with_context(lang=lang)._payload()['source'], expected)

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
