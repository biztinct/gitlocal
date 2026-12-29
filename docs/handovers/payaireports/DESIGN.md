# PAYAI REPORTS — design (step 1)

Owner goal (29 Dec 2026): PayAI makes professional reports inside Payobook. A person asks in the
PayAI chat; a live report page opens beside the chat; the same report downloads as PDF, Excel,
Word and slides. Premium charts, a pivot table, a one-page summary. Every figure can be traced.
**The AI never types a number.** No Zoho, no outside chat app. Route: Fable (orchestrator) + Codex
workers. Read `FACTS.md` in this folder before any brief.

## 1. Two modules, one contract

```
biz_report_kit      self-contained "document workshop". Knows NOTHING about payroll, HR or PayAI.
                    In: one REPORT DOCUMENT (JSON, section 2).  Out: HTML, PDF, XLSX, DOCX, PPTX.
                    Depends only on `base` and `web`. Must be liftable into another product as is.

pb_payai_reports    the payroll side. Measures catalogue, the planner (question -> plan), the
                    figure engine (plan -> figures, under the asker's access), the wording step
                    (AI writes text with figure tokens only), the live report page in the PayAI
                    chat, the question log. Depends on pb_payroll_ai_insights, pb_payai_actions,
                    biz_report_kit.
```

The only thing that crosses the line is the report document. The kit never queries a business
model, never calls an AI provider, never reads `env.user`'s groups to decide content.

## 2. The report document (the contract; version 1)

A plain JSON object. Everything a renderer needs is inside it; nothing is looked up at render time.

```jsonc
{
  "version": 1,
  "meta": {
    "title": "Payroll cost by department",
    "subtitle": "January to March 2026",
    "kind": "report",                    // report | one_page | deck
    "lang": "en_US",
    "generated_at": "2026-12-29T08:30:00Z",
    "generated_for": "Display name",      // shown in the footer
    "as_at": "Figures as at 29 Dec 2026, 7:30 pm",
    "confidentiality": "Confidential"     // footer label, may be ""
  },
  "brand": {                              // filled by the caller; the kit has neutral defaults
    "name": "Company name",
    "logo_png_b64": "",                   // optional
    "primary": "#4f46e5", "accent": "#0ea5e9",
    "palette": ["#4f46e5", "#0ea5e9", "#22c55e", "#f59e0b", "#ef4444", "#8b5cf6", "#14b8a6", "#64748b"],
    "font": "Inter"
  },
  "figures": {                            // EVERY number that may appear anywhere lives here
    "f_total": {"value": 1234567.0, "format": "money", "currency": "VND", "decimals": 0,
                "label": "Total payroll cost", "source": {"measure": "payroll_cost", "filters": {}, "rows": 412}},
    "f_change": {"value": 0.182, "format": "percent", "decimals": 1, "label": "Change on last quarter"}
  },
  "datasets": {                           // tables of figures; cells are numbers or strings
    "d_dept": {
      "columns": [{"key": "dept", "label": "Department", "type": "text"},
                  {"key": "cost", "label": "Cost", "type": "money", "currency": "VND", "decimals": 0},
                  {"key": "heads", "label": "People", "type": "integer"}],
      "rows": [["Sales", 512000000, 41], ["Operations", 388000000, 65]],
      "totals": {"cost": "sum", "heads": "sum"},      // how the total row is made (sum|avg|none)
      "source": {"measure": "payroll_cost", "group_by": ["department"], "filters": {}}
    }
  },
  "blocks": [
    {"type": "heading", "level": 1, "text": "Payroll cost by department"},
    {"type": "kpis", "items": [{"figure": "f_total"}, {"figure": "f_change", "tone": "up_bad"}]},
    {"type": "text", "role": "finding",               // finding | body | note | commentary
     "text": "Sales carries the largest share at {{fig:f_share_sales}} of {{fig:f_total}}."},
    {"type": "chart", "chart": "bar",                 // section 3
     "title": "Sales is the largest cost", "dataset": "d_dept",
     "x": "dept", "series": [{"key": "cost", "label": "Cost"}], "options": {"sort": "desc", "top": 10}},
    {"type": "table", "dataset": "d_dept", "title": "Detail", "options": {"total_row": true, "zebra": true}},
    {"type": "pivot", "dataset": "d_long", "rows": ["dept"], "cols": ["month"], "value": "cost", "agg": "sum",
     "options": {"row_totals": true, "col_totals": true}},
    {"type": "page_break"},
    {"type": "notes", "items": ["Cost means gross pay plus employer contributions."]}
  ]
}
```

