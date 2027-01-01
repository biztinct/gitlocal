"""Officer changes to approved leave. The request remains the only balance entry."""
from datetime import datetime, time, timedelta

from odoo import _, api, fields, models
from odoo import __name__ as _ENGINE_NAME
from odoo.exceptions import AccessError, UserError

from .leave_change_rules import can_shorten, removed_dates
from .rize_policy import _APPROVED_TRIM
from .timeoff_request import _Rollback


class LeaveChange(models.Model):
    """Private evidence, no direct user ACL. Only expose through readable leave."""
    _name = 'pb.leave.change'
    _description = 'Approved leave change'
    _order = 'id'

    leave_id = fields.Many2one('hr.leave', required=True, ondelete='restrict', index=True)
    company_id = fields.Many2one('res.company', required=True, index=True)
    employee_id = fields.Many2one('hr.employee', required=True, index=True)
    leave_type_id = fields.Many2one('hr.leave.type', required=True, index=True)
    reason = fields.Char(required=True)
    before = fields.Json(required=True)
    after = fields.Json()
    mail_id = fields.Many2one('mail.mail', ondelete='set null')
    alert_id = fields.Many2one('pb.me.alert', ondelete='set null')


class ApprovedLeave(models.AbstractModel):
    _inherit = 'pb.timeoff'

    def _editable_approved(self, ids):
        """Same decision for the buttons, preview and save. Never inherit a board's sudo."""
        real = self.sudo(False)
        Leave = real.env['hr.leave']
        if not ids:
            return Leave
        try:
            real._require_officer()
            real._require_holidays_user()
        except AccessError:
            return Leave
        companies = real._co_ids()
        leaves = Leave.search([
            ('id', 'in', ids), ('state', '=', 'validate'),
            ('company_id', 'in', companies), ('employee_id.company_id', 'in', companies),
            ('request_date_from', '!=', False), ('request_date_to', '!=', False),
        ])._filtered_access('write')
        # The adapter's per-request lookup would otherwise run once per card.
        open_ids = self._open_approval_ids(leaves.ids)
        return leaves.filtered(lambda lv: (
            lv.company_id == lv.employee_id.sudo().company_id
            and (not lv.holiday_status_id.company_id or lv.holiday_status_id.company_id == lv.company_id)
            and not real._own_balance_denied(lv.employee_id)
            and lv.id not in open_ids))

    def _open_approval_ids(self, ids):
        return set(self.env['biz.approval.request'].sudo().search([
            ('res_model', '=', 'hr.leave'), ('res_id', 'in', ids),
            ('state', 'in', ['pending', 'blocked'])]).mapped('res_id')) if ids else set()

    def _approved_controls(self, rows):
        allowed = self._editable_approved([r['id'] for r in rows if r['state'] == 'validate'])
        forms = {lv.id: self._approved_facts(lv) for lv in allowed}
        for row in rows:
            row['change'] = forms.get(row['id'], False)

    def _approved_facts(self, lv):
        """The limited set of facts the officer saw. No notes or documents."""
        unit = lv.holiday_status_id.request_unit
        amount = lv.number_of_hours if lv.request_unit_hours else lv.number_of_days
        dates = self._range(lv.request_date_from, lv.request_date_to)
        return dict(id=lv.id, employee_id=lv.employee_id.id, type_id=lv.holiday_status_id.id,
                    unit=unit, can_shorten=can_shorten(unit, amount),
                    date_from=lv.request_date_from.isoformat(), date_to=lv.request_date_to.isoformat(),
                    start=lv.request_date_from_period if lv.request_unit_half else 'am',
                    end=lv.request_date_to_period if lv.request_unit_half else 'pm',
                    hour_from=lv._pb_hhmm(lv.request_hour_from) if lv.request_unit_hours else '',
                    hour_to=lv._pb_hhmm(lv.request_hour_to) if lv.request_unit_hours else '',
                    amount=round(amount, 4),
                    label=' · '.join(filter(None, [dates, lv._pb_day_part_label()])))

    def _approved_span(self, lv, change):
        first, last = lv.request_date_from, lv.request_date_to
        start = 0.5 if lv.request_unit_half and lv.request_date_from_period == 'pm' else 0
        end = 0.5 if lv.request_unit_half and lv.request_date_to_period == 'am' else 1
        if lv.request_unit_hours:
            start, end = lv.request_hour_from, lv.request_hour_to
        if change == {'action': 'cancel'}:
            return {}, removed_dates(first, last, start, end)
        error = _('Keep a shorter part of the approved leave. For other dates, make a new request.')
        if (not isinstance(change, dict) or change.get('action') != 'shorten'
                or change.keys() - {'action', 'date_from', 'date_to', 'period_from', 'period_to',
                                    'hour_from', 'hour_to'}
                or not all(isinstance(v, str) for v in change.values())
                or any(change.get(k, '') not in ('', 'am', 'pm', 'full') for k in ('period_from', 'period_to'))):
            raise UserError(error)
        a, b = self._pb_dates(change.get('date_from'), change.get('date_to'))
        if not first <= a <= b <= last:
            raise UserError(error)
        vals = self._pb_request_vals(lv.employee_id, lv.holiday_status_id, a, b,
                                     change.get('period_from'), change.get('period_to'),
                                     change.get('hour_from'), change.get('hour_to'))
        del vals['employee_id'], vals['holiday_status_id']
        left = 0.5 if vals.get('request_date_from_period') == 'pm' else 0
        right = 0.5 if vals.get('request_date_to_period') == 'am' else 1
        if lv.request_unit_hours:
            left, right = vals['request_hour_from'], vals['request_hour_to']
            if first != last:
                raise UserError(error)
        try:
            dates = removed_dates(first, last, start, end, (a, b, left, right))
        except ValueError:
            raise UserError(error)
        return vals, dates

    def _finished_leave_days(self, lv, days):
        """Return only removed dates inside this employee's finished pay periods."""
        if not days or 'hr.payslip' not in self.env:
            return set()
        # The removed span also covers days off. Only protect time actually
        # charged to this leave. Shift and work-entry locks use the full span.
        days = days.intersection(day for day, hours in lv._pb_leave_work_time() if hours > 0)
        if not days:
            return set()
        Slip = self.env['hr.payslip'].sudo()
        finished = [('state', 'in', ('done', 'paid'))]
        if 'hr.payslip.run' in self.env and 'payslip_run_id' in Slip._fields:
            # A finished run covers even draft slips. Only cancelled or
            # rejected slips are excluded (base payroll uses "cancel").
            finished = ['|', *finished, '&',
                        ('state', 'not in', ('cancel', 'cancelled', 'rejected')),
                        ('payslip_run_id.state', 'in', ('done', 'close'))]
        # Fetch just the period boundaries once. A trim can remove both ends
        # with fully retained days between them. No leave link is required.
        slips = Slip.search_fetch([
            ('employee_id', '=', lv.employee_id.id), ('company_id', '=', lv.company_id.id),
            ('date_from', '<=', max(days)), ('date_to', '>=', min(days)),
            *finished,
        ], ['date_from', 'date_to'])
        return {day for slip in slips for day in days if slip.date_from <= day <= slip.date_to}

    def _check_removed_days(self, lv, days):
        company, emp = lv.company_id, lv.employee_id
        paid = self._finished_leave_days(lv, days)
        # Only the shift locks extend to the previous day for overnight work.
        if lv.request_unit_hours and 'hr.shift.planning' in self.env:
            prior = lv.request_date_from - timedelta(days=1)
            if self.env['hr.shift.planning'].sudo().search_count([
                    ('employee_id', '=', emp.id), ('date', '=', prior), ('end_datetime', '>', lv.date_from)]):
                days = days | {prior}
        locked = set()
        if 'pb.wf.lock' in self.env:
            locked.update(self.env['pb.wf.lock']._locked_dates(company, days))
        if 'pb.timesheet.freeze' in self.env:
            frozen = self.env['pb.timesheet.freeze'].sudo().frozen_map([(emp.id, d) for d in days])
            locked.update(d for _, d in frozen)
        if hasattr(lv, '_regen_work_entries'):
            locked.update(self.env['hr.work.entry'].sudo().search([
                ('leave_id', '=', lv.id), ('date', 'in', list(days)), ('state', '=', 'validated')
            ]).mapped('date'))

        def labels(dates):
            return ', '.join(self._fmt(d) for d in sorted(dates))

        problems = []
        if locked:
            problems.append(_('Locked dates: %s. Reopen the week or day first.', labels(locked)))
        if paid:
            problems.append(_('Already used in finished pay: %s. Ask payroll to review the pay first.', labels(paid)))
        if problems:
            raise UserError(' '.join(problems))

    def _sync_leave_calendar(self, lv, days, cancelled):
        """Keep the original meeting. Re-validating would send another approval."""
        leave = lv.sudo()
        if not cancelled:
            leave._remove_resource_leave()
            leave._create_resource_leave()
            if leave.meeting_id:
                values = leave._prepare_holidays_meeting_values()[leave.user_id.id][0]
                leave.meeting_id.with_context(no_mail_to_attendees=True).write({
                    k: values[k] for k in ('name', 'start', 'stop', 'allday', 'duration')})
        if not hasattr(leave, '_regen_work_entries'):
            return
        if cancelled:
            leave._regen_work_entries()
            return
        # Same regeneration as the cancellation hook, restricted to affected
        # dates. A validated work entry on a retained day must never be touched.
        entries = self.env['hr.work.entry'].sudo().search([
            ('leave_id', '=', lv.id), ('date', 'in', list(days))])
        if entries:
            entries.write({'active': False})
            vals = []
            for version, day in {(e.version_id, e.date) for e in entries}:
                vals.extend(version._get_work_entries_values(
                    datetime.combine(day, time.min), datetime.combine(day, time.max)))
            entries.create(self.env['hr.version'].sudo()._generate_work_entries_postprocess(vals))

    def _change_left(self, lv, period=None):
        emp, kind = lv.employee_id.sudo(), lv.holiday_status_id
        if self._pb_from_extra(kind):
            return round(self._pb_extra_hours(emp), 2)
        if not kind.requires_allocation:
            return None
        first, last = period or (lv.request_date_from, lv.request_date_to)
        forecast = self.env['pb.leave.policy.year.opening'].sudo()._for_dates(emp, kind, first, last)
        if forecast:
            return round(forecast['left'], 2)
        pair = self.sudo()._pb_balance_numbers(emp.ids, kind.ids).get((emp.id, kind.id), {})
        rate = self.sudo()._per_day(emp)[emp.id] if lv.request_unit_hours else 1
        return round(pair.get('balance', 0) * rate, 2)

    def _change_length(self, amount, unit):
        # The standard one-decimal label can turn a short trim into "0 hours".
        amount = round(amount, 2)
        if amount == round(amount, 1):
            return self._len_label(amount, unit)
        point = self.env['res.lang']._get_data(code=self.env.lang or 'en_US').decimal_point or '.'
        shown = str(amount).replace('.', point)
        return _('%s hours', shown) if unit == 'hour' else _('%s days', shown)

    def _apply_approved_change(self, original, change, reason=None, preview=None):
        self._require_officer()
        self._require_holidays_user()
        lid = original.get('id') if isinstance(original, dict) else None
        lv = self._editable_approved([lid] if type(lid) is int and 0 < lid < 2**31 else [])
        if not lv:
            raise AccessError(_('You cannot change this request. Check that it is approved and you have access.'))
        # Serialize with other leave changes. A retry must still match the
        # original dates and the balance the officer reviewed.
        self.env.cr.execute('SELECT id FROM hr_leave WHERE id = %s FOR UPDATE', [lid])
        lv.invalidate_recordset()
        stale = _('This leave or its balance changed. Open the request again to check it.')
        current = self._approved_facts(lv)
        if lv.state != 'validate' or original != current:
            raise UserError(stale)
        self.env.cr.execute('SELECT pg_advisory_xact_lock(hashtext(%s))',
                            ['pb.leave.balance:%s:%s' % (lv.employee_id.id, lv.holiday_status_id.id)])
        vals, days = self._approved_span(lv, change)
        self._check_removed_days(lv, days)
        # Compare the same budget on both sides, even if the new end date
        # crosses the expiry of next year's carried days.
        period = lv.request_date_from, lv.request_date_to
        old = self._change_left(lv, period)
        lv = lv.with_context(tracking_disable=True, mail_notify_force_send=False,
                             no_mail_to_attendees=True)
        if vals:
            bounds = lv.date_from, lv.date_to
            # Only this approved, strictly contained edit may stay validated.
            # Keep overlap, balance, past-date and policy checks active.
            lv.with_context(_pb_trim=_APPROVED_TRIM, leave_skip_state_check=True,
                            leave_skip_date_check=False).write(vals)
            after = self._approved_facts(lv)
            if (not 0 < after['amount'] < original['amount'] or lv.state != 'validate'
                    or lv.date_from < bounds[0] or lv.date_to > bounds[1]):
                raise UserError(_('Keep some working time and remove at least part of a working day.'))
        else:
            lv._force_cancel(reason, 'mail.mt_note', notify_responsibles=False)
            after = False
        new = self._change_left(lv, period)
        unit = original['unit']
        result = dict(after=after, old=old, new=new,
                      before_label=self._change_length(original['amount'], unit),
                      after_label=self._change_length(after['amount'] if after else 0, unit))
        if old is None:
            result['effect'] = _('This leave has no balance.')
        elif new < old:
            raise UserError(_('The balance would go down. Check the leave record before making this change.'))
        elif new == old:
            result['effect'] = _('The current balance stays the same.')
        else:
            balance_unit = 'hour' if self._pb_from_extra(lv.holiday_status_id) else unit
            result['effect'] = _('Returned to %(kind)s: %(amount)s', kind=lv.holiday_status_id.name,
                                 amount=self._change_length(new - old, balance_unit))
        if reason is None:
            return result
        if preview != result:
            raise UserError(stale)
        self._sync_leave_calendar(lv, days, not vals)
        log = self.env['pb.leave.change'].sudo().create(dict(
            leave_id=lid, employee_id=lv.employee_id.id, company_id=lv.company_id.id,
            leave_type_id=lv.holiday_status_id.id, before=current, after=after, reason=reason))
        lv._pb_tell_leave_change(log)
        return dict(id=lid, state=lv.state, notified=bool(log.mail_id), alerted=bool(log.alert_id))

    @api.model
    def preview_approved_change(self, original, change):
        """Exercise the real rules and read back the balance, then always roll back."""
        try:
            with self.env.cr.savepoint():
                result = self._apply_approved_change(original, change)
                raise _Rollback()
        except _Rollback:
            return result

    @api.model
    def save_approved_change(self, original, change, reason, preview):
        reason = reason.strip() if isinstance(reason, str) else ''
        if _ENGINE_NAME.casefold() in reason.casefold():
            raise UserError(_('Describe why the leave changed without naming the software.'))
        if not reason or len(reason) > 250 or any(ord(c) < 32 and c not in '\r\n\t' for c in reason):
            raise UserError(_('Give a reason in 250 characters or less.'))
        with self.env.cr.savepoint():
            return self._apply_approved_change(original, change, reason, preview)

    def _visible_changes(self, employee_ids=None, kind=None, employee_domain=None):
        real = self.sudo(False)
        Change = self.env['pb.leave.change'].sudo()
        if not real.env.user.has_group('hr_holidays.group_hr_holidays_user'):
            return Change
        people = (('employee_id', 'any', employee_domain) if employee_domain is not None
                  else ('employee_id', 'in', employee_ids or []))
        domain = [people, ('company_id', 'in', real._co_ids())]
        if kind:
            domain.append(('leave_type_id', '=', kind.id))
        rows = Change.search(domain)
        readable = set(rows.leave_id.sudo(False)._filtered_access('read').ids)
        return rows.filtered(lambda r: r.leave_id.id in readable)

    def _employee_changes(self, employee, *, leaves=None, alerts=None):
        """Only the employee's own message, never the private log or officer notes."""
        if employee.user_id.id != self.env.uid or not (leaves or alerts):
            return {}
        domain = [('employee_id', '=', employee.id), ('company_id', '=', employee.company_id.id),
                  ('leave_id.employee_id', '=', employee.id), ('leave_id.company_id', '=', employee.company_id.id)]
        # Alerts describe the particular edit, even after a second change.
        # My Leave shows the most recent edit matching the current state.
        if alerts is not None:
            domain.append(('alert_id', 'in', alerts.ids))
        else:
            domain.append(('leave_id', 'in', leaves.ids))
        result = {}
        for row in self.env['pb.leave.change'].sudo().search(domain, order='id desc'):
            reason = _('Reason: %s', row.reason)
            if alerts is not None:
                alert = row.alert_id
                if (alert.user_id.id == self.env.uid and alert.company_id == employee.company_id
                        and alert.res_model == 'hr.leave' and alert.res_id == row.leave_id.id
                        and alert.kind == ('leave_trim' if row.after else 'leave_cancel')):
                    result[alert.id] = dict(reason=reason, dates=self._change_dates(row.after or row.before))
            elif row.leave_id.state == ('validate' if row.after else 'cancel'):
                title = _('Your leave was shortened') if row.after else _('Your leave was cancelled')
                result.setdefault(row.leave_id.id, dict(title=title, reason=reason))
        return result

    def _change_dates(self, facts):
        first, last = fields.Date.to_date(facts['date_from']), fields.Date.to_date(facts['date_to'])
        dates = self._range(first, last)
        parts = []
        if facts['unit'] == 'hour':
            parts.append('%s – %s' % (facts['hour_from'], facts['hour_to']))
        elif facts['unit'] == 'half_day':
            if facts['start'] == 'pm':
                parts.append(_('afternoon only on %s', self._fmt(first)))
            if facts['end'] == 'am':
                parts.append(_('morning only on %s', self._fmt(last)))
        return '%s (%s)' % (dates, ', '.join(parts)) if parts else dates

    def _change_caption(self, facts):
        return ' · '.join([self._change_dates(facts), self._change_length(facts['amount'], facts['unit'])])

    def _change_summary(self, row):
        before = self._change_caption(row.before)
        if row.after:
            return _('Leave shortened · %(before)s → %(after)s',
                     before=before, after=self._change_caption(row.after))
        return _('Leave cancelled · %s', before)
