# OPENROLE P6b — Team heads: "Raise a hiring request" in the guided screen

Read first, fully: `OPENROLE_PROGRAM.md`, `OPENROLE_LEDGER.md` (R1–R16 binding,
every OR row), §1–2 of the P1–P6 reports (as-built names; P6's `mode`,
`_edit_rule`, locks), then `OPENROLE_FACTS.md` §1 (create side-effects, §1.3),
§9 (budget, send-in checklist §9.6), §11 (who may raise: `_require_raise`,
`canRaise`), §13.4 (the 4-step wizard, field by field), §14 rows 7–8 and the
Learning block, §16. FACTS line numbers were read on `a52631b55` — open the
code before changing it. Do not re-derive.

Work ONLY in `/Users/adity/Documents/GitHub/gitlocal-worktrees/openrole` (branch
`openrole`; start with `git fetch && git rebase origin/19.1`).

Module `pb_hiring` → next minor version (P6's + 0.1.0); `pb_learn` only if
§5's registry line changes (then bump and release it too). Test tag
`openrole_p6b`. Tier `normal` unless a stored field is added.

**White label (R1):** the word "Odoo" never appears in anything a user can see
or receive. Technical identifiers and comments keep it.

## 1. Scope

A team head (may raise, may not recruit — `canRaise and not canRecruit`) who
presses "Raise a hiring request" gets the SAME guided screen in a short
**request mode** instead of the 4-step pop-up wizard. The wizard's template and
client code are retired (DR7 ends). en + vi_VN + id_ID, tests, walk, release.

## 2. Binding non-goals

- **What happens to a request after it is raised does not change**: same state
  (`_request_write('writing')` as `_act_create` does today), same recruiter
  rule, same notice to the recruiter, same role page afterwards. Read
  `_act_create` (base `pb_hiring.py` + override `journey.py`) and reproduce its
  end state exactly (test 9 compares field by field against the old verb).
- The `create` verb itself stays (scripts and tests call it:
  `tools/rfit_f4_walk.py`). Only its screen goes.
- A team head gets no recruiter powers: no stages, advert, form, places steps,
  no Open button, no sign-off choices.
- The manager's request page `/hiring/r/<token>` is untouched.
- No lesson content changes (P7) — only the anchor registry line of §5.
- No dark studio (OR1).

## 3. Request mode

### 3.1 Steps (rail of four; reuse the existing step components with a `mode` switch — do not fork the screen)

| # | Step | Asks | Notes |
|---|---|---|---|
| 1 | **The role** | title*, department* (only departments the person may raise for — whatever `_require_raise` / the wizard's list allows), country*, why it is needed, how many, where they would work; under "More": reports to*, level, what the person needs to be able to do* (or attach a job description file — same limits as P6's upload) | the wizard's steps 1–2 on one step, optional things folded |
| 2 | **What it will cost** | expected yearly cost* (`GsBigNumber`) + currency*, needed by* | side card = P1's budget check (`budget_check`, same sums) |
| 3 | **Interviews** | up to three discussions: who should interview + what to look for; switch "Include an assignment" + file | at least ONE discussion with an interviewer and a focus is required (the wizard demanded all three — recorded change, tell the owner); written through `_pb_round_step` with `pb_panel_employee_ids` = that person, `notes` = focus, and `owner_id` = that employee's login when they have one (parity with the wizard, privacy register) |
| 4 | **Check and send** | the P1 check list for these fields with jumps; ONE primary "Send the request" | last step |

`*` = required to send (the same set the wizard enforced client-side, minus the
two extra discussions).

Heading/lead per step in plain words (R2), e.g. step 1 "What role do you
need?" · "Tell us the basics. The hiring team takes it from there."
Side card 1: the request so far. Side card 2 on step 4: "WHAT HAPPENS NEXT" —
the true numbered list from the server (who the recruiter will be per the
country rule, that they are told, that the request then waits for sign-off as
the company's route says — `_budget_people` / the route's own words; never
invent a step).

### 3.2 Server (`models/role_studio.py`)

- `_raise_gate()` = the model's `_require_raise()` (AccessError in plain
  words). `blank(mode='request')`, `load`, `save`, `checks`, `interview_save`
  (request-mode variant), `send_request(role_id)`, `discard` accept a caller
  who passes `_raise_gate()` and OWNS the draft: `requested_by_id` is their
  employee, role in `setup`, request not yet sent (`none`/`writing`), and
  `pb_request_draft` True (below). `_edit_rule` gains the request-mode rows so
  locks and refusals stay one table (P6).
