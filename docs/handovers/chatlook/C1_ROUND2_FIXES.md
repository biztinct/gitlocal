# CHATLOOK C1 — round 2 fixes (last round)

Same rules and files in scope as before, plus `pb_payai_reports/static/src/report_page.scss`. No `.py`. Do not commit. Report in 200 words or fewer.

1. **Time inside the dark user bubble is too faint on the full page while a report is open.**
   `pb_payai_reports/static/src/report_page.scss:10-11` (`.payai-full-page.par-split .payai-full-msg-time`) loads later and wins over
   `ai_insight_chat.scss:~502`, giving #6B7280 on #0E1430 (3.74:1). Make the time inside a USER bubble at least 4.5:1 in every case
   (e.g. `rgba(255,255,255,.78)`), including while `.par-split` is on: fix it at the source in `report_page.scss` (scope its rule so it
   does not apply inside the user bubble) and/or raise the specificity of the user-bubble rule. State the final ratio.
2. **Time detection misses real cases** (`chart_facts.js`). Treat a label as time-like also when it is a NUMBER that is a whole year
   between 1900 and 2100 (labels may be numbers, not strings — coerce with `String()` before matching), and for these string shapes:
   `Tháng 01`, `T1/2026`…`T12/2026`, `1/2026`, `01/12/2026`, `2026Q1`, `2026-Q1`, `Quý 1 2026`, `Quy 1`, `Sept`, `FY2026`, `FY 26`,
   `H1 2026`, `Kuartal 1`, `Triwulan 1`, `Minggu 3`, `Tuần 3`. Keep the rule "at least half of the labels". Add node tests for each
   shape (12 labels stay 12, in order) and keep the existing "36 departments → top 8" test.
3. **A colour the chart library cannot read must not break selection** (`chart_renderer.js:~310`). Wrap the fade in a guard: if
   `Chart.helpers.color(c)` throws or is not valid for a colour, leave that colour as it is; selection, facts box and the people link must still work.
4. **"See the 1 people".** Change the link text to `_t("See the people (%s)", count)` and update the `.po` entries to match
   (Vietnamese: "Xem danh sách người (%s)"; follow the existing entry shape).

Checks: both node test files pass; `msgfmt -c` on changed `.po`; `git status --short` shows only files in scope.
