"""Run directly with Python, or as part of the module suite. No provider or database."""
import ast
from importlib.util import module_from_spec, spec_from_file_location
from io import BytesIO
import json
from pathlib import Path
import re
import sys
from types import SimpleNamespace
import unittest
import unicodedata
from unittest.mock import patch
from xml.etree import ElementTree
from zipfile import ZipFile

import polib
from openpyxl import Workbook

ROOT = Path(__file__).resolve().parents[1]


def load(name, path):
    spec = spec_from_file_location(name, path)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


if __package__:
    from ..models import reader
else:
    redaction = load('redaction', ROOT.parent / 'pb_payroll_ai_insights/models/ai_redaction.py')
    imports = {'odoo.modules.module': SimpleNamespace(get_module_path=lambda name: ROOT.parent / name),
               'odoo.addons.pb_payroll_ai_insights.models.ai_redaction': redaction}
    with patch.dict(sys.modules, imports):
        reader = load('reader', ROOT / 'models/reader.py')


class TestPayaiReader(unittest.TestCase):
    def proposals(self, source, quote, places=None):
        safe, mapping = reader.prepare(source, ['Lime Moss', 'Hidden River'])
        data = dict(text=source, safe=safe, mapping=mapping, places=places)
        result = dict(source='s1', quote=quote, kind='draft', topic='leave', statement='Check this.')
        return reader.validated(json.dumps(dict(requirements=[result])), {'s1': data})

    def test_places_on_the_original_sheet(self):
        book, file = Workbook(), BytesIO()
        book.active.append(['Other rules'])
        book.create_sheet('Annual Leave').append(['Use 20 days.'])
        book.save(file)
        book.close()
        places = []
        source = reader.file_text(SimpleNamespace(file_size=file.tell(), name='Rules.xlsx', raw=file.getvalue()), places)
        proposal, = self.proposals(source, 'Use 20 days.', places)
        self.assertEqual(proposal['place'], 'sheet Annual Leave')
        self.assertFalse(self.proposals(source, 'Other rules\nUse 20 days.', places))

    def test_masked_and_original_quotes(self):
        text = 'Annual Leave at Head Office. Lime Moss gets 25,000 VND. Ask lime@example.invalid.'
        safe, mapping = reader.prepare(text, ['Lime Moss', 'Hidden River'])
        self.assertIn('Annual Leave at Head Office', safe)
        self.assertNotIn('Lime Moss', safe)
        self.assertNotIn('Hidden River', mapping.values())
        self.assertNotIn('25,000', safe)
        self.assertNotIn('@', safe)
        for masked, expected in [('Ask [email].', 'Ask lime@example.invalid.'),
                                 ('gets [amount].', 'gets 25,000 VND.'), (safe, text)]:
            proposal, = self.proposals(text, masked, [('page 12', text)])
            self.assertEqual((proposal['quote'], proposal['place']), (expected, 'page 12'))
        self.assertEqual(self.proposals(text, text)[0]['quote'], text)
        for bad in ['Ask [email] now.', 'gets [amou', 'gets 50,000 VND.', 'Annual leave']:
            self.assertFalse(self.proposals(text, bad))

    def test_email_includes_known_name(self):
        text = 'Email Fern at fern@example.invalid.'
        safe, mapping = reader.prepare(text, ['Fern'])
        self.assertNotIn('@', safe)
        self.assertNotIn('example.invalid', safe)
        self.assertEqual(reader._quote_source(dict(text=text, safe=safe, mapping=mapping), safe), text)

    def test_ambiguous_proof_is_not_a_guess(self):
        text = 'First: send to one@example.invalid. Second: send to two@example.invalid.'
        self.assertFalse(self.proposals(text, 'send to [email]'))
        proposal, = self.proposals(text, 'Second: send to [email]')
        self.assertEqual(proposal['quote'], 'Second: send to two@example.invalid')

    def test_places_from_the_shared_reader(self):
        raw = b'An opening sentence. ' + b' ' * 3000 + b'A later rule.'
        places = []
        source = reader.file_text(SimpleNamespace(file_size=len(raw), raw=raw, name='Rules.txt'), places)
        proposal, = self.proposals(source, 'A later rule.', places)
        self.assertEqual(proposal['place'], 'part 2')
        self.assertEqual(self.proposals('Old rule.', 'Old rule.')[0]['place'], '')

    def test_slide_number_from_the_file(self):
        data = BytesIO()
        with ZipFile(data, 'w') as archive:
            archive.writestr('ppt/slides/slide3.xml',
                             '<a:t xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">Ask on Friday.</a:t>')
        places = []
        file = SimpleNamespace(file_size=data.tell(), raw=data.getvalue(), name='Guide.pptx')
        source = reader.file_text(file, places)
        self.assertEqual(self.proposals(source, 'Ask on Friday.', places)[0]['place'], 'slide 3')

    def test_known_and_unknown_names_in_both_paths(self):
        names = ['Nguyễn Thị Mai', 'Siti Nurhaliza Putri', 'Budi Santoso', 'Mary Day']
        masker = reader.Masker(names)
        for name in [unicodedata.normalize('NFD', names[0]), 'Nguyễn  Thị Mai', 'Nguyễn\nThị Mai',
                     'NGUYỄN\u00a0THỊ MAI', 'mai nguyen thi', 'NgUYen mAi', 'thị mai', 'THI NGUYEN',
                     'Siti Putri', 'siti nurhaliza', 'Santoso, Budi', 'santoso', 'Mary',
                     'Nguyen Thi Hoa', 'NGUYỄN THỊ HOA', 'SITI PUTRI', 'Kirana Sari Lestari',
                     'Tom Hale', 'RIVER BIRCH OAK MOSS FERN']:
            with self.subTest(name=name):
                safe, mapping = masker.prepare(name)
                self.assertRegex(safe, r'^\[person-\d+\]$')
                source = dict(safe=safe, mapping=mapping, text=name)
                self.assertEqual(reader._quote_source(source, safe), reader.nfc(name))
                self.assertIsNone(reader._quote_source(source, safe[1:]))
                self.assertIsNone(reader.follow_up(masker, name))
                line = 'Please explain how the leave rule applies to the hours worked by ' + name + '.'
                self.assertEqual(reader.follow_up(masker, line), masker.prepare(line)[0])
                self.assertIn('[person-', reader.follow_up(masker, line))
        self.assertEqual(masker.clean('Day'), 'Day')
        self.assertEqual(masker.clean('Mai'), 'Mai')

    def test_bundled_vocabulary_keeps_unknown_names_private(self):
        vocabulary = reader.catalogue_terms('vi_VN') + reader.catalogue_terms('id_ID')
        self.assertTrue(vocabulary)
        masker = reader.Masker([], vocabulary)
        for name in ('Nguyen Thi Hoa', 'NGUYỄN THỊ HOA', 'SITI PUTRI'):
            self.assertRegex(masker.clean(name), r'^\[person-\d+\]$')
        self.assertEqual(masker.clean({'rows': [15000000, 123456]}), {'rows': ['[number]', 123456]})

    def test_complete_approver_name_wins_over_dictionary(self):
        masker = reader.Masker(['Linh'], ['Linh hoạt'], explicit=['Linh'])
        self.assertEqual(masker.clean('ask Linh first'), 'ask [person-1] first')

    def test_policy_words_in_all_three_languages(self):
        headings = [
            'Annual Leave', 'Head Office', 'Sick Leave', 'Paid Leave', 'Overtime Rate', 'Public Holidays',
            'Working Hours', 'Basic Salary', 'Health Insurance', 'Night Shift', 'Rest Day', 'Human Resources',
            'Nghỉ Phép Năm', 'Bảo Hiểm Xã Hội', 'Giờ Làm Việc', 'Lương Cơ Bản', 'Nghỉ Thai Sản',
            'Phụ Cấp Ăn Trưa', 'Văn Phòng', 'Ca Đêm', 'Bảo Hiểm Y Tế', 'Ngày Lễ', 'Làm Thêm Giờ',
            'Cuti Tahunan', 'Kantor Pusat', 'Gaji Pokok', 'Jam Kerja', 'Jam Lembur', 'Hari Libur',
            'Cuti Sakit', 'Tunjangan Makan', 'Cuti Melahirkan', 'Asuransi Kesehatan', 'Masa Percobaan',
            'Monday January', 'Thứ Sáu', 'Senin Januari', 'Fabric Assembly', 'Linen Cutter']
        masker = reader.Masker(['Sage Leave'], ['Fabric Assembly', 'Linen Cutter'])
        for heading in headings:
            with self.subTest(heading=heading):
                self.assertEqual(masker.clean(heading), heading)
                self.assertEqual(reader.follow_up(masker, heading.upper()), heading.upper())
        # A known pair still takes priority over two otherwise safe words.
        self.assertIn('[person-', reader.prepare('Annual Leave', ['Annual Leave'])[0])

    def test_bank_phone_currency_and_id_masks_and_proof(self):
        masker = reader.Masker([])
        cases = ['15000000', '15,000,000', '12345678', '+62 812 3456 7890', '+65 8888 1111', '+91-98765-43210',
                 '+84 (912) 345-678', '123 456 7890', '1234 5678 9012 3456', '123.456.789', '987-654-3',
                 'C1234567', 'AB1234', '1234AB', 'A1B2C3', 'Rp15000000', 'USD 5000', '$1,500', '15 triệu']
        for symbol in 'Rp IDR VND ₫ đ USD $ SGD S$ MYR RM THB ฿ INR ₹ PHP ₱ KHR AUD EUR € GBP £'.split():
            cases += [symbol + ' 1500', '1500' + symbol]
        for unit in 'triệu tr nghìn juta jt ribu rb k million lakh crore'.split():
            cases.append('15 ' + unit)
        for value in cases:
            with self.subTest(value=value):
                safe, mapping = masker.prepare(value)
                self.assertRegex(safe, r'^\[(?:number|amount|phone)\]$')
                self.assertEqual(reader._quote_source(dict(safe=safe, text=value, mapping=mapping), safe), value)
                self.assertIsNone(reader.follow_up(masker, value))
                line = 'Can you explain which of the normal rules should be used for ' + value + '?'
                self.assertEqual(reader.follow_up(masker, line), line.replace(value, safe))
        private = 'Tran Van Nam 15000000, bank 12345678, +62 812 3456 7890, NIK C1234567'
        self.assertIsNone(reader.follow_up(masker, private))
        self.assertIsNone(reader.follow_up(masker, ('USD 5000, ' * 30)[:300]))
        self.assertEqual(masker.clean('BCA 123 456 7890'), 'BCA [number]')
        self.assertFalse(re.search(r'\d|Tran|Van|Nam', re.sub(r'\[person-\d+\]', '', masker.clean(private))))
        self.assertEqual(reader.follow_up(masker, '1234567 ' + 'b' * 13), '[number] ' + 'b' * 13)

    def test_small_numbers_dates_and_percentages_are_rules(self):
        masker = reader.Masker([])
        for line in ['We allow 14 days after 3 months, at 25% from 1 January 2027.',
                     '2027-01-01, 31.12.2026, 01/02/2027, 15-03-2027.',
                     'Counts of 123456 or 12,345 people aged 18 or over work 7.5 hours.']:
            self.assertEqual(masker.clean(line), line)
            self.assertEqual(reader.follow_up(masker, line), line)

    def test_style_math_is_quoted_for_the_server(self):
        text = (ROOT / 'static/src/setup.scss').read_text()
        unquoted = re.sub(r'unquote\("(?:[^"\\]|\\.)*"\)', '', text)
        self.assertNotRegex(unquoted, r'(?<![a-zA-Z0-9_-])(?:min|max|clamp)\s*\(')

    def test_card_and_admin_translations(self):
        calls = ast.walk(ast.parse((ROOT / 'models/payai.py').read_text()))
        strings = {c.args[0].value for c in calls if isinstance(c, ast.Call) and
                   getattr(c.func, 'attr', '') == '_' and isinstance(c.args[0], ast.Constant)}
        strings.update(['Not read: %s (too long).', 'PayAI hid an amount. Please enter it yourself.'])
        for path, query in [('views/answers.xml', './/*[@data-payai]'),
                            ('static/src/review.xml', './/*[@t-name="pb_client_setup.PayaiPanel"]')]:
            root = ElementTree.parse(ROOT / path).find(query)
            strings.update(t.strip() for t in root.itertext() if t.strip() and t.strip() != '·')
        strings.update(re.findall(r'_t\("([^"]+)"', (ROOT / 'static/src/plan.js').read_text().split('export class')[0]))
        for lang in ['vi_VN', 'id_ID']:
            translations = {e.msgid: e.msgstr for e in polib.pofile(str(ROOT / 'i18n' / (lang + '.po')))}
            for source in sorted(strings):
                with self.subTest(lang=lang, source=source):
                    self.assertTrue(translations.get(source))
                    self.assertNotIn('odoo', (source + translations[source]).lower())
                    self.assertCountEqual(re.findall(r'%(?:\(\w+\))?s', source),
                                          re.findall(r'%(?:\(\w+\))?s', translations[source]))


if __name__ == '__main__':
    unittest.main()
