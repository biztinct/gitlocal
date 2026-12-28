"""Commit the recovery marker together with the installed version."""
from odoo import SUPERUSER_ID, api
from odoo.addons.pb_client_setup.models.released_upgrade import STAMP


def migrate(cr, version):
    if version:
        api.Environment(cr, SUPERUSER_ID, {})['ir.config_parameter'].set_param(STAMP, 'needed')
