# TIMESHEETS stage 1 — fix round 1

Worktree `/Users/adity/Documents/GitHub/gitlocal-timesheets-poc`, branch `timesheets-s1`, stage 1 is
uncommitted in the tree. Read first, in this folder: `SHARED_NOTES.md` (rules, local test recipe),
`STAGE1_BRIEF.md`, `STAGE1_REPORT.md`, `STAGE1_CHECK.md` (the independent check: reproduce steps and
file:line for every finding), `RUNLOG.md` (owner decisions, last section).

Rules: do not commit, push or deploy. Do not start agents. The word "Odoo" never appears in a
user-visible string (identifiers are fine). Every time on screen is `07:30 AM`. Empty time boxes are
blank. Work on copies of the local database; keep `ts_s1_walk` usable for the next checker.

## A. Owner decisions (18 Dec 2026) — must be built

**A1. An added clock-out waits for approval like any other fix.**
`_correction_minutes` (`pb_attendance_flow/models/attendance_correction_approval.py:53-78`) counts 0
when an `adjust` adds `new_check_out` to a punch that has none, so the default route (minutes >= 15)
applies it at once for anybody, own day included. Make an added clock-out count the time it adds
(new check-out minus the punch's clock-in); likewise an added clock-in if that case can exist. This is
the fact the route reads, so every door (the row, the old composer, My team > Attendance in
`pb_me_attendance_review`, the backend form) is closed together. Check `pb_me_attendance_review` and
the portal "Request a fix" still work and say something true to the user when the fix now waits.
Result wanted: employee's own day → waits for their manager; manager for a report → waits for HR (A2);
HR / payroll on someone else's day from the row → at once (unchanged); nobody's own day applies at once.

**A2. A manager's fix goes to HR; nothing ends "Stuck" on the default route.**
When the only approver the default route names is the person who filed it (a line manager filing for a
direct report; HR filing their own day whose manager is absent or is themselves), the request must wait
for HR: people with the HR / payroll officer rights (`_is_officer` groups; see `_OFFICER_LAST_RESORT`
in `attendance_correction.py` for the existing last-resort idea), never the filer and never the
employee whose day it is. Constraints:
- No one ever approves their own fix or a fix to their own day. `_approval_can` keeps refusing that.
- Do not weaken the generic engine's conflict rule (`biz_approval_workflow/models/engine.py:718-722`).
  Prefer this process's own binding hooks / default route seed (for example a fallback step or seat
  for this process). If the engine truly needs a small, generic, opt-in extension, keep it minimal,
  cover it with engine tests, and explain it in the report.
- Companies that already have the seeded default route must get the new behaviour on upgrade
  (migration); a route a company has edited must NOT be overwritten — detect and leave it, and say so.
- On the row: the manager sees "Waiting for approval · HR" + Withdraw; HR sees "Waiting for your
  approval" + Review and can approve. If there is truly no HR person other than the filer, the row may
  say so plainly — that is the only allowed "stuck" on the default route.
- The four old failing tests in `TestAttendanceFlow` exist because the demo company has a live route;
  if your change touches what they assert, fix the tests properly, do not delete them.

## B. Checker findings — fix all "should fix", and the minors listed

1. **Privacy**: legal given name (`pb_legal_first_name`) must not reach non-officers
   (`attendance_fix.py:475, 500-507`). Non-officers get the ordinary name only. Re-check every field
   `_fix_enrich` and `_card` send to a line manager or employee against what they could read before.
2. **Undo for the full 10 minutes.** The only Undo is in a 4-second toast. Keep the toast (make it stay
   8 seconds, pause on hover/focus) and add ONE quiet line at the top of the Exceptions tab,
   "Saved in the last 10 minutes · N", that opens a short list (person, day, times in `07:30 AM` form,
   Undo). It is fed by the server (the caller's own fixes still inside the window), survives a reload,
   and disappears when empty. No extra helper sentences.
3. **Undo of a clock-out fix** must refuse if the clock-in changed after the fix, and must restore the
   punch's source exactly (`attendance_fix.py:297-314`); store what is needed to compare.
4. **Night shift**: a clock-in picked after midnight belongs to the next calendar day when the shift
   is overnight and the time is in the shift's after-midnight part; same time in and out is refused,
   never a 24-hour punch (`attendance_fix.py:650, 660-666`). Cap any saved span at a sane maximum and
   say why in plain words.
5. Minors: load-error screen shows no raw web address; "See the hours grid" appears where the report
   said (or remove the claim and the dead path); zone label uses the offset on the row's date; a wall
   time that does not exist or is ambiguous on a daylight-saving day is refused with a plain sentence;
   `undo_fix` with a bad id returns a per-id error; server-made text (saved reason label, day names,
   city/zone words) is translated for Vietnamese users; the Save times focus ring matches the shared
   style; reaching minutes by keyboard is quick.
6. If saving 400 rows can be made clearly faster with batching that keeps per-row savepoints and all
   checks, do it; otherwise leave it and report the timing.

## C. Tests and words

- New tests on a database WITH the default approval route for: missing clock-out by employee (own day),
  by a line manager, by HR on own day, by HR on another's day; manager's missing-punch fix waits for HR
  and HR approves it; the filer cannot approve; the migration leaves an edited route alone; items 1, 3, 4.
- Lesson (`pb_time_hub/learn_manifest.py`, en + vi), module descriptions and `vi_VN.po` say exactly what
  now happens. Bump versions again where files changed.
- Re-run the five suites; report before/after counts. Walk the changed flows in Chrome at 1440 and
  1280 px as HR, manager, employee; delete screenshots.

## Report

Append a "Fix round 1" section to `STAGE1_REPORT.md`: each item above with done / not done, file:line,
proof; exactly how A2 was built and why it is safe; anything you chose not to do and why.
