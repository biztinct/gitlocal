"""TIMESHEETS stage 3 fix round 1 — the screen shows what pay uses.

Pay reads a person's clock times in their attendance rules' zone first
(`pb.clock.payroll._tz`: the policy zone, then the shift ladder). The person's
own zone is set silently by browser sign-in and login linking, so it must not
be the first thing that decides a shown clock time.

This puts the person's attendance rules' zone FIRST in the ONE zone helper,
`hr.attendance._pb_local_tz` (pb_hr_workforce). Everything that shows or
counts a clock time in the Timesheets area goes through that helper, so there
is no second ladder. Without rules the helper's own order applies (person's
zone → work schedule zone → UTC), which is pay's own fallback.

A junk rules zone reads as UTC, exactly like pay (`_tz` returns UTC on an
unknown name; it does not fall through to the person's zone).

Cost: the caller's `_cache` holds one answer per person. The first lookup
reads `pb_attendance_policy_id` for the whole prefetch batch of employees in
one query and the rules' zones in one more, never one query per person-day.
"""
import pytz

from odoo import api, models


class HrAttendanceZone(models.Model):
    _inherit = 'hr.attendance'

    @api.model
    def _pb_local_tz(self, employee, _cache=None):
        cache = _cache if _cache is not None else {}
        key = employee.id if employee else 0
        tzinfo = cache.get(key)
        if tzinfo is not None:
            return tzinfo
        name = False
        if employee:
            try:
                name = employee.sudo().pb_attendance_policy_id.tz
            except Exception:  # noqa: BLE001 — a vanished id falls back below
                name = False
        if not name:
            return super()._pb_local_tz(employee, cache)
        try:
            tzinfo = pytz.timezone(name)
        except Exception:  # noqa: BLE001 — pay reads a junk rules zone as UTC too
            tzinfo = pytz.UTC
        cache[key] = tzinfo
        return tzinfo
