# SETTINGSFLOW P1 — report (one home per setting)

Built from `SETTINGSFLOW_P1_HANDOVER.md` in worktree `gitlocal-worktrees/settingsflow` (branch `settingsflow`).
Ledger: `SETTINGSFLOW_LEDGER.md` (new gotchas SF5–SF10).

## Commits (on `19.1`, fast-forward, nothing rewritten)

| Commit | What |
|---|---|
| `58dc61dd5` | SETTINGSFLOW P1: one home per setting (menu Settings own their cards; retire 4 cards) — went live inside Codex's release of `815c15802` (see Release) |
| this commit | this report |

Rebased three times onto `origin/19.1` while Codex (PLAINWORDS) was pushing and releasing `pb_learn` every
20–40 minutes; each time `learn_content.json` was taken from upstream and REGENERATED (never hand-merged), and
`pb_learn` re-bumped above Codex's (final in my commit: 19.0.20.13.7). Pushed fast-forward as `58dc61dd5` on top of
`6bbc78de7`.

## Tests (local only, `~/odoo19`, fresh copies of `sf_base`)

`sf_base` = copy of `lf_base_20261201` + `-i pb_voice` (SF9). Before = `git archive` of the base commit (`024d2491a`
for the seven modules, unchanged upstream; the current `origin/19.1` for `pb_learn` / `pb_payroll_ai_insights`, last
`6bbc78de7`);
after = `git archive` of the rebased commit. Same command each side:
`-u <modules> --test-enable --test-tags /<module>,… --stop-after-init`.

| Module (odoo.tests.stats) | Before | After |
|---|---|---|
| pb_settings | 112 | 121 (7 new tests in `TestSettingsHomes`; the counter in the log moves by 9) |
| pb_approval_config | 194 — 4 failed, 1 error | 194 — same 5 |
| pb_voice | 59 | 59 |
| pb_lifecycle | 175 — 1 failed | 175 — same 1 |
| pb_workforce_setup | 122 | 122 |
| pb_group | 54 | 54 |
| pb_leave_setup | 100 — 2 failed | 100 — same 2 |
| **seven modules** | 816 — 7 failed, 1 error | 825 — 7 failed, 1 error (same names) |
| pb_learn (on `6bbc78de7` / my `58dc61dd5`) | 532 | 532 |
| pb_payroll_ai_insights | 173 | 173 |
| **two modules** | 6 failed, 3 errors | 6 failed, 3 errors (same names) |

**Baseline failures, the same names on both sides — no non-baseline failure:**
- `pb_approval_config`: `TestInboxFacade.test_u10_an_arranged_exception_opens_the_way_behind_a_real_reason` (error),
  `TestApprovalStaticContract.test_the_look_invents_no_colour_and_carries_no_gradient`,
  `TestP7Vietnamese.test_z06d_every_p7_block_is_filled_in`, `TestP7Vietnamese.test_z06e_no_p7_translation_loses_a_placeholder`,
  `TestVietnameseIsComplete.test_u13_the_catalogue_covers_the_whole_exported_template`.
- `pb_leave_setup`: `TestPortalHttp.test_p4_the_page`, `TestStarters.test_r2_nothing_on_install` (known since SHELLMOVE P1).
- `pb_lifecycle`: `TestWorkflowStudio.test_wf2p5b_p1_english_is_byte_identical`.
- `pb_learn`: `TestAnchorRegistry.test_05_no_stray_anchors`, `TestCoach.test_14_every_screen_can_actually_be_detected`
  (new upstream between my second and third rebase, present on both sides), `TestGuideTruth.test_02_files_say_what_the_code_says`,
  `TestGuideTruth.test_02b_practice_copies_say_what_the_screens_say`, `TestLearnrevP4.test_c1_practice_copies_say_what_the_screens_say`
  (assertion texts compared before/after: identical — payrun wizard anchors, govt reports "Tax returns"; nothing about Settings),
  `TestComposer.test_03b_the_source_order_in_ask_is_retrieval_then_column_then_compose` (error).
- `pb_payroll_ai_insights`: `TestEgressSeams.test_04e_the_consent_copy_names_what_actually_leaves`,
  `TestOneSession.test_01_first_call_creates_one_and_the_next_reuses_it` (error),
  `TestOneChatConversation.test_1_17_can_answer` (error).

The seven-module suites ran once per side (the seven modules are byte-identical across all three rebases — upstream
did not touch them). `pb_learn` + `pb_payroll_ai_insights` ran before/after on each of the three upstream bases.

