# TIMESHEETS stage 2 — fix round 1

Worktree `/Users/adity/Documents/GitHub/gitlocal-timesheets-poc`, branch `timesheets-s2`, stage 2
uncommitted. Read first, in this folder: `SHARED_NOTES.md`, `STAGE2_BRIEF.md`, `STAGE2_REPORT.md`,
`STAGE2_CHECK.md` (file:line and reproduce steps for every finding), `RUNLOG.md` (last section: owner
decisions). Rules as before: no commit, push or deploy; no agents; do not ask the owner; "Odoo" never
in a user-visible string; very easy English, few words; keep `ts_s2_walk` usable, drop other
databases, delete screenshots. Another builder works in the sibling worktree `gitlocal-timesheets-s3`
on the Timeline day view and time formats — do not touch that folder or `ts_s3_*` databases.

## A. Owner decisions (19 Dec 2026)

A1. **"Mark as day off" is also for HR and payroll officers** (the cockpit's `_is_officer` people), from
the Exceptions row only. Do it inside the action (the action checks officer + not own day + the
person is in the caller's people, then cancels that one shift with the reason through a narrow,
audited elevated write); do NOT widen roster access rights or record rules. Attendance administrators
keep it as built.

A2. **Line managers may "Convert to leave" for their direct reports**; the request then follows the
company's normal leave approval exactly as if filed on the leave screens. Use the leave module's own
on-behalf path if it already allows a manager; if not, add the narrowest path (direct reports only,
same company, same eligibility/balance/overlap checks, the request records who filed it). Day off and
absent stay hidden from line managers. Never your own day from this screen.

## B. Decisions taken for the owner (recommended options; listed to the owner afterwards)

B1. **Public holidays (check finding 1 — pay loss, must fix).**
- A day that is a public holiday for that person (their holiday calendar, as pay sees it) and has no
  clock times is NOT an exception: the engine stops raising "No clock-in or clock-out" for it. (If the
  person did clock, nothing changes.) Prove on the demo worker that holiday pay is identical with the
  row gone.
- Remove "Public holiday" from the day-off reasons. "Mark as day off" on a public-holiday shift is
  refused with one plain sentence, so cancelling a shift can never take holiday pay away. Add a test
  with a roster-only worker (no weekly pattern): paid days are unchanged by anything this screen offers.
- More generally: add a test that "day off" on an ordinary day changes pay only by removing that day's
  expected hours/absence, for a weekly-pattern worker and a roster-only worker; report the numbers.

B2. **"Convert to leave" appears only for people who can really use it** (finding 2): hide the link
(single and bulk) unless the leave module will accept an on-behalf request from this user for this
person; never widen HR/payroll managers' leave rights. No raw access message can reach the screen: any
unexpected access refusal becomes "You cannot request leave for this person."

B3. **Plain sentences for leave problems** (finding 3): map the leave module's refusals to short
sentences written for the HR reader (e.g. "DEMO An has no Annual leave days left.", "DEMO An already
has leave on Thu 17 Dec.", "Leave cannot be changed for this day: it is sent to payroll."); dates as
`Thu 17 Dec`; anything unmapped → "This leave could not be saved. Open Time off to see why." Keep the
original text in the server log only.

B4. **Bulk leave** (finding 4): the type list shows only types at least one ticked person can take;
preselect the one most ticked people can take; before saving show "N of M can take this"; rows that
cannot are skipped with their plain reason, the rest are saved.

B5. **Zone** (finding 5): the "leave is waiting" hide must use the person's local day
(`_pb_local_tz`), tested with an Australia/Sydney worker and a night shift.

B6. A waiting leave filed elsewhere keeps hiding the day from Exceptions (it stays on Close & send to
payroll) — keep, add a test. Undo of a converted leave is refused once any approver has acted
("Already being approved. Open Time off to withdraw it."). Focus goes to the next row (or the tab's
first control) after an action. The Undo button reads "Undo" for every action. Fix the untrue lesson
sentence (en + vi). Cut the two helper lines under the reason box.

## C. Proof
- Tests for every item above; re-run the suites named in STAGE2_BRIEF check 1; same 18 old failures,
  no more (name any difference).
- Chrome at 1440 and 1280 px as HR officer, payroll manager without time-off rights, attendance
  administrator, line manager, employee: what each sees and can do; bulk leave; a public-holiday day;
  keyboard only; console clean; contrast.
- Append "Fix round 1" to `STAGE2_REPORT.md`: each item done / not done with file:line and proof, how
  A1 and A2 were built and why they are safe, pay numbers for B1, and the final module list for release.
