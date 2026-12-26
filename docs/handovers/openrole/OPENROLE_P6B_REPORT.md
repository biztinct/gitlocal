# OPENROLE P6b — report (a team head's "Raise a hiring request" in the guided screen)

Built by Opus, 2026-12-13 (Sunday, Sydney release window open). Spec:
`OPENROLE_P6B_HANDOVER.md` (its §8 addendum wins); rules `OPENROLE_LEDGER.md`
(R1–R16, OR1–OR35). Worktree `gitlocal-worktrees/openrole`, branch `openrole`,
on `origin/19.1` (`c445765c9`, the P6b handover).

`pb_hiring` 19.0.2.37.0 → **19.0.2.38.0**; `pb_learn` 19.0.20.13.44 →
**19.0.20.13.45** (only its anchor registry: `hi-wizard` retired, §5). No stored
field, no migration, no new file — tier `normal`. `pb_guided_studio` untouched.

## 1. What was built

**The design chosen (handover §3.2, its second option): nothing exists on the
server until "Send the request".** A stored "being written" flag would have had
to be hidden from every reader of roles — 32 `search`/`read_group` calls on
`pb.hiring.requisition` in `pb_hiring` alone (registers, analytics, the board,
covers, forms, portals, careers, `pb_hiring_internal`, `pb_org_structure`'s org
board) plus the sudo counts of the home and insights modules — not one seam. The
handover says: then keep it in the browser and make the role at Send.

