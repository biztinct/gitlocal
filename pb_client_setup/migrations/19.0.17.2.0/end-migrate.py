"""Only convert once every installed app has registered its settings."""
from odoo import SUPERUSER_ID, api
from odoo.addons.pb_client_setup.models.released_upgrade import convert
from odoo.addons.pb_client_setup.released import released_upgrade


def migrate(cr, version):
    if released_upgrade(version):
        convert(api.Environment(cr, SUPERUSER_ID, {}), initial=True)
