# Part of Payobook. See LICENSE file for full copyright and licensing details.
"""TIMEOFF2 P4 — a holiday belongs to a country of work (design B, FACTS F32).

Stock has no country on a holiday (F24): it filters holiday rows by working-
hours CALENDAR. Every company here already has one calendar per country of
work in practice (the payroll's time-zone copies, F27). So a holiday belongs
to a country by sitting on that country's calendars, and stock's own calendar
filter does the counting. This file only says which country a calendar, a
holiday row and an import batch belong to.

THE ONE THING THAT MUST NOT GO WRONG (ledger G3, FACTS F25). Any create /
write / unlink of a holiday row makes stock re-count every open or approved
leave of that company over those dates, can refuse leave and tells people.
So nothing here ever calls ``write()`` on a holiday row:

* the columns are added by the 19.0.1.20.0 pre-migration and filled by plain
  SQL (``_pb_backfill_countries``) — no ORM write, no ``write_date`` change;
* ``resource.calendar.leaves.pb_country_id`` is a stored COMPUTED field: when
  an officer corrects a calendar's country, the ORM recomputes it through its
  low-level flush (``_write_multi``), which never runs the stock ``write``
  override that re-counts leave.
"""

import logging

import pytz

from odoo import _, api, fields, models

_logger = logging.getLogger(__name__)

#: The time zones the payroll's calendar copies use for a country of work
#: (pb_hr_payroll_formula ``COUNTRY_TIMEZONES``), read first.
_TZ_COUNTRY = {
    'Asia/Ho_Chi_Minh': 'VN', 'Asia/Saigon': 'VN', 'Asia/Kolkata': 'IN', 'Asia/Calcutta': 'IN',
    'Asia/Singapore': 'SG', 'Asia/Kuala_Lumpur': 'MY', 'Asia/Jakarta': 'ID',
    'Asia/Bangkok': 'TH', 'Asia/Phnom_Penh': 'KH', 'Asia/Manila': 'PH',
}


def tz_country_code(tz):
    """The country a time zone belongs to, or '' when it is shared or none
    (UTC, Europe/…, a zone used by several countries)."""
    if not tz:
        return ''
    if tz in _TZ_COUNTRY:
        return _TZ_COUNTRY[tz]
    hits = [code for code, zones in pytz.country_timezones.items() if tz in zones]
    return hits[0] if len(hits) == 1 else ''


class ResourceCalendarCountry(models.Model):
    _inherit = 'resource.calendar'

    pb_country_id = fields.Many2one(
        'res.country', string='Country of work', index=True, copy=False,
        help='The country whose public holidays this working-hours calendar follows. '
             'Changing it moves no holiday.')

    @api.model
    def _pb_default_country(self, vals):
        """A new calendar's country: a time-zone copy takes its zone's
        country; anything else its company's."""
        Country = self.env['res.country'].sudo()
        if vals.get('pb_timezone_origin_id'):
            code = tz_country_code(vals.get('tz'))
            if code:
                country = Country.search([('code', '=', code)], limit=1)
                if country:
                    return country
        company = self.env['res.company'].sudo().browse(vals.get('company_id')).exists() \
            if vals.get('company_id') else self.env.company
        return company.sudo().country_id

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if not vals.get('pb_country_id'):
                country = self._pb_default_country(vals)
                if country:
                    vals['pb_country_id'] = country.id
        return super().create(vals_list)


class ResourceCalendarLeavesCountry(models.Model):
    _inherit = 'resource.calendar.leaves'

    # Stored and computed on purpose: a correction of a calendar's country
    # reaches its rows through the ORM's flush, never through ``write()``
    # (module docstring). The 19.0.1.20.0 migration adds and fills the column
    # by SQL so the upgrade computes nothing.
    pb_country_id = fields.Many2one(
        'res.country', string='Country of work', index=True,
        compute='_compute_pb_country_id', store=True, compute_sudo=True)

    @api.depends('calendar_id.pb_country_id', 'company_id')
    def _compute_pb_country_id(self):
        for row in self:
            row.pb_country_id = row.calendar_id.pb_country_id \
                or row.company_id.sudo().country_id


class HolidayBatchCountry(models.Model):
    _inherit = 'pb.holiday.batch'

    country_id = fields.Many2one(
        'res.country', string='Country of work', readonly=True,
        default=lambda self: self.env.company.country_id)


