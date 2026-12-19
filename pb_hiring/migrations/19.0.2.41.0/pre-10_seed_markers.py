"""Existing companies have already received the product starter lists."""

from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    params = env['ir.config_parameter']
    for company in env['res.company'].with_context(active_test=False).search([]):
        for prefix in ('pb_hiring.scorecards_laid.', 'pb_hiring.prejoin_laid.'):
            params.set_param(prefix + str(company.id), '1')
