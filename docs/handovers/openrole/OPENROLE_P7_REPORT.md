# OPENROLE P7 — report (lessons and helper text, loose ends, languages, close-out)

Built by Opus, 2026-12-13 (Sunday, Sydney release window open). Spec:
`OPENROLE_P7_HANDOVER.md` (its §9 addendum wins); rules `OPENROLE_LEDGER.md`
(R1–R16, OR1–OR41) and the Learn ledgers (`LEARN_REFRESH_LEDGER.md`,
`PBLEARN_LEDGER.md`, `LEARNOS_LEDGER.md`). Worktree
`gitlocal-worktrees/openrole`, branch `openrole`, on `origin/19.1`
(`0aa4996b1`, the P7 handover).

| Module | Before | After |
|---|---|---|
| pb_hiring | 19.0.2.38.0 | **19.0.2.39.0** (a translation-only migration, no stored field) |
| pb_learn | 19.0.20.13.45 | **19.0.20.13.46** |
| pb_payroll_ai_insights | 19.0.3.14.9 | **19.0.3.14.10** |
| pb_guided_studio | 19.0.1.9.4 | **19.0.1.9.5** |

Tier `normal` (no stored field). Commits `987bdaf1e` (feature), `3dd6521a9`
(L39 kept at ten steps), then the docs commits.

## 1. What was built

### 1.1 Lessons follow the screens (pb_learn; source `docs/tutorial_poc/author/`, regenerated)

| Where | Now |
|---|---|
| L16 "Open a role, and get its request agreed" (9 steps, ids unchanged) | steps 1–4 unchanged (numbers, four steps, Next line, request label); step 5 **Press Open a role** → "the guided set-up: nine steps in three groups", nothing made until step 1 is left, nobody emailed until Open, the team head's **Raise a hiring request** = the same screen in four steps; step 6 **What role are you opening?** (the step-1 fields, Save and continue → "Being set up" + Continue set-up); step 7 **Nine steps, in three groups** (Required / From the kind of role / Finish, Open with the usual set-up); step 8 **Four ways its cost is agreed** (Ask the manager · I have the figures · Already agreed · No sign-off needed — replacements only; Confirm the sign-off); step 9 **When you open it, one thing waits** (the side card, the one rule, Open and publish). Goal rewritten; quiz unchanged (still true) |
| L39 (role page, 10 steps) | new step 2 **Edit the set-up, on the same screen** (open roles change straight away, locks say why, Summary with Close this role / Open it again; the five tabs, Offers holds the offer work, Activity keeps every move and note) on the new product anchor `hb-editsetup`; the Joining panel and Confirm they joined folded into one step so the lesson stays at ten (pb_learn allows 5–10) |
| L40 (Hiring set-up) | step 3 teaches **stage templates** (Standard is the fallback, one per kind of role, carries format / length / scorecard, Add a template, only the talent lead changes templates); goal and quiz say template |
| station `hiring`, screens `hiring_request` / `hiringsetup`, intent `raisehire`, walkthrough `sc_hiring` | desc / search / blurbs / intent steps rewritten; `sc_hiring` Try: step 1 → rail → sign-off → When you open it → Save and continue (guarded); Watch step "Where a role starts" names the nine steps |
| practice replica (`practice-data.js` `hiring.studio`, `screens.js hiring_request()`) | the set-up's step 1 + its rail (nine lines, three groups, the real rail lines) + "The role so far" + "When you open it", Save and continue; product words and vi catalogue; the old five-field box and the Ask dialog are gone. Role page replica: tabs Board · Interviews · **Offers** · Details · Activity, **Edit the set-up** in the header. Hiring set-up replica: Standard + the three starter templates, **Add a template** |
| anchors | product: `hb-editsetup` added, `hb-tabs` desc, `hi-raise` desc, `hi-askform` **reserved** (no longer taught); practice: `rep-hi-rail`, `rep-hi-signoff`, `rep-hi-next` added, `rep-hi-route`, `rep-hi-rule`, `rep-hi-send` retired; `contract.json` expects `hb-editsetup` in the role-page template |

The generator no longer wipes `pb_learn/i18n/vi_VN.po` (LR1 is fixed upstream —
it merges): 171 entries before and after, checked.

### 1.2 The helper (pb_payroll_ai_insights)

