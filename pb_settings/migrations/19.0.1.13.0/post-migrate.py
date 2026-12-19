# -*- coding: utf-8 -*-
"""SETTINGSFLOW P4 — an existing database must not suddenly open its Settings
in "First time". Mark it live (main and every installed menu) — except the
tenant template, so every new tenant cloned from it starts in First time
(ledger SF-R14). A fresh install runs no migration, so a brand-new database is
not live either. The logic lives in `pb.settings._mark_existing_live`."""
import logging

from odoo import SUPERUSER_ID, api

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    if not version:
        return
    env = api.Environment(cr, SUPERUSER_ID, {})
    made = env['pb.settings']._mark_existing_live()
    _logger.info('pb_settings P4 post-migrate on %s: %s', cr.dbname, ', '.join(made) or 'nothing set')
