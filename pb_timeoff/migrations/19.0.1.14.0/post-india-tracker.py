"""Prepare the workbook settings for Rize India's next review."""
from datetime import date

from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    if cr.dbname != 'rize':
        return
    env = api.Environment(cr, SUPERUSER_ID, {})
    editions = env['pb.leave.policy.edition']
    opening = date(2027, 1, 1)
    family = [('code', '=', 'RIZE_TIMEOFF'), ('country_id.code', '=', 'IN')]
    current = editions.search(family + [('state', '=', 'published'), ('effective_from', '<', opening),
        '|', ('effective_to', '=', False), ('effective_to', '>=', date(2026, 12, 31))])
    for policy in current:
        if editions.search_count(family + [('company_id', '=', policy.company_id.id),
                                           ('effective_from', '=', opening)]):
            continue
        policy.copy({
            'name': 'Rize India · Annual leave 2027',
            'effective_from': opening,
            'source_reference': policy.source_reference + ' · India Leave Balance Tracker.xlsx (2026 India)',
            'annual_days': 20, 'carry_basis': 'service', 'carry_cap': 8, 'opening_cap': 45,
            'month_cutoff': 15, 'joiner_proration': 'half_month', 'exit_proration': 'review',
            'interpretation_notes': (policy.interpretation_notes or '') +
                '\nIndia tracker: review partial-month exits and confirm leave already taken before settlement.',
        })
