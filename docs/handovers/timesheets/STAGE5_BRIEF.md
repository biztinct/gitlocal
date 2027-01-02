# TIMESHEETS stage 5 — Undo the last import; path-to-payroll strip

Another agent started you: do your brief, do not ask anyone to choose a route,
do not start agents of your own. **Do not commit, push, deploy or touch any
server.** Work only in `/Users/adity/Documents/GitHub/gitlocal-timesheets-s5`
(branch `timesheets-s5`, cut from stage 4's commit; stages 1–2 are live, 3 is
about to be released, 4 is being checked in a sibling worktree — do not touch
the siblings). Local system `~/odoo19`; make and keep ONE walk DB `ts_s5_walk`
(copy of `ts_s4_walk`, upgraded); other DBs `ts_s5_*`, dropped at the end.

**To avoid permission pop-ups that pause you while the owner is away:** keep
shell commands simple. Write or edit scripts with the Write/Edit tools in your
own subfolder of `/private/tmp/claude-502/s/140109398410/scratchpad` and run
them with a short plain command — no long inline heredocs, no one-liners that
rewrite files, no chained `rm`.

Read first: `docs/handovers/timesheets/RUNLOG.md`, `PLAN.md`, `STAGE3_REPORT.md`,
`STAGE4_REPORT.md` (the one time/date formatter, the one zone rule, the hours
helper — reuse them), and the owner-approved mock-up
`docs/design/timesheets-redesign-poc.html` — open it in Chrome and study the
**Import** screen ("Undo the last import") and the **path-to-payroll strip**:
they are the design to build. AGENTS.md "Payobook UI standard" binds.

## Owner rules (standing)

- **The word "Odoo" never appears in any user-visible string** (labels, help,
  errors, toasts, files, translation msgstr). Technical identifiers stay.
- Very easy English, few words, "less chaos and less for the user to read"; no
  helper sentences the screen does not need. Vietnamese in each `vi_VN.po`.
- Times `07:30 AM`, dates `Mon 14 Dec`. Tenant-neutral; demo records DEMO.
- Premium Payobook look, shared tokens and components, 4.5:1 contrast, visible
  focus, works at 390 px.
- Whatever an administrator may need to repeat must be doable from the screen.

## Build

### A. Undo the last import (Timesheets › Import)

Study both importers (`pb_attendance_flow/wizards/attendance_import.py`,
`pb_clock/wizards/attendance_import.py`) and how the Import tab lists past
imports. Then:

1. Every import records exactly what it did: which clock records it CREATED,
   which it CHANGED (with the values before), who ran it, when, the file name,
   row counts. Add this bookkeeping where it is missing (a batch record and a
   link from each touched record; a migration is not needed for old imports —
   they simply cannot be undone and say so).
2. The Import tab shows the recent imports (who, when, file, rows added /
   changed / skipped) and an **Undo** button on the LATEST import of each
   company only. Undo opens a short confirm showing what will happen in plain
   numbers ("Removes 212 clock records. Puts 8 back as they were.") and then:
   deletes the records the import created and restores the changed ones — in
   one transaction, all or nothing.
3. Safety (refuse with one plain sentence, change nothing):
   - any touched day is closed / sent to payroll (`pb_close` lock);
   - a record the import created or changed has since been edited by someone
     (stage 1 fix, manual edit, approved correction), has an approved overtime
     or anything else hanging on it — decide per case whether to refuse the
     whole undo or to skip those records and say so; prefer "skip and tell"
     with exact counts, never a silent partial undo;
   - the import is not the latest for that company; the user is not an
     attendance / HR / payroll officer of that company; `env.su` (refuse, so
     the record always names a real person).
4. After an undo the import row stays in the list marked "Undone by … on …";
   undone once only. Exceptions, Timeline and Hours grid reflect the result at
   once. Chatter/audit: who undid what.
5. Pay: an undo on days already used by a computed (not yet closed) pay run —
   find out what pay reads and make sure the next compute sees the restored
   data; report what you found.

### B. Path-to-payroll strip

A slim strip at the top of the Timesheets hub (all tabs) that shows, for the
period in view, where the period stands on its way to payroll, as in the
mock-up: Clock records in → Exceptions fixed → Overtime approved → Period
closed → Sent to payroll. Each step shows a small count or tick ("12 to fix",
"3 waiting", "Closed Mon 14 Dec") from data the hub already has or one cheap
batched call; clicking a step goes to the screen that clears it (Import,
Exceptions with the right filter, the overtime desk, Close & send to payroll).
Steps a user has no access to are shown without a link. Collapses to one line
on a phone. No new settings. It must add no noticeable time to opening the hub
(measure: server time and queries before/after for 400 people × a month).

## Prove

- Tests for the bookkeeping, undo (created, changed, mixed), each refusal, the
  skip-and-tell case, access by role and company, idempotence, and the strip's
  counts. Suites of `pb_attendance_flow`, `pb_clock`, `pb_time_hub`,
  `pb_close`, `pb_hr_workforce`, `pb_attendance_policy`, `pb_ess_workforce`
  before and after; failures BY NAME; nothing new may fail.
- Chrome on `ts_s5_walk` at 1440, 1280 and 390 px, English and Vietnamese, as
  HR officer (and line manager / employee for access): import a small demo
  file, see it on Timeline, undo it, see it gone; each refusal; the strip on
  every tab with every state; keyboard only; contrast; console clean. Delete
  screenshots and test files.
- Bump manifest versions of every module changed.

## Report

`docs/handovers/timesheets/STAGE5_REPORT.md` (short): what was built, decisions
taken, test counts before/after with differing names, timings, not done and
why, modules + versions, walk DB demo cases (do not write passwords in the
report or your final message — say where the test logins are defined instead).
Final message to me: the same in short form.
