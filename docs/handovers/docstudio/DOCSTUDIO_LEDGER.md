# DOCSTUDIO — ledger, rules and cross-stream contracts (started 2026-11-22)

"Report and document studio": customers design their own reports, letters, contracts, PDFs
and Excel layouts without us. Source = owner's ticked lines on the Workday gap study
(900, 881, 961, 830, 204 without e-signature, 920). Owner approved the phased model
(Fable designs, Opus builds AND tests/self-reviews; Fable does not bulk-review code).

## Read first (every builder)

1. This file.
2. `/Users/adity/Documents/GitHub/gitlocal/docs/handovers/wdgap/WDGAP_WAVE_RULES.md` —
   ALL 14 binding rules apply unchanged, with these substitutions:
   - branch `docstudio-<phase>` cut from `origin/19.1` (`git fetch origin 19.1` first; the
     main checkout is 9 commits behind — do not branch from local HEAD);
   - local test database prefix `docstudio_<phase>_`;
   - report `docs/handovers/docstudio/DOCSTUDIO_<PHASE>_REPORT.md`, committed on your branch;
   - rule 2's "never edit `pb_lifecycle/`" stays: extend it by `_inherit` / view inheritance
     from your own module. The reason changed (other assistants ship that folder daily), the
     rule did not.
3. Conventions, gotcha rows and the LOCAL RUN RECIPE (how to start a local server, make a test
   database, run suites, walk screens in Chrome MCP): `git show HEAD:docs/handovers/wdgap/WDGAP_LEDGER.md`
   (the working copy of that file is truncated — read the HEAD version) and
   `docs/handovers/formstudio/FORMSTUDIO_LEDGER.md`.
4. Your FACTS file(s) named in your handover: verified plumbing with path:line. Do not
   re-derive; re-locate by name if a line moved.
5. Your handover.

These docs live in the MAIN checkout and are NOT in git. Read them from the absolute path
`/Users/adity/Documents/GitHub/gitlocal/docs/handovers/docstudio/`.

## Standing rules restated (bind every phase)

- **White-label**: the word "Odoo" never appears in anything a user can see or receive
  (labels, help, errors, toasts, emails, PDFs, exported files, `.po` msgstr). Technical
  identifiers, comments and docs are untouched.
- **Design mandate (verbatim, binding): "extreme WOW, intuitive, out-of-this-world
  experience, best in class."** Each handover names its hero moment. Zero dead-ends (empty,
  loading, error, partial, huge states all designed; every failure names its reason and next
  step). Motion with purpose. Keyboard ergonomics. Lucide icons, no emoji, no gradients,
  locked indigo palette (`#5A4BB0`), quiet board (grey at zero). Measured against the best
  SaaS tool of that category. Your report scores itself against this.
- **Plain screen words**: words a payroll/HR person uses. Never model names, "template
  engine", "placeholder", "token", "spec", "dataset", "query". Use "field", "wording",
  "layout", "report", "row", "column".
- **Screen twin**: anything configurable is configurable on screen by the customer.
- **Lessons follow screens**: if you change an existing screen, check `pb_learn` anchors,
  lesson text and replicas and update them; say in the report if nothing was affected.
- **Translations**: `vi_VN.po` + `id_ID.po` (+ `.pot`) for every new string; PO parse gate.
- **Mail is off on purpose** on rize, sudima, p0clone: never raise because mail is off.
- **Tenants**: five live DBs (payobook, payobook_template, p0clone, rize, sudima). Never abm.
  New modules install silently: empty screens, no job that emails anyone, no demo data.
- Builders never deploy and never touch the live server. The orchestrator runs one
  merge-and-deploy agent per wave.
- Commit trailer: `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

## Phase map

| Phase | Lines | New module | Wave | Depends on |
|---|---|---|---|---|
| F — Document studio foundation: letter designer, "only when" paragraphs, live preview, language versions, page design, company/country variants | 830 | `pb_doc_studio` | 1 | — |
| R — Report builder: build your own report from any data | 900 | `pb_report_builder` | 1 | — |
| X — Fill my own Excel layout | 920 | `pb_excel_layout` | 1 | contract C1 only |
| A1 — Every document in the designer: offer letters, certificates, conduct, all callers honour language | 961 | extends `pb_doc_studio` | 2 | F |
| A2 — Employment contract templates per country, bilingual, print from the contract panel (NO e-signature) | 204 | `pb_doc_contracts` | 2 | F |
| B — Design the PDF of a report (page, letterhead, columns) | 881 | `pb_report_pdf` | 2 | F page design, R |

Out of scope (owner): 933 (charts board → Reports later), 414 (→ Performance later),
e-signature, 953.

## Cross-stream contracts (code to these; do not wait for the other builder)

**C1 — "a table of results" (R and X).** Any model that can hand a finished table to an
exporter implements, as the CALLING user (never sudo beyond what the source already does):

```python
def _pbxl_table(self):
    """self = one record. Returns
    {'title': str,
     'columns': [{'key': str, 'label': str, 'type': 'text'|'number'|'money'|'date'|'datetime'|'bool'}],
     'rows': [[value, ...], ...],        # python values: str | int | float | date | datetime | bool | None
     'truncated': bool, 'note': str}"""