New tests (`pb_settings/tests/test_settings.py`, class `TestSettingsHomes`, 7): T0 the list parses and names all 11
menus, presence is asked at call time; T1 every `MENU_HOMES` ref is a registered category (or a card of one), every
retired ref names a real category; T2 no ref under two menus, nothing both owned and retired; T3 the owner decisions
(Insurance and tax not under Compliance, under Payroll; Employee self-service → Workforce; Journeys → People; Ask HR
→ Home); T4 `workspace_settings.js` imports `MENU_HOMES` and keeps no literal catalogue, opens native cards through
`openNativeSection`, the main Settings' `cardsOf` calls `isRetired` and `menuOwner`, asset order; T5 the four retired
refs, the two cards gone from their palette files, the inbox and voice ⌘K rows kept; T6 a remembered group that is
gone opens the first group (SF7). No existing test was changed or loosened (the descriptors were kept, see step 3).

## Browser proof (local, headless shell over CDP, SM3; admin session made with `odoo-bin shell`, no password)

Before = `sf_ui_before` on the base code; after = `sf_ui` on this commit. Console: **0 errors** on every after walk
(SF6 explains the replayed noise seen once).

### 5a Main Settings (system administrator)

| Group | Before | After |
|---|---|---|
| Company | Companies · Your company · AI providers (AI Insights, Document OCR) · Group (Your group, Exchange rates) | same |
| Access | The left menu · Vendors · Access & delegation | same |
| Payroll | Formula Studio · **Salary Structures** · **Insurance & Tax** · **Payroll settings** · **Bank layouts** · Attendance approvals · Pay run review | Formula Studio · Attendance approvals · Pay run review |
| HR | Set up Workforce · Hiring ×6 · Kinds of leave · Journeys · Learning ×5 · Employee self-service · Ask HR · Announcements ×2 · Employee surveys (Question library, **Action plans**) · Documents | **gone** |
| Workflows | Approval Matrix · **Approvals inbox** · Workflow Studio | Approval Matrix · Workflow Studio |
| Connect | Integrations · Mapping · **Attendance connectors** · Zoho single sign-on · **Calendar providers** | Integrations · Mapping · Zoho single sign-on |
| System | Outgoing email server · New configuration · What's new · Plan & usage · Support access · Branding · Form builder · My Payobook page · PayAI can act | same |
| Platform settings | The left menu · Your company · Outgoing email server · AI providers ×2 · Form builder · PayAI can act | same |

Main Settings went from 54 cards to 26 on this database (not counting the Platform settings group, which repeats) (Tenants, Demo data and Review forms are not installed
locally). "Find a setting" still filters ("zoho" → Zoho single sign-on; "mapp" → Mapping). With
`pbst.group.v1 = "hr"` and `pbst.cat.v1 = "hiring"` the page opened on **Company** with no console error — after the
SF7 fix; before it, the same storage opened on Payroll.

### 5b Menu Settings pages (administrator)

| Menu | Before | After |
|---|---|---|
| Home | Announcements: Templates, Who looks after them | **Ask HR: Ask HR** · Announcements: Templates, Who looks after them |
| Calendar | My account: Personal connections · Company connections: Calendar providers | same |
| Payroll | Payment and statutory rules: Insurance & Tax, Bank layouts | same |
| People | Employee lifecycle: Documents, Journey checklists · Jobs and pay: Pay scales, Pay bands | Employee lifecycle: **Journeys**, Documents, Journey checklists · Jobs and pay: Pay scales, Pay bands |
| Hiring | Recruitment: Hiring set-up, Application forms, Countries · Assessment and offers: 3 cards | same (6) |
| Workforce | Leave and devices: Attendance connectors, Kinds of leave · Guided setup: Set up Workforce · Overtime rules: Overtime Ceilings | same + **Self-service: Employee self-service** |
| Expenses | Travel policy ×2 · Claim rules: How claims are paid | same |
| Insights | no Settings page on this database (no cards) | same |
| Compliance | Statutory rules: **Insurance & Tax** · Safeguards: Young worker rules | Safeguards: Young worker rules |
| Talent | Employee voice: Question library · Performance: Goal years, Goal templates | same |
| Learning | Communications ×3 · Course administration ×2 | same |

(Job structure needs `pb_org_structure`, not installed locally.)
Workforce › Employee self-service opens the settings form cut to that one section ("Employees enter project time…",
"Employees can clock in…"); unticking clock-in and pressing **Save** wrote the company setting (read back: on → off),
returned to Workforce settings; ticked again and saved (read back: on). "← Back to Workforce" returns to Workforce
settings. Home › Ask HR opens the form cut to "Who picks up Ask HR questions"; its way back returns to Home settings.

### 5c Doors kept
Talent › Voice › a closed survey (made locally for the walk) → tabs Overview · Who can answer · Results · **Action plans**;
the Action plans tab opens ("What we will do", New action plan). The approvals inbox action the Pay runs board opens
(`pb_approval_config.action_pb_approval_inbox`) opens "Approvals · Waiting for a decision". Its ⌘K row is unchanged.

