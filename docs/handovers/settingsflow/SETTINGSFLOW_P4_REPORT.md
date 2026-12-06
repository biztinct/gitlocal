# SETTINGSFLOW P4 — report ("First time": needed-first steps, Check and go live, new tenants land here)

Built from `SETTINGSFLOW_P4_HANDOVER.md` in worktree `gitlocal-worktrees/settingsflow` (branch `settingsflow`).
Ledger: `SETTINGSFLOW_LEDGER.md` (new gotchas SF31–SF37).

## 1. Commits on `19.1`

| Commit | What |
|---|---|
| `8d6ac33fd` | handover, ledger SF-R13..R15, programme state (the architect's commit) |
| `90848dd7d` | SETTINGSFLOW P4: First time — needed-first steps, Check and go live, new tenants land on Settings — **released** |
| this commit | this report, programme state |

`origin/19.1` did not move during the build; pushed fast-forward (`dea208ee6..90848dd7d`), nothing rewritten.

## 2. Tests (local, `~/odoo19`, fresh copies of `sf_base`)

Same command each side: `-i pb_tenants -u <17 suites> --test-enable --test-tags /<suite>,… --stop-after-init`.
Before = `8d6ac33fd`'s `pb_settings`, `pb_guided_studio`, `pb_tenants` (`git archive`), every other module the same
tree; after = this branch. Suites: P3's seventeen + `pb_tenants`.

| Suite (odoo.tests.stats) | Before | After |
|---|---|---|
| pb_settings | 159 | **185** (16 new tests; the counter moves by 26) |
| pb_guided_studio | 9 | **10** (test_29) |
| pb_tenants | 469 | **474** (3 new tests; the counter moves by 5) |
| pb_payslip_review | 11 | 11 |
| pb_ask_hr | 45 | 45 |
| pb_timesheet_approval | 51 | 51 |
| pb_payai_actions | 323 | 323 |
| pb_payroll_ai_insights | 173 | 173 |
| pb_learn | 532 | 532 |
| pb_training | 728 | 728 |
| pb_hiring | 803 | 803 |
| pb_new_hire | 223 | 223 |
| pb_leave_setup | 100 | 100 |
| pb_workforce_setup | 122 | 122 |
| pb_workforce_workspace | 24 | 24 |
| pb_pay_delivery | 145 | 145 |
| pb_me_portal_comm | 22 | 22 |
| pb_hub | 44 | 44 |
| **total** | 3085 run — 47 failed, 55 errors | 3105 run — 47 failed, 55 errors, **the same 101 test names** (diffed) |

The 101 baseline failures are the P3 report's 98 names (pb_hiring, pb_hub, pb_learn, pb_leave_setup,
pb_me_portal_comm, pb_new_hire, pb_pay_delivery, pb_payroll_ai_insights, pb_payai_actions "PayAI is not configured",
pb_ask_hr, pb_timesheet_approval; list in `SETTINGSFLOW_P3_REPORT.md` §2) plus three, all on the BEFORE side too: the two `pb_tenants` capacity tests now in the run
(`TestAlerts.test_t8_a_full_machine_refuses_the_next_customer`, `test_t8_the_capacity_reading_is_real` — they read
this laptop's disk) and `pb_hub` `TestHubKitStaticGates.test_every_palette_entry_points_at_a_registered_action`
(it walks the sibling module folders, which are symbolic links in the frozen before / after folders used here — the same failure on both sides). None is new; none disappeared. The full after-run used the commit before deviation 1 (Tenant
administrators); the three changed suites were run again on the released commit `90848dd7d` on a fresh copy
(`sf_p4_final`): pb_settings 185, pb_guided_studio 10, pb_tenants 474 — only the same two `TestAlerts` failures.

New tests:
- `pb_settings/tests/test_setup_progress.py` (16 tests)
  - **T1** `test_t1_nothing_confirmed_then_confirm_and_undo` — main's needed list follows the table order and the
    reader's rights; Access & delegation is the only confirmable step; "This is right" stores `<uid>|<date>` and
    counts as done; its Undo removes it. `test_t1b` — a company still called "My Company" with no country is not
    done; named + country is. `test_t1c` — only needed steps without a rule can be confirmed (Formula Engine, Your
    company, a non-needed ref, junk → refused). `test_t1d` — the page's own list (`visible`) is what is counted.
  - **T2** `test_t2_data_rules_follow_the_records` — job, leave kind and goal year: none → not done; one created →
    done (and the Workforce page answer follows). `test_t2b` — every rule names a needed step; only Access has none.
  - **T3** `test_t3_go_live_refuses_then_marks_and_moves_only_settings_admins` — refused while Access is To do; then
    live (`pb_settings.live = <uid>|<date>`), an administrator whose first screen was Settings now starts on Home,
    an administrator with another first screen and a non-administrator on Settings are untouched.
    `test_t3b` — a menu's Finish sets `pb_settings.live.home`, moves nobody, leaves main not live; unknown page refused.
  - **T4** `test_t4_non_administrators_may_read_but_not_press` — a basic user gets `AccessError` from `confirm_step`
    and `go_live`; `can_confirm` false; only steps on their page are counted; a pay-scheme step they may not read is
    not counted (and is `skipped` when their page shows it); a Tenant administrator (role, no platform permission)
    may confirm and finish; the live flag is read for everybody.
  - **T5** `test_t5_an_existing_database_is_marked_live` (main + every installed menu, idempotent),
    `test_t5b_the_tenant_template_is_never_marked` (`pb_tenants.template_db` = this database → nothing; without the
    parameter the default name rule decides), `test_t5c` (the migration calls it, only on upgrade; version 1.13.0).
  - **T7** `TestEmailRuleR13` — no server + failures → "Not set up here" + amber, `on: false`; quiet → "Off on
    purpose", no amber; a working sender → `on: true`, amber only with failures, none when quiet.
  - **T8** `TestFirstTimeStatic` — every new `_t` and template word is in `pb_settings.pot` AND `vi_VN.po`; no "Odoo";
    icons exist; no emoji; the server's words are in the `.pot`; the mode is remembered per page in `sessionStorage`;
    the page uses `GsDone`, `GsRing`, `fold`, `meter`, the `primary` slot; Learn's place contract has no mode in it.
- `pb_guided_studio/tests/test_static.py::test_29_first_time_parts_are_additive` — `meter`, `fold`, `nextKey` /
  `backKey`, `GsRing`, `GsDone`'s optional second button; without them the code paths are the old ones; the fold adds
  no words of its own.
- `pb_tenants/tests/test_settings_first_time.py` (**T6**, 3 tests) — the administrator's first screen is Settings when
  it exists, else the dashboard (patched `env.ref`); the clone's `pb_settings.live*` / `pb_settings.confirmed.*` rows
  are removed and nothing else (`pb_settings.email_quiet` stays).

**T9 — the two tests deliberately updated for SF-R13:** `TestInlineEmail.test_t6_no_server_is_neutral_a_real_server_warns`
is now `test_t6_failures_warn_unless_the_site_is_quiet` (no server + failures is amber now; quiet is calm), and
`TestStepFacts.test_t3_outgoing_email_follows_the_readers_rights` keeps its assertions (it still names a server, so it
passes unchanged) — only its SF-R12 comment was rewritten. Nothing else was amended.

## 3. Data rules — shipped and dropped

All read under the reader's own rights (no `sudo`); a rule the reader may not read, or whose model is not on the
database, makes that step **not counted** for them (and, when their page shows it, `skipped`: First time leaves it
out rather than call it "ready").

| Page | Step | Done when (shipped) |
|---|---|---|
| Main | Your company | name set, not "My Company" / "YourCompany", and a country |
| Main | Access & delegation | **no data rule** → "This is right" (handover) |
| Main | Formula Engine | ≥ 1 pay scheme in state active (`hr.formula.config`) |
| Main | Approval Matrix (step "Approvals") | ≥ 1 live route for this company (`biz.approval.binding` active) — the fact's own "in use" |
| People | Job structure | ≥ 1 job (`hr.job`); the step exists only where its action exists (`pb_org_structure`) |
| People | Documents | ≥ 1 letter template (`pb.letter.template`) |
| Hiring | Hiring set-up | ≥ 1 Payobook hiring stage (`hr.recruitment.stage` with `pb_key`) |
| Hiring | Countries | ≥ 1 hiring country rule with a recruiter (`pb.hiring.country.rule`; inactive rules not counted) |
| Payroll | Bank layouts | a layout of **this company's own**, or a bank file this company made with a layout. The shipped layouts alone (no company) are not "in use" |
| Payroll | Insurance & Tax | ≥ 1 **published** tax table for this company and its country's code |
| Workforce | Set up Workforce | the set-up studio's own finish: `res.company.pb_wfs_live_on` (roster first published from the studio); where that studio is absent, ≥ 1 shift |
| Workforce | Kinds of leave | ≥ 1 kind switched on (`hr.leave.type` active) |
| Talent | Goal years | ≥ 1 goal year open (`pb.goal.cycle` state open) |
| Learning | Country packs | ≥ 1 pack switched on for this company — Learning's own switch `pb_training.pack.<cc>.<company>` = 1 (a system parameter: only an administrator can read it; others do not get the step) |

**Dropped:** none of the table's rules. Access & delegation had none by design.

## 4. Needed / done per page

Counts are "done of needed" as the server reads them for each database's own `base.user_admin` (the needed steps
that user may check; SF-R8). **Read only**: computed in an odoo shell that rolled back; nothing pressed or saved.

