from odoo import SUPERUSER_ID, api
from odoo.addons.pb_new_hire.models.india_scheme import configure_methods


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    for scheme in env['hr.formula.config'].search([('code','=','RIZE_IN_FOCUSED_2026'), ('country_code','=','IN'), ('state','=','active')]):
        configure_methods(scheme)
