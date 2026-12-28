"""Offline checks for the stored translations changed since d8a3e3fd2."""
from pathlib import Path
from runpy import run_path
from unittest import TestCase
from unittest.mock import MagicMock

import polib

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'migrations' / '19.0.1.14.8' / 'post-migrate.py'


class TestScreenTerms(TestCase):
    def test_no_global_reload_or_overwrite(self):
        self.assertNotRegex(SCRIPT.read_text(), r'_update_translations|_load_module_terms|overwrite\s*=\s*True')

    def test_pairs_from_catalog_diff(self):
        migration = run_path(str(SCRIPT))
        entry = polib.pofile(str(ROOT / 'i18n/vi_VN.po')).find('Workforce')
        self.assertEqual(migration['OLD'], 'Lực lượng lao động')
        self.assertEqual(migration['NEW'], entry.msgstr)
        refs = [f'model:{model},name:{xmlid}' for model, xmlid in migration['RECORDS']]
        self.assertEqual(len(refs), 2)
        self.assertCountEqual(refs, [r for r, _ in entry.occurrences if r.startswith('model:')])

    def test_only_the_old_name_changes_once(self):
        migration = run_path(str(SCRIPT))
        env = MagicMock()
        records = {}
        env.ref.side_effect = lambda xmlid, **kw: records.get(xmlid)
        for model, xmlid in migration['RECORDS']:
            record = records[xmlid] = MagicMock()
            record._name = model
            languages = {'en_US': MagicMock(), 'vi_VN': MagicMock()}
            record.with_context.side_effect = lambda lang, data=languages: data[lang]
            languages['en_US'].name = 'Workforce'
            languages['vi_VN'].name = migration['OLD']
        records['pb_mission.item_workforce'].with_context(lang='vi_VN').name += ' (edited)'
        migration['_apply'](env)
        action = records['pb_mission.action_pb_workforce']
        action.with_context(lang='vi_VN').name = migration['NEW']
        migration['_apply'](env)
        action.update_field_translations.assert_called_once_with('name', {'vi_VN': migration['NEW']})
        records['pb_mission.item_workforce'].update_field_translations.assert_not_called()

    def test_inactive_language(self):
        env = MagicMock()
        env['res.lang'].search_count.return_value = 0
        run_path(str(SCRIPT))['_apply'](env)
        env['res.lang'].search_count.assert_called_once_with(
            [('code', '=', 'vi_VN'), ('active', '=', True)])
        env.ref.assert_not_called()
