# -*- coding: utf-8 -*-
"""RFIT F1 B — sign-offs that never hold an offer (REC-025, REC-035, RF-D2).

THE SWITCH. `pb_hiring.signoff_advisory`, OFF by default (RECRUIT ruling
RC-D5 stays the product default: no offer is sent until the request is
agreed), ON for rize. When it is ON:

  * no request state and no offer state stops Send or e-sign;
  * sending from "Being prepared" first sends the offer for sign-off (so
    the people who sign it off are asked and told), then sends it;
  * the sign-offs keep running and are RECORDED on the offer
    (`signoff_state`: waiting / agreed / objected), and the recruiter is
    told about an objection;
  * an objection after sending never un-sends.

THE KERNEL — a chain decision arriving after the offer went out must not move
the offer backwards. The approval engine tells a record about a decision
through four record hooks (`_approval_advance` for a step in the middle,
`_approval_apply` for the end of the route, `_approval_reject` and
`_approval_return`), and the shim implements each by WRITING the record's
status. Overridden here: once the offer is sent (or further), each hook
records the opinion on the offer and returns WITHOUT calling the shim, so the
status is never written. The engine's own request is untouched by this — it
still ends `applied`, `rejected` or `returned` as it always does, because the
engine writes its request itself around these hooks. The own-ladder buttons
(no route published) get the same treatment for a sent offer.

SENDING WHILE A REQUEST IS OPEN. The shim's `write` withdraws an open request
when the status is changed "by another door" — which is exactly what sending
an offer at `submitted` looks like. The send writes `sent` with the shim's
own ENGINE_WRITE flag, which (by the shim's own contract) can only stop a
request being withdrawn, never decide one.

Each tracking leg is its own savepoint: a sign-off record is never allowed to
undo a decision a person made.
"""

import hashlib
import json
import logging

from markupsafe import Markup

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError

from odoo.addons.biz_approval_workflow.models.chain_shim import ENGINE_WRITE

from .hiring_common import GROUP_MANAGER, advisory, leg

_logger = logging.getLogger(__name__)

_TODO = 'mail.mail_activity_data_todo'

#: The offer has left the building (or further): nothing may move it back.
SENT_ON = ('sent', 'accepted', 'declined', 'signed', 'joined', 'dropped')
#: Before sending, when sign-offs are advisory, Send is offered from these.
PRE_SENT = ('draft', 'submitted', 'manager_ok', 'hr_ok')

SIGNOFF_STATES = [
    ('none', 'Not asked yet'),
    ('waiting', 'Waiting'),
    ('agreed', 'Agreed'),
    ('objected', 'Objected'),
]


