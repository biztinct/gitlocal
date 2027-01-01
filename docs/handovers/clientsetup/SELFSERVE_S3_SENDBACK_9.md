# SELFSERVE S3 — send-back 9 (last faults before the server check)

Checks on snapshot `0b4723643` (send-back 8 + task 4):
- Independent review: **sign-off is sound** (who, company, live site, token, run, revision and
  checklist checked on the server; one draft scheme with its rules and tables; no write to
  another scheme, company default, employee, contract, person scheme, payslip or pay run; no
  mail, job or bus message; signing again makes a new scheme; links `set null`). The client's
  part is sound (one allow-list line, CSRF, company from the contact, a plain contact gets
  counts and questions only, names never embedded for them, private models without grants).
  A1, A2, A3, A6 verified by running. Verdict NOT READY for the four must-fix items in part A.
- Browser walk and database tests: parts B and C.

Fix everything, then STOP (no new features). Standing rules unchanged (no "Odoo" in anything a
user sees, very easy English, no customer names, nothing to any AI service, do not touch
`models/client_apply.py`, `controllers/confirmation.py` or their tests, no window.prompt /
confirm / alert, no commit, no push). Version stays 19.0.21.0.0. Report under "Send-back 9".

## A. From the review

A1. **(must) Importing pay data changes on every live site** (`pay_sign.py` about lines
103–116): an override drops from the import wizard's list every scheme that is not active or
not in the current main company. `import_wizard.js` (about lines 69–72) falls back to the first
scheme in the list when the asked one is missing, so a link naming a testing scheme, or a
second ticked company's scheme, silently loads against a different active scheme; a new site
with no active scheme gets an empty picker; the existing `limit=50` applies before the filter.
This module must not change what other pay screens list. **Remove the filter.** The only thing
the override may do is ORDER the unchanged full result: schemes in use (active) of the current
company first, then the rest in their existing order; nothing is hidden, an explicitly named
scheme stays selected, and the limit is applied as before. If you cannot do the ordering
without touching the result set, remove the override entirely. Tests: the list is the same set
as the parent's with and without a signed-off scheme; a named non-active scheme stays
selected; two companies ticked.

A2. **(must) Number formats break the comparison** (`pay_reader.py` about lines 1288–1290,
`pay_scheme.py` about line 30, `pay_compare.py` about lines 23–28). A money column formatted
`0` is treated as a whole-number count with tolerance 0: with amounts saved to 15 digits, 5 of
40 people matched on gaps of about 1e-12; the same file formatted `#,##0` matched 40 of 40.
Only `0`, `%` and hour formats are counted, so one odd cell decides the column: one `0` cell in
a `#,##0` column took a file from 12 of 12 to 0 of 12; one `%` cell marks Tax as a percentage
and sign-off copies that into the real scheme (`pay_draft.py` about line 164);
`test_tolerances` locks in the zero tolerance. Rule: the kind of a column (money, percentage,
hours, count) is decided from the heading and its pay role first, then from the majority of
ALL its numeric cells' formats, never from one cell and never "count" from the format `0`
alone; every comparison has a float allowance (relative 1e-9 or half the smallest unit,
whichever is larger) on top of the kind's tolerance; money uses the company currency's
rounding. Fix the test. Tests: `0`-formatted money; one odd cell; one `%` cell.

A3. **(must) A former Payroll topic owner can still see names and pay** (`pay_client.py` about
lines 98–99): switching a plan to "Our analyst" does not clear `owner_id` (`plan.py` about line
842); topic listing and answering check `mode == 'client'`, this code does not. Contacts can
also still answer pay questions in analyst mode, which ordinary answers refuse (`answers.py`
about line 514). Honour the topic owner only in client mode; refuse pay answers in analyst
mode with the same plain message ordinary answers give. Test both.

A4. **(must) Sign-off can hit a dead end** (`pay_sign.py` about lines 48–63): it refuses when
any constant equals one person's typed amount in any column (my wording in C2 caused it). With
an 11,000,000 tax allowance and one person on 11,000,000 basic pay, sign-off always fails with
a misleading message. Skip constants of kind `fixed` (lines 66–72 already need unanimous
evidence from 10 people for the others) and compare only within the constant's own source
column. Test: a constant equal to one salary signs off.

A5. **Rates typed inside formulas** (A5 of send-back 8 covered fixed cells only): `=B2*8%`
becoming `=B2*8.5%` gave 0 of 12 in the older month, "Not explained", no fix; changed tax bands
fail the same way (`pay_scheme.py` about lines 346–349). Keep the formula and the bands per
month when they differ between months, replay each month with its own, and say it in words
("Insurance = 8% of Basic pay until November 2026, 8.5% from December 2026"). If that is too
deep for a month's layout, at least label the cause "Your file used a different rule that
month" with the two rules in words, instead of "Not explained".