Rules of the contract:

1. **Numbers live only in `figures` and `datasets`.** A `text` block refers to a figure with
   `{{fig:<id>}}`. A renderer formats the figure itself (thousands separators, currency, percent,
   language). Text outside tokens must contain **no digit characters** except inside a small
   allow-list of non-figure shapes that the caller passes in `meta.allowed_literals` (for example the
   period label "Q1 2026"). `biz.report.kit.validate()` enforces this and refuses the document
   otherwise. This is the "AI never types a number" rule, enforced where no caller can skip it.
2. Every `dataset`, `figure`, `x`, `series.key`, `rows`, `cols`, `value` reference must resolve;
   unknown block types, chart kinds and formats are refused, never skipped silently.
3. A chart title should state the finding; `text` blocks with role `commentary` are rendered with a
   "Commentary" label so wording written by an AI is told apart from figures.
4. Limits (refuse above): 60 blocks, 40 datasets, 5,000 rows per dataset, 200 columns after a pivot,
   1 MB logo. The live server is small (2 CPUs, 3 GB).
5. The document is the same for every output. A renderer may drop what it cannot show (PPTX turns a
   long table into several slides; one_page keeps the first 4 KPIs, 2 charts, 3 findings) but never
   changes a number.

## 3. Charts — one engine, the same picture everywhere

`biz_report_kit/charts/` is a pure-Python SVG chart drawer (no matplotlib, no JS). Input: a chart
block + its dataset + brand. Output: an SVG string with `data-fig` / `data-row` / `data-col`
attributes on every mark, so the live page can add hover cards and "show me what is behind this"
without a second chart engine.

Kinds for step 1: `bar`, `bar_h`, `bar_stacked`, `bar_grouped`, `line`, `area`, `combo` (bars + line,
second axis), `pie`, `donut`, `waterfall`, `heatmap`, `scatter`, `sparkline` (inside KPI cards),
`bullet` (value against target), `trend_band` (line with a shaded forecast band).

Look: brand palette, one colour per series (per bar for single-series bar/pie), 4.5:1 text contrast,
value labels where there are 12 marks or fewer, nice-number axis ticks, thousands abbreviated
(1.2M, 340K) on axes only — never in tables or KPI cards. Follow `FACTS.md` "Chart look".

Where each output gets its chart:

| Output | Chart |
|---|---|
| Live page (HTML) | the SVG inline |
| PDF | the SVG inside the QWeb page -> wkhtmltopdf |
| Word | the SVG -> PNG at 2x through `wkhtmltoimage` (present on the server), inserted as a picture |
| Slides | a NATIVE PowerPoint chart (python-pptx) for the kinds it has; picture fallback for waterfall, heatmap, bullet, trend_band |
| Excel | a NATIVE Excel chart (xlsxwriter) bound to the cells; picture fallback for the same four |

## 4. Renderers (`biz.report.kit`, AbstractModel, all take the validated document)

- `render_html(doc)` -> `{html, css}` for the live page and the PDF body (one QWeb template set).
- `render_pdf(doc)` -> bytes. A4 portrait for `report`, A4 landscape for `one_page`; header with logo
  and title, footer with "as at", page x of y, confidentiality label.