class HiringOfferSignoff(models.Model):
    _inherit = 'pb.hiring.offer'

    signoff_state = fields.Selection(
        SIGNOFF_STATES, string='Sign-off', default='none', required=True,
        copy=False, readonly=True,
        help='What the people who sign the offer off have said. When '
             'sign-offs are advisory this never holds the offer.')
    signoff_by_id = fields.Many2one('res.users', string='Sign-off by',
                                    copy=False, readonly=True)
    signoff_on = fields.Datetime(string='Sign-off on', copy=False,
                                 readonly=True)
    signoff_note = fields.Text(string='Sign-off note', copy=False,
                               readonly=True)
    signoff_revision = fields.Char(
        string='Sign-off version', copy=False, readonly=True,
        help='A stamp of the lines and start date the opinion was given on.')
    pb_advisory = fields.Boolean(
        string='Sign-offs are advisory', compute='_compute_pb_advisory',
        help='Read from Hiring set-up → Switches.')

    def _compute_pb_advisory(self):
        on = advisory(self.env)
        for rec in self:
            rec.pb_advisory = on

    # ------------------------------------------------------------ states
    def _pb_line_edit_states(self):
        if advisory(self.env):
            return PRE_SENT
        return super()._pb_line_edit_states()

    def _pb_send_states(self):
        if advisory(self.env):
            return tuple(super()._pb_send_states()) + ('draft', 'submitted',
                                                      'manager_ok')
        return super()._pb_send_states()

    def _pb_esign_states(self):
        if advisory(self.env):
            return tuple(super()._pb_esign_states()) + ('draft', 'submitted',
                                                       'manager_ok')
        return super()._pb_esign_states()

    # ------------------------------------------------------------ the stamp
    def _pb_signoff_hash(self):
        """The same values the route stamps (lines + start date), hashed."""
        self.ensure_one()
        values = self.sudo()._chain_revision_values()
        raw = json.dumps(values, sort_keys=True, default=str)
        return hashlib.sha256(raw.encode('utf-8')).hexdigest()[:32]

    def _pb_signoff_stale(self):
        """Has the offer changed since the opinion was asked or given?"""
        self.ensure_one()
        rec = self.sudo()
        return bool(rec.signoff_state in ('waiting', 'agreed')
                    and rec.signoff_revision
                    and rec.signoff_revision != rec._pb_signoff_hash())

    def _pb_signoff_write(self, state, note=None, by=True):
        """`by`: True = the person acting now; False = nobody (asked, or a
        route that needed nobody's decision)."""
        self.ensure_one()
        vals = {'signoff_state': state, 'signoff_on': fields.Datetime.now(),
                'signoff_revision': self._pb_signoff_hash(),
                'signoff_by_id': self.env.uid if by else False}
        if note is not None:
            vals['signoff_note'] = (note or '').strip() or False
        self.sudo().with_context(tracking_disable=True).write(vals)
        return True

    def _pb_decided_by_a_person(self):
        """Did a person decide the route (rather than a route that asks
        nobody)? Without a route, somebody pressed the button."""
        self.ensure_one()
        request = self.sudo().approval_request_id
        if not request:
            return True
        return bool(request.sudo().decision_ids)

    # ------------------------------------------- tracking, in both modes
    def _after_approval_transition(self, to_state):
        res = super()._after_approval_transition(to_state)
        for rec in self:
            if to_state == 'submitted':
                leg(rec.env, 'the sign-off record on %s' % rec.name,
                    lambda r=rec: r._pb_signoff_write('waiting', note='', by=False))
            elif to_state == 'hr_ok':
                leg(rec.env, 'the sign-off record on %s' % rec.name,
                    lambda r=rec: r._pb_signoff_write(
                        'agreed', note='', by=r._pb_decided_by_a_person()))
            elif to_state == 'refused':
                leg(rec.env, 'the sign-off record on %s' % rec.name,
                    lambda r=rec: r._pb_signoff_write(
                        'objected', note=r.env.context.get('pb_signoff_note') or ''))
        return res

    def action_refuse(self, note=False):
        sent = self.filtered(lambda r: r.state in SENT_ON)
        for rec in sent:
            rec._pb_ladder_after_send('refused', note)
        rest = self - sent
        if not rest:
            return True
        return super(HiringOfferSignoff, rest.with_context(
            pb_signoff_note=note or '')).action_refuse(note=note)

    def action_manager_agree(self, note=False):
        sent = self.filtered(lambda r: r.state in SENT_ON)
        for rec in sent:
            rec._pb_ladder_after_send('manager_ok', note)
        rest = self - sent
        return super(HiringOfferSignoff, rest).action_manager_agree(note=note) \
            if rest else True

    def action_hr_agree(self, note=False):
        sent = self.filtered(lambda r: r.state in SENT_ON)
        for rec in sent:
            rec._pb_ladder_after_send('hr_ok', note)
        rest = self - sent
        return super(HiringOfferSignoff, rest).action_hr_agree(note=note) \
            if rest else True

    def _pb_ladder_after_send(self, to_state, note):
        """A sign-off pressed on an offer that has already gone out.

        Under a published route the press is a decision on the live request
        (the engine then calls the hooks below). Without one, the record's
        own ladder cannot follow a sent offer, so the opinion is recorded here
        — never the status."""
        self.ensure_one()
        if self._engine_managed() and self._chain_open_request():
            if to_state == 'refused':
                self._chain_decide('reject', note or _("Turned down"))
            else:
                self._chain_decide('approve', note)
            return True
        frm = {'manager_ok': 'submitted', 'hr_ok': 'manager_ok',
               'refused': 'submitted'}[to_state]
        allowed = self.env.su or self.env.user.has_group(GROUP_MANAGER) or \
            self._approval_can(frm, to_state if to_state != 'refused' else 'refused')
        if not allowed:
            raise AccessError(_("You are not allowed to perform this approval step."))
        if to_state == 'manager_ok':
            self.sudo().message_post(body=_("Sign-off recorded: %s agreed as the "
                                            "hiring manager.", self.env.user.name))
            return True
        if to_state == 'hr_ok':
            return self._pb_record_after_send('agreed', note)
        return self._pb_record_after_send('objected', note)

    # ----------------------------------------------- THE KERNEL (engine)
    def _approval_advance(self, request):
        if self.state in SENT_ON:
            # A step in the middle was decided: the route goes on, the
            # offer stays exactly where it is.
            who = self.env.user.name or ''
            leg(self.env, 'the sign-off step on %s' % self.name,
                lambda: self.sudo().message_post(body=_(
                    "Sign-off recorded: %s agreed. The next person on the "
                    "route is asked now.", who)))
            return True
        return super()._approval_advance(request)

    def _approval_apply(self, request):
        if self.state in SENT_ON:
            return self._pb_record_after_send('agreed', '')
        return super()._approval_apply(request)

    def _approval_reject(self, request, reason):
        if self.state in SENT_ON:
            return self._pb_record_after_send('objected', reason)
        return super(HiringOfferSignoff, self.with_context(
            pb_signoff_note=reason or ''))._approval_reject(request, reason)

    def _approval_return(self, request, reason):
        if self.state in SENT_ON:
            return self._pb_record_after_send(
                'objected', _("Sent back: %s", reason) if reason else _("Sent back"))
        res = super()._approval_return(request, reason)
        # Before sending, a send-back is an objection to this version.
        leg(self.env, 'the sign-off record on %s' % self.name,
            lambda: self._pb_signoff_write(
                'objected', note=_("Sent back: %s", reason) if reason else _("Sent back")))
        return res

    def _pb_record_after_send(self, kind, note):
        """Record the opinion on a sent offer, tell the recruiter about an
        objection, and leave `state` alone."""
        self.ensure_one()
        who = self.env.user.name or ''
        note = (note or '').strip()
        self._pb_signoff_write(kind, note=note)
        if kind == 'agreed':
            body = _("Sign-off recorded: agreed by %s. The offer had already "
                     "gone to the candidate.", who)
        else:
            body = _("Sign-off recorded: %(who)s objected. %(note)s The offer "
                     "stays with the candidate.", who=who, note=note)
        leg(self.env, 'the sign-off note on %s' % self.name,
            lambda: self.sudo().message_post(body=body))
        if kind == 'objected':
            leg(self.env, 'the objection to-do on %s' % self.name,
                lambda: self._pb_tell_recruiter_objection(who, note))
        return True

    def _pb_tell_recruiter_objection(self, who, note):
        self.ensure_one()
        recruiter = self.requisition_id.sudo().recruiter_id
        if not recruiter or recruiter.share or not recruiter.active:
            return False
        summary = _("%(who)s objected to the offer for %(cand)s",
                    who=who, cand=self.candidate_name or '')
        self.sudo().activity_schedule(
            _TODO, summary=summary[:200],
            note=_("%(who)s objected to the offer for %(cand)s: %(note)s",
                   who=who, cand=self.candidate_name or '',
                   note=note or _('no reason given')),
            user_id=recruiter.id,
            date_deadline=fields.Date.context_today(self))
        return True

    def _on_approved(self):
        """An offer already sent is not re-prepared, and nobody is told to
        send it again."""
        self.ensure_one()
        if self.state in SENT_ON:
            return True
        return super()._on_approved()

    def _tell_recruiter_it_is_agreed(self):
        if self.env.context.get('pb_rf_sending'):
            return False
        return super()._tell_recruiter_it_is_agreed()

    # ------------------------------------------------------------ sending
    def _pb_ask_signoff(self):
        """Advisory send from a pre-sent state: the sign-off is asked first
        (or asked again when the offer changed since), then it goes."""
        self.ensure_one()
        if self.state == 'draft':
            self.action_submit()
        elif self.state in ('submitted', 'manager_ok', 'hr_ok') \
                and self._pb_signoff_stale():
            # Back to the start, which withdraws any open request (the shim's
            # own rule), then asked again on the version being sent.
            self.sudo()._chain_state_write('draft')
            self.sudo().message_post(body=_(
                "The offer changed after its sign-off, so it is asked again "
                "on this version."))
            self.action_submit()
        return True

    def _pb_check_send_country(self):
        if self.requisition_id.pb_reach != 'one':
            self.requisition_id._pb_lock_reach()
            self._require_hire_country()

    def action_send_to_candidate(self, force=False):
        self._sign_gate()
        self._pb_check_send_country()
        if not advisory(self.env) or self.state not in PRE_SENT:
            return super().action_send_to_candidate(force=force)
        me = self.with_context(pb_rf_sending=True)
        me._pb_ask_signoff()
        res = super(HiringOfferSignoff, me).action_send_to_candidate(force=force)
        leg(self.env, 'the sign-off line on %s' % self.name,
            lambda: self.sudo().message_post(body=self._pb_signoff_sent_words()))
        return res

    def action_send_esign(self):
        self._sign_gate()
        self._pb_check_send_country()
        if not advisory(self.env) or self.state not in PRE_SENT:
            return super().action_send_esign()
        me = self.with_context(pb_rf_sending=True)
        me._pb_ask_signoff()
        return super(HiringOfferSignoff, me).action_send_esign()

    def _pb_signoff_sent_words(self):
        rec = self.sudo()
        chip = rec._pb_signoff_chip()
        if rec.signoff_state == 'agreed':
            return _("Sent with the sign-off agreed.")
        return _("Sent while the sign-off is open (%s). It is recorded when "
                 "it comes; it never takes the offer back.", chip['label'])

    def write(self, vals):
        if self.env.context.get('pb_rf_sending') and vals.get('state') == 'sent' \
                and not self.env.context.get(ENGINE_WRITE):
            # Sending while a request is open must not withdraw it (see the
            # module docstring): the shim's own flag says exactly that.
            return super(HiringOfferSignoff, self.with_context(
                **{ENGINE_WRITE: True})).write(vals)
        return super().write(vals)

    # ------------------------------------------------------------ the chip
    def _pb_signoff_waiting_for(self):
        """Who the sign-off is waiting on, in names."""
        self.ensure_one()
        rec = self.sudo()
        names = []
        try:
            step = rec._chain_active_step() if rec._chain_spec() else None
            if step:
                names = [s.acting_user_id.name for s in step.sudo().seat_ids
                         if s.status == 'open' and s.acting_user_id]
        except Exception:               # noqa: BLE001 — names are a courtesy
            _logger.info('pb_hiring: no sign-off names for %s', rec.name,
                         exc_info=True)
        if not names:
            if rec.state == 'manager_ok':
                return rec.requisition_id._agree_holders_names()
            users = self.env['res.users'].sudo().browse(
                rec._offer_manager_uids()).exists()
            names = users.mapped('name')
        names = sorted({n for n in names if n})
        if not names:
            return _('the people who sign it off')
        return self.env['pb.hiring.requisition']._join_words(names)

    def _pb_signoff_chip(self):
        """{state, label, tone, note, stale} — always true to the record."""
        self.ensure_one()
        rec = self.sudo()
        state = rec.signoff_state or 'none'
        stale = rec._pb_signoff_stale()
        who = rec.signoff_by_id.name or ''
        when = rec.signoff_on and fields.Date.to_string(rec.signoff_on.date()) or ''
        if state == 'waiting':
            label = _("Sign-off: asked about an earlier version") if stale else \
                _("Sign-off: waiting for %s", rec._pb_signoff_waiting_for())
            tone = 'stale' if stale else 'waiting'
        elif state == 'agreed':
            label = _("Sign-off: agreed on an earlier version") if stale else \
                (_("Sign-off: agreed by %(who)s · %(when)s", who=who, when=when)
                 if who else _("Sign-off: agreed · %s", when))
            tone = 'stale' if stale else 'agreed'
        elif state == 'objected':
            label = _("Sign-off: objected by %s", who) if who else \
                _("Sign-off: objected")
            tone = 'objected'
        else:
            label, tone = '', 'none'
        return {'state': state, 'label': label, 'tone': tone,
                'note': rec.signoff_note or '', 'stale': stale,
                'by': who, 'on': when}

    def _pb_send_question(self):
        """The one question the Send button asks before it goes, or ''."""
        self.ensure_one()
        rec = self.sudo()
        if not advisory(self.env) or rec.state not in PRE_SENT:
            return ''
        if rec.state == 'draft':
            return _("Sending it also asks for the sign-off, which is not given "
                     "yet. Send anyway?")
        if rec._pb_signoff_stale():
            return _("The offer changed since the sign-off, so it will be asked "
                     "again. Send anyway?")
        if rec.signoff_state == 'objected':
            return _("%(who)s objected: %(note)s. Send anyway?",
                     who=rec.signoff_by_id.name or _('Somebody'),
                     note=rec.signoff_note or _('no reason given'))
        if rec.signoff_state == 'waiting':
            return _("Sign-off is still open (waiting for %s). Send anyway?",
                     rec._pb_signoff_waiting_for())
        return ''


