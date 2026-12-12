# OPENROLE P3 — Interviews: who interviews, how, for how long

Read first, fully: `OPENROLE_PROGRAM.md`, `OPENROLE_LEDGER.md` (R1–R16 binding,
gotchas OR1–OR14), `OPENROLE_P1_REPORT.md` §1 and `OPENROLE_P2_REPORT.md` §1–2
(as-built names: facade `pb.hiring.role.studio`, `_gate`, `_can_shape`,
`_shape_gate`, `_stages_block`, `stageCall`, `StepStages`, the words file, the
static test), then `OPENROLE_FACTS.md` "3–4 headline facts", §3.8, §4 (all),
§11, §15, §16. FACTS line numbers were read on `a52631b55`; P1/P2 moved some —
open the code before changing it. Do not re-derive.

Work ONLY in `/Users/adity/Documents/GitHub/gitlocal-worktrees/openrole` (branch
`openrole`; start with `git fetch && git rebase origin/19.1`). Mock-up
(read-only, never copy into the repo):
`/Users/adity/Documents/GitHub/gitlocal/docs/design/open-role-studio-poc.html`,
step 5.

Module `pb_hiring` 19.0.2.33.0 → **19.0.2.34.0**. Test tag `openrole_p3`.
Release tier `risky` (stored fields + a new model).

**White label (R1):** the word "Odoo" never appears in anything a user can see
or receive (labels, help, toasts, errors, field `string=`/`help=`, selection
labels, mails, `.po` msgstr). Technical identifiers and comments keep it.

## 1. Scope

1. **Step 5 "Interviews"** in the studio (group "From the kind of role", after
   `stages`): for each interview round of this role — interviewers, format,
   length, scorecard, focus.
2. The answers are kept on the role's round (`pb.hiring.step`) and **pre-fill
   the schedule sheet** on the board when that round is picked.
3. **The interview plan travels with the stage template**: format, length and
   scorecard per round — never people, never focus.
4. Check row, side cards, rail status, en + vi_VN + id_ID, tests, walk, release.
5. One small P1/P2 polish item (§6).

## 2. Binding non-goals

- **Which stages are interview rounds is NOT changed**: a round = a visible
  stage whose `pb_key` is in `ROUND_KEYS` (`phone`, `discussion_1..3`,
  `hiring_common.py`), exactly as `_pb_rounds()` lists them. Company-added
  stages cannot be rounds. Do not add an "is interview" flag.
- `interview.schedule()` keeps its behaviour: the payload decides; no
  server-side defaulting from the step (the booking link books without a step —
  untouched). The pre-fill is client-side, through `get_schedule_defaults`.
- No change to scorecard resolution (`_pb_scorecard_for`, `_resolve`), to the
  scorecard editor, to feedback, to the booking link, to `step.owner_id`
  semantics (privacy register reads it — leave it as it is; do not write it).
- No Hiring set-up editor for a template's interview plan (it gets there by
  "Save as a new template" and by §4.4's one action).
- No dark studio (OR1). No lessons / helper text (DR8). Kind labels unchanged.
- The studio still edits only roles in `state='setup'`.

## 3. Data

