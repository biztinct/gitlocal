# DOCSTUDIO wave 2 — phases A1, A2, B (three builders side by side)

You are implementer AND tester/self-reviewer of ONE phase below. Read first:
`DOCSTUDIO_LEDGER.md` (rules, contracts, gotcha rows incl. DS-W1A-1..5), then the reports of
the finished phases — they are the verified plumbing for what you build on, do not re-derive:

- `git show origin/docstudio-f:docs/handovers/docstudio/DOCSTUDIO_F_REPORT.md` (document
  designer `pb_doc_studio`: storage, render pipeline, facade methods, page design contract C3,
  F-b rulings)
- `docs/handovers/docstudio/DOCSTUDIO_R_REPORT.md` and `DOCSTUDIO_X_REPORT.md` on `origin/19.1`
  (report builder `pb_report_builder`, Excel layout `pb_excel_layout`, contracts C1/C2)
- `DOCSTUDIO_LETTERS_FACTS.md` / `DOCSTUDIO_REPORTS_FACTS.md` (main checkout, absolute path
  `/Users/adity/Documents/GitHub/gitlocal/docs/handovers/docstudio/`)

**Base:** `git fetch origin`; branch `docstudio-<phase>` from `origin/19.1`, then merge
`origin/docstudio-f` into it (phase F is finished but not yet merged to 19.1; R and X are
already in 19.1 and LIVE). **Disk is nearly full on this Mac (~2 GB): do NOT make a full
checkout.** Make a sparse worktree under `/Users/adity/Documents/GitHub/gitlocal-worktrees/`
exactly as ledger row DS-W1A-1 describes (only the modules you need + docs), test with the
overlay-addons method (DS-W1A-2), ONE local database `docstudio_<phase>_`, drop it and its
filestore when done. Delete nothing that is not provably yours.

All ledger rules bind: white-label (never "Odoo" in anything a user sees), design mandate
"extreme WOW, intuitive, out-of-this-world experience, best in class" (name and deliver the
hero moment; zero dead-ends; Lucide, no emoji, locked palette), plain screen words, vi + id
translations with PO gate, screen twin, silent install, stay in your lane, no deploy.
Owner rulings already made (do not re-ask): a company's/country's own copy always wins; a
person may always get their own pay on their own document, anyone else's pay stays protected;
no e-signature.

---

## Phase A1 — every other document in the designer (study line 961)

Branch `docstudio-a1`. New bridge modules only: **`pb_doc_studio_hiring`**
(`auto_install` on `pb_doc_studio` + `pb_hiring`) and **`pb_doc_studio_me`** (`auto_install`
on `pb_doc_studio` + `pb_me_letters`). Do not edit `pb_hiring`, `pb_me_letters`,
`pb_lifecycle`. Do not edit `pb_doc_studio` except through the extension points its report
lists; if one is missing, add the smallest hook, list the exact file:line edit, and keep
phase F's golden byte-stability test green.

1. **Offer letters.** Today Hiring renders offers itself on `pb.hiring.offer`
   (`pb_hiring/models/offer.py:430 action_prepare_letter`, own `_placeholder_values` :386,
   `${lines}` table :410, `_pick_template` :337, own report
   `pb_hiring/report/hiring_offer_report.xml:23`), so offers are missing from the Documents
   gallery. Make offer documents first-class in the designer:
   - listed under a "Hiring" group; fields = the offer's own keys (FACTS §1 callers table:
     candidate name, job title, department, company, location, start date, monthly total,
     yearly total, currency, manager, date, and the pay lines table as ONE block chip "Pay
     lines table");
   - preview with a REAL OFFER (pick an offer the user may read, instead of an employee);
   - an offer prepared in Hiring uses the designer's wording, language version (candidate's
     language where known, else company's), "show only when" rules (conditions on the offer:
     country, company, department, job, employment type), page design, and company/country
     copies — by `_inherit` on `pb.hiring.offer`, reusing `pb_doc_studio`'s pipeline
     functions, not a second copy of them;
   - untouched offer templates print byte-identically (golden test on the two shipped offer
     templates); Hiring's rule that the report is NOT rendered with sudo (`offer.py:465-479`)
     stays; the existing choice by cost profile (`offer_cost.py:28,55-67`) still works and
     the company/country copy rule applies on top of it.
2. **Certificates.** `pb_me_letters` (`certificate.py:214 _pb_template`, `:189 _pb_values`,
   `:239 _pb_issue`, languages :41) already uses `pb.letter.template`. Make sure a
   certificate issued from My Payobook honours everything set in the designer: wording per
   language (the language the employee picked), rules, page design, company/country copies,
   own fields, and own pay per the owner ruling. Its own keys (`certificate_no`, `purpose`,
   `salary`, formatted dates) appear under "This document". Golden: untouched certificates
   byte-identical in en/vi/id.
