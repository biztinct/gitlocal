# FS-7 — Standard boxes: hide and rename (owner ruling R23, 2026-11-20)

Read first (binding): `FORMSTUDIO_LEDGER.md` (rules, R1–R23), `FS_HOST_FACTS.md`,
`FS_HOSTS_HANDOVER.md` (+ both addenda), `FIELD_AUDIT_FACTS.md`, `FIELD_TIDY_HANDOVER.md`,
`FS_DEPLOY_HANDOVER.md` (deploy method + ALL non-negotiables apply unchanged) — all in the main
checkout `/Users/adity/Documents/GitHub/gitlocal/docs/handovers/formstudio/` (untracked; read
there). On `origin/19.1`: `FS1..FS6_REPORT.md`, `TIDY_E_REPORT.md`, `TIDY_E2_REPORT.md`,
`FS_DEPLOY_REPORT.md` (§8 gotchas, esp. FSD-1), and `FS_FOLLOWUP1_REPORT.md` once it exists.

## Owner ruling (verbatim intent)
The Form builder today handles only fields the customer adds. The owner wants an administrator
to be able to **switch a standard box off** and **change its label**, **per Country of Work**, on
the employee and the contract. NOT in scope: moving boxes between tabs/sections (explicitly
declined), changing a box's type, required-ness or who may edit it.

## Scope
1. In the Form builder (Field library + overlay), a second list "Standard boxes" for each host
   (employee, contract): every box that appears on the side panel / full page / Full details,
   under its on-screen label, grouped by the tab it sits on.
2. Per standard box an administrator can set:
   - **Shown / Hidden** — for everyone, or "Hidden for these Countries of Work" (same country
     picker and semantics as R10 on own fields; a country limit never clears values).
   - **Label** — a custom label, per language (en, vi, id); empty = the built-in label. "Reset"
     puts the built-in label back.
3. Effect everywhere the box is shown to a person: employee Full details (restyled native form),
   employee side panel, contract panel, contract cockpit page, full native contract form, the
   People/Contracts table-view column header and column picker, Excel export header. NOT changed:
   Mapping, Updates sheets, pay data files, formulas, reports, My Payobook (their names are
   contracts with files customers already hold — leave them; say so in the report).
4. **Locked list (cannot be hidden; label CAN be changed unless stated):** anything a payslip,
   bank file, statutory file, approval or access rule reads or that is required to save the
   record — at minimum: name, company, Country of Work, department, job, manager, work email,
   contract start/end, wage and wage currency, pay scheme / salary structure, contract status,
   bank account, tax and social-insurance numbers and flags, working schedule, user/login. Derive
   the full list from code (required fields, fields read by `pb_hr_payroll_formula`, bank/filing
   readers, `pb_employee_form_tidy` country rules), keep it in ONE hook
   (`_pbfs_standard_locked(model)`), and show locked boxes greyed with the reason "Pay or
   statutory files depend on this box". Country of Work, company and name: label locked too.
5. Hiding is a SCREEN rule only: the field stays in the database, readable by formulas, imports,
   Mapping and reports; values untouched. A hidden box that is required-on-save must never be
   hideable (covered by the locked list — test it).
6. Interaction with TIDY-E's by-country rules: the built-in country rule and the administrator's
   rule combine as "hidden if either says hidden"; the administrator cannot force-show a box the
   built-in rule hides for a country (say so on screen: "Not used in <country>").
7. Publish/draft, history and undo exactly as own fields (same draft → Publish flow, same audit
   lines). Pay-run guard does NOT apply (no column is added or dropped) — verify and say so.

## Architecture (seams; clone precedents, do not invent)
- Store on the existing `pb.form.field.meta` (one row per model+field, already carries `vis`,
  countries, portal flags) — add `std_hidden`, `std_hidden_country_ids`, `std_label` (translate)
  — or a sibling model if the meta model assumes `x_pbfs_` names; decide after reading FS-1.
