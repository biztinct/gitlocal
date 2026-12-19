# SETTINGSFLOW P2 — guided Settings pages ("Later on" mode)

Builder: one Opus subagent. Architect: Fable (in-session). Read first, all binding:
- `SETTINGSFLOW_PROGRAM.md` (owner decisions 1–7), `SETTINGSFLOW_LEDGER.md` (SF-R1…R10, SF1…SF13),
  `SETTINGSFLOW_P1_REPORT.md` (what P1 left).
- `docs/design/GUIDED_STUDIO_STANDARD.md` (the three-column standard) and
  `docs/handovers/shellmove/SHELLMOVE_LEDGER.md` (shell gotchas).
- Target look: `docs/design/settings-guided-poc.html`, **"Later on" mode only**. Serve it with
  `python3 -m http.server` from `docs/design/` and click through the Main, People and Workforce tabs before you code.
  The owner approved this look (Option 1 "Guided set-up").

Work in the worktree `/Users/adity/Documents/GitHub/gitlocal-worktrees/settingsflow` (SF2). Rebase on
`origin/19.1` first: P1 is at `e6e7db897`.

## 0. Rules that bind this phase (state them to yourself before coding)

- **White-label:** the word "Odoo" never appears in any user-visible string: labels, questions, leads, chips, toasts,
  empty states, `.po` msgstr. Technical identifiers keep their real names.