- **Draft = a real role, silent until sent** (DR2): created when step 1 is
  left, through the same create path as P1's studio (recruiter passed so no
  notice fires; `requested_by_id` = the caller's employee). One new stored
  Boolean on the role `pb_request_draft` (`copy=False`) marks "a team head is
  still writing this"; while True the role is hidden from recruiters' board
  lists and counts (find the board's domain seam and exclude it there — one
  place; test 6). If excluding it safely needs more than one seam, do NOT add
  the field: instead keep the draft entirely client-side (sessionStorage, as
  P1 does before the first save) and create the role only at "Send the
  request" — then say so in the report. Prefer whichever is smaller and safe;
  the second is acceptable. (If the field is added: tier `risky`, clone check.)
- `send_request(role_id)`: runs the request-mode checks; then brings the role
  to exactly the end state of today's `_act_create`: `_request_write('writing')`,
  the recruiter from the country rule when the passed one was only a
  placeholder, the "is yours to recruit" notice ONCE (P1's told-once seam,
  RF28), clears `pb_request_draft`. Idempotent (second call changes and sends
  nothing). Returns the role id; the client then opens the role's page the way
  the wizard did (`openDrawer` on Details › Request).
- Whitelist for request mode = the wizard's payload keys only (§13.4 table);
  everything else ignored (test 4).

### 3.3 Client

- Board header / empty-state button "Raise a hiring request" (keeps
  `data-coach="hi-raise"`) → the studio action in request mode. A team head
  with a draft sees "Continue your request" on the board (the P1 pattern).
- Rail shows the four steps only; the footer has no "Open with the usual
  set-up". "Cancel this request" for a draft (P1's discard pattern, with the
  P3 "Closing…" state).
- After sending: done card "Your request is with the hiring team" + the true
  next line + "See the request" (role page).
- A person who can BOTH raise and recruit keeps "Open a role" (full studio).

## 4. Retiring the wizard

Remove the wizard's template (`hiring_board.xml`, the 4-step block), its state
and handlers in `hiring_board.js` (`startRaise`, `validateRequestStep`,
`saveRaise`, step names) and any CSS only it used. Grep every caller first and
list them in the report. Keep `_act_create`.

## 5. Anchors (R15)

`hi-raise` stays on the button. `hi-wizard` loses its element: remove (or
re-point to the studio's root if the registry supports elements outside
`hiring_board.xml` — read `pb_learn/tests/test_anchor_registry.py`) the
registry row in `pb_learn/static/src/anchors.json` in the SAME commit and run
the lint. Lesson text that still describes the wizard is P7 — list every such
place you see in the report for P7.

## 6. Numbered tests (`tests/test_role_studio_p6b.py`, tag `openrole_p6b`)

1. `blank(mode='request')` as a team head: four steps, only raisable
   departments; a plain employee → AccessError; a recruiter asking for request
   mode gets the full studio payload (or a plain refusal — pick one, test it).
2. Step 1 refusals: no title / department / country → refusal on `role`,
   nothing created.
3. Draft created on leaving step 1: `requested_by_id` = the caller, no mail,
   no to-do, recruiter not told.
4. Whitelist: `recruiter_id`, `state`, `request_state`, `pb_signoff_path`,
   stage / advert / form / plan keys in vals are ignored in request mode.
5. Another team head cannot load, save or send the draft; the owner can.
6. While being written the draft is not in a recruiter's board list or counts
   (or: nothing exists server-side before Send — whichever design was built).
7. `checks()` lists each missing required thing with its step; `send_request`
   refused while any is missing, nothing changed.