| File | What |
|---|---|
| `models/role_studio.py` | **Request mode.** `REQUEST_STEPS` (`role`, `signoff`, `interviews`, `check`) and `REQUEST_FIELD_STEP` = the old wizard's fields only (title, department, country, why, how many, where, reports to, level, needs, cost, currency, needed by, assignment) — every other key is ignored (test 4). `_edit_rule(req, step, mode='request')` is the fourth mode of P6's one table: the five other steps locked ("The hiring team sets this up once your request is in."), the hiring team's own fields on the four steps locked ("The hiring team sets this."). `_raise_gate()` = the model's `_require_raise()`; `_gate_or_raise()` for the two shared reads. `blank(mode)`: someone who may raise but not recruit gets request mode whatever door they came by (the Hiring requests list's "New" too, addendum 2); the hiring team always gets the full screen; anyone else is refused. `_request_blank()` (the department they run when it is one, they are "reports to", the company's country and currency; the four lists a request needs, never the hiring team's), `_request_read()` (the studio's own `_clean` typing, the wizard's "reporting manager in this company" rule and words, up to three discussions — each interviewer active and in the role's company — and which files are attached), `_request_rows()` (each missing required answer on its step + field; a half-filled discussion is a warning "left out"; over budget a warning with who is told; ok rows), `_request_next()` (WHAT HAPPENS NEXT from the code that will run: the country rule's recruiter "recruits it and gets an email and a to-do" when hiring emails are on, the talent lead told, then "send it in for sign-off from the role's page, under Details", who agrees by the company's route — `_route_is_fast` / `_agree_holders_names` —, the over-budget people, the offer line). Public verbs: **`request_check(vals, step)`** (makes nothing; leaving step 1 is refused without a name, department or country — the wizard's first step) and **`send_request(vals)`**: refused, nothing made, while anything required is missing; files checked by P6's rule (name AND first bytes, ≤ 10 MB — `_file_checked`, now shared with `file_save`); a double press inside two minutes answers the request already made (`_request_twin`); then **the old wizard's own verb `pb.hiring._act_create(payload)`** makes the request (so `_require_raise`, "asked for by" = the caller, `_request_write('writing')`, the recruiter from the country rule and its notice told once, the job fields, the files are the wizard's to the letter), and the discussions go through the one seam for rounds, `_pb_round_step('discussion_N')`, written as the wizard wrote them (name "Discussion N", order N×10, who runs it = the interviewer's login, focus, interview) plus the interviewer as the round's panel (P3's field). `find_people` and `budget_check` also serve a team head; the budget check then never tells them what is left in the department's budget (no `remaining`, no figure-bearing note — the manager's own request page does not show it either) and never reads a saved role |
| `models/pb_hiring.py` | `get_requisition`: the round's stage NAME read with a named sudo (OR36). A team head's own request page answered an AccessError as soon as the request had a round — the old wizard's requests too |
| `static/src/js/role_studio.js` | Request mode on the same screen: `setRequest()` swaps the rail's steps in place (OR38), `startRequest()`, the answers kept in sessionStorage `pb_or_req:<company>:<user>` (files are not kept), `refreshCheck()` (the server's list, 300 ms after a change), `checkStep()` on leaving a step, `primary()` (Continue; on the last step Send), `sendRequest()`, `discardRequest()` (Cancel this request, the shell's question, Keep writing is the safe answer), `holdFile()` (PDF/Word ≤ 10 MB by name and first bytes, held until Send), discussions `reqRound/addRound/removeRound`, `requestStatus()` for the rail, chip "Not sent yet", crumb "New request", no "Saved" line, nothing to lose on leaving (`dirty` false), the done card "Your request is with the hiring team" + "See the request" (the role's page on Details › Request) |
| `static/src/js/role_studio_steps.js`, `xml/role_studio.xml`, `scss/role_studio.scss` | The SAME step components with a `request` switch (no fork): step 1 asks the wizard's two first steps on one step (no kind of role, Confidential or More; a card "About the job": Reports to*, Level*, What the person needs to be able to do* or a job description file); step 2 cost* (`GsBigNumber`), currency*, needed by*, beside it P1's budget check; step 3 up to three discussion cards (Who interviews* + What to look for*, "Add another discussion", remove) and P6's "Include an assignment" + brief; step 4 the checks with jumps, "When you press Send the request" + the next lines, ONE primary "Send the request", "Cancel this request". Side card 1 "The request so far" (Where, Seats, Why, Reports to, Level, Cost, Needed by, Interviews + Ready to send); side card 2 the budget check on step 2, "What happens next" elsewhere. For the hiring team: step 2 of a role whose request is already under way now also shows its figures read-only (cost, needed by, needs) — test 13 |
| `static/src/js/role_studio_words.js` | `requestSteps()`, `requestWords()`, `discussionWord/discussionsWord/removeDiscussion/takeOutFile` |
| `static/src/xml/hiring_board.xml`, `js/hiring_board.js`, `js/hiring_requests_p3.js`, `scss/hiring.scss` | **The wizard is retired**: its template (the 4-step pop-up, `data-coach="hi-wizard"`), its state (`raising`, `savingRequest`), `requestSteps`, `startRaise`, `validateRequestStep`, `nextRequestStep`, `requestUpload`, `cancelRaise`, `saveRaise`, and the CSS only it used (`.pbhr-wizard`, `.pbhr-wizard-steps`, `.pbhr-review-summary`, `.pbhr-step-count`). The header and empty-state buttons (`data-coach="hi-raise"` kept) call `raiseRequest()` (the studio with `pb_mode: "request"`); with a half-written request in this tab they read **Continue your request** (`requestDraft`) |
| `pb_learn/static/src/anchors.json`, `pb_learn/__manifest__.py`, `docs/tutorial_poc/author/contract.json` | the `hi-wizard` row removed in the same commit (§5); the authoring contract's list of anchors no longer expects it |
| `i18n/vi_VN.po`, `i18n/id_ID.po` | vi: 61 appended, 3 extended; id: 66 appended, 2 extended (OR5). Appended as text, never `polib.save()` |
| tests | `tests/test_role_studio_p6b.py` (new, tag `openrole_p6b`, cases 1–14, 16 + static S1–S3 for case 15); P1 S7 and P6 S1 no longer expect `hi-wizard` (the only two assertions changed) |

### Every caller of the old wizard (handover §4)

