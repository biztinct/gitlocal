# Part of Payobook. See LICENSE file for full copyright and licensing details.
"""TIMEOFF2 P2 — the request panel's server side.

* ONE request builder (``_pb_request_vals``): the part of the day / the times
  of a request, built the same way for the employee's own form
  (``pb.ess.workforce._leave_vals`` is now a thin caller) and HR's "Apply for"
  drawer (``apply_on_behalf``'s optional keywords).
* ONE day counter (``_pb_count_days``): which days a request counts and which
  it skips, and why. The number is stock's own (``number_of_days`` of a
  ``new()`` request); the list is read from the same calendar, the same leave
  rows and the same window stock counts with, so the two always agree.
* The officer preview (``preview_request``): what HR sees while moving the
  dates. Read-only. What the real create would refuse is found by doing the
  create inside a savepoint that is ALWAYS rolled back (mail, activities and
  the approval route switched off) — the only way to ask stock's balance and
  overlap checks the very question the create asks.
* Approve several at once (``act_many``): each request through the SAME
  ``action_approve`` as ``act``, as the real user, in its own savepoint.
* The context on queue cards (``_queue_ctx``): one ledger call and one
  overlap read per page.

Documents: the checks the employee form has always run (first bytes decide the
kind, 10 MB, five per request) live here now so both doors run the same code.
"""

import base64
import binascii
import logging
import re
from collections import defaultdict
from datetime import datetime, time, timedelta

import pytz

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError

from .pb_timeoff import _QUEUE_STATES

_logger = logging.getLogger(__name__)

#: How big one document may be (the employee form's number).
DOC_MAX_BYTES = 10 * 1024 * 1024
#: The kinds of file a document may be, decided from its own first bytes.
DOC_MIME = ('image/jpeg', 'image/png', 'image/webp', 'application/pdf')
#: How many documents one request may carry.
DOC_MAX = 5
#: Teammates named on the panel before "and N more".
TEAM_CAP = 8
#: Requests approved in one press (the approvals inbox's number).
BULK_MAX = 50
#: A queue page's team read stops here (one query, bounded).
_TEAM_SCAN = 2000
_LIVE = ('confirm', 'validate1', 'validate')


def sniff_mimetype(data):
    """The kind of file from its first bytes; '' when it is none we take."""
    head = bytes(data[:16]) if data else b''
    if head.startswith(b'\xff\xd8\xff'):
        return 'image/jpeg'
    if head.startswith(b'\x89PNG\r\n\x1a\n'):
        return 'image/png'
    if head[:4] == b'RIFF' and head[8:12] == b'WEBP':
        return 'image/webp'
    if head.startswith(b'%PDF'):
        return 'application/pdf'
    return ''


class _Rollback(Exception):
    """Raised to leave the prediction's savepoint the way it came in."""


def _r(value, nd=2):
    return round(float(value or 0.0), nd)


