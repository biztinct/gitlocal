# R1 — `biz_report_kit` core: contract, charts, HTML and PDF, background jobs

You are a worker. Read, in this order, before writing anything:
1. `docs/handovers/payaireports/FACTS.md` (rules R1–R7 bind you; facts are verified — do not
   re-derive them),
2. `docs/handovers/payaireports/DESIGN.md` sections 1–5 (the contract in section 2 is fixed; if you
   believe it must change, STOP and say so in your report instead of changing it).

## Goal

Create the new, self-contained module `biz_report_kit` that turns one REPORT DOCUMENT (DESIGN §2)
into a premium HTML page and a PDF, draws all charts as SVG in pure Python, and runs slow file
building in a background queue. It must know nothing about payroll, HR or PayAI.

## Files in scope (create; nothing else may be edited)

```
biz_report_kit/
  __init__.py  __manifest__.py            depends: ['base', 'web']; version 19.0.1.0.0
  kit/__init__.py
  kit/contract.py      validate(doc, translate=None) -> normalised doc | raises ReportError(list of plain messages)
                       tokens(text) / digit rule / limits / reference checks (DESIGN §2 rules 1–4)
  kit/formats.py       format_value(value, spec, lang) per FACTS F8; short_number() for axes; figure_text(doc, id)
  kit/charts/__init__.py   draw(block, doc) -> svg string  (dispatch by block['chart'])
  kit/charts/base.py       scales, nice ticks, text measuring (a simple per-character width table), wrapping, palette, legend, empty state
  kit/charts/<kind>.py     bar (bar, bar_h, bar_stacked, bar_grouped), line (line, area, trend_band), combo, pie (pie, donut),
                           waterfall, heatmap, scatter, small (sparkline, bullet)
  kit/pivot.py         pivot(dataset, rows, cols, value, agg, options) -> {columns, rows, totals}  (pure Python; sum|avg|count|min|max)
  kit/html.py          to_html(doc, translate=None, target='screen'|'pdf') -> {'html': str, 'css': str}
  kit/demo.py          three made-up documents: demo_report(), demo_one_page(), demo_deck()  (every block type, every chart kind)
  models/__init__.py
  models/report_kit.py   AbstractModel `biz.report.kit`: validate, render_html, render_pdf, render(doc, fmt), formats_available()
  models/report_job.py   Model `biz.report.job` + crons (DESIGN §5)
  report/report_kit_templates.xml   QWeb frame for the PDF (header, footer, page x of y) + ir.actions.report + paper formats (A4 portrait, A4 landscape)
  security/ir.model.access.csv      biz.report.job: base.group_user 1,0,0,0 (rows are created by the server under sudo for the asker)
  security/report_kit_security.xml  own-records rule on biz.report.job (create_uid = user) for base.group_user; company rule
  data/report_kit_cron.xml          run-next cron (every minute, numbercall -1) and daily clean-up of results older than 7 days
  static/fonts/InterVariable.woff2  copy of pb_import_kit/static/fonts/InterVariable.woff2
  static/src/scss/report_kit.scss   screen stylesheet for the HTML (class prefix `brk-` on every class)
  tests/__init__.py
  tests/offline/__init__.py  tests/offline/test_contract.py  test_formats.py  test_charts.py  test_pivot.py  test_html.py   (plain unittest, no database)
  tests/test_report_kit.py   tagged Odoo tests ('post_install', '-at_install', 'report_kit'): render_pdf returns %PDF bytes for the three demos; job life cycle; own-records rule; formats_available
```

`kit/` modules must import without `odoo` (FACTS F6). `models/` wraps them and passes `self.env._`
as `translate`.

## Design points you must follow

1. **Validation first.** Every public entry (`render_*`, `draw`, `to_html`) validates. Digit rule:
   after removing `{{fig:…}}` tokens and the strings in `meta.allowed_literals`, a text or title
   containing any Unicode digit is refused with: "This report has a number typed into its wording.
   Numbers must come from the figures." Unknown ids: "This report points to a figure that is not in
   it." (plain words, R2). `ReportError.messages` is a list; the model raises `UserError` with them.
