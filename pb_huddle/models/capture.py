from odoo import fields, models

KINDS = ('task', 'date', 'decision', 'done', 'idea', 'vision', 'strategy', 'conflict', 'goal')
AI_KINDS = ('read', 'voice', 'language', 'ask', 'minutes', 'translate', 'doc', 'plan')


class Capture(models.Model):
    _name = 'pb.huddle.capture'
    _description = 'Huddle suggestion'
    helper_ids = fields.Many2many('pb.huddle.member')
    _order = 'id desc'

    room_id = fields.Many2one('pb.huddle.room', required=True, index=True, ondelete='cascade')
    message_id = fields.Many2one('pb.huddle.message', required=True, index=True, ondelete='cascade')
    kind = fields.Selection([(k, k.title()) for k in KINDS], required=True)
    evidence = fields.Char(size=200)
    matched_existing = fields.Boolean()
    text = fields.Char(required=True)
    owner_id = fields.Many2one('pb.huddle.member')
    measure = fields.Char(size=60)
    target = fields.Float()
    day = fields.Date()
    time = fields.Char()
    day_unclear = fields.Boolean()
    task_id = fields.Many2one('pb.huddle.task')
    decision_id = fields.Many2one('pb.huddle.decision')
    question = fields.Char()
    new_text = fields.Char()
    state = fields.Selection([(k, k.title()) for k in ('new', 'kept', 'dropped', 'lapsed', 'void')],
                             default='new', required=True, index=True)
    answered_by = fields.Many2one('pb.huddle.member')
    answered_at = fields.Datetime()
    result_model = fields.Char()
    result_id = fields.Integer()
    auto = fields.Boolean()
    auto_pending = fields.Boolean(index=True)


class Vote(models.Model):
    _name = 'pb.huddle.vote'
    _description = 'Huddle vote'

    room_id = fields.Many2one('pb.huddle.room', required=True, index=True, ondelete='cascade')
    decision_id = fields.Many2one('pb.huddle.decision', required=True, ondelete='cascade')
    question = fields.Char(required=True)
    new_text = fields.Char(required=True)
    state = fields.Selection([('open','Open'), ('passed','Passed'), ('failed','Closed')], default='open', required=True)
    opened_by = fields.Many2one('pb.huddle.member', required=True)
    opened_at = fields.Datetime(required=True, default=fields.Datetime.now)
    closes_at = fields.Datetime(required=True, index=True)
    message_id = fields.Many2one('pb.huddle.message', ondelete='set null')
    ballot_ids = fields.One2many('pb.huddle.ballot','vote_id')
    _one_open = models.UniqueIndex("(decision_id) WHERE state = 'open'")


class Ballot(models.Model):
    _name = 'pb.huddle.ballot'
    _description = 'Huddle vote answer'

    room_id = fields.Many2one('pb.huddle.room', required=True, index=True, ondelete='cascade')
    vote_id = fields.Many2one('pb.huddle.vote', required=True, index=True, ondelete='cascade')
    member_id = fields.Many2one('pb.huddle.member', required=True, ondelete='cascade')
    answer = fields.Selection([('yes','Yes'),('no','No')], required=True)
    _one_answer = models.Constraint('UNIQUE(vote_id, member_id)', 'Each member has one answer.')


class AILog(models.Model):
    _name = 'pb.huddle.ai.log'
    _description = 'Huddle AI usage'
    _log_access = False

    room_id = fields.Many2one('pb.huddle.room', required=True, index=True, ondelete='cascade')
    kind = fields.Selection([(k,k.title()) for k in AI_KINDS], required=True)
    at = fields.Datetime(default=fields.Datetime.now, required=True)
    ok = fields.Boolean()
    ms = fields.Integer()
    chars_in = fields.Integer()
    chars_out = fields.Integer()


class AIBudget(models.Model):
    _name = 'pb.huddle.ai.budget'
    _description = 'Huddle daily AI usage'
    _log_access = False

    room_id = fields.Many2one('pb.huddle.room', required=True, index=True, ondelete='cascade')
    day = fields.Date(required=True)
    kind = fields.Selection([(k,k.title()) for k in AI_KINDS], required=True)
    used = fields.Integer(default=0, required=True)
    _one_day = models.Constraint('UNIQUE(room_id, day, kind)', 'Daily usage is counted once per type.')


class Account(models.Model):
    _inherit = 'payroll.ai.config'

    purpose = fields.Selection(selection_add=[('huddle','Huddle')], ondelete={'huddle':'set default'})
