"""Check for old submissions after all installed apps have loaded."""
from odoo import SUPERUSER_ID, api
from odoo.addons.pb_client_setup.released import from_released_site
from odoo.addons.pb_client_setup.models.released_upgrade import convert


def migrate(cr, version):
    if from_released_site(version):
        convert(api.Environment(cr, SUPERUSER_ID, {}), rescan=True)
