# FIELD AUDIT — legacy country fields on the employee "Full details" form (READ-ONLY)

Owner request 2026-11-20 after Rize's testing on rize.payobook.com (India / Singapore
staff see Indonesian and Vietnamese boxes): find every field on the employee form
that was added for one country under the OLD per-country payroll design and is no
longer used. The owner's belief to CONFIRM OR CORRECT with evidence: "payroll now runs
on pay formulas and pay schemes; such values are stored in contract components and
used by formulas; the employee-form boxes are not used at all."
Do not assume he is right — several of these boxes ARE read today (examples to check,
not a complete list: Vietnam social-insurance number → the Vietnam social-insurance
reports; `vietnam_bank_*` → the Vietnamese bank file; NPWP / NIK / PTKP / PAN / PF /
ESI / CPF-type identifiers → the Step 2 tax returns, year-end forms and fund files
via identity probes in `pb_form_lines`, and `pb_me_tax`'s Tax details page; dependants
→ tax; anything in the formula input catalogue `application_domain_sources.py`).

Read first: `FS_HOST_FACTS.md` (same folder; employee screens §A, reach §D),
`docs/handovers/wdgap/WDGAP_S2_FACTS.md`, and on origin/19.1 the S2 reports
(`WDGAP_S2A/S2B1/S2B2/S2D_REPORT.md`) for which employee fields the paperwork reads.
Code at `origin/19.1` (`git fetch origin`; `git show` / `git grep` — do not switch
branches in the main checkout). Live server ssh alias `Payobook19v2`: READ-ONLY
(SELECT only, on databases `rize`, `sudima`, `payobook`; no writes, no restarts, no
odoo shell writes). Print/store NO employee names, numbers or values — counts only.

## Deliver
1. `/Users/adity/Documents/GitHub/gitlocal/outputs/field-audit-2026-11-20/employee_field_audit.xlsx`
   (never committed) — one row per field that appears on the employee native form as
   rendered on `rize` (get the combined arch for `hr.view_employee_form` from the
   live DB read-only: the stored inherited views in `ir_ui_view`, or reproduce on a
   local DB built from origin/19.1; include every notebook page: Work, Resume,
   Personal, Settings, Payroll Info, Employment profile, Insurance (BH), Tax &
   Dependents, Payroll facts, and any other). Columns: tab, section heading, label on
   screen, field code, module that defines it, module/view that puts it on the form,
   country it belongs to (VN / ID / IN / SG / TH / MY / KH / general), type;
   **who reads it today** (each as yes/no + where, file:line): pay formulas (formula
   input catalogue; AND actually referenced by any formula / mapping / import mapping
   in the live schemes of rize, sudima, payobook — count), pay-data import or Updates
   sheets write to it (count of mappings), Vietnam social-insurance reports, bank
   files / payment list, Step 2 tax returns / year-end / fund files, My Payobook
   pages, side panel, reports/Explorer, other code (grep count outside its own
   module); **is the same value held as a contract component** on live schemes (which
   component label, per database); **how many employees have it filled** per database
   and per Country of Work (counts only); **verdict**: KEEP (used — say by what),
   HIDE BY COUNTRY (used, but only for that country's staff), REMOVE FROM SCREEN
   (unused everywhere, empty or duplicated in components), or UNSURE (say what would
   settle it). Never recommend removing a field something still reads.
2. `docs/handovers/formstudio/FIELD_AUDIT_FACTS.md` (MAIN checkout, untracked; no
   commit) — engineering summary: counts by verdict and tab; the list of fields the
   owner's belief is WRONG about (used today) with evidence; how each tab/section
   could be hidden by Country of Work from a bridge module without editing the
   modules that own the views (view inheritance + `invisible=` on a country field —
   name the exact field to test); the cause and smallest fix of "Date of Joining
   shows 'May 11' without the year" on the Payroll Info tab (which field/widget);
   and anything dangerous (fields required by a constraint, computed fields that feed
   stored totals, e.g. the "Contribution summary" on Insurance (BH)).
3. **Country of Work** — answer precisely, with file:line and live evidence: which
   field stores it (on the employee? contract? derived from company / pay scheme /
   work address?), how the People list's "Country of Work" filter computes its
   counts (rize shows Vietnam 70, Indonesia 126, India 29, Singapore 2, Not recorded
   2 — reproduce those counts read-only and say what the 2 "Not recorded" lack), how
   it gets filled from an Excel pay-data file / Updates sheet / employee import
   (which column heading maps to it, in which mapping on rize), and whether anything
   else on the form already uses it to show or hide sections.
Final message under 200 words, plain simple English, screen words only: how many
boxes in each verdict, the handful the owner should know are still in use, where
Country of Work is kept and how Excel fills it, and where the two files are.
