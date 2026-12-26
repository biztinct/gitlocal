# -*- coding: utf-8 -*-
"""Install-time bootstrap.

`post_init_hook` runs on INSTALL only, so the migration beside it does the
same job on `-u` (ledger AM70/AM91). Both are idempotent.
"""

import logging

from odoo import SUPERUSER_ID, api

_logger = logging.getLogger(__name__)


def switch_on_groupings(env):
    """GROUPINGS P4: `pb_group.groupings` = '1' when the parameter is
    absent; an explicit value (e.g. '0') is kept. Returns True when it was
    set here."""
    from .models.pb_grouping import FLAG
    Param = env['ir.config_parameter'].sudo()
    if Param.search_count([('key', '=', FLAG)]):
        return False
    Param.set_param(FLAG, '1')
    _logger.info('pb_group: groupings switched on')
    return True


def post_init_hook(env_or_cr, registry=None):
    env = env_or_cr if hasattr(env_or_cr, 'ref') \
        else api.Environment(env_or_cr, SUPERUSER_ID, {})
    try:
        from .models.fx_approval import seed_all
        seed_all(env)
    except Exception:       # noqa: BLE001 — an install must not die on a seed
        _logger.exception('pb_group: the rate and budget route could not be '
                          'laid')
    # GROUPINGS P1 — the one built-in grouping (the migration beside this
    # does the same on an upgrade).
    try:
        env['pb.grouping']._ensure_builtin()
    except Exception:       # noqa: BLE001 — an install must not die on a seed
        _logger.exception('pb_group: the built-in grouping could not be made')
    # GROUPINGS P4 — a new database starts with groupings on.
    try:
        switch_on_groupings(env)
    except Exception:       # noqa: BLE001 — an install must not die on it
        _logger.exception('pb_group: groupings could not be switched on')
