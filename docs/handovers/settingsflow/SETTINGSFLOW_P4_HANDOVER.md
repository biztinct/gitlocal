# SETTINGSFLOW P4 — "First time": needed-first steps, Check and go live, new tenants land here

Builder: one Opus subagent. Architect: Fable (in-session). Read first, all binding: `SETTINGSFLOW_PROGRAM.md`,
`SETTINGSFLOW_LEDGER.md` (SF-R1…R14, SF1…SF30), `SETTINGSFLOW_P2_REPORT.md`, `SETTINGSFLOW_P3_REPORT.md`,
`docs/design/GUIDED_STUDIO_STANDARD.md`. Target look: `docs/design/settings-guided-poc.html` in **"First time"
mode**: Main tab (press Next through the needed-first steps, then Check and go live, then the live card); People and
Workforce tabs (Check and finish). Serve it with `python3 -m http.server` from `docs/design/`.

Worktree `/Users/adity/Documents/GitHub/gitlocal-worktrees/settingsflow`; rebase on `origin/19.1` first.

## 0. Rules (restate before any user-visible string)

- Never "Odoo" in anything a user sees. Screen words, few words. Technical names stay in code.
- On LIVE databases: no Go live pressed, no step confirmed, no setting saved. The ONLY live data changes allowed
  are the ones listed in §6, and they are owner-approved.
- Never a password in a file, a commit or a log. Never deploy to `abm`. Never `rsync --delete` into the addons root.
  Never force-push `19.1`. Check staged files for secrets and customer data. Follow SF11 with Codex.

## 1. Scope

| # | What the owner sees |
|---|---|
| 1 | **Two modes on every Settings page:** First time / Later on, a small two-button switch. On main Settings it sits in the top bar; on a menu Settings page it sits at the top of the rail. A page opens in **First time** until it is finished (main: until Go live), and in **Later on** after that. The reader can switch at any time, and the choice is remembered per page in `sessionStorage`. |
| 2 | **First time rail:** **NEEDED FIRST** (with "n of m"), then those steps. Then **READY WITH DEFAULTS** (with its count): folded to "Show N more", except the step currently open. Then **FINISH**: main "Check and go live", menus "Check and finish". No "Find a setting" in this mode; no At a glance step. |
| 3 | **First time stage:** same question, lead, facts, inline controls (P3) and Open buttons as Later on. The footer is ON: ghost Back, and the solid primary "Next: <next step title>" ("Next: check and go live" on the last). A needed-first step that has no data rule (§3) shows one more outline button, **"This is right"**. Pressing it marks the step done for this database. Undo is in the toast. |
| 4 | **Top bar in First time:** the meter is ON, reading "n of m needed done". |
| 5 | **Check and go live** (main) / **Check and finish** (menu): one row per step. Each row has the step's icon, title, current value in a few words, a pill (Done / To do / Default) and "Change" (jumps to the step). The lead line says "Still needed: A, B." or "Everything needed is in. The rest works on defaults." The primary **Go live** / **Finish** is disabled while any needed step is To do. Pressing it asks first. Main: "Go live now?" / "People can sign in and pay can be run. You can change anything later." / ok "Go live". Menu: "Finish setting up <Menu>?" / "You can change anything later from this page." Then the done card (shell `GsDone`): main "<Company> is live" + "Each area's own settings are next, whenever you are ready." + buttons "See every setting" (switches to Later on) and "Go to Home". |
| 6 | **At a glance** (Later on, main) and the done card: one tile per menu with a small ring showing "n of m needed done" or "Set up". |
| 7 | **New tenants land here.** A newly made company's administrator signs in straight into main Settings in First time mode. After Go live, their first screen becomes Home. |
| 8 | **Email step words and warning** (owner decision 2026-12-07, SF-R13): <ul><li>Amber whenever emails failed in the last 7 days, unless this site is marked quiet.</li><li>Quiet sites: sudima and p0clone.</li><li>payobook.com WILL show amber. That is wanted: its sender is off on purpose, and the owner wants to see it.</li><li>The lead line follows the truth: a site with an active sender says "Works already. Use your own server if you prefer."; a site with none says "Email is off here. Open to set up a sender."</li><li>Remove P3's "no server = neutral" rule (SF-R12 is replaced).</li></ul> |

### Binding non-goals
- No Learn practice-copy redraw; that is P5.
- No new inline settings beyond P3's.
- No change to which cards exist or where they live.
- Do not switch any email sender on or off. Do not touch any mail queue.
- Do not change demo users' landing. Do not change employee-only landing. Do not touch the landing of any existing user.

## 2. Needed-first steps (the list — use exactly)

