# Part of Payobook. See LICENSE file for full copyright and licensing details.
"""`pb.remote.work` — one remote-work request, and its approval.

FROZEN WHEN SENT. The working days (split per calendar year), the time
difference, the time zone and the limits in force are stored at the send, so
a later change of rules or calendar does not rewrite a request somebody
already decided.

THE ROUTE (`remote_work`, laid for every company). Four steps, every one
chosen by a FACT the request supplies (a missing fact is False, so every fact
is always supplied):

  1. their manager          — only when `needs_manager`
  2. the country head       — only when not `ceo_route` (adapter slot)
  3. the CEO                — only when `ceo_route` (adapter slot: the CEO's
                              login, else the stand-in)
  4. HR                     — told, never asked (notify, adapter slot)

The engine never folds a repeated approver into one (engine.py `_repeated_issue`),
so "the manager IS the country head" is a fact here (`manager_is_head`) that
leaves step 1 out.

ABROAD NEEDS A SPECIFIC YES. The LAST approver of a request abroad must tick
"I approve working from abroad" and, when equipment is listed, "I approve
taking this equipment". The engine's `decide` asks the record first
(`_approval_decision_check`, the hook this phase added to
biz_approval_workflow); every door — the manager pages, the HR inbox, the dock,
"Approve selected" — goes through `decide`, so none can skip it. "Approve
selected" is off for this kind anyway (the catalogue row is not `bulk_ok`, and
`_approval_batch_safe` says no). `_approval_apply` checks the ticks once more,
so even a route changed to "No approval needed" cannot approve abroad unticked.

EVERY RULE AGAIN AT EVERY STEP. `_approval_decision_check` re-runs the whole
rule check (`pb.remote.rules.evaluate`) before an approval is recorded.
"""

import contextvars
import logging
from contextlib import contextmanager
from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools.misc import format_datetime

from odoo.addons.biz_approval_workflow.models.chain_shim import manager_step, route

_logger = logging.getLogger(__name__)

PROCESS_KEY = 'remote_work'

STATES = [
    ('draft', 'Sent back'),
    ('submitted', 'Waiting for approval'),
    ('approved', 'Approved'),
    ('refused', 'Refused'),
    ('cancelled', 'Cancelled'),
]
PLACE_KINDS = [
    ('country', 'In the country, outside the home city'),
    ('abroad', 'Outside the country'),
]


def default_definition(env):
    """The default route as a definition document (see the module doc)."""
    _ = env._
    steps = [
        manager_step(_('Their manager'), key='mgr',
                     condition={'fact': 'needs_manager', 'op': 'eq', 'value': True}),
        {'key': 'head', 'kind': 'approve', 'title': _('Country head'),
         'who': {'mode': 'adapter', 'slot': 'country_head', 'label': _('Country head')},
         'min_amount': 0,
         'condition': {'fact': 'ceo_route', 'op': 'eq', 'value': False}},
        {'key': 'ceo', 'kind': 'approve', 'title': _('CEO'),
         'who': {'mode': 'adapter', 'slot': 'ceo', 'label': _('CEO')},
         'min_amount': 0,
         'condition': {'fact': 'ceo_route', 'op': 'eq', 'value': True}},
        {'key': 'hr', 'kind': 'notify', 'title': _('HR is told'),
         'who': {'mode': 'adapter', 'slot': 'hr', 'label': _('HR')},
         'min_amount': 0, 'condition': None},
    ]
    return route(*steps)


# ----------------------------------------------------------- the write guard
#: PORTAL3 P4 review — a request changes only through this feature's own code.
#: No access line gives write, create or unlink on a request or its equipment
#: (HR acts through `pb.remote.hr`); this guard keeps it so if a wider access
#: line is ever added, and holds under `sudo()` too. The marker is a Python
#: context variable set by `feature_writes()`: it lives in this process only,
#: so nothing a caller sends (arguments, context keys) can switch it on.
_FEATURE_WRITES = contextvars.ContextVar('pb_remote_work_feature_writes', default=False)


@contextmanager
def feature_writes():
    """Open the guard for the feature's own code, for the block only."""
    token = _FEATURE_WRITES.set(True)
    try:
        yield
    finally:
        _FEATURE_WRITES.reset(token)


def _guard(env, fnames=None):
    """Refuse unless the feature's own code is running. ``fnames`` (a write)
    may touch the discussion fields freely (followers, messages)."""
    if _FEATURE_WRITES.get():
        return
    if fnames is not None:
        free = env['mail.thread']._fields
        if all(name in free for name in fnames):
            return
    raise AccessError(env._(
        "A remote work request changes only through the remote work pages: "
        "the person's own page, the approval, or HR's Remote work screen."))