`ONBOARDING_SYSTEM_PROMPT`'s two Hiring lines now describe: Hiring › Overview;
the nine steps and three groups; "Being set up" / "Continue set-up"; Open with
the usual set-up; Open the role / Open and publish; the four sign-off choices;
stage templates (talent lead) carrying the interview plan, never people;
booking fills from the role's set-up; the team head's four-step request,
"Send the request", then "Send it in myself"; the five role tabs; Edit the
set-up, locks, Summary, Close this role / Open it again. Routing unchanged.
New test 18b (prompt words; "How do I open a role?" and "How do I raise a
hiring request?" → `sc_hiring`). `pb_payai_actions` read only — nothing named a
retired screen.

### 1.3 Loose ends (pb_hiring)

| # | What |
|---|---|
| 1 | **The role's notes on the Activity tab.** `_role_notes(req)` (`board_p1.py`): every message on the role that has words (close, open again, sign-off, request trail, comments), newest first, author + date + text (markup stripped), at most 50, read-only, user-notifications and wordless tracking changes left out; named sudo read behind `get_requisition`'s own gate (the same people who see the tab's moves). `hiring_board_p1.xml`: a "Notes on this role" panel above "Moves on the board"; the empty state only when both are empty; narrow-screen wrap |
| 2 | **Catalogue tidy:** 60 Vietnamese entries removed whose words exist in the code at `a52631b55` (before OPENROLE) and nowhere now (the quick dialog, the 4-step pop-up, the old empty board, the old Details-tab sentences; list in `tests/test_role_studio_p7.py` `RETIRED_MSGIDS`). Kept although unused by pb_hiring: "Responsibilities", "Requested by", "Choose department", "Open the record" (other modules' screens use the same words — global JS translations). Indonesian had none to remove |
| 3 | **"Standard" in Indonesian:** `_ensure_standard` writes vi + id names; migration `19.0.2.39.0/post-10_standard_id.py` fills "Standar" where the row still has only the English. **Kinds of role:** "Tech", "Operations", "Other" translated as selection labels (requisition, template, scorecard) in vi and id; "Non-tech" and "Go-to-market" left exactly as they were |
| 4 | **The schedule sheet's people search:** typing a name asks `pb.hiring.role.studio.interview_people` (250 ms after typing; the newest answer wins; the found people join the sheet's list so their names show once picked). The method is now gated as the sheet itself (`_require_recruit(role)`), so someone standing in searches only on the roles they cover |
| 6 | **Ctrl+Enter** — see §1.4 |
| 7 | **Remove-file label** — nothing to fix: `removeFile()` has said "Remove %s" since P6; the walk reads "Remove DEMO-or7-jd.pdf", "Gỡ …", "Hapus …" (OR47). P7 S5 pins it |
| 8 | The three pre-existing `pb_learn` anchor-lint failures (`gr-forms` in pb_govt_reports, stray anchors in other modules, unreferenced `pe-doc-*`) — left, listed in the close-out |

### 1.4 Ctrl+Enter on the live server (addendum item 6)

Reproduced on payobook.com read-only (headless Chrome, step 1 empty, nothing
saved): a `preventDefault` trace on the live page pointed at the web client's
hotkey service (`hotkey_service.js onKeydown`, the branch that clears the
hotkey overlays). On macOS that service treats **Control alone** as its
overlay key; the server's core web build (odoo-server `db2cd8c1`, June 2026)
marks the overlays shown even when nothing is overlaid, then cancels the next
key — Enter — while clearing them. So it is **not payobook-only**: every
database on that server, Mac + Control (Cmd+Enter always worked). The local
copy's newer core returns early when nothing is overlaid, which is why it never
reproduced locally. Not ours to change (core), so the fix is in the shared
shell (`pb_guided_studio`): Ctrl/Cmd+Enter is taken on the **document** on its
way up — after the screen's own controls (one that answers Ctrl+Enter itself
still prevents it and wins) and before the hotkey service on `window`; screens
that listen in the capture phase (Add employee) are unchanged. **Proof on the
server's own core:** Claude's clone (`claude_clone`, p0clone copy, this
commit): Control+Enter and Meta+Enter on an empty step 1 both showed the
refusal; the bundle has the core quirk and the new listener. Clone dropped
(deploy notes START/DONE). Regression: Grouping set-up and Leave set-up react
to Ctrl+Enter locally; Add employee untouched (capture). OR42.

### 1.5 Language pass (vi_VN, id_ID)

Walked every OPENROLE screen in both languages (`walk/p7lang.js`): the guided
screen new / set-up (all nine steps) / live (all nine) / closed Summary /
request mode (four steps), the board as recruiter and as team head, the role
page's five tabs on two roles, Hiring set-up's template section, the advert
dialog; every visible text, title, placeholder and screen-reader label compared
with the English words of pb_hiring and the shell.

| | Found | Fixed in the catalogues | Left, and why |
|---|---|---|---|
| vi_VN | 25 | 1 ("Advertise your roles") | 24: company data or brand 8 (country names, "CV", "LinkedIn", the advert's own headings, three stored notes); owner-pending 2 ("Non-tech", "Go-to-market"); seeded scorecard names 3; labels the code reads raw from selections 11 (OR43) |
| id_ID | 188 | 157 (163 entries added, 10 extended with their flags / `#: model:` lines) | 31: data or brand 10; owner-pending 2; scorecard names 3; raw selection labels 16 (OR43) |

The raw labels: the board's role-status filter (Being set up, Open for
candidates, Filled, Closed), Details (role type, interview kind, budget
status, sharing defaults), Offers (Being prepared, Being checked, Waiting to
hear, Agreed, Declined), the publishing panel (Not posted yet). Their database
translations exist (vi) or now exist (id); 13 code places read
`dict(field.selection)` and bypass them — an engineering fix, not a catalogue
one (owner question 22 in the close-out).

## 2. Deviations from the handover (and why)

1. **L39 kept at ten steps** by folding "Joining" and "Confirm they joined" into one step — "Edit the set-up" is a new step 2; pb_learn's rule is 5–10 steps a lesson (`test_refresh_paths` test_02 failed at eleven in the first full run, fixed in `3dd6521a9`). `rep-hb-confirm` stays (used by `sc_hiringrole`).
2. **No anchors on the guided screen itself** (rail, footer primary). No lesson or walkthrough points at the real screen — lessons draw the practice copy with `rep-*` anchors, and the Watch walkthrough stops at `hi-raise` — so `data-coach` there would be unreferenced (the lint asks such anchors to be "reserved"). Only `hb-editsetup` was laid, because L39 teaches it.
3. **The Ask a manager window is no longer taught in L16** (asking the manager is step 2's first choice); `hi-askform` stays in the product and is marked `reserved`; the practice board's "Ask a manager for a request" button is now a quiet button.
4. **Language pass bounded to the OPENROLE screens** (§1.5). 27 labels that the code reads raw from selections cannot be fixed by a catalogue and were not changed in code (13 places, all pre-existing); reported (OR43, close-out question 22).
5. **Indonesian for Details / Offers / the board** went beyond the studio itself: they are on the role page OPENROLE re-homed, and 157 of 188 English words there were plain catalogue gaps.
6. **`interview_people` is now gated with `_require_recruit(role)`** (was `_gate()` + read access only). The handover asked for "the same gate as the sheet"; for anyone in a hiring group nothing changes; a cover-only user may search only on roles they cover (as they may only arrange on those).
7. **Item 7 (remove-file label) needed no change** — the code and the live label were already right (OR47).
8. **Item 6 fixed in the shared shell, not "at the cause"** — the cause is the core web build on the server (not ours). Reproduced live read-only, fix proven on the server clone with the same core, as the addendum requires.
9. Helper: verified by the engine's unit test only — the local copy has no AI helper configured, and no customer data was sent to any outside service.
10. Commit trailer `Co-Authored-By: Claude Opus 5.5` (this agent's own attribution), as in P1–P6b.

## 3. Tests

### 3.1 Numbered cases (`pb_hiring/tests/test_role_studio_p7.py`, `P3Case`, tag `openrole_p7`)

| # | Case | Result |
|---|---|---|
| 1 | a talent lead confirms an "Already agreed" sign-off, then closes the role: the role's payload carries both notes, newest first, author and date, no markup; someone who cannot open the role is refused (AccessError) | pass |
| 1b | a wordless message is left out; an HTML comment arrives as words | pass |
| 2 | 650 DEMO employees: the sheet list holds ≤ 600 and lacks the 640th; `interview_people(role, "person 639")` finds exactly him; capped at 20; a team head and a plain employee are refused; the board JS calls it, the input calls `onPanelQuery`, the gate is `_require_recruit(req)` | pass |
| 3 | a new company's Standard template is "Standar" in Indonesian; the migration fills a row still in English and leaves a typed name alone | pass |
| S1 | none of the 60 retired msgids is in either catalogue or in the module's code | pass |
| S2 | Tech / Operations / Other carry the three selection lines in vi and id; Non-tech / Go-to-market carry none | pass |
| S3 | no vendor word in the files OPENROLE touched (studio, board, role page, set-up, shell, replica, fixture, lesson content, both catalogues' msgstr, the helper's Hiring lines) | pass |
| S4 | the shell's document listener for Ctrl/Cmd+Enter comes before the window listener, stops the key, skips capture screens and the in-page question; shell ≥ 19.0.1.9.5 | pass |
| S5 | the remove-file label is "Remove %s" | pass |
| S6 | registry: `hb-editsetup` in the role page, `hi-askform` reserved, the five `rep-hi-*` anchors drawn, three retired; content has no five-field wording and has the new words (en + vi); fixture tabs include Offers; versions | pass |
| S7 | "Notes on this role" / "Moves on the board" in both catalogues, flagged for the browser | pass |

**11 of 11** in `openrole_p7`.

### 3.2 Runs

Base: local copy `or7_base` = `or6b_base` upgraded to the released P6b code
(`0aa4996b1`). Each run on its own fresh copy of that base, the four modules
upgraded, then `--test-tags /pb_hiring,/pb_learn,/pb_payroll_ai_insights,/pb_guided_studio`.

| Tag | Old code | New code |
|---|---|---|
| openrole_p1 | 29 of 29 | 29 of 29 |
| openrole_p2 | 23 of 23 | 23 of 23 |
| openrole_p3 | 22 of 22 | 22 of 22 |
| openrole_p4 | 22 of 22 | 22 of 22 |
| openrole_p5 | 23 of 23 | 23 of 23 |
| openrole_p6 | 17 of 17 | 17 of 17 |
| openrole_p6b | 18 of 18 | 18 of 18 |
| **openrole_p7** | — | **11 of 11** |
| recruit_p1 / recruit_p3 | 19 of 19 / 40 of 40 | 19 of 19 / 40 of 40 |
| rfit_f1 … f4 | 30 / 18 / 14 / 5, all pass | the same |
| helper `TestActionEnvelope` | 22 of 22 | **23 of 23** (+18b) |

Authoring gates (`docs/tutorial_poc/author/tools`): `gen_learn_data.py --check`
clean; `check_contract.py` the same four pre-existing failures as before
(payai-opens-lessons, c1-cockpit-anchors, explorer-explains-why,
govt-reports-coming-soon-is-an-install), anchor-lint ✓; `simulate_resolver.py`
the same four pre-existing misses; `jargon.py`, `test_scenario_rules.py`,
`test_step_shape.py`, `test_plainwords_p2b.py` clean.

### 3.3 Baseline (R12) — same copy, old code vs new code

| Module | Old code (`0aa4996b1`) | New code (`3dd6521a9`) |
|---|---|---|
| pb_hiring | 749 of 762 | 760 of 773 (+11 `openrole_p7`) |
| pb_learn | 445 of 464 | 445 of 464 |
| pb_payroll_ai_insights | 143 of 146 | 144 of 147 (+18b) |
| pb_guided_studio | 14 of 15 | 14 of 15 |
| **All four** | **1,387 tests, 30 failed + 6 errors** | **1,399 tests, 30 failed + 6 errors — the identical list** |

Every OPENROLE tag passes in full: openrole_p1 29/29 · p2 23/23 · p3 22/22 ·
p4 22/22 · p5 23/23 · p6 17/17 · p6b 18/18 · p7 11/11; recruit_p1 19/19,
recruit_p3 40/40, rfit_f1–f4 30/18/14/5 all pass. The first new-code run had
one extra failure (`TestRefreshPaths.test_02`: L39 at eleven steps); fixed in
`3dd6521a9` and the whole suite re-run on a fresh copy (the numbers above).

## 4. Browser walk

Headless Google Chrome through `playwright-core` (OR7); local copy `or7_walk`
(P6b's walk copy upgraded to this code, +650 DEMO employees in company 1).
Scripts `walk/p7learn.js`, `walk/p7hire.js`, `walk/p7lang.js`, `walk/p7other.js`,
`walk/p7file2.js`, `walk/p7clone.js`. Screenshots read, then deleted.

| Check | Result |
|---|---|
| L16 in English and Vietnamese: nine steps, every anchor drawn in the practice screen, to the quiz, right answer accepted; no five-field wording | pass |
| The practice set-up: rail of nine lines under Required / From the kind of role / Finish, real rail lines, Save and continue; side cards (en + vi) | pass |
| L39 (en + vi): ten steps, every anchor drawn, "Edit the set-up" taught, to the quiz; practice role page tabs Board · Interviews · Offers · Details · Activity | pass |
| L40 (en + vi): to the quiz; the templates step | pass |
| `sc_hiring` Try over the practice board; Watch on the real board reaches its `hi-raise` step ("It opens a guided set-up of nine steps…") | pass |
| Activity tab on a closed role (talent lead): "Notes on this role" with 13 notes, newest "Closed. DEMO the team found someone inside · by DEMO Tara Talentlead", above the board moves; 1440 / 1180 / 820 / 390 and dark; no sideways scroll; heading in vi and id | pass |
| Schedule sheet (recruiter, 685 people in the company): typing "person 639" makes one server call and shows DEMO Or7 Person 639; picked, the chip shows the name; emptying the box shows the sheet's own list (40) | pass |
| Ctrl+Enter and Cmd+Enter on an empty step 1 → "Give the role a name."; Ctrl+Enter in request mode (team head) → the same; Grouping set-up and Leave set-up still react | pass |
| Remove-file button: "Remove DEMO-or7-jd.pdf" / "Gỡ …" / "Hapus …", removing it puts the picker back | pass |
| Language pass (§1.5), both languages | done |
| Server clone: Ctrl+Enter / Cmd+Enter on the server's core build (§1.4) | pass |
| Console: no error in any pass | pass |
| Helper "How do I open a role?" / "How do I raise a hiring request?" | not configured on the local copy → engine unit test 18b (pass) |

## 5. Guided Studio standard — section 10 checklist

No new step or screen in P7. The shell change keeps every default (a
capture-phase screen behaves as before); item 12 (walked with the console
open) — §4.

## 6. Release

`WHO=ClaudeOPENROLE tools/release.sh normal pb_hiring,pb_learn,pb_payroll_ai_insights,pb_guided_studio pb_hiring,pb_learn,pb_payroll_ai_insights,pb_guided_studio`
at `4f06cb4e0` (pushed to `origin/19.1` first; nothing else had landed),
Sunday 13 December 2026, 6:31 am Sydney — weekend, inside the window.
`/opt/deploy-notes.md`: no open START (Claude's clone already dropped).
`PENDING.md`: no other row.

Run `pbrel-20261212-193150-73246`, **RESULT: OK**. Backup: last night's
nightly (0 h old, all five). Stop 17 s; upgrades payobook 116 s,
payobook_template 86 s, p0clone 86 s, rize 91 s, sudima 86 s (all `errors=0`);
crons before = after on every database; warm 22 s; **495 s down** (8 min
15 s), 509 s in all.

| Database | pb_hiring | pb_learn | pb_payroll_ai_insights | pb_guided_studio |
|---|---|---|---|---|
| payobook | 19.0.2.39.0 | 19.0.20.13.46 | 19.0.3.14.10 | 19.0.1.9.5 |
| payobook_template | 19.0.2.39.0 | 19.0.20.13.46 | 19.0.3.14.10 | 19.0.1.9.5 |
| p0clone | 19.0.2.39.0 | 19.0.20.13.46 | 19.0.3.14.10 | 19.0.1.9.5 |
| rize | 19.0.2.39.0 | 19.0.20.13.46 | 19.0.3.14.10 | 19.0.1.9.5 |
| sudima | 19.0.2.39.0 | 19.0.20.13.46 | 19.0.3.14.10 | 19.0.1.9.5 |

Nothing created or changed by hand on rize or sudima; abm not touched.

Live check (payobook.com, `demo.recruiter`, headless Chrome): L16 opens in
Learn, its step 7 reads "Nine steps, in three groups", the practice set-up
draws the rail's nine lines and "Save and continue"; the real "Open a role"
screen: **Ctrl+Enter on an empty step 1 now shows "Give the role a name."**
(it did nothing before). No save, open, send or close call was made (network
watched); no role made in the last 40 minutes (database); console clean. The
Standard template reads "Standar" in Indonesian on payobook. Opening the lesson
wrote the demo recruiter's own Learn progress row (LR53), nothing else.

## 7. New gotchas

OR42–OR47 added to `OPENROLE_LEDGER.md` (OR42 corrects OR41).

## 8. Open questions for the owner

The complete, de-duplicated list (P1–P7) is in `OPENROLE_CLOSEOUT.md` §4. New
in P7: 21 (Indonesian for the rest of Hiring) and 22 (labels the code reads
raw, English in both languages).
