# Part of Payobook. See LICENSE file for full copyright and licensing details.
"""pb.ot.desk — RPC facade for the Overtime Desk cockpit (Phase K §3c).

An AbstractModel (no table) exposing the org-wide OT approval queue with ceiling
context + a live Bonus-Hours split preview, bulk approve with per-row results, a
config gallery, and a RESTRICTED Bonus Hours review (payroll-manager tier).

Facade doctrine (C18.17 / C18.55a): this surface NEVER writes a state field and
NEVER sudo's a mutation — approvals ride ``hr.overtime.request``'s OWN gated
actions as the real clicking user; reads that must span the org use sudo behind
a manager gate (one-permission-world). The Bonus review is read-only and
server-gated regardless of what the client renders.
"""

from datetime import date, timedelta

from odoo import _, api, models
from odoo.exceptions import AccessError, UserError

_OT_TYPES = ('weekday', 'weekend', 'holiday', 'night')
_OT_COLORS = {'weekday': '#e74c3c', 'weekend': '#9b59b6',
              'holiday': '#e67e22', 'night': '#2c3e50'}
_BONUS_PAGE = 100          # bonus review rows per page
_BONUS_SCAN_CAP = 5000     # hard cap on the bonus scan (surfaced, never silent)
_CSV_CAP = 20000           # export row cap (surfaced)
#: Queue cards per page of the shared filter panel (FILTER wave 8). Each card
#: carries a live split preview, so the page is kept short; "Show N more"
#: appends the next one.
_QUEUE_PAGE = 40


