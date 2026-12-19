# TIDY-E — employee "Full details" clean-up by Country of Work (build; own go-live after)

Owner rulings R11–R13 (`FORMSTUDIO_LEDGER.md`, same folder — its rules for every
phase are binding). Evidence and seams: `FIELD_AUDIT_FACTS.md` (same folder: verdict
per box, root cause §3, how to hide from a bridge module §4, date fix §5, Country of
Work §6, careful list §7, unsure §8) and the spreadsheet
`/Users/adity/Documents/GitHub/gitlocal/outputs/field-audit-2026-11-20/employee_field_audit.xlsx`
(the per-box list IS the specification: its verdict column decides each box; the 5
UNSURE rows are now REMOVE FROM SCREEN). Do not re-derive the audit; re-check
file:line you touch. Branch `tidy-e` from `origin/19.1`; own database; drop it after.

Customer context: Rize is testing now; India / Singapore staff see Indonesian and
Vietnamese boxes. After this phase an employee sees only general boxes plus the
boxes of their own Country of Work.

## Scope
1. New bridge module `pb_employee_form_tidy` (view inheritance + small Python; reach
   the owning modules from outside per FACTS §4 — do not edit `pb_people`,
   `pb_employee_vault`, `pb_me_tax`, legacy country modules, unless a seam is
   impossible: then the smallest hook, listed file:line with the reason).
   a. REMOVE FROM SCREEN (26 + 5): the box leaves the employee form for everyone.
      The FIELD stays in the database with its values (no column dropped, no data
      deleted, still importable/mappable if it was). Empty section headings and empty
      tabs left behind disappear too.
   b. HIDE BY COUNTRY (40): visible only when the employee's Country of Work is that
      box's country. Whole sections/tabs that end up empty for a person are hidden
      for that person. A person with NO Country of Work sees no country boxes and
      one quiet line where they would be: "Set Country of Work to see country
      details" (HR only).
   c. Root cause (FACTS §3): the tabs that swap to the new summary only for Vietnam
      staff must stop falling back to the old boxes for everyone else.
   d. "Date of Joining" shows the year always (FACTS §5); check the same widget on
      other dates of this form and fix them the same way.
   e. The box that holds Country of Work is labelled "Payroll Country" on the
      Settings tab but "Country of Work" on the People list filter: label it
      "Country of Work" everywhere a user sees it (vi/id too), and show it near the
      top of the form (read where it is today; do not move the field's storage).
2. Payroll-ready (R12): People list "Payroll-ready" figure, "Not payroll-ready" tab
   and the "Bank details" filter count a person as having a bank when they have an
   APPROVED bank account — use exactly the notion the payment list / bank layouts
   use for "approved account on record" (`pb_pay_delivery` / `pb_bank_ocr` two-stores
   helper; a change still waiting for approval does not count; a person paid by the
   Vietnamese file with only `vietnam_bank_*` filled keeps counting as today so no
   Vietnam figure gets worse — record before/after counts per database). Then the old
   Account Number (and Bank, if nothing else reads it — verify) box leaves the screen.
   Reach `pb_people` by `_inherit` of the method that computes readiness.
3. Country of Work — data AND its on-screen twin (R13):
   a. Mapping: Country of Work must be a normal destination in Mapping from the
      payroll Excel for ANY pay set-up (today only the India / Singapore files map
      it — FACTS §6). Verify it is offered as a destination under a clear name
      ("Country of Work") in the employee lane, accepts a country name, ISO code or
      local spelling (Vietnam / VN / Việt Nam; Indonesia / ID; India / IN; Singapore
      / SG …), reports unknown values in the import review instead of failing, and
      that it is on the Updates sheets. Fix what is missing through the documented
      seams (`FS_HOST_FACTS.md` §D); no hard-coded customer names.
   b. On-screen fill: People list bulk action / a button on the People list for HR
      managers: "Fill empty Country of Work from pay set-up" → preview (how many
      people per country, how many cannot be decided and why) → confirm → fills ONLY
      empty ones from the pay set-up the person is paid under (contract's pay scheme
      country; never overwrites; logged who/when/how many). Idempotent.
   c. The deployer runs that SAME action (not a private script) on each live
      database after go-live and reports the preview counts; where a person belongs
      to pay set-ups of two countries, they are left empty and listed.
4. The small flaw from the Step 2 browser check: the gap between the tax number box
   and its hint line on My Payobook › Tax details — only if it is a one-line style
   fix in a module you may touch from outside; else list it.

## Careful (binding)
- FACTS §7: never hide a box that a constraint requires on save for that person;
  computed summaries ("Contribution summary" etc.) stay correct; a hidden box keeps
  its value and is never blanked by a save of the form (test: save a form where
  hidden boxes hold values → values unchanged).
- Nothing that reads these fields changes: pay formulas, mappings, Vietnam
  social-insurance reports, bank files, tax returns / year-end / fund files, My
  Payobook. One payslip per country recomputed identical before/after.
- Side panel, My Payobook and reports are out of scope (form only) — except the
  Payroll-ready figure (item 2).
- White-label: the word "Odoo" never user-visible. vi/id PO for every new string.

## Tests (numbered)
1 For an employee of each Country of Work (VN, ID, IN, SG, none): the set of visible
boxes on the form = general boxes + own-country boxes, checked against the
spreadsheet verdicts programmatically (the test reads a committed, name-free copy of
the verdict table — field code, verdict, country only; never commit the outputs
file); no Indonesian/Vietnamese box for an Indian employee; 2 removed boxes absent
for everyone, their columns and values intact; 3 save with hidden values → unchanged;
4 Date of Joining shows the year; 5 Payroll-ready counts: approved account → ready;
waiting change → not; Vietnam-only fields → as before; 6 Mapping: a file column
"Country" mapped to Country of Work sets it for VN/ID/IN/SG spellings, unknown value
listed in review; Updates sheet sets it; 7 Fill action: preview counts, fills only
empties, never overwrites, two-country people left and listed, second run does
nothing, HR manager only; 8 payslip per country identical; 9 access: who could see a
box before still can (for their country) — no box newly visible to anyone; 10 touched
suites = baseline (incl. the static-contract tests that read vault/people source);
11 silent install (no employee row written by install); 12 PO gate + grep;
13 browser walk on the local copy as HR for one employee per country, desktop +
phone, screenshots in the report, console clean.

## Report — `docs/handovers/formstudio/TIDY_E_REPORT.md` on `tidy-e`
As the ledger says, plus: the final per-box table (shown to which countries), any
box whose verdict you had to change and why, before/after Payroll-ready counts on
your local data, deploy notes (modules to `-i`/`-u`; the fill action to run per
database with its preview; rize rehearsal needs), owner questions as real-world
questions. Final message under 200 words, plain simple English, screen words only.
