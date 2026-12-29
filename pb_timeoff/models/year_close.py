"""Reviewed external balances and append-only corrections to January carry."""
from datetime import date

from odoo import _, fields, models
from odoo.exceptions import UserError


class YearClose(models.Model):
    _name = 'pb.leave.year.close'
    _description = 'Annual leave closing review'
    _order = 'id desc'

    employee_id = fields.Many2one('hr.employee', required=True, index=True, ondelete='restrict')
    leave_type_id = fields.Many2one('hr.leave.type', required=True, ondelete='restrict')
    edition_id = fields.Many2one('pb.leave.policy.edition', required=True, ondelete='restrict')
    year = fields.Integer(required=True, index=True)  # opening year
    joined = fields.Date(required=True)
    closing = fields.Float(required=True)
    carry = fields.Float(required=True)
    previous_carry = fields.Float(required=True)
    reason = fields.Char(required=True)
    reviewer_id = fields.Many2one('res.users', required=True, ondelete='restrict')
    revision = fields.Integer(required=True)
    _version = models.Constraint('unique(employee_id, leave_type_id, year, revision)',
                                 'The closing balance changed. Preview it again.')

    def _check_source(self, policy, joined):
        self.ensure_one()
        employee = self.employee_id
        actual = employee.date_of_joining if 'date_of_joining' in employee._fields else employee.first_contract_date
        if (self.joined != joined or actual != joined or self.edition_id != policy
                or employee.company_id != policy.company_id or employee.pb_leave_country_id != policy.country_id):
            raise UserError(_('Check the joining date and policy against the closing review.'))

    def _replace_carry(self, prior):
        """An approved replacement preserves the original posting and its allocation."""
        self.ensure_one()
        policy, employee, kind = self.edition_id, self.employee_id, self.leave_type_id
        settings = self.env['pb.leave.policy.year.opening']._planning(policy.company_id, self.year)
        end = fields.Date.to_date(settings['expires']) if settings['enabled'] else date(self.year, 12, 31)
        if prior.allocation_id:
            end = prior.allocation_id.date_to
        if not end or end < fields.Date.today():
            raise UserError(_('The carry has expired. Review the balance with payroll.'))
        replacement = policy._create_posting(
            employee, kind, self.year, 'carry', 'carry-review:%s' % self.id, self.carry,
            date(self.year, 1, 1), end, source_days=self.closing, lapsed_days=self.closing-self.carry,
            review_reference=self.reason, service_start=self.joined)
        if self.carry and replacement.allocation_id.state != 'validate':
            raise UserError(_('Check approval of the replacement carry.'))
        if prior.allocation_id:
            prior.allocation_id.action_refuse()
        return replacement


class ClosingPolicy(models.Model):
    _inherit = 'pb.leave.policy.edition'

    def _reviewed_close(self, employee, kind, year):
        return self.env['pb.leave.year.close'].sudo().search([
            ('employee_id', '=', employee.id), ('leave_type_id', '=', kind.id),
            ('edition_id.company_id', '=', self.company_id.id), ('year', '=', year)], limit=1)


class ScheduledOpening(models.Model):
    _inherit = 'pb.leave.policy.year.opening'

    def _left_before_opening(self):
        self.ensure_one()
        return self.employee_id._left_before_leave_year(self.year)


class ClosingEmployee(models.Model):
    _inherit = 'hr.employee'

    def _left_before_leave_year(self, year):
        self.ensure_one()
        start = date(year, 1, 1)
        version = self.sudo().current_version_id
        if any(version[field] and version[field] < start for field in
               ('departure_date', 'contract_date_end') if field in version._fields):
            return True
        if 'pb.resignation' in self.env:
            domain = [('employee_id', '=', self.id), ('state', '=', 'approved'),
                      ('approved_lwd', '!=', False), ('approved_lwd', '<', start)]
            if 'date_of_joining' in self._fields and self.sudo().date_of_joining:
                domain.append(('approved_lwd', '>=', self.sudo().date_of_joining))
            return bool(self.env['pb.resignation'].sudo().search_count(domain, limit=1))
        return False
