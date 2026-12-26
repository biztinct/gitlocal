from odoo import SUPERUSER_ID, api
from odoo.addons.rize_website import set_website_favicon


def migrate(cr, version):
    set_website_favicon(api.Environment(cr, SUPERUSER_ID, {}))
