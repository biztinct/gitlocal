# -*- coding: utf-8 -*-
"""APPROVALS P8 — stuck requests try again once, at the end of the upgrade.

Owner ruling O2 (2026-12-10): a request that is stuck because nobody could be
found re-tries by itself — hourly (`cron_retry_stuck`) and ONCE when this
version is installed, so the ones that can move clear at release instead of up
to an hour later.

An `end-` script and not a `post-` one: who decides a step is answered by other
modules' code (a manager's portal login holding a seat lives in
`portal_supervisor` and `pb_updates`, the leave adapter in `pb_timeoff`), and
that only has its real answer once the whole graph is loaded and upgraded.

It is the job's own method: a request that still cannot move is not touched (no
seat, no event, no message); one that can is moved on exactly as the
"Try again" button would, and the people now asked hear "your turn" through the
usual queue. Never raises — an upgrade must not die on a stuck request.
"""
import logging

from odoo import SUPERUSER_ID, api

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    if not version:
        return
    env = api.Environment(cr, SUPERUSER_ID, {})
    try:
        moved = env['biz.approval.engine']._cron_retry_stuck()
    except Exception:       # noqa: BLE001 — an upgrade must not die here
        _logger.exception('approval re-try at upgrade failed')
        return
    cr.execute("SELECT count(*) FROM biz_approval_request "
               "WHERE state = 'blocked'")
    left = cr.fetchone()[0]
    _logger.info('approval re-try at upgrade: %s request(s) moved on, %s '
                 'still stuck', moved, left)
