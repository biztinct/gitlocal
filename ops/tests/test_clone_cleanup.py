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
        self.assertIn('48h', c.check(self.rec, self.later - 5*c.DAY))
        self.assertEqual(c.check(self.rec, self.later - 7*c.DAY), 'leased')
        self.assertIn('review', c.check(dict(self.rec, disposable=False), self.later))
        self.assertIn('replaced', c.check(dict(self.rec, oid=11), self.later))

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
