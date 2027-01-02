from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    if version:
        env = api.Environment(cr, SUPERUSER_ID, {})
        env['pb.hiring.message.template']._joining_seed(existing_only=True)
