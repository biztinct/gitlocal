from odoo import fields, models


class ResUsers(models.Model):
    _inherit = 'res.users'

    approval_supervisor_company_ids = fields.Many2many(
        'res.company', 'biz_approval_portal_supervisor_rel', 'user_id', 'company_id',
        string='Portal Supervisor in', groups='base.group_system', copy=False)

    approval_supervisor_blocked_company_ids = fields.Many2many(
        'res.company', 'biz_approval_portal_supervisor_block_rel', 'user_id', 'company_id',
        string='Portal Supervisor removed in', groups='base.group_system', copy=False)

    def _portal_supervisor_employee_domain(self, company):
        """Match a manager and an active direct report in the same company."""
        return [('active', '=', True), ('company_id', '=', company.id),
                ('child_ids', 'any', [('active', '=', True), ('company_id', '=', company.id)])]

    def _portal_supervisor_companies(self):
        self.ensure_one()
        user = self.sudo()
        if not (user.active and user.share and user.has_group('base.group_portal')):
            return self.env['res.company']
        companies = user.company_ids - user.approval_supervisor_blocked_company_ids
        employees = self.env['hr.employee'].sudo()
        manual = companies & user.approval_supervisor_company_ids
        eligible = employees.search([('user_id', '=', user.id), ('active', '=', True),
                                     ('company_id', 'in', manual.ids)]).company_id
        for company in companies - manual:
            if employees.search_count([('user_id', '=', user.id)] +
                                      user._portal_supervisor_employee_domain(company), limit=1):
                eligible |= company
        return eligible

    def _can_hold_approval_seat(self, company):
        self.ensure_one()
        user = self.sudo()
        return bool(user.active and company in user.company_ids and
                    (not user.share or company in user._portal_supervisor_companies()))
