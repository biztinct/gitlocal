# OPENROLE P3 — report (step 5 "Interviews", the schedule pre-fill, the plan in templates)

Built by Opus, 2026-12-12 (Saturday, Sydney release window open). Spec:
`OPENROLE_P3_HANDOVER.md`; rules `OPENROLE_LEDGER.md` (R1–R16, OR1–OR14).
Worktree `gitlocal-worktrees/openrole`, branch `openrole`, rebased on
`origin/19.1` (`2291b0a3c`, LEAVESETUP P2 landed in between — no pb_hiring or
shell change in it).

`pb_hiring` 19.0.2.33.0 → **19.0.2.34.0**. No other module changed.

## 1. What was built

| File | What |
|---|---|
| `models/role_studio.py` | **Data:** on `pb.hiring.step` `pb_panel_employee_ids` (M2m `hr.employee`, relation `pb_hiring_step_panel_rel`, "Interviewers", `copy=False`), `pb_mode` (`INTERVIEW_MODES`, "Format", no default), `pb_minutes` ("Length (minutes)", 0 = usual); new model `pb.hiring.stage.preset.round` (`preset_id` cascade, `stage_key` ∈ `ROUND_KEYS`, `mode`, `minutes`, `scorecard_id` set null, stored related `company_id`; unique (preset, round) by `@api.constrains`); preset `round_ids`. **Facade:** `_minutes_usual`, `_round_stages`, `_role_rounds` (= the role's `_pb_board_stages()` with a `ROUND_KEYS` key, in `ROUND_KEYS` order), `_round_steps` (stage → lowest-sequence step), `_suggest`, `_preset_plan`, `_role_plan`, `_plan_differs`, `_apply_plan`, `_write_preset_plan`, `_interviews_block`, `_interviews_row`; public `interview_people`, `interview_save`, `template_plan_save`; `_shape_gate(role_id, step=)` (P2's gate, now also worded for interviews); `blank()` / `load()` / every stage reply (`_shaped`) carry `interviews`; `_checks` adds the `ok` row "Interviews: 3 rounds · 2 have interviewers" (step `interviews`, a hint line when a round has nobody, never `bad`); the template plan lands on create, on a tile pick of ANOTHER template (`stages_save` with a new `preset_id`, which is also the kind-changed Reset) and when an unchanged draft follows a new kind (§2 dev. 1); `template_from_role` copies the plan. `get_schedule_defaults` override (on `pb.hiring`): with a step of the candidate's own role, also `panel_employee_ids` + `panel_people`, `mode`, `duration_minutes` — each left out when the step has no value. `_pb_rounds` override: each row gets `panel` (interviewers' names) for the role page's Rounds card. `_ensure_round` (P1's fallback) unchanged in code — it already returns when the role has steps and makes the rest through `_pb_round_step` (which reuses a round's step); docstring updated |
| `models/board_p1.py` | `STARTER_PLANS` (Recruiter review 30 min phone; discussions 45 min video for Technical and Functional, 60 min in person for Field and operations; no scorecard); `_ensure_starters` writes `round_ids` for the starter's own round stages — only when it makes the starter |
| `models/pb_hiring.py` | `_panel_people(req, limit=600)` — optional limit, default unchanged (the board) |
| `security/ir.model.access.csv`, `security/pb_hiring_security.xml` | the new model: Recruiter read, Talent lead + system full (the preset's own pattern); `rule_stage_preset_round_company` (company of the template) |
| `static/src/js/role_studio_words.js` | step `interviews` (group "From the kind of role", after `stages`), the P3 words, `roundsWord`, `staffedWord`, `peopleWord`, `minutesWord`, `usualLength`, `usualCard`, `durationWord`, `planBig`, `removePerson`, `suggestLine`, `planDiffers`, `planConfirm(Title)`, `modeShort` |
| `static/src/js/role_studio_steps.js` | `StepInterviews` (one card per round: chips with "Remove <name>", `OrPeople` pointed at `interview_people`, one-press suggestions, format buttons that clear on a second press, 30/45/60/90/Other with the usual length shown, scorecard select with "Usual · <name>" first, "What to look for" under More); `interviewsSummary`, `roundMinutes`; side card 1 fact "Interviews" ("3 rounds · 4 people"); side card 2 on step 5 = THE INTERVIEW PLAN (one line per round, "About 2 h 15 min of interviews for each candidate" = the real sum, usual length where none is chosen); Check row jump "Go to step 5" when the Interviews row carries its hint |
| `static/src/js/role_studio.js` | `interviewSave` (optimistic, queued: one call after another and after any pending save; the LAST reply redraws with what the server kept), `interviewCall`, `reloadInterviews`, `savePlanToTemplate` (in-page confirm, safe default "Keep the template as it is"); stage replies refresh `interviews`; rail status for `interviews` (seen-pattern as `stages`); §6 `closeTo()` + `state.closing` |
| `static/src/xml/role_studio.xml`, `static/src/scss/role_studio.scss` | step 5 template, the plan card, "Closing…" lines (check step and done card), Open and the footer shortcut dimmed while closing; `pbor-` classes only |
| `static/src/js/hiring_board.js`, `static/src/xml/hiring_board.xml` | schedule sheet: `touched` per field, `touchSchedule`, `onScheduleStep` (step select, length box, format select wired) |
| `static/src/js/hiring_p5.js`, `static/src/xml/hiring_p5.xml` | `loadScheduleDefaults` remembers the sheet's starting values and asks again on every stage change (latest answer wins); `applyRoundDefaults` fills interviewers, length and format into untouched fields, back to the starting value when the stage has nothing set; the scorecard is re-read on every stage change (the P5 fault, FACTS §4.5); Rounds card line "Interviewers · <names>" |
| `i18n/vi_VN.po`, `i18n/id_ID.po` | vi: 58 appended, 12 extended; id: 67 appended, 3 extended (flags / `code:` / `#: model:` lines added to existing blocks, OR5). Includes the three format labels for Indonesian with the interview's own selection line (id_ID never had them). Appended as text, never `polib.save()` |
| `tests/test_role_studio_p3.py` (new), `tests/test_role_studio_static.py`, `tests/__init__.py` | tag `openrole_p3`: cases 1–18 and static P3-S1…S4; P2-S5 version pin → "at least" (OR11) |

## 2. Deviations from the handover (and why)

1. **A template's plan also lands when an unchanged draft follows a new kind** (P2's automatic re-apply on step 1), not only at create / tile pick / kind-changed Reset. Otherwise such a draft would follow one template with another template's plan, and the talent lead would see "This plan differs" on a role nobody touched.
2. **"Save it to the template" writes round by round.** Rounds the role shows replace the template's row (a round with nothing set removes it); rounds the role does not show keep the template's own row. A strict "replace every row" would wipe the plan of a stage this one role removed. `plan_differs` compares the role's own rounds only, so it is False right after a save.
3. **`interview_people` reuses `_panel_people` with a new optional `limit`** (default 600 unchanged for the board; the studio passes 5,000, like P1's `find_people`). The board's cap of 600 would hide people in a large company.
4. **`get_schedule_defaults` also returns `panel_people` rows** (id, name, role) for the pre-filled interviewers, so the sheet can name someone past the board's first 600 people. It reads only a step of the candidate's own role (a step id of another role adds nothing).
5. **Picking a stage with nothing set puts untouched fields back to the sheet's own starting values** (empty panel, 45 min, in person) — not "keep what the previous stage filled". Opening the sheet with no stage changes nothing (today's behaviour).
6. `suggest[].why` is a key (`manager` / `recruiter`), worded on screen; refusals of `interview_save` carry `stage_id` and the current `interviews` block (the screen redraws the truth). A round takes at most 20 interviewers (plain refusal) — not in the handover.
7. **Format is a row of three small buttons with icons** (users / video / smartphone — there is no "phone" icon), not shell tiles; a second press clears it.
8. **The Check row offers "Go to step 5" only when it carries its hint** (a round with nobody). P1/P2 `ok` rows have no jump; a hint without a way there read as a dead end.
9. The template line shows only for a **named** template (handover wording); Standard, department and country templates never show it.
10. P2's static S5 pinned `== '19.0.2.33.0'`; now "at least" (OR11). Every other P1/P2 test unchanged.
11. Commit trailer `Co-Authored-By: Claude Opus 5.5` (the build agent's own attribution), as in P1/P2.

## 3. Tests

### 3.1 Numbered cases (`tests/test_role_studio_p3.py`, `P3Case`, tag `openrole_p3`)

| # | Case | Result |
|---|---|---|
| 1 | rounds = visible `ROUND_KEYS` stages in order; Standard's hidden Discussion 3 not listed; `step_id` False; lengths, modes, `can_shape` | pass |
| 2 | recruiter saves people + mode + minutes + focus → ONE step (kind interview); a second save updates the same step, only the keys sent | pass |
| 3 | another recruiter → AccessError and `can_shape` False; talent lead ok; a stand-in (approved cover) for the role's recruiter ok | pass |
| 4 | refusals on `interviews`: other-company employee ("another company"), archived employee, minutes 5 and 500, unknown format, a stage that is not a round, a round not shown on this role, an open role (`moved`); nothing written | pass |
| 5 | recruiter sets a round's scorecard here; another company's card refused; board `round_scorecard` as recruiter still AccessError | pass |
| 6 | `scorecard_usual` = `_pb_scorecard_for(stage_key=…)` for every round with no pick | pass |
| 7 | removing Discussion 2 on step 4 drops it from the block, step kept; adding it back shows the same step and its people | pass |
| 8 | `get_schedule_defaults` with the step: people, mode, length; a step with nothing set adds none of the three; no step: none of them (same keys as before); a step of ANOTHER role adds nothing | pass |
| 9 | `schedule()` with a step and an explicit payload uses the payload (30 min, phone, other panel); the round untouched | pass |
| 10 | create from Technical (with a scorecard on its Discussion 1 row) → phone 30 phone, D1 45 video + card, D2 45 video, no people, no D3 step; Standard (no plan) makes no step | pass |
| 11 | tile pick to Field and operations → D1 60 in person, people + focus kept; a stage removed under the same template does not re-apply; `stages_reset` does not re-apply | pass |
| 12 | "I have the figures": with a step-5 step, Open makes no duplicate; with none, one step per round, no duplicates (P1 test 12 also passes) | pass |
| 13 | `template_from_role` copies phone / D1 / D2 format + length into `round_ids`, no people | pass |
| 14 | `plan_differs` False for the recruiter, True for the talent lead with the template's name; recruiter `template_plan_save` → AccessError; talent lead saves → row 90 min, `plan_differs` False; a role on Standard → refusal `template` | pass |
| 15 | starters made by this code carry the plan (Technical, Functional incl. D3, Field); a company whose starters had no plan gets none added | pass |
| 16 | recruiter reads plan rows, cannot create / write / unlink; talent lead creates; a plain employee cannot load or search people; the search leaves out archived and other-company people | pass |
| 17 | Check: one `ok` Interviews row, `can_open` True with nobody on any round, hint "Nobody yet for …" when some rounds have people; `open()` works for ask, figures, agreed (talent lead), none (replacement) | pass |
| 18 | `copy()` of a role: steps copied with their length, interviewers not | pass |

**18 of 18 passed.**

### 3.2 Static (`tests/test_role_studio_static.py`, `TestRoleStudioStaticP3`)

P3-S1 the new words in the words file; "Interviewers" (Rounds card), "Closing…", the three format labels, "Length (minutes)", the model's name in both catalogues with non-empty msgstr, no vendor word; the `#: model:` lines of the new fields and selections (and the interview's own); "Other" now carries the javascript flag (OR5) · P3-S2 step 5 wired after stages / before check, the plan card, no inline handler statements, no reserved `t-as`, the sheet hooks (`onScheduleStep`, `touchSchedule`, `applyRoundDefaults`), the Rounds card line, no `pbgs-` selector · P3-S3 format icons exist, no vendor word in the Rounds card file · P3-S4 version ≥ 19.0.2.34.0, the access rows (Recruiter 1000, Talent lead 1111, system 1111), the company rule, field shapes (relation, `copy=False`, same selection as the interview, default 0, cascade / set null) — **4 of 4 passed**. P1's S1–S8 read the role-studio files whole, so every P3 string in them is also checked there (8 of 8).

### 3.3 Runs

| Run | Result |
|---|---|
| `openrole_p3` alone, fresh copy of `or3_base` | **18 of 18** (first run, before the static tests were added) |
| `openrole_p1,openrole_p2,openrole_p3,recruit_p1,recruit_p3,recruit_p5,rfit_f2`, one run, fresh copy | **157 of 158** — the one failure is `TestRecruitInterviewsP5.test_07b_without_google_nothing_changes`, in the baseline list below (fails on the old code too) |
| per tag inside that run | `openrole_p1` 29 of 29 · `openrole_p2` 23 of 23 · `openrole_p3` **22 of 22** (18 + 4 static) · `recruit_p1` 19 of 19 · `recruit_p3` 35 of 35 · `recruit_p5` 11 of 12 (test_07b, pre-existing) · `rfit_f2` 18 of 18 |
| whole `/pb_hiring`, new code | 11 failed + 2 errors of 682 — the same 13 as the old code (§3.4) |
| server clone (`claude_clone`, June core, commit `5a5846cfa`) `openrole_p1,openrole_p2,openrole_p3,recruit_p1` | **93 of 93** |

### 3.4 Baseline (R12) — same DB copy, old code vs new code

Base: local copy `or3_base` (from `tf2_p7_walk`, `-u all` on the code of `f4a3fca10` = `origin/19.1` + the P3 handover). Old code = `git archive` of that commit; new = this phase (worktree snapshot). Each run on its own fresh copy of the same base.

| Run | Tests | Failed + errors |
|---|---|---|
| old code | 660 | 11 + 2 |
| new code | 682 (+22 new) | 11 + 2 — **identical list** (`diff` empty) |

The 13 pre-existing ones (same set as P2): TestA3SourceGates.t1 (two offer letters), TestClientReview.test_hiring_only_cannot_read_access_directory, TestRecruitInterviewsP5.test_07b, TestRecruitJoining.test_11, TestRecruitPrivacy 02 / 02b / 08, TestRecruitPrivacyFiles.test_02, TestRegistersP9 06 / 08, TestTheCover.test_t7, TestTheOffer t4 ×2.

## 4. Browser walk

Headless Google Chrome through `playwright-core` (OR7); local copy `or3_walk`
(from `or3_base`, `pb_hiring` on this phase's code), logins DEMO Rita Recruiter,
DEMO Tara Talentlead, DEMO Sam Second (recruiter), DEMO Vi / Id recruiters; a
fixture role "DEMO Board Sheet Role" opened with a candidate, its Discussion 1
round set to two DEMO panel people / video / 60 min and its Recruiter review
round carrying only a focus line. Then the server clone as admin. Screenshots
read, then deleted.

| Check | Result |
|---|---|
| New role (kind Tech) saved → rail "5 Interviews · Suggested — check it"; step 5 "Step 5 of 6 · From the kind of role", heading "Who interviews, and how?", lead "Set each round once. It fills in the booking for you."; three cards Recruiter review / Discussion 1 / Discussion 2 with their meanings | pass |
| Empty state "Nobody yet — choose when you book"; one-press "Add DEMO Rita Recruiter · hiring manager" adds a chip; typing "panel li" lists DEMO Panel Linh (Area lead), ArrowDown/Up + Enter adds it; "Saved" | pass |
| Format "On a video call" pressed, then pressed again → cleared; 60 min pressed; Other → 5 → refusal "Type a length from 15 to 240 minutes." under the field and in the band; 75 → kept; scorecard picked; What to look for typed; chip × ("Remove DEMO Panel Linh") removes it | pass |
| Plan card "About 2 h 30 min of interviews for each candidate" + one line per round ("Discussion 1 · 60 min · video · 2 people"), then 2 h 45 min after 75 (real sums, usual 45 where none chosen); side card fact "3 rounds · 2 people" | pass |
| Reload: every value kept (people, 75, scorecard, focus open under More) | pass |
| Check and open: "Interviews: 3 rounds · 1 has interviewers" ✓ with "Nobody yet for Recruiter review, Discussion 2. Choose them when you book." + Go to step 5; never blocks | pass |
| Talent lead on the same draft (Technical roles has no plan on this copy): "This plan differs from the template Technical roles" + Save it to the template → in-page question (safe default "Keep the template as it is") → "The template has this plan now.", line gone | pass |
| A second recruiter: all 8 format/length buttons disabled, scorecard select disabled, no picker, no chip ×, line "Its recruiter or the talent lead can change the interviews" | pass |
| A role whose stages hold no round (Recruiter review, Discussion 1, 2 removed on step 4): Alt+↓ to step 5 → "This role has no interview stage. Add one on Stages." + Go to Stages (lands on step 4); rail "No interview rounds"; plan card "No interview rounds yet" | pass |
| Board, schedule sheet (DEMO Sheet Candidate): opened with no stage → 45 / in person / nobody (unchanged); pick Discussion 1 → 60, On a video call, DEMO Panel Linh + DEMO Panel Quan; pick Recruiter review (nothing set) → back to 45 / in person / nobody, scorecard re-read to "Recruiter review"; length typed 30 by hand → stays 30 through stage changes; one panel member removed by hand → the panel stays as edited on the next stage change | pass |
| Role page › Details › Rounds and scorecards: "Interviewers · DEMO Panel Linh, DEMO Panel Quan" under Discussion 1, nothing under the others | pass |
| Cancel this set-up with every server call slowed by 2.5 s: "Closing…" shown after ~0.1 s, Open the role disabled, the studio replaced by Hiring after ~2.6 s; no slowing: back in ~0.2 s | pass |
| Widths 1440 / 1180 / 820 / 390: no sideways scroll on the page or the shell; format and length each on one line at 1440 | pass |
| OS dark: studio stays light (OR1), readable at 390 | pass (by design) |
| vi_VN: "Ai phỏng vấn, và phỏng vấn thế nào?", rail "3 vòng · 1 vòng đã có người phỏng vấn", "Hình thức", "Thời lượng", "Khoảng 2 giờ 45 phút phỏng vấn cho mỗi ứng viên"; id_ID: "Siapa yang mewawancarai, dan bagaimana caranya?", "Tatap muka / Lewat panggilan video / Lewat telepon", "Sekitar 2 jam 45 menit wawancara untuk setiap kandidat" | pass |
| Keyboard: Tab from a round's name box → suggestion → In person → On a video call → On the phone → 30 → 45 → 60 → 90 → Other; Alt+↓ / Ctrl+Enter move steps | pass |
| Console: no error from these screens; only the copies' missing-file 500s (website logo, favicon — OR13) | pass |
| Server clone (p0clone copy, June core): upgrade 0 ERROR; `pb_mode` / `pb_minutes` columns, `pb_hiring_step_panel_rel`, `pb_hiring_stage_preset_round` tables, the three access rows and one rule; 0 plan rows (existing starters keep none); `pb_hiring` 19.0.2.34.0; tags 93 of 93; step 5 walked as admin (suggestion, video, 60 → plan card "Recruiter review · 60 min · video · 1 person", About 2 h 30 min), Check row, Cancel this set-up | pass |

## 5. Guided Studio standard — section 10 checklist

| # | Item | P3 |
|---|---|---|
| 1 | 5–8 steps, groups, last step "Check and …" | 6 of the planned 9; Required / From the kind of role / Finish |
| 2 | Rail status lines are live data | ✓ "3 rounds · 2 have interviewers", "No interview rounds"; "Suggested — check it" until seen |
| 3 | Headings are questions, one lead line | ✓ |
| 4 | Choices with consequences are tiles, usual one tagged | format / length are small buttons with the usual length and scorecard named ("Usual · 45 min", "Usual · Tech") |
| 5 | Side card 1 so far + readiness; side card 2 follows the step, real sums | ✓ "Interviews" fact; THE INTERVIEW PLAN sums the rounds' real lengths |
| 6 | Drafts save themselves; Saved shown; any step reachable | ✓ every change saves at once, in order, with Saved |
| 7 | Last step lists issues with jumps, one primary | ✓ + the Interviews row (never a blocker) |
| 8 | Live record opens in the same screen, locked | not in P3 (P6) |
| 9 | Empty, loading, error, narrow states | ✓ no-round card, nobody-yet line, refusals per round, 390 px |
| 10 | Tokens, Lucide, no emoji, no gradients, one solid primary | ✓ the template button is ghost; dark: OR1 |
| 11 | No code word, no "Odoo", translatable | ✓ (S1, S4, P3-S1) |
| 12 | Walked with the console open | ✓ (§4) |

## 6. Release

`WHO=ClaudeOPENROLE tools/release.sh risky pb_hiring pb_hiring` at `91c184213`
(Saturday 12 December 2026, 9:07 pm Sydney — weekend, inside the window).
`/opt/deploy-notes.md` had no open START (LEAVESETUP had released and dropped its
clone; my own clone was dropped at 09:52 UTC); `PENDING.md` had no other row.

Run `pbrel-20261212-100746-59668`, **RESULT: OK**. Timings: backup 0 s (nightly
2026-12-11, 14 h old, all five), stop 16 s, upgrades payobook 35 s,
payobook_template 25 s, p0clone 25 s, rize 27 s, sudima 28 s (all `errors=0`),
crons 67/45/54/97/95 before = after, warm 24 s; 168 s down, 183 s in all.

| Database | pb_hiring | Template plan rows after the upgrade |
|---|---|---|
| payobook | 19.0.2.34.0 | 0 |
| payobook_template | 19.0.2.34.0 | 0 |
| p0clone | 19.0.2.34.0 | 0 |
| rize | 19.0.2.34.0 | 0 |
| sudima | 19.0.2.34.0 | 0 |

0 plan rows everywhere, as intended: the starters already there keep no plan
(§8 question 1). Nothing created or changed by hand on rize or sudima.

Live check (payobook.com, `demo.recruiter`, signed in through
`/web/session/authenticate`): Hiring › Open a role → "DEMO Studio check P3", first
department → saved as draft 1028 → step 5 "Who interviews, and how?" with Recruiter
review, Discussion 1, Discussion 2 → Recruiter review set to video, 60 min →
"Saved", plan card "About 2 h 30 min of interviews for each candidate" → Check row
"Interviews: 3 rounds · no interviewers yet" → Cancel this set-up: "Closing…" shown,
back on Hiring after 3.0 s; role 1028 `closed`. Console clean.

## 7. New gotchas

OR15–OR19 added to `OPENROLE_LEDGER.md`.

## 8. Open questions for the designer / owner

1. **The starter templates already on the five live databases have no interview plan** (as the handover asked: only starters made from now on carry one). A talent lead can give each one a plan with "Save it to the template" from a role. Or should the default plan (Recruiter review 30 min by phone; discussions 45 min on video, 60 min in person for field roles) be added to the existing starters too?
2. **Scorecard names stay in English on the Vietnamese and Indonesian screens** ("Tech", "Non-tech", "Recruiter review" …) — they are the names of the seeded scorecards, the same as on the board. Translate them with P6's label renames?
3. **The schedule sheet's own people list stops at the first 600 people of a company** (as before this phase). The pre-fill names people beyond that, but typing a name in the sheet still cannot find them. Worth widening on payobook.com, which has thousands of people?
4. Removing a template in Hiring set-up and pressing Undo brings back its name, kind and stages but not its interview plan (there is no set-up editor for the plan, by the handover's non-goal).
