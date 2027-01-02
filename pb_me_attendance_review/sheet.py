"""Team checks are evidence only. No timesheet packet, payroll or OT writes."""
from base64 import b64decode, b64encode
from collections import defaultdict, Counter
from datetime import timedelta, datetime, time
import hashlib
import json
import logging
import sys

import pytz

from odoo import fields, models, _
from odoo.exceptions import AccessError, UserError
from odoo.tools import SQL

from . import kept as kept_days
from .kept import GROUPS
from .review import CALM, CLOSER, local

_logger = logging.getLogger(__name__)

#: What the sheet reads from a roster row and from its attendance.
ROW = ['employee_id', 'date', 'state', 'shift_template_id', 'start_datetime', 'end_datetime', 'pb_policy_id',
       'pb_day_kind', 'pb_category', 'pb_calculation_status', 'pb_calculation_json', 'pb_normal_hours',
       'pb_overtime_hours', 'pb_attendance_id']
CLOCK = ['employee_id', 'check_in', 'check_out', 'write_date']
CLEAR = 'In timesheets; attendance and overtime approval required'

#: A period of more days than this may be answered light (Light below).
LONG = 7
#: How many days one `timesheet_days` call may ask for.
DAYS_AT_ONCE = 200
STATES = ('check', 'ready', 'wait', 'yes')

#: Same text as json.dumps(value, default=str, sort_keys=True).
_ENCODER = json.JSONEncoder(default=str, sort_keys=True)
#: Days this process has read, by (database, roster row): (version, line).
#: The version names the stored row and its attendance as PostgreSQL wrote them
#: (xmin, ctid): any later write, by anybody, gives another one, so a kept day
#: cannot be stale. Who may see a day is asked of the database every time.
_DAYS = {}
_DAYS_MAX = 40000


class Confirmation(models.Model):
    _name = 'pb.team.day.confirmation'
    _description = 'Preliminary team attendance check'
    _order = 'id desc'

    # Private record of the current confirmation per day. create_uid is the
    # authenticated reviewer. Not a history: Undo / Reopen (unconfirm_days)
    # deletes the row, and only a server log line records that it happened.
    roster_id = fields.Many2one('hr.shift.planning', required=True, index=True, ondelete='cascade')
    company_id = fields.Many2one('res.company', required=True, index=True)
    employee_id = fields.Many2one('hr.employee', required=True, index=True)
    signature = fields.Char(required=True)
    _unique = models.Constraint('UNIQUE(roster_id, signature)', 'This day has already been confirmed.')


def minutes(value):
    return round((value or 0) * 60)


def clock(hour):
    m = minutes(hour) % 1440
    return f'{m//60:02d}:{m%60:02d}'


def read_proof(text):
    """(canonical text for the signature, the few values the sheet shows)."""
    if not text:
        return '{}', {}
    try:
        proof = json.loads(text)
    except (ValueError, TypeError):
        proof = {}
    if not isinstance(proof, dict):
        proof = {}
    return _ENCODER.encode(proof), {k: proof[k] for k in (
        'work_rules_id', 'break_hours', 'late_minutes', 'penalty_hours', 'category') if k in proof}


class Proof:
    """A day's stored calculation: the values shown, and `seals`, the
    signature's hash up to the end of what the row itself says, by (company,
    zone, work rules). The long text is let go once it has been hashed."""
    __slots__ = ('text', 'values', 'seals')

    def __init__(self, text):
        self.text, self.values = read_proof(text)
        self.seals = {}


def hm(value):
    return f'{value.hour:02d}:{value.minute:02d}'


def stamp(value):
    """A date or time the way json.dumps(default=str) writes it in the facts."""
    return f'"{value}"' if value else 'null' if value is None else 'false'


def plain(model, domain, names, order=None, link=None, linked=()):
    """(id, *names) for every record in ONE query, as the database holds them
    (a link is its id, an empty value is None). For lists of thousands, where
    building records costs more than reading them. `linked` are fields of the
    record behind `link`, read in the same query. `model` must be sudo."""
    query = model._search(domain, order=order)
    columns = [SQL.identifier(query.table, 'id')]
    columns += [model._field_to_sql(query.table, name, query) for name in names]
    if linked:
        other = model[link]
        alias = query.left_join(query.table, link, other._table, 'id', link)
        columns += [other._field_to_sql(alias, name, query) for name in linked]
    return model.env.execute_query(query.select(*columns))


class LocalTimes:
    """`local()` for many times in one zone: the zone is asked once per UTC
    day, and every time on a day when the clocks change."""
    def __init__(self, zone):
        self.zone, self.days = zone, {}

    def __call__(self, value):
        day = value.date()
        if day not in self.days:
            start = datetime.combine(day, time.min)
            stop = start + timedelta(days=1)
            before, after = local(start, self.zone) - start, local(stop, self.zone) - stop
            self.days[day] = before if before == after else None
        gap = self.days[day]
        return local(value, self.zone) if gap is None else value + gap


