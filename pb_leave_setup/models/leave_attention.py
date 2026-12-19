# -*- coding: utf-8 -*-
"""LEAVEUNIFY — leave requests that need HR, and how people ask, on Leave set-up.

* **Requests that need attention.** A leave request whose approval finished
  but whose time off was never recorded (`biz.approval.request` approved with
  a `block_reason`), and a leave request waiting with nobody asked (no
  approval request at all). Each row says in plain words what happened and
  offers the one button that fixes it:

  - *Record it* — people on the route approved it: the recording is run again
    in the name of the route's last approver (`_run_apply`). When the leave
    policy asks for the manager's email and the signed form, the on-screen
    approvals are written on the request as that proof, in the name of the
    HR person who pressed the button. Every other policy check still runs.
  - *Send it again* — nobody was asked (a broken "only when" rule): the old
    attempt is closed in its history and the request goes to today's route
    (`restart`). Nothing anybody decided is thrown away.
  - *Send it for approval* — waiting with no approval request: sent in on
    today's route.

* **How people ask, per leave policy**, changed in place
  (`set_policy_asking`). A live policy is never rewritten: a new version
  starts on a date (the policy's own `copy` and `action_publish`, as the
  policy studio does), so leave that started before keeps its rules.

Every public method passes the page's own gates first, then works under sudo
(the pattern of the rest of `pb.leave.setup`).
"""
import logging
from datetime import timedelta

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError

_logger = logging.getLogger(__name__)

#: What a row can offer. Anything else from the client is refused.
FIXES = ('record', 'resend', 'send')
#: The most rows one read returns; a company has a handful at most.
MAX_ROWS = 100
FIX_GROUPS = ('hr_holidays.group_hr_holidays_manager',
              'biz_approval_workflow.group_approval_admin')