| Page | Needed first (in this order) | Everything else |
|---|---|---|
| Main | Your company · Access & delegation · Formula Engine · Approval Matrix | ready with defaults |
| People | Job structure · Documents | defaults |
| Hiring | Hiring set-up · Countries | defaults |
| Payroll | Bank layouts · Insurance & Tax | defaults |
| Workforce | Set up Workforce · Kinds of leave | defaults |
| Talent | Goal years | defaults |
| Learning | Country packs | defaults |
| Home, Calendar, Expenses, Insights, Compliance | none | all defaults; the page counts as set up, its tile shows "Set up" |

A needed-first step the reader cannot see (gated) is not counted for that reader. If every needed step is hidden,
the page counts as set up.

## 3. When a step counts as done (server, one call)

`pb.settings.setup_progress()` → `{pages: {main|<menu key>: {needed: [refs], done: [refs], live: bool}}}`.
- It runs under the reader's own rights (SF-R8) and is cheap: reuse the P2 fact providers where possible.
- A step is **done** when its data rule passes OR it has been confirmed ("This is right"), stored as
  `ir.config_parameter` `pb_settings.confirmed.<ref>` = `<uid>|<UTC date>`.
- Data rules (find the models; drop a rule that has no cheap true source and say so; such a step relies on
  "This is right"):

| Step | Done when |
|---|---|
| Your company | company name set and not the stock default name; country set |
| Access & delegation | no data rule → "This is right" |
| Formula Engine | ≥ 1 active pay scheme |
| Approval Matrix | ≥ 1 route in use |
| Job structure | ≥ 1 job |
| Documents | ≥ 1 letter template |
| Hiring set-up | ≥ 1 hiring stage |
| Countries | ≥ 1 hiring country with an owner |
| Bank layouts | ≥ 1 layout in use |
| Insurance & Tax | tables exist for the company's country |
| Set up Workforce | the Workforce set-up studio's own "finished" state, if it records one; else ≥ 1 shift |
| Kinds of leave | ≥ 1 kind switched on |
| Goal years | ≥ 1 current goal year |
| Country packs | ≥ 1 pack on |

- **live:** main = `ir.config_parameter` `pb_settings.live` set; menu = `pb_settings.live.<menu key>` set.
  `pb.settings.go_live(page)`:
  - It is system-only.
  - It refuses with a plain message if a needed step is not done.
  - It sets the flag.
  - For main only, every system user whose `action_id` is the Settings action gets `action_id` = the Home hub
    action (`pb_home_hub.action_pb_home_hub`; if that is missing, the dashboard action).
- Confirm and undo: `pb.settings.confirm_step(ref, on=True|False)` is system-only and accepts only needed-first
  refs.

## 4. New tenants (pb_tenants)

- Tenants are clones of the template database (`pb_tenants/models/service.py:833` `_step_clone`;
  template = `_template_db()` `:285`, parameter `pb_tenants.template_db`, default `payobook_template`).
- The administrator's home is set in `_step_configure` (`:1090-1097`, currently `pb_dashboard.action_pb_dashboard`).
  Change it: when `pb_settings.action_pb_settings_hub` exists in the tenant, use it; else keep the dashboard.
- The clone must start NOT live. The template must therefore carry no `pb_settings.live` parameter.
  In `_step_configure`, also delete every `pb_settings.live*` and `pb_settings.confirmed.*` parameter of the clone
  (belt and braces).
- Existing databases must NOT suddenly open in First time. A `pb_settings` **post-migrate** script (this version's
  upgrade) sets `pb_settings.live` and every `pb_settings.live.<menu>` for the menus installed there, on every
  database **except the tenant template** (`pb_tenants.template_db` parameter if present; else
  `dbname == 'payobook_template'`; log which rule decided). A fresh install sets nothing (no post_init), so a
  brand-new database is not live.

## 5. Email (SF-R13, replaces SF-R12)

- Quiet site marker: `ir.config_parameter` `pb_settings.email_quiet` = `1`.
- Warning = failures in the last 7 days AND not quiet. Quiet sites: the fact reads "Off on purpose", no amber, not
  counted on At a glance.
- Lead per state as §1.8. Update `STEP_WORDS` / the facts provider; update the two P3 tests that pinned SF-R12.

## 6. Live data changes in this phase (owner-approved 2026-12-07; do exactly these, nothing else)

1. On `sudima` and `p0clone`: set `pb_settings.email_quiet = 1` (after the release, through the release user's
   shell or a SQL insert of the parameter; note the exact command in the report).
2. The post-migrate of §4 runs by itself on payobook, p0clone, rize and sudima (sets live), and skips
   payobook_template. Verify the result on all five.

## 7. Architecture notes

