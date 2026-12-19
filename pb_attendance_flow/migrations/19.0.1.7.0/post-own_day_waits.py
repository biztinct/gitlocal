# -*- coding: utf-8 -*-
"""TIMESHEETS stage 1, fix round 2 — a fix to your own day always waits.

Owner decision (18 Dec 2026): any fix where the person who files or sends it
is the person whose day it is goes to an approver, however small. The default
route's one step now reads the adapter fact `needs_check` (their own day, or
15 minutes or more) instead of `minutes >= 15`
(`attendance_correction_approval.default_definition`).

1. Every company whose published route is still exactly a shipped default (the
   old "Their manager" route, or the 1.6.0 "Their manager, or HR" route) gets a
   new published revision, with the step words in the route's own language. A
   route the company changed is left alone and named in the log. Requests
   already under way keep the revision they were given.
2. Fixes already "Stuck" because nobody could be named are moved to the new
   route through the engine's own `move_to_published`, which only moves a
   request nobody has decided or opened yet. A fix whose only seat is the
   person who sent it in (a line manager's fix on the old route) has no
   documented engine door: it is left as it was and counted in the log
   (`sender_only`); the sender withdraws it and sends it again.

Each company and each request runs under its own savepoint; running this
twice changes nothing more.
"""
import logging

from odoo import SUPERUSER_ID, api

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    if not version:
        return
    env = api.Environment(cr, SUPERUSER_ID, {})
    from odoo.addons.pb_attendance_flow.models.attendance_correction_approval import (
        reseat_stuck_fixes, upgrade_default_routes,
    )
    try:
        upgrade_default_routes(env)
    except Exception:       # noqa: BLE001 — an upgrade must not die here
        _logger.exception('pb_attendance_flow 1.7.0: the correction routes '
                          'could not be upgraded')
    try:
        reseat_stuck_fixes(env)
    except Exception:       # noqa: BLE001 — an upgrade must not die here
        _logger.exception('pb_attendance_flow 1.7.0: stuck fixes could not '
                          'be moved')