class PbHolidaysBackfill(models.AbstractModel):
    _inherit = 'pb.holidays'

    @api.model
    def _pb_backfill_countries(self):
        """Fill the country of every calendar that has none, then derive the
        rows' and batches' country — plain SQL, idempotent, one log line per
        calendar. Never touches a holiday row through the ORM (G3).

        A calendar's country: the most common country of work (P1's stored
        ``pb_leave_country_id``) of the active people on it; with nobody on
        it, the country of its time zone when it is a payroll copy; else its
        company's country."""
        cr = self.env.cr
        self.env.flush_all()
        cr.execute("SELECT 1 FROM information_schema.columns WHERE table_name = 'resource_calendar' "
                   "AND column_name = 'pb_timezone_origin_id'")
        has_origin = bool(cr.fetchone())
        cr.execute("""
            SELECT rc.id, rc.name, rc.tz, rc.company_id, p.country_id, %s
              FROM resource_calendar rc
         LEFT JOIN res_company c ON c.id = rc.company_id
         LEFT JOIN res_partner p ON p.id = c.partner_id
             WHERE rc.pb_country_id IS NULL
          ORDER BY rc.id
        """ % ('rc.pb_timezone_origin_id' if has_origin else 'NULL'))
        calendars = cr.fetchall()
        majority = {}
        if calendars:
            cr.execute("""
                SELECT v.resource_calendar_id, e.pb_leave_country_id, count(*)
                  FROM hr_employee e
                  JOIN hr_version v ON v.id = e.current_version_id
                 WHERE e.active AND e.pb_leave_country_id IS NOT NULL
                   AND v.resource_calendar_id = ANY(%s)
              GROUP BY 1, 2
              ORDER BY 1, 3 DESC, 2
            """, [[c[0] for c in calendars]])
            for cal_id, country_id, count in cr.fetchall():
                majority.setdefault(cal_id, (country_id, count))
        codes = {}
        cr.execute("SELECT code, id FROM res_country")
        for code, cid in cr.fetchall():
            codes[code] = cid
        filled = 0
        for cal_id, name, tz, company_id, company_country, origin in calendars:
            country_id, why = None, ''
            if cal_id in majority:
                country_id = majority[cal_id][0]
                why = 'people on it (%s)' % majority[cal_id][1]
            elif origin and tz_country_code(tz) in codes:
                country_id = codes[tz_country_code(tz)]
                why = 'time zone %s' % tz
            elif company_country:
                country_id = company_country
                why = 'company country'
            if not country_id:
                _logger.info('pb_timeoff P4 backfill: calendar %s (%s) left without a country '
                             '(no people, no country time zone, no company country)', cal_id, name)
                continue
            cr.execute("UPDATE resource_calendar SET pb_country_id = %s WHERE id = %s "
                       "AND pb_country_id IS NULL", [country_id, cal_id])
            filled += 1
            code = next((c for c, i in codes.items() if i == country_id), '?')
            _logger.info('pb_timeoff P4 backfill: calendar %s (%s) -> %s, from %s',
                         cal_id, name, code, why)
        # the rows: their calendar's country, else their company's. Only rows
        # whose value differs are touched, and only this column (no
        # write_date, no ORM write: G3).
        cr.execute("""
            UPDATE resource_calendar_leaves l
               SET pb_country_id = x.country_id
              FROM (SELECT l2.id, COALESCE(rc.pb_country_id, p.country_id) AS country_id
                      FROM resource_calendar_leaves l2
                 LEFT JOIN resource_calendar rc ON rc.id = l2.calendar_id
                 LEFT JOIN res_company c ON c.id = l2.company_id
                 LEFT JOIN res_partner p ON p.id = c.partner_id) x
             WHERE x.id = l.id AND l.pb_country_id IS DISTINCT FROM x.country_id
        """)
        rows = cr.rowcount
        cr.execute("""
            UPDATE pb_holiday_batch b
               SET country_id = p.country_id
              FROM res_company c JOIN res_partner p ON p.id = c.partner_id
             WHERE c.id = b.company_id AND b.country_id IS NULL AND p.country_id IS NOT NULL
        """)
        batches = cr.rowcount
        _logger.info('pb_timeoff P4 backfill: %s calendars given a country, %s holiday rows and '
                     '%s import batches given their country (no holiday row written through the ORM)',
                     filled, rows, batches)
        self.env.invalidate_all()
        return {'calendars': filled, 'rows': rows, 'batches': batches}
