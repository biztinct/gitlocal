"""Reconcile an imported current-year balance before a scheduled January opening."""
import math
from datetime import date

from odoo import _, fields
from odoo.exceptions import UserError
from odoo.addons.pb_timeoff.models.rize_policy import _manager


def review_import(policy, employee, kind, job, year, closing, extras):
    """Do not replace grants if a later transaction could be lost or counted twice."""
    env = policy.env
    _manager(env)
    today = fields.Date.today()
    prior = date(year - 1, 12, 31)
    if (year != today.year + 1 or not job or job.state != 'scheduled'
            or job.edition_id != policy or job.employee_id != employee or job.leave_type_id != kind
            or job.year != year or employee.company_id != env.company):
        raise UserError(_('Use this correction for a current balance with a scheduled January opening.'))
    if employee.user_id == env.user and not env.is_superuser():
        raise UserError(_('Ask another leave administrator to review your balance.'))
    actual = employee.date_of_joining if 'date_of_joining' in employee._fields else employee.first_contract_date
    pair = [('employee_id', '=', employee.id), ('leave_type_id', '=', kind.id)]
    posting = env['pb.leave.policy.posting']
    old = posting.search(pair + [('year', '=', today.year), ('kind', '=', 'opening')], limit=1)
    if (not old or not old.cutover_date or not actual or actual > old.cutover_date
            or old.cutover_date > today or old.edition_id != employee.sudo()._pb_policy_for_date(old.cutover_date)
            or posting.search_count(pair + [('year', '=', year)])
            or policy._reviewed_close(employee, kind, year)):
        raise UserError(_('Check the imported balance, joining date and January schedule first.'))
    try:
        brought, used = map(float, extras)
    except ValueError:
        raise UserError(_('Enter the days carried in and days used as numbers.')) from None
    basis = old.edition_id
    credit = basis._joiner_days(actual, today.year)
    if (not all(math.isfinite(v) and v >= 0 for v in (brought, used, closing))
            or brought > basis._carry_limit(today.year - actual.year)
            or (actual.year == today.year and brought) or credit is None):
        raise UserError(_('Check the days carried in, days used and allowance for this joining date.'))
    total = min(basis.opening_cap or math.inf, brought + credit)
    if abs(total - used - closing) > 0.00001:
        raise UserError(_('The yearly allowance plus carry, less days used, must match the days left.'))
    native = [('employee_id', '=', employee.id), ('holiday_status_id', '=', kind.id)]
    grants = env['hr.leave.allocation'].sudo().search(native + [
        ('state', '!=', 'refuse'), ('date_from', '<=', date(year, 12, 31)),
        '|', ('date_to', '=', False), ('date_to', '>=', old.cutover_date)])
    if (grants != old.allocation_id or bool(old.days) != bool(grants)
            or (grants and (grants.state != 'validate' or grants.date_to != prior
                or grants.date_from != old.cutover_date or grants.allocation_type != 'regular'
                or grants.pb_policy_posting_id != old or abs(grants.number_of_days - old.days) > 0.00001))
            or env['hr.leave'].sudo().search_count(native + [
                ('state', 'in', ('confirm', 'validate1', 'validate')),
                ('request_date_to', '>=', old.cutover_date), ('request_date_from', '<=', prior)])
            or env['pb.leave.correction'].sudo().search_count(pair + [('date', '>=', old.cutover_date)])
            or env['pb.leave.policy.settlement'].sudo().search_count(pair + [
                ('closed_on', '>=', date(today.year, 1, 1))])):
        raise UserError(_('Review other grants, leave requests, balance changes or final pay first.'))
    old_carry = min(old.days, policy._carry_limit(year - job.employment_start.year))
    carry = min(closing, policy._carry_limit(year - actual.year))
    settings = job._planning(env.company, year)
    expiry = fields.Date.to_date(settings['expires']) if settings['enabled'] else date(year, 12, 31)
    job._check_reserved_days(carry, expiry)
    return dict(original=old.id, schedule=job.id, scheduled_start=str(job.employment_start),
                previous=old.days, prior=old_carry, brought=brought, used=used,
                previous_used=old.opening_taken_days, previous_brought=old.opening_carried_days,
                changed=(abs(closing-old.days) > 0.000001 or actual != job.employment_start
                         or actual != old.service_start or abs(brought-old.opening_carried_days) > 0.000001
                         or abs(used-old.opening_taken_days) > 0.000001))


def replace_import(env, row, reason):
    """Use only a freshly recomputed and locked review. Keep the original as evidence."""
    _manager(env)
    postings = env['pb.leave.policy.posting']
    old = postings.browse(row['original'])
    job = env['pb.leave.policy.year.opening'].browse(row['schedule'])
    joined = fields.Date.to_date(row['joined'])
    note = _('Replaces balance %(old)s. January service start was %(date)s. %(reason)s',
             old=old.id, date=job.employment_start, reason=reason)
    new = postings.create(dict(
        employee_id=old.employee_id.id, leave_type_id=old.leave_type_id.id, edition_id=old.edition_id.id,
        year=old.year, kind='opening', posting_key='revised-opening:%s' % old.id,
        service_start=joined, days=row['closing'], cutover_date=old.cutover_date,
        opening_taken_days=row['used'], opening_carried_days=row['brought'],
        source_days=old.days, source_allocation_ids=[(6, 0, old.allocation_id.ids)],
        review_reference=note))
    if new.days:
        grant = env['hr.leave.allocation'].create(dict(
            name=_('Revised annual balance for %s', old.year), employee_id=new.employee_id.id,
            holiday_status_id=new.leave_type_id.id, allocation_type='regular', number_of_days=new.days,
            date_from=new.cutover_date, date_to=date(new.year, 12, 31), pb_policy_posting_id=new.id))
        if grant.state != 'validate':
            grant.action_approve()
        if grant.state != 'validate':
            raise UserError(_('Check approval of the corrected balance.'))
        new.allocation_id = grant
    if old.allocation_id:
        old.allocation_id.action_refuse()
        if old.allocation_id.state != 'refuse':
            raise UserError(_('The previous balance is still active. Check the grant.'))
    if job.employment_start != joined:
        job._stamp({'employment_start': joined,
                    'review_reference': '%s · %s' % (job.review_reference, note)})
    job._check_scope()
    return new
