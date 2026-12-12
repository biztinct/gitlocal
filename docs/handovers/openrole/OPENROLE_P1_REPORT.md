# OPENROLE P1 — report (the studio, the three required steps, Check and open)

Built by Opus, 2026-12-12 (Saturday, Sydney release window open). Spec:
`OPENROLE_P1_HANDOVER.md`; rules `OPENROLE_LEDGER.md` (R1–R16). Worktree
`gitlocal-worktrees/openrole`, branch `openrole`, rebased on `origin/19.1`
(`22a2c63fa`).

`pb_hiring` 19.0.2.31.11 → **19.0.2.32.0**. No other module changed.

## 1. What was built

| File | What |
|---|---|
| `pb_hiring/models/role_studio.py` (new) | The three stored fields on `pb.hiring.requisition` (`pb_signoff_path`, `pb_outside_agreed_by_id`, `pb_outside_agreed_on`, all `copy=False`, nullable); the facade `pb.hiring.role.studio` (`blank`, `load`, `team_defaults`, `find_people`, `budget_check`, `save`, `checks`, `open`, `confirm_agreed`, `discard`), one gate `_gate()` = `pb.hiring._can_recruit()`, every role-taking method also `check_access` + company ∈ `env.companies` (+ `_require_recruit(req)` for writes); a `pb.hiring.get_requisition` extension adding `pb_signoff_confirm` for the role page |
| `pb_hiring/models/__init__.py` | imports `role_studio` after `staff_mail_f3` (after `countries_f2`, before `interview_lock`, which must stay last) |
| `pb_hiring/views/role_studio_action.xml` (new) | `action_pb_hiring_role_studio`, "Open a role", tag `pb_hiring_role_studio`, path `open-a-role` |
| `static/src/js/role_studio.js` (new) | client-action root `PbRoleStudio`: `useGuidedStudio` (G-1), one reactive state, Leave-policies save model (one save in flight, revision counter, `studio.state.saved`, refusal keeps the person on the step and focuses the field, rail `warn`), new role `saved="unsaved"` (G-3) + sessionStorage `pb_or_new:<company>:<user>`, `team_defaults` pre-fill of untouched fields only, budget check (250 ms `later` + latest-wins `ask` in try/catch, G-2), Open, done card, Cancel this set-up, Confirm the sign-off |
| `static/src/js/role_studio_steps.js` (new) | `StepRole`, `StepSignoff`, `StepTeam`, `StepCheck`, `RoleSoFar` (side card 1), `RoleExample` (side card 2), `OrPeople` (type-a-name people picker, combobox + listbox, keyboard) — one `api` object, each component `useState(api.state)` |
| `static/src/js/role_studio_words.js` (new) | step list + every code-side word as `_t` getters |
| `static/src/xml/role_studio.xml`, `static/src/scss/role_studio.scss` (new) | templates; own prefix `pbor-` (grepped free), no `pbgs-` selector, no bare `min()/max()` |
| `static/src/xml/hiring_board.xml`, `js/hiring_board.js`, `js/hiring_requests_p3.js`, `xml/hiring_requests_p3.xml`, `xml/hiring_board_p1.xml` (edits) | doors: "Open a role" / "Open the first role" → the studio (`data-coach="hi-raise"` kept); quick dialog removed (`startOpenRole`/`saveOpenRole` + its template; `_act_new_role` kept); role page: ONE primary "Continue set-up" on a role being set up (Publish to… turns ghost there), the role page's Next box says "Being set up. Finish it and open it" with a ghost Continue set-up; the board's Next line for a role being set up says Continue set-up; "Confirm the sign-off" for a talent lead |
| `static/src/js/hiring_palette.js` | ⌘K row `hiring_open_role` "Open a role", seq **4030**, hiring groups, keywords new role / vacancy / hire |
| `__manifest__.py` | version, data file, five asset lines after the board files |
| `i18n/vi_VN.po`, `i18n/id_ID.po` | vi: 193 entries appended, 30 extended; id: 212 appended, 11 extended (flag / occurrence lines added to existing blocks; field, selection and action `#: model:` lines). Appended as text (script), never `polib.save()` |
| `tests/test_role_studio.py`, `tests/test_role_studio_static.py` (new), `tests/__init__.py`, `tests/test_hiring.py` (R16 gates) | tag `openrole_p1`; the role-studio files joined the adjacent-strings, reserved-`t-as`, icon, no-"Odoo" and bracketed-plural gates |

