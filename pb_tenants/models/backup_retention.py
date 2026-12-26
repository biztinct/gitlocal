"""Fail-closed age retention shared by scheduled and post-backup pruning."""
import json
from datetime import timedelta
from pathlib import Path


NIGHTLY_POLICY = Path('/etc/payobook/nightly-backup.json')


def production_days(slug):
    """Use only an explicit production window. Never fall back to the shorter default."""
    try:
        policy = json.loads(NIGHTLY_POLICY.read_text())
        days = policy['keep_days'][slug]
        databases = policy['databases']
    except (OSError, ValueError, KeyError, TypeError):
        return 0
    if not isinstance(databases, list) or slug not in databases:
        return 0
    return days if type(days) is int and days > 0 else 0


def expired_backup_ids(rows, now, keep_days):
    """Rows are (id, created_at, kind); always keep the newest usable backup."""
    if not isinstance(keep_days, int) or isinstance(keep_days, bool) or keep_days < 1:
        return []
    ordered = sorted(rows, key=lambda row: (row[1], row[0]), reverse=True)
    cutoff = now - timedelta(days=keep_days)
    return [rid for rid, created, kind in ordered[1:]
            if created < cutoff and kind != 'final']