- **Plain words:** screen words, never code words. Each step has a title (today's label, SF-R7), a question, ONE
  lead line of about 8 words, and "where it shows" chips. No paragraph anywhere.
- **No new duplicates:** nothing P1 moved comes back to the main Settings (SF-R1, SF-R2). `settings_homes.js`
  stays the one list.
- **Shell:** use `pb_guided_studio`; do not copy it. Shell changes are additive only (SF-R9).
- **Facts are true (SF-R8).**
- Never "Odoo"; never a password in the repo; never deploy to `abm`; never `rsync --delete` into the addons root;
  never force-push `19.1`.

## 1. Scope

| # | What the owner sees | 
|---|---|
| 1 | **Main Settings** (the cog) becomes the three-column guided studio. Left: "Find a setting", then **At a glance**, then one step per category, under the group headings Company / Access / Payroll / Workflows / Connect / System (+ Platform for platform administrators). Middle: the step's question, a card of live facts, and one **Open** button per card in that category. Right: a summary card and a dark "Where this shows" card. |
| 2 | **Every menu's Settings page** (Home, Calendar, Payroll, People, Hiring, Workforce, Expenses, Insights, Compliance, Talent, Learning) becomes the SAME studio, one step per card, grouped by the sections in §4.3, in that order. |
| 3 | **At a glance** (main only): how many settings are working, which need attention (with "Fix it"), and one tile per menu that has its own Settings page — the tile opens that page. This is how the main Settings points at area settings without copying them. |
| 4 | Remembered place: coming Back from a screen opened with **Open** lands on the same step. |
| 5 | Small P1 left-overs: ⌘K place words for Bank layouts ("Payroll › Settings") and Kinds of leave ("Workforce › Settings") (SF10); the way back from a menu's Settings names the menu ("Back to People settings", SF10 / P1 open question 4); lesson L33 retired (SF-R10); lesson text that describes the OLD Settings layout (rail of seven group icons, cards, sections) rewritten to the new one (SF-R6). |

### Binding non-goals (do NOT do in P2)

- No settings answered in the middle column. Every step shows facts + **Open**. Inline switches, "Send a test",
  Ask HR premium: **P3**.
- No "First time" mode, no "Needed first", no "Check and go live", no sign-up landing: **P4**. Do not draw a
  First time / Later on switch.
- No "last changed by" line (needs per-setting audit; later).
- Do not redraw Learn's practice copy of Settings (P1 open question 2) — list it in the report as a follow-up.
- Do not change what any **Open** does. `PbSettingsHub.openCard` (settings_hub.js ~L898) and
  `WorkspaceSettings.open` (workspace_settings.js L139) keep their exact behaviour, gating, padlock and
  "Ask Payobook" path.
- Do not change which cards exist, their gates (`resolve_gates`, `resolve_actions`, feature gates) or
  `settings_homes.js` membership.

## 2. Verified plumbing (do not re-derive)

| Fact | Where |
|---|---|
| Shell: `useGuidedStudio(options)` + `GuidedStudio` component; props list | `pb_guided_studio/static/src/js/guided_studio.js:31`, `:206` |
| Shell template: top bar (back slot / crumbs / chip / saved / progress / skip / `top-extra` slot), rail `nav.pbgs-steps` (group `h3` when `step.group` changes; dot = number / tick / warn), stage header (eyebrow + h1 + lead) + `default` slot + footer, aside (`facts` + `example` slots) | `pb_guided_studio/static/src/xml/guided_studio.xml:3-69` |
| Shell props that already exist and you will use: `showSaved={false}`, `skip={show:false}`, `footer={false}`, `groups` (key→label), `crumbs`, `slots.back`, `rootClass`, `asideLabel`, `railLabel` | same |
| `.pbgs-steps` is `position: sticky; top: 72px` with no max-height: a 20+ step rail taller than the window cannot scroll | `guided_studio.scss:94` |
| `.pbgs` root is `height: 100%; overflow-y: auto` (the scroller) | `guided_studio.scss:27` |
| Shell users today (regression set): `pb_new_hire` (new_hire_studio.js), `pb_leave_setup` (policy_studio.js), `pb_workforce_setup` (setup_studio.js), `pb_hiring` (linkedin_job_slots.js), `pb_me_portal_comm` (backend/studio.js) | grep `useGuidedStudio` |
| `pb_guided_studio` and `pb_settings` are installed on all five databases (checked live 2026-12-07). `pb_settings` does NOT depend on `pb_guided_studio` yet: add it to `depends`. No cycle (`pb_guided_studio` → web, pb_import_kit, pb_hub). | manifests |
| Main Settings component `PbSettingsHub`: `_resolve` L536, `_publishPlace` L486, `cardsOf` L720, `categories` L731, `groups` L757, `platformGroup` L764, `currentGroup` L772, `setGroup` L800, `setCat` L848, `cardLock` L890, `openCard` L898, `loadNativeMenus` / `nativeGroups` L783-799, remembered category `pbst.cat.v1` and group `pbst.group.v1` (L61-63), `SETTINGS_GROUPS` L299, `GROUP_OF_CATEGORY` L312 | `pb_settings/static/src/js/settings_hub.js` |
| Main template (to replace): header with brand, `HubBackChip`, ⌘K search button; group rail; pane of category sections with cards; "Original application settings" fold for platform admins | `pb_settings/static/src/xml/settings_hub.xml` |
| Menu Settings: `catalogue` from `MENU_HOMES`, `workspaceSections`, `shortcuts`, `resolveWorkspaceCards` (returns the visible cards, each with `section`), `WorkspaceSettings` (search + sections + Open), the HubShell patch that adds the lens (`title: "Workspace settings"` → the "Back to Workspace settings" label) | `pb_settings/static/src/js/workspace_settings.js` |
| Workforce mounts `WorkspaceSettings` as a mission lens | `pb_workforce_workspace/static/src/workspace.js:21-26`, also imported by `ceilings.js:13` |
| Categories registered by other modules into `pb_settings_category` | `pb_blueprint/…/blueprint_doors.js`, `pb_doc_studio/…/settings_card.js`, `pb_training/…/training_palette.js`, `pb_clock/…/connector_settings.js`, `pb_form_studio/…/settings_card.js`, `pb_form_studio_portal/…/settings_card.js`, `pb_pay_delivery/…/bank_layouts_doors.js`, `pb_leave_setup/…/leave_setup_palette.js`, `pb_payroll_ai_insights/…/provider_settings.js`, `pb_payai_actions/…/settings_card.js` |
| Learn contract (SF12) | `settings_hub.js:486-501`, `docs/tutorial_poc/author/data.js` |
| Lessons are generated (SF8); Codex edits the same file (SF11) | ledger |

## 3. Architecture

### 3.1 Shell additions (`pb_guided_studio`, additive only, SF-R9)

Add these props/slots. Each one's default must leave the five existing users pixel-identical.

| Addition | Meaning |
|---|---|
| `top` (default `true`) | `false` hides the whole top bar. Used inside a menu lens, where the hub already shows where you are. |
| `progress` (default `true`) | `false` hides "N of M steps done" and its meter. |
| `eyebrow` (string, optional) | Replaces the built-in "Step n of m · Group" text. |
| `filter` (function step → bool, optional) | Hides rail steps that return false. Group headings are worked out on the **visible** steps. When nothing is visible the rail shows the `rail-empty` slot. |
| `rail-top` slot | Drawn at the top of the rail, above the first heading (for "Find a setting"). |
| `rail-empty` slot | See `filter`. |
| `dotIcons` (default `false`) | The dot draws `gsIcon(step.icon)` in every state; current = icon on indigo; `warn` = the warning icon. |
| `index` (default `false`) | "Index mode" modifier class on the root: the rail gets `max-height: calc(100vh - <top>)` and `overflow-y: auto` so a long rail scrolls on its own; nothing else changes. |

Add a short **§2.6 "Index mode (Settings pages)"** to `GUIDED_STUDIO_STANDARD.md`: a Settings page is an index
of many small things, not one record. It may have more than 8 steps when it has "Find a setting"; it uses dot
icons, no progress meter, no Save-and-continue footer, no Skip; every other rule stands. Bump `pb_guided_studio`.

### 3.2 One builder for both pages: `pb_settings/static/src/js/settings_studio.js` (new)

- `STEP_WORDS` — the words for every step, in ONE place (§4). Keyed by **ref**: main = the category key; menu =
  `category/card` id, or the shortcut / lens card id. Shape: `{q, lead, used: [chips]}`. Missing entry ⇒ fallback
  `q = title`, `lead = sub/blurb`, `used = []` (never crash), but the static test (T4) fails the build.
- `SettingsStudio` (OWL) — takes `{mode: "main"|"menu", steps, area, glance?, back?, openStep(step, card)}` and
  renders `GuidedStudio` with `index`, `dotIcons`, `progress={false}`, `showSaved={false}`, `skip={show:false}`,
  `footer={false}`, `eyebrow = "<group> · <area>"` (e.g. "Connect · Settings", "Employee lifecycle · People").
  - **Rail:** `rail-top` = "Find a setting" input (filters on title + question + lead + card labels + used
    chips, case-insensitive; Esc clears). `rail-empty` = "Nothing called "x" here." Each step's status line =
    its first fact ("12 jobs", "Payobook's mail"), or its lead when it has no facts. Warn steps get
    `state: "warn"` and the warning text as status.
  - **Stage (default slot):** an amber band on top when the step warns; a card of fact rows (label left, value
    right, "Not set" grey); then one button per card of the step — the first solid ("Open <label>"), the rest
    outline; a padlocked card shows its lock line and the "Ask Payobook" button exactly as today; then one quiet
    line: "Opens its full screen. Back brings you here."
  - **Side:** card 1 (white) "THIS AREA" / "WORKSPACE": name (company name on main, menu name on a menu page),
    one line "N settings · M need attention", and a short list: each warn step with a jump, or one green line
    "Everything is working". Card 2 (dark `#241F52`) "WHERE THIS SHOWS": the step's `used` chips + the step's
    icon and title. No numbers invented here.
- The step list is built by the host (below) and facts are fetched ONCE per page with `pb.settings.step_facts`.
  While facts load, the step shows its question, lead and buttons at once; the fact rows show skeleton lines.

### 3.3 Main Settings (`PbSettingsHub`)

- Keep every resolve / gate / padlock / platform / arrival / remembered-place mechanism. Replace only the
  TEMPLATE body (header + rail + pane) by `SettingsStudio`.
- Steps = the categories the user can see today (`categories` getter after `cardsOf`), in `SETTINGS_GROUPS`
  order, group key = the rail group; plus the first step **At a glance** (key `glance`, group none, icon
  `layoutGrid` or the nearest existing icon); plus, for platform administrators only, a last step **Original
  application settings** in System showing the existing native-menu fold content as rows (move
  `loadNativeMenus` to run when that step opens).
- Top bar: `top` stays on. Back slot = `HubBackChip` when `back` exists, else nothing. Crumbs `["Settings"]`.
  `top-extra` slot = the existing ⌘K search button (same handler, same `paletteHint`).
- First step on arrival: deep-link / `_arrivalGroup` category → that category's step; else remembered
  `pbst.cat.v1` if still listed; else **At a glance**. On step change write `pbst.cat.v1` and `pbst.group.v1`
  as today, so old lessons, deep links and P1's SF7 behaviour keep working.
- `_publishPlace`: keep the contract (SF12): `lenses` = the groups; `lens` = the current step's group;
  `switchTo(key)` = a group key goes to that group's first step, a category key to that step.
- Empty state (no categories) and loading: keep today's sentences; loading uses the shell's `loading` skeleton.

### 3.4 Menu Settings (`WorkspaceSettings`)

- Steps = `resolveWorkspaceCards` result, one per card, sections from `workspaceSections` **in the order of
  §4.3** (fixes P1 open question 6; a card not listed goes to the last section).
- `top={false}` (the hub/mission shell already has its bar). Remember the step in `sessionStorage`
  key `pbst.ws.<workspace>.step` (SF13); first visit opens the first step.
- Open = the existing `open(card)` unchanged.
- The way back from a screen opened here says "Back to <Menu> settings": change the lens `title` /
  back label to `_t("%(menu)s settings", {menu: config.brand.label})` (Workforce's mission back label likewise).
- Search box: the rail's "Find a setting" replaces the old search input.

### 3.5 At a glance (main only)

- Three small numbers: settings working, settings that need attention, menus with their own Settings.
- Each warn step as an amber row with "Fix it" (goes to that step).
- A tile per menu in `MENU_HOMES` whose page is installed (`present()`) **and that this user can open** (same
  rule the left menu uses — find the cheapest true check, batch it into ONE server call, e.g. extend
  `step_facts` with the hub action xmlids). Tile = menu name + the area lead from §4.3 + chevron; click opens that
  hub on its `workspace_settings` lens (`openHub` with `lens`; Workforce: its mission action + lens), with Back
  returning to At a glance.

### 3.6 Facts server: `pb.settings.step_facts(refs, hubs=None)` (pb_settings, Python)

- `@api.model`, returns `{"facts": {ref: [{"label", "value", "tone"?}]}, "hubs": {xmlid: bool}}`.
- One small provider per ref in a dict; each provider guarded: model missing (`model not in self.env`) → skip;
  `AccessError` / `MissingError` → skip; **no `sudo()`** (SF-R8); counts by `search_count`, settings by reading
  `self.env.company` fields. Unknown refs ignored. Never raises to the client.
- Values are display strings, already translated with `_()` and formatted ("12", "On", "Payobook's mail",
  "30%"). Plural forms: "12 jobs" style only in the rail status, built client-side from label+value if simpler.
- **Warnings in P2 (only these):** Outgoing email — `mail.mail` with `state = 'exception'` created in the last 7
  days → tone `warn`, value "N failed this week". Anything else stays neutral.
- §4 gives the fact INTENT per step. Find the model/field; if a fact has no cheap true source, drop it and say so
  in the report (a step with no facts still works: lead + Open).

## 4. Content (the words — use exactly; titles = today's labels, SF-R7)

### 4.1 Main Settings steps (group → step title: question / lead / where it shows / facts intent)

**Company**
- Companies & Tenants *(platform only)*: Which companies are on this platform? / For platform administrators only. / Sign-in page, Every company / companies; tenants.
- Your company: What is your company called? / Heads every payslip, letter and the sign-in page. / Payslips, Letters, Sign-in page / company name; country; currency.
- AI providers: Which AI service does PayAI use? / The account PayAI thinks with. / PayAI, Field help / provider in use (if recorded).
- Your group, Exchange rates (whatever the category is labelled): How do your companies add up? / Only needed when you run more than one company. / Insights, Group totals / companies; group currency (if recorded); latest rate date.

**Access**
- Navigation / The left menu: What does the left menu show? / Who sees each entry, and in what order. / Left menu / entries; sections.
- Vendors: Which agencies and suppliers do you use? / And who here looks after each one. / Hiring, Learning / vendors.
- Access & delegation: Who can do what? / Roles, people, and cover while someone is away. / Every menu / people with a login (internal, active); covers active now (if recorded).

**Payroll**
- Formula Engine: How is pay worked out? / Your pay schemes and the formula behind each. / Pay runs, Payslips, Add employee / pay schemes in use.
- Attendance approvals: Which hours does pay read? / Hours, worked days and overtime for each pay run. / Pay runs, Timesheets / the switch(es), On/Off.
- Pay run review: When should a payslip be checked? / Marked "Need review" when take-home pay moves this much. / Pay run review, Payslips / the limit ("30%").

**Workflows**
- Approval Matrix: Who signs off what? / One route per process. / Pay run board, Leave, Updates / processes with a route.
- Workflow Studio: Which of your own processes run here? / Steps, forms and tasks you build yourself. / My tasks / live workflows; drafts.

**Connect**
- Integrations (Integrations + Mapping buttons): Which other systems send data here? / All optional. Mapping says where each value lands. / Import, Pay runs / connections; last fetch (if recorded).
- Zoho single sign-on: Can people sign in with Zoho? / Adds a "Sign in with Zoho" button. / Sign-in page / On/Off.

**System**
- Outgoing email: Which address sends your emails? / Works already. Use your own server if you prefer. / Welcome links, Payslip emails, Password resets / server in use ("Payobook's mail" when none of your own); the P2 warning.
- New configuration (Guided setup): Build a new pay scheme, step by step? / Six steps with one person's pay shown throughout. / Formula Studio / unfinished drafts (if recorded).
- What's new, Plan & usage: What is new, and what is your plan? / Release notes, your plan and what you use. / Billing / plan name (if recorded).
- Branding: How does the product look? / Name and colour on every screen. / Every screen, Sign-in page / product name.
- Form builder, My Payobook page: Which extra fields does your company keep? / Your own fields, and the staff profile page. / Employee record, My Payobook / your fields.
- PayAI can act: What may PayAI do for people? / People ask in words. PayAI can act for them. / Ask PayAI, Field help / actions switched on.
- Demo data: Show example people? / Demo people to try things on. Remove any time. / Every menu / demo people in.
- Original application settings *(platform only)*: Need a setting not shown above? / The original screens, for platform administrators. / — / none.

**At a glance** (first step): What needs you, and where is everything? / Workspace settings here; each area keeps its own.

### 4.2 Menu Settings steps (step title: question / lead / where it shows / facts intent)

- **Home** — Templates: Which announcements are written once? / Town hall, holiday notice and others, ready to copy. / Announcements / templates. — Who looks after them: Who writes announcements? / The HR lead of each company, unless you name someone. / Announcements / companies with a named person. — Ask HR: Who answers staff questions? / New questions from staff go here first. / My Payobook › Ask HR, Ask HR queue / open questions.
- **Calendar** — Personal connections: Is your own calendar connected? / See your meetings beside leave and shifts. / Calendar / none. — Calendar providers: Which calendar services can people connect? / Set up once for everyone. / Calendar / providers set up.
- **Payroll** — Bank layouts: Which bank pays your people? / The payment file your bank takes. / Pay run › Pay, Bank files / layouts in use. — Insurance & Tax: Which insurance and tax tables apply? / Ready-made for each country. Check the rates. / Payslips, Statutory reports / countries with tables.
- **People** — Job structure: Which jobs and levels exist? / Every person and every role points at one. / Add employee, Hiring roles, Org chart / jobs. — Pay scales: Do you pay by grade and step? / Only if your company uses grades. / Contracts / scales. — Pay bands: What is the salary range for each level? / Shows when an offer is outside the range. / Offers, Contracts / bands. — Documents: Which letters and certificates do you send? / Wording, languages and page design. / Offers, Contracts, Exits / letters. — Journey checklists: What does each journey start with? / The list for joiners, movers and leavers. / Joiners, Exits / checklists. — Journeys: Which joining and leaving steps are running? / Each person's steps, with a date and a name. / People, Joiners, Exits / running now.
- **Hiring** — Hiring set-up: How do you hire? / Stages, emails and switches for every role. / Roles, Applicants board / stages. — Application forms: What do candidates answer? / Per role, in each language. / Job boards, Apply page / forms. — Countries: Who looks after hiring in each country? / One owner per country. / Roles, Offers / countries. — (scoring card): What do interviewers score? / Each line scored one to five. / Interviews / lines. — (background check card): What does a background check cover? / Answered before an offer is drafted. / Offers / checks. — (joiner papers card): Which papers does a joiner send? / Shown on the candidate's own page. / Joining page / items.
- **Workforce** — Set up Workforce: How do shifts and working weeks run? / Seven guided steps, in order. / Schedules, Pay runs / shifts. — Kinds of leave: Which kinds of leave do people take? / Ready-made kinds for each country. / Leave requests, Payslips / kinds switched on. — Attendance connectors: Are office time clocks connected? / An office computer uploads the clock-ins. / Attendance / connected clocks. — Employee self-service: What can staff do from their own page? / Clock in, and record project time. / My Payobook, Attendance / clock in On/Off; project time On/Off. — Overtime Ceilings: How much overtime is allowed? / The law sets a cap. You can set a lower one. / Schedules, Pay runs / rules.
- **Expenses** — Per-diem policies: What does a day of travel pay? / Daily allowances and how they are paid. / Business trips / policies. — Trip expense categories: Which trip costs can be claimed? / Hotel, transport, meals and others. / Business trips / categories. — Yearly claim limits: How much can each person claim a year? / Limits by kind of expense. / Expenses / limits. — How claims are paid: How are approved claims paid back? / With pay, or paid separately. / Pay runs, Expenses / the way chosen (if recorded).
- **Insights** — Report definitions: Which reports do you keep? / Build a report once, reuse it. / Insights / saved reports.
- **Compliance** — Young worker rules: What limits apply to young workers? / Hours and work rules by age. / Schedules / rules.
- **Talent** — Goal years: When does a goal year run? / Most companies use the calendar year. / Goals, Reviews / current goal year. — Goal templates: Which goals does a new sheet start with? / Starting goals for each goal sheet. / Goals / templates. — Review forms: What does the year-end review ask? / Goals, a few skills and how the result is worked out. / Reviews / forms. — Question library: Which survey questions are ready to use? / Switch off, reword or add your own. / Surveys / questions switched on.
- **Learning** — Country packs: Which country courses are required? / Required courses for each country. / Courses / packs on. — Day one: What does a joiner learn first? / Courses a new person gets on day one. / Joiners, My learning / courses. — Reminders: Who is reminded, and when? / For courses and certificates. / My learning / none. — Feedback: How do you ask how a course went? / And ask the manager whether it worked. / Courses / none. — Report pack: Who gets the training numbers by email? / Weekly or monthly, to whoever you choose. / Insights / none.

Map each line to its real ref (category key / `cat/card` / shortcut xmlid / lens key). Print the full ref table in
the report. A card that exists on a database but has no line here: fall back (§3.2) AND list it in the report.

### 4.3 Section order and area leads (menu pages; also the At a glance tile line)

| Menu | Area lead | Sections in order |
|---|---|---|
| Home | Announcements, and who answers staff questions. | Announcements (Templates, Who looks after them) · Ask HR |
| Calendar | Calendars people connect. | My account · Company connections |
| Payroll | How pay leaves the company and what the law takes. | Payment and statutory rules (Bank layouts, then Insurance & Tax) |
| People | Records, letters, jobs and pay ranges. | Jobs and pay · Employee lifecycle (Documents, Journey checklists, Journeys) |
| Hiring | Everything a role, a candidate and a panel needs. | Recruitment · Assessment and offers |
| Workforce | Weeks, shifts, leave and time clocks. | Guided setup · Leave and devices · Self-service · Overtime rules |
| Expenses | Travel and claim rules. | Travel policy · Claim rules |
| Insights | Reports you keep. | Reporting |
| Compliance | Rules that protect people. | Safeguards · Statutory rules |
| Talent | Goals, reviews and surveys. | Performance · Employee voice |
| Learning | Courses, reminders and day one. | Course administration · Communications |

## 5. Lessons, ⌘K and PayAI (SF-R6, SF8, SF11)

- Find every lesson / guide line in `docs/tutorial_poc/author/data.js` that describes the main Settings LAYOUT
  (the icon rail of groups, "tabs", cards, "press Open on the card", "the HR tab"), and rewrite it for the new
  page in the same few words ("Settings › Integrations: press Open Mapping"). Place words "Settings › <label>"
  stay (SF-R7). English and Vietnamese both. Regenerate, `--check`, bump `pb_learn` above upstream.
- Retire lesson L33 (Salary structures) and its station the way this codebase retires lessons (find the
  precedent; do not just delete if a retire flag exists). Update counts/tests that list lessons only as the
  precedent does.
- ⌘K: Bank layouts row (`pb_pay_delivery`) → "Payroll › Settings"; Kinds of leave row (`pb_leave_setup`) →
  "Workforce › Settings"; `.po` (vi_VN, and id_ID where the entry exists) updated; bump both modules.
- PayAI facts (`pb_payroll_ai_insights/models/payroll_ai_engine.py`, `ONBOARDING_SYSTEM_PROMPT`): only if it
  describes the Settings LAYOUT; same rewrite. If untouched, do not bump.
- Coordination: Codex (PLAINWORDS) edits the same lesson file and releases often (SF11). Rebase late, take
  upstream's `learn_content.json`, regenerate, `--check`.

## 6. Tests (numbered; all must pass or match baseline)

Baseline first: run the suites below on a fresh copy of `sf_base` (SF9) BEFORE any change and keep the
failing names. Report before → after counts.

Suites: `pb_settings`, `pb_guided_studio`, `pb_new_hire`, `pb_leave_setup`, `pb_workforce_setup`,
`pb_workforce_workspace`, `pb_hiring` (static/JS-touching tests at least), `pb_me_portal_comm`, `pb_learn`,
`pb_pay_delivery`, `pb_hub`.

New tests (in `pb_settings/tests/`, plus `pb_guided_studio/tests/test_static.py` for T1):
- **T1** Shell: each new prop/slot is declared in `static props`; defaults keep the old markup (the template
  still draws the top bar, meter and number dots when the new props are absent).
- **T2** `step_facts`: unknown ref → absent, no error; provider whose model is not installed → absent; result is
  JSON-serialisable strings.
- **T3** `step_facts` rights: as a basic internal user (no settings rights) the Outgoing email ref returns
  nothing; as admin with one `mail.mail` in `exception` from today it returns tone `warn`.
- **T4** Words: every ref listed in `MENU_HOMES`, every `shortcuts` card id and every main category key in
  `CATEGORIES` that is not retired has a `STEP_WORDS` entry; every `STEP_WORDS` key is a known ref (no dead
  words); no question/lead/chip contains "Odoo"; every question ends with "?"; every lead ≤ 12 words.
- **T5** Static: `_t` with a literal first argument in the new JS; every icon name used exists; no emoji;
  every new visible string in the `.pot`.
- **T6** Hubs: `step_facts([], hubs=[...])` returns `True` only for hub actions the user can open.
- **T7** Existing P1 tests T0–T6 still pass unchanged (one home per setting still holds).

## 7. Browser walk (mandatory, console open, every step; SF5, SF6)

On a local copy of `sf_base` with assets purged (SF5), as admin, at 1440×900 and 1280×800, then 1000px and 700px:
- **W1** Main Settings opens on At a glance; numbers, tiles per installed menu; a tile opens its menu's Settings
  page; Back returns.
- **W2** Click through every main step: question, lead, facts (or skeleton then facts), buttons; Open
  Integrations, Back lands on Integrations; Open Mapping likewise.
- **W3** Type "email" in Find a setting: only Outgoing email remains; Esc clears; "zzz" shows the empty line.
- **W4** Create one failed `mail.mail` locally: the Outgoing email step goes amber in the rail, on At a glance
  ("Fix it" jumps), and in side card 1.
- **W5** Every menu Settings page (11): sections in §4.3 order; every card a step; Open works; Back returns to
  the same step; the way back reads "Back to <Menu> settings". Workforce inside its mission shell.
- **W6** Long rail scrolls on its own at 800px height; narrow widths follow the standard §5.
- **W7** Regression: Add employee, Leave policies, Workforce setup look identical to before (screenshot
  before/after at 1440).
- **W8** Learn: open the Settings lesson that drives `switchTo` (or call `switchTo("integrations")` from the
  console) and confirm it lands on the Integrations step.
- **W9** A non-admin HR user: main Settings shows only their categories; no Platform group; no errors.
- 0 console errors other than the SF6 environment noise.

## 8. Release

- Read `/opt/deploy-notes.md` on `Payobook19v2` first (SF11). Bring the branch onto `origin/19.1`, push
  `HEAD:19.1` (never force).
- Before the push: check staged files for secrets and customer data (no `RIZE/`, no `outputs/`).
- `WHO="Opus SETTINGSFLOW P2" tools/release.sh normal pb_guided_studio,pb_settings,pb_pay_delivery,pb_leave_setup,pb_learn[,pb_payroll_ai_insights][,pb_workforce_workspace] upgrade`
  (only the modules you actually changed). If a LATER commit already carried your modules live, verify instead
  of re-releasing (SF11).
- Live check on payobook.com as the QA user (memory `payobook-qa-login`; never write its password anywhere):
  W1, W2 (Open + Back on one step), W5 on People and Workforce, Find a setting; 0 console errors. Press Discard /
  Back only — change no setting on a live database.
- Versions on all five databases; module trees hash-identical to the commit.

## 9. Report back — `SETTINGSFLOW_P2_REPORT.md`

1. Commits on `19.1`. 2. Tests before → after per suite, failing names. 3. The ref → words table actually used,
with any fallback cards. 4. Facts per step: shipped / dropped (and why). 5. Shell props added, and the W7
regression result. 6. Lessons / ⌘K / PayAI lines changed (old → new, EN + VI); how L33 was retired. 7. Release
line from the deploy notes, versions ×5, hash check, live walk result. 8. Deviations from this handover, each
with why. 9. Open questions for P3 (inline steps) and P4 (first time). 10. New gotchas → append to the ledger
(SF14+).
