# LEAVESETUP — rulings and gotcha ledger

Add a row whenever a gotcha is hit. Every handover in this programme references this file.

## Rulings

- **LS1 — recording is not approving.** TIMEOFF2 R10 / AM97 say "never sudo an approval". That stands: nobody is ever let onto a decision they do not hold.
  What changes: once the ENGINE has completed a leave request and the current user holds an approved seat on its last approve step, writing the leave's state
  is a mechanical recording and runs elevated (the portal-supervisor seam at `pb_timeoff/models/hr_leave_approval.py:418-438`, generalised). The sentinel stays module-private.
  Python constraints and the leave-policy checks still run. Any other caller keeps today's behaviour.
- **LS2 — one editor.** After P2 nothing but Leave set-up writes who approves leave. `leave_validation_type` is a mirror (DESIGN §3), never a second source.
- **LS3 — never overwrite a customised Time off route silently.** Adoption is automatic only for a route equivalent to the seeded default.
- **LS4 — a path for a part of the business is an exception on top of the main path**, never a replacement; a kind always has a main whole-company path per company.
- **LS5 — "No approval" is type-wide.** Stock validates a `no_validation` type at create for every company, so for a kind shared by several companies
  "No approval" applies to all of them or none.
- **LS6 — part of the business = `pb.division`** for leave (the only scope a leave request carries; FACTS §3).
- **LS7 — tell payroll is always on** for "No approval" leave that falls in a pay month being worked out (a notice, never a step). "Ask payroll" is the switch `pb_lp_payrun_on`.
- **LS8 — the extra-check switches default OFF** on every existing company (no behaviour change at release).
- **LS9 — nothing is created or edited by hand on rize or sudima** (LEAVEPOLICY R10); migrations and screens only. Demo records are prefixed DEMO, never a tenant name.

## Gotchas

- LS-G1. The main checkout `/Users/adity/Documents/GitHub/gitlocal` is ~480 commits behind origin/19.1; `~/odoo19/odoo-local.conf` points at it. Always pass `--addons-path` with the worktree.
- LS-G2. `notify` steps ignore their condition and fire at submit (engine:1281-1302) — never use one for a conditional "tell".
- LS-G3. `seed.lay` takes the first workflow of (company, process) and ignores `kind_key`; with several leave workflows per company never call it to find "the" leave route — filter `managed_by = False`.
- LS-G4. `hr.payslip.run` has no `company_id`.
- LS-G5. `hr.leave.type` may be shared by companies (`company_id` empty) while paths, bindings and responsibilities are per company.
- LS-G6 (P1). A "before" `.pot` exported with `odoo-bin i18n export` from a database whose `--addons-path` puts a `git archive`
  copy of the old modules first still listed the NEW python code terms of `pb_timeoff`/`biz_approval_workflow`. Do not diff two
  exports to find a phase's new words: diff the AFTER export against the module's own `vi_VN.po`, limited to the phase's words.
  (`--addons-path` must come BEFORE the `i18n` sub-command.)
- LS-G7 (P1). A `models.UniqueIndex` fires at INSERT, before any `@api.constrains`: the caller gets a psycopg2 `UniqueViolation`,
  not the plain `ValidationError`. `pb.leave.path.use` checks "one row per (company, kind, part)" in `create`/`write` first.
- LS-G8 (P1). `self.env._(variable)` is never extracted, and a Selection label is a MODEL term, not a python one: a title compiled
  in the company's language must be an `_lt(...)` constant (exported with `#. odoo-python`), or the python lookup finds nothing.
- LS-G9 (P1). Steps written through the path (`step_ids` commands) reach the step's own create/unlink one line at a time; a
  shape check there sees half-written paths. The path writes them under a module-private batch marker and checks once at the end.
- LS-G10 (P1). With G55's extracted "before" modules, sibling-reading static tests change outcome by layout only:
  `TestApprovalStaticContract` (icons, area icons), `TestPolicyStatic.test_22_policy_assets`, `TestP7Vietnamese.test_z06c` fail
  BEFORE and pass after; `test_z06d`/`test_z06e` pass before (vacuously) and fail on the worktree for pb_comp_ben / pb_lifecycle /
  pb_formula_studio / pb_group catalogues this programme never touched. Judge those by name, not as regressions.
- LS-G11 (P1, live, read only). rize company 1 published its leave route rev 4 on 11 Dec 2026 with ONE step "their manager when
  validation_type eq ''" (FACTS §1.3 builder defect). It never holds, so every request takes the fast lane: requests 1053–1055 are
  "approved" with no decision, then stuck on the leave-policy evidence check. Not adoptable as default-equivalent (LS3).
- LS-G12 (P1). `ops/claude_clone.sh` uses ONE fixed name (`claude_clone`, port 8099) for every Claude session; another session
  (OPENROLE) used and dropped it minutes before this phase. Read the tail of `/opt/deploy-notes.md` before `up`, and `drop` after.
- LS-G13 (P1 review, Fable). The ten deviations in `LEAVESETUP_P1_REPORT.md` §6 are accepted as built. Notably: the `lp:` kind and the `lp_*` facts
  are sent only for an ADOPTED company, and People & backups still counts seats that managed routes need.
- LS-G14 (P2). A component prop given as a string literal in a template (`label="'Long leave also goes to HR'"`) is code, never
  translated: OWL only translates text nodes and plain `title`/`placeholder`/`aria-label`/`alt` attributes of HTML elements. Pass
  such words from a `_t()` getter (`w.long`), and keep a static test that scans only lowercase-tag attributes.
