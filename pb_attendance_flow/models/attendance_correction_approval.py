# -*- coding: utf-8 -*-
"""Fixing a punch is a request like any other — and a five-minute fix need not be.

WHAT WAS TRUE BEFORE. One rung: an attendance officer, or the person's own
line manager, said yes and the punch was corrected. Every correction cost the
same attention, whether it moved a clock-out by four minutes or invented a
whole shift.

WHAT IS TRUE NOW. The default route is "Their manager", and it carries the
condition the old ladder could not express: a correction worth **fifteen
minutes or more** goes to somebody, and a smaller one is applied at once and
recorded. A business that wants every minute checked deletes the condition; a
business that wants none sets the whole process to "No approval needed".

TIMESHEETS stage 1, fix round 1 (owner, 18 Dec 2026). Two changes, both in
THIS process's own adapter hooks; the engine and its conflict rule are
untouched:

* AN ADDED CLOCK-OUT COUNTS THE TIME IT ADDS. Adding a clock-out to a punch
  that had none used to measure 0 minutes, so the "small fix" condition
  applied it at once for anybody, the person's own day included. It now
  measures the new clock-out minus the punch's clock-in; a new punch with a
  clock-in and no clock-out measures the time from that clock-in until now (at
  most a day). `_correction_minutes` is the one fact the route reads, so every
  door that files a fix (the exception row, the composer, My team >
  Attendance, the portal, the backend form) is closed together.
* A MANAGER'S FIX GOES TO HR. The default route's one step used to be "Their
  manager". When the manager is the person who sent the fix in (a line
  manager fixing a direct report), the independence rule refused them and
  nobody else was named: the fix sat "Stuck" for ever. The step is now an
  adapter step (`who.mode = 'adapter'`, slot `manager_or_hr`): the record
  names the person's manager when that manager may decide, and otherwise
  everybody with HR or payroll rights except the person who sent it in and
  the person whose day it is. Any one of them decides. A company whose route
  is still exactly the old default gets the new one on upgrade
  (`upgrade_default_route`); a route a company has changed is left alone.

TIMESHEETS stage 1, fix round 2 (owner, 18 Dec 2026): A FIX TO YOUR OWN DAY
ALWAYS WAITS, however small. "Own day" = the person who filed or sent the fix
is the person whose day it is (`_fix_own_day`). The definition language has one
"only when" rule per step and no OR, so the adapter offers the combined fact
`needs_check` ("their own day, or 15 minutes or more") and the default step's
rule reads it. `minutes` and `own_day` stay offered on their own, so a company
can still build its own rule. The small-fix rule stays for fixes made for
somebody else. The old default and the fix-round-1 default both get the new
step on upgrade, in the language the company's route was written in; an edited
route is left alone and logged. Fixes already stuck because nobody could be
named are moved to the new route with the engine's own `move_to_published`
(the documented "nobody decided yet" door); see `reseat_stuck_fixes`.

THE PUNCH IS CORRECTED AT THE END OF THE ROUTE, NOT AT THE FIRST YES. The old
Approve button applied the correction and then advanced the chain, which was
right when the chain was one rung long. Under a route of three it would have
written the punch on the first approver's press (ledger AM81), so the apply
moves to `_approval_apply` — the one thing the engine calls when the WHOLE
route has said yes.
"""

import json
import logging

from odoo import SUPERUSER_ID, _, api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tools.translate import code_translations

from odoo.addons.biz_approval_workflow.models import definition as D
from odoo.addons.biz_approval_workflow.models.chain_shim import (
    manager_step, register_chain, route,
)

_logger = logging.getLogger(__name__)

CORRECTION_PROCESS_KEY = 'correction'

#: Under this, a correction is applied as soon as it is filed and recorded.
SMALL_CORRECTION_MINUTES = 15

#: The adapter slot of the default route's one step: the person's manager,
#: or HR when the manager cannot decide (they sent it in, or there is none).
MANAGER_OR_HR_SLOT = 'manager_or_hr'

