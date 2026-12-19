from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    expired = env['mail.mail'].search([
        ('model', '=', 'pb.huddle.join.check'),
        ('state', 'in', ('outgoing', 'exception')),
    ])
    expired.write({'state': 'cancel'})
