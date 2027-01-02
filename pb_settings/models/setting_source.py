from odoo import api, fields, models
from odoo.tools.misc import format_date


class SettingSource(models.Model):
    """The source of a Settings step, written by the operation that applied it."""

    _name = 'pb.settings.source'
    _description = 'Setting source'
    _rec_name = 'step_ref'

    company_id = fields.Many2one('res.company', required=True, index=True, ondelete='cascade')
    step_ref = fields.Char(required=True, index=True)
    origin = fields.Selection([('form', 'Set-up form'), ('manual', 'Manual change'),
                               ('standard', 'Standard')], required=True)
    sentence = fields.Char(required=True)
    author_id = fields.Many2one('res.users', required=True, ondelete='restrict')
    answered_on = fields.Date(required=True)
    # Logical link to the optional onboarding module. It checks its own
    # permissions when opening the requirement, independently of Settings.
    requirement_id = fields.Integer()
    reader_group_id = fields.Many2one('res.groups', required=True, ondelete='restrict')

    @api.model
    def _for_steps(self, refs):
        if not refs or not self.env.user.has_group('base.group_user'):
            return {}
        # Find the current value first. Record rules below decide whether its
        # provenance is visible. A private update supersedes older public history.
        grouped = self.sudo()._read_group([('company_id', '=', self.env.company.id),
                                    ('step_ref', 'in', refs)], ['step_ref'], ['id:max'])
        result = {}
        for row in self.search([('id', 'in', [record_id for _, record_id in grouped])]):
            values = {'name': row.author_id.display_name, 'date': format_date(self.env, row.answered_on)}
            if row.origin == 'form':
                text = self.env._('Answered by %(name)s in the set-up form · %(date)s', **values)
            elif row.origin == 'manual':
                text = self.env._('Set by %(name)s · %(date)s', **values)
            else:
                text = self.env._('Standard choice. Nobody has changed it.')
            result[row.step_ref] = {'origin': row.origin, 'text': text, 'sentence': row.sentence,
                                    'requirement_id': row.requirement_id}
        return result