### 5d Fail-safe
In the page, `MENU_HOMES.people.present` and `.workforce.present` were set to answer "not installed": the main Settings
grew back an **HR** group with Set up Workforce · Kinds of leave · Journeys · Employee self-service · Documents, and
Attendance connectors returned to Connect. A fresh page (the revert) has no HR group again.

### 5e Payroll manager without the administrator permission (`demo_change_en_US_…`)
Main Settings before: Group ×2 · Access & delegation · Salary Structures · Bank layouts · Kinds of leave · Employee
surveys (Question library, Action plans) · What's new, Plan & usage. After: Group ×2 · Access & delegation · What's new,
Plan & usage. The moved cards are on their menus for the same person: Payroll › Settings: Bank layouts; Workforce ›
Settings: Kinds of leave; Talent › Settings: Question library. No error doors, 0 console errors.

## Choices

- **Step 3 — descriptors KEPT, hidden by `RETIRED`.** `structures` and `payroll` stay in `CATEGORIES`. Removing them
  would have changed who can find Settings in ⌘K (`settings_palette.js` builds its gate from `CATEGORIES` groups;
  Salary Structures carries the HR user and payroll user groups) — a gate change the handover forbids — and old deep
  links `pb_lens: "structures"` would stop landing on the Payroll group. No existing test needed amending.
- **Step 4 — both**: the two cards are removed at source (`pb_approval_config` palette `inbox`, `pb_voice` palette
  `voice_actions`) AND listed in `RETIRED` as a belt. Every ⌘K row kept.
- `openNativeSection(actionService, card)` lives in `settings_homes.js`; both pages call it.
- Section order on a menu page is first-card order (Home shows Ask HR above Announcements). Left as is.

## Wording changed (old → new)

| Where | Old | New |
|---|---|---|
| ⌘K Journeys row (`pb_lifecycle`) | "Settings › HR" / vi "Cài đặt › Nhân sự" | "People › Settings" / vi "Con người › Cài đặt" (vi_VN.po msgid + msgstr; no id_ID entry existed) |
| Lessons (data.js → learn_content.json) ×3 | "Settings › HR › Documents" / "Cài đặt › Nhân sự › Tài liệu" | "People › Settings › Documents" / "Con người › Cài đặt › Tài liệu" |
| Lesson step | "Documents, under Settings › HR" | "Documents, under People › Settings" (+ vi) |
| Lessons ×3 | "Settings › Hiring › Hiring set-up" | "Hiring › Settings › Hiring set-up" (+ vi) |
| Lesson tip + answer | "Settings › Payroll defaults" / "Cài đặt › Mặc định tính lương" | "Settings › Pay run review" / "Cài đặt › Soát xét đợt lương" |
| Statutory lesson | "Access to Settings › Statutory" | "Access to Payroll › Settings › Insurance & Tax" (+ vi) |
| Structures lesson | "Settings › Salary Structures. …" / "Payroll or HR access to Settings." | "Salary structures are no longer listed in Settings, because a company on pay schemes needs none. …" / "Payroll or HR access." (+ vi) |
| Settings guide, Payroll group | "Formula Engine, Salary Structures, Statutory and Payroll defaults…" | "Formula Studio, Attendance approvals and Pay run review… Insurance & Tax and Bank layouts are in Payroll › Settings." (+ vi) |
| Settings guide, HR group | "Hiring set-up, Announcements, Journeys… Documents…" | "Usually not shown: each menu has its own Settings page now…" (+ vi) |
| PayAI product facts (`payroll_ai_engine.py`) | Settings category list; "Settings › Payroll defaults"; "Settings › Hiring › Hiring set-up"; "Settings › Salary Structures…"; "Settings › HR › Documents" ×2 | the new main Settings groups + each menu's Settings; "Settings › Pay run review"; "Hiring › Settings › …"; "no longer listed in Settings"; "People › Settings › Documents" |

