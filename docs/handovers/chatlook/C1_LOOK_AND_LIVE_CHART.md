# CHATLOOK C1 — PayAI chat look + live chart in the chat (front end)

Worker: Codex gpt-6.2-sol, medium. Orchestrator: Claude Fable 5.2. Owner approved the look on 30 Dec 2026.
Task folder (git worktree, branch `payai-chatlook`): `/Users/adity/Documents/GitHub/gitlocal-wt-chatlook`.
Visual spec: `docs/handovers/chatlook/mockup.html` (open it; the ONE look in it is the chosen one).

## Rules that bind you (copy of the owner's standing rules)

- Do NOT commit, push, deploy, start other agents, or touch any file outside "Files in scope".
- The word "Odoo" must never appear in any user-visible string (labels, tooltips, aria-labels, messages,
  translations). Technical identifiers (`@odoo/owl`, imports) are untouched.
- Every user-visible string: very easy English, short, no technical words. Wrap in `_t()` in JS;
  template text is translated automatically. Never hard-code a customer name.
- Colour contrast: 4.5:1 for normal text, 3:1 for large text and for control outlines. Visible keyboard focus.
- No new libraries, no network downloads. Chart.js is already loaded (`static/src/lib/chart.umd.min.js`, global `Chart`).
- OWL 2. Do not create a new `markup()` on every render.
- Report in 300 words or fewer: what changed, what you ran, the result, anything open.

## Verified facts (do not work these out again)

- Three chat templates in `pb_payroll_ai_insights/static/src/components/ai_insight_chat/ai_insight_chat.xml`:
  `AiInsightChat` (messages `.payai-message.payai-msg-user|assistant`, body `.payai-msg-content`, lines ~125-145),
  `AiInsightChatFull` (text in `.payai-full-msg-text`; find its bubble classes in the same file/scss),
  `AiInsightChatEmbedded` = the side drawer (`.payai-embed-msg.me` / `.payai-embed-msg.ai`, text `.payai-embed-text`, ~line 340).
- Colours today, `ai_insight_chat.scss`: drawer `.me` `#EDEAF8` (line ~996), drawer `.ai` white with `#E4E1F2` border (~1004);
  `.payai-msg-user .payai-msg-content` solid `$primary-color` (~508); `.payai-msg-assistant .payai-msg-content` gradient (~531).
  The drawer has a list of `.ai[data-kind=…]` and `.ai.payai-has-card` cases where the outer frame stands aside
  (padding 0, no border, transparent). KEEP those exceptions working with the new frame (no gradient rim on them).
  `pb_payai_actions/static/src/scss/cards.scss:463-475` does the same for `.payai-message.payai-has-card` — do not edit it, just do not break it.
- The dark top bar colour is the CSS variable `--biz-chrome-bg` (`#0E1430`, `pb_theme/static/src/scss/pb_overrides.scss:8`).
- Chart: `pb_payroll_ai_insights/static/src/components/chart_renderer/chart_renderer.{js,xml,scss}`.
  `ChatChart` (used at `ai_insight_chat.xml:150` and `:365`) wraps `ChartRenderer` and an "Expand chart" button that opens `ChartDetail` (a Dialog).
  `ChartRenderer` is ALSO used by the dashboard (`components/ai_dashboard/ai_dashboard.xml:77`) with `drillDownModel` —
  the dashboard's behaviour must stay exactly as it is.
  Today a bar click calls `_handleChartClick` → `doAction` to a pivot view with a domain guessed from the label
  (`department_id.name = label`). The guess is wrong for most charts (department labels are full paths like
  "Manufacturing / Assembly Line B", some bars are "Unassigned"), so the owner sees nothing useful. In the chat this is replaced (below).
  Axis labels have no fitting at all, so long names are cut off in the narrow drawer.
- Chat chart data arrives in `ai_insight_chat.js:949` (`drillDownModel: result.drilldown_model || ""`).
- Report card: `pb_payai_reports/static/src/report_page.xml:3-7` (`pb_payai_reports.Open`, a button `.par-chip.payai-followup-chip`
  injected after the message text in all three templates), styles in `report_page.scss` (line ~20 and ~96);
  the message text "Your report is ready: <title>" is set in `chat_patch.js:194`.