#: Who counts as "HR" for that slot: the cockpit's officer groups, the same
#: people who may save a fix on the exception row and see it applied at once.
HR_APPROVER_GROUPS = ('hr_attendance.group_hr_attendance_officer',
                      'hr_attendance.group_hr_attendance_manager',
                      'om_hr_payroll.group_hr_payroll_manager',
                      'hr.group_hr_manager')
#: The last resort, only when none of the groups above exists on the database
#: (the same idea as `_OFFICER_LAST_RESORT` in attendance_correction.py).
HR_APPROVER_LAST_RESORT = ('hr.group_hr_user',)

#: An open punch added with no clock-out counts at most this much.
_OPEN_PUNCH_CAP_MINUTES = 24 * 60

_OLD_BINDING_NOTE = ('Anything worth a quarter of an hour or more goes to the '
                     'person\'s manager; a smaller fix is applied at once and '
                     'recorded.')
_ROUND1_BINDING_NOTE = ('Anything worth a quarter of an hour or more goes to '
                        'the person\'s manager, or to HR when the manager sent '
                        'it in; a smaller fix is applied at once and recorded.')
_NEW_BINDING_NOTE = ('A fix to your own day always waits, however small. '
                     'Anything worth a quarter of an hour or more goes to the '
                     'person\'s manager, or to HR when the manager sent it in; '
                     'a smaller fix for someone else is applied at once and '
                     'recorded.')

#: the step title and "who" label of the default route, in English (the
#: upgrade writes them in the route's own language, see `_route_words`)
_STEP_TITLE = 'Their manager, or HR'
_STEP_LABEL = 'Their manager, or HR when the manager sent it in'
_OLD_STEP_TITLE = 'Their manager'


def _minutes_condition():
    return {'fact': 'minutes', 'op': 'gte', 'value': SMALL_CORRECTION_MINUTES}


def _route_condition():
    """Own day, or 15 minutes or more (one fact: the definition language has
    no OR; see `_chain_facts`)."""
    return {'fact': 'needs_check', 'op': 'eq', 'value': True}


def old_default_definition():
    """The default route as shipped from 1.1.0 to 1.5.0 (kept to recognise it)."""
    return route(manager_step(_OLD_STEP_TITLE, condition=_minutes_condition()))


def _adapter_route(condition, title=None, label=None):
    return route({
        'key': 'mgr', 'kind': 'approve',
        'title': title or _STEP_TITLE,
        'who': {'mode': 'adapter', 'slot': MANAGER_OR_HR_SLOT,
                'label': label or _STEP_LABEL},
        'min_amount': 0,
        'condition': condition,
    })


def round1_default_definition():
    """The default route of 1.6.0 (fix round 1; kept to recognise it): the
    manager or else HR, small fixes applied at once even on your own day."""
    return _adapter_route(_minutes_condition())


def default_definition(title=None, label=None):
    """The default route from 1.7.0: one step, the manager or else HR, asked
    for every fix to your own day and every fix of 15 minutes or more."""
    return _adapter_route(_route_condition(), title, label)


def _shape(definition):
    """A definition with the things a company cannot have chosen folded away:
    the step titles and "who" labels (compared separately, they may be
    translated) and a missing `to_role` in the late block (older routes do
    not carry it)."""
    d = D.normalise(definition)
    titles = [step.pop('title', '') for step in d['steps']]
    labels = [(step.get('who') or {}).pop('label', '') for step in d['steps']]
    d['safeguards']['late'].setdefault('to_role', None)
    return json.dumps(d, sort_keys=True), titles, labels

register_chain(
    'hr.attendance.correction', CORRECTION_PROCESS_KEY,
    submit_state='submitted',
    driven=('approved',),
    date_field='date',
)