**Local `sf_base` copy** (`sf_p4_quick`, local admin): main 3 of 3 (Formula Engine not readable by this admin, SF35) ·
Payroll 0 of 1 (Insurance & Tax not readable) · People 1 of 1 (no `pb_org_structure`) · Hiring 1 of 2 · Workforce
1 of 2 · Talent 0 of 1 · Learning 0 of 1 · Home, Calendar, Expenses, Insights, Compliance: none needed (set up). The
walk user with the Formula role: main **4 needed**, 3 done (Access & delegation to do).

**Live (2026-12-06 20:2x UTC):**

| Page | payobook | payobook_template | p0clone | rize | sudima |
|---|---|---|---|---|---|
| Main | 3 of 4 (Access to do) | 1 of 3 (Your company, Access to do) | 1 of 3 (same) | 3 of 4 (Access) | 2 of 4 (Access, Formula Engine) |
| Payroll | 0 of 2 | 0 of 1 | 0 of 1 | 0 of 2 | 0 of 2 |
| People | 2 of 2 | 1 of 2 (Job structure) | 1 of 2 | 2 of 2 | 1 of 2 |
| Hiring | 2 of 2 | 1 of 2 (Countries) | 1 of 2 | 2 of 2 | 1 of 2 |
| Workforce | 1 of 2 (Set up Workforce) | 1 of 2 | 1 of 2 | 1 of 2 | 1 of 2 |
| Talent | 1 of 1 | 0 of 1 | 0 of 1 | 0 of 1 | 0 of 1 |
| Learning | 1 of 1 | 0 of 1 | 0 of 1 | 0 of 1 | none readable |
| Home, Calendar, Expenses, Insights, Compliance | none needed | none | none | none | none |
| Live? | yes, every page | **no** (template) | yes | yes | yes |