- Node test pattern to copy: `pb_payai_reports/tests/report_page.test.mjs` (run with `node --test <file>`).

## Server contract (the orchestrator writes the Python; you only call it)

The chat result gains `drilldown_kind` (string, may be empty). Store it on the message as `drillKind`
next to `drillDownModel` (ai_insight_chat.js ~949, and anywhere else a chart message is built or restored — search for `drillDownModel`).

When a bar is selected and `drillKind` is not empty, call once per selection:

    rpc("/web/dataset/call_kw", { model: "payroll.ai.conversation", method: "rpc_chart_bar",
        args: [drillKind, label], kwargs: {} }, { silent: true })

It answers `{ count: <int>, action: <act_window dict> | false }`. Show the link only when `action` is truthy and `count > 0`;
link text `_t("See the %s people", count)`; clicking it calls `this.actionService.doAction(action)`.
On any error or an empty answer: no link, no error message (the facts still show). Ignore a late answer for a bar that is no longer selected.

## What to build

### A. The look (SCSS only where possible)

1. **User messages** in all three templates: background `var(--biz-chrome-bg, #0E1430)`, white text,
   soft shadow `0 4px 12px rgba(14,20,48,.22)`; keep the existing corner shape. Anything inside the bubble
   (time, links, avatar) must stay readable on the dark colour.
2. **PayAI answers** in all three templates: white card, `border: 1.5px solid transparent`,
   `background: linear-gradient(#fff,#fff) padding-box, linear-gradient(135deg,#b9abff,#8fdfd4) border-box`,
   radius `4px 16px 16px 16px`, shadow `0 6px 20px rgba(60,50,150,.07)`. Keep the stand-aside exceptions (see facts).
   Dark mode / high-contrast variants, if the file has them, must stay sensible.
3. **Report ready card** (`pb_payai_reports`): turn "text + full-width pale Open bar" into one tidy row inside the answer card:
   a small icon tile on the left (inline SVG, a simple document/bar-chart glyph, `aria-hidden`), the existing message text,
   and a compact **Open** button on the right (dark `--biz-chrome-bg`, white text, pill, not full width; hover a little lighter;
   focus ring visible; disabled state clearly muted). On very narrow widths the button may wrap under the text. Do not change the
   message text or any behaviour of `openReport`. The `par-changing` chip keeps its current look.

### B. The live chart in the chat

Put all pure logic (no imports from `@odoo/*`) in a new file
`pb_payroll_ai_insights/static/src/components/chart_renderer/chart_facts.js` so node can test it:

- `compactConfig(config, max = 8)` → returns `{ config, shown, total }`. Applies ONLY when the type is `bar`, there is exactly one
  dataset, every value is a finite number ≥ 0, and there are more than `max` labels: keep the `max` largest (sorted largest first),
  with their original colours kept attached to their labels, and set `options.indexAxis = "y"`. Also for any single-dataset bar chart
  with 4 or more labels where the longest label is over 14 characters: switch to `indexAxis = "y"` (no trimming) so names have room.
  Never changes the input object. Otherwise returns the config unchanged with `shown === total`.
- `shortLabel(text, max = 24)` → middle-ellipsis ("Manufacturing / As…bly Line B"); the full text is used in the tooltip and facts box.
- `barFacts(config, index, datasetIndex = 0)` → `{ label, value, share, rank, of }`; `share` (0–1) and `rank` only when the dataset has
  all values ≥ 0 and a total > 0, else `null`. Ties share the better rank.

New prop on `ChartRenderer`: `facts: { type: Boolean, optional: true }` and `drillKind: { type: String, optional: true }`.
`ChatChart` and `ChartDetail` pass `facts="true"`; the dashboard does not, and keeps today's behaviour byte for byte
(including the old hint and `_handleChartClick`).

