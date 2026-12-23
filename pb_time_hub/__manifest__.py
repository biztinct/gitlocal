# -*- coding: utf-8 -*-
{
    'name': 'Time Hub',
    'summary': 'One Workforce surface for time: Timeline · Week Grid · Exceptions · Import',
    'description': """
Workforce redesign P1a — the flagship Option-A merge.

Three sidebar items become one hub with lens tabs over the same attendance
dataset: Timecards (rebuilt as the Timeline lens), Weekly Entry (embedded as
the Week Grid lens) and Attendance Control (embedded twice, as the Exceptions
and Import lenses). Nothing is re-implemented — the lenses are the existing
cockpit components mounted with `embedded="true"` (W17), so there is one
component, one facade and two mount points per surface, never a fork.

  * `pb.time.hub` — the hub's own facade, officer-gated:
      - `get_hub_summary()`  the exception ribbon's sentence + lens badges,
        computed through the SAME cohort/window the Exceptions lens uses, so
        the two counts cannot disagree;
      - `get_person_week()`  the person drawer's payload — scheduled / actual /
        entered / delta per day, OT chips, compliance. The data contract lives
        in the model docstring and every later phase inherits it;
      - `get_timeline()`     the gated read-model behind the Timeline lens.
  * The person drawer — the owner's named pain point ("one employee's time as a
    table") answered from ANY avatar in ANY lens, without leaving the surface.

Department, week and person come from the shared `wf_context` (W4); the hub
ships no private pickers. pbim indigo tokens, Lucide icons, no gradients.

1.4.0 (CLOCK-1): a lens registry. Other modules add lenses after the four
built-ins through the `pb_time_hub.lenses` JS registry, and their tab badge
through `pb.time.hub._extra_lens_counts`. The Time clocks module adds "Time
clocks". The person drawer reads the person's local day, like the Week Grid.

1.7.2 (TIMESHEETS stage 2): the review's day data says when HR marked a day
as absent (`absent`, `absent_reason`); the Exceptions lesson explains Convert
to leave, Mark as day off and Mark as absent.

1.7.3 (TIMESHEETS stage 2, fix round 1): the Exceptions lesson says who may do
what (line managers: Convert to leave for their team) and that a paid public
holiday with no clock times is not asked about (en + vi).

1.8.0 (TIMESHEETS stage 3): a click on a Timeline day opens the day sheet —
one row per person on a shared time axis, the day's hours under the easier
names, every raw clock record on demand — fed by ONE batched call
(`pb.time.review.get_day(..., sheet=True)`). The same rows are the one-person
view. Every clock time reads "07:30 AM" and every day "Mon 14 Dec"; the zone
is always the one that decides the day (`hr.attendance._pb_local_tz`).

1.9.0 (TIMESHEETS stage 4): the Hours grid shows its hours through buttons
(Overall, or any of the six kinds together), first clock-in and last
clock-out per cell with the Edited mark, and a status dot. "8.5" or
"8 h 30 min" is the person's own choice on every Timesheets figure (one
helper each side, `hoursText` / `hours_text`), remembered with their grid
choices on `res.users.settings`. "Download Excel" follows the screen
(`export_view`); the nine-sheet workbook is "Full report". Fix on Exceptions
opens that person on that single day.

1.10.0 (TIMESHEETS stage 5): the path-to-payroll strip above every tab —
Clock records in, Exceptions fixed, Overtime approved, Period closed, Sent to
payroll — for the period in view, from one read (`get_payroll_path`). Each
step opens the screen that clears it; on a phone only the current step shows.

1.10.1 (TIMESHEETS stage 5, fix round 1): the strip follows the filters of
the tab under it (week, department, picked person; the Timeline / Hours grid's
own filters and search) and counts "to fix" with the Exceptions tab's own
function; the yellow banner shows only what the strip does not say; the
Timeline's "days to review" line is gone; overtime counts drafts too; steps the
reader cannot open show no number; payslips to calculate again are named.

1.9.1 / 1.9.2 (TIMESHEETS stage 4, fix rounds 1 and 2): one status rule for
the grid, the day sheet and Excel; "N to fix" is the Exceptions tab's own
count; the status is worked out for the page on screen, and the whole
period's "N to fix" (plus each Timeline tile's) comes from its own call,
`get_period_counts`, right after the grid shows.

1.10.2 (TIMESHEETS stages 4 + 5 merged): ONE "to fix" count —
`pb.attendance.flow._open_exceptions` — behind the grid's statuses,
`get_period_counts`, the Timeline tiles, the Exceptions tab and badge and the
strip. On the Timeline / Hours grid the strip takes the grid's own count
(same period, filters, search and "Show" choice) instead of running the
engine again; on the other tabs it takes the badge's. Both stages' screens
keep no yellow banner and no "days to review" line.

1.10.3 (TIMESHEETS stage 5, fix round 2): the strip's "to fix" is the whole
count on every tab, never a list cut at 400 people (F2); on a tab change the
strip shows "–" until the new answer arrives, never the tab before's number
(F3); on the Timeline / Hours grid the Exceptions tab badge says the strip's
number, so a filtered grid shows one number (F7).
""",
    'version': '19.0.1.11.0',
    'category': 'Human Resources/Attendance',
    'license': 'LGPL-3',
    'author': 'Payobook',
    'website': 'https://www.payobook.com',
    'depends': [
        'pb_wf_kit',            # wf_context + WfContextBar / WfDrawer / WfRibbon
        'pb_import_kit',        # pbim tokens + the shared Lucide ic() registry
        'pb_hr_workforce',      # hr.attendance.weekentry + the Week Grid lens
        'pb_attendance_flow',   # pb.attendance.flow + the Exceptions/Import lens
        'pb_filter_kit',
        'pb_hub',               # setPlaceSub: which inner tab is showing
        'pb_sidebar',           # the rail entry that replaces the three retired ones
        # soft-hook (resolved via `in self.env`): pb_business_trip contributes
        # trip days to the drawer and trip bars to the Timeline read-model.
    ],
    'data': [
        'views/time_hub_action.xml',
        'data/pb_sidebar.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'pb_time_hub/static/src/scss/time_hub.scss',
            'pb_time_hub/static/src/js/timeline_lens.js',
            'pb_time_hub/static/src/scss/day_sheet.scss',
            'pb_time_hub/static/src/js/hours_format.js',
            'pb_time_hub/static/src/js/day_sheet.js',
            'pb_time_hub/static/src/xml/day_sheet.xml',
            'pb_time_hub/static/src/js/time_review.js',
            'pb_time_hub/static/src/js/time_hub.js',
            'pb_time_hub/static/src/xml/time_review.xml',
            'pb_time_hub/static/src/scss/time_review.scss',
            'pb_time_hub/static/src/xml/time_hub.xml',
        ],
    },
    'installable': True,
    'application': False,
    'auto_install': False,
}