class PbLeaveSetUpAttention(models.AbstractModel):
    _inherit = 'pb.leave.setup'

    # ============================================================ gates
    @api.model
    def _la_can_fix(self):
        """Fixing a request is a Time off administrator's job (or whoever
        looks after approvals), on top of the page's write right."""
        user = self.env.user
        return bool(self._can_write() and (
            self.env.su or user._is_admin()
            or any(user.has_group(g) for g in FIX_GROUPS)))

    @api.model
    def _la_require_fix(self):
        self._require_write()
        if not self._la_can_fix():
            raise AccessError(_(
                "Only a Time off administrator can fix leave requests."))

    # ============================================================ reading
    @api.model
    def _la_leave_words(self, leave):
        leave = leave.sudo()
        start = leave.request_date_from
        end = leave.request_date_to or start
        return {
            'leave_id': leave.id,
            'person': leave.employee_id.name or '',
            'kind': leave.holiday_status_id.name or '',
            'start': fields.Date.to_string(start) if start else '',
            'end': fields.Date.to_string(end) if end else '',
            'days': leave.number_of_days or 0,
            'past': bool(start and start < fields.Date.context_today(self)),
        }

    @api.model
    def _la_approvals(self, request):
        """The approvals people gave, oldest first."""
        return request.sudo().decision_ids.filtered(
            lambda d: d.action == 'approve').sorted('stamp')

    @api.model
    def _la_names(self, decisions):
        names = []
        for decision in decisions:
            name = decision.user_id.name or ''
            if name and name not in names:
                names.append(name)
        return names

    @api.model
    def _la_plain_reason(self, reason):
        """The stored reason, without the sentences wrapped around it."""
        text = reason or ''
        lead = "This time off is approved, but it could not be recorded: "
        if text.startswith(lead):
            text = text[len(lead):]
        tail = (" Fix that and try again, or ask somebody who looks after "
                "time off.")
        if text.endswith(tail):
            text = text[:-len(tail)]
        if 'is not allowed to record it (' in text:
            text = text.split('is not allowed to record it (', 1)[1]
            text = text.split('). Ask somebody', 1)[0]
        return text.strip()

    @api.model
    def _la_needs_proof(self, leave):
        """Does this leave's policy still ask for the manager's email and
        the signed form (or advance notice) that is not on the request?"""
        leave = leave.sudo()
        rule = leave.pb_policy_rule_id if 'pb_policy_rule_id' in leave._fields \
            else False
        if not rule or leave.pb_policy_evidence_ref or leave._pb_online_earlier():
            return False
        edition = rule.edition_id
        if edition.workflow_mode == 'email_form':
            return True
        return bool(rule.category == 'annual' and edition.notice_from_days
                    and leave.number_of_days >= edition.notice_from_days)

    @api.model
    def _la_rows(self, company):
        Request = self.env['biz.approval.request'].sudo()
        Leave = self.env['hr.leave'].sudo()
        engine = self.env['biz.approval.engine'].sudo()
        rows = []
        stuck = Request.search([
            ('res_model', '=', 'hr.leave'), ('company_id', '=', company.id),
            ('state', '=', 'approved'), ('block_reason', '!=', False)],
            order='id', limit=MAX_ROWS)
        for request in stuck:
            leave = Leave.browse(request.res_id).exists()
            if not leave or leave.state not in ('confirm', 'validate1'):
                continue
            latest = Request.search([('res_model', '=', 'hr.leave'),
                                     ('res_id', '=', leave.id)],
                                    order='attempt desc, id desc', limit=1)
            if latest != request:
                continue        # an older attempt, already replaced
            approvals = self._la_approvals(request)
            names = self._la_names(approvals)
            row = dict(self._la_leave_words(leave), request_id=request.id,
                       approved_by=names)
            if engine._nobody_asked(request) or not approvals:
                row.update(
                    key='resend:%d' % request.id, fix='resend',
                    problem=_("Nobody was asked to approve it."),
                    why=_("The approval steps were set up wrongly, so it was "
                          "marked approved with nobody asked. It is not "
                          "recorded as time off."),
                    action=_("Send it again"),
                    after=_("It goes to the right people now. Nothing is "
                            "recorded until they approve."))
            else:
                proof = self._la_needs_proof(leave)
                row.update(
                    key='record:%d' % request.id, fix='record',
                    problem=_("Approved, but not recorded as time off."),
                    why=self._la_plain_reason(request.block_reason),
                    action=_("Record it"),
                    after=(_("Approved on screen by %s. That is kept as the "
                             "proof the policy asks for, then the time off "
                             "is recorded.", ', '.join(names)) if proof
                           else _("It is recorded as approved by %s.",
                                  ', '.join(names))))
            rows.append(row)
        # waiting with no approval request: on nobody's list to approve
        waiting = Leave.search([
            ('employee_id.company_id', '=', company.id),
            ('state', 'in', ('confirm', 'validate1')),
            ('holiday_status_id.leave_validation_type', '!=', 'no_validation'),
        ], order='request_date_from, id', limit=MAX_ROWS)
        if waiting and waiting[0]._leave_engine_managed():
            for leave in waiting:
                if Request.search_count([('res_model', '=', 'hr.leave'),
                                         ('res_id', '=', leave.id)]):
                    continue
                rows.append(dict(
                    self._la_leave_words(leave), request_id=False,
                    approved_by=[], key='send:%d' % leave.id, fix='send',
                    problem=_("Waiting, but nobody has been asked."),
                    why=_("It was sent in before approvals were set up, so "
                          "it is on nobody's list to approve."),
                    action=_("Send it for approval"),
                    after=_("It goes to the right people now. Nothing is "
                            "recorded until they approve.")))
        return rows

    @api.model
    def _ls_rules_summary(self, company):
        """For the page's rail and checks: how many requests need HR and how
        many leave policies in force today still ask on paper."""
        # ONE query (the page loads on every visit): the stuck requests (the
        # latest attempt, approved, not recorded), the requests waiting with
        # no approval at all (only when leave runs on approvals), and the
        # policies in force today that still ask on paper. The step itself
        # reads the rows in full (`get_attention`), the same three rules.
        self.env.flush_all()
        today = max(fields.Date.context_today(self), fields.Date.today())
        self.env.cr.execute("""
            SELECT
              (SELECT count(*) FROM biz_approval_request r
                 JOIN hr_leave l ON l.id = r.res_id
                WHERE r.res_model = 'hr.leave' AND r.company_id = %(c)s
                  AND r.state = 'approved' AND r.block_reason IS NOT NULL
                  AND l.state IN ('confirm', 'validate1')
                  AND NOT EXISTS (SELECT 1 FROM biz_approval_request n
                                   WHERE n.res_model = 'hr.leave'
                                     AND n.res_id = r.res_id AND n.id > r.id)),
              (SELECT count(*) FROM hr_leave l
                 JOIN hr_employee e ON e.id = l.employee_id
                 JOIN hr_leave_type t ON t.id = l.holiday_status_id
                WHERE e.company_id = %(c)s AND l.state IN ('confirm', 'validate1')
                  AND coalesce(t.leave_validation_type, '') != 'no_validation'
                  AND NOT EXISTS (SELECT 1 FROM biz_approval_request r
                                   WHERE r.res_model = 'hr.leave'
                                     AND r.res_id = l.id)
                  AND EXISTS (SELECT 1 FROM biz_approval_binding b
                                JOIN biz_approval_process p ON p.id = b.process_id
                                JOIN biz_approval_workflow w ON w.id = b.workflow_id
                               WHERE b.company_id = %(c)s AND b.active
                                 AND p.key = 'leave' AND w.managed_by IS NULL)),
              (SELECT count(*) FROM pb_leave_policy_edition p
                WHERE p.company_id = %(c)s AND p.state = 'published'
                  AND p.effective_from <= %(d)s
                  AND (p.effective_to IS NULL OR p.effective_to >= %(d)s)),
              (SELECT count(*) FROM pb_leave_policy_edition p
                WHERE p.company_id = %(c)s AND p.state = 'published'
                  AND p.effective_from <= %(d)s
                  AND (p.effective_to IS NULL OR p.effective_to >= %(d)s)
                  AND p.workflow_mode != 'portal')
        """, {'c': company.id, 'd': today})
        stuck, waiting, live, paper = self.env.cr.fetchone()
        return {'stuck': stuck + waiting, 'policies': live, 'paper': paper}

    @api.model
    def get_attention(self):
        """The rows of "Requests needing attention" and what may be done."""
        self._require_read()
        rows = self._la_rows(self._ls_company())
        return {'rows': rows, 'can_fix': self._la_can_fix(),
                'count': len(rows)}


    # ============================================================ fixing
    @api.model
    def _la_write_proof(self, leave, request):
        """Write the on-screen approvals on the leave as the proof the policy
        asks for (only when it still asks). Plain words, no codes."""
        if not self._la_needs_proof(leave):
            return False
        stamps = ', '.join('%s (%s)' % (d.user_id.name or '',
                                        fields.Date.to_string(d.stamp.date()))
                           for d in self._la_approvals(request))
        proof = _("Approved on screen in Payobook by %(who)s. Recorded by "
                  "%(hr)s on %(day)s.", who=stamps, hr=self.env.user.name,
                  day=fields.Date.to_string(fields.Date.context_today(self)))
        # a direct write of the one text field: the request's dates, kind and
        # person are unchanged, so the approval still covers it
        self.env.cr.execute(
            'UPDATE hr_leave SET pb_policy_evidence_ref = %s WHERE id = %s',
            [proof[:250], leave.id])
        leave.invalidate_recordset(['pb_policy_evidence_ref'])
        leave.message_post(body=proof, subtype_xmlid='mail.mt_note')
        return True

    @api.model
    def fix_request(self, key):
        """Do the one fix a row offers. `key` is the row's own key."""
        self._la_require_fix()
        company = self._ls_company()
        fix, _sep, ref = str(key or '').partition(':')
        if fix not in FIXES or not ref.isdigit():
            raise UserError(_("That request could not be found. Read the "
                              "list again."))
        ref = int(ref)
        row = next((r for r in self._la_rows(company) if r['key'] == key),
                   None)
        if not row:
            raise UserError(_("This request was already fixed or it changed. "
                              "Read the list again."))
        engine = self.env['biz.approval.engine'].sudo()
        Request = self.env['biz.approval.request'].sudo()
        Leave = self.env['hr.leave'].sudo()
        try:
            with self.env.cr.savepoint():
                if fix == 'record':
                    request = Request.browse(ref)
                    leave = Leave.browse(request.res_id)
                    self._la_write_proof(leave, request)
                    # recorded as the route's last approver: the people who
                    # decided stay the people who decided
                    last = self._la_approvals(request)[-1:]
                    engine.with_user(last.user_id).sudo()._run_apply(
                        request, Leave.with_user(last.user_id).sudo().browse(
                            leave.id))
                    request.invalidate_recordset()
                    if request.state != 'applied':
                        raise UserError(self._la_plain_reason(
                            request.block_reason) or _(
                            "It still could not be recorded."))
                elif fix == 'resend':
                    engine.restart(ref, _(
                        "Approved with nobody asked, so %s sent it again.",
                        self.env.user.name))
                else:
                    leave = Leave.browse(ref)
                    sender = leave.create_uid or self.env.user
                    engine.with_user(sender).sudo().submit(
                        leave.with_user(sender).sudo())
        except (ValidationError, AccessError) as exc:
            raise UserError((exc.args and exc.args[0]) or _(
                "That could not be done just now."))
        return self.get_attention()

    # ===================================================== how people ask
    @api.model
    def _la_can_change_policy(self):
        Studio = self.env.get('pb.leave.policy.studio')
        return bool(Studio is not None and Studio._can_manage()
                    and self._can_write())

    @api.model
    def _la_policies(self, company):
        """The leave policies of this company in force today or later, by
        country: how people ask and how many people each covers."""
        Edition = self.env.get('pb.leave.policy.edition')
        if Edition is None:
            return []
        today = fields.Date.context_today(self)
        editions = Edition.sudo().search([
            ('company_id', '=', company.id), ('state', '=', 'published'),
            '|', ('effective_to', '=', False), ('effective_to', '>=', today)])
        editions = editions.sorted(
            lambda p: (p.country_id.name or '', p.effective_from))
        people = {}
        for policy, count in self.env['hr.employee'].sudo()._read_group(
                [('company_id', '=', company.id),
                 ('pb_leave_policy_id', '!=', False)],
                ['pb_leave_policy_id'], ['__count']):
            key = (policy.code, policy.country_id.id)
            people[key] = people.get(key, 0) + count
        drafts = Edition.sudo().search([('company_id', '=', company.id),
                                        ('state', '=', 'draft')])
        rows = []
        for edition in editions:
            rows.append({
                'id': edition.id,
                'name': edition.name or '',
                'country': edition.country_id.name or '',
                'code': edition.country_id.code or '',
                'from': fields.Date.to_string(edition.effective_from),
                'to': fields.Date.to_string(edition.effective_to)
                if edition.effective_to else '',
                'live': edition.effective_from <= today,
                'online': edition.workflow_mode == 'portal',
                'agreed_by': edition.workflow_authority_ref or '',
                'people': people.get((edition.code, edition.country_id.id), 0),
                'draft': bool(drafts.filtered(
                    lambda d, e=edition: d.code == e.code
                    and d.country_id == e.country_id)),
            })
        return rows

    @api.model
    def _request_kinds(self, company, policies):
        """Use the set-up list's scope and the employee form's country precedence."""
        kinds = self._Kind().with_context(active_test=True).search(
            self._ls_kind_domain(company), order='name, id')
        timeoff = self.env['pb.timeoff'].sudo()
        rows = [{
            'id': kind.id,
            'name': kind.name,
            'country': timeoff._type_country(kind),
            'shared': not kind.company_id,
            'hr_only': bool(kind.pb_ls_hr_only),
            'document': bool(kind.support_document),
            'backdate_ok': bool(kind.pb_backdate_ok),
            'backdate_alert': bool(kind.pb_backdate_alert),
        } for kind in kinds]
        codes = {r['country'] for r in rows} | {p['code'] for p in policies}
        codes.add(company.country_id.code)
        employees = self.env['hr.employee'].sudo()
        if 'payroll_country' in employees._fields:
            codes.update((code or '').upper() for (code,) in employees._read_group(
                [('company_id', '=', company.id), ('payroll_country', '!=', False)],
                ['payroll_country']))
        countries = self.env['res.country'].sudo().search(
            [('code', 'in', list(filter(None, codes)))], order='name')
        return {'kinds': rows, 'default': company.country_id.code or '',
                'countries': [{'code': c.code, 'name': c.name} for c in countries]}

    @api.model
    def set_request_option(self, company_id, kind_id, country, option, value, previous):
        """Only one flag on the original kind. Never write an approval path or policy."""
        self._require_write()
        company = self._ls_company()
        if company.id != company_id or not kind_id or type(value) is not bool or type(previous) is not bool:
            raise UserError(_('Refresh Leave set-up and try again.'))
        names = {'document': 'support_document', 'hr_only': 'pb_ls_hr_only',
                 'backdate_ok': 'pb_backdate_ok', 'backdate_alert': 'pb_backdate_alert'}
        if option not in names:
            raise UserError(_('Choose a request setting from the list.'))
        kind = self._ls_kind(kind_id, company)
        if (not kind.active or not self._is_home(kind)
                or self.env['pb.timeoff'].sudo()._type_country(kind) not in ('', country)
                or bool(kind[names[option]]) != previous
                or (option == 'backdate_alert' and not kind.pb_backdate_ok)):
            raise UserError(_('This kind of leave has changed. Refresh the list and try again.'))
        self.save_kind(kind.id, {option: value})
        return self.get_asking()

    @api.model
    def get_asking(self):
        """Step "How people ask": one row per leave policy version in force
        today or later."""
        self._require_read()
        company = self._ls_company()
        policies = self._la_policies(company)
        return {'policies': policies,
                'requests': self._request_kinds(company, policies),
                'earlier': self.env['hr.leave']._pb_online_cutoff(company),
                'can_change': self._la_can_change_policy(),
                'today': fields.Date.to_string(
                    fields.Date.context_today(self))}

    @api.model
    def set_online_before(self, company_id, cutoff, previous):
        self._require_write()
        company = self._ls_company()
        if company.id != company_id or not self._la_can_change_policy():
            raise AccessError(_('Only an HR manager or a leave administrator can change leave policies.'))
        company.lock_for_update()
        old = self.env['hr.leave']._pb_online_cutoff(company)
        if (old or False) != (fields.Date.to_date(previous) or False):
            raise UserError(_('This request was already fixed or it changed. Read the list again.'))
        if cutoff and not any(p['online'] and p['from'] == cutoff for p in self._la_policies(company)):
            raise UserError(_('That leave policy could not be found. Read the page again.'))
        self.env['ir.config_parameter'].sudo().set_param(
            'pb_timeoff.online_before.%s' % company.id, cutoff or False)
        self.env['biz.approval.event']._log('setting_changed',
            _('Online approval for earlier leave: %s', cutoff or _('Off')),
            company=company, res_model='res.company', res_id=company.id,
            payload={'before': str(old or ''), 'after': cutoff or ''})
        return self.get_asking()

    @api.model
    def set_policy_asking(self, edition_id, online, start, agreed_by=''):
        """People ask online, or with the manager's email and a signed form,
        for one leave policy from a day after today. A published policy is
        never rewritten: a new version starts on `start`, the version in
        force before it ends the day before, and a version already planned
        for later keeps its own start. Requests still waiting whose first
        day is on or after `start` follow the new version (the rule the
        policy screens state: the first day of leave decides the rules)."""
        if not self._la_can_change_policy():
            raise AccessError(_("Only an HR manager or a leave administrator "
                                "can change leave policies."))
        company = self._ls_company()
        Edition = self.env['pb.leave.policy.edition'].sudo()
        policy = Edition.browse(int(edition_id or 0)).exists()
        if not policy or policy.company_id != company \
                or policy.state != 'published':
            raise UserError(_("That leave policy could not be found. Read the "
                              "page again."))
        mode = 'portal' if online else 'email_form'
        who = (agreed_by or '').strip()
        if mode == 'portal' and not who:
            raise UserError(_("Say who agreed that people ask online."))
        try:
            start = fields.Date.to_date(start)
        except (TypeError, ValueError):
            start = False
        # the policy's own rule reads the server's day; never end before it
        today = max(fields.Date.context_today(self), fields.Date.today())
        if not start or start <= today:
            raise UserError(_("Choose tomorrow or a later day. Today's rules "
                              "can end today at the earliest."))
        self.env.cr.execute(
            'SELECT pg_advisory_xact_lock(hashtext(%s))',
            ['pb.leave.edition:%s:%s:%s' % (
                policy.company_id.id, policy.country_id.id, policy.code)])
        family = Edition.search([
            ('code', '=', policy.code), ('company_id', '=', company.id),
            ('country_id', '=', policy.country_id.id)])
        if family.filtered(lambda p: p.state == 'draft'):
            raise UserError(_(
                "A change to this policy is already being prepared. Open the "
                "policy to finish or delete it first."))
        published = family.filtered(lambda p: p.state == 'published')
        live = published.filtered(
            lambda p: p.effective_from <= start
            and (not p.effective_to or p.effective_to >= start))[:1]
        if not live:
            raise UserError(_("No version of this policy is in force on that "
                              "day."))
        if live.workflow_mode == mode:
            return self.get_asking()
        if live.effective_from == start:
            raise UserError(_("A version of this policy already starts on "
                              "that day. Choose another day."))
        later = published.filtered(lambda p: p.effective_from > start).sorted(
            'effective_from')[:1]
        end = live.effective_to
        if later:
            end = later.effective_from - timedelta(days=1)
        try:
            with self.env.cr.savepoint():
                fresh = live.with_context(lang='en_US').copy({
                    'name': live.name, 'effective_from': start,
                    'effective_to': end or False, 'workflow_mode': mode,
                    'workflow_authority_ref': who or live.workflow_authority_ref,
                })
                live.with_context(lang='en_US').write(
                    {'effective_to': start - timedelta(days=1)})
                # publishing also moves waiting requests from `start` on to
                # the new version (`_pb_relink_waiting`)
                fresh.with_context(lang='en_US').action_publish()
        except (ValidationError, AccessError) as exc:
            raise UserError((exc.args and exc.args[0]) or _(
                "That could not be saved."))
        return self.get_asking()
