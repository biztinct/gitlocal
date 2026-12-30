# CHATLOOK C1 — round 1 fixes (from the independent check)

Same rules, same files in scope as `C1_LOOK_AND_LIVE_CHART.md`, plus ONE more file now in scope:
`pb_payroll_ai_insights/static/src/components/ai_insight_chat/ai_insight_chat_full.js` (item 4 only).
Do not touch any `.py`. Do not commit. Report in 300 words or fewer.

## Contract change (server side is already done by the orchestrator)

The chat result now carries `drilldown_kind` (string) AND `drilldown_keys` (object: bar label → integer key; may be `{}`).
Store both on the message: `drillKind`, `drillKeys`. When a bar is selected:
- only if `drillKind` is set AND `Object.hasOwn(drillKeys, label)` (the label exactly as it is in the chart data, before `shortLabel`): call
  `rpc_chart_bar` with `args: [drillKind, drillKeys[label]]` (an integer; `0` is a valid key — do not treat it as "missing").
- otherwise no call and no link. The rest of the contract (answer shape, silent errors, late answers ignored) is unchanged.
Messages restored from history have neither field: facts show, no link. That is accepted.

## Fixes

1. **Hover picks the wrong bar on a flipped chart.** When `compactConfig` sets `indexAxis: "y"`, the tooltip/interaction still searches along x
   (`mode: "index", intersect: false` from the server config). Set `options.interaction.axis = "y"` and `options.plugins.tooltip.axis = "y"`
   (keep mode/intersect) whenever you flip. Add a node test that the flipped config carries it.
2. **Flipped charts show half people (0.5, 1.5 …).** On a flip, swap the `scales.x` and `scales.y` settings so value-axis settings
   (`precision`, `beginAtZero`, grid, ticks format) stay with the value axis and category settings with the category axis. Node test.
3. **Stray shadow on stand-aside cards.** Every case where the drawer's `.ai` frame stands aside (the `data-kind` list, `.payai-has-card`,
   and the Desk cards — see `pb_payai_desk/static/src/**/desk.scss` ~line 271 for the selector it uses; add the matching reset in
   `ai_insight_chat.scss`, do not edit the Desk file) must also reset `box-shadow: none` and the gradient background. Same for the
   popup/full-page equivalents if they have stand-aside cases.
4. **Full-page chat has no people link.** In `ai_insight_chat_full.js` (~line 93) set `drillDownModel`, `drillKind`, `drillKeys` on the
   assistant message from the result, the same way `ai_insight_chat.js:949` does.
5. **Pie/ring separators changed colour.** Where a per-label colour list is applied or faded and no border colour exists, keep the
   separators white (`#fff`) for pie/doughnut/polarArea as before; do not fall back to `Chart.defaults.borderColor`.
6. **Keyboard shortcuts swallowed.** In the key handler ignore the event (no preventDefault, no selection change) when
   `altKey`, `ctrlKey` or `metaKey` is down.
7. **Charts with several sets.** In the facts box, when the chart has more than one dataset, line 1 is
   `<label> · <dataset label> — <value>` (skip the dataset part if it has no label).
8. **Odd data must not break the chat.** `datasets: [null]`, missing `labels`, missing `data`, non-numeric values, and a horizontal
   chart without labels must render either a normal chart or nothing — never throw from a template getter. Guard in `chart_facts.js`
   and in the renderer's getters; add node tests for `compactConfig`/`barFacts` with these inputs.
9. **Do not cut a time series.** `compactConfig` must not trim or reorder when the labels look like time: at least half of the labels match
   a year (`^\d{4}$`), a year-month or date (`^\d{4}[-/]\d{1,2}`), a quarter (`^Q[1-4]\b`, `\bQ[1-4]\b`), a week (`^W(eek)?\s?\d+`), or contain an
   English, Vietnamese or Indonesian month name or 3-letter month short form as a whole word (`Jan`…`Dec`, `January`…, `Tháng 1`…`Tháng 12`, `Thg 1`…,
   `Januari`, `Februari`, `Maret`, `Mei`, `Juni`, `Juli`, `Agustus`, `Oktober`, `Desember`). Such charts keep every label in order
   (the long-label flip rule is also skipped for them). Node tests: 12 months stay 12 in order; 36 departments become top 8.

## Checks

1. Both node test files pass.
2. `msgfmt -c` (or equivalent) on any `.po` you changed; no "Odoo" in visible strings.
3. `git status --short`: only files in scope (the orchestrator's `.py`, manifests and `tests/test_chatlook_bar.py` changes are not yours — leave them).
