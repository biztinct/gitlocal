# -*- coding: utf-8 -*-
"""LEAVESETUP P1, on a database that already has this module.

Every company gets its four ready-made leave approval paths and one main path
per kind of leave it can see, read from what the kind says today
(`leave_validation_type`). Idempotent; makes no route and no binding, and
adopts no company — the phase is dark (`pb_lp_adopted` stays False).
"""
import logging

from odoo import SUPERUSER_ID, api

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    if not version:
        return
    env = api.Environment(cr, SUPERUSER_ID, {})
    companies = env['res.company'].sudo().search([])
    companies._lp_ensure_company()
    _logger.info('pb_leave_setup LEAVESETUP P1: approval paths ready for %s '
                 'compan(ies); none adopted', len(companies))
