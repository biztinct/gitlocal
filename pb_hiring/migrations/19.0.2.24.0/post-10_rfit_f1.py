# -*- coding: utf-8 -*-
"""2.23.9 -> 2.24.0 (RFIT F1) — the rules that changed.

1. Roles that are open, filled or closed and carry no opening date get their
   creation date (RF-D11). Only empty dates are written.
2. Every offer's new sign-off record is set from where the offer already is:
   sent for sign-off / hiring manager agreed -> waiting; agreed or anything
   after it (an offer could not leave before it was agreed) -> agreed; not
   approved -> objected; being prepared -> not asked yet. Only offers still at
   the column's default ('none') are written.
3. On the rize database only: sign-offs are advisory (RF-D2), private notes
   are not shared (RF-D10), and the talent lead hears one day after the
   reminder (RF-D9).

Idempotent: a second run writes nothing new. Nothing is deleted. The 14 past
"Arranged" interviews on payobook's demo world are deliberately left as they
are — they are what the "How did the interview go?" dialog is for.
"""
import logging

_logger = logging.getLogger(__name__)

RIZE_PARAMS = {
    'pb_hiring.signoff_advisory': '1',
    'pb_hiring.note_sharing': '0',
    'pb_hiring.lead_late_days': '1',
}


def backfill_opened_on(cr):
    cr.execute("""
        UPDATE pb_hiring_requisition
           SET opened_on = create_date::date
         WHERE state IN ('open', 'filled', 'closed')
           AND opened_on IS NULL
           AND create_date IS NOT NULL""")
    return cr.rowcount


def init_signoff_state(cr):
    cr.execute("""
        UPDATE pb_hiring_offer
           SET signoff_state = CASE
                 WHEN state IN ('submitted', 'manager_ok') THEN 'waiting'
                 WHEN state IN ('hr_ok', 'sent', 'accepted', 'declined',
                                'signed', 'joined', 'dropped') THEN 'agreed'
                 WHEN state = 'refused' THEN 'objected'
                 ELSE 'none' END
         WHERE COALESCE(signoff_state, 'none') = 'none'
           AND state <> 'draft'""")
    return cr.rowcount


def migrate(cr, version):
    from odoo import SUPERUSER_ID, api
    opened = backfill_opened_on(cr)
    signoffs = init_signoff_state(cr)
    params = 0
    if cr.dbname == 'rize':
        env = api.Environment(cr, SUPERUSER_ID, {})
        ICP = env['ir.config_parameter'].sudo()
        for key, value in RIZE_PARAMS.items():
            if ICP.get_param(key) != value:
                ICP.set_param(key, value)
                params += 1
    _logger.info('pb_hiring 2.24.0 (RFIT F1): %s opening dates backfilled, %s '
                 'offer sign-offs initialised, %s rize switches set',
                 opened, signoffs, params)
