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

    def test_card_and_admin_translations(self):
        calls = ast.walk(ast.parse((ROOT / 'models/payai.py').read_text()))
        strings = {c.args[0].value for c in calls if isinstance(c, ast.Call) and
                   getattr(c.func, 'attr', '') == '_' and isinstance(c.args[0], ast.Constant)}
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
