# Part of Payobook. See LICENSE file for full copyright and licensing details.
"""TIMESHEETS stage 1 — fix a missing clock time on the exception row.

Owner decisions (18 Dec 2026), and where each one lives:

* A missing clock time is fixed ON THE ROW: pick the time(s), Save times.
  ``pb.attendance.flow.fix_times`` takes one or many rows; each row runs in its
  own savepoint, so one bad row never fails the others.
* A fix saved by HR or payroll (the cockpit's ``_is_officer`` groups) applies
  at once and the punch is stamped ``pb_entry_source='correction'`` (the
  existing "edited by hand" marker). That is ``_apply_direct`` below: a NEW,
  explicit, underscore-private method that re-checks its own conditions. It
  never opens or fakes an approval request, and ``_approval_can``, the engine
  conflict rule and every approval route are untouched.
* Everyone else allowed to file (the existing record rules: own day and direct
  reports) goes through the existing path: create + ``action_submit``. Whatever
  the company's published route then does is what happens. Since the fix
  round (owner, 18 Dec 2026) an added clock-out counts the time it adds, and
  the default route sends a manager's own fix to HR
  (attendance_correction_approval.py).
* Nobody applies a fix to their OWN day, whatever their groups.
* Every fix can be undone for ten minutes by the person who made it
  (``undo_fix``): an applied fix puts the punch back exactly as it was; a
  waiting fix is withdrawn with the module's existing verbs. The screen lists
  the caller's own fixes still inside that window (``recent_fixes``), so Undo
  outlives the toast and a reload.

ONE zone helper for display and for turning picked wall-clock times into stored
times: ``hr.attendance._pb_local_tz`` (pb_hr_workforce), the helper the
correction's own day check (``_check_coherent`` → ``_pb_local_day``) and the
CLOSE lock already use — employee tz → company calendar tz → UTC.
"""

import logging
import re
from datetime import datetime, time, timedelta

import pytz
from babel.core import get_global
from babel.dates import format_date as babel_format_date
from babel.dates import get_timezone_location

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tools.misc import babel_locale_parse

from .hr_attendance import PB_ATT_CORRECTION_CTX, _CORR_TOKEN

_logger = logging.getLogger(__name__)

#: the exception kinds the row can fix in this stage
FIX_KINDS = ('missing_punch', 'missing_checkout')

#: the reason picked on the row (stored code + the label copied into `reason`)
FIX_REASONS = [
    ('forgot', 'Forgot to clock'),
    ('clock_fault', 'Time clock was not working'),
    ('off_site', 'Worked away from site'),
    ('other', 'Other'),
]

#: how long the person who saved a fix may take it back
UNDO_MINUTES = 10

#: most rows one save may carry (the feed's own cohort cap)
MAX_FIX_ITEMS = 400

#: the longest stretch of days one shared read of a save covers; items far
#: apart are read in separate windows (a crafted call cannot make it scan years)
FIX_SCAN_DAYS = 31

# The bookkeeping a fix carries. Written ONLY by this file's own methods, which
# set this context key to this object; a JSON-RPC client can send any key but
# never this identity (the C18.24 sentinel pattern of hr_attendance.py).
_FIX_CTX = 'pb_att_fix_seal'
_FIX_TOKEN = object()
_FIX_SEALED = frozenset({
    'applied_direct', 'applied_by_id', 'applied_at', 'fix_from_row',
    'fix_attendance_id', 'fix_prev_check_in', 'fix_prev_check_out',
    'fix_prev_source', 'fix_undone',
})

#: when no attendance rule says otherwise: the longest clock record a fix may
#: save (the rule's "open longer than this = no clock-out" threshold)
DEFAULT_MAX_SPAN_HOURS = 16

_HHMM = re.compile(r'^\s*(\d{1,2}):(\d{2})\s*$')


def clock_label(minutes):
    """07:30 AM — two-digit hour, AM/PM, never seconds (owner format rule)."""
    if minutes is None:
        return ''
    minutes = int(minutes) % (24 * 60)
    h24, m = divmod(minutes, 60)
    h12 = h24 % 12 or 12
    return '%02d:%02d %s' % (h12, m, 'AM' if h24 < 12 else 'PM')


def parse_hhmm(value):
    """'HH:MM' (24 h on the wire) → minutes of the day, or None."""
    if value in (None, False, ''):
        return None
    match = _HHMM.match(str(value))
    if not match:
        return None
    h, m = int(match.group(1)), int(match.group(2))
    if h > 23 or m > 59:
        return None
    return h * 60 + m


_ZONE_CURRENT = None


def _current_zone_name(name):
    """One name per real zone, the current one: a browser may give
    'Asia/Saigon' where HR typed 'Asia/Ho_Chi_Minh'. Both must read as the
    same zone (one label, counted once). Babel's CLDR table keys every zone
    once; pytz's common list holds the current IANA name for each key."""
    global _ZONE_CURRENT
    if name in pytz.common_timezones_set:
        return name
    aliases = get_global('zone_aliases')
    if _ZONE_CURRENT is None:
        _ZONE_CURRENT = {aliases.get(n, n): n for n in pytz.common_timezones}
    return _ZONE_CURRENT.get(aliases.get(name, name), name)


class _FixRefusal(Exception):
    """One row's plain-sentence refusal. ``stale`` = the row is no longer an
    open exception (someone else fixed it), so the screen drops it."""

    def __init__(self, message, stale=False):
        super().__init__(message)
        self.message = message
        self.stale = stale


