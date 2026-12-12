# -*- coding: utf-8 -*-
"""LEAVESETUP P2, on a database that already has this module.

Every company whose leave route still says exactly what the seed laid
(`_lp_legacy_is_default`, LS3) is switched onto its approval paths
(`_lp_adopt`) — a change nobody notices, since each kind already names its
ready-made path. A customised route, no route, or "no approval needed" is left
as it is and listed on the page with a preview. One line per company in the
log; a company that fails is left as it was and never fails the upgrade.
"""
import logging

from odoo import SUPERUSER_ID, api

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    if not version:
        return
    env = api.Environment(cr, SUPERUSER_ID, {})
    done = env['res.company'].sudo().search([])._lp_auto_adopt()
    _logger.info('pb_leave_setup LEAVESETUP P2: %s compan(ies) adopted, %s left',
                 sum(1 for row in done if row[1] == 'adopted'),
                 sum(1 for row in done if row[1] == 'left'))
