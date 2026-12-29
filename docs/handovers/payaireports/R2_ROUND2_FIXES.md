# R2 round 2 (last round) — from the second independent check

Scope as in round 1: `biz_report_kit/kit/{xlsx,pptx,raster,office,docx}.py` and their offline
tests. Not `pb_payai_reports/`, not `models/`. No commit. **"Odoo" never in a visible string.**
Round 1 was accepted for S1, S3, S4, S5, M1, M3, M4. Three things come back:

1. Excel cross-table breaks when a row is added (new fault from the S2 fix). The helper key
   columns sit outside the Excel Table with a fixed range (`xlsx.py` ~183-220) while the value
   column grows with the Table: after typing one more row under the Table every cell with data
   became #VALUE!. The sheet itself says the table recalculates when the data changes.
   Done when: a row added at the bottom of the Table, or inserted in the middle, is counted with
   no error — proven by a test that rewrites the saved workbook with one more row and the Table
   range extended and recalculates (LibreOffice when present, else your evaluator). Calculated
   key columns INSIDE the Table (hidden or narrow, with a plain translated header) is one way.
   Exact, case-sensitive, blank-safe matching from round 1 must still hold.

2. Excel writing became 4–34 times slower. One cross-table 20 x 12 over 5,000 rows: 1.2 s before,
   15.4 s now; five of them 96 s. Cause: ~10,000 helper formulas per cross-table and
   `use_future_functions=True` (`xlsx.py` ~75) making the library run ~150 text replacements on
   every formula; two cross-tables with the same grouping each build their own keys.
   Done when: 5,000 rows x 20 x 12 writes in under 3 s and five such cross-tables in under 10 s
   on this machine, with a timed test (generous margin so it is not flaky); prefix by hand only
   the functions that need it; reuse the key column for the same grouping.

3. The source line still shows ids and codes ("Selected — Company — 1 · Department — 4, 9 ·
   Country — VN · Employment type — fixed_term"), and it translates text built at run time,
   which a translation export cannot pick up.
   Done when: the kit shows, for a source, ONLY what the caller supplied for display:
   `source['display']`, a list of `[label, value]` pairs of ready, already-translated strings
   (document this in the contract docstring; `validate` accepts it: list of at most 12 pairs of
   strings, each at most 120 characters; these strings are digit-checked like other wording
   EXCEPT that the value may carry digits — treat the value like a table cell, not wording).
   With no `display`, the Excel source note and About sheet show the fixed translated line for
   the number of rows only. Never print a raw key, id or underscore code from `source`. The same
   rule for the HTML/PDF/Word/slides places that print a source, if any do.

Small, same round if cheap: one-page slide footer — the "n charts could not be drawn" note must
not print over a long confidentiality line; Notes slides split by length so text stays at 12 pt
or above; a KPI change figure uses the full card width when there is no sparkline; a missing
`wkhtmltoimage` logs one warning.

Report: per item what changed, timings measured, test counts.
