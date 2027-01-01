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
        book.create_sheet('Annual Leave').append(['Use 20 days annually.'])
        book.save(file)
        book.close()
        places = []
        source = reader.file_text(SimpleNamespace(file_size=file.tell(), name='Rules.xlsx', raw=file.getvalue()), places)
        proposal, = self.proposals(source, 'Use 20 days annually.', places)
        self.assertEqual(proposal['place'], 'sheet Annual Leave')
        self.assertFalse(self.proposals(source, 'Other rules\nUse 20 days annually.', places))

    def test_masked_and_original_quotes(self):
        text = 'Annual Leave at Head Office. Lime Moss gets a total of 25,000 VND. Please ask by email lime@example.invalid.'
        safe, mapping = reader.prepare(text, ['Lime Moss', 'Hidden River'])
        self.assertIn('Annual Leave at Head Office', safe)
        self.assertNotIn('Lime Moss', safe)
        self.assertNotIn('Hidden River', mapping.values())
        self.assertNotIn('25,000', safe)
        self.assertNotIn('@', safe)
        for masked, expected in [('Please ask by email [email].', 'Please ask by email lime@example.invalid.'),
                                 ('gets a total of [amount].', 'gets a total of 25,000 VND.'), (safe, text)]:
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
        self.assertEqual(self.proposals('An old rule.', 'An old rule.')[0]['place'], '')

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

    def test_sheet_boundaries(self):
        book = Workbook()
        book.remove(book.active)
        examples = [
            [['Name', 'Bank account', 'Salary'], ['Farel bin Nusa', 473802, 850000],
             ['Tavi', 891024, 3500], ['sivon', 720163, 4200], ['Rial', 491015, '5,250.00'],
             ['Pine Vale', 380184, 925000]],
            [['First name', 'Last name'], ['Bex', 'Meadow']],
            [['Last, First', 'Account'], ['Grove, Tina', 451029]],
            [['Nama lengkap', 'NIK'], ['Patri binti Surya', 107082]],
            [['Họ và tên', 'TÀI KHOẢN'], ['Minh An', 607128]],
            [['Group', 'Allowance'], ['Tala', 1500]]]
        for i, rows in enumerate(examples):
            sheet = book.create_sheet('Tab %d' % i)
            for row in rows:
                sheet.append(row)
        tab = book.create_sheet('Rules')
        for row in [('Service years', 'Days'), (1, 12), (2, 13)]:
            tab.append(row)
        raw = BytesIO()
        book.save(raw)
        book.close()
        places = []
        text = reader.file_text(SimpleNamespace(name='Guide.xlsx', file_size=raw.tell(), raw=raw.getvalue()), places)
        source, skipped = reader.screen_document(reader.Masker(['Pine Vale']), text, places, 'Guide.xlsx')
        self.assertEqual(skipped, ['sheet Tab %s' % i for i in range(len(examples))])
        self.assertEqual(source['safe'], 'Service years | Days\n1 | 12\n2 | 13')
        self.assertEqual(source['safe'], source['text'])
        self.assertEqual(source['places'], [places[-1]])

    def test_columns_and_density(self):
        masker = reader.Masker([])
        rule = 'Check the timetable each month.'
        for sep in [' | ', '\t', ';', '   ']:
            for header in [('Name', 'Bank', 'Amount'), ('A', 'B', 'C')]:
                table = '\n'.join(sep.join(row) for row in [header, ('tiva', '479102', '500'),
                                                          ('ali bin jovi', '893410', '600')])
                source, skipped = reader.screen_document(masker, table + '\n' + rule)
                self.assertTrue(skipped)
                self.assertEqual(source['safe'], rule)
        for text in ['Marti Meadow can help.', 'Use USD 1250.', 'Your contact is Laris in Human Resources.']:
            self.assertIsNone(reader.screen_document(masker, text)[0])
        for text in ['Grade | Days\nA | 14\nB | 16', 'Start\tEnd\n08.00\t17.00\n09.00\t18.00']:
            source, skipped = reader.screen_document(masker, text)
            self.assertEqual((source['safe'], skipped), (text, []))

    def test_source_hints_and_csv(self):
        for name in ['Staff_2026.txt', 'PayrollGuide.pdf', 'monthly-pay.xlsx', 'BẢNG LƯƠNG.csv',
                     'danh_sach_nhan_vien.docx', 'Gaji Juni', 'BANK', 'people', 'wages', 'slip_upah.txt']:
            self.assertTrue(reader.private_file(name), name)
        for header in ['Ho va ten', 'CCCD', 'NAMA', 'NPWP', 'KTP', 'Rekening', 'Passport', 'ID', 'Gaji']:
            raw = (header + ',team\nRani,west').encode()
            text = reader.file_text(SimpleNamespace(name='Rows.csv', file_size=len(raw), raw=raw))
            self.assertIsNone(reader.screen_document(reader.Masker([]), text, filename='Rows.csv')[0])

    def test_known_variations(self):
        mask = reader.Masker(['Tika Nusa', 'Li Wu', 'Nguyễn Thị Mai', '范', 'Mai Hoa', 'Công Ty'])
        examples = ['Ti\u200bka Nu\u00adsa', 'Tika-\nNusa', 'TikaNusa', 'LiWu', 'T. Nusa', 'N. T. Mai',
                    'Nusa, Tika', '范', 'Mai Hoa', 'Li_Wu', 'Tika/Nusa']
        examples.extend('Li' + sep + 'Wu' for sep in ['.', '|', ';', ' ', '-', '_'])
        for name in examples:
            with self.subTest(name=name):
                safe, mapping = mask.prepare(name)
                self.assertEqual(safe, '[person-1]')
                self.assertEqual(reader._quote_source(dict(text=name, safe=safe, mapping=mapping), safe), name)
        self.assertEqual(mask.clean('liwu@example.invalid'), '[email]')
        self.assertEqual(mask.clean('liwu.pdf'), '[person-1].pdf')
        self.assertEqual(mask.clean('draftLiWu.pdf'), '[person-1].pdf')
        self.assertEqual(mask.clean('năm năm và Công ty'), 'năm năm và Công ty')
        self.assertEqual(mask.clean('Salary\nLaris | Romi'), 'Salary\nLaris | Romi')

    def test_titles_and_connectors(self):
        masker = reader.Masker(['Li Wu', 'Mai Hoa'])
        for title in ('anh chị em cô chú bác ông bà Mr Mrs Ms Miss Mdm Dr Pak Bapak Bpk Bu Ibu Mas Mbak '
                      'Sdr Sdri Encik Puan Khun').split():
            line = title.upper() + ' mai'
            self.assertNotIn('mai', masker.clean(line))
        for connector in ('bin', 'binti', 'bt', 'de', 'dela', 'de la', 'da', 'van', 's/o', 'd/o', 'a/l', 'a/p'):
            for pair in [('Li', 'Wu'), ('Tomo', 'Rani')]:
                self.assertEqual(masker.clean((' ' + connector + ' ').join(pair)), '[person-1]', connector)
        vocab = reader.Masker([], ['Nguyen', 'Tran', 'Van', 'Nam', 'Hoa'])
        self.assertEqual(vocab.clean('Nguyen Van Nam'), '[person-1]')
        self.assertEqual(vocab.clean('Tran Hoa'), '[person-1]')

    def test_regional_terms(self):
        masker = reader.Masker([])
        for text in ['Tết Nguyên Đán', 'Quốc Khánh', 'Hari Raya Idul Fitri', 'Nyepi', 'Deepavali',
                     'Christmas Day', 'Severance Pay', 'Bereavement Leave', 'Cuti Haid', 'Cuti Menikah',
                     'Hồ Chí Minh', 'Chiang Mai', 'Phnom Penh', 'New Delhi', 'Kuala Lumpur', 'Cebu City',
                     'West Java', 'BPJS Kesehatan', 'BPJS Ketenagakerjaan', 'PhilHealth', 'Pag-IBIG',
                     'PPh 21', 'CPF', 'SOCSO', 'SSS', 'EPF', 'BHXH', 'BHYT', 'BHTN', 'PIT']:
            line = 'Please check the rules for ' + text + '.'
            self.assertEqual(reader.screen_document(masker, line)[0]['safe'], line)

        files = list((ROOT / 'data/reading').glob('*.json'))
        self.assertEqual({p.stem for p in files}, set('VN ID SG MY TH PH IN KH'.split()))
        for path in files:
            for phrase in json.loads(path.read_text()):
                self.assertEqual(masker.clean(phrase), phrase)

    def test_currency_forms_and_context(self):
        masker = reader.Masker([])
        for unit in 'đồng dong ngàn nghìn tỷ củ M mio lakh lakhs crore crores Rs ringgit rupiah baht peso dollar dollars HKD Rp'.split():
            for separator in ('', '.', ' ', '. '):
                for value in (unit + separator + '3500', '3500' + separator + unit):
                    self.assertEqual(masker.clean(value), '[amount]', value)
        self.assertEqual(masker.clean('12,00,000'), '[amount]')
        for word in ('salary', 'wage', 'pay', 'earns', 'gaji', 'upah', 'lương', 'thu nhập',
                     'penghasilan', 'bonus', 'allowance', 'tunjangan', 'phụ cấp'):
            self.assertIn('[amount]', masker.clean(word + ' for this month 4210'))
            self.assertIn('[amount]', masker.clean('5,250.00 in the monthly ' + word))

    def test_number_boundaries(self):
        masker = reader.Masker([])
        for value in ['ABX-1083', 'X-104824', '108–245–394', '108‑245‑394', '108/245/394',
                      '108\u200b245\u200b394', "108'245'394"]:
            self.assertEqual(masker.clean(value), '[number]', value)
        for line in ['08.00 - 17.00', '2026-2027', 'FY2027', '14days', '24hours', 'ISO27001',
                     '2027-03-15 00:00:00', '17/04/2027 16:00', '1 | 12\n2 | 13', 'a.' * 5000]:
            self.assertEqual(masker.clean(line), line)

    def test_follow_up_scope(self):
        masker = reader.Masker([])
        for line in ['Jam kerja 08.00 - 17.00?', 'What is Severance Pay?', 'Is Hari Raya Idul Fitri a holiday?']:
            self.assertEqual(reader.follow_up(masker, line), line)
        for line in ['Can you tell me what applies when Liro earns 3500 a month here?',
                     'Gaji karyawan saya Yali Rp. 850.000 per minggu, bagaimana dengan cuti?',
                     '[person-1] gets 925000 a month', 'Is this right for Mr. Rovi after 2 years of service?']:
            self.assertIsNone(reader.follow_up(masker, line), line)

    def test_proof_scope_and_spacing(self):
        text = 'Lime Moss can take\u00a0three days\nfrom USD 5000. Hidden River can take five days.'
        safe, mapping = reader.prepare(text, ['Lime Moss', 'Hidden River'])
        source = dict(text=text, safe=safe, mapping=mapping)
        for excerpt in ('[amount]', '[person-1]', '[person-1] can take', 'Lime Moss can take'):
            self.assertFalse(self.proposals(text, excerpt))
        for quote in ('[person-1] can take three days from USD 5000.', 'Lime Moss can take three days from [amount].'):
            entry = dict(kind='set', source='one', topic='time', quote=quote, statement='[person-1] or [person-2]')
            item, = reader.validated(json.dumps(dict(requirements=[entry])), {'one': source})
            self.assertEqual(item['statement'], 'Lime Moss or [person-2]')
            self.assertEqual(item['quote'], text.split('. ')[0]+'.')
            self.assertEqual(item['quoted_names'], {'[person-1]': 'Lime Moss'})

    def test_file_cache_is_bounded_and_expires(self):
        cache = reader.DocumentCache()
        with patch.object(reader, 'monotonic', return_value=10):
            for i in range(13):
                cache.put(('site', i), 'checked')
            self.assertIsNone(cache.get(('site', 0)))
            self.assertIsNone(cache.get(('elsewhere', 12)))
            self.assertEqual(cache.get(('site', 12)), 'checked')
        with patch.object(reader, 'monotonic', return_value=311):
            self.assertIsNone(cache.get(('site', 12)))

    def test_office_rows_and_policy_paragraph(self):
        data = BytesIO()
        with ZipFile(data, 'w') as archive:
            rows = [['Nama', 'Gaji'], ['saro', '4170'], ['kiri', '5260']]
            body = ''.join('<w:tr>' + ''.join('<w:tc><w:p><w:t>' + value + '</w:t></w:p></w:tc>'
                                              for value in row) + '</w:tr>' for row in rows)
            archive.writestr('word/document.xml', '<w:document xmlns:w="urn:sample"><w:tbl>' + body +
                             '</w:tbl><w:p><w:t>Check the leave rules.</w:t></w:p></w:document>')
        places = []
        source = SimpleNamespace(name='Guide.docx', file_size=data.tell(), raw=data.getvalue())
        text = reader.file_text(source, places)
        kept, omitted = reader.screen_document(reader.Masker([]), text, places, source.name)
        self.assertEqual(kept['safe'], 'Check the leave rules.')
        self.assertEqual(omitted, ['part 1'])

    def test_headings_do_not_merge_with_body(self):
        text = 'Time\nArrive late and lose one hour.'
        source, skipped = reader.screen_document(reader.Masker([]), text)
        self.assertFalse(skipped)
        self.assertEqual(source['safe'], text)
        self.assertTrue(self.proposals(text, text.splitlines()[1]))
        masker = reader.Masker([], ['Kira'])
        self.assertNotIn('Kira', masker.clean('Your contact is Kira in Human Resources.'))
        self.assertEqual(masker.clean('mbak nari rio miko tala'), 'mbak [person-1]')

    def test_style_math_is_quoted_for_the_server(self):
        text = (ROOT / 'static/src/setup.scss').read_text()
        unquoted = re.sub(r'unquote\("(?:[^"\\]|\\.)*"\)', '', text)
        self.assertNotRegex(unquoted, r'(?<![a-zA-Z0-9_-])(?:min|max|clamp)\s*\(')

    def test_card_and_admin_translations(self):
        calls = ast.walk(ast.parse((ROOT / 'models/payai.py').read_text()))
        strings = {c.args[0].value for c in calls if isinstance(c, ast.Call) and
                   getattr(c.func, 'attr', '') == '_' and isinstance(c.args[0], ast.Constant)}
        strings.update(['Not read: %s (too long).', 'PayAI hid an amount. Please enter it yourself.',
                        'Not read: %s (this looks like a list of people or pay).',
                        'PayAI can explain this question. It cannot fill this kind of answer yet.',
                        'Do not upload staff lists or pay sheets here. PayAI skips them.'])
        controller = (ROOT / 'controllers/answers.py').read_text()
        labels = controller.split("data['ai_labels'] = dict(", 1)[1].split("data['payai_drafts_json']", 1)[0]
        strings.update(re.findall(r"request.env._\('([^']+)'\)", labels))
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