class HrAttendanceCorrectionFix(models.Model):
    _inherit = 'hr.attendance.correction'

    reason_code = fields.Selection(
        FIX_REASONS, string='Reason picked', tracking=True,
        help='The reason picked on the exception row. The written reason is '
             'filled from it so every other screen keeps working.')
    applied_direct = fields.Boolean(
        string='Applied at once', readonly=True, copy=False,
        help='Saved by HR or payroll and applied without an approval step.')
    applied_by_id = fields.Many2one(
        'res.users', string='Applied by', readonly=True, copy=False)
    applied_at = fields.Datetime(string='Applied on', readonly=True, copy=False)
    fix_from_row = fields.Boolean(
        string='Saved from the exception row', readonly=True, copy=False)
    fix_attendance_id = fields.Many2one(
        'hr.attendance', string='Punch written', readonly=True, copy=False,
        ondelete='set null')
    fix_prev_check_in = fields.Datetime(
        string='Clock-in before the fix', readonly=True, copy=False)
    fix_prev_check_out = fields.Datetime(
        string='Clock-out before the fix', readonly=True, copy=False)
    fix_prev_source = fields.Char(
        string='Source before the fix', readonly=True, copy=False)
    fix_undone = fields.Boolean(
        string='Undone', readonly=True, copy=False,
        help='The person who saved this fix took it back.')

    # ------------------------------------------------------------ the seal
    def _fix_seal_ok(self):
        return self.env.su or self.env.context.get(_FIX_CTX) is _FIX_TOKEN

    def _fix_sealed(self):
        """This recordset, allowed to write the fix bookkeeping."""
        return self.with_context(**{_FIX_CTX: _FIX_TOKEN})

    @api.model
    def _fix_reason_labels(self):
        """The reason picked on the row, in the reader's own language (the
        stored text is copied from it, so it is written in the saver's)."""
        return {
            'forgot': _("Forgot to clock"),
            'clock_fault': _("Time clock was not working"),
            'off_site': _("Worked away from site"),
            'other': _("Other"),
        }

    @api.model_create_multi
    def create(self, vals_list):
        labels = self._fix_reason_labels()
        sealed_ok = self._fix_seal_ok()
        for vals in vals_list:
            if not sealed_ok:
                # like the chain's own `state`: the bookkeeping is the
                # system's from birth, never the caller's
                for key in _FIX_SEALED.intersection(vals):
                    vals.pop(key)
            code = vals.get('reason_code')
            if code and not (vals.get('reason') or '').strip():
                vals['reason'] = labels.get(code, code)
        return super().create(vals_list)

    def write(self, vals):
        if _FIX_SEALED.intersection(vals) and not self._fix_seal_ok():
            raise AccessError(_(
                "These details are kept by the system and cannot be changed."))
        return super().write(vals)

    # ------------------------------------------------------------ who
    def _fix_is_own_day(self):
        self.ensure_one()
        emp = self.sudo().employee_id
        return bool(emp.user_id and emp.user_id == self.env.user)

    # ------------------------------------------------------------ apply at once
    def _apply_direct(self):
        """File-and-apply in one step, for HR or payroll, never on their own
        day. Re-checks both conditions itself: no caller is trusted.

        Keeps every guard the normal apply has — the locked-day refusal
        (pb_close overrides ``_apply``), the young-worker cap, the device-punch
        rail — because it calls the SAME single writer. Moves the record to
        its applied state the way the chain's own seal expects
        (``_chain_state_write`` + ``_log_transition``). Opens no approval
        request and writes nothing on the engine.
        """
        self.ensure_one()
        if self.env.su:
            raise AccessError(_(
                "A fix that applies at once must be saved by a signed-in person."))
        if not self.env['pb.attendance.flow']._is_officer():
            raise AccessError(_(
                "Only HR or payroll can save a fix that applies at once."))
        if self._fix_is_own_day():
            raise AccessError(_(
                "You cannot fix your own day. Ask someone else in HR to do it."))
        if self.state != 'draft':
            raise UserError(_("Only a new fix can be applied at once."))
        self.check_access('write')
        self._check_ready_to_submit()
        with self.env.cr.savepoint():
            self._apply()
        punch = self._fix_find_written_punch()
        self._fix_sealed().write({
            'applied_direct': True,
            'applied_by_id': self.env.uid,
            'applied_at': fields.Datetime.now(),
            'fix_attendance_id': punch.id or False,
        })
        self._chain_state_write('approved')
        self._log_transition('draft', 'approved', _(
            "Saved by HR or payroll and applied at once."))
        self.message_post(body=_(
            "Times saved by %(who)s and applied at once.",
            who=self.env.user.name))
        return True

    def _fix_find_written_punch(self):
        """The punch the single writer created or changed."""
        self.ensure_one()
        Att = self.env['hr.attendance'].sudo()
        if self.correction_type == 'adjust':
            return self.attendance_id.sudo().exists()
        if not self.new_check_in:
            return Att
        return Att.search([
            ('employee_id', '=', self.employee_id.id),
            ('check_in', '=', self.new_check_in),
        ], order='id desc', limit=1)

    def _fix_mark_applied(self):
        """A fix that the company's own route applied on submit."""
        self.ensure_one()
        punch = self._fix_find_written_punch()
        self._fix_sealed().write({
            'applied_at': fields.Datetime.now(),
            'fix_attendance_id': punch.id or False,
        })

    # ------------------------------------------------------------ undo
    def _fix_check_undo_rights(self):
        self.ensure_one()
        rec = self.sudo()
        if rec.create_uid != self.env.user:
            raise AccessError(_("Only the person who saved this fix can undo it."))
        if not rec.fix_from_row:
            raise UserError(_(
                "This fix was not saved from the row. Open it under Corrections."))
        if rec.fix_undone:
            raise UserError(_("This fix was already undone."))

    def _fix_day_locked(self):
        self.ensure_one()
        if 'pb.wf.lock' not in self.env or not self.date:
            return False
        rec = self.sudo()
        cid = rec.company_id.id or rec.employee_id.company_id.id
        return self.date in self.env['pb.wf.lock'].sudo()._locked_dates(
            cid, [self.date])

    def _undo_fix(self):
        """Take back a fix saved from the row. Returns 'undone' or 'withdrawn'."""
        self.ensure_one()
        self._fix_check_undo_rights()
        rec = self.sudo()
        started = rec.applied_at or rec.create_date
        if started and fields.Datetime.now() - started > timedelta(minutes=UNDO_MINUTES):
            raise UserError(_(
                "More than %(n)s minutes have passed, so this fix can no longer "
                "be undone. Use More options on the day to change it.",
                n=UNDO_MINUTES))
        if self._fix_day_locked():
            raise UserError(_(
                "This day is already sent to payroll, so the fix can no longer "
                "be undone. Reopen it in Close & send to payroll first."))
        if rec.state == 'submitted':
            self._fix_withdraw()
            return 'withdrawn'
        if rec.state != 'approved':
            raise UserError(_("This fix is already closed."))
        if not rec.applied_at:
            # it waited, and somebody approved it since: their decision is not
            # the maker's to take back
            raise UserError(_(
                "This fix was approved, so it can no longer be undone here. "
                "Use More options on the day to change it."))
        punch = rec.fix_attendance_id.exists()
        if not punch:
            raise UserError(_(
                "The clock record this fix wrote is gone, so there is nothing "
                "to undo."))
        same = (punch.employee_id == rec.employee_id
                and punch.check_out == rec.new_check_out
                and punch.pb_entry_source == 'correction')
        if rec.correction_type == 'create':
            same = same and punch.check_in == rec.new_check_in
        else:
            # the clock-in this fix closed must still be the one it found
            same = same and bool(rec.fix_prev_check_in) \
                and punch.check_in == rec.fix_prev_check_in
        if not same:
            raise UserError(_(
                "These times were changed after the fix, so it can no longer be "
                "undone here. Use More options on the day to change it."))
        Att = punch.with_context(**{PB_ATT_CORRECTION_CTX: _CORR_TOKEN})
        if rec.correction_type == 'create':
            Att.unlink()
        else:
            Att.write({
                'check_out': rec.fix_prev_check_out or False,
                'pb_entry_source': rec.fix_prev_source or False,
            })
        self._fix_sealed().write({'fix_undone': True})
        self._chain_state_write('refused')
        self._log_transition('approved', 'refused', _(
            "Undone by %s.", self.env.user.name))
        self.message_post(body=_(
            "Fix undone by %(who)s. The clock record is back as it was.",
            who=self.env.user.name))
        return 'undone'

    def _fix_withdraw(self):
        """A waiting fix taken back by the person who sent it, with the
        module's existing verbs: back to draft (which also withdraws any open
        approval request), then closed with a note."""
        self.ensure_one()
        self._fix_check_undo_rights()
        if self.state != 'submitted':
            raise UserError(_("This fix is no longer waiting for approval."))
        note = _("Withdrawn by %s.", self.env.user.name)
        self.action_reset_to_draft()
        self.action_refuse(note=note)
        self._fix_sealed().write({'fix_undone': True})
        return True