class PbRemoteWorkItem(models.Model):
    _name = 'pb.remote.work.item'
    _description = 'Remote work: company equipment taken abroad'
    _order = 'request_id, id'

    request_id = fields.Many2one('pb.remote.work', required=True, ondelete='cascade', index=True)
    company_id = fields.Many2one(related='request_id.company_id', store=True)
    name = fields.Char(string='Item', required=True)
    #: The equipment hand-over (pb_assets) it was picked from; 0 for
    #: "Something else". An id, not a link: the equipment module is optional.
    assignment_ref = fields.Integer(string='Equipment hand-over')

    @api.model_create_multi
    def create(self, vals_list):
        _guard(self.env)
        return super().create(vals_list)

    def write(self, vals):
        _guard(self.env)
        return super().write(vals)

    def unlink(self):
        _guard(self.env)
        return super().unlink()


class PbRemoteWork(models.Model):
    _name = 'pb.remote.work'
    _inherit = ['biz.approval.adapter.mixin', 'mail.thread']
    _description = 'Remote work request'
    _order = 'date_from desc, id desc'

    _approval_process_key = PROCESS_KEY

    employee_id = fields.Many2one('hr.employee', string='Person', required=True,
                                  index=True, readonly=True)
    company_id = fields.Many2one('res.company', string='Company', required=True,
                                 index=True, readonly=True)
    policy_id = fields.Many2one('pb.remote.policy', string='Rules', required=True,
                                readonly=True, ondelete='restrict')
    state = fields.Selection(STATES, string='Status', default='submitted',
                             required=True, index=True, tracking=True)
    cancel_kind = fields.Selection([('withdrawn', 'Withdrawn'), ('cancelled', 'Cancelled'),
                                    ('hr', 'Cancelled by HR')],
                                   string='How it ended')
    # PORTAL3 P4 — HR cancels an approved request. Before its first day the
    # whole request goes (`cancel_kind` 'hr'); once it has started it stays
    # approved for the days already worked and ends the day before HR's
    # cancel (`cut_short`): only the days from that day on go back.
    cut_short = fields.Boolean(string='Ended early by HR', readonly=True, copy=False)
    original_date_to = fields.Date(string='Last day before HR ended it', readonly=True, copy=False)
    hr_note = fields.Text(string='Reason from HR', readonly=True, copy=False)
    hr_by = fields.Many2one('res.users', string='Cancelled by', readonly=True, copy=False)
    hr_at = fields.Datetime(string='Cancelled on', readonly=True, copy=False)
    return_note = fields.Text(string='Note from the approver')

    date_from = fields.Date(string='First day', required=True)
    date_to = fields.Date(string='Last day', required=True)
    place_kind = fields.Selection(PLACE_KINDS, string='Where', required=True)
    country_id = fields.Many2one('res.country', string='Country', required=True)
    city = fields.Char(string='City', required=True)
    tz = fields.Char(string='Time zone')
    time_difference = fields.Float(string='Time difference (hours)')
    working_days = fields.Integer(string='Working days')
    day_split = fields.Json(string='Working days by year')
    purpose = fields.Text(string='Why')
    contact_phone = fields.Char(string='Phone while away')
    contact_address = fields.Text(string='Address while away')
    item_ids = fields.One2many('pb.remote.work.item', 'request_id', string='Equipment')
    cost_ack = fields.Boolean(string='Pays own costs')
    limits = fields.Json(string='Limits used')

    abroad_approved_by = fields.Many2one('res.users', string='Abroad approved by', readonly=True)
    abroad_approved_at = fields.Datetime(string='Abroad approved on', readonly=True)
    equipment_approved_by = fields.Many2one('res.users', string='Equipment approved by', readonly=True)
    equipment_approved_at = fields.Datetime(string='Equipment approved on', readonly=True)
    sent_at = fields.Datetime(string='Sent on', readonly=True)
    decided_at = fields.Datetime(string='Decided on', readonly=True)

    #: A seat is also a read (ledger AM60): an approver reads the request
    #: through this, and nothing else. REBUILT, never only added to
    #: (`_rw_sync_readers`): whoever holds an open seat now, plus whoever
    #: actually decided a step. Somebody a step was moved away from, before
    #: they decided, drops out.
    seat_user_ids = fields.Many2many(
        'res.users', 'pb_remote_work_seat_rel', 'request_id', 'user_id',
        string='Asked to decide', copy=False)
    #: The hand-overs that put a cover on an open seat. The read rule lets the
    #: cover in only while the hand-over runs (state and dates are checked at
    #: the read), so a hand-over that ends closes the door that same day.
    rw_cover_ids = fields.Many2many(
        'biz.approval.delegation', 'pb_remote_work_cover_rel', 'request_id',
        'delegation_id', string='Covering hand-overs', copy=False)

    @api.model_create_multi
    def create(self, vals_list):
        _guard(self.env)
        return super().create(vals_list)

    def write(self, vals):
        _guard(self.env, list(vals))
        return super().write(vals)

    def unlink(self):
        _guard(self.env)
        return super().unlink()

    @api.depends('employee_id', 'city', 'date_from')
    def _compute_display_name(self):
        for rec in self:
            rec.display_name = '%s · %s' % (rec.employee_id.name or '', rec.city or '')

    # ============================================================ helpers
    def _rw_vals(self):
        """The answers of this request in the shape `evaluate` reads."""
        self.ensure_one()
        return {
            'place_kind': self.place_kind, 'country_id': self.country_id.id,
            'city': self.city, 'tz': self.tz,
            'date_from': self.date_from, 'date_to': self.date_to,
            'purpose': self.purpose, 'contact_phone': self.contact_phone,
            'contact_address': self.contact_address,
            'asset_ids': [i.assignment_ref for i in self.item_ids if i.assignment_ref],
            'other_item': ' · '.join(i.name for i in self.item_ids if not i.assignment_ref),
            'cost_ack': self.cost_ack,
        }

    def _rw_recheck(self, today=None):
        """Every rule again at an approver's decision, except "the first day
        is in the past" (a request sent in time may wait past its first day)."""
        self.ensure_one()
        rec = self.sudo()
        # the rules as they are NOW: switched off ("Stop using these rules"),
        # archived, or no longer the person's rules (country of work or company
        # changed) all mean "no rules" -> "The remote work rules no longer
        # cover this person". Send back and turn down never come here.
        policy = self.env['pb.remote.policy']._rw_for_employee(rec.employee_id)
        if policy != rec.policy_id:
            policy = policy.browse()
        return self.env['pb.remote.rules'].evaluate(
            rec.employee_id, policy, rec._rw_vals(), exclude_ids=rec.ids,
            today=today, at_approval=True)

    def _rw_approver_reason(self, check):
        """The first problem of a recheck, in words for the APPROVER (the
        rule texts speak to the person asking: "you", "yours")."""
        _ = self.env._
        problems = check.get('problems') or []
        blocks = [p for p in problems if p['kind'] in ('limit', 'not_eligible')]
        first = (blocks or problems or [{}])[0]
        code = first.get('code') or ''
        country = self.sudo().policy_id.country_id.name or ''
        fix = _("Something in this request is missing or no longer right. "
                "Send it back so the person can correct it.")
        texts = {
            'no_rules': _("The remote work rules no longer cover this person. "
                          "Send the request back or turn it down."),
            'abroad_off': _("The rules no longer allow working outside %s. "
                            "Send the request back or turn it down.", country),
            'home_city': _("The rules now treat this city as the home city, "
                           "so no request is needed. Send it back."),
            'per_request': _("This request is now longer than the rules allow for "
                             "one request. Send it back."),
            'no_working_days': _("This request no longer has any working days, for "
                                 "example because of a new public holiday. Send it back."),
            'per_year': _("This person no longer has enough remote working days "
                          "left for this request. Send it back."),
            'requests': _("This person has already used all their requests for "
                          "that year. Send the request back."),
            'overlap': _("This person already has another request for some of "
                         "these days. Send this one back."),
            'time_diff': _("The place is now further away in time than the rules "
                           "allow. Send the request back."),
            'equipment': _("Some of the equipment is no longer with this person. "
                           "Send the request back."),
        }
        return texts.get(code, fix)

    def _rw_has_equipment(self):
        self.ensure_one()
        return bool(self.item_ids)

    def _rw_route(self):
        self.ensure_one()
        return self.env['pb.remote.rules'].route(self.employee_id, self.policy_id)

    def _rw_open_request(self):
        self.ensure_one()
        request = self.approval_request_id
        return request if request and request.state in ('pending', 'blocked') \
            else self.env['biz.approval.request']

    # =================================================== the adapter contract
    def _approval_context(self):
        self.ensure_one()
        rec = self.sudo()
        emp = rec.employee_id
        route_facts = rec._rw_route()
        makers = {emp.user_id.id, rec.create_uid.id}
        makers.discard(False)
        return {
            'company_id': rec.company_id.id,
            'title': self.env._("Remote work · %(who)s · %(where)s",
                                who=emp.name or '', where=rec.city or rec.country_id.name or ''),
            'scope_keys': [''],
            'scope_label': rec.company_id.name,
            'kind_key': 'any',
            'scope_date': str(rec.date_from or ''),
            'facts': {
                'needs_manager': {'value': route_facts['needs_manager'], 'unit': ''},
                'manager_is_head': {'value': route_facts['manager_is_head'], 'unit': ''},
                'ceo_route': {'value': route_facts['ceo_route'], 'unit': ''},
                'abroad': {'value': rec.place_kind == 'abroad', 'unit': ''},
                'equipment_abroad': {'value': rec.place_kind == 'abroad' and rec._rw_has_equipment(),
                                     'unit': ''},
                # no unit word: the label says it ("1 hours" reads badly)
                'working_days': {'value': int(rec.working_days or 0), 'unit': ''},
                'time_difference': {'value': float(rec.time_difference or 0.0), 'unit': ''},
            },
            'amount': 0.0,
            'currency_id': rec.company_id.currency_id.id,
            'maker_uids': sorted(makers),
            'submitter_uid': self.env.uid,
            'subject_uids': emp.user_id.ids,
            'source_revision': self._approval_revision_of({
                'from': str(rec.date_from), 'to': str(rec.date_to),
                'kind': rec.place_kind, 'country': rec.country_id.id,
                'city': rec.city or '', 'tz': rec.tz or '',
                'items': sorted((i.name, i.assignment_ref) for i in rec.item_ids)}),
            'evidence': [],
        }

    @api.model
    def _approval_capabilities(self):
        _ = self.env._
        return {
            # `internal`: these steer the route; the person deciding reads the
            # request's own detail (place, dates, days, time difference, why,
            # phone, address, equipment) instead of the route's yes/no switches.
            'facts': {
                'needs_manager': {'type': 'bool', 'label': _('Their manager decides first'), 'internal': True},
                'manager_is_head': {'type': 'bool', 'label': _('Their manager is the country head'), 'internal': True},
                'ceo_route': {'type': 'bool', 'label': _('The CEO decides'), 'internal': True},
                'abroad': {'type': 'bool', 'label': _('Outside the country'), 'internal': True},
                'equipment_abroad': {'type': 'bool', 'label': _('Company equipment taken abroad'), 'internal': True},
                'working_days': {'type': 'int', 'label': _('Working days'), 'internal': True},
                'time_difference': {'type': 'decimal', 'label': _('Time difference (hours)'), 'internal': True},
            },
            'kinds': [],
            'evidence': [],
            'scope_levels': [],
            'manager_mode': True,
            'slots': {
                'country_head': {'label': _('Country head')},
                'ceo': {'label': _('CEO')},
                'hr': {'label': _('HR')},
            },
        }

    @api.model
    def _approval_coverage_scopes(self, company):
        return [{'scope_key': '', 'scope_keys': [''], 'label': company.name,
                 'headcount': 0, 'kind_key': 'any', 'facts': {}}]

    def _approval_manager_uids(self):
        self.ensure_one()
        # an archived manager or a switched-off login counts as no login
        return self.env['pb.remote.rules'].live_user(self.sudo().employee_id.parent_id).ids

    def _approval_policy_context(self, ctx, safeguards):
        return dict(ctx, maker_uids=self.create_uid.ids)

    def _approval_policy_slot(self, slot, ctx):
        if ctx['approval_rules']['personal']:
            policy = self.sudo().policy_id
            rules = self.env['pb.remote.rules']
            slot = (slot or '').split(':', 1)[0]
            if slot == 'country_head':
                return rules.live_user(policy.country_head_id).ids
            if slot == 'ceo':
                return (rules.live_user(policy.ceo_id) or policy.ceo_standin_user_id.filtered('active')).ids
        return self._approval_slot_uids(slot)

    def _approval_slot_uids(self, slot):
        self.ensure_one()
        rec = self.sudo()
        Rules = self.env['pb.remote.rules']
        name = (slot or '').split(':', 1)[0]
        if name == 'country_head':
            return Rules.head_users(rec.employee_id, rec.policy_id).ids
        if name == 'ceo':
            return Rules.ceo_users(rec.employee_id, rec.policy_id).ids
        if name == 'hr':
            return Rules.hr_users(rec.employee_id, rec.policy_id).ids
        return []

    def _approval_slot_missing_reason(self, slot):
        self.ensure_one()
        _ = self.env._
        rec = self.sudo()
        pol = rec.policy_id
        me = rec.employee_id.user_id
        Rules = self.env['pb.remote.rules']
        ceo_user = Rules.live_user(pol.ceo_id)
        standin = pol.ceo_standin_user_id if pol.ceo_standin_user_id.active else self.env['res.users']
        name = (slot or '').split(':', 1)[0]
        if name == 'country_head':
            if not pol.country_head_id:
                return _("No country head is named in the remote work rules yet. HR can name one.")
            return _("The country head has no working login that can approve yet. HR can sort this out.")
        if name == 'ceo':
            if me and (ceo_user == me or (not ceo_user and standin == me)):
                return _("The person who would approve this is the person asking. HR needs to name someone else.")
            if not pol.ceo_id:
                return _("No CEO is named in the remote work rules yet. HR can name one.")
            return _("Nobody can approve for the CEO yet: the CEO has no working login and nobody stands in. HR can name a stand-in.")
        return _("Nobody can be found to decide this step yet.")

    def _approval_validate(self):
        self.ensure_one()
        if self.state != 'submitted':
            raise UserError(self.env._("Only a request that is being sent can go for approval."))
        return True

    def _approval_batch_safe(self, request):
        """Never one of a batch: a request is decided on its own."""
        return False

    def _approval_card_count(self, request):
        self.ensure_one()
        n = int(self.sudo().working_days or 0)
        return self.env._("1 working day") if n == 1 else self.env._("%s working days", n)

    # ------------------------------------------------------------- readers
    def _rw_approval_requests(self):
        self.ensure_one()
        return self.env['biz.approval.request'].sudo().search(
            [('res_model', '=', self._name), ('res_id', '=', self.id)])

    def _rw_readers(self):
        """``(users, hand-overs)`` who may read this request as an approver.

        users: whoever holds an OPEN seat on an attempt still under way (a step
        to be decided, now or later), plus whoever actually decided a step (approved,
        sent back or turned down: the decision rows, and the seats that say so).
        hand-overs: for an open seat a cover acts on, the hand-over that put
        them there. The cover reads only while it runs (checked at the read).
        A seat moved to someone else (``reassigned``) or no longer needed
        (``closed``) counts for nobody who did not decide."""
        self.ensure_one()
        requests = self._rw_approval_requests()
        Delegation = self.env['biz.approval.delegation'].sudo()
        users = requests.decision_ids.filtered(
            lambda d: d.action in ('approve', 'return', 'reject')).user_id
        covers = Delegation
        for seat in requests.seat_ids:
            if seat.status in ('approved', 'returned', 'rejected'):
                users |= seat.acting_user_id
            # a request sent back, withdrawn or finished waits for nobody:
            # the seats it left open on later steps are not a reason to read
            if seat.status != 'open' or seat.request_id.state not in ('pending', 'blocked'):
                continue
            users |= seat.user_id
            acting = seat.acting_user_id
            if acting and acting != seat.user_id:
                covers |= Delegation.search([
                    ('principal_user_id', '=', seat.user_id.id),
                    ('delegate_user_id', '=', acting.id),
                    ('company_id', '=', seat.request_id.company_id.id),
                    ('state', 'in', ('draft', 'active'))])
        return users, covers

    def _rw_sync_readers(self):
        """Rebuild the stored readers from the seats and decisions as they are
        now. Called whenever a seat, a decision or a hand-over changes."""
        for rec in self.sudo().exists():
            users, covers = rec._rw_readers()
            if set(users.ids) != set(rec.seat_user_ids.ids) \
                    or set(covers.ids) != set(rec.rw_cover_ids.ids):
                with feature_writes():
                    rec.write({'seat_user_ids': [(6, 0, users.ids)],
                               'rw_cover_ids': [(6, 0, covers.ids)]})

    @api.model
    def _rw_sync_for_requests(self, approval_requests):
        ids = {r.res_id for r in approval_requests.sudo()
               if r.res_model == self._name and r.res_id}
        if ids:
            self.sudo().browse(sorted(ids))._rw_sync_readers()

    def _rw_private_ok(self, request=None):
        """May the person reading (``self.env.uid``, kept under sudo) see the
        private answers: why, the phone and the address while away?

        Only the person asking, HR of the request's company, whoever holds an
        open seat now, a cover whose hand-over is running today, and anyone who
        actually decided a step. Everyone else who can see the request (a
        senior manager through "My team", an approver the step was moved away
        from before they decided) reads the rest of it without those three.
        Worked out afresh from the seats and decisions, never from the stored
        list. ``request`` is accepted for the callers and not needed."""
        self.ensure_one()
        rec = self.sudo()
        uid = self.env.uid
        user = self.env['res.users'].sudo().browse(uid)
        if not user.exists():
            return False
        if user._is_superuser() or rec.employee_id.user_id.id == uid:
            return True
        if user.has_group('hr.group_hr_user') and rec.company_id in user.company_ids:
            return True
        users, covers = rec._rw_readers()
        if uid in users.ids:
            return True
        today = fields.Date.context_today(rec)
        return any(c.delegate_user_id.id == uid and c.state in ('draft', 'active')
                   and c.date_from <= today <= c.date_to for c in covers)

    def _approval_detail(self, request):
        self.ensure_one()
        _ = self.env._
        rec = self.sudo()
        private = self._rw_private_ok(request)
        Rules = self.env['pb.remote.rules']
        chips = [
            {'label': _('Where'), 'value': '%s, %s' % (rec.city or '', rec.country_id.name or '')},
            {'label': _('Dates'),
             'value': self.env['pb.me.remote'].dates_label(rec.date_from, rec.date_to)},
            {'label': _('Working days'), 'value': str(rec.working_days or 0)},
        ]
        if rec.place_kind == 'abroad':
            chips.append({'label': _('Time difference'),
                          'value': Rules.hours_label(rec.time_difference)})
            if private:
                chips.append({'label': _('Phone'), 'value': rec.contact_phone or ''})
        # the longer answers: each its own labelled line (chips are short badges)
        rows = []
        if private and rec.purpose:
            rows.append({'head': _('Why'), 'sub': rec.purpose[:240], 'cells': [], 'tone': 'on'})
        if private and rec.place_kind == 'abroad' and rec.contact_address:
            rows.append({'head': _('Address while away'), 'sub': rec.contact_address[:200],
                         'cells': [], 'tone': 'on'})
        rows += [{'head': item.name, 'sub': _('Company equipment taken abroad'), 'cells': [], 'tone': 'on'}
                 for item in rec.item_ids[:20]]
        return {'title': _('The request'),
                'columns': [], 'rows': rows, 'chips': chips, 'note': ''}

    # ------------------------------------- words in the reader's language
    #: The step names the default route is laid with, as saved (English).
    #: A step somebody renamed in the route builder keeps their own words.
    _RW_STEP_WORDS = {'mgr': 'Their manager', 'head': 'Country head', 'ceo': 'CEO', 'hr': 'HR is told'}

    def _approval_title(self, request):
        """The request's title in the reader's language (saved in the sender's)."""
        self.ensure_one()
        rec = self.sudo()
        return self.env._("Remote work · %(who)s · %(where)s", who=rec.employee_id.name or '',
                          where=rec.city or rec.country_id.name or '')

    def _approval_step_title(self, request, step):
        _ = self.env._
        if self._RW_STEP_WORDS.get(step.key) != (step.title or ''):
            return None
        return {'mgr': _('Their manager'), 'head': _('Country head'), 'ceo': _('CEO'),
                'hr': _('HR is told')}[step.key]

    def _approval_when_label(self, request, value):
        """A due or sent time in the reader's language and time zone."""
        if not value:
            return ''
        return format_datetime(self.env, value, tz=self.env.user.tz or 'UTC',
                               dt_format='EEE d MMM, HH:mm')

    def _approval_workflow_name(self, request):
        """The default route's name in the reader's language; a renamed route
        keeps its own name."""
        name = request.sudo().version_id.workflow_id.name or ''
        return self.env._('Remote work') if name == 'Remote work' else None

    def _approval_state_label(self, request):
        return dict(request._fields['state']._description_selection(self.env)).get(request.state) or ''

    # ---------------------------------------------------- the decision hook
    def _rw_is_last_step(self, request, step):
        later = request.sudo().step_ids.filtered(
            lambda s: s.id != step.id and s.included and s.kind not in ('notify', 'fast')
            and s.status in ('pending', 'blocked') and s.sequence > step.sequence)
        return not later

    def _approval_route_reason(self, request, step):
        """PORTAL3 P4 — the route in plain words for the person deciding,
        read from the facts frozen when it was sent (never "ceo_route is no")."""
        _ = self.env._
        facts = request.sudo().facts or {}

        def fact(key):
            raw = facts.get(key)
            return bool(raw.get('value') if isinstance(raw, dict) else raw)

        ceo_route = fact('ceo_route')
        if step.key == 'mgr':
            if step.included:
                return _("Their manager decides first.")
            if ceo_route:
                return _("Not needed: the CEO decides alone for this person.")
            if fact('manager_is_head'):
                return _("Not needed: their manager is the country head, so one approval is enough.")
            return _("Not needed: they have no manager with a login.")
        if step.key == 'head':
            if step.included:
                return _("The country head decides after the manager.") if fact('needs_manager') \
                    else _("The country head decides.")
            return _("Not needed: the CEO decides alone for this person.")
        if step.key == 'ceo':
            if step.included:
                return _("The CEO decides alone for the Leadership Team and the CEO's own team.")
            return _("Not needed: the CEO decides only for the Leadership Team and the CEO's own team.")
        if step.key == 'hr':
            return _("HR is told, and does not approve.")
        return None

    def _approval_decision_inputs(self, request, step):
        """PORTAL3 P4 — the ticks the deciding doors draw (the approvals
        inbox and the manager pages read this one declaration): only for the
        LAST approver of a request abroad, the equipment tick only when
        equipment is listed."""
        self.ensure_one()
        _ = self.env._
        rec = self.sudo()
        if rec.place_kind != 'abroad' or rec.state != 'submitted' or not step \
                or not self._rw_is_last_step(request, step):
            return []
        where = '%s, %s' % (rec.city or '', rec.country_id.name or '')
        out = [{'key': 'abroad_ok', 'label': _("I approve working from abroad"),
                'items': [_("%(where)s · %(dates)s", where=where,
                            dates=self.env['pb.me.remote'].dates_label(rec.date_from, rec.date_to))]}]
        if rec._rw_has_equipment():
            out.append({'key': 'equipment_ok', 'label': _("I approve taking this equipment"),
                        'items': rec.item_ids.mapped('name')})
        return out

    def _approval_decision_check(self, request, step, action, inputs):
        """Every rule again, and the abroad ticks from the LAST approver.

        ``inputs`` is the extra answer the deciding door passed in the
        engine's ``approval_inputs`` context: ``abroad_ok`` and
        ``equipment_ok``. Raising refuses the decision.
        """
        self.ensure_one()
        if action != 'approve':
            return True
        _ = self.env._
        rec = self.sudo()
        if rec.state != 'submitted':
            raise UserError(_("This request is no longer waiting for approval."))
        check = rec._rw_recheck()
        if not check['ok']:
            raise UserError(rec._rw_approver_reason(check))
        if rec.place_kind != 'abroad' or not self._rw_is_last_step(request, step):
            return True
        inputs = inputs or {}
        if not _truthy(inputs.get('abroad_ok')):
            raise UserError(_("Tick “I approve working from abroad” before you approve."))
        if rec._rw_has_equipment() and not _truthy(inputs.get('equipment_ok')):
            raise UserError(_("Tick “I approve taking this equipment” before you approve."))
        # Nothing is written here: the engine may still refuse the decision
        # after this check (for example "you were part of sending this").
        # The yes is stamped in `_approval_apply`, from the decision itself.
        return True

    def _rw_stamp_abroad_yes(self, request):
        """At apply: who gave the separate yes(es), from the final approval.
        Every approval reaches `_approval_decision_check` first, which refuses
        the LAST step's approval of a request abroad without its ticks, so an
        approve decision recorded on that step carries them."""
        rec = self.sudo()
        if rec.place_kind != 'abroad' or rec.abroad_approved_by:
            return
        final = request.sudo().decision_ids.filtered(lambda d: d.action == 'approve')[-1:]
        if not final or not final.step_id or not self._rw_is_last_step(request, final.step_id):
            return
        vals = {'abroad_approved_by': final.user_id.id, 'abroad_approved_at': final.stamp}
        if rec._rw_has_equipment():
            vals.update(equipment_approved_by=final.user_id.id, equipment_approved_at=final.stamp)
        with feature_writes():
            rec.write(vals)

    # ------------------------------------------------------ the transitions
    def _approval_apply(self, request):
        self.ensure_one()
        rec = self.sudo()
        if rec.state == 'approved':
            return True
        if rec.state != 'submitted':
            raise UserError(self.env._("This request is no longer waiting for approval."))
        rec._rw_stamp_abroad_yes(request)
        if rec.place_kind == 'abroad' and not rec.abroad_approved_by:
            raise UserError(self.env._(
                "Working abroad needs its own yes from the last approver, and it was not given."))
        if rec._rw_has_equipment() and rec.place_kind == 'abroad' and not rec.equipment_approved_by:
            raise UserError(self.env._(
                "Taking equipment abroad needs its own yes from the last approver, and it was not given."))
        with feature_writes():
            rec.write({'state': 'approved', 'decided_at': fields.Datetime.now()})
        return True

    def _approval_reject(self, request, reason):
        self.ensure_one()
        rec = self.sudo()
        if rec.state == 'submitted':
            with feature_writes():
                rec.write({'state': 'refused', 'return_note': reason or False,
                           'decided_at': fields.Datetime.now()})
        return True

    def _approval_return(self, request, reason):
        self.ensure_one()
        rec = self.sudo()
        if rec.state == 'submitted':
            with feature_writes():
                rec.write({'state': 'draft', 'return_note': reason or False,
                           'abroad_approved_by': False, 'abroad_approved_at': False,
                           'equipment_approved_by': False, 'equipment_approved_at': False})
        return True

    def _approval_withdraw(self, request, reason):
        self.ensure_one()
        rec = self.sudo()
        if rec.state in ('submitted', 'draft'):
            with feature_writes():
                rec.write({'state': 'cancelled', 'cancel_kind': 'withdrawn'})
        return True

    # ------------------------------------------------------ HR cancels it
    def _rw_hr_cancel_plan(self, today):
        """What HR's cancel would do today: ``{'mode': 'full'|'from_today',
        'back': working days that go back, 'kept': working days kept,
        'last': the new last day or None}``. ``None`` when it cannot be
        cancelled (only an approved request that has not ended)."""
        self.ensure_one()
        rec = self.sudo()
        if rec.state != 'approved' or not rec.date_from or not rec.date_to or rec.date_to < today:
            return None
        Rules = self.env['pb.remote.rules']
        if rec.date_from >= today:
            return {'mode': 'full', 'back': int(rec.working_days or 0), 'kept': 0, 'last': None}
        last = today - timedelta(days=1)
        kept = Rules.working_days(rec.employee_id, rec.date_from, last)
        if not kept:
            return {'mode': 'full', 'back': int(rec.working_days or 0), 'kept': 0, 'last': None}
        return {'mode': 'from_today', 'back': max(0, int(rec.working_days or 0) - len(kept)),
                'kept': len(kept), 'last': last, 'split': Rules.split_by_year(kept)}

    def _rw_hr_cancel(self, reason, today):
        """HR cancels an approved request (see ``_rw_hr_cancel_plan``) and
        tells the person. The caller has checked HR's right to do it."""
        self.ensure_one()
        _ = self.env._
        rec = self.sudo()
        reason = (reason or '').strip()
        plan = rec._rw_hr_cancel_plan(today)
        if plan is None:
            raise UserError(_("Only an approved request that has not ended can be cancelled."))
        now = fields.Datetime.now()
        common = {'hr_note': reason, 'hr_by': self.env.uid, 'hr_at': now}
        if plan['mode'] == 'full':
            with feature_writes():
                rec.write(dict(common, state='cancelled', cancel_kind='hr'))
            body = _("HR cancelled your remote work request. The days are given back. Reason: %s", reason)
        else:
            with feature_writes():
                rec.write(dict(common, cut_short=True, original_date_to=rec.date_to,
                               date_to=plan['last'], working_days=plan['kept'],
                               day_split=plan['split']))
            body = _("HR ended your remote work early. Your last day of remote work was %(day)s. "
                     "The days from today on are given back. Reason: %(reason)s",
                     day=self.env['pb.me.remote'].dates_label(plan['last'], plan['last']), reason=reason)
        partner = rec.employee_id.user_id.partner_id or rec.employee_id.work_contact_id
        rec.message_post(body=body, partner_ids=partner.ids, message_type='comment',
                         subtype_xmlid='mail.mt_comment')
        return plan

    # -------------------------------------------------------------- the seed
    @api.model
    def _approval_seed_default(self, company):
        return self.env['biz.approval.seed'].lay(
            company, PROCESS_KEY, 'Remote work', default_definition(self.env),
            binding_note='The route every remote work request follows unless '
                         'a part of the business is given its own.',
            model_name='pb.remote.work',
            reason='Set up when remote work was switched on')


