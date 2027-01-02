# TIMEOFF2 — ledger (rules, rulings, gotchas). Every handover in this folder binds to this file.

Programme: redesign of Workforce › TIME OFF into six tabs on one shared filter line, built ON TOP of the
existing page (nothing that works today is thrown away). Approved mock-up = `docs/design/time-off-poc.html`
(owner approved 2026-12-09; published https://claude.ai/artifact/Xjr3EuU7f8a8YWdzVi8jC5). Facts =
`TIMEOFF2_FACTS.md` (F1–F51, gaps L1–L16) — **do not re-derive what is there; cite it**.
Worktree `/Users/adity/Documents/GitHub/gitlocal-worktrees/timeoff2`, branch `timeoff2`.

## Standing rules (R)

- **R1 White-label.** The word "Odoo" never appears in anything a user can see or receive (labels, chips,
  tooltips, placeholders, empty states, toasts, errors, menu/action names, field `string=`/`help=`, exports,
  emails, `.po` msgstr). Use "Payobook" or a neutral term. Technical identifiers, comments, logs, docs untouched.
- **R2 Plain words on screen** (AGENTS.md:58-64). Use the mock-up's wording. No tenant name on a shared screen
  (no "Rize" anywhere in product strings or test/demo records; demo records are prefixed DEMO).
- **R3 Concise.** A tile = short title + one line. No paragraphs on a working screen. One decision per step.
- **R4 Design bar (owner's words): "extreme WOW, intuitive, out-of-this-world experience, best in class."**
  Every phase names its hero moment; zero dead-ends (empty, loading, error, partial, huge states all designed,
  every failure names its reason and next step); motion with purpose; keyboard + bulk ergonomics where rows are
  involved; measured against the best SaaS tool in the category. Lucide SVG icons only, never emoji. Palette =
  the page's existing tokens (`pb_timeoff.scss:14-25`, green identity) + shared `pbim` tokens. No gradients.
- **R5 Languages.** English + vi_VN + id_ID for every new or changed string, in the same phase (F48 rules:
  append `.po` entries as text, never `polib.save()`; English inside an expression needs `_t()`).
- **R6 Lessons follow screens.** Learn anchors, hover-help manifest (`pb_timeoff/learn_manifest.py`), lesson
  text and practice replica are updated in the phase that changes the screen (F45–F47); bump `pb_learn` when touched.
- **R7 Build on, never rename.** `get_board`, `_balances`, `_pb_balance_numbers`, `_pb_expired_parts`,
  `_apply_types`, `_type_country`, `_require_officer`, `get_queue_page`, `act`, `apply_on_behalf` keep their
  signatures and payloads (F3, F8). New behaviour = new methods / optional keyword arguments with safe defaults.
- **R8 Static pins** in F7 must keep passing (class/file names, `embedded` prop, four `data-coach` anchors on
  the DEFAULT tab, `cmd.name === "apply"` strings, 9 shell actions).
- **R9 One balance truth.** `_pb_balance_numbers` stays the authority for "left". Every new number comes from
  ONE new method (`_pb_ledger_numbers`, F17) with `taken + booked == old taken` and `left == old balance`.
- **R10 Access.** Reads behind `_require_officer` then sudo, always filtered by `env.companies` (F38, F41).
  Money only for `om_hr_payroll.group_hr_payroll_manager` / admin (owner ruling O3; F40). "Change a balance"
  only for `hr_holidays.group_hr_holidays_user` (F39). Never sudo an approval.
- **R11 Git.** Work only in the worktree. `git fetch && git rebase origin/19.1` before every commit. One
  feature-scoped commit per part, explicit `git add <paths>`, never `-A`. Commit message: problem → fix → key
  decisions, ending with `Co-Authored-By: Claude Fable 5.2 <noreply@anthropic.com>`. **Builders do not push and do
  not release.** The repo is public: no credentials, no customer data, no screenshots, no `outputs/`.
- **R12 No release inside a phase** (owner ruling O2). Nothing touches the server. Tests are local (F10).
  Never touch `abm`. Nothing is created or edited by hand on rize or sudima.
- **R13 Tabs are approved for this page.** AGENTS.md:61 prefers no tabs; the owner approved the six-tab
  mock-up after that line was written. The approval wins here.
- **R14 Performance.** Biggest tenant ≈ 4,500 people. No per-employee ORM loops; read_groups / chunked (200)
  calls; paged lists; totals and quick-filter counts computed server-side over the whole filtered set (F51).
- **R15 Versions and bundles.** Every new JS/XML/SCSS file goes in the manifest asset list and the module
  version is bumped (F1), or the file never loads.

## Owner rulings (O)

- **O1 (2026-12-09)** Holidays go by the employee's Country of Work, not by company.
- **O2 (2026-12-09)** One combined release at the END of the programme, in a release window (Mon–Fri
  1am–1pm Sydney, weekends). Phases are built and tested on local copies meanwhile. Owner also asked to
  "deploy only in rize.payobook.com" — to be settled with the owner at release time (a new stored field
  cannot reach one database only: one addons directory serves all five, CLAUDE.md).
- **O3 (2026-12-09)** The money value of untaken leave is shown only to people who can see pay.
- **O4 (2026-12-09)** The Calendar › Leave calendar month view moves into TIME OFF as one view of the
  "Leave calendar" tab; Calendar › Leave calendar opens that same view.

## Architect rulings (A)

- **A1 Phases.** P1 tabs + shared line + one balance method + Balances + person panel + download · P2 request
  panel (HR drawer + employee form, shared day-count helper) + queue context + bulk approve · P3a country on
  calendars/holidays/batches, writers, readers, Leave calendar views, Holiday calendar (no data moved) · P3b
  dry-run + owner-approved holiday sync per database · P4 Leave records + Change a balance + Reports + Learn
  close-out. A tab appears only in the phase that builds it — never a dead tab.
- **A2 Country of work for filtering** = a stored, indexed computed field on `hr.employee` (in pb_timeoff)
  that equals `pb.timeoff._emp_country` (absence policy country → `payroll_country` → company country; F29,
  L6). `_emp_country` and the field must agree (test). Chips list only countries that have people.
- **A3 "Days that will be lost"** counts REAL rules only (allocation expiry via stock
  `closest_allocation_expire`, policy `_carry_limit`, accrual carry-over). Kinds that only have the warning
  threshold `pb_carry_cap_days` say "above the carry-over warning". The date shown is the configured cut-off
  (`carry_watch._cutoff_for`), never a hard-coded 31 Dec (L4).
- **A4 Honest leave record.** Built from existing rows only (F18): no new ledger table. Where history does
  not exist, one honest line ("Taken before <date> (opening balance)"), "—" for an unmarked carried-in (L2, L3).
- **A5 Balance on a date** shows only knowable steps and says "later months not shown" otherwise (F19, L12).
- **A6 Hong Kong** and other countries outside the Country of Work list are mock-up examples only (L5).
- **A7 Charts** are CSS bars inside pb_timeoff; no chart library, no new module dependency (F43).
- **A8 Holidays design B** ("country calendars", F32). P3b is the only data-changing step.
- **A9 Leave calendar reuse** through a registry seam, no manifest dependency between pb_timeoff and
  pb_hiring in either direction (F35).

## Gotchas (G) — add one whenever a phase hits something new

- **G1** `~/odoo19/odoo-local.conf` points at the MAIN checkout: every local run passes `--addons-path` (F10).
- **G2** Baseline: 9 known pb_timeoff errors + `test_a_company_with_a_calendar_can_be_given_a_day` fails in
  December only (F11). Compare before/after by test NAME on a fresh DB copy per phase.
- **G3** Any create/write/unlink of a holiday row re-counts every open/approved leave of that company over
  those dates, can refuse leave and sends notices (F25). Never write holiday rows in a migration or test
  fixture without knowing this.
- **G4** A regular allocation must be > 0: "take days away" cannot be a negative allocation (L1).
- **G5** "taken" today includes approved FUTURE leave everywhere (F16.1).
- **G6** post_install tests run only for modules listed in `-u` (LP17).
- **G7** Robot-speed typing can trip the stock barcode listener in browser checks: click the field, then type.
- **G8 (P1)** Creating many employees in ONE `create` call on a local copy is quadratic (timesheet holiday lines are
  regenerated per new employee): 1,200 in one call ran 40+ minutes; batches of 100 take ~30 s each.
- **G9 (P1)** On `sf_t2_base` copies the stock admin user is archived. For a browser walk create a dedicated local
  test user on the COPY (never on the template) and authenticate through `/web/session/authenticate`.
- **G10 (P1)** A copied filestore can miss lazily built asset attachments (seen: `web_tour.interactive` 500 →
  console error unrelated to the screen). Purge `/web/assets/%` attachments on the copy before a browser walk.
- **G11 (P1)** `TestHolidaysSeams.test_bracketed_plurals_are_nowhere_on_a_screen` matches any `\w(s)` in pb_timeoff
  JS/XML code — a function parameter named `s` (e.g. `cleanScope(s)`) fails it. Never name a parameter `s`.
- **G12 (P1)** `pb_timeoff/i18n/{vi_VN,id_ID}.po` already hold 2 duplicate msgids each ("Waiting for approval",
  "Second approval": code entry + selection entry), so `msgfmt --check-format` reports 2 fatal errors BEFORE any
  change. Compare before/after counts; `PoFileReader` (what the server uses) parses both files.
- **G13 (P1)** The claude-in-chrome window may ignore `resize_window` (viewport stayed 614 px). Use the separate
  chrome-devtools browser (`resize_page` / `emulate`) for exact desktop and phone widths.

- **G14 (P2)** Stock `resource.calendar.leaves.create` shifts the times it is given by the calendar's time zone (the
  reason for `pb.holidays._create_row`'s create-then-write trick). A test holiday must be created, then its exact
  UTC times written.
- **G15 (P2)** A NEW company gets the standard leave approval route on create (the approval seeds). A fixture that
  wants stock approval deactivates the company's `leave` binding; a routed fixture must not let the approving user
  create the request (the route's independence rule then takes their seat away).
- **G16 (P2)** A leave put into `validate` by writing the state (test helpers, seed copies) has NO calendar rows, so
  stock does not skip those days for the person's next request. Approve through `action_approve` when a test needs
  "already on leave" days skipped.
- **G17 (P2)** Chrome's page translation (offered when the user's language is Vietnamese) rewrites text nodes, OWL's
  later updates then never show, and the screen looks stale. Reload without translation before reading a screen.
- **G18 (P2)** The chrome-devtools browser can be held by another session ("already running"). For exact widths,
  Playwright from `~/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright` with
  `executablePath` = the installed Google Chrome, headless, gives a real 390 px viewport (no download needed).
- **G19 (P2)** Odoo 19 exports a template with `odoo-bin --addons-path=… i18n export -c CONF -d DB -o x.pot MODULE`
  (`--i18n-export` is gone). Server QWeb views group inline elements (`b`, `span`, `small`, `i`) with their text into
  ONE term with the tags inside — put each phrase in its own block element (`div`, `p`, `dt`).
- **G20 (P2)** Website JSON routes (`/my/work/leave/preview`) answer in the USER's language, not the `/vi/` prefix
  of the page.
- **G21 (P2)** `_pb_expired_parts` is remembered per worker process under a fingerprint of its rows; the first
  Balances read after a restart (or a change to leave dated before the last expiry) is the slow one (~2.9 s at
  4,520 people in one country), later ones ~1.1 s.

- **G22 (P3)** Reading thousands of `hr.leave` / `hr.employee` records through the ORM loads every prefetchable
  field (hundreds on an employee): 2,000 requests + 4,500 people cost ~1.5 s. `with_context(prefetch_fields=False)`
  alone made it WORSE (one query per field per batch). What worked: `Model._search(domain, order, limit)` →
  `cr.execute(query.select('"hr_leave"."id"', …))` — one SQL read built from the ORM's own domain (record rules still
  apply when the env is not sudo) → 0.27 s. Format each date pair once (babel `format_date` ≈ 0.4 ms a call).
- **G23 (P3)** The employee's working calendar is `hr.version.resource_calendar_id`; `hr.employee.resource_calendar_id`
  is a NON-stored related field (cannot be grouped or searched cheaply). Read it in bulk with SQL through
  `hr_employee.current_version_id` (stored).
- **G24 (P3)** TIME OFF's page (or the shell) handles Escape before a child's `t-on-keydown`: a small panel inside a
  tab must listen on `window` in the capture phase (as the person panel does) to close on Escape.
- **G25 (P3)** A static OWL template term like `<i class="k-hol">H</i>` is extracted as its own term ("H"): translate it,
  or the key and the cells disagree in another language. Odoo's `babel_extract_qweb` (odoo.tools.translate) lists the
  exact terms of a template without a database — use it before writing `.po` entries.
- **G26 (P3)** `polib` entry `linenum` is not reliable for text edits; find an entry's `msgid "…"` line by its exact
  text when appending a place or a flag. (Diff hunk headers then show the PREVIOUS entry as context — not a misplace.)
- **G27 (P3)** Headless walks on the copy meet the product's own onboarding overlays ("Welcome to Payobook", "First
  time on Time Off?", "Labels with a dotted line…", release note): dismiss "Not now" / "Later" / "Got it" first, or
  clicks land on them.

- **G28 (P4)** Stock's holiday re-count (`_reevaluate_leaves`) first writes `state='confirm'` on EVERY request of the
  company over those dates, OUTSIDE its own try; `hr.leave.write` runs `_check_validity` on that write. So one request
  already over its balance makes stock refuse the WHOLE holiday create / write / unlink with "<person> does not have a
  valid allocation for the leave type <kind> to cover that request." — nothing changes, nobody is told. Stock's
  "refuse the request and tell the person" branch is not reached in that case. The re-count's "days back / extra days"
  sentence is an INTERNAL note (`mt_note`) on the request, not a message to the person. Count first
  (`pb.holidays._recount`) and say it in those words.
- **G29 (P4)** A new stored COMPUTED column on `resource.calendar.leaves` is computed at upgrade and flushed with
  `_write_multi`, which stamps `write_date` on every holiday row (no `write()` override runs, but the rows look
  changed). Pre-create the column in a pre-migration (empty) and fill it by SQL in the post-migration: the ORM then
  computes nothing.
- **G30 (P4)** A new company brings its own stock "Standard 40 hours/week" calendar, which now takes the company's
  country of work; a test fixture that counts the calendars of one country must archive it (or expect it).
- **G31 (P4)** `holiday_journey.HolidayJourney._column` overrides `pb.holidays._column`: any new keyword on the
  reader must pass through `**kw` there, or every reader call fails inside `_safe` and silently shows nothing.
- **G32 (P4)** A list written inline in a QWeb attribute (`t-foreach="[{label:'Compare entities'}]"`) is never offered
  for translation; move the words to a JS getter with `_t`.
- **G33 (P4)** The Holidays screen (`pb_holidays.xml/js`) had almost no Vietnamese or Indonesian before P4. P4
  translated only the dialogs TIME OFF now reuses and the words it changed; the rest of that screen is older debt.
- **G34 (P4)** Every holiday ROW write re-counts the whole company's leave over its dates, so a holiday on N calendars
  of a country costs N re-counts (one per row's date write; the far-future create re-counts nothing). Put the kind and
  the import version in the CREATE values (never a second `write`).
- **G35 (P4)** A rebase conflict between two sets of `.po` entries appended at the end of one file must NOT be
  resolved by keeping both hunks as git cut them: the borders split entries from their `#. module:` line and Odoo's
  `PoFileReader` then stops the whole upgrade (`'NoneType' object has no attribute 'groups'`). Rebuild the file as
  the target branch's text followed by your own entries copied as whole blocks; check with `PoFileReader` and
  `msgfmt --check-format`.

## Later rulings (2026-12-09, after P1)

- **O5 (owner)** The combined release goes to ALL FIVE databases together (replaces "rize only" in O2).
- **O6 (owner)** Taking days away from a balance = an HR-entered "Balance correction" entry with a reason,
  shown in the person's leave record. No earlier grant is rewritten (see G4; P4 designs the mechanism).
- **O7 (owner)** On the employee's own request form, teammates who are away are shown by NAME and DATES,
  never the kind of leave or the reason.
- **A10** People with no Country of Work keep falling back to their company's country (same rule that
  decides which kinds of leave they may take — one rule everywhere). P4 adds one quiet line on the shared
  filter line: "N people have no Country of Work set; their company's country is used", which filters to them.
- **A11** P1's deviations are accepted: `get_overview` narrowing the heatmap, the queue counts following the
  shared line, an all-country kind becoming a column only when someone in the chosen country uses it, the
  faster internals of the balance method (output proven unchanged).
- **A12** Lists that cut at a cap get a stable tie-breaker (`…, id`) so the same people show every time.
- **A13** Indonesian for the OLDER strings of this page is swept in P4.

## Rulings after P2 (2026-12-09)

- **A14** P2's deviations are accepted (prediction by a real create inside an always-undone savepoint; the
  honest "balance goes below zero" wording; "not counted" vs "Unpaid · reduces pay"; full names; documents
  sent with the request; label "Days given").
