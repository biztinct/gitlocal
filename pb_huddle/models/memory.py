from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class RoomItem(models.AbstractModel):
    _name = 'pb.huddle.item'
    _description = 'Huddle record'

    room_id = fields.Many2one('pb.huddle.room', required=True, index=True, ondelete='cascade')
    source_message_id = fields.Many2one('pb.huddle.message', ondelete='set null')
    added_by = fields.Many2one('pb.huddle.member', required=True)


class Task(models.Model):
    _name = 'pb.huddle.task'
    _inherit = 'pb.huddle.item'
    _description = 'Huddle task'
    helper_ids = fields.Many2many('pb.huddle.member')

    name = fields.Char(required=True)
    milestone = fields.Boolean()
    time = fields.Char(size=5)
    owner_id = fields.Many2one('pb.huddle.member', required=True, index=True)
    day = fields.Date()
    goal_id = fields.Many2one('pb.huddle.goal', ondelete='set null')
    state = fields.Selection([('open', 'Open'), ('done', 'Done')], required=True, default='open')
    state_history = fields.Json(default=list)
    done_at = fields.Datetime()
    done_by = fields.Many2one('pb.huddle.member')
    assigned_at = fields.Datetime(required=True, default=fields.Datetime.now)
    active = fields.Boolean(default=True)
    late = fields.Boolean(compute='_compute_late')

    def _history(self):
        self.ensure_one()
        if self.state_history:
            return list(self.state_history)
        history = [[fields.Datetime.to_string(self.create_date), 'open']]
        if self.done_at:
            history.append([fields.Datetime.to_string(self.done_at), 'done'])
        if not self.active:
            history.append([fields.Datetime.to_string(self.write_date), 'removed'])
        return history

    def _transition(self, state, at):
        return [*self._history(), [fields.Datetime.to_string(at), state]]

    @api.depends('day', 'state', 'room_id.tz')
    def _compute_late(self):
        for row in self:
            today = fields.Date.context_today(row.with_context(tz=row.room_id.tz))
            row.late = bool(row.state == 'open' and row.day and row.day < today)


class Event(models.Model):
    _name = 'pb.huddle.event'
    _inherit = 'pb.huddle.item'
    _description = 'Huddle date'

    name = fields.Char(required=True)
    day = fields.Date(required=True, index=True)
    time = fields.Char()
    attendee_ids = fields.Many2many('pb.huddle.member')
    note = fields.Char()
    changed_at = fields.Datetime(required=True, default=fields.Datetime.now)
    reminded = fields.Boolean()
    active = fields.Boolean(default=True)


class Decision(models.Model):
    _name = 'pb.huddle.decision'
    _inherit = 'pb.huddle.item'
    _description = 'Huddle decision'
    _rec_name = 'text'

    text = fields.Char(required=True)
    state = fields.Selection([('agreed', 'Agreed'), ('replaced', 'Replaced')], default='agreed', required=True)
    kept_at = fields.Datetime(required=True, default=fields.Datetime.now)
    agree_ids = fields.Many2many('pb.huddle.member')
    replaced_by_id = fields.Many2one('pb.huddle.decision', ondelete='restrict')
    replaces_id = fields.Many2one('pb.huddle.decision', ondelete='restrict')
    change_author_name = fields.Char(readonly=True)
    replaced_at = fields.Datetime()

    def write(self, values):
        if 'text' in values and any(row.text != values['text'] for row in self):
            raise ValidationError(_('An agreed decision keeps its wording.'))
        return super().write(values)


class Goal(models.Model):
    _name = 'pb.huddle.goal'
    _inherit = 'pb.huddle.item'
    _description = 'Huddle goal'
    helper_ids = fields.Many2many('pb.huddle.member')
    _order = 'sequence, id'

    name = fields.Char(required=True)
    target_day = fields.Date()
    owner_id = fields.Many2one('pb.huddle.member', ondelete='set null')
    measure = fields.Char(size=60)
    target = fields.Float()
    current = fields.Float()
    money = fields.Boolean()
    number_at = fields.Datetime()
    number_by = fields.Many2one('pb.huddle.member', ondelete='set null')
    strategy_key = fields.Char()
    touched_at = fields.Datetime(default=fields.Datetime.now)
    task_ids = fields.One2many('pb.huddle.task', 'goal_id')
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)


class Idea(models.Model):
    _name = 'pb.huddle.idea'
    _inherit = 'pb.huddle.item'
    _description = 'Parked idea'
    _rec_name = 'text'

    text = fields.Char(required=True)
    said_by = fields.Many2one('pb.huddle.member', required=True)
    state = fields.Selection([('parked', 'Parked'), ('task', 'Task'), ('dropped', 'Dropped')],
                             default='parked', required=True)
    task_id = fields.Many2one('pb.huddle.task')


class Brief(models.Model):
    _name = 'pb.huddle.brief'
    _inherit = 'pb.huddle.item'
    _description = 'Huddle vision and strategy'
    helper_ids = fields.Many2many('pb.huddle.member')
    owner_id = fields.Many2one('pb.huddle.member')
    _order = 'sequence, id'
    _rec_name = 'text'

    kind = fields.Selection([('vision', 'Vision'), ('strategy', 'Strategy')], required=True)
    title = fields.Char()
    text = fields.Text(required=True)
    sequence = fields.Integer()
    key = fields.Char()
    version = fields.Integer(required=True)
    current = fields.Boolean(default=True)
    author_id = fields.Many2one('pb.huddle.member', required=True)
    written_at = fields.Datetime(required=True, default=fields.Datetime.now)
