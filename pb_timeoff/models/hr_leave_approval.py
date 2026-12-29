# -*- coding: utf-8 -*-
"""Time off asks the same way everything else does.

WHAT WAS TRUE BEFORE. Who approves a leave was a setting on the leave TYPE —
"by the manager", "by an officer", "by both", "nobody" — and nothing else
could be said. No amount, no condition, no deadline, no reminder, no
hand-over, no backup, and no way to see a leave request in the same place as
every other thing waiting for you.

WHAT IS TRUE NOW. The default route says exactly what the type setting said:
**Their manager, when the type asks for a manager; then the HR lead, when the
type asks for an officer.** A type set to "no validation" is approved by
hr_holidays itself at the moment it is created, exactly as before, and never
reaches a route at all. From there a business can add a step for long
absences, a deadline, a backup — or set the whole process to "No approval
needed".

THE LEAVE IS APPROVED BY THE LAST APPROVER, AS THEMSELVES. `_approval_apply`
calls hr_holidays' own `action_approve`, which re-checks the holidays groups.
Somebody without them is told so by name and the seat can be moved — never
approved on their behalf by a background account (safety rail 5).

RECORDING IS NOT APPROVING (LEAVESETUP P1, ruling LS1). Once the ROUTE has
been completed by the engine — every included approve step done — and the
person pressing holds an approved seat on its last approve step, writing the
leave's state is a mechanical recording of a decision the route already made.
That one case runs elevated (`_pb_records_completed_route`); everything else is
exactly as above.
"""

import logging

from odoo import _, api, fields, models
from odoo.tools.misc import format_date, formatLang
from odoo.exceptions import AccessError, UserError

from odoo.addons.biz_approval_workflow.models.chain_shim import (
    manager_step, role_step, route,
)

_logger = logging.getLogger(__name__)
_PORTAL_ROUTE_APPLIED = object()
_HOLIDAY_CHECK = object()

LEAVE_PROCESS_KEY = 'leave'

#: Set while the engine is carrying out an approval, so the override below
#: knows this press is the route's own and not a person skipping it.
ENGINE_APPLY = 'pb_leave_engine_apply'

OFFICER_GROUP = 'hr_holidays.group_hr_holidays_user'

#: WF2 P2b (D5): the approvers the approval engine already told about this
#: leave, carried into the standard to-do so it leaves exactly them out.
SINGLE_NOTICE_TOLD = 'pb_leave_single_notice_told'
#: Set while a leave is being created, so its first to-do waits for the route.
SINGLE_NOTICE_CREATING = 'pb_leave_single_notice_creating'

#: A leave type whose name or code says the days are not paid. A heuristic and
#: deliberately a wide one: it is only ever used as a FACT a route may
#: condition on, never as a gate, and a business that wants it exact says so
#: with its own condition on the leave type instead.
UNPAID_WORDS = ('unpaid', 'no pay', 'nopay', 'không lương', 'khong luong')
UNPAID_CODES = ('UNPAID', 'NOPAY', 'UP', 'LUNPAID')

#: hr_holidays' administrator group: the people who mend a stuck route, and
#: so the only ones who may still approve a blocked one the old way.
TIME_OFF_ADMIN_GROUP = 'hr_holidays.group_hr_holidays_manager'


def kind_is_unpaid(leave_type):
    """Is this kind of leave unpaid? ONE rule for every reader (LEAVESETUP P1).

    The kind's own pay setting when it has been decided — "Unpaid" is yes,
    "Paid" and "Partially paid" are no — else the words in its name or code
    (`UNPAID_WORDS` / `UNPAID_CODES`), a wide heuristic for kinds nobody has
    reviewed yet. `pb.timeoff._kind_unpaid` and `hr.leave._leave_unpaid` both
    ask this.
    """
    treatment = getattr(leave_type, 'pb_pay_treatment', False)
    if treatment == 'unpaid':
        return True
    if treatment in ('paid', 'partial'):
        return False
    code = (getattr(leave_type, 'code', '') or '').upper()
    name = (leave_type.name or '').lower()
    return bool(code in UNPAID_CODES
                or any(word in name for word in UNPAID_WORDS))