3. **Gallery polish for both:** card groups, counts, "what this prints for" line; the
   designer's preview person picker becomes "preview with: person / offer" by document kind.
4. Left out on purpose (say so in "Left for later"): conduct letters and review-form PDFs
   (they deliberately keep their own storage for privacy), payslips (own designer exists).

Tests (number them): install silent ×2 modules; golden offers; golden certificates ×3
languages; edited offer wording prints from Hiring; offer rule by country; offer language;
offer page design in the real PDF; offer copy for a company wins incl. when a cost profile
names the original; certificate language/rule/page/copy; own pay on own certificate prints,
colleague's refused; user without Hiring access cannot preview offers; portal employee
flow on `/my/certificates` end to end with a real portal user; suites of `pb_hiring`,
`pb_me_letters`, `pb_doc_studio` at baseline; browser walk (designer for an offer, prepare
in Hiring, certificate on My Payobook), console clean; PO + static gates.

---

## Phase A2 — employment contracts per country (study line 204, NO e-signature)

Branch `docstudio-a2`. New module **`pb_doc_contracts`** (depends `pb_doc_studio`,
`pb_contracts`, `pb_employee_vault`). Do not edit `pb_contracts`, `pb_doc_studio`,
`pb_pack_*`.

1. **Document kind "Employment contract"** (`selection_add` on
   `pb.letter.template.letter_type` ONLY — never on `pb.hr.letter.letter_type`, FACTS §1),
   own gallery group "Contracts", vault category = the labour-contract category of
   `pb_employee_vault`.
2. **Contract fields** in the designer ("This document"): contract reference, contract
   type, start date, end date ("no end date" wording when open-ended), trial period end,
   working schedule / weekly hours, job, department, work location, monthly pay and pay in
   words? — NO pay-in-words (out of scope); monthly pay + currency (pay field: pay rail +
   own-pay ruling), pay scheme name, manager, employer representative (signatory from page
   design), employee ID/passport numbers and address, plus the customer's own contract and
   employee fields. Start from the drawer's term list (`pb_contracts/models/pb_contract_360.py:82-114`
   `_TERMS`) for what exists. Conditions can use contract type, country of work, company,
   department, job, fixed-term vs open-ended.
3. **Starting wording shipped, bilingual, per country** (data, `noupdate`, company-less,
   as COPIES for a country of work on top of one generic original):
   Vietnam (Vietnamese | English), Indonesia (Indonesian | English), and a generic English
   original used for every other country. Bilingual = a two-column table, local language
   left, English right, clause by clause. Keep them short, neutral and structural (parties,
   position, term, trial period, working time, pay, leave, confidentiality, ending the
   contract, signatures) with fields and one or two "show only when" paragraphs (fixed-term
   vs open-ended; trial period only when a trial end date exists). Each shipped contract
   starts with a visible designer-only note (not printed): "Starting wording. Have it checked
   against your local labour law before use." Do NOT write statutory claims (notice periods,
   severance amounts, legal article numbers).
