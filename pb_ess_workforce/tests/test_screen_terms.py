"""Offline checks for the stored translations changed since d8a3e3fd2."""
from pathlib import Path
from runpy import run_path
from unittest import TestCase
from unittest.mock import MagicMock

import polib

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'migrations' / '19.0.1.9.4' / 'post-migrate.py'


class TestScreenTerms(TestCase):
    def test_no_global_reload_or_overwrite(self):
        self.assertNotRegex(SCRIPT.read_text(), r'_update_translations|_load_module_terms|overwrite\s*=\s*True')

    def test_pairs_from_catalog_diff(self):
        migration = run_path(str(SCRIPT))
        po = polib.pofile(str(ROOT / 'i18n/id_ID.po'))
        self.assertEqual(migration['VIEW'], 'pb_ess_workforce.portal_my_work_clock')
        previous = {
            'You are already clocked out.':
                'Anda sudah absen keluar.',
            '<i class="pbew-livedot" aria-hidden="true"/>You are clocked in. The timer keeps going until you clock out.':
                '<i class="pbew-livedot" aria-hidden="true"/>Anda sudah masuk jam masuk. Pengatur waktu terus berjalan sampai Anda keluar jam kerja.',
            'You are clocked out. Your hours are on your timesheet.':
                'Anda kehabisan waktu. Jam kerja Anda ada di lembar waktu Anda.',
        }
        expected = []
        for source, old in previous.items():
            entry = po.find(source)
            self.assertIn(('model_terms:ir.ui.view,arch_db:' + migration['VIEW'], ''), entry.occurrences)
            expected.append((source, old, entry.msgstr))
        self.assertCountEqual(migration['TERMS'], expected)

    def test_clock_keeps_edited_words_and_second_run_does_nothing(self):
        migration = run_path(str(SCRIPT))
        env = MagicMock()
        view = env.ref.return_value
        view._name = 'ir.ui.view'
        first, live, last = migration['TERMS']
        stored = {first[0]: {'id_ID': first[1] + ' (edited)'},
                  live[0]: {'id_ID': live[1]}, last[0]: {'id_ID': last[2]}}
        view._fields['arch_db'].get_translation_dictionary.return_value = stored
        migration['_apply'](env)
        env.ref.assert_called_once_with(migration['VIEW'], raise_if_not_found=False)
        view.update_field_translations.assert_called_once_with('arch_db', {'id_ID': {live[0]: live[2]}})
        stored[live[0]]['id_ID'] = live[2]
        migration['_apply'](env)
        self.assertEqual(view.update_field_translations.call_count, 1)

    def test_inactive_language(self):
        env = MagicMock()
        env['res.lang'].search_count.return_value = 0
        run_path(str(SCRIPT))['_apply'](env)
        env['res.lang'].search_count.assert_called_once_with(
            [('code', '=', 'id_ID'), ('active', '=', True)])
        env.ref.assert_not_called()


class TestEmployeeWording(TestCase):
    def test_indonesian_weekend_rules_and_clock_help(self):
        po = polib.pofile(str(ROOT / 'i18n/id_ID.po'))
        for source, expected in (
            ('Vietnam — Weekend Overtime', 'Vietnam — Lembur akhir pekan'),
            ('Default — Weekend Overtime', 'Standar — Lembur akhir pekan'),
            ('Ask HR to link your account to your employee record.',
             'Minta HR menghubungkan akun Anda dengan data karyawan Anda.'),
            ('That is more than 16 hours. Check AM and PM.',
             'Durasi melebihi 16 jam. Periksa jam masuk dan jam keluar.'),
        ):
            self.assertEqual(po.find(source).msgstr, expected)

    def test_only_unedited_translations_are_updated_once(self):
        migration = run_path(str(ROOT / 'migrations' / '19.0.1.9.5' / 'post-migrate.py'))
        env = MagicMock()
        env['res.lang'].search.return_value.mapped.return_value = ['id_ID']
        po = polib.pofile(str(ROOT / 'i18n/id_ID.po'))
        records, stored = {}, {}
        for lang, model, field, xmlid, source, old, new in migration['TERMS']:
            self.assertEqual(po.find(source).msgstr, new)
            view = records.setdefault(xmlid, MagicMock())
            view._name = model
            words = stored.setdefault(xmlid, {})
            words[source] = {lang: old if source != 'Rate' else 'Custom'}
            view._fields[field].get_translation_dictionary.return_value = words

            def update(name, values, terms=words):
                for key, value in values['id_ID'].items():
                    terms[key]['id_ID'] = value

            view.update_field_translations.side_effect = update
        env.ref.side_effect = lambda xmlid, **kw: records[xmlid]
        migration['_apply'](env)
        migration['_apply'](env)
        for lang, _, _, xmlid, source, _, new in migration['TERMS']:
            self.assertEqual(stored[xmlid][source][lang], 'Custom' if source == 'Rate' else new)
        self.assertEqual(sum(r.update_field_translations.call_count for r in records.values()),
                         len(migration['TERMS']) - 1)
