# Part of Payobook. See LICENSE file for full copyright and licensing details.
"""TIMEOFF2 P7 — the guided fix for a holiday that "Cannot be added yet"
(owner ruling O13).

Why a holiday is blocked (ledger G28, P4 report deviation 1): stock's holiday
re-count (``hr_holidays/models/resource.py`` ``_reevaluate_leaves``) first
writes ``state='confirm'`` on EVERY request of the company over those dates,
outside its own try; ``hr.leave.write`` then runs ``_check_validity``
(``hr_holidays/models/hr_leave.py:806``) on all of them, and one refusal stops
the whole holiday write. That check, per kind that ``requires_allocation``,
per (kind, first day) group, per person:

* no allocation of that kind valid on the request's first day at all
  (``max_leaves == 0``) → "You do not have any allocation…";
* a kind that may go below zero (``allows_negative``): refused when the
  virtual remaining balance on that day is below ``-max_allowed_negative``;
* any other kind: refused when the request adds "excess" days to the
  person's balance (``virtual_excess_data`` with the request differs from it
  without the request, and is not shorter).

The state does not matter (waiting, first approval and approved are all
counted as "virtual" leave); a kind with no allocation needed never blocks.
Accrual plans count through the same numbers (their allocation's build-up is
what is "valid on that day"). P5's balance corrections count through
``hr.employee._get_consumed_leaves`` like taken leave (G44).

What this file adds, all read-only except the two presses an officer makes
through EXISTING paths (P5's "Add days", the queue's refuse through ``act``):

* ``catchup_blockers`` — for one holiday on one calendar: the requests that
  block it, in plain words, with the exact number of days that would let it
  through (``short_by``), what stops "Add days" (P5's own refusals), and
  whether this officer may refuse the request or it waits for someone else;
* ``PbHolidayBlocked`` — the ordinary writers ("Add a day", "Paste a list",
  import publish) turn stock's raw refusal into one plain sentence that the
  screen can open the same panel from.

``short_by`` is found with the same check the review uses (``_would_refuse``
→ ``_check_validity``) — and, since P7, the way stock runs it: with the
holiday in place and the request's days counted again (``_place_holiday``;
P4 checked the days as they stood, which marked a request over its balance
by no more than the holiday's own day back as blocked although stock accepts
it). Inside a savepoint that is always rolled back, an approved allocation of
``x`` days (valid from the request's first day) is added and the check run
again; the smallest ``x`` on a half-day grid that passes is the answer
(tested against the review's check AND against stock's own holiday write:
``short_by`` passes, ``short_by − 0.5`` does not).
"""

import logging
import math
from collections import OrderedDict

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tools.misc import format_date

from .holiday_catchup import _REFUSE_CHECK_CAP, _Undo

_logger = logging.getLogger(__name__)

#: ``short_by`` is found on this grid (half a day; half an hour for an hour kind).
_STEP = 0.5
#: The search for ``short_by`` stops above this many days (or hours).
_SHORT_CAP = 1000.0
_HOLIDAYS_USER = 'hr_holidays.group_hr_holidays_user'


class PbHolidayBlocked(UserError):
    """Stock refused a holiday write because a request over its days is over
    its balance (G28). ``context`` is sent to the screen with the error (see
    ``odoo.http.serialize_exception``) so it can open the guided fix."""

    def __init__(self, message, payload):
        super().__init__(message)
        self.context = {'pb_holiday_blocked': payload}


def _n(value):
    """1, 1.5, 2.25 — never 1.0 or 1.50."""
    v = round(float(value or 0.0), 2)
    return ('%d' % v) if v == int(v) else ('%s' % v).rstrip('0').rstrip('.')


def _up(value):
    """Up to the next point of the half-day grid."""
    return math.ceil(round(float(value) / _STEP, 6)) * _STEP


