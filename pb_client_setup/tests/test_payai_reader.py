"""Run directly with Python, or as part of the module suite. No provider or database."""
import ast
from datetime import date
from importlib.util import module_from_spec, spec_from_file_location
from io import BytesIO
import json
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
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
    from ..models import reader, fill
else:
    imports = {'odoo.modules.module': SimpleNamespace(get_module_path=lambda name: ROOT.parent / name),
               'odoo.exceptions': SimpleNamespace(AccessError=PermissionError, UserError=ValueError)}
    with patch.dict(sys.modules, imports):
        reader = load('reader', ROOT / 'models/reader.py')
        fill = load('fill', ROOT / 'models/fill.py')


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
        self.assertEqual(self.proposals('The old rule.', 'The old rule.')[0]['place'], '')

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
                self.assertRegex(safe, r'^\[(?:person|name)-\d+\]$')
                source = dict(safe=safe, mapping=mapping, text=name)
                self.assertEqual(reader._quote_source(source, safe), reader.nfc(name))
                self.assertIsNone(reader._quote_source(source, safe[1:]))
                self.assertIsNone(reader.follow_up(masker, name))
                line = 'Please explain how the leave rule applies to the hours worked by ' + name + '.'
                self.assertEqual(reader.follow_up(masker, line), masker.prepare(line)[0])
                self.assertIn(safe, reader.follow_up(masker, line))
        self.assertRegex(masker.clean('Day'), r'^\[person-\d+\]$')
        self.assertRegex(masker.clean('Mai'), r'\[person-\d+\]')

    def test_bundled_vocabulary_keeps_unknown_names_private(self):
        masker = reader.Masker([])
        for name in ('Nguyen Thi Hoa', 'NGUYỄN THỊ HOA', 'SITI PUTRI'):
            self.assertRegex(masker.clean(name), r'^\[name-\d+\]$')
        self.assertEqual(masker.clean({'rows': [15000000, 123456]}), {'rows': ['[number]', '[number]']})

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
        masker = reader.Masker(['Sage Finch'], ['Fabric Assembly', 'Linen Cutter'])
        for heading in headings:
            with self.subTest(heading=heading):
                self.assertEqual(masker.clean(heading), heading)
                self.assertEqual(reader.follow_up(masker, heading.upper()), heading.upper())
        self.assertEqual(reader.prepare('Annual Leave', ['Annual Leave'])[0], '[person-1]')

    def test_bank_phone_currency_and_id_masks_and_proof(self):
        masker = reader.Masker([])
        cases = ['(123) 456-7890', '(+65) 8123 4567', '1 2 3 4 5 6 7 8 9', '15000000', '15,000,000', '12345678', '+62 812 3456 7890', '+65 8888 1111', '+91-98765-43210',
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
        self.assertFalse(re.search(r'\d|Tran|Van|Nam', reader._MASK.sub('', masker.clean(private))))
        self.assertIsNone(reader.follow_up(masker, '1234567 ' + 'b' * 13))

    def test_small_numbers_dates_and_percentages_are_rules(self):
        masker = reader.Masker([], today=date(2027, 2, 1))
        for line in ['We allow 14 days after 3 months, at 25% from 1 January 2027.',
                     'Dates from 2027-01-01, 31.12.2026, 01/02/2027, 15-03-2027.',
                     'Counts of 123 or 125 people aged 18 or over work 7.5 hours.']:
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
        for sep in [' | ', '\t', '   ']:
            for header in [('Name', 'Bank', 'Amount'), ('A', 'B', 'C')]:
                table = '\n'.join(sep.join(row) for row in [header, ('tiva', '479102', '500'),
                                                          ('ali bin jovi', '893410', '600')])
                source, skipped = reader.screen_document(masker, table + '\n' + rule)
                self.assertTrue(skipped)
                self.assertEqual(source['safe'], rule)
        for text in ['Marti Meadow can help.', 'Use USD 1250.', 'Your contact is Laris in Human Resources.']:
            self.assertRegex(reader.screen_document(masker, text)[0]['safe'], reader._MASK)
        for text in ['Grade | Days\nA | 14\nB | 16', 'Start\tEnd\n08.00\t17.00\n09.00\t18.00']:
            source, skipped = reader.screen_document(masker, text)
            self.assertEqual((source['safe'], skipped), (text, []))

    def test_source_hints_and_csv(self):
        for title in ['Employee handbook', 'Nội quy nhân viên', 'Peraturan karyawan']:
            for suffix in ['docx', 'pdf', 'xlsx', 'txt']:
                text = 'Please check the new policy.'
                doc, skipped = reader.screen_document(reader.Masker([]), text, filename=title + '.' + suffix)
                self.assertEqual((doc['safe'], skipped), (text, []))
        for header in ['Ho va ten', 'CCCD', 'NAMA', 'NPWP', 'KTP', 'Rekening', 'Passport', 'ID', 'Gaji']:
            raw = (header + ',team\nRani,west').encode()
            text = reader.file_text(SimpleNamespace(name='Rows.csv', file_size=len(raw), raw=raw))
            doc, _ = reader.screen_document(reader.Masker([]), text, filename='Rows.csv')
            self.assertNotIn('Rani', (doc or {}).get('safe', ''))

    def test_known_variations(self):
        mask = reader.Masker(['Tika Nusa', 'Li Wu', 'Nguyễn Thị Mai', '范', 'Mai Hoa', 'Công Ty'])
        examples = ['Ti\u200bka Nu\u00adsa', 'Tika-\nNusa', 'TikaNusa', 'LiWu', 'T. Nusa', 'N. T. Mai',
                    'Nusa, Tika', '范', 'Mai Hoa', 'Li_Wu', 'Tika/Nusa']
        examples.extend('Li' + sep + 'Wu' for sep in ['.', '|', ';', ' ', '-', '_'])
        for name in examples:
            with self.subTest(name=name):
                safe, mapping = mask.prepare(name)
                self.assertRegex(safe, r'^\[person-\d+\]$')
                self.assertEqual(reader._quote_source(dict(text=name, safe=safe, mapping=mapping), safe), name)
        self.assertEqual(mask.clean('liwu@example.invalid'), '[email]')
        self.assertEqual(mask.clean('liwu.pdf'), '[file]')
        self.assertEqual(mask.clean('draftLiWu.pdf'), '[file]')
        self.assertEqual(mask.clean('năm năm và Công ty'), 'năm năm và Công ty')
        self.assertNotRegex(mask.clean('Salary\nLaris | Romi'), 'Laris|Romi')

    def test_connectors(self):
        masker = reader.Masker(['Li Wu', 'Mai Hoa'])
        for connector in ('bin', 'binti', 'bt', 'de', 'dela', 'de la', 'da', 'van', 's/o', 'd/o', 'a/l', 'a/p'):
            self.assertRegex(masker.clean('Li ' + connector + ' Wu'), r'^\[person-\d+\]$')
        for name in ('Nguyen Van Nam', 'Tran Hoa', 'Mai\nHoa', 'Tomo | Rani'):
            self.assertRegex(reader.Masker([]).clean(name), r'^\[name-\d+\]$')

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
                if phrase.casefold() in masker.given:
                    self.assertRegex(masker.clean(phrase), r'^\[name-\d+\]$')
                else:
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
        for value in ['FY2027', 'ISO27001', 'ABX-1083', 'X-104824', '108–245–394', '108‑245‑394', '108/245/394',
                      '108\u200b245\u200b394', "108'245'394"]:
            self.assertEqual(masker.clean(value), '[number]', value)
        for line in ['08.00 - 17.00', '2026-2027', '14days', '24hours',
                     '2027-03-15 00:00:00', '17/04/2027 16:00', '1 | 12\n2 | 13', 'a.' * 5000]:
            self.assertEqual(masker.clean(line), line)

    def test_follow_up_scope(self):
        masker = reader.Masker([])
        for line in ['Jam kerja 08.00 - 17.00?', 'What is Severance Pay?', 'Is Hari Raya Idul Fitri a holiday?']:
            self.assertEqual(reader.follow_up(masker, line), line)
        for line in ['Can you tell me what applies when Liro earns 3500 a month here?',
                     'Gaji karyawan saya Yali Rp. 850.000 per minggu, bagaimana dengan cuti?',
                     '[person-1] gets 925000 a month', 'Is this right for Mr. Rovi after 2 years of service?']:
            gated = reader.follow_up(masker, line)
            self.assertTrue(gated)
            self.assertNotRegex(gated, r'Liro|3500|Yali|850|925000|Rovi')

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
        masker = reader.Masker(['Kira'])
        self.assertNotIn('Kira', masker.clean('Your contact is Kira in Human Resources.'))
        self.assertIn('[word]', masker.clean('mbak nariko mikoru talaru'))

    def test_page_templates_use_only_known_words(self):
        # A template cannot see Number, String and friends: the page then fails to open.
        known = {'Object', 'Array', 'Math', 'Date', 'RegExp', 'NaN'}
        unknown = set()
        for path in sorted((ROOT / 'static/src').glob('*.xml')):
            for tag in ElementTree.parse(path).iter():
                for name, value in tag.attrib.items():
                    if name in ('t-name', 't-call', 't-ref', 't-model') or name.startswith('t-attf-'):
                        continue
                    if not (name.startswith('t-') or str(tag.tag)[:1].isupper()):
                        continue
                    plain = re.sub(r"'[^']*'|\"[^\"]*\"", "''", value)
                    words = re.findall(r'(?<![\w.$])([A-Z]\w*|parseInt|parseFloat|isNaN)\b', plain)
                    unknown.update((path.name, word) for word in words if word not in known)
        self.assertFalse(unknown)

    def test_style_math_is_quoted_for_the_server(self):
        text = (ROOT / 'static/src/setup.scss').read_text()
        unquoted = re.sub(r'unquote\("(?:[^"\\]|\\.)*"\)', '', text)
        self.assertNotRegex(unquoted, r'(?<![a-zA-Z0-9_-])(?:min|max|clamp)\s*\(')

    def test_card_and_admin_translations(self):
        calls = ast.walk(ast.parse((ROOT / 'models/payai.py').read_text()))
        strings = {c.args[0].value for c in calls if isinstance(c, ast.Call) and
                   getattr(c.func, 'attr', '') == '_' and isinstance(c.args[0], ast.Constant)}
        pay_calls = ast.walk(ast.parse((ROOT / 'models/pay_help.py').read_text()))
        strings.update(c.args[0].value for c in pay_calls if isinstance(c, ast.Call) and
                       getattr(c.func, 'attr', '') == '_' and isinstance(c.args[0], ast.Constant))
        strings.update(re.findall(r'_t\("([^"]+)"', (ROOT / 'static/src/pay_review.js').read_text()))
        for tag in ElementTree.parse(ROOT / 'static/src/pay_review.xml').iter():
            if tag.get('t-name') == 'pb_client_setup.PayHelp' or 'cs-payai' in tag.get('class', ''):
                strings.update(t.strip() for t in tag.itertext() if t.strip() and t.strip() != '·')
        strings.update(['We could not read the picture in %s.', 'Not read: %s (too long).', 'PayAI hid an amount. Please enter it yourself.',
                        'The file also mentions %s. Check this before you use it.',
                        'Your last read did not finish. Your answers are safe. Try again in a few minutes, or ask the Payobook team for help.',
                        'Not read: %s (this looks like a list of people or pay).',
                        'PayAI can explain this question. It cannot fill this kind of answer yet.',
                        'Do not upload staff lists or pay sheets here. PayAI skips them.'])
        controller = (ROOT / 'controllers/answers.py').read_text()
        labels = controller.split("data['ai_labels'] = dict(", 1)[1].split("data['payai_drafts_json']", 1)[0]
        strings.update(re.findall(r"request.env._\('([^']+)'\)", labels))
        for path, query in [('views/answers.xml', './/*[@data-payai]'),
                            ('views/requirements.xml', './/*[@id="replace_answer"]'),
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



class TestReadingGate(unittest.TestCase):
    def setUp(self):
        self.mask = reader.Masker([], today=date(2027, 2, 1))

    def test_private_examples(self):
        names = 'Suharto Kumar Wulandari Devi Siti Aminah Rajesh Tuấn Nguyen Hương Budi Price'.split()
        for name in names:
            for template in ['Signed by {}.', 'Dear {}, here is your contract.', 'Only {} has an exception.',
                             'Approved by\n{}', '{} | 4500 | 123-4-567890', 'Salary\n{}\n4500\nBank\n123-4-567890']:
                text = template.format(name)
                with self.subTest(text=text):
                    safe = self.mask.clean(text)
                    self.assertNotIn(name, safe)
                    self.assertNotRegex(reader._MASK.sub('', safe), r'\d')
                    for file in ('notes.pdf', 'table.xlsx'):
                        source, _ = reader.screen_document(self.mask, text, filename=file)
                        if source:
                            self.assertEqual(source['safe'], safe)
        for value in ['012-3-456789', '012 3 456789', '(012) 3 456789', 'W223-45-77', 'A123B456',
                      'Rp. 55', '9.5 LPA', '15tr', '4,5 juta', '45k', '123jt', '₹12', '15 lakh', '16 triệu']:
            with self.subTest(value=value):
                gated = reader.follow_up(self.mask, 'Does Kumar get overtime for ' + value + '?')
                self.assertTrue(gated)
                self.assertNotRegex(reader._MASK.sub('', gated), r'\d|Kumar')
                self.assertIsNone(reader.follow_up(self.mask, 'Kumar ' + value))
        self.assertEqual(reader.follow_up(reader.Masker([]), 'Kumar makes 3500 monthly, does he get overtime?'),
                         '[name-1] makes [number] monthly, does he get overtime?')
        line = 'Do we pay overtime on 1 January 2027?'
        self.assertEqual(reader.follow_up(self.mask, line), line)
        for text in ['Born 01/02/1998', 'Ngày sinh 1997-10-11', '15-09-2001 date of birth', 'Lahir 23 April 2000']:
            self.assertNotRegex(reader._MASK.sub('', self.mask.clean(text)), r'\d')
        for text in ['Siti\nAminah', 'Siti | Aminah', 'SITI AMINAH']:
            self.assertRegex(self.mask.clean(text), r'^\[name-\d+\]$')

    def test_tables_and_late_row(self):
        for table in ['Siti | 4567\nDevi | 5680', 'Key | Value\nSiti | 4578\nDevi | 7899',
                      'Kumar | Devi | Siti\n5421 | 4500 | 3670', 'Devi | Monday\nSiti | Tuesday',
                      'Siti\nKumar\nDevi\nSurya', 'Name\nSalary\nSiti\n9500\nKumar\n8500']:
            with self.subTest(table=table):
                for filename in ['plain.xlsx', 'plain.pdf']:
                    doc, omitted = reader.screen_document(self.mask, table, filename=filename)
                    self.assertFalse(doc)
                    self.assertTrue(omitted)
        table = 'Grade | Days\n' + 'A | 14\n' * 200 + 'Siti | 3456'
        doc, omitted = reader.screen_document(self.mask, table, filename='rules.xlsx')
        self.assertFalse(omitted)
        self.assertEqual(doc['safe'].count('A | 14'), 200)
        self.assertNotRegex(doc['safe'], 'Siti|3456')
        text = 'Kumar; 4567; 7899'
        self.assertTrue(reader.screen_document(self.mask, text)[0])

    def assert_readable(self, text, filename='guide.xlsx', places=()):
        doc, skipped = reader.screen_document(self.mask, text, places, filename)
        self.assertFalse(skipped, text)
        safe = reader._MASK.sub('', doc['safe'])
        self.assertGreaterEqual(len(reader._WORD.findall(safe)), .9 * len(reader._WORD.findall(text)), doc['safe'])
        self.assertEqual(re.findall(r'\d+', safe), re.findall(r'\d+', text), doc['safe'])

    def test_policy_tables(self):
        for n in (1, 2, 3, 4, 5, 6):
            for table in [
                    f'Service years | Days\n{n} | 14\n{n+1} | 16',
                    f'Grade | Leave days\nA | {n}\nB | {n+1}',
                    f'Notice period | Months\nPermanent | {n}\nTemporary | 1',
                    f'Job | Probation\nEngineer | {n} months\nOperator | 3 months',
                    f'Shift | Hours | Break\nMorning | 08:00-16:00 | {n} minutes',
                    f'Workday | Rest day | Public holiday\n1.5x | x{n} | 300%',
                    f'Clause 3.2.1 | Effective from\n{n}-month probation | 01/01/2027',
                    f'Ngày lễ | Số ngày\nTết Nguyên Đán | {n}\nQuốc Khánh | 2',
                    f'Hari Libur | Jumlah hari\nHari Raya Idul Fitri | {n}\nNyepi | 1',
                    f'Holiday | Days\nDeepavali | {n}\nChristmas Day | 1']:
                with self.subTest(table=table):
                    self.assert_readable(table)
        for amount in ('USD 5', 'Rp 7500', '10 triệu'):
            table = 'Late minutes | Deduction | Action\n15 | ' + amount + ' | Review\n30 | ' + amount + ' | Review'
            doc, skipped = reader.screen_document(self.mask, table, filename='rules.xlsx')
            self.assertFalse(skipped)
            self.assertEqual(doc['safe'], table.replace(amount, '[amount]'))
        for rule in ['1 May 2027', 'April 5, 2027', 'x1.5', '7.5 hours', '30-minute break', '14days', '6-month', '1.5x', 'x2', '3.2.1',
                     '00:15', '1-3 years', '366', '1900', '2100', '50%', '08.00 - 17.00']:
            self.assertEqual(self.mask.clean(rule), rule)

    def test_handbooks(self):
        books = [
            ('Employee handbook',
             'Annual leave starts at 14 days.\nAfter 3 years of service, staff receive 16 days.\n'
             'Saturdays and Sundays are rest days. Jury service and volunteering need approval.\n'
             'The first shift starts at 7am and ends at 4pm. Overtime pay is 1.5 times the usual rate.'),
            ('Nội quy nhân viên',
             'Người lao động được nghỉ 12 ngày mỗi năm.\nSau 5 năm làm việc được thêm 1 ngày.\n'
             'Nhân sự làm việc từ 7h30 đến 17h. Bảo vệ bắt đầu lúc 08h00.\n'
             'Làm thêm giờ được trả lương 2 lần. Nghỉ ốm phải có giấy chứng nhận.'),
            ('Peraturan karyawan',
             'Karyawan mendapat cuti tahunan 12 hari setelah 12 bulan bekerja.\n'
             'Jam kerja dari 08:00 sampai 17:00 WIB. Upah lembur 2 kali upah biasa.\n'
             'Cuti sakit wajib melampirkan surat dokter. Cuti khitanan dan baptis 2 hari.'),
            ('Leave policy',
             'Employees receive 15 days of privilege leave.\nGratuity applies after 5 years of service.\n'
             'EL may be encashed. CL and SL cannot be clubbed. Leave may be availed after 3 months.\n'
             'The leave year starts on 1st April. Ugadi is a gazetted holiday.'),
            ('Work rules',
             'EPF and SOCSO contributions apply each month.\nOvertime on a rest day is paid at 200%.\n'
             'The outlet is open from 8.30am to 5.30pm. Staff work 7am-4pm on Saturdays.\n'
             'Public holidays include the birthday of the Agong. Pay 2.0 times the usual rate.'),
            ('Staff handbook',
             'CPF payments are due each month.\nStaff get 2 days of childcare leave each year.\n'
             'Citizens on reservist duty must notify HR within 3 days. NS leave is paid.\n'
             'Outpatient sick leave is 14 days. The company pays SDL and MediSave by GIRO.')]
        for title, rule in books:
            data = BytesIO()
            with ZipFile(data, 'w') as archive:
                body = rule.replace('\n', '</w:t><w:br/><w:t>')
                archive.writestr('word/document.xml', '<w:p xmlns:w="urn:sample"><w:t>' + body + '</w:t></w:p>')
            for suffix in ('.docx', '.pdf'):
                with self.subTest(title=title, suffix=suffix):
                    page = SimpleNamespace(extract_text=lambda: rule)
                    pdf = SimpleNamespace(PdfReader=lambda _: SimpleNamespace(pages=[page]))
                    file = SimpleNamespace(file_size=data.tell(), name=title + suffix, raw=data.getvalue())
                    places = []
                    with patch.dict(sys.modules, {'PyPDF2': pdf}):
                        text = reader.file_text(file, places)
                    self.assertEqual(text, rule)
                    self.assert_readable(text, file.name, places)

    def test_dictionary_build_and_given_names(self):
        builder = load('build_words', ROOT / 'tools/build_reading_words.py')
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / 'sample/i18n'
            path.mkdir(parents=True)
            for lang, word in [('vi_VN', 'tím'), ('id_ID', 'belajar')]:
                po = polib.POFile()
                po.append(polib.POEntry(msgid='Mixed <b>orchards</b> %(privatekey)s su-983 '
                                       'https://linkword.invalid emailword@example.invalid x',
                                       msgstr='Upperword ' + word))
                second = root / 'another/i18n'
                second.mkdir(parents=True, exist_ok=True)
                po.append(polib.POEntry(msgid='Lương năm quý định', msgstr='lương năm quý định'))
                po.save(str(second / (lang + '.po')))
                po.append(polib.POEntry(msgid='cedarworkshop samplehandle', msgstr='mẫu cedarworkshop'))
                po.save(str(path / (lang + '.po')))
                builder.build(root, root)
                values = (root / ('words_' + lang[:2] + '.txt')).read_text().splitlines()
                self.assertIn(word, values)
                self.assertNotIn('upperword', values)
                self.assertNotIn('cedarworkshop', values)
                if lang == 'id_ID':
                    self.assertNotIn('lương', values)
            en = (root / 'words_en.txt').read_text().splitlines()
            self.assertEqual(en, sorted(set(en)))
            self.assertIn('orchards', en)
            self.assertFalse(set(en) & set('cedarworkshop samplehandle lương năm quý định'.split()))
            self.assertFalse(set(en) & set('mixed privatekey linkword emailword x su'.split()))
        self.assertGreaterEqual(len(self.mask.given), 400)
        for name in self.mask.given:
            for form in (name.capitalize(), name.upper()):
                if name in reader._DUAL:
                    self.assertEqual(self.mask.clean(form), form)
                    self.assertNotIn(form, self.mask.clean('Name | Role\n' + form + ' | Staff'))
                else:
                    self.assertRegex(self.mask.clean(form), r'^\[name-\d+\]$', form)

    def test_names_in_short_cells_and_policy_headings(self):
        for name in ('Bank', 'Film', 'Học', 'Định'):
            self.assertEqual(self.mask.clean(name), name)
            for text in [name + ' | 1234', 'Review | ' + name + ' North', 'Kumar ' + name, name + ' Budi']:
                self.assertNotIn(name, self.mask.clean(text))
        for text in ('Bank transfers are due every Friday.', 'Film and training', 'Học và làm việc', 'Quy Định'):
            self.assertEqual(self.mask.clean(text), text)
        for name in ('Trương', 'Nguyệt', 'Ninh', 'Ang', 'Neo', 'Pearl', 'Cherry', 'Kasih', 'Cinta', 'Aurora', 'Isabela'):
            self.assertRegex(self.mask.clean(name), r'^\[name-\d+\]$')

    def test_two_hundred_staff_rows(self):
        names = sorted(self.mask.given)
        rows = ['Name | Department | Service']
        for i in range(200):
            parts = [names[(i * 37 + offset) % len(names)].capitalize() for offset in (0, 7, 11)]
            rows.append(' '.join(parts) + ' | Finance | 5')
        text = '\n'.join(rows)
        safe, mapping = self.mask.prepare(text)
        self.assertEqual(len(safe.splitlines()), 201)
        for row in safe.splitlines()[1:]:
            self.assertRegex(row, r'^\[name-\d+\] \| Finance \| 5$')
        self.assertEqual(reader._quote_source(dict(text=text, safe=safe, mapping=mapping), safe.splitlines()[1]), rows[1])

    def test_names_next_to_places_and_holidays(self):
        for location in ('Hải Dương', 'Hà Giang', 'Quốc Khánh', 'Chiang Mai', 'New Delhi', 'Deepavali'):
            self.assertEqual(self.mask.clean(location), location)
            for name in ('Trần', 'Ninh', 'Kumar', 'Taviro', '[name-2]', '[person-3]'):
                for text in (name + ' ' + location, location + ' ' + name):
                    with self.subTest(text=text):
                        self.assertNotIn(location, self.mask.clean(text))
        for title in ('Ông', 'Chị', 'Anh', 'Bà'):
            text = title + ' Hải Dương duyệt đơn'
            self.assertNotIn('Hải Dương', self.mask.clean(text))
        for name in ('Lành', 'Bạch', 'Nghiêm', 'Lập', 'Cầm', 'Quản', 'Mạch', 'Nông'):
            self.assertNotIn(name, self.mask.clean(name + ' xin nghỉ'))

    def test_names_on_file_come_first(self):
        mask = reader.Masker(['Hà Giang', 'Trần Nguyệt', 'Daily Review', 'Công Ty', 'Nam Nam'])
        for text in ['Hà Giang duyệt đơn', 'Nguyệt duyệt đơn', 'Daily leave']:
            self.assertRegex(mask.clean(text), r'^\[person-\d+\] ')
        self.assertEqual(mask.clean('năm năm và Công ty'), 'năm năm và Công ty')

    def test_company_vocabulary_cannot_whitelist_a_name(self):
        mask = reader.Masker([], ['Cabang Suharto', 'Driver Kumar', 'Finance Taviro', 'Office Pearl', 'Chiang Mai'])
        for word in ['Suharto', 'Kumar', 'Taviro', 'Pearl']:
            self.assertNotIn(word, mask.clean('Cabang Suharto, Driver Kumar, Finance Taviro, Office Pearl'))
        self.assertEqual(mask.clean('Chiang Mai'), 'Chiang Mai')

    def test_local_times_and_multipliers(self):
        for value in [*(f'0{n}' for n in range(1, 10)), '2.0', '7h30', '08h00', '17h', '07h30-17h',
                      '8.30am', '7am-4pm', '8.30am to 5.30pm', 'Pay 2 times', 'pay 2 x', 'Lương 2 lần',
                      'gaji 2 kali', 'Pay 1.5 times', 'pay 2.0 x']:
            self.assertEqual(self.mask.clean(value), value)
        for value in ('01', '7h30', '17h', '2.0'):
            self.assertNotIn(value, self.mask.clean('Account ' + value))
        self.assertIn('[amount]', self.mask.clean('Pay 2 dollars'))

    def test_multiline_policy_text(self):
        lines = ['Loại | Số ngày', 'Nghỉ cưới | 4', 'Kết hôn | 2', 'Nghỉ ốm | 18']
        for separator in ['\n', '\r\n']:
            text = separator.join(lines)
            self.assertEqual(self.mask.clean(text), text)
        rules = 'Hệ số\nTăng ca 175%\nNgày thường 125%\nTrả 80% lương'
        self.assertEqual(self.mask.clean(rules), rules)
        self.assertNotIn('Trả', self.mask.clean('kiểm tra Trả'))
        for filename in ('policy.pdf', 'policy.xlsx'):
            doc, skipped = reader.screen_document(self.mask, '\n'.join(lines), filename=filename)
            self.assertFalse(skipped)
            self.assertEqual(doc['safe'], '\n'.join(lines))

    def test_leave_categories_keep_their_own_rows(self):
        for label in ('Birthday leave', 'Birth of a child', 'Nghỉ sinh con', 'Sinh nhật', 'Kelahiran anak'):
            text = 'Leave | Days\nMedical leave | 18\n%s | 2\nSick leave | 9\nMarriage leave | 5' % label
            with self.subTest(label=label):
                doc, skipped = reader.screen_document(self.mask, text, filename='benefits.xlsx')
                self.assertFalse(skipped)
                self.assertEqual(doc['safe'], text)
        for text in ('Nghỉ sinh 5 tháng', 'Cuti kelahiran anak 4 hari', 'Birthday leave is 2 days.',
                     'Sau sinh 8 tuần', 'After birth 5 days'):
            self.assertEqual(self.mask.clean(text), text)

    def test_private_dates_and_ages_keep_their_masks(self):
        for text in ['Born 8 October', 'sinh 23/11/1988', 'umur 29 tahun', 'Birthday: 21 days',
                     'Age: 43 years', 'Cuti | Tanggal lahir 16/05/2001', 'Leave for a child born 9 May',
                     'Nghỉ | Ngày sinh 11/05/1992', 'Leave | Birthday: 25 days']:
            with self.subTest(text=text):
                safe, mapping = self.mask.prepare(text)
                self.assertNotRegex(reader._MASK.sub('', safe), r'\d')
                self.assertIn('[number]', safe)
                self.assertEqual(reader._quote_source(dict(safe=safe, mapping=mapping, text=text), safe), text)

    def test_short_birth_headings_and_manager_word(self):
        for heading in ('D.O.B', 'Birthdate', 'Ulang tahun', 'TTL'):
            with self.subTest(heading=heading):
                table = 'Child | ' + heading + ' | Plan\nLan | 09/04/2020 | Basic'
                self.assertNotIn('2020', self.mask.clean(table))
        self.assertEqual(self.mask.clean('Cuti ulang tahun | 1'), 'Cuti ulang tahun | 1')
        self.assertEqual(self.mask.clean('Đến 3 ngày | Quản lý'), 'Đến 3 ngày | Quản lý')

    def test_age_limits_and_working_time(self):
        for line, numbers in [('Trẻ dưới 6 tuổi được nghỉ 13 ngày', ['6', '13']),
                              ('Trẻ dưới 6 tuổi được nghỉ 3 tuần', ['6', '3']),
                              ('Workers under 17 years of age work 6 hours.', ['17', '6']),
                              ('Under the age of 16, allow 35 minutes.', ['16', '35']),
                              ('The retirement age is 62.', ['62']),
                              ('Usia pensiun 57 tahun', ['57']),
                              ('Age: 6 days', []),
                              ('Age: 36 years, leave is 9 days.', ['9']),
                              ('Staff aged 28 years old work 7 hours.', ['7'])]:
            with self.subTest(line=line):
                self.assertEqual(re.findall(r'\d+', reader._MASK.sub('', self.mask.clean(line))), numbers)

    def test_calendar_cutoff_and_local_proof(self):
        for value in ('31/12/2013', '12/31/2013', '2013-12-31', '30.11.1996', '1996/9/5',
                      '4th of June, 1996', 'September 2nd, 1996', '21 Sep. 1996', '1996-Oct-09',
                      '8 Agustus 1996', '2 tháng 9 năm 1996', '03-Des-96', '06/04/96'):
            with self.subTest(value=value):
                text = 'The law took effect on ' + value + '.'
                safe, mapping = self.mask.prepare(text)
                self.assertIn(' [number].', safe)
                self.assertNotRegex(reader._MASK.sub('', safe), r'\d')
                self.assertEqual(reader._quote_source(dict(text=text, safe=safe, mapping=mapping), safe), text)
        for value in ('01/01/2014', '2014-01-01', '1 January 2014', 'January 1, 2014', '8.30 - 17.30'):
            self.assertEqual(self.mask.clean(value), value)
        self.assertEqual(reader.prepare('01/01/2014', [], today=date(2028, 1, 1))[0], '[number]')
        self.assertEqual(self.mask.clean('2009'), '2009')

    def test_leave_columns_with_mixed_values(self):
        for label in ('Sinh nhật', 'Birthday leave', 'Ngày sinh con', 'Tanggal lahir anak'):
            for sep in (' | ', '\t', '   '):
                table = '\n'.join('Staff' + sep + value + sep + 'Work' for value in
                                  (label, '2025', 'April 8', '09/04', '2019-04-09', '6', '11 days'))
                with self.subTest(label=label, sep=sep):
                    safe, mapping = self.mask.prepare(table)
                    self.assertEqual([line.split(sep)[1] for line in safe.splitlines()[1:]],
                                     ['[number]'] * 4 + ['6', '11 days'])
                    self.assertEqual(reader._quote_source(dict(text=table, safe=safe, mapping=mapping), safe), table)
            self.assertTrue(self.mask.clean(label + '\n2025\n3').endswith('\n[number]\n3'))

    def test_dates_in_office_documents(self):
        rows = [('Department', 'Birthday leave', 'Hours'), ('Sales', '2023-06-29', '7'),
                ('Training', '26 July 1994', '8'), ('Finance', '3', '9')]
        book = Workbook()
        for row in rows:
            book.active.append(row)
        book.active['B2'] = date(2023, 6, 29)
        excel = BytesIO()
        book.save(excel)
        word = BytesIO()
        with ZipFile(word, 'w') as archive:
            body = ''.join('<w:tr>' + ''.join('<w:tc><w:t>' + cell + '</w:t></w:tc>' for cell in row)
                           + '</w:tr>' for row in rows)
            archive.writestr('word/document.xml', '<w:tbl xmlns:w="urn:sample">' + body + '</w:tbl>')
        page = SimpleNamespace(extract_text=lambda: 'Sales\n2011-06-29\n7\nTraining\n26 July 1994\n8\nFinance\n3\n9')
        pdf = SimpleNamespace(PdfReader=lambda _: SimpleNamespace(pages=[page]))
        for ext, data in [('xlsx', excel.getvalue()), ('docx', word.getvalue()), ('pdf', b'')]:
            with self.subTest(ext=ext), patch.dict(sys.modules, {'PyPDF2': pdf}):
                file = SimpleNamespace(name='Benefits.' + ext, file_size=len(data), raw=data)
                places = []
                text = reader.file_text(file, places)
                self.assertIn('2011' if ext == 'pdf' else '2023', text)
                self.assertIn('1994', text)
                doc, skipped = reader.screen_document(self.mask, text, places, file.name)
                self.assertFalse(skipped)
                self.assertEqual(doc['safe'].count('[number]'), 2)
                self.assertEqual(re.findall(r'\d+', doc['safe']), ['7', '8', '3', '9'])
                self.assertEqual(reader._quote_source(doc, doc['safe']), text)

    def test_table_labels_and_sentence_openings(self):
        for text in ['Job level | First name | First approver', 'New staff | Bank holiday | Max days',
                     'Jenis cuti | Hari\nCuti sakit | 8', 'Nhân viên có thể nghỉ.', 'Ai duyệt đơn?',
                     'Thu nhập mỗi tháng', 'Trường hợp đặc biệt', 'Bảo hiểm y tế', 'Công đoàn phí',
                     'An toàn lao động', 'Tết được nghỉ', 'May I request a day off?', 'Will I get paid?',
                     'Cashier | Chef | Teacher', 'Kalau', 'chị và bà', 'ông', 'crew', 'MC', 'resign',
                     'mothers and fathers', 'petrol', 'Ramadan']:
            with self.subTest(text=text):
                self.assertEqual(self.mask.clean(text), text)
        self.assertNotIn('Hari', self.mask.clean('Name | Hours\nHari | 9'))
        self.assertNotIn('Hari', self.mask.clean('Hari | Kumar'))
        self.assertNotIn('Ai', self.mask.clean('Ai | 9'))
        self.assertNotIn('Hari', reader.Masker(['Hari']).clean('Jenis cuti | Hari'))

    def test_birth_columns(self):
        dates = self.mask.clean('Date of birth\n2000-01-01\nApril 5, 1998\n2002')
        self.assertEqual(dates.count('[number]'), 3)
        self.assertNotRegex(dates, r'\d')
        for header in ['Date of birth', 'DOB', 'Ngày sinh', 'Tanggal lahir']:
            for sep in [' | ', '\t', '   ']:
                text = '\n'.join(sep.join(row) for row in [('Grade', header, 'Days'), ('G1', '2001-04-15', '14'),
                                                           ('G2', '07', '16'), ('G3', 'April 2, 1997', '18'),
                                                           ('G4', 'March', '19')])
                safe, mapping = self.mask.prepare(text)
                self.assertNotRegex(safe, '2001|07|April|1997|March')
                self.assertIn('G2' + sep + '[number]' + sep + '16', safe)
                self.assertEqual(reader._quote_source(dict(safe=safe, mapping=mapping, text=text), safe), text)

    def test_keys_and_construction(self):
        raw = {'Nguyệt': {'cedarbranch': 'Kumar', '4829173': 'Leave'}}
        checked = self.mask.clean(raw)
        self.assertNotRegex(str(checked), 'Nguyệt|cedarbranch|Kumar|4829173')
        for constructor, args in [(reader._Checked, ('raw',)), (reader._Checked, ('raw', None)),
                                  (reader.ReadingRequest, (self.mask, 'Read', raw))]:
            with self.assertRaises(TypeError):
                constructor(*args)
        request = self.mask.request('Read', dict(sources={'document_1': 'Kumar'}, targets={
            'question_1': {'choice': {'option_1': 'Weekly'}}}, follow_up='Ask Budi to approve.'))
        body = json.loads(request[1]['content'])
        self.assertEqual(body['targets']['question_1']['choice']['option_1'], 'Weekly')
        self.assertNotIn('Kumar', body['sources']['document_1'])
        self.assertNotIn('Budi', body['follow_up'])

    def test_policy_terms_and_grades(self):
        words = ('Saturdays Sundays mile Jury volunteering encashed clubbed availed gazetted citizens reservist '
                 'outlet outpatient EL CL SL LOP SP PCB NS AWS SDL GIRO MediSave WIB HRD STT Chương nhọc '
                 'khitanan baptis mertua Lebaran Ugadi Agong')
        for value in [*words.split(), 'Nhân sự', 'Bảo vệ', 'Tahun Baru Masehi', 'Hari Suci Nyepi',
                      'Wafat Yesus Kristus', 'Hari Lahir Pancasila', 'Araw ng Kagitingan', "employee's",
                      'worker’s leave', '1st April']:
            self.assertEqual(self.mask.clean(value), value)
        for n in range(1, 21):
            for text in (f'grade G{n}', f'G{n} | 14', f'Office | A{n}'):
                self.assertEqual(self.mask.clean(text), text)
        for code in ['G1', 'A15', 'G100 | 14', 'grade XY10']:
            self.assertIn('[number]', self.mask.clean(code))

    def test_own_words_and_evidence(self):
        text = 'Please ask Kumar to approve first. Then ask Wulandari for a final check.'
        safe, mapping = self.mask.prepare(text)
        req = self.mask.request('Read', dict(sources=dict(words=safe)))
        self.assertNotRegex(req[1]['content'], 'Kumar|Wulandari')
        self.assertEqual(self.mask.clean('Kumar'), '[name-1]')
        source = dict(text=text, safe=safe, mapping=mapping)
        for excerpt in ['Please ask [name-1] to approve first.', 'Please ask Kumar to approve first.']:
            item = dict(source='words', quote=excerpt, kind='draft', topic='approval', statement='Ask [name-1].')
            row, = reader.validated(json.dumps(dict(requirements=[item])), {'words': source})
            self.assertEqual(reader.restore_deep(['[name-1]', '[name-2]'], row['quoted_names']), ['Kumar', '[name-2]'])
        for value in ['Kumar', 'zzzwxyz', 'USD 3500', 'X2B', '98765', 'data.pdf', 'https://example.invalid']:
            text = 'Please send the policy to ' + value
            safe, mapping = self.mask.prepare(text)
            data = dict(text=text, safe=safe, mapping=mapping)
            self.assertEqual(reader._quote_source(data, safe), text)
            self.assertEqual(reader._quote_source(data, text), text)
            self.assertIsNone(reader._quote_source(data, safe[:-1]))
            self.assertIsNone(reader._quote_source(data, safe.replace('policy', 'policies')))

    def test_request_boundary(self):
        callers = set()
        for filename in ('reading', 'payai', 'pay_help'):
            tree = ast.parse((ROOT / 'models' / (filename + '.py')).read_text())
            for fn in (n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)):
                if fn.name == '_request_reading':
                    scope = dict(ReadingRequest=reader.ReadingRequest)
                    exec(compile(ast.Module([fn], []), '<boundary>', 'exec'), scope)
                    for raw in ('raw', [dict(role='user', content='raw')], {'text': 'raw'}):
                        with self.assertRaises(TypeError):
                            scope[fn.name](None, None, raw)
                calls = [n for n in ast.walk(fn) if isinstance(n, ast.Call)]
                for call in calls:
                    if getattr(call.func, 'attr', '') == '_payai_call':
                        callers.add(fn.name)
                        self.assertEqual(call.args[3].id, 'messages')
                        owner, method = ('ReadingRequest', 'for_pay') if filename == 'pay_help' else ('masker', 'request')
                        self.assertTrue(any(isinstance(n, ast.Assign) and getattr(n.targets[0], 'id', '') == 'messages'
                                            and getattr(n.value.func, 'attr', '') == method
                                            and getattr(n.value.func.value, 'id', '') == owner
                                            for n in ast.walk(fn) if isinstance(getattr(n, 'value', None), ast.Call)))
        self.assertEqual(callers, {'_read_collection', '_read_pack_words', '_payai_explain', '_pay_help_request'})


class TestFillProof(unittest.TestCase):
    def test_missing_rule_numbers(self):
        quotes = ['3. For 12 to 35 minutes, check the extra time.', 'Allow 35 minutes or 2.5 hours.']
        proposal = {'rows': [{'from': 12, 'id': 35, 'name': '2,5 hours'}]}
        self.assertEqual(fill.missing_numbers(quotes, proposal), ['35'])
        self.assertEqual(fill.missing_numbers(quotes, {'words': '12 minutes'}), ['35', '2.5'])
        self.assertEqual(fill.missing_numbers(quotes, {'words': '12–35 minutes, 2.50 hours'}), [])
        self.assertEqual(fill.missing_numbers(['Allow 5 days.'], {'words': '15 days'}), ['5'])

    def test_ignore_numbering_but_keep_rule_limits(self):
        quotes = ['Page 6 of 10\nSection 4.2 Leave\n4.3 Paid leave\n1) Allow 5 days.\n(2) Allow 8 days.',
                  'Trang 9/12\nĐiều 7. Nghỉ 5 ngày.', 'Halaman 4 dari 7\nBab 3\n2.1. Cuti 8 hari.']
        self.assertEqual(fill.missing_numbers(quotes, {'days': [5, 8]}), [])
        self.assertEqual(fill.missing_numbers(['2.5 hours per day. 10% extra.'], {'rate': 10}), ['2.5'])

    def shape(self, name='', **attrs):
        shape = object.__new__(fill.Fill)
        shape.pack = SimpleNamespace(name=name, supported=lambda *args: True,
                                     from_answer=lambda value: value, draft=lambda value: value) if name else None
        shape.question = SimpleNamespace(_clean_answer=lambda value: value)
        shape.__dict__.update(attrs)
        return shape

    def test_rates(self):
        labels = {'Workday': 'normal', 'Rest day': 'rest_day', 'Public holiday': 'holiday'}
        shape = self.shape('rule_rates', keys=labels, public=labels)
        raw = dict(zip(labels, (150, 200, 300)))
        for quote in ['Working day | Rest day | Public holiday\n150% / 200% / 300%', 'Workday 150%, rest day 200%, public holiday 300%.',
                      'Workday | Rest day | Public holiday\n150% / 200% / 300%',
                      'Weekdays 150%; weekends 200%; holidays 300%.']:
            self.assertTrue(shape.decode(raw, quote), quote)
        for quote in ['Workday pay is 150%.', '150% / 200% / 300%',
                      'Rest day | Workday | Public holiday\n150% / 200% / 300%',
                      'Workday is 150%. Rest day and holiday are not 200% / 300%.']:
            self.assertFalse(shape.decode(raw, quote), quote)
        self.assertFalse(shape.decode(dict.fromkeys(labels, 150), 'Workday pay is 150%.'))

    def test_hours_and_lists(self):
        labels = dict(Before='before', After='after')
        shape = self.shape('rule_clock_window', keys=labels, public=labels)
        raw = dict(Before=1, After=2)
        self.assertTrue(shape.decode(raw, 'Allow 1 hour before and 2 hours after.'))
        for text in ['Allow 2 hours before and 1 hour after.', 'Allow 1 minute before and 2 hours after.',
                     'Allow 1 hour before. Wait for 2 hours.']:
            self.assertFalse(shape.decode(raw, text))
        shape = self.shape(keys=dict(Grade='0', Days='1'), public={'rows': []})
        row = dict(Grade='A', Days='14')
        text = 'Grade A | 14 days\nGrade B | 16 days'
        self.assertTrue(shape.decode(dict(rows=[row]), text))
        for rows in [[row, row], [dict(row, Days='16')], [dict(row, Days='4')]]:
            self.assertFalse(shape.decode(dict(rows=rows), text))

    def test_kind_and_steps(self):
        shape = self.shape('leave_service_steps', field='steps', label='Service', kinds={'Leave': 17},
                           aliases={17: {'Annual leave', 'Cuti tahunan', 'Nghỉ phép năm'}, 18: {'Sick leave'}},
                           keys=dict(Years='years', Days='days'), public=dict(kind={}, Service=[]))
        row = dict(Years=3, Days=2)
        text = 'Cuti tahunan | 3 years | 2 days\nSick leave | 5 years | 4 days'
        self.assertTrue(shape.decode(dict(kind='Leave', Service=[row]), text))
        for rows in [[row, row], [dict(Years=2, Days=3)], [dict(Years=5, Days=4)], [dict(Years=3, Days=4)]]:
            self.assertFalse(shape.decode(dict(kind='Leave', Service=rows), text))
        self.assertFalse(shape.decode(dict(kind='Leave', Service=[row]), 'Annual leave after 3 years. Add 2 days.'))

    def test_service_units_and_continuation(self):
        shape = self.shape('leave_service_steps', field='steps', label='Service', kinds={'Leave': 17},
                           aliases={17: {'Annual leave'}, 18: {'Other leave'}},
                           keys=dict(Years='years', Days='days'), public=dict(kind={}, Service=[]))
        def draft(years, days):
            return dict(kind='Leave', Service=[dict(Years=years, Days=days)])
        for quote in ['Annual leave adds 2 extra days after 5 years.', 'Annual leave needs 2 forms and 5 days.']:
            self.assertFalse(shape.decode(draft(2, 5), quote))
        for quote in ['Annual leave adds 2 extra days after 5 years.', 'Annual leave 5 năm thêm 2 ngày.',
                      'Annual leave 2 hari setelah 5 tahun.']:
            self.assertTrue(shape.decode(draft(5, 2), quote))
        schedule = draft(3, 1)
        schedule['Service'].append(dict(Years=5, Days=2))
        quote = 'Annual leave adds 1 extra day after 3 years; 2 extra days after 5 years.'
        self.assertTrue(shape.decode(schedule, quote))
        self.assertFalse(shape.decode(schedule, quote.replace(';', '; Other leave')))

    def test_annual_days_and_notice(self):
        shape = self.shape('leave_allowance', field='days_per_year', label='Days each year', kinds={'Leave': 1},
                           aliases={1: {'Annual leave', 'Cuti tahunan'}}, public={'kind': {}, 'Days each year': {}})
        for quote in ['Annual leave must be asked 7 days before.', 'Annual leave needs 7 days of notice.',
                      'Annual leave has up to 7 days carried over.']:
            self.assertFalse(shape.decode({'kind': 'Leave', 'Days each year': 7}, quote))
        for quote, days in [('Annual leave is 14 days a year, after 3 months.', 14),
                            ('Cuti tahunan 12 hari setelah 12 bulan bekerja.', 12)]:
            self.assertTrue(shape.decode({'kind': 'Leave', 'Days each year': days}, quote))
            self.assertFalse(shape.decode({'kind': 'Leave', 'Days each year': 3}, quote))

    def test_allowance_evidence(self):
        shape = self.shape('leave_allowance', field='days_per_year', label='Days each year',
                           kinds={'Annual leave': 11}, aliases={11: {'Annual leave', 'Nghỉ phép năm', 'Cuti tahunan'}},
                           public={'kind': {}, 'Days each year': {}})
        def check(quote, days):
            return shape.decode({'kind': 'Annual leave', 'Days each year': days}, quote)

        for quote in ['Category | Days\nAnnual leave | 17', 'Annual leave: 17',
                      'Annual leave is 17 working days per year.', 'Loại | Ngày\nNghỉ phép năm | 17',
                      'Jenis | Hari\nCuti tahunan | 17', 'Annual leave gives 17 days a year after 4 months.']:
            with self.subTest(quote=quote):
                self.assertEqual(check(quote, 17), {'kinds': [{'id': 11, 'days_per_year': 17}]})
                self.assertFalse(check(quote, 4))
        for quote in ['Annual leave must be confirmed 9 days before departure.',
                      'Annual leave: 9 days carried over.', 'Annual leave accrues at 9 days per month.',
                      'Cuti tahunan 9 hari per bulan.', 'Nghỉ phép năm 9 ngày mỗi tháng.',
                      'Annual leave starts after 9 months.', 'Annual leave starts after 9 years.',
                      'Annual leave requests take 9 days to process.', 'Annual leave goes up by 9 days after 4 months.',
                      'Annual leave increases by 9 days after 6 years.']:
            with self.subTest(quote=quote):
                self.assertFalse(check(quote, 9))

    def test_annual_totals_in_tables(self):
        shape = self.shape('leave_allowance', field='days_per_year', label='Days',
                           kinds={'Annual leave': 11}, aliases={11: {'Annual leave', 'Nghỉ phép năm', 'Cuti tahunan'}},
                           public={'kind': {}, 'Days': {}})
        raw = dict(kind='Annual leave', Days=16)
        for heading, row in [('Category | Days | Notes', 'Annual leave | 16 | Paid'),
                             ('Loại | Ngày | Ghi chú', 'Nghỉ phép năm | 16 | Có lương'),
                             ('Jenis | Hari | Catatan', 'Cuti tahunan | 16 | Dibayar')]:
            with self.subTest(row=row):
                quote = heading + '\n' + row
                self.assertEqual(shape.decode(raw, quote), dict(kinds=[dict(id=11, days_per_year=16)]))
                self.assertFalse(shape.decode(dict(raw, Days=6), quote))
        for quote in ['Annual leave: refer to paragraph 16', 'Annual leave | 16 forms | Paid',
                      'Annual leave | see rule 16 | Paid', 'Annual leave 16',
                      'Type | Days per month | Notes\nAnnual leave | 16 | Paid',
                      'Loại | Ngày mỗi tháng\nNghỉ phép năm | 16',
                      'Jenis | Hari per bulan\nCuti tahunan | 16',
                      'Annual leave longer than 16 days must be confirmed.',
                      'Annual leave of more than 16 days must be confirmed.',
                      'Annual leave over 16 days needs a letter.',
                      'Annual leave and unpaid leave | 16 | Staff']:
            with self.subTest(quote=quote):
                self.assertFalse(shape.decode(raw, quote))

    def test_leave_options_match_the_request(self):
        kinds = {'Annual leave': 4, 'Arborlake break': 6}
        public = {'kind': {'options': list(kinds)}, 'Days': {'type': 'number'}}
        shape = self.shape('leave_allowance', field='days_per_year', label='Days', kinds=kinds,
                           aliases={key: {label} for label, key in kinds.items()}, public=public)
        shape.question.name = 'How many days are allowed?'
        mask = reader.Masker([])
        text = 'Leave | Days\nAnnual leave | 16'
        safe, mapping = mask.prepare(text)
        body = shape.request('English', {'document_1': safe}, mask)
        sent = json.loads(mask.request(fill.INSTRUCTIONS, body)[1]['content'])
        self.assertEqual(sent['format']['kind']['options'], ['Annual leave'])
        self.assertNotIn('Arborlake', str(sent))
        self.assertEqual(shape.public['kind']['options'], list(kinds))
        self.assertFalse(shape.decode(dict(kind='Arborlake break', Days=16), 'Arborlake break | 16',
                                      offered=sent['format']))
        item = dict(kind='draft', source='document_1', quote=safe, statement='Check the allowance.',
                    topic='leave', payload=dict(kind='Annual leave', Days=16))
        row, = reader.validated(json.dumps(dict(requirements=[item])),
                                {'document_1': dict(safe=safe, mapping=mapping, text=text)})
        self.assertTrue(shape.decode(row['payload'], row['quote'], offered=sent['format']))
        self.assertIsNone(shape.request('English', {}, reader.Masker(['Annual leave'])))

    def test_pay_frequency_for_one_group(self):
        shape = self.shape(options={'Monthly': 'month', 'Weekly': 'week'}, public={'choice': {}})
        for text in ('Permanent employees receive their pay monthly.', 'All staff and workers receive pay monthly.'):
            self.assertEqual(shape.decode(dict(choice='Monthly'), text), dict(choice='month'))
        for text in ('Permanent workers are paid monthly, temporary workers weekly.',
                     'Managers are paid monthly. Contractors have another rule.'):
            self.assertFalse(shape.decode(dict(choice='Monthly'), text))

    def test_service_schedule_punctuation(self):
        shape = self.shape('leave_service_steps', field='steps', label='Service', kinds={'Leave': 17},
                           aliases={17: {'Annual leave'}, 18: {'Unpaid leave'}},
                           keys=dict(Years='years', Days='days'), public=dict(kind={}, Service=[]))
        raw = dict(kind='Leave', Service=[dict(Years=4, Days=2), dict(Years=8, Days=3)])
        text = 'Annual leave adds 2 extra days after 4 years, 3 extra days after 8 years.'
        self.assertTrue(shape.decode(raw, text))
        for bad in [text.replace('8 years', '8 months'), text.replace(', ', ', Unpaid leave '),
                    text.replace('3 extra', '4 extra'), text.replace(', ', '. ')]:
            self.assertFalse(shape.decode(raw, bad))
        half = dict(kind='Leave', Service=[dict(Years=4, Days=1.5)])
        self.assertTrue(shape.decode(half, 'Annual leave adds 1,5 extra days after 4 years.'))

    def test_service_years_before_days(self):
        shape = self.shape('leave_service_steps', field='steps', label='Service', kinds={'Annual leave': 17},
                           aliases={17: {'Annual leave'}}, keys=dict(Years='years', Days='days'),
                           public=dict(kind={}, Service=[]))
        raw = dict(kind='Annual leave', Service=[dict(Years=6, Days=3)])
        self.assertTrue(shape.decode(raw, 'Annual leave after 6 years, 3 extra days.'))
        for quote in ['Annual leave after 6 years, 3 extra days without pay.',
                      'Annual leave gives 3 extra days of unpaid leave after 6 years.',
                      'Annual leave after 3 years, 6 extra days.']:
            self.assertFalse(shape.decode(raw, quote))

    def test_stopped_or_split_choice(self):
        shape = self.shape(options={'Weekly': 'week'}, public={'choice': {}})
        for text in ('We stopped weekly pay.', 'Contractors weekly, staff monthly.', 'Weekly for staff; contractors monthly.'):
            self.assertFalse(shape.decode(dict(choice='Weekly'), text))

    def test_choices_and_documents(self):
        shape = self.shape(options={'Weekly': 'week'}, public={'choice': {}})
        self.assertTrue(shape.decode(dict(choice='Weekly'), 'We pay weekly.'))
        self.assertFalse(shape.decode(dict(choice='Weekly'), 'We do not pay weekly.'))
        shape = self.shape('leave_document', field='document', label='Document', options={'Yes': True},
                           kinds={'Sick leave': 7}, aliases={7: {'Sick leave', 'Nghỉ ốm', 'Cuti sakit'}},
                           public=dict(kind={}, Document={}))
        raw = dict(kind='Sick leave', Document='Yes')
        for quote in ('Nghỉ ốm phải có giấy chứng nhận.', 'Cuti sakit wajib melampirkan surat dokter.'):
            self.assertTrue(shape.decode(raw, quote))
        for kind in shape.aliases[7]:
            self.assertTrue(shape.decode(raw, kind + ' needs a medical certificate.'))
            self.assertFalse(shape.decode(raw, kind + ' does not require a medical certificate.'))
        self.assertFalse(shape.decode(raw, 'Sick leave is paid. Annual leave needs a medical certificate.'))


if __name__ == '__main__':
    unittest.main()
