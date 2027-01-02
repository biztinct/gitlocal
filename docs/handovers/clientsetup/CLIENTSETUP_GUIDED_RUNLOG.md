# CLIENTSETUP GUIDED — run log

Route: Fable + Codex (owner's choice, 22 December 2026). Stage 1; every answer waits as a draft.
Times are Sydney. Brief: CLIENTSETUP_GUIDED_S1_HANDOVER.md. Branch: parked/clientsetup-guided
(not on 19.1, not released).

| Task | Who | Model, effort | Start | Finish | Checked how | Sent back |
|---|---|---|---|---|---|---|
| Brief | Orchestrator | Claude Fable 5.2 | 22 Dec 20:05 | 20:17 | — | — |
| Task 1 packs and saving | Codex | gpt-6.3-astra, high | 22 Dec 20:18 | 20:40 | Opus 5.6 high checker; local suite | Round 1: payday example crash, 8 findings, 5 test gaps. Round 2: company route needs the engine's acknowledgement. Round 3 (23 Dec): shared leave kinds blocked a single-company save; test relied on demo data |
| Task 2 client screen | Codex | gpt-6.2-sol, medium | 23 Dec 07:08 | 07:22 | Opus 5.6 medium checker; local suite | 12 items (typed correction ignored, QWeb strings untranslatable, steering shown wrongly, locked view blank, suggestions/files dropped, SCSS unit error …) |
| Task 3 administrator screen, translations | Codex | gpt-6.2-sol, medium | 23 Dec 07:24 | 07:37 | Opus 5.6 medium checker; local suite | 9 items (silent failed batch save, missing engine warnings such as independence_off, example could write …) |
| Browser walk 1–2 | Claude | Sonnet 5.5, medium | 23 Dec 08:27 | 09:16 | Chrome, local copy cs_g1, 1440 px and 500 px | 15 + 3 + 5 screen items to Codex (sol, medium) |
| Orchestrator fixes | Orchestrator | — | 23 Dec | | review.py `self.sudo().env`; two test assertions read the screen title at run time | — |

Results on the final code (fresh local copy cs_g2, 23 Dec 09:56): pb_client_setup 152 tests,
0 failed; biz_approval_workflow 147 tests, 0 failed (run 09:50, same code apart from two test
lines). pb_leave_setup full suite last run on Task 1 code only: 191 of 193, the two failures
(TestPortalHttp.test_p4_the_page, TestStarters.test_r2_nothing_on_install) also fail on the base
commit on a populated copy.

Touches outside pb_client_setup: pb_leave_setup (example can run on unsaved steps; `_lp_facts`
takes long_days), biz_approval_workflow (publish validation and coverage scan extracted so a
proposed definition can be validated without a draft; behaviour for existing callers unchanged).

Open:
- Not run: pb_leave_setup full suite on the final code; server clone check (required: risky —
  touches the approval engine used by every client); true 390 px phone width (browser stopped at
  500 px); Vietnamese and Indonesian screens were not opened in a browser.
- Seen saved on screen: shifts only. Payday, lateness and leave were held back on the demo company
  (no draft pay scheme; several rule sets; no company route) — covered by tests only.
- The guided screens show only before go-live (existing rule).
- Owner decisions: see the orchestrator's report of 23 December.

## Stage 1b — owner decisions of 23 December 2026 (brief: CLIENTSETUP_GUIDED_S1B_HANDOVER.md)

Owner agreed: (1) the administrator may switch on "Use approval paths" from the draft with a tick;
(2) payday keeps its save rule and is asked only after pay set-up has started; (3) server clone
check now, release only on the owner's word.

| Task | Who | Model, effort | When (Sydney, 23 Dec) | Checked how | Sent back |
|---|---|---|---|---|---|
| B1 + B2 build | Codex (resumed Task 1 session) | gpt-6.3-astra, high | 12:17–12:28 | Opus 5.6 high checker; local suite | Round 1: shared kind changes a neighbour not on paths (must-fix), payday turned "Later" after scheme activation, check examples, workbook, created path left by undo, 2 test errors. Round 2: undo left a shared kind's approval setting changed, neighbour on paths without a main row, sign-off with only deferred checks, removed payday question |
| Browser walk 3 | Claude | Sonnet, medium | 13:28–13:35 | Chrome, local copy cs_g1 | No undo when the company had no leave route; untitled card; stale "What the client said" → Codex |
| Undo check | Claude | Opus 5.6, medium | 13:53 | code read | Undo while leave sent since the save is waiting → orchestrator fix (refuse undo, one string, one test) |
| Browser walk 4 | Claude | Sonnet, medium | 13:50–13:56 | Chrome, local copy cs_g1 | none: tick, save, read back, undo, save, undo, save all pass |
| Orchestrator fixes | Orchestrator | — | | two tests activate the scheme under the SCHEME_APPLY context; undo refusal above | — |

Results on the final code, rebased on origin/19.1 1c0ab17cc (commit 84ba23e89 + this log):
- Local, fresh copy: pb_client_setup + biz_approval_workflow 269 tests, 0 failed, 0 errors.
- pb_leave_setup full suite (stage 1 code; the module is unchanged in 1b): 157 tests, the same two
  failures as on the base commit (TestPortalHttp.test_p4_the_page, TestStarters.test_r2_nothing_on_install).
- Server clone (claude_clone from p0clone, 23 Dec 02:49–02:55 UTC): upgrade of pb_client_setup,
  pb_leave_setup, biz_approval_workflow clean in 2 min 5 s, 0 ERROR/CRITICAL lines in all four logs,
  versions 19.0.11.1.0 / 19.0.1.9.1 / 19.0.1.15.2, backend and frontend bundles build, four packs
  load, the extracted engine helpers accept all 65 published routes. Clone removed by hand (the
  cleanup tool refused because of an older registry record; registry left untouched).

Not done: signed-in browser walk on the server clone (no test login there); true 390 px width;
Vietnamese and Indonesian screens opened in a browser. Payday and lateness saves seen in tests only.
Notes kept from the checks (not fixed): the HR lead role filled by the switch-on stays after undo;
client's own words are hidden when any already-set part of the answer changes; Leave set-up's own
preview wording ("Nobody notices a difference") is shown unchanged in the tick.

## Stage 2 — the LEAVE questions (owner go-ahead 24 December 2026; brief CLIENTSETUP_GUIDED_S2_HANDOVER.md)

Owner's order for the remaining groups (proposed 24 Dec, stage 2 approved): Leave → Who approves
what → Time and attendance → Pay → Company and people → Claims → the rest.

| Task | Who | Model, effort | When (Sydney, 24 Dec) | Checked how | Sent back |
|---|---|---|---|---|---|
| Facts study (18 questions vs real settings) | Claude | Opus 5.6, high | 00:15–00:22 | — | — |
| Task 1 packs, saving, retirement, migration | Codex (session 01a2a319…) | gpt-6.3-astra, high | 00:42–02:44 | Opus 5.6 high checker; local suite | Round 1, 8 items: build-up could start without the tick (LV-02 switch-on, LV-04, LV-07, LV-08); pay undo could leave a live kind undecided; undo moved the first month; stale default month; analyst read-only; own-words merge; two examples; test gaps |
| Task 2 client table, review, wording, vi/id | Codex (session 01a2a3e6…) | gpt-6.2-sol, medium | 04:15–05:50 | Opus 5.6 medium checker (all 8 earlier fixes confirmed; no must-fix) | Round 1, 11 items (shared-kind cell accepted on a crafted post, link to a Later question, missing pack notes in the review, sticky header under the page bar, vacuous test …) |
| Browser walk 1 | Claude | Sonnet, medium | 06:45–07:05 | Chrome, local copy cs_s2w (127.0.0.1:8581), 1920 px and a 386 px frame | Round 2, 12 display/wording items + 1 test |
| Browser walk 2 | Claude | Sonnet, medium | 07:57–08:10 | Chrome, same copy | all 13 fixed; 4 polish items → Codex |
| Polish check | Claude | Sonnet, low | ~08:30 | Chrome | 3 of 4 fixed; disabled-link colour fixed by the orchestrator (selector specificity) and confirmed in Chrome |
| Orchestrator fixes | Orchestrator | — | | one stale test assertion ('August 2099'); setup.scss disabled-link selector | — |

Results on the final code, rebased on origin/19.1 of 24 Dec:
- Local, fresh copy: pb_client_setup + biz_approval_workflow 302 tests, 0 failed, 0 errors.
- pb_leave_setup full suite: 157 tests, the same two failures as the base commit.
- Server clone (claude_clone from p0clone, 24 Dec): upgrade of the three modules clean in 2 min 5 s,
  0 ERROR/CRITICAL lines, versions 19.0.12.0.0 / 19.0.1.9.2 / 19.0.1.15.2, bundles build, all 15
  packs load and read their choices, 65 published routes validate. Clone removed by hand.

In: LV-01, 02, 03, 04, 05 (+06 waiting months, + run-out months), 07, 08, 10, 11, 13, 15.
Retired into another question: LV-06 → LV-05, LV-14 → AP-27, LV-18 → WF-05. Unchanged old-style:
LV-09, LV-12, LV-16 (no setting on a kind of leave to save into), LV-17 (a file).

Not done: signed-in browser walk on the server clone; Vietnamese and Indonesian screens opened in a
browser; "Later" items seen on screen (the demo company has kinds and approval paths); the
country-list save was seen, its undo does not exist by design. Open for the owner: carry-forward
limit, which days count, policy dates need new settings in Leave set-up / a leave-policy pack.

## Stage 3 — Who approves what (24–25 Dec 2026)

Route Fable + Codex. Owner go-ahead 24 Dec 1:44 pm ("yes start"); decisions D1–D8 in the S3 handover.

| Task | Who (model, effort) | When (Sydney) | Checked by | Sent back |
|---|---|---|---|---|
| Facts study of AP-01…AP-65 | Claude Opus, high | 24 Dec 1:46–1:55 pm | orchestrator read | – |
| Task 1: `approval_route` pack, connected filter, retirement, AP-35/AP-66 | Codex gpt-6.3-astra, high (session 01a2a649…) | 3:23–3:45 pm | Opus high ×2; local DB tests | 1: `_` shadowing (15 errors), 3 must-fix (limit units by request language, `%g`, undo with a missing holder) + 10; 2: money rule resolved holders in clean, answers of unconnected types vanished + 5 |
| Task 2: `approval_holders`, `approval_cover`, AP-20 → HI-01 | same session | 5:33–5:52 pm | Opus high; local DB tests | holders answer invalidated by other answers; money limit currency (pay run etc.) + 7 |
| Task 3: one-table client page, administrator review, translations | same session | 8:40–9:03 pm | Opus high ×2; Chrome walks ×3 (Sonnet medium) | check: own words not withdrawable, one stale line blocks the page, currency for loads/runonly/fnf, holders page unchanged submit; walk 1: 16 defects; check 2 + walk 2: person matcher, 7 small; final cover-date order |

Results: local `/pb_client_setup,/biz_approval_workflow` 408 tests, 0 failed (before the final rebase);
after rebasing onto origin/19.1 `46f7d6652` (two conflicts with main's per-route safeguards:
`engine._validate_definition_for_publish`, `leave_path_adapter._lp_facts` — both joined by hand),
wide run `/pb_client_setup,/biz_approval_workflow,/pb_approval_config,/pb_leave_setup` on the rebase
onto `4407facd2`: 778 tests, 10 failed = the 8 pb_approval_config and 2 pb_leave_setup failures the base
also has (verified on base for pb_approval_config: 8 of 199). The later rebase onto `46f7d6652` brought
only translation commits; no local rerun after it. Chrome walk 3: all retest items fixed, save / read
back / undo for a route, a holder and a cover, no console errors; admin review checked at 500 px, not
390 px. Server clone 25 Dec 4:45 am at `4753fb06a`: upgrade 2 min 8 s, 0 ERROR/CRITICAL in five logs,
versions pb_client_setup 19.0.13.2.3, pb_approval_config 19.0.1.18.5, pb_leave_setup 19.0.1.9.2,
biz_approval_workflow 19.0.1.15.2, pb_training 19.0.1.15.4, bundles build, 79 packs load and read
choices, 65 routes validate, 0 active crons, 0 mail servers; clone removed by hand.
Not seen: Vietnamese/Indonesian screens in a browser; a signed-in walk on the server clone.
Open: bulk save skips ticked rows by design; AR-05/AR-06 and WF-25 unchanged; pre-existing
pb_approval_config test failures (8) are not ours.

## Stage 4 — Time and attendance (25–26 Dec 2026)

Route Fable + Codex. Owner instruction 25 Dec: finish every remaining stage, then ask before release.
Decisions O1–O10 in the S4 handover (study recommendations, to be listed for the owner at the end).
The owner's laptop slept twice (25 Dec ~10 am – 26 Dec 7 am; 26 Dec 9:30 am – 3:05 pm); nothing ran then.

| Task | Who (model, effort) | Checked by | Sent back |
|---|---|---|---|
| Facts study | Claude Opus, high | orchestrator read | – |
| Task 1: rule-set packs (P1), small values (P3) | Codex gpt-6.3-astra, high (session 01a2a842…) | Opus high; local DB tests | Late confirmation access, rate undo vs shared rates, RuleShifts `stored` |
| Task 2: one overtime page (P2) | same session | Opus high ×2 | finishing-time drift, silent "next day", 12-month date limit |
| Task 3: named rows (P4), people (P5) | same session | Opus high ×2 (check + recheck) | names to the outside reader, holiday over booked leave, restricted-admin crash, saved answer back to draft, sub-departments, re-pick, range limit; recheck N1–N5 |
| Task 4: screens, translations | same session | Opus high (code) ; Chrome walks ×3 (Opus high) ; Opus high on the last diff | duplicate key, own words vanish, 12 should-fix; walk 1: 17 should-fix + 23 polish; walk 2: 4 partly + N1–N3 + 12 polish; last diff: 4 should-fix |

Ten send-backs in all (s4_feedback1–10). Results at `a2b1e7263` (merged with origin/19.1 `b7a13f2a6`,
three conflicts: pb_attendance_policy version → 19.0.1.8.1 then .2, two .po files joined keeping both sides):
local `/pb_client_setup:TestGuidedClient` 56/56 alone (the HTTP tests time out at 12 s when a browser walk
shares the machine — environment); `/pb_client_setup,/pb_workforce_setup,/pb_workforce_workspace,/pb_settings,
/biz_approval_workflow` 763 tests, 5 failed = five pb_settings static tests that fail identically on
origin/19.1 `b7a13f2a6` (t10 words/icons, p8b `:has(`, p8c app.js stamp, t4 `work_overtime` words, t4b
question mark) — not ours. Chrome walk 3: READY TO PARK; all 18 groups render/submit/confirm; rule set,
overtime page, day off over approved leave and who-works-which-week saved, checked in the database, undone
and checked; no console errors read; contrast ≥ 5.78; review at 1280/390 px checked on a copy of the page
content. Server clone 26 Dec 6:45 pm: 12-module upgrade 2 min 11 s, 0 ERROR/CRITICAL in five logs,
pb_client_setup 19.0.14.3.7, pb_attendance_policy 19.0.1.8.2, pb_hr_workforce 19.0.4.27.5, pb_settings
19.0.1.22.9, pb_workforce_setup 19.0.1.9.9, pb_workforce_workspace 19.0.1.2.4, pb_clock 19.0.1.7.4,
pb_payroll_ai_insights 19.0.3.18.1; bundles build; 99 pack rows load and read choices; 65 routes validate;
0 active crons, 0 mail servers; clone removed by hand.
Wider than planned: "Overtime ceilings" became "Overtime limits" in user-visible strings of pb_settings,
pb_hr_workforce, pb_attendance_policy, pb_workforce_workspace and the PayAI help text (strings only;
stored row names of existing companies untouched).
Not seen: saving night work (no undo), several answers saved at once, the translated review screen, a
signed-in walk on the server clone. Carried into stage 5: walk 3 polish D1–D5 (nameless "Changing" row with
several rule sets, no maximum on overtime limits, back-button sentence, remaining "ceiling" words, title of
the shifts question in vi/id).

## Stage 5 — Pay (26–28 Dec 2026)

Route Fable + Codex (gpt-6.3-astra, high; session 01a2b11e-727a-7271-aaa0-0a9fa658875d). Tasks 1–3 plus
fifteen send-backs; six independent Opus checks; three Chrome walks. Branch `clientsetup-guided-s5`,
parked as `parked/clientsetup-guided-s5`, merged with origin/19.1 d8a3e3fd2-era (ATTREVIEW V6, PAYAIDESK P9).

Built: pay clean-up, pay-change alert, other-name bank accounts, closing day, payday, tax year start month,
normal working days, pay month dates table (12 suggested months per scheme), scheme choice, statutory link.
Review warns before Confirm when a month has a payslip; Undo is partial and names what it kept.

Owner decisions taken during the stage (27 Dec 2026):
- CS160: the Payroll calendar builder moves a payday on a weekend / public holiday / full company day off
  to the working day before (new months only; closing date keeps its plain day; existing months never change).
- CS162: per-company setting `res.company.pb_payday_conflict` ("If the moved payday falls before the closing
  date": close_before default / same_day / pay_after / keep), on Payroll > Calendar > Plan the year.
Shared payday calculation lives in `pb_hr_payroll_formula/pay_calendar.py` (dependency of both callers).

Wider than planned: guard on deleting pay months with payslips or closed (All months list, remove_month;
demo remover has its own narrow private path); months-ahead countdown across years; Payobook button styles
on the Payroll calendar; Hiring shared calendar follows the following-month payday roll; client page script
stamp now follows the module version; wording polish in pb_insights, pb_hr_flow, pb_workforce_insights.

Checks at the final commits: `/pb_client_setup:TestGuidedClient` 61/61 alone; wide run 2,007 tests, branch
run 672 tests, post-merge run 944 tests — every failure also fails on origin/19.1 the same day (pb_blueprint
19, pb_hiring 20, pb_settings 5, pb_payruns TestRunScreen 5, pb_workforce_setup TestP5c, and after V6
pb_attendance_policy / pb_time_pay 14); TestRosterPacks 21/21 after the V6 merge (holiday over approved
leave still sends nothing to staff; the extra chatter entry is V6's own approval tracking note).
Walk 2: payday, closing day, tax year, other-name accounts, normal days, month dates confirmed, verified in
the settings and the database, undone, verified back; all four payday-conflict choices verified on built
months (February 2027). Walk 3: 15 of 22 reported items FIXED on screen, 1 fixed afterwards (send-back 14),
5 need a lower-rights login (S1, P2, P3, P9, P11; confirmed by code check only).
Server clone 28 Dec 10:45 am: 21-module upgrade 2 min 22 s, 0 ERROR/CRITICAL in five logs, bundles build,
65 routes validate, 0 crons, 0 mail servers, pb_payday_conflict filled with close_before; removed by hand.
Versions: pb_client_setup 19.0.15.2.8, pb_comp_ben 19.0.1.8.16, pb_blueprint 19.0.1.11.16, pb_hiring
19.0.2.50.3, pb_hr_payroll_formula 19.0.1.176.6, pb_demo_seed 19.0.1.4.4, pb_insights 19.0.5.4.6,
pb_workforce_insights 19.0.1.1.4, pb_hr_flow 19.0.1.3.2, pb_hr_workforce 19.0.4.27.7, pb_attendance_policy
19.0.1.9.1 (version clash with main resolved), pb_payruns tests only.

Not seen: two people changing one month at once; undo with a closed month; Remove demo people in a browser;
vi/id on the administrator screens; the five lower-rights items on screen; send-back 14's phone-width
calendar row in a browser; a signed-in walk on the server clone. Local note: upgrading pb_timeoff alone on
the local template fails in rize_policy_views.xml (KeyError 542) on main too; fine on the server.
Open: W2-P2 (settings links open in new tab vs same tab), P6 (US-style date on Settings > Pay run review).

## Stage 6 — Company and people (28 Dec 2026)

Route Fable + Codex. Builder: Codex gpt-6.3-astra, high effort, session 01a2ba45-7017-7ee2-bd25-b881ee8d880c
(brief + send-backs 0–9). Checkers: four new Opus 5.6 agents (report only), three Chrome walks on a local
copy. Only pb_client_setup changed (19.0.16.10.0): company_packs.py, people_packs.py, migration 19.0.16.0.0,
match audit CLIENTSETUP_GUIDED_S6_MATCH_AUDIT.md.

Decisions taken while building:
- CO-05 (site name and colour) is a note with an "Open in settings" link, no Confirm (a direct save would
  need Branding work).
- A country change is refused whenever it could start a localisation install ("Ask your Payobook team to
  set the country").
- CO-09 (who has access): refused across companies the administrator does not manage; ticks name the
  companies; Undo needs a tick; the change log names the administrator; the client page never reveals a match.
- Blank = keep; an explicit "Remove" clears a value.
- A job created by an answer arrives with 0 to hire, hiring paused, not published (the product's own
  Close role).
- Send-back is allowed on blocked rows, with an optional plain-text reason (500 characters).
- Shared rule for every stage: "Saved in settings" on the client page only for a positive, evaluated
  equality against the current setting, re-checked on each open.

What the checks found and what was done: country install path, cross-company access, lost workbooks
(send-back 1); blocked rows could not be sent back, detached HOOT click (2); private-match rule over-applied
to roster (3); stale "Saved in settings", job arriving open for hiring (4); false "Sent for review" for
week_people / late_groups, level un-archive needing the HR role (5); four failing new tests (6); an
administrator without the recruiter role could not save a new job (7); None-vs-False false "Saved", job undo
with applicants, `/odoo/` link prefix (8); phone wrap and review scroll (9).

Checks at f4ebe86f7 (merged with main 749e3397a): `/pb_client_setup:TestGuidedClient` 86/86 alone; rest of
`/pb_client_setup` 388/388; 0 failed, 0 ERROR/CRITICAL lines in either log. Walk 3: READY TO PARK.
Server clone 28 Dec about 5:45 pm: upgrade 2 min 17 s, 0 ERROR/CRITICAL in five logs, bundles build,
48 packs, 65 routes validate, 0 crons, 0 mail servers; removed by hand, live site 200.

Not seen: a save without the HR role on screen; a forced rollback; an allowed country change; people with
several companies; the review screen in vi/id; send-backs 8 and 9 in a browser.
Not built by design: notice and probation per country, usual working week, pausing hiring (no single
setting to save into).

## Stage 7 — Claims and travel, plus released-answer hardening (28–30 Dec 2026)

Brief: CLIENTSETUP_GUIDED_S7_HANDOVER.md. Builder: Codex (one session, 26 send-backs). Parked HEAD d39ead0b0
(merged with main 188c3d24e). pb_client_setup 19.0.17.18.0.

Built: yearly claim limits (per kind, per year), personal limits shown to the client as a count only, how
claims are paid, what happens over the limit, trip cost kinds (add-only for every client) — each read from
the real setting, kept as a draft, saved by the administrator with Before/After, ticks, read-back and Undo.
Typed amounts are checked against the company currency (no cents where the currency has none).

Hardening that applies to every stage:
- Plain questions: a value that came from a file suggestion or workbook shows to the administrator as
  "From the client's file — the client has not checked this"; accepted one by one, never by the bulk
  "Update settings"; the mark survives revisions that do not change the value and clears only when a client
  contact saves. Guided questions keep the hard "client must confirm" gate.
- A decision already saved or waiting for approval is reused whenever the payload that would be saved now has
  the same fingerprint; later files never undo it.
- Corrections (`accepted_correction` + `correction_base`) apply only while the answer still equals the base;
  one helper (`_guided_value` / `_plain_correction`) gives the effective value to the pay calendar, overtime,
  approval holders, claims and examples.
- Refusals are recorded on the current revision, clear the refused correction on later rows, run in a
  savepoint with a non-waiting lock; a deferred clean-up finishes at the next administrator review.
- Read-only reviews write nothing. A payroll-only administrator no longer needs access to pb.cs.line.
- `pb_settings` "How claims are paid" fact reads the record in force.

Decisions taken while building:
- Trip-cost question is add-only (never removes or renames a client's existing kinds). Reversible.
- A file answer on a plain question is accepted by the administrator individually (a stricter rule would
  need a client confirm step on the plain page).
- Stopped fix rounds at review round 18 (two NOTE-level points only). Known small limits left:
  1. The client's approval page judges a corrected route by the client's original value; if the originally
     named person is later deactivated the client is asked to check the answer. Nothing wrong is saved.
  2. Deferred refusal clean-up (only after a lock conflict at the instant of refusal) treats talk/skip/restore
     as new input, so "Rejected" may not show; the refused correction is still cleared.
  3. Deferred refusal clean-up is skipped on a live plan.
- After the upgrade, signed past-approval checks need one re-sign.
- EX-01 (kinds of expense) and EX-06 (daily travel allowance) not built: no single setting to save into.

Checks at 1173709d1 (merged with main, 78 + 11 commits; then 12 more from main merged cleanly, PayAI chat
files only, at d39ead0b0): `/pb_client_setup:TestGuidedClient` 97/97; the wider run
(/pb_client_setup,/pb_business_trip,/pb_expense_allowance,/pb_leave_setup,/pb_settings,/pb_expense_payroll)
944 tests, 9 failed, all nine also failing on main: pb_settings static ×5, pb_business_trip test_07,
pb_leave_setup test_p4_the_page, test_r2_nothing_on_install and test_22 ("Carried in ·" missing from main's
.pot). `-u all` of the local base: 0 ERROR/CRITICAL.
Eighteen independent review rounds (reviewer + verifier per lens). Chrome walk 2 at 5b2f03136: READY (save,
database check and Undo for all four claim questions; typed-amount messages; en/vi/id without internal codes;
client page at 390 px; no console errors); three display points fixed in send-back 26, not re-walked.
Server clone 30 Dec 12:30 pm at d39ead0b0: 24-module upgrade 2 min 14 s, 0 ERROR/CRITICAL in five logs,
bundles build, 52 packs registered, 118 question packs load, 65 published routes validate, 0 crons, 0 mail
servers; removed by hand, live site 200.

Not seen: the review screen at 390 px; a claim made against a saved limit; a currency with decimals; the
three send-back-26 display fixes in a browser; save time on the server (10–25 s on the local copy).
Release must come from the FINAL branch: the parked stage 1–6 branches lack the released-answer fixes.

## Stage 8 — The rest: hiring, learning, talent, connected systems, platform (30 Dec 2026)

Brief: CLIENTSETUP_GUIDED_S8_HANDOVER.md. Builder: Codex (one session, three tasks, 11 send-backs). Parked
HEAD: see `parked/clientsetup-guided-s8` (merged with main at 30 Dec 7:12 pm). pb_client_setup 19.0.18.2.8.
Only pb_client_setup changed in this stage.

Built:
- Safety and clean-up: the WS-19 access adapter save path is removed (no pack grants or widens access);
  `credentials.py` refuses answers that look like a key or password on every written answer, per source for
  files; 26 internal questions hidden, 8 duplicates merged (old bookmarks follow the merged question);
  customised question wording survives the migration.
- 19 packs (`models/setup_packs.py`, `models/hiring_packs.py`), each read from the real setting, kept as a
  draft, saved by the administrator with the administrator's OWN rights (read-only row with a plain reason
  when the role is missing), ticks, read-back, Undo by snapshot.
- Whole-site settings carry a tick that names the other companies. Nothing in this stage sends email or
  invitations, publishes, deletes personal data, opens a goal year, or touches sign-in, passwords, the email
  server, the web address, the AI provider or support access; those questions stay as notes with a link.
- Client page: Submit captures the answer at the click, waits for the draft in flight and sends once.

Decisions taken while building:
- Key/password check is deliberately narrow (key shapes, `scheme://user:pass@host`, a password word + a
  separator + one token of 6+ characters with a lower-case letter and a digit or symbol). "Password hunter2"
  is an accepted miss; a jumpy check blocked ordinary answers.
- Suppliers (WS-21) and the staff wall (TA-10) are notes only: saving them needs new services in
  pb_vendor_access / pb_me_portal_comm.
- Blank in HI-01 means "keep what is there". HI-01 names the talent lead's stand-in, as the setting does.
- Hidden question WS-17 on a live site: counted nowhere, stored answer shown read-only under
  "Not available here".
- Stopped at send-back 11 with three small points left: a last-second change is lost when Submit is refused
  on the PayAI question; the pay-dates banner names the old scheme until Submit; an empty spare row blocks
  Submit with a row message.
- Open owner questions from the brief: who holds the talent lead role; keeping times for applicant data
  (HI-17); the "Times" card; whether two settings open to the client's own administrator.

Checks at b987b65c2: `/pb_client_setup:TestGuidedClient` 107/107; the wider run 996 tests, 12 failed: the
nine old failures that also fail on main, plus three TestPayPacks tests whose helper did not name the pay
scheme of the table it sends (the page always does; server check from send-back 9). Helper fixed in
99dc5c344 (test-only); TestPayPacks then 35/35. Main merged after that (18 commits, none in this work's
files), not re-run locally.
Independent reviews: task 1, task 2 (security and correctness), send-backs 1–9. Send-backs 10 and 11 had no
separate code review; walk 4 covered send-back 10 on screen.
Chrome walks on the local copy: walk 3 (d1a88ff5b) READY, walk 4 (9d930793d) READY — payday, shifts, pay
dates, quick submit, double click, refusals, suppliers; mail count unchanged.
Server clone 30 Dec 7:15 pm at the merged head: 24-module upgrade 2 min 11 s, 0 ERROR/CRITICAL in five
logs, bundles build, 71 packs registered, 137 question packs load, 65 published routes validate, 0 crons,
0 mail servers, clone 200; removed by hand, live site 200.

Not seen: the client's own sign-in (walks used the administrator); a full Vietnamese or Indonesian read;
the review screen in vi/id; a real 390 px window; policy questions (module not on the local copy); the
send-back 11 fixes in a browser; save time on the server.
Release must come from THIS branch: it holds stages 1–8 and every later fix.

## Self-service revamp — started 1 January 2027

Route: Fable + Codex (owner's choice, 1 Jan 2027). Owner said "Start now, use your suggestions" at about 16:35:
stage 1 is being built; nothing of the revamp is released without asking the owner.

Owner decisions of 1 Jan 2027: build option 3 "Start pack and replay" (short form + four uploads fill
the questions; pay scheme from country rules + the workbook's formulas + the real numbers, proven by
re-running past pay months); "who turns answers into settings" is a per-client setting (default: our
team checks everything); "what PayAI may read in pay files" is a setting (default: formulas and
headings only; other choice: whole workbook with names, IDs, emails, bank accounts hidden); plans are
renamed Essential / Professional / Enterprise and each gets a question set, plus custom sets; the
people file creates departments, jobs and people directly after one confirm on a site that is not
live. Mock-up (not in the repository): private page "Client set-up: self-service options".

Facts at 0b92eb729: 278 client-visible questions (75 more hidden or merged); 127 save a setting.
First sorting: 43 filled from files, 149 with a usual choice, 17 own answer, 69 later.

| Task | Who | Model, effort | When (Sydney, 1 Jan) | Checked how | Sent back |
|---|---|---|---|---|---|
| Two read-only studies (pay workbook import; templates, importers, plans, PayAI) | Claude Explore | Sonnet, medium | 12:00–12:05 | orchestrator read | — |
| Mock-up with three options | Orchestrator | Claude Fable 5.2 | 14:06–14:17 | headless Chrome click-through of every view, two pictures | — |
| Question list keeps its place (43cc63859) | Orchestrator | Claude Fable 5.2 | 15:24–16:30 | new browser test passes with the change, fails without; /pb_client_setup apart from TestGuidedClient 567 tests 0 failed; TestGuidedClient 108 tests, 3 timeout errors under parallel load (both tests pass alone); server clone upgrade 27 s, 0 errors; released to six sites, RESULT OK, 142 s stopped | — |
| Three read-only studies for stage 1 (questions and Answers page; file pre-fill and packs; creating people and structure) | Claude Explore | Sonnet, medium | 16:35–16:50 | orchestrator read; facts written to SELFSERVE_S1_FACTS.md | — |
| Build pack: SELFSERVE_PROGRAM.md, SELFSERVE_S1_FACTS.md, SELFSERVE_S1_HANDOVER.md, selfserve_question_bands.json, mock-up copy (16085f2c8) | Orchestrator | Claude Fable 5.2 | 16:40–16:58 | customer-name and private-path search before the push | — |
| S1 Task 1: bands and the new question order (worktree selfserve-s1, Codex session 01a2cfd4-dd23-7293-bd95-2110a5329bbe) | Codex | gpt-6.3-astra, high | 17:00–17:08 | upgrade on a local copy 0 errors, bands 45/179/21/108; TestGuidedClient page tests 97 of 97; rest of the suite 0 failures so far; one browser test hung under load and passed alone | Round 1 at 17:38 (no must-fix): live-site review work on Can wait questions, one Can wait number, helper use, wording, storage guard, heading level, three tests. Returned 17:46 |
| Check of S1 Task 1 | Claude, new agent | Opus, medium | 17:10–17:13 | read the diff against the brief, static checks | — |
| S1 Task 2: Start pack (page, uploads, templates, confirm and create, Undo) | Codex, same session | gpt-6.3-astra, high | 17:12–17:38 | real run of test_start_pack: 2 failed, 14 errors of 17 (12 on a field the local base lacks); orchestrator read the create path | Round 1 at 17:56: 5 must-fix (replace a file, staff numbers with a hyphen, template with a deleted column, Remove above staffed sub-departments, Undo after the nightly job), 11 should-fix, 2 from the test run. SELFSERVE_S1_SENDBACK_2.md |
| Check of S1 Task 2 | Claude, new agent | Opus, high | 17:39–17:46 | read the diff against the brief and the base source, offline scripts, reproduced the template fault | — |
| S1 Task 2, round 1 corrections | Codex, same session | gpt-6.3-astra, high | 17:56–18:09 | real run: 33 of 34 Start pack tests (the one failure was a test fixture) | Round 2 at 18:45 |
| Re-check of S1 Task 2 after round 1 | Claude, new agent | Opus, high | 18:15–18:21 | 16 of 18 fixed; 2 new must-fix (Undo could overwrite real changes; own file mistaken for our template), 3 should-fix, 6 decisions. SELFSERVE_S1_SENDBACK_3.md | — |
| Browser walk of Task 1 and Task 2 (client and administrator, invented company's files, 1920 / 1280 / 780 / 390 px) | Claude, new agent | Sonnet, medium | 18:16–18:25 | Undo refused after a confirm (holiday timesheet lines), Remove boxes pre-ticked, wording; no error pages, no overflow, contrast lowest 5.78:1 | Added to SENDBACK_3 as W1–W9 |
| S1 Task 3: answers filled from the files | Codex, same session | gpt-6.3-astra, high | 18:15–18:30 | real run: 44 of 45 (one test fixture sign-in fault) | Round 1 at 18:46. SELFSERVE_S1_SENDBACK_4.md |
| Check of S1 Task 3 | Claude, new agent | Opus, high | 18:33–18:39 | no path overwrites a client's answer; 3 must-fix (over 600 people, analyst mode, Undo leaves answers), 9 should-fix | — |
| S1 Task 2, round 2 corrections | Codex, same session | gpt-6.3-astra, high | 18:31–18:45 | real run: 45 of 48 Start pack tests; the 3 errors had one cause (date message with an empty language), fixed 19:00 | — |
| S1 Task 3, round 1 corrections | Codex, same session | gpt-6.3-astra, high | 18:46–18:59 | in the final run | — |
| Third check: all corrections of Task 2 round 2 and Task 3 round 1 | Claude, new agent | Opus, high | 19:02–19:11 | every item verified fixed (two partly); no must-fix; 6 should-fix, 5 notes | SELFSERVE_S1_SENDBACK_5.md part A |
| Second browser walk on the corrected whole (client and administrator, our template and own files, 780 / 390 px in a frame) | Claude, new agent | Sonnet, medium | 19:04–19:14 | all eight faults of the first walk fixed; no error pages, no console errors, no overflow, contrast 6.29:1 lowest; 7 smaller faults and wording | SELFSERVE_S1_SENDBACK_5.md part B |
| S1 final batch (16 items) | Codex, same session | gpt-6.3-astra, high | 19:15–19:30 | fourth check below | Closing fixes at 19:39 |
| Fourth check: the final batch | Claude, new agent | Opus, high | 19:32–19:38 | all 16 verified; 2 must-fix introduced by the batch (Undo refused for good after a holiday edit; re-fill could cancel an Undo), 4 should-fix | SELFSERVE_S1_SENDBACK_6.md |
| S1 closing fixes (holiday lines no longer tracked; later steps in their own savepoint; title-row rule; one label) | Codex, same session | gpt-6.3-astra, high | 19:39–19:45 | orchestrator read the whole diff; fifth check below | — |
| Fifth check: the closing fixes | Claude, new agent | Opus, high | 19:47–19:52 | READY: 0 must-fix, 1 small should-fix, 5 notes (open items in SELFSERVE_PROGRAM.md) | — |
| Third browser walk on the final version (checks K1–K10, holiday rename then Undo) | Claude, new agent | Sonnet, medium | 19:53–20:03 | Undo after a holiday rename works and shows what was removed; recount; withdrawn answers; no error pages; 5 small screen faults | SELFSERVE_S1_SENDBACK_7.md |
| S1 last screen fixes (5) | Codex, same session | gpt-6.3-astra, high | 20:05–20:12 | orchestrator read the server and page diff | — |
| Complete test run on the final version | Orchestrator | Claude Fable 5.2 | 20:13–20:55 | 785 tests: 567 + 205 + 13. 567 of 567; 203 of 205 (one stale test assertion and a stray '-2' on the page script stamp, both fixed by the orchestrator in one line each); browser 11 of 13 (the two that fail on unchanged main) | — |

Found while testing: the local venv had no websocket-client, so every `browser_js` test of this module
was being skipped locally. It is installed now. With it, `test_browser_sixty_requests_filter_copy_money_
and_durable_preview_at_386` and `test_pay_client_browser_table_layout` fail on unchanged main on the
local copy (cause not studied). `check_answer_queue.cjs` needs jsdom, which is not installed locally.

### Self-service stage 2 (question sets, usual choices, who applies) — 1–2 January 2027

| Task | Who | Model, effort | When (Sydney) | Checked by | Sent back |
|---|---|---|---|---|---|
| S1 server clone check and release | Orchestrator | Claude Fable 5.2 | 1 Jan 22:30–23:09 | upgrade 0 errors, 104/104 on the server base, Sonnet walk on the clone; RESULT OK on six | — |
| S2 facts | Claude, Explore agent | Opus, medium | 1 Jan 22:40 | orchestrator read | — |
| S2 brief (4 tasks) | Orchestrator | Claude Fable 5.2 | 1 Jan 22:45 | — | — |
| S2 tasks 1+2 (stage-1 leftovers, question sets, plan rename) | Codex, one session for the stage | gpt-6.3-astra, high | 1 Jan 22:47–23:04 | Opus medium review: READY, 4 should-fix; local tests | SENDBACK_1 |
| S2 task 3 (usual choices) | Codex, same session | gpt-6.3-astra, high | 1 Jan 23:14–23:32 | Opus high review: NOT READY, 4 must-fix (document lines, leave readers, admin-only readers, page speed) | SENDBACK_2 |
| S2 task 4 (who applies), first build | Codex, same session | gpt-6.3-astra, high | 1 Jan 23:35–23:54 | orchestrator: 56 of 71 packs stayed with the team (the brief's rule was wrong) | SENDBACK_3 (redesign: act as the delegating administrator) |
| Security review 1 of "client applies" | Claude, new agent | Opus, high | 2 Jan 00:15 | NOT READY: manager swaps the main contact; names leak; people scope | SENDBACK_4 |
| Verification of send-backs 1–3 | Claude, new agent | Opus, medium | 2 Jan 00:30 | 5 of 200 tests failing, then READY with four leftovers | SENDBACK_5, SENDBACK_7 |
| Security review 2 | Claude, new agent | Opus, high | 2 Jan 00:50 | NOT READY: access manager takes over the contact's sign-in through the access desk | SENDBACK_6 |
| Security review 3 | Claude, new agent | Opus, high | 2 Jan 01:35 | NOT READY: sign-in links minted without a write to the contact; account prepared before switch-on | SENDBACK_8 (permission tied to the password) |
| Security review 4 | Claude, new agent | Opus, high | 2 Jan 02:00 | NOT READY: group removal through the access desk, e-mail change through a portal actor, the daily mailer | SENDBACK_9 (master switch OFF; confirmation link; password at every Apply) |
| Security review 5 (two verdicts) | Claude, new agent | Opus, high | 2 Jan 02:33–02:39 | OFF state SAFE TO RELEASE; ON design not sound yet (2 must-fix) | SENDBACK_11 (after the release) |
| Browser walk of the release state | Claude, new agent | Sonnet, medium | 2 Jan 02:36–02:45 | every step PASS; 8 small screen faults | SENDBACK_10 |
| S2 screen fixes | Codex, same session | gpt-6.3-astra, high | 2 Jan 02:47–03:04 | re-walk (Sonnet) and the complete test run below | — |
| Re-walk of the eight screen fixes | Claude, new agent | Sonnet, medium | 2 Jan 03:05–03:13 | all eight fixed; two notes (no way back on table questions; one question lists 13 near-identical lines) | — |
| Complete test run on the final version | Orchestrator | Claude Fable 5.2 | 2 Jan 03:05–03:33 | 1,330 tests in four groups. Ordinary tests 925: 920 pass; the 5 that fail are tests of the switched-off "client applies" path (SENDBACK_11). Browser and `pb_tenants` 405: the 3 `pb_tenants` and 2 browser failures that also fail on unchanged main, plus `test_browser_question_list_keeps_its_place` (the list re-centred when the opened row was only just out of sight) — fixed by the orchestrator in `keepListPlace` (smallest move when a place is kept), re-run green with the two layout browser tests. Answers page: median 77 queries, highest 203 | — |
| Stage 3 reader and number matching (plain Python, its own worktree) | Codex, second session | gpt-6.3-astra, high | 2 Jan 00:10–02:46, five runs | four independent stress tests (Opus high): 36 → 139 own tests; 40 real workbooks tried locally for layout facts only (26 read) | SELFSERVE_S3_SENDBACK_1…4 |
| Stage 4 facts | Claude, Explore agent | Opus, medium | 2 Jan 01:26–01:29 | orchestrator read; brief written ahead (SELFSERVE_S4_HANDOVER.md) | — |

The security reviews ran on snapshots of the uncommitted work (`git commit-tree` of a temporary
index), so each reviewer read exactly what had been tested. The fifth review's OFF verdict covers
the released code apart from the eight screen fixes and the list-position change, which touch no
sign-in code (`models/access.py`, `models/client_apply.py`, `controllers/confirmation.py` are
unchanged since that review except for one removed decorator it asked for).
