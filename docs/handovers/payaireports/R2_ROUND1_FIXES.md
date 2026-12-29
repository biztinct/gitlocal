# R2 round 1 — fixes from the independent check (Excel, Word, slides)

Scope: `biz_report_kit/kit/{pptx,xlsx,docx,raster,office}.py` and their offline tests only. Do not
touch `pb_payai_reports/` (another session is editing it), models, security or manifests. Do not
commit, push or deploy. Rules of `FACTS.md` still apply: the kit knows nothing about payroll; every
string a reader can see goes through `translate`; **the word "Odoo" never appears in any
user-visible string or file property**; no digits typed into wording.

Each item is done when its "Done when" holds AND a new offline test proves it.

S1. Slides: findings are attached to the wrong chart and some are lost (`pptx.py` ~292).
    Charts A, B, C followed by findings A, B, C gave three slides all captioned with A's finding;
    B and C vanished. Findings placed before a chart or after a table, headings, and KPIs past the
    fourth also vanish. The payroll planner emits exactly "all charts, then all findings".
    Done when: a finding/text block is matched to its chart by the figures/dataset it refers to
    when that can be told, otherwise in order (first unused finding to first chart without one);
    each finding is used once; leftover findings and text go on a "Notes" style slide; KPIs past
    four continue on another KPI slide; headings are not silently dropped.

S2. Excel: cross-table (pivot) cells change when the workbook recalculates (`xlsx.py` ~215-228).
    Reproduced by stripping cached values and recalculating in LibreOffice: a blank label cell
    10,000 -> 0; "Sales" and "SALES" rows 11,000/12,000 -> 23,000/23,000; a pair with no data
    (sum/min/max) blank -> 0. SUMIFS-style matching also merges "012" with "12" and fails over
    255 characters.
    Done when: matching is exact and case-sensitive and handles blank labels (for example
    SUMPRODUCT(--EXACT(...)) or helper key columns), a cell with no matching rows stays blank,
    and a test recalculates the formulas independently (a small evaluator over the written data,
    or LibreOffice when present, skipped otherwise) and compares with the written values.

S3. Failed chart pictures go unnoticed (`raster.py` ~37, `docx.py` ~76, `pptx.py` ~196).
    Done when: a time-out, non-zero exit or bad PNG is logged once as a warning (no report
    content in the log line); after the first failure in a file the converter is not tried again
    for that file (a 60-chart report must not wait 60 x 20 s); a failed KPI sparkline is simply
    left out; a failed chart shows the translated "Chart unavailable" line; and the renderer
    reports "n charts could not be drawn" back to its caller in a way `office.py` exposes
    (do not change `models/`; return it alongside the bytes only if that needs no model change,
    otherwise add a short translated note inside the file itself).

S4. Large Word and slide tables are slow (5,000 rows x 8 columns: Word 45 s, slides 87 s,
    ~350 MB; slides have no row cap -> 400+ slides).
    Done when: Word tables are capped (suggest 500 rows) and slide tables capped (suggest 60 rows,
    5 slides) with a translated plain line "The full table is in the Excel file."; the 5,000-row
    case takes under 5 s for each on this machine.

S5. Slides: large money values wrap mid-number ("1,234,567,890 ₫" at 34 pt in a 188 pt box).
    Done when: the font size of KPI values, cover title, slide titles and captions is computed
    from the text length and box width (do not rely on normAutofit), with a test on long values.

S6. Excel: the source line and About sheet are technical and untranslated (`xlsx.py` ~36-42, 407):
    "Measure — gross pay · Group by — department · … · Rows — 412", raw "2026-07-01T08:00:00Z".
    Done when: labels go through `translate`, read as plain words, and dates use the kit's own
    long-date formatting. The kit must stay generic (no payroll words of its own).

Minor (do them if cheap, say so if not): M1 a sorted 5,000-row bar_h chart writes a range longer
than Excel's 8,192-character formula limit — write the sorted data to a helper range instead;
M3 datasets without totals still get an empty "Total" row; M4 Word page number larger than the
footer text. M2 (16 significant digits) — leave, note it in the report.

Report back: what changed per item, test counts before/after, anything you could not do.