| Caller | Where | Fate |
|---|---|---|
| Header "Raise a hiring request" (`startRaise`) | `hiring_board.xml` | → `raiseRequest()` (guided screen, request mode) |
| Empty board "Raise a hiring request" (`startRaise`) | `hiring_board.xml` | → `raiseRequest()` |
| The 4-step template, `hi-wizard` | `hiring_board.xml` | removed |
| `state.raising`, `savingRequest`, `requestSteps`, `startRaise`, `validateRequestStep`, `nextRequestStep`, `requestUpload`, `cancelRaise`, `saveRaise`; `anyDialog`'s `s.raising` | `hiring_board.js` | removed |
| `.pbhr-wizard*`, `.pbhr-review-summary`, `.pbhr-step-count` | `hiring.scss` | removed (`.pbhr-email-preview` kept) |
| Verb `create` (`pb.hiring._act_create`, base + `journey.py`) | models | **kept, unchanged** — `send_request` calls it; `tools/rfit_f4_walk.py` and tests call it |
| Anchor `hi-wizard` | `pb_learn/static/src/anchors.json`, `docs/tutorial_poc/author/contract.json`, P1/P6 static tests | removed in the same commit |
| Callers outside `pb_hiring` | grep of the repository for `startRaise`, `saveRaise`, `state.raising`, `pbhr-wizard`, `hi-wizard` | none other |

## 2. Deviations from the handover (and why)

