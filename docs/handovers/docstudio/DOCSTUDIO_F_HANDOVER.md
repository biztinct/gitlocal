# DOCSTUDIO phase F — Document studio foundation (study line 830)

You are implementer AND tester/self-reviewer of this phase. Read `DOCSTUDIO_LEDGER.md` first
(rules, contracts), then `DOCSTUDIO_LETTERS_FACTS.md` (verified plumbing — do not re-derive).
Branch `docstudio-f` from `origin/19.1`. New module: **`pb_doc_studio`**. You do not deploy.

## 1. Scope

Give HR one place to design the wording and look of every letter Payobook makes from the
letter engine (`pb.letter.template` / `pb.hr.letter`), with:

- **F1 Home.** A "Documents" card in Settings (registry `SETTINGS_CATEGORIES`,
  `pb_settings/static/src/js/settings_hub.js:266` shows the shape; clone how
  `pb_form_studio` adds "Form builder") and a ⌘K row. Opens client action
  `pb_doc_studio` (xmlid `pb_doc_studio.action_pb_doc_studio`). Gallery of documents grouped
  by kind (Joining, Trial period, Contract, Pay, Job changes, Leaving, Certificates, Other),
  each card: name, which companies/countries it is for, languages it has, last changed by,
  "Built-in wording" or "Your wording" pill. Actions: Open, Make a copy for…, Switch off,
  Put back the built-in wording, New document.
- **F2 Designer.** Three panes. Left: fields (searchable, grouped: Employee, Job, Contract,
  Company, Dates, This document, Your own fields) — click or drag inserts a field chip.
  Centre: an A4 page that looks like the printed page (letterhead, margins, signatory) with
  an editable body: bold/italic/underline, headings, lists, alignment, tables, image, undo/
  redo. Right: tabs "Preview" and "Page".
  Clone the Payslip Studio rich editor as the pattern
  (`pb_formula_studio/static/src/js/formula_studio.js:5577-6190`, chips :5666-5692, template
  `studio.xml:2453-2553`): hand-built `contenteditable`, non-editable chip spans, tokens
  stored as inert text so the sanitizer stays on. Build it as a STANDALONE reusable OWL
  component in `pb_doc_studio` (`DocEditor`) — do not import from or edit `pb_formula_studio`.
