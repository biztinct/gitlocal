# -*- coding: utf-8 -*-
"""RFIT F1 — the payload keys the rules that changed add to the screens.

E (RF-D5): `no_recruiter` on every role row — sent in (or open) and nobody
on it — so the board's row reads "No recruiter yet" in amber.

Each key is its own probe (R92): a payload addition that fails answers
nothing rather than taking the screen down.
"""

import logging

from odoo import api, models

_logger = logging.getLogger(__name__)


class PbHiringRfitRules(models.AbstractModel):
    _inherit = 'pb.hiring'

    @api.model
    def _row(self, req):
        row = super()._row(req)
        try:
            rec = req.sudo()
            row['no_recruiter'] = bool(
                not rec.recruiter_id and rec.state != 'closed'
                and (rec.state == 'open'
                     or rec.request_state in ('sent_in', 'hr_ok', 'agreed')))
        except Exception:               # noqa: BLE001 — a chip is a courtesy
            _logger.info('pb_hiring: no recruiter flag for %s', req.id,
                         exc_info=True)
        return row
