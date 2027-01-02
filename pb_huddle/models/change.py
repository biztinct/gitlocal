from odoo import fields, models


class Change(models.Model):
    _name = 'pb.huddle.change'
    _description = 'Huddle room update'

    room_id = fields.Many2one('pb.huddle.room', required=True, index=True, ondelete='cascade')
    model = fields.Char(required=True)
    res_id = fields.Integer(required=True)
    op = fields.Selection([('save', 'Save'), ('gone', 'Remove')], required=True)
    at = fields.Datetime(default=fields.Datetime.now, required=True)