| Change | Detail |
|---|---|
| `pb.hiring.step.pb_panel_employee_ids` | Many2many `hr.employee`, own relation table `pb_hiring_step_panel_rel`, string "Interviewers", `copy=False`. Same-company employees only (check in the verb). |
| `pb.hiring.step.pb_mode` | Selection `INTERVIEW_MODES` (reuse the constant — same labels as the interview), not required, no default ("not chosen" = the sheet's usual). String "Format". |
| `pb.hiring.step.pb_minutes` | Integer, default 0 = "the company's usual length" (`pb_hiring.interview_duration`). Accept 15–240 in the verb. String "Length (minutes)". |
| New model `pb.hiring.stage.preset.round` | `preset_id` (M2o preset, required, cascade), `stage_key` (Char, required, one of `ROUND_KEYS`), `mode` (Selection `INTERVIEW_MODES`), `minutes` (Integer), `scorecard_id` (M2o `pb.hiring.scorecard`, set null). Unique (preset_id, stage_key) — enforce in code. `ir.model.access.csv`: read for the three hiring groups, write/create/unlink for Talent lead + Head of hiring only (copy the preset's own rows). Company record rule like the preset's if the preset has one. Preset side: `round_ids` One2many. |

No change to existing step rows (all three fields empty = today's behaviour).

## 4. Server (`models/role_studio.py` unless said)

### 4.1 The rounds block

`load()` (and `stages_save` / `stages_reset` / template pick replies, since the
rounds follow the stages) carry:

```
interviews: {
  rounds: [{stage_id, key, name, step_id|False,
            people: [{id, name, role}],        # hr.employee
            mode|False, minutes (0 = usual), minutes_usual,
            scorecard_id|False,                # the step's own pick
            scorecard_usual: {id, name}|False, # what _pb_scorecard_for gives without a pick
            focus}],
  modes: [[value, label]], lengths: [30, 45, 60, 90],
  scorecards: [{id, name}],                    # active, company, as the P5 choices list them
  suggest: [{id, name, role, why}],            # hiring manager's employee, recruiter's employee — only those that exist
  can_shape: bool, can_template: bool, plan_differs: bool   # §4.4
}
```

Rounds = the role's visible `ROUND_KEYS` stages in `ROUND_KEYS` order; the step
for a round = the role's step whose `stage_id` is that stage (lowest sequence
when several). A step pointing at a hidden stage is ignored here (not deleted).
`blank()` carries the block with empty people for the planned stages
(`stage_plan`) so step 5 can be read before the first save.

### 4.2 Verbs

| Method | Detail |
|---|---|
| `interview_save(role_id, stage_id, vals)` | gate = P2's `_shape_gate` (talent lead, the role's recruiter, or someone standing in for them; role in `setup`). Whitelist `people` (employee ids), `mode`, `minutes`, `scorecard_id`, `focus` (→ `notes`). Stage must be a visible round of this role. Finds the round's step or makes it with the existing `_pb_round_step` seam (`scorecards_p5.py`, the same one `round_scorecard` uses) — never a second way of making steps. Refuses: an employee of another company; an archived employee; minutes outside 15–240 (0 allowed); an inactive / other-company scorecard — plain sentences, refusal step `interviews`. Returns the `interviews` block. |
| `interview_people(role_id, term)` | gate `_gate()` + role access. Employees of the role's company matching the name, max 20, `{id, name, role}` — reuse the query behind `panel_people` (`pb_hiring.py`), do not write a new people source. If P1's `find_people` already serves employees with a mode switch, extend it instead of adding this. |
| `get_schedule_defaults` (`facade_p5.py`) | when `step_id` is given, ALSO return `panel_employee_ids`, `mode`, `duration_minutes` from that step (omit a key when the step has no value). Access unchanged. |

The recruiter of the role may set the round's scorecard here (in `setup`); the
board's `round_scorecard` verb stays talent-lead only — do not widen it.

### 4.3 The "figures" stop-gap from P1

P1 makes one step per visible round when a role is sent in with no step. Keep
it as the fallback, but it must now reuse steps made by step 5 (no duplicates):
test 12.

### 4.4 The plan in the template

- **Applying a template** to a studio role (create, tile pick, the kind-changed
  Reset — the three places P2 writes `pb_stage_preset_id`): for each
  `preset.round_ids` row whose stage is in the role's working set, write the
  round step's `pb_mode`, `pb_minutes`, `scorecard_id` (create the step through
  `_pb_round_step` when missing). People and focus are never touched. A template
  with no round rows changes nothing. The plain `stages_reset` (back to the
  followed template's stages) does NOT re-apply the plan.
- **`template_from_role`** (P2) also copies the role's per-round mode / minutes /
  scorecard into the new template's `round_ids`.
- **`template_plan_save(role_id)`** — gate `_can_write()` (talent lead); the role
  follows a named template: replace that template's `round_ids` with the role's
  current plan. `plan_differs` in the block = the role's plan ≠ its template's
  rows (only computed for `can_template`).
- Starters: add a plan to the three starter templates in `_ensure_starters`
  **only when it creates them** (never to existing rows — the five live
  databases already have their starters; they stay without a plan): recruiter
  review 30 min phone; discussions 45 min video for Technical and Functional,
  60 min in person for Field and operations; no scorecard.

## 5. Client

### 5.1 Step `interviews` (new component `StepInterviews`, words in the words file)

- Heading "Who interviews, and how?" · lead "Set each round once. It fills in
  the booking for you."
- Rail status: "3 rounds · 2 have interviewers" / "No interview rounds" (when
  the stages hold none — then the body is one quiet card "This role has no
  interview stage. Add one on Stages." with a jump). Seen-pattern as `stages`.
- One card per round, in order (use `GsRowPanel` / the shell's list parts where
  they fit — look at how Leave policies lists its rows; own classes `pbor-`):
  - title = the stage's name; quiet line = its meaning;
  - **Interviewers**: chips with remove (`aria-label` "Remove <name>"), a
    type-a-name picker (P1's `OrPeople`, pointed at employees), and one-press
    suggestions ("Add <hiring manager> · hiring manager"). Empty state: "Nobody
    yet — choose when you book".
  - **Format**: three small tiles (In person / On a video call / On the phone —
    the system's labels) + none chosen allowed (press again to clear).
  - **Length**: 30 / 45 / 60 / 90 chips + "Other" (number box, minutes);
    nothing chosen shows "Usual · 45 min" (the real company figure).
  - **Scorecard**: select; first row "Usual · <scorecard_usual name>".
  - **What to look for** (focus): one short text line, folded under "More".
- Saves on change through the P2 pattern (one call at a time after any pending
  save, `saved` indicator, refusal keeps the person on the step). A new role
  not yet saved: step is locked like 2–4.
- Read-only for a recruiter who is not this role's recruiter, same line as
  step 4.
- For `can_template` and `plan_differs`: one quiet line under the cards "This
  plan differs from the template <name>" + ghost button "Save it to the
  template" (confirm in-page: "Every new role that starts from <name> gets this
  format, length and scorecard. People are never saved in a template.").
- **Side card 2** on this step — "THE INTERVIEW PLAN" (`GsExample` look): one
  line per round "Discussion 1 · 45 min · video · 2 people"; ONE big result
  "About 2 h 15 min of interviews for each candidate" — the real sum of the
  rounds' lengths (usual length where none is chosen). No invented number.
- Side card 1: fact "Interviews" ("3 rounds · 4 people").
- Step `check`: an `ok` row "Interviews: 3 rounds · 2 have interviewers" (jump
  `interviews`). A round without interviewers is NOT a blocker — at most a
  quiet hint on that row. Use whatever non-blocking kind P1's `_checks` has;
  do not invent a new blocker.

### 5.2 Schedule sheet pre-fill (board)

`hiring_board.js` `startSchedule` / `hiring_p5.js` override: when the sheet
opens with a step, and **every time the step select changes**, call
`get_schedule_defaults(applicant, step)` and fill interviewers, format, length
and scorecard from the reply — but only fields the person has not changed by
hand in this sheet (track "touched" per field). This also fixes the P5 fault
that the scorecard is not re-resolved when the step changes (FACTS §4.5). A
step with nothing set changes nothing (today's behaviour, test S-walk).
The role page's Rounds card (`hiring_p5.xml`, where the step owner is shown):
add the round's interviewers' names as a quiet line when set (read-only).

## 6. Small polish carried from P2

"Cancel this set-up" takes ~3.6 s on payobook.com to return to Hiring and
nothing moves meanwhile. After the confirm, put the screen in a busy state
(primary and Cancel dimmed and disabled, the shell's saving indicator or a
quiet "Closing…" line) until the board has loaded. Same for the done card's
"Back to Hiring" if it shares the path. No timing hacks.

## 7. Numbered tests (`tests/test_role_studio_p3.py`, tag `openrole_p3`)

1. `load().interviews.rounds` = the role's visible `ROUND_KEYS` stages in order;
   a hidden round stage is not listed; `step_id` False where no step exists.
2. `interview_save` as the role's recruiter creates ONE step for the round
   (through `_pb_round_step`) with people, mode, minutes, focus; a second save
   updates the same step.
3. `interview_save` as another recruiter → AccessError; as talent lead → ok; as
   a stand-in for the role's recruiter → ok.
4. Refusals: other-company employee; minutes 5 and 500; a stage that is not a
   round; a stage not visible on this role; an open role.
5. Scorecard: recruiter sets a round's scorecard in the studio; the board verb
   `round_scorecard` as recruiter is still refused.
6. `scorecard_usual` equals `_pb_scorecard_for` for that round with no pick.
7. Removing a round stage on step 4 drops it from the rounds block; adding it
   back shows its earlier step again (step not deleted).
8. `get_schedule_defaults(applicant, step)` returns the step's people, mode and
   length; a step with nothing set returns none of the three keys; without
   `step_id` the reply is exactly as before P3.
9. `interview.schedule()` with a step and an explicit payload uses the payload
   (no server defaulting); existing interview tests pass unchanged.
10. Applying a template with round rows on create writes mode / minutes /
    scorecard on the role's rounds, no people.
11. Tile pick to another template re-applies its plan and keeps people + focus;
    `stages_reset` does not re-apply.
12. "I have the figures" open: with step-5 steps present no duplicate step is
    made; with none, P1's fallback still makes them (P1 test 12 passes).
13. `template_from_role` copies the plan (no people) into `round_ids`.
14. `template_plan_save` as talent lead replaces the template's rows;
    `plan_differs` goes False; as recruiter → AccessError; a role with no named
    template → plain refusal.
15. `_ensure_starters` on a fresh company makes the three starters WITH their
    plan; a company that already has starters gets no rows added.
16. Access: a recruiter cannot write/create/unlink `pb.hiring.stage.preset.round`
    through the ORM; a plain employee cannot read the block.
17. `checks()` has the Interviews row, never as a blocker; `open()` works for
    all four sign-off ways (P1 tests pass unchanged).
18. Copying a role (`copy()`) does not carry the interviewers (`copy=False`).

Static (extend the static test file, pin 19.0.2.34.0 "at least" per OR11): new
strings in both catalogues with the right flags (OR5); no `pbgs-` restyle;
icons exist; no vendor word; the new model has its access rows.

Also run: `openrole_p1`, `openrole_p2`, `recruit_p1`, `recruit_p3`,
`recruit_p5` (or whatever tag `tests/test_interviews_p5.py` carries), `rfit_f2`,
and the whole `/pb_hiring` suite old-vs-new on the same copy.

## 8. Verify, release, report

Same procedure as P1 §7 / P2 §7: local tests → browser walk (recruiter, talent
lead, a second recruiter read-only; every control on step 5; a role with no
round; the template line; then on the BOARD of an opened role: schedule sheet
pre-fill for a round with settings, change the step, a hand-changed field is
not overwritten, a round with nothing set; widths 1440/1180/820/390; vi, id;
keyboard; console clean; OR13 noise filtered) → self-review against this file →
commits → your own server clone check (stored fields, new model, access rows).

**Clone etiquette (OR14):** before `ops/claude_clone.sh up` AND before
`tools/release.sh`, read `/opt/deploy-notes.md`; if another session has a
`claude_clone up` START with no DONE, wait (check again every few minutes, up to
20) instead of starting — P2 stopped another session's clone twice. Write your
own START/DONE lines.

Then rebase, push `19.1`, PENDING row, `WHO=ClaudeOPENROLE tools/release.sh
risky pb_hiring pb_hiring` with every other ready row that has no hold, live
check on payobook.com as the demo recruiter (DEMO-prefixed role, cancel it
after; nothing by hand on rize or sudima), PENDING → Released, push. Sydney
window: Mon–Fri 1:00 am–12:59 pm and all weekend; outside it STOP before the
release and report the rest as done. **Do not release if anything failed.**

Report `OPENROLE_P3_REPORT.md` (P1's headings). Ledger: new gotchas, phase-log
row. Commit trailer: your own truthful model attribution.

Final message: report path; "N of M" per tag + baseline; released? versions ×5;
deviations with reasons; owner decisions needed.
