# PORTAL3 — shared notes for every worker

Goal: three additions to the employee portal home (`/my`, module `pb_me_portal`):
Policies, Work from home, Leave calendar. Each must look like the existing premium
My Payobook pages, at 1440 px and 390 px, and work for an ordinary employee login.

## Hard rules
- Work ONLY in your own worktree. Do not commit, push, deploy, ssh, touch any server, or start other agents.
- NEVER write "Odoo" in any text a user can see (labels, help, errors, manifest name/summary, PO msgstr). Product name: Payobook. Technical identifiers stay as they are.
- Never hard-code a customer's name, people, or project notes in code, tests, help or examples. Demo records: prefix `DEMO`. The repository is public: no customer data, no passwords.
- Plain, very easy English. Short sentences. Few words per screen. No technical field names on screen.
- Icons: Lucide via `pb_me_portal.ess_icon` / `pb_ess_workforce.work_icon`. Never Font Awesome or emoji. Pass names with `t-value="'name'"`, never a t-set body (branding trap, pb_ess_workforce/views/portal_templates.xml:8-16).
- Reuse the `.pbme` kit (hero, cards, buttons, badges, empty state, Inter, colour tokens). New SCSS is a thin layer with its own prefix, loaded in `web.assets_frontend`.
- All CustomerPortal subclasses merge into ONE class: give every controller helper and method a unique prefix.
- The route is the gate: the employee is always the SESSION's own (`_ess_employee()` from `pb_me_portal.controllers.portal.PbMePortal`). Never accept an employee id from the request. Read under sudo only after that check, and return only the fields the page shows. Portal logins have no model access; add none.
- A failure in a home tile/card must never break `/my`.
- `with request.env.cr.savepoint()` around writes; errors become a plain sentence on the page, never a 500.
- Every template sentence on one line. No `%`-formatting inside `t-att-*`. One whole sentence per translated term.
- Translate every new user-visible string to Vietnamese and Indonesian (`i18n/vi.po` / `vi_VN.po`, `id.po`, following the files already in that module; code strings need `#. odoo-python` and the template strings their `model_terms` reference). Copy the module's or a sibling's `test_po_gate.py`.
- Bump the manifest version of every module you change.
- Contrast: 4.5:1 normal text, 3:1 large text. Visible keyboard focus. No horizontal overflow at 390 px. Touch targets 44 px.

## Tiles (pb_me_portal/models/pb_me_home.py:60-215)
`TILES[url] = {group, icon, tone, seq}`; seq = GROUPS.index(group)*100 + position. Register from your own module with
`TILES.setdefault(...)`, exactly like pb_me_tax_cert/models/pb_me_home.py, and inherit `portal.portal_my_home` for the
markup like pb_me_tax_cert/views/portal_templates.xml. Positions fixed for this work:
- `/my/policies`  group `me`,   seq me*100+13 (right after Tax certificates, +12)
- `/my/work/remote` group `time`, seq time*100+9 (right after Business trips, +7; +8 is hidden)
- `/my/leave-calendar` group `time`, seq time*100+10
pb_me_portal/tests/test_me_home.py test_02 pins the "Me" list: add your url to its `added` tuple if you add to "Me".

## Local test copy
Odoo source and venv: `~/odoo19`. PostgreSQL is local. Recipe: docs/handovers/leavepolicy/LEAVEPOLICY_REPORT.md:220-228
and docs/handovers/openrole/OPENROLE_P8_REPORT.md. Base database to copy: `or8_walk` (DEMO data) — `createdb -T or8_walk p3_<yours>`;
it predates the current code, so upgrade it to your worktree once, then copy that for test runs. Use a free `--http-port`,
never `--no-http` with tests. Tags: check the log says "of N tests" with N > 0. Drop every database you made when finished,
except the one walk database, whose name you report.
Run scheduled jobs off (`--max-cron-threads=0`). No email.
Browser: headless system Google Chrome through `playwright-core` (OPENROLE_LEDGER OR7). Delete your screenshots when done,
after looking at them yourself.

## Report (300 words or fewer)
What changed (files), what was run and the result, what you saw in the browser at both widths, contrast figures, anything open.
State failures plainly. Compare any failing test against the base before calling it pre-existing.
