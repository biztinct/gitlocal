"""RIZECALL P6A. Closed snapshots, both public lists and role-free CVs."""
import base64
from copy import deepcopy
from datetime import date, timedelta
import io
from pathlib import Path
import secrets
from unittest.mock import patch

from lxml import etree, html
from PIL import Image

from odoo import fields
from odoo.exceptions import ValidationError
from odoo.tests import HttpCase, TransactionCase, tagged

from ..controllers.application import HiringApplications
from ..models import careers_look as look


LIMIT_MESSAGE = 'We could not take your CV just now. Please try again later.'


def picture(colour='#432189'):
    buf = io.BytesIO()
    Image.new('RGB', (1600, 800), colour).save(buf, 'PNG')
    return 'data:image/png;base64,' + base64.b64encode(buf.getvalue()).decode()


def full_page():
    values = look.defaults()
    values.update(order=list(look.SECTIONS), menu=True, bands=True, mark_new=True,
                  heading={'en': 'DEMO Careers'}, about={'en': 'DEMO About'},
                  roles_title={'en': 'DEMO Open roles'}, banner_button={'en': 'DEMO See roles'})
    for key, block in values['blocks'].items():
        for field in look.BLOCK_FIELDS.get(key, {}):
            block[field] = {'en': 'DEMO %s %s' % (key, field)}
        if key in look.ITEM_FIELDS:
            block['items'] = [{k: '42' if k == 'number' else {'en': 'DEMO ' + k, 'vi': 'DEMO vi', 'id': 'DEMO id'}
                               for k in look.ITEM_FIELDS[key]}]
    values['blocks']['gallery']['photos'] = [dict(image=picture(), alt={'en': 'DEMO Team', 'vi': 'DEMO Nhóm'})]
    values['blocks']['video']['url'] = 'https://www.youtube.com/watch?v=Abc_123-456&feature=share'
    values['social']['linkedin'] = 'https://www.linkedin.com/company/demo/'
    return values


