import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import clone_cleanup as c


class CloneTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.db = 'codex_fixture'
        for name, value in [('mountinfo', lambda: []), ('TMP', Path(folder.name).resolve()), ('database', lambda db: (10, 0)),
                            ('sql', lambda *args: '0'), ('references', lambda root: False),
                            ('check_service', lambda *args: False)]:
            mock = patch.object(c, name, value)
            mock.start()
            self.addCleanup(mock.stop)
        self.root, self.unit = c.names(self.db)
        self.root.mkdir()
        (self.root / 'data').mkdir()
        self.rec = c.enroll(self.db, 8181, 'test only', True)
        self.later = self.rec['renewed'] + 8*c.DAY

    def test_identity_and_age(self):
        for name in [*c.PROTECTED, 'postgres', 'template1', 'codex_../../rize', 'claude-other']:
            with self.assertRaises(ValueError):
                c.names(name)
        self.assertEqual(c.check(self.rec, self.later), 'eligible')
        self.assertIn('recent', c.check(dict(self.rec, writes='old'), self.later))
        # owner, 21 Dec 2026: 24 hours after the last use, registered either way
        day_after = self.rec['renewed'] + c.DAY + 60
        self.assertEqual(c.check(self.rec, self.rec['renewed'] + c.DAY - 60), 'leased')
        self.assertEqual(c.check(self.rec, day_after), 'eligible')
        self.assertEqual(c.check(dict(self.rec, disposable=False), day_after), 'eligible')
        self.assertIn('replaced', c.check(dict(self.rec, oid=11), self.later))

    def test_standard_checklist_marks_are_known(self):
        sha = 'ab' + '0' * 38
        store = self.root / 'data' / 'filestore' / self.db
        (store / 'ab').mkdir(parents=True)
        (store / 'checklist' / 'ab').mkdir(parents=True)
        (store / 'ab' / sha).touch()
        (store / 'checklist' / 'ab' / sha).touch()
        c.files(self.root, self.db)
        (store / 'checklist' / 'ab' / 'notes.txt').touch()
        with self.assertRaises(ValueError):
            c.files(self.root, self.db)

    def test_busy(self):
        for name, fn in [('database', lambda db: (10, 2)), ('references', lambda root: True),
                         ('check_service', lambda *args: True)]:
            with patch.object(c, name, fn):
                self.assertEqual(c.check(self.rec, self.later), 'in use')
        with patch.object(c, 'sql', return_value='1'):
            self.assertIn('enabled', c.check(self.rec, self.later))

    def test_new_content_blocks_deletion(self):
        path = self.root / 'data' / 'sessions'
        path.mkdir()
        (path / 'new').touch()
        self.assertIn('changed', c.check(self.rec, self.later))
        (path / 'report.xlsx').touch()
        with self.assertRaises(ValueError):
            c.check(self.rec, self.later)
        (path / 'report.xlsx').unlink()
        (path / 'link').symlink_to('/tmp')
        with self.assertRaises(ValueError):
            c.check(self.rec, self.later)

    def test_final_check_prevents_drop(self):
        with patch.object(c, 'check_service', return_value=True), patch.object(c, 'run') as run:
            with self.assertRaises(ValueError):
                c.retire(self.rec, True)
            run.assert_not_called()
        self.assertTrue(self.root.is_dir())