class PbAttendanceFlowFix(models.AbstractModel):
    _inherit = 'pb.attendance.flow'

    # ------------------------------------------------------------ words
    @api.model
    def _babel(self):
        try:
            return babel_locale_parse(self.env.lang or 'en_US')
        except Exception:   # noqa: BLE001 — an odd code reads as English
            return babel_locale_parse('en_US')

    # ------------------------------------------------------------ zones
    @api.model
    def _fix_tz(self, emp, cache):
        return self.env['hr.attendance']._pb_local_tz(emp, cache)

    @api.model
    def _zone_parts(self, tzinfo, on_date=None):
        """(zone key, place words, 'GMT+7') — the offset is the one in force
        on `on_date` (midday), so a winter row never reads a summer offset."""
        name = _current_zone_name(getattr(tzinfo, 'zone', None) or 'UTC')
        if on_date:
            when = datetime.combine(fields.Date.to_date(on_date), time(12, 0))
            offset = tzinfo.localize(when).utcoffset() or timedelta(0)
        else:
            offset = datetime.now(tzinfo).utcoffset() or timedelta(0)
        total = int(offset.total_seconds() // 60)
        sign = '+' if total >= 0 else '-'
        h, m = divmod(abs(total), 60)
        gmt = 'GMT%s%d' % (sign, h) + (':%02d' % m if m else '')
        if name in ('UTC', 'Etc/UTC', 'GMT', 'Etc/GMT', 'Universal'):
            return name, '', gmt
        try:
            city = get_timezone_location(name, locale=self._babel(),
                                         return_city=True)
        except Exception:   # noqa: BLE001 — an unknown zone keeps its own name
            city = name.split('/')[-1].replace('_', ' ')
        return name, city, gmt

    @api.model
    def _zone_label(self, tzinfo, on_date=None):
        """'Ho Chi Minh City time (GMT+7)' — the zone in plain words."""
        _name, city, gmt = self._zone_parts(tzinfo, on_date)
        if not city:
            return _("Universal time (%s)", gmt)
        return _("%(city)s time (%(gmt)s)", city=city, gmt=gmt)

    @api.model
    def _local(self, tzinfo, dt_utc):
        """naive UTC → naive wall clock in `tzinfo`."""
        return pytz.UTC.localize(dt_utc).astimezone(tzinfo).replace(tzinfo=None)

    @api.model
    def _utc(self, tzinfo, dt_local):
        """naive wall clock in `tzinfo` → naive UTC (what is stored). A wall
        time the clocks skip, or pass twice, on a daylight-saving day is
        refused in plain words instead of being moved without a word."""
        try:
            aware = tzinfo.localize(dt_local, is_dst=None)
        except pytz.exceptions.NonExistentTimeError:
            raise _FixRefusal(_(
                "%(time)s does not exist on %(day)s, because the clocks moved "
                "forward that night. Pick another time.",
                time=clock_label(dt_local.hour * 60 + dt_local.minute),
                day=self._day_label(dt_local.date())))
        except pytz.exceptions.AmbiguousTimeError:
            raise _FixRefusal(_(
                "%(time)s happens twice on %(day)s, because the clocks moved "
                "back that night. Use More options to save this one.",
                time=clock_label(dt_local.hour * 60 + dt_local.minute),
                day=self._day_label(dt_local.date())))
        return aware.astimezone(pytz.UTC).replace(tzinfo=None)

    @api.model
    def _day_label(self, value):
        """Mon 9 Nov (the owner's date format; no year inside a period), in
        the reader's language."""
        try:
            return babel_format_date(value, 'EEE d MMM', locale=self._babel())
        except Exception:   # noqa: BLE001
            return '%s %d %s' % (value.strftime('%a'), value.day,
                                 value.strftime('%b'))

    @api.model
    def _shift_local(self, shift, tzinfo):
        """(start, end) of the shift as local wall-clock datetimes, or Nones."""
        if shift and shift.start_datetime and shift.end_datetime:
            return (self._local(tzinfo, shift.start_datetime),
                    self._local(tzinfo, shift.end_datetime))
        return None, None

    @api.model
    def _shift_overnight(self, shift, tzinfo):
        if not shift:
            return False
        if shift.shift_template_id.is_overnight:
            return True
        start, end = self._shift_local(shift, tzinfo)
        if start and end:
            # an end at exactly midnight still belongs to the same working day
            return end.date() > start.date() and bool(end.hour or end.minute)
        return False

    @api.model
    def _shift_end_min(self, shift, tzinfo):
        """Minutes of the day the shift ends, from its times else its template."""
        _start, end = self._shift_local(shift, tzinfo)
        if end:
            return end.hour * 60 + end.minute
        if shift and shift.shift_template_id:
            return int(round((shift.shift_template_id.end_hour or 0) * 60)) % 1440
        return None

    @api.model
    def _max_span_hours(self, company):
        """The longest clock record a fix may save: the company's own "open
        longer than this means no clock-out" threshold."""
        try:
            return int(self.env['pb.attendance.rule']._grace_for_company(
                company)[2] or DEFAULT_MAX_SPAN_HOURS)
        except Exception:   # noqa: BLE001
            return DEFAULT_MAX_SPAN_HOURS

    # ------------------------------------------------------------ who may
    @api.model
    def _can_fix_now(self, emp):
        """HR or payroll, and not their own day."""
        if not self._is_officer():
            return False
        emp = emp.sudo()
        return not (emp.user_id and emp.user_id == self.env.user)

    @api.model
    def _may_read_field(self, model, fname):
        """Could the reader read this field themselves? Used before handing
        a field read with sudo to the screen."""
        field = self.env[model]._fields.get(fname)
        if not field:
            return False
        return not field.groups or self.env.user.has_groups(field.groups)

    # ------------------------------------------------------------ the row
    @api.model
    def _waiting_who(self, corrections):
        """{correction_id: {'who', 'stuck', 'for_me'}} — who a waiting fix
        waits for ("HR" when the default route sent it there), and whether
        the reader is one of them."""
        out = {}
        uid = self.env.uid
        for c in corrections.sudo():
            who, stuck, for_me, failed = '', '', False, ''
            request = c.approval_request_id
            if request and request.state == 'approved' and request.block_reason:
                # TIMESHEETS S1 fix round 2: approved, but the times could not
                # be saved (a young worker's daily cap, a day already sent to
                # payroll). It waits for nobody: say why, and what to do.
                failed = request.block_reason.strip()
                if failed[-1:] not in '.!?':
                    failed += '.'
                if c.create_uid.id == uid:
                    failed = _("%(why)s Withdraw it, then save times that fit.",
                               why=failed)
                else:
                    failed = _("%(why)s %(who)s can withdraw it and save "
                               "times that fit.", why=failed,
                               who=c.create_uid.name or _("The sender"))
            elif request and request.state == 'blocked':
                stuck = request.block_reason or _(
                    "Nobody is set to approve it. Ask your administrator to "
                    "check the approval route.")
            elif request and request.state == 'pending':
                step = request.step_ids.filtered(
                    lambda s: s.status == 'active').sorted('sequence')[:1]
                makers = set(request.maker_user_ids.ids) | {request.submitter_uid.id}
                open_seats = [s for s in step.seat_ids
                              if s.status == 'open' and s.acting_user_id]
                free = [s for s in open_seats if s.acting_user_id.id not in makers]
                for_me = uid in {s.acting_user_id.id for s in free}
                who = c._fix_waiting_label(request) if free else ''
                if open_seats and not free:
                    # the route named only the person who sent it in; the
                    # engine will refuse them, so say what it says
                    notes = [n.get('msg') for n in (request.seat_notes or [])
                             if isinstance(n, dict) and n.get('msg')
                             and str(n.get('code', '')).startswith('conflict')]
                    stuck = notes[0] if notes else _(
                        "Only the person who sent this in is set to approve "
                        "it, so nobody can approve it yet.")
            else:
                mgr = c.employee_id.parent_id.user_id
                who = mgr.name if mgr and mgr != c.create_uid else _("HR")
            out[c.id] = {'who': who or _("HR"), 'stuck': stuck,
                         'for_me': for_me, 'failed': failed}
        return out

    @api.model
    def _fix_enrich(self, rows):
        """Give the missing_punch / missing_checkout rows what the row form
        needs, in a handful of batched reads (never one query per row).
        Returns the zone summary for the tab header.

        Privacy (fix round): only what the reader could read themselves. A
        field kept for HR (the legal given name, the badge code) reaches the
        screen only when the reader holds that field's own group."""
        if not self._is_officer():
            # a line manager or employee cannot read hr.employee pictures;
            # the public profile serves the same picture to them
            for r in rows:
                r['avatar_url'] = '/web/image/hr.employee.public/%s/avatar_128' % r['employee_id']
        for r in rows:
            # every row, fixable or not: the screen's list key
            r['row_key'] = self._row_key(r)
        fixable = [r for r in rows if r.get('kind') in FIX_KINDS]
        if not fixable:
            return {'zones': []}
        Att = self.env['hr.attendance']
        emp_ids = sorted({r['employee_id'] for r in fixable})
        dates = sorted({r['date'] for r in fixable})
        emps = self.env['hr.employee'].sudo().browse(emp_ids)
        emp_by = {e.id: e for e in emps}
        shifts = self.env['hr.shift.planning'].sudo().search([
            ('employee_id', 'in', emp_ids), ('date', 'in', dates),
            ('state', '=', 'published'),
        ], order='start_datetime, id')
        shift_by = {}
        for s in shifts:
            shift_by.setdefault((s.employee_id.id, s.date.isoformat()), s)
        punch_ids = [r['attendance_id'] for r in fixable if r.get('attendance_id')]
        punch_by = {p.id: p for p in Att.sudo().browse(punch_ids).exists()}
        waiting = self.env['hr.attendance.correction'].sudo().search([
            ('employee_id', 'in', emp_ids), ('date', 'in', dates),
            ('state', '=', 'submitted'),
        ], order='id desc')
        wait_by = {}
        for c in waiting:
            wait_by.setdefault((c.employee_id.id, c.date.isoformat()), c)
        who = self._waiting_who(waiting)
        uid = self.env.uid
        given = self._may_read_field('hr.employee', 'pb_legal_first_name')
        badge = self._may_read_field('hr.employee', 'barcode')
        tz_cache, zones, span_cache = {}, {}, {}
        for r in fixable:
            emp = emp_by.get(r['employee_id'])
            if not emp:
                continue
            tzinfo = self._fix_tz(emp, tz_cache)
            zkey, city, gmt = self._zone_parts(tzinfo, r['date'])
            label = self._zone_label(tzinfo, r['date'])
            z = zones.setdefault(zkey, {'n': 0, 'city': city, 'gmts': {}})
            z['n'] += 1
            z['gmts'][gmt] = label
            key = (emp.id, r['date'])
            shift = shift_by.get(key)
            if r.get('shift_id') and (not shift or shift.id != r['shift_id']):
                shift = self.env['hr.shift.planning'].sudo().browse(r['shift_id'])
            s_start = s_end = None
            ls, le = self._shift_local(shift, tzinfo)
            if ls and le:
                s_start, s_end = ls.hour * 60 + ls.minute, le.hour * 60 + le.minute
            punch = punch_by.get(r.get('attendance_id') or 0)
            k_in = None
            if punch and punch.check_in:
                li = self._local(tzinfo, punch.check_in)
                k_in = li.hour * 60 + li.minute
            corr = wait_by.get(key)
            first = (emp.pb_legal_first_name or '').strip() if given else ''
            cid = emp.company_id.id
            if cid not in span_cache:
                span_cache[cid] = self._max_span_hours(emp.company_id)
            r.update({
                'fixable': True,
                'dept': emp.department_id.name or '',
                'code': (emp.barcode or '') if badge else '',
                'first_name': first or emp.name or '',
                'shift_name': (shift.shift_template_id.name or '') if shift else '',
                'shift_start_min': s_start,
                'shift_end_min': s_end,
                'shift_start': clock_label(s_start),
                'shift_end': clock_label(s_end),
                'shift_overnight': bool(self._shift_overnight(shift, tzinfo)),
                'max_span_min': span_cache[cid] * 60,
                'known_in_min': k_in,
                'known_in': clock_label(k_in),
                'open_punch_id': punch.id if punch else False,
                'tz_label': label,
                'can_fix_now': self._can_fix_now(emp),
                'waiting': ({
                    'correction_id': corr.id,
                    'who': who.get(corr.id, {}).get('who') or '',
                    'stuck': who.get(corr.id, {}).get('stuck') or '',
                    'failed': who.get(corr.id, {}).get('failed') or '',
                    'mine': corr.create_uid.id == uid,
                    'for_me': bool(who.get(corr.id, {}).get('for_me')),
                } if corr else False),
            })
        # one entry per real zone; a zone whose offset changes inside the
        # window (a daylight-saving week) is named without one
        out = []
        for z in sorted(zones.values(), key=lambda z: -z['n']):
            if len(z['gmts']) == 1 or not z['city']:
                out.append(next(iter(z['gmts'].values())))
            else:
                out.append(_("%(city)s time", city=z['city']))
        return {'zones': out}

    # ------------------------------------------------------------ save
    @api.model
    def fix_times(self, items):
        """Save the times picked on one or many exception rows.

        Each item: {employee_id, date, kind, check_in, check_out (``HH:MM``,
        24 h, the person's own zone), reason_code, note, row_key}. Returns one
        result per item, in order:
        ``{row_key, ok, outcome: applied|waiting|error, message,
        correction_id, stale, waiting}``.

        The reads every row needs (who the caller may see, the open
        exceptions, fixes already waiting, sent-to-payroll days) are made ONCE
        for the whole call; each row still runs every check and its own
        savepoint. A second row for a day this call already touched re-reads
        that day live.
        """
        self._require()
        if not isinstance(items, (list, tuple)):
            raise UserError(_("Nothing was sent to save."))
        if len(items) > MAX_FIX_ITEMS:
            raise UserError(_(
                "Save at most %s rows at a time. Narrow the list first.",
                MAX_FIX_ITEMS))
        items = [item if isinstance(item, dict) else {} for item in items]
        batch = self._fix_batch(items)
        return [self._fix_one(item, batch) for item in items]

    # ------------------------------------------------------------ which row
    @api.model
    def _row_key(self, row):
        """The screen's identifier of one exception row: person, day, kind
        AND the shift (or, for a missing clock-out, the open punch) it is
        about. Unique and stable: one person may have two shifts on one day
        (check 2 finding 3 — a repeated key blanked the whole list)."""
        if row.get('shift_id'):
            tail = 's%d' % row['shift_id']
        elif row.get('attendance_id'):
            tail = 'a%d' % row['attendance_id']
        else:
            tail = '0'
        return '%s-%s-%s-%s' % (row.get('employee_id'), row.get('date'),
                                row.get('kind'), tail)

    @api.model
    def _item_ref(self, item):
        """('s', shift id) | ('a', punch id) | None: which of the day's rows
        of one kind an item names — its ``shift_id`` / ``attendance_id``,
        else the tail of its ``row_key``. Only ever used to CHOOSE among the
        server's own rows for that person and day; an id that matches none
        of them matches nothing."""
        for field, tag in (('shift_id', 's'), ('attendance_id', 'a')):
            value = item.get(field)
            if value and not isinstance(value, bool):
                try:
                    return tag, int(value)
                except (TypeError, ValueError):
                    return tag, 0
        found = re.search(r'-([sa])(\d+)$', str(item.get('row_key') or ''))
        if found:
            return found.group(1), int(found.group(2))
        return None

    @api.model
    def _pick_row(self, rows, item):
        """The row of ``rows`` (one person, day and kind) the item is about:
        the one with its shift / punch, or the first when the item names
        none (an older screen, a direct call). None when it names one that is
        no longer open."""
        rows = list(rows or [])
        if not rows:
            return None
        ref = self._item_ref(item)
        if not ref:
            return rows[0]
        field = 'shift_id' if ref[0] == 's' else 'attendance_id'
        return next((r for r in rows if r.get(field) == ref[1]), None)

    @api.model
    def _fix_key(self, item):
        try:
            emp_id = int(item.get('employee_id') or 0)
            day = fields.Date.to_date(item.get('date'))
        except (TypeError, ValueError):
            return 0, None
        if isinstance(item.get('employee_id'), bool):
            return 0, None
        return emp_id, day

    @api.model
    def _fix_windows(self, days):
        """Sorted days → [(first, last)] windows of at most FIX_SCAN_DAYS
        days each, together covering every day given."""
        windows = []
        for day in days:
            if windows and (day - windows[-1][0]).days < FIX_SCAN_DAYS:
                windows[-1][1] = day
            else:
                windows.append([day, day])
        return [tuple(w) for w in windows]

    @api.model
    def _fix_batch(self, items):
        """The shared reads of one `fix_times` call."""
        keys = [self._fix_key(item) for item in items]
        keys = [(e, d) for e, d in keys if e and d]
        batch = {'cohort': set(), 'rows': {}, 'waiting': set(), 'locked': set(),
                 'touched': set()}
        if not keys:
            return batch
        emp_ids = sorted({e for e, _d in keys})
        days = sorted({d for _e, d in keys})
        emps = self.env['hr.employee'].sudo().browse(emp_ids).exists()
        if not emps:
            return batch
        # Fix round 2 (check 2 finding 9): the shared reads cover the days the
        # items name, in windows of at most FIX_SCAN_DAYS, never the whole
        # span between the earliest and the latest item (one crafted call
        # with a 2020 item and a 2026 item used to scan six years).
        wanted = set(keys)
        for df, dt in self._fix_windows(days):
            in_window = {e for e, d in keys if df <= d <= dt}
            cohort, _cut = self._cohort(df, dt, False, False, cap=False)
            allowed = emps.filtered(lambda e: e.id in in_window) & cohort
            batch['cohort'].update((e, d) for e, d in wanted
                                   if e in allowed.ids and df <= d <= dt)
            if allowed:
                for r in self.env['pb.attendance.exception.engine']._get_exceptions(
                        allowed, df, dt):
                    # every row of a (person, day, kind): a day may have two
                    # shifts (`_pick_row` chooses the item's own)
                    batch['rows'].setdefault(
                        (r['employee_id'], r['date'], r['kind']), []).append(r)
        for c in self.env['hr.attendance.correction'].sudo().search([
                ('employee_id', 'in', emp_ids), ('date', 'in', days),
                ('state', '=', 'submitted')]):
            batch['waiting'].add((c.employee_id.id, c.date))
        if 'pb.wf.lock' in self.env:
            Lock = self.env['pb.wf.lock'].sudo()
            by_company = {}
            for e in emps:
                by_company.setdefault(e.company_id.id or self.env.company.id, set())
            for cid in by_company:
                for d in Lock._locked_dates(cid, days):
                    batch['locked'].add((cid, d))
        return batch

    @api.model
    def _fix_one(self, item, batch=None):
        res = {'row_key': item.get('row_key') or '', 'ok': False,
               'outcome': 'error', 'message': '', 'correction_id': False,
               'stale': False, 'waiting': False}
        try:
            with self.env.cr.savepoint():
                corr, outcome = self._fix_file(item, batch)
        except _FixRefusal as exc:
            res.update(message=exc.message, stale=exc.stale)
            return res
        except (UserError, ValidationError, AccessError) as exc:
            self.env.invalidate_all(flush=False)
            res['message'] = self._plain(exc)
            return res
        except Exception:   # noqa: BLE001 — one row must never fail the rest
            _logger.exception('pb_attendance_flow: fix_times row failed')
            self.env.invalidate_all(flush=False)
            res['message'] = _(
                "This row could not be saved. Try again, or use More options.")
            return res
        res.update(ok=True, outcome=outcome, correction_id=corr.id)
        if batch is not None:
            batch['touched'].add((corr.employee_id.id, corr.date))
            if outcome == 'waiting':
                batch['waiting'].add((corr.employee_id.id, corr.date))
        if outcome == 'waiting':
            info = self._waiting_who(corr)[corr.id]
            res['waiting'] = {'correction_id': corr.id, 'who': info['who'],
                              'stuck': info['stuck'], 'failed': info['failed'],
                              'mine': True, 'for_me': False}
        return res

    @api.model
    def _plain(self, exc):
        msg = (exc.args and exc.args[0]) or str(exc) or ''
        return str(msg).strip() or _("This row could not be saved.")

    @api.model
    def _fix_file(self, item, batch=None):
        """File (and, for HR or payroll, apply) one row's fix. Raises
        _FixRefusal with a plain sentence; the caller's savepoint undoes
        anything half-done."""
        emp_id, day = self._fix_key(item)
        kind = item.get('kind')
        if not emp_id or not day:
            raise _FixRefusal(_("This row is not complete. Refresh the list and try again."))
        if kind not in FIX_KINDS:
            raise _FixRefusal(_(
                "Only missing clock times can be saved here. Use More options "
                "for this day."))
        emp = self.env['hr.employee'].sudo().browse(emp_id).exists()
        live = batch is None or (emp_id, day) in batch['touched']
        if live:
            cohort, _cut = self._cohort(day, day, False, emp_id) if emp else (None, 0)
            allowed = bool(emp) and emp in cohort
        else:
            allowed = bool(emp) and (emp.id, day) in batch['cohort']
        if not allowed:
            raise _FixRefusal(_("You cannot fix times for this person."))

        # never trust the row from the browser: is it STILL an open exception?
        if live:
            rows = [r for r in self.env['pb.attendance.exception.engine']._get_exceptions(
                emp, day, day) if r['kind'] == kind and r['date'] == day.isoformat()]
        else:
            rows = batch['rows'].get((emp.id, day.isoformat(), kind))
        row = self._pick_row(rows, item)
        if not row:
            raise _FixRefusal(_(
                "Someone already fixed this day. The list will refresh."),
                stale=True)
        Corr = self.env['hr.attendance.correction']
        if live:
            waiting = bool(Corr.sudo().search_count([
                ('employee_id', '=', emp.id), ('date', '=', day),
                ('state', '=', 'submitted')]))
        else:
            waiting = (emp.id, day) in batch['waiting']
        if waiting:
            raise _FixRefusal(_(
                "A fix for this day is already waiting for approval."),
                stale=True)
        cid = emp.company_id.id or self.env.company.id
        if live:
            locked = 'pb.wf.lock' in self.env and day in \
                self.env['pb.wf.lock'].sudo()._locked_dates(cid, [day])
        else:
            locked = (cid, day) in batch['locked']
        if locked:
            raise _FixRefusal(_(
                "This day is already sent to payroll. Reopen it in "
                "Close & send to payroll first."))
        code = item.get('reason_code') or ''
        labels = Corr._fix_reason_labels()
        if code not in labels:
            raise _FixRefusal(_("Pick a reason."))

        Att = self.env['hr.attendance'].sudo()
        tzinfo = self._fix_tz(emp, {})
        Shift = self.env['hr.shift.planning'].sudo()
        shift = Shift.browse(row['shift_id']) if row.get('shift_id') else \
            Shift.search([('employee_id', '=', emp.id), ('date', '=', day),
                          ('state', '=', 'published')],
                         order='start_datetime', limit=1)
        overnight = self._shift_overnight(shift, tzinfo)
        co_m = parse_hhmm(item.get('check_out'))
        punch = Att
        if kind == 'missing_punch':
            ci_m = parse_hhmm(item.get('check_in'))
            if ci_m is None and co_m is None:
                raise _FixRefusal(_("Pick the clock-in and clock-out times."))
            if ci_m is None:
                raise _FixRefusal(_("Pick the clock-in time."))
            if co_m is None:
                raise _FixRefusal(_("Pick the clock-out time."))
            ci_day = day
            if overnight:
                # a clock-in in the shift's after-midnight part belongs to
                # the night that started on this row's day: the next date
                start, _end = self._shift_local(shift, tzinfo)
                if start:
                    s_start = start.hour * 60 + start.minute
                elif shift and shift.shift_template_id:
                    s_start = int(round(
                        (shift.shift_template_id.start_hour or 0) * 60)) % 1440
                else:
                    s_start = None
                s_end = self._shift_end_min(shift, tzinfo)
                if s_end is not None and s_start is not None \
                        and ci_m < s_end and ci_m < s_start:
                    ci_day = day + timedelta(days=1)
            ci_local = datetime.combine(ci_day, time(ci_m // 60, ci_m % 60))
            starts_next_day = ci_day != day
        else:
            punch = Att.browse(row.get('attendance_id') or 0).exists()
            if not punch or punch.check_out:
                raise _FixRefusal(_(
                    "Someone already fixed this day. The list will refresh."),
                    stale=True)
            if co_m is None:
                raise _FixRefusal(_("Pick the clock-out time."))
            ci_local = self._local(tzinfo, punch.check_in)
            starts_next_day = False
        if co_m == ci_local.hour * 60 + ci_local.minute:
            raise _FixRefusal(_("Clock out must be after clock in."))
        co_local = datetime.combine(ci_local.date(), time(co_m // 60, co_m % 60))
        if co_local <= ci_local:
            if not overnight or starts_next_day:
                raise _FixRefusal(_("Clock out must be after clock in."))
            co_local += timedelta(days=1)
        ci = punch.check_in if punch else self._utc(tzinfo, ci_local)
        co = self._utc(tzinfo, co_local)
        if co <= ci:
            raise _FixRefusal(_("Clock out must be after clock in."))
        max_h = self._max_span_hours(emp.company_id)
        if co - ci > timedelta(hours=max_h):
            span = (co - ci).total_seconds() / 3600.0
            raise _FixRefusal(_(
                "That makes %(n)s hours in one clock record. A record can be "
                "at most %(max)s hours, so check the times.",
                n=('%.1f' % span).rstrip('0').rstrip('.'), max=max_h))

        # an open clock-in from an earlier day blocks any later record
        older_open = Att.search([
            ('employee_id', '=', emp.id), ('check_out', '=', False),
            ('check_in', '<', co), ('id', '!=', punch.id or 0),
        ], order='check_in', limit=1)
        if older_open:
            raise _FixRefusal(_(
                "This person still has a clock-in with no clock-out on "
                "%(day)s. Fix that day first.",
                day=self._day_label(self._local(tzinfo, older_open.check_in))))
        if Att.search_count([
                ('employee_id', '=', emp.id), ('id', '!=', punch.id or 0),
                ('check_in', '<', co), ('check_out', '>', ci)]):
            raise _FixRefusal(_(
                "These times overlap another clock record for this person. "
                "Check the times and try again."))

        note = (item.get('note') or '').strip()[:500]
        vals = {
            'employee_id': emp.id,
            'date': day,
            'correction_type': 'create' if kind == 'missing_punch' else 'adjust',
            'attendance_id': punch.id or False,
            'new_check_in': False if punch else ci,
            'new_check_out': co,
            'reason_code': code,
            'reason': labels[code] + (' — ' + note if note else ''),
            'exception_kind': kind,
            'company_id': emp.company_id.id or self.env.company.id,
        }
        try:
            corr = Corr.create(vals)
        except AccessError:
            raise _FixRefusal(_("You cannot fix times for this person."))
        corr._fix_sealed().write({
            'fix_from_row': True,
            'fix_prev_check_in': punch.check_in if punch else False,
            'fix_prev_check_out': punch.check_out if punch else False,
            'fix_prev_source': (punch.pb_entry_source or False) if punch else False,
        })
        if self._can_fix_now(emp):
            corr._apply_direct()
            return corr, 'applied'
        corr.action_submit()
        corr.invalidate_recordset()
        if corr.state == 'approved':
            # the company's own route applied it on submit (its condition said
            # no one needs to look) — report that truthfully
            corr._fix_mark_applied()
            return corr, 'applied'
        if corr.state == 'refused':
            raise UserError(corr.apply_error or _("This fix could not be applied."))
        return corr, 'waiting'

    # ------------------------------------------------------------ undo
    @api.model
    def undo_fix(self, correction_ids):
        """Take back fixes saved from the row: only by the person who saved
        them, only for ten minutes, only on an open day, only while the clock
        record is as the fix left it. One result per id; an id that is not a
        number is a refusal for that id alone."""
        self._require()
        if not isinstance(correction_ids, (list, tuple)):
            correction_ids = [correction_ids]
        out = []
        for raw in list(correction_ids)[:MAX_FIX_ITEMS]:
            res = {'correction_id': raw, 'ok': False, 'outcome': 'error', 'message': ''}
            try:
                if isinstance(raw, bool):
                    raise ValueError(raw)
                cid = int(raw)
            except (TypeError, ValueError):
                res['message'] = _("This fix could not be found.")
                out.append(res)
                continue
            res['correction_id'] = cid
            try:
                with self.env.cr.savepoint():
                    corr = self._corr(cid)
                    res['outcome'] = corr._undo_fix()
                    res['ok'] = True
            except (UserError, ValidationError, AccessError) as exc:
                self.env.invalidate_all(flush=False)
                res['message'] = self._plain(exc)
            out.append(res)
        return out

    @api.model
    def withdraw_fix(self, correction_id):
        """The quiet "Withdraw" on a waiting row (no time limit: the person
        who sent it may always pull it back, as the composer already allows)."""
        self._require()
        corr = self._corr(correction_id)
        corr._fix_withdraw()
        return {'ok': True, 'correction_id': corr.id}

    # ------------------------------------------------------------ recent
    @api.model
    def recent_fixes(self):
        """The caller's own fixes from the row that can still be undone."""
        self._require()
        return self._recent_fixes()

    @api.model
    def _recent_fixes(self):
        """[{correction_id, name, date, times, outcome, seconds_left}] — the
        caller's OWN row fixes still inside the undo window, newest first. Fed
        to the "Saved in the last 10 minutes" line, so Undo survives a reload
        and outlives the toast."""
        now = fields.Datetime.now()
        since = now - timedelta(minutes=UNDO_MINUTES)
        recs = self.env['hr.attendance.correction'].sudo().search([
            ('create_uid', '=', self.env.uid), ('fix_from_row', '=', True),
            ('fix_undone', '=', False),
            '|', '&', ('state', '=', 'approved'), ('applied_at', '>=', since),
                 '&', ('state', '=', 'submitted'), ('create_date', '>=', since),
        ], order='id desc', limit=50)
        tz_cache, out = {}, []
        for c in recs:
            tzinfo = self._fix_tz(c.employee_id, tz_cache)
            start = c.new_check_in or c.fix_prev_check_in
            mins = []
            for value in (start, c.new_check_out):
                if value:
                    lv = self._local(tzinfo, value)
                    mins.append(clock_label(lv.hour * 60 + lv.minute))
            began = c.applied_at if c.state == 'approved' else c.create_date
            left = UNDO_MINUTES * 60 - int((now - began).total_seconds())
            if left <= 0:
                continue
            out.append({
                'correction_id': c.id,
                'name': c.employee_id.name or '',
                'date': c.date.isoformat() if c.date else '',
                'times': ' – '.join(mins),
                'outcome': 'applied' if c.state == 'approved' else 'waiting',
                'seconds_left': left,
            })
        return out