class HrLeaveApproval(models.Model):
    _name = 'hr.leave'
    _inherit = ['hr.leave', 'biz.approval.adapter.mixin']

    _approval_process_key = LEAVE_PROCESS_KEY

    #: WF2 P2b (D6): time off itself tells the employee "has been accepted"
    #: and "has been refused" (hr_holidays' own messages, which also reach an
    #: employee-home login), so the approval engine leaves its own copy of
    #: those two out when the employee sent it in. "Sent back": since WF2 P5a
    #: (D28) time off emails it itself — see `leave_messages.py`, which
    #: extends this tuple.
    _approval_requester_notice = ('approved', 'rejected')

    #: WF2 P2b (D22, owner 11 Nov): the two waiting statuses read the same
    #: on every screen — "Waiting for approval" (was "To Approve") and
    #: "Second approval" (was "Second Approval"). Labels only: the stored
    #: values are untouched. vi/id labels: this module's i18n files.
    state = fields.Selection(selection_add=[
        ('confirm', 'Waiting for approval'),
        ('validate1', 'Second approval'),
    ])

    #: The labels these statuses had before, in every language they were
    #: shipped in, so a status history written before the change is still
    #: read as the same status ("where time goes", WF2 P4b).
    _workflow_former_labels = {
        'confirm': ('To Approve', 'Cần phê duyệt', 'Akan Disetujui'),
        'validate1': ('Second Approval', 'Phê duyệt lần hai',
                      'Persetujuan Kedua'),
    }

    #: A SEAT IS ALSO A READ (ledger AM60). The time-off module already lets
    #: a leave manager read their own people's requests, which covers the
    #: manager step — but a route may name anybody as the HR lead, and the
    #: engine re-checks that a decider can READ the record before it accepts a
    #: decision. Without this a perfectly reasonable HR lead would meet an ORM
    #: refusal instead of a step. A record rule is a domain and cannot reach an
    #: answer that has no column.
    seat_user_ids = fields.Many2many(
        'res.users', 'hr_leave_approval_seat_rel', 'leave_id', 'user_id',
        string='Asked to decide', copy=False)

    # ==================================================================
    # Is this company running leave through the engine?
    # ==================================================================
    def _leave_engine_managed(self):
        self.ensure_one()
        if 'biz.approval.binding' not in self.env:
            return False
        process = self.env['biz.approval.process']._by_key(LEAVE_PROCESS_KEY)
        if not process:
            return False
        company = self.company_id or self.env.company
        return bool(self.env['biz.approval.binding'].sudo().search_count([
            ('company_id', '=', company.id),
            ('process_id', '=', process.id), ('active', '=', True)]))

    def _leave_open_request(self):
        self.ensure_one()
        request = self.approval_request_id
        return request if request and request.state in ('pending', 'blocked') \
            else self.env['biz.approval.request']

    # ==================================================================
    # The adapter
    # ==================================================================
    def _leave_days(self):
        self.ensure_one()
        return float(self.number_of_days or 0.0)

    def _leave_unpaid(self):
        self.ensure_one()
        return kind_is_unpaid(self.holiday_status_id.sudo())

    def _leave_over_cutoff(self):
        """Does this fall in a month whose pay is already being worked out?

        The one thing that makes a late leave request expensive: pay for that
        period has left draft, so somebody has to redo it.

        THE LEAVE'S OWN COMPANY ONLY (LEAVESETUP P1). A pay run carries no
        company of its own (LS-G4), so a run counts for this company when at
        least one of its payslips does (`hr.payslip.company_id`, through the
        run's `slip_ids`). A run with no payslips, a cancelled run and a run
        still in draft never count.
        """
        self.ensure_one()
        if 'hr.payslip.run' not in self.env:
            return False
        start = self.request_date_from or (
            self.date_from.date() if self.date_from else None)
        if not start:
            return False
        company = self.company_id or self.employee_id.sudo().company_id \
            or self.env.company
        return bool(self.env['hr.payslip.run'].sudo().search_count([
            ('date_start', '<=', start), ('date_end', '>=', start),
            ('state', 'not in', ('draft', 'cancel')),
            ('slip_ids.company_id', '=', company.id),
        ], limit=1))

    def _leave_revision(self, days):
        return self._approval_revision_of({
            'days': days, 'from': str(self.request_date_from or ''),
            'to': str(self.request_date_to or ''), 'type': self.holiday_status_id.id,
        })

    def _holiday_recount(self, request):
        """Prove that newly added holidays alone explain a smaller charge.

        Reconstruct both counts with the same working calendar. Never edit
        the submitted snapshot or extend this exception to part days.
        """
        self.ensure_one()
        old = ((request.facts or {}).get('days') or {}).get('value')
        current = self._leave_days()
        if (request.state != 'approved' or not request.submitted_at
                or request.company_id != self.company_id
                or not self.employee_id.user_id
                or request.subject_uids != self.employee_id.user_id.ids
                or self.state not in ('confirm', 'validate1')
                or not self.resource_calendar_id or self.request_unit_half
                or self.request_unit_hours or self.leave_type_request_unit != 'day'
                or self.holiday_status_id.include_public_holidays_in_duration
                or not isinstance(old, (int, float)) or not 0 < current < old
                or self._leave_revision(float(old)) != request.source_revision
                or self.approval_request_id != request):
            return False
        domain = [('company_id', '=', self.company_id.id), ('time_type', '=', 'leave'),
                  '|', ('holiday_id', '=', False), ('holiday_id', '!=', self.id)]
        added = self.env['resource.calendar.leaves'].search(domain + [
            ('calendar_id', 'in', [False, self.resource_calendar_id.id]),
            ('resource_id', '=', False), ('holiday_id', '=', False),
            ('create_date', '>', request.submitted_at),
            ('date_from', '<', self.date_to), ('date_to', '>', self.date_from),
        ])
        if not added:
            return False

        def count(filters):
            work = self.employee_id.with_context(compute_leaves=True)._list_work_time_per_day(
                self.date_from, self.date_to, calendar=self.resource_calendar_id,
                domain=filters)
            return len(work[self.employee_id.id])

        return count(domain) == current and count(domain + [('id', 'not in', added.ids)]) == old

    def _approval_policy_context(self, ctx, safeguards):
        return dict(ctx, maker_uids=self.create_uid.ids)

    def _approval_context(self):
        self.ensure_one()
        employee = self.employee_id.sudo()
        company = self.company_id or self.env.company
        leave_type = self.holiday_status_id
        scopes = []
        Division = self.env.get('pb.division')
        if Division is not None and employee.department_id:
            try:
                division = Division.sudo().division_for(
                    employee.department_id, self.request_date_from)
                if division:
                    scopes.append({'key': 'division:%s' % division.id,
                                   'label': division.name or ''})
            except Exception:   # noqa: BLE001 — a scope must never raise
                _logger.exception('pb_timeoff: the division of a leave failed')
        makers = {self.create_uid.id}
        if employee.user_id:
            makers.add(employee.user_id.id)
        makers.discard(False)
        facts = {
            'days': {'value': self._leave_days(), 'unit': _('days')},
            'leave_type': {'value': leave_type.name or '', 'unit': ''},
            'is_unpaid': {'value': self._leave_unpaid(), 'unit': ''},
            'overlaps_payroll_cutoff': {'value': self._leave_over_cutoff(),
                                        'unit': ''},
            'validation_type': {
                'value': leave_type.leave_validation_type or 'hr', 'unit': ''},
        }
        result = {
            'company_id': company.id,
            'title': _("%(what)s · %(who)s",
                       what=leave_type.name or _('Time off'),
                       who=employee.name or ''),
            'scope_keys': [row['key'] for row in scopes] + [''],
            'scope_label': (scopes[0]['label'] if scopes
                            else company.name) or company.name,
            'kind_key': leave_type.leave_validation_type or 'any',
            'facts': facts,
            'amount': 0.0,
            'currency_id': company.currency_id.id,
            'maker_uids': sorted(makers),
            'submitter_uid': self.env.uid,
            'subject_uids': employee.user_id.ids,
            'source_revision': self._leave_revision(self._leave_days()),
            'evidence': [],
        }

        # Only the engine's apply pass can supply this marker. New requests
        # always use today's count, even when an older attempt exists.
        check = self.env.context.get('_pb_holiday_check')
        if (isinstance(check, tuple) and len(check) == 3
                and check[0] is _HOLIDAY_CHECK and check[1] == self.id):
            request = self.env['biz.approval.request'].sudo().browse(check[2])
            if (result['source_revision'] != request.source_revision
                    and self.sudo()._holiday_recount(request)):
                result['source_revision'] = request.source_revision
        return result

    @api.model
    def _approval_capabilities(self):
        return {
            'facts': {
                'days': {'type': 'decimal', 'label': _('How many days')},
                'leave_type': {'type': 'char', 'label': _('Kind of time off')},
                'is_unpaid': {'type': 'bool', 'label': _('Unpaid')},
                'overlaps_payroll_cutoff': {
                    'type': 'bool',
                    'label': _('Falls in a month whose pay is already being '
                               'worked out')},
                'validation_type': {
                    'type': 'selection',
                    'label': _('What this kind of time off asks for')},
            },
            'kinds': [
                {'key': 'manager', 'label': _('Approved by the manager')},
                {'key': 'hr', 'label': _('Approved by an officer')},
                {'key': 'both', 'label': _('Approved by both')},
                {'key': 'no_validation', 'label': _('Approved by nobody')},
            ],
            'evidence': [],
            'scope_levels': [_('Division')],
            'manager_mode': True,
        }

    @api.model
    def _approval_coverage_scopes(self, company):
        rows = []
        Division = self.env.get('pb.division')
        if Division is not None:
            for division in Division.sudo().search([], limit=200,
                                                   order='name'):
                companies = division.company_ids
                if companies and company not in companies:
                    continue
                rows.append({'scope_key': 'division:%s' % division.id,
                             'scope_keys': ['division:%s' % division.id, ''],
                             'label': division.name or '', 'headcount': 0,
                             'kind_key': 'any', 'facts': {}})
        if not rows:
            rows = [{'scope_key': '', 'scope_keys': [''],
                     'label': company.name, 'headcount': 0,
                     'kind_key': 'any', 'facts': {}}]
        return rows

    def _approval_manager_uids(self):
        """The person hr_holidays already says approves this employee's leave."""
        self.ensure_one()
        employee = self.employee_id.sudo()
        manager = employee.leave_manager_id or employee.parent_id.user_id
        return manager.ids

    def _approval_skip_manager_uids(self):
        """"Their manager's manager": the manager of the person's manager on
        the employee records (LEAVESETUP P1). The engine's default looks the
        person up through their OWN login, so somebody with no login found
        nobody at all."""
        self.ensure_one()
        user = self.employee_id.sudo().parent_id.parent_id.user_id
        return user.filtered('active').ids

    def _approval_card_count(self, request):
        self.ensure_one()
        if self.request_unit_hours:
            hours = round(float(self.number_of_hours or 0.0), 2)
            if hours == 1:
                return _("1 hour")
            digits = 0 if hours.is_integer() else 1 if round(hours, 1) == hours else 2
            return _("%s hours", formatLang(self.env, hours, digits=digits))
        days = self._leave_days()
        if days == 1:
            return _("1 day")
        if days == 0.5:
            # The title already says which half of the day was requested.
            return '' if self._pb_day_part() in ('am', 'pm') else _("Half a day")
        digits = 0 if float(days).is_integer() else 1 if round(days, 1) == days else 2
        return _("%s days", formatLang(self.env, days, digits=digits))

    # ------------------------------------------------ WDGAP QF3: part days
    @staticmethod
    def _pb_hhmm(value):
        """9.5 -> '09:30' (an hour field as a person reads it)."""
        value = float(value or 0.0)
        hours = int(value)
        minutes = int(round((value - hours) * 60))
        if minutes == 60:
            hours, minutes = hours + 1, 0
        return '%02d:%02d' % (hours, minutes)

    def _pb_day_part(self):
        """Which part of the day(s) this leave covers, as a short key.

        ``''`` whole days; ``'am'`` / ``'pm'`` one half day; ``'hours'`` a
        from/to time; ``'start_pm'`` / ``'end_am'`` / ``'start_pm_end_am'``
        several days that start in the afternoon and/or end in the morning.
        """
        self.ensure_one()
        if self.request_unit_hours:
            return 'hours'
        if not self.request_unit_half:
            return ''
        start, end = self.request_date_from_period, self.request_date_to_period
        if self.request_date_from and self.request_date_from == self.request_date_to:
            return start if start == end else ''
        key = []
        if start == 'pm':
            key.append('start_pm')
        if end == 'am':
            key.append('end_am')
        return '_'.join(key)

    def _approval_title(self, request):
        """Read the current leave name in the approver's language, including in the dock."""
        self.ensure_one()
        kind = self.holiday_status_id.name or _('Time off')
        # Older standard types can lack the translation on the type itself.
        if kind == self.holiday_status_id.with_context(lang='en_US').name:
            kind = {'Annual leave': _('Annual leave'), 'Sick leave': _('Sick leave'),
                    'Unpaid leave': _('Unpaid leave')}.get(kind, kind)
        title = _("%(what)s · %(who)s", what=kind, who=self.employee_id.name or '')
        dates = [format_date(self.env, day, date_format='d MMM yyyy')
                 for day in dict.fromkeys((self.request_date_from, self.request_date_to)) if day]
        return ' · '.join(filter(None, (title, ' – '.join(dates), self._pb_day_part_label())))

    def _pb_day_part_label(self):
        """The part of the day in words ('' for whole days)."""
        self.ensure_one()
        part = self._pb_day_part()
        if part == 'hours':
            return _("%(start)s to %(end)s",
                     start=self._pb_hhmm(self.request_hour_from),
                     end=self._pb_hhmm(self.request_hour_to))
        return {
            'am': _("Half day, morning"),
            'pm': _("Half day, afternoon"),
            'start_pm': _("Starts in the afternoon"),
            'end_am': _("Ends in the morning"),
            'start_pm_end_am': _("Starts in the afternoon, ends in the morning"),
        }.get(part, '')

    def _pb_documents(self):
        """The files attached to this leave (sudo; the caller has already
        decided the reader may see the leave)."""
        self.ensure_one()
        return self.env['ir.attachment'].sudo().search([
            ('res_model', '=', 'hr.leave'), ('res_id', '=', self.id)],
            order='id')

    def _pb_documents_label(self):
        count = len(self._pb_documents())
        if not count:
            return ''
        if count == 1:
            return _("1 document attached")
        return _("%s documents attached", count)

    def _approval_detail(self, request):
        self.ensure_one()
        chips = [
            {'label': _('From'), 'value': format_date(self.env, self.request_date_from, date_format='d MMM yyyy')},
            {'label': _('To'), 'value': format_date(self.env, self.request_date_to, date_format='d MMM yyyy')},
            {'label': _('Days'), 'value': formatLang(self.env, self._leave_days(), digits=2)},
        ]
        # WDGAP QF3: the part of the day and the papers, as text facts
        part = self._pb_day_part_label()
        if part:
            chips.append({'label': _('Part of the day'), 'value': part})
        papers = self._pb_documents_label()
        if papers:
            chips.append({'label': _('Documents'), 'value': papers})
        if self._leave_over_cutoff():
            chips.append({'label': _('Pay for that month'),
                          'value': _('Already being worked out')})
        return {'title': _('The time off'), 'columns': [], 'rows': [],
                'chips': chips, 'note': (self.name or '')[:240]}

    def _approval_withdraw(self, request, reason):
        """Withdrawn by whoever sent it in (WDGAP QF3).

        Before this the engine closed the request and the leave stayed
        "Waiting for approval" with nobody left to decide it — on the
        approvals screen ("cancel my request") as much as anywhere. A leave
        that is still waiting is now cancelled with it: history kept, the
        approver's to-do gone, the calendar entry removed. An approved leave
        is not touched here (its request is no longer open); that is the
        person's Cancel, with a reason.
        """
        for leave in self:
            if leave.state not in ('confirm', 'validate1'):
                continue
            # A savepoint of our own: the engine logs and swallows a failure
            # here, which is only safe when the failure cannot leave the
            # transaction aborted underneath it.
            with self.env.cr.savepoint():
                leave._pb_cancel_pending(reason)
        return True

    def _pb_cancel_pending(self, reason=None):
        """Take a leave that is still waiting out of the flow: state
        ``cancel`` through hr_holidays' own `_force_cancel` (which also runs
        `_post_leave_cancel`). The caller has already decided this person may
        do it; no request is decided by this."""
        leaves = self.filtered(lambda l: l.state in ('confirm', 'validate1'))
        if not leaves:
            return False
        leaves.sudo().with_context(**{ENGINE_APPLY: True})._force_cancel(
            reason or _("Withdrawn"), 'mail.mt_note',
            notify_responsibles=False)
        return True

    def _approval_validate(self):
        """The last moment before a request exists."""
        self.ensure_one()
        if self.state != 'confirm':
            raise UserError(_(
                "Only time off that is waiting for approval can be sent in."))
        if self._leave_open_request():
            raise UserError(_("This has already been sent in."))
        return True

    def _check_double_validation_rules(self, employees, state):
        # The route's last approver is recording a route the engine already
        # completed (`_pb_records_completed_route`, LS1 — the portal-supervisor
        # seam, generalised). The marker is a module-private object scoped to
        # this one leave: nothing that arrives over RPC can equal it.
        marker = self.env.context.get('_pb_completed_leave_route')
        if (len(self) == 1 and marker == (_PORTAL_ROUTE_APPLIED, self.id)
                and state in ('validate1', 'validate')):
            return
        return super()._check_double_validation_rules(employees, state)

    def _pb_records_completed_route(self, request):
        """LEAVESETUP P1 (LS1) — may THIS person record the route's decision?

        True only when the engine has finished the route: the request is
        approved, it is this leave's, every included approve / joint step is
        done, and the current user is the acting user of an approved seat on
        the LAST of them. Nothing here is a permission to decide anything: the
        decisions were all made, through `engine.decide`, by the people the
        route named. Read under sudo — it is the engine's own bookkeeping, and
        a named person may hold no right to read a step they did not sit on.
        """
        self.ensure_one()
        request = request.sudo()
        if not (request.state == 'approved'
                and request.res_model == 'hr.leave'
                and request.res_id == self.id):
            return False
        steps = request.step_ids.filtered(
            lambda s: s.included and s.kind in ('approve', 'joint')
        ).sorted('sequence')
        if not steps or any(step.status != 'done' for step in steps):
            return False
        last = steps[-1].seat_ids.filtered(
            lambda seat: seat.status == 'approved')
        return self.env.uid in last.acting_user_id.ids

    def _approval_apply(self, request):
        """The last approver approves the leave, as themselves."""
        self.ensure_one()
        if self.state in ('validate', 'refuse', 'cancel'):
            return True
        if self._pb_records_completed_route(request):
            # LEAVESETUP P1 (LS1): the route is complete and this person
            # holds its last approved seat. Recording that is not approving:
            # hr_holidays' own `action_approve` runs elevated, with the
            # module-private marker that lets `_check_double_validation_rules`
            # stand aside for this one leave. `env.uid` stays this person, so
            # the approvers and the chatter carry their name; constraints and
            # the leave-policy checks still run.
            steps = request.sudo().step_ids.filtered(
                lambda s: s.included and s.kind in ('approve', 'joint')
            ).sorted('sequence')
            leave = self.sudo().with_context(**{
                ENGINE_APPLY: True,
                '_pb_completed_leave_route': (_PORTAL_ROUTE_APPLIED, self.id)})
            first_approver = self.env['hr.employee']
            first_user = steps[0].seat_ids.filtered(
                lambda s: s.status == 'approved').acting_user_id
            if len(first_user) == 1:
                first_approver = self.env['hr.employee'].sudo().search([
                    ('company_id', '=', self.sudo().company_id.id),
                    ('user_id', '=', first_user.id)], limit=1)
            try:
                if leave.state == 'confirm':
                    leave.action_approve(check_state=False)
                if leave.state == 'validate1':
                    leave.action_approve(check_state=True)
                    if first_approver:
                        leave.first_approver_id = first_approver
            except (UserError, AccessError) as exc:
                raise UserError(_(
                    "This time off is approved, but it could not be recorded: "
                    "%(why)s Fix that and try again, or ask somebody who looks "
                    "after time off.",
                    why=(exc.args and exc.args[0]) or ''))
            return True
        # WHO MAY RECORD TIME OFF IS THE TIME-OFF MODULE'S OWN QUESTION, and
        # it has a better answer than any group check written here: the
        # officer tier, AND the person the employee's record names as their
        # leave manager, who usually holds no officer group at all. Asking it
        # by trying is the only way to get that answer; what this adds is the
        # sentence the person reads when it says no, because "You cannot
        # approve this leave" on a screen they never opened is not one.
        # A retry runs with the operator's ordinary leave permissions. Keep
        # the decision makers in the leave fields and the operator in the
        # engine's applied event. A retry must never create a decision.
        retry = request.sudo().block_reason and self.sudo()._holiday_recount(request.sudo())
        leave = self.with_context(**{ENGINE_APPLY: True})
        try:
            if leave.state == 'confirm':
                leave.action_approve(check_state=False)
            if leave.state == 'validate1':
                leave.action_approve(check_state=True)
        except (UserError, AccessError) as exc:
            raise UserError(_(
                "This time off is approved, but %(who)s is not allowed to "
                "record it (%(why)s). Ask somebody who looks after approvals "
                "to move this step to a person who is, or give them the Time "
                "off role.",
                who=self.env.user.name,
                why=(exc.args and exc.args[0]) or ''))
        if retry and leave.state == 'validate':
            decisions = request.sudo().decision_ids.filtered(
                lambda d: d.action == 'approve').sorted('id')
            if decisions:
                for field, decision in [('first_approver_id', decisions[0]),
                                        ('second_approver_id', decisions[-1])]:
                    if field == 'second_approver_id' and leave.validation_type != 'both':
                        continue
                    approver = self.env['hr.employee'].sudo().search([
                        ('company_id', '=', leave.company_id.id),
                        ('user_id', '=', decision.user_id.id)], limit=1)
                    if approver:
                        leave[field] = approver
        return True

    def _approval_reject(self, request, reason):
        self.ensure_one()
        if self.state not in ('refuse', 'cancel'):
            self.with_context(**{ENGINE_APPLY: True}).sudo().action_refuse()
            if reason:
                self.sudo().message_post(body=reason,
                                         subtype_xmlid='mail.mt_note')
        return True

    def _approval_return(self, request, reason):
        """Sent back: refused with the reason, so the person can ask again.

        hr_holidays has no "back to draft" for a leave under approval — the
        one honest answer it does have is a refusal that says what to change,
        which is what the person reads.
        """
        self.ensure_one()
        if self.state not in ('refuse', 'cancel'):
            self.with_context(**{ENGINE_APPLY: True}).sudo().action_refuse()
            # WF2 P6c (D36): the mark, not a status — the request stays
            # refused underneath (no day is held); our own screens read the
            # mark and say "Sent back" (`leave_sent_back.py`). Never cleared.
            if self.state == 'refuse':
                self.sudo().with_context(**{ENGINE_APPLY: True}).write(
                    {'pb_sent_back': True})
            self.sudo().message_post(
                body=_("Sent back: %s", reason or _('no reason given')),
                subtype_xmlid='mail.mt_note')
        return True

    # ==================================================================
    # The doors
    # ==================================================================
    @api.model_create_multi
    def create(self, vals_list):
        # WF2 P2b: the standard to-do made inside create waits for the route
        # (`activity_update` below), so it knows who the engine tells
        leaves = super(HrLeaveApproval, self.with_context(
            **{SINGLE_NOTICE_CREATING: True})).create(vals_list)
        leaves = leaves.with_env(self.env)
        if self.env.context.get(ENGINE_APPLY) \
                or self.env.context.get('leave_fast_create'):
            self._single_notice_flush_all(leaves)
            return leaves
        for leave in leaves:
            if leave.state != 'confirm':
                continue
            try:
                if not leave._leave_engine_managed():
                    continue
                self.env['biz.approval.engine'].submit(leave)
            except Exception as exc:    # noqa: BLE001
                # A leave that cannot be routed must still exist and still be
                # approvable the old way: the alternative is somebody unable
                # to ask for a day off because a route is half set up.
                _logger.warning('pb_timeoff: leave %s could not be sent for '
                                'approval: %s', leave.id, exc)
        self._single_notice_flush_all(leaves)
        # LEAVESETUP P1 (LS7): leave nobody had to approve, in a month whose
        # pay is already being worked out — payroll is TOLD, never asked
        for leave in leaves:
            if leave.state == 'validate' and leave.holiday_status_id.sudo() \
                    .leave_validation_type == 'no_validation':
                leave._pb_tell_payroll()
        return leaves

    # ---------------------------------------- LEAVESETUP P1: tell payroll
    def _pb_payroll_people(self):
        """Who holds "payroll_mgr" for this leave's company, and their backup
        (active internal logins only). Empty when nobody holds it."""
        self.ensure_one()
        Resp = self.env.get('biz.approval.responsibility')
        if Resp is None:
            return self.env['res.users']
        role = self.env['biz.approval.role'].sudo().search(
            [('key', '=', 'payroll_mgr')], limit=1)
        if not role:
            return self.env['res.users']
        company = self.company_id or self.employee_id.sudo().company_id \
            or self.env.company
        row, _via = Resp.sudo().resolve(company, role, [''],
                                        fields.Date.today())
        if not row:
            return self.env['res.users']
        return (row.user_id | row.backup_user_id).filtered(
            lambda u: u.active and not u.share)

    def _pb_tell_payroll(self):
        """One in-app to-do per payroll person, once per leave. Cloned from
        the "tell HR" alert of a backdated request (`_pb_alert_hr`), without
        its email: tenants have outgoing mail off on purpose. Never raises —
        the leave is already recorded."""
        self.ensure_one()
        try:
            if not self._leave_over_cutoff():
                return False
            people = self._pb_payroll_people()
        except Exception:                                   # noqa: BLE001
            _logger.warning('pb_timeoff: the payroll notice check failed',
                            exc_info=True)
            return False
        if not people:
            return False
        leave = self.sudo()
        summary = _("Time off in a month whose pay is being worked out")
        told = leave.activity_ids.filtered(
            lambda a: a.summary == summary).user_id
        made = 0
        for user in people - told:
            try:
                with self.env.cr.savepoint():
                    leave.with_context(mail_activity_quick_update=True) \
                        .activity_schedule(
                            'mail.mail_activity_data_todo',
                            user_id=user.id, summary=summary,
                            note=self._pb_payroll_body())
                    made += 1
            except Exception:                               # noqa: BLE001
                _logger.warning('pb_timeoff: the payroll notice failed',
                                exc_info=True)
        return bool(made)

    def _pb_payroll_body(self):
        self.ensure_one()
        leave = self.sudo()
        start, end = leave.request_date_from, leave.request_date_to
        dates = str(start or '') if not end or end == start else _(
            "%(start)s to %(end)s", start=start, end=end)
        return _(
            "%(who)s is taking %(what)s, %(dates)s, in a month whose pay is "
            "already being worked out. Nobody needed to approve it.",
            who=leave.employee_id.name or '',
            what=leave.holiday_status_id.name or _('time off'),
            dates=dates)

    def _single_notice_flush_all(self, leaves):
        """WF2 P2b: decide every standard to-do that waited on the route."""
        engine = self.env['biz.approval.engine']
        for leave in leaves:
            engine.single_notice_flush(leave)

    # ------------------------------------------- WF2 P2b: approvers told once
    def _get_responsible_for_approval(self):
        responsible = super()._get_responsible_for_approval()
        told = self.env.context.get(SINGLE_NOTICE_TOLD)
        if told:
            responsible = responsible.filtered(lambda u: u.id not in told)
        return responsible

    def activity_update(self):
        """The standard "time off to approve" to-do, without a second one.

        With a live route the approval engine tells each approver itself
        ("Your approval is needed" + a to-do on the request). The standard
        to-do is then left out for exactly the people the engine proves it
        told; everyone else (and every leave without a live route) gets it as
        before. Kill switch: `biz_approval.single_notice`.
        """
        ctx = self.env.context
        if ctx.get('mail_activity_automation_skip') \
                or SINGLE_NOTICE_TOLD in ctx:
            return super().activity_update()
        engine = self.env['biz.approval.engine']
        try:
            guarded = self.filtered(
                lambda l: l.state in ('confirm', 'validate1')
                and l.holiday_status_id.leave_validation_type != 'no_validation'
                and l._leave_engine_managed()) \
                if engine._single_notice_on() else self.browse()
        except Exception:       # noqa: BLE001 — when in doubt, as before
            _logger.exception('pb_timeoff: single-notice check failed')
            guarded = self.browse()
        if not guarded:
            return super().activity_update()
        rest = self - guarded
        if rest:
            super(HrLeaveApproval, rest).activity_update()
        submitting = bool(ctx.get(SINGLE_NOTICE_CREATING)) and not (
            ctx.get(ENGINE_APPLY) or ctx.get('leave_fast_create'))
        for leave in guarded:
            people = leave.sudo()._get_responsible_for_approval()

            def send(users, leave=leave, everyone=people):
                # A later approver can open the request only after their step starts.
                # Keep the stock fallback when the workflow has no working notice.
                if users and engine.tells_approver(leave):
                    route = engine._latest_request(leave)
                    later = route.step_ids.filtered(lambda s: s.status == 'pending')
                    users = users - later.seat_ids.acting_user_id
                told = everyone - users if users is not None else everyone
                leave.with_context(**{
                    SINGLE_NOTICE_TOLD: told.ids}).activity_update()
            if not people:
                send(people)
                continue
            engine.notify_unless_told(
                leave, people, send, live=True, always=True,
                submitting=submitting and leave.state == 'confirm',
                what='time off %s' % leave.id)
        return None

    def _pb_blocked_route_guard(self):
        """LEAVESETUP P1 — a route that is stuck is mended, not walked past.

        A leave whose open request has no step waiting (blocked: nobody could
        be found) used to fall through to the old approval, so any officer
        could approve it past the route. Only a time-off administrator still
        can — they are the people who mend a stuck route."""
        if self.env.user.has_group(TIME_OFF_ADMIN_GROUP):
            return True
        raise UserError(_(
            "This request is waiting for an approver to be set. Ask whoever "
            "looks after approvals."))

    def action_approve(self, check_state=True):
        """One press = one decision on the live route."""
        if self.env.context.get(ENGINE_APPLY):
            return super().action_approve(check_state=check_state)
        routed = self.env['hr.leave']
        for leave in self:
            request = leave._leave_open_request() \
                if leave._leave_engine_managed() else False
            if not request:
                continue
            step = request.step_ids.filtered(
                lambda s: s.status == 'active').sorted('sequence')[:1]
            if not step:
                leave._pb_blocked_route_guard()
                continue
            self.env['biz.approval.engine'].decide(
                request.id, step.key, 'approve')
            routed |= leave
        rest = self - routed
        if rest:
            return super(HrLeaveApproval, rest).action_approve(
                check_state=check_state)
        return True

    def action_refuse(self):
        if self.env.context.get(ENGINE_APPLY):
            return super().action_refuse()
        routed = self.env['hr.leave']
        for leave in self:
            request = leave._leave_open_request() \
                if leave._leave_engine_managed() else False
            if not request:
                continue
            step = request.step_ids.filtered(
                lambda s: s.status == 'active').sorted('sequence')[:1]
            if not step:
                leave._pb_blocked_route_guard()
                continue
            self.env['biz.approval.engine'].decide(
                request.id, step.key, 'reject', _("Refused"))
            routed |= leave
        rest = self - routed
        if rest:
            return super(HrLeaveApproval, rest).action_refuse()
        return True

    # ------------------------------------------------------------- the seed
    @api.model
    def _approval_escalate_days(self):
        """How long a step may sit past its deadline before the HR lead is
        told. A dial rather than a number in code (`pb_timeoff.escalate_days`,
        2) — how long is too long is a business fact."""
        raw = self.env['ir.config_parameter'].sudo().get_param(
            'pb_timeoff.escalate_days')
        try:
            return max(0, int(raw)) if raw not in (None, False, '') else 2
        except (TypeError, ValueError):
            return 2

    @api.model
    def _approval_seed_default(self, company):
        Seed = self.env['biz.approval.seed']
        Seed.fill_role_from_group(company, 'hr_lead', OFFICER_GROUP)
        return Seed.lay(
            company, LEAVE_PROCESS_KEY, 'Time off',
            route(
                manager_step(
                    _('Their manager'),
                    condition={'fact': 'validation_type', 'op': 'in',
                               'value': ['manager', 'both']}),
                role_step(
                    _('HR lead'), 'hr_lead',
                    condition={'fact': 'validation_type', 'op': 'in',
                               'value': ['hr', 'both']}),
                escalate_days=self._approval_escalate_days(),
                # WHO GETS TOLD WHEN A MANAGER SITS ON A DAY-OFF REQUEST.
                # Without this the engine's only escalation address is
                # whoever PUBLISHED the route, which on this database is an
                # administrator — so the sheet's "tell HR after two days"
                # reached nobody in HR. It goes through the engine's own late
                # block; a second chaser of our own is exactly what the
                # Approval Matrix exists to prevent.
                escalate_role='hr_lead',
            ),
            binding_note='What each kind of time off already asked for: the '
                         'manager, an officer, or both.',
            model_name='hr.leave',
            role_keys=('hr_lead',),
            reason='Set up when time-off approvals were switched on')


