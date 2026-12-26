# LEAVESETUP P3 — finish the page, retire the duplicates, lessons, close-out

Fable → Opus, 12 Dec 2026. Read first: `LEAVESETUP_DESIGN.md`, `LEAVESETUP_LEDGER.md` (LS1–LS9, LS-G1…G21), `LEAVESETUP_FACTS.md` (§4 is yours),
`LEAVESETUP_P2_REPORT.md` (§4 visual differences, §5 deviations — all accepted except where this handover says otherwise, §6), the mock-up
`docs/design/leave-setup-poc.html`, `docs/design/GUIDED_STUDIO_STANDARD.md`. Worktree `gitlocal-worktrees/leavesetup`, branch `leavesetup` (= `origin/19.1`
after the P2 release; `git fetch && git rebase origin/19.1` before you start).

## 0. Scope and binding non-goals

In scope: §A the three remaining steps in full; §B the duplicates go (old kinds table in Settings, the dead links and the empty space on the "is set up"
card); §C four small rulings on P2 behaviour; §D Learn lessons and helper answers; §E translations sweep; §F close-out document.

Non-goals (binding): no change to the approval engine, to the recording seam (`_approval_apply`, `_pb_records_completed_route`,
`_check_double_validation_rules`) or to the path rules C1–C9; no new approval options; no redesign of the Leave policies studio or the Holidays screens
(they are reused); no release, no push to `origin/19.1`, no PENDING row, no live restart; live server read-only; clone via `ops/claude_clone.sh`
(LS-G12, LS-G21) and drop it; never abm; nothing by hand on rize or sudima; public repo (no credentials, customer names or data; DEMO-prefixed fixtures).
**White-label: "Odoo" never appears in a user-visible string.** Plain screen words; "route", "binding", "workflow", "adopt", "engine" never reach the screen.

## A. Steps 3, 4, 5 (screen `pb_leave_setup/static/src/js/leave_set_up*.js`, facade `models/leave_set_up.py`)

**A1. Step 3 "Allowance and pay"** — title "How many days, and is it paid?". An inline list of the company's switched-on kinds, one row each:
name · days a year (number; read-only "Set by your leave policy" when a policy owns it) · "Is it paid?" (the existing pay answers) · who pays, where the
kind has it. This is the old Settings table moved here: reuse its adapter logic (`pb_settings/static/src/js/settings_inplace.js` `LISTS.leave` :580-636 and
`leaveRow` :304 — same `pb.leave.setup.save_kind` calls) on `GsListEditor`; do not write a third copy — move the code into `pb_leave_setup` and delete it
from `pb_settings` (§B1). Rows with no pay answer sort first under the heading "Still to decide (N)". Below the list: the leave policies in use (name, country,
people count) with "Open" → the existing policy studio and "Leave policies" → the list. Step status: done when no switched-on kind lacks a pay answer.

**A2. Step 4 "Holidays"** — title "Which days is everyone off?". One card per country of work that has people: the holiday calendar's name, the count of
holidays this year, the next three with dates, and "Change holidays" → the existing Holidays screen for that country (xmlid door; find how TIMEOFF2 P4 opens
it per country and reuse that context key). A country with people and no holidays this year shows a warning and counts in step 5. No editing here.
Step status: done when every country with people has at least one holiday in the current year.

**A3. Step 5 "Check and finish"** — add to the P2 checks: country with people and no holidays this year (go → step 4); a switched-on kind nobody can ask for
(no country/company match — reuse the existing set-up check in `leave_setup.py`); a path whose team seat is empty now offers "Choose who" (opens People &
backups on that team). One-press fixes stay limited to unambiguous ones. When no `fix`-level check remains show the shell's finished state (`GsDone`):
"Leave is set up", one line with the counts (kinds on, paths in use, countries with holidays), buttons "Back to Settings" and "See a request the way an
employee does" (opens Try an example focused). The aside's ring reaches full only then.