@tagged('post_install', '-at_install', 'rizecall_p6')
class TestSectionValues(TransactionCase):
    def test_public_band_structure(self):
        root = Path(__file__).resolve().parents[1]
        xml = etree.parse(str(root / 'views/careers_templates.xml'))
        for key in look.SECTIONS:
            with self.subTest(section=key):
                band, = xml.xpath('//template[@id=$template]/section[@data-pc-section=$key]',
                                  template='careers_' + key, key=key)
                self.assertEqual(len(band), 1)
                self.assertEqual(band[0].get('class'), 'pc-inner')
                self.assertEqual(len(band.xpath('.//*[@class="pc-inner"]')), 1)
        self.assertFalse(xml.xpath('//template[@id="careers_list"]//*[@class="pc-inner"]'))
        self.assertFalse(xml.xpath('//img[not(@alt or @t-att-alt)]'))
        self.assertEqual(xml.xpath('//section[@id="gallery"]//img/@t-att-alt'), ["photo['alt']"])
        self.assertEqual(xml.xpath('//section[@id="banner" or @id="about"]//img[not(@class="pc-logo")]/@alt'),
                         ['', ''])
        details, = xml.xpath('//section[@id="faq"]//details')
        self.assertEqual([child.tag for child in details], ['summary', 'p'])
        self.assertEqual(details[0].get('t-esc'), "item['q']")
        self.assertEqual(details[1].get('t-esc'), "item['a']")
        social, = xml.xpath('//div[@class="pc-social"]/a')
        self.assertEqual(social.get('t-att-aria-label'), 'network[0]')
        svg, = social.xpath('svg[@aria-hidden="true"]')
        self.assertEqual({node.get('t-if') or node.get('t-elif') for node in svg},
                         {"network[0] == '%s'" % name for name in look.SOCIAL.values()})
        self.assertFalse(svg.xpath('.//image | .//use | .//script'))

    def test_old_and_default(self):
        values = look.defaults()
        old = {k: values[k] for k in look.OLD_KEYS}
        self.assertEqual(look.upgrade(old), values)
        self.assertEqual(values['sort'], 'usual')
        self.assertEqual(look.present(old, 'en_US'), look.present(values, 'en_US'))
        self.assertEqual(values['order'], ['banner', 'roles', 'about', 'footer'])
        self.assertFalse(any(values[k] for k in ('bands', 'menu', 'mark_new')))
        self.assertEqual(look.upgrade(look.upgrade(old)), values)
        self.assertEqual(look.editor_choices()['fixed'], ('roles', 'footer'))
        old['heading'] = dict(en='', vi='DEMO cũ', id='')
        restored = look.checked(look.upgrade(old), old, publish=True)
        self.assertEqual(look.present(restored, 'vi_VN')['heading'], 'DEMO cũ')
        with self.assertRaises(ValidationError):
            look.checked(dict(restored, heading={'vi': 'DEMO changed'}), restored)
        with self.assertRaises(ValidationError):
            look.checked(old)  # only trusted, stored data gets the upgrade

    def test_closed_choices(self):
        invalid = [dict(order=order) for order in (
            [], ['footer'], ['roles'], ['roles', 'roles', 'footer'], ['footer', 'roles'],
            ['roles', 'notice', 'footer'], ['unknown', 'roles', 'footer'], 'roles')]
        invalid += [{k: 'unknown'} for k in look.OPTIONS]
        invalid += [{k: 1} for k in ('menu', 'bands', 'mark_new')]
        invalid += [dict(per_page=False), dict(per_page=10.0), dict(per_page=30), dict(styles=[]),
                    dict(social={}), dict(social=dict(look.defaults()['social'], other='')),
                    dict(blocks={}), dict(blocks=dict(look.defaults()['blocks'], other={}))]
        for key in ('notice', 'banner', 'footer', 'other'):
            invalid.append(dict(styles={key: look.STYLE}))
        for style in [{}, dict(look.STYLE, extra=''), *[dict(look.STYLE, **{k: 'bad'}) for k in look.STYLE]]:
            invalid.append(dict(styles={'roles': style}))
        for key, length in look.TEXT_LIMITS.items():
            for words in ({'en': 'x' * (length + 1)}, {'vi': 'DEMO'}, {'en': '<i>'}, {'other': ''}):
                invalid.append({key: words})
        for change in invalid:
            with self.subTest(change=change), self.assertRaises(ValidationError):
                look.checked(dict(look.defaults(), **change))

    def test_upgrade_numbers_and_photo_descriptions(self):
        page = full_page()
        stored = look.checked(page, publish=True)
        old = deepcopy(stored)
        del old['blocks']['stats']['title']
        image = stored['blocks']['gallery']['photos'][0]['image']
        old['blocks']['gallery']['photos'] = [image]
        upgraded = look.upgrade(old)
        self.assertEqual(look.upgrade(upgraded), upgraded)
        self.assertNotIn('title', old['blocks']['stats'])
        self.assertEqual(old['blocks']['gallery']['photos'], [image])
        self.assertEqual(upgraded['blocks']['stats']['title'], {})
        self.assertEqual(upgraded['blocks']['gallery']['photos'], [dict(image=image, alt={})])
        with patch.object(look, '_image', side_effect=AssertionError('re-encoded')):
            restored = look.checked(upgraded, old, publish=True)
        for values in (old, restored):
            rendered = look.present(values, 'vi_VN')['blocks']
            self.assertEqual(rendered['stats']['title'], '')
            self.assertEqual(rendered['gallery']['photos'][0]['alt'], '')
        self.assertEqual(look.present(stored, 'vi_VN')['blocks']['gallery']['photos'][0]['alt'], 'DEMO Nhóm')
        self.assertEqual(look.present(stored, 'id_ID')['blocks']['gallery']['photos'][0]['alt'], 'DEMO Team')
        with self.assertRaises(ValidationError):
            look.checked(old)
        page['blocks']['stats']['title'] = {'en': 'x' * 80}
        page['blocks']['gallery']['photos'][0]['alt'] = {'en': 'x' * 120}
        look.checked(page, publish=True)
        for bad in [image, {'image': image}, {'image': image, 'alt': {'en': 'x' * 121}},
                    {'image': image, 'alt': {'en': '<img>'}}, {'image': image, 'alt': {'fr': 'DEMO'}},
                    {'image': image, 'alt': {}, 'extra': 1}]:
            page['blocks']['gallery']['photos'] = [bad]
            with self.assertRaises(ValidationError):
                look.checked(page, stored)

    def test_section_titles_optional_on_new_and_saved_pages(self):
        page = full_page()
        titled = [key for key, fields_ in look.BLOCK_FIELDS.items() if 'title' in fields_]
        for key in titled:
            page['blocks'][key]['title'] = {}
        page.update(about_title={}, heading={}, roles_title={})
        saved = look.checked(page, publish=True)
        old = deepcopy(saved)
        for key in titled:
            del old['blocks'][key]['title']
        del old['heading'], old['about_title'], old['roles_title']
        self.assertEqual(look.checked(look.upgrade(old), old, publish=True), saved)
        with self.assertRaises(ValidationError):
            look.checked(old)  # incoming values must still have the complete shape
        for key in titled:
            self.assertEqual(look.present(saved, 'en')['blocks'][key]['title'], '')
        for key, field in [('notice', 'text'), ('pool', 'button')]:
            incomplete = deepcopy(saved)
            incomplete['blocks'][key][field] = {}
            with self.assertRaises(ValidationError):
                look.checked(incomplete, saved, publish=True)

    def test_hidden_translations_survive_until_section_is_shown(self):
        page = full_page()
        page['order'] = ['roles', 'footer']
        page.update(heading={'vi': 'DEMO'}, about={'id': 'DEMO'})
        page['blocks']['faq']['items'] = [dict(q={'vi': 'DEMO'}, a={})]
        page['blocks']['gallery']['photos'][0]['alt'] = {'id': 'DEMO'}
        page['blocks']['steps']['title'] = {'vi': 'DEMO'}
        for publish in (False, True):
            stored = look.checked(page, publish=publish)
            self.assertEqual(stored['blocks']['faq']['items'][0]['q']['vi'], 'DEMO')
            for part in ('banner', 'about', 'faq', 'gallery', 'steps'):
                with self.subTest(section=part, publish=publish), self.assertRaises(ValidationError):
                    look.checked(dict(stored, order=[part, 'roles', 'footer']), stored, publish=publish)
        page['blocks']['steps']['title'] = {'vi': '<script>'}
        with self.assertRaises(ValidationError):
            look.checked(page)

    def test_blank_rows_drop_only_after_shape_and_text_checks(self):
        page = full_page()
        page['links'] = [dict(url='', label={'en': '  '})]
        for key, fields_ in look.ITEM_FIELDS.items():
            page['blocks'][key]['items'].append({k: '  ' if k == 'number' else {'en': ' '} for k in fields_})
        for publish in (False, True):
            saved = look.checked(page, publish=publish)
            self.assertFalse(saved['links'])
            for key in look.ITEM_FIELDS:
                self.assertEqual(len(saved['blocks'][key]['items']), 1)
        row = page['blocks']['faq']['items'][-1]
        row['q'] = {'en': 'DEMO Question'}
        self.assertEqual(len(look.checked(page)['blocks']['faq']['items']), 2)
        with self.assertRaises(ValidationError):
            look.checked(page, publish=True)
        row['q'] = {'vi': 'DEMO'}
        with self.assertRaises(ValidationError):
            look.checked(page)

    def test_block_limits_and_hidden_content(self):
        page = full_page()
        for key, block in page['blocks'].items():
            def reject(changes):
                value = deepcopy(page)
                value['blocks'][key].update(changes)
                with self.subTest(section=key, fields=list(changes)), self.assertRaises(ValidationError):
                    look.checked(value)
            reject({'html': ''})
            for field, limit in look.BLOCK_FIELDS.get(key, {}).items():
                reject({field: {'en': 'x' * (limit + 1)}})
            if key in look.ITEM_LIMITS:
                field = 'photos' if key == 'gallery' else 'items'
                reject({field: block[field] * (look.ITEM_LIMITS[key] + 1)})
            if key in look.ITEM_FIELDS:
                item = block['items'][0]
                reject({'items': [dict(item, other='')]})
                reject({'items': [{}]})
                for name, limit in look.ITEM_FIELDS[key].items():
                    bad = 'x' * (limit + 1)
                    reject({'items': [{**item, name: bad if name == 'number' else {'en': bad}}]})
            if key == 'gallery':
                reject({'look': 'wide'})
                reject({'photos': [dict(image='data:image/svg+xml;base64,PHN2Zy8+', alt={})]})
        page['order'] = ['roles', 'footer']
        stored = look.checked(page, publish=True)
        self.assertTrue(stored['blocks']['benefits']['items'])
        self.assertNotIn('benefits', look.present(stored, 'en')['section_css'])
        for key in ('notice', 'stats', 'gallery', 'video', 'faq'):
            with self.subTest(key=key), self.assertRaises(ValidationError):
                look.checked(dict(look.defaults(), order=[key, 'roles', 'footer']), publish=True)

    def test_only_service_links_and_identifiers(self):
        page = look.defaults()
        for key in look.SOCIAL:
            for prefix in ('', 'news.'):
                page['social'][key] = 'https://%s%s.com/demo' % (prefix, key)
                look.checked(page)
            for bad in ('http://%s.com', 'https://%s.com.evil.test', 'https://not%s.com',
                        'https://%s.com@evil.test', 'https://evil.test\\@%s.com', 'https://%s.com:5000'):
                with self.subTest(key=key, url=bad), self.assertRaises(ValidationError):
                    look.checked(dict(page, social={**page['social'], key: bad % key}))
        for bad in ('https://youtube.com.evil.test/watch?v=Abc_123-456', 'https://youtu.be/short',
                    'https://youtu.be/Abc_123-456/other', 'https://vimeo.com/not-a-number',
                    'http://vimeo.com/12345', 'javascript:alert(1)', 'https://vimeo.com/123/other'):
            page['blocks']['video']['url'] = bad
            with self.subTest(url=bad), self.assertRaises(ValidationError):
                look.checked(page)
        for url, expected in [('https://player.vimeo.com/video/12345?x=1', 'https://vimeo.com/12345'),
                              ('https://youtube.com/embed/Abc_123-456', 'https://youtu.be/Abc_123-456')]:
            page['blocks']['video']['url'] = url
            self.assertEqual(look.checked(page)['blocks']['video']['url'], expected)

    def test_images_reused_with_one_combined_limit(self):
        page = full_page()
        page['photo'] = picture()
        stored = look.checked(page)
        data = stored['blocks']['gallery']['photos'][0]['image'].split(',')[1]
        with Image.open(io.BytesIO(base64.b64decode(data))) as image:
            self.assertEqual(image.size, (1280, 640))
            self.assertEqual(image.format, 'WEBP')
        with patch.object(look, '_image', side_effect=AssertionError('re-encoded')):
            self.assertEqual(look.checked(stored, stored), stored)
        with patch.object(look, 'TOTAL_BYTES', len(base64.b64decode(data)) + 1), self.assertRaises(ValidationError):
            look.checked(stored, stored)

    def test_gallery_reuses_only_saved_photos_in_any_position(self):
        page = full_page()
        page['blocks']['gallery']['photos'].append(dict(image=picture('#123456'), alt={}))
        stored = look.checked(page)
        first, second = stored['blocks']['gallery']['photos']
        self.assertNotEqual(first, second)
        edited = deepcopy(stored)
        with patch.object(look, '_image', side_effect=AssertionError('re-encoded')):
            for photos in ([second, first], [second]):
                edited['blocks']['gallery']['photos'] = photos
                self.assertEqual(look.checked(edited, stored), edited)
        edited['blocks']['gallery']['photos'] = [second, dict(first, image=first['image'] + '!')]
        with self.assertRaises(ValidationError):
            look.checked(edited, stored)

    def test_section_colours_and_languages(self):
        for main, button, background in look.PALETTES:
            page = dict(look.defaults(), main=main, button=button, background=background)
            for bg in look.STYLE_OPTIONS['bg']:
                page['styles']['roles'] = dict(look.STYLE, bg=bg, colour='#777777')
                saved = look.checked(page, publish=True)
                palette = look.section_tokens(saved, 'roles')
                css = look.present(saved, 'en')['section_css']['roles']
                for fg, surface in look.CONTRAST_PAIRS:
                    self.assertGreaterEqual(look.contrast(palette[fg], palette[surface]), 4.5)
                    self.assertIn('--pc-%s:%s' % (fg, palette[fg]), css)
                if bg != 'page':
                    self.assertGreaterEqual(look.contrast(palette['button'], palette['bg']), 3)
                    self.assertEqual(palette['ink'], look.ink(palette['bg']))
        page = look.checked(full_page(), publish=True)
        for lang, expected in [('en_US', 'DEMO q'), ('vi_VN', 'DEMO vi'), ('id_ID', 'DEMO id')]:
            pc = look.present(page, lang)
            self.assertEqual(pc['blocks']['faq']['items'][0]['q'], expected)
            self.assertEqual(pc['blocks']['faq']['title'], 'DEMO faq title')
            self.assertNotIn('DEMO', str(pc['section_css']))

    def test_sort(self):
        rows = [dict(team='B', place='C', posted=date(2026, 1, 2)),
                dict(team='A', place='B', posted=None), dict(team='C', place='A', posted=date(2026, 1, 1))]
        for key, order in [('usual', 'BAC'), ('team', 'ABC'), ('place', 'CAB'), ('newest', 'BCA')]:
            HiringApplications._sort_rows(dict(look.defaults(), sort=key), rows)
            self.assertEqual(''.join(r['team'] for r in rows), order)