All four live databases open in **Later on** (they are live), whatever is still "to do". On payobook_template and
p0clone `base.user_admin` is archived and the template's Your company is the template's own; a new tenant's company is
renamed by provisioning (`_step_configure`) before its administrator signs in.

## 5. Flags per database after the release

Read on the server after the release (`ir_config_parameter`):

| Database | `pb_settings.live` | `pb_settings.live.<menu>` | `pb_settings.email_quiet` |
|---|---|---|---|
| payobook | set (`1|2026-12-06`) | all 11 menus | — |
| payobook_template | **NOT set** | none | — |
| p0clone | set | all 11 | **1** |
| rize | set | all 11 | — |
| sudima | set | all 11 | **1** |

The post-migrate logged its rule on each database: no database has `pb_tenants.template_db`, so the default name
decided — "payobook_template is the tenant template (default template name (payobook_template)): nothing marked
live"; the other four "is not the tenant template … marking it live".

**§6.1, the exact command** (as `postgres` on the server, once per database `sudima`, `p0clone`; the second insert
tells every running worker to drop its cached parameters, SF31):

```
sudo -u postgres psql -d <db> -v ON_ERROR_STOP=1 -qc "BEGIN;
  INSERT INTO ir_config_parameter (key, value, create_uid, write_uid, create_date, write_date)
  VALUES ('pb_settings.email_quiet', '1', 1, 1, now() at time zone 'utc', now() at time zone 'utc')
  ON CONFLICT (key) DO UPDATE SET value = '1', write_date = now() at time zone 'utc';
  INSERT INTO orm_signaling_stable DEFAULT VALUES; COMMIT;"
```

