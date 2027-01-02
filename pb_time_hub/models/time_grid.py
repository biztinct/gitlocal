"""TIMESHEETS stage 4 — the Hours grid's buttons, Overall cell and clock
times, the person's own way of writing hours, and the Excel file that follows
the screen.

* ``get_period`` (unchanged arguments) now also says, per cell on the page:
  first clock-in and last clock-out ("07:30 AM", "+1" for the next day),
  whether a time was typed in by hand (the day sheet's "By hand"), and the
  day's status: ``fix`` · ``review`` · ``ok`` · ``leave`` · ``day_off`` ·
  ``absent`` · ``holiday``. Fix round 1 (A1): that status is the day
  sheet's own rule (``_day_state`` in time_review_day.py) over the same
  batched inputs — never a second rule here.
* The caller's own screen choices (which hours the grid shows, clock times
  on or off, ``8.5`` or ``8 h 30 min``) live on their user settings record
  (``res.users.settings``), so they follow the person, not the browser.
* ``export_view`` is "Download Excel": the period, filters, people, hours,
  names and hours style on the screen. ``export_period`` (the nine-sheet
  workbook) stays as "Full report", unchanged.

Read-only apart from the caller's own settings row. Access is the review's
own gate (``_gate``: the cockpit's officer groups) and its company domain.
"""
from datetime import timedelta

from odoo import _, api, fields, models
from odoo.exceptions import AccessError

from .attendance_export import MEASURES
from .screen_export import screen_workbook
from .time_format import day_label, hours_style, zone_words

#: what the grid can show in each day: the six kinds of hours, or Overall
SHOW_KEYS = ('overall',) + MEASURES
#: the defaults a person starts with (owner-approved mock-up: Overall on)
DEFAULT_PREFS = {'show': ['overall'], 'clock': True, 'style': 'decimal'}
#: day statuses that replace the hours in a cell with a word
QUIET_STATUSES = ('leave', 'day_off', 'absent', 'holiday')


class ResUsersSettings(models.Model):
    _inherit = 'res.users.settings'

    pb_ts_hours_style = fields.Selection(
        [('decimal', '8.5'), ('hm', '8 h 30 min')], default='decimal',
        string='Timesheets: how hours are written')
    pb_ts_grid_show = fields.Char(
        default='overall', string='Timesheets: what the Hours grid shows')
    pb_ts_grid_clock = fields.Boolean(
        default=True, string='Timesheets: clock times on the Hours grid')