- LS-G15 (P2). The class prefix `pbls-` belongs to pb_training's Learning settings, which ships GLOBAL rules (`.pbls-row`). Leave
  set-up uses `pblsu-`.
- LS-G16 (P2). Copying a ready-made path cannot be SAVED unchanged: P1's C5 refuses an own path that asks the same people as another
  path for the same part of the business. `copy_path` therefore returns an unsaved draft the editor opens; the person changes it, then saves.
- LS-G17 (P2). An own path mirrors `leave_validation_type = 'hr'` (single validation), so stock records only the LAST approver
  (`first_approver_id` = their employee). When that approver has no employee record in the company (a payroll login, a named person),
  "First approval" on the leave stays empty; the route's decisions are complete on the approval request and the tracking message
  names the last approver. Not changed (the recording seam is out of scope).
- LS-G18 (P2, tooling). The Claude-in-Chrome window on this Mac cannot be narrowed (`innerWidth` stays at the screen width whatever
  `resize_window` says) and the app refuses to be framed, so a 390 px check needs another browser: a headless Chrome driven over CDP
  (the Playwright cache has `chromium_headless_shell-1148`; Node 24 has a global `WebSocket`). `/odoo/...` answers with `/bizapp/...`;
  `?debug=assets` survives only as `/web?debug=assets#action=<xmlid>`.
- LS-G19 (P2). `get_set_up` on a database with 14–80 kinds costs ~50 queries, flat in the number of kinds: the home-country rule
  (`_home_domain`, ~9), the old route read through P1's API (`_lp_legacy_*`, ~10) and the two team seats (~7) are most of it.
  Seeding (`_lp_ensure_company`, ~19) runs only when a ready-made path or a kind's main row is missing.
- LS-G20 (P2). An OWL template expression cannot call `parseInt`, `Number` or `String` (only `Math`, `Array`, `Object`, `Date`,
  `JSON`… are known): `t-on-change="(ev) => this.set('x', parseInt(ev.target.value, 10))"` compiles and then throws
  "vN is not a function" on change, saving nothing. Parse in a method. The Kinds of leave drawer's Company picker had carried this
  defect unnoticed; local tests and a quick local click-through did not touch it, the clone walk did.
- LS-G21 (P2, tooling). The clone is not locked: OPENROLE's `claude_clone.sh up` started two minutes after ours and restaged
  `/tmp/claude-clone` under our upgrade (FileNotFoundError on a staged file). A live release (`release.sh`) also stops the
  `claude-clone` service (SIGKILL). Read the tail of `/opt/deploy-notes.md` right before `up`, write a NOTE when you are waiting,
  and re-run `up` (and the walk fixtures) after a release.
- LS-G22 (P3). C2 switches a company onto its approval paths AT CREATION (`res.company.create`). A test whose story is a
  company still on its own leave route must create it with `with_context(pb_lp_keep_legacy=True)` (the P1/P2 fixture
  `LeaveSetupCase` and P2 test 13 do). Other suites' new companies are adopted now; compare them by name with the baseline.
- LS-G23 (P3). A word used in the browser must have an `#. odoo-javascript` entry; an entry flagged only `#. odoo-python`
  is never sent to the browser. P2 left nine such words (e.g. "Not on approval paths yet", "Not decided yet"): they
  showed in English in Vietnamese and Indonesian. Fixed by adding the flag line (text edit) to the existing entries.
- LS-G24 (P3). `pb_settings` has a `.pot` and `vi_VN.po` only: no `id_ID.po` at all, so the whole Settings page is
  English in Indonesian. Its two new P3 lines are in vi + pot only.
- LS-G25 (P3). A guided page shown INSIDE a Settings step sits in a card: the shell's `.pbgs-card h3` (15px) beats the
  guest's rail group headings (`.pbgs-steps h3`, 11px, same specificity, earlier). Restate 11px for the guest
  (settings_studio.scss, `.pblsu`); the Workforce set-up guest may carry the same look.
- LS-G26 (P3). The Settings "is set up" card is drawn over whatever step is current. When that step is a builder
  (`builderStep`, e.g. the leave step now) the side column went away with it, taking THIS AREA's links. `wideStep` and
  `builderStep` answer false while the card is shown.
- LS-G27 (P3, tooling). Local server: a CSS / XML edit after the server started is NOT picked up, even with
  `?debug=assets` (the bundle version is kept per process). Restart and `DELETE FROM ir_attachment WHERE url LIKE
  '/web/assets/%'`. Over CDP, successive `Runtime.evaluate` calls share one global scope: a second `const b` throws
  "Uncaught" — wrap each step in an IIFE.
- LS-G28 (P3). A client action gets `props.state` back on a breadcrumb return only from what it exported with
  `useSetupAction({getLocalState})`; `updateActionState` writes the URL, not that state. Without it Leave set-up came
  back from any door (Holidays, Leave policies) on step 1. Exported now, except inside Settings (the step there is the
  Settings page's state).
- LS-G29 (P3, Learn). A walkthrough's screen opens its `open` address; `action_pb_leave_set_up` reopens the step in the
  URL, so a walkthrough started after the page was left on step 5 found none of its step-1 anchors. Lessons open
  `action_pb_leave_kinds` (context `pb_ls_step: 'kinds'`, same page). In Watch, a pressed Continue that is replaced by
  another button (step 4 → 5: Finish) takes the spotlight with it; the card stays.
