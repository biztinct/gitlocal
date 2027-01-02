from odoo import fields, models


class Meeting(models.Model):
    _name = 'pb.huddle.meeting'
    _description = 'Huddle meeting'

    room_id = fields.Many2one('pb.huddle.room', required=True, index=True, ondelete='cascade')
    started_by = fields.Many2one('pb.huddle.member', required=True)
    started_at = fields.Datetime(required=True, default=fields.Datetime.now)
    ended_at = fields.Datetime()
    ended_by = fields.Many2one('pb.huddle.member')
    minutes_id = fields.Many2one('pb.huddle.minutes', ondelete='set null')
    _one_open = models.UniqueIndex('(room_id) WHERE ended_at IS NULL', 'A meeting is already running.')


class Minutes(models.Model):
    _name = 'pb.huddle.minutes'
    _description = 'Huddle minutes'
    _order = 'day_from desc, id desc'
    _rec_name = 'title'

    room_id = fields.Many2one('pb.huddle.room', required=True, index=True, ondelete='cascade')
    kind = fields.Selection([('week','Week'), ('meeting','Meeting'), ('request','On request')], required=True)
    day_from = fields.Date(required=True)
    day_to = fields.Date(required=True)
    meeting_id = fields.Many2one('pb.huddle.meeting', ondelete='cascade')
    title = fields.Char(required=True)
    summary = fields.Text()
    agenda = fields.Json(default=list)
    sections = fields.Json(default=dict)
    participant_ids = fields.Many2many('pb.huddle.member')
    state = fields.Selection([('live','Being written'), ('final','Final')], required=True, default='live')
    written_at = fields.Datetime()
    summary_sources = fields.Json(default=list)
    summary_pending = fields.Boolean()
    _one_week = models.UniqueIndex("(room_id, day_from) WHERE kind = 'week'", 'These weekly minutes already exist.')
    _one_meeting = models.Constraint('UNIQUE(meeting_id)', 'These meeting minutes already exist.')