class PbOtDesk(models.AbstractModel):
    _name = 'pb.ot.desk'
    _description = 'Overtime Desk Cockpit'
    # FILTER wave 8: the approval queue sits on the shared filter panel. The
    # Bonus Hours review keeps its own server filters (a second surface over
    # the same model with a different base, R5-like) and is untouched.
    _inherit = ['pb.filter.mixin']

    # ------------------------------------------------------------- access
    @api.model
    def _require_manager(self):
        """The queue + approvals are attendance-manager only (clone of
        hr.attendance.weekentry._require_manager)."""
        u = self.env.user
        if not (u.has_group('hr_attendance.group_hr_attendance_manager')
                or u.has_group('base.group_system')):
            raise AccessError(_("The Overtime Desk is restricted to attendance managers."))

    def _is_bonus_viewer(self):
        """The Bonus Hours review is a RESTRICTED slice — payroll-manager tier
        only (the owner-mandated restriction). Approver-tier managers do NOT see
        it."""
        u = self.env.user
        for g in ('om_hr_payroll.group_hr_payroll_manager',
                  'pb_hr_payroll_base.group_payroll_super_admin',
                  'base.group_system'):
            try:
                if u.has_group(g):
                    return True
            except (ValueError, KeyError):
                continue
        return False

    @api.model
    def _require_bonus_viewer(self):
        if not self._is_bonus_viewer():
            raise AccessError(_(
                "Bonus Hours review is restricted to payroll managers."))

    # ------------------------------------------------------------- helpers
    def _co_ids(self):
        return self.env.companies.ids or [self.env.company.id]

    def _emp_card(self, emp):
        return {
            'id': emp.id,
            'name': emp.name,
            'avatar_url': '/web/image/hr.employee/%s/avatar_128' % emp.id,
            'department': emp.department_id.name if emp.department_id else '',
        }

    def _split_preview(self, req):
        """Live split for a submitted request: what approval would store right
        now. Exclude the request's own id (it is 'submitted' and thus counted by
        _allowance)."""
        entry = req.actual_hours or req.planned_hours or 0.0
        approved, bonus = self.env['pb.ot.ceiling']._split(
            req.employee_id, req.date, entry, exclude_ids=[req.id])
        return {'entry': round(entry, 2), 'approved': approved, 'bonus': bonus}

    # ------------------------------------------------------------- desk load
    @api.model
    def get_desk(self, with_queue=True):
        """The board: numbers, rules, and (for older callers) the whole queue.

        The cockpit itself passes ``with_queue=False`` since FILTER wave 8 and
        reads the queue a page at a time through :meth:`get_queue_page`, for
        the filter panel's state. The full list stays here for the callers
        that read it (R4).
        """
        # Review K-F5: the sidebar admits BOTH tiers, so the entry gate must
        # too. A pure bonus viewer (payroll manager without the attendance
        # role) gets the Bonus review surface with an EMPTY approval queue —
        # the queue and its actions stay attendance-manager territory.
        can_act = True
        try:
            self._require_manager()
        except AccessError:
            can_act = False
            self._require_bonus_viewer()
        co_ids = self._co_ids()
        # queue: submitted requests org-wide, company-scoped (C18.11/18). sudo:
        # one-permission-world read behind the manager gate (the officer record
        # rule is own-only, so a plain read would hide other people's requests).
        Req = self.env['hr.overtime.request'].sudo()
        reqs = Req.search(self._waiting_domain() + [
            ('employee_id.company_id', 'in', co_ids),
        ], order='date desc, id desc') if (can_act and with_queue) else Req.browse()

        return {
            'can_view_bonus': self._is_bonus_viewer(),
            'can_act': can_act,
            'kpis': self._kpis(co_ids),
            'queue': self._queue_cards(reqs),
            'configs': self._config_gallery(),
            'bonus_presets': self._preset_list(),
        }

    @api.model
    def start_hours(self, employee_id, day, kind, hours, reason):
        self._require_manager()
        employee = self.env['hr.employee'].search([
            ('id', '=', int(employee_id)), ('company_id', 'in', self._co_ids())], limit=1)
        if not employee or not day or not reason.strip() or not 0 < float(hours) <= 24:
            raise UserError(_('Choose an employee and work day, enter up to 24 hours and add a reason.'))
        row = self.env['hr.overtime.request'].create({
            'employee_id': employee.id, 'company_id': employee.sudo().company_id.id,
            'date': day, 'overtime_type': kind, 'planned_hours': float(hours), 'reason': reason.strip()})
        row.action_submit()
        return row.id

    def _verification(self):
        """Use the latest attempt only. A recorded decision is never a new vote."""
        if not self._ot_can_act():
            return [], []
        submitted = self.env['hr.overtime.request'].sudo().search([
            ('state', '=', 'submitted'), ('employee_id.company_id', 'in', self._co_ids())])
        if not submitted:
            return [], []
        ids = self.env['biz.approval.request'].sudo().search([
            ('res_id', 'in', submitted.ids), ('res_model', '=', 'hr.overtime.request'), ('company_id', 'in', self._co_ids()),
            ('state', 'in', ['approved', 'applied', 'blocked'])]).mapped('res_id')
        rows = self.env['hr.overtime.request'].sudo().search([
            ('id', 'in', ids), ('employee_id.company_id', 'in', self._co_ids()),
            ('state', '=', 'submitted')]) if ids else []
        verify, attention = [], []
        for r in rows:
            if r.approval_state == 'approved' and r._proof_errors():
                verify.append(r.id)
            elif r.approval_state in ('approved', 'applied', 'blocked'):
                attention.append(r.id)
        return verify, attention

    def _waiting_domain(self):
        verify, attention = self._verification()
        return [('state', '=', 'submitted'), ('id', 'not in', verify + attention)]

    @api.model
    def verify_hours(self, rid, values):
        self._require_manager()
        r = self.env['hr.overtime.request'].search([
            ('id', '=', int(rid)), ('employee_id.company_id', 'in', self._co_ids())], limit=1)
        if not r or (r.employee_id.sudo().user_id == self.env.user and not (
                (r.sudo().approval_request_id.version_id.definition or {}).get('safeguards', {})
                .get('approval_rules', {}).get('personal'))):
            raise AccessError(_('Another attendance manager must check these hours.'))
        r.check_access('write')
        request = r.sudo().approval_request_id
        if not request:
            raise UserError(_('There is no approval to finish.'))
        engine = self.env['biz.approval.engine']
        engine._lock(request)
        request.invalidate_recordset()
        r.invalidate_recordset()
        if (r.state != 'submitted' or request.state != 'approved'
                or request != r.sudo().approval_request_id or request.company_id != r.employee_id.sudo().company_id):
            raise UserError(_('Refresh the queue. This request has changed.'))
        allowed = {'consent': 'policy_employee_agreed_on', 'manager': 'policy_manager_approved_on',
                   'timesheet': 'policy_timesheet_reference', 'reference': 'policy_approval_reference'}
        plan = r._check_plan()
        clean = {field: str(values[k]).strip()[:250] for k, field in allowed.items()
                 if plan[k] and values.get(k)}
        if clean:
            r.write(clean)
        if r._proof_errors():
            return {'done': False, 'message': ' '.join(r._proof_errors())}
        done = engine._run_apply(request)
        return {'done': bool(done), 'message': '' if done else request.block_reason}

    def _queue_cards(self, reqs):
        """One card per request: who, when, the type, the split and the
        ceiling bars. A request still waiting shows what approval WOULD store
        right now; a decided one shows what was stored."""
        if not reqs:
            return []
        Req = self.env['hr.overtime.request'].sudo()
        emp_ids = reqs.mapped('employee_id').ids
        # ONE batched ceiling read for every employee on the page
        ceilings = self.env['hr.attendance.weekentry'].sudo()._ot_ceilings(
            emp_ids, date.today().isoformat()) if emp_ids else {}
        types = dict(Req._fields['overtime_type'].selection)
        states = dict(Req._fields['state'].selection)
        cards = []
        for r in reqs:
            waiting = r.state == 'submitted'
            route = r.approval_request_id
            verify = waiting and r.approval_state == 'approved'
            attention = waiting and r.approval_state in ('blocked', 'applied')
            if waiting:
                split = self._split_preview(r)
            else:
                split = {'entry': round(r.actual_hours or r.planned_hours or 0.0, 2),
                         'approved': round(r.approved_hours or 0.0, 2),
                         'bonus': round(r.bonus_hours or 0.0, 2)}
            cards.append({
                'id': r.id,
                'employee': self._emp_card(r.employee_id),
                'date': r.date.isoformat() if r.date else '',
                'type': r.overtime_type,
                'type_label': types.get(r.overtime_type, r.overtime_type),
                'color': _OT_COLORS.get(r.overtime_type, '#5A4BB0'),
                'rate': r.rate_display or '',
                'planned': round(r.planned_hours or 0.0, 2),
                'split': split,
                'ceiling': ceilings.get(r.employee_id.id, {}),
                'reason': r.reason or '',
                'state': r.state,
                'state_label': states.get(r.state, r.state),
                'can_act': waiting and not (verify or attention),
                'verify': verify,
                'attention': attention,
                'plan': r._check_plan() if waiting else {},
                'proof': {'consent': r.policy_employee_agreed_on or '',
                          'manager': r.policy_manager_approved_on or '',
                          'reference': r.policy_approval_reference or '',
                          'timesheet': r.policy_timesheet_reference or ''},
                'issues': r._proof_errors() if waiting else [],
                'block': route.block_reason if route and (verify or attention) else '',
                'history': [{'name': d.user_id.name, 'date': str(d.stamp)[:10], 'action': dict(d._fields['action']._description_selection(self.env)).get(d.action, _('Decision'))}
                            for d in route.sudo().decision_ids] if route else [],

            })
        return cards

    # ------------------------------------------------- the shared filter panel
    @api.model
    def _ot_can_act(self):
        try:
            self._require_manager()
            return True
        except AccessError:
            return False

    def _pbf_model(self):
        return 'hr.overtime.request'

    def _pbf_screen(self):
        return 'otqueue'

    def _pbf_records(self):
        # Same read as the queue always had: sudo behind the manager gate,
        # with the company boundary carried by the base domain below.
        return self.env['hr.overtime.request'].sudo()

    def _pbf_base_domain(self):
        if not self._ot_can_act():
            # Counts are asked without going through pbf_layout: a reader the
            # desk refuses must get nothing from them either.
            return [('id', '=', 0)]
        # Drafts are the employee's own, not yet sent; everything sent stays
        # findable, and the first view narrows to what waits for a decision.
        return [('employee_id.company_id', 'in', self._co_ids()),
                ('state', 'in', ('submitted', 'approved', 'refused'))]

    def _pbf_search_fields(self):
        return ['employee_id.name', 'department_id.name', 'reason']

    def _pbf_sorts(self):
        return [
            {'key': 'newest', 'label': _('Newest day first'), 'order': 'date desc, id desc'},
            {'key': 'oldest', 'label': _('Oldest day first'), 'order': 'date asc, id asc'},
            {'key': 'hours', 'label': _('Most hours first'), 'order': 'planned_hours desc, date desc, id desc'},
            {'key': 'name', 'label': _('Name, A to Z'), 'order': 'employee_id, date desc, id desc'},
        ]

    def _pbf_spec(self):
        verify, attention = self._verification()
        spec = [
            # ---- pinned: whose team, what kind, which day
            {'key': 'department', 'label': _('Department'), 'icon': 'building',
             'group': 'people', 'type': 'many2one', 'path': 'department_id', 'pinned': True,
             'none_label': _('No department')},
            # a choice, not the field's selection: the card's own words, and
            # translated by _() rather than by stored selection rows (F27/F28)
            {'key': 'type', 'label': _('Kind of overtime'), 'icon': 'clock',
             'group': 'work', 'type': 'choice', 'pinned': True,
             'options': [
                 {'value': 'weekday', 'label': _('Weekday'), 'domain': [('overtime_type', '=', 'weekday')]},
                 {'value': 'weekend', 'label': _('Weekend'), 'domain': [('overtime_type', '=', 'weekend')]},
                 {'value': 'holiday', 'label': _('Public Holiday'), 'domain': [('overtime_type', '=', 'holiday')]},
                 {'value': 'night', 'label': _('Night'), 'domain': [('overtime_type', '=', 'night')]},
             ]},
            {'key': 'day', 'label': _('Day worked'), 'icon': 'calendar',
             'group': 'dates', 'type': 'date', 'path': 'date', 'pinned': True,
             'presets': ['today', 'this_week', 'this_month', 'last_month', 'last_90',
                         'this_quarter', 'this_year', 'last_year']},
            # ---- more filters
            {'key': 'status', 'label': _('Where it is'), 'icon': 'inbox',
             'group': 'work', 'type': 'choice',
             'options': [
                 {'value': 'submitted', 'label': _('Waiting for a decision'), 'tone': 'amber',
                  'domain': [('state', '=', 'submitted'), ('id', 'not in', verify + attention)]},
                 {'value': 'verify', 'label': _('Verify hours'), 'tone': 'amber',
                  'domain': [('id', 'in', verify)]},
                 {'value': 'attention', 'label': _('Needs attention'), 'tone': 'rose',
                  'domain': [('id', 'in', attention)]},
                 {'value': 'approved', 'label': _('Approved'), 'tone': 'green',
                  'domain': [('state', '=', 'approved')]},
                 {'value': 'refused', 'label': _('Refused'), 'tone': 'slate',
                  'domain': [('state', '=', 'refused')]},
             ]},
            {'key': 'employee', 'label': _('Person'), 'icon': 'user',
             'group': 'people', 'type': 'many2one', 'path': 'employee_id'},
            {'key': 'manager', 'label': _('Manager'), 'icon': 'userCheck',
             'group': 'people', 'type': 'many2one', 'path': 'manager_id',
             'none_label': _('No manager')},
            {'key': 'planned', 'label': _('Hours asked for'), 'icon': 'clock',
             'group': 'work', 'type': 'number', 'path': 'planned_hours'},
            {'key': 'rule', 'label': _('Overtime rule'), 'icon': 'sliders',
             'group': 'work', 'type': 'many2one', 'path': 'overtime_config_id',
             'none_label': _('No rule matched')},
            {'key': 'company', 'label': _('Company'), 'icon': 'landmark',
             'group': 'work', 'type': 'many2one', 'path': 'employee_id.company_id'},
        ]
        if self._is_bonus_viewer():
            # Bonus hours are the restricted slice (payroll-manager tier): an
            # approver-only manager never gets a filter that reads them.
            spec[5:5] = [
                {'key': 'overflow', 'label': _('Beyond the ceiling'), 'icon': 'coins',
                 'group': 'pay', 'type': 'choice',
                 'options': [
                     {'value': 'yes', 'label': _('Has bonus hours'), 'tone': 'amber',
                      'domain': [('bonus_hours', '>', 0)]},
                     {'value': 'no', 'label': _('Within the ceiling'), 'tone': 'green',
                      'domain': ['|', ('bonus_hours', '=', False), ('bonus_hours', '<=', 0)]},
                 ]},
                {'key': 'bonus', 'label': _('Bonus hours'), 'icon': 'coins',
                 'group': 'pay', 'type': 'number', 'path': 'bonus_hours'},
            ]
        return spec

    def _pbf_builtin_views(self):
        waiting = ['submitted']
        return [
            {'key': 'todo', 'label': _('To approve'), 'icon': 'inbox',
             'filters': {'status': waiting}},
            {'key': 'verify', 'label': _('Verify hours'), 'filters': {'status': ['verify']}},
            {'key': 'attention', 'label': _('Needs attention'), 'filters': {'status': ['attention']}},
            {'key': 'ready', 'label': _('Processed'), 'filters': {'status': ['approved']}},
            {'key': 'all_requests', 'label': _('All requests'), 'filters': {}},
            {'key': 'declined', 'label': _('Declined'), 'filters': {'status': ['refused']}},
            {'key': 'approved_month', 'label': _('Approved this month'),
             'filters': {'status': ['approved'], 'day': {'preset': 'this_month'}}},
            {'key': 'bonus', 'label': _('With bonus hours'),
             'filters': {'overflow': ['yes']}},
            {'key': 'weekend', 'label': _('Weekend and holiday'),
             'filters': {'status': waiting, 'type': ['weekend', 'holiday']}},
            {'key': 'week', 'label': _('This week'),
             'filters': {'status': waiting, 'day': {'preset': 'this_week'}}},
        ]

    @api.model
    def pbf_layout(self):
        if not self._ot_can_act():
            # the desk's own gate: a pure bonus viewer has no approval queue
            return {'refused': _("The approval queue is for attendance managers. "
                                 "You can open the Bonus Hours review above.")}
        return super().pbf_layout()

    @api.model
    def get_queue_page(self, filters=None, search=None, sort=None, offset=0,
                       limit=_QUEUE_PAGE):
        """One page of the approval queue for the filter panel's state."""
        self._require_manager()
        try:
            offset = max(0, int(offset or 0))
            limit = max(1, min(int(limit or _QUEUE_PAGE), 100))
        except (TypeError, ValueError):
            offset, limit = 0, _QUEUE_PAGE
        Req = self._pbf_records()
        domain = self.pbf_domain(filters or {}, search)
        reqs = Req.search(domain, order=self.pbf_order(sort) or 'date desc, id desc',
                          offset=offset, limit=limit)
        return {
            'rows': self._queue_cards(reqs),
            'total': Req.search_count(domain),
            'offset': offset,
        }

    def _kpis(self, co_ids):
        Req = self.env['hr.overtime.request'].sudo()
        today = date.today()
        m_start = today.replace(day=1)
        # month OT by type (submitted+approved approved_hours)
        by_type = {t: 0.0 for t in _OT_TYPES}
        groups = Req.read_group(
            [('date', '>=', m_start), ('date', '<=', today),
             ('state', 'in', ('submitted', 'approved')),
             ('employee_id.company_id', 'in', co_ids)],
            ['approved_hours:sum', 'overtime_type'], ['overtime_type'])
        for g in groups:
            t = g.get('overtime_type')
            if t in by_type:
                by_type[t] = round(g.get('approved_hours') or 0.0, 2)
        verify, attention = self._verification()
        pending = Req.search_count([
            ('state', '=', 'submitted'), ('id', 'not in', verify + attention),
            ('employee_id.company_id', 'in', co_ids)])

        # over-90%-of-ANY-enforced-ceiling employees (month/year gauge proxy)
        over_ceiling = self._over_ceiling_count(co_ids)

        out = {
            'pending': pending, 'verify': len(verify), 'attention': len(attention),
            'by_type': [{'type': t, 'label': t.title(),
                         'color': _OT_COLORS[t], 'hours': by_type[t]}
                        for t in _OT_TYPES],
            'month_total': round(sum(by_type.values()), 2),
            'over_ceiling': over_ceiling,
        }
        if self._ot_can_act():
            stages = [('todo', [('state', '=', 'submitted'), ('id', 'not in', verify + attention)]), ('verify', [('id', 'in', verify)]),
                      ('attention', [('id', 'in', attention)]), ('ready', [('state', '=', 'approved')])]
            out['stages'] = {}
            for key, domain in stages:
                base = domain + [('employee_id.company_id', 'in', co_ids)]
                if key == 'ready':
                    count, regular, bonus = Req._read_group(
                        base, [], ['__count', 'approved_hours:sum', 'bonus_hours:sum'])[0]
                    hours = (regular or 0) + (bonus or 0)
                else:
                    rows = Req.search(base)
                    count = len(rows)
                    hours = sum(r.actual_hours or r.planned_hours for r in rows)
                out['stages'][key] = {'count': count, 'hours': round(hours, 2)}
        # month bonus-hours total — bonus viewers only (rail 2 / restriction)
        if self._is_bonus_viewer():
            bgroups = Req.read_group(
                [('date', '>=', m_start), ('date', '<=', today),
                 ('state', '=', 'approved'),
                 ('bonus_hours', '>', 0),
                 ('employee_id.company_id', 'in', co_ids)],
                ['bonus_hours:sum'], [])
            out['bonus_month'] = round(
                (bgroups[0].get('bonus_hours') if bgroups else 0.0) or 0.0, 2)
        return out

    def _over_ceiling_count(self, co_ids):
        """How many employees with OT this month are within 10% of (or over)
        their monthly cap — the red-pulse KPI."""
        Req = self.env['hr.overtime.request'].sudo()
        today = date.today()
        m_start = today.replace(day=1)
        groups = Req.read_group(
            [('date', '>=', m_start), ('date', '<=', today),
             ('state', 'in', ('submitted', 'approved')),
             ('employee_id.company_id', 'in', co_ids)],
            ['approved_hours:sum'], ['employee_id'])
        emp_ids = [g['employee_id'][0] for g in groups
                   if g.get('employee_id')]
        if not emp_ids:
            return 0
        ceilings = self.env['hr.attendance.weekentry'].sudo()._ot_ceilings(
            emp_ids, today.isoformat())
        n = 0
        for g in groups:
            eid = g['employee_id'][0] if g.get('employee_id') else False
            cap = (ceilings.get(eid) or {}).get('cap_month') or 0.0
            used = g.get('approved_hours') or 0.0
            if cap and used >= 0.9 * cap:
                n += 1
        return n

    def _config_gallery(self):
        """The active OT configs + the resolved period ceilings (read-only
        gallery; native VU-skinned forms open from a card for editing)."""
        cfgs = self.env['hr.overtime.config'].sudo().search(
            [('active', '=', True)], order='sequence, id')
        ceil = self.env['pb.ot.ceiling']._for_company(self.env.company)
        cards = []
        for c in cfgs:
            cards.append({
                'id': c.id,
                'name': c.name,
                'type': c.overtime_type,
                'color': _OT_COLORS.get(c.overtime_type, '#5A4BB0'),
                'rate': c.rate_display or '',
                'rate_multiplier': c.rate_multiplier,
                'days': c.applicable_days_display or '',
                'window': _('All hours') if c.time_display == 'All hours' else c.time_display or '',
                'threshold': c.threshold_hours,
                'requires_approval': c.requires_approval,
                'day_dots': [bool(getattr(c, f)) for f in (
                    'apply_monday', 'apply_tuesday', 'apply_wednesday',
                    'apply_thursday', 'apply_friday', 'apply_saturday',
                    'apply_sunday')],
            })
        return {
            'cards': cards,
            'caps': {
                'daily': ceil.daily_cap,
                'weekly': ceil.weekly_cap,
                'biweekly': ceil.biweekly_cap,
                'monthly': ceil.monthly_cap,
                'annual': ceil.annual_cap,
                'annual_special': ceil.annual_cap_special,
            },
        }

    # ------------------------------------------------------------- act
    @api.model
    def act(self, request_ids, action, note=False):
        """Approve/refuse submitted requests AS THE REAL USER (no sudo). Bulk =
        per-row results; a young-worker block (or any model refusal) is caught
        per row and the batch never aborts (§3c)."""
        self._require_manager()
        if action not in ('approve', 'refuse'):
            raise AccessError(_("Unknown action."))
        ids = [int(x) for x in (request_ids or [])]
        results = []
        Req = self.env['hr.overtime.request']
        for rid in ids:
            rec = Req.browse(rid).exists()
            if not rec:
                results.append({'id': rid, 'ok': False, 'error': _("No longer exists.")})
                continue
            name = rec.employee_id.name
            try:
                with self.env.cr.savepoint():
                    if rec.state != 'submitted' or rec.approval_state in ('approved', 'applied', 'blocked'):
                        raise UserError(_('This is no longer waiting for a decision. Refresh the queue.'))
                    if action == 'approve':
                        rec.action_approve()
                    else:
                        rec.action_refuse()
                results.append({'id': rid, 'ok': True, 'name': name})
            except Exception as e:  # model refusal → per-row chip, batch survives
                results.append({'id': rid, 'ok': False, 'name': name,
                                'error': self._msg(e)})
        return {'results': results}

    # ------------------------------------------------------- bonus review
    def _preset_list(self):
        return [
            {'key': 'today', 'label': _("Today")},
            {'key': 'week', 'label': _("This week")},
            {'key': 'month', 'label': _("This month")},
            {'key': 'custom', 'label': _("Custom range")},
        ]

    def _preset_range(self, preset):
        today = date.today()
        if preset == 'today':
            return today, today
        if preset == 'week':
            monday = today - timedelta(days=today.weekday())
            return monday, monday + timedelta(days=6)
        if preset == 'month':
            m_start = today.replace(day=1)
            return m_start, today
        return None, None

    def _bonus_domain(self, filters):
        filters = filters or {}
        dom = [('state', '=', 'approved'), ('bonus_hours', '>', 0),
               ('employee_id.company_id', 'in', self._co_ids())]
        preset = filters.get('preset')
        df, dt = None, None
        if preset and preset != 'custom':
            df, dt = self._preset_range(preset)
        else:
            df = filters.get('date_from') or None
            dt = filters.get('date_to') or None
        if df:
            dom.append(('date', '>=', df))
        if dt:
            dom.append(('date', '<=', dt))
        # employees/departments accept either an id list (programmatic) or a
        # free-text name (the cockpit's filter rail).
        if filters.get('employee_ids'):
            dom.append(('employee_id', 'in',
                        [int(x) for x in filters['employee_ids']]))
        elif filters.get('employee'):
            dom.append(('employee_id.name', 'ilike', filters['employee']))
        if filters.get('department_ids'):
            dom.append(('department_id', 'in',
                        [int(x) for x in filters['department_ids']]))
        elif filters.get('department'):
            dom.append(('department_id.name', 'ilike', filters['department']))
        if filters.get('overtime_type'):
            dom.append(('overtime_type', '=', filters['overtime_type']))
        if filters.get('company_id'):
            dom.append(('employee_id.company_id', '=', int(filters['company_id'])))
        if filters.get('min_hours'):
            try:
                dom.append(('bonus_hours', '>=', float(filters['min_hours'])))
            except (TypeError, ValueError):
                pass
        return dom

    def _group_key(self, r, group_by):
        d = r.date
        if group_by == 'department':
            dep = r.department_id
            return (dep.id if dep else 0, dep.name if dep else _("No department"))
        if group_by == 'day':
            return (d.isoformat(), d.strftime('%d %b %Y'))
        if group_by == 'week':
            iso = d.isocalendar()
            return ('%s-W%02d' % (iso[0], iso[1]), _("Week %s") % iso[1])
        if group_by == 'month':
            return (d.strftime('%Y-%m'), d.strftime('%b %Y'))
        # default: employee
        return (r.employee_id.id, r.employee_id.name)

    @api.model
    def get_bonus_hours(self, filters=None, page=0, group_by='employee'):
        self._require_bonus_viewer()
        if group_by not in ('employee', 'department', 'day', 'week', 'month'):
            group_by = 'employee'
        Req = self.env['hr.overtime.request'].sudo()
        dom = self._bonus_domain(filters)
        total_count = Req.search_count(dom)
        capped = total_count > _BONUS_SCAN_CAP
        recs = Req.search(dom, order='date desc, id desc', limit=_BONUS_SCAN_CAP)

        # grand totals + group aggregates over the (capped) scan
        grand_hours = 0.0
        agg = {}
        for r in recs:
            b = r.bonus_hours or 0.0
            grand_hours += b
            key, label = self._group_key(r, group_by)
            a = agg.setdefault(key, {'label': label, 'hours': 0.0, 'count': 0})
            a['hours'] += b
            a['count'] += 1
        groups = sorted(agg.values(), key=lambda x: -x['hours'])
        for g in groups:
            g['hours'] = round(g['hours'], 2)

        # paged detail rows
        start = max(0, int(page)) * _BONUS_PAGE
        page_recs = recs[start:start + _BONUS_PAGE]
        rows = [{
            'id': r.id,
            'employee': r.employee_id.name,
            'employee_id': r.employee_id.id,
            'department': r.department_id.name if r.department_id else '',
            'date': r.date.isoformat() if r.date else '',
            'type': r.overtime_type,
            'type_label': dict(Req._fields['overtime_type'].selection).get(
                r.overtime_type, r.overtime_type),
            'approved': round(r.approved_hours or 0.0, 2),
            'bonus': round(r.bonus_hours or 0.0, 2),
        } for r in page_recs]

        return {
            'rows': rows,
            'groups': groups,
            'group_by': group_by,
            'grand_hours': round(grand_hours, 2),
            'grand_count': len(recs),
            'total_count': total_count,
            'page': int(page),
            'page_size': _BONUS_PAGE,
            'has_more': start + _BONUS_PAGE < len(recs),
            'capped': capped,
            'cap': _BONUS_SCAN_CAP,
        }

    @api.model
    def export_bonus_csv(self, filters=None):
        """Capped CSV of the bonus rows (row cap surfaced, never silent). Returns
        a base64 payload the cockpit downloads via a data-URI anchor — no
        ir.attachment persisted (the console stays read-only)."""
        self._require_bonus_viewer()
        import base64
        import csv
        import io
        Req = self.env['hr.overtime.request'].sudo()
        dom = self._bonus_domain(filters)
        total = Req.search_count(dom)
        truncated = total > _CSV_CAP
        recs = Req.search(dom, order='date desc, id desc', limit=_CSV_CAP)
        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(['Employee', 'Department', 'Date', 'OT Type',
                    'Approved Hours', 'Bonus Hours'])
        for r in recs:
            w.writerow([
                r.employee_id.name,
                r.department_id.name if r.department_id else '',
                r.date.isoformat() if r.date else '',
                r.overtime_type,
                round(r.approved_hours or 0.0, 2),
                round(r.bonus_hours or 0.0, 2),
            ])
        data = buf.getvalue().encode('utf-8')
        return {
            'csv_b64': base64.b64encode(data).decode('ascii'),
            'filename': 'bonus_hours_%s.csv' % date.today().isoformat(),
            'count': len(recs),
            'truncated': truncated,
            'cap': _CSV_CAP,
        }

    # ------------------------------------------------------------- misc
    def _msg(self, e):
        return getattr(e, 'name', None) or (
            e.args[0] if getattr(e, 'args', None) else str(e))
