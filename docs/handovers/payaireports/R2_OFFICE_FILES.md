# R2 — `biz_report_kit` office files: Excel, Word, slides

You are a worker. Read first: `docs/handovers/payaireports/FACTS.md` (rules R1–R7 bind you),
`docs/handovers/payaireports/DESIGN.md` sections 2–4, then the existing code of `biz_report_kit/`
(phase R1, finished and checked): `kit/contract.py` (`validate`, `tokens`, `ReportError`),
`kit/formats.py` (`format_value`, `figure_text`), `kit/pivot.py` (`pivot`), `kit/charts/`
(`draw(block, doc, translate)` → SVG), `kit/html.py`, `kit/demo.py` (demo documents incl.
`demo_gallery()`), `models/report_kit.py` (`RENDERERS` registry, `formats_available`).
**Do not change the contract or any R1 behaviour**; if something in R1 blocks you, STOP and report.

## Goal

Add three renderers that turn the same validated report document into an Excel workbook, a Word
document and a slide deck that look designed, carry the brand, and never change a number.

## Files in scope

```
biz_report_kit/kit/raster.py      svg_to_png(svg, width_px, scale=2) -> (bytes, real: bool)   wkhtmltoimage per FACTS T2; PIL placeholder fallback
biz_report_kit/kit/xlsx.py        to_xlsx(doc, translate=None) -> bytes        (xlsxwriter)
biz_report_kit/kit/docx.py        to_docx(doc, translate=None, png=svg_to_png) -> bytes   (python-docx, lazy import)
biz_report_kit/kit/pptx.py        to_pptx(doc, translate=None, png=svg_to_png) -> bytes   (python-pptx, lazy import)
biz_report_kit/kit/office.py      shared helpers: colour conversion, excel number format for a column/figure spec, text with tokens -> runs
biz_report_kit/models/report_kit.py     only: add render_xlsx / render_docx / render_pptx, register them in RENDERERS,
                                        formats_available() reports docx/pptx only when the library imports
biz_report_kit/__manifest__.py          only: version 19.0.1.1.0; `external_dependencies` must NOT list docx/pptx (they are optional)
biz_report_kit/tests/offline/test_xlsx.py  test_docx.py  test_pptx.py  test_raster.py
biz_report_kit/tests/test_report_kit.py    add tagged tests for the three renderers and for the job path with fmt xlsx
biz_report_kit/tests/offline/make_office.py   writes the demo files to tests/offline/out/ (git-ignored)
```

Your sandbox may lack `python-docx` / `python-pptx`: check with `python3 -c "import docx, pptx"`.
If missing, install them into a local virtualenv inside the task folder at `.venv-r2/` (git-ignored
— add it to `.git/info/exclude`, not to `.gitignore`) when the network allows; if it does not,
write the code and tests anyway, make the tests `skipUnless` the import works, and say so in the
report. Tests must open the produced files again (openpyxl for xlsx; docx / pptx libraries) and
assert on content.

## Excel (`kit/xlsx.py`) — the important one

1. Sheet **Summary**: title, subtitle, "as at" line; KPI cards as a styled row whose VALUES ARE
   FORMULAS pointing at the Figures sheet (`=Figures!C5`), findings/text blocks with tokens replaced
   by formulas where the whole cell is one figure, otherwise by the formatted text; charts in
   document order.
2. Sheet **Figures**: one row per figure — id, label, value (number, proper Excel number format),
   where it came from (`source` flattened to readable text). Hidden id column is fine.
3. One sheet per dataset (sheet name from the block title that first uses it, else the dataset id;
   31-character limit, forbidden characters removed, unique): a real Excel **Table**
   (`worksheet.add_table`, style "Table Style Medium 2", header row, autofilter, total row using
   `total_function` so totals are live `SUBTOTAL` formulas), column number formats from the column
   spec (money with the currency symbol per FACTS F8, percent, integer with thousands separator),
   widths fitted to content (cap 50), header frozen.
4. **Pivot blocks**: a sheet "<title> (pivot)" — row labels down, column labels across, every body
   cell `=SUMIFS(Table[value], Table[row], $A5, Table[col], B$4)` (AVERAGEIFS / COUNTIFS / MINIFS /
   MAXIFS for the other aggregations), row and column totals as formulas, plus the note line:
   "This table recalculates when you change the data. For a drag-and-drop pivot, select the data
   table and choose Insert > PivotTable." (FACTS T1 — never write pivot XML).
