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

import logging

from odoo import api, fields, models
from odoo.exceptions import UserError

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
    cancel_kind = fields.Selection([('withdrawn', 'Withdrawn'), ('cancelled', 'Cancelled')],
                                   string='How it ended')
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
    #: through this, and nothing else.
    seat_user_ids = fields.Many2many(
        'res.users', 'pb_remote_work_seat_rel', 'request_id', 'user_id',
        string='Asked to decide', copy=False)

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
        return self.env['pb.remote.rules'].evaluate(
            rec.employee_id, rec.policy_id, rec._rw_vals(), exclude_ids=rec.ids,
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
            'facts': {
                'needs_manager': {'type': 'bool', 'label': _('Their manager decides first')},
                'manager_is_head': {'type': 'bool', 'label': _('Their manager is the country head')},
                'ceo_route': {'type': 'bool', 'label': _('The CEO decides')},
                'abroad': {'type': 'bool', 'label': _('Outside the country')},
                'equipment_abroad': {'type': 'bool', 'label': _('Company equipment taken abroad')},
                'working_days': {'type': 'int', 'label': _('Working days')},
                'time_difference': {'type': 'decimal', 'label': _('Time difference (hours)')},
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

    def _approval_detail(self, request):
        self.ensure_one()
        _ = self.env._
        rec = self.sudo()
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
            chips.append({'label': _('Phone'), 'value': rec.contact_phone or ''})
        rows = [{'head': item.name, 'sub': '', 'cells': [], 'tone': 'on'}
                for item in rec.item_ids[:20]]
        note = (rec.purpose or '')[:240]
        if rec.place_kind == 'abroad' and rec.contact_address:
            note = '%s\n%s: %s' % (note, _('Address'), rec.contact_address[:200])
        return {'title': _('The request'),
                'columns': [], 'rows': rows, 'chips': chips, 'note': note.strip()}

    # ---------------------------------------------------- the decision hook
    def _rw_is_last_step(self, request, step):
        later = request.sudo().step_ids.filtered(
            lambda s: s.id != step.id and s.included and s.kind not in ('notify', 'fast')
            and s.status in ('pending', 'blocked') and s.sequence > step.sequence)
        return not later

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
        needs_equipment = rec._rw_has_equipment()
        if needs_equipment and not _truthy(inputs.get('equipment_ok')):
            raise UserError(_("Tick “I approve taking this equipment” before you approve."))
        now = fields.Datetime.now()
        vals = {'abroad_approved_by': self.env.uid, 'abroad_approved_at': now}
        if needs_equipment:
            vals.update(equipment_approved_by=self.env.uid, equipment_approved_at=now)
        rec.write(vals)
        return True

    # ------------------------------------------------------ the transitions
    def _approval_apply(self, request):
        self.ensure_one()
        rec = self.sudo()
        if rec.state == 'approved':
            return True
        if rec.state != 'submitted':
            raise UserError(self.env._("This request is no longer waiting for approval."))
        if rec.place_kind == 'abroad' and not rec.abroad_approved_by:
            raise UserError(self.env._(
                "Working abroad needs its own yes from the last approver, and it was not given."))
        if rec._rw_has_equipment() and rec.place_kind == 'abroad' and not rec.equipment_approved_by:
            raise UserError(self.env._(
                "Taking equipment abroad needs its own yes from the last approver, and it was not given."))
        rec.write({'state': 'approved', 'decided_at': fields.Datetime.now()})
        return True

    def _approval_reject(self, request, reason):
        self.ensure_one()
        rec = self.sudo()
        if rec.state == 'submitted':
            rec.write({'state': 'refused', 'return_note': reason or False,
                       'decided_at': fields.Datetime.now()})
        return True

    def _approval_return(self, request, reason):
        self.ensure_one()
        rec = self.sudo()
        if rec.state == 'submitted':
            rec.write({'state': 'draft', 'return_note': reason or False,
                       'abroad_approved_by': False, 'abroad_approved_at': False,
                       'equipment_approved_by': False, 'equipment_approved_at': False})
        return True

    def _approval_withdraw(self, request, reason):
        self.ensure_one()
        rec = self.sudo()
        if rec.state in ('submitted', 'draft'):
            rec.write({'state': 'cancelled', 'cancel_kind': 'withdrawn'})
        return True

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
    """A seat on a remote-work request is also a permission to read it."""
    _inherit = 'biz.approval.request.seat'

    @api.model_create_multi
    def create(self, vals_list):
        seats = super().create(vals_list)
        for seat in seats:
            request = seat.step_id.request_id
            if request.res_model != 'pb.remote.work' or not request.res_id:
                continue
            row = self.env['pb.remote.work'].sudo().browse(request.res_id).exists()
            people = {seat.acting_user_id.id, seat.user_id.id}
            people.discard(False)
            if row and people:
                row.write({'seat_user_ids': [(4, uid) for uid in sorted(people)]})
        return seats

    def write(self, vals):
        result = super().write(vals)
        if 'acting_user_id' in vals:
            for seat in self:
                request = seat.step_id.request_id
                if request.res_model == 'pb.remote.work' and request.res_id and seat.acting_user_id:
                    row = self.env['pb.remote.work'].sudo().browse(request.res_id).exists()
                    if row:
                        row.write({'seat_user_ids': [(4, seat.acting_user_id.id)]})
        return result
