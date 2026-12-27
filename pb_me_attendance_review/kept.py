"""Days worked out before, kept so that a month is not worked out on every call.

Nothing here has to be told that something changed. A kept piece carries a KEY:
a hash of everything its days were worked out from, taken from the stored
values themselves, in the same snapshot as the answer. The key is made again on
every call. If one input differs, by whoever and however it was written, the
key differs, the piece is not found and its days are worked out again by the
same code as always (`_day_records` in sheet.py). So a kept piece cannot be
stale, only useless; a missed clean-up costs space, never a wrong answer.
A piece is worked out for the whole company. A day that says something else to
a team's own manager is never taken from it (`_strangers`).

What a day is worked out from, and where it is in the key (`_day_keys`):

==============================================  ==============================
shift (roster row) and its attendance           `roster`, by day and group
clock records, both tables                      `events` / `punches`, of the
                                                day and of the day after;
                                                `senders`
time corrections, overtime decisions            `corrections`, `overtime`
review steps, the state of what they point at   `steps`
recalculations that wait or need a check        `queue`
leave, whatever its state                       `leave`
approved or waiting weeks, locked days          `weeks`, `_locked_dates`
name, code, team, group, joining date, numbers  `_staff_book`, by group
attendance rules, shifts, work rules, zone      `_common_key`, whole rows
the programs                                    `_PROGRAM`, `_program`
==============================================  ==============================

Never kept, because it depends on who looks or on the time: who may see a day,
who confirmed it and whether that was the reader, "at work now", the times
suggested from other days. A public holiday or a work arrangement acts through
the shift and its calculation, which are in the key.
"""
from collections import defaultdict
from datetime import date, datetime, time, timedelta
import hashlib
import json
import logging
from pathlib import Path
from types import CodeType

import psycopg2
from psycopg2 import errors
import pytz

from odoo import api, fields, models
from odoo.addons.pb_clock.models import clock_code, clock_pairing
from odoo.addons.pb_attendance_policy.models import day_evidence
from odoo.addons.pb_timesheet_approval.models import week_freeze

from .review import local

_logger = logging.getLogger(__name__)

#: People are kept in this many groups per day: a change to one person's day
#: works out about a sixteenth of that day again, not all of it.
GROUPS = 16
#: Someone who sees less than one in this many of the company's people is
#: quicker without the kept days: their key covers the whole company.
FEW = 4
#: Days a kept piece may live unchanged, and how many go in one step of the clean-up.
KEEP_DAYS, GC_AT_ONCE = 60, 5000
#: The clock numbers of a company have a row too, on no day in particular.
NO_DAY = date(1970, 1, 1), 0
DAY, HOUR = timedelta(days=1), timedelta(hours=1)

#: The files that turn stored values into a day, read as the server starts:
#: another text, another key. Not the versions of all modules: most releases
#: change nothing here, and the first month after them should be quick too.
_PROGRAM = hashlib.sha256(b''.join(
    [Path(__file__).with_name(name).read_bytes() for name in ('sheet.py', 'review.py', 'kept.py')]
    + [Path(module.__file__).read_bytes() for module in (day_evidence, clock_pairing, clock_code, week_freeze)])).hexdigest()
#: The methods in those files that another module may extend (`_program`).
_STEPS = {
    'pb.team.day.review': ('_day_records', '_sheet_lines', '_seals', '_flags', '_of_rows', '_leave_joined', '_leave_mark'),
    'hr.shift.planning': ('_pb_day_punches', '_pb_excused_dates', '_pb_leave_covers', '_pb_code_owners', '_pb_own_codes'),
    'pb.clock.pairing': ('_code_index', '_code_index_zero_free'),
    'pb.timesheet.freeze': ('frozen_map',),
}

#: {(database, company): (key, owners, unsure)}: one entry per company.
_OWNERS = {}


def digest(*values):
    return hashlib.sha256(repr(values).encode()).hexdigest()