1. **No draft role on the server; `pb_request_draft` not added** (§3.2's second choice, which it allows). Excluding a stored draft from recruiters would have needed a seam in every reader of roles (§1). Consequences, each tested: nothing exists before Send (tests 3, 6, 12); "Continue your request" works in the same browser tab (sessionStorage, the P1 pattern) — a request is not continued on another device, and attached files are not kept across a reload (the person attaches them again); `send_request` takes the answers, not a role id; a second Send inside two minutes answers the first request instead of making a twin (test 10) — there is no stored key to recognise it otherwise.
2. **The request is made by the old wizard's own verb** (`_act_create`), not rebuilt — parity by construction (test 9: every field, the request state, the recruiter, the files, the rounds, the emails, the to-dos and the timeline are equal).
3. **The role page's stage-name read** (`get_requisition`, `pb_hiring.py`) was changed — not listed in the handover. Without it a team head's "See the request" (and the old wizard's landing) answered an AccessError (OR36).
4. **"Reports to", "Level" and "What the person needs to be able to do" are a visible card "About the job" on step 1, not under "More"**: all three are required to send (the wizard required them), and a required answer is never folded away. "Level" is required because the wizard required it (the sentence in §3.1 binds: "the same set the wizard enforced"), although the table did not star it.
5. **One discussion is enough** (the wizard demanded three) — as the handover says; told to the owner (§9).
6. **The step-1 department list is the wizard's list** (every department of the person's companies), pre-chosen on the department they run when it is only one. `_require_raise` does not narrow it further; neither did the wizard.
7. **"What happens next" says the request then has to be SENT IN** from the role's page: the wizard's verb leaves it "being written" (`_request_write('writing')`), so "Send the request" hands it to the hiring team and the recruiter, and the formal send-in for sign-off stays a second press on Details › Request, as with the wizard ("Saved first; you send it in from the role"). Owner question 1.
8. A recruiter asking for request mode gets the full screen (test 1 — the handover let me pick).
9. **For the hiring team, step 2 of a role whose request is already under way shows its figures read-only** (cost, needed by, needs) under "The request is already under way" — they were in the payload but drawn nowhere for such a role (test 13).
10. A team head's budget check never shows what is left in the department's budget (only within / over by / no budget to compare with, this role's cost, who is told) — the department figure is the hiring team's.
11. Commit trailer `Co-Authored-By: Claude Opus 5.5` (the build agent's own attribution), as in P1–P6.

## 3. Tests

### 3.1 Numbered cases (`tests/test_role_studio_p6b.py`, `P3Case`, tag `openrole_p6b`)

The team head is `P3Case.stranger` (manager of "P3 Sales", base user only); a
country rule names the P3 recruiter and talent lead; hiring emails on.

| # | Case | Result |
|---|---|---|
| 1 | request mode for a team head (any door): four steps, the five others locked, the four lists only, their department pre-chosen, they are "reports to"; another company's department absent; a plain employee → AccessError; a recruiter asking for request mode → the full screen | pass |
| 2 | step 1: no title / department / country → refusal on `role` with the field, also from `send_request`; a typed value (headcount 0) refused on its field; nothing created | pass |
| 3 | leaving step 1 (and the whole check) makes nothing, sends no email, makes no to-do | pass |
| 4 | `recruiter_id`, `state`, `request_state`, `pb_signoff_path`, confidential, remarks, kind, template, plan, wanted-by, recruiter's manager, confirmed budget, staff posting, referrals in vals → ignored; the country rule's recruiter; `REQUEST_FIELD_STEP` = the wizard's fields | pass |
| 5 | another team head cannot load / save / discard / check the sent request through the screen or read it; the owner reads it on the role page (`get_requisition`, the round's stage name included — OR36) | pass |
| 6 | nothing exists server-side before Send (a recruiter's count unchanged); after Send the recruiter sees it | pass |
| 7 | a thin request lists each gap on its step and field; Send refused, nothing made; a job description file answers "needs" | pass |
| 8 | no discussion / a discussion without focus / an interviewer of another company → refused on `interviews`; one discussion is enough: panel = that person, notes = focus, stage = Discussion 1, who runs it = their login, interview; the second discussion only, by someone with no login → Discussion 2, no owner | pass |
| 9 | **parity**: the studio's request and the old verb's with the same answers are equal on 33 fields (every field the wizard wrote, request state, state, recruiter and recruiter's manager, stages, both files, budget status, `pb_told` …), the rounds (name, order, owner, focus, kind, stage), the emails (count and addresses), the to-dos (count and people) and the timeline (each note and tracked change) | pass |
| 10 | Send twice → the second answers the first (`already`), nothing new made, sent or asked | pass |
| 11 | a team head calling `open`, `stages_save`, `advert_start`, `advert_save`, `form_pick`, `places_save`, `close`, `interview_save`, `file_save`, `confirm_agreed` on the sent request → AccessError each; nothing changed | pass |
| 12 | a sent request cannot be discarded from here (AccessError); a request still being written has nothing on the server | pass |
| 13 | the recruiter opens it in the full screen (set-up mode): cost, needed by, needs, reports to, level, assignment + its brief, "being written", Discussion 1 with the interviewer and focus | pass |
| 14 | the job description and assignment files round-trip; a .txt, a fake PDF and a > 10 MB file → refused on their step, nothing made | pass |
| 15 | static S1–S3: the wizard's template, state, handlers and CSS gone, `hi-raise` present, `raiseRequest` twice with `pb_mode`; the registry has no `hi-wizard` and every `pb_hiring` anchor it lists is in its template; `pb_learn` ≥ 19.0.20.13.45; `requestSteps()` keys = `REQUEST_STEPS`; every new string in both catalogues with the right flag and no vendor word; no `pbgs-` restyle; version ≥ 19.0.2.38.0 | pass |
| 16 | the old `create` verb unchanged (setup / writing, the caller as "asked for by"); the budget check of a team head has no `remaining`, a recruiter's has; `find_people` serves a team head, refuses a plain employee | pass |

**18 of 18** in `openrole_p6b` (15 numbered + 3 static).

### 3.2 Assertions changed in earlier phases

P1 S7 (`test_s7_the_learning_anchors_stay`) now asserts `hi-wizard` is GONE from
the board; P6 S1 no longer lists `hi-wizard`; P5 S3 (`test_p5_s3_nine_steps_wired_in_order`)
reads the step keys of `roleSteps()` only (it read every `{key: …, group:` in the
words file and so counted request mode's four). Nothing else changed.

### 3.3 Runs

Base: local copy `or6b_base` (`or6_base` + `-u pb_hiring,pb_guided_studio` on
`c445765c9` = the released P6 code + this handover). Each run on its own fresh
copy of the base.

| Run | Result |
|---|---|
| whole `/pb_hiring` + `pb_learn` anchor lint, new code (one run): per tag | `openrole_p1` 29 of 29 · `openrole_p2` 23 of 23 · `openrole_p3` 22 of 22 · `openrole_p4` 22 of 22 · `openrole_p5` 22 of 23 (P5 S3, fixed — next row) · `openrole_p6` 17 of 17 · **`openrole_p6b` 18 of 18** · `recruit_p1` 19 of 19 · `recruit_p3` 40 of 40 · `rfit_f1` 30 of 30 · `rfit_f2` 18 of 18 · `rfit_f3` 14 of 14 · `rfit_f4` 5 of 5 · `pb_learn` anchor lint 7 of 10 (the same three `gr-forms` failures as the old code; every hiring anchor passes) |
| committed code (`git archive`), `openrole_p1,openrole_p6,openrole_p6b` + `TestSourceGates` (icon, vendor-word, plural, views gates) + anchor lint | 82 tests, the only failures the three pre-existing `gr-forms` lint ones |
| after the P5 S3 fix, `openrole_p5,openrole_p6b` | **41 of 41** |

No server clone: no stored field, no migration, no new file (tier `normal`), as in P4 and P6.

### 3.4 Baseline (R12) — same DB copy, old code vs new code

| Run | Tests | Failed + errors |
|---|---|---|
| old code (`c445765c9`), `/pb_hiring,/pb_learn:TestAnchorRegistry` | 754 | 14 + 2 |
| new code | 772 (+18 `openrole_p6b`) | 15 + 2 — the old list **plus P5 S3** (fixed above, 23 of 23 after it); otherwise identical |

The 16 pre-existing ones: TestA3SourceGates.t1, TestClientReview (access directory), TestRecruitInterviewsP5.test_07b, TestRecruitJoining.test_11, TestRecruitPrivacy 02 / 02b / 08, TestRecruitPrivacyFiles.test_02, TestRegistersP9 06 / 08, TestTheCover.t7, TestTheOffer t4 ×2, pb_learn TestAnchorRegistry 01 / 05 / 08 (`gr-forms` in pb_govt_reports).

## 4. Browser walk

Headless Google Chrome through `playwright-core` (OR7); local copy `or6b_walk`
(the P6 walk copy `or6_walk` upgraded to this phase's code), hiring emails
switched ON on the copy. DEMO Hana Manager (base user, head of "DEMO OR6 Walk
Team") is the team head; DEMO Rita Recruiter, DEMO Tara Talentlead. Two
scripts, every line PASS on the final code (37 + 44 = 81). Screenshots read, then deleted.

| Check | Result |
|---|---|
| Board (team head): "Raise a hiring request" (`hi-raise`), no "Open a role" | pass |
| The guided screen: rail The role · What it will cost · Interviews · Check and send; "What role do you need?" + lead; chip "Not sent yet"; no Saved line; no "Open with the usual set-up"; no kind of role / Confidential / More; department pre-chosen; reports to = them | pass |
| Refusals: no name → "Give the role a name." (stays, other steps closed "Name the role first"); no country → "Choose the country."; Check and send: missing needed-by → "Say when the person is needed by." + "Go to step 2" (Send off), the jump lands on step 2 | pass |
| Keyboard: Ctrl+Enter = Continue; Alt+↑ / Alt+↓ move (answers kept) | pass |
| Step 2: budget check beside it, never "Left in the budget" for the team head | pass |
| Leave half-way (Back to Hiring) → the board says **Continue your request** → the answers are back ("Your unsaved answers are back." + Start again) | pass |
| Step 3: pick an interviewer by name, what to look for, "Add another discussion" → Discussion 2, remove it | pass |
| Check and send: the true next lines ("DEMO Rita Recruiter recruits it and gets an email and a to-do about it." · "DEMO Tara Talentlead, the talent lead, is told." · "Next, send it in for sign-off from the role's page, under Details. Sending it in is your agreement." · "Once sent in, it waits for DEMO approver to agree." · "An offer cannot be sent until the request is agreed."), ONE primary "Send the request", side cards "The request so far" + "What happens next" | pass |
| Cancel this request → "Cancel this request?"; Escape keeps it; later "Cancel the request" → back to Hiring, nothing kept, the board says "Raise a hiring request" again | pass |
| Send → "Your request is with the hiring team" · "Request being written" · What happens now · **See the request** → the role's page on Details › Request, "being written" | pass |
| The screen opened with no hint (what the Hiring requests list's "New" does) → four steps for the team head | pass |
| Recruiter: the request exists ONCE (set up, being written, Rita recruits); on the board; role page "Continue set-up" → nine steps; step 1 title + where; step 2 "The request is already under way" with 120,000,000 ₫, 21 Jan 2027 and the needs; step 3 reports to DEMO Hana Manager; step 5 Discussion 1 with DEMO Rita Recruiter and the focus | pass |
| The notice arrived once (database of the copy): two emails (recruiter, talent lead) + the to-do's own email, ONE to-do "Start hiring: …" for the recruiter, `pb_told` = `l5142,r5141` | pass |
| People with both powers: the recruiter and the talent lead keep "Open a role" → the full nine-step screen | pass |
| Widths 1440 / 1180 / 820 / 390 on step 3 and Check and send, en / vi / id: no sideways scroll | pass |
| vi_VN and id_ID: the four headings in the language ("Bạn cần tuyển vị trí nào?" … / "Posisi apa yang Anda butuhkan?" …), no vendor word | pass |
| OS dark: the guided screen stays on its light palette (OR1) | pass (by design) |
| Console: no error in any pass; walk server log: no ERROR | pass |

## 5. Guided Studio standard — section 10 checklist

| # | Item | P6b (request mode) |
|---|---|---|
| 1 | 5–8 steps, groups, last step "Check and …" | 4 steps (Required ×3, Finish), "Check and send" — below the standard's 5 on purpose: the handover's four |
| 2 | Rail status lines are live data | ✓ ("DEMO Seat Farmhand · DEMO OR6 Walk Team", "120,000,000 ₫", "1 discussion", "Ready to send" / "N things to finish") |
| 3 | Headings are questions, one lead line | ✓ |
| 4 | Choices with consequences are tiles, usual one tagged | ✓ (Why is it needed?, "New role" usual) |
| 5 | Side card 1 so far + readiness; side card 2 follows the step, real sums | ✓ (The request so far / Ready to send; budget check = `_read_budget`; What happens next = the server's list) |
| 6 | Drafts save themselves; any step reachable | kept in the browser tab (no server draft, §2 dev. 1), no Saved line; steps 2–4 open once step 1 passed |
| 7 | Last step lists issues with jumps, one primary | ✓ |
| 8 | Live record opens in the same screen, locked | n/a (a sent request is the hiring team's; the team head reads it on its page) |
| 9 | Empty, loading, error, narrow states | ✓ (refusals, 390 px) |
| 10 | Tokens, Lucide, no emoji, no gradients, one solid primary | ✓ (dark: OR1) |
| 11 | No code word, no vendor word, translatable | ✓ (S3) |
| 12 | Walked with the console open | ✓ (§4) |

## 6. Release

`WHO=ClaudeOPENROLE tools/release.sh normal pb_hiring,pb_learn pb_hiring,pb_learn`
at `4feb49f38` (the feature commit `abe272be1` + the docs commit; nothing else
had landed on `19.1`), Sunday 13 December 2026, 4:25 am Sydney — weekend, inside
the window. `/opt/deploy-notes.md`: no open START. `PENDING.md`: no other row.

Run `pbrel-20261212-172516-417`, **RESULT: OK**. Timings: backup 0 s (last
night's nightly, 21 h old, all five), stop 5 s, upgrades payobook 94 s,
payobook_template 73 s, p0clone 72 s, rize 76 s, sudima 73 s (all `errors=0`),
crons 67/45/54/97/95 before = after, warm 26 s; about 7 minutes in all.

| Database | pb_hiring | pb_learn |
|---|---|---|
| payobook | 19.0.2.38.0 | 19.0.20.13.45 |
| payobook_template | 19.0.2.38.0 | 19.0.20.13.45 |
| p0clone | 19.0.2.38.0 | 19.0.20.13.45 |
| rize | 19.0.2.38.0 | 19.0.20.13.45 |
| sudima | 19.0.2.38.0 | 19.0.20.13.45 |

Nothing created or changed by hand on rize or sudima.

Live check (payobook.com, `demo.hiringmanager` — heads "DEMO Sales Vietnam", no
hiring group — signed in through `/web/session/authenticate`): the board says
"Raise a hiring request" → the guided screen in four steps, "What role do you
need?", the department they run pre-chosen → Continue ×3 → "Ready to send your
request?" with the gaps listed and Send off → **Cancel the request** → back to
Hiring. Network: only `blank`, `request_check`, `budget_check` — **no
`send_request`**; database: no role made in the last 30 minutes. Console clean.

**Found on the live site (not caused by this phase): Ctrl+Enter does nothing in
the guided screens on payobook.com.** Something installed only there calls
`preventDefault()` on Ctrl+Enter before the shell's window listener sees it
(probe: the key reaches the document, the window listener gets it already
"prevented"). The same is true of the full Open a role screen (checked without
saving: step 1 with no name, Ctrl+Enter, no refusal shown). The Continue / Save
and continue buttons and Alt+↓ work; on the local copy Ctrl+Enter works. OR41.

## 7. New gotchas

OR36–OR41 added to `OPENROLE_LEDGER.md`.

## 8. Places that still describe the old screens (for P7)

| Where | What it says |
|---|---|
| `pb_learn/static/content/learn_content.json:30888` (station hiring, lesson tip) | "Run a team but are not on the hiring team? Your button reads Raise a hiring request, **and opens a four-part form instead**." (+ vi) — now the guided screen in four steps |
| `pb_learn/static/content/learn_content.json:10300` (intent `raisehire`, ~:10320) | "Your button reads Raise a hiring request." — still true; the intent's blocks teach the old five-field Open a role (P1-stale) |
| `pb_learn/static/content/learn_content.json:19688` (scenario `sc_hiring`, step `hi-raise`) | "Five things, and the role exists. For a team's manager the button reads Raise a hiring request." — the five things are P1-stale |
| `pb_learn/static/content/learn_content.json` screens `hiring_request` (~:23614, "Open a role in five fields…"), `raisehire` keys ~:24559, ~:24613 | the old dialog / request wording |
| `pb_learn/static/src/engine/screens.js` (~:3487-3535) and `fixture.js` (~:1838, ~:1877) | the replica draws the old Open a role dialog and the role page tabs without Offers |
| `pb_payroll_ai_insights/models/payroll_ai_engine.py:218-219` (the helper's description of the screens) | "Open a role (five things: name, department, country, seats, recruiter) … a team's manager outside the hiring team sees Raise a hiring request instead"; role page tabs "Board, Interviews, Details, Activity" |
| `pb_learn/static/src/anchors.json:1402` (`hi-raise` desc) | still true ("One button, two labels") |
| `pb_hiring/i18n/*.po` | the wizard's own entries ("Let’s shape your next hire.", "Budget & review", "Interview plan", "Responsibilities", "Create hiring request" …) are unused now; clean in P7 |

Also seen, for P7: P6's `removeFile(name)` gives the remove-file button the label "Use %s?" (its tooltip and screen-reader name) — it should say "Remove %s" (request mode uses "Take out %s").

## 9. Open questions for the owner

1. **"Send the request" hands the request to the hiring team; it is not yet "sent in" for sign-off.** As with the old pop-up, the team head then presses "Send it in" on the request's page (that press is their agreement, then the route's sign-off). Should "Send the request" also send it in, in one press? (It would change what happens after a request is raised — kept out of this phase by the parity rule.)
2. **One discussion is enough to send** (the old pop-up demanded three). Keep it so?
3. **A half-written request lives in that browser tab only** (no server draft). Enough, or should a team head be able to continue on another device (needs a stored draft hidden from every hiring list)?
4. **Ctrl+Enter on payobook.com** (§6): fix in the shared guided screen (listen in the capture phase) in P7, or find the live-only module that swallows it? It has been so since P1; buttons work.
5. The team head's budget check shows only within / over by / no budget — never what is left in the department. Should a department's own head see what is left in their own department?
