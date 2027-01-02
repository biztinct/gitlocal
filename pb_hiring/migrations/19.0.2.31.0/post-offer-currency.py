from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    """Correct unused drafts that still carry the former budget default."""
    env = api.Environment(cr, SUPERUSER_ID, {})
    offers = env['pb.hiring.offer'].search([
        ('state', '=', 'draft'), ('requisition_id.country_id', '!=', False),
        ('line_ids', '=', False), ('rendered_html', '=', False),
        ('attachment_id', '=', False), ('signed_attachment_id', '=', False),
        ('pb_envelope_id', '=', False), ('pb_cost_profile_id', '=', False),
        ('sent_on', '=', False),
    ])
    for offer in offers:
        role = offer.requisition_id
        local = role.country_id.currency_id
        if local and offer.currency_id == role.currency_id and offer.currency_id != local:
            offer.write({'currency_id': local.id})
