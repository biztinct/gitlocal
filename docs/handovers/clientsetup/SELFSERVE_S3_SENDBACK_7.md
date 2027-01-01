# SELFSERVE S3 — send-back 7 (draft faults, screen faults, then task 3: the replay)

Checks on snapshot `65cf401e7` (send-back 6):
- Independent review: **the storage redesign and the rolled-back block are sound; no leak into
  live payroll found.** No pay-engine `_inherit`, flag, constraint, record rule or converter
  override is left; the security folder equals `origin/19.1`; the block is a real flushing
  savepoint, rolled back on success and on any `BaseException`, cache invalidated; draft data has
  no access grants and is cleaned with its file and plan; B1/B2 verified by running. Thank you.
- Browser walk with two invented months (14 people each): reading, totals (Gross and Net equal
  the file's Total row), private column, matching (13 + 1), changing an automatic match, "checked"
  state on the Start pack and the plan, phone width, keyboard, contrast (lowest 6.84:1) all pass;
  no scheme appears in the normal pay scheme screens after "Build draft".
- Database tests: see the end of this file.

Fix everything in parts A and B, then do task 3 (part C) in the same run. Standing rules
unchanged (no "Odoo" in anything a user sees, very easy English, no customer names, nothing to
any AI service, do not touch `models/client_apply.py`, `models/access.py`,
`controllers/confirmation.py` or their tests, no commit, no push). Version stays 19.0.21.0.0.
Report under "Send-back 7" and "Task 3".

## A. From the review

A1. **(must) One person's formula becomes the rule for everyone, with that person's amount and
name** — `pay_scheme.py` `prepare()` about lines 272–300 accepts the reader's commonest formula
shape with no minimum; the ten-person floor of send-back 6 covers typed columns only.
- 12 matched people each with `=C2+<own amount>`: 12 different shapes, the first wins, Gross
  becomes `=A+1230000`, state "converted", no acceptance asked.
- Only one of 12 people matched, with a personal top-up: the draft stores `=A+1234567` although
  the other 11 use `=C`; `_source_data` re-reads only matched rows, so the reader's "different
  formula" warning is lost.
- `=C2*0+Extra!$B$2`, one row per person on another sheet: stores a fixed item labelled with a
  person's name and the value; the label reaches the page through `_summary`; the `person_rows`
  guard skips other sheets.
Rule: a formula is kept only when its shape covers MORE THAN HALF of the people in the full
confirmed reading (all person rows of the sheet, matched or not) and at least ten people (the
same floor as B1 of send-back 6); otherwise the column is "needs a rule", and its formula,
bands and fixed items are dropped. Carry `different_rows` into the draft ("3 people have a
different formula in this column": rows only, no amounts). A fixed item read from another sheet
is kept only when the SAME cell serves more than half of the people; its label comes from the
heading or the cell address, never from a cell in a person's row. Tests for the three cases.

A2. **Unsupported country.** `_engine_scheme` refuses any company outside VN, ID, IN, SG, MY, TH,
KH, PH once a column has a formula, with "Check the company country". Say the truth: "Payobook
cannot check pay formulas for <country> yet. You can still check what we read." and keep the
draft's columns and roles usable.

A3. **One time budget.** The 20 seconds cover suggestions only; up to six re-reads (45 s each) and
the engine block sit outside it, all under the plan lock. Give one deadline to the whole
"Build draft" call (default 60 s) and a plain "This is taking too long" result that keeps what
was built so far out of the page (nothing half-built is stored).

A4. **Final settlement message** (`pb_hr_fullandfinal`): in the monthly load the new refusal is
wrapped as "formulas could not be worked out… (Choose an active pay scheme…). Check the pay
data". The pay data is not the problem: give this case its own sentence ("This person's pay
scheme is not in use. Choose a pay scheme that is in use, then work it out again.").

A5. Tests the review asks for: post-commit hooks unchanged after the block
(`len(cr.postcommit._funcs)` or the equivalent before/after); `KeyboardInterrupt` and generator
close inside the block; existing schemes and the company row unchanged in VALUES, not only
counts; an archived-scheme settlement still opens, approves and prints; a monthly load on a
non-active scheme.

## B. From the browser walk

B1. **(must) The draft shows no formulas.** Gross, Tax, Insurance and Net show only "Converted".
For every worked-out column show the rule in words, built from the column headings of the file:
"Gross pay = Basic pay + Allowance + Overtime", "Tax = 10% of Gross pay", "Insurance = 8% of Basic
pay", "Net pay = Gross pay − Tax − Insurance", with the evidence ("14 of 14 people, 2 months").
Rounding shown in words ("rounded to whole numbers"). A band table shows its bands. Cell
addresses and engine codes only inside a folded "For the formula team" part.
B2. **(must) "Read again" silently throws work away.** It clears person choices with no
question, and the warning sentence appears only after confirming. Before any action that clears
choices or a confirmation, ask once, naming what will be lost ("Reading again clears 3 choices
you made and the confirmation. Read again?"). Same for "Clear my choices and read again".
B3. **(must) "Make a second draft" loses the edited draft from view.** After "Keep the edited
draft and make a second one?" the accepted suggestion and role change are gone and there is no
way back. Either drop second drafts (simplest: "Build again" keeps every accepted suggestion
and role choice that still applies and lists the ones that no longer apply) or show a small
switcher "Draft 1 (edited 2 Jan) · Draft 2". Choose the simpler one and say which.
B4. **"Remove" on the Start pack** asks nothing, and a two-month draft disappears without a
word. Ask first, naming the consequence ("Remove this file? The draft pay scheme built from
it will be removed too."), and after removal say what was removed.
B5. **Pay roles.** "Gross pay" is set to "Adds to pay" although it is a total of columns that
already add to pay (double counting). A column worked out only from other pay columns as a sum
is a "Total" (information), not an earning; Net is "Net pay"; deductions "Taken from pay";
"Total deductions" is found when a column equals the sum of the deduction columns, else the
page says "No total deductions column in this file" rather than leaving "Find it for me".
B6. **Dates differ for one action**: the Start pack and the plan say "Checked … 1 Jan 2027", the
check page says "2 Jan 2027, 5:44 am". Use the user's time zone everywhere (the first two
show the UTC date).
B7. **Person picker**: with the long list open, the row being matched is far below the search box,
off screen. Keep the row's own line (row number, staff number, name as written) visible at the
top of the picker.
B8. **Bad .xlsx message** talks about PDFs: "Choose an Excel or CSV file. We keep PDF files but
cannot read them." For a file with the right ending that cannot be opened say: "We could not
open this file. Save it again as Excel (.xlsx) or CSV and upload it again."
B9. **File tabs**: on opening, neither month is highlighted although one is showing; tabs do not
show which file is checked. Highlight the open one and add the state ("Checked" / "Not checked
yet") to each tab.
B10. **Words a newcomer will not follow**: "Converted" → "Rule found" (and "Rule found · needs
your OK" for a suggestion); "Person detail" → "About the person (name, department…)"; "Needs a
rule" → "We could not work out the rule"; "Already included in another total" → "Counted
inside <column name>"; "Decimal mark for this sheet" → "How numbers are written in this file"
with examples "1,234.56" / "1.234,56"; the help line "Tick 'not a person'" must use the real
control's name. Apply to en, vi, id.
B11. **One name**: the page mixes "Your pay files" and "Check what we read". Use "Check what we
read" for the page, the menu and the links.
B12. After confirming there is no success message and the notes box disappears entirely. Show a
short confirmation line ("Checked. You can build a draft pay scheme now.") and keep dealt-with
notes visible as done.

## C. Task 3 — Replay and differences

Do task 3 of `SELFSERVE_S3_HANDOVER.md` (sections 3.1–3.7) with these changes, which win:

C1. **Where the engine runs.** `_evaluate_config_overlay(config, inputs, overrides)` needs a
config record: create it with the existing rolled-back block (`_engine_scheme`) and work out
people INSIDE the block; collect results in plain Python values; leave the block; only then
write `pb.cs.pay.replay*` rows. Nothing computed inside the block may be written inside it.
The "zero new rows in every pay-engine table" test must also cover a replay.
C2. **In pieces, with progress.** A replay never runs as one long request. Each call works out at
most N person-months (choose N so a call stays under about 10 s; one block per call), stores
their lines, and returns progress ("Checked 400 of 2,500 people for March 2026"); the page
calls again until done; a replay that was interrupted continues where it stopped; a change of
the draft (fingerprint) starts it again and says so. The plan lock is held per call, not for
the whole replay.
C3. **Sign-off is NOT in this task** (3.6's last part moves to task 4). Build the "matched" rule
and the checklist data of 3.6, but no button that creates or changes anything in the pay
engine. Do not use the engine's `validated` transition anywhere.
C4. **Privacy.** `pb.cs.pay.replay.line` holds a person's numbers: no access grants, read only
through `pay_review` for administrators and Payroll Managers of the plan's company, never in a
log line, a warning, a contact's page or anything sent to an AI service. Causes (3.4) show
counts, months and a typical size; people and their two numbers appear only when the reviewer
opens a cause. Removing a file or deleting the plan removes its replay rows.
C5. **Try a fix / use a fix** (3.5) change only the draft data in `pb.cs.pay.draft` (never an
engine record): "try" writes nothing at all; "use" writes the draft and marks the replay as
out of date.
C6. **Screen.** Add the replay to the existing page as the next section after the draft ("Check
against your files"): per month "13 of 13 people match", Gross / Deductions / Net file against
rebuilt (totals only), the causes with "Try this fix" / "Use this fix", exceptions with a
note. Very easy English; same components as the rest of the page. The full five-step page and
the client's side stay in task 4.
C7. Tests as 3.7, changed for C1–C5: try-a-fix writes nothing (assert no write on
`pb.cs.pay.draft` and no row in any pay-engine table); chunked replay gives the same result as
one pass; interruption and continue; the draft changing mid-replay; a contact cannot read a
line by RPC or `/web/content`.

Say in the report exactly what you could not run.

## Test results of snapshot `65cf401e7` (run by me)

Local database upgraded from the released stage 2, `-u pb_client_setup,pb_hr_fullandfinal`:
**216 tests, 0 failures, 0 errors** (`TestPayRead` with the rollback, cleanup and copy-scheme
tests, `TestStartPack`, `TestSetupPlan`, `TestMenuAccess`, `TestStartFill`, `TestReview`, and
the `pb_hr_fullandfinal` tests). The upgrade itself has no error. So again every fault above is
one the tests did not cover: each fix needs its test.
