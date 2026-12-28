"""Commit the recovery marker together with the installed version."""
from odoo import SUPERUSER_ID, api
from odoo.addons.pb_client_setup.released import from_released_site
from odoo.addons.pb_client_setup.models.released_upgrade import ATTEMPTS, STAMP


def migrate(cr, version):
    if from_released_site(version):
        params = api.Environment(cr, SUPERUSER_ID, {})['ir.config_parameter']
        params.set_param(ATTEMPTS, False)
        params.set_param(STAMP, 'needed')
