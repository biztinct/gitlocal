# -*- coding: utf-8 -*-
{
    'name': 'Attendance Flow',
    'summary': 'Missing-punch exceptions, config-driven late rules, approved '
               'corrections, bulk import — over a branded Attendance Control cockpit',
    'description': """
Sudima Phase G — Attendance Workflow (#4 Attendance Management).

The exception/correction surface over the raw attendance + shift engines (the
Weekly-Entry grid stays the bulk-entry surface, untouched):

  * Exception engine — a read-only per-day feed of missing punch / missing
    check-out / late arrival / early departure, computed against PUBLISHED
    shifts, minus approved-trip days, minus validated leave days, minus days
    before the employee's first contract day. It consumes hr.shift.planning's
    own compliance_status (now config-driven, below); it never duplicates the
    math and NEVER writes.
  * Config-driven grace — pb.attendance.rule holds per-company grace minutes
    (in/out) and the open-checkout threshold; the shift compliance tolerance
    (previously a 15-min hardcode) reads it. DATA, not constants.
  * Correction workflow — hr.attendance.correction (create / adjust / delete a
    punch) on the generic biz_approval_chain, approved by an attendance officer
    OR the employee's own line manager, applied by ONE guarded writer under a
    module-level sentinel. The system never invents a punch: every mutation is a
    human-approved correction, and a device/kiosk punch can only be deleted
    through one.
  * Bulk import — pb.attendance.import.wizard: upload CSV/XLSX → auto-mapped
    columns → dry-run validation table → commit under PER-ROW savepoints
    (one bad row never rolls back the batch; nothing is written during validate).
  * Attendance Control cockpit — exceptions queue, corrections pipeline with the
    approval stepper, compliance KPIs, and the import stepper. HR/officer gated.

Report-only (C18.38): historical days are surfaced, never mutated.

Workforce P4 WP-1 adds the CLOSE TOLERANCE to the same pb.attendance.rule row
(`variance_minutes` / `variance_hours_week`): the threshold the weekly Close
ritual uses to separate a clean employee-day from one that needs a human. It is
deliberately a second dimension beside grace, not a re-use of it — grace decides
who was late, tolerance decides what payroll may see unreviewed.

1.3.0 (CLOCK-1): the importer takes more than one kind of file. `mode` on the
three import calls ('days' = the attendance-days import above, unchanged) and
`import_modes()`, which other modules extend — the Time clocks module adds
"Time-clock punches". The Import lens shows the choice as two cards when there
is more than one. Corrections now judge "is this punch on the correction's
day" by the person's local day, like the exception feed.

1.5.0 (TIMESHEETS stage 1): a missing clock time is fixed ON THE ROW of the
Exceptions tab: pick the time(s) in the kit's time picker (or Use shift
times), pick a reason, Save times; several ticked rows save in one call. HR or
payroll saving a fix on someone else's day applies it at once (punch stamped
as a correction); anyone else allowed to file sends it on the existing
approval path. Nobody fixes their own day. The person who saved a fix may undo
it for ten minutes. A line manager's queue now also shows their direct
reports, the people the correction rules already let them file for.

1.6.0 (TIMESHEETS stage 1, fix round): an added clock-out now counts the time
it adds (clock-in to the new clock-out), so a missing clock-out waits for
approval like any other fix: an employee's own day goes to their manager. The
default approval route's step is now "Their manager, or HR": when the manager
is the person who sent the fix in (a line manager fixing a direct report), or
there is no manager who can decide, it goes to everyone with HR or payroll
rights except the sender and the person whose day it is, and any one of them
approves. A company whose route is still exactly the old default gets the new
one on upgrade; a route the company changed is left alone. The Exceptions tab
keeps the caller's own fixes from the last ten minutes on one line with Undo.
Undo of a clock-out fix is refused once the clock-in changed. A night-shift
clock-in after midnight belongs to the next date; the same time in and out,
a record longer than the company's open-punch limit, and a time that does not
exist (or happens twice) on a daylight-saving day are refused in plain words.

1.7.0 (TIMESHEETS stage 1, fix round 2): a fix to your OWN day always waits
for approval, however small (the person who files or sends it is the person
whose day it is), through every door: the row, the correction form, the
employee portal. It goes to your manager, or to HR when you have no manager
who can decide. The "under 15 minutes is applied at once" rule stays only for
fixes made for somebody else. The default route's step asks "their own day, or
15 minutes or more"; the old default and the 1.6.0 default get it on upgrade,
in the route's own language, and an edited route is left alone. Fixes already
stuck because nobody could be named move to the new route when nobody has
decided them yet; a fix whose only approver is its own sender is left for the
sender to withdraw and send again. Nobody, a system administrator included, approves their own fix or a fix
to their own day. A reviewer reads the day as "Mon 14 Dec" and the times as
"07:30 AM" in the person's own zone, never the stored time or the record
number. A fix that was approved but could not be saved (for example a young
worker's daily limit) says why on the row, and what to do next.

1.8.0 (TIMESHEETS stage 2): the person was away. A "No clock-in or clock-out"
row also offers Convert to leave, Mark as day off and Mark as absent (and the
ticked-rows bar offers the same three, in one call). Convert to leave makes a
real leave request through the time off module, as the real user, on the
company's normal leave approval; while it waits the day is not asked about,
and it comes back if the leave is refused or withdrawn. Mark as day off
cancels that day's shift with a reason kept in the shift's history (only
people who may change the roster). Mark as absent is HR's recorded decision
(`pb.attendance.day.mark`): the row clears, Close & send to payroll shows it as
dealt with, pay still counts the absence. Never your own day for the last two;
a day sent to payroll is refused; Undo for ten minutes, by the person who did it.

1.8.1 (TIMESHEETS stage 2, fix round 1): HR and payroll officers may mark a
day off from the row (a narrow, logged write on that one shift; roster rights
unchanged). A line manager may convert a direct report's day to leave through
pb_timeoff's private report path; nothing is approved here. A paid public
holiday with no clock times is never an exception, and cannot be marked as a
day off. Plain sentences for every leave refusal; bulk leave lists only kinds
someone ticked can take ("N of M can take this"); the waiting-leave hide uses
the person's local day; Undo refused once an approver has acted; focus moves
to the next row after an action. New field `pb.attendance.day.mark.via`.

1.9.2 (TIMESHEETS stage 4): the Exceptions lens takes a single day from the
host (`seed.only_day`, the day sheet's "Fix on Exceptions") and shows it as a
clearable chip ("Mon 14 Dec only"); another week drops it.

1.10.0 (TIMESHEETS stage 5): every import keeps a record
(`pb.attendance.import.batch` + lines: what it created, what it changed and
the values before; `hr.attendance.pb_import_batch_id`). The Import tab lists
recent imports and offers "Undo this import" on the latest one per company:
a plain-numbers preview, then one transaction that removes what the import
added and puts back what it changed. Refused in one sentence when the day is
closed for payroll, the import is not the latest, already undone, or the
reader is not an attendance / HR / payroll officer of that company; records
changed since, or that a fix, approved overtime or an approved week depends
on, are left and counted.

1.10.1 (TIMESHEETS stage 5, fix round 1): a record the import's pairing
DELETED is kept whole on the import and an undo puts it back under its own id
(or refuses, naming the day); a day whose pay is confirmed or paid refuses
("closed" and "sent to payroll" said apart); a draft payslip adds "Pay for
<month> must be calculated again."; overtime approved before the import no
longer blocks; a record deleted since is told; a malformed id gets a sentence;
`_open_exceptions` is the one "to fix" answer the tab, badge and strip share;
the import check rows no longer clash with the page's `.vr` helper.

1.10.2 (TIMESHEETS stages 4 + 5 merged): stage 4's 1.9.3 / 1.9.4 (the
exception engine takes the caller's paid holidays, read once) and stage 5's
1.10.x together. `_open_exceptions` takes those holidays too and a `within`
group of people (filtered before the 400-person cap, and uncapped, so a
screen's own people are counted in full); the Hours grid's statuses, its
"N to fix", the Timeline tiles, the tab, the badge and the strip all count
through it.

1.10.3 (TIMESHEETS stage 5, fix round 2): `_open_exceptions` always counts
in full — the 400-person cap is a limit of the Exceptions LIST only, which
says how many to fix it leaves out (F2). An undo runs in one savepoint; a
restored record's overtime figures are worked out again and it gets back the
import it belonged to (F1). "Pay for … must be calculated again." only when a
draft payslip was worked out from clock hours (F6). After an undo the Done
panel says the import was undone, focus stays on the import list, and the
standing rule line under the list is gone (F7).
""",
    'post_init_hook': 'post_init_hook',
    'version': '19.0.1.10.3',
    'category': 'Human Resources/Attendance',
    'license': 'LGPL-3',
    'author': 'Payobook',
    'website': 'https://www.payobook.com',
    'depends': [
        'pb_hr_workforce',      # hr.shift.planning, hr.attendance rail, weekentry
        'biz_approval_chain',   # the generic state machine + stepper
        'biz_approval_workflow',   # the route its ladder now runs on
        'pb_sidebar',
        'pb_import_kit',
        'pb_filter_kit',        # the shared filter panel on the corrections
        'pb_wf_kit',            # wf_context (embedded lens binds to the shared week)
        # soft-hooks (resolved via `in self.env`, module stays installable
        # without them): pb_business_trip (trip-day exclusion), hr_holidays
        # (validated-leave exclusion — already a pb_hr_workforce dep in practice).
    ],
    'data': [
        'security/pb_attendance_flow_security.xml',
        'security/ir.model.access.csv',
        'data/ir_sequence_data.xml',
        'data/attendance_rule_data.xml',
        'views/attendance_flow_views.xml',
        'views/attendance_flow_action.xml',
        'data/pb_sidebar.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'pb_attendance_flow/static/src/scss/pb_attendance_flow.scss',
            'pb_attendance_flow/static/src/js/pbaf_icons.js',
            'pb_attendance_flow/static/src/js/pb_attendance_flow.js',
            'pb_attendance_flow/static/src/xml/pb_attendance_flow.xml',
        ],
    },
    'installable': True,
    'application': False,
    'auto_install': False,
}
