# Part of Payobook. See LICENSE file for full copyright and licensing details.
"""TIMEOFF2 P5 — "Change a balance": days added by HR, and days taken away.

Owner ruling O6: taking days away is an HR-entered "Balance correction" with a
reason, shown in the person's leave record. No earlier grant is rewritten — a
regular allocation must be > 0 (stock CHECK, gotcha G4), and policy postings
are frozen evidence.

``pb.leave.correction`` holds BOTH directions, one row per change:

* ``kind = 'add'``    — the days were added as an ordinary allocation, created
  and approved AS THE REAL USER through stock (``allocation_id``). The row
  only marks that allocation as "Changed by HR" in the leave record.
* ``kind = 'remove'`` — a balance correction. Nothing in stock stores it, so
  ONE rule makes every reader see it:

  1. stock: ``hr.employee._get_consumed_leaves`` (below) charges the corrected
     days to the person's allocations of that kind AFTER their leave, in
     stock's own order (dated allocations by end date, then the ones without
     an end; accrual allocations are never charged), counting them as taken.
     So ``remaining_leaves`` / ``virtual_remaining_leaves``, the request check
     (``_check_validity``), the employee's preview and every policy job that
     reads stock's numbers see the lower balance. What cannot be charged is
     stock's own "excess" for that date — the request check then refuses a
     request exactly as it refuses one that is over the balance.
  2. Payobook's board: ``pb.timeoff._pb_balance_numbers`` subtracts the live
     corrections (``_pb_correction_live`` — the part not charged to an
     allocation that has since run out, so nothing is counted twice with
     ``_pb_expired_parts``).

A row is never edited and never deleted (the record is the evidence); a
correction is undone by adding the days back (``undo_of_id``).
"""

from collections import defaultdict
from datetime import datetime

from odoo import _, api, fields, models
from odoo.exceptions import UserError

#: How close two numbers of days must be to be "the same" (stock rounds to 2).
_EPS = 0.00001


class PbLeaveCorrection(models.Model):
    _name = 'pb.leave.correction'
    _description = 'Balance change by HR'
    _order = 'date desc, id desc'

    employee_id = fields.Many2one('hr.employee', string='Employee', required=True,
                                  ondelete='cascade', index=True)
    leave_type_id = fields.Many2one('hr.leave.type', string='Kind of leave', required=True,
                                    ondelete='cascade', index=True)
    company_id = fields.Many2one('res.company', string='Company', required=True, index=True)
    kind = fields.Selection([('add', 'Days added'), ('remove', 'Days taken away')],
                            string='Change', required=True)
    days = fields.Float(string='Days', required=True, digits=(8, 4))
    reason = fields.Char(string='Reason', required=True)
    date = fields.Date(string='Date', required=True, default=fields.Date.context_today)
    allocation_id = fields.Many2one('hr.leave.allocation', string='Allocation',
                                    ondelete='set null', index=True)
    undo_of_id = fields.Many2one('pb.leave.correction', string='Undoes', ondelete='set null',
                                 index=True)

    _days_positive = models.Constraint('CHECK(days > 0)', 'A change of balance is a positive number of days.')
    _one_undo = models.Constraint('unique(undo_of_id)', 'This correction has already been undone.')

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if not (vals.get('reason') or '').strip():
                raise UserError(_('Write a reason for the change.'))
            if vals.get('employee_id') and not vals.get('company_id'):
                vals['company_id'] = self.env['hr.employee'].sudo().browse(
                    vals['employee_id']).company_id.id
        return super().create(vals_list)

    def write(self, vals):
        # the evidence is never rewritten; ORM-internal bookkeeping (no
        # field of ours) is let through
        if set(vals) & set(self._fields) - {'write_date', 'write_uid'}:
            raise UserError(_('A balance change cannot be edited. Undo it by adding the days back.'))
        return super().write(vals)

    def unlink(self):
        raise UserError(_('A balance change cannot be deleted. Undo it by adding the days back.'))

    def _compute_display_name(self):
        for row in self:
            row.display_name = '%s · %s · %s' % (row.employee_id.name or '', row.leave_type_id.name or '',
                                                 row.reason or '')