def seed_all(env):
    done = 0
    for company in env['res.company'].sudo().search([], order='id'):
        try:
            if env['hr.leave']._approval_seed_default(company):
                done += 1
        except Exception:       # noqa: BLE001 — an upgrade must not die here
            _logger.exception('pb_timeoff: %s has no time-off route',
                              company.name)
    return done


class BizApprovalRequestSeatLeave(models.Model):
    """A seat on a leave is also a permission to read that leave (AM60)."""
    _inherit = 'biz.approval.request.seat'

    @api.model_create_multi
    def create(self, vals_list):
        seats = super().create(vals_list)
        for seat in seats:
            request = seat.step_id.request_id
            if request.res_model != 'hr.leave' or not request.res_id:
                continue
            leave = self.env['hr.leave'].sudo().browse(
                request.res_id).exists()
            people = {seat.acting_user_id.id, seat.user_id.id}
            people.discard(False)
            if leave and people:
                leave.with_context(**{ENGINE_APPLY: True}).write({
                    'seat_user_ids': [(4, uid) for uid in sorted(people)]})
        return seats


class LeaveApprovalEngine(models.AbstractModel):
    _inherit = 'biz.approval.engine'

    def _run_apply(self, request, record=None):
        if request.res_model == 'hr.leave':
            record = record if record is not None else request._record()
            record = record.with_context(
                _pb_holiday_check=(_HOLIDAY_CHECK, request.res_id, request.id))
        return super()._run_apply(request, record)
