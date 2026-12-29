"""Repeat the install-time repair on upgrade. Edited and repaired links are left alone."""


def migrate(cr, version):
    if version:
        from odoo import SUPERUSER_ID, api
        from odoo.addons.pb_me_portal_website.models.website import fix_footer_label
        fix_footer_label(api.Environment(cr, SUPERUSER_ID, {}))
