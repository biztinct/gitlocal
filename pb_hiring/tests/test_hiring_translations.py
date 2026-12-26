"""Hiring payloads, seed ownership and catalogue selection references."""

import ast
from pathlib import Path

from odoo.modules.module import get_module_path
from odoo.tests import HttpCase, tagged

from .test_interviews import InterviewCase
from .test_offer import OfferCase


@tagged('post_install', '-at_install', 'hiring_translations')
class TestHiringTranslations(OfferCase):

    def test_offer_board_and_candidate_page_follow_the_reader(self):
        offer = self._offer()
        for lang, ready, waiting in (
            ('vi_VN', 'Đang chuẩn bị', 'Đang chờ phản hồi'),
            ('id_ID', 'Sedang disiapkan', 'Menunggu jawaban'),
        ):
            with self.subTest(lang=lang):
                reader = offer.with_context(lang=lang)
                facade = reader.env['pb.hiring']
                row = facade._offer_row(reader, full=True)
                self.assertEqual(row['state_label'], ready)
                self.assertEqual(row['decision_label'], waiting)
                self.assertEqual(reader.page_facts()['decision_label'], waiting)
                self.assertEqual(row['lines'][0]['period_label'], reader.page_facts()['lines'][0]['period'])
                self.assertNotEqual(row['lines'][0]['period_label'], 'Every month')

    def test_role_and_filters_use_the_same_translated_state(self):
        for lang, label in (('vi_VN', 'Đang thiết lập'), ('id_ID', 'Sedang disiapkan')):
            with self.subTest(lang=lang):
                facade = self.env['pb.hiring'].sudo().with_context(lang=lang)
                board = facade.get_board(limit=1)
                choices = {choice['key']: choice['label'] for choice in board['states']}
                self.assertEqual(choices['setup'], label)
                self.assertEqual(facade._row(self.req)['state_label'], choices['open'])

    def test_check_and_documents(self):
        bgv = self.env['pb.hiring.bgv'].open_for(self.req.id)
        for lang, label in (('vi_VN', 'Đang kiểm tra'), ('id_ID', 'Sedang diperiksa')):
            facade = self.env['pb.hiring'].with_context(lang=lang)
            payload = facade._bgv_payload(bgv.with_context(lang=lang))
            self.assertEqual(payload['state_label'], label)
            self.assertNotEqual(payload['items'][0]['result_label'], 'Not looked at yet')
        offer = self._offer()
        docs = self.env['pb.hiring.docreq'].open_for(offer.id)
        for lang in ('vi_VN', 'id_ID'):
            facade = self.env['pb.hiring'].with_context(lang=lang)
            self.assertNotEqual(facade._docreq_payload(docs)['state_label'], 'Asked for')

    def test_scorecard_families_and_parts_use_p8_words(self):
        cards = self.env['pb.hiring.scorecard'].sudo()
        cards._ensure_seeds()
        for lang, business, sales, rounds, rating in (
            ('vi_VN', 'Khối nghiệp vụ', 'Kinh doanh và tiếp thị', 'Mọi vòng', 'Chấm sao'),
            ('id_ID', 'Peran bisnis', 'Penjualan dan pemasaran', 'Semua putaran', 'Penilaian bintang'),
        ):
            for key, expected in (('non_tech', business), ('gtm', sales)):
                with self.subTest(lang=lang, key=key):
                    card = cards.with_context(lang=lang).search([
                        ('seed_key', '=', key), ('company_id', '=', self.company.id)], limit=1)
                    self.assertTrue(card)
                    row = card._payload()
                    self.assertEqual(row['name'], expected)
                    self.assertEqual(row['family_label'], expected)
                    self.assertEqual(row['applies_label'], rounds)
                    self.assertIn(rating, [part['kind_label'] for part in row['parts']])

    def test_candidate_email_preview_uses_the_requested_language(self):
        facade = self.env['pb.hiring'].sudo().with_context(lang='en_US')
        template = self.env['pb.hiring.message.template'].sudo().search([
            ('key', '=', 'received'), ('company_id', '=', self.company.id)], limit=1)
        self.assertTrue(template)
        previews = []
        for lang in ('en_US', 'vi_VN', 'id_ID'):
            preview = facade.get_email_preview(template.id, lang=lang)
            self.assertTrue(preview['ok'])
            self.assertTrue(preview['subject'])
            self.assertTrue(preview['html'])
            self.assertNotIn('{{', preview['html'])
            previews.append(preview['subject'])
        self.assertEqual(len(set(previews)), 3)

    def test_fallback_email_translates_only_the_original_company_text(self):
        from odoo.addons.pb_hiring.models.seed_translations import fill_xml_seed_translations

        mail = self.env.ref('pb_hiring.mail_template_offer_signed')
        mail.update_field_translations('body_html', {'vi_VN': False, 'id_ID': False})
        mail.with_context(lang='en_US').subject = 'DEMO company subject'
        mail.update_field_translations('subject', {'vi_VN': False, 'id_ID': False})
        fill_xml_seed_translations(self.env)
        for lang, label in (('vi_VN', 'Mở bảng tuyển dụng'), ('id_ID', 'Buka papan rekrutmen')):
            local = mail.with_context(lang=lang)
            self.assertIn(label, local.body_html)
            self.assertEqual(local.subject, 'DEMO company subject')
        mail.update_field_translations('body_html', {'vi_VN': '<p>DEMO company wording</p>'})
        fill_xml_seed_translations(self.env)
        self.assertIn('DEMO company wording', mail.with_context(lang='vi_VN').body_html)

    def test_staff_fallback_queues_the_notice_in_the_readers_language(self):
        from unittest.mock import patch
        from odoo.addons.pb_hiring.models.seed_translations import fill_xml_seed_translations

        fill_xml_seed_translations(self.env)
        template = self.env.ref('pb_hiring.mail_template_offer_signed').with_context(lang='en_US')
        hiring = self.env['pb.hiring']
        offer = self._offer()
        with patch.object(type(hiring), '_pb_staff_row', return_value=False):
            for country, label in (('vn', 'Mở bảng tuyển dụng'), ('id', 'Buka papan rekrutmen')):
                offer.requisition_id.country_id = self.env.ref('base.' + country)
                mail_id = template.send_mail(offer.id, email_values={'email_to': 'reader@example.invalid'})
                self.assertIn(label, self.env['mail.mail'].browse(mail_id).body_html)

    def test_offer_letter_follows_candidate_and_keeps_substitutions(self):
        from odoo.addons.pb_hiring.models.seed_translations import fill_xml_seed_translations

        fill_xml_seed_translations(self.env)
        offer = self._offer().with_context(lang='en_US')
        offer.letter_template_id = self.env.ref('pb_hiring.letter_template_offer_generic')
        for lang, expected in (('vi_VN', 'Kính gửi'), ('id_ID', 'Yth.')):
            offer.applicant_id.pb_lang = lang
            offer.action_prepare_letter()
            self.assertIn(expected, offer.rendered_html)
            self.assertIn(offer.candidate_name, offer.rendered_html)
            self.assertNotIn('${', offer.rendered_html)

    def test_existing_seed_translations_and_custom_text_are_preserved(self):
        from odoo.addons.pb_hiring.models.seed_translations import fill_fields
        row = self.env['pb.hiring.prejoin.template'].create({
            'company_id': self.company.id, 'title': 'Send the first-day details',
        })
        expected = {'title': 'Send the first-day details'}
        row.update_field_translations('title', {'id_ID': 'Pesan khusus tim'})
        self.assertTrue(fill_fields(row, expected))
        self.assertEqual(row.with_context(lang='id_ID').title, 'Pesan khusus tim')
        self.assertEqual(row.with_context(lang='vi_VN').title, 'Gửi thông tin về ngày làm việc đầu tiên')
        self.assertFalse(fill_fields(row, expected))
        row.with_context(lang='en_US').title = 'DEMO bring your pass'
        self.assertFalse(fill_fields(row, expected))

    def test_payload_builders_use_described_selections(self):
        for module in ('pb_hiring', 'pb_hiring_internal', 'pb_plan_hiring', 'pb_org_structure'):
            root = Path(get_module_path(module))
            for folder in ('models', 'controllers'):
                for path in (root / folder).glob('*.py'):
                    tree = ast.parse(path.read_text(encoding='utf-8'))
                    for node in ast.walk(tree):
                        if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                                and node.func.id == 'dict' and node.args):
                            continue
                        arg = node.args[0]
                        if isinstance(arg, ast.Attribute) and arg.attr == 'selection':
                            self.fail(f'{module}/{path.name}:{node.lineno} reads raw selection labels')