@tagged('post_install', '-at_install', 'rizecall_p6')
class TestCareersSections(HttpCase):
    def setUp(self):
        super().setUp()
        self.site = self.env['website'].search([], order='id', limit=1)
        self.company = self.site.company_id
        self.other = self.env['res.company'].create({'name': 'DEMO Other careers company'})
        self.password = secrets.token_urlsafe(18)
        self.lead = self.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'DEMO Careers lead', 'login': 'demo.careers.p6@example.test', 'password': self.password,
            'company_id': self.company.id, 'company_ids': [(6, 0, self.company.ids)],
            'group_ids': [(6, 0, [self.env.ref('base.group_user').id,
                                   self.env.ref('pb_hiring.group_hiring_manager').id])]})
        self.hiring = self.env['pb.hiring'].with_user(self.lead).with_company(self.company)
        self.email = 'demo.careers.pool@example.test'
        self.env['pb.hiring.form']._ensure_templates(self.company)
        self.opener.cookies.set('frontend_lang', 'en_US')

    def save(self, page, action='publish'):
        ui = self.hiring.careers_editor()
        return self.hiring.careers_save(self.company.id, ui['revision'], action, page)

    def get_page(self, path='/jobs'):
        response = self.url_open(path)
        self.assertEqual(response.status_code, 200)
        return html.fromstring(response.content)

    def open_pool(self):
        tree = self.get_page()
        return {k: tree.xpath('//*[@id="pool"]//input[@name=$key]/@value', key=k)[0]
                for k in ('csrf_token', 'pool_token')}

    def send(self, tokens, blob=b'%PDF-1.4\nDEMO', path='/hiring/pool', **changes):
        data = dict(tokens, name='DEMO Visitor', email=self.email, consent='1', message='DEMO Message')
        data.update(changes)
        return self.url_open(path, data=data, files={'cv': ('demo.pdf', blob, 'application/pdf')})

    def applicants(self):
        return self.env['hr.applicant'].with_context(active_test=False).search([('email_from', '=', self.email)])

    def test_usual_order_and_unpublished_markup(self):
        names = ['DEMO P6Order Z', 'DEMO P6Other B', 'DEMO P6Order A']
        jobs = self.env['hr.job'].sudo().create([
            dict(name=name, company_id=self.company.id, website_id=self.site.id,
                 is_published=True, sequence=i - 100) for i, name in enumerate(names)])
        jobs.flush_recordset(['published_date'])
        for day, job in enumerate(jobs, 1):
            job.write({'published_date': date(2020, 1, day)})

        def titles(tree):
            return [node.text_content().strip() for node in tree.xpath('//h2 | //h3')
                    if node.text_content().strip() in names]

        paths = ['/jobs', '/jobs?search=P6Order']
        before = [self.get_page(path) for path in paths]
        self.assertCountEqual(titles(before[0]), names)
        self.assertCountEqual(titles(before[1]), names[::2])
        branded = before[0].xpath('//section[contains(@class, "rz-cx-hero")]')
        for tree in before:
            self.assertFalse(tree.xpath('//*[@data-pc-section or @data-careers or @data-pc-player'
                                        ' or @id="banner" or @id="footer-links" or @class="rz-detached"]'))
            self.assertFalse([c for node in tree.xpath('//*[@class]') for c in node.classes
                              if c.startswith('pc-') or c == 'rz-detached'])
            if branded:
                self.assertFalse(tree.xpath('//section[contains(@class, "rz-cx-hero")]['
                                            '@id or @data-look or @data-align or @data-height or @data-head or @data-detached]'))
                self.assertEqual(tree.xpath('//*[@id="roles"]/@class'), ['rz-cx-board'])

        ui = self.hiring.careers_editor()
        self.assertEqual(ui['values']['sort'], 'usual')
        self.assertEqual(ui['sort_labels']['usual'], 'Usual order')
        self.save(ui['values'])
        for path, previous in zip(paths, before):
            current = self.get_page(path)
            self.assertEqual(titles(current), titles(previous))
            self.assertFalse(current.xpath('//*[@data-pc-section="footer" or @id="footer-links"]'))
            if branded:
                for tree in (previous, current):
                    self.assertTrue(tree.xpath('//a[@class="is-on" and normalize-space()="Best match"]'))

    def test_new_badges_on_public_lists(self):
        names = ['DEMO P6Badge %s' % key for key in ('Today', 'Seven', 'Eight', 'Future', 'Created')]
        jobs = self.env['hr.job'].sudo().create([
            dict(name=name, company_id=self.company.id, website_id=self.site.id, is_published=True)
            for name in names])
        jobs.flush_recordset(['published_date'])
        today = jobs[0].create_date.date()
        for job, age in zip(jobs, (0, 7, 8, -1, None)):
            job.write({'published_date': today - timedelta(days=age) if age is not None else False})

        def badges():
            with patch.object(fields.Date, 'context_today', return_value=today):
                tree = self.get_page('/jobs?search=P6Badge')
            cards = tree.xpath('//a[@class="pc-job" or @class="rz-cx-job"]')
            self.assertEqual(len(cards), len(names))
            return {name for name in names for card in cards if name in card.text_content()
                    and card.xpath('.//span[@class="pc-new" or @class="rz-cx-badge"]')}

        values = self.hiring.careers_editor()['values']
        expected = {names[0], names[1], names[4]}
        if self.env.ref('rize_website.rz_jobs_index', raise_if_not_found=False):
            self.assertEqual(badges(), expected)
            self.assertTrue(values['mark_new'])
        self.save(values)
        self.assertEqual(badges(), expected if values['mark_new'] else set())
        self.save(dict(values, mark_new=True))
        self.assertEqual(badges(), expected)
        self.save(dict(values, mark_new=True, facts=['team', 'place']))
        self.assertFalse(badges())
        self.save(dict(values, mark_new=False))
        self.assertFalse(badges())

    def test_live_templates_and_old_snapshot(self):
        versions = self.env['pb.hiring.careers.version'].sudo()
        old = {k: look.defaults()[k] for k in look.OLD_KEYS}
        old['heading'] = {'en': 'DEMO Earlier'}
        original = versions.create(dict(company_id=self.company.id, author_id=self.lead.id, content=old))
        versions.create(dict(company_id=self.other.id, author_id=self.lead.id,
                             content=dict(old, heading={'en': 'DEMO Outside'})))
        self.assertIn('DEMO Earlier', self.get_page().text_content())
        ui = self.hiring.careers_editor()
        self.assertEqual(ui['values']['order'], look.defaults()['order'])
        self.assertEqual(ui['sections'], look.SECTIONS)
        page = full_page()
        self.save(page)
        tree = self.get_page()
        self.assertNotIn('DEMO Outside', tree.text_content())
        self.assertEqual(tree.xpath('//*[@data-pc-section]/@data-pc-section'), list(look.SECTIONS))
        self.assertTrue(tree.xpath('//details/summary'))
        self.assertEqual(tree.xpath('//*[@id="stats"]/div[@class="pc-inner"]/h2/text()'), ['DEMO stats title'])
        self.assertEqual(tree.xpath('//*[@id="gallery"]//img/@alt'), ['DEMO Team'])
        for block in page['blocks'].values():
            if 'title' in block:
                block['title'] = {}
        page.update(heading={}, roles_title={}, about_title={})
        page['blocks']['gallery']['photos'][0]['alt'] = {}
        self.save(page)
        decorative = self.get_page()
        for band in decorative.xpath('//*[@data-pc-section and @id!="notice" and @id!="footer-links"]'):
            self.assertFalse(band.xpath('./*[self::h1 or self::h2] | ./div[@class="pc-inner"]/*[self::h1 or self::h2]'))
        self.assertFalse(decorative.xpath('//*[@id="banner"]//h1 | //*[@id="about"]//h2'))
        self.assertNotIn('Add your announcement', decorative.text_content())
        self.assertEqual(decorative.xpath('//*[@id="gallery"]//img/@alt'), [''])
        self.assertEqual(tree.xpath('//button[@data-pc-player]/@data-pc-code'), ['Abc_123-456'])
        self.assertFalse(tree.xpath('//*[@id="video"]//iframe'))
        self.assertTrue(tree.xpath('//a[@href="#about"]'))
        self.assertTrue(tree.xpath('//a[@href="https://www.linkedin.com/company/demo/"]'))
        self.assertFalse(tree.xpath('//*[@id="rz-how"]'))
        if tree.xpath('//section[contains(@class, "rz-cx-hero")]'):
            self.assertTrue(tree.xpath('//*[@id="notice"]/following-sibling::*[1][@class="rz-nav"]'))
            self.assertTrue(tree.xpath('//*[@id="banner" and @data-detached="1"]'))
            self.assertEqual(len(tree.xpath('//*[@id="rz-why"]')), 1)
            page['order'].remove('steps')
            self.save(page)
            changed = self.get_page()
            self.assertTrue(changed.xpath('//*[@id="rz-how"]'))
            self.assertEqual(len(changed.xpath('//*[@id="rz-why"]')), 1)
            self.assertFalse(changed.xpath('//*[@data-pc-section="steps"]'))
        self.assertFalse(self.applicants())
        ui = self.hiring.careers_editor()
        restored = self.hiring.careers_save(self.company.id, ui['revision'], 'restore', version_id=original.id)
        self.assertEqual(restored['values']['order'], look.defaults()['order'])
        self.assertIn('DEMO Earlier', self.get_page().text_content())

    def test_sample_and_draft_never_send(self):
        page = full_page()
        self.save(page)
        self.save(dict(page, heading={'en': 'DEMO Private'}), 'draft')
        self.assertNotIn('DEMO Private', self.get_page().text_content())
        self.authenticate(self.lead.login, self.password)
        tokens = self.open_pool()
        draft = self.get_page('/jobs?careers_preview=1')
        self.assertIn('DEMO Private', draft.text_content())
        self.assertTrue(draft.xpath('//*[@id="pool"]//button[@disabled]'))
        self.assertFalse(draft.xpath('//*[@name="pool_token"]'))
        self.assertNotEqual(self.send(tokens, path='/hiring/pool?careers_preview=1').status_code, 200)
        sample = self.make_jsonrpc_request('/hiring/careers/sample', {
            'company_id': self.company.id, 'values': page, 'language': 'en'})
        tree = html.fromstring(sample)
        self.assertEqual(tree.xpath('//*[@data-pc-section]/@data-pc-section'), list(look.SECTIONS))
        if tree.xpath('//section[contains(@class, "rz-cx-hero")]'):
            self.assertFalse(tree.xpath('//*[@id="banner"]//form[@class="rz-cx-search"]'))
            self.assertEqual(len(tree.xpath('//*[@id="roles"]/form[@class="rz-cx-search"]')), 1)
        self.assertFalse(tree.xpath('//*[@name="pool_token"] | //*[@id="video"]//iframe'))
        page['blocks']['notice']['text'] = {}
        page['blocks']['gallery']['title'] = {}
        sample = self.make_jsonrpc_request('/hiring/careers/sample', {
            'company_id': self.company.id, 'values': page, 'language': 'en'})
        tree = html.fromstring(sample)
        self.assertTrue(tree.xpath('//*[@id="notice"]//*[@class="pc-sample-notice"]'))
        self.assertFalse(tree.xpath('//*[@id="gallery"]//h2'))
        self.save(page, 'draft')
        self.assertFalse(self.get_page('/jobs?careers_preview=1').xpath('//*[@id="notice"]'))
        self.assertFalse(self.applicants())

    def test_pool_validation_and_destination(self):
        self.save(full_page())
        tokens = self.open_pool()
        expired = self.send(tokens, pool_token='wrong')
        self.assertEqual(expired.status_code, 400)
        self.assertIn('Please open the careers page again and send your CV once more.', expired.text)
        self.assertFalse(self.applicants())
        for changes in (dict(consent=''), dict(company_website='spam'), dict(blob=b'wrong'),
                        dict(blob=b'%PDF-' + b'x' * (16 * 1024 * 1024)), dict(phone='bad')):
            with self.subTest(fields=list(changes)):
                result = self.send(tokens, **changes)
                self.assertTrue(html.fromstring(result.content).xpath('//*[@id="pool"]//*[@role="alert"]'))
                self.assertFalse(self.applicants())
        result = self.send(tokens, company_id=str(self.other.id), job_id='999')
        self.assertIn(303, [r.status_code for r in result.history])
        self.assertTrue(result.url.endswith('/hiring/pool/thanks'))
        self.assertIn('data-pba-done="1"', result.text)
        self.assertTrue(self.get_page('/hiring/pool/thanks').xpath('//*[@data-pba-done="1"]'))
        app = self.applicants()
        self.assertEqual(len(app), 1)
        self.assertEqual(app.company_id, self.company)
        self.assertFalse(app.job_id)
        self.assertTrue(app.active)
        self.assertFalse(app.stage_id or app.pb_screen or app.refuse_reason_id)
        self.assertFalse(self.env['pb.hiring.stage.log'].search_count([
            ('applicant_id', '=', app.id), ('to_stage_id.pb_key', 'in', ['cv_reject', 'interview_reject'])]))
        self.assertFalse(self.env['mail.mail'].search_count([('model', '=', 'hr.applicant'), ('res_id', '=', app.id)]))
        # Use the register's real report over this person, even without a job filter.
        columns = self.hiring._pbf_app_columns(app, [('id', '=', app.id)])
        self.assertEqual(sum(c['count'] for c in columns if c['key'] in ('cv_reject', 'interview_reject')), 0)
        self.assertEqual(app.talent_pool_ids.company_id, self.company)
        self.assertEqual(app.pool_applicant_id, app)
        self.assertEqual(app.source_id.name, 'Careers page')
        self.assertTrue(app.pb_consent_text and app.pb_consent_on)
        self.assertEqual(app.pb_motivation, 'DEMO Message')
        files = self.env['ir.attachment'].search([('res_model', '=', 'hr.applicant'), ('res_id', '=', app.id)])
        self.assertEqual(files.filtered(lambda f: f.pb_form_key == 'cv').mapped('public'), [False])
        bank = self.hiring.search_bank({'q': self.email})
        self.assertIn(app.id, [r['id'] for r in bank['rows']])
        self.send(self.open_pool())
        self.assertEqual(len(self.applicants()), 1)
        self.authenticate(None, None)
        self.send(self.open_pool())
        self.assertEqual(len(self.applicants()), 1)

    def test_double_submit_keeps_one_receipt(self):
        self.save(full_page())
        tokens = self.open_pool()
        for _press in range(2):
            result = self.send(tokens)
            self.assertIn(303, [r.status_code for r in result.history])
            self.assertIn('data-pba-done="1"', result.text)
        for changes in (dict(blob=b'%PDF-1.4\nDEMO different'), dict(message='DEMO different')):
            self.assertIn(LIMIT_MESSAGE, self.send(tokens, **changes).text)
        self.assertTrue(self.get_page('/hiring/pool/thanks').xpath('//*[@data-pba-done="1"]'))
        self.assertEqual(len(self.applicants()), 1)

    def test_conflicting_requests_share_one_reservation(self):
        claim = self.env['pb.hiring.pool.limit'].sudo()._claim
        with patch.object(look, 'unix_time', return_value=1_800_000_000) as clock:
            args = (self.company.id, '192.0.2.1', self.email)
            self.assertTrue(claim(*args, receipt='DEMO same request'))
            self.assertFalse(claim(*args, receipt='DEMO same request'))
            with self.assertRaisesRegex(ValidationError, LIMIT_MESSAGE):
                claim(*args, receipt='DEMO another request')
            clock.return_value += 30
            self.assertTrue(claim(*args, receipt='DEMO another request'))

    def test_archived_pool_replaced_and_tag_preserved(self):
        pools = self.env['hr.talent.pool'].sudo().with_context(active_test=False)
        old = pools._pb_company_pool(self.company)
        old.active = False
        self.save(full_page())
        self.email = 'Demo.Careers+Pool@example.test'
        self.assertIn('data-pba-done="1"', self.send(self.open_pool()).text)
        app = self.applicants()
        self.assertEqual(app.email_from, self.email)
        self.assertTrue(app.talent_pool_ids.active and app.talent_pool_ids.pb_keep_in_touch)
        old.invalidate_recordset(['active', 'pb_keep_in_touch'])
        self.assertFalse(old.active or old.pb_keep_in_touch)
        self.assertNotIn(old, app.talent_pool_ids)
        # An archived pre-marker pool is also ineligible for adoption.
        archived = pools.create({'company_id': self.other.id, 'active': False,
                                 'name': 'Worth keeping in touch with — ' + self.other.name})
        fresh = pools._pb_company_pool(self.other)
        self.assertTrue(fresh.active and fresh.pb_keep_in_touch)
        self.assertNotEqual(archived, fresh)

    def test_repeat_sender_flagged(self):
        self.save(full_page())
        with patch.object(look, 'unix_time', return_value=1_800_000_000) as clock:
            self.assertIn('data-pba-done="1"', self.send(self.open_pool()).text)
            first = self.applicants()
            self.assertFalse(first.pb_possible_duplicate_id)
            self.opener.cookies.clear()
            clock.return_value += 31
            self.assertIn('data-pba-done="1"', self.send(self.open_pool()).text)
            second = self.applicants() - first
            self.assertEqual(second.pb_possible_duplicate_id, first)
            self.assertEqual(second.talent_pool_ids, first.talent_pool_ids)

    def test_adopt_vietnamese_pool_and_reuse_after_rename(self):
        self.env['res.lang']._activate_lang('vi_VN')
        applicants = self.env['hr.applicant'].sudo().with_company(self.other).with_context(tracking_disable=True)

        def add(lang, name):
            applicant = applicants.with_context(lang=lang).create({
                'company_id': self.other.id, 'partner_name': 'DEMO ' + name,
                'email_from': name + '@example.test'})
            applicant._pb_keep_in_touch()
            return applicant.talent_pool_ids

        pool = add('vi_VN', 'first')
        self.assertEqual(pool.name, 'Nên giữ liên lạc — ' + self.other.name)
        pool.pb_keep_in_touch = False  # simulate a pool made before the marker
        self.assertEqual(add('en_US', 'second'), pool)
        self.assertTrue(pool.pb_keep_in_touch)
        pool.with_context(lang='en_US').name = 'DEMO Renamed'
        pool.name = 'DEMO Đổi tên'
        self.assertEqual(add('en_US', 'third'), pool)

    def test_website_scope_for_page_form_and_receipt(self):
        second = self.env['website'].sudo().create({
            'name': 'DEMO Other website', 'company_id': self.other.id, 'domain': 'https://other.example.test'})
        self.env['pb.hiring.form']._ensure_templates(self.other)
        self.save(dict(full_page(), heading={'en': 'DEMO First website'}))
        values = dict(full_page(), heading={'en': 'DEMO Second website'})
        self.env['pb.hiring.careers.version'].sudo().create(dict(
            company_id=self.other.id, author_id=self.lead.id, content=look.checked(values, publish=True)))
        first = self.get_page().text_content()
        self.assertIn('DEMO First website', first)
        self.assertNotIn('DEMO Second website', first)
        tokens = self.open_pool()
        # Switch only the website resolver, keeping the same browser and CSRF session.
        with patch.object(type(self.site), '_get_current_website_id', return_value=second.id):
            rejected = self.send(tokens)
            self.assertEqual(rejected.status_code, 400)
            self.assertNotIn(tokens['pool_token'], rejected.text)
            self.assertFalse(self.applicants())
            other = self.get_page().text_content()
            self.assertNotIn('DEMO First website', other)
            self.assertIn('DEMO Second website', other)
            result = self.send(self.open_pool(), company_id=str(self.company.id))
            self.assertIn('data-pba-done="1"', result.text)
            self.assertEqual(self.applicants().company_id, self.other)
            self.assertEqual(self.applicants().talent_pool_ids.company_id, self.other)
        self.assertFalse(self.get_page('/hiring/pool/thanks').xpath('//*[@data-pba-done="1"]'))
        self.assertFalse(self.hiring.search_bank({'q': self.email})['rows'])
        self.opener.cookies.clear()
        self.assertIn('data-pba-done="1"', self.send(self.open_pool()).text)
        apps = self.applicants()
        self.assertEqual(len(apps), 2)
        self.assertEqual(apps.company_id, self.company | self.other)
        self.assertFalse(apps.pb_possible_duplicate_id)
        for app in apps:
            self.assertEqual(app.talent_pool_ids.company_id, app.company_id)

    def test_claim_by_address_and_email(self):
        claim = self.env['pb.hiring.pool.limit'].sudo()._claim
        claim(self.company.id, '192.0.2.1', self.email)
        tagged = self.email.replace('@', '+tag@').upper()
        for ip, email in [('192.0.2.1', 'demo@example.test'), ('192.0.2.2', tagged)]:
            with self.assertRaisesRegex(ValidationError, LIMIT_MESSAGE), self.env.cr.savepoint():
                claim(self.company.id, ip, email)
        claim(self.company.id, '192.0.2.2', self.email.replace('demo.', 'demo'))
        claim(self.other.id, '192.0.2.1', self.email)

    def test_rolling_limits_expire(self):
        claim = self.env['pb.hiring.pool.limit'].sudo()._claim
        start = 1_800_000_000
        with patch.object(look, 'unix_time', return_value=start) as clock:
            for i in range(5):
                clock.return_value = start + 30 * i
                claim(self.company.id, '192.0.2.1', 'demo%d@example.test' % i)
            clock.return_value = start + 3599
            with self.assertRaisesRegex(ValidationError, LIMIT_MESSAGE):
                claim(self.company.id, '192.0.2.1', self.email)
            clock.return_value += 1
            claim(self.company.id, '192.0.2.1', self.email)
            for i in (2, 3):
                clock.return_value += 30
                claim(self.company.id, '192.0.2.%d' % i, self.email)
            clock.return_value = start + 3600 + 86399
            with self.assertRaisesRegex(ValidationError, LIMIT_MESSAGE):
                claim(self.company.id, '192.0.2.4', self.email.replace('@', '+fourth@').upper())
            clock.return_value += 1
            claim(self.company.id, '192.0.2.4', self.email.upper())

    def test_company_limit_expires(self):
        claim = self.env['pb.hiring.pool.limit'].sudo()._claim
        with patch.object(look, 'unix_time', return_value=1_800_000_000) as clock:
            for i in range(200):
                claim(self.company.id, '192.0.2.%d' % (i + 1), 'demo%d@example.test' % i)
            clock.return_value += 86399
            with self.assertRaisesRegex(ValidationError, 'We cannot take more CVs today. Please try again tomorrow.'):
                claim(self.company.id, '192.0.2.201', self.email)
            clock.return_value += 1
            claim(self.company.id, '192.0.2.201', self.email)

    def test_hidden_pool_rejects_an_old_tab(self):
        self.save(full_page())
        tokens = self.open_pool()
        self.save(look.defaults())
        self.assertNotEqual(self.send(tokens).status_code, 200)
        self.assertFalse(self.applicants())