2. **HTML** (`kit/html.py`): semantic, accessible (headings in order, tables with `<th scope>`,
   charts as inline `<svg role="img" aria-label="<title>">`). KPI cards (value, label, optional
   delta figure with tone up_good/up_bad/down_good/down_bad/neutral shown as ▲/▼ and colour, optional
   sparkline), finding callouts, commentary with a "Commentary" label, tables with right-aligned
   numbers and a total row, pivot tables with row/column totals, notes, "as at" line. Every rendered
   figure is wrapped `<span class="brk-fig" data-fig="<id>">…</span>`; chart marks carry `data-fig`
   or `data-ds`/`data-row`/`data-col` (the live page uses these later for "what is behind this").
   `target='pdf'` emits wkhtmltopdf-safe markup and CSS (FACTS F4); `target='screen'` may use
   flex/grid and CSS variables, responsive down to 360 px, no horizontal overflow.
   Escape all text (use `markupsafe.escape`); the document is untrusted input: no raw HTML passes
   through, logo only as a validated PNG/JPEG data URL, colours only `#rrggbb`.
3. **Charts** (`kit/charts`): 15 kinds listed in DESIGN §3, look per FACTS "Chart look". Pure string
   building, deterministic output (same input → same SVG, so tests can snapshot). `combo` has a
   second y-axis on the right. `waterfall`: first and last bars are totals, rises green, falls red,
   thin connector lines. `heatmap`: rows × cols with a single-hue scale and a value in each cell when
   it fits. `trend_band`: dataset columns `low`/`high` named in `options.band`. `kind='one_page'`
   lays out 4 KPIs, 2 charts side by side, 3 findings on one landscape page.
4. **PDF**: `render_pdf` puts `to_html(target='pdf')` into the QWeb frame and calls
   `_render_qweb_pdf` (FACTS F4). Header: logo left, title right; footer: "as at" left,
   confidentiality centre, "Page x of y" right. Charts never split across pages
   (`page-break-inside: avoid`); table headers repeat (`thead {display: table-header-group}`).
5. **Jobs** (DESIGN §5): `biz.report.job.enqueue(doc, fmt, name)` (callable by server code; it
   validates, stores the document, returns the job id — created with sudo, `create_uid` kept as the
   asker by creating with `with_user(asker).sudo()`), `rpc_status(job_id)` (public, own job only:
   `{state, step, progress, filename, download_url}`), `_run_next()` (cron; `FOR UPDATE SKIP
   LOCKED`, one job per call, commit per job, a failed job stores a plain message and never
   re-runs by itself), `_cron_clean()`. Download through the standard `/web/content/<attachment id>?download=true`
   on an attachment linked to the job (FACTS T3). File name: slug of the title + date + extension.
   Mark every method that must not be callable from the browser with `@api.private` or a leading
   underscore; only `rpc_status` is public.
6. `render(doc, fmt)` supports `html` and `pdf` now and raises the plain "not set up yet" UserError
   for `xlsx`, `docx`, `pptx` (R2 phase adds them through the same dispatcher — leave a clear
   registry dict `RENDERERS = {…}` for it). `formats_available()` returns what works.
7. File metadata (PDF title/author): title = document title, author = brand name. Never the word in
   rule R1.

## Out of scope

Excel/Word/slides renderers (phase R2). Anything in `pb_*` modules. Any screen that asks questions.
Any AI call. Any change to existing files.

## Numbered checks (run what your sandbox allows; report each as pass / fail / could not run)

1. `python3 -m unittest discover -s biz_report_kit/tests/offline -t .` passes; at least 60 tests,
   including: digit rule (typed number refused; token accepted; allowed literal accepted; Arabic-Indic
   and full-width digits refused), every unknown-reference case, limits, formatting table of FACTS F8
   for en/vi/id, nice ticks, each of the 15 chart kinds draws valid XML (`xml.etree` parses it) for
   normal / empty / single-point / negative / 200-category inputs, deterministic output, pivot maths
   (sum/avg/count, totals), HTML escaping of `<script>` in every text field, no `brk-`-less class.
2. `python3 -m py_compile` on every file; `kit/` imports with `python3 -c "import sys; sys.modules['odoo']=None; import biz_report_kit.kit.contract, biz_report_kit.kit.html, biz_report_kit.kit.charts"`
   run from the repo root (proves no hidden `odoo` import).
3. `grep -rni "odoo" biz_report_kit --include="*.xml" --include="*.scss" --include="*.py"` shows the
   word only in imports, XML tags/ids (`<odoo>`), comments and module metadata — never in a string a
   user can see.
4. Write the three demo documents' HTML (screen target) to `biz_report_kit/tests/offline/out/*.html`
   (git-ignored via a `.gitignore` in that folder) so the orchestrator can open them.
5. Manifest loads (`python3 -c "import ast;ast.literal_eval(open('biz_report_kit/__manifest__.py').read())"`),
   XML files are well formed (`python3 -c "import lxml.etree as e; …"`), CSV has the right header.

## Report back (300 words or fewer, to the report file)

What you built (file list with line counts), each numbered check with its result, anything you
could not run and why, every place you deviated from this brief and why, open questions.
Do not commit.
