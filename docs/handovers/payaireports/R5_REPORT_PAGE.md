# R5 — the live report page beside the PayAI chat

Read first: `DESIGN.md`, `FACTS.md` (rules R1–R7 bind you), and the header of
`pb_payai_reports/models/report_store.py` (the calls you use and what they return).

## What the person sees

1. They type in the PayAI chat as today. When the message asks for a report
   ("Report on payroll cost by department for the last six months", "… as slides", "… in Excel"),
   a REPORT PAGE opens beside the chat: title, key figures, charts, tables, short commentary.
2. While it is being made, the page shows the steps in plain words, one after the other
   (Reading your question → Working out the figures → Drawing the charts → Writing the summary).
   There is no streaming on the server: time the steps on the client and finish them when the
   call returns. Never show a step as done before the call has returned.
3. On the page: hover a number or a table that has a source → it is marked as clickable;
   click → a side drawer "What is behind this" lists the rows (`rpc_behind`), with a plain
   message when there is nothing more or the role does not allow it.
4. Under the page: up to four suggestion chips (`suggestions`); pressing one sends it as a
   follow-up. While the page is open, what the person types CHANGES THIS REPORT; a clear chip in
   the composer says so ("Changing this report ×"); pressing × or closing the page returns the
   composer to the ordinary chat.
5. A "Download" button with the kinds in `formats` (PDF, Excel, Word, Slides — show only what
   came back). Pressing one calls `rpc_file`, shows "Preparing your file…" with the job's own
   `step` text, polls `biz.report.job.rpc_status(job_id)` about every 1.5 s (stop after 5
   minutes with a plain message), and starts the download from `download_url` when done. When
   `rpc_ask` itself returns `file`, start the same flow straight away.
6. "Update figures" calls `rpc_refresh`. When the payload has `stale: true`, show a calm banner
   ("These figures were made for other companies or before your access changed. Update
   figures."). When `hidden: true` there is no page content: show only the note(s) and the
   Update figures button.
7. "My reports" (a small menu on the page header) lists `rpc_mine()` and opens one with
   `rpc_open`.
8. `ok: false` → show `messages` as an ordinary assistant bubble in the chat; keep the page as
   it was.
9. The chat shows the person's message and a short assistant bubble ("Your report is ready:
   <title>" with an Open button) for this session. Do not store report content in the
   conversation.

## The calls (all on model `pb.payai.report`, via the ORM service)

- `rpc_is_report(message)` → bool. Ask this BEFORE sending a message to the ordinary chat, only
  when no report page is open. True → `rpc_ask`; False → the chat as today, untouched.
- `rpc_ask(question, report_id=None)`, `rpc_open(report_id)`, `rpc_refresh(report_id)`,
  `rpc_file(report_id, fmt)`, `rpc_behind(report_id, ref)`, `rpc_mine(limit)`.
- Page payload: `{ok, report_id, title, html, css, notes[], formats[], kind, as_at, stale,
  hidden, suggestions[], file?: {job_id, fmt}}`.
- `html` is made by the document workshop from checked data. Insert it ONCE per payload with
  `markup()` kept in state (a new `markup()` on every render re-inserts the DOM and flickers).
  Put `css` in one `<style>` element owned by the page. Marks to listen for inside it:
  elements with `data-fig="<id>"` → ref `fig:<id>`; `data-ds="<id>"` → ref `ds:<id>`. Use one
  delegated listener; make the marked elements reachable by keyboard (tabindex, Enter/Space,
  visible focus). Check the real attribute names in `biz_report_kit/kit/html.py` first.
- `rpc_behind` → `{ok, rows, more, about}` or `{ok: false, messages}`. Rows are a list of
  dictionaries with plain labels; render what comes, do not invent columns.

## Where the code goes

ONLY inside `pb_payai_reports/`: `static/src/**` (JS, XML, SCSS), the manifest's `assets`, and
tests. Patch the chat from this module (see how `pb_payai_actions/static/src/js/chat_patch.js`
patches `pb_payroll_ai_insights/static/src/components/ai_insight_chat/ai_insight_chat.js` and
`ai_insight_chat_full.js`); read those to find the send path, the message list and the layout.
Do NOT edit `pb_payroll_ai_insights`, `pb_payai_actions`, `biz_report_kit`, any `models/`,
`security/` or `reports/` file. If the patch cannot be done without touching another module,
stop and say exactly which line you need.

- Full-page chat: the page is a right-hand pane (about 60% of the width, resizable is not
  needed), the chat stays usable on the left.
- The small chat drawer: the report opens as a full-height sheet over the drawer's host screen
  with a clear "Back to chat" button.
- Phone width (≤ 600 px): the page is a full-screen sheet; charts and tables must not cause
  sideways scrolling of the whole screen (a wide table scrolls inside its own box).

## Look and words

- Premium Payobook look: reuse the chat's own tokens, Inter, buttons, drawer and chip styles
  that already exist in the chat SCSS; Lucide-style icons as used there. No new colours unless
  taken from existing tokens. Calm loading and empty states.
- Very easy English, short. Every string through `_t` (JS) so it can be translated to
  Vietnamese and Indonesian later. No digits typed into sentences about figures.
- **White-label rule: the word "Odoo" must never appear in any string a user can see.**
  Technical identifiers (imports, module names) are not strings and stay as they are.
- Contrast at least 4.5:1 for normal text, 3:1 for large; visible keyboard focus on every
  control; buttons have accessible names.
- No customer names, no payroll sample figures of your own in the code; the page shows only
  what the server sends.

## Done when

- All of "What the person sees" works against the real calls.
- Ordinary chat messages behave exactly as before when no report page is open (the only added
  work is one `rpc_is_report` call; if that call fails, send to the chat as before).
- Static tests added under `pb_payai_reports/tests/` in the style of `test_static.py`: every
  user-visible string is wrapped in `_t`, the word "Odoo" appears in no template or string,
  the manifest lists every new asset, no file outside the allowed folders changed.
- You report: files added, how the patch hooks the send path (file and line), anything you
  could not verify without a browser. Do not commit, push or deploy. The orchestrator does the
  browser walk.
