# -*- coding: utf-8 -*-
"""OPENROLE P8 — the owner's answers of 2026-12-13 that touch stored data.

D4: the two seeded scorecards named after the old kind labels ("Non-tech",
"Go-to-market") are renamed "Business roles" / "Sales and marketing" — only
where the card still carries the seed's exact English name (by `seed_key`).
A name somebody typed is never touched.

D6: the starter stage templates laid before P3 get the usual interview plan
(`STARTER_PLANS`) — only an untouched one: active, the starter's name and
kind, its stage set unchanged, and no plan row at all. Existing roles are not
changed.

Both are idempotent: a second run changes nothing.
"""
import logging

from odoo import SUPERUSER_ID, api

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    if not version:
        return
    env = api.Environment(cr, SUPERUSER_ID, {})
    renamed = env['pb.hiring.scorecard']._rename_kind_seeds()
    added = env['pb.hiring.stage.preset']._fill_starter_plans()
    _logger.info('pb_hiring 19.0.2.40.0: %s seeded scorecard(s) renamed; '
                 'starter interview-plan rows added per company: %s',
                 renamed, added or 'none')
