# R1 — fixes, round 1 (from the independent check and the orchestrator's look at the demos)

Same rules and scope as `R1_KIT_CORE.md` and `FACTS.md`. Fix every item; add a test for each. Do not commit.

Blocker
1. PDF file properties: the framework's PDF writer sets Creator and Producer to its own name when it
   writes (`models/report_kit.py:20-22` only sets Title/Author). After the PDF is made, rewrite the
   properties so `/Creator` and `/Producer` are the brand name (or "Report kit" when empty), `/Title`
   the title, `/Author` the brand. Do it as the last step on the final bytes; test asserts all four
   and that the forbidden word of rule R1 is not in the document info.

Should fix
2. Axis labels (`kit/formats.py:41`): a label must equal its tick (step 2.5 → "1.25M"), and 999,950
   shows "1M", never "1000K". Use as many decimals as the tick step needs (max 2), trim zeros.
3. Pie/donut "Other" (`kit/charts/pie.py:14-16`): keep the LARGEST five, sum the rest; keep the
   original order among the kept ones.
4. No-typed-number rule (`kit/contract.py`):
   a. check series labels, chart axis titles, block titles, notes, kpi captions, pivot labels — every
      string in `blocks` — with the digit rule;
   b. `allowed_literals`: each at least 4 characters and must contain a letter; at most 10; refuse otherwise;
   c. treat any character with Unicode category Nd, Nl or No as a digit (½, Ⅻ), plus CJK numerals
      〇一二三四五六七八九十百千万億;
   d. refuse stray braces: after removing well-formed `{{fig:id}}` tokens no `{` or `}` may remain
      (so `{{ fig:x }}`, `{fig:x}`, `{{FIG:x}}` are refused with the "points to a figure" message);
   e. document in `contract.py`'s docstring which fields are the CALLER's (figure/column labels, text
      cells, brand name, `as_at`, `generated_for`, `confidentiality`) and are not digit-checked; expose
      `CALLER_FIELDS` so the payroll side can assert the AI never fills them.
   f. unknown keys in blocks/options are refused (plain message), not ignored.
5. Jobs (`models/report_job.py`): a job `running` for more than 15 minutes becomes `failed` with
   "This file took too long. Please ask for it again." (checked at the start of `_run_next` and in
   clean-up). Clean-up also removes failed jobs older than 7 days.
6. Language: `meta.lang` not installed/unknown → fall back to the asker's language, then `en_US`;
   never fail the job for it. The progress and failure messages are stored in the ASKER's language
   (`with_context(lang=asker.lang)`).
7. Values: validation refuses non-finite numbers and absolute values above 1e15 ("This report has a
   number that is too large to show."). Charts must never raise on valid documents.
8. Small screens: on the screen target give each chart a `min-width` of 560 px inside a horizontally
   scrollable wrapper (`overflow-x:auto`, only the chart scrolls, never the page) so text stays 11 px
   at 360 px wide; alternatively redraw compact — your choice, but text may not shrink below 10 px.
9. Enqueue wakes the scheduler (`self.env.ref(cron)._trigger()`), and `_run_next` loops up to 5 jobs
   or 50 seconds per call, committing after each.
10. `combo` with one series is refused by validation ("A combined chart needs two sets of numbers.").
11. More than 40 categories on `bar`/`bar_grouped`/`bar_stacked`: keep the top 39 by value plus
    "Other" unless `options.top` says otherwise; never a chart wider than 1,400 px.
12. Finding cards and KPI accents use the document's brand colours (inline style on the element for
    screen and PDF; validated `#rrggbb` only).
13. Value labels must not collide: on line/area/combo charts with more than one series, label only
    the last point of each series (end labels) unless there is a single series; when two end labels
    are closer than 14 px vertically, nudge them apart. Bars: hide a label that would overlap its
    neighbour. Add a pure function `labels_overlap(boxes)` and test with the demo data.
14. Demos: the three demo documents together must show ALL 15 chart kinds and every block type
    (today the report demo shows four charts). Add `demo_gallery()` — one document with every chart
    kind in normal, negative and many-category form — and write it to `tests/offline/out/` too.
15. PDF check for the orchestrator: add `tools`-free script `biz_report_kit/tests/offline/make_pdf_html.py`
    that writes the `target='pdf'` HTML of each demo to `out/*_pdf.html` so it can be run through
    wkhtmltopdf by hand on the server. In the PDF CSS give every chart `<svg>` explicit pixel
    `width` and `height` attributes (old WebKit ignores `height:auto` with only a viewBox).

Report back as before (300 words or fewer): each item fixed or not with the test name, checks 1–5 rerun.