A6. **Leaving out the newest month still signs its rates** (`pay_sign.py` about line 73): the
draft and the scheme's name use the newest file even when it is left out of the check, so
unchecked rates enter the scheme. The scheme takes its values from the newest month that is IN
the check; say which month on the confirmation ("This pay scheme uses the rules of December
2026.").

A7. **Rounding in one month only gets no fix**: December rounded and October exact gave "Not
explained" because a fix must close every month. A rounding fix may apply from a month on
(the same "until / from" wording as A5) when it closes every person in the months it covers.

A8. **Very wide files may never progress** (suspected): if building the temporary scheme takes
more than the six seconds, every call returns nothing and the page stops with an error (the
test covers 80 columns; the reader allows 300). The deadline covers the people of a piece,
not the build: always finish at least one person-month per call, and cap the build itself at
a generous limit with a plain message ("This file has too many columns to check in one go.
Leave out the columns you do not need.").

A9. **A contact's answer can take a column out of the comparison** ("We type it each month"):
allowed, and the check then shows as out of date; make sure the administrator's page lists
what each contact's answer changed (who, when, which column, old → new) before they check
again, so nothing is waved through unseen.

A10. Tests the review asks for, beyond those named: two simultaneous sign-offs (one scheme);
excluding the newest month then signing (A6); the signed scheme can be opened and edited
through the Formula Studio's own methods without error (call the same methods its screen
calls: read, write a rule, create a version).

## B. From the browser walk

Walk as administrator and as a client contact, three invented months. The whole journey works:
no style error; files, months, matching, the page's own "leave out" form; December names "Row 5
has a typed amount in Tax" / "Row 8 … Insurance" without amounts; progress "Checked 13 of 39
people…"; October and November "13 of 13 people match", December "11 of 13 people match · 2 to
look at", "Still to look at · 2 people in 1 month", no early "All checks passed"; "Keep these as
exceptions" with notes → "13 of 13 people match or have a note · 2 notes", survives reload,
"Check again" present; notes kept across a draft change; "Leave this month out" and back; the
sign-off button missing until the checklist is complete; the page's own dialog; "Signed off by
… · 2 Jan 2027, 7:24 am"; "Changed since sign-off"; the contact sees month, counts, "Checked",
two plain questions and no name or amount; `/bizapp/…`, `/web` redirect the contact to
`/client-setup`; the contact's answer reaches the administrator; 390 px, contrast (4.7:1
lowest), fonts, no browser boxes, no banned words. The checker then read the signed scheme in
the database: ONE scheme "DEMO Farms pay scheme (from your files, December 2026)", state
draft, 7 rules (Basic pay and Overtime inputs, Allowance constant 800,000, Gross `=A+B+C`, Tax
`=ROUND(D*0.1,0)`, Insurance `=ROUND(A*0.08,0)`, Net `=D-E-F`), no 999,000 / 1,234,000
anywhere, no payslip created. Faults:

B1. **The person who signs off cannot open the result.** "Open the pay scheme" answered "You
don't have access to this yet … access to Excel Formula Configuration", and the normal scheme
list showed nothing, for a full administrator of the company without the formula groups.
Show the link only to a user who can open the scheme (check access rights and rules on the
record); for everyone else show one plain line with the scheme's name and "Your payroll
formula team can open it in the pay scheme screen." Never grant a group here.
B2. **The contact's card disagrees with the administrator's page.** After both exceptions were
noted and the scheme signed off, the contact still saw "11 of 13 … December" and both
questions; its people view said "No differences left." One state everywhere: the card uses
the same settled counts ("13 of 13 people match or have a note"), a question that an
administrator's note has settled closes with "Settled by your Payobook team", and after
sign-off the card says "Your pay scheme is signed off. Your team switches it on when you are
ready to run pay."
B3. **After removing a month**, the contact's whole pay card disappears, and the administrator's
page still shows the old sign-off with no "Changed since sign-off". Removing a file that a
sign-off used marks it "Changed since sign-off" (the scheme itself stays); the contact's card
stays with the months that remain.
B4. **Rules in words**: "Tax = Gross pay × 0.1, rounded to whole numbers" → "Tax = 10% of Gross
pay, rounded to whole numbers"; "Insurance = Basic pay × 0.08" → "8% of Basic pay" (send-back
8, B13, not done for multiplications by a decimal below 1; also "× 1.5" → "1.5 times").
B5. **Exception cards after saving** look unsaved: the reason box is empty and "Keep these as
exceptions" is still offered; the note shows only under "Show people and amounts". After
saving show the note, who and when, and a "Change the note" / "Remove the exception" pair.
B6. Grammar: "Still to look at · 1 people in 1 month" → "1 person in 1 month" (all three
languages have their own forms; use the translation plural mechanism or separate strings).
B7. **Contact's answer**: no "saved" line, the question just disappears; and "· 1" in "Typed
amounts for "Tax" in December 2026 · 1. Is that on purpose?" is unclear → "1 person has a
typed amount for "Tax" in December 2026. Is that on purpose?" and after answering "Thanks.
Your Payobook team can see your answer."
B8. **Left-hand steps**: "Files" stays highlighted while the reader scrolls through later steps.
Highlight the step in view; clicking a step scrolls to it.
B9. **One name**: the menu says "Check what we read", the page heading says "Pay from your
files". My send-back 8 asked for exactly that and it reads as two things: use "Pay from your
files" for the menu, the page and every link.
B10. Words for a newcomer: "A total" → "A total of other columns"; "Part of Gross pay" is fine;
"Separate row numbers or column letters with commas" → give an example ("Example: 3, 4").
B11. **Pay roles in the signed scheme.** The signed scheme's rules have an empty
`component_type`. Make sure the pay roles chosen on the page (adds to pay, taken from pay, paid
by the employer, total, net) are carried into the scheme the way the product's own pay totals
read them (`pb_pay_totals` / the engine's own fields), so that Gross, Deductions and Net come
out right when the scheme is later used. Test: compute the product's pay totals on the signed
scheme for one invented person and compare with the file's Gross, Deductions and Net.
B12. First screen after sign-in took about 35 s once on the walk copy (then 1.3–3.3 s). Probably
the first build of the style bundle; check that the new page does not load anything heavy on
every back-office page (its scripts belong to the lazy bundle of its own action if the module
has one).

## C. Test results of snapshot `0b4723643` (run by me)

Plain tests: 174 pass. Database tests (local, four groups): `TestPayRead` + `/pb_hr_fullandfinal`
62 tests; the client-screen group 164; the packs / Start pack / client-apply group 337; the
remaining group still running when this was written (no failure in its first 335).

C1. `TestPayRead.test_contact_question_choices_and_unchecked_answers` (line 1180): the set of
filled questions lacks `NS-12` (`PY-06, PY-07, PY-08, PY-13` are there). Find out whether the
product or the test is wrong (is `NS-12` in the plan's question set in that test? is it
filled only when a question set includes it?) and fix the wrong side. Say which in the report.
C2. `TestPayRead.test_note_survives_fix_and_role_change` (line 979): after the fix and the role
change the sign-off checklist's `ready` is False. The walk saw notes survive a draft change,
so look at what the role change does to the checklist (does it ask for a new replay and the
test not run one? does the note's person-month key change with the role?). Fix the wrong
side; a note must keep counting after a role change that does not alter that person-month's
difference, and must stop counting (with a plain line saying so) when it does.
C3. **Six failures that are also on the released main** (all in the switched-off "client
applies" path; they are fixed on the local branch `selfserve-s2b`, which must NOT be merged):
`TestGuidedClient.test_forced_password_page_reachable_for_client`,
`TestGuidedClient.test_route_cards_are_separate_and_keep_the_table_open`,
`TestClientApply.test_agency_invite_cannot_send_contact_link`,
`TestClientApply.test_interactive_rehash_preserves_only_a_matching_grant`,
`TestClientApply.test_manager_cannot_strip_or_restore_group_or_switch_account_type`, and the
subtest `TestClientApply.test_identity_pauses_even_if_both_earlier_checks_are_bypassed
(change='user')` (duplicate key on `pb_cs_contact_user_once` inside the test's own set-up).
For each: read how `selfserve-s2b` changed the TEST (`git show selfserve-s2b:<path>`), and if
the fault is in the test alone (its set-up, an order assumption, a stale expectation), bring
over that test change only. If making it pass needs a change to product code, do not make it;
list the test and the reason in the report. No file outside `tests/` changes for C3.

## D. Order and stop

A1–A4 (the four must-fix) first, then B1–B3, B11, C1, C2, then the rest. Run the plain tests
and the Node screen cases. Update `SELFSERVE_S3_REPORT.md` (what changed, what you could not
do, what is still weak, in that order; no claims about database tests you cannot run). Then
STOP: do not commit, push, deploy or start other agents. Nothing a user can read may contain
the word "Odoo"; every new or changed user-visible string gets its Vietnamese and Indonesian
entry.