## 6. Tenant provisioning, and W5

`pb_tenants/models/service.py`:
- `_step_configure` now calls `_settings_first_time(env, say)`: every `pb_settings.live*` and
  `pb_settings.confirmed.*` parameter of the clone is deleted (belt and braces — the template never carries one,
  because the post-migrate skips it). The provisioning log says "Settings flags cleared: N." when there were any.
- `_step_admin` sets the administrator's home with `_admin_first_screen(env)`: `pb_settings.action_pb_settings_hub`
  when the tenant has it, else `pb_dashboard.action_pb_dashboard` (as before).
- **W5** on `sf_p4_quick` (an `sf_base` copy with `pb_tenants` installed and P4 upgraded, so the post-migrate had
  marked it live — 12 flags): the two helpers were run exactly as provisioning runs them (odoo shell): "Settings
  flags cleared: 12."; the walk user's first screen became the Settings action. Sign-in at `/bizapp` (no action) →
  **Settings in First time**: "2 of 3 needed done" (Your company, Approvals done; Access & delegation needed; Formula
  Engine not this user's to check, SF35). "This is right" on Access → Check and go live → Go live → "DEMO Farms is
  live". Signing in again at `/bizapp` → **Home** (Pulse): Go live moved the administrator to Home.

## 7. Email result per database (SF-R13)

Read only, as each database's `base.user_admin` (§4's shell), after the release:

| Database | Sender | Failed this week | Outgoing email step now |
|---|---|---|---|
| payobook | none | 77 | **amber** "77 failed this week"; "Sends with: Not set up here"; lead "Email is off here. Open to set up a sender." — as the owner asked (seen live, §8) |
| payobook_template | none | 0 | calm, "Not set up here", lead "Email is off here…" |
| p0clone | none, **quiet** | 1 | calm, "Sends with: **Off on purpose**", no amber |
| rize | its own server "Rize — support@payobook.com (Zoho)" | 0 | names it, "Emails come from: support@payobook.com", lead "Works already…", no amber |
| sudima | none, **quiet** | 13 | quiet set; its `base.user_admin` gets no email facts (not a platform administrator there), so the step shows no facts to that user — with the quiet flag, nobody sees amber there |

## 8. Release

Deploy notes read first: the last release before mine was SETTINGSFLOW P3 (17:12 UTC); no Codex release since, so I
released (SF11). Line written by the script:

`2026-12-06 20:11 UTC | Opus SETTINGSFLOW P4 | START … 20:19 UTC | DONE | pb_settings,pb_guided_studio,pb_tenants | payobook,payobook_template,p0clone,rize,sudima | 501s down, 516s total | tier=normal commit=90848dd7d backup=nightly` — **RESULT: OK**.

**Versions** (installed = manifest): pb_settings 19.0.1.13.0 ×5 · pb_guided_studio 19.0.1.6.0 ×5 · pb_tenants
19.0.2.5.2 on payobook (not installed on the other four, as before).

**Content**: the three module trees on the server hash byte-identical to `90848dd7d` (skipping `__pycache__`, `*.pyc`,
`.DS_Store`). Server log since 20:11 UTC: 0 ERROR / CRITICAL lines (only the usual `_sql_constraints` warnings).
All five warmed with 200.

**Live look on payobook.com** (QA login, headless browser, password read at run time and never written; only rail
steps clicked — no switch, no Go live, no "This is right", no test email):
- Settings opens in **Later on** (switch shows "Later on" pressed), on At a glance.
- At a glance: "20 settings working · 1 need attention · 11 menus"; the amber row "Outgoing email: 77 failed this
  week · Fix it"; 11 menu tiles, each with a full ring and "**Set up**".
- Outgoing email: amber in the rail ("77 failed this week"), lead "**Email is off here. Open to set up a sender.**",
  "Sends with: Not set up here".