class TimeReviewGrid(models.AbstractModel):
    _inherit = 'pb.time.review'

    # ------------------------------------------------------------ prefs
    @api.model
    def _clean_prefs(self, show=None, clock=None, style=None):
        keys = [k for k in (show or []) if k in SHOW_KEYS]
        if not keys or 'overall' in keys:
            keys = ['overall']
        return {'show': list(dict.fromkeys(keys)),
                'clock': True if clock is None else bool(clock),
                'style': hours_style(style)}

    @api.model
    def _prefs(self):
        """The caller's own choices, or the defaults. Never writes."""
        settings = self.env.user.sudo().res_users_settings_ids[:1]
        if not settings:
            return dict(DEFAULT_PREFS)
        return self._clean_prefs((settings.pb_ts_grid_show or 'overall').split(','),
                                 settings.pb_ts_grid_clock, settings.pb_ts_hours_style)

    @api.model
    def save_prefs(self, prefs):
        """Remember the caller's own Hours grid choices. Only their own row."""
        self._gate()
        prefs = prefs if isinstance(prefs, dict) else {}
        current = self._prefs()
        clean = self._clean_prefs(prefs.get('show', current['show']),
                                  prefs.get('clock', current['clock']),
                                  prefs.get('style', current['style']))
        Settings = self.env['res.users.settings'].sudo()
        row = Settings._find_or_create_for_user(self.env.user)
        row.write({'pb_ts_grid_show': ','.join(clean['show']),
                   'pb_ts_grid_clock': clean['clock'],
                   'pb_ts_hours_style': clean['style']})
        return clean

    # ------------------------------------------------------------ RPC
    @api.model
    def get_period(self, start, end, filters=None, search='', sort=None, focus='all', offset=0):
        """Stage 3's answer (same arguments, same 100-row pages, the same
        ``focus`` choice of people) plus each day's status from the day
        sheet's own rule for the people on the page.

        Fix round 2 (speed): the totals, the whole minutes and "overtime to
        approve" still cover EVERY matching person, but the status (which
        needs the Exceptions tab's engine) is worked out only for the 100
        people on the page. The whole-period "N to fix" — the Exceptions
        tab's own number — comes from ``get_period_counts``, which the screen
        asks for right after; here ``fix`` is ``None`` until then."""
        data = self._data(start, end, filters, search, sort, focus)
        first, last = self._range(start, end)
        offset = max(0, int(offset))
        page = data['rows'][offset:offset + 100]
        self._grid_cells(data, first, last, status_ids={r['id'] for r in page})
        data.pop('_holidays', None)
        data['rows'] = page
        data['offset'] = offset
        if 'pb.team.day.review' in self.env:
            try:
                self.env['pb.team.day.review']._scope()
                data['manage_shifts'] = True
            except AccessError:
                data['manage_shifts'] = False
        data['prefs'] = self._prefs()
        data['words'] = self._grid_words()
        return data

    @api.model
    def get_period_counts(self, start, end, filters=None, search='', focus='all'):
        """The whole period's "N to fix", and per day: the rows the Exceptions
        tab lists for the same people and days — the same function the
        grid's statuses, the Exceptions tab and the path-to-payroll strip use
        (`pb.attendance.flow._open_exceptions`), so the number is the same.
        Asked for separately so the grid shows without waiting for it; the
        screen hands this answer to the strip too (stages 4 + 5 merged)."""
        self._gate()
        first, last = self._range(start, end)
        employees = self._count_people(start, end, filters, search, focus)
        days = {(first + timedelta(days=i)).isoformat(): 0 for i in range((last - first).days + 1)}
        # stages 4 + 5 merged: THE one "to fix" function (the Exceptions tab,
        # its badge and the path-to-payroll strip count through it too)
        rows, _emps, _cut = self.env['pb.attendance.flow']._open_exceptions(
            first, last, within=employees)
        for x in rows:
            if x['date'] in days:
                days[x['date']] += 1
        return {'fix': sum(days.values()), 'days': days}

    @api.model
    def _count_people(self, start, end, filters=None, search='', focus='all'):
        """The people the grid's "N to fix" covers — and the strip above it
        on the Timeline / Hours grid: the screen's filters and search, and
        its "Show" choice. Gated by the caller."""
        if focus and focus != 'all':
            # "Needs review" / "With entries" / "Over the limit" pick their
            # people from the hours themselves: the grid's own list
            ids = [r['id'] for r in self._data(start, end, filters, search, None, focus)['rows']]
        else:
            # the same search the grid's list starts from (every match is a row)
            ids = self._pbf_records().search(self.pbf_domain(filters or {}, search or '')).ids
        return self.env['hr.employee'].sudo().browse(ids)

    @api.model
    def _grid_words(self):
        """The buttons' and the key's words, in this module's own language
        file. Short words like "Normal" or "Leave" mean other things in other
        apps ("Leave" = to go away); read here, they always mean what the
        Hours grid means (fix round 1)."""
        return {
            'normal': {'label': _('Normal hours'), 'short': _('Normal')},
            'overtime': {'label': _('Overtime worked'), 'short': _('Overtime')},
            'approved': {'label': _('Overtime approved'), 'short': _('OT approved')},
            'excess': {'label': _('Over the limit (estimate)'), 'short': _('Over limit')},
            'bonus': {'label': _('Bonus hours approved'), 'short': _('Bonus')},
            'night': {'label': _('Night hours'), 'short': _('Night')},
            'ok': _('All good'), 'review': _('Needs a look'), 'leave': _('Leave'),
            'day_off': _('Day off'), 'absent': _('Absent'), 'holiday': _('Public holiday'),
            'hand': _('By hand'), 'fix': _('opens the Exceptions tab on that day'),
        }

    # ------------------------------------------------------------ cells
    @staticmethod
    def _blank_cell(iso):
        return {**dict.fromkeys(MEASURES, 0.0), 'date': iso, 'punches': [], 'requests': [],
                'issues': [], 'scheduled': 0.0}

    def _grid_cells(self, data, first, last, status_ids=None):
        """Add the clock times, the "By hand" mark and the day's status to
        every cell of ``data['rows']`` (in place), and the counts and the
        whole-minute totals to the rows, the days and the period.

        ``status_ids`` (fix round 2): work the status out only for these
        people (the page on screen). Every other row still gets its whole
        minutes and its "overtime to approve" count — neither needs the
        status — but the "to fix" counts are left as ``None``
        (``get_period_counts`` answers them for the whole period).

        The status is NOT worked out here: it is the day sheet's own
        ``_day_state`` over the same batched inputs (``_status_inputs``), so
        the grid's dot, tag and Fix chip, the Excel "Status" column and the
        day sheet always say the same thing for the same person-day
        (fix round 1, A1). ``fix`` is the number of rows the Exceptions tab
        lists for the day — the strip's "to fix" is the sum of them, the same
        number as the Exceptions tab for the same week and people."""
        rows = data['rows']
        holidays = data.get('_holidays')
        dates = [first + timedelta(days=i) for i in range((last - first).days + 1)]
        isos = [d.isoformat() for d in dates]
        per_day = {iso: {'fix': 0, 'ot_wait': 0, 'minutes': dict.fromkeys(MEASURES, 0)} for iso in isos}
        all_minutes = dict.fromkeys(MEASURES, 0)
        fix_total = ot_total = 0
        status_rows = rows if status_ids is None else [r for r in rows if r['id'] in status_ids]
        if status_rows:
            employees = self.env['hr.employee'].sudo().browse([r['id'] for r in status_rows])
            inputs = self._status_inputs(employees, employees.ids, first, last, holidays=holidays)
        for row in rows:
            days = row['days']
            row_minutes = dict.fromkeys(MEASURES, 0)
            row_fix = row_ot = 0
            with_status = status_ids is None or row['id'] in status_ids
            for d, iso in zip(dates, isos):
                c = days.get(iso)
                if with_status:
                    state = self._day_state(row['id'], d, c, inputs)
                    if c is None:
                        if not (state['exc'] or state['key'] in QUIET_STATUSES):
                            continue
                        c = days[iso] = self._blank_cell(iso)
                    self._grid_cell(c, iso, state)
                    row_fix += c['fix']
                    per_day[iso]['fix'] += c['fix']
                    waiting = c['ot_wait']
                    minutes = c['minutes']
                else:
                    # off the page: only what the totals need (the same
                    # formulas as ``_grid_cell`` and ``_day_state``)
                    if c is None:
                        continue
                    waiting = any(q['state'] in ('draft', 'submitted') for q in c.get('requests', []))
                    minutes = {k: int(round((c.get(k) or 0.0) * 60)) for k in MEASURES}
                row_ot += int(waiting)
                per_day[iso]['ot_wait'] += int(waiting)
                if not c.get('pending_update'):
                    for k in MEASURES:
                        m = minutes[k]
                        row_minutes[k] += m
                        per_day[iso]['minutes'][k] += m
            row['fix'] = row_fix if with_status else None
            row['ot_wait'], row['minutes'] = row_ot, row_minutes
            fix_total += row_fix
            ot_total += row_ot
            for k in MEASURES:
                all_minutes[k] += row_minutes[k]
        whole = status_ids is None
        for day in data.get('calendar') or []:
            numbers = per_day.get(day['date'])
            if numbers:
                day.update(numbers)
                if not whole:
                    day['fix'] = None
        data['fix'] = fix_total if whole else None
        data['ot_wait'], data['minutes'] = ot_total, all_minutes
        return data

    def _grid_cell(self, c, iso, state):
        punches = sorted(c.get('punches') or [], key=lambda p: p.get('in') or '')
        closed = [p for p in punches if p.get('out')]
        last_out = max(closed, key=lambda p: p['out']) if closed else None
        is_open = any(not p.get('out') for p in punches)
        c['clock_in'] = punches[0].get('in_label', '') if punches else ''
        c['clock_out'] = last_out.get('out_label', '') if (last_out and not is_open) else ''
        c['out_next_day'] = bool(last_out and not is_open and last_out['out'][:10] > iso)
        c['open'] = is_open
        # the day sheet's "By hand" (one rule, ``by_hand``)
        c['edited'] = any(p.get('edited') for p in punches)
        # THE status (the day sheet's): fix · review · ok · leave · day_off ·
        # absent · holiday · '' — its words are the day sheet's pill
        c['status'] = state['key']
        c['label'] = state['status']['label']
        c['tag'] = state['tag'] if state['key'] in QUIET_STATUSES else ''
        c['fix'] = len(state['exc'])
        c['ot_wait'] = bool(state['waiting_ot'])
        # what "8 h 30 min" shows: whole minutes, so totals add up on screen
        c['minutes'] = {k: int(round((c.get(k) or 0.0) * 60)) for k in MEASURES}
        return c

    # ------------------------------------------------------------ Excel
    @api.model
    def export_view(self, start, end, filters=None, search='', sort=None, focus='all', view=None):
        """"Download Excel": what is on the screen, as real numbers, times and
        dates. ``view`` = {'show': [...], 'clock': bool, 'style': 'decimal'|'hm'}."""
        view = view if isinstance(view, dict) else {}
        view = self._clean_prefs(view.get('show'), view.get('clock'), view.get('style'))
        data = self._data(start, end, filters, search, sort, focus)
        first, last = self._range(start, end)
        self._grid_cells(data, first, last)
        data.pop('_holidays', None)
        Att = self.env['hr.attendance'].sudo()
        cache = {}
        employees = self.env['hr.employee'].sudo().browse([r['id'] for r in data['rows']])
        zones = {}
        for emp in employees:
            tz = Att._pb_local_tz(emp, cache)
            zones[emp.id] = zone_words(self.env, tz.zone, first)
        period = '%s – %s' % (day_label(self.env, first, True), day_label(self.env, last, True))
        content = screen_workbook(self.env, data, view, zones, period)
        return {'filename': 'Hours-%s-to-%s.xlsx' % (first.isoformat(), last.isoformat()),
                'content': content}
