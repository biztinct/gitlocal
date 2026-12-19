# OPENROLE P8 — report (the owner's five answers)

Built by Opus, 2026-12-13 (Sunday, Sydney release window open). Spec:
`OPENROLE_P8_HANDOVER.md`; rules `OPENROLE_LEDGER.md` (R1–R16, OR1–OR47).
Worktree `gitlocal-worktrees/openrole`, branch `openrole`, on `origin/19.1`
(`7819cdddf`, the P8 handover).

| Module | Before | After |
|---|---|---|
| pb_hiring | 19.0.2.39.0 | **19.0.2.40.0** (post-migration: seeded scorecard names, starter interview plans — no stored field) |
| pb_guided_studio | 19.0.1.9.5 | **19.0.1.9.6** |
| pb_learn | 19.0.20.13.46 | **19.0.20.13.47** |
| pb_payroll_ai_insights | 19.0.3.14.10 | **19.0.3.14.11** (the helper's Hiring line) |
| pb_leave_setup | 19.0.1.6.0 | **19.0.1.6.1** (dark) |
| pb_new_hire | 19.0.1.10.4 | **19.0.1.10.5** (dark) |
| pb_workforce_setup | 19.0.1.9.3 | **19.0.1.9.4** (dark) |
| pb_settings | 19.0.1.20.4 (19.0.1.21.0 on `19.1` at release) | **19.0.1.21.1** (dark) |
| pb_attendance_policy | 19.0.1.4.4 | **19.0.1.4.5** (dark) |
| pb_me_portal_comm | 19.0.1.2.0 | **19.0.1.2.1** (dark) |

Tier `normal` (no stored field). Commits (after the rebase) `3d63e7099` (D1/D3/D4/D6),
`87d75d9a5` (D5), `1ca5fab07` (dark blocks above the screens' tidy-2 blocks), then the docs commits. `pb_settings` 19.0.1.21.0 → **19.0.1.21.1** after the rebase (the Client set-up change landed first).

## 1. What was built

### 1.1 D1 — one press for team heads (`models/role_studio.py`, `role_studio.js`, `role_studio.xml`)

| What | How |
|---|---|
| Send also sends it in | `send_request` → the old wizard's verb `_act_create` (unchanged) → the discussions → **`pb.hiring.act('send_in', {requisition_id})`**, the very verb the request page's "Send it in myself" calls (`_act_send_in` → `_act_submit` → `_request_send_in`, with its own gate `_may_send_in`, its checklist, the route's submit, the country hand-off, the budget flag, the timeline summary). `request_state` is never written by the studio (R7). |
| Nothing half-done | all of it runs in ONE savepoint; any refusal inside the send-in (UserError, AccessError, ValidationError) is raised as `_NotSentIn`, which rolls the savepoint back (no role, no round, no email, no to-do, no outbox row) and answers `{ok: False, step: 'check', message: <the product's sentence>}` with the checks. |
| Request mode asks everything the send-in checklist demands | compared `_request_checklist` (`role, why, headcount, city, reports_to, level, needs, budget, close_by, rounds`) with `_request_rows`: only **city** (where the role is based) was not asked — added on step 1 as required ("Say where the role is based.", the field "Where they would work" starred in request mode only). `why` and `headcount` always carry a value; level is required by request mode already. Test 2 pins the checklist's keys, so a new checklist item fails the test until request mode asks it. |
| Idempotent | `_request_twin` now also finds the request once it has left "being written" (sent in / Head of HR agreed / agreed): a second press inside two minutes answers the first, sends nothing. |
| True words | Check and send / "What happens next": "Sending it is your agreement: it goes straight in for sign-off." replaces "Next, send it in for sign-off from the role's page…"; the route lines ("It is agreed as soon as it is sent in." / "Once sent in, it waits for <who> to agree.") were already true. Done card line (`headline`, read from the request after it was sent in): **"Sent for sign-off to <the route's open seats>."** (`_agree_holders_names`) or **"Agreed — no sign-off is needed for <company>."**; its "What happens now" list says what happened ("It is over budget, so <names> were told." when it was). |
| Unchanged | the old `create` verb, the request page's own "Send it in" press, every other door (test 4). |
| Lessons + helper | L16 step 5 tip and the `raisehire` intent now say Send the request also sends it in (EN + VI; lessons have no ID); the helper's Hiring line no longer says to press "Send it in myself" (pb_payroll_ai_insights). No lesson had taught the second press as a step of its own. |

### 1.2 D3 — boards posted by hand are ready (`_place_ready`, `_place_does`)

A `board` / `social` channel that is listed (it applies to the role's country
and is switched on — the only channels step 8 lists) is ready; no contact
email or checked connection needed. Its line: "You post it yourself after
opening — the role's publishing reminds you." Nothing is sent: at Open it gets
its publishing row "not posted" (P5's `_settle_places` → `_p7_rows`) and the
done card lists it "Still to do".

| Catalogue route | Boards | Treatment |
|---|---|---|
| `api` | LinkedIn, JobStreet | posted by hand → ready (a checked connection changes nothing here; nothing is sent at Open) |
| `partner` | Naukri, foundit, Apna, Shine, hirist, iimjobs, Instahyre, TimesJobs, Internshala, VietnamWorks, TopCV, ITviec, CareerViet, Vieclam24h, TopDev, Glints, Kalibrr, Dealls, KitaLulus, Karir.com, Indeed, LogicMelon, Broadbean | posted by hand → ready (those that apply to the role's country) |
| `feed` | Careerjet, Jooble | **unchanged** (P5 rule: ready only by email pack / connection; "Not set up for <company> yet") — fed from the careers page, never posted by hand |
| `discovery` | Google job search | **unchanged**, as feed |
| seeded `social` / `board` outside the catalogue | — | posted by hand → ready |

`why_not` now shows only on feed/discovery rows and an agency row with no
agency; a channel switched off for the company or not for the role's country
is never listed (unchanged, test 6). P5 tests changed: **test 1** (LinkedIn is
now ready; the "not ready" example is Careerjet) and **test 3** (the dropped
not-ready id is Careerjet, not LinkedIn).

### 1.3 D4 — "Business roles" and "Sales and marketing"

Labels only (`SCORECARD_FAMILIES`, values `non_tech` / `gtm` kept); vi "Khối
nghiệp vụ" / "Kinh doanh và tiếp thị", id "Peran bisnis" / "Penjualan dan
pemasaran" (no clash with any existing msgstr; they sit beside "Kỹ thuật" /
"Vận hành" and "Peran teknis" / "Peran fungsional"). Each catalogue block has
the three `#: model:` selection lines (requisition, stage template, scorecard)
plus both code lines; the old "Non-tech" / "Go-to-market" vi blocks were
removed (id never had them). Seeded scorecards: renamed by `seed_key` only where
the card still carries the seed's exact English name (`_rename_kind_seeds`,
post-migration). Every place the words show:

| Hit | Fate |
|---|---|
| `pb_hiring/models/hiring_common.py` `SCORECARD_FAMILIES` (kind tiles on step 1, template kinds in Hiring set-up, the scorecard editor's kind, the role page's Details, every `_description_selection` reader) | renamed |
| `pb_hiring/models/scorecards_p5.py` `SEEDS` (two seeded scorecard names) + its docstring | renamed; `RENAMED_SEEDS` keeps the old names as the migration's match only |
| `pb_hiring/i18n/vi_VN.po` "Non-tech", "Go-to-market" | removed; new msgids added (vi + id) |
| `docs/tutorial_poc/author/practice-data.js` → `pb_learn/static/src/engine/fixture.js` (practice kind tiles `EN("Non-tech")`, `EN("Go-to-market")`, the Functional template's kind, the comment) | renamed, translated, regenerated |
| `pb_learn` lesson content, the helper's prompt | none found |
| `pb_hiring/tests/test_role_studio_p2.py` (a comment), `test_role_studio_p7.py` S2 (asserted no selection line for the old names) | updated |
| `GTM` | no user-visible hit |
| `docs/design/rize-recruit-gap.html`, `docs/SUDIMA_PANELS_GAP_ANALYSIS.html` | design documents, not product screens — left |
| `hr/i18n/*` "non-technical stakeholders" | a vendored standard module's demo text — not ours, left |

### 1.4 D5 — a dark look for every guided set-up screen

**The shell (`pb_guided_studio`).** Every literal colour of the sheet became a
token whose light value is exactly the old literal (`--pbgs-hover`,
`--pbgs-on-p`, `--pbgs-knob`, `--pbgs-warn-ink`, `--pbgs-err-ink`,
`--pbgs-quiet-bg`, toast, scrims, dialog shadow); `.pbgs-choice` paints
`--pbgs-card` instead of `white`; the "Try it" card (`GsExample`) has its own
dark-surface tokens (`--pbgs-ex-*`) so a screen's palette can never turn it
pale. The light tokens moved into a mixin the root includes in place (same
CSS). The dark palette (`pbgs-dark-tokens` = the kit's dark tokens, as the
Hiring board's, + every shell token) is applied on the app's own switch — an OS
dark preference unless `data-theme="light"`, and `data-theme="dark"` — at a
weight above a screen's own token rule on the root. Indigo stays the accent (a
lighter indigo in dark; text on it is dark, ≥ 6.4:1); every text pair ≥ 4.5:1.
Additive API for screens: `pbgs-dark` (the same switch), `pbgs-dark-kit` /
`pbgs-dark-filter` (for a screen's own nested kit / filter-panel elements, which
re-declare light tokens — OR48), `pbgs-light-island` (an embedded foreign screen
keeps its light look).

**Consumers** (`grep useGuidedStudio` + the parts' users):

| Screen | Module | Dark result | What had to change (dark only) |
|---|---|---|---|
| Open a role (set-up, edit, request) | pb_hiring | dark | light-pinning comment removed; the journey / Try-it literals → `--pbgs-ex-*` and four `--pbor-*` tokens |
| LinkedIn Job Slots | pb_hiring | dark | nothing |
| Record forms on the shell (`phr-studio`) | pb_hiring | **kept light** | `pbgs-light-island` — they are the web client's native form (fields, chatter) |
| Leave policies | pb_leave_setup | dark | nothing |
| Leave set-up | pb_leave_setup | dark | kinds table / step strip / filter panel take dark kit + filter tokens; three literal inks; selected-kind text; "Where this shows" card |
| Add employee | pb_new_hire | dark | its literal tokens (line2, soft, warn, teal), literal inks and fills, text on indigo; payslip and phone cards stay dark cards |
| Workforce setup | pb_workforce_setup | dark | literal tokens and fills, text on indigo, preview card and bulk bar stay dark cards |
| Settings (index) | pb_settings | dark; **embedded screens stay light** on their own light panel | "Where this shows" card, chips on indigo, "Full screen" grey; `.pbsf-embed` (not `--studio`) = light island |
| Work rules | pb_attendance_policy | dark | its own `--pbwr-*` palette, page, cards, inputs, alert, progress |
| Grouping | pb_group | dark | nothing |
| Publishing studio (announcements) | pb_me_portal_comm | dark | the wall's cards, fields, buttons, preview card |

**Light look unchanged — proof.** Eleven screens (Open a role new + request,
Leave policies, Leave set-up, Add employee, Workforce setup, Settings, Grouping,
Work rules, Publishing studio, LinkedIn Job Slots) screenshotted at 1440 in
light with the old code and the new code on the same database: **0 pixels
differ** on nine; Leave policies and Open a role differ only in the web
client's update-notice timer bar (y 151–154, OR50); request mode differs only by
D1 (the starred "Where they would work" and the new Check row).

### 1.5 D6 — the usual interview plan on the live starter templates

`pb.hiring.stage.preset._fill_starter_plans()` (called by the 19.0.2.40.0
post-migration): for each starter (`STARTERS`: name + kind) that is active, a
named template (no department / country, not Standard), still has the
starter's English name AND kind, its stage set exactly the starter's, and NO
plan row — add `STARTER_PLANS` for its rounds (Technical: phone 30, two
discussions video 45; Functional: phone 30, three discussions video 45; Field
and operations: phone 30, one discussion in person 60). Anything else is left
alone; existing roles are not touched. Idempotent.

Before the release (read-only SQL on the server): starter templates with no
plan row — payobook 9 of 9, payobook_template 3 of 3, p0clone 3 of 3, rize 6
of 6, sudima 3 of 3. Rows added per database after the release: §6.

## 2. Deviations from the handover (and why)

1. **Seven more modules than the handover named** (pb_payroll_ai_insights, pb_leave_setup, pb_new_hire, pb_workforce_setup, pb_settings, pb_attendance_policy, pb_me_portal_comm). The helper's Hiring line said a team head must still press "Send it in myself" — wrong after D1, so it changed (one sentence; its test 18b still passes). The other six are the guided-screen consumers the handover told me to check; each had colours that broke in dark and was fixed with an additive dark-only block (§1.4).
2. **Not every guided screen turned dark.** Settings shows other modules' full screens inside its steps (Group, Vendors, Access, Formula engine, AI providers…). Those are not guided screens and carry their own light colours, so in a dark Settings page they keep their own light look on a light panel (`pbgs-light-island`) — dark tokens around them made dark-on-dark text. Record forms drawn on the shell (`phr-studio`, the web client's native form) also stay light. Every guided set-up screen itself is dark (§1.4 table). Owner question 1.
3. **Shell API added** (`pbgs-dark`, `pbgs-dark-kit`, `pbgs-dark-filter`, `pbgs-light-island`) — mixins only; nothing changes until a screen uses one (R14). Without `pbgs-dark-kit` a screen's own kit parts (Leave set-up's kinds table) re-declared light tokens on a dark page (OR48).
4. **The kit's buttons get dark-look corrections in the shell's dark tokens** (`.pbim-btn.primary` text dark, ghost / outline / danger on the card colour) — the kit paints a literal white there; same values as the Hiring board's dark theme.
5. **D3: feed and discovery boards keep P5's rule and its "Not set up for <company> yet" line** (the handover says "stay as they are"); `why_not` therefore still shows on those rows. A switched-off or other-country channel was never listed on step 8, so its `why_not` cannot show — test 6 proves it is not offered.
6. **D1: the done card's title stays "Your request is with the hiring team"**; its line is the true sign-off sentence, and the "What happens now" list says what happened (the sign-off sentence is not repeated there). Check and send keeps the route lines that were already true ("It is agreed as soon as it is sent in." / "Once sent in, it waits for <who> to agree.") and changes only the one that said to send it in from the role's page.
7. **D1: a refusal from inside the send-in answers on Check and send** with the product's own sentence (e.g. "Before it can be sent in, add …") — including a refusal by access, which used to be a raw error; the role made a moment earlier is rolled back with it.
8. **D4: the two seeded scorecards' names are now translated** in vi/id ("Khối nghiệp vụ" …) because their new names are the selection labels' msgids — the rest of the seeded names stay for the translation task (not done here).
9. **D6: the new-code walk database had no untouched starter** (its starters were laid after P3 with a plan), so "a new role from an untouched starter shows the plan on step 5" was proven on the server clone (a p0clone copy: 3 starters, 9 rows added) and by test 9; the walk's step 5 shows the plan of a starter that has one, in en / vi / id.
10. **D5 test 10 lives in `pb_guided_studio`** (`test_37_dark_look_is_tokens_only_and_complete`, tag `pb_leave_policy_studio` like every shell test); tag `openrole_p8` holds cases 1–9 and 11.
11. Commit trailer `Co-Authored-By: Claude Opus 5.5` (this agent's own attribution), as in P1–P7.


## 3. Tests

### 3.1 Numbered cases (`pb_hiring/tests/test_role_studio_p8.py`, `P3Case`, tag `openrole_p8`; case 10 in `pb_guided_studio`)

| # | Case | Result |
|---|---|---|
| 1 | team head `send_request` → sent in exactly as the old door's request + its "Send it in" press (`request_state` equal, `sent_in`, `sent_in_by` = them, their agreement recorded); the Head of HR gets ONE "your turn" notice, the same count as the press; done line "Sent for sign-off to <Head of HR>"; no "Send it in myself" in the lines; a second Send answers the first and changes nothing | pass |
| 1b | the company's route "No approval needed" (a fast route published and bound in the test) → Check says "It is agreed as soon as it is sent in."; Send → `agreed`; "Agreed — no sign-off is needed for <company>."; twice → nothing more | pass |
| 2 | the send-in checklist's keys are exactly the ten request mode is built for; for each required item, leaving it out is flagged on its step and Send is refused with no role made; where the role is based → "Say where the role is based." on `role` / `location`; headcount 0 refused on its field; no reason given → defaults | pass |
| 3 | `_request_send_in` patched to refuse → `ok False` on `check` with that sentence; no role, no round, no email, no to-do, no notice; the next Send works | pass |
| 4 | the old `create` verb → `writing`; the page's `send_in` refuses an incomplete request, sends a complete one (`sent_in`), refuses a second time | pass |
| 5 | LinkedIn and Kalibrr with no contact email are ready, no `why_not`, the hand-posted line; planned; at Open each gets a "not posted" row, no pack, no listing; the done card lists both still to do; the Open makes exactly as many emails as an Open without them | pass |
| 6 | Kalibrr switched off → not offered; VietnamWorks not offered for an Indonesia role; Careerjet / Jooble / Google job search not ready with "Not set up for…"; `places_save` keeps only LinkedIn of four; a Vietnam role: VietnamWorks ready, JobStreet not listed | pass |
| 7 | `_description_selection` on requisition, stage template and scorecard: en / vi / id words for `non_tech`, `gtm`; values unchanged; a new company's seeded card is "Business roles"; a card still named "Non-tech" is renamed, a company-renamed one is not; twice → 0 | pass |
| 8 | no user-visible "Non-tech" / "Non tech" / "Go-to-market" / "Go to market" in pb_hiring code, lesson content or the helper (technical ids, migrations and the migration's match excepted); every new msgid once in both catalogues, msgstr set, `odoo-python`, placeholders kept, no vendor word; the two kind names carry the three selection lines; old msgids gone; the helper no longer says "Send it in myself"; version 19.0.2.40.0 | pass |
| 9 | starters laid without a plan: the untouched Technical one gets phone 30 / video 45 ×2; one with a plan row, one with a changed stage set, a renamed one, an archived one are left alone; a second company's untouched Field and operations gets phone 30 + in person 60; counts per company; twice → `{}`; an existing role's steps unchanged; the migration calls both helpers | pass |
| 10 | (`pb_guided_studio` `test_37`) `.pbgs-choice` paints `--pbgs-card`, no literal white; the dark mixins define every light token (46 + quiet); kit tokens in the dark block; the exact switch selectors; the new light tokens equal the old literals; outside the token blocks only the toast's own dark chip has literal colours; no bare `min()`/`max()`; version ≥ 19.0.1.9.6 | pass |
| 11 | `role_studio.scss`: the light-pinning sentence gone; a literal colour only as a `--pbor-*` token's value; no `pbgs-` selector; no bare `min()`/`max()` | pass |
| 12 | every other OPENROLE tag (below) | pass |

**`openrole_p8`: 11 of 11** (1, 1b, 2–9, 11); shell `test_37`: 1 of 1.

### 3.2 Assertions changed in earlier phases

| Test | Was | Now (why) |
|---|---|---|
| P5 test 1 | LinkedIn not ready, "Not set up for…" | LinkedIn ready; Careerjet is the not-ready example (D3) |
| P5 test 3 | the dropped not-ready id was LinkedIn | Careerjet (D3) |
| P6b test 4 | `('setup', 'writing')` after Send | `('setup', 'sent_in')` (D1) |
| P6b test 7 | gaps without `('role', 'location')` | with it (D1: every send-in item asked) |
| P6b test 9 (parity) | studio request vs `create` | studio request vs `create` **+ its `send_in` press**; `request_state` `sent_in` (D1, as the handover asks) |
| P6b test 11 | final state `('setup', 'writing')` | `('setup', 'sent_in')` (D1) |
| P6b test 13 | the recruiter loads `writing` | `sent_in` (D1) |
| P6b S3 | catalogue must carry "Next, send it in for sign-off from the role's page…" | removed (the sentence is gone) |
| P7 S2 | "Non-tech" / "Go-to-market" carry no selection line | both msgids are gone from both catalogues (D4) |
| P2 test 6 | a comment named "Go-to-market" | "Sales and marketing" (comment only) |

### 3.3 Baseline (R12) — the same copy (`or8_base` = `or7_base` + the released P7 code), old code vs new code, the ten changed modules, whole suites

| Module | Old code (`7819cdddf`) | New code (`f7062a269`) |
|---|---|---|
| pb_hiring | 760 of 773 | **771 of 784** (+11 `openrole_p8`; the same 13 failing) |
| pb_learn | 445 of 464 | 445 of 464 |
| pb_payroll_ai_insights | 144 of 147 | 144 of 147 |
| pb_guided_studio | 14 of 15 | **15 of 16** (+`test_37`) |
| pb_leave_setup | 133 of 135 | 133 of 135 |
| pb_new_hire | 167 of 169 | 166 of 169 → **167 of 169** after `20a404ca3` |
| pb_workforce_setup | 101 of 101 | 100 of 101 → **101 of 101** after `20a404ca3` |
| pb_settings | 203 of 207 | 203 of 207 |
| pb_attendance_policy | 46 of 46 | 46 of 46 |
| pb_me_portal_comm | 11 of 14 | 11 of 14 |
| **All ten** | **2,071 tests, 41 failed + 7 errors** | **2,083 tests, 43 failed + 7 errors** → the two extra (the "tidy 2" static tests of Add employee and Workforce setup, which read their sheet's LAST block: the new dark block had been appended after it) fixed in `20a404ca3` (dark block moved above) and re-run: `TestSetupStatic` 5 of 5, `TestNewHireStatic` tidy tests pass; after it the failing list is **identical** to the old code's |

Per tag inside the new run: `openrole_p1` 29/29 · `p2` 23/23 · `p3` 22/22 · `p4` 22/22 · `p5` 23/23 · `p6` 17/17 · `p6b` 18/18 · `p7` 11/11 · **`p8` 11/11**; `recruit_p1`, `recruit_p3`, `recruit_p7`, `rfit_f1`–`f4`: no failure (none is in the pre-existing list). Lesson authoring gate `gen_learn_data.py --check` clean.

The pre-existing failures (identical in both runs): pb_hiring 13 and pb_learn 19 and pb_payroll_ai_insights 3 and pb_guided_studio 1 as named in `OPENROLE_CLOSEOUT.md` §5; plus, in the modules P8 added to the run: pb_leave_setup `TestPortalHttp.test_p4_the_page`, `TestStarters.test_r2_nothing_on_install`; pb_new_hire `TestNewHireStatic.test_s6_every_screen_sentence_is_in_the_template` (a Pay Builder sentence), `TestWelcomePage.test_v05_own_asks_states_and_finish`; pb_settings `TestTidy3Vietnamese.test_t1`, `TestP8bStatic.test_t3`, `TestP8cStatic.test_t1_t5`, `TestStepWords.test_t4`; pb_me_portal_comm `TestT3bNoticesPages` ×2, `TestT3bPoGate.test_t3b_11`.

### 3.4 Server clone (OR14)

`ops/claude_clone.sh up` at `f7062a269` (p0clone copy, the server's own core build, the ten modules upgraded): upgrade with no ERROR; the post-migration logged "2 seeded scorecard(s) renamed; starter interview-plan rows added per company: {1: 9}" (Technical 3, Functional 4, Field and operations 2 — the plan exactly); the scorecards read "Business roles" / "Sales and marketing"; the backend stylesheet compiled on the server's libsass (6.0 MB, the dark selectors present, no compile error). Deploy notes START/DONE for up and drop; clone dropped.


## 4. Browser walk

Headless Google Chrome through `playwright-core` (OR7); local copy `or8_walk`
(P7's walk copy; first with the old code for the light baseline, then upgraded
to this code). Scripts `walk/p8shots.js`, `p8dark.js`, `p8d1.js`, `p8d3.js`,
`p8d4.js`, `p8learn.js`. Screenshots read, then deleted.

| Check | Result |
|---|---|
| **D1** as DEMO Hana Manager (team head): request mode, "Where they would work" starred; Check and send lists "Say where the role is based." with "Go to step 1", Send off; "When you press Send the request" says "Sending it is your agreement: it goes straight in for sign-off." and never the old second-press line; filled → Send → done card "Your request is with the hiring team · Sent for sign-off to DEMO approver."; "See the request" → the role page reads **Sent in**, no "Send it in myself"; light and dark; 1180 / 820 / 390 no sideways scroll; console clean | pass |
| D1 database: the request `sent_in`; the route's approver has **one** "your turn" notice | pass |
| **D3** an Indonesia role and a Vietnam role, en / vi / id: LinkedIn, JobStreet, Kalibrr ready (ID); VietnamWorks, TopCV ready, JobStreet not listed (VN); Careerjet, Jooble, Google job search not ready; the hand-posted line on screen in each language; 390 no sideways scroll; no vendor word; console clean (the roles were cancelled after) | pass |
| **D4** kind tiles "Business roles" / "Sales and marketing" · "Khối nghiệp vụ" / "Kinh doanh và tiếp thị" · "Peran bisnis" / "Penjualan dan pemasaran"; Hiring set-up's template kinds and the scorecard editor's kind labels in the three languages; the practice screen of L16 in en and vi | pass |
| **D6** step 5 shows a starter's plan (Recruiter review 30 minutes, discussions) in en / vi / id; the migration itself proven on the server clone (§3.4) | pass |
| **D5 light** eleven guided screens, old vs new code, 1440: identical (two differ only in the web client's update-notice timer bar, OR50; request mode only by D1) | pass |
| **D5 dark**, 1440 and 390, every rail step reachable: Open a role set-up (9 steps), edit mode on an open role (9 steps incl. Summary), request mode; Leave policies; Leave set-up (5); Add employee (7); Workforce setup (7); Settings (12); Grouping (3); Work rules; Publishing studio (5); LinkedIn Job Slots (5) — an automatic check on every step for light surfaces and text under 3:1 inside the screen, plus no sideways scroll: **none** left except by design (the Try-it cards, colour swatches, Settings' embedded screens on their light panel) | pass |
| Open a role in light, 1440 and 390, the same three modes: no low-contrast text, no sideways scroll | pass |
| Lesson L16 in en and vi: step 5's tip teaches one press, the practice kind tiles carry the new names, to its quiz | pass |
| Console: no error from these screens. Settings step "Which agencies and suppliers do you use?" logs "the filter panel could not load" — a server error in `biz_access` (`role_assignments.py`, "Expected singleton") — code P8 does not touch; the Settings page shows its own message and carries on | pass (pre-existing noted) |

Not walked: the record forms on the shell in dark (they stay light by design);
keyboard behaviour (the shell's script did not change).


## 5. Guided Studio standard — section 10 checklist

| # | Item | P8 |
|---|---|---|
| 1 | 5–8 steps, groups, last step "Check and …" | unchanged (nine / four steps, DR1) |
| 2 | Rail status lines are live data | unchanged |
| 3 | Headings are questions, one lead line | unchanged |
| 4 | Choices with consequences are tiles | unchanged; tiles now on the card token |
| 5 | Side cards | the "Try it" card keeps its own dark surface in both looks |
| 6 | Drafts save themselves | unchanged; request mode still keeps answers in the tab until Send |
| 7 | Last step lists issues with jumps, one primary | request mode: "Say where the role is based." with "Go to step 1"; one primary "Send the request" |
| 8 | Live record in the same screen | unchanged (edit mode walked in both looks) |
| 9 | Empty, loading, error, narrow states | 390 px in both looks, no sideways scroll |
| 10 | Tokens, Lucide, no emoji, no gradients, one solid primary | **light AND dark now** (OR1 closed) |
| 11 | No code word, no vendor word, translatable | every new string vi + id, no vendor word (test 8) |
| 12 | Walked with the console open | §4 |


## 6. Release

`WHO=ClaudeOPENROLE tools/release.sh normal <ten modules> <ten modules>` at
`8fd6ad264` (rebased onto `origin/19.1` `184381faa` and pushed first; the
rebase met the Client set-up change to Settings — `pb_settings` 19.0.1.21.0 —
in `settings_studio.scss` and the manifest: both kept, version 19.0.1.21.1;
Settings' suite then re-run on the merged code: 205 of 209, the same 4
pre-existing failures as `origin/19.1` alone; `openrole_p8` 11/11 and
`openrole_p6b` 18/18 again; Settings walked again in dark at 1440 / 390 and its
light look compared with `origin/19.1`'s: identical but for the top bar's
counter). Sunday 13 December 2026, 1:24 pm Sydney — weekend, inside the window.
`/opt/deploy-notes.md`: no open START. `PENDING.md`: the Client set-up row
(ready, no hold, `pb_settings`) was taken in the same run, as the
combined-release rule says.

Run `pbrel-20261213-022453-35986`, **RESULT: OK**. Backup: last night's nightly
(6 h old, all five). Stop 19 s; upgrades payobook 118 s, payobook_template 88 s,
p0clone 90 s, rize 91 s, sudima 89 s (all `errors=0`); crons before = after on
every database (67 / 45 / 54 / 97 / 95); warm 22 s; about **8½ minutes down**.

| Database | pb_hiring | pb_guided_studio | pb_learn | pb_payroll_ai_insights | pb_leave_setup | pb_new_hire | pb_workforce_setup | pb_settings | pb_attendance_policy | pb_me_portal_comm |
|---|---|---|---|---|---|---|---|---|---|---|
| payobook | 19.0.2.40.0 | 19.0.1.9.6 | 19.0.20.13.47 | 19.0.3.14.11 | 19.0.1.6.1 | 19.0.1.10.5 | 19.0.1.9.4 | 19.0.1.21.1 | 19.0.1.4.5 | 19.0.1.2.1 |
| payobook_template | 19.0.2.40.0 | 19.0.1.9.6 | 19.0.20.13.47 | 19.0.3.14.11 | 19.0.1.6.1 | 19.0.1.10.5 | 19.0.1.9.4 | 19.0.1.21.1 | 19.0.1.4.5 | 19.0.1.2.1 |
| p0clone | 19.0.2.40.0 | 19.0.1.9.6 | 19.0.20.13.47 | 19.0.3.14.11 | 19.0.1.6.1 | 19.0.1.10.5 | 19.0.1.9.4 | 19.0.1.21.1 | 19.0.1.4.5 | 19.0.1.2.1 |
| rize | 19.0.2.40.0 | 19.0.1.9.6 | 19.0.20.13.47 | 19.0.3.14.11 | 19.0.1.6.1 | 19.0.1.10.5 | 19.0.1.9.4 | 19.0.1.21.1 | 19.0.1.4.5 | 19.0.1.2.1 |
| sudima | 19.0.2.40.0 | 19.0.1.9.6 | 19.0.20.13.47 | 19.0.3.14.11 | 19.0.1.6.1 | 19.0.1.10.5 | 19.0.1.9.4 | 19.0.1.21.1 | 19.0.1.4.5 | 19.0.1.2.1 |

**D6 and D4 on the five databases** (the release's own migration log, then
read-only SQL):

| Database | Starter plan rows added | Starters with a plan now | Seeded scorecards renamed |
|---|---|---|---|
| payobook | 27 (companies 1, 2, 6: 9 each) | 9 of 9 | 8 |
| payobook_template | 9 | 3 of 3 | 2 |
| p0clone | 9 | 3 of 3 | 2 |
| rize | 18 (companies 1, 377: 9 each) | 6 of 6 | 4 |
| sudima | 9 | 3 of 3 | 2 |

Nothing created or changed by hand on rize or sudima (the two changes there are
the release's migration); abm not touched.

**Live check** (payobook.com, `demo.recruiter` and `demo.hiringmanager`, light
and dark, headless Chrome, look only): the recruiter's Open a role step 1 shows
the kinds "Business roles" and "Sales and marketing", the page and tiles follow
the look (dark: page #14131C, tiles dark; light: as before); the team head's
request mode opens on "What role do you need?" with "Where they would work"
starred. Network: only `blank`, `request_check`, `budget_check` — no save, no
send, no open; no role made in the last 40 minutes (database). Console clean.


## 7. New gotchas

OR48–OR52 added to `OPENROLE_LEDGER.md`.

## 8. Open questions for the owner

1. **Screens shown inside Settings in the dark look.** Settings now goes dark, but the other screens it shows inside a step (your group of companies, suppliers, who can do what, pay formulas, AI providers…) keep their light look on a light panel. Fine, or should each of those screens get its own dark look too? Yes = about ten more screens changed, one by one; no = the light panels stay.
2. **Job sites that read your careers page by themselves** (Careerjet, Jooble, Google job search) still sit under "Not ready yet" on "Where it goes", saying "Not set up for <company> yet", although nobody posts to them. Take them off that list (they pick up open roles from your careers page anyway), or keep them there?

The rest of the open list is unchanged — `OPENROLE_CLOSEOUT.md` §4 (15 questions).
