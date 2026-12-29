# PAYAI REPORTS — facts, conventions and traps (every brief points here)

Verified by the orchestrator on 29 Dec 2026. **Do not work these out again.** Add a new trap here as
soon as it is found.

## Rules that bind every worker (copied from the owner's standing rules)

- R1 **Never write the word "Odoo"** (or its branding) in anything an end user can see: labels,
  buttons, tooltips, help, placeholders, empty states, errors, toasts, menu and action names, field
  `string=`/`help=`, selection labels, reports, exported files (PDF/Excel/Word/slides text and file
  properties such as author/creator/application), emails, translation `msgstr`. Use "Payobook" or a
  neutral word ("the system"). Technical identifiers stay as they are (`from odoo import …`, module
  and XML ids, code comments, logs).
- R2 **Very easy English** in every user-visible string. Short sentences. No technical words
  (no "JSON", "dataset", "render", "job", "queue", "validation"). Say what happened and what to do.
- R3 Shared screens work for every client: never a customer's name, never project notes in the UI.
- R4 UI follows the existing Payobook look: Inter font, existing colour tokens, calm, few words.
- R5 Workers do **not** commit, push, deploy, start other agents, touch any database that is not
  named in the brief, or edit files outside the brief's scope. No network calls. No new Python
  dependency beyond those named in the brief.
- R6 No secrets, no customer data, no real people's names in code, tests or demo documents. Demo
  data is made up and plainly generic ("Sales", "Operations", "Person 1").
- R7 The repository is public.

## Environment facts

- F1 Stack: Odoo 19 (community) on Python 3.12, Ubuntu 24.04. Repo root = the task folder.
  Module manifests: `'version': '19.0.x.y.z'`, `'license': 'LGPL-3'`, `'author': 'Payobook'`,
  `'website': 'https://www.payobook.com'`. Copy the shape of `biz_week_grid/__manifest__.py`
  (a self-contained `biz_*` module with only `web` as a dependency).