class HrAttendanceCorrectionApproval(models.Model):
    _inherit = 'hr.attendance.correction'

    _approval_process_key = CORRECTION_PROCESS_KEY

    # ------------------------------------------------------------ the facts
    def _correction_minutes(self):
        """How much time this correction moves, in minutes.

        The one number a business actually wants to condition on: a punch four
        minutes out is a typo, and two hours is a claim.
        """
        self.ensure_one()
        # sudo: the engine asks this under the APPROVER's rights (a line
        # manager has no read right on a report's punches); it is one number
        punch = self.attendance_id.sudo()
        if self.correction_type == 'delete':
            if punch and punch.check_in and punch.check_out:
                return int((punch.check_out - punch.check_in)
                           .total_seconds() // 60)
            return 0
        if self.correction_type == 'create':
            if self.new_check_in and self.new_check_out:
                return int((self.new_check_out - self.new_check_in)
                           .total_seconds() // 60)
            if self.new_check_in:
                # an open punch: it adds the time from its clock-in until now,
                # and keeps adding until someone closes it (at most a day)
                open_for = fields.Datetime.now() - self.new_check_in
                return max(0, min(_OPEN_PUNCH_CAP_MINUTES,
                                  int(open_for.total_seconds() // 60)))
            return 0
        minutes = 0
        if self.new_check_in and punch and punch.check_in:
            minutes += abs(int((self.new_check_in - punch.check_in)
                               .total_seconds() // 60))
        if self.new_check_out and punch and punch.check_out:
            minutes += abs(int((self.new_check_out - punch.check_out)
                               .total_seconds() // 60))
        elif self.new_check_out and punch:
            # TIMESHEETS S1 fix round: a clock-out ADDED to an open punch adds
            # every minute from the clock-in to it. It used to count 0, which
            # let the "small fix" rule apply it at once for anybody.
            start = self.new_check_in or punch.check_in
            if start:
                minutes += max(0, int((self.new_check_out - start)
                                      .total_seconds() // 60))
        return minutes

    def _fix_own_day(self):
        """Is this a fix to the sender's OWN day? True when the person whose
        day it is filed it or sent it in (owner, 18 Dec 2026: such a fix
        always waits, however small).

        Who sent it: the filer, the user acting now (the engine reads the
        facts at submit, as the sender; anyone else acting later is an
        approver, and the person whose day it is can never be one), and the
        sender of the latest request. Every one of them can only ever make
        the answer "yes", never hide an own-day fix."""
        self.ensure_one()
        rec = self.sudo()
        subject = rec.employee_id.user_id
        if not subject:
            return False
        senders = {rec.create_uid.id}
        if self.env.uid != SUPERUSER_ID:
            senders.add(self.env.uid)
        if rec.id:
            request = self.env['biz.approval.request'].sudo().search([
                ('res_model', '=', self._name), ('res_id', '=', rec.id)],
                order='id desc', limit=1)
            senders.add(request.submitter_uid.id)
        return subject.id in senders

    def _approval_title(self, request):
        return self._chain_title()

    def _chain_title(self):
        self.ensure_one()
        day = self.env['pb.attendance.flow']._day_label(self.date) \
            if self.date else ''
        return _("Attendance fix · %(who)s · %(day)s",
                 who=self.employee_id.name or '', day=day)

    def _chain_facts(self):
        self.ensure_one()
        minutes = self._correction_minutes()
        own_day = self._fix_own_day()
        return {
            'minutes': {'value': minutes, 'unit': _('minutes')},
            'own_day': {'value': own_day, 'unit': ''},
            'needs_check': {
                'value': bool(own_day or minutes >= SMALL_CORRECTION_MINUTES),
                'unit': ''},
            'correction_type': {'value': self.correction_type or '',
                                'unit': ''},
            'from_exception': {'value': bool(self.exception_kind), 'unit': ''},
            # TIMESHEETS S3: the inbox says WHO raised it, not "the system"
            'raised_by': {'value': self._fix_raised_by(), 'unit': ''},
        }

    def _fix_raised_by(self):
        """The name of whoever filed this fix: a person, or "The system"
        when no person did (an automatic job)."""
        self.ensure_one()
        user = self.sudo().create_uid
        if not user or user.id == SUPERUSER_ID or user._is_public():
            return _('The system')
        employee = user.employee_id if 'employee_id' in user._fields else False
        return (employee.name if employee else '') or user.name or _('The system')

    @api.model
    def _chain_fact_specs(self):
        return {
            'minutes': {'type': 'int', 'label': _('Minutes being changed')},
            'own_day': {'type': 'bool',
                        'label': _('A fix to their own day')},
            # steers the default route; the person deciding sees `own_day`
            # and `minutes` instead
            'needs_check': {'type': 'bool', 'internal': True,
                            'label': _('Their own day, or 15 minutes or more')},
            'correction_type': {'type': 'selection',
                                'label': _('What kind of fix')},
            # TIMESHEETS S3: true words. Every fix started from a row on the
            # Exceptions list carries a kind, whoever typed it; it steers the
            # route only, and the person deciding sees `raised_by` instead.
            'from_exception': {'type': 'bool', 'internal': True,
                               'label': _('Started from the Exceptions list')},
            'raised_by': {'type': 'char', 'label': _('Raised by')},
        }

    def _approval_context(self):
        """The engine words a step's "only when" rule with these labels
        ("Included: Their own day, or 15 minutes or more is yes"), never the
        fact's key."""
        ctx = super()._approval_context()
        ctx.setdefault('fact_labels', {
            key: (spec or {}).get('label') or key
            for key, spec in self._chain_fact_specs().items()})
        return ctx

    def _chain_kind_key(self):
        self.ensure_one()
        return self.correction_type or 'any'

    @api.model
    def _chain_kinds(self):
        return [{'key': 'create', 'label': _('A missing punch')},
                {'key': 'adjust', 'label': _('A time to move')},
                {'key': 'delete', 'label': _('A punch to remove')}]

    @api.model
    def _approval_capabilities(self):
        caps = dict(super()._approval_capabilities())
        caps['slots'] = dict(caps.get('slots') or {}, **{
            MANAGER_OR_HR_SLOT: {'label': _('Their manager, or HR when the '
                                            'manager sent it in')},
        })
        return caps

    # ------------------------------------------ who decides: manager or HR
    def _fix_conflict_uids(self):
        """The people who may never decide this fix: whoever filed it, whoever
        sent it in, and the person whose day it is."""
        self.ensure_one()
        rec = self.sudo()
        uids = {rec.create_uid.id, rec.employee_id.user_id.id}
        request = self.env['biz.approval.request'].sudo().search([
            ('res_model', '=', self._name), ('res_id', '=', self.id)],
            order='id desc', limit=1)
        if request:
            uids.add(request.submitter_uid.id)
        uids.discard(False)
        uids.discard(SUPERUSER_ID)
        return uids

    @api.model
    def _hr_approver_users(self, company, exclude=()):
        """Everybody with HR or payroll rights in `company`, minus `exclude`."""
        Users = self.env['res.users'].sudo()
        users = Users.browse()

        def members(xmlids):
            found, any_group = Users.browse(), False
            for xmlid in xmlids:
                group = self.env.ref(xmlid, raise_if_not_found=False)
                if group:
                    any_group = True
                    found |= group.sudo().all_user_ids
            return found, any_group

        users, any_group = members(HR_APPROVER_GROUPS)
        if not any_group:
            users, _any = members(HR_APPROVER_LAST_RESORT)
        exclude = set(exclude or ())
        return users.filtered(
            lambda u: u.active and not u.share and u.id != SUPERUSER_ID
            and u.id not in exclude
            and u._can_hold_approval_seat(company)).sorted('id')

    def _fix_manager_can_decide(self, company, blocked):
        self.ensure_one()
        mgr = self.sudo().employee_id.parent_id.user_id
        if mgr and mgr.id not in blocked and mgr.active \
                and mgr._can_hold_approval_seat(company):
            return mgr
        return self.env['res.users']

    def _approval_policy_slot(self, slot, ctx):
        if (slot or '').split(':', 1)[0] != MANAGER_OR_HR_SLOT:
            return self._approval_slot_uids(slot)
        rules = ctx['approval_rules']
        blocked = set() if rules['prepared'] else (
            set(ctx.get('maker_uids') or []) | {ctx.get('submitter_uid')}) - set(rules['exceptions'])
        if not rules['personal']:
            blocked.update(ctx.get('subject_uids') or [])
        company = self._chain_company()
        mgr = self._fix_manager_can_decide(company, blocked)
        return mgr.ids or self._hr_approver_users(company, blocked).ids

    def _approval_slot_uids(self, slot):
        """`manager_or_hr`: the person's manager when the manager may decide;
        otherwise HR (never the person who sent it in, never the person whose
        day it is). Any one of the HR people decides."""
        self.ensure_one()
        if (slot or '').split(':', 1)[0] != MANAGER_OR_HR_SLOT:
            return super()._approval_slot_uids(slot)
        company = self._chain_company()
        blocked = self._fix_conflict_uids()
        mgr = self._fix_manager_can_decide(company, blocked)
        if mgr:
            return mgr.ids
        return self._hr_approver_users(company, blocked).ids

    def _approval_slot_missing_reason(self, slot):
        self.ensure_one()
        if (slot or '').split(':', 1)[0] != MANAGER_OR_HR_SLOT:
            return super()._approval_slot_missing_reason(slot)
        return _("Nobody else in HR or payroll can approve this fix. Ask your "
                 "administrator to give one more person HR or payroll rights.")

    def _fix_waiting_on_hr(self, request=None):
        """Is the open step of this fix the default route's step, sitting with
        HR rather than with the person's manager? Then the screen says "HR"
        instead of listing every HR name."""
        self.ensure_one()
        request = (request or self.sudo().approval_request_id).sudo()
        if not request or request.state not in ('pending', 'blocked'):
            return False
        step = request.step_ids.filtered(
            lambda s: s.status == 'active').sorted('sequence')[:1]
        if not step:
            return False
        steps = D.normalise(request.version_id.definition)['steps']
        spec = next((s for s in steps if s.get('key') == step.key), None)
        who = (spec or {}).get('who') or {}
        if who.get('mode') != 'adapter' \
                or (who.get('slot') or '').split(':', 1)[0] != MANAGER_OR_HR_SLOT:
            return False
        mgr = self.sudo().employee_id.parent_id.user_id
        seated = step.seat_ids.mapped('user_id')
        return bool(seated) and seated != mgr

    @api.model
    def _short_names(self, names, most=3):
        """'Ann, Bao, Chi +2 more' — at most three names (TIMESHEETS S3)."""
        names = [n for n in names if n]
        if len(names) <= most:
            return ', '.join(names)
        return _('%(names)s +%(count)s more',
                 names=', '.join(names[:most]), count=len(names) - most)

    def _approval_widget_payload(self, steps):
        """The stepper names at most three people on a step (S3): a fix that
        sits with HR can have a long list of HR people."""
        payload = super()._approval_widget_payload(steps)
        request = self.approval_request_id if self._chain_spec() else None
        if not request or not payload:
            return payload
        data = json.loads(payload)
        names = {'step:%s' % step.key: sorted({seat.acting_user_id.name or ''
                                               for seat in step.seat_ids})
                 for step in request.sudo().step_ids}
        for row in data.get('steps') or []:
            if row.get('state') in names:
                row['group_label'] = self._short_names(names[row['state']])
        return json.dumps(data)

    def _fix_waiting_label(self, request=None):
        """Who a waiting fix waits for, in screen words: "HR", or the names."""
        self.ensure_one()
        request = (request or self.sudo().approval_request_id).sudo()
        if self._fix_waiting_on_hr(request):
            return _("HR")
        step = request.step_ids.filtered(
            lambda s: s.status == 'active').sorted('sequence')[:1] \
            if request else request
        if not step:
            return ''
        return self._short_names(sorted({s.acting_user_id.name for s in step.seat_ids
                                         if s.status == 'open' and s.acting_user_id}))

    def _fix_review_times(self):
        """The day and times a reviewer reads, in the person's own zone (the
        one helper, `_pb_local_tz`): {'day': 'Mon 14 Dec', 'zone': 'Ho Chi
        Minh City time (GMT+7)', 'rows': [{'label', 'was', 'now'}]}. Never a
        stored UTC value, never seconds (fix round 2, check 2 finding 1)."""
        self.ensure_one()
        from .attendance_fix import clock_label
        Flow = self.env['pb.attendance.flow']
        rec = self.sudo()
        tzinfo = self.env['hr.attendance']._pb_local_tz(rec.employee_id)

        def label(value):
            if not value:
                return ''
            local = Flow._local(tzinfo, value)
            text = clock_label(local.hour * 60 + local.minute)
            if rec.date and local.date() != rec.date:
                text = '%s, %s' % (text, Flow._day_label(local.date()))
            return text

        punch = rec.attendance_id
        # "was" only while the fix waits: once applied the punch IS the fix
        show_was = rec.state in ('draft', 'submitted') and punch
        rows = []
        if rec.correction_type == 'delete':
            rows.append({'label': _('Clock in'),
                         'was': label(punch.check_in) if punch else '',
                         'now': _('Removed')})
            rows.append({'label': _('Clock out'),
                         'was': label(punch.check_out) if punch else '',
                         'now': _('Removed')})
        else:
            for name, new, old in (
                    (_('Clock in'), rec.new_check_in,
                     punch.check_in if show_was else False),
                    (_('Clock out'), rec.new_check_out,
                     punch.check_out if show_was else False)):
                if not new and not old:
                    continue
                rows.append({'label': name, 'was': label(old),
                             'now': label(new) or label(old)})
        return {
            'day': Flow._day_label(rec.date) if rec.date else '',
            'zone': Flow._zone_label(tzinfo, rec.date),
            'rows': rows,
        }

    def _approval_detail(self, request):
        self.ensure_one()
        times = self._fix_review_times()
        chips = [{'label': _('Day'), 'value': times['day']},
                 {'label': _('Minutes'),
                  'value': str(self._correction_minutes())}]
        for row in times['rows']:
            value = row['now']
            if row['was'] and row['was'] != row['now']:
                value = '%s → %s' % (row['was'], row['now'])
            chips.append({'label': row['label'], 'value': value})
        chips.append({'label': _('Time zone'), 'value': times['zone']})
        return {'title': _('The fix'), 'columns': [], 'rows': [],
                'chips': chips, 'note': (self.reason or '')[:240]}

    def _chain_revision_values(self):
        """The times are the thing being agreed."""
        self.ensure_one()
        return {
            'employee': self.employee_id.id,
            'day': str(self.date or ''),
            'kind': self.correction_type or '',
            'punch': self.attendance_id.id,
            'check_in': str(self.new_check_in or ''),
            'check_out': str(self.new_check_out or ''),
        }

    # ------------------------------------------------------- the one button
    def action_approve(self):
        """One press = one decision on the live route (or the old ladder)."""
        managed = self.filtered(
            lambda r: r._chain_spec() and r._engine_managed()
            and r._chain_open_request())
        for rec in managed:
            rec._chain_decide('approve')
        rest = self - managed
        if rest:
            return super(HrAttendanceCorrectionApproval, rest).action_approve()
        return True

    def _approval_apply(self, request):
        """The punch is written once, when the whole route has said yes."""
        self.ensure_one()
        if self.state == 'approved':
            return True
        try:
            with self.env.cr.savepoint():
                self._apply()
        except (ValidationError, UserError, AccessError) as exc:
            reason = (exc.args and exc.args[0]) or str(exc)
            # Deliberately raised rather than written: the engine runs this
            # inside its own savepoint, so anything written here would be
            # rolled back with the exception. The request keeps the approval
            # and says, in the approver's own inbox, why it could not be
            # carried out — which is the honest end of this path.
            raise UserError(_(
                "This fix was approved, but it could not be saved: %s",
                reason))
        return super()._approval_apply(request)

    # ------------------------------------------------------------- the seed
    @api.model
    def _approval_seed_default(self, company):
        return self.env['biz.approval.seed'].lay(
            company, CORRECTION_PROCESS_KEY, 'Attendance corrections',
            default_definition(
                _('Their manager, or HR'),
                _('Their manager, or HR when the manager sent it in')),
            binding_note=_NEW_BINDING_NOTE,
            model_name='hr.attendance.correction',
            reason='Set up when attendance approvals were switched on')

    # ------------------------------------------- the upgrade (1.6.0, 1.7.0)
    @api.model
    def _code_translation(self, source, lang):
        """`source` in `lang` from this module's (or the engine's) own
        translations, or None."""
        for module in ('pb_attendance_flow', 'biz_approval_workflow'):
            try:
                found = code_translations.get_python_translations(
                    module, lang).get(source)
            except Exception:   # noqa: BLE001 — a missing file is no title
                found = None
            if found:
                return found
        return None

    @api.model
    def _route_langs(self):
        return self.env['res.lang'].sudo().search([]).mapped('code')

    @api.model
    def _known_words(self, *sources):
        """`sources` in English and in every language installed here: the
        seed wrote the step words in the language of whoever laid it."""
        words = set(sources)
        for lang in self._route_langs():
            for source in sources:
                found = self._code_translation(source, lang)
                if found:
                    words.add(found)
        return words

    @api.model
    def _old_route_titles(self):
        """'Their manager' in every language installed here."""
        return self._known_words(_OLD_STEP_TITLE)

    @api.model
    def _route_words(self, company, titles):
        """(title, label) for the new step, in the language the company's
        route was written in (its old step title), else the company's own
        language, where a translation exists; else English."""
        langs = [lang for lang in self._route_langs() if lang != 'en_US']
        chosen = None
        for lang in langs:
            words = {self._code_translation(_OLD_STEP_TITLE, lang),
                     self._code_translation(_STEP_TITLE, lang)}
            words.discard(None)
            if words & set(titles):
                chosen = lang
                break
        if not chosen:
            partner_lang = company.sudo().partner_id.lang
            if partner_lang in langs:
                chosen = partner_lang
        if not chosen:
            return _STEP_TITLE, _STEP_LABEL
        return (self._code_translation(_STEP_TITLE, chosen) or _STEP_TITLE,
                self._code_translation(_STEP_LABEL, chosen) or _STEP_LABEL)

    @api.model
    def _upgrade_default_route(self, company):
        """Give `company` the new default route if its route is still exactly
        a shipped default: the old one ("Their manager", 1.1.0-1.5.0) or the
        fix-round-1 one ("Their manager, or HR" with the plain 15-minute
        rule, 1.6.0). Returns 'changed', 'edited' (left alone: the company
        changed it), 'current' (already new) or 'none' (no route).

        A published revision is never edited in place (requests in flight keep
        the rules they were given): a NEW revision is validated and published,
        the way a person would do it on the approvals screen. Its step words
        are in the route's own language (`_route_words`).
        """
        process = self.env['biz.approval.process']._by_key(
            CORRECTION_PROCESS_KEY)
        if not process:
            return 'none'
        Workflow = self.env['biz.approval.workflow'].sudo()
        workflow = Workflow.search([('company_id', '=', company.id),
                                    ('process_id', '=', process.id),
                                    ('managed_by', '=', False)], limit=1)
        version = workflow.published_version_id if workflow else None
        if not version:
            return 'none'
        shape, titles, labels = _shape(version.definition)
        if shape == _shape(default_definition())[0]:
            return 'current'
        old = shape == _shape(old_default_definition())[0] \
            and set(titles) <= self._old_route_titles()
        round1 = shape == _shape(round1_default_definition())[0] \
            and set(titles) <= self._known_words(_STEP_TITLE) \
            and set(labels) <= self._known_words(_STEP_LABEL)
        if not (old or round1):
            _logger.info(
                'pb_attendance_flow 1.7.0: "%s" of %s is not the shipped '
                'default any more, so it was left alone. A fix there still '
                'follows that route.', workflow.name, company.name)
            return 'edited'
        title, label = self._route_words(company, titles)
        Version = self.env['biz.approval.workflow.version'].sudo()
        Seed = self.env['biz.approval.seed']
        publisher = Seed.publisher_for(company)
        draft = Version.create({
            'workflow_id': workflow.id,
            'revision': max(workflow.version_ids.mapped('revision') or [0]) + 1,
            'status': 'draft',
            'definition': default_definition(title, label),
        })
        engine = self.env['biz.approval.engine'].with_user(publisher).sudo() \
            .with_context(approval_skip_coverage=True)
        checks = engine.validate_for_publish(draft.id)
        if checks['errors']:
            _logger.warning(
                'pb_attendance_flow 1.7.0: the new default route for %s was '
                'refused: %s', company.name,
                [e['code'] for e in checks['errors']])
            draft.unlink()
            return 'none'
        engine.publish(
            draft.id, draft.draft_revision, None,
            'A fix to your own day always waits; a manager\'s own fix for '
            'their team goes to HR',
            [w['code'] for w in checks['warnings']])
        bindings = self.env['biz.approval.binding'].sudo().search([
            ('company_id', '=', company.id), ('process_id', '=', process.id),
            ('workflow_id', '=', workflow.id),
            ('note', 'in', [_OLD_BINDING_NOTE, _ROUND1_BINDING_NOTE])])
        bindings.write({'note': _NEW_BINDING_NOTE})
        return 'changed'


def upgrade_default_routes(env):
    """Every company: the new default route where a shipped one is untouched."""
    out = {}
    Corr = env['hr.attendance.correction']
    for company in env['res.company'].sudo().search([], order='id'):
        try:
            with env.cr.savepoint():
                out[company.id] = Corr._upgrade_default_route(company)
        except Exception:       # noqa: BLE001 — an upgrade must not die here
            _logger.exception('pb_attendance_flow: the route of %s could '
                              'not be upgraded', company.name)
            out[company.id] = 'error'
    _logger.info('pb_attendance_flow: correction routes %s', out)
    return out


def reseat_stuck_fixes(env):
    """Fixes already "Stuck" before the upgrade, two kinds:

    * BLOCKED: nobody could be named at all (for example "their manager" on
      a person with no manager). These move to the company's published route
      through the engine's own documented door, `move_to_published`: only a
      request nobody has decided or opened yet, only while its details are
      unchanged, all or nothing per request.
    * SENDER ONLY: the request is open, but the only seat is the person who
      sent it in (a line manager's own fix for a report on the old "Their
      manager" route). The engine has no documented door that re-seats an
      open request without someone choosing the new person, so these are
      left exactly as they were and counted in the log: the sender withdraws
      and sends them again.

    Returns {'moved': n, 'left': n, 'sender_only': n}."""
    out = {'moved': 0, 'left': 0, 'sender_only': 0}
    process = env['biz.approval.process']._by_key(CORRECTION_PROCESS_KEY)
    if not process:
        return out
    Request = env['biz.approval.request'].sudo()
    engine = env['biz.approval.engine'].sudo()
    for request in Request.search([('process_id', '=', process.id),
                                   ('state', '=', 'blocked')], order='id'):
        try:
            with env.cr.savepoint():
                target = engine._new_route(request)
                if not target:
                    out['left'] += 1
                    continue
                engine.move_to_published(request.id, target[1].id)
                out['moved'] += 1
        except Exception as exc:    # noqa: BLE001 — one must not stop all
            env.invalidate_all()
            _logger.info('pb_attendance_flow: stuck fix request %s was left '
                         'as it was: %s', request.id, exc)
            out['left'] += 1
    for request in Request.search([('process_id', '=', process.id),
                                   ('state', '=', 'pending')]):
        step = request.step_ids.filtered(lambda s: s.status == 'active')[:1]
        seats = step.seat_ids.filtered(lambda s: s.status == 'open')
        senders = set(request.maker_user_ids.ids) | {request.submitter_uid.id}
        if seats and set(seats.mapped('acting_user_id').ids) <= senders:
            out['sender_only'] += 1
    _logger.info('pb_attendance_flow: stuck fixes moved to the new route %s',
                 out)
    return out


def seed_all(env):
    done = 0
    for company in env['res.company'].sudo().search([], order='id'):
        try:
            if env['hr.attendance.correction']._approval_seed_default(company):
                done += 1
        except Exception:       # noqa: BLE001 — an upgrade must not die here
            _logger.exception('pb_attendance_flow: %s has no correction route',
                              company.name)
    return done
