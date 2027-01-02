# SETTINGSFLOW P1 — One home per setting

Read first: `SETTINGSFLOW_PROGRAM.md` (owner decisions 1–7, binding) and `SETTINGSFLOW_LEDGER.md` (SF-R1…R6, SF1…SF4).
Worktree: `/Users/adity/Documents/GitHub/gitlocal-worktrees/settingsflow`, branch `settingsflow` (from origin/19.1 024d2491a).
Do NOT work in the main checkout (SF2).

## 1. Goal

Every setting shows in exactly one place. Card LOOK is unchanged in this phase (the guided studio is P2).
After P1, for a system administrator on payobook:

- **Main Settings** (`pb_settings_hub`) shows only: Company (Your company, Companies/Tenants, Group + Exchange
  rates), Access (Access and delegation, The left menu, Vendors), Payroll (Formula Studio, Attendance approvals,
  Pay run review), Workflows (Approval matrix, Workflow Studio), Connect (Integrations, Mapping, Zoho single
  sign-on), System (Guided setup, Outgoing email, Branding, Form builder + My Payobook page, PayAI can act, Demo
  data, About Payobook). **The HR group is gone** (nothing left in it).
- **Menu Settings pages** gain: Workforce › Settings + Employee self-service; People › Settings + Journeys;
  Home › Settings + Ask HR. Compliance › Settings LOSES Insurance and tax (Payroll › Settings keeps it).
- **Retired from Settings entirely**: Salary structures, Payroll settings (Payroll defaults), Approvals inbox,
  Survey action plans. Their screens/actions/records/menus stay (SF-R3).

Non-goals (binding): no new look, no studio, no inline settings, no server model changes, no change to who may open
what (gates unchanged), no change to the server-side platform-only lists in `pb_settings/models/pb_settings.py`.

## 2. Verified plumbing (do not re-derive)

- `pb_settings/static/src/js/workspace_settings.js`
  - `catalogue` L16–27: menu key → list of refs; a ref is a category key, or `cat/card` for one card.
  - `workspaceSections` L28–41: per menu, `[section title, [card ids or "*"]]`; a card matching nothing takes
    `card.section` (= its category label).
  - `resolveWorkspaceCards` L83–112: filters `allCategories()` by `catalogue[key]`; collects `xmlids` from
    `c.xmlid` ONLY; keeps a card if `c.tag ? actions.contains(c.tag) : present[c.xmlid]`. **Native cards fail both**
    (no tag, no xmlid) — see SF3.
  - `WorkspaceSettings.open` L141–147: lens / workforce-studio special case / `openHub({xmlid, tag, …})`. **No
    nativeSection branch.**
  - The patch of `HubShell.setup` (after L150) adds the Settings lens to any hub whose `config.key` is in
    `catalogue`. Hub config keys = menu keys: home `pb_home_hub`, calendar `pb_shared_calendar`, pay
    `pb_pay_hub`, people `pb_people_hub`, hiring `pb_hiring_hub`, expenses `pb_expenses_hub`, insights
    `pb_insights_hub`, compliance `pb_compliance_hub`, talent `pb_talent_hub`, learning `pb_learning_hub`
    (client-action tags). Workforce is NOT a HubShell: `pb_workforce_workspace/static/src/workspace.js:24` registers
    lens `workspace_settings` in `registry.category("pb_mission_lens")` with `props.workspace: "workforce"`, and
    calls `workspaceCards(…, "workforce")` (L249–252).
- `pb_settings/static/src/js/settings_hub.js`
  - `CATEGORIES` L135–258. `structures` at L147, `payroll` (Payroll defaults) at L186.
  - `cardsOf(cat)` L705 → `_cardPresent`. This is the single choke point for what the main Settings draws
    (`categories`, `groups`, `filteredCards`, `platformGroup` all go through it).
  - `openCard` native branch L895–901 (doAction on `res.config.settings` with `form_view_ref
    base.res_config_settings_view_form` and `pb_settings_section`).
  - `PLATFORM_ONLY_CATEGORIES` L342 includes `"payroll"`: leave it (harmless fallback).
- `pb_settings/static/src/js/native_settings.js` L10–46: native categories `attendance_approvals`,
  `pay_run_review` (group payroll), `employee_self_service`, `ask_hr` (group hr), `zoho_sso` (integrations),
  `branding` (system); each one category with one card whose `id` = the category key; `groups:
  ["base.group_system"]`.
- Retire sites: `pb_approval_config/static/src/js/palette.js:64` (card `inbox` of category `approvals`);
  `pb_voice/static/src/js/voice_palette.js:70` (card `voice_actions` of category `voice`). The ⌘K rows
  (`approval_inbox`, voice rows) are NOT settings cards — keep them.
