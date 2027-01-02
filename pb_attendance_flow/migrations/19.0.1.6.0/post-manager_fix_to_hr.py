# -*- coding: utf-8 -*-
"""TIMESHEETS stage 1, fix round 1 — a manager's own fix goes to HR.

The default "Attendance corrections" route had one step, "Their manager". A
line manager fixing a direct report is that manager, so the independence rule
refused them and nobody else was named: the fix stayed "Stuck". From 1.6.0 the
default step is the manager, or HR when the manager sent it in
(`attendance_correction_approval.default_definition`).

A company whose route is STILL EXACTLY the old default gets a new published
revision with the new step. A route the company has changed is left alone and
named in the log: it is the company's own decision. Requests already under way
keep the revision they were given. Each company runs under its own savepoint.
"""
import logging

from odoo import SUPERUSER_ID, api

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    if not version:
        return
    env = api.Environment(cr, SUPERUSER_ID, {})
    from odoo.addons.pb_attendance_flow.models.attendance_correction_approval import (
        upgrade_default_routes,
    )
    try:
        upgrade_default_routes(env)
    except Exception:       # noqa: BLE001 — an upgrade must not die here
        _logger.exception('pb_attendance_flow 1.6.0: the correction routes '
                          'could not be upgraded')