def spelled(code):
    """What a compiled function does, the same text in every process."""
    return repr((code.co_code, code.co_names, code.co_varnames, [
        spelled(value) if isinstance(value, CodeType) else sorted(map(repr, value)) if isinstance(value, frozenset) else repr(value)
        for value in code.co_consts]))


def mark(row):
    """SQL: 64 bits for a set of rows, whatever their order. PostgreSQL's hash
    of a row is a plain sum over its columns, so adding those up would miss two
    rows that swap a value (two people who swap shifts): each row's hash is
    hashed once more before they are added."""
    return f'sum(hashint8extended(hash_record_extended({row}, 0), 1))'


class KeptDays(models.Model):
    """One day of one group of people, as `_day_records` last worked it out for
    the whole company. One row per place: a changed day overwrites its row.

    Keeping is a help, never a duty. Two people who open the same month at the
    same moment must not wait for each other, so a day somebody else is writing
    is left to them, and a write that fails is dropped: the answer it belongs
    to is already worked out."""
    _name = 'pb.team.day.kept'
    _description = 'Attendance days worked out before'

    company = fields.Integer(required=True)
    kind = fields.Char(required=True)
    day = fields.Date(required=True)
    team = fields.Integer(required=True)
    key = fields.Char(required=True)
    body = fields.Text(required=True)
    #: The roster rows in it, '{1,2,3}', for the clean-up.
    shifts = fields.Char()

    _place_uniq = models.UniqueIndex('(company, kind, day, team)')

    def _load(self, company, kind, places):
        """{(day, group): body} for the `places`, {(day, group): key}, whose
        row still has that key."""
        self.env.cr.execute("""
            SELECT k.day, k.team, k.body FROM unnest(%s::date[], %s::int[], %s::text[]) AS p(day, team, key)
              JOIN pb_team_day_kept k ON k.company = %s AND k.kind = %s AND k.day = p.day AND k.team = p.team AND k.key = p.key
            """, [*map(list, zip(*[(*place, key) for place, key in places.items()])), company.id, kind])
        return {(day, team): body for day, team, body in self.env.cr.fetchall()}

    def _keep(self, company, kind, pieces):
        """`pieces`: (day, group, key, body, [roster ids])."""
        cr = self.env.cr
        if not pieces or cr.readonly:
            return
        try:
            with cr.savepoint(flush=False):
                cr.execute("""
                    WITH mine AS MATERIALIZED (
                        SELECT day FROM (SELECT DISTINCT day FROM unnest(%(days)s::date[]) AS d(day)) d
                         WHERE pg_try_advisory_xact_lock(hashtext('pb_team_day_kept'),
                                                         hashtext(concat_ws(' ', %(company)s, %(kind)s, day))))
                    INSERT INTO pb_team_day_kept AS k (company, kind, day, team, key, body, shifts, create_date, write_date)
                    SELECT %(company)s, %(kind)s, day, team, key, body, shifts, now() AT TIME ZONE 'UTC', now() AT TIME ZONE 'UTC'
                      FROM unnest(%(days)s::date[], %(teams)s::int[], %(keys)s::text[], %(bodies)s::text[], %(shifts)s::text[])
                           AS p(day, team, key, body, shifts)
                      JOIN mine USING (day)
                        ON CONFLICT (company, kind, day, team) DO UPDATE
                       SET key = EXCLUDED.key, body = EXCLUDED.body, shifts = EXCLUDED.shifts, write_date = EXCLUDED.write_date
                     WHERE k.key <> EXCLUDED.key
                    """, dict(
                        zip(('days', 'teams', 'keys', 'bodies', 'shifts'), map(list, zip(*(
                            (*piece, '{%s}' % ','.join(map(str, rows))) for *piece, rows in pieces)))),
                        company=company.id, kind=kind),
                    log_exceptions=False)
        except psycopg2.Error as error:
            # Expected now and then: somebody wrote the same day after this
            # request began, or it may only read.
            expected = isinstance(error, (errors.SerializationFailure, errors.ReadOnlySqlTransaction))
            _logger.log(logging.INFO if expected else logging.WARNING,
                        'Attendance days were worked out but not kept: %s', error)

    @api.autovacuum
    def _gc_kept_days(self):
        """What nobody asked to change for long, and every piece with a shift
        that is gone, cancelled, moved to another day or somebody else's. One
        pass over what is kept; at most GC_AT_ONCE pieces, then the cleaner
        saves and calls again."""
        self.env.cr.execute("""
            DELETE FROM pb_team_day_kept WHERE id IN (
                SELECT k.id FROM pb_team_day_kept k
                       LEFT JOIN (SELECT p.id FROM pb_team_day_kept p CROSS JOIN LATERAL unnest(p.shifts::int[]) AS number
                                         LEFT JOIN hr_shift_planning r ON r.id = number AND r.company_id = p.company
                                                   AND r.date = p.day AND r.employee_id %% %s = p.team AND r.state <> 'cancelled'
                                   WHERE r.id IS NULL GROUP BY p.id) wrong ON wrong.id = k.id
                 WHERE wrong.id IS NOT NULL OR k.write_date < now() AT TIME ZONE 'UTC' - %s * interval '1 day'
                 LIMIT %s)
            """, [GROUPS, KEEP_DAYS, GC_AT_ONCE])
        return self.env.cr.rowcount, self.env.cr.rowcount == GC_AT_ONCE