- F2 Libraries on the live server today: `xlsxwriter 3.1.9`, `openpyxl 3.1.2`, `reportlab 4.1.0`,
  `PIL 10.2.0`, `lxml`; binaries `/usr/bin/wkhtmltopdf` and `/usr/bin/wkhtmltoimage` 0.12.6.1
  (patched qt). **Not installed: `python-docx`, `python-pptx`, `matplotlib`, `cairosvg`;
  `reportlab.graphics.renderPM` does not work.** python-docx and python-pptx will be installed
  before release (owner's yes needed); import them lazily and degrade in plain words when missing.
  Never import matplotlib, numpy or pandas.
- F3 The server is small: 2 CPUs, 3 GB RAM, shared by six client databases. Anything slow runs in
  the background, one at a time. Keep memory per report low (no giant intermediate strings; 5,000
  rows per dataset is the cap).
- F4 PDF pattern to copy: `pb_doc_studio/models/doc_studio.py:1481-1545` (QWeb page frame, then
  `report._render_qweb_pdf(report, res_ids=None, data={…})`), report record in
  `pb_doc_studio/models/doc_report.py:17`. wkhtmltopdf 0.12.6 is an old WebKit: **no CSS grid, no
  flex gap, no CSS variables, no `clamp()`**; use tables/floats/inline-block in the PDF stylesheet
  and inline SVG with explicit `width`/`height`/`viewBox`. SVG text must use `font-family` with a
  fallback (`Inter, 'DejaVu Sans', Arial, sans-serif`); the server has DejaVu/Liberation/Noto fonts
  but Inter is not a system font there — embed `InterVariable.woff2` via `@font-face` with a
  base64 `data:` URL for HTML/PDF (a copy of the file is at `pb_import_kit/static/fonts/InterVariable.woff2`;
  copy it into the new module, do not reference another module's path).
- F5 Queue pattern to copy (`SELECT … FOR UPDATE SKIP LOCKED`): `pb_hiring/models/job_boards.py:1123`.
- F6 Tests: Python tests live in `<module>/tests/`, classes tagged
  `@tagged('post_install', '-at_install', '<module tag>')`, `TransactionCase`. Static/hygiene tests
  pattern: `biz_week_grid/tests/test_hygiene.py`, `test_static.py`. The Codex sandbox usually cannot
  reach PostgreSQL, so **pure functions must be testable without a database**: put chart drawing,
  number formatting, validation and file building in plain Python modules under
  `<module>/kit/` (no `odoo` import at module top except `tools`-free helpers), with a thin
  AbstractModel wrapper in `models/`. Add plain `unittest` tests runnable as
  `python3 -m unittest discover -s <module>/tests/offline -t .` AND the tagged Odoo tests. The
  orchestrator runs the Odoo tests.
- F7 Translations: user-visible Python strings through `_()` / `self.env._()`; the kit's plain
  modules take an optional `translate` callable (default identity) so they stay importable offline.
  Vietnamese and Indonesian `.po` files are added in a later phase by the orchestrator — do not
  write `.po` files.
- F8 Number formatting must not depend on the server locale. Implement it in the kit: language →
  (thousands separator, decimal mark): `en_*` → (",", "."), `vi_*` → (".", ","), `id_*` → (".", ",").
  Money: currency code or symbol after/before by a small table (VND "₫" after with a space and
  0 decimals by default; IDR "Rp" before; USD "$" before; AUD "A$" before; SGD "S$"; otherwise the
  ISO code before). Percent: value 0.182 → "18.2%". Negative numbers with a real minus sign "−" in
  HTML/PDF/Word/slides and Excel number formats in XLSX.
- F9 PayAI today (for later phases): chat entry `payroll.ai.conversation.rpc_send_message`
  (`pb_payroll_ai_insights/models/payroll_ai_conversation.py:372`); intent gate
  `pb_payai_actions/payai/runner.py:1866-1910`; data topics `payroll_data_query.py` (16 `_query_*`
  methods, access through `_reach` at line 163); chat chart = Chart.js v4 config built by
  `payroll_chart_schema.py:38`; the old report wizard `payroll_ai_report.py` is PDF-only; no
  streaming anywhere; chat components in
  `pb_payroll_ai_insights/static/src/components/ai_insight_chat/`.

## Chart look (binding for the SVG drawer and the native Excel/PowerPoint charts)

- Default palette (when the document's brand gives none):
  `#4f46e5 #0ea5e9 #22c55e #f59e0b #ef4444 #8b5cf6 #14b8a6 #64748b` then lighter tints. Ink
  `#0f172a`, muted text `#475569` (never lighter: 4.5:1 on white), grid lines `#e2e8f0`, background
  white. Single-series bar and pie/donut: one colour per mark, in palette order.
- Title = the finding, 14 px semi-bold, left aligned; optional muted subtitle 11 px. Axis labels
  11 px. No chart border, no 3-D, no gradients, no drop shadows. Horizontal grid lines only.
  Bars with 3 px rounded top corners. Lines 2 px with 3 px points when 24 points or fewer.
- Value labels on marks when there are 12 or fewer; axis ticks use "nice" steps (1, 2, 2.5, 5 × 10ⁿ)
  and short forms (1.2M, 340K) on axes only.
- Long category labels: wrap to two lines, then ellipsis; switch `bar` to `bar_h` automatically
  when more than 8 categories or a label is longer than 14 characters (the block may forbid it with
  `options.keep_orientation`).
- Legend only when there is more than one series; below the title, never on the right.
- Pie/donut: at most 6 slices; the rest become "Other" (label passed through `translate`).
- Negative values supported in bar, line, waterfall. Empty dataset → a calm "Nothing to show for
  this period." card, never a broken axis.

## Traps found so far

- T1 xlsxwriter and openpyxl cannot write a true Excel PivotTable. Use a `SUMIFS` cross-table on a
  real Table; do not hand-write pivot XML.
- T2 `wkhtmltoimage` needs `--format png --width <px> --quality 100 --transparent` off (white
  background) and takes an HTML file, not raw SVG: wrap the SVG in a minimal HTML page with zero
  margins. Call it with a list argv (never a shell string), a timeout, and a temp directory that is
  removed afterwards. When the binary is missing (the developer's Mac), fall back to a PIL-drawn
  placeholder so tests still pass, and mark the result so a test can tell.
- T3 Odoo wraps `ir.attachment` reads for unlinked files to creator/admin only; link result files to
  the job record (`res_model`, `res_id`) and rely on the job's own-records rule.