class Light:
    """A long period in short lists: one per day, with only what the board,
    the calendar, the counters, the filters and Confirm use. What many days
    share is said once and pointed at by number. The page turns every list
    back into a row (`openLight` in review.js, same order as `row`), and asks
    `timesheet_days` for the full one when somebody opens the day."""
    def __init__(self, first):
        self.first, self.staff, self.kinds, self.shifts, self.policies = first, {}, {}, {}, set()

    @staticmethod
    def record(number, emp, day, state, kind, night, shift, first, last, hours, seal, leave, taps):
        """`hours`: normal, overtime, break, late and deducted minutes, or None.
        The day, the kind and the shift are still what they are here: their
        places in the answer's own tables are filled in by `row`."""
        record = [
            number, emp, None, STATES.index(state), kind, night | bool(last and last.date() > day) << 1, shift,
            first.hour * 60 + first.minute if first else None, last.hour * 60 + last.minute if last else None,
            *(hours or (None,) * 5), seal, leave or None,
            # The list guesses the missing side from the day's own records.
            None if first or last else [hm(p) for p in taps if p.date() == day] or None]
        while record[-1] is None:
            record.pop()
        return record

    def row(self, record, offset, yes, live, mine):
        """The record as it goes out, `offset` days into the period."""
        record[2] = offset
        if yes:
            record[3] = STATES.index('yes')
        record[4] = self.kinds.setdefault(record[4], len(self.kinds))
        record[5] |= live << 2 | mine << 3
        record[6] = self.shifts.setdefault(record[6], len(self.shifts))
        return record


def proposal(taps, row, rules):
    """Only offer observed pairs with one clear shift. Never make up a missing swipe."""
    if len(taps) < 2 or taps[0].date() != row.date:
        return
    options = []
    templates = row.pb_policy_id.shift_ids.template_id
    if rules.get('shift_choice') == 'auto':
        templates = templates.filtered(lambda t: t.id in rules.get('match_templates', []))
    else:
        templates = row.shift_template_id
    for template in templates:
        start = taps[0].replace(hour=0, minute=0, second=0) + timedelta(hours=template.start_hour)
        end = start + timedelta(hours=(template.end_hour-template.start_hour) % 24)
        if (abs(taps[0]-start) > timedelta(minutes=rules.get('match_minutes', 120))
                or taps[0] < start - timedelta(hours=row.pb_policy_id.capture_before)):
            continue
        near = [p for p in taps[1:] if abs(p-end) <= timedelta(hours=1) and p-taps[0] >= timedelta(hours=1)]
        if near and near[-1]-near[0] <= timedelta(minutes=rules.get('exit_repeat_minutes', 0)):
            options.append(dict(shift=template.id, label=clock(template.start_hour)+' – '+clock(template.end_hour), first=str(taps[0]), last=str(near[-1])))
    if len(options) == 1:
        return options[0]


