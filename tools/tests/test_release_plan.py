import io
import json
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory

from ops.release_plan import ACTIVE, files, plan, targets


class ReleasePlanTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.module = self.root / 'demo'
        self.module.mkdir()
        (self.module / '__manifest__.py').write_text("{'version':'19.0.1.0.0'}")
        self.live = {'dbs': {db: {} for db in ACTIVE}, 'files': {'demo': files(self.module)}}
        self.live['dbs']['rize']['demo'] = ['installed', '19.0.1.0.0']

    def run_plan(self, scope='rize', tier='normal', up='demo', seconds='46'):
        with redirect_stdout(io.StringIO()):
            return plan(self.root, self.live, 'abc', tier, 'demo', up, scope, seconds)

    def test_targets(self):
        for scope in ['', 'abm', 'rize rize', 'rize sudim', 'all']:
            with self.assertRaises(ValueError):
                targets(scope)

    def test_backup_coverage_matches_release_targets(self):
        ops = Path(__file__).resolve().parents[2] / 'ops'
        nightly = json.loads((ops / 'nightly-backup.json').read_text())
        maintenance = json.loads((ops / 'storage-maintenance.json').read_text())
        self.assertCountEqual(nightly['databases'], ACTIVE)
        self.assertCountEqual(maintenance['production_databases'] +
                              maintenance['nonproduction_databases'], ACTIVE)

    def test_boustead_shared_module_requires_inclusion(self):
        self.live['dbs']['boustead']['demo'] = ['installed', '19.0.1.0.0']
        (self.module / 'controller.py').write_text('new')
        self.assertIsNone(self.run_plan('payobook payobook_template p0clone rize sudima'))
        self.assertTrue(self.run_plan(' '.join(ACTIVE)))

    def test_single_tenant_install(self):
        self.live['dbs']['rize'].clear()
        scope = ' '.join(ACTIVE)
        out = io.StringIO()
        with redirect_stdout(out):
            token = plan(self.root, self.live, 'abc', 'risky', 'demo', '+demo@boustead', scope, '42')
        self.assertTrue(token)
        self.assertEqual(out.getvalue().count('→ install'), 1)
        self.assertRegex(out.getvalue(), r'boustead absent +→ install')
        self.assertNotEqual(token, self.run_plan(scope, 'risky', '+demo@rize', '42'))
        for invalid in ['+demo@abm', '+demo@', 'demo@boustead', '+demo@boustead,+demo', '+demo@rize@boustead']:
            self.assertIsNone(self.run_plan(scope, 'risky', invalid))
        self.assertIsNone(self.run_plan('rize', 'risky', '+demo@boustead'))
        self.live['dbs']['rize']['demo'] = ['installed', '19.0.1.0.0']
        self.assertIsNone(self.run_plan(scope, 'risky', '+demo@boustead'))

    def test_scope_and_timing_bound(self):
        token = self.run_plan()
        self.assertTrue(token)
        self.assertNotEqual(token, self.run_plan('rize sudima'))
        self.assertNotEqual(token, self.run_plan(seconds='12'))
        self.assertIsNone(self.run_plan(seconds=''))

    def test_shared_changes_blocked_even_at_same_version(self):
        self.live['dbs']['sudima']['demo'] = ['installed', '19.0.1.0.0']
        self.assertTrue(self.run_plan())
        (self.module / 'controller.py').write_text('new')
        self.assertIsNone(self.run_plan())
        self.assertTrue(self.run_plan('rize sudima'))

    def test_state_change_blocks(self):
        self.live['dbs']['sudima']['demo'] = ['to upgrade', '19.0.1.0.0']
        self.assertIsNone(self.run_plan())

    def test_looks_and_restart(self):
        self.assertTrue(self.run_plan(' '.join(ACTIVE), tier='looks', up='-', seconds=''))
        (self.module / 'views.xml').write_text('<odoo/>')
        self.assertIsNone(self.run_plan(' '.join(ACTIVE), tier='looks', up='-'))
        self.live['dbs']['rize']['demo'][1] = '19.0.0.0.1'
        self.assertIsNone(self.run_plan(up='-'))