- Extend `SettingsStudio` (P2/P3) with `mode`. First time uses the shell's existing parts and props, the
  additive ones included (P2):
  - the groups `{required: "Needed first", optional: "Ready with defaults", finish: "Finish"}`;
  - `progress` on, `footer` on, `filter` for the fold;
  - `primary` driven by the shell's `next()`;
  - the last step rendered with `GsChecklist`-style rows (reuse; add a modifier only if needed, SF-R9);
  - `GsDone` for the done card.
- **Mini ring on tiles:** if the shell has no small ring part, add one additively (`GsRing`, SF-R9).
- **Landing:** only the tenant-provisioning change of §4. No sign-in hook.
- **Learn's `publishPlace`:** unchanged contract (SF12); the mode is not a lens.

## 8. Tests (baseline first on a fresh `sf_base` copy; same suites as P3 + `pb_tenants`)

- **T1** `setup_progress` on a database with nothing set → main needed 4, done 0 (or the rules' true answer on
  `sf_base`, stated); a confirmed ref counts as done; unconfirm undoes.
- **T2** Data rules: create the minimum record for three rules (job, leave kind, goal year) → done.
- **T3** `go_live('main')` refuses while a needed step is To do; succeeds when all done; sets the flag; moves
  only system users whose `action_id` was the Settings action.
- **T4** Non-system user: `go_live`, `confirm_step` raise `AccessError`; `setup_progress` returns only steps they
  can see.
- **T5** Post-migrate: on a test database sets live + per-menu flags; with `pb_tenants.template_db` = this
  database's name it sets nothing.
- **T6** Tenant provisioning (unit-level, patched env): the admin gets the Settings action when it exists, else
  the dashboard; the clone's `pb_settings.live*` / `confirmed.*` parameters are removed.
- **T7** Email: quiet → no warn and "Off on purpose"; not quiet + failures → warn (with or without a server);
  lead follows the active-server state.
- **T8** Static: words (no "Odoo", `_t` literals, `.pot` complete — SF16), icons, no emoji.
- **T9** All P1–P3 tests pass unchanged except the two email tests deliberately updated (name them).

## 9. Browser walk (local; SF5, SF6, SF22)

- **W1** On a local copy with the live flags removed, as admin, main Settings opens in First time with 4 needed
  steps. Next walks them. "This is right" on Access ticks it, and Undo unticks it. Show 18 more / Fold away.
  Check and go live lists To do. Go live is disabled.
- **W2** Make the rest done (create the records, or confirm). Go live asks, then shows the done card. Reload: it
  opens in Later on. At a glance tiles show rings.
- **W3** People › Settings in First time: 2 needed, then Check and finish, Finish, done card. Back on main, the
  People tile shows "Set up".
- **W4** The mode switch on both kinds of page is remembered per page.
- **W5** Simulated new tenant: a fresh local database with `pb_settings` installed. The admin's first screen is
  Settings First time (set `action_id` as `_step_configure` would, or run the provisioning unit with a patched env).
- **W6** Email: quiet flag on → "Off on purpose"; off with failures → amber + At a glance row.
- **W7** Regression: Add employee, Leave policies, Workforce setup unchanged; Later on mode unchanged from P3
  (same walk as P3 W1–W5, quick).
- **W8** Narrow widths 1000 / 700px; Vietnamese.

## 10. Release

- Read `/opt/deploy-notes.md` first. Bring onto `origin/19.1` and push `HEAD:19.1`.
- `WHO="Opus SETTINGSFLOW P4" tools/release.sh normal <changed modules> upgrade`. The post-migrate is a data
  step, but it only adds parameters; tier `normal` with last night's backup is enough.
- If a later commit already carried yours live, verify instead (SF11).
- After the release:
  - Run §6.1.
  - Check the flags on all five databases:

    | Database | `pb_settings.live` | `email_quiet` |
    |---|---|---|
    | payobook, p0clone, rize, sudima | set | — |
    | payobook_template | NOT set | — |
    | sudima, p0clone | — | set |

- **Live look as the QA user on payobook.com** (look only):
  - Settings opens in Later on (it is live).
  - Outgoing email is amber, with the "Email is off here" lead.
  - At a glance shows rings or "Set up".
  - 0 console errors.
- On rize, look only: no amber; its sender's name shows.
- Versions on all five databases; module trees hash-identical.

## 11. Report — `SETTINGSFLOW_P4_REPORT.md`

1. Commits.
2. Tests before → after with failing names.
3. Data rules shipped and dropped (with reasons).
4. Needed / done per page on `sf_base` and, read-only, on each live database. Report the counts only; never
   press anything.
5. Flags per database after the release, plus the exact §6.1 command.
6. Tenant provisioning change, and the W5 result.
7. Email result per database.
8. Release line, versions ×5, hash check, live look.
9. Deviations, with reasons.
10. Open questions for P5 (Learn catch-up) and any close-out.
11. New gotchas → ledger SF31+.