- Action plans already live on the surveys board: `pb_voice/static/src/js/voice_board.js` tab `plans`.
- Approvals inbox stays reachable from `pb_payruns`, `pb_records`, `pb_statutory`, `pb_tenants`, `pb_fund_payments`
  and ⌘K (`approval_inbox`).
- Visible wrong wording after the move: `pb_lifecycle/static/src/js/lifecycle_palette.js:46` sublabel
  `"Settings › HR"` (Journeys ⌘K row) → becomes `"People › Settings"`. Comment-only mentions of "Settings › HR"
  elsewhere: update when you touch the file, otherwise leave.
- Tests that pin the descriptor: `pb_settings/tests/test_settings.py` L135 (category key order), L167 (tag list
  includes `pb_structures`), L438 (`test_the_payroll_defaults_card_opens_the_unreachable_settings_form`), L462
  (`structures` model map), L647 (group map). `pb_approval_config/tests/test_static_contract.py` and
  `pb_voice/tests/test_voice_flow.py` mention inbox / voice_actions — read them; amend at the site with a one-line
  reason (SETTINGSFLOW P1, owner retired the card), never loosen into "contains".
- Versions now: pb_settings 19.0.1.10.6, pb_approval_config 19.0.1.10.3, pb_voice 19.0.1.1.0, pb_lifecycle
  19.0.1.22.0.

## 3. Build

1. **New file `pb_settings/static/src/js/settings_homes.js`** (add to the same asset bundle as
   `workspace_settings.js`, BEFORE it and before `settings_hub.js` if order matters — check the manifest). Export:
   - `MENU_HOMES`: menu key → `{ refs: [...], present: () => boolean }`. Refs, exactly:
     - `home`: `announcements`, `ask_hr`
     - `calendar`: `calendars`
     - `pay`: `bank_layouts`, `statutory`
     - `people`: `documents`, `journeys`
     - `hiring`: `hiring`
     - `workforce`: `workforce_workspace`, `leave_kinds`, `attendance_connectors`, `attendance_calculation`,
       `employee_self_service`
     - `expenses`: (none) · `insights`: (none) · `compliance`: (none — `statutory` removed, owner decision 2)
     - `talent`: `reviews`, `voice/voice_library`
     - `learning`: `learning`
     - `present`: `registry.category("actions").contains(<hub tag>)` per the tag list in section 2; workforce =
       `registry.category("pb_mission_lens").contains("workspace_settings")`. Evaluate lazily (at call time, not
       module load) — registries fill as modules load.
   - `RETIRED`: `["structures", "payroll", "approvals/inbox", "voice/voice_actions"]` (same ref syntax).
   - `matches(ref, cat, card)` (ref === cat.key || ref === `${cat.key}/${card.id}`), `isRetired(cat, card)`,
     `menuOwner(cat, card)` → the menu key whose `present()` is true and whose refs match, else `null`.
2. **`workspace_settings.js`**: `catalogue` becomes derived from `MENU_HOMES` (`refs`); delete the literal.
   Keep `workspaceSections`; add `workforce` section `[_t("Self-service"), ["employee_self_service"]]` and
   `home` sections `[[_t("Announcements"), ["comm_templates","comm_responsibles"]], [_t("Ask HR"), ["ask_hr"]]]`
   (check the real card ids in `pb_hr_comm/static/src/js/comm_palette.js:112–122`). In `resolveWorkspaceCards`:
   skip retired cards; add `viewXmlids` of native cards to `xmlids`; presence for a native card =
   `c.viewXmlids.some(id => present[id])`. In `open(card)`: a `nativeSection` card opens exactly like the main
   Settings does (move the doAction into an exported helper `openNativeSection(actionService, card)` in
   `settings_homes.js` and call it from both places).
3. **`settings_hub.js`**: `cardsOf(cat)` additionally drops a card when `isRetired(cat, card)` or
   `menuOwner(cat, card)` is not null. Remove the `structures` and `payroll` descriptors from `CATEGORIES`
   (SF-R3: descriptors only) — or keep them and let `RETIRED` hide them; choose ONE, say which in the report.
   If you remove them, remove `pb_structures` from the pinned tag list test and the payroll-defaults test with a
   one-line reason. A remembered rail group that no longer exists (`hr`) must land on the first group, no error.
4. **Retire cards at source**: remove card `inbox` from `pb_approval_config/static/src/js/palette.js` and card
   `voice_actions` from `pb_voice/static/src/js/voice_palette.js` (keeps `RETIRED` as a belt only; one of the two
   is enough — say which you did). Keep every ⌘K row.