- **A15** Approving several at once runs in batches of 10 with visible progress ("20 of 50 approved…"),
  can be stopped between batches, and ends with the per-person result list. The limit stays 50.
- **A16** On the employee pages every sentence follows the PAGE's language (the `/vi/`, `/id/` address),
  not the account's language.
- **A17** A single Approve/Refuse on a request that is routed to someone else shows a plain sentence
  ("This request is waiting for <name>, not for you."), never a raw access message.
- **A18** Live counts (2026-12-09): rize people already sit on four per-country calendars with no holidays
  from 2026; no risky data sync is needed. The former P3a/P3b become: P3 Leave calendar tab · P4 holidays by
  country + Holiday calendar tab + on-screen catch-up review · P5 Leave records, balance changes, Reports,
  close-out. Pay/attendance holiday readers are NOT changed in this programme (owner decides from P4's table).

## Rulings after P3 (2026-12-09)

- **A19** P3's deviations are accepted: a request is drawn only on the days that count for that person
  (weekend / holiday inside a request = grey / "H"); TIME OFF's Month sends 3 names + a count per day and
  `get_calendar_day` serves "+N more"; By person has "Everyone · Off this month"; the month switch lives in
  the calendar tab. P4 changes the key line to "H = holiday in that person's country" once holidays go by
  country (and only then).
- **A20** "Too many people off" is judged PER DEPARTMENT, not over everyone shown: a day is marked when, in
  any department in scope with at least 4 people, the people off that day are >= max(2, 25% of that
  department's active people). The tooltip names the department(s) and the numbers ("Finance: 3 of 9 off").
  "People off" stays the count over the whole filtered set. People with no department are never marked.
  Built in P5 (carried item), with a fixture that lights it up and a browser check.
- **A21** The Calendar door's read-only request dialog must not show Save / Discard: P5 carried item,
  smallest possible change in pb_hiring, its calendar tests re-run.
- **A22** Kinds sharing one colour is set-up data, not code: no change. Every coloured mark already carries
  the kind's name in text (title / aria-label / key), which stays mandatory.

## Rulings after P4 and the first release (2026-12-09)

- **O8 (owner)** P1–P4 were RELEASED to all five databases on 2026-12-09 20:19 Sydney (commit 7d38a537e,
  pb_timeoff 19.0.1.20.0) — the owner did not want to wait for P5. P5 is therefore a SECOND release: it
  builds on what is live; every P5 change must upgrade cleanly from 19.0.1.20.0 (T1-style silent-upgrade
  test again: no holiday row, no `hr.leave`, no message changed by the upgrade).
- **A23** P4's deviations are accepted (stock refuses the whole holiday change when a request over the dates
  is over balance → "Cannot be added yet" + who; "an internal note is added" instead of "people are told";
  count-only confirm in the add/paste/remove windows; optional holidays NOT shipped).
- **A24** Not in P5, parked as owner decisions for the close-out: pay/attendance readers by the person's
  country; optional holidays as a separate store; skipping calendars nobody works on; a guided "fix the
  request that blocks this holiday" path. P5's close-out lists them in plain words.
- **A25** P5's language sweep (A13) also covers the rest of the Holidays screen in Vietnamese AND
  Indonesian (hero, policy reference, review panel — G33).
- **A26** P5 also looks on screen at what P4 could not see: a remove finishing, the home card's "Next:"
  line, the "Add it anyway" box, a blocked holiday, Indonesian text, the step-5 toast.
- **G36** Leftover test databases on the server (e.g. `pw_joining_69b0f`) share the addons directory and are
  not upgraded by a release; their background jobs then log bad-query errors. Not ours to drop; note it in
  /opt/deploy-notes.md and the deployment log.

## Gotchas from P5 (2026-12-09)

- **G37 (P5)** A domain on a field THROUGH a many2one, `('pb_leave_policy_id.country_id', '=', False)`, does not match
  records whose many2one is empty (no policy at all). Write `'|', (m2o, '=', False), (m2o + '.field', '=', False)`.
- **G38 (P5)** `hr.employee.department_id` has no column on `hr_employee` in this version (it lives on the person's
  version). Raw SQL joins `hr_version v ON v.id = e.current_version_id` and reads `v.department_id` (as G23 for calendars).
- **G39 (P5)** A running local server keeps serving the OLD asset bundle (same hash) after a JS/XML change, so a fixed
  error still shows. Purge `/web/assets/%` AND restart the server before re-checking a screen.
- **G40 (P5)** A form opened by an `act_window` with `target: 'new'` always opens in edit mode (the action service
  forces `readonly = false`), so it shows Save / Discard. Only a form arch with `edit="0"` opens read-only; context keys
  such as `form_view_initial_mode` do nothing in this version.
- **G41 (P5)** Every record attribute read goes through `biz_access`'s studio-policy `__getattribute__`: reading
  10,000 requests field by field cost ~3 s. Bulk readers (Leave records › Every entry) read plain SQL tuples built from the
  ORM's own `_search` query (G22) and format each date pair / translate each sentence once (6.6 s → 0.9 s at 4,520 people).
- **G42 (P5)** This version's `TransactionCase.assertRaises` does not accept a tuple of exception classes
  (`issubclass() arg 1 must be a class`): assert one class.
- **G43 (P5)** `_t()` inside a JS template literal (`${…}`) is not extracted into the `.pot`, so it never gets a `.po` entry
  (P1's "days left in total" / "days taken in total" were never translated). Append such entries by hand with the
  `odoo-javascript` flag, or keep `_t()` outside template literals.
- **G44 (P5)** A balance correction is charged by `hr.employee._get_consumed_leaves` AFTER the person's leave, as taken,
  into `leaves_taken` / `virtual_leaves_taken` (so stock and every policy job see it); readers that need "leave taken
  from an allocation" must subtract the per-allocation `pb_corrected` key (as `_pb_expired_allocs_compute` does), or a
  correction is counted as leave.

## Rulings after P5 (2026-12-09 22:40)

- **O9 (owner)** Overtime pay rates, the overtime week grid and the timesheet holiday flag follow the PERSON's
  own country's holidays (P6). Show the owner who is affected before it goes live.
- **O10 (owner)** Optional holidays: not now.
- **O11 (owner)** P5 is released at 1:00 am Sydney on 10 December 2026 (normal release hours), by Claude.
- **A27** P5's deviations are accepted (one table for add / take away; corrections refused on accrual-plan
  kinds; earlier years show no "left"). Remaining close-out items 3–5 and 7–10 stay open owner decisions.

## Gotchas from P6 (2026-12-09)

- **G45 (P6)** Clock payroll's holiday reader (`pb.clock.payroll._holidays`) is NOT "own calendar only": it takes rows on the
  person's calendar OR the company's default calendar (or none). Stock leave counting takes the person's calendar only. The
  two differ for anyone on a calendar copy whenever a holiday sits on the company calendar only. Do not call them "the same
  rule" in a handover.
- **G46 (P6)** The overtime week grid's `hr.attendance.weekentry._holidays(week_start, week_end)` has no employee (one set
  for every row, of every company the user works in). A per-person answer needs the seam
  `_holidays_by_employee(emps, week_start, week_end)` (pb_hr_workforce 19.0.4.26.0); `pb_time_hub`'s person week reads the
  same seam.
