from odoo import fields, models


class ResUsers(models.Model):
    _inherit = 'res.users'

    approval_supervisor_company_ids = fields.Many2many(
        'res.company', 'biz_approval_portal_supervisor_rel', 'user_id', 'company_id',
        string='Portal Supervisor in', groups='base.group_system', copy=False)

    def _portal_supervisor_companies(self):
        self.ensure_one()
        user = self.sudo()
        if not (user.active and user.share and user.has_group('base.group_portal')):
            return self.env['res.company']
        companies = user.approval_supervisor_company_ids & user.company_ids
        if not companies:
            return companies
        return self.env['hr.employee'].sudo().with_context(active_test=True).search([
            ('active', '=', True), ('user_id', '=', user.id),
            ('company_id', 'in', companies.ids),
        ]).company_id

    def _can_hold_approval_seat(self, company):
        self.ensure_one()
        user = self.sudo()
        return bool(user.active and company in user.company_ids and
                    (not user.share or company in user._portal_supervisor_companies()))
