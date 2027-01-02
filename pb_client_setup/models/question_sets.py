"""Shared question sets. Only the Plan service may change them."""
from odoo import Command, api, fields, models
from odoo.exceptions import UserError

from ..credentials import check_credentials


def _normal(name):
    return ''.join((name or '').casefold().split())


class QuestionSet(models.Model):
    _name = 'pb.cs.set'
    _description = 'Question set'
    _order = 'sequence, id'

    name = fields.Char(required=True, translate=True)
    code = fields.Char(copy=False)
    builtin = fields.Boolean()
    note = fields.Char(translate=True)
    area_ids = fields.Many2many('pb.cs.area')
    omitted_ids = fields.Many2many('pb.cs.question', string='Questions left out')
    plan_names = fields.Char()
    sequence = fields.Integer(default=100)
    active = fields.Boolean(default=True)

    # Also enforce uniqueness across concurrent saves from different companies.
    name_key = fields.Char(compute='_compute_name_key', store=True)
    _code_once = models.Constraint('unique(code)', 'This question set already exists.')
    _name_once = models.Constraint('unique(name_key)', 'Choose a different name for this set.')

    @api.depends('name', 'builtin')
    def _compute_name_key(self):
        for item in self:
            # NULL keeps future built-ins outside the custom-name constraint.
            item.name_key = False if item.builtin else _normal(item.with_context(lang='en_US').name)


class QuestionSetPlan(models.Model):
    _inherit = 'pb.cs.plan'

    set_id = fields.Many2one('pb.cs.set', ondelete='set null', copy=False, string='Question set')

    def _set_snapshot(self, *, editable=False):
        """Project every selection against the same catalogue, without changing the plan."""
        self.ensure_one()
        plan_name = self.env['ir.config_parameter'].sudo().get_param('pb_tenancy.plan_name') or ''
        commercial = _normal(plan_name)
        areas = self.env['pb.cs.area'].search([])
        fixed = areas.filtered('fixed')
        enabled = self.area_ids.filtered('enabled').area_id
        questions = self.env['pb.cs.question']._in_plan(self, areas, enabled=areas)
        questions -= self._unavailable_questions(questions)
        later = self._later_questions(questions)
        questions = questions.filtered(lambda q: q.id not in later)
        answered = self.env['pb.cs.question']
        if editable:
            answered = self._answered_questions() & (questions._for_topics(enabled) - self.omitted_ids)

        items = []
        matches = False
        for item in self.env['pb.cs.set'].search([]):
            topics = fixed | item.area_ids
            eligible = questions._for_topics(topics)
            visible = eligible - item.omitted_ids
            if item == self.set_id:
                matches = enabled == topics and (eligible - self.omitted_ids) == visible
            names = (item.plan_names or '').split(',')
            items.append(dict(id=item.id, name=item.name, note=item.note or self.env._('Saved mix of topics and questions'),
                              builtin=item.builtin,
                              topics=len(topics), questions=self._question_counts(visible)[0],
                              fits=bool(commercial and commercial in map(_normal, names)),
                              hidden=len(answered - visible)))
        return dict(sets=items, set_id=self.set_id.id, set_matches=matches, plan_name=plan_name,
                    can_edit_sets=editable)

    def _answered_questions(self):
        answers = self.env['pb.cs.answer'].search([('plan_id', '=', self.id), ('state', '=', 'answered')])
        return answers.filtered(lambda a: not a._start_unchecked()).question_id

    def _change_set(self, action, key, value):
        # change_plan checked the original user, the site and the lock. No
        # generic write ACL. Drop RPC defaults before elevating catalogue writes.
        sets = self.env['pb.cs.set'].with_context({}, lang='en_US').sudo()
        optional = self.area_ids.filtered(lambda row: not row.area_id.fixed)
        item = sets.browse()
        if action != 'save_set':
            if type(key) is not int or not (item := sets.search([('id', '=', key)], limit=1)):
                raise UserError(self.env._('Choose a question set on this page.'))
            if action != 'apply_set' and item.builtin:
                raise UserError(self.env._('You can only rename or delete a set you saved.'))
        if action == 'apply_set':
            # Count again under the plan lock, including answers added since
            # the page was opened. Ask again if the number has changed.
            topics = self.area_ids.area_id.filtered('fixed') | item.area_ids
            answered = self._answered_questions() & self._assigned_questions(False)
            hidden = len(answered - (answered._for_topics(topics) - item.omitted_ids))
            if hidden and (type(value) is not int or value != hidden):
                return dict(id=item.id, hidden=hidden)
            selected = optional.filtered(lambda row: row.area_id in item.area_ids)
            enabled = optional.filtered('enabled')
            (selected - enabled).write({'enabled': True})
            (enabled - selected).write({'enabled': False})
            self.write(dict(set_id=item.id, omitted_ids=[Command.set(item.omitted_ids.ids)]))
        elif action == 'delete_set':
            item.unlink()  # ON DELETE SET NULL leaves every plan's selection intact.
            self.invalidate_model(['set_id'])
        else:
            name = value.strip() if isinstance(value, str) else ''
            if not name:
                raise UserError(self.env._('Enter a name for this set.'))
            check_credentials(self.env, name)
            others = sets.with_context(active_test=False).search([('id', '!=', item.id if item else 0)])
            if any(_normal(name) in (_normal(other.name), _normal(other.with_context(lang=self.env.lang).name))
                   for other in others):
                raise UserError(self.env._('Choose a different name for this set.'))
            if action == 'rename_set':
                item.name = name
            else:
                item = sets.create(dict(name=name, area_ids=[Command.set(optional.filtered('enabled').area_id.ids)],
                                        omitted_ids=[Command.set(self.omitted_ids.ids)]))
                self.set_id = item.id
        return False
