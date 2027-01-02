# -*- coding: utf-8 -*-
"""RFIT F1 — the payload keys the rules that changed add to the screens.

E (RF-D5): `no_recruiter` on every role row — sent in (or open) and nobody
on it — so the board's row reads "No recruiter yet" in amber.

G (RF-D6): `referral_line` on the candidate ("Referred by A (credit) · also
B, 2 Dec") and the talent lead's verb `referral_credit`.

K (RF-D11): a role's opening date is stamped whenever it becomes open, by
any path (the write and the create), not only by `_on_opened`.

H (RF-D7): choosing one finalist flags every other open finalist on the role
"Decide: keep for later or close" (`hr.applicant.pb_decide_flag`), cleared by
any decision, any stage move or the undo. Nothing is rejected automatically.

Each key is its own probe (R92): a payload addition that fails answers
nothing rather than taking the screen down.
"""

import logging

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError

from .hiring_common import GROUP_MANAGER, as_id

_logger = logging.getLogger(__name__)


class HiringApplicantDecide(models.Model):
    _inherit = 'hr.applicant'

    pb_decide_flag = fields.Boolean(
        string='Waiting for a decision', copy=False, readonly=True,
        help='Another finalist on this role was chosen: keep this person for '
             'later, or close them.')

    def write(self, vals):
        """Any stage move clears the flag (RF-D7)."""
        if 'stage_id' in vals and 'pb_decide_flag' not in vals:
            stage_id = as_id(vals.get('stage_id'))
            moving = self.filtered(
                lambda a: a.pb_decide_flag and a.stage_id.id != stage_id)
            res = super().write(vals)
            if moving:
                super(HiringApplicantDecide, moving.sudo()).write(
                    {'pb_decide_flag': False})
            return res
        return super().write(vals)


class HiringRequisitionOpening(models.Model):
    _inherit = 'pb.hiring.requisition'

    def _pb_stamp_opened(self):
        missing = self.filtered(lambda r: r.state == 'open' and not r.opened_on)
        if missing:
            missing.sudo().write({'opened_on': fields.Date.context_today(self)})

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        records._pb_stamp_opened()
        return records

    def write(self, vals):
        res = super().write(vals)
        if vals.get('state') == 'open':
            self._pb_stamp_opened()
        return res


