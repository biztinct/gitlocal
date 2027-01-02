# -*- coding: utf-8 -*-
"""GROUPINGS P1 — the one built-in grouping, on an upgrade.

The only row this upgrade writes (handover §1, non-goals). Idempotent: a
second run finds the row and does nothing. `post_init_hook` does the same on
install.
"""
import logging

from odoo import SUPERUSER_ID, api

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    if not version:
        return
    env = api.Environment(cr, SUPERUSER_ID, {})
    try:
        env['pb.grouping']._ensure_builtin()
    except Exception:       # noqa: BLE001 — an upgrade must not die on a seed
        _logger.exception('pb_group: the built-in grouping could not be made')
