# -*- coding: utf-8 -*-
"""GROUPINGS P4 — switch groupings on, once, on the upgrade that ships them.

`pb_group.groupings` is set to '1' only when it is ABSENT. A value somebody
set on purpose (an explicit '0' after a rollback) is never overwritten, and a
second run changes nothing. New databases get the same from
`post_init_hook` (`switch_on_groupings`).

Rollback (close-out doc): set the parameter to '0' and restart the service;
every screen hides groupings again, published routes and workflows keep
working.
"""
import logging

from odoo import SUPERUSER_ID, api

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    if not version:
        return
    env = api.Environment(cr, SUPERUSER_ID, {})
    try:
        from odoo.addons.pb_group.hooks import switch_on_groupings
        switch_on_groupings(env)
    except Exception:       # noqa: BLE001 — an upgrade must not die on it
        _logger.exception('pb_group: groupings could not be switched on')
