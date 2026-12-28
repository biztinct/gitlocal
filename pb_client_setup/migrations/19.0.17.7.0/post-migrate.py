"""Commit the recovery marker together with the installed version."""
from odoo import SUPERUSER_ID, api
from odoo.addons.pb_client_setup.released import released_upgrade
from odoo.addons.pb_client_setup.models.released_upgrade import ATTEMPTS, STAMP


def migrate(cr, version):
    if released_upgrade(version):
        params = api.Environment(cr, SUPERUSER_ID, {})['ir.config_parameter']
        params.set_param(ATTEMPTS, False)
        params.set_param(STAMP, 'needed')
