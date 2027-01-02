"""Durable, company-scoped recalculation after a rule version is activated."""
import logging
import json
from odoo import api, fields, models, _
from odoo.exceptions import UserError, MissingError, AccessError
from .policy import _CALC_TOKEN

_logger = logging.getLogger(__name__)


class WorkRecalculation(models.Model):
    _name = 'pb.work.recalculation'
    _description = 'Attendance update after a rule change'
    _order = 'id'

    rule_id = fields.Many2one('pb.work.rules', required=True, ondelete='cascade', index=True)
    roster_id = fields.Many2one('hr.shift.planning', required=True, ondelete='cascade', index=True)
    company_id = fields.Many2one('res.company', required=True, index=True)
    state = fields.Selection([('queued', 'Waiting'), ('done', 'Updated'),
                              ('review', 'Needs review'), ('skipped', 'Newer rules apply')],
                             required=True, default='queued', index=True)
    note = fields.Text()
    range_key = fields.Char(index=True)
    range_first = fields.Date()
    range_last = fields.Date()
    range_day = fields.Date()
    _unique = models.Constraint('UNIQUE(rule_id, roster_id)', 'This attendance is already queued.')

    def _run_one(self):
        self.ensure_one()
        row = self.roster_id
        if self.range_day and (row.date != self.range_day or row.company_id != self.company_id
                               or self.rule_id.company_id != self.company_id):
            raise UserError(_('The shift moved after the preview. Check the roster.'))
        current = self.env['pb.work.rules']._for_day(row.company_id, row.date)
        if current != self.rule_id:
            self.write({'state': 'skipped', 'note': _('A newer rule version applies to this day.')})
            return
        if row.state == 'completed':
            raise UserError(_('This roster day is completed. Reopen it before updating its attendance.'))
        if row.state != 'published':
            raise UserError(_('Publish this roster day, then try again.'))
        if row.pb_policy_id.state != 'active':
            raise UserError(_('Activate the attendance policy for this roster day, then try again.'))
        row._assert_unfrozen()
        guard = self.env['pb.clock.pairing']._guards(row.employee_id, {row.date}).get(row.date)
        if guard:
            raise UserError(_('This day is protected. Review its attendance or payroll approval before reopening it.'))
        requests = self.env['hr.overtime.request'].search([
            ('employee_id', '=', row.employee_id.id), ('date', '=', row.date),
            ('state', 'in', ['submitted', 'approved'])], limit=1)
        if requests:
            raise UserError(_('Overtime has been submitted or approved. Return it to draft before updating this day.'))
        if not row._process_calculation():
            self.write({'state': 'review', 'note': row.pb_calculation_status or _('Check this attendance before trying again.')})
            return
        row.with_context(_attendance_calc=_CALC_TOKEN).write({'pb_calculation_checked_at': fields.Datetime.now()})
        review = json.loads(row.pb_calculation_json or '{}').get('overtime_review')
        self.write({'state': 'review' if review else 'done', 'note': review or False})

    @api.model
    def _cron_update(self, limit=100):
        self.env.cr.execute("""SELECT id FROM pb_work_recalculation WHERE state='queued'
            ORDER BY id LIMIT %s FOR UPDATE SKIP LOCKED""", (limit,))
        rows = self.sudo().browse([x[0] for x in self.env.cr.fetchall()])
        cron = self.env['ir.cron']
        cron._commit_progress(remaining=self.sudo().search_count([('state', '=', 'queued')]))
        for item in rows:
            # Each commit clears the cache. Do not reload the entire batch for every item.
            item = item.with_prefetch([item.id])
            # _commit_progress releases locks. Re-lock each item to avoid duplicate workers.
            self.env.cr.execute("SELECT id FROM pb_work_recalculation WHERE id=%s AND state='queued' FOR UPDATE SKIP LOCKED", (item.id,))
            if not self.env.cr.fetchone():
                continue
            try:
                with self.env.cr.savepoint():
                    item.with_company(item.company_id)._run_one()
            except (MissingError, AccessError):
                _logger.exception('Attendance update could not read a required record for queue item %s', item.id)
                item.write({'state': 'review', 'note': _('A record needed for this day is missing or unavailable. Ask your administrator to check it, then try again.')})
            except UserError as exc:
                item.write({'state': 'review', 'note': str(exc)})
            except Exception:
                _logger.exception('Attendance rule update failed for queue item %s', item.id)
                item.write({'state': 'review', 'note': _('Could not update this day. Try again or ask your administrator for help.')})
            if not cron._commit_progress(1):
                break
        if self.sudo().search_count([('state', '=', 'queued')], limit=1):
            self.env.ref('pb_attendance_policy.cron_work_recalculation').sudo()._trigger()
