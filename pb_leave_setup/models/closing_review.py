"""Preview text copied from a closing tracker. Always recheck before posting."""
import csv
from collections import Counter
from datetime import date, timedelta
import math

from odoo import _, api, fields, models
from odoo.exceptions import UserError
from odoo.addons.pb_timeoff.models.rize_policy import _manager

from .opening_revision import replace_import, review_import


class ClosingReview(models.AbstractModel):
    _inherit = 'pb.leave.policy.studio'

    def _close_row(self, year, values, duplicates, lock):
        email, code, joined, country, raw = values[:5]
        if not email or not code or email.lower() in duplicates:
            raise UserError(_('Check the email and employee code. Use one line per person.'))
        company = self.env.company
        Staff = self.env['hr.employee']
        domain = [('company_id', '=', company.id)]
        # Escape LIKE wildcards in legitimate addresses and codes.
        def lookup(field, text):
            literal = text.replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_')
            return Staff.search(domain + [(field, '=ilike', literal)], limit=2)
        employee = lookup('work_email', email)
        if 'employee_id' not in Staff._fields or len(employee) != 1 or employee != lookup('employee_id', code):
            raise UserError(_('The email and code must match the same active employee.'))
        start = date(year, 1, 1)
        prior = start - timedelta(days=1)
        actual = employee.date_of_joining if 'date_of_joining' in employee._fields else employee.first_contract_date
        policy = employee.sudo()._pb_policy_for_date(start)
        if not actual or str(actual) != joined or actual >= start:
            raise UserError(_('Check the joining date. Use YYYY-MM-DD.'))
        if employee._left_before_leave_year(year):
            raise UserError(_('This person left before January. Check their final pay.'))
        if (not policy or policy.company_id != company or policy.country_id.code != country.upper()
                or employee.pb_leave_country_id != policy.country_id
                or policy.full_time_only and not employee.sudo().pb_policy_full_time_confirmed):
            raise UserError(_('Confirm the work country, employment eligibility and assigned policy.'))
        kind = self.env['hr.leave.type'].search([
            ('company_id', 'in', [False, company.id]), ('pb_policy_category', '=', 'annual'),
            ('pb_policy_country_id', '=', policy.country_id.id), ('requires_allocation', '=', True)])
        if len(kind) != 1 or kind.request_unit == 'hour':
            raise UserError(_('Check the annual leave type and your access.'))
        try:
            closing = float(raw)
        except (TypeError, ValueError):
            closing = -1
        limit = policy._carry_limit(year - actual.year)
        prior_limit = policy._carry_limit(year - 1 - actual.year)
        if not math.isfinite(closing) or closing < 0 or closing > policy.annual_days + prior_limit + 0.00001:
            raise UserError(_('Check the closing days against the yearly allowance and carry limit.'))
        carry = min(closing, limit)
        policy = policy.with_env(self.env)
        if lock:
            policy._posting_subject(employee.id, kind.id)
        pair = [('employee_id', '=', employee.id), ('leave_type_id', '=', kind.id)]
        scope = pair + [('year', '=', year)]
        job = self.env['pb.leave.policy.year.opening'].search(scope, limit=1)
        if len(values) == 7:
            revised = review_import(policy, employee, kind, job, year, closing, values[5:])
            if lock:
                job._stamp({'booking_revision': job.booking_revision + 1})
            return dict(employee=employee.id, name=employee.name, kind=kind.id, edition=policy.id,
                        year=year, joined=joined, closing=closing, limit=limit, carry=carry,
                        lapse=closing-carry, opening=policy.annual_days+carry, history=[],
                        change=carry-revised['prior'], **revised)
        if job and (job.edition_id != policy or job.employment_start != actual):
            raise UserError(_('Check the January schedule against the joining date and policy.'))
        if lock and job:
            job._stamp({'booking_revision': job.booking_revision + 1})
        leave_pair = [('employee_id', '=', employee.id), ('holiday_status_id', '=', kind.id)]
        if self.env['hr.leave'].sudo().search_count(leave_pair + [
                ('request_date_from', '<=', prior), ('state', 'in', ('confirm', 'validate1', 'validate')),
                '|', ('state', '!=', 'validate'), ('request_date_to', '>=', start)], limit=1):
            raise UserError(_('Resolve open or cross-year requests first.'))
        if self.env['pb.leave.policy.settlement'].sudo().search_count(pair + [
                ('closed_on', '>=', date(year - 1, 1, 1))], limit=1):
            raise UserError(_('Final pay has already been recorded. Review it with payroll.'))
        previous = policy._reviewed_close(employee, kind, year)
        if previous:
            previous._check_source(policy, actual)
        posts = self.env['pb.leave.policy.posting'].search(scope)
        posted = posts.filtered(lambda p: p.kind == 'carry').sorted('id')[-1:]
        annual = posts.filtered(lambda p: p.kind == 'annual')
        allocations = self.env['hr.leave.allocation'].sudo().search(leave_pair + [
            ('state', '!=', 'refuse'), ('date_from', '<=', date(year, 12, 31)),
            '|', ('date_to', '=', False), ('date_to', '>=', prior)])
        old = previous.carry if previous else 0
        if posted:
            old = posted.days
            current = allocations.filtered(lambda a: not a.date_to or a.date_to >= start)
            if (not job or job.state != 'done' or len(annual) != 1 or posted.edition_id != policy
                    or annual.edition_id != policy or not annual.allocation_id
                    or current != (annual | posted).allocation_id
                    or any(a.state != 'validate' for a in current)
                    or bool(posted.allocation_id) != bool(old)
                    or self.env['pb.leave.correction'].sudo().search_count(pair + [
                        ('date', '>=', start)], limit=1)):
                raise UserError(_('Review existing grants and adjustments before correcting the carry.'))
            if posted.allocation_id and posted.allocation_id.date_to < fields.Date.today():
                raise UserError(_('The carry has expired. Review the balance with payroll.'))
        elif posts or allocations or policy._has_reviewed_zero_close(employee, kind, prior):
            raise UserError(_('This employee already has leave grants. Reconcile them before importing.'))
        elif year == fields.Date.today().year and not job:
            raise UserError(_('No January opening was scheduled. Use a reviewed opening balance.'))
        if job:
            settings = job._planning(company, year)
            expiry = fields.Date.to_date(settings['expires']) if settings['enabled'] else date(year, 12, 31)
            if posted and expiry < fields.Date.today():
                raise UserError(_('The carry has expired. Review the balance with payroll.'))
            job._check_reserved_days(carry, expiry)
        old_close = previous.closing if previous else posted.source_days if posted else None
        history = self.env['pb.leave.year.close'].sudo().search(scope, order='id desc', limit=5)
        return dict(employee=employee.id, name=employee.name, kind=kind.id, edition=policy.id,
                    year=year, joined=joined, closing=closing, limit=limit, carry=carry,
                    lapse=closing-carry, opening=policy.annual_days+carry, prior=old,
                    change=carry-old, posted=posted.id or False, previous=old_close,
                    changed=old_close is None or abs(old_close-closing)>0.000001,
                    revision=(previous.revision or 0)+1,
                    history=[dict(date=fields.Datetime.to_string(h.create_date), reviewer=h.reviewer_id.name, reason=h.reason,
                                  before=h.previous_carry, after=h.carry, closing=h.closing) for h in history])

    def _closing_rows(self, year, text, selected=()):
        _manager(self.env)
        today = fields.Date.today()
        if type(year) is not int or year not in (today.year, today.year+1):
            raise UserError(_('Choose this year or next year.'))
        if not isinstance(text, str) or not text.strip() or len(text) > 100000:
            raise UserError(_('Paste the closing balances or choose a small CSV file.'))
        try:
            reader = csv.reader(text.strip().lstrip('\ufeff').splitlines(),
                                delimiter='\t' if '\t' in text else ',', strict=True)
            lines = [[v.strip() for v in row] for row in reader if any(v.strip() for v in row)]
        except csv.Error:
            raise UserError(_('Check the format of the closing balances.'))
        if lines and lines[0][0].lower() == 'email':
            lines.pop(0)
        if not 1 <= len(lines) <= 300:
            raise UserError(_('Review between 1 and 300 people at a time.'))
        duplicates = {k for k, n in Counter(row[0].lower() for row in lines).items() if n>1}
        rows = []
        for number, values in enumerate(lines, 1):
            if selected and number not in selected:
                continue
            entry = dict(line=number, email=values[0])
            try:
                if len(values) not in (5, 7):
                    raise UserError(_('Use five columns, or seven to correct a current balance.'))
                entry.update(self._close_row(year, values, duplicates, bool(selected)))
            except UserError as error:
                if selected:
                    raise
                entry['issue'] = str(error)
            rows.append(entry)
        return rows

    @api.model
    def preview_closing(self, year, text):
        return self._closing_rows(year, text)

    @api.model
    def approve_closing(self, year, text, selected, reason):
        _manager(self.env)
        if (not isinstance(reason, str) or not reason.strip() or len(reason)>300
                or not isinstance(selected, list) or not selected or not all(isinstance(x,dict) for x in selected)):
            raise UserError(_('Select the people and enter a reason or approval reference.'))
        wanted = [row.get('line') for row in selected]
        with self.env.cr.savepoint():
            rows = self._closing_rows(year, text, wanted)
            if rows != selected or any(not r['changed'] for r in rows):
                raise UserError(_('The balances changed. Preview them again.'))
            for row in rows:
                if row.get('original'):
                    replace_import(self.env, row, reason.strip())
                    continue
                review = self.env['pb.leave.year.close'].sudo().create(dict(
                    employee_id=row['employee'], leave_type_id=row['kind'], edition_id=row['edition'],
                    year=year, joined=row['joined'], closing=row['closing'], carry=row['carry'],
                    previous_carry=row['prior'], revision=row['revision'], reason=reason.strip(),
                    reviewer_id=self.env.uid))
                if row['posted'] and abs(row['change']) > 0.000001:
                    prior = self.env['pb.leave.policy.posting'].browse(row['posted'])
                    review.with_env(self.env)._replace_carry(prior)
        return len(rows)
