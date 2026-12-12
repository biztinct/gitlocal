# -*- coding: utf-8 -*-
"""OPENROLE P2 — three starter stage templates for every company that
already has a Standard preset.

`seed_journey` (data/journey_seed.xml) lays them on every load as well; this
migration only makes the step explicit and logs it. Idempotent: a company is
remembered once its starters are laid (`pb_hiring.stage_starters_laid.<id>`)
and a company that already has a named template of its own gets none. Roles
that exist keep their stages; the new "Stage template" field on a role is left
empty for them (no backfill).
"""

import logging

from odoo import SUPERUSER_ID, api

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    if not version:
        return
    env = api.Environment(cr, SUPERUSER_ID, {})
    Preset = env['pb.hiring.stage.preset'].sudo().with_context(active_test=False)
    companies = Preset.search([('is_standard', '=', True)]).mapped('company_id')
    made = Preset._ensure_starters(companies) if companies else 0
    _logger.info('pb_hiring 2.33.0: %s starter stage templates made for %s '
                 'companies with a Standard preset', made, len(companies))