class PbHiringRfitRules(models.AbstractModel):
    _inherit = 'pb.hiring'

    @api.model
    def _row(self, req):
        row = super()._row(req)
        try:
            rec = req.sudo()
            row['no_recruiter'] = bool(
                not rec.recruiter_id and rec.state != 'closed'
                and (rec.state == 'open'
                     or rec.request_state in ('sent_in', 'hr_ok', 'agreed')))
        except Exception:               # noqa: BLE001 — a chip is a courtesy
            _logger.info('pb_hiring: no recruiter flag for %s', req.id,
                         exc_info=True)
        return row

    # ------------------------------------------------ G: referral claims
    @api.model
    def _pb_referral_line(self, app):
        rows = app.sudo().pb_referral_ids.sorted('id')
        if not rows:
            return ''
        credited = rows.filtered('credit')[:1] or rows[:1]
        line = _("Referred by %s (credit)", credited.employee_id.name or '')
        others = []
        for r in rows - credited:
            day = fields.Date.to_string(r.submitted_on.date()) if r.submitted_on else ''
            others.append(_("%(who)s, %(day)s", who=r.employee_id.name or '', day=day))
        if others:
            line += ' · ' + _("also %s", '; '.join(others))
        return line

    @api.model
    def get_candidate(self, applicant_id):
        res = super().get_candidate(applicant_id)
        try:
            app = self.env['hr.applicant'].sudo().with_context(
                active_test=False).browse(as_id(res.get('id'))).exists()
            if app:
                res['referral_line'] = self._pb_referral_line(app)
                res['referral_claims'] = [{
                    'id': r.id, 'by': r.employee_id.name or '',
                    'credit': bool(r.credit), 'later': bool(r.is_later_claim),
                    'on': str(r.submitted_on or '')}
                    for r in app.pb_referral_ids.sorted('id')]
                res['can_move_credit'] = bool(
                    self.env.user.has_group(GROUP_MANAGER)
                    and len(app.pb_referral_ids) > 1)
        except Exception:               # noqa: BLE001 — a line is a courtesy
            _logger.info('pb_hiring: no referral line for %s', applicant_id,
                         exc_info=True)
        return res

    def _act_referral_credit(self, payload):
        """The talent lead moves the referral credit to another claim, and
        says why; the candidate's story keeps who and why."""
        if not self.env.user.has_group(GROUP_MANAGER):
            raise AccessError(_("Moving the referral credit is for the talent "
                                "lead."))
        Referral = self.env['pb.hiring.referral'].sudo()
        ref = Referral.browse(as_id(payload.get('referral_id'))).exists()
        if not ref or not ref.applicant_id:
            raise UserError(_("That referral is no longer there."))
        reason = (payload.get('reason') or '').strip()
        if not reason:
            raise UserError(_("Say why the credit moves. It is kept with the "
                              "candidate."))
        claims = Referral.search([('applicant_id', '=', ref.applicant_id.id),
                                  ('requisition_id', '=', ref.requisition_id.id)])
        was = claims.filtered('credit')[:1]
        if was == ref:
            return {'id': ref.id, 'note': _("%s already has the credit.",
                                            ref.employee_id.name or '')}
        claims.write({'credit': False})
        ref.write({'credit': True})
        ref.applicant_id.message_post(body=_(
            "Referral credit moved to %(to)s (was %(was)s) by %(by)s: %(why)s",
            to=ref.employee_id.name or '', was=was.employee_id.name or _('nobody'),
            by=self.env.user.name or '', why=reason))
        return {'id': ref.id, 'note': _("%s has the referral credit now.",
                                        ref.employee_id.name or '')}

    # ------------------------------------------------ H: finalist flags
    def _act_finalist_decide(self, payload):
        res = super()._act_finalist_decide(payload)
        app = self.env['hr.applicant'].sudo().browse(
            as_id(res.get('applicant_id'))).exists()
        if not app:
            return res
        if payload.get('decision') == 'choose':
            others = self._finalist_apps(app.pb_requisition_id.sudo()).filtered(
                lambda a: a.id != app.id)
            others.write({'pb_decide_flag': True})
            n = len(others)
            res['flagged'] = n
            if n:
                res['note'] = (res.get('note') or '') + ' · ' + (
                    _("1 other finalist is waiting for your decision") if n == 1
                    else _("%s other finalists are waiting for your decision", n))
        elif app.pb_decide_flag:
            app.write({'pb_decide_flag': False})
        return res

    def _act_finalist_undo(self, payload):
        res = super()._act_finalist_undo(payload)
        if payload.get('decision') == 'choose':
            app = self.env['hr.applicant'].sudo().browse(
                as_id(payload.get('applicant_id'))).exists()
            req = app.pb_requisition_id if app else False
            if req:
                self.env['hr.applicant'].sudo().with_context(active_test=False).search([
                    ('pb_requisition_id', '=', req.id),
                    ('pb_decide_flag', '=', True)]).write({'pb_decide_flag': False})
        return res

    def _card(self, app, ivs, doc_count, req, now, today, can_recruit):
        card = super()._card(app, ivs, doc_count, req, now, today, can_recruit)
        try:
            if app.sudo().pb_decide_flag:
                chips = card.setdefault('chips', [])
                chips.insert(0, {'label': _('Decide'), 'tone': 'amber'})
                card['chips'] = chips[:2]
                card['decide'] = True
                flags = card.setdefault('flags', [])
                if 'waiting' not in flags:
                    flags.append('waiting')
        except Exception:               # noqa: BLE001 — a chip is a courtesy
            _logger.info('pb_hiring: no decide chip for %s', app.id, exc_info=True)
        return card

    @api.model
    def get_finalists(self, requisition_id):
        res = super().get_finalists(requisition_id)
        try:
            flagged = set(self.env['hr.applicant'].sudo().browse(
                [c['id'] for c in res.get('candidates', [])]).filtered(
                    'pb_decide_flag').ids)
            for c in res.get('candidates', []):
                c['decide'] = c['id'] in flagged
        except Exception:               # noqa: BLE001
            _logger.info('pb_hiring: no decide flags on %s', requisition_id,
                         exc_info=True)
        return res
