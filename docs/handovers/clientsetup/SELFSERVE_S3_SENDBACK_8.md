# SELFSERVE S3 — send-back 8 (replay correctness, screen faults, then task 4)

Checks on snapshot `bf8f14157` (send-back 7 + task 3):
- Independent review: **no route by which the replay changes live payroll, no leak of pay
  data.** Every engine call is inside the rolled-back block; lines, progress and causes are
  written after it; `_evaluate_config_overlay` writes nothing and reads only the inputs, the
  temporary rules, their defaults and rate tables; no access grants on the replay models; A1
  verified by running five hostile cases. Verdict NOT READY for the correctness of the replay
  itself (part A).
- Browser walk and database tests: see parts B and D.

Fix parts A and B, then do task 4 (part C) in the same run. Standing rules unchanged (no "Odoo"
in anything a user sees, very easy English, no customer names, nothing to any AI service, do not
touch `models/client_apply.py`, `models/access.py`, `controllers/confirmation.py` or their
tests, no commit, no push). Version stays 19.0.21.0.0. Report under "Send-back 8" and "Task 4".

## A. From the review

A1. **(must) A second, unrelated error disappears under a first one** (`pay_compare.py` about
lines 80–86): everything downstream of a difference is folded, whatever its size. Case: Tax is
off by 20,200 and Net is separately off by about 880,000; the only root shown is Tax; an
exception note on Tax clears the person. Rule: work out each rule, and the three totals, on
the FILE's own values of its inputs (the file's Gross when checking Tax, the file's Tax and
Insurance when checking Net). A column that still differs on the file's own inputs is a root
of its own; only a column that matches on the file's inputs is folded under its upstream root.
Test: two independent errors on one person give two roots.

A2. **(must) Ordinary rounding is "Not explained"** (`pay_compare.py` about line 116): the rule
wants 75 % of gaps in one direction, but rounding to the nearest goes both ways; files rounded
to the nearest 10, 100 or 1,000 with 12 and 40 people all gave "unknown" and no fix. Drop the
direction test (the check that every gap closes is the proof). Related: one person with a
different amount removes the rounding or limit fix for the other 39: keep the draft's
`different_rows` and typed-by-hand rows out of the set a fix must close, and give them their
own cause. Tests with mixed-sign gaps (the current tests all use +3).

A3. **(must) "All checks passed" while a whole month is wrong** (`pay_compare.py` about lines
100–103, `pay_review.xml` about line 392). All 12 people right in October and wrong in December
gives matched 12, left 0, ready true, with "0 of 12 people match" for December on the same
page. The at-least-one-month rule came from my brief; it is wrong for sign-off. New rule, which
replaces 3.6 / SS-R11 for the checklist:
- the unit is the **person-month**. A person-month is settled when every compared column and
  Gross, Deductions and Net are within tolerance, or it carries an exception with a note;
- the page shows, per month, "11 of 13 people match · 2 to look at", and overall "Still to look
  at · 2 people in 1 month"; "All checks passed." only when every person-month of every
  checked month is settled;
- a reviewer may take a whole month out of the check with a reason ("Leave this month out" —
  for a month paid under older rules); it then shows as "Left out: <reason>" and does not
  count; at least one month must stay in;
- the checklist for sign-off (task 4) needs: every person-month settled, no failing rule, at
  least one month checked, every file row that is not an employee looked at.