def _truthy(value):
    if isinstance(value, str):
        return value.strip().lower() in ('1', 'on', 'true', 'yes')
    return bool(value)


def seed_all(env):
    done = 0
    for company in env['res.company'].sudo().search([], order='id'):
        try:
            with env.cr.savepoint():
                if env['pb.remote.work']._approval_seed_default(company):
                    done += 1
        except Exception:       # noqa: BLE001 — an install must not die here
            _logger.exception('pb_remote_work: %s has no remote work route', company.name)
    return done


class ResCompanyRemoteWorkSeed(models.Model):
    _inherit = 'res.company'

    @api.model_create_multi
    def create(self, vals_list):
        companies = super().create(vals_list)
        for company in companies:
            try:
                with self.env.cr.savepoint():
                    self.env['pb.remote.work'].sudo()._approval_seed_default(company)
            except Exception:   # noqa: BLE001 — a company must still be made
                _logger.exception('pb_remote_work: %s has no remote work route', company.name)
        return companies


class BizApprovalRequestSeatRemoteWork(models.Model):
    """A seat on a remote-work request is also a permission to read it: the
    request's readers are rebuilt whenever a seat appears or changes."""
    _inherit = 'biz.approval.request.seat'

    @api.model_create_multi
    def create(self, vals_list):
        seats = super().create(vals_list)
        self.env['pb.remote.work']._rw_sync_for_requests(seats.sudo().step_id.request_id)
        return seats

    def write(self, vals):
        result = super().write(vals)
        if {'status', 'acting_user_id', 'user_id', 'step_id'} & set(vals):
            self.env['pb.remote.work']._rw_sync_for_requests(self.sudo().step_id.request_id)
        return result