- `render_xlsx(doc)` -> bytes (xlsxwriter). Sheet "Summary" (KPIs, findings, charts), one sheet per
  dataset as a real Excel Table (filter buttons, number formats), totals as live `=SUBTOTAL(109,…)`
  formulas, percentages and shares as formulas pointing at cells, never pasted values. Pivot blocks:
  a cross-table built with `=SUMIFS(…)` on the data Table, so it recalculates when the user edits or
  filters. (A true Excel PivotTable object cannot be written by xlsxwriter or openpyxl; do not
  attempt to hand-write pivot cache XML. Say so in the sheet's note: "Insert > PivotTable works on
  the Data table".) Sheet "About" with figure sources.
- `render_docx(doc)` -> bytes (python-docx): styled headings, KPI strip as a table, charts as
  pictures, tables with header shading, commentary label, footer.
- `render_pptx(doc)` -> bytes (python-pptx): 16:9; title slide; one message per slide (finding as the
  slide title, chart or table below); KPI slide; closing notes slide. Long tables split at 12 rows.
- `render(doc, fmt)` dispatches; `validate(doc)` is called by every renderer first.

python-docx and python-pptx are imported lazily; when missing, `render_docx/pptx` raise a UserError
in plain words ("Word files are not set up on this server yet.") and `formats_available()` leaves
them out, so the screens never offer a button that fails.

## 5. Background work

`biz.report.job` (owner = create_uid, own-records rule, company_id): state queued/running/done/failed,
`doc_json`, `fmt`, the result as an `ir.attachment` linked to the job (so only the owner reads it),
`step` + `progress` for "steps shown while working". Jobs run from a cron worker thread one at a
time (`_run_next`, `FOR UPDATE SKIP LOCKED`); HTML for the live page is rendered inline (fast);
PDF/XLSX/DOCX/PPTX always go through a job. Results older than 7 days are removed by a daily cron.

## 6. pb_payai_reports (payroll side) — outline, briefed in later phases

- **Measures catalogue** (`pb.payai.measure` records + Python providers): each measure declares its
  dimensions (department, company, country, job, pay scheme, month, employment type …), its
  format, the smallest group size it may be shown for, and a provider method that returns rows under
  the ASKER's access (reuse `payroll.data.query._reach`, FACTS F3). Today's 16 fixed topics become
  measures; nothing is free SQL.
- **Planner**: the AI turns the question (plus the current plan, for follow-ups) into a PLAN: measures,
  group-bys, filters, period, block layout, chart kinds. The plan is validated against the catalogue;
  an unknown measure or dimension is refused and the person is told what exists. No AI output is ever
  executed as code or SQL. A no-AI fallback covers the common shapes by rules.
- **Figure engine**: runs the plan, fills `figures` and `datasets`, computes shares, changes and
  totals in Python. **Orchestrator writes this and the access part himself.**
- **Wording**: the AI receives figure ids with labels and formatted values and returns text with
  `{{fig:id}}` tokens only; `validate()` refuses digits; one retry; then a rule-written sentence.
- **Live report page**: a panel beside the chat (OWL), showing `render_html`; follow-ups ("split by
  month", "make it a deck") edit the plan and re-render; "Download" menu creates jobs; click a mark or
  a number -> "What is behind this" (measure, filters, row count, and the rows if the person may see
  them); steps shown while working.
- **Question log** (`pb.payai.report.log`): who asked, the plan, companies covered, formats made.

## 7. Phases

| Phase | Content | Who |
|---|---|---|
| R1 | Kit core: contract validation, formatting, SVG charts (15 kinds), HTML + PDF, job queue, demo documents, tests | Codex gpt-6.3-astra high |
| R2 | Kit office files: XLSX, DOCX, PPTX renderers + tests (starts when R1's validator and chart API exist) | Codex gpt-6.2-sol medium (XLSX formulas: astra high) |
| R3 | Measures catalogue + figure engine + access | Orchestrator (access, engine) + Codex astra high (measure providers) |
| R4 | Planner, wording, number check, follow-up edits, log | Orchestrator |
| R5 | Live report page in the PayAI chat, steps, drill-down, downloads | Codex astra high |
| R6 | Lessons, Vietnamese/Indonesian, Chrome walk, server clone, release (ask the owner) | Orchestrator + Sonnet walker + Opus checkers |

Checks after every phase: an Opus 5.5 high checker (new agent) reads the diff against the brief and
runs the numbered checks; the orchestrator reruns the main tests.
