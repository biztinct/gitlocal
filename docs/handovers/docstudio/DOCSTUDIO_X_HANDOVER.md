# DOCSTUDIO phase X — Fill my own Excel layout (study line 920)

You are implementer AND tester/self-reviewer. Read `DOCSTUDIO_LEDGER.md` first (contracts
C1/C2, gotcha DS-2), then `DOCSTUDIO_REPORTS_FACTS.md` §1–§3 (Explorer saved views, export,
scheduled send, Excel precedents — do not re-derive). Precedent for Explorer work:
`docs/handovers/wdgap/WDGAP_QF2_HANDOVER.md` + `WDGAP_QF2_FACTS.md` and the QF2 gotchas in
`git show HEAD:docs/handovers/wdgap/WDGAP_LEDGER.md`.
Branch `docstudio-x` from `origin/19.1`. New module: **`pb_excel_layout`**. No deploy.

## 1. Scope

A finance team has its own Excel file (a board pack with headings, formulas, charts, maybe
macros). Today they copy figures from a Payobook export into it by hand. Let them upload
that file once; from then on Payobook hands the file back with fresh figures in it.

- **X1 "Use my Excel layout"** on a saved Explorer view (button in the Explorer's
  export/save area) and, through contract C2, on any other screen that asks for it.
- **X2 Set-up dialog (HERO MOMENT).** Upload the file → Payobook shows the sheet names →
  pick the sheet that receives the figures → a mini grid shows that sheet's first ~20 rows
  × 12 columns as they are; click the cell where the table should start (default: first
  empty row under any heading rows; A1 on an empty sheet) → switch "Write the column
  headings" on/off → **"Try it"** downloads the customer's own file, filled with the
  current result. Save the layout with a name.
- **X3 Use it.** "Download in my layout" on the view (pick among saved layouts). Layouts
  are owned and shareable like saved views.
- **X4 On a schedule.** In the existing Explorer scheduled-send drawer, a choice "Send as:
  standard Excel / my layout <name>". The scheduled email then attaches the filled layout,
  still run with each reader's own access (FACTS §3 `_pbx_mail_for` :379-457 — keep that
  rule exactly).
- **X5 Manage.** Replace the file (keeps sheet + start cell when still valid), rename,
  delete; a layout whose sheet no longer exists says so plainly and falls back to the
  standard Excel for scheduled sends (never a failed send, logged with a reason).

## 2. Binding non-goals

