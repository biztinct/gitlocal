# R7 — "Explain this chart" in the PayAI chat: the screen part

Worktree: this folder, branch `payai-chartinsights`. **Do not commit, push, deploy, start servers
or touch any database.** Write files only; finish with a short report of what you changed, what
you ran and what you could not check.

## What already exists (server, written by the orchestrator — do not change)

- `pb.payai.report.rpc_explain_chart(message_id, question=None)` →
  `{ok: true, message_id, insights: [{kind, text}]}` or `{ok: false, messages: [str]}`.
  `kind` is `finding` | `unusual` | `check` — the same three as the report page
  ("Main findings" / "Unusual values" / "Worth checking"). It can also raise an access error.
- `pb.payai.report.rpc_wants_insight(text)` → bool: does this typed chat line ask to explain a
  chart that is already in the chat ("explain this chart", "give me insights and recommendations").
- `payroll.ai.conversation.get_history` rows now carry `id` and `explained` (list of
  `{kind, text}`, may be empty). `rpc_send_message`'s result now carries `message_id` (the saved
  answer row).

## What to build

1. **Message ids on live answers.** In the chat components of `pb_payroll_ai_insights`
   (floating, embedded, full), a freshly received answer must keep `id: result.message_id` on the
   message object, and history messages must keep `id` and `explained`. Smallest change possible;
   bump that module's version (patch digit) if you touch it.
2. **Button + panel under every chat chart**, from `pb_payai_reports` (new files
   `static/src/chart_explain_patch.js`, `.xml`; styles into `report_page.scss` or a new scss; add
   to the manifest assets after `chat_patch.js`). Patch `ChatChart`
   (`@pb_payroll_ai_insights/components/chart_renderer/chart_renderer`, template
   `pb_payroll_ai_insights.ChatChart`) — inherit the template by xpath, keep every existing node.
   - A quiet button **"Explain this chart"** under the chart, only when `props.message.id` is set.
   - While waiting: button disabled, label "Explaining…", `aria-busy`; never vanish.
   - Result: a panel under the chart titled **"What this chart shows"**, the three groups in the
     order finding → unusual → check, with the same headings, look and foot line as the report
     page's panel (`report_page.xml` / `.scss`, class family `par-insights` — reuse the classes
     or share the styles; do not duplicate a large block). Empty groups are not drawn. Text is
     rendered with `t-esc` only, never `t-out`/markup. After a result the button reads
     "Explain again".
   - Refusal (`ok: false`) or a thrown error: show the message(s) in a small inline note under the
     button (`role="status"`), plain text; for a thrown error use
     "I could not explain this chart this time. Please try again." Keep any earlier panel.
   - Persistence: write the result onto `props.message.explained` so it survives re-render; on load
     `message.explained` from history draws the panel without a call.
   - Use `useService("orm").silent`; guard against answers arriving after unmount and against
     double clicks.
   - The expand dialog (`ChartDetail`) needs nothing.
3. **Typed request.** In `chat_patch.js` (all three variants, same place the report questions are
   intercepted before a normal send): if no report page is open, the line is not blocked by a desk
   case, and the chat has at least one message with a chart and an `id`, ask
   `rpc_wants_insight(text)`. If true: push the user's line, call `rpc_explain_chart(latestChart.id,
   text)`, put the result on that chart message (`explained`), scroll it into view, and push a
   short assistant line — "I have explained the chart above." on success, the refusal text
   otherwise. Do NOT send the line to the normal chat. If false, or the check fails, fall through
   to the existing behaviour unchanged. (These two lines are not saved server-side; that is
   accepted.)
4. **Wording** in `i18n/vi_VN.po` and `i18n/id_ID.po` for every new string (entries need
   `#. module: pb_payai_reports`, `#. odoo-javascript`, `#: code:` lines like the existing ones).
5. **Tests.** Extend `tests/report_page.test.mjs` (plain node, no browser) and `tests/test_static.py`
   in the existing style: the new files are in the manifest; the template inherits
   `pb_payroll_ai_insights.ChatChart`; no `t-out`/`markup` in the new files; group order and
   empty-group rule; PO entries exist for the new strings. Run
   `node pb_payai_reports/tests/report_page.test.mjs` and report the result.
6. Bump `pb_payai_reports` to `19.0.1.2.0`.

## Rules

- **White-label: the word "Odoo" must never appear in any user-visible string** (labels,
  messages, tooltips, translations). Technical identifiers stay as they are.
- Very easy English, short labels. Payobook look: existing tokens, Inter, Lucide-style icons
  already used in the chat; contrast ≥ 4.5:1; visible keyboard focus (`:focus-visible`);
  works in the chat's dark violet skin and at 360 px width with no horizontal overflow.
- No new dependencies. No network calls other than the two methods above.