- **F3 "Show only when…" paragraphs.** Select one or more blocks → "Show only when…" → a
  small rule builder (field, is / is not / is one of / is empty / is filled; for numbers and
  dates also more than / less than; all-of or any-of). The block gets a quiet indigo bracket
  and a pill reading the rule in a plain sentence ("Only when Country of work is
  Indonesia"). Click the pill to edit or remove.
- **F4 Live preview with a real person (HERO MOMENT).** Preview tab: pick any employee the
  user may see (search), pick the language, and the finished page redraws as you type
  (debounce ~400 ms), with real values. A line says "2 paragraphs hidden for this person"
  with a toggle that ghosts them in. "Download a sample PDF" produces the true PDF. Empty
  values show as an amber chip in preview ("No job title on this person") — never a blank.
- **F5 Language versions.** Each document has one wording per language (the DB's active
  languages). Tabs across the top of the page; "Copy from English" to start a version.
  A letter is produced in the EMPLOYEE's language when a version exists, else the default.
- **F6 Page design.** Page tab: letterhead on/off (company header/footer), margins (Normal,
  Narrow, Wide), font (3–4 that exist on the server with Vietnamese glyphs — see
  `payslip_document.py:197 register_fonts`), text size, signatory block (off / name + title
  / with signature image). Saved per document.
- **F7 Company and country variants.** "Make a copy for…" → choose company and/or countries
  of work. From then on letters for matching employees use the copy — for EVERY caller,
  including the ones that pick by fixed xmlid or by type only (FACTS gotchas 2–3).
- **F8 Own fields.** Form builder fields on the employee (and contract) appear under "Your
  own fields" and print in letters.

## 2. Binding non-goals

- Offer letters (`pb.hiring.offer`), certificates (`pb_me_letters`), conduct letters, review
  forms, payslips: wave 2 (A1). Do not touch those modules. Certificates use
  `pb.letter.template` records, so they will appear in your gallery and be editable — fine —
  but do not change how `pb_me_letters` picks template or language.
- Employment contracts and the contract panel button: wave 2 (A2).
- No e-signature. No approval changes (sending still goes through `letters` approval as today).
- No change to what any existing letter prints UNLESS a customer has edited it in the studio
  (rail R1).
- Do not edit `pb_lifecycle/`, `pb_formula_studio/`, `pb_settings/` Python, `pb_form_studio*`.
  Extend by `_inherit`, view inheritance and registries.

## 3. Architecture — exact seams

**Storage (all in `pb_doc_studio`):**

- `_inherit = 'pb.letter.template'` adds:
  - `pbds_rules` Json: `{"r1": {"match": "all"|"any", "lines": [{"field": key, "op": op, "value": v}]}, …}`
  - `pbds_page` Json: `{"letterhead": bool, "margins": "normal"|"narrow"|"wide", "font": key, "size": int, "sign": "off"|"text"|"image", "sign_name": str, "sign_title": str}`;
    `pbds_sign_image` Binary (attachment=True)
  - `pbds_version_ids` o2m → `pb.doc.version`
  - `pbds_replaces_id` m2o → `pb.letter.template` (the document this is a variant of),
    `pbds_country_ids` m2m `res.country`
  - `pbds_edited` Bool (set on first studio save), `pbds_original_html` Html
    (`sanitize=False`, written ONCE with the pre-edit body so "Put back the built-in
    wording" works), `pbds_changed_by` / `pbds_changed_on`
- `pb.doc.version`: `template_id` (cascade), `lang` (Char, unique per template), `subject`
  Char, `body_html` Html (`translate=False`, `sanitize=True`). The default wording stays in
  the template's own `body_html` (written in the DB's default language context); versions
  are for the OTHER languages (ledger DS-1).
- Markers in the stored body (sanitizer-proof):
  - field = inert text `${name}` exactly as today (`string.Template.safe_substitute`,
    `letter.py:178`) — names must be identifiers;
  - conditional block = `<div class="pbds-when pbds-r-r1">…</div>` (classes survive
    sanitize; rule id in the class).

**Render pipeline** — `_inherit = 'pb.hr.letter'`, override `action_generate` path:

1. `lang` field on `pb.hr.letter` (Char, default at create = employee's language if that
   language is active (find the employee language field on this build — `hr.employee.lang`
   or the work contact's `lang`; verify), else company partner lang, else user lang).
2. Source body = `pb.doc.version` for `lang` if one exists, else `template.body_html` read
   with `with_context(lang=…default…)`.
3. Conditional pass (lxml): for every `.pbds-when` element evaluate its rule against the
   letter (employee + context values); remove the element when false, unwrap when true.
   Unknown rule id or unreadable field = KEEP the paragraph and log (never drop wording by
   accident). No `eval`/`safe_eval` anywhere: compare typed values with a fixed operator table.
4. `safe_substitute` with `_placeholder_values()` (super + the new fields below), computed
   under `with_context(lang=letter.lang)`.
5. `_make_pdf` override: if `template.pbds_page` is set, render with your report
   (`pb_doc_studio.action_report_doc_*` + template `pb_doc_studio.page_frame`, contract C3);
   else call super (legacy `pb_lifecycle.report_hr_letter_document`) unchanged.
   Margins = three `report.paperformat` records → three `ir.actions.report` records sharing
   one QWeb template (Odoo 19 needs explicit `ir.actions.report` records, FACTS gotcha 12).

**Variant swap (F7)** — in `pb.hr.letter.create` (your `_inherit`): for each vals, given
template T and employee E, pick the most specific ACTIVE template V with
`pbds_replaces_id = T` (or T's own `pbds_replaces_id` root) where
(V.company_id == E.company_id or not V.company_id) and (not V.pbds_country_ids or E's
country of work in it): company+country > company > country > T. Country of work: find the
field Form Studio uses for "Country of work" on `hr.employee` (grep `country_of_work` /
`std_country_ids` users in `pb_form_studio/models/form_standard.py`); fall back to
`company_id.country_id`. Deterministic tie-break: lowest `sequence`, then id. One search
per create batch, not per row.

**Field catalogue** — `pb.doc.studio` AbstractModel (the RPC facade; `_require()` = write
access on `pb.letter.template`, checked server-side on every method):

- `catalogue(template_id)` → groups of `{key, label, group, sample, pay: bool}`.
  - Base: the 7 existing `PLACEHOLDERS` (`letter.py:37-45`) keep working forever.
  - New generic keys resolved in your `_placeholder_values` override: `employee_code`,
    `legal_name`, `work_email`, `manager_name`, `work_location`, `country_of_work`,
    `contract_start`, `contract_end`, `contract_type`, `monthly_pay` (pay=True),
    `company_address`, `today_long`, `joining_date_long` (dates formatted with
    `format_date` in the letter's language; the old ISO `date`/`joining_date` stay as they
    are and are labelled "(2026-11-22 style)").
  - "This document" keys per letter type: ship a table in `pb_doc_studio` built from the
    "Extra keys" column of the callers table in FACTS §1 (probation, contract extension,
    job change, pay review/change, pay scale rise, award, PIP, offboarding), offered only
    when that type exists in the selection. Hook `_pbds_type_fields(letter_type)` so other
    modules can add theirs.
  - Own fields: probe `'pb.form.studio' in self.env` → `fields_for('hr.employee','all')` /
    `fields_for('hr.contract','all')` (`pb_form_studio/models/form_studio.py:1756`) as the
    real user; values via `values_for` (:2012). Key = the field's technical name (already
    an identifier, `x_…`). No hard dependency on `pb_form_studio`.
- `condition_fields()` → fields usable in rules: country of work, company, department, job,
  contract type, employment type, work location, gender, grade/band if present, plus own
  fields of types selection/boolean/char/date/many2one/number. Each with `type` and, for
  choices, `options`.
- `board()`, `open(template_id)`, `save(template_id, payload)`, `copy_for(template_id,
  company_id, country_ids)`, `reset(template_id)`, `set_active`, `create_blank(kind)`,
  `preview(template_id, draft, employee_id, lang)` → `{html, hidden: n, missing: [...]}`
  (server renders steps 2–4 on the UNSAVED draft, sanitizes, returns markup for a sandboxed
  iframe — clone the Workflow composer preview, `pb_lifecycle/models/workflow_configuration.py:122-145`,
  `static/workflow/templates.js:31,51`), `sample_pdf(template_id, draft, employee_id, lang)`
  → base64 PDF built WITHOUT creating a `pb.hr.letter` or filing anything in the vault,
  `people(term)` → employees the user may read (no sudo).

**Rails inside the facade:** pay fields — reading `monthly_pay` goes through the ORM as the
user; on `AccessError` (ledger DS-3) preview shows the chip "You may not see pay" and real
generation by a user who may not see pay raises a plain `UserError` ("This letter shows
pay. Ask someone who may see pay to prepare it."). Never sudo around it.

## 4. Safety rails

- R1 **Untouched letters are byte-stable**: a template with `pbds_edited = False`, no
  versions, no `pbds_page` and no variants must produce the same `rendered_html` as before
  your module (golden test on the three `pb_lifecycle` shipped templates + one probation
  template). The only allowed difference is none.
- R2 No `eval`. Rules compare typed values. Body stays `sanitize=True`. Preview HTML is
  sanitized server-side and shown in a sandboxed iframe (no scripts).
- R3 A removed or renamed field never breaks a letter: `safe_substitute` leaves `${x}` —
  catch that case and show the field as an amber "missing field" chip in the designer and
  in the gallery ("1 field no longer exists"), and print an empty string in the real PDF
  rather than `${x}`.
- R4 Multi-company: a company's copy is only used for that company's employees; record
  rules on `pb.letter.template` still apply; `pb.doc.version` gets matching rules.
- R5 Silent install: no data changes to existing templates at install (no backfill of
  `pbds_page`), no cron, no mail.
- R6 "Put back the built-in wording" restores `pbds_original_html`, removes versions,
  rules and page design after an in-screen confirmation that names what will be lost; one
  step of undo ("Undo" toast, 10 s).
- R7 Large documents: body up to ~200 KB saves in < 1 s; images are stored as attachments
  (clone `upload_payslip_content_image`, `pb_formula_studio.py:12895`), never inline base64.
- R8 White-label and plain words on every string; vi + id translations.

## 5. Design (binding)

"extreme WOW, intuitive, out-of-this-world experience, best in class." Benchmark: the best
document/contract designers (think Notion-quality editing, PandaDoc-quality field chips).
Hero = F4 live preview with a real person. The centre pane must look like paper on a desk
(true A4 ratio, soft shadow, letterhead visible). Chips: indigo-soft pill with the plain
label, never `${code}`. Empty gallery, first-run coach line ("Pick a letter to make it
yours"), unsaved-changes guard, autosave draft in `localStorage` (try/catch) with "Restore
your unsaved changes?", keyboard: ⌘B/I/U, ⌘Z/⇧⌘Z, `/` opens the field picker at the caret,
⌘S saves. Test the screen INSIDE Settings, at 1280 and 1440 wide, and in Vietnamese.

## 6. Numbered test cases (report each as pass/fail with evidence)

1. Install on a database with the live module set: no errors, no template changed
   (compare `body_html` checksums before/after).
2. R1 golden: four untouched templates render byte-identically before/after.
3. Edit wording, save, prepare a letter for a real employee: PDF shows the new wording.
4. Field chip → real value for each new generic key; missing value prints empty, preview
   shows amber chip.
5. Conditional paragraph "Country of work is Indonesia": shown for an Indonesian employee,
   absent for a Vietnamese one; rule with unknown id keeps the paragraph.
6. Every operator × field type in the rule table (table-driven unit test).
7. Language version: employee with Vietnamese → Vietnamese wording and Vietnamese long
   date; employee with a language that has no version → default wording.
8. Variant: copy for company B → letter for a company-B employee uses the copy when the
   CALLER passed the built-in template (simulate `pb_pay_apply._letter_template` and a
   fixed-xmlid caller); company-A employee still gets the built-in one. Country variant
   beats company-only variant.
9. Page design: narrow margins + no letterhead + signatory with image → PDF reflects all
   three (inspect PDF text/geometry, attach a screenshot).
10. Own field (create an `x_` field through Form Studio locally): appears, prints.
11. Pay rail: user without pay access previews → "You may not see pay" chip; generating
    raises the plain error; payroll manager sees the figure.
12. Reset: restores original wording; undo works.
13. Non-admin (no write access on templates): Settings card hidden AND every facade method
    refuses server-side.
14. XSS: paste `<script>` / `onerror=` into the body and into a field value → inert in
    preview and PDF.
15. Removed field: delete the `x_` field → gallery warning, PDF prints empty, no traceback.
16. Existing suites: `pb_lifecycle`, `pb_probation`, `pb_contract_lifecycle`, `pb_pay`,
    `pb_job_change`, `pb_me_letters`, `pb_hiring` — failure set equals baseline.
17. Browser walk (Chrome MCP, console clean): gallery → open → type → chip → rule →
    preview person switch → language tab → page tab → sample PDF → save → reopen.
18. PO parse gate for vi/id; static gates (no "Odoo" in user strings; act_window dicts
    carry `views`).

## 7. Report back — `DOCSTUDIO_F_REPORT.md`

Per item F1–F8: what was built. Test table. Rails R1–R8 evidence. Contract C3: the exact
`pbds_page` dict and `page_frame` template signature, and the facade method list A1/A2/B
will call. Files touched outside `pb_doc_studio` (should be none). Deploy notes (new module
install = risky tier; any paperformat/report records). Design self-score against §5.
Owner questions as plain real-world questions. Left for later. New gotchas → ledger rows.
Final message under 250 words.
