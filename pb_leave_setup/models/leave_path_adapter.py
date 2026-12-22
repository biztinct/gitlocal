# -*- coding: utf-8 -*-
"""LEAVESETUP P1 — the leave adapter learns about approval paths.

For a company whose leave follows its paths (`res.company.pb_lp_adopted`) a
request is sent in under the kind key of its EFFECTIVE path (the exception for
the person's part of the business, else the kind's main path) and carries the
five facts that path's route is conditioned on. Every other company is
untouched: same kind key, same facts, the legacy "Time off" route.

The facts that choose a route are read for the engine (AM40): paths, steps,
managers and departments are read under sudo; every seat, decision and later
read still runs as the real person.
"""

from odoo import _, api, fields, models

from .leave_path import KIND_PREFIX, RELATIVE_KINDS


class HrLeaveApprovalPaths(models.Model):
    _inherit = 'hr.leave'

    # ------------------------------------------------------------ the path
    def _lp_company(self):
        self.ensure_one()
        return self.company_id or self.employee_id.sudo().company_id \
            or self.env.company

    def _lp_effective_path(self, company=None):
        """LEAVEPICK: the exception for the unit the PERSON is in (any
        grouping, read from their employee record as the request starts),
        else the kind's main path."""
        self.ensure_one()
        company = company or self._lp_company()
        return self.env['pb.leave.path.use'].effective_path(
            self.holiday_status_id.sudo(), company,
            employee=self.employee_id.sudo(),
            on_date=self.request_date_from or fields.Date.context_today(self))

    def _approval_policy_context(self, ctx, safeguards):
        ctx = dict(ctx, maker_uids=self.create_uid.ids)
        if (ctx.get('kind_key') or '').startswith(KIND_PREFIX):
            path = self._lp_effective_path()
            if path:
                ctx['facts'].update(self._lp_facts(path, rules=safeguards['approval_rules']))
        return ctx

    def _approval_policy_slot(self, slot, ctx):
        return self._approval_slot_uids(slot, rules=ctx['approval_rules'])

    def _lp_conflict_uids(self, rules=None):
        """The people who may not decide this leave: who entered it and the
        person it is for (`maker_uids` ∪ `subject_uids`)."""
        self.ensure_one()
        # Leave set-up previews a new, unsaved employee request. Use the
        # path's published version, just as we do for an actual submission.
        if rules is None and not self.id:
            version = self._lp_effective_path().sudo().workflow_id.published_version_id
            rules = (version.definition or {}).get('safeguards', {}).get('approval_rules')
        uids = set()
        if not rules or not rules['personal']:
            uids.add(self.employee_id.sudo().user_id.id)
        if not rules or (not rules['prepared'] and self.create_uid.id not in rules['exceptions']):
            uids.add(self.create_uid.id)
        uids.discard(False)
        return uids

    def _lp_relative_user(self, kind):
        """The user behind a relative step, as the route itself will find
        them (`manager` and `manager2` through the same methods the engine
        calls)."""
        self.ensure_one()
        Users = self.env['res.users'].sudo()
        if kind == 'manager':
            return Users.browse(self._approval_manager_uids()[:1])
        if kind == 'manager2':
            return Users.browse(self._approval_skip_manager_uids()[:1])
        if kind == 'head':
            return self.employee_id.sudo().department_id.manager_id.user_id
        return Users

    def _lp_step_status(self, path, company=None, rules=None):
        """Per relative step of the path: `{step id: 'ok'|'missing'|
        'duplicate'}`.

        missing — nobody, an inactive login, somebody who may not hold a seat
        in the company, or one of the people this leave is by or for.
        duplicate — the same person as an earlier step of this path (they
        are asked once, and a duplicate is not "missing": it adds no HR check).
        """
        self.ensure_one()
        company = company or self._lp_company()
        blocked = self._lp_conflict_uids(rules)
        seen, out = set(), {}
        for step in path.sudo().step_ids.sorted(lambda s: (s.sequence, s.id)):
            if step.kind in RELATIVE_KINDS:
                user = self._lp_relative_user(step.kind)
                if (not user or not user.active or user.id in blocked
                        or not user._can_hold_approval_seat(company)):
                    out[step.id] = 'missing'
                elif user.id in seen and not step.tell_only:
                    out[step.id] = 'duplicate'
                else:
                    out[step.id] = 'ok'
                    # somebody only told has not decided anything: a later
                    # step may still ask them
                    if not step.tell_only:
                        seen.add(user.id)
            elif step.kind in ('person', 'people') and not step.tell_only:
                seen.update(self._approval_slot_uids(
                    '%s:%d' % (step.kind, step.id)))
        return out

    def _lp_facts(self, path, company=None, rules=None, *, long_days=None):
        """The five facts a path's route is conditioned on (DESIGN §3)."""
        self.ensure_one()
        company = company or self._lp_company()
        path = path.sudo()
        steps = path.step_ids
        status = self._lp_step_status(path, company, rules)
        by_kind = {step.kind: status.get(step.id) for step in steps
                   if step.kind in RELATIVE_KINDS}
        # a step that only tells has nobody to stand in for: HR is added for
        # a missing APPROVER only
        missing = any(status.get(step.id) == 'missing' for step in steps
                      if not step.tell_only)
        if long_days is None:
            long_days = company.pb_lp_long_days if company.pb_lp_long_on else False
        extra_hr = not path._lp_asks('hr_lead') and bool(
            missing
            or (long_days and self._leave_days() > long_days)
            or (company.pb_lp_unpaid_on and self._leave_unpaid()))
        extra_payroll = not path._lp_asks('payroll_mgr') and bool(
            company.pb_lp_payrun_on and self._leave_over_cutoff())

        def fact(value):
            return {'value': bool(value), 'unit': ''}

        return {
            'lp_has_manager': fact(by_kind.get('manager') == 'ok'),
            'lp_has_manager2': fact(by_kind.get('manager2') == 'ok'),
            'lp_has_head': fact(by_kind.get('head') == 'ok'),
            'lp_extra_hr': fact(extra_hr),
            'lp_extra_payroll': fact(extra_payroll),
        }

    # ------------------------------------------------------- the adapter
    def _approval_context(self, *args, **kwargs):
        ctx = super()._approval_context(*args, **kwargs)
        company = self.env['res.company'].sudo().browse(
            int(ctx.get('company_id') or self._lp_company().id))
        if not company.pb_lp_adopted:
            # not adopted: exactly what the legacy route has always been sent
            return ctx
        path = self._lp_effective_path(company)
        if not path or path.ready_key == 'none':
            return ctx
        ctx['kind_key'] = '%s%d' % (KIND_PREFIX, path.id)
        ctx['facts'] = dict(ctx.get('facts') or {},
                            **self._lp_facts(path, company))
        return ctx

    @api.model
    def _approval_capabilities(self, *args, **kwargs):
        caps = dict(super()._approval_capabilities(*args, **kwargs))
        caps['facts'] = dict(caps.get('facts') or {}, **{
            'lp_has_manager': {
                'type': 'bool',
                'label': _('The person has a manager who can approve')},
            'lp_has_manager2': {
                'type': 'bool',
                'label': _('The person has a manager above their manager '
                           'who can approve')},
            'lp_has_head': {
                'type': 'bool',
                'label': _('The person has a department head who can '
                           'approve')},
            'lp_extra_hr': {
                'type': 'bool', 'label': _('An extra HR check applies')},
            'lp_extra_payroll': {
                'type': 'bool', 'label': _('An extra payroll check applies')},
        })
        caps['slots'] = dict(caps.get('slots') or {}, **{
            'head': _('Department head'),
            'person': _('A named person'),
            'people': _('Several named people'),
        })
        return caps

    # ------------------------------------------------------------- slots
    def _lp_person_step(self, slot, kind='person'):
        if not (slot or '').startswith(kind + ':'):
            return self.env['pb.leave.path.step']
        try:
            step_id = int(slot.split(':', 1)[1])
        except ValueError:
            return self.env['pb.leave.path.step']
        return self.env['pb.leave.path.step'].sudo().browse(step_id).exists() \
            .filtered(lambda s: s.kind == kind)

    def _lp_away_today(self, user):
        """Is this person on approved leave right now?"""
        now = fields.Datetime.now()
        return bool(self.env['hr.leave'].sudo().search_count([
            ('employee_id.user_id', '=', user.id), ('state', '=', 'validate'),
            ('date_from', '<=', now), ('date_to', '>=', now)], limit=1))

    def _approval_slot_uids(self, slot, *args, **kwargs):
        self.ensure_one()
        if slot == 'head':
            user = self._lp_relative_user('head')
            return user.ids
        group = self._lp_person_step(slot, 'people')
        if group:
            # LEAVEPICK — any one of several named people: everyone who can
            # approve, without the person asking (so the others decide)
            company = self._lp_company()
            blocked = self._lp_conflict_uids(kwargs.get('rules'))
            return group.user_ids.sudo().filtered(
                lambda u: u.active and u.id not in blocked
                and u._can_hold_approval_seat(company)).sorted('id').ids
        step = self._lp_person_step(slot)
        if not step:
            kwargs.pop('rules', None)
            return super()._approval_slot_uids(slot, *args, **kwargs)
        company = self._lp_company()
        blocked = self._lp_conflict_uids(kwargs.get('rules'))

        def usable(user):
            return bool(user and user.active and user.id not in blocked
                        and user._can_hold_approval_seat(company))

        person, standin = step.user_id.sudo(), step.standin_user_id.sudo()
        if usable(person) and not self._lp_away_today(person):
            return person.ids
        if usable(standin):
            return standin.ids
        if usable(person):
            # away today, and nobody else can: the person is still asked
            return person.ids
        return []

    def _approval_slot_missing_reason(self, slot, *args, **kwargs):
        self.ensure_one()
        if slot == 'head':
            department = self.employee_id.sudo().department_id
            if not department:
                return _("%(person)s has no department, so no department "
                         "head can be asked.",
                         person=self.employee_id.sudo().name or '')
            return _("Nobody who can approve is recorded as the head of "
                     "%(department)s.", department=department.name or '')
        if (slot or '').startswith('people:'):
            group = self._lp_person_step(slot, 'people')
            if not group:
                return _("This step was removed from the approval path.")
            return _("None of %(people)s can approve this right now.",
                     people=', '.join(group.user_ids.sudo().mapped('name')))
        if (slot or '').startswith('person:'):
            step = self._lp_person_step(slot)
            if not step:
                return _("This step was removed from the approval path.")
            return _("Neither %(person)s nor their stand-in %(standin)s can "
                     "approve this right now.",
                     person=step.user_id.sudo().name or '',
                     standin=step.standin_user_id.sudo().name or '')
        return super()._approval_slot_missing_reason(slot, *args, **kwargs)
