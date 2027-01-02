from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    # Match the invitation-only policy already used by both public websites.
    if cr.dbname == 'payobook':
        env = api.Environment(cr, SUPERUSER_ID, {})
        env['ir.config_parameter'].set_param('auth_signup.invitation_scope', 'b2b')