```

R implements it on `pb.report.definition`. X implements it on `pb.explorer.view` (by
`_inherit` in `pb_excel_layout`, wrapping `pb.explorer._export_rows`). X's layout model stores
`source_model` + `source_id` and accepts ANY model that has `_pbxl_table`.

**C2 — the button (R and X).** X registers an OWL component in
`registry.category("pb_excel_layout")` under key `"button"`, props
`{sourceModel: String, sourceId: Number, disabledReason: {type: String, optional: true}}`.
R's toolbar renders `registry.category("pb_excel_layout").get("button", null)` when present
and renders nothing when absent. No hard module dependency either way.

**C3 — page design (F, used by B in wave 2).** F exposes on `pb.doc.studio` (AbstractModel):
`page_styles()` → list of the page settings a document can use, and a QWeb template
`pb_doc_studio.page_frame` (letterhead on/off, margins, font, base size, signatory block)
that takes `page` (dict), `company`, `body` (markup). B reuses both. F documents the exact
dict shape in its report.

## Gotcha rows (append as found: DS-n | what | fix)

- DS-1 | `pb.letter.template.body_html` is `translate=True, sanitize=True`: per-term
  translation makes a structurally different wording per language unsafe, and the sanitizer
  drops unknown attributes | language versions are separate records (phase F); markers are
  CSS classes or inert text, never `data-*` attributes.
- DS-2 | openpyxl silently drops charts and images when it loads and re-saves a workbook |
  phase X fills by editing the one sheet's XML inside the zip; every other part stays
  byte-identical.
- DS-3 | Access Studio raises `AccessError` on protected fields (e.g. `hr.contract.wage`)
  EVEN UNDER SUDO for anyone but uid 1 (`biz_access/models/studio_policy.py:256`) | never
  "sudo to be safe" for pay fields: read as the user, catch `AccessError`, explain.
- DS-4 | nothing opens `pb_lifecycle.action_letter_template` today, and several callers
  ignore a company's own template (FACTS letters, gotchas 1–3) | phase F gives templates a
  home and swaps in the company/country variant centrally at `pb.hr.letter` create.
- DS-W1A-1 | Mac disk ~1.1 GB free: a full worktree checkout fails ("No space left on device") | sparse worktree (`--no-checkout` + `sparse-checkout set --no-cone` modules + docs); test with an overlay addons folder placed first over a clean existing tree.
- DS-W1A-2 | An overlay folder breaks tests that read a SIBLING module's file via their own path (`pb_report_builder/tests/test_rb_followup.py` reads `../pb_insights_hub/...`) | put those siblings in the overlay too.
- DS-W1A-3 | Local template copies have `admin` archived; only the recovery login is an active administrator | throwaway password on it in the throwaway DB only.
- DS-W1A-4 | `-u pb_explorer` cascade leaves 6 tracking notes on rize technical records (3 jobs + 3 server actions renamed by the data file, brand rewrite names them back) | expect rize "messages +6", 0 elsewhere.
- DS-W1A-5 | Odoo 19 `res.users.group_ids` = direct groups only | visibility checks use `all_group_ids`.

## Wave 1a deploy (2026-11-22)
R + X merged into `19.1` (`eac0d01d6`, report `0e4a814b0`), LIVE x5 (07:45–07:52 UTC, 445 s down): pb_report_builder 19.0.1.0.0, pb_excel_layout 19.0.1.0.0 installed, pb_explorer 19.0.2.9.0. Report `DOCSTUDIO_W1A_DEPLOY_REPORT.md`; scripts `docs/handovers/docstudio/w1a/` (reuse for wave 1b).
- DS-W1B-1 | A count like `case when <column exists> then (select … pbds_page …)` still errors before the install (Postgres resolves every column first) | check the column in one query, read it in a second.
- DS-W1B-2 | With three builders on the Mac the seven letter suites ran far slower than the builder's 49 min (a pb_pay timing test failed at 6.7 s vs 2 s) | when the merged tree is byte-identical to the builder's tested tip, go-live may run beside the regression run; say so in the report; treat "is fast" tests under load as noise.
- DS-W1B-3 | Chrome MCP will not save screenshots/snapshots to files outside its workspace roots | take them inline.

## Wave 1b deploy (2026-11-22)
F merged into `19.1` (merge `cf1ef0950`, scripts `f545a32bc`), LIVE x5 (12:00:49–12:03:38 UTC, 169 s down): pb_doc_studio 19.0.1.1.0 installed; letter wording checksums, letters, vault documents, mail queue identical before/after x5; payobook.com walk as the QA login clean, nothing saved. Seven-suite regression run stopped part-way (usage limit). Report `DOCSTUDIO_W1B_DEPLOY_REPORT.md`; scripts `docs/handovers/docstudio/w1b/`.

## Wave 1b deploy (2026-11-22)
F merged into `19.1` (`cf1ef0950`, scripts `f545a32bc`, report `e2e7f080e`), LIVE x5 (12:00–12:03 UTC, 169 s down): pb_doc_studio 19.0.1.1.0 installed. Letter wording checksums, letters, vault documents, mail queue identical before/after x5. Report `DOCSTUDIO_W1B_DEPLOY_REPORT.md`.
- DS-W2-1 | Evidence folders on the server are `750 odoo`: a wait loop with a plain `test -f` as the login user never sees the file | `sudo test -f` in every wait loop.
- DS-W2-2 | One idle signed-in tab polls the approvals inbox every minute; the 15-minute quiet check counts it, so an open tab blocks every try | correct by the rule; the tries loop waits (wave 2 waited 50 min on sudima).
- DS-W2-3 | "Clean" (web font) studio PDFs have no text layer (words drawn as shapes): text checks find nothing, files are ~40x larger | check words on a "Classic serif" print or by drawing the page; say which font.
- DS-W2-4 | On payobook.com no PDF carries the company header/footer (letters since at least 5 Oct, wave 2 contract/report PDFs too): report PDFs have no page numbers / "Printed on" though the preview shows them | check a PDF from the live site, not only the preview; cause open.

## Wave 2 deploy (2026-11-24)
A1 + A2 + B merged into `19.1` (merges `b7905a4d7`, `c99ec5737`, `7bf7f106c`; scripts `705cd8046`), LIVE x5 (02:40–02:48 UTC, 470 s down, after 5 tries refused for signed-in activity on sudima): pb_doc_studio_hiring 19.0.1.1.0, pb_doc_studio_me, pb_doc_contracts, pb_report_pdf, pb_report_pdf_send 19.0.1.0.0 installed; pb_report_builder 19.0.1.1.0, pb_explorer 19.0.2.10.0. Existing letter wordings, letters, vault documents, offers, certificates, mail queue identical x5; sample-wording note on screen (en + vi), never in the PDF. Findings: "Clean" PDFs have no text layer; no PDF on payobook.com prints the company letterhead/footer/page numbers (pre-existing). Report `DOCSTUDIO_W2_DEPLOY_REPORT.md`; scripts `docs/handovers/docstudio/w2/`.

## PDFFIX (2026-11-24/25) — engine proven, NOT switched
Patched-Qt wkhtmltopdf 0.12.6.1-3 (jammy .deb, sha256 4f723b26…ba15, no published checksum) proven side by side in server shells: letterhead, footer, page numbers ("Page x / N" + "Printed on" exactly once on all 154 pages of the long report) and real text in Clean/Friendly/Modern. Stopped before switching: rize standard payslip 1 → 2 pages (doubled logo) and themed payslip layout changes — payslip modules, outside the studio. Code on branch `docstudio-pdffix` (pb_doc_studio 19.0.1.2.0, pb_report_pdf 19.0.1.1.0: letterhead margins 52/52), not deployed. Report `DOCSTUDIO_PDFFIX_REPORT.md`; engine kept at `/odoo/backups/docstudio-pdffix-20261124T1020Z/engine/`; switch + rollback recipe in the report §7.
- DS-PF-1 | A server-shell PDF probe while the service is down/restarting makes unstyled PDFs silently (the engine fetches page styles from the running site); another deployer restarted mid-run | check site 200 + same service PID before and after each probe (`pdffix_side_by_side.sh` does).
- DS-PF-2 | The service PATH puts /usr/local/bin LAST and the upstream .deb `Conflicts: wkhtmltopdf` | switch with dpkg-divert of /usr/bin/wkhtmltopdf + symlink, not a .deb install.
- DS-PF-3 | With patched Qt the company header is top-anchored: header bottom ≈ margin_top − header_spacing + header height (~39 mm logo + 5-line address) | header_spacing must exceed the header height; 35 overlapped, 52 is the A4 standard.
- DS-PF-4 | The patched engine squashes the space just before bold/italic text in ~15% of cases in every font (worst Friendly/Modern, where the text layer loses it too); not cured by nbsp, hinting or text-rendering; `--disable-smart-shrinking` halves it | open item.
- DS-PF-5 | The patched engine's page layout lacks modern box layout: the themed payslip's logo/net-pay row reflow | payslip owners must check their layouts before the switch.
- DS-PF-6 | Copying a new version over a shell script that is RUNNING (scp writes the same file) makes bash read the rest from the old offset in the new text | never replace a running script; stop it first (go-live 08:07 stopped during its backups, nothing changed) or write to a new file name.
- DS-PF-7 | The engine without patched Qt ignores --dpi/--zoom; the patched one honours them and prints ~15% larger at dpi 90 | a report that must keep today's size sets `data_report_dpi` 100 (payslips, settlement).
- DS-PF-8 | Other deployers mark /tmp/payobook-studio-deploy.lock by writing their name into it, not with flock | check the file's content as well as flock.

## PDFFIX phase 2 — LIVE x5 (2026-11-25 08:53 UTC, 596 s down)
Patched-Qt engine in (dpkg-divert, Ubuntu package kept); om_hr_payroll 19.0.1.8.7, pb_hr_payroll_formula 19.0.1.171.0, pb_hr_payroll_vietnam 19.0.1.2.6 (payslips: plain page, tables not flex, dpi 100 = today's size), pb_hr_fullandfinal 19.0.1.4.2, pb_training 19.0.1.14.1 (52/52), pb_doc_studio 19.0.1.3.0 (letterhead room + pre-wrap space cure: 15 → 0 lost spaces on 112 letter PDFs), pb_report_pdf 19.0.1.1.0 (52/52). Commit 9b0e4dbea. One failed try at 08:13 (settings file unreadable, rolled back in 91 s). Report DOCSTUDIO_PDFFIX_REPORT.md §9–§14.

## PDFFIX-2 — LIVE x5 (2026-11-25 11:21 UTC, 135 s down)
pb_doc_studio 19.0.1.4.0 (last clause + signatory in one unbreakable box), pb_doc_contracts 19.0.1.1.0 (contract pages at dpi 100). Generic contract back to 1 page; bilingual contracts keep 2 pages with signatures never alone; no letter changed page count (size not pinned for letters). Commit 7fbe248ca. Report §PDFFIX-2.
- DS-PF-9 | A signatory block or signature table can land alone on a new page | keep the last clause with it in one `page-break-inside: avoid` box (doc_common.pdf_split); works on the patched engine's WebKit.

## Close-out deploy (L + Z) — LIVE x5 (2026-11-26 02:53 UTC, 488 s down) — walk PAUSED
L (six lessons) + Z (offer pay words vi/id, three broken analytics PDFs off the Print menu, offer names + contract preview follow the language) merged into `19.1` (`d8876ea1e`, `fc2c1153a`, pushed `06defa5ae`); 12 modules upgraded x5, 0 ERROR; letters/offers/documents/mail identical; real PDFs prove Z1/Z4. Browser walk part-done (paused by coordinator); CLOSEOUT not yet written. Report `DOCSTUDIO_CLOSE_DEPLOY_REPORT.md`; scripts `docs/handovers/docstudio/cd/`.
- DS-CD-1 | savepoint rollback in a shell probe leaves stale ORM cache | flush before, invalidate(flush=False) after.
- DS-CD-2 | Vietnamese PDF text may not match a plain substring | compare NFC, spaces removed.
- DS-CD-3 | `res.company.country_id` not stored | use `company_id.partner_id.country_id`.
- DS-CD-4 | Chrome MCP network-response file with a relative path lands in the main checkout root | move it out at once.
- 2026-11-26 resume: owed checks done — lessons vi 40/40 + console clean on every studio screen; HR-officer browser check NOT possible (Access role grant needs owner approval; requests withdrawn, DEMO login archived; server check passes); view-only contract reader cannot exist today (guard proven, owner decision); phone: PDF designer header cramped. DEPARTMENT CLOSED: `DOCSTUDIO_CLOSEOUT.md`.
- DS-CD-5 | Access-screen role grants may need owner approval | withdraw test requests, archive the login, check server-side.
- DS-CD-6 | contract panel "may file" = document create, which every internal login has (self-upload) | a real view-only reader needs a different check.