- Console: 0 errors.
- rize: no QA login there; look done read-only through the server (§7): no amber, its sender's name shows.

## 9. Browser walk (local `sf_p4_ui` = `sf_base` + this branch, assets purged, headless shell over CDP)

0 console errors on every walk, except two **warnings** from other modules on the local copy (`pb_home_hub` /
`pb_payhub`: "could not read the period state" — a local copy with no pay periods; not Settings code).

| # | Result |
|---|---|
| W1 | With the live flags removed and the walk user given the Formula role on its copy: main Settings opens in **First time** on the first step not done, Access & delegation. Top bar "3 of 4 needed done" + meter + switch "First time / Later on". Rail: NEEDED FIRST · 3 OF 4 (Your company Done, Access & delegation Needed first, Formula Engine Done, Approvals Done) · READY WITH DEFAULTS · 16 "Show 16 more" · FINISH "Check and go live / Last step". Next walks the four: "Next: Access & delegation" → "Next: Formula Engine" → "Next: Approvals" → "Next: check and go live". "This is right" on Access → toast "Access & delegation marked as right · Undo", rail "4 of 4"; Undo → "Changed back", Access back to "Needed first". "Show 16 more" lists the 16 defaults ("Default is ready"), "Fold away" folds them. Check and go live: "Still needed: Access & delegation." with one row per step (icon, title, value, Done / To do / Default, Change); **Go live disabled**. |
| W2 | Access marked right → "Everything needed is in. The rest works on defaults.", Go live enabled → asks "Go live now? · People can sign in and pay can be run. You can change anything later. · Cancel · Go live" → done card "**DEMO Farms is live** · Each area's own settings are next, whenever you are ready. · See every setting · Go to Home", then a tile per menu with a ring. Reload → **Later on** (switch shows Later on pressed). At a glance tiles: Home / Calendar / Expenses / Compliance "Set up" (full ring), Payroll "0 of 2 needed done", People "1 of 1 needed done", Hiring "0 of 1", Workforce "1 of 2" (half ring), Talent "0 of 1", Learning "0 of 1". |
| W3 | People tile → People › Settings in First time (People not live): **1 needed** locally (Documents, done) — Job structure is not on the page here because `pb_org_structure` is not installed on `sf_base` (true answer); "Ready with defaults · 4"; opens on Check and finish ("Everything needed is in…"), Finish asks "Finish setting up People? · You can change anything later from this page." → "**People is set up** · You can change anything later from this page. · See every setting". Back on main, the People tile reads "**Set up**". Workforce, Hiring and Payroll pages also open in First time (Workforce: Set up Workforce needed, Kinds of leave done; Payroll: Bank layouts + Insurance & Tax). |
| W4 | People switched to Later on → `pbst.mode.people = later`, main unaffected (`pbst.mode.main` unset); main switched to First time → `pbst.mode.main = first`, People still `later`; reload main → still First time (the done card, main being live). |
| W5 | See §6. |
| W6 | Local server row active + 1 failure: "Sends with: Payobook's mail", lead "Works already…", amber "1 failed this week", At a glance "1 need attention". Server row archived: "Sends with: Not set up here", lead "**Email is off here. Open to set up a sender.**", still amber, At a glance "1 need attention". `pb_settings.email_quiet = 1` (set through the ORM, SF31): "Sends with: **Off on purpose**", no amber, lead "Email is off here…", At a glance "19 settings working · 0 need attention". Restored. |
| W7 | Base code vs this branch, same database copy: the shell's outerHTML for Add employee (9,688 chars), Leave policies (222) and Workforce setup (1,305) is byte-identical (same hash) — the last two open on their own start state for this user, identical on both sides. Later on unchanged from P3: At a glance "19 working · 1 need attention · 10 menus", Pay run review "30%", Attendance approvals "Approved weeks only", PayAI can act "Nothing yet", Outgoing email amber. |
| W8 | 1440 px: three columns (236 / 736 / 328). 1000 px: rail + stage (210 / 670), side below. 700 px: one column, the rail a sideways strip; nothing scrolls sideways at any width, the Check rows fit (698 / 632 / 578 px). Found and fixed at 700 px: in First time the main page's empty rail-top box still took 220 px of the strip (shell: `.pbgs-rail-top:empty { display: none }`). Vietnamese: "Đã xong 3/4 bước cần làm", "Lần đầu / Về sau", "CẦN LÀM TRƯỚC · 3/4", "Sẵn sàng với mặc định · 16", "Hiện thêm 16", "Kiểm tra và đi vào hoạt động", "Đã đúng", "Tiếp: Bộ máy công thức", "Vẫn cần: Quyền truy cập & bàn giao.", pills "Xong / Cần làm". |

