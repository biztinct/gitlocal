# -*- coding: utf-8 -*-
"""2.25.0 -> 2.26.0 (RFIT F3) — staff emails in the reader's language, and
the office clock of every country line.

1. The staff email catalogue: every company gets one row per staff notice
   (`staff_i18n_f3.STAFF_ORDER`) in English, Vietnamese and Bahasa
   Indonesia. `data/rfit_f3.xml` already ran the same seed during this
   upgrade; running it again here proves it idempotent (0, 0) in the log. A
   row somebody has edited is never written.
2. C3 (RF18): a country line with no office time zone gets its country's
   default (the table F2's seed used). A line that has one is never touched.

Every database; idempotent; nothing is deleted.
"""
import logging

from odoo import SUPERUSER_ID, api

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    if not version:
        return
    env = api.Environment(cr, SUPERUSER_ID, {})
    from odoo.addons.pb_hiring.models.countries_f2 import fill_office_clocks
    from odoo.addons.pb_hiring.models.staff_mail_f3 import seed_staff
    out = seed_staff(env)
    given, left = fill_office_clocks(env)
    _logger.info('pb_hiring 2.26.0 (RFIT F3): staff emails %s; office clocks given to %s '
                 'country lines, %s left without one', out, given, left)