5. **Wording**: `lifecycle_palette.js:46` → `_t("People › Settings")`. Grep user-visible strings (`_t(`,
   `string=`, `help=`, lesson text in `pb_learn` / `*_learn*.py` / `learn_manifest.py`) for the OLD place of any
   moved or retired card ("Settings › HR", "Payroll defaults", "Salary Structures" as a Settings place, "Approvals
   inbox" as a Settings card, "Action plans" as a Settings card) and update to the new place (SF-R6). If a msgid
   changes, update the vi/id `.po` entries in the same module per the PO rules (msgid + msgstr + correct module;
   never "Odoo").
6. Bump versions (patch level) of every module you changed.

## 4. Tests

Baseline first (before any edit), then after: full suites of `pb_settings`, `pb_approval_config`, `pb_voice`,
`pb_lifecycle`, and any module whose tests read the Settings descriptors or `workspace_settings.js` (grep tests
for `pb_settings_category`, `workspace_settings`, `SETTINGS_CATEGORIES`: at least `pb_workforce_setup`,
`pb_group`, `pb_leave_setup`). Only baseline failures may remain; name them.

New Python static tests in `pb_settings/tests/test_settings.py` (read the JS source like the existing gates do):
- T1 every ref in `MENU_HOMES` is a category key registered somewhere in the repo (grep `pb_settings_category` /
  `SETTINGS_CATEGORIES` registrations) or a `cat/card` whose card id exists.
- T2 no ref appears under two menus.
- T3 `statutory` is not under `compliance`; `employee_self_service` under `workforce`; `journeys` under `people`;
  `ask_hr` under `home`.
- T4 `workspace_settings.js` contains no literal catalogue (it imports `MENU_HOMES`).
- T5 the four retired refs are listed and the two retired cards are gone from their palette files.

## 5. Browser proof (local database, console open)

On a local copy with these modules upgraded, signed in as an administrator:
a. Main Settings: rail groups present = Company, Access, Payroll, Workflows, Connect, System (+ Platform settings if
   platform). No HR group. Payroll group shows exactly Formula Studio, Attendance approvals, Pay run review. Connect
   shows Integrations, Mapping, Zoho single sign-on. No Salary structures / Payroll settings / Approvals inbox /
   Action plans anywhere. "Find a setting" still filters. Set `localStorage pbst.group.v1 = "hr"`, reload: lands
   on the first group, no console error.
b. Each menu Settings page: Hiring (6, unchanged), People (Documents, Journey checklists, Journeys, Job structure,
   Pay scales, Pay bands), Workforce (+ Employee self-service, opens the scoped settings form, Save works, breadcrumb
   returns), Home (Announcements ×2 + Ask HR, opens scoped form), Payroll (Bank layouts, Insurance and tax),
   Compliance (Insurance and tax gone), Talent, Learning, Calendar, Expenses, Insights unchanged.
c. Talent › surveys board: Action plans tab still opens. Pay runs: approvals inbox link still opens.
d. Fail-safe: temporarily make one `present()` false (e.g. edit to a wrong tag locally) → that menu's cards come
   back in the main Settings. Revert.
e. A payroll manager without `base.group_system` (if the local DB has one): main Settings shows only what it showed
   before minus the moved/retired cards; no error doors.

## 6. Commit, release

Commit: "SETTINGSFLOW P1: one home per setting (menu Settings own their cards; retire 4 cards)". Commit the
`docs/handovers/settingsflow/` folder too. Append new gotchas to the ledger (SF5…). Rebase onto latest
`origin/19.1`, rerun the suites, then `git push origin HEAD:19.1` (never force). Before every push check staged files
for secrets/customer data (repo is public).

Release: `ssh Payobook19v2 cat /opt/deploy-notes.md` — a START without DONE → wait up to 20 minutes, then stop and
report. From a checkout whose HEAD is the pushed commit:

    WHO="Opus SETTINGSFLOW P1" tools/release.sh normal pb_settings,pb_approval_config,pb_voice,pb_lifecycle

(only the modules you actually changed). Do NOT release unless only baseline failures remain and 5a–5d pass. Not
`OK` → stop and report; do not improvise. Verify: module trees byte-identical to the commit; installed version =
manifest on every database where each module is installed (payobook, payobook_template, p0clone, rize, sudima);
no new ERROR/Traceback in `/var/log/odoo/odoo-server.log`; sites answer 200.

Live browser check on payobook.com (one walk of 5a + 5b Workforce/People/Home): use the QA login described in
`/Users/adity/.claude/projects/-Users-adity-Documents-GitHub-gitlocal/memory/payobook-qa-login.md` (sign in with
`fetch('/web/session/authenticate', …)`); never write that password anywhere. If the Chrome tab renders blank, read
`…/memory/chrome-mcp-hidden-tab.md`.

## 7. Report back (final message + `SETTINGSFLOW_P1_REPORT.md`, committed and pushed)

Commits; tests before/after per module with baseline failures named; the before/after card list of the main
Settings and of each menu Settings page (as seen in 5a/5b); choices made in steps 3 and 4; wording changed (old →
new, with `.po` entries); deviations and why; release result line + versions per database; what was verified by
running versus assumed; anything the architect should decide for P2.
