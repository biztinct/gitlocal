import contextlib
import io
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import worktree_cleanup as w


class WorktreeTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.repo = self.root / 'main'
        self.tree = self.root / 'scratch'
        self.repo.mkdir()
        self.git('init', '-q', '-b', '19.1')
        self.git('config', 'user.name', 'Fixture')
        self.git('config', 'user.email', 'fixture@example.invalid')
        self.git('config', 'commit.gpgsign', 'false')
        (self.repo / '.gitignore').write_text('cache\n')
        (self.repo / 'tracked').write_text('original')
        self.git('add', '.')
        self.git('commit', '-qm', 'fixture')
        self.git('remote', 'add', 'origin', str(self.repo))
        self.git('worktree', 'add', '--detach', self.tree)
        self.leases = {}
        w.refresh(self.repo)
        w.register(self.repo, self.root, self.leases, self.tree, 'claude', 'fixture')
        self.lease = self.leases[str(self.tree)]
        self.now = time.time() + 9*w.DAY

    def git(self, *args):
        return w.git(self.repo, *args)

    def scan(self, leases=None, activity=([], '')):
        return w.inspect(self.repo, self.tree, w.linked(self.repo)[self.tree],
                         self.lease if leases is None else leases, activity, self.now)['status']

    def sweep(self, *snapshots):
        with patch.object(w, 'activity', side_effect=snapshots), patch.object(w.time, 'time', return_value=self.now):
            with contextlib.redirect_stdout(io.StringIO()):
                w.sweep(self.repo, self.root, self.leases, apply=True)

    def test_only_registered_merged_idle_tree_removed(self):
        self.assertNotIn(self.repo, w.linked(self.repo))
        self.assertEqual(self.scan({}), 'clean, not enrolled')
        self.assertEqual(self.scan(), 'eligible')
        self.sweep(([], ''), ([], ''))
        self.assertFalse(self.tree.exists())
        self.assertTrue((self.repo / 'tracked').exists())

    def test_unmerged(self):
        w.git(self.tree, 'commit', '--allow-empty', '-qm', 'not merged')
        self.assertIn('outside main', self.scan())

    def test_lease_lock_and_ignored(self):
        self.assertEqual(self.scan(dict(self.lease, renewed=self.now)), 'quiet period')
        self.git('worktree', 'lock', self.tree)
        self.assertIn('locked', self.scan())
        self.git('worktree', 'unlock', self.tree)
        for name in ('cache', 'unknown', 'tracked'):
            (self.tree / name).write_text('keep me')
            self.assertIn('changes', self.scan())
            (self.tree / name).unlink()

    def test_active_during_final_check(self):
        self.sweep(([], ''), ([str(self.tree / 'tracked')], ''))
        self.assertTrue(self.tree.exists())
        self.assertIn('process', self.scan(activity=([], 'python ' + str(self.tree / 'script'))))

    def test_fetch_failure_and_replaced_checkout(self):
        self.assertIn('replaced', self.scan(dict(self.lease, identity=[])))
        self.git('remote', 'remove', 'origin')
        with self.assertRaises(subprocess.CalledProcessError):
            self.sweep(([], ''))
        self.assertTrue(self.tree.exists())