No new user-visible string contains "Odoo". New screen words: section titles "Self-service", "Announcements",
"Ask HR" (all three already translated in other modules' vi catalogues, which the web client merges).

## Deviations

1. **Release carried by Codex's run of `815c15802`** (see Release) instead of my own `tools/release.sh` call.
2. **Two more modules than the handover's release line**: `pb_learn` (regenerated lessons, SF8) and
   `pb_payroll_ai_insights` (PayAI's facts named the old places). Step 5 asked for the lesson text; PayAI is the same
   facts in a second copy.
3. **SF7 fix in `_resolve`** (settings_hub.js): without it 5a's "lands on the first group" failed (it landed on Payroll).
4. Three ⌘K rows still say just "Settings" (SF10) — not changed, to keep two more modules out of this release.

## Release

**I did not run `tools/release.sh` myself.** When my suites finished, `/opt/deploy-notes.md` showed Codex's release
START at 12:48 UTC of commit `815c15802` — a commit AFTER mine on `19.1` — naming exactly my six modules (plus
`pb_payroll_templates`, `pb_payrun_wizard`). Waiting for it was the handover's rule; releasing my `58dc61dd5` after it
would have copied OLDER `pb_learn` / `pb_payroll_ai_insights` files over Codex's newer ones. My four core modules are
byte-identical between `58dc61dd5` and `815c15802` (git tree ids equal); `pb_learn` and `pb_payroll_ai_insights` at
`815c15802` contain my changes plus Codex's.

Result line (Codex's run, `/tmp/pbrel-20261206-124802-98586`):
`2026-12-06 12:57 UTC | Codex | DONE | pb_approval_config,pb_learn,pb_lifecycle,pb_payroll_ai_insights,pb_payroll_templates,pb_payrun_wizard,pb_settings,pb_voice | payobook,payobook_template,p0clone,rize,sudima | 552s down, 570s total | tier=normal commit=815c158…` — result file **OK**.

My own checks after it:
- Content: the six module trees on the server hash byte-identical to `815c15802` (skipping `__pycache__`, `*.pyc`,
  `.DS_Store`). `settings_homes.js` present; live lessons carry "People › Settings › Documents" ×3 and no
  "Settings › Payroll defaults"; PayAI's facts carry "Settings › Pay run review" and no "Settings › HR".
- Versions, all five databases (payobook, payobook_template, p0clone, rize, sudima), installed = manifest:
  pb_settings 19.0.1.10.7 · pb_approval_config 19.0.1.10.4 · pb_voice 19.0.1.1.1 · pb_lifecycle 19.0.1.22.1 ·
  pb_learn 19.0.20.13.8 (Codex's bump on top of my .7) · pb_payroll_ai_insights 19.0.3.14.4 (Codex's on top of my .3).
- Log: 890 lines since 12:48 UTC, 0 ERROR / CRITICAL / Traceback.
- Sites: payobook.com, rize, sudima, p0clone → 200 on `/web/login`.

Live walk on payobook.com (QA login, headless browser, password read at run time and never written): with
`pbst.group.v1 = "hr"` remembered, Settings opened on **Company**. Groups: Company (Companies, Tenants · Your company ·
AI providers ×2 · Your group, Exchange rates) · Access (The left menu · Vendors · Access & delegation) · Payroll (Formula
Studio · Attendance approvals · Pay run review) · Workflows (Approval Matrix · Workflow Studio) · Connect (Integrations,
Mapping · Zoho single sign-on) · System (Outgoing email server · New configuration · What's new, Plan & usage · Branding ·
Form builder, My Payobook page · PayAI can act · Demo data). No HR group. Workforce › Settings: Attendance connectors,
Kinds of leave · Set up Workforce · **Employee self-service** · Overtime Ceilings (Employee self-service opened its form;
Discard returned to Workforce settings; nothing saved on live). People › Settings: **Journeys**, Documents, Journey
checklists · Job structure, Pay scales, Pay bands. Home › Settings: **Ask HR** · Templates, Who looks after them.
Payroll › Settings: Insurance & Tax, Bank layouts. Compliance › Settings: Young worker rules only. Console: 0 errors.

## Verified by running vs assumed

Ran: the suites above; the generator `--check` after every rebase; every 5a–5e step locally; the post-release checks;
the live walk. Not run by me: the release itself (carried by Codex's run of a later commit, above).
Assumed (not walked): Tenants, Demo data, Review forms and Job structure cards (not installed locally) follow the same
rules — they are ordinary cards of categories the list names (Review forms = `reviews` → Talent) or does not name
(Tenants, Demo data stay in the main Settings). The Pay runs board's own button was not clicked (needs a run waiting on
the walker); it calls the same action that was opened.

## For P2 (architect)

1. Lesson **L33 "Salary structures, and when you need one"** and its station still teach a screen that now has no
   door in the product (no menu, no ⌘K row, no Settings card). Retire the lesson, or give the screen a door?
2. The Learn practice copy of Settings (`hub_settings.tabs` in data.js, fixture.js/screens.js) still lists the old
   Payroll/HR categories as tabs; P2 redraws the page anyway — rewrite the practice copy with it.
3. ⌘K place words (SF10): Bank layouts → "Payroll › Settings", Kinds of leave → "Workforce › Settings".
4. A HubShell menu page's way back reads "Back to Workspace settings" (the lens title); Workforce says "Back to
   Workforce". P2's guided page should name the menu.
5. The handover's Company list omits **AI providers**; it is workspace-wide and stays in the main Settings.
6. Coordination: PLAINWORDS (Codex) rewrites the same lesson file; my place-name edits will show up to its
   `apply_english.py` as stale `old` text where it had queued a rewrite of those steps.