## 10. Deviations

1. **Who may press "This is right" and "Go live".** The handover says system-only. A new tenant's administrator
   loses the platform permission to the provisioning rails (`_apply_rails_to`: Tenant administrator role instead) —
   the very person First time is for could not have finished it. Allowed: a platform administrator **or** the
   customer's own Tenant administrator (`pb_vendor_access.role_tenant_administrator`), the same pair the Outgoing
   email pop-up allows. Go live's move to Home covers both kinds of administrator. Everybody else: `AccessError`
   (T4), and the page disables Go live with "Only an administrator can do this."
2. **The page's own flags are read with `sudo()`** (`pb_settings.live*`, `pb_settings.confirmed.*`, as booleans
   only). A payroll manager may not read system parameters, and without the live flag their Settings would open in
   First time on a live database. The data rules themselves never use `sudo` (SF-R8); the writes of the flags are
   done with `sudo` only after the administrator check.
3. **Needed steps the reader may not check are left out of First time** (`skipped`), not listed under "Ready with
   defaults" — e.g. Formula Engine for an administrator without the Formula role (SF19/SF35): calling it "Default is
   ready" would be untrue.
4. **Bank layouts "in use"** = a layout of this company's own or one used for this company's bank file; the shipped
   layouts (no company) do not count, so the fact can say "Layouts: 10" while the step is still needed.
5. **First time opens on the first needed step not done** (else Check and go live), not on a remembered step —
   the standard's "a draft reopens at the first unfinished step".
6. Shell additions beyond the handover's list (all additive, SF-R9, W7 byte-identical): `meter` (the top bar's
   "n of m needed done"), `fold` (the Show N more / Fold away button and the folded group's heading), `nextKey` /
   `backKey` options (Next / Back skip folded steps), `GsDone`'s second button optional (a menu's done card has one
   button), `.pbgs-rail-top:empty` hidden.
7. Check rows show the step's live value; a step with no live fact shows no value line (not its lead).
8. The rail's status line in First time is "Done" / "Needed first" / "Default is ready" (the mock-up's words), not
   the live fact; the live fact stays in the step and on the Check rows.

## 11. Open questions for P5 (Learn catch-up) and close-out

1. Learn's practice copy of Settings, the Settings screen guide ("Start at At a glance…") and PayAI's Settings
   paragraph do not know First time yet (a new tenant now lands on it). P5 non-goal here; P5 should add First time,
   "This is right", Check and go live and the switch.
2. Insurance & Tax can never be done for a company whose country has no statutory tables (e.g. a country outside
   VN / ID / IN / SG / MY / TH / KH / PH), and it has no "This is right". Allow "This is right" when the country has
   no pack, or drop the step for such companies?
3. Set up Workforce is done only when the Workforce set-up studio published a roster (its own finish). A company
   that built shifts by hand stays "Needed first" until it runs the studio. Keep, or count ≥ 1 shift as well?
4. payobook.com now shows the Outgoing email step amber ("77 failed this week", "Email is off here") as the owner
   asked; At a glance counts it as "1 need attention".
5. The handover's own counts assumed a full install; locally People has 1 needed step (no `pb_org_structure`) and
   Hiring set-up is not checkable by the walk user (no hiring role) — true answers, stated in §4.

## 12. New gotchas

SF31–SF37 in the ledger: SQL-written parameters are cached by a running server (SF31 — used for §6.1), no JS globals
in OWL templates (SF32), post-migrate sees dependants as `to upgrade` (SF33), `action_id` is an `ir.actions.actions`
(SF34), needed steps the local users may not read (SF35), every upgraded `sf_base` copy is marked live (SF36), walk
warm-up and the "Later" / "Later on" button clash (SF37).