- **G47 (P6)** The old company-wide overtime reader (`pb.time.pay._closure_days`) reads EVERY holiday row in the company
  calendar's time zone. A row written on a calendar in a zone ahead of it (Ho Chi Minh, Jakarta copies of a UTC company
  calendar) then covers TWO local days — the day before the holiday became a public-holiday overtime day too. Read a row in
  its own calendar's zone (`pb.holidays._row_days`).
- **G48 (P6)** `res_company.country_id` is not a column (it is the partner's): raw SQL joins `res_partner` for the company
  country.
- **G49 (P6)** `resource.calendar.leaves.company_id` is computed (calendar's company, else `env.company`): a no-calendar row
  created with `'company_id': other` lands in `env.company`. Create it `with_company(other)`.
- **G50 (P6)** A test employee created with `payroll_country` and the company's DEFAULT calendar is moved onto a time-zone
  copy by `pb_hr_payroll_formula`; give a custom calendar and a `tz` equal to the calendar's to keep the fixture where it is.

## Rulings after P6 (2026-12-09 23:45)

- **A28** P6's deviations are accepted: a holiday also counts when it sits on another calendar of the
  person's own country (the set never gains a day for anyone); each holiday row is read in its own
  calendar's time zone (the old reader also treated the day BEFORE such a holiday as a holiday); the grid's
  per-person hook in pb_hr_workforce; the impact read gives hours only.
- **O12 (owner)** Live impact read 2026-12-09 23:40 (read-only): rize, sudima, payobook_template, p0clone —
  no affected day; payobook demo — 9 "day before" dates stop being holidays for 4,555 people, no overtime on
  them. Owner: release P6 TOGETHER with P5 at 1:00 am Sydney on 10 December 2026, one downtime.
- Open (not built): should approving draft/submitted public-holiday overtime on a day that is no longer that
  person's holiday be blocked; clock payroll still gives company-calendar holidays to everybody (G45).

## Rulings for P7 (2026-12-10 07:50 Sydney)

- **O13 (owner)** YES: HR gets a guided way to fix a leave request that blocks a holiday from being added
  ("Fix this" on a "Cannot be added yet" row; nothing is ever added or changed automatically).
- **O14 (owner)** TIME OFF › Leave calendar: "By person" is the default view and comes BEFORE "Month" in the switch
  (By person · Month · By department); a view the person chose before still wins.

## Gotchas from P7 (2026-12-10)

- **G51 (P7)** Stock re-counts a request WITH the holiday in place: the days the holiday gives back are counted before the
  balance check. P4's review checked the days as they stood, so a request over its balance by no more than the holiday's
  own day back showed "Cannot be added yet" although stock accepts the holiday. The review now places the holiday by SQL
  inside a rolled-back savepoint and re-counts first (`pb.holidays._place_holiday`). A request over its balance that the
  holiday's dates do not touch is never re-counted by stock and never blocks. Any future "would stock refuse?" probe must
  check it the same way; `test_t2_the_review_agrees_with_stock_both_ways` is the guard.
- **G52 (P7)** Refusing an APPROVED request touches its timesheet lines (stock `project_timesheet_holidays`): the refusing user needs
  timesheet read access. A Time Off administrator without it gets an access error — same as on the existing approval queue.
- **G53 (P7)** A `UserError` subclass with a `context` attribute reaches the screen with it (`serialize_exception` copies
  `exception.context` into `data.context`): that is how `PbHolidayBlocked` carries the "Fix this" target. Some writers wrap
  stock's `ValidationError` in their own `UserError` (`raise … from err`): look at `__cause__`, and keep the payload when
  re-raising.
- **G54 (P7)** `TestTimeoff2P5.test_t4_undo_restores_every_number` fails when the server's UTC date and the Vietnam test
  user's date differ (roughly 17:00–24:00 UTC). It fails the same way before and after P7: compare by name, do not chase it.
- **G55 (P7)** Disk: a full-repo copy per "before" run filled the disk mid-run. For a before/after suite comparison, extract
  ONLY the changed modules at the base commit (`git archive <base> <modules> | tar -x -C <dir>`, a few MB) and put that
  directory AHEAD of the worktree in `--addons-path` (the first entry wins, CLAUDE.md). Drop each test database when done.
  Expect a few pb_learn tests to fail or skip in the "before" run only: they open sibling modules' files relative to
  their own folder (ENOENT / "pb_hub is not beside pb_learn"). Judge those by running them directly on both codes.
