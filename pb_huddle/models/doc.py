from odoo import fields, models

from .doc_reader import UNITS


def choices(values):
    return [(value, value.title()) for value in values]


class Document(models.Model):
    _name = 'pb.huddle.doc'
    _description = 'Huddle file'
    _order = 'id desc'

    room_id = fields.Many2one('pb.huddle.room', required=True, index=True, ondelete='cascade')
    message_id = fields.Many2one('pb.huddle.message', required=True, index=True, ondelete='cascade')
    attachment_id = fields.Many2one('ir.attachment', index=True, ondelete='set null')
    sender_id = fields.Many2one('pb.huddle.member', required=True, ondelete='cascade')
    name = fields.Char(required=True)
    kind = fields.Selection(choices(UNITS), required=True)
    state = fields.Selection(choices(('waiting', 'reading', 'read', 'part', 'unreadable', 'failed', 'private', 'forgotten', 'old')), required=True)
    unit = fields.Selection(choices(('page', 'part', 'slide', 'sheet', 'photo')), required=True)
    doc_type = fields.Selection(choices(('contract', 'plan', 'report', 'other')))
    look_day = fields.Date()
    look_count = fields.Integer()
    places_total = fields.Integer()
    places_read = fields.Integer()
    places = fields.Json(groups='base.group_no_one')
    vision = fields.Char(size=200, groups='base.group_no_one')
    vision_place = fields.Char(groups='base.group_no_one')
    summary = fields.Char(size=300)
    sender_locked = fields.Boolean()
    attempts = fields.Integer()
    read_at = fields.Datetime()
    forgotten_at = fields.Datetime()
    forgotten_by = fields.Many2one('pb.huddle.member')
    find_ids = fields.One2many('pb.huddle.find', 'doc_id')
    _unique_attachment = models.Constraint('UNIQUE(attachment_id)', 'This file already belongs to a message.')


class Finding(models.Model):
    _name = 'pb.huddle.find'
    _description = 'Huddle file suggestion'
    helper_ids = fields.Many2many('pb.huddle.member')
    title = fields.Char(size=60)
    unknown_names = fields.Char(size=120)
    _order = 'sequence, id'

    doc_id = fields.Many2one('pb.huddle.doc', required=True, index=True, ondelete='cascade')
    room_id = fields.Many2one(related='doc_id.room_id', store=True, index=True)
    message_id = fields.Many2one(related='doc_id.message_id', store=True, index=True)
    sequence = fields.Integer()
    kind = fields.Selection(choices(('date', 'owe', 'task', 'decision', 'goal', 'strategy', 'clash')), required=True)
    text = fields.Char(size=200)
    measure = fields.Char(size=60)
    target = fields.Float()
    owner_id = fields.Many2one('pb.huddle.member')
    day = fields.Date()
    place = fields.Char()
    quote = fields.Text(groups='base.group_no_one')
    ticked = fields.Boolean()
    caution = fields.Boolean()
    from_photo = fields.Boolean()
    extra = fields.Boolean()
    anchor_id = fields.Many2one('pb.huddle.find')
    days_before = fields.Integer()
    decision_id = fields.Many2one('pb.huddle.decision')
    new_text = fields.Char(size=200)
    question = fields.Char(size=200)
    state = fields.Selection(choices(('new', 'kept', 'dropped', 'void')), default='new', required=True)
    answered_by = fields.Many2one('pb.huddle.member')
    answered_at = fields.Datetime()
    result_model = fields.Char()
    result_id = fields.Integer()


class Message(models.Model):
    _inherit = 'pb.huddle.message'

    doc_ids = fields.One2many('pb.huddle.doc', 'message_id')