class PbHolidaysBlockers(models.AbstractModel):
    _inherit = 'pb.holidays'

    # ================================================================ helpers
    @api.model
    def _require_fix_gate(self):
        """The catch-up gate: Time Off administrators (and system admins)."""
        self.env['pb.timeoff']._require_officer()
        if not self._is_admin():
            raise AccessError(_("Only Time Off administrators can fix what blocks a holiday."))

    @api.model
    def _parse_key(self, key):
        """``(first, last, name)`` of a holiday key ``YYYY-MM-DD|YYYY-MM-DD|name``."""
        bits = str(key or '').split('|', 2)
        if len(bits) != 3:
            raise UserError(_("That holiday could not be read. Open the review again."))
        try:
            d1, d2 = fields.Date.to_date(bits[0]), fields.Date.to_date(bits[1])
        except (TypeError, ValueError):
            d1 = d2 = None
        if not d1 or not d2 or d2 < d1:
            raise UserError(_("That holiday could not be read. Open the review again."))
        return d1, d2, bits[2]

    @api.model
    def _unit_len(self, leaves):
        """Length of ``leaves`` in the kind's unit (hours for an hour kind)."""
        lt = leaves.holiday_status_id[:1]
        if lt.request_unit == 'hour':
            return sum(leaves.mapped('number_of_hours'))
        return sum(leaves.mapped('number_of_days'))

    @api.model
    def _blocking_groups(self, touched, names_hint=None, holiday=None):
        """``[(leaves, {leave id: length with the holiday})]``: the (person,
        kind) groups of ``touched`` whose balance check refuses them — stock
        checks every person and kind on its own, so a group is exactly what
        stock refuses (G28) — with ``holiday`` in place as stock's re-count
        has it (``_place_holiday``). ``names_hint`` (a refusal sentence)
        narrows the groups tried to people named in it. Rolled back."""
        groups = OrderedDict()
        for lv in touched[:_REFUSE_CHECK_CAP]:
            if not lv.holiday_status_id.requires_allocation:
                continue
            groups.setdefault((lv.employee_id.id, lv.holiday_status_id.id), []).append(lv.id)
        tried = []
        for ids in groups.values():
            leaves = touched.browse(ids)
            if names_hint is not None and (leaves.employee_id.name or '\0') not in names_hint:
                continue
            tried.append(leaves)
        out = []
        if not tried:
            return out
        try:
            with self.env.cr.savepoint():
                if holiday:
                    self._place_holiday(holiday, touched.browse([i for g in tried for i in g.ids]))
                for leaves in tried:
                    try:
                        with self.env.cr.savepoint(flush=False):
                            leaves._check_validity()
                    except (ValidationError, UserError):
                        hour = leaves.holiday_status_id[:1].request_unit == 'hour'
                        out.append((leaves, {lv.id: round(lv.number_of_hours if hour else lv.number_of_days, 2)
                                             for lv in leaves}))
                raise _Undo()
        except _Undo:
            pass
        except Exception:                                   # noqa: BLE001 — the panel says what it can
            _logger.warning('pb_timeoff P7: what blocks a holiday could not be read', exc_info=True)
        return [(touched.browse(g.ids), after) for g, after in out]

    @api.model
    def _group_refused(self, leaves, extra=0.0, valid_from=None, holiday=None):
        """Does stock's balance check refuse ``leaves`` (one person, one kind)
        — with ``holiday`` in place as stock's re-count has it, and ``extra``
        days (hours for an hour kind) added to that person's balance from
        ``valid_from`` on? Always rolled back."""
        refused = False
        try:
            with self.env.cr.savepoint():
                if extra > 0:
                    self._probe_allocation(leaves, extra, valid_from)
                if holiday:
                    self._place_holiday(holiday, leaves)
                try:
                    leaves._check_validity()
                except (ValidationError, UserError):
                    refused = True
                raise _Undo()
        except _Undo:
            pass
        except Exception:                                   # noqa: BLE001 — a probe never breaks a read
            _logger.warning('pb_timeoff P7: a balance probe failed', exc_info=True)
            refused = True
        return refused

    @api.model
    def _probe_allocation(self, leaves, extra, valid_from):
        """An approved regular allocation of ``extra`` (kind's unit), as P5's
        "Add days" makes it. Only ever inside a rolled-back savepoint."""
        emp = leaves.employee_id[:1].sudo()
        lt = leaves.holiday_status_id[:1].sudo()
        k = self.env['pb.timeoff']._per_day(emp)[emp.id] if lt.request_unit == 'hour' else 1.0
        Alloc = self.env['hr.leave.allocation'].sudo().with_context(
            mail_create_nolog=True, mail_notrack=True, tracking_disable=True,
            mail_activity_quick_update=True, mail_activity_automation_skip=True,
            mail_auto_subscribe_no_notify=True)
        alloc = Alloc.create({
            'name': 'P7 probe', 'employee_id': emp.id, 'holiday_status_id': lt.id,
            'allocation_type': 'regular', 'number_of_days': round(extra / k, 4),
            'date_from': valid_from or fields.Date.context_today(self),
        })
        for _i in range(2):
            if alloc.state == 'validate':
                break
            try:
                alloc.action_approve()
            except UserError:
                break
        if alloc.state != 'validate':
            alloc.write({'state': 'validate'})
        self.env['hr.leave.allocation'].invalidate_model()
        leaves.invalidate_recordset()

    @api.model
    def _left_before(self, leaves):
        """What the person had left of that kind on the request's first day,
        not counting ``leaves`` themselves (stock's own numbers)."""
        lt = leaves.holiday_status_id[:1]
        emp = leaves.employee_id[:1]
        day = min(leaves.mapped('date_from')).date()
        data = lt.with_context(ignored_leave_ids=leaves.ids).get_allocation_data(emp, day)
        rows = data.get(emp) or []
        info = rows[0][1] if rows else {}
        return round(float(info.get('virtual_remaining_leaves') or 0.0), 2)

    @api.model
    def _short_by(self, leaves, valid_from, holiday=None, length=None):
        """The smallest number of days (hours for an hour kind), on the
        half-day grid, that — added to the person's balance — makes stock's
        check accept ``leaves`` with ``holiday`` in place; ``None`` when no
        amount up to the cap does. ``length`` = their length with the holiday
        (the first guess; the probes decide)."""
        lt = leaves.holiday_status_id[:1]
        need = (self._unit_len(leaves) if length is None else length) - self._left_before(leaves)
        if lt.allows_negative:
            need -= float(lt.max_allowed_negative or 0.0)
        hi = max(_STEP, _up(need))
        lo = 0.0                                            # known: refused with nothing added
        while self._group_refused(leaves, hi, valid_from, holiday):
            lo, hi = hi, hi * 2
            if hi > _SHORT_CAP:
                return None
        # usually the estimate is exact: half a day less is still refused
        if hi - _STEP <= lo or self._group_refused(leaves, hi - _STEP, valid_from, holiday):
            return hi
        hi -= _STEP
        while hi - lo > _STEP + 1e-9:
            mid = _up((lo + hi) / 2)
            if mid >= hi:
                mid = hi - _STEP
            if mid <= lo:
                break
            if self._group_refused(leaves, mid, valid_from, holiday):
                lo = mid
            else:
                hi = mid
        return hi

    @api.model
    def _amount_words(self, value, unit):
        if unit == 'hour':
            return _("1 hour") if value == 1 else _("%s hours", _n(value))
        return _("1 day") if value == 1 else _("%s days", _n(value))

    @api.model
    def _who_decides(self, leave):
        """``(can_refuse, waiting_for)`` for the real user on ``leave``: a
        request on the approval route whose open step is someone else's says
        so in P3's words (ruling A17); otherwise stock's own rights."""
        TO = self.env['pb.timeoff']
        approved = leave.state == 'validate'
        if not approved and leave.state not in ('confirm', 'validate1'):
            return False, ''
        # An open approval can outlive the change to Approved. Show the same
        # waiting message as act(), without offering Refuse on approved leave.
        if approved or TO._pb_routed(leave):
            request = leave.sudo()._leave_open_request()
            if request:
                step = request.step_ids.filtered(lambda s: s.status == 'active').sorted('sequence')[:1]
                users = step.seat_ids.filtered(lambda s: s.status == 'open').mapped('acting_user_id')
                if self.env.uid in users.ids:
                    return not approved, ''
                return False, TO._pb_waiting_for(leave)
        if approved:
            return False, ''
        user = self.env.user
        return bool(user.has_group(_HOLIDAYS_USER) or user.has_group('base.group_system')), ''

    # ================================================================ the read
    @api.model
    def catchup_blockers(self, country_code, calendar_id, key, calendar_ids=None):
        """For ONE holiday (``key`` as the review gives it) on ONE calendar of
        that country of work: is it still blocked, and by which requests —
        each in plain words with what would unblock it. Read-only (every
        probe is rolled back). Time Off administrators only.

        ``calendar_ids`` (the writers): other calendars of the same company
        and country that get the holiday in the same write, before this one —
        the check then has it on all of them, as stock would.

        ``item`` holds the review row's numbers again (``_recount``), so the
        review can update that row in place once nothing blocks it."""
        self._require_fix_gate()
        country = self._pb_country(country_code)
        Cal = self.env['resource.calendar'].sudo()
        try:
            cal = Cal.browse(int(calendar_id or 0)).exists()
            more = Cal.browse([int(i) for i in (calendar_ids or [])]).exists()
        except (TypeError, ValueError):
            cal, more = Cal, Cal
        if not country or not cal or cal.pb_country_id != country \
                or cal.company_id.id not in self.env.companies.ids \
                or any(c.company_id != cal.company_id or c.pb_country_id != country for c in more):
            raise UserError(_("That calendar is not one of %s's calendars here.",
                              country.name or _('this country')))
        cals = cal | more
        company = cal.company_id
        d1, d2, name = self._parse_key(key)
        memo = {}
        info = self._recount(company, cals, [(d1, d2)], memo)
        item = {k: info[k] for k in ('leaves', 'closed_pay', 'refuse', 'refuse_names', 'lines')}
        item.update(blocked=bool(info['refuse']), needs_second=bool(info['closed_pay']))
        out = {
            'holiday': {'key': key, 'name': name, 'label': self._range_label(d1, d2),
                        'calendar_id': cal.id, 'calendar': cal.name or '',
                        'country': country.code or '', 'country_name': country.name or ''},
            'blocked': item['blocked'], 'item': item, 'blockers': [],
            'title': _("Why %s cannot be added yet", name),
            'done_line': _("%s can be added now.", name),
        }
        if not item['blocked']:
            return out
        touched = self._touched_leaves(company, [(d1, d2)]).filtered(
            lambda lv: lv.employee_company_id.id in self.env.companies.ids)
        groups = self._blocking_groups(touched, holiday=(cals, [(d1, d2)]))
        out['blockers'] = self._blocker_cards(groups, name, d1, (cals, [(d1, d2)]))
        if not out['blockers']:
            out['none_named'] = _("The system still refuses this holiday, but no single request "
                                  "could be named. Look at the leave over these dates on the "
                                  "Leave calendar.")
        return out

    @api.model
    def _blocker_cards(self, groups, holiday_name, day, holiday):
        """One card per blocking request (``groups`` from ``_blocking_groups``)."""
        TO = self.env['pb.timeoff']
        today = fields.Date.context_today(self)
        state_labels = dict(self.env['hr.leave']._fields['state']._description_selection(self.env))
        can_change = self.env.user.has_group(_HOLIDAYS_USER)
        co_ids = TO._co_ids()
        reason = _("To allow the holiday %(holiday)s on %(date)s",
                   holiday=holiday_name, date=format_date(self.env, day, date_format='d MMM y'))
        recount = _("Adding this holiday re-counts that request, and the system refuses a "
                    "request that is over its balance.")
        cards = []
        for leaves, after in groups:
            emp = leaves.employee_id[:1]
            lt = leaves.holiday_status_id[:1]
            unit = 'hour' if lt.request_unit == 'hour' else 'day'
            left = self._left_before(leaves)
            start = min(leaves.mapped('request_date_from'))
            valid_from = min(today, start)
            short = self._short_by(leaves, valid_from, holiday, sum(after.values()))
            refusal = ''
            if not can_change:
                refusal = _('Only time off officers can change a balance.')
            elif emp.company_id.id not in co_ids:
                refusal = _('This person works for a company you are not working in.')
            else:
                refusal = TO.sudo()._change_refusals(emp, lt, today)['add']
            if not refusal and short is None:
                refusal = _("Adding days does not make the system accept this request. "
                            "Open the request instead.")
            for lv in leaves:
                now = round(lv.number_of_hours if unit == 'hour' else lv.number_of_days, 2)
                counted = after.get(lv.id, now)
                dates = self._range_label(lv.request_date_from, lv.request_date_to)
                can_refuse, waiting = self._who_decides(lv)
                words = dict(name=emp.name, days=self._amount_words(counted, unit), kind=lt.name,
                             dates=dates, left=self._amount_words(max(left, 0.0), unit))
                if counted != now:
                    sentence = _("%(name)s has a request for %(days)s of %(kind)s once this holiday "
                                 "is counted (%(dates)s), but only %(left)s left.", **words)
                else:
                    sentence = _("%(name)s has a request for %(days)s of %(kind)s (%(dates)s), "
                                 "but only %(left)s left.", **words)
                cards.append({
                    'id': lv.id, 'leave_id': lv.id,
                    'employee': emp.name or '', 'employee_id': emp.id,
                    'kind': lt.name or '', 'kind_id': lt.id, 'unit': unit,
                    'dates': dates, 'days': now, 'days_counted': counted,
                    'state': lv.state, 'state_label': state_labels.get(lv.state, lv.state),
                    'left_now': left, 'short_by': short,
                    'can_add_days': not refusal, 'add_days_refusal': refusal,
                    'add_label': (_("Add %(amount)s to %(name)s's balance",
                                    amount=self._amount_words(short, unit), name=emp.name)
                                  if short else ''),
                    'valid_from': fields.Date.to_string(valid_from),
                    'reason_default': reason,
                    'can_refuse': can_refuse, 'waiting_for': waiting,
                    'note': (lv.sudo().name or '')[:200],
                    'sentence': sentence,
                    'recount_line': recount,
                })
        TO._approved_controls(cards)
        self._explain_approved(cards)
        return cards

    def _explain_approved(self, cards):
        TO = self.env['pb.timeoff'].sudo(False)
        routed = TO._open_approval_ids([c['id'] for c in cards if c['state'] == 'validate' and not c['change']])
        for card in cards:
            if card['state'] != 'validate' or card['change']:
                continue
            employee = self.env['hr.employee'].sudo().browse(card['employee_id'])
            if TO._own_balance_denied(employee):
                card['change_hint'] = _('This is your own leave, so ask another Time Off officer to change it.')
            elif card['id'] in routed:
                card['change_hint'] = _('Approval is still in progress, so a Time Off officer can change this leave once approval is complete.')
            else:
                card['change_hint'] = _('You cannot edit this request, so ask a Time Off officer with access to change it.')

    # ================================================================ the writers
    @api.model
    def _blocked_error(self, company, calendar, name, day_from, day_to, err):
        """When stock refused a holiday write on ``calendar`` (``err``)
        because a request over its days is over its balance: the plain
        sentence, with what the screen needs to open the guided fix. ``None``
        when that is not the reason (the caller then says stock's sentence as
        before).

        Cheap first: only the people stock's sentence names are checked; a
        sentence naming nobody (no allocation at all) checks everyone over
        those dates. Calendars written before this one in the same write are
        already in place (their rows exist in this transaction)."""
        why = (err.args and err.args[0]) or ''
        holiday = (calendar, [(day_from, day_to)])
        try:
            touched = self._touched_leaves(company, [(day_from, day_to)])
            groups = self._blocking_groups(touched, names_hint=why, holiday=holiday) \
                or self._blocking_groups(touched, holiday=holiday)
        except Exception:                                   # noqa: BLE001 — the plain error still shows
            _logger.warning('pb_timeoff P7: could not read what blocks a holiday', exc_info=True)
            return None
        if not groups:
            return None
        names = ', '.join(sorted({g.employee_id[:1].name or '' for g, _after in groups})[:5])
        can_fix = self._is_admin() and bool(calendar.pb_country_id)
        if can_fix:
            tail = _("Press Fix this to see why and what to do.")
        else:
            tail = _("A Time Off administrator can fix it from the review on TIME OFF › Holiday "
                     "calendar.")
        msg = _("%(holiday)s cannot be added yet: a leave request over these dates is over its "
                "balance (%(names)s), and adding a holiday re-counts it. %(tail)s",
                holiday=name, names=names, tail=tail)
        key = '%s|%s|%s' % (day_from.isoformat(), day_to.isoformat(), name)
        return PbHolidayBlocked(msg, {
            'country': calendar.pb_country_id.code or '', 'calendar_id': calendar.id,
            'calendar_ids': [], 'key': key, 'name': name,
            'label': self._range_label(day_from, day_to), 'can_fix': can_fix, 'names': names,
        })

    @api.model
    def _create_row(self, company, calendar, name, day_from, day_to,
                    country=None, kind=None, calendars=None, extra=None):
        """P7: when a write over several calendars is refused on one of them,
        the guided fix needs the calendars written before it in the same
        write (they hold the holiday by then, as stock checks it)."""
        if calendars is None:
            calendars, _country = self._write_calendars(company, calendar, country)
        try:
            return super()._create_row(company, calendar, name, day_from, day_to, country=country,
                                       kind=kind, calendars=calendars, extra=extra)
        except PbHolidayBlocked as err:
            pay = err.context['pb_holiday_blocked']
            ids = calendars.ids
            if pay.get('calendar_id') in ids:
                pay['calendar_ids'] = ids[:ids.index(pay['calendar_id'])]
            raise

    @api.model
    def _create_one_row(self, company, calendar, name, day_from, day_to, kind=None,
                        extra=None):
        """P7: the same write, in its own savepoint, so that when stock refuses
        it over a request that is over its balance the screen gets the plain
        sentence and the guided fix instead of stock's raw sentence."""
        try:
            with self.env.cr.savepoint():
                return super()._create_one_row(company, calendar, name, day_from, day_to,
                                               kind=kind, extra=extra)
        except UserError as err:
            if isinstance(err, PbHolidayBlocked) or not isinstance(err.__cause__, ValidationError):
                raise
            blocked = self._blocked_error(company, calendar, name, day_from, day_to, err.__cause__)
            if blocked is None:
                raise
            raise blocked from err

    @api.model
    def add_many(self, company_id, lines_text, country=False):
        """P7: keep the guided fix when "Paste a list" names the line."""
        try:
            return super().add_many(company_id, lines_text, country=country)
        except UserError as err:
            cause = err.__cause__
            if isinstance(cause, PbHolidayBlocked) and not isinstance(err, PbHolidayBlocked):
                raise PbHolidayBlocked((err.args and err.args[0]) or '',
                                       cause.context['pb_holiday_blocked']) from err
            raise

    @api.model
    def remove(self, row_id):
        """P7: taking a holiday off is refused by stock the same way (a
        request that would then be over its balance); say it in plain words
        (no guided fix for a removal in this phase)."""
        try:
            with self.env.cr.savepoint():
                return super().remove(row_id)
        except ValidationError as err:
            row = self.env['resource.calendar.leaves'].sudo().browse(int(row_id or 0)).exists()
            raise UserError(_(
                "%(holiday)s cannot be taken off yet: %(why)s Taking a holiday off re-counts the "
                "leave over its days, and the system refuses a request that would then be over "
                "its balance. Fix that request or its balance first.",
                holiday=row.name or '', why=(err.args and err.args[0]) or '')) from err