class TeamDayKeys(models.Model):
    _inherit = 'pb.team.day.review'

    def _staff_book(self, company):
        """({employee id: what a day says about the person}, owners, unsure).
        `owners`, `unsure`: see `_pb_code_owners`; worked out again only when
        somebody's number or work status changed."""
        people = self.env['hr.employee'].sudo().with_context(active_test=False).search([('company_id', '=', company.id)])
        numbers = digest([(e.id, e.active, e.pb_clock_code, e.barcode, e.identification_id) for e in people], _PROGRAM)
        place = self.env.cr.dbname, company.id
        known = _OWNERS.get(place)
        if not known or known[0] != numbers:
            Kept = self.env['pb.team.day.kept'].sudo()
            body = Kept._load(company, 'numbers', {NO_DAY: numbers}).get(NO_DAY)
            if body:
                owners, unsure = json.loads(body)
                owners = {int(number): codes for number, codes in owners.items()}
            else:
                owners, unsure = self.env['hr.shift.planning'].sudo()._pb_code_owners(company)
                Kept._keep(company, 'numbers', [(*NO_DAY, numbers, json.dumps([owners, sorted(unsure)]), ())])
            _OWNERS[place] = known = numbers, owners, set(unsure)
        _key, owners, unsure = known
        return {e.id: (e.name, e.barcode, e.pb_clock_code, e.department_id.name, e.pb_attendance_category,
                       str(e.date_of_joining), owners.get(e.id)) for e in people}, owners, unsure

    def _strangers(self, company, first, last, people, team):
        """The shifts of these `people` with a review step of somebody outside
        the `team`: the shift changed hands. `_flags` hides such steps from the
        team's manager, so the day is theirs alone and worked out for them."""
        self.env.cr.execute("""
            SELECT DISTINCT r.id FROM hr_shift_planning r JOIN pb_team_day_review h ON h.roster_id = r.id
             WHERE r.company_id = %s AND r.date BETWEEN %s AND %s AND r.employee_id = ANY(%s) AND h.employee_id <> ALL(%s)
            """, [company.id, first, last, list(people), list(team)])
        return {number for number, in self.env.cr.fetchall()}

    def _common_key(self, company):
        """What every day of the company shares: the attendance rules with
        their shifts, the shifts, the work rules, and the programs."""
        self.env.cr.execute("""
            SELECT (SELECT md5(string_agg(t::text, ',' ORDER BY id)) FROM pb_attendance_policy t),
                   (SELECT md5(string_agg(t::text, ',' ORDER BY id)) FROM pb_attendance_policy_shift t),
                   (SELECT md5(string_agg(t::text, ',' ORDER BY id)) FROM hr_shift_template t),
                   (SELECT md5(string_agg(t::text, ',' ORDER BY id)) FROM pb_work_rules t WHERE company_id = %s)
            """, [company.id])
        return digest(self.env.cr.fetchone(), _PROGRAM, self._program(), pytz.__version__)

    def _program(self):
        """Every version of `_STEPS` in this database, a module's own included.
        Once per loaded registry."""
        registry = self.env.registry
        if not hasattr(registry, 'pb_day_program'):
            found = []
            for model, names in _STEPS.items():
                for parent in type(self.env[model]).__mro__:
                    for name in names:
                        step = vars(parent).get(name)
                        step = getattr(step, '__func__', step)
                        if hasattr(step, '__code__'):
                            found.append((model, name, parent.__module__, spelled(step.__code__)))
            registry.pb_day_program = digest(found)
        return registry.pb_day_program

    def _day_keys(self, company, first, last, kind, staff):
        """{(day, group): key} for every day and group with a shift. A day that
        reaches past its next day (no such shift can be saved) gets None."""
        # Each source hashes a superset of what is read: whole rows, any state
        # that could matter, nobody left out. Too much here only costs work.
        cr, about = self.env.cr, dict(company=company.id, first=first, last=last, groups=GROUPS)
        parts, shifts, weeks, events = defaultdict(list), {}, defaultdict(list), {}
        cr.execute(f"""
            SELECT day, team, max(until), count(*), {mark('line')}
              FROM (SELECT r.date AS day, r.employee_id %% %(groups)s AS team, r.end_datetime AS until,
                           ROW(r.id, r.employee_id, r.state, r.shift_template_id, r.start_datetime, r.end_datetime,
                               r.pb_policy_id, r.pb_day_kind, r.pb_category, r.pb_calculation_status,
                               r.pb_calculation_json, r.pb_normal_hours, r.pb_overtime_hours, r.pb_attendance_id,
                               r.pb_corrected_in, r.pb_corrected_out,
                               a.employee_id, a.check_in, a.check_out, a.write_date) AS line
                      FROM hr_shift_planning r LEFT JOIN hr_attendance a ON a.id = r.pb_attendance_id
                     WHERE r.company_id = %(company)s AND r.date BETWEEN %(first)s AND %(last)s
                       AND r.state <> 'cancelled') roster
             GROUP BY day, team""", about)
        for day, team, until, *found in cr.fetchall():
            shifts[day, team] = until
            parts[day, team].append(('roster', *found))
        cr.execute(f"""
            SELECT e.punch_local::date, count(*), {mark('ROW(e.connector_id, e.user_code, e.punch_local)')}
              FROM pb_clock_connector_event e
             WHERE e.company_id = %(company)s AND e.state IN ('ready', 'posted', 'duplicate')
               AND e.punch_local >= %(first)s AND e.punch_local < %(last)s + 2
             GROUP BY 1""", about)
        for day, *found in cr.fetchall():
            events[day] = found
        cr.execute("""
            WITH shifts AS MATERIALIZED (
                SELECT id, date AS day, employee_id %% %(groups)s AS team FROM hr_shift_planning
                 WHERE company_id = %(company)s AND date BETWEEN %(first)s AND %(last)s AND state <> 'cancelled'
            ), lines AS MATERIALIZED (
                SELECT 'overtime' AS source, r.day, r.team, o::text AS line
                  FROM shifts r JOIN hr_overtime_request o ON o.pb_policy_roster_id = r.id
                UNION ALL
                SELECT 'steps', r.day, r.team, ROW(h.*, c.state, l.state)::text
                  FROM shifts r JOIN pb_team_day_review h ON h.roster_id = r.id
                       LEFT JOIN hr_attendance_correction c ON c.id = h.correction_id
                       LEFT JOIN hr_leave l ON l.id = h.leave_id
                UNION ALL
                SELECT 'queue', r.day, r.team, q::text
                  FROM shifts r JOIN pb_work_recalculation q ON q.roster_id = r.id AND q.state IN ('queued', 'review')
                UNION ALL
                SELECT 'corrections', c.date, c.employee_id %% %(groups)s, c::text
                  FROM hr_attendance_correction c WHERE c.date BETWEEN %(first)s AND %(last)s
                UNION ALL
                SELECT 'leave', d::date, l.employee_id %% %(groups)s, l::text
                  FROM hr_leave l, generate_series(GREATEST(l.request_date_from, %(first)s)::timestamp,
                                                   LEAST(l.request_date_to, %(last)s)::timestamp, interval '1 day') d
                 WHERE l.request_date_from <= %(last)s AND l.request_date_to >= %(first)s
                UNION ALL
                SELECT 'weeks', w.week_start, w.employee_id %% %(groups)s,
                       ROW(w.id, w.employee_id, w.week_start, w.state)::text
                  FROM pb_timesheet_packet w WHERE w.week_start BETWEEN %(first)s - 6 AND %(last)s
            )
            SELECT source, day, team, count(*), sum(hashtextextended(line, 0)), sum(hashtextextended(line, 1))
              FROM lines GROUP BY source, day, team""", about)
        for source, day, team, *found in cr.fetchall():
            (weeks if source == 'weeks' else parts)[day, team].append((source, *found))
        zones = [pytz.timezone(tz) for tz in {p.tz for p in self.env['pb.attendance.policy'].sudo().with_context(
            active_test=False).search([('company_id', '=', company.id)])}]
        punches = self._punch_marks(company, first, last, zones)
        # A record belongs to the zone of the computer that sent it.
        cr.execute('SELECT id, tz FROM pb_clock_connector WHERE company_id = %s ORDER BY id', [company.id])
        senders = cr.fetchall()
        locked = set(self.env['pb.wf.lock'].sudo()._locked_dates(
            company, list({day for day, _team in shifts}))) if 'pb.wf.lock' in self.env else set()
        people = defaultdict(list)
        for number, values in staff.items():
            people[number % GROUPS].append((number, values))
        people = {team: digest(sorted(found, key=lambda p: p[0])) for team, found in people.items()}
        common = self._common_key(company), senders
        keys = {}
        for (day, team), until in shifts.items():
            if until and any(local(until, zone).date() > day + DAY for zone in zones):
                keys[day, team] = None
                continue
            keys[day, team] = digest(
                kind, company.id, str(day), team, common, people.get(team), day in locked, sorted(parts[day, team]),
                sorted(weeks.get((day - DAY * day.weekday(), team), ())),
                [events.get(d) for d in (day, day + DAY)], [punches.get(d) for d in (day, day + DAY)])
        return keys

    def _punch_marks(self, company, first, last, zones):
        """{day: marks of the clock ledger's records of that day}. They are
        kept in UTC and belong to a day on the rules' own clock, so they are
        marked by the hour and the hours put on days here, with the same zone
        table as the answer. An hour next to midnight counts for both days."""
        self.env.cr.execute(f"""
            SELECT date_trunc('hour', punch_utc) AS hour, count(*), {mark('ROW(employee_id, punch_utc)')}
              FROM pb_clock_punch
             WHERE company_id = %s AND punch_utc >= %s AND punch_utc < %s
               AND state IN ('matched', 'paired', 'middle', 'held', 'ignored_duplicate_tap')
             GROUP BY 1 ORDER BY 1""", [
            company.id, datetime.combine(first, time.min) - DAY, datetime.combine(last, time.min) + 3 * DAY])
        marks = defaultdict(list)
        for hour, *found in self.env.cr.fetchall():
            for day in {local(hour + HOUR * n, zone).date() for zone in zones for n in (-1, 0, 1, 2)}:
                marks[day].append((str(hour), *found))
        return marks