**A4. Polish from the P2 walk** — the approval-path picker on the Kinds list is cut off ("Manager, t"): give the column room (min 150 px, the long name
wraps or the picker shows the full name on one line at 1440 px; on phone it goes under the name). Add the mock-up's "Where this shows" card to the aside of
step 2 (three lines: the leave form, the manager's approvals, the Approvals page). Keep everything else as built.

## B. The duplicates go (`pb_settings`)

**B1. Old kinds table** — `INPLACE.leave_kinds` and `INPLACE["leave_kinds/leave_kinds"]` (`settings_inplace.js:98-99`) become
`{ kind: "builder", embed: "leave_set_up", more: false }` and `BUILDERS` (:202, `findBuilder` :252) gains `leave_set_up` → the `pb_leave_set_up` screen, the
same way P8a mounted the other big screens (list shrinks to icons, no side column; soft lookup through the actions registry so `pb_settings` still does not
depend on `pb_leave_setup`; when the screen is absent the step falls back to its card door). Delete `LISTS.leave` and `leaveRow` after moving them (A1); fix
or remove the tests that pinned them (`pb_settings/tests/test_settings_lists.py`, `test_settings_inplace.py` — keep the intent: the step exists and opens leave set-up).
Step words (`settings_studio.js:184-185`): title "How is leave set up?", line "Kinds, who approves, allowance and holidays — one page."; the section label in
`workspace_settings.js:32` stays. `setup_progress.py:304` `_done_leave_kinds` stays as is.
Inside Settings the page must not draw a second top bar or back chip (the embedded precedent you used for `PbLeaveKinds`); its own five-step rail stays.

**B2. "Workforce is set up" card (First time view)** — two defects (FACTS §4):
- the "THIS AREA" links call `jump(n)` (`settings_studio.js:906-909`) but the middle is drawn by `t-if="doneCard"` first (`settings_studio.xml:55`,
  `doneCard` js:438), so nothing happens. Fix: `jump` on a live page first leaves the done card (the same thing "See every setting" does — `setMode('later')` —
  or a local "dismissed" flag; choose the one that keeps Back working) and then goes to the step. Applies to every area's card, not only Workforce.
- too much empty space: the done card sits in a tall empty column. Tighten: the card's block is top-aligned with the side column, max-width as the other step
  bodies, the "Each menu's own Settings" tiles follow at the normal section gap (24 px), no min-height filler. Check Payroll, People and Workforce at 1440 and 390 px
  — a shared template, so look at three areas before and after and put the before/after shots in the scratchpad.

## C. Four rulings on P2 behaviour

1. **Shared kind leaving "No approval"** (P2 report §5.1): allowed, never silent. `set_kind_path` answers `{confirm: {line, companies:[names]}}` when the
   change would also change other companies' main row; the screen asks "This kind is shared with N other companies. It changes for them too." and repeats the call
   with `confirmed=True`. Same confirm when putting a shared kind ONTO "No approval" is possible for the caller (all companies visible and writable to them);
   otherwise the P2 refusal stays.
2. **A new company** gets its paths and, when its seeded leave route is default-equivalent, moves onto approval paths at creation (the place the leave route is
   seeded for a new company — G15 / AM70-91 relay; P2 report §5.7 says where it stopped). Failure never blocks company creation (savepoint + log).
3. **`first_approver_id`** on own paths (LS-G17): leave as is; add one line to the close-out.
4. **Un-adopted company banner**: add a second, quiet line under it naming what today's set-up does in one sentence (from `adoption_preview().today[0]`), so a
   reader sees why it matters before pressing.

## D. Lessons and helper answers (standing rule: a screen change updates its lessons)

Find how LEAVEPOLICY and GROUPINGS added theirs (`pb_learn` data + the lesson catalogue tests; `docs/handovers/groupings/GROUPINGS_P4_REPORT.md` names the files).
Add or update: (1) lesson "Set up leave" — the five steps, 6–8 short scenes on the real screen selectors; (2) lesson "Who approves leave" — ready-made paths, your
own path, a named person and stand-in, a path for one part of the business, Try an example; (3) retire or repoint any lesson / helper answer that still sends
people to "Kinds of leave › Who approves it" or to the Time off route in Approvals (grep `pb_learn` and the PayAI answer files for "Time off route",
"Who approves it", "Kinds of leave"); (4) helper answers: "Who approves leave?", "How do I add an approver for one department?", "Why was this leave approved at once?".
English, Vietnamese and Indonesian where the catalogue carries them. Bump `pb_learn`.

## E. Translations sweep

Export the after-state terms of `pb_leave_setup`, `pb_approval_config`, `pb_settings` limited to this programme's words (LS-G6 method) and prove vi_VN and id_ID
are complete for P1+P2+P3 (static test extended from P2's test 20; LS-G14 for component props). Appended as text, three comment lines, `.pot` where the module has one.

## G. Numbered tests

1. Step 3 list: `save_kind` through the moved adapter still writes days / pay / funding; policy-owned row refuses with the existing sentence.
2. Step statuses: `allowance` not done with one undecided kind, done after; `holidays` not done for a country with people and no holiday this year, done after one is added.
3. New checks appear and clear (holidays, unreachable kind, empty team seat offers the People & backups door).
4. Finished state only when no `fix` check remains (facade flag `finished`), counts in the line are right.
5. C1: shared kind off "No approval" → confirm payload names the other companies, nothing written; with `confirmed=True` written and mirrored; single-company kind → no confirm.
6. C2: a company created after install has four ready-made paths, one main row per visible kind and is on approval paths; a creation where seeding raises still creates the company.
7. C4: `get_set_up().legacy.lines[0]` present for an un-adopted company, absent for an adopted one.
8. `pb_settings` static: `leave_kinds` steps are builder steps for `leave_set_up`; no `LISTS.leave`; the words changed; soft lookup (no import of `pb_leave_setup`, manifest unchanged).
9. `pb_settings` JS-level (hoot, if the module has a JS test precedent — else static + the browser walk): `jump` from the done card reaches the step.
10. Lessons: catalogue test passes; every selector a scene names exists in the screen's templates (follow the existing lesson static test); no lesson or answer text contains
    "Who approves it" pointing at the kind drawer or "Time off route".
11. Translations complete (E). 12. Static white-label + internal-word scan over P3's strings.

## H. Verify, then report

1. Baseline BY NAME vs after for `pb_approval_config,pb_timeoff,pb_leave_setup,pb_me_team,pb_settings,pb_learn` (full-worktree baseline as P2 did).
2. Upgrade-only local run from a P2-level database: 0 errors.
3. Clone + browser walk, HR administrator, 1440 and 390 px (LS-G18 for the narrow one), console clean: Settings › Workforce First time → "is set up" card →
   each link under THIS AREA opens its step (and Back returns); Settings › Workforce › the leave step shows Leave set-up in place with no second top bar; walk all
   five steps to the finished state; decide a pay answer in step 3; open Holidays for a country and come back; trigger and clear two checks; C1 confirm on a shared kind
   (the clone has shared kinds); create a company and see it on approval paths; play both lessons to the end. List every visual difference from the mock-up left in. Drop the clone.
4. Self-review section by section; simplify pass.
5. Bump touched manifests; feature-scoped commits on `leavesetup`, ending `Co-Authored-By: Claude Fable 5.2 <noreply@anthropic.com>`; do not push.
6. `LEAVESETUP_P3_REPORT.md` (tests, baseline, proofs, walk, deviations, gotchas → ledger) and **`LEAVESETUP_CLOSEOUT.md`**: what the programme changed in one page,
   the state of each live company (from the P1 report §4 table, without customer names), the rollback door (`unadopt`, per company, what it restores), open items
   (companies still to press "Use approval paths", the empty payroll seat, LS-G17), and where each piece lives.
