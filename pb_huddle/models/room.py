from odoo import api, fields, models


class Room(models.Model):
    _name = 'pb.huddle.room'
    _description = 'Huddle room'

    name = fields.Char(required=True)
    tz = fields.Char(required=True, default='Australia/Sydney')
    company_id = fields.Many2one('res.company', required=True)
    ai_on = fields.Boolean(default=True)
    active = fields.Boolean(default=True)
    member_ids = fields.One2many('pb.huddle.member', 'room_id')
    active_user_ids = fields.Many2many('res.users', compute='_compute_active_users', store=True)
    agenda = fields.Json(default=list)
    last_morning_date = fields.Date()
    last_weekly_date = fields.Date()

    @api.depends('member_ids.active', 'member_ids.user_id')
    def _compute_active_users(self):
        for room in self:
            room.active_user_ids = room.member_ids.filtered('active').user_id
