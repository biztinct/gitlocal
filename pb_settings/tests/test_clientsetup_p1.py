from datetime import date
from pathlib import Path
import re

from odoo.tools.translate import PoFileReader

from odoo.exceptions import AccessError
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user


@tagged('post_install', '-at_install', 'clientsetup_p1')
class TestSettingSource(TransactionCase):
    def test_t16_source_and_reader_scope(self):
        member = new_test_user(self.env, login='cs_test_reader', groups='base.group_user')
        own = member.company_id
        other = self.env['res.company'].create({'name': 'Orchid Test Company'})
        group = self.env.ref('base.group_user')
        model = self.env['pb.settings.source']
        vals = dict(company_id=own.id, step_ref='company', sentence='Company details confirmed.',
                    author_id=member.id, answered_on=date(2026, 12, 1), reader_group_id=group.id,
                    origin='form', requirement_id=7)
        source = model.create(vals)
        model.create(dict(vals, company_id=other.id, sentence='Other company'))
        reader = self.env['pb.settings'].with_user(member)
        data = reader.step_facts(['company', 'glance'])['sources']
        self.assertEqual(list(data), ['company'])
        self.assertEqual(data['company']['requirement_id'], 7)
        self.assertIn(member.display_name, data['company']['text'])
        self.assertIn('in the set-up form', data['company']['text'])
        with self.assertRaises(AccessError):
            source.with_user(member).write({'sentence': 'Changed'})
        self.assertFalse(reader.step_facts(['email'])['sources'])
        model.create(dict(vals, reader_group_id=self.env.ref('base.group_system').id))
        self.assertFalse(reader.step_facts(['company'])['sources'])
        model.create(dict(vals, origin='manual', requirement_id=0))
        self.assertTrue(reader.step_facts(['company'])['sources']['company']['text'].startswith('Set by '))
        model.create(dict(vals, origin='standard', requirement_id=0))
        self.assertEqual(reader.step_facts(['company'])['sources']['company']['text'],
                         'Standard choice. Nobody has changed it.')

    def test_t17_new_words_available_in_both_languages(self):
        i18n = Path(__file__).resolve().parents[1] / 'i18n'
        expected = {
            'All', 'Standard', 'Set', 'Needs an answer', 'Source unknown', 'Filter settings',
            'Getting ready · %(page)s has %(count)s thing still needed',
            'Getting ready · %(page)s has %(count)s things still needed', 'Next: %s',
            'No source recorded yet.', 'Uses the standard choice.', 'Not answered in the set-up flow.',
            'Some settings could not be loaded.', 'Try again', 'Nothing matches these filters.',
            'Answered by %(name)s in the set-up form · %(date)s', 'Set by %(name)s · %(date)s',
            'Standard choice. Nobody has changed it.',
        }
        for language in ('vi_VN', 'id_ID'):
            with self.subTest(language=language), (i18n / (language + '.po')).open('rb') as fh:
                translated = {row['src']: row['value'] for row in PoFileReader(fh) if row['value']}
                self.assertFalse(expected - translated.keys(), expected - translated.keys())
                for original in expected:
                    value = translated[original]
                    self.assertNotIn('odoo', value.lower())
                    self.assertCountEqual(re.findall(r'%(?:\(\w+\))?s', original),
                                          re.findall(r'%(?:\(\w+\))?s', value))