class TeamTimesheets(models.Model):
    _inherit = 'pb.team.day.review'

    @staticmethod
    def _sheet_lines(rows, domain):
        """Every roster row's own values (ROW, the calculation as a Proof) and
        its attendance's (CLOCK), by person in name order, day and number.
        One query says which rows and which version of each; only those not
        seen before in that version are read. The database sorts only the
        people: sorting the rows there drags their calculations along."""
        env, clock_model = rows.env, rows.env['hr.attendance'].sudo()
        rows.flush_model(ROW)
        clock_model.flush_model(CLOCK)
        query = rows._search(domain)
        table, clocks = query.table, query.left_join(query.table, 'pb_attendance_id', clock_model._table, 'id', 'pb_attendance_id')
        found, missing, database = {}, {}, env.cr.dbname
        for number, version in env.execute_query(query.select(
                SQL.identifier(table, 'id'),
                SQL("concat_ws(' ', %s, %s, %s, %s)", *(SQL.identifier(t, c) for t in (table, clocks) for c in ('xmin', 'ctid'))))):
            kept = _DAYS.get((database, number))
            if kept and kept[0] == version:
                found[number] = kept[1]
            else:
                missing[number] = version
        if missing:
            new = {}
            for line in plain(rows, domain if len(missing) > 1000 else [('id', 'in', list(missing))], ROW,
                              link='pb_attendance_id', linked=CLOCK):
                if line[0] in missing:
                    # The same few words on thousands of days: keep one of each.
                    line = [sys.intern(v) if type(v) is str and n != 11 else v for n, v in enumerate(line)]
                    line[11] = Proof(line[11])
                    found[line[0]] = tuple(line)
                    new[database, line[0]] = missing[line[0]], found[line[0]]
            if len(_DAYS) + len(new) > _DAYS_MAX:
                _DAYS.clear()
            if len(new) <= _DAYS_MAX:
                _DAYS.update(new)
        people = env['hr.employee'].with_context(active_test=False)._search(
            [('id', 'in', list({line[1] for line in found.values()}))], order='name, id')
        place = {person: n for n, person in enumerate(people)}
        return sorted(found.values(), key=lambda line: (place[line[1]], line[2], line[0]))

    def _seals(self, lines, company, policies, day_rule):
        """{roster id: hash of the first part of its signature}: everything the
        row, its attendance and its calculation say. Worked out once per version
        of the row (Proof), again when its zone or work rules changed."""
        seals, todo = {}, []
        for line in lines:
            key = company.id, policies[line[7]][0], day_rule[line[2]]
            seal = line[11].seals.get(key)
            if seal:
                seals[line[0]] = seal
            else:
                todo.append((line, key, line[11].text))
        again = [line[0] for line, _key, text in todo if text is None]
        texts = dict(plain(self.env['hr.shift.planning'].sudo(), [('id', 'in', again)], ['pb_calculation_json'])) if again else {}
        for line, key, text in todo:
            (number, emp, day, _progress, template, starts, ends, policy, day_kind, _group, _status, proof,
             normal, overtime, att, _owner, check_in, check_out, written) = line
            here = policies[policy][2]
            evidence = read_proof(texts.get(number))[0] if text is None else text
            # Together with the rest in _team_sheet this is exactly
            # json.dumps(facts, default=str, sort_keys=True) and must stay so:
            # saved confirmations carry its hash.
            seals[number] = seal = hashlib.sha256((
                f'[{company.id}, {emp}, "{day}", {number}, "{day_kind}", {template}, '
                f'{stamp(starts)}, {stamp(ends)}, {policy}, {day_rule[day] or "false"}, '
                f'{stamp(here(check_in) if check_in else None)}, {stamp(here(check_out) if check_out else None)}, '
                f'{att or "false"}, {stamp(written or False)}, {evidence}, '
                f'{normal or 0.0!r}, {overtime or 0.0!r}, ').encode())
            proof.seals = {key: seal}
            proof.text = None
        return seals

    def _team_sheet(self, team, rows, lines=None, leave=None, light=None):
        """One dict per roster row. `lines` are the rows' own values when the
        caller has just read them. A `leave` list, when given, collects
        [person, "YYYY-MM-DD"] for the days approved leave cleared. With a
        `light` (Light) the rows are its short lists: same days, same states."""
        return self._finish(rows, self._day_records(team, rows, lines, bool(light)), leave, light)

    def _day_records(self, team, rows, lines=None, light=False, crowd=None, owners=None, domain=None):
        """What there is to say about each roster row, whoever reads it and
        whenever: (day, [roster id, person, what, more]), in the rows' order.
        `what` is None for a day that needs no row (`more`: cleared by approved
        leave), else the row without the confirmation, "at work now" and the
        times suggested from other days, which `_finish` adds. Plain values
        only: these lists are also kept as JSON (kept.py), so anything read
        here must be part of the key made there.

        Every lookup is one query for the whole range and everything shared by
        many rows (person, shift, policy, day) is worked out once, so the
        number of queries does not depend on the number of rows
        (test_sheet_speed). `crowd`: {zone: people} when the rows are part of
        a longer list; `owners`: see `_pb_day_punches`; `domain`: see `_flags`."""
        if not rows:
            return []
        company = self.env.company
        found = {line[0]: line for line in lines or self._sheet_lines(rows, [('id', 'in', rows.ids)])}
        lines = [found[number] for number in rows.ids]
        staff_days = {(line[1], line[2]) for line in lines}
        days = {day for _person, day in staff_days}
        people = list({person for person, _day in staff_days})
        frozen = self.env['pb.timesheet.freeze'].sudo().frozen_map(staff_days)
        closed = set(self.env['pb.wf.lock'].sudo()._locked_dates(company, list(days))) if 'pb.wf.lock' in self.env else set()
        pending = {(c.employee_id.id, c.date) for c in self.env['hr.attendance.correction'].sudo().search_fetch([
            ('employee_id', 'in', people), ('date', 'in', list(days)), ('state', 'in', ['draft', 'submitted'])],
            ['employee_id', 'date'])}
        approved = defaultdict(float)
        requests = defaultdict(list)
        for number, roster, status, written, hours, bonus in plain(self.env['hr.overtime.request'].sudo(), [
                ('company_id', '=', company.id)] + self._of_rows('pb_policy_roster_id', rows, days),
                ['pb_policy_roster_id', 'state', 'write_date', 'approved_hours', 'bonus_hours'], order='id'):
            if roster not in found:
                continue
            # As json.dumps writes it, for the signature below.
            requests[roster].append(f'[{number}, {stamp(status or False)}, {stamp(written or False)}, '
                                    f'{hours or 0.0!r}, {bonus or 0.0!r}]')
            if status == 'approved':
                approved[roster] += hours or 0.0
        # Evidence once for the whole range; flags bounded to these rows only
        # (never the whole review history).
        zones, policies = {}, {}
        for policy in rows.env['pb.attendance.policy'].browse({line[7] for line in lines}):
            if policy.tz not in zones:
                tz = pytz.timezone(policy.tz)
                zones[policy.tz] = LocalTimes(tz)
            policies[policy.id] = policy.tz, policy.state, zones[policy.tz]
        groups = {}
        for line in lines:
            zone = policies[line[7]][0]
            seen, who = groups.setdefault((company.id, zone), (set(), set(crowd[zone] if crowd else ())))
            seen.add(line[2])
            who.add(line[1])
        points = rows._pb_day_punches(groups, owners)
        # Only a day without attendance can be excused or have a time to suggest;
        # so can one on a different shift.
        closer = rows.browse([line[0] for line in lines
                              if not line[14] or (line[10] or '').startswith('Different shift')])
        closer.fetch(CLOSER)
        excused = closer._pb_excused_dates(points)
        issues = {r['id']: r for r in self._flags(team, rows, excused, [
            line[0] for line in lines if line[10] and line[10] not in CALM], days, domain)}
        versions = self.env['pb.work.rules'].sudo().search([
            ('company_id', '=', company.id), ('state', '=', 'active')], order='date_from desc,id desc')
        rules = {day: versions.filtered(lambda x: x.date_from <= day)[:1] for day in days}
        # Shared by many rows: worked out once each.
        day_rule = {day: rule.id for day, rule in rules.items()}
        queued = {roster for _id, roster, rule in plain(self.env['pb.work.recalculation'].sudo(), [
            ('company_id', '=', company.id), ('state', '=', 'queued')] + self._of_rows('roster_id', rows, days),
            ['roster_id', 'rule_id']) if roster in found and day_rule[found[roster][2]] == rule}
        day_values = {}
        staff = {e.id: (e.name, e.barcode or e.pb_clock_code or '', e.department_id.name or '—',
                        e.pb_attendance_category or '') for e in rows.env['hr.employee'].browse(people)}
        shifts = {t.id: (t.start_hour, t.end_hour, clock(t.start_hour)+' – '+clock(t.end_hour))
                  for t in rows.env['hr.shift.template'].browse({line[4] for line in lines})}
        ordered = {key: sorted(stamps) for key, stamps in points.items()}
        calendar = {day: (str(day), day+timedelta(days=1), datetime.combine(day+timedelta(days=1), time(9,30)),
                          datetime.combine(day+timedelta(days=1), time(5))) for day in days}
        output = []
        seals = self._seals(lines, company, policies, day_rule)
        for (number, emp, day, progress, template, _starts, _ends, policy, _day_kind, group, status, stored,
             normal, overtime, att, owner, check_in, check_out, _written) in lines:
            key = emp, day
            normal, overtime = normal or 0.0, overtime or 0.0
            flag = issues.get(number, {})
            if number in excused or (not att and status == 'Paid holiday without punches' and not flag):
                output.append((day, [number, emp, None, excused.get(number) == 'leave']))
                continue
            name, code, dep, category = staff[emp]
            start_hour, end_hour, label = shifts[template]
            zone, policy_state, here = policies[policy]
            day_text, next_day, morning, early = calendar[day]
            first = here(check_in) if check_in else None
            last = here(check_out) if check_out else None
            night = end_hour < start_hour
            taps = ordered.get((emp, zone, day), [])
            tomorrow = ordered.get((emp, zone, next_day))
            if tomorrow:
                end = last or morning
                if not last and taps and taps[0].hour < 12 and not night:
                    end = early
                taps = taps + [p for p in tomorrow if p <= end]
            proof = stored.values
            kind = flag.get('k', 'shift')
            current = bool(status == CLEAR and first and last and owner == emp and
                           (not day_rule[day] or proof.get('work_rules_id') == day_rule[day]))
            # open: waiting only because the shift is not counted yet (not an
            # approval or a recalculation). Today the screen says "At work".
            still_open = False
            if progress == 'completed' or key in frozen or day in closed or policy_state != 'active':
                state, kind = 'check', 'locked'
            elif key in pending or flag.get('status') == 1 or number in queued:
                state = 'wait'
            elif progress == 'draft':
                state, kind = 'check', 'draft'
            elif flag.get('status') == 0:
                state = 'check'
            elif not current:
                state = 'wait' if not flag else 'check'
                still_open = state == 'wait'
            else:
                state = 'ready'
            # Hash the evidence again on submission. A new swipe, shift,
            # calculation or OT decision invalidates a previous confirmation.
            # A light day needs it only when it can be confirmed or undone.
            signature = None
            if state == 'ready' or not light:
                sealed = seals[number].copy()
                # A leave request only when one exists, so older confirmations
                # keep their signature.
                sealed.update((f'[{", ".join(requests.get(number, ()))}], [{", ".join(map(stamp, taps))}]'
                               + (f', "{flag["lv"]}"' if flag.get('lv') else '') + ']').encode())
                signature = sealed.hexdigest()
            suggested = guess = None
            if state == 'check' and not taps and kind in ('missing','shift'):
                kind = 'absent'
            if state == 'check' and kind in ('shift', 'missing') and (not att or
                    (status or '').startswith('Different shift')) and taps:
                if day not in day_values:
                    day_values[day] = rules[day].values or {}
                suggested = proposal(taps, rows.browse(number), day_values[day])
                if suggested:
                    first, last = (fields.Datetime.to_datetime(suggested[k]) for k in ('first', 'last'))
                    kind = 'night' if last.date() > day else 'shift'
                elif len(taps) == 1:
                    kind = 'missing'
                    tap = taps[0]
                    opening = datetime.combine(day, time.min)+timedelta(hours=start_hour)
                    closing = opening+timedelta(hours=(end_hour-start_hour)%24)
                    if abs(tap-opening) <= timedelta(hours=1) or abs(tap-closing) <= timedelta(hours=1):
                        entry = abs(tap-opening) <= timedelta(hours=1)
                        first, last = (tap, None) if entry else (None, tap)
                        guess = tap, entry, closing if entry else opening
                else:
                    kind = 'unclear'
            worked = (minutes(normal), minutes(overtime), minutes(proof.get('break_hours')),
                      int(proof.get('late_minutes') or 0), minutes(proof.get('penalty_hours'))) if current else None
            if light:
                output.append((day, [number, emp, Light.record(
                    number, emp, day, state, kind, night, label, first, last, worked,
                    b64encode(sealed.digest()).decode() if signature else None, flag.get('lv'), taps), [policy, still_open]]))
                continue
            line = dict(id=number, person=emp, version=signature, name=name,
                code=code, dep=dep,
                date=day_text, state=state, k=kind, night=night, suggest=suggested,
                shift=label,
                taps=[p.isoformat()[11:19] + (' +1' if p.date() > day else '') for p in taps],
                first=hm(first) if first else '', last=hm(last) if last else '',
                next=bool(last and last.date() > day), normal=worked[0] if worked else None,
                ot=worked[1] if worked else None, approved=minutes(approved.get(number)),
                breaks=worked[2] if worked else None, late=worked[3] if worked else None,
                ded=worked[4] if worked else None,
                pol=policy, cat=proof.get('category') or group or category,
                by='', mine=False, live=False, leave=flag.get('lv', ''))
            output.append((day, [number, emp, line, [policy, still_open, guess and [
                template, str(guess[0]), guess[1], str(guess[2])]]]))
        return output

    def _finish(self, rows, records, leave=None, light=None):
        """The rows of a sheet from its days' records (which it uses up): who
        confirmed them, what is being worked right now, and the times to
        suggest. All of it is asked again on every call. `rows`: the roster
        rows of these records, or their ids."""
        if not records:
            return []
        rows = self.env['hr.shift.planning'].browse(rows if isinstance(rows, list) else rows.ids)
        days = {day for day, _entry in records}
        checked = defaultdict(dict)
        for _id, roster, signature, by in plain(
                self.env['pb.team.day.confirmation'].sudo(),
                [('company_id', '=', self.env.company.id)] + self._of_rows('roster_id', rows, days),
                ['roster_id', 'signature', 'create_uid']):
            checked[roster][signature] = by
        zones, today = {}, {}
        for policy in self.env['pb.attendance.policy'].sudo().browse({entry[3][0] for _day, entry in records if entry[2]}):
            zone = pytz.timezone(policy.tz)
            zones[policy.id], today[policy.id] = LocalTimes(zone), datetime.now(zone).date()
        if light:
            staff = {e.id: (e.name, e.barcode or e.pb_clock_code or '', e.department_id.name or '—')
                     for e in self.env['hr.employee'].sudo().browse(dict.fromkeys(entry[1] for _day, entry in records if entry[2]))}
            offsets = {day: (day - light.first).days for day in days}
        ready, uid = STATES.index('ready'), self.env.uid
        output, confirmed, guesses = [], [], []
        for day, (number, emp, row, more) in records:
            if not row:
                if more and leave is not None:
                    leave.append([emp, str(day)])
                continue
            policy, still_open = more[:2]
            live = still_open and day == today[policy]
            checks = checked.get(number)
            if light:
                # The seal is the version in fewer letters.
                seal = b64decode(row[14]).hex() if checks and row[3] == ready else None
                yes = bool(seal) and seal in checks
                light.staff.setdefault(emp, staff[emp])
                light.policies.add(policy)
                output.append(light.row(row, offsets[day], yes, live, yes and checks[seal] == uid))
                continue
            if live:
                row['live'] = True
            if checks and row['state'] == 'ready' and row['version'] in checks:
                row['state'] = 'yes'
                # A team manager may only reopen their own confirmations.
                row['mine'] = checks[row['version']] == uid
                confirmed.append((row, checks[row['version']]))
            output.append(row)
            if more[2]:
                template, tap, entry, target = more[2]
                guesses.append((row, day, template, zones[policy], fields.Datetime.to_datetime(tap), entry,
                                fields.Datetime.to_datetime(target)))
        if confirmed:
            names = {user.id: user.name for user in self.env['res.users'].sudo().browse({by for _row, by in confirmed} - {None})}
            for row, by in confirmed:
                row['by'] = names.get(by, False)
        if guesses:
            self._usual_times(guesses)
        return output

    def _period_records(self, team, start, end, light):
        """`_day_records` for a whole period, taking from the kept days
        (kept.py) those whose key is still right and working out the rest."""
        Shift, company = self.env['hr.shift.planning'].sudo(), self.env.company
        period = [('date', '>=', start), ('date', '<=', end)]
        domain = self._domain(team)

        def direct():
            lines = self._sheet_lines(Shift, domain + period)
            return self._day_records(team, Shift.browse([line[0] for line in lines]), lines, light)

        if not light and (end - start).days >= LONG:
            # An old page: too much to keep for something nobody asks twice.
            return direct()
        self.env.flush_all()
        # The people this reader may see, as the database says it, and the
        # rules their shifts follow.
        query = Shift._search(domain + period)
        seen = self.env.execute_query(query.select(SQL('DISTINCT %s, %s', *(
            SQL.identifier(query.table, name) for name in ('employee_id', 'pb_policy_id')))))
        visible = {person for person, _policy in seen}
        if not visible:
            return []
        if team and len(visible) * kept_days.FEW < self.env['hr.employee'].sudo().search_count([('company_id', '=', company.id)]):
            return direct()
        groups = {person % GROUPS for person in visible}
        staff, owners, unsure = self._staff_book(company)
        mixed = {person % GROUPS for person in unsure}
        kind = 'light' if light else 'full'
        keys = {place: key for place, key in self._day_keys(company, start, end, kind, staff).items() if place[1] in groups}
        # Yesterday and today change with every clock record: not worth keeping.
        moment = fields.Datetime.now()
        fresh = {(moment + timedelta(hours=n)).date() for n in (-36, -24, -12, 0, 14)}
        fixed = {place: key for place, key in keys.items() if key and place[0] not in fresh and place[1] not in mixed}
        Kept = self.env['pb.team.day.kept'].sudo()
        kept = Kept._load(company, kind, fixed) if fixed else {}
        apart = self._strangers(company, start, end, visible, team) if team else set()
        records, missing = [], []
        for place in keys:
            body = kept.get(place)
            if body is None:
                missing.append(place)
                continue
            records += [(place[0], entry) for entry in json.loads(body)
                        if entry[1] in visible and entry[0] not in apart]
        # A reader of the whole company works out whole pieces, for everybody.
        # Someone with a team works out only their own people's days.
        everyone = [part for part in domain if part[0] != 'employee_id.user_id']
        whole = {place for place in missing if place in fixed} if not team else set()
        own = [place for place in missing if place not in whole]
        if whole and own and not mixed:
            whole, own = whole | set(own), []
        if whole:
            found = self._places(Shift, everyone, whole, staff)
            pieces = {place: [] for place in whole if place in fixed}
            for day, entry in self._day_records(team, Shift.browse([line[0] for line in found]), found, light,
                                                owners=owners, domain=everyone):
                place = day, entry[1] % GROUPS
                if place in pieces:
                    pieces[place].append(entry)
                if entry[1] in visible:
                    records.append((day, entry))
            Kept._keep(company, kind, [
                (*place, fixed[place], json.dumps(entries, ensure_ascii=False, separators=(',', ':')),
                 [entry[0] for entry in entries])
                for place, entries in pieces.items()])
        found = self._places(Shift, domain, own, staff) if own else []
        if apart:
            known = {line[0] for line in found}
            found += [line for line in self._sheet_lines(Shift, domain + period + [('id', 'in', list(apart))]) if line[0] not in known]
        if found:
            crowd = defaultdict(set)
            if mixed:
                zones = {p.id: p.tz for p in self.env['pb.attendance.policy'].sudo().browse({policy for _p, policy in seen})}
                for person, policy in seen:
                    crowd[zones[policy]].add(person)
            records += self._day_records(team, Shift.browse([line[0] for line in found]), found, light, crowd=crowd,
                                         owners=None if mixed else owners)
        order = {person: n for n, person in enumerate(self.env['hr.employee'].sudo().with_context(active_test=False)._search(
            [('id', 'in', list(visible))], order='name, id'))}
        records.sort(key=lambda record: (order[record[1][1]], record[0], record[1][0]))
        return records

    def _places(self, rows, domain, places, staff):
        """The lines of these (day, group) places."""
        places = set(places)
        groups = {group for _day, group in places}
        lines = self._sheet_lines(rows, domain + [
            ('date', 'in', sorted({day for day, _group in places})),
            ('employee_id', 'in', [person for person in staff if person % GROUPS in groups])])
        return [line for line in lines if (line[2], line[1] % GROUPS) in places]

    def _usual_times(self, guesses):
        """Suggest the missing half of a day with one clock record, from the
        person's own usual time on the same shift in the 30 days before."""
        dates = [g[1] for g in guesses]
        earlier = plain(self.env['hr.shift.planning'].sudo(), [
            ('employee_id', 'in', list({g[0]['person'] for g in guesses})),
            ('shift_template_id', 'in', list({g[2] for g in guesses})),
            ('company_id', '=', self.env.company.id), ('date', '>=', min(dates)-timedelta(days=30)),
            ('date', '<', max(dates)), ('state', 'in', ['published','completed']),
            ('pb_calculation_status', '=', CLEAR),
            ('pb_corrected_in', '=', False), ('pb_attendance_id', '!=', False)],
            ['employee_id', 'shift_template_id', 'date'], link='pb_attendance_id', linked=['check_in', 'check_out'])
        prior_times = defaultdict(list)
        for _id, emp, template, day, came, left in earlier:
            if came and left:
                prior_times[emp, template].append((day, came, left))
        for line, day, template, here, tap, entry, target in guesses:
            history = Counter(hm(here(v[2 if entry else 1]))
                for v in prior_times[line['person'], template] if 0 < (day-v[0]).days <= 30)
            common = history.most_common(1)
            if common and common[0][1] >= 3 and common[0][1]*2 > sum(history.values()):
                h, m = map(int,common[0][0].split(':'))
                guess = target.replace(hour=h,minute=m,second=0)
                if abs(guess-target) <= timedelta(minutes=30):
                    a, b = (tap, guess) if entry else (guess, tap)
                    line['suggest'] = dict(shift=template, first=str(a), last=str(b),
                                           examples=common[0][1], total=sum(history.values()))

    def _rule_book(self, policy_ids):
        """Plain rules for the policies on screen: lateness steps per group
        (only confirmed ones; the calculator refuses unconfirmed steps) and
        each shift's unpaid breaks and normal window."""
        book = {}
        for policy in self.env['pb.attendance.policy'].sudo().browse(sorted(policy_ids)).exists():
            bands = {'worker': [], 'manager': []}
            for band in policy.band_ids.filtered('confirmed').sorted(lambda b: (b.category, b.minimum)):
                bands.setdefault(band.category, []).append(self._band(band))
            shifts = [dict(name=rule.template_id.name or '', start=rule.template_id.start_hour,
                           end=rule.template_id.end_hour, break_start=rule.break_start_offset,
                           break_hours=rule.break_hours, second_break_start=rule.second_break_start_offset,
                           second_break_hours=rule.second_break_hours, normal_hours=rule.normal_hours,
                           normal_end=rule.normal_end_offset)
                      for rule in policy.shift_ids.sorted(lambda r: (r.template_id.start_hour, r.id))]
            book[str(policy.id)] = dict(name=policy.name, bands=bands, shifts=shifts)
        return book

    def _handle(self, data):
        if data['op'] not in ('timesheets', 'timesheet_days', 'confirm_days', 'unconfirm_days'):
            return super()._handle(data)
        admin, team = self._scope()
        Shift = self.env['hr.shift.planning'].sudo()
        domain = self._domain(team)
        if data['op'] == 'timesheets':
            start, end = (fields.Date.to_date(data[k]) for k in ('from', 'to'))
            if not start or not end or not 0 <= (end-start).days < 62:
                raise UserError('Choose a period of up to 62 days.')
            # Only for a page that asks: one opened before this existed still
            # gets the rows it knows.
            light = Light(start) if data.get('light') and (end-start).days >= LONG else None
            leave = []
            records = self._period_records(team, start, end, bool(light))
            lines = [(entry[0], entry[1], day) for day, entry in records]
            output = self._finish([line[0] for line in lines], records, leave, light)
            people = self._day_people(team)
            gaps = self._gaps(people, start, end, lines)
            occupied = {(line[1], line[2]) for line in lines}
            for away in self.env['hr.leave'].sudo().search([
                    ('employee_id', 'in', people.ids), ('state', '=', 'validate'),
                    ('request_date_from', '<=', end), ('request_date_to', '>=', start)]):
                d = max(start, away.request_date_from)
                while d <= min(end, away.request_date_to):
                    if (away.employee_id.id, d) not in occupied:
                        leave.append([away.employee_id.id, str(d)])
                        occupied.add((away.employee_id.id, d))
                    d += timedelta(days=1)
            cards = [self._card(e) for e in people]
            if light:
                return {'light': True, 'first': str(start), 'length': (end-start).days+1, 'people': cards,
                        'staff': light.staff, 'states': STATES, 'kinds': list(light.kinds), 'shifts': list(light.shifts),
                        'rows': output, 'gaps': gaps, 'leave': leave, 'rules': self._rule_book(light.policies)}
            output.extend(gaps)
            return {'people': cards, 'rows': output, 'leave': leave, 'rules': self._rule_book({r['pol'] for r in output if r['pol']})}
        if data['op'] == 'timesheet_days':
            # The full rows of a few days of a light period, opened one by one.
            ids = data['ids']
            if not isinstance(ids, list) or not 1 <= len(ids) <= DAYS_AT_ONCE or any(type(i) is not int for i in ids):
                raise AccessError('Choose days of your team.')
            lines = self._sheet_lines(Shift, domain + [('id', 'in', ids)])
            if len(lines) != len(set(ids)):
                raise AccessError('This day is outside your team.')
            output = self._team_sheet(team, Shift.browse([line[0] for line in lines]), lines)
            return {'rows': output, 'rules': self._rule_book({r['pol'] for r in output})}
        items = data['items']
        undo = data['op'] == 'unconfirm_days'
        if not isinstance(items, list) or not 1 <= len(items) <= 25000 or any(
                not isinstance(i, dict) or type(i.get('id')) is not int
                or (not undo and not isinstance(i.get('version'), str))
                for i in items):
            raise AccessError('Select ready days and try again.')
        versions = {i['id']: i.get('version') for i in items}
        rows = Shift.search_fetch(domain + [('id', 'in', list(versions))], ['date', 'employee_id'], order='id')
        if len(rows) != len(items) or (max(rows.mapped('date'))-min(rows.mapped('date'))).days >= 62:
            raise AccessError('Refresh your team and select the days again.')
        self.env.cr.execute('SELECT id FROM hr_shift_planning WHERE id IN %s ORDER BY id FOR UPDATE', [tuple(rows.ids)])
        days = self._team_sheet(team, rows)
        if undo:
            return self._unconfirm(admin, rows, days)
        if len(days) != len(items) or any(d['state'] != 'ready' or d['version'] != versions[d['id']] for d in days):
            raise UserError('A day changed or needs review. Refresh the list and check again.')
        self.env['pb.team.day.confirmation'].sudo().create([
            dict(roster_id=r.id, company_id=self.env.company.id, employee_id=r.employee_id.id,
                 signature=versions[r.id]) for r in rows])
        return {'count': len(rows)}

    def _unconfirm(self, admin, rows, days):
        """Undo a team check: the day goes back to Ready. Only the current
        confirmation (same evidence) is removed. An attendance manager may undo
        any day in scope; a team manager only a day they confirmed."""
        if any(d['k'] == 'locked' for d in days):
            raise UserError('This day is closed or locked, so it cannot be reopened here.')
        if len(days) != len(rows) or any(d['state'] != 'yes' for d in days):
            raise UserError('A day changed or is not confirmed any more. Refresh the list and check again.')
        current = {d['id']: d['version'] for d in days}
        checks = self.env['pb.team.day.confirmation'].sudo().search([
            ('company_id', '=', self.env.company.id), ('roster_id', 'in', rows.ids)]).filtered(
            lambda c: c.signature == current[c.roster_id.id])
        if not admin and any(c.create_uid != self.env.user for c in checks):
            raise UserError('Only the person who confirmed a day, or an attendance manager, can reopen it.')
        _logger.info('Team attendance check undone by user %s for roster rows %s', self.env.uid, checks.roster_id.ids)
        checks.unlink()
        return {'count': len(rows)}
