# R1 — polish, round 2 (from real PDFs made with the server's wkhtmltopdf 0.12.6)

Same rules and scope as before. The PDFs render and paginate correctly. Fix the look; add a test per item where a pure function allows.

1. PDF: charts are drawn about 570 px wide and centred, leaving wide empty margins. In the PDF
   target a full-width chart must fill the text width (A4 portrait with 12 mm margins ≈ 700 px at
   96 dpi; landscape ≈ 1040 px). Draw at the target width (pass a `width` to the drawer per target:
   screen 720, pdf portrait 700, pdf landscape half-width 505) instead of scaling a fixed drawing.
2. PDF: horizontal grid lines print dark grey and heavy. They must be hairlines in `#e2e8f0`
   (`stroke-width="1"`, `shape-rendering="crispEdges"`), with only the zero/base line in `#94a3b8`.
   Check the screen target shows the same.
3. Grid lines run through value labels above bars (see the bar chart: "180", "190"). Give value
   labels a white halo (`paint-order="stroke"` is NOT supported by this old engine: draw a white
   rounded rect behind the text instead) or keep labels clear of grid lines.
4. One-page layout (landscape): the two charts are small and the lower 40% of the page is empty.
   Size the two charts to fill the height left after the KPI row and the findings (charts about
   300 px tall), findings in one row of up to three cards below the charts, footer line at the
   bottom of the page.
5. Inter is not applied in the PDF (it falls back to DejaVu Sans). The old engine does not read
   variable-font woff2 from a data URL. Keep the `@font-face` for the screen; for the PDF target use
   the stack `'Inter', 'Noto Sans', 'DejaVu Sans', Arial, sans-serif` and tune the text-measuring
   table for DejaVu widths when `target='pdf'` (it is about 8% wider than Inter) so labels do not
   clip. Do not add font files.
6. KPI cards in the PDF: the coloured top border is drawn only on the top edge with rounded ends
   that look broken. Use a 3 px solid top border with square corners inside a card with 6 px radius,
   or a full 1 px border in `#e2e8f0` plus a 3 px brand bar inside the card top.
7. A `page_break` that leaves less than a third of a page used looks wrong (page 2 of the demo
   report holds one chart). In `demo_report()` move the page break so pages are reasonably full;
   in the renderer ignore a `page_break` that directly follows another one or starts the document.
8. Tables in the PDF: when a document has two tables one after the other, add 14 px space above the
   second title (they touch today).

Report back in 200 words or fewer. Do not commit.