class PbTimeoffRequest(models.AbstractModel):
    _inherit = 'pb.timeoff'

    # ================================================================ builder
    @api.model
    def _pb_parse_hour(self, raw):
        """'09:30' -> 9.5; None when empty; UserError when unreadable."""
        raw = (raw or '').strip() if isinstance(raw, str) else ''
        if not raw:
            return None
        try:
            hh, mm = [int(x) for x in raw.split(':')[:2]]
        except (TypeError, ValueError):
            raise UserError(_("Enter a time as HH:MM, for example 08:30."))
        if not (0 <= hh <= 23 and 0 <= mm <= 59):
            raise UserError(_("Enter a time as HH:MM, for example 08:30."))
        return hh + mm / 60.0

    @api.model
    def _pb_request_vals(self, employee, leave_type, date_from, date_to, period_from=None,
                         period_to=None, hour_from=None, hour_to=None):
        """The values a request is created with: the person, the kind, the
        days and — by the KIND's unit — the part of the day or the times.
        Dates are ``date`` objects already checked by the caller (present,
        readable, last not before first). Raises the sentence that says what
        is wrong."""
        df, dt = date_from, date_to
        unit = leave_type.request_unit or 'day'
        pf = (period_from or '').strip().lower() if isinstance(period_from, str) else ''
        pt = (period_to or '').strip().lower() if isinstance(period_to, str) else ''
        hf = (hour_from or '').strip() if isinstance(hour_from, str) else ''
        ht = (hour_to or '').strip() if isinstance(hour_to, str) else ''
        vals = {
            'employee_id': employee.id,
            'holiday_status_id': leave_type.id,
            'request_date_from': df,
            'request_date_to': dt,
        }
        if unit == 'half_day':
            if df == dt:
                part = pf if pf in ('am', 'pm') else 'full'
                vals['request_date_from_period'] = 'pm' if part == 'pm' else 'am'
                vals['request_date_to_period'] = 'am' if part == 'am' else 'pm'
            else:
                if pf == 'am':
                    raise UserError(_(
                        "When you ask for several days, the first day can be "
                        "a full day or start in the afternoon."))
                if pt == 'pm':
                    raise UserError(_(
                        "When you ask for several days, the last day can be a "
                        "full day or end in the morning."))
                vals['request_date_from_period'] = 'pm' if pf == 'pm' else 'am'
                vals['request_date_to_period'] = 'am' if pt == 'am' else 'pm'
        elif unit == 'hour':
            if df != dt:
                raise UserError(_(
                    "This kind of leave is counted in hours, so it is asked "
                    "for one day at a time. Pick the same first and last "
                    "day."))
            start, end = self._pb_parse_hour(hf), self._pb_parse_hour(ht)
            if start is None or end is None:
                raise UserError(_(
                    "This kind of leave is counted in hours. Enter the time "
                    "you leave and the time you are back."))
            if start >= end:
                raise UserError(_("The end time must be after the start time."))
            vals['request_hour_from'] = start
            vals['request_hour_to'] = end
        else:
            if pf in ('am', 'pm') or pt in ('am', 'pm') or hf or ht:
                raise UserError(_(
                    "This kind of leave is taken in whole days. Choose Full "
                    "day and leave the times empty, or pick a kind of leave "
                    "that can be taken in half days or hours."))
        return vals

    @api.model
    def _pb_dates(self, date_from, date_to):
        """(first, last) as dates, or the sentence that says what is wrong."""
        if not (date_from and date_to):
            raise UserError(_("Pick the first and the last day."))
        try:
            df = fields.Date.to_date(date_from)
            dt = fields.Date.to_date(date_to)
        except (TypeError, ValueError):
            df = dt = None
        if not (df and dt):
            raise UserError(_("Those dates could not be read."))
        if dt < df:
            raise UserError(_("The last day cannot be before the first."))
        return df, dt

    # ================================================================ documents
    @api.model
    def _pb_check_leave_files(self, files, already=0):
        """Every check a document must pass, before anything is created.
        ``files`` is a list of ``(filename, bytes, declared type)``; the
        declared type and the filename's path are never trusted."""
        clean = []
        for item in files or []:
            if not item:
                continue
            filename, data = (tuple(item) + (None, None))[:2]
            if not data:
                continue
            if len(data) > DOC_MAX_BYTES:
                raise UserError(_(
                    "That file is over 10 MB. Try a smaller photo, or a PDF "
                    "of the page."))
            mimetype = sniff_mimetype(data)
            if mimetype not in DOC_MIME:
                raise UserError(_(
                    "A document can be a photo (JPG, PNG or WEBP) or a PDF. "
                    "Choose another file."))
            name = re.split(r'[\\/]', filename or '')[-1]
            name = re.sub(r'[\x00-\x1f]', '', name).strip()[-120:] or (
                'document.pdf' if mimetype == 'application/pdf'
                else 'document.jpg')
            clean.append({'name': name, 'data': data, 'mimetype': mimetype})
        if already + len(clean) > DOC_MAX:
            raise UserError(_(
                "A request can carry up to %s documents.", DOC_MAX))
        return clean

    @api.model
    def _pb_attach_leave_files(self, leave, clean, as_user=False):
        """``as_user``: HR's drawer attaches as the real user (the facade
        never elevates a change); the employee pages attach under sudo after
        their own ownership guard, as they always did."""
        Att = self.env['ir.attachment'] if as_user else self.env['ir.attachment'].sudo()
        created = Att
        for row in clean:
            created |= Att.create({
                'name': row['name'],
                'datas': base64.b64encode(row['data']),
                'mimetype': row['mimetype'],
                'res_model': 'hr.leave',
                'res_id': leave.id,
            })
        return created

    @api.model
    def _pb_decode_files(self, files):
        """The drawer's files ``[{name, data}]`` (data = base64) as the
        ``(filename, bytes, type)`` rows the checks read. A file larger than
        the limit is never decoded whole."""
        out = []
        for row in (files or [])[:DOC_MAX + 1]:
            if not isinstance(row, dict):
                continue
            raw = row.get('data') or ''
            if not isinstance(raw, str):
                continue
            if len(raw) > (DOC_MAX_BYTES * 4) // 3 + 8:
                raise UserError(_(
                    "That file is over 10 MB. Try a smaller photo, or a PDF "
                    "of the page."))
            try:
                data = base64.b64decode(raw.split(',')[-1], validate=False)
            except (binascii.Error, ValueError):
                raise UserError(_(
                    "A document can be a photo (JPG, PNG or WEBP) or a PDF. "
                    "Choose another file."))
            out.append((str(row.get('name') or ''), data, ''))
        return out

    # ================================================================ day counter
    @api.model
    def _pb_count_days(self, employee, leave_type, vals):
        """``{days, hours, unit, counted:[{date, label, share, hours}],
        skipped:[{date, label, reason, name}]}``.

        ``days`` / ``hours`` are stock's own numbers for this request
        (``hr.leave.new(vals)``). ``counted`` and ``skipped`` are read from
        the request's own calendar and window, with the same leave rows
        stock subtracts: a day without attendance is a weekend (or a day
        off), a working day covered by a holiday row (no person) is a
        holiday, one covered by the person's own approved leave is
        ``own_leave``. ``share`` adds up to ``days`` (hours for hour kinds)."""
        emp = employee.sudo()
        lt = leave_type.sudo()
        draft = self.env['hr.leave'].sudo().new(dict(vals))
        unit = lt.request_unit or 'day'
        out = {
            'days': _r(draft.number_of_days, 4),
            'hours': _r(draft.number_of_hours, 4),
            'unit': unit,
            'counted': [],
            'skipped': [],
        }
        start = fields.Date.to_date(vals.get('request_date_from'))
        end = fields.Date.to_date(vals.get('request_date_to')) or start
        if not (start and end and draft.date_from and draft.date_to):
            return out
        include_ph = bool(lt.include_public_holidays_in_duration)
        calendar = draft.resource_calendar_id or emp.resource_calendar_id \
            or emp.company_id.resource_calendar_id
        flexible = bool(emp.is_fully_flexible) if 'is_fully_flexible' in emp._fields else False
        resource = emp.resource_id
        # stock groups a request's hours into days in the PERSON's time zone
        # (`_work_intervals_batch` with no tz), so the list does too
        tz = pytz.timezone(resource.tz or (calendar and calendar.tz) or draft.tz or 'UTC')
        day_from = tz.localize(datetime.combine(start, time.min))
        day_to = tz.localize(datetime.combine(end, time.max))
        # the leave rows stock reads (company-scoped, this request has no row)
        domain = [('time_type', '=', 'leave'),
                  ('company_id', 'in', self.env.companies.ids
                   + list(self.env.context.get('allowed_company_ids') or []))]
        holidays = defaultdict(list)    # date -> [names]
        own = defaultdict(list)         # date -> [kind names]
        Rows = self.env['resource.calendar.leaves'].sudo()
        cal_ids = [False] + ([calendar.id] if calendar else [])
        rows = Rows.search(domain + [
            ('date_from', '<', day_to.astimezone(pytz.utc).replace(tzinfo=None)),
            ('date_to', '>', day_from.astimezone(pytz.utc).replace(tzinfo=None)),
            '|', '&', ('resource_id', '=', False), ('calendar_id', 'in', cal_ids),
            ('resource_id', '=', resource.id or 0)])
        for row in rows:
            a = pytz.utc.localize(row.date_from).astimezone(tz).date()
            b = pytz.utc.localize(row.date_to).astimezone(tz)
            # a row ending exactly at midnight does not cover that day
            b = (b - timedelta(seconds=1)).date()
            d = max(a, start)
            while d <= min(b, end):
                if not row.resource_id:
                    holidays[d].append(row.name or _('Holiday'))
                else:
                    kind = row.holiday_id.holiday_status_id.name if row.holiday_id else ''
                    own[d].append(kind or row.name or '')
                d += timedelta(days=1)

        def label(d):
            return self._fmt_day(d)

        def skip(d, reason, name=''):
            out['skipped'].append({'date': fields.Date.to_string(d), 'label': label(d),
                                   'reason': reason, 'name': name,
                                   'reason_label': self._skip_label(reason, name)})

        if flexible or not calendar or not resource:
            # stock: every calendar day, less the holidays (fully flexible)
            d = start
            while d <= end:
                if holidays.get(d) and not include_ph:
                    skip(d, 'holiday', holidays[d][0])
                else:
                    out['counted'].append({'date': fields.Date.to_string(d), 'label': label(d),
                                           'share': 1.0, 'hours': 0.0})
                d += timedelta(days=1)
            if unit == 'half_day' and out['counted']:
                if vals.get('request_date_from_period') == 'pm':
                    out['counted'][0]['share'] -= 0.5
                if vals.get('request_date_to_period') == 'am':
                    out['counted'][-1]['share'] -= 0.5
            return out

        res = resource
        attend = calendar._attendance_intervals_batch(day_from, day_to, res)[res.id]
        working = defaultdict(float)
        for a, b, meta in attend:
            if any(x._is_work_period() for x in meta.sudo()):
                working[a.date()] += (b - a).total_seconds() / 3600
        win_from = pytz.utc.localize(draft.date_from) if not draft.date_from.tzinfo else draft.date_from
        win_to = pytz.utc.localize(draft.date_to) if not draft.date_to.tzinfo else draft.date_to
        work = calendar._work_intervals_batch(win_from, win_to, res, domain,
                                              compute_leaves=not include_ph)[res.id]
        day_hours = defaultdict(float)
        day_share = defaultdict(float)
        for a, b, meta in work:
            hrs = (b - a).total_seconds() / 3600
            d = a.date()
            day_hours[d] += hrs
            if calendar.flexible_hours:
                day_share[d] += hrs / calendar.hours_per_day if calendar.hours_per_day else 0.0
            else:
                total = sum(meta.mapped('duration_hours'))
                day_share[d] += (sum(meta.mapped('duration_days')) * hrs / total) if total else 0.0
        d = start
        while d <= end:
            if day_hours.get(d, 0.0) > 0.0001:
                share = 1.0 if unit == 'day' else (
                    day_hours[d] if unit == 'hour' else day_share[d])
                out['counted'].append({'date': fields.Date.to_string(d), 'label': label(d),
                                       'share': _r(share, 4), 'hours': _r(day_hours[d], 4)})
            elif working.get(d, 0.0) <= 0.0001:
                skip(d, 'weekend' if d.weekday() >= 5 else 'day_off')
            elif holidays.get(d) and not include_ph:
                skip(d, 'holiday', holidays[d][0])
            elif own.get(d) and not include_ph:
                skip(d, 'own_leave', own[d][0])
            else:
                skip(d, 'day_off')
            d += timedelta(days=1)
        return out

    def _fmt_day(self, d):
        from odoo.tools.misc import format_date
        today = fields.Date.context_today(self)
        return format_date(self.env, d, date_format='EEE d MMM' if d.year == today.year
                           else 'EEE d MMM y')

    def _skip_label(self, reason, name=''):
        if reason == 'weekend':
            return _('Weekend, not counted')
        if reason == 'holiday':
            return _('%s (holiday), not counted', name) if name else _('Holiday, not counted')
        if reason == 'own_leave':
            return _('Already on leave (%s), not counted', name) if name \
                else _('Already on leave, not counted')
        return _('Not a working day, not counted')

    # ================================================================ words
    def _len_label(self, amount, unit):
        point = self.env['res.lang']._get_data(code=self.env.lang or 'en_US').decimal_point or '.'
        shown = self._num(abs(amount)).replace('.', point)
        if unit == 'hour':
            return _('1 hour') if abs(amount) == 1 else _('%s hours', shown)
        if abs(amount) == 0.5:
            return _('Half a day')
        return _('1 day') if abs(amount) == 1 else _('%s days', shown)

    def _first(self, emp):
        """How the panel names a person: the whole name. The first word is
        the family name in Vietnamese and several other naming orders, so it
        is never used alone."""
        return emp.name or ''

    # ================================================================ the drawer's kinds
    def _kind_unpaid(self, lt):
        """A kind not counted against a balance that the business marked
        unpaid (its pay setting, or the approval route's own unpaid rule).
        Only then may a screen say "reduces pay"."""
        # LEAVESETUP P1: the one shared rule — the decided pay setting first,
        # the name/code words only for a kind nobody has decided yet
        from .hr_leave_approval import kind_is_unpaid
        return kind_is_unpaid(lt)

    # ATTREVIEW V6: one home for the extra-hours rule. The attendance review
    # (V5), the employee's own page and HR's drawer all ask here.
    @api.model
    def _pb_from_extra(self, lt):
        """Is this kind paid for with extra hours worked? Such a kind asks for
        no allowance, but the leave rules refuse it when the hours run out."""
        return bool('overtime_deductible' in lt._fields and lt.overtime_deductible
                    and not lt.requires_allocation)

    @api.model
    def _pb_extra_hours(self, emp):
        """The extra hours the leave rules still let this person take off;
        requests that are waiting are already taken out."""
        emp = emp.sudo()
        return self.env['hr.leave'].sudo()._get_deductible_employee_overtime(emp)[emp]

    @api.model
    def _pb_extra_ledger(self, emp, today):
        """The panel's steps, in hours, for the kinds paid for with extra
        hours. ``left`` is the leave rules' own figure; a waiting request is
        already out of it, so it counts as booked here."""
        left = self._pb_extra_hours(emp)
        taken = booked = 0.0
        for lv in self.env['hr.leave'].sudo().search([
                ('employee_id', '=', emp.id), ('state', 'not in', ['refuse', 'cancel']),
                ('holiday_status_id.overtime_deductible', '=', True),
                ('holiday_status_id.requires_allocation', '=', False)]):
            if lv.state == 'validate' and lv.request_date_from <= today:
                taken += lv.number_of_hours or 0.0
            else:
                booked += lv.number_of_hours or 0.0
        return {'given': left + taken + booked, 'taken': taken, 'booked': booked, 'waiting': 0.0,
                'left': left, 'left_if_waiting': left, 'expiring': False}

    @api.model
    def get_apply_kinds(self, employee_id):
        """The kind cards of the "Apply for" drawer for one person: the kinds
        of their country of work (the drawer's old rule, `_apply_types`),
        each with days left and days waiting from the ledger."""
        self._require_officer()
        su = self.sudo()
        try:
            emp = su.env['hr.employee'].browse(int(employee_id or 0)).exists()
        except (TypeError, ValueError):
            emp = su.env['hr.employee']
        if not emp:
            raise UserError(_("Select an employee."))
        if emp.company_id.id not in su._co_ids():
            raise AccessError(_('This person works for a company you are not working in.'))
        return su._pb_apply_kinds_for(emp)

    def _pb_apply_kinds_for(self, emp):
        """The kind cards for one person (sudo; the caller gated). Split out
        of `get_apply_kinds` (TIMESHEETS S2 fix round) so a line manager's
        narrow path (`_pb_report_gate`) offers exactly the same list."""
        su = self.sudo()
        country = su._emp_country(emp)
        chips = [t for t in su._apply_types() if not t['country'] or t['country'] == country]
        kinds = su.env['hr.leave.type'].browse([t['id'] for t in chips]).filtered(
            lambda t: not t.company_id or t.company_id == emp.company_id)
        nums = su._pb_ledger_numbers([emp.id], kinds.ids)
        per_day = su._per_day(emp)[emp.id]
        extra = su._pb_extra_hours(emp) if any(su._pb_from_extra(t) for t in kinds) else 0.0
        rows = []
        for lt in kinds:
            n = nums.get((emp.id, lt.id)) or {}
            from_extra = su._pb_from_extra(lt)
            if from_extra:
                n = {'left': extra}
            k = per_day if lt.request_unit == 'hour' and not from_extra else 1.0
            counted = bool(lt.requires_allocation) or from_extra
            left = _r((n.get('left') or 0.0) * k, 2) if counted else None
            waiting = _r((n.get('waiting') or 0.0) * k, 2)
            unit = 'hour' if lt.request_unit == 'hour' or from_extra else 'day'
            if counted:
                sub = _('hours left') if unit == 'hour' else _('days left')
                if waiting:
                    sub = _('%(left)s · %(n)s waiting', left=sub, n=su._num(waiting))
            else:
                sub = _('unpaid') if su._kind_unpaid(lt) else _('not counted')
            rows.append({
                'id': lt.id, 'name': lt.name or '', 'color': su._type_chip(lt)['color'],
                'request_unit': lt.request_unit or 'day', 'unit': unit, 'counted': counted,
                'left': left, 'waiting': waiting, 'sub': sub,
                'needs_document': bool(lt.support_document),
                'low': bool(counted and left is not None and left <= 0),
            })
        # kinds with days left first (the one picked for you is the first),
        # then counted kinds with nothing left, then kinds not counted
        rows.sort(key=lambda r: (not r['counted'], not (r['left'] or 0) > 0,
                                 (r['name'] or '').lower()))
        name = emp.pb_leave_country_id.name if 'pb_leave_country_id' in emp._fields \
            and emp.pb_leave_country_id else ''
        return {
            'employee': dict(su._emp_card(emp), country=country),
            'country_name': name,
            'country_line': _('Only leave for people working in %s is shown.', name) if name else '',
            'kinds': rows,
        }

    # ================================================================ preview
    def _preview_target(self, employee_id, type_id):
        """(employee, kind) for the officer preview / apply, both checked:
        the person in the current companies, the kind of their country."""
        try:
            emp = self.env['hr.employee'].sudo().browse(int(employee_id or 0)).exists()
        except (TypeError, ValueError):
            emp = self.env['hr.employee'].sudo()
        if not emp:
            raise UserError(_("Select an employee."))
        if emp.company_id.id not in self._co_ids():
            raise AccessError(_('This person works for a company you are not working in.'))
        try:
            lt = self.env['hr.leave.type'].sudo().browse(int(type_id or 0)).exists()
        except (TypeError, ValueError):
            lt = self.env['hr.leave.type'].sudo()
        if not lt:
            raise UserError(_("Select a leave type."))
        if lt.company_id and lt.company_id.id not in self._co_ids():
            raise UserError(_("Select a leave type."))
        country = self._type_country(lt)
        if country and country != self._emp_country(emp):
            raise UserError(_("This leave type is for employees in another country."))
        return emp, lt

    @api.model
    def preview_request(self, employee_id, type_id, date_from, date_to, period_from=False,
                        period_to=False, hour_from=False, hour_to=False, again_of=False):
        """What the "Apply for" panel shows while HR moves the dates.
        Officer gate; the person must be in the current companies; writes
        nothing (the prediction's savepoint is always rolled back)."""
        self._require_officer()
        return self._pb_preview_request(
            employee_id, type_id, date_from, date_to, period_from=period_from,
            period_to=period_to, hour_from=hour_from, hour_to=hour_to, again_of=again_of)

    def _pb_preview_request(self, employee_id, type_id, date_from, date_to, period_from=False,
                            period_to=False, hour_from=False, hour_to=False, again_of=False):
        """The body of `preview_request`, ungated (TIMESHEETS S2 fix round).
        ``self`` decides who the predicted create runs as: the real officer
        (`preview_request`), or sudo for a line manager's narrow path, whose
        real create also runs under sudo after its own gate."""
        su = self.sudo()
        try:
            emp, lt = su._preview_target(employee_id, type_id)
            df, dt = su._pb_dates(date_from, date_to)
            vals = su._pb_request_vals(emp, lt, df, dt, period_from or None, period_to or None,
                                       hour_from or None, hour_to or None)
        except AccessError:
            raise
        except UserError as exc:
            return {'ok': False, 'error': (exc.args and exc.args[0]) or ''}
        vals['name'] = _('Filed by HR')
        out = su._preview_numbers(emp, lt, vals, again_of=again_of)
        pred = self._pb_predict_create(emp, lt, vals, again_of=again_of)
        out.update(pred)
        out['team'] = su._pb_team_away(emp, df, dt)
        short = out['short_by']
        if out['clash']:
            out['blocked'] = True
            out['block_reason'] = out['clash']['label']
        if short and out['counted_kind']:
            if out['blocked']:
                out['short_label'] = _('%(n)s more than %(name)s has.', n=self._len_label(short, out['unit']),
                                       name=self._first(emp))
            else:
                out['short_label'] = _(
                    '%(n)s more than %(name)s has. You can still file it; the balance '
                    'would go %(n)s below zero.', n=self._len_label(short, out['unit']),
                    name=self._first(emp))
        return out

    def _preview_numbers(self, emp, lt, vals, again_of=False, today=None):
        """The numbers every request panel shows (sudo; the caller gated)."""
        today = today or fields.Date.context_today(self)
        count = self._pb_count_days(emp, lt, vals)
        from_extra = self._pb_from_extra(lt)
        unit = 'hour' if lt.request_unit == 'hour' or from_extra else 'day'
        # extra hours are already hours; the ledger is in days
        per_day = self._per_day(emp)[emp.id] if unit == 'hour' and not from_extra else 1.0
        amount = count['hours'] if unit == 'hour' else count['days']
        counted_kind = bool(lt.requires_allocation) or from_extra
        n = self._pb_extra_ledger(emp, today) if from_extra else self._pb_ledger_numbers(
            [emp.id], [lt.id], today=today, with_expiry=True).get((emp.id, lt.id)) or {'given': 0.0, 'taken': 0.0, 'booked': 0.0, 'waiting': 0.0,
                                 'left': 0.0, 'left_if_waiting': 0.0, 'expiring': False}

        projection = self.env['pb.leave.policy.year.opening']._for_dates(
            emp, lt, fields.Date.to_date(vals['request_date_from']), fields.Date.to_date(vals['request_date_to']))
        if projection:
            n = dict(given=projection['left'] + projection['waiting'] + projection['booked'], taken=0,
                     booked=projection['booked'], waiting=projection['waiting'],
                     left=projection['left'] + projection['waiting'])

        def v(x):
            return None if x is None else _r(x * per_day, 2)
        ledger = None
        left_after = left_if_waiting_after = short = None
        expiry_note = projection['note'] if projection else ''
        if counted_kind:
            ledger = {'given': v(n['given'] or 0.0), 'taken': v(n['taken']), 'booked': v(n['booked']),
                      'waiting': v(n['waiting']), 'left': v(n['left'] or 0.0),
                      # TIMEOFF2 P5: days HR took away, so the steps add up
                      'corrected': v(n.get('corrected') or 0.0)}
            left_after = _r(ledger['left'] - amount, 2)
            left_if_waiting_after = _r(left_after - ledger['waiting'], 2)
            short = _r(max(0.0, -(left_if_waiting_after if projection else left_after)), 2)
            exp = n.get('expiring')
            if exp and left_after > 0:
                when = fields.Date.to_date(exp['date'])
                lost = exp['days'] * per_day
                if vals.get('request_date_from') and fields.Date.to_date(vals['request_date_from']) <= when:
                    lost -= amount
                lost = _r(min(max(lost, 0.0), left_after), 2)
                if lost > 0:
                    expiry_note = _('%(n)s would still run out on %(date)s if not used.',
                                    n=self._len_label(lost, unit), date=self._fmt(when, True))
        df = fields.Date.to_date(vals['request_date_from'])
        dt = fields.Date.to_date(vals['request_date_to'])
        clash = self._pb_clash(emp, df, dt, again_of=again_of)
        counted_n = amount
        if counted_n:
            counted_title = (_('Half a day counted') if unit == 'day' and counted_n == 0.5
                             else _('%s counted', self._len_label(counted_n, unit)))
        else:
            counted_title = _('No working days in these dates')
        summary = ''
        if counted_n:
            summary = _('%(n)s of %(kind)s for %(name)s', n=self._len_label(counted_n, unit),
                        kind=lt.name or '', name=emp.name or '')
        return {
            'ok': True,
            'error': '',
            'days': _r(count['days'], 4),
            'hours': _r(count['hours'], 4),
            'amount': _r(amount, 4),
            'unit': unit,
            'kind_unit': lt.request_unit or 'day',
            'days_label': self._len_label(amount, unit),
            'range_label': self._range(df, dt),
            'counted_title': counted_title,
            'counted': count['counted'],
            'skipped': count['skipped'],
            'counted_kind': counted_kind,
            'unpaid': bool(not counted_kind and self._kind_unpaid(lt)),
            'kind': {'id': lt.id, 'name': lt.name or '',
                     'color': self._type_chip(lt)['color']},
            'ledger': ledger,
            'left_after': left_after,
            'left_if_waiting_after': left_if_waiting_after,
            'short_by': short or 0.0,
            'short_label': '',
            'expiry_note': expiry_note,
            'clash': clash,
            'needs_document': bool(lt.support_document),
            'summary': summary,
        }

    def _pb_clash(self, emp, df, dt, again_of=False):
        """The person's own request (not refused, not cancelled) on any of
        these days, or False."""
        dom = [('employee_id', '=', emp.id), ('state', 'in', list(_LIVE)),
               ('request_date_from', '<=', dt), ('request_date_to', '>=', df)]
        try:
            again = int(again_of or 0)
        except (TypeError, ValueError):
            again = 0
        if again:
            dom.append(('id', '!=', again))
        other = self.env['hr.leave'].sudo().search(dom, order='request_date_from, id', limit=1)
        if not other:
            return False
        a, b = self._leave_dates(other)
        rng = self._range(a, b)
        kind = other.holiday_status_id.name or ''
        return {'dates': rng, 'kind': kind,
                'label': _('%(name)s already has leave on %(dates)s (%(kind)s). Pick other dates.',
                           name=self._first(emp), dates=rng, kind=kind)}

    def _pb_team_away(self, emp, df, dt, approved_only=False, private=False):
        """Who else from the same department is off on these days.
        ``private`` (the employee's own form, ruling O7): approved leave only
        and ONLY ``{name, dates}`` per person — no kind, no note, no state."""
        dept = emp.department_id
        empty = {'department': dept.name or '', 'people': [], 'count': 0, 'more': 0,
                 'more_label': '', 'warn': False, 'warn_label': '', 'has_department': bool(dept)}
        if not dept or not (df and dt):
            return empty
        states = ['validate'] if (approved_only or private) else list(_LIVE)
        leaves = self.env['hr.leave'].sudo().search([
            ('employee_id.department_id', '=', dept.id), ('employee_id', '!=', emp.id),
            ('employee_id.active', '=', True), ('employee_id.company_id', 'in', self._co_ids()),
            ('state', 'in', states), ('request_date_from', '<=', dt), ('request_date_to', '>=', df),
        ], order='request_date_from, id', limit=_TEAM_SCAN)
        by = {}
        for lv in leaves:
            a, b = self._leave_dates(lv)
            row = by.get(lv.employee_id.id)
            if row is None:
                by[lv.employee_id.id] = row = {'emp': lv.employee_id, 'a': a, 'b': b, 'approved': False}
            row['a'] = min(row['a'], a)
            row['b'] = max(row['b'], b)
            row['approved'] = row['approved'] or lv.state == 'validate'
        rows = sorted(by.values(), key=lambda r: (r['a'], (r['emp'].name or '').lower(), r['emp'].id))
        people = []
        for r in rows[:TEAM_CAP]:
            item = {'name': r['emp'].name or '', 'dates': self._range(r['a'], r['b'])}
            if not private:
                item.update(id=r['emp'].id,
                            avatar_url='/web/image/hr.employee/%s/avatar_128' % r['emp'].id,
                            state_label=_('approved') if r['approved'] else _('waiting'))
            people.append(item)
        count = len(rows)
        more = max(0, count - TEAM_CAP)
        out = dict(empty, people=people, count=count, more=more)
        if more:
            out['more_label'] = _('and %s more', more)
        if count >= 2:
            out['warn'] = True
            out['warn_label'] = _('%s people from this team are already off then.', count)
        return out

    # ---------------------------------------------------------------- prediction
    def _pb_predict_create(self, emp, lt, vals, again_of=False):
        """``{blocked, block_reason, approval_note, approver_label}`` — what
        ``apply_on_behalf`` would do with these values, found by doing the
        create AS THE REAL USER inside a savepoint that is always rolled
        back. Mail, activities, tracking and the approval route are off for
        that create; the past-date rule and (for kinds approved at once) the
        policy checks are asked explicitly, as the real create asks them."""
        out = {'blocked': False, 'block_reason': '', 'approval_note': '', 'approver_label': ''}
        Leave = self.env['hr.leave'].with_context(
            leave_fast_create=True, mail_create_nolog=True, mail_create_nosubscribe=True,
            mail_notrack=True, tracking_disable=True, mail_activity_automation_skip=True,
            mail_notify_force_send=False)
        rvals = dict(vals)
        if again_of:
            try:
                old = self.env['hr.leave'].sudo().browse(int(again_of)).exists()
            except (TypeError, ValueError):
                old = self.env['hr.leave']
            if old:
                rvals['pb_again_of_id'] = old.id
                old._pb_again_carry(rvals)
        try:
            with self.env.cr.savepoint():
                Leave._pb_backdate_verdict(dict(rvals), as_officer=Leave._pb_is_officer())
                leave = Leave.create(rvals)
                leave.flush_recordset()
                out['approver_label'] = self.sudo()._pb_approver_label(leave.sudo())
                if hasattr(leave, '_pb_validate_policy'):
                    try:
                        with self.env.cr.savepoint():
                            leave.sudo()._pb_validate_policy(preview=True)
                    except (UserError, ValidationError) as exc:
                        msg = (exc.args and exc.args[0]) or ''
                        if lt.leave_validation_type == 'no_validation':
                            out['blocked'] = True
                            out['block_reason'] = msg
                        else:
                            out['approval_note'] = _('Before it can be approved: %s', msg)
                raise _Rollback()
        except _Rollback:
            pass
        except (UserError, ValidationError, AccessError) as exc:
            out['blocked'] = True
            out['block_reason'] = (exc.args and exc.args[0]) or str(exc)
        except Exception:  # noqa: BLE001 — a preview never breaks the drawer
            _logger.warning('pb_timeoff: the request prediction failed', exc_info=True)
        if not out['approver_label']:
            try:
                draft = self.env['hr.leave'].sudo().new(dict(vals))
                out['approver_label'] = self._pb_stock_approver_label(draft)
            except Exception:  # noqa: BLE001
                out['approver_label'] = ''
        return out

    def _pb_names(self, users):
        names = [u.name for u in users if u.name]
        if not names:
            return ''
        if len(names) <= 3:
            return ', '.join(names)
        return _('%(names)s and %(n)s more', names=', '.join(names[:3]), n=len(names) - 3)

    def _pb_approver_label(self, leave):
        """Who decides first (ruling L10). The approval route's own read of
        its first step when the company runs leave through it, else the
        kind's own approval setting. Unknown → ''. Never a made-up name."""
        try:
            managed = leave._leave_engine_managed() if hasattr(leave, '_leave_engine_managed') else False
        except Exception:  # noqa: BLE001
            managed = False
        if not managed:
            return self._pb_stock_approver_label(leave)
        try:
            engine = self.env['biz.approval.engine'].sudo()
            ctx = leave._approval_context()
            ctx['process_key'] = 'leave'
            process = self.env['biz.approval.process']._by_key('leave')
            company = self.env['res.company'].sudo().browse(int(ctx['company_id']))
            _b, version, _t, error = engine._resolve_binding(
                company, process, ctx.get('scope_keys'), ctx.get('kind_key'))
            if error or not version:
                return ''
            prev = engine.preview(version, ctx)
        except Exception:  # noqa: BLE001 — the line is a help, never a blocker
            _logger.info('pb_timeoff: the approval route could not be previewed', exc_info=True)
            return ''
        steps = [s for s in prev.get('steps') or [] if s.get('included') and s.get('kind') != 'notify']
        if not steps:
            return _('Approved at once. Nobody needs to approve it.')
        if any(s.get('kind') == 'fast' for s in steps):
            return _('Approved at once and recorded.')
        first = steps[0]
        names = [p.get('name') for p in first.get('people') or [] if p.get('name')]
        if not names:
            return ''
        who = ', '.join(names[:3]) if len(names) <= 3 else _(
            '%(names)s and %(n)s more', names=', '.join(names[:3]), n=len(names) - 3)
        rest = len(steps) - 1
        if not rest:
            return _('Goes to %s for approval.', who)
        if rest == 1:
            return _('Goes to %s first, then one more approval step.', who)
        return _('Goes to %(who)s first, then %(n)s more approval steps.', who=who, n=rest)

    def _pb_stock_approver_label(self, leave):
        kind = leave.holiday_status_id
        validation = kind.leave_validation_type or 'hr'
        emp = leave.employee_id.sudo()
        manager = emp.leave_manager_id or emp.parent_id.user_id
        hr = kind.responsible_ids
        if validation == 'no_validation':
            return _('Approved at once. Nobody needs to approve it.')
        if validation == 'manager':
            who = self._pb_names(manager or hr)
            return _('Goes to %s for approval.', who) if who else ''
        if validation == 'hr':
            who = self._pb_names(hr)
            return _('Goes to %s for approval.', who) if who else _('Goes to the HR team for approval.')
        if validation == 'both':
            first = self._pb_names(manager or hr)
            then = self._pb_names(hr)
            if not first:
                return ''
            if then:
                return _('Goes to %(first)s first, then to %(then)s.', first=first, then=then)
            return _('Goes to %s first, then to the HR team.', first)
        return ''

    # ================================================================ queue context
    def _queue_ctx(self, leaves):
        """``{leave id: {left, after, counted_kind, unit, team_names,
        team_count, department}}`` for the requests still waiting, in batch:
        one ledger call for the page and one overlap read (R14)."""
        waiting = leaves.filtered(lambda lv: lv.state in _QUEUE_STATES)
        if not waiting:
            return {}
        today = fields.Date.context_today(self)
        emps = waiting.employee_id
        kinds = waiting.holiday_status_id
        nums = self._pb_ledger_numbers(emps.ids, kinds.ids, today=today)
        hour_emps = waiting.filtered(lambda lv: lv.holiday_status_id.request_unit == 'hour').employee_id
        per_day = self._per_day(hour_emps) if hour_emps else {}
        # one read: everybody off in these departments during the page's span
        depts = emps.department_id
        span = [self._leave_dates(lv) for lv in waiting]
        span = [(a, b) for a, b in span if a and b]
        others = self.env['hr.leave']
        if depts and span:
            lo = min(a for a, _b in span)
            hi = max(b for _a, b in span)
            others = self.env['hr.leave'].search([
                ('employee_id.department_id', 'in', depts.ids),
                ('employee_id.active', '=', True),
                ('employee_id.company_id', 'in', self._co_ids()),
                ('state', 'in', list(_LIVE)),
                ('request_date_from', '<=', hi), ('request_date_to', '>=', lo),
            ], order='request_date_from, id', limit=_TEAM_SCAN)
        by_dept = defaultdict(list)
        for o in others:
            a, b = self._leave_dates(o)
            by_dept[o.employee_id.department_id.id].append((o.employee_id, a, b))
        out = {}
        for lv in waiting:
            emp, lt = lv.employee_id, lv.holiday_status_id
            k = per_day.get(emp.id, 8.0) if lt.request_unit == 'hour' else 1.0
            unit = 'hour' if lt.request_unit == 'hour' else 'day'
            counted = bool(lt.requires_allocation)
            left = after = None
            if counted:
                n = nums.get((emp.id, lt.id)) or {}
                left = _r((n.get('left') or 0.0) * k, 2)
                after = _r(left - (lv.number_of_days or 0.0) * k, 2)
            a, b = self._leave_dates(lv)
            names, seen = [], set()
            dept = emp.department_id
            if dept and a and b:
                for e2, x, y in by_dept.get(dept.id, []):
                    if e2.id == emp.id or e2.id in seen or not (x and y) or x > b or y < a:
                        continue
                    seen.add(e2.id)
                    names.append(self._first(e2))
            out[lv.id] = {
                'left': left, 'after': after, 'counted_kind': counted, 'unit': unit,
                'unpaid': bool(not counted and self._kind_unpaid(lt)),
                'department': dept.name or '',
                'team_names': names[:TEAM_CAP], 'team_count': len(names),
            }
        return out

    # ================================================================ waiting for someone else
    def _pb_routed(self, leave):
        """True when this request is decided on the approval route."""
        try:
            return bool(leave and leave.sudo()._leave_engine_managed())
        except Exception:  # noqa: BLE001 — a sentence helper never breaks a press
            return False

    def _pb_waiting_for(self, leave):
        """"This request is waiting for <name>, not for you." (ruling A17).
        The names are the open seats of the step that is waiting, read AS THE
        REAL USER: a name this user may not read becomes "someone else"."""
        names = ''
        try:
            request = leave.sudo()._leave_open_request()
            step = request.step_ids.filtered(lambda s: s.status == 'active').sorted('sequence')[:1]
            users = step.seat_ids.filtered(lambda s: s.status == 'open').mapped('acting_user_id')
            users = users.filtered(lambda u: u.id != self.env.uid)
            if users:
                mine = users.with_env(self.env)
                mine.check_access('read')
                names = self._pb_names(mine)
        except (AccessError, UserError):
            names = ''
        except Exception:  # noqa: BLE001 — a sentence helper never breaks a press
            _logger.info('pb_timeoff: who decides this step could not be read', exc_info=True)
            names = ''
        if names:
            return _("This request is waiting for %s, not for you.", names)
        return _("This request is waiting for someone else, not for you.")

    # ================================================================ approve several
    @api.model
    def act_many(self, leave_ids):
        """Approve up to 50 requests in one press. Each one alone, in its own
        savepoint, through the SAME ``action_approve`` ``act`` uses, AS THE
        REAL USER (a request routed through the approval engine is decided
        there, with its seats and independence rules). One that cannot be
        approved comes back ``ok: False`` with the reason and is left exactly
        as it was; the others are not undone."""
        self._require_officer()
        ids = []
        for raw in leave_ids or []:
            try:
                i = int(raw)
            except (TypeError, ValueError):
                continue
            if i > 0 and i not in ids:
                ids.append(i)
        if not ids:
            raise UserError(_("Tick at least one request to approve."))
        if len(ids) > BULK_MAX:
            raise UserError(_("Approve at most %s requests at a time.", BULK_MAX))
        bulk_ok = True
        process = self.env['biz.approval.process']._by_key('leave') \
            if 'biz.approval.process' in self.env else None
        if process is not None and process:
            # "several at once, with a confirmation" belongs to bank-detail
            # changes only; this screen has no such check, so only a plain
            # "several at once" lets an engine-routed request through here
            bulk_ok = bool(process.bulk_ok)
        Leave = self.env['hr.leave']
        results = []
        for i in ids:
            leave = Leave.browse(i)
            seen = leave.sudo().exists()
            row = {'id': i, 'ok': False, 'state': '', 'state_label': '', 'error': '',
                   'name': seen.employee_id.name or '' if seen else ''}
            try:
                if not seen or seen.employee_id.company_id.id not in self._co_ids():
                    raise UserError(_("This leave request no longer exists."))
                if seen.state not in _QUEUE_STATES:
                    raise UserError(_("This request is no longer waiting for approval."))
                if not bulk_ok and seen._leave_engine_managed():
                    raise UserError(_(
                        "Requests like this one are approved one at a time. Open it to approve it."))
                with self.env.cr.savepoint():
                    leave.action_approve()
                row['ok'] = True
            except AccessError as exc:
                # a routed request whose step is someone else's: the access
                # error's own words are a programmer's, never the reason
                # (TIMEOFF2 P3, ruling A17: the same sentence as one press)
                row['error'] = self._pb_waiting_for(seen) if self._pb_routed(seen) \
                    else ((exc.args and exc.args[0]) or str(exc))
            except (UserError, ValidationError) as exc:
                row['error'] = (exc.args and exc.args[0]) or str(exc)
            seen.invalidate_recordset()
            if seen:
                state, label = self._state_label(seen)
                row['state'], row['state_label'] = state, label
            results.append(row)
        return results