With `facts`:
- In `ChatChart` only (not the expanded dialog) render through `compactConfig`; when trimmed, show a small line under the title area:
  `_t("Top %(shown)s of %(total)s. Open the full chart to see all.", …)`. The dialog always shows everything.
- Axis labels use `shortLabel` via a ticks callback on the category axis; tooltips show the full label and the value as Chart.js formats it.
- Replace the old hint with `_t("Click a bar to see more")` (for pie/ring: "Click a slice to see more"; other types: no hint).
- Clicking an element selects it: other elements fade (lower alpha on their colours, keep the selected one full), and a facts box appears
  under the chart (`role="status"`, `aria-live="polite"`): line 1 `<full label> — <value>` (value formatted with the same
  number format the tooltip uses, or `toLocaleString()`), line 2 the facts that exist: `_t("%s% of the total", n)` (one decimal at most)
  and `_t("Number %(rank)s of %(of)s", …)`; then the "See the N people" link per the server contract. A small "Close" (×) button with an
  aria-label clears the selection; clicking the same element again or pressing Escape also clears it.
- Keyboard: the canvas wrapper gets `tabindex="0"`, `role="group"` and an aria-label with the chart title; Left/Right or Up/Down arrows move
  the selection across elements, Enter/Space selects the first when none is selected. Focus ring visible.
- Selection must survive the re-render that selecting causes (do not lose it in `onPatched`), and must not leak between two charts in the same chat.
- No `doAction` to the pivot view from the chat any more.

### C. Translations and tests

- Add every new string to `pb_payroll_ai_insights/i18n/vi_VN.po` and, for strings in `pb_payai_reports`, to its `i18n/vi_VN.po` and `id_ID.po`,
  following the exact entry shape already in those files (`#. module:`, `#. odoo-javascript` or the template marker, `#: code:` line). No "Odoo" in any msgstr.
- New `pb_payroll_ai_insights/tests/chart_facts.test.mjs` (node --test): compactConfig (trims and sorts, keeps colours with labels, leaves
  negative/multi-set/non-bar charts alone, long labels → horizontal, input untouched), shortLabel, barFacts (share, rank, ties, negative → null).
- Add `chart_facts.js` to the same asset bundle(s) as `chart_renderer.js` in `pb_payroll_ai_insights/__manifest__.py` if assets are listed by file
  (if a glob already covers the folder, change nothing). Do NOT change the manifest `version` lines — the orchestrator bumps versions.

## Files in scope

`pb_payroll_ai_insights/static/src/components/chart_renderer/*`, `…/ai_insight_chat/ai_insight_chat.{scss,js,xml}` (smallest possible edits),
`pb_payroll_ai_insights/i18n/vi_VN.po`, `pb_payroll_ai_insights/tests/chart_facts.test.mjs`, `pb_payroll_ai_insights/__manifest__.py` (assets only, if needed),
`pb_payai_reports/static/src/report_page.{xml,scss}`, `pb_payai_reports/i18n/*.po`, `pb_payai_reports/tests/test_static.py` (only if a check there must follow your change).

## Must not touch

Any `.py` under `models/`, `pb_payai_actions`, `pb_payai_desk`, `pb_theme`, `biz_theme`, `chart.umd.min.js`, the dashboard component, `docs/`.

## Out of scope

The server method, extra chips under the chart, new chart types, the full report page, help lessons.

## Numbered checks (run what you can; say which you could not)

1. `node --test pb_payroll_ai_insights/tests/chart_facts.test.mjs` passes; `node --test pb_payai_reports/tests/report_page.test.mjs` still passes.
2. `python3 -c` parse of every changed `.xml` (well-formed) and `.po` (e.g. `msgfmt -c` if available, else `polib`/a manual read).
3. `grep -rni odoo` over your added user-visible strings finds nothing.
4. The dashboard path of `ChartRenderer` (no `facts` prop) is unchanged: explain in one line how you made sure.
5. Contrast: state the ratio for white on `#0E1430`, and for any new grey text you added on white.
6. `git status --short` lists only files in scope.