4. **Print from the contract panel (HERO MOMENT).** A "Contract document" button in the
   contract side panel's action area (`pb_contracts/static/src/xml/contract_360.xml:280-289`
   `div.pbc-acts`, component `Contract360Drawer` `contract_360.js:442`) added by OWL `patch`
   + template inheritance from your module. Pressing it slides open a preview of the
   finished contract for THIS contract (real values, the wording chosen by the copy rules,
   language picker), with "Download PDF", "Save to documents" and "Change the wording"
   (opens the designer on that document, only for people allowed). Missing values are
   listed above the preview as amber chips that jump to the field in the panel ("No trial
   end date").
5. **Saving** files the PDF in the employee's documents under the contract category with a
   running version ("Employment contract · v2 · 22 Nov 2026"); earlier versions are kept
   (do not rely on `_file_in_vault`'s early return — FACTS gotcha 6). A corrected contract
   printed again makes a new version.
6. Server: `_inherit` the `pb.contracts` facade with `contract_document(contract_id, lang)`
   (preview payload), `contract_document_pdf(...)`, `contract_document_save(...)`; access =
   whoever may open that contract in the panel; pay per the pay rail (a user who sees the
   panel's pay masked gets the plain refusal; the employee themself on a future
   self-service path gets their own).

Tests: install silent, no template of other modules changed; three shipped documents render
for a VN, an ID and a third-country contract with the right copy chosen; fixed-term vs
open-ended paragraph; trial paragraph; bilingual table survives the real PDF (attach
screenshots, check Vietnamese glyphs); every contract field has a value or an amber chip;
pay rail three users; save → vault version 1, print again → version 2, both kept; customer
edits the VN copy → next print uses it; customer copy for their company beats the shipped
country copy; panel button absent for users who cannot read the contract; `pb_contracts`
and `pb_doc_studio` suites at baseline; lessons check (`pb_learn` anchors/replicas of the
contract panel — update if the panel's action area is part of a lesson, else say so);
browser walk inside People › Contracts, console clean, 1280/1440, Vietnamese; PO + static.

---

## Phase B — design the PDF of a report (study line 881)

Branch `docstudio-b`. New module **`pb_report_pdf`** (depends `pb_doc_studio` for the page
frame C3; soft on `pb_report_builder`, `pb_explorer`, `pb_excel_layout`). Payslip layouts
already have their own designer (study line 700 "have") — out of scope; say so in the report.

1. **"PDF" on any report that can hand over a table** (contract C1 `_pbxl_table()`): built
   reports (`pb.report.definition`) and saved Explorer views (`pb.explorer.view` — its
   `_pbxl_table` lives in `pb_excel_layout`; probe for it, and when `pb_excel_layout` is
   absent implement the same wrapper yourself behind a `hasattr` check). Register a button
   component in a NEW registry `registry.category("pb_report_pdf")` key `"button"`, props
   `{sourceModel, sourceId, disabledReason?}` (same shape as C2). You MAY edit, minimally and
   listed in your report: `pb_report_builder`'s toolbar JS/XML and `pb_explorer`'s
   `explorer.js`/`explorer.xml` to render that registry button next to the Excel ones
   (nothing when absent) + their manifest versions. Never name a JS parameter `s` in
   `explorer.js`; `pb_explorer.py` must never write.
2. **The look (HERO MOMENT).** Pressing PDF opens a designer: left = options, right = the
   REAL first page, redrawn as options change (server-rendered HTML in a sandboxed frame,
   same technique as the document designer's preview; "Download PDF" gives the true file).
   Options: paper (A4 / A3; upright / sideways; "Fit" picks sideways automatically past N
   columns), letterhead on/off and font/text size (page frame C3 from `pb_doc_studio` — reuse,
   do not re-implement), title and a second line (defaults: report name; period + filters in
   plain words), header-row colour from the locked palette, striped rows, column widths
   (auto, with drag on the preview to resize; saved), which columns to print, group headings
   and subtotals as on screen, grand total row, "Printed on … by …" and "Page 1 of 3" footer,
   a closing note. Saved per report as its "PDF look" (model `pb.report.pdf.look`:
   `source_model`, `source_id`, `user_id`, `shared`, `look` Json; rules cloned from
   `pb.explorer.view`); a company default look ("Use this look for every new report",
   administrators only).
3. **Real PDF**: QWeb + wkhtmltopdf via explicit `ir.actions.report` records (FACTS gotcha
   12); table header repeats on every page; rows never split mid-row; long text wraps;
   numbers right-aligned in the reader's number format; dates in the reader's language;
   money per currency, never added across currencies. Cap 5,000 rows with a plain note in
   the footer and on screen when hit. Built as the READER (the table comes from
   `_pbxl_table()` as that user) — the PDF never shows more than the screen.
4. **Scheduled sends**: where the Explorer's "Send regularly" panel offers "Send as"
   (`pb_excel_layout` added the seam `scheduleExtraVals` and the hook `_pbx_attachment` —
   see the X report for exact names), add "PDF in my look" when both modules are present.
   A failure falls back to the standard Excel and is logged, never a failed send.

Tests: install silent; PDF of a built report equals the on-screen table (text extraction:
headers, first/last rows, totals); 3,000-row report: header repeats, page count sane, build
time reported; 6,000 rows → 5,000 + note; sideways auto-fit; letterhead on/off; column
resize saved and applied; hidden column absent; groups + subtotals + grand total; two
currencies not added; reader with less access gets fewer columns/rows in the SAME shared
look; Vietnamese glyphs and dates; hostile text (`<script>`, very long words) inert and
wrapped; Explorer saved view PDF; scheduled send with PDF look per recipient, mail off →
logged as today, broken look → standard file + log; registry button absent → nothing
rendered in both toolbars; suites `pb_report_builder`, `pb_explorer`, `pb_excel_layout`,
`pb_doc_studio`, hub suites at baseline; browser walk in the Insights hub (built report and
Explorer view), console clean, 1280/1440, Vietnamese; PO + static gates.

---

## Report back — `docs/handovers/docstudio/DOCSTUDIO_<PHASE>_REPORT.md` on your branch

Per item what was built; numbered test table with evidence; rails; every edit outside your
new modules (file:line); deploy notes; design self-score against the mandate; owner
questions as plain real-world questions; left for later; new gotcha rows. Push the branch.
Final message under 250 words: branch, last commit hash, tests by number, deviations,
out-of-lane edits, owner questions in plain words.