class LeftoverTests(unittest.TestCase):
    """Owner, 21 Dec 2026: unregistered test copies go after 24 quiet hours."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        base = Path(folder.name).resolve()
        for sub in ('tmp', 'state', 'store'):
            (base / sub).mkdir()
        self.tmp, self.store = base / 'tmp', base / 'store'
        self.notes = base / 'notes.md'
        self.dbs = {'rize': 'odoo', 'acme': 'odoo', 'p3ad1check': 'odoo', 'boustead': 'odoo',
                    'codex_old': 'postgres', 'pw_live_jobs': 'odoo', 'claude_busy': 'postgres'}
        self.writes = {name: '5' for name in self.dbs}
        self.busy = {'claude_busy'}
        self.calls = []
        for name, value in [('TMP', self.tmp), ('STATE', base / 'state'), ('FILESTORE', self.store),
                            ('NOTES', self.notes), ('mountinfo', lambda: []), ('sql', self.sql),
                            ('references', lambda root: False), ('in_cmdline', lambda word: False)]:
            mock = patch.object(c, name, value)
            mock.start()
            self.addCleanup(mock.stop)

    def sql(self, query, db='postgres'):
        self.calls.append(query)
        if query.startswith('SELECT datname, pg_get_userbyid'):
            return '\n'.join(f'{d}|{o}' for d, o in sorted(self.dbs.items()))
        if query.startswith('ALTER DATABASE'):
            self.dbs[query.split('"')[1]] = 'postgres'
            return ''
        if query.startswith('DROP DATABASE'):
            self.dbs.pop(query.split('"')[1])
            return ''
        if 'pg_stat_database' in query:
            return self.writes[query.split("'")[1]]
        if 'pg_stat_activity' in query:
            return '1' if query.split("'")[1] in self.busy else '0'
        if 'FROM pg_database WHERE datname=' in query:
            return '1' if query.split("'")[1] in self.dbs else '0'
        raise AssertionError(query)

    def run_daily(self, at):
        with patch.object(c.time, 'time', return_value=at):
            c.sweep({}, True)
        return self.notes.read_text().splitlines()[-1]

    def test_databases(self):
        t = 1_000_000_000
        line = self.run_daily(t)
        self.assertIn('removed 0', line)
        # the live service no longer runs the jobs of a test copy the odoo user owned
        self.assertEqual(self.dbs['pw_live_jobs'], 'postgres')
        self.assertFalse(any('DROP' in q for q in self.calls))
        self.writes['codex_old'] = '6'           # used again: the 24 hours start over
        self.run_daily(t + c.DAY - 60)
        line = self.run_daily(t + c.DAY + 60)
        self.assertIn('codex_old (used in the last 24 hours)', line)
        self.assertNotIn('pw_live_jobs', self.dbs)
        self.assertIn('pw_live_jobs', line)
        self.assertIn('claude_busy (in use)', line)
        line = self.run_daily(t + 2 * c.DAY + 120)
        self.assertNotIn('codex_old', self.dbs)
        # customer sites, live sites and other names are never touched
        for name in ('rize', 'acme', 'p3ad1check', 'boustead', 'claude_busy'):
            self.assertIn(name, self.dbs)
        self.assertFalse(any('ALTER' in q and ('rize' in q or 'acme' in q) for q in self.calls))

    def test_folders_and_store(self):
        old = 1_000_000_000
        now = old + 8 * c.DAY
        for name in ('codex-old', 'codex-fresh', 'codex-backup', 'customer-files', 'claude-clone'):
            (self.tmp / name).mkdir()
            (self.tmp / name / 'f.txt').touch()
        (self.tmp / 'codex-backup' / 'rize.dump').touch()
        (self.tmp / 'codex-run.log').touch()
        (self.tmp / 'codex-today.log').touch()
        for path in self.tmp.rglob('*'):
            if 'fresh' not in str(path) and 'today' not in path.name:
                os.utime(path, (old, old))
        os.utime(self.tmp / 'codex-old', (old, old))
        (self.store / 'pw_gone').mkdir()
        (self.store / 'rize').mkdir()
        (self.store / 'p3ad1check').mkdir()
        self.dbs.pop('p3ad1check')
        records = {'claude_clone': dict(db='claude_clone', root=str(self.tmp / 'claude-clone'))}
        report = []
        with patch.object(c.time, 'time', return_value=now):
            c.leftovers(records, report, True)
        self.assertFalse((self.tmp / 'codex-old').exists())
        self.assertFalse((self.tmp / 'codex-run.log').exists())
        for kept in ('codex-fresh', 'codex-backup', 'customer-files', 'claude-clone', 'codex-today.log'):
            self.assertTrue((self.tmp / kept).exists(), kept)
        self.assertFalse((self.store / 'pw_gone').exists())
        self.assertTrue((self.store / 'rize').exists())
        self.assertTrue((self.store / 'p3ad1check').exists())
        status = {Path(r['db']).name: r['status'] for r in report}
        self.assertIn('backup', status['codex-backup'])
        self.assertIn('no database', status['p3ad1check'])

    def test_audit_changes_nothing(self):
        (self.tmp / 'codex-old').mkdir()
        os.utime(self.tmp / 'codex-old', (1, 1))
        with patch.object(c.time, 'time', return_value=1_000_000_000):
            c.sweep({}, False)
        self.assertTrue((self.tmp / 'codex-old').exists())
        self.assertFalse(any(q.startswith(('ALTER', 'DROP')) for q in self.calls))
        self.assertFalse(self.notes.exists())

    def test_names(self):
        for name in ('codex_x1', 'pw_joining_69b0f', '_test_sudima_policy_20261119', 'cs_onboard_zr'):
            self.assertTrue(c.TEST_DB.fullmatch(name), name)
        for name in ('rize', 'payobook', 'boustead', 'acme-staging', 'codex-x', 'p3ad1check', 'codexsite'):
            self.assertFalse(c.TEST_DB.fullmatch(name), name)
