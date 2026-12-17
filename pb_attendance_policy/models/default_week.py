"""Company defaults use the same recurring weeks and rota checks as the board."""
from datetime import timedelta
import hashlib

from odoo import api, fields, models, _
from odoo.exceptions import AccessError, UserError

from .work_rules import gate


class DefaultWeek(models.Model):
    _inherit = 'pb.work.rules'

    @api.model
    def _default_week(self, company):
        key = f'pb_attendance_policy.default_week.{company.id}'
        current = self.env['ir.config_parameter'].sudo().get_param(key)
        week = self.env['pb.shift.pattern'].sudo().search([
            ('company_id', '=', company.id), ('id', '=', int(current or 0)), ('cycle_days', '=', 7)])
        return key, week

    @api.model
    def week_options(self):
        gate(self.env)
        company = self.env.company
        _, week = self._default_week(company)
        choices = self.env['pb.shift.pattern'].sudo().search([
            ('company_id', '=', company.id), ('cycle_days', '=', 7), ('start_date', '!=', False)])
        return dict(current=week.id or 0, today=str(fields.Date.context_today(self)),
                    choices=[dict(id=w.id, name=w.name) for w in choices if w.slot_ids])

    @api.model
    def _join_week(self, people, week, first):
        if not people or not week:
            return
        # Use the rotation aligned with Monday, just like Workforce setup.
        offset = (first - timedelta(days=first.weekday()) - week.start_date).days % 7
        team = week.team_ids.filtered(lambda t: t.offset_days % 7 == offset)[:1]
        if not team:
            team = self.env['pb.shift.pattern.team'].sudo().create(
                dict(pattern_id=week.id, name=_('Default week'), offset_days=offset))
        self.env['pb.shift.pattern.member'].sudo().create([
            dict(pattern_id=week.id, team_id=team.id, employee_id=e.id,
                 date_from=max(first, e.date_of_joining or first)) for e in people])

    @api.model
    def set_week_default(self, company_id, current, week_id, first=False, last=False, confirm=False):
        """Preview and apply. Never replace memberships, publish shifts or remove existing days."""
        gate(self.env, True)
        company = self.env.company
        if company.id != company_id:
            raise AccessError(_('Switch to this company and try again.'))
        self.env.cr.execute('SELECT id FROM res_company WHERE id=%s FOR UPDATE', [company.id])
        key, active = self._default_week(company)
        if int(current) != (active.id or 0):
            raise UserError(_('The default changed. Reload this page.'))
        week = self.env['pb.shift.pattern'].sudo().search([
            ('id', '=', int(week_id)), ('company_id', '=', company.id), ('cycle_days', '=', 7),
            ('start_date', '!=', False)])
        if week_id and (not week or not week.slot_ids):
            raise UserError(_('Choose a working week in this company.'))
        people = self.env['hr.employee'].sudo().browse()
        creates = []
        missing = 0
        skipped = 0
        with self.env.cr.savepoint() as sp:
            if first or last:
                first, last = fields.Date.to_date(first), fields.Date.to_date(last)
                if not week or not first or not last or not 0 <= (last-first).days <= 92:
                    raise UserError(_('Choose a working week and up to 93 days.'))
                members = self.env['pb.shift.pattern.member'].sudo().search([
                    ('company_id', '=', company.id), ('pattern_id.active', '=', True),
                    '|', ('date_to', '=', False), ('date_to', '>=', first)])
                people = self.env['hr.employee'].sudo().search([
                    ('company_id', '=', company.id), ('id', 'not in', members.employee_id.ids)], order='id')
                if people:
                    self.env.cr.execute('SELECT id FROM hr_employee WHERE id IN %s ORDER BY id FOR UPDATE',
                                        [tuple(people.ids)])
                    self._join_week(people, week, first)
                    missing = sum(not e.date_of_joining for e in people)
                    plan = self.env['pb.shift.pattern.engine']._plan_unassigned(week, first, last, people.ids)
                    blocked = set(self.env['pb.wf.lock'].sudo()._locked_dates(company,
                        sorted({v['date'] for v in plan['creates']}))) if 'pb.wf.lock' in self.env and plan['creates'] else set()
                    pairs = [(v['employee_id'], v['date']) for v in plan['creates']]
                    frozen = self.env['pb.timesheet.freeze'].sudo().frozen_map(pairs)
                    creates = [v for v in plan['creates'] if v['date'] not in blocked
                               and (v['employee_id'], v['date']) not in frozen]
                    skipped = len(plan['skipped']) + len(plan['creates']) - len(creates)
            signature = hashlib.sha256(repr((company.id, current, week_id, first, last, people.ids,
                [(v['employee_id'], v['date'], v['shift_template_id'], v['start_datetime'], v['end_datetime'])
                 for v in creates])).encode()).hexdigest()
            result = dict(people=len(people), drafts=len(creates), missing=missing, skipped=skipped, signature=signature)
            if not confirm:
                sp.rollback()
                return result
            if signature != confirm:
                raise UserError(_('The people or shifts changed. Check the preview again.'))
            if creates:
                self.env['hr.shift.planning'].with_context(tracking_disable=True).create(creates)
            self.env['ir.config_parameter'].sudo().set_param(key, str(week.id) if week else False)
        return result


class EmployeeWeek(models.Model):
    _inherit = 'hr.employee'

    @api.model_create_multi
    def create(self, vals_list):
        employees = super().create(vals_list)
        Rules = self.env['pb.work.rules'].sudo()
        for company in employees.sudo().company_id:
            _, week = Rules._default_week(company)
            if not week:
                continue
            people = employees.sudo().filtered(lambda e: e.active and e.company_id == company)
            assigned = self.env['pb.shift.pattern.member'].sudo().search([
                ('employee_id', 'in', people.ids)]).employee_id
            Rules._join_week(people - assigned, week, fields.Date.context_today(self))
        return employees