class BizApprovalRequestRemoteWork(models.Model):
    """A request sent back, withdrawn or finished: its readers look again."""
    _inherit = 'biz.approval.request'

    def write(self, vals):
        result = super().write(vals)
        if 'state' in vals:
            self.env['pb.remote.work']._rw_sync_for_requests(self)
        return result


class BizApprovalDecisionRemoteWork(models.Model):
    """Whoever decided a step keeps reading the request they decided."""
    _inherit = 'biz.approval.decision'

    @api.model_create_multi
    def create(self, vals_list):
        decisions = super().create(vals_list)
        self.env['pb.remote.work']._rw_sync_for_requests(decisions.sudo().request_id)
        return decisions


class BizApprovalDelegationRemoteWork(models.Model):
    """A hand-over made, changed or removed: the requests whose open seats it
    may cover look again."""
    _inherit = 'biz.approval.delegation'

    @api.model
    def _rw_touched(self, principals):
        if not principals:
            return
        seats = self.env['biz.approval.request.seat'].sudo().search([
            ('status', '=', 'open'), ('user_id', 'in', principals.ids),
            ('request_id.res_model', '=', 'pb.remote.work')])
        self.env['pb.remote.work']._rw_sync_for_requests(seats.request_id)

    @api.model_create_multi
    def create(self, vals_list):
        rows = super().create(vals_list)
        self._rw_touched(rows.sudo().principal_user_id)
        return rows

    def write(self, vals):
        before = self.sudo().principal_user_id
        result = super().write(vals)
        self._rw_touched(before | self.sudo().principal_user_id)
        return result

    def unlink(self):
        principals = self.sudo().principal_user_id
        result = super().unlink()
        self._rw_touched(principals)
        return result