# =========================================================================
#  The request: no hold, one calm sentence
# =========================================================================
class HiringRequisitionSignoff(models.Model):
    _inherit = 'pb.hiring.requisition'

    def _offer_block_reason(self):
        if advisory(self.env):
            return ''
        return super()._offer_block_reason()

    def _offer_signoff_note(self):
        """The old refusal, said as information: '' once agreed."""
        self.ensure_one()
        rec = self.sudo()
        if rec.request_state == 'agreed':
            return ''
        label = rec._request_chip()[0]
        return _("The hiring request for this role is not agreed yet (%s). "
                 "That is recorded; it does not hold the offer.", label)

    def _request_facts(self):
        res = super()._request_facts()
        if advisory(self.env):
            res['offer_signoff_note'] = self._offer_signoff_note()
        return res


# =========================================================================
#  The screens
# =========================================================================
class PbHiringSignoff(models.AbstractModel):
    _inherit = 'pb.hiring'

    def _offer_row(self, offer, full=False):
        row = super()._offer_row(offer, full=full)
        try:
            so = offer.sudo()
            row['signoff'] = so._pb_signoff_chip()
            row['advisory'] = advisory(self.env)
            row['send_question'] = so._pb_send_question()
        except Exception:               # noqa: BLE001 — a chip is a courtesy
            _logger.info('pb_hiring: no sign-off chip for offer %s', offer.id,
                         exc_info=True)
        return row