- Native forms: extend `_pbfs_sync_native_view` (the generated inherited view that adds the
  "Company details" tab) to also emit `invisible`/`string` attributes for standard boxes.
  FSD-1 applies: a property change must regenerate the view itself, not wait for Publish of a
  layout. Never write `string` onto `ir.model.fields` of a standard field (would leak into
  Mapping/Updates/exports and be reset by upgrades); label override lives in the view + the
  client grid only.
- Panels / cockpit pages (OWL): they render through the bridge patches of
  `pb_form_studio_people` / `pb_form_studio_contracts`; feed hidden/label through the same
  `fields_for(model, purpose, record)` payload, one place.
- Lists: `pb_form_studio_lists` + `pb_filter_kit` column model — header label + picker only.
- Country of Work evaluated per record exactly as R10 does today (same helper).
- No edit to standard addons, `pb_lifecycle/`, `pb_pack_*`, `pb_me_portal`.

## Safety rails
- Silent install ×5: no box hidden or renamed anywhere until an administrator acts (0 rows).
- Tenant administrators only (same gate as the Field library); every write refused server-side
  for anyone else.
- Upgrade-safe: `-u` of `hr`, `pb_contracts`, `pb_employee_form_tidy` must not lose or break the
  generated view (test by upgrading them on a local copy with 3 boxes hidden + 2 renamed).
- A box named in the generated view that no longer exists after an upgrade must not break the
  form: regenerate defensively and drop the dead row with an audit line.
- White-label: the word "Odoo" never in any user-visible string, file, file name or .po msgstr;
  "Payobook" never in generic `biz_*` modules. No credentials/passwords anywhere; counts only,
  never employee data. Design mandate (verbatim): "extreme WOW, best in class"; Lucide icons,
  no emoji, no gradients, locked palette.

## Numbered tests
1. Hide "Blood type" for everyone → gone from Full details, side panel, table picker; value in
   DB unchanged; formula/import reading it still works.
2. Hide "Job level" for India only → hidden for an India employee, shown for Vietnam.
3. Rename "HR Responsible" → new label on contract panel, full contract form, table header,
   Excel header, in en; vi/id fall back to built-in until set; Reset restores.
4. Locked box (wage, bank, Country of Work): Hide control disabled with the reason; direct RPC
   refused.
5. TIDY-E interaction (rule 6) on an Indonesian-only box for a Vietnam employee.
6. Non-administrator HR manager: list not reachable, RPC refused; they simply see the result.
7. Silent install on a copy: 0 rows, pages byte-identical markup before/after for 3 employees
   and 3 contracts (per country).
8. Three payslips recomputed identical after hiding 5 boxes and renaming 5.
9. Upgrade test of the three host modules with rules in place (rail above).
10. Draft → Publish → history → undo; two workers see the change without restart.
11. vi/id PO gate; grep for the forbidden word; console clean; 390 px walk.
12. Performance at Rize size: a hide/rename publishes in < 2 s; no table lock (no DDL).

## Deploy
Branch `fs-7` from `origin/19.1`. Do NOT deploy before the follow-up builder's
`FS follow-up` DONE line is in `/opt/deploy-notes.md`; rebase on the then-current `origin/19.1`,
re-run tests 7–9, then go live ×5 exactly as `FS_DEPLOY_HANDOVER.md` (backups, quiet 15 minutes
on rize AND payobook, START/DONE, hashes + versions ×5, jobs = snapshot, never roll back, never
over another open START, databases payobook, payobook_template, p0clone, rize, sudima ONLY).
Scope local test runs with `--test-tags`. On payobook.com: rename one demo-safe box and hide one
(demo data add-only is about records; undo both after checking, or keep one clearly harmless
example and say which). Usage-limit error mid-deploy: finish the database you are on, START the
service, DONE/FAILED in the deploy notes, PAUSED at the top of the report.

## Report — `docs/handovers/formstudio/FS7_REPORT.md` (commit + push 19.1)
Results per numbered test; the full locked list in a plain-words table (box as on screen |
why locked); where labels deliberately do NOT change (Mapping, Updates sheets, My Payobook);
gotchas for the ledger; owner questions as real-world questions. Final message under 250 words,
plain simple English, screen words only. Trailer
`Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
