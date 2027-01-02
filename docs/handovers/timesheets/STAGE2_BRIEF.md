# TIMESHEETS stage 2 — the person was away: convert to leave, day off, absent

Worktree `/Users/adity/Documents/GitHub/gitlocal-timesheets-poc`. Stage 1 is live (commit e7087a8cd,
on origin/19.1). Start from the latest `origin/19.1` on a new local branch `timesheets-s2`
(`git fetch origin 19.1 && git switch -c timesheets-s2 origin/19.1`). Do not commit, push or deploy;
do not start agents of your own; do not ask the owner anything.

Read first, in `docs/handovers/timesheets/`: `SHARED_NOTES.md` (rules for every worker, local test
recipe, report format), `RUNLOG.md` (code facts + every owner decision), `PLAN.md` (stage 2 line),
`STAGE1_BRIEF.md` and `STAGE1_REPORT.md` (how the row was built), `STAGE1_CHECK*.md` (the kinds of
faults the checkers look for — avoid them this time). The approved look is the mock-up
`docs/design/timesheets-redesign-poc.html` (Exceptions tab: the three quiet links under a
"No clock-in or clock-out" row and the teal leave box; open it in a browser and click through).

Standing rules (also in SHARED_NOTES): the word "Odoo" never appears in a user-visible string
(identifiers are fine); every time on screen is `07:30 AM`; very easy English, few words — the owner
removed helper sentences such as "Did not work that day?", do not add any; Lucide icons, no emoji, one
solid primary button per row/bar, contrast 4.5:1; every tenant, no customer names (demo records are
prefixed DEMO); whatever is done must be repeatable by an authorised administrator from the screen.

## What to build (row kind "No clock-in or clock-out" only)

Three quiet links on the row, after the time form, as in the mock-up:
**Convert to leave** · **Mark as day off** · **Mark as absent**. The same three in the ticked-rows bar.

### 1. Convert to leave (owner decision: the NORMAL leave approval applies)
- Shown only to people who may request leave for others in `pb_timeoff` (the right
  `pb.timeoff.apply_on_behalf` itself checks — find it at `pb_timeoff/models/pb_timeoff.py` ~:819; kinds
  from `get_apply_kinds` in `timeoff_request.py` ~:417; preview from `preview_request` ~:497). Do not
  invent a second permission. Never for your own day unless the leave module itself allows a person to
  request their own leave there (then it is simply their own request).
- Click opens the teal box in the row: leave type (only the types that person may take), whole day by
  default (half day only if that type allows it), the balance before → after from `preview_request`,
  one solid button "Convert to leave", "Cancel". No free-text essay; a note field only if the leave
  type requires a reason.
- Save = a real leave request through `apply_on_behalf`, which then follows that company's normal leave
  approval. Nothing is approved here. The row leaves the list at once with a toast
  "Leave request made for <name>. It is waiting for approval." + Undo (Undo = withdraw/cancel the
  request with the leave module's own verb, same 10-minute line "Saved in the last 10 minutes").
- While the request waits, the day must not come back as a missing-punch exception: show it nowhere in
  the queue (or, if the engine cannot know, as a quiet "Leave waiting for approval · <who>" row with
  Withdraw — pick what the exception engine supports cleanly and say which). If the leave is refused
  or withdrawn, the exception returns.
- Errors from the leave module (not enough balance, overlapping leave, locked period, not eligible)
  show on the row in its own plain sentence; one bad row never fails the others in a bulk save.

### 2. Mark as day off
- Means "this person was not meant to work that day": cancel that day's published shift for that
  person WITH a reason (the exception engine already drops a missing punch when the shift is cancelled:
  `pb_attendance_flow/models/shift_planning.py` ~:109). Reason is picked from a short list
  (Roster was wrong · Swapped shift · Public holiday · Other + note), stored on the shift and shown in
  its history.
- Who: the people who may edit the roster for that person (use the roster's own rights; officers yes,
  a line manager only if the roster already lets them). Never your own day.
- Undo for 10 minutes restores the shift exactly (state and times). A locked / sent-to-payroll day is
  refused with the existing plain sentence.

### 3. Mark as absent
- Means "was meant to work, did not, no leave": a recorded acceptance that clears the row while pay
  still treats the day as absent (there is no "absent" record today). Use the existing waiver
  (`pb.close.review` via `review_flag`, `pb_close/models/close.py` ~:739) if it fits a single
  person-day; otherwise add the smallest honest record (who, when, reason) that the exception engine
  and Close & send to payroll both read, so the day stops being asked about everywhere and pay is
  unchanged (no hours appear). Reason from a short list (No show · Unpaid day agreed · Other + note).
- Who: HR / payroll officers (`_is_officer`); a line manager's "absent" for a report is allowed only
  if it goes through an approval the product already has — if that is not clean, officers only, and
  say so. Never your own day.
- The Hours grid / Timeline keep showing the day as it is today (stage 3 and 4 will show an "Absent"
  tag); do not redesign them now, but do not break `pb.time.review` — add a flag to its day data if
  that is free.
- Undo for 10 minutes.

### Shared behaviour
- One RPC per action that takes many rows, per-row savepoint, per-row result, same toast pattern
  ("4 done, 1 needs a look") and the same server-side re-check that the row is STILL an open exception
  and inside the caller's people (see `_fix_file` in `attendance_fix.py`).
- Bulk bar gains the three actions; "Convert to leave" in bulk asks once for the leave type and applies
  it to each ticked row, showing per-row outcome.
- Everything keyboard reachable; focus returns sensibly; skeleton/empty/error states stay as in stage 1.
- Lesson text (`pb_time_hub/learn_manifest.py`, en + vi) and `vi_VN.po` updated; manifests bumped.

## Numbered checks (report pass/fail with proof for each)
1. Module tests: new tests for each action (rights, own day refused, locked day, bulk with one bad row,
   undo, stale row, other company, leave refused → exception returns); all existing suites green
   (biz_approval_workflow, pb_attendance_flow, pb_close, pb_me_attendance_review, pb_time_hub,
   pb_timeoff; pb_ess_workforce has 9 known old failures — same 9, no more).
2. Leave really follows the normal approval: prove with a route that needs a manager and one that
   needs none; balances move only as the leave module moves them.
3. Pay: an "absent" day and a "day off" day produce no hours; a converted day is paid only as that
   leave type says. Show the numbers before and after on a demo person.
4. Chrome at 1440 and 1280 px as HR, a line manager and an employee: each action single and bulk, Undo,
   every error, keyboard only; no page overflow; console clean; contrast measured; text read for
   banned words/formats.
5. No regression of stage 1 flows (save times, Use shift times, waiting/Review, Undo line).
6. PO gate, lesson, versions.

Report to `docs/handovers/timesheets/STAGE2_REPORT.md` in the format SHARED_NOTES gives: what changed
(file table), each check with proof, what the leave/roster/close modules do that you did not alter,
anything found on the way, anything not done, the exact module list for the release, and a score
against the design bar. Keep the walk database (name it `ts_s2_walk`), drop the others, delete
screenshots.
