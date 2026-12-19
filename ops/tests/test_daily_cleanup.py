import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from daily_cleanup import candidates


class CleanupTests(unittest.TestCase):
    def test_scope(self):
        with tempfile.TemporaryDirectory() as root:
            root = Path(root)
            for name in ('abm-20261020', 'rize-old', 'pbrel-20261210-102030-1'):
                (root / name).mkdir()
            archive = root / 'rize-old'
            (archive / 'filestore').mkdir()
            (archive / 'notes.xlsx').touch()
            (archive / 'before.dump').touch()
            (archive / 'rize.dump').symlink_to(archive / 'notes.xlsx')
            (root / 'abm-20261020' / 'rize.dump').touch()
            (root / 'alias').symlink_to(archive)
            self.assertEqual(set(candidates(root, ['rize', 'payobook'])), {
                (archive / 'before.dump', 'rize'), (archive / 'filestore', 'rize'),
                (root / 'pbrel-20261210-102030-1', None)})