@tagged('post_install', '-at_install', 'hiring_translations')
class TestInterviewTranslations(InterviewCase):

    def test_interview_kind_mode_and_state(self):
        interview = self._schedule(kind='interview')
        for lang, kind, mode, state in (
            ('vi_VN', 'Phỏng vấn', 'Gặp trực tiếp', 'Đã sắp xếp'),
            ('id_ID', 'Wawancara', 'Tatap muka', 'Terjadwal'),
        ):
            with self.subTest(lang=lang):
                reader = interview.with_context(lang=lang)
                row = reader.env['pb.hiring']._interview_row(reader)
                self.assertEqual((row['kind_label'], row['mode_label'], row['state_label']),
                                 (kind, mode, state))


@tagged('post_install', '-at_install', 'hiring_translations')
class TestHiringWebTranslations(HttpCase):

    def test_browser_receives_editor_words(self):
        for lang, edit, send in (
            ('vi_VN', 'Sửa email', 'Gửi thử cho tôi'),
            ('id_ID', 'Edit email', 'Kirim email uji ke saya'),
        ):
            with self.subTest(lang=lang):
                response = self.url_open('/web/webclient/translations?lang=%s&mods=pb_hiring' % lang)
                self.assertEqual(response.status_code, 200)
                data = response.json()
                self.assertEqual(data['lang'], lang)
                messages = {item['id']: item['string']
                            for item in data['modules']['pb_hiring']['messages']}
                self.assertEqual(messages.get('Edit the email'), edit)
                self.assertEqual(messages.get('Send me a test'), send)
