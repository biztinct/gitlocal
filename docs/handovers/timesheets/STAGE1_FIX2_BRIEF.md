# TIMESHEETS stage 1 — fix round 2 (the last round)

Worktree `/Users/adity/Documents/GitHub/gitlocal-timesheets-poc`, branch `timesheets-s1`, all of stage 1
uncommitted. Read first, in this folder: `SHARED_NOTES.md`, `STAGE1_CHECK2.md` (the second independent
check: file:line and reproduce steps for every item below), `STAGE1_FIX_BRIEF.md`, `STAGE1_REPORT.md`.

Rules as before: no commit, push or deploy; no agents; "Odoo" never in a user-visible string; every
time on screen `07:30 AM` in the person's own zone; keep `ts_s1_walk` usable (set the walk browser /
demo users to Ho Chi Minh City time), drop other databases, delete screenshots. Keep the change small:
this is the last round before release, so do not redesign anything that passed.

## A. Owner decision (18 Dec 2026): a fix to your OWN day always waits

Any correction where the person who files or sends it is the person whose day it is must go to an
approver, however small (create, adjust, delete; every door: the row, More options / composer, backend
form, portal Request a fix incl. clock-in only and removing an open clock-in). The under-15-minutes
"applied at once" rule stays for fixes made for SOMEBODY ELSE. Build it in this process's own adapter
(for example a route fact such as `own_day` and the default step condition "minutes >= 15 OR own day",
or the cleanest equivalent the definition language supports) — not by weakening the engine. The
existing companies' default routes (old default AND the round-1 default) get it on upgrade; an edited
route is left alone and logged, as in round 1. Own-day approver is the same manager-or-HR slot (never
the person themselves). "Who is HR" stays as built: everyone with HR or payroll rights (owner confirmed).
Tests: the chained 14-minute cases and the portal cases from STAGE1_CHECK2 finding 2 now wait; a
manager's 5-minute fix for a report still applies at once; migration cases.

## B. From the second check

1. **Review shows UTC.** The form HR opens from Review (the old composer) and the approvals inbox chips
   for a correction show raw `2026-12-14 00:30:00` in UTC. Show the day as `Mon 14 Dec` and times as
   `07:30 AM` in the person's zone (the one helper, `_pb_local_tz`), with the zone label, in: the
   composer when opened for review (read-only summary of current → new times is enough; do not rebuild
   the composer), `_approval_detail` chips / title, and no record number (ATC/…) in what a reviewer reads.
2. **Approved but could not be saved** (e.g. young-worker cap): the row must not say "Waiting for
   approval · HR" for ever. Show the plain reason and what to do (Withdraw / change the times).
3. **Administrator can approve their own day when a company has no route**: refuse it (own-day and
   own-filing are never approvable, admin included) unless that breaks a documented rule — then report.
4. Minors: after the upgrade the step title/label is in the company's language where a translation
   exists; the lesson and module description are true about small fixes and own day (en + vi); the
   portal button/flash says who it really goes to ("Send for approval" style wording instead of
   "Send to my manager" when it goes to HR); bound the date range a crafted `fix_times` item can make
   the server scan; fixes already "Stuck" before the upgrade: re-seat them on upgrade if the engine has
   a safe documented way, otherwise leave them and report how many the walk database has.

## C. Proof and report

Re-run the five suites (expect all green; report counts). Walk the changed flows in Chrome at 1440 and
1280 px as HR, manager and employee. Bump versions where files changed, update `vi_VN.po`.
Append "Fix round 2" to `STAGE1_REPORT.md`: each item done / not done with file:line and proof, and
the exact list of modules whose files changed in the whole of stage 1 (for the release command).