- No editing of the customer's workbook beyond the ONE chosen sheet's cells from the start
  cell downward and the two recalculation flags below. No formatting engine, no column
  mapping UI (column order = the report's order), no multiple tables per layout.
- No `.xls` (old format), no password-protected files, no Google Sheets.
- Never run macros or formulas server-side.
- Do not touch `pb_report_builder` (phase R builds it in parallel) — integrate only through
  contracts C1/C2.

## 3. Architecture — exact seams

**Why not openpyxl for writing (ledger DS-2):** openpyxl drops charts and images on
load+save. Prove it in test 1, then use **zip surgery**: the uploaded `.xlsx`/`.xlsm` is a
zip; rewrite only the target sheet's XML and two flags; copy every other zip member
byte-for-byte. openpyxl (`read_only=True`) may be used for READING (sheet names, the mini
grid) only.

**Model `pb.excel.layout`:** `name`, `user_id`, `shared`, `source_model` (Char),
`source_id` (Integer), `file` (Binary, attachment=True), `file_name`, `sheet_name`,
`start_cell` (Char, e.g. `A5`), `write_headers` Bool, `has_macros` Bool (computed at
upload), `last_used`, `company_id`. ACL + record rules cloned from `pb.explorer.view`
(`pb_explorer/security/pb_explorer_rules.xml`). Caps: 20 layouts per owner, name 80.

**Upload checks** (clone `pb_payroll_templates/models/templates.py:759-772` `_read`):
upload < 10 MB, unzipped < 80 MB, member count cap, must contain `xl/workbook.xml`,
extension `.xlsx` or `.xlsm`, not encrypted (an encrypted file is an OLE container, not a
zip → plain message "This file is password-protected. Remove the password and upload it
again."). Parse XML with lxml, `resolve_entities=False, no_network=True, huge_tree=False`.

**Fill algorithm** (`pb.excel.layout._pbxl_fill(table)` → bytes; pure function over
(file bytes, sheet name, start cell, write_headers, table) so it is unit-testable):

1. Resolve sheet: `xl/workbook.xml` `<sheet name r:id>` → `xl/_rels/workbook.xml.rels` →
   `xl/worksheets/sheetN.xml`. A chartsheet or missing sheet → plain error.
2. In that sheet's XML: keep everything except `<sheetData>` rows at or below the start
   row within the table's columns. Rows ABOVE the start row are untouched. Cells to the
   LEFT of the start column and to the RIGHT of the last table column in affected rows are
   preserved (a customer may keep formulas beside the table).
3. Styles: for each table column, take the style index `s` of the template's cell in the
   FIRST DATA ROW (start row, or start row + 1 when headings are written); apply it to
   every data cell of that column. Heading cells keep the style of the template's start-row
   cells. "Format the first row the way you like; every row below follows."
4. Values: text → `<c t="inlineStr"><is><t xml:space="preserve">…</t></is></c>` (never a
   formula, so no injection risk; strip XML-illegal control characters); number/money →
   `<v>`; bool → `t="b"`; date/datetime → Excel serial number in `<v>` when the template
   cell has a style, else ISO text (a serial with no date style shows as 46000 — avoid);
   None → no cell (but keep a styled empty cell if the template had a style there).
5. Clear old rows: remove table-column cells in every row below the new last row down to
   the sheet's previous last row (so a shorter result leaves no stale figures).
6. Fix-ups in the same sheet XML: `<dimension ref>`; merged cells inside the table area
   are refused at set-up with a plain message.
7. If an Excel Table (`xl/tables/tableN.xml`) starts exactly at the heading row of the
   table area, update its `ref` (and `autoFilter ref`) to the new range; column count must
   match, else leave the table alone and add a note.
8. Recalculation: set `<calcPr fullCalcOnLoad="1"/>` in `xl/workbook.xml`; set
   `refreshOnLoad="1"` on every `xl/pivotCache/pivotCacheDefinition*.xml`; delete
   `xl/calcChain.xml` and its `[Content_Types].xml` + rels entries if present. Nothing else
   changes. Zip written with the same member order and compression.
9. Result is validated by re-opening it with openpyxl `read_only=True` before it is
   returned; a failure returns the standard Excel plus a logged reason, never a broken file.

**Sources (contract C1):** `_inherit = 'pb.explorer.view'` adds `_pbxl_table()` built from
`pb.explorer._export_rows` (`pb_explorer.py:2327`) for the view's spec as the calling
user (`_pbx_spec_now`, `pb_explorer_view.py:81`). Where the Explorer export has one block
per currency (`_xlsx_bytes` :2535), emit a `Currency` column instead of blocks — one flat
table. `_pbxl_table` on any other model is called the same way.

**Facade `pb.excel.layout.board`** (AbstractModel; every method checks the caller may read
the source record and `_require()`s the source's own gate): `inspect(file_b64, file_name)`
→ `{sheets: [{name, rows, cols}], has_macros}`; `peek(file_b64, sheet)` → 20×12 grid of
display strings + merged ranges + suggested start cell; `try_it(file_b64, sheet,
start_cell, write_headers, source_model, source_id)` → filled file b64; `save(...)`,
`list_for(source_model, source_id)`, `download(layout_id)`, `replace_file`, `rename`,
`remove`.

**Client:** OWL component `PbExcelLayoutButton` registered per contract C2
(`registry.category("pb_excel_layout").add("button", …)`), opening the dialog. In the
Explorer: you MAY edit only these existing files, minimally —
`pb_explorer/static/src/js/explorer.js`, `pb_explorer/static/src/xml/explorer.xml` (render
the registry button next to the Excel export, only when a saved view is open; when the
view is unsaved, show it disabled with the reason "Save this view first"), and
`pb_explorer/models/pb_explorer_schedule.py` (add ONE overridable hook
`_pbx_attachment(user)` returning `(filename, bytes, mimetype)` around the existing xlsx
build inside `_pbx_mail_for`, behaviour unchanged) + bump `pb_explorer`'s version. The
`layout_id` field on `pb.explorer.schedule`, the drawer choice and the override of the
hook live in `pb_excel_layout`. Never name a JS parameter `s` in `explorer.js` (QF2-G4).
`pb_explorer.py` must never write (`test_08_facade_never_writes`).

**Scheduled send:** inside your hook override, run with the recipient user exactly as the
standard path does (`with_user`, explicit `allowed_company_ids`, recipient language —
FACTS §3, gotchas QF2-G1/G2). Any failure in filling → attach the standard xlsx and log
`layout_failed` with the reason in `pb.explorer.schedule.log`.

## 4. Safety rails

- R1 Everything outside the chosen sheet is byte-identical before/after (compare every
  other zip member's CRC), except the three documented fix-ups (workbook `calcPr`, pivot
  cache `refreshOnLoad`, calcChain removal).
- R2 The filled file contains only what the reader may see (it is built from
  `_pbxl_table()` as that reader; scheduled sends per recipient).
- R3 Upload hardening: zip-bomb limits, XML entity attacks (send a billion-laughs
  workbook), path traversal names in the zip (`../`), oversized files — each refused with
  a plain message.
- R4 Text is never written as a formula. Macros are carried, never run; a layout with
  macros shows a quiet note "This file contains macros. Payobook does not run or change
  them."
- R5 A layout never blocks a send: fall back + log.
- R6 Silent install: nothing created, no cron, no mail.
- R7 White-label (file names via `product_label(env)`), plain words, vi + id.

## 5. Design (binding)

"extreme WOW, intuitive, out-of-this-world experience, best in class." Hero = X2: the
customer sees THEIR sheet in the mini grid, clicks a cell, the table area lights up in
soft indigo showing exactly where figures will land (live outline sized to the current
result: "8 columns × 143 rows from B6"), then "Try it" hands their own file back filled.
One coaching line under the grid: "Point your formulas and charts at whole columns or an
Excel table so they pick up new rows." States: no file yet (drop zone), reading (skeleton
grid), unreadable file (reason + what to do), merged cells in the way, sheet missing after
a file replace. Lucide icons, no emoji, locked palette. Test inside the Insights hub
Explorer tab at 1280/1440 and in Vietnamese.

## 6. Numbered test cases

Build the fixtures with code in the test folder (no customer files in git).

1. DS-2 proof: a workbook with a chart round-tripped through openpyxl loses the chart;
   through `_pbxl_fill` keeps it (member list + CRC compare). Record the result in the report.
2. Basic fill: headings + 3 columns × 50 rows at `B6`; open result with openpyxl: values,
   types and position exact; rows above 6 untouched.
3. Style-follow: first data row formatted (date format, thousands separator, bold) → all
   rows carry those style ids; date column shows as dates.
4. Shorter second run (50 rows then 10): rows 11–50 of the table columns are cleared;
   cells beside the table preserved.
5. A formula on another sheet `=SUM(Data!C:C)`: `fullCalcOnLoad` set; calcChain removed
   consistently (file opens in openpyxl and, if LibreOffice is available locally,
   recalculates to the new sum — say which you could verify).
6. Excel Table at the start cell: `ref` resized; mismatch in column count → left alone + note.
7. Pivot cache present → `refreshOnLoad="1"`.
8. `.xlsm` with a `vbaProject.bin`: member byte-identical, `has_macros` true, note shown.
9. R1 CRC test over a rich workbook (charts, images, defined names, conditional formats).
10. R3: zip bomb, billion-laughs XML, `../` member, 11 MB file, encrypted file, `.xls`,
    a non-zip renamed `.xlsx` → each refused plainly, no traceback.
11. Special values: text starting with `=`, `+`, `-`, `@`; emoji; Vietnamese; control
    characters; None; very long text (32,767 limit → truncated with a note).
12. C1 on `pb.explorer.view`: shape exact; two currencies → `Currency` column.
13. C2: registry component present; works with a stub source model that implements
    `_pbxl_table`.
14. Scheduled send with a layout: two recipients with different company access each get
    their own figures; mail off → logged `email_off` as today; broken layout → standard
    file + `layout_failed`.
15. Hook refactor is behaviour-neutral: `pb_explorer` full suite failure set equals
    baseline; `test_08_facade_never_writes` passes.
16. Access: a user who cannot open the view cannot list, download or try its layouts.
17. Browser walk (Chrome MCP, console clean): save a view → Use my Excel layout → upload →
    pick sheet → click cell → Try it → save → Download in my layout → schedule drawer
    choice.
18. PO parse gate; static gates.

## 7. Report back — `DOCSTUDIO_X_REPORT.md`

Per item X1–X5; test table (incl. what was verified in real Excel/LibreOffice vs only
structurally); rails evidence; exact edits made inside `pb_explorer` (file:line); C1/C2
notes for phase R and wave 2; deploy notes; design self-score; owner questions as plain
questions; left for later; gotchas → ledger rows. Final message under 250 words.
