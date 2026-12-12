from odoo import fields, models


class Member(models.Model):
    _name = 'pb.huddle.member'
    _description = 'Huddle member'
    _rec_name = 'user_id'

    room_id = fields.Many2one('pb.huddle.room', required=True, index=True, ondelete='cascade')
    user_id = fields.Many2one('res.users', required=True, index=True)
    role = fields.Selection([('admin', 'Admin'), ('member', 'Member')], default='member', required=True)
    colour_index = fields.Integer()
    active = fields.Boolean(default=True)
    joined_at = fields.Datetime(default=fields.Datetime.now)
    last_seen_message_id = fields.Many2one('pb.huddle.message', ondelete='set null')
    catch_up_since = fields.Datetime()
    last_seen_at = fields.Datetime()
    present_until = fields.Datetime()
    alert_mode = fields.Selection([
        ('all', 'Everything'), ('mine', 'Only what involves me'), ('none', 'Nothing'),
    ], default='mine', required=True)
    voice_lang = fields.Selection([('en', 'English'), ('spoken', 'The language spoken')], default='en', required=True)
    invited_by = fields.Many2one('pb.huddle.member', ondelete='set null')
    invite_sent_at = fields.Datetime()

    _one_membership = models.Constraint('UNIQUE(room_id,user_id)', 'This person is already in the room.')