5. **Charts**: native xlsxwriter charts bound to the dataset sheet's cells for bar, bar_h,
   bar_stacked, bar_grouped, line, area, combo (secondary axis), pie, donut, scatter — brand
   palette, title = block title, no border, light grid, legend at the bottom only with more than one
   series, per-point colours for single-series bar/pie. Picture fallback (`svg_to_png`) for
   waterfall, heatmap, bullet, trend_band; sparkline KPIs use `worksheet.add_sparkline`.
6. Sheet **About**: generated for / at, confidentiality, notes, and one line per dataset saying what
   it holds (from `source`).
7. Workbook properties: title, author = brand name, company = brand name; nothing else (rule R1).
8. Shares and changes that exist as figures stay figures (values); do NOT invent formulas the
   document does not imply. The live formulas are: KPI links, totals, pivot cells.
9. `constant_memory` is not compatible with tables — do not use it; 5,000 rows is the cap anyway.

## Word (`kit/docx.py`)

A4, 2 cm margins, Inter if installed else Calibri (set both `ascii` and `eastAsia` font names),
brand-coloured title, subtitle, "as at" line; headings as real Word heading styles (navigation pane
works); KPI strip as a borderless 4-column table with big values; findings as shaded callouts;
"Commentary" label before commentary text; charts as pictures (PNG at 2x, width = text width);
tables with brand-tinted header, right-aligned numbers, bold total row, header row repeating across
pages; pivot as a table; notes as a list; footer: "as at" · confidentiality · page number field.
Tokens are replaced by formatted figures (`figure_text`). Core properties: title, author = brand.

## Slides (`kit/pptx.py`)

16:9 (13.333 × 7.5 in), built from blank layouts with our own shapes (do not rely on template
placeholders). Slide 1: title, subtitle, brand bar, logo. Then: one KPI slide (up to 4 cards); one
slide per chart — the chart's title (the finding) as the slide title, the chart filling the body,
the nearest following `finding`/`body` text block as a caption; one slide per table (split at 12
rows, "(continued)" suffix through `translate`); pivot as a table slide; last slide: notes and "as
at". Native PowerPoint charts (`chart_data` + `add_chart`) for bar, bar_h, bar_stacked,
bar_grouped, line, area, pie, donut, scatter with brand colours and data labels when 12 marks or
fewer; picture fallback for combo, waterfall, heatmap, bullet, trend_band, sparkline. Footer on
every slide: confidentiality left, slide number right. `kind == 'one_page'` → a single dense slide.
Core properties: title, author = brand.

## Rules for all three

- Call `validate` first. Numbers are written as NUMBERS with formats in Excel and as
  `format_value` text elsewhere. Never compute a new business number.
- All fixed words ("Summary", "Figures", "About", "Total", "Commentary", "Page", "(continued)", the
  pivot note) go through `translate`.
- Deterministic where the libraries allow (fixed creation dates from `meta.generated_at`).
- Memory: build in `io.BytesIO`; temp files only in `raster.py`, always removed.
- No user-visible occurrence of the word in rule R1 anywhere in the files or their properties
  (check `docProps/app.xml` and `core.xml` of all three: set the application name where the library
  writes its own, or remove it).

## Numbered checks

1. `python3 -m unittest discover -s biz_report_kit/tests/offline -t .` passes (all R1 tests still
   pass). New tests (at least 45): for every demo document incl. the gallery, each file opens;
   xlsx: Figures values equal the document's, a KPI cell is a formula, each dataset sheet has a
   table with a total row, pivot body cells are `SUMIFS` formulas, number formats per column type,
   chart count equals the document's native-kind chart blocks, sheet names legal and unique for
   hostile titles (`[]:*?/\`, 60 characters, duplicates); docx: heading count, table count, picture
   count, footer text, no `{{fig:` left anywhere; pptx: slide count rule, native chart count, table
   split at 12 rows, no `{{fig:` left; all three: properties clean of the R1 word (unzip and grep
   every part), a 5,000-row dataset finishes under 20 seconds for xlsx.
2. `python3 -m py_compile` on every new file; `kit/` still imports with `odoo` blocked (R1 check 2).
3. `python3 biz_report_kit/tests/offline/make_office.py` writes `demo_report.xlsx/.docx/.pptx`,
   `demo_one_page.*`, `demo_deck.*`, `demo_gallery.*` into `tests/offline/out/`.
4. Report every place where a chart fell back to a picture and why.

## Report back (300 words or fewer)

Files with line counts, each check with its result, what you could not run and why, deviations,
open questions. Do not commit.