A4. **Using a fix deletes every exception note without asking** (`pay_replay.py` about line 306
removes the run and its lines; accepting a rule or changing a role does the same). Keep notes
whose person, month and file numbers are unchanged and re-attach them after the next replay
(an exception on a person-month that now matches is dropped and listed: "2 notes are no longer
needed"). Where a note cannot be kept, ask first, naming the number.

A5. **Older months use the newest fixed value** (`pay_scheme.py` about line 281 only records that
a rate changed): 8 % in October and 8.5 % in December makes October wrong for everyone as "Not
explained". Store the value per month in the draft, replay each month with its own value
(`value_overrides`), and say it in words on the draft ("Insurance = 8% of Basic pay until
November 2026, 8.5% from December 2026"). The scheme to be signed off carries the newest value;
say that on the page.

A6. **Refunds never match** (`pay_compare.py` about line 51 always uses absolute deductions; the
product uses signed ones when they reconcile gross to net, `payslip_money.py` about line 5). A
−50 tax refund gave 350 against 450. Use the product's own rule.

A7. **Time limits**: the six seconds start after the temporary scheme is built
(`pay_replay.py` about line 56) and "Try" has none (about line 76). One deadline per call
covering the build, passed to both; when it runs out the call returns what it finished and the
page calls again (no half-written piece).

A8. **Lock the draft, not the plan, during a replay piece** (suspected): each call updates the
plan row and saving a client's answer needs the same row; back-to-back calls could use up its
retries. Take the plan lock only to read the state, then lock the draft / replay row.

A9. **Part of a month** (`_partial`): it ignores `contract_date_end` and treats a start on the 1st
or a mid-month renewal as part of a month. A person-month is "part of a month" only when the
first contract starts after the 1st of that month or the last one ends before its last day.

A10. **One tolerance of 1.0 for every column**: it equals the engine's currency default, but the
engine is stricter for percentages and whole numbers, and 1.0 is wrong for a currency with
cents (a 0.95 error matches). Use the engine's own tolerance per kind of value and the
company currency's rounding (`formula_engine/comparison.py`); a rate or hours column is never
compared with the money tolerance.

A11. Tests the review asks for, beyond those named above: notes surviving "Use this fix"; a rate
that changes between months; a refund; right in one month and wrong in another (A3); a timed
40-person call on a wide file (assert under the deadline).

## B. From the browser walk

Walk with three invented months (14 people each; December has one hand-typed Tax and one
hand-typed Insurance). What works: upload and months; reading, totals and matching in all three
months (Net equal to the file); tabs show "Checked" / "Not checked yet"; "Checked. You can build
a draft pay scheme now."; "Read again" asks first; check dates agree on all three screens; the
draft shows rules in words with evidence ("Gross pay = Basic pay + Allowance + Overtime" 13 of
13; Tax and Insurance 12 of 13 with "Rows entered by hand · 1"; Gross as a Total; no total
deductions column said plainly); no name or single amount in the draft; the draft switcher
keeps an edited draft; the replay finds exactly the two December differences and labels them
"Typed by hand in your file"; no scheme in the normal pay scheme screen; contrast 6.84:1;
keyboard reaches every button. Faults:

B1. **(must, already fixed by the checker — do not undo) The whole style bundle failed to
compile**: `static/src/setup.scss` line 1142 `max-height: min(60vh, 420px);` → Sass error
"Incompatible units: 'px' and 'vh'", and EVERY back-office screen fell back to old styles. The
file's own pattern is `unquote("min(…)")`; line 1142 now uses it. Add a plain-Python test that
reads `setup.scss` and fails on any `min(`, `max(` or `clamp(` that is not inside `unquote("…")`
or `minmax(`, so this cannot come back. Several layout faults below were seen on the fallback
style; re-check each in your own reading of the CSS and fix those that are real.
B2. **(must) "All checks passed." and "Still to check · 0" with December at 11 of 13** — this is
A3; the page must say 2 people in 1 month still to look at.
B3. **(must) Exceptions do nothing visible.** Both exceptions were saved with notes; December
stayed 11 of 13 and "Exceptions with a reason · 0", also after a reload; there is no way to run
the check again once results show. An exception with a note settles that person-month at once
(no re-run needed): December becomes "13 of 13 people match or have a note · 2 notes", the
counter shows 2, and a "Check again" button is always available.
B4. **(must) A note is lost after a draft change and re-run, with no warning** — this is A4.
B5. **"Try this fix" / "Use this fix" were never offered** for the two typed-by-hand causes. For
this cause the offer is "Keep these as exceptions" with one note for all of them (the brief's
3.4); say so on the cause.
B6. **No progress wording** while the replay runs, only a "Continue" button part-way. Show
"Checked 26 of 39 people…" and continue by itself; "Continue" only after an error.
B7. **Causes show no typical size**; for one person show nothing, for several show the range of
the gap ("between 2,000 and 15,000"), never a person's pay.
B8. **Hand-typed rows are not named** on the check page or the draft: say "Row 5 has a typed
amount in Tax" (row and column, no amount).
B9. **Start pack**: the line "We could not save your change. Check the file and try again." shows
all the time although nothing failed; a huge icon fills the page; the page scrolls sideways at
390 px (526 wide). Probably the failed style bundle (B1): check that this line is hidden by
state, not only by CSS, and that the icon has a size in the markup.
B10. **File tabs**: the open month is not highlighted; at 390 px the tabs run off the right edge
(to 446 px). Highlight the open one (`aria-selected` + style) and let the tabs wrap or scroll
inside their own row.
B11. **"Leave this row out"** opens a plain browser prompt ("Why should we leave this row out?").
Use the page's own small form with choices ("Not an employee", "Left the company", "A total
or note row", "Other" + a short note). No `window.prompt` / `confirm` / `alert` anywhere on
these pages: use the shared dialog component.
B12. **Removing a file** asks "Remove this file? The draft pay scheme built from it will be
removed too." Also name the check results and notes that go with it.
B13. **Words**: "Tax = Gross pay × 0.1" → "Tax = 10% of Gross pay"; "Allowance = 800000" →
"Allowance = 800,000 for everyone" (numbers with separators in the user's format everywhere);
the deductions line says "File" although the file has no such column → "Worked out from your
file's columns"; and easier words for "Rule found" ("We found the rule"), "Counted inside
Gross pay" ("Part of Gross pay"), "Accepted suggestion" ("You agreed"), "Rebuilt" ("Worked out
by Payobook"), "Matched rows" ("People matched"). Keep "For the formula team" folded.
B14. **Heading font** is Inter on this page and Manrope on the plan screen (seen on the fallback
style; make sure the page uses the same heading classes as `static/src/plan.xml`).

## C. Task 4 — screens, the client's part, sign-off

Do task 4 of `SELFSERVE_S3_HANDOVER.md` (4.1–4.4) with these changes, which win:

C1. **One page, five steps** (4.1): turn the existing page into the Guided Studio layout — steps
on the left (Files · Columns · Draft pay scheme · Check against your files · Sign-off), the
work in the middle, progress and a worked example on the right — reusing everything built so
far; do not build a second page. Its name stays "Check what we read" in the menu; the page
heading is "Pay from your files".

C2. **Sign-off creates the real scheme — the only moment anything enters the pay engine.**
- Button "Sign off this pay scheme", shown only when the checklist of A3 is complete; allowed
  for `base.group_system` and the Payroll Manager group of the plan's company; asks once,
  saying exactly what will happen.
- It creates ONE ordinary pay scheme in the plan's company from the draft data, through the
  engine's normal create path (the same records the rolled-back block builds, this time kept):
  state **draft** (never `validated`, never `active`), name "<company> pay scheme (from your
  files, <month> <year>)", with its rules and rate tables. No employee, contract,
  `pb.person.scheme`, scheme-map, payslip or pay-run record is created or changed. No personal
  amount is in it (assert: no rule constant equals a value typed for one person).
- It records who, when and the summary (months, people, exceptions with their notes) on the
  plan, and links to the scheme in the normal pay scheme screen ("Open the pay scheme").
  Putting the scheme into use stays in the normal screens with their own checks; say so on the
  page: "Your team reviews this pay scheme and switches it on when you are ready to run pay."
- Once only: a second sign-off is refused while that scheme exists. "Changed since sign-off"
  when the draft changes afterwards; "Sign off again" then makes a NEW draft-state scheme and
  leaves the first untouched (never edits or deletes a scheme that exists in the engine).
- Removing a pay file or the plan after sign-off does not delete the scheme (it is a real
  record now); the page says so.
- Tests: the scheme is created once, in state draft, in the right company; counts of every
  other pay-engine and people table unchanged; refused when the checklist is incomplete, for
  another company's manager, for a contact, on a live site; the final-settlement default and the
  import pickers do not choose it (it is not active).

C3. **The client's part** (4.2) and **answers filled from the pay files** (4.3) as written, with
the wording of A3 ("11 of 13 people match for December 2026"), and with these limits: a contact
sees counts and questions only; names and the two numbers of "People who do not match yet" only
for the main contact and the owner of the Payroll topic, as the brief says, and only through
the client route allow-list (`models/access.py` may get the ONE new route line it needs; say
which line; nothing else in that file).

C4. Tests as 4.4 plus C2's.

Say in the report exactly what you could not run.

## D. Test results of snapshot `bf8f14157` (run by me)

Local database upgraded from the released stage 2, `-u pb_client_setup,pb_hr_fullandfinal`:
**229 tests, 228 pass, 1 failure** (37 `TestPayRead` tests including rollback, pieces against one
pass, restart, try/use, failing rule, typed cause, private line and cleanup; `TestStartPack`,
`TestSetupPlan`, `TestMenuAccess`, `TestStartFill`, `TestReview`; `pb_hr_fullandfinal`). The
upgrade has no error.

- `pb_hr_fullandfinal` `TestReadyToCheck.test_saved_settlement_survives_archiving_scheme`, test
  line 183: `rec.action_download_full_and_final()['type']` is `'ir.actions.act_window'`, the
  test expects `'ir.actions.report'`. Read what the action really returns for an approved
  settlement and decide whether the test or the code is wrong (the point to prove: a saved
  settlement on an archived scheme still opens, approves and prints).

Note: the database tests do not build the style bundle, which is why B1 passed them.