8. Interviews: one discussion with interviewer + focus is enough; none →
   refusal on `interviews`; the step row has `pb_panel_employee_ids`, `notes`,
   `stage_id` = that discussion's stage, `owner_id` when the person has a login.
9. **Parity:** a request sent from the studio and one made by the old
   `_act_create` verb with the same answers are equal on every field the
   wizard wrote, `request_state`, `state`, recruiter, and the notices sent
   (count and recipient).
10. `send_request` twice → second call sends nothing, changes nothing.
11. Team head cannot call `open`, `stages_save`, `advert_*`, `form_*`,
    `places_save`, `close` on their own draft or sent request.
12. Discard a draft: gone / closed as P1's discard does; a sent request cannot
    be discarded from here.
13. After sending, a recruiter opens the role in the full studio (P6 edit
    mode) and sees the team head's answers on the right steps (cost, needed
    by, requirements, reports-to, the interview row).
14. Files: the job description file and assignment file round-trip; wrong
    type / > 10 MB refused.
15. Static: the wizard template, `startRaise`, `saveRaise` are gone;
    `hi-raise` present; the anchor registry and templates agree (run the
    `pb_learn` lint); new strings in both catalogues; no vendor word; no
    `pbgs-` restyle.
16. `_act_create` still works unchanged (existing tests + `rfit_f4` tag pass).

Also run `openrole_p1`–`p6`, `recruit_p1`, `recruit_p3`, `rfit_f1`–`f4`, the
`pb_learn` suite's anchor tests, and the whole `/pb_hiring` suite old-vs-new.

## 7. Verify, release, report

Same procedure as before. Browser walk as a DEMO team head (find or make one
on the local copy: in the raise group, not a recruiter): the whole request,
each refusal, leave half-way and continue, cancel, send → role page; then as
the recruiter: the request is on the board, the notice arrived once, "Edit the
set-up" shows the answers; a person with both powers still gets "Open a role";
widths 1440/1180/820/390; vi, id; keyboard; console clean.

Clone etiquette (OR14). Rebase, push `19.1`, PENDING row, release with
`tools/release.sh` (modules: `pb_hiring`, plus `pb_learn` if touched) taking
every other ready row with no hold. Live check on payobook.com: as a demo team
head if one exists, walk the request to the Check step and CANCEL — do not
send (it notifies a recruiter). Nothing by hand on rize or sudima. Sydney
window: Mon–Fri 1:00 am–12:59 pm and all weekend; outside it STOP before the
release and report the rest as done. **Do not release if anything failed.**

Report `OPENROLE_P6B_REPORT.md` (P1's headings + the list of lesson places for
P7). Ledger: new gotchas, phase-log row. Commit trailer: your own truthful
model attribution.

Final message: report path; "N of M" per tag + baseline; released? versions ×5;
deviations with reasons; owner decisions needed.

## 8. Addendum after the P6 report (2026-12-13) — THIS SECTION WINS over the text above

P6 is released (`pb_hiring` 19.0.2.37.0, `pb_guided_studio` 19.0.1.9.4, ×5).
P6b `pb_hiring` = **19.0.2.38.0**. Read `OPENROLE_P6_REPORT.md` §1–2 and the
ledger rows P6 added before coding.

1. P6 built `mode` (`setup` / `live` / `ended`) and `_edit_rule(role, step)`.
   Request mode is a FOURTH mode in the same table — no parallel gate.
2. The "Hiring requests" list's "New" button now opens the guided screen (P6):
   for a person who may raise but not recruit it must open request mode.
3. Managers' "Add interview steps" box on Details (kept by P6 for people who
   cannot open the guided screen) stays as it is.
4. The Details tab is now "Request" + "Advert and publishing"; after sending,
   land the team head on Details › Request as the wizard did (check the
   section key P6 uses).
5. Close / Open it again are talent-lead only (the model's rule) — a team head
   never sees them.
6. Release takes about 8 minutes of downtime when `pb_guided_studio` is in the
   run; this phase should not need it — release `pb_hiring` (and `pb_learn`
   only if its registry changed).