class HrEmployeeLeaveCorrection(models.Model):
    _inherit = 'hr.employee'

    def _get_consumed_leaves(self, leave_types, target_date=False, ignore_future=False):
        """Stock's consumption, then the balance corrections charged on top
        (see the module docstring). Called without corrections it returns
        exactly stock's answer."""
        result = super()._get_consumed_leaves(leave_types, target_date=target_date,
                                              ignore_future=ignore_future)
        employees = self or self._get_contextual_employee()
        if not employees or not leave_types or 'pb.leave.correction' not in self.env:
            return result
        on_date = fields.Date.to_date(target_date) if target_date else fields.Date.today()
        if isinstance(on_date, datetime):
            on_date = on_date.date()
        domain = [('employee_id', 'in', employees.ids), ('leave_type_id', 'in', leave_types.ids),
                  ('kind', '=', 'remove')]
        if ignore_future:
            domain.append(('date', '<=', on_date))
        rows = self.env['pb.leave.correction'].sudo().search(domain, order='date, id')
        if not rows:
            return result
        consumed, extra = result
        by_pair = defaultdict(list)
        for row in rows:
            by_pair[(row.employee_id.id, row.leave_type_id.id)].append(row)
        for employee in employees:
            for leave_type in leave_types:
                todo = by_pair.get((employee.id, leave_type.id))
                if not todo or not leave_type.requires_allocation:
                    continue
                data = consumed[employee][leave_type]
                hourly = leave_type.request_unit == 'hour'
                allocs = [a for a in data if a]
                dated = sorted((a for a in allocs if a.date_to), key=lambda a: (a.date_to, a.id))
                rest = sorted((a for a in allocs if not a.date_to and a.allocation_type == 'regular'),
                              key=lambda a: a.id)
                order = [a for a in dated if a.allocation_type == 'regular'] + rest
                for row in todo:
                    need_days = row.days
                    for alloc in order:
                        if need_days <= _EPS:
                            break
                        if alloc.date_from > row.date or (alloc.date_to and alloc.date_to < row.date):
                            continue
                        vals = data[alloc]
                        ratio = alloc._pb_unit_ratio() if hourly else 1.0
                        room = vals.get('virtual_remaining_leaves', 0.0)
                        if room <= _EPS:
                            continue
                        take = min(room, need_days * ratio)
                        vals['virtual_remaining_leaves'] -= take
                        vals['remaining_leaves'] -= take
                        vals['virtual_leaves_taken'] += take
                        vals['leaves_taken'] += take
                        vals['pb_corrected'] = vals.get('pb_corrected', 0.0) + take
                        vals['pb_corrected_days'] = vals.get('pb_corrected_days', 0.0) + take / ratio
                        need_days -= take / ratio
                    if need_days > _EPS:
                        # what no allocation can hold: stock's own "excess" on
                        # the correction's date, so the request check refuses a
                        # request that would need these days
                        amount = need_days * (employee._get_hours_per_day(row.date) or 8.0) \
                            if hourly else need_days
                        excess = extra[employee][leave_type]['excess_days']
                        cur = excess.get(row.date)
                        if cur and cur.get('amount'):
                            cur = dict(cur, amount=cur['amount'] + amount, is_virtual=False)
                        else:
                            cur = {'amount': amount, 'is_virtual': False, 'leave_id': False}
                        excess[row.date] = cur
        return result


class HrLeaveAllocationUnit(models.Model):
    _inherit = 'hr.leave.allocation'

    def _pb_unit_ratio(self):
        """Hours in one of this allocation's days (an hour kind is counted in
        hours by stock, in days by the board) — the same conversion
        ``_pb_expired_compute`` uses."""
        self.ensure_one()
        hours = self.number_of_hours_display or 0.0
        if self.number_of_days and hours:
            return hours / self.number_of_days
        return self.employee_id._get_hours_per_day(self.date_from) or 8.0
