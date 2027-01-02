# R7 round 1 — fixes for the chat chart screen part

Same rules as the brief (no commit, push, deploy, server or database; no "Odoo" in any
user-visible string). An independent check found:

1. **BLOCKER — numeric message ids break "Show again" and the extra chips in the helper drawer.**
   `findTurn` in `pb_payroll_ai_insights/.../ai_insight_chat.js` compares `m.id === id`; the
   drawer passes the id as a string from `dataset.turn` (`pb_learn/static/src/coach/coach.js`
   `_findTurn`). Compare as strings (`String(m.id) === String(id)`), keep the ids numeric, and
   look for any other place that compares or keys on a message id (`id ===`, `.id ==`, Map/Set
   keys, `"c" +` prefixes) in `pb_payroll_ai_insights`, `pb_payai_actions`, `pb_learn` and
   `pb_payai_reports`. Add a test that finds a numeric row by its string id.
2. **Typed request skips the clean-up every other send does.** In `explainChartTurn`
   (`chat_patch.js`) do what `loadReport` does first: `_stopSpeaking?.()`, `_dropKeptAudio?.()`,
   and clear `voiceHint` / `voiceError` when not the full-page chat.
3. **Old refusal note stays above a new successful explanation; the button ignores a typed
   request in flight.** Keep the chart's pending flag and note on the message object (for
   example `message.explaining`, `message.explainNote`) so the button and the typed path share
   them: while either is waiting the button shows "Explaining…" and is disabled; any success
   clears the note.
4. **Closing the helper drawer while waiting loses the answer on screen.** The server has saved
   it. When the result arrives after the component is gone but the message object is still in
   the chat's list, still write `explained` onto the message (no DOM work, no scroll), and still
   push the short reply line on the typed path if the chat's list is the same one.
5. Tests for 1–4 in `tests/report_page.test.mjs` (and a `pb_payroll_ai_insights` test where that
   module already has node tests). Run them and report.

Bump `pb_payroll_ai_insights` only if you did not already (it is at 19.0.3.20.5 now: leave it).