### "Mark the request agreed" — the seam used

`_request_write('agreed')` then `_after_approval_transition('agreed')` — exactly
`_request_agree()`'s no-route branch (`requests_p3.py`). The first is the one
sanctioned write of `request_state` (R7) and, through `hooks_p8.py`'s override,
fires `request_agreed` once; the second runs `_on_request_agreed` (stamps
`agreed_on`, the standard "The request is agreed" note, and the recruiter's
"request agreed" mail when hiring emails are on). Then ONE extra timeline
note naming who chose what ("No sign-off needed: a replacement. Recorded by
X." / "Already agreed by Y on <date>. Recorded by X."). Result:
`request_is_agreed`, `agreed_on` set, `_offer_block_reason() == ''` (tests 14, 16).

## 2. Deviations from the handover (and why)

1. **Role page and its Next box were edited** (`hiring_board_p1.xml`, `roleNext` in `hiring_requests_p3.js`) — not listed in §3.1. Needed for "the role page shows ONE primary Continue set-up": the header's Publish to… is ghost on a role being set up, and the Next box's own Publish primary became ghost with a ghost Continue set-up beside it.
2. **A "Confirm the sign-off" door on the role page** (+ `pb_signoff_confirm` in `get_requisition`). The studio only opens roles being set up, but the talent lead's to-do is created AT Open, when the role is already open — so the button "on this step" alone could never be reached for the normal case. The step-2 button exists too (draft still being set up).
3. **A role whose request is already under way** (made by an older door, e.g. Ask a manager) shows a read-only card on step 2 ("The request is already under way · <status>") and Check needs no sign-off choice for it; Open does not touch the request. The handover did not cover such drafts.
4. **The board's Next line** for a role being set up with no request now says "Being set up. Finish it and open it · Continue set-up" (was "Publish it… · Ask a manager"); the fallback "Open it for candidates…" line keeps its words but its button is Continue set-up (was Publish). "Not approved" and "Waiting on X · Remind now" are unchanged.
5. **The empty board's sentence** "Open a role in five fields…" (the retired dialog) now reads "Open a role in a few steps, then publish it and meet candidates. The hiring request only has to be agreed before an offer is sent." (new vi/id entries; the old entry left in the catalogues).
6. **Dark mode: the studio stays on the light palette** (ledger OR1). The shell paints choice tiles `white` by rule and the dark example card from a token the Hiring dark palette turns light, so the Hiring dark tokens cannot be put on a shell screen without a shell change. The board and role page around it stay dark. Same as every other guided screen today.
7. **Kind of role tiles keep the system's own labels** (Tech, Non-tech, Operations, Go-to-market, Other) as titles, with a plain line under each. Renaming "Non-tech" / "Go-to-market" would change words the Details tab and scorecards also show — left for P6's label renames. Role-type tiles use short new titles (New role / One more / Replacement / Quiet replacement) with the system label as the line.
8. **"Hiring team" counts as done only after it was looked at** (or the draft was reopened): its fields arrive pre-filled, and a tick on a step never seen read wrong in the walk.
9. **The talent lead line "X, the talent lead, is told." is left out when the talent lead is the person opening it.**
10. **Server clone = copy of p0clone** (`ops/claude_clone.sh`, whose source database is fixed), not "last night's rize backup". It carries the same stored-field and upgrade check on the server's own (June) core.
11. **Commit trailer** is `Co-Authored-By: Claude Opus 5.5` (the build agent's own attribution) rather than R10's "Claude Fable 5.2".
12. "Who can apply" is a select under "More", not tiles (one optional fold; tiles would add a fifth card to step 1).
13. The step-2 budget card shows the product's own note text from `_read_budget` ("No expected figure yet…") whenever the cost is empty, whatever the sign-off choice — the same sums and words as the product (GS-15), even where the wording fits the "ask" path best.
14. The vi/id catalogues keep one now-unused entry ("Nobody") written before a late fix.

## 3. Tests

### 3.1 Numbered cases (`tests/test_role_studio.py`, `P3Case`, tag `openrole_p1`)

| # | Case | Result |
|---|---|---|
| 1 | blank: options, defaults, usual countries first; plain employee refused | pass |
| 2 | no title / no department → refusal on `role`, nothing created | pass |
| 3 | first save makes ONE draft (setup/none, stages + form, dept's company) | pass |
| 4 | create sends no mail and makes no to-do (lead names another recruiter; rule recruiter) | pass |
| 5 | hiring manager = department manager; chosen one wins | pass |
| 6 | whitelist: state, request_state, budget_confirmed, request_token ignored | pass |
| 7 | open role: save refused (`moved`), load returns `moved` | pass |
| 8 | hiring paused → refusal on `role` (pb_org_structure installed locally and on the clone) | pass |
| 9 | team_defaults = country rule's recruiter + lead, saves nothing | pass |
| 10 | budget check within / over / other currency = `_read_budget`, writes nothing | pass |
| 11 | Ask the manager → asked, open, ONE ask mail, asked employee set | pass |
| 12 | I have the figures → sent in, ≥1 interview step, open | pass |
| 13 | missing figures listed with their steps; Open refused, nothing changed | pass |
| 14 | No sign-off needed (replacement) → agreed, no offer block, one note | pass |
| 15 | No sign-off for a new seat refused by save AND by open | pass |
| 16 | Already agreed: lead agrees at once; recruiter → one to-do per lead; confirm_agreed recruiter refused, lead agrees; future date refused | pass |
| 17 | Open twice → second ok, no new mail/to-do/note | pass |
| 18 | after Open: job, opened_on, told once (`pb_told`) | pass |
| 19 | Cancel a clean draft closes it; an asked draft is refused | pass |
| 20 | stranger cannot load or save a draft | pass |
| 21 | old doors: `_act_new_role` unchanged; role page flag | pass |

**21 of 21 passed** (plus `TestOpenARole` in `recruit_p3`, unchanged, passing).

### 3.2 Static (S1–S8, `tests/test_role_studio_static.py`)

S1 no vendor word / no emoji · S2 every icon name exists · S3 exact `_t` import + literal first argument · S4 every new string has vi_VN and id_ID entries (module line, the right `odoo-javascript`/`odoo-python` flag, a `code:addons/pb_hiring/` occurrence, non-empty msgstr, no "odoo"; plus the vi selection label of `pb_signoff_path` is translated) · S5 action tag in JS and XML, action path/name · S6 no `pbgs-` selector, no bare `min()/max()` · S7 `hi-raise`, `hi-wizard`, `hi-askform` anchors present, quick dialog gone · S8 new files in the manifest, version, and in the named source gates — **8 of 8 passed**.

### 3.3 Runs

Final code (the two commits, `git archive` of HEAD), each tag on its own fresh copy of `or_base`:

| Tag | Result |
|---|---|
| `openrole_p1` | **29 of 29** (21 numbered + 8 static) |
| `recruit_p3` | 35 of 35 |
| `recruit_p1` | 19 of 19 |
| `rfit_f1` | 30 of 30 |
| `rfit_f2` | 18 of 18 |
| `rfit_f3` | 14 of 14 |
| `rfit_f4` | 5 of 5 |
| whole `/pb_hiring` | 11 failed + 4 errors of 637 — the same 15 as before (§3.4) |
| server clone (`claude_clone`, June core) `openrole_p1,recruit_p3` | **64 of 64** |
| after rebase on `origin/19.1` (LEAVESETUP P1 landed in between), `openrole_p1,recruit_p3` | **64 of 64** |

### 3.4 Baseline (R12) — same DB copy, old code vs new code

Base: local copy `or_base` (from `tf2_p7_walk`, every module upgraded to `origin/19.1` code). Old code = `git archive` of the base commit; new = this phase.

| Run | Tests | Failed + errors |
|---|---|---|
| old code | 608 | 11 + 4 |
| new code | 637 (+29 new) | 11 + 4 — **identical list** (`diff` empty) |

The 15 pre-existing ones: TestA3SourceGates (icon MAPS; two offer letters), TestRecruitForms.test_20 (icons), TestRecruitPrivacy 02/02b/08, TestRecruitPrivacyFiles.test_02, TestClientReview.test_hiring_only_cannot_read_access_directory, TestRecruitInterviewsP5.test_07b, TestRecruitJoining.test_11, TestRegistersP9 06/08, TestTheCover.test_t7, TestTheOffer t4 ×2. None touches this phase.

## 4. Browser walk (headless Chrome, local copy `or_t1`; then the server clone)

The DevTools Chrome profile was locked by another session; not killed. Walk ran
in headless Google Chrome through `playwright-core` (ledger OR7). Logins: DEMO
recruiter, DEMO talent lead, DEMO vi and id recruiters (local copy only).
Screenshots read, then deleted.

| Check | Result |
|---|---|
| Board "Open a role" door → studio, URL `/bizapp/open-a-role?step=role` | pass |
| Step 1 refusal (Save and continue with nothing typed): amber band + field error "Give the role a name." | pass (after fix OR2) |
| Department/country → hiring manager, recruiter, kind "Usual choice", talent lead line pre-filled | pass |
| Path **Ask the manager** → Open → done card "… is open", "The request: Waiting on Tran Minh Huy" | pass |
| Path **I have the figures** (cost 120,000,000 ₫, needed by, needs) → budget card "Within budget · 450,000,000 ₫ left" → Open → "Sent in" | pass |
| Path **Already agreed** as recruiter → Open → request stays "No request yet", to-do for the talent lead; talent lead's role page shows **Confirm the sign-off** → "Request agreed" | pass |
| Path **Already agreed** as talent lead → Open → "Request agreed" | pass |
| Path **No sign-off needed** (replacement) → Open → "Request agreed"; tile disabled with its line for a new seat | pass |
| Step 2 refusal: agreed date in the future → band on step 2, rail warns | pass |
| Step 3: recruiter cleared → Check shows "Nobody recruits it yet · Go to step 3"; jumps work | pass |
| Leave mid-way (Back to Hiring) → board Next "Continue set-up" → lands on the first unfinished step (Budget and sign-off) | pass |
| Role page of a draft: exactly one primary, "Continue set-up" (light and dark) | pass |
| Cancel this set-up → confirm dialog (Keep setting up is the safe default) → back to Hiring, role closed | pass |
| Widths 1440 / 1180 / 820 / 390: no sideways scroll on any of the four steps | pass |
| OS dark: board/role page dark, studio light and readable (OR1) | pass (by design) |
| vi_VN and id_ID: every heading, rail line, side card, dialog in the language (1440 and vi 390) | pass |
| Keyboard: Tab order through step 1; Ctrl+Enter = Save and continue; Alt+↓ / Alt+↑; people picker ArrowDown + Enter | pass |
| Console: no error from this screen; the only console errors were `/web/image/website/1/logo` and `/favicon` 500s (files missing from the copies' filestore, pre-existing, not this module) | pass |
| Server clone (p0clone copy, June core): upgrade 0 ERROR, the three columns exist, `pb_hiring` 19.0.2.32.0; tags `openrole_p1,recruit_p3` **64 of 64**; studio walked as admin: step 1 → save → step 2 budget card ($ currency) → Check rows → Cancel this set-up | pass |

## 5. Guided Studio standard — section 10 checklist

| # | Item | P1 |
|---|---|---|
| 1 | 5–8 steps, groups, last step "Check and …" | 4 of the planned 9 (P1 scope); Required / Finish; "Check and open" ✓ |
| 2 | Rail status lines are live data | ✓ ("DEMO Agro Operator · Vietnam Operation · 2 seats", "Ask Tran Minh Huy", "DEMO Rita Recruiter recruits", "1 thing to finish") |
| 3 | Headings are questions, one lead line | ✓ |
| 4 | Choices with consequences are tiles, usual one tagged | ✓ (why, kind, sign-off; country is a select with usual countries first) |
| 5 | Side card 1 so far + readiness; side card 2 follows the step, real sums | ✓ (budget check = `_read_budget` on an unsaved record; "When you open it" = the server's numbered list) |
| 6 | Drafts save themselves; Saved shown; any step reachable | ✓ save on leave; steps 2–4 locked only until step 1 is saved (Leave-policies precedent) |
| 7 | Last step lists issues with jumps, one primary | ✓ ("What changes" not applicable — new role) |
| 8 | Live record opens in the same screen, locked | not in P1 (edit mode is P6; an open role goes to its page) |
| 9 | Empty, loading, error, narrow states | ✓ (skeleton, "could not be opened · Try again", denied sentence, 390 px) |
| 10 | Tokens, Lucide, no emoji, no gradients, one solid primary | ✓ (dark: OR1) |
| 11 | No code word, no "Odoo", translatable | ✓ (S1, S4) |
| 12 | Walked with the console open | ✓ (§4) |

## 6. Release

`WHO=ClaudeOPENROLE tools/release.sh risky pb_hiring pb_hiring` at `2a5e895f0`
(Saturday 12 December 2026, 6:47 pm Sydney — weekend, inside the window).
`/opt/deploy-notes.md` showed no release in progress; `PENDING.md` had no other
row (Codex had already released the two Groupings rows that morning; LEAVESETUP
P1 released at 6:23 pm and was rebased under this phase).

Run `pbrel-20261212-074728-74641`, **RESULT: OK**. Timings: backup 0 s (nightly
2026-12-11, 12 h old, all five), stop 5 s, upgrades payobook 27 s,
payobook_template 23 s, p0clone 23 s, rize 25 s, sudima 23 s (all `errors=0`),
crons 67/45/54/97/95 before = after, warm 28 s; about 150 s down.

| Database | pb_hiring |
|---|---|
| payobook | 19.0.2.32.0 |
| payobook_template | 19.0.2.32.0 |
| p0clone | 19.0.2.32.0 |
| rize | 19.0.2.32.0 |
| sudima | 19.0.2.32.0 |

Live check (payobook.com, `demo.recruiter`, signed in through
`/web/session/authenticate` because the login form has reCAPTCHA): Hiring › Open
a role → "What role are you opening?" → title "DEMO Studio check", first
department → Save and continue → saved as draft 1026 → Check and open → Cancel
this set-up → confirm. Database: role 1026 `closed`, request `none`, closing
note "Set-up was cancelled.", no to-do. Console clean. (The page URL had not
yet changed three seconds after the confirm; on the local copy the same press
returned to Hiring.) Nothing was created or changed by hand on rize or sudima.

## 7. New gotchas

OR1–OR8 added to `OPENROLE_LEDGER.md`.

## 8. Open questions for the designer / owner

1. **Dark mode for guided screens.** The studio stays light inside the dark Hiring area (OR1). A shell-level dark palette (tiles on the card colour, a fixed dark example card) would fix every guided screen at once — a `pb_guided_studio` change for a later phase.
2. **"Non-tech" and "Go-to-market"** are still the kind-of-role names on the tiles (system labels). Rename in P6 with the other label renames?
3. **Confirming an "Already agreed" sign-off** happens from the role page (button "Confirm the sign-off" for talent leads) as well as from step 2 while the role is being set up. Keep it on the role page in P6's slimmer page?
4. The old empty-board sentence and the old dialog's catalogue entries are left in the `.po` files (harmless); clean in P7.
