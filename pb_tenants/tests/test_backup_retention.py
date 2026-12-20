from datetime import datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

from odoo.tests import TransactionCase, tagged
from ..models import backup_retention
from ..models.backup_retention import expired_backup_ids


@tagged('post_install', '-at_install')
class TestBackupRetention(TransactionCase):
    def test_age_and_permanent_archive_guards(self):
        now = datetime(2026, 10, 20)
        rows = [(1, now - timedelta(days=20), 'manual'),
                (2, now - timedelta(days=10), 'nightly'),
                (3, now - timedelta(days=8), 'final')]
        self.assertEqual(expired_backup_ids(rows, now, 7), [2, 1])
        self.assertEqual(expired_backup_ids(rows[:2], now, 7), [1])
        self.assertEqual(expired_backup_ids(rows, now, 0), [])
        self.assertEqual(expired_backup_ids(rows, now, -1), [])

    def test_production_retention_uses_named_policy_only(self):
        with TemporaryDirectory() as folder:
            policy = Path(folder) / 'policy.json'
            with patch.object(backup_retention, 'NIGHTLY_POLICY', policy):
                self.assertEqual(backup_retention.production_days('rize'), 0)
                for content in ('bad', '{}', '{"databases":["rize"],"keep_days":{"default":7}}',
                                '{"databases":[],"keep_days":{"rize":15}}',
                                '{"databases":["rize"],"keep_days":{"rize":true}}'):
                    policy.write_text(content)
                    self.assertEqual(backup_retention.production_days('rize'), 0)
                policy.write_text('{"databases":["rize"],"keep_days":{"default":7,"rize":15}}')
                self.assertEqual(backup_retention.production_days('rize'), 15)

    def test_production_window_and_safe_paths(self):
        service = self.env['pb.tenants']
        params = self.env['ir.config_parameter'].sudo()
        params.set_param('pb_tenants.backup_retention_days', '7')
        params.set_param('pb_tenants.backup_retention_exempt_slugs', 'rize,protected')
        tenant = self.env['pb.tenant'].create({'name': 'Retention check', 'slug': 'retentioncheck', 'state': 'live'})
        with TemporaryDirectory() as folder:
            root = Path(folder)
            (root / tenant.slug).mkdir()
            (root / 'rize').mkdir()
            records = self.env['pb.tenant.backup']
            for name, kind, age, outside in [('old', 'nightly', 20, False),
                    ('latest', 'manual', 8, False), ('final', 'final', 30, False),
                    ('outside', 'manual', 25, True)]:
                path = root / name if outside else root / tenant.slug / name
                path.write_bytes(b'backup fixture')
                rec = records.create({'tenant_id': tenant.id, 'filename': name,
                    'path': str(path), 'kind': kind, 'state': 'done'})
                self.env.cr.execute('UPDATE pb_tenant_backup SET create_date=%s WHERE id=%s',
                    [datetime.utcnow() - timedelta(days=age), rec.id])
                records |= rec
            production = SimpleNamespace(id=tenant.id, slug='rize', state='live')
            for name, age, kind in [('recent', 10, 'nightly'), ('new', 2, 'manual'),
                                    ('archive', 25, 'final'), ('expired', 16, 'nightly')]:
                path = root / 'rize' / name
                path.write_bytes(b'backup fixture')
                rec = records.create({'tenant_id': tenant.id, 'filename': name,
                    'path': str(path), 'kind': kind, 'state': 'done'})
                self.env.cr.execute('UPDATE pb_tenant_backup SET create_date=%s WHERE id=%s',
                    [datetime.utcnow() - timedelta(days=age), rec.id])
                records |= rec
            records.invalidate_recordset(['create_date'])
            with patch.object(type(service), '_backup_root', return_value=folder):
                policy = root / 'policy.json'
                with patch.object(backup_retention, 'NIGHTLY_POLICY', policy):
                    self.assertEqual(service._prune_nightly(production), 0)
                    policy.write_text('{"databases":["rize"],"keep_days":{"default":7,"rize":15}}')
                    self.assertEqual(service._prune_nightly(production), 1)
                    self.assertEqual({p.name for p in (root / 'rize').iterdir()}, {'recent', 'new', 'archive'})
                self.assertEqual(service._prune_nightly(SimpleNamespace(slug='protected', state='live')), 0)
                self.assertEqual(service._prune_nightly(SimpleNamespace(slug='retired', state='decommissioned')), 0)
                self.assertEqual(service._prune_nightly(tenant), 1)
            self.assertFalse((root / tenant.slug / 'old').exists())
            self.assertTrue((root / tenant.slug / 'latest').is_file())
            self.assertTrue((root / tenant.slug / 'final').is_file())
            self.assertTrue((root / 'outside').is_file())
