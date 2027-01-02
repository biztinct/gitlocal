"""Replay only the signed-in employee's punches. No public model methods."""
import math
import re
from datetime import datetime, timedelta

from psycopg2 import IntegrityError

from odoo import api, fields, models
from odoo.exceptions import UserError

EPOCH = datetime(1970, 1, 1)
DAY = 86400
UID = re.compile(r'[a-zA-Z0-9_.:-]{1,100}')


def _tap_time(ms, now):
    if type(ms) not in (float, int) or not 0 <= ms < 253402300800000:
        raise ValueError
    captured = (EPOCH + timedelta(milliseconds=ms)).replace(microsecond=0)
    delay = (now - captured).total_seconds()
    if delay < -2147483647:  # Not representable in the seconds field.
        raise ValueError
    # A fast phone still needs an audit trail. A negative delay says the phone
    # was ahead. Keep its original time, but use receipt time for the attendance.
    if delay < -120:
        return captured, now, math.floor(delay)
    return captured, captured, max(0, math.ceil(delay))


class ClockRate(models.Model):
    _name = 'pb.ess.clock.rate'
    _description = 'Saved clock requests'
    _log_access = False

    user_id = fields.Many2one('res.users', required=True, ondelete='cascade')
    times = fields.Json(default=list)
    _once = models.Constraint('UNIQUE(user_id)', 'This account already has a clock limit.')

    @api.model
    def _allow(self, now):
        # Serialize concurrent tabs even when the user belongs to two companies.
        self.env.cr.execute('UPDATE res_users SET write_date=write_date WHERE id=%s', [self.env.uid])
        row = self.sudo().search([('user_id', '=', self.env.uid)], limit=1)
        stamp = (now - EPOCH).total_seconds()
        times = [t for t in row.times or [] if t > stamp - 60]
        if len(times) >= 10:
            return False
        times.append(stamp)
        if row:
            row.times = times
        else:
            self.sudo().create({'user_id': self.env.uid, 'times': times})
        return True


class OfflineClock(models.AbstractModel):
    _inherit = 'pb.ess.workforce'

    @api.model
    def _offline_clock(self, punches, ip_address=None, browser=None):
        _ = self.env._
        now = fields.Datetime.now()
        if not self.env['pb.ess.clock.rate']._allow(now):
            return {'limited': True, 'message': _("Please wait a minute and try again.")}
        if not isinstance(punches, list) or not 1 <= len(punches) <= 20:
            return {'error': True, 'message': _("Send between 1 and 20 clock times at a time.")}
        emp = self._own_employee()
        if not emp:
            return {'error': True, 'message': _("Ask HR to link your account to your employee record.")}
        att = self._lock_clock(emp)
        enabled = self.portal_clock_enabled(emp.company_id)
        results = []

        def order(p):
            ms = p.get('captured_ms') if isinstance(p, dict) else None
            return ms if type(ms) in (int, float) and 0 <= ms < 253402300800000 else -1

        for punch in sorted(punches, key=order):
            uid = punch.get('uid') if isinstance(punch, dict) else None
            if not isinstance(uid, str) or not UID.fullmatch(uid):
                results.append(dict(uid='', result='skipped', message=_("This saved clock time is not valid.")))
                continue
            try:
                with self.env.cr.savepoint():
                    result, message = self._apply_saved_punch(
                        emp, att, punch, now, enabled, ip_address, browser)
            except (UserError, IntegrityError, ValueError, OverflowError):
                result = 'conflict'
                message = _("This clock time clashes with another one. Ask your manager to fix that day.")
            results.append(dict(uid=uid, result=result, message=message))
        return {'results': results, 'clock': self.get_my_clock()}

    @api.model
    def _apply_saved_punch(self, emp, att, punch, now, enabled, ip_address, browser):
        _ = self.env._
        own = [('employee_id', '=', emp.id)]
        uid = punch['uid']
        if att.search_count(own + ['|', ('pb_in_offline_uid', '=', uid),
                                   ('pb_out_offline_uid', '=', uid)], limit=1):
            return 'done', ''
        if not enabled:
            return 'skipped', _("Clocking in is off for your company. Use your usual device.")
        action = punch.get('action')
        try:
            captured, when, delay = _tap_time(punch.get('captured_ms'), now)
        except (ValueError, OverflowError):
            return 'skipped', _("This saved clock time is not valid.")
        if action not in ('in', 'out'):
            return 'skipped', _("This saved clock time is not valid.")
        if now - captured > timedelta(seconds=DAY):
            return 'expired', _("This clock time is over 24 hours old. Ask your manager to fix that day.")

        opened = att.search(own + [('check_out', '=', False)], order='check_in desc', limit=1)
        if opened and when < opened.check_in:
            raise ValueError
        if action == 'in' and opened:
            return 'skipped', _("You are already clocked in.")
        if action == 'out' and not opened:
            return 'skipped', _("You are already clocked out.")
        # Stock checks overlap on closing, but an open row must not straddle
        # a later recorded shift, even if this batch has no matching clock-out.
        if action == 'in' and att.search_count(own + [('check_out', '>', when)], limit=1):
            raise ValueError

        geo = {'mode': 'systray'}
        if getattr(emp.company_id, 'attendance_device_tracking', False):
            try:
                coords = self._clock_coords(punch.get('lat'), punch.get('lng'))
            except OverflowError:
                coords = None
            if coords:
                geo['latitude'], geo['longitude'] = coords
            if ip_address:
                geo['ip_address'] = str(ip_address)[:64]
            if browser:
                geo['browser'] = str(browser)[:64]
        values = {
            'check_' + action: when,
            f'pb_{action}_captured_at': captured,
            f'pb_{action}_late_seconds': delay,
            f'pb_{action}_offline_uid': uid,
        }
        if action == 'in':
            values['pb_entry_source'] = 'portal'
        # The stock toggle stamps "now" first. That long temporary day can break
        # a daily limit although the real clock-out does not, so close directly.
        if opened:
            opened.write(dict(values, **{'out_' + k: v for k, v in geo.items()}))
        else:
            emp.invalidate_recordset(['attendance_state', 'last_attendance_id'])
            if emp.attendance_state == 'checked_in':
                raise ValueError
            emp._attendance_action_change(geo).write(values)
        return 'done', ''
