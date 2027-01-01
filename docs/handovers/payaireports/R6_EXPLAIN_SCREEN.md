# R6 — "Explain this report": the screen part

Worker: Codex gpt-6.2-sol, medium effort. Folder: this worktree (branch `payai-insights`).
You do not commit, push, deploy or start other agents. Report in 300 words or fewer.

## Goal

PayAI reports (module `pb_payai_reports`) can now explain a report: findings, unusual values and
things to check. The server side is WRITTEN AND DONE by the orchestrator. You build what the person
sees: a button, a panel with the insights, the switch on the settings screen, the wording in
Vietnamese and Indonesian, and tests. Do not change the server logic.

## Verified facts — do not work these out again

Server contract (already in this worktree, uncommitted; read, do not edit):

- `pb.payai.report.rpc_explain(report_id, question=None, session_id=None)` — new browser call.
  Returns either
  - the normal page payload (same shape as `rpc_open`) with `ok: true`, `explained: true`,
    `insights: [{kind: 'finding'|'unusual'|'check', text: '<plain text>'}]`, `session_id`; or
  - `{ok: false, messages: ['plain sentence', …], report_id}` (switched off, no AI connection,
    could not explain, other companies ticked); or
  - a page payload with `hidden: true` (access changed) — handle exactly as `rpc_open` does today.
- `rpc_ask(question, report_id, session_id)` now routes a line such as "give me insights on this
  report" to the same code when a report is open, and returns the same payloads. With no report
  open it returns `ok: false` with one message.
- EVERY page payload (`rpc_open`, `rpc_ask`, `rpc_refresh`, `rpc_explain`) now has
  `insights` (a list, empty when the report has not been explained, and emptied whenever the
  figures are made again).
- `text` is PLAIN TEXT with real employee names and formatted numbers already in it. It can
  contain any character a department or person name can contain. Render it with `t-esc` only.
  Never `t-out`, never `innerHTML`, never `markup()`.
- The switch: `payroll.ai.config.report_insights` (Boolean, default off), defined in
  `pb_payai_reports/models/report_config.py`. Label "Explain reports with AI", help text is on
  the field.
- Files: `pb_payai_reports/static/src/report_page.{js,xml,scss}`, `chat_patch.js`,
  `tests/report_page.test.mjs` (node tests, run with `node --test`), `tests/test_static.py`,
  `i18n/vi_VN.po`, `i18n/id_ID.po`. Server: `models/report_store.py` (`_explain`, `rpc_explain`,
  `_suggestions`), `models/report_planner.py` (`explain`), `reports/insights.py`.
- The report page already shows `page.notes` (`par-note`), suggestion chips
  (`page.suggestions`, class `payai-followup-chip par-chip`) and a compose box with the chip
  "Changing this report" (template `pb_payai_reports.Changing`). A refused request is shown
  through `props.refuse(messages, …)`.
- `pb_payroll_ai_insights` has an existing switch of the same kind, `desk_enabled`
  ("Use PayAI Desk") on `payroll.ai.config`. Find every place it is shown to an administrator
  (form view and any settings screen or RPC that lists "safe fields") and show
  `report_insights` beside it in the same way, FROM `pb_payai_reports` (view inheritance / patch),
  not by editing `pb_payroll_ai_insights` unless there is no other way (if so, say so in the report).

## What to build

1. **Button "Explain this report"** in the report page header controls, left of "Update figures",
   same button style as "Update figures" (outline). Icon: the existing sparkle/AI icon style used
   in the module or Lucide-style inline SVG; no emoji, no Font Awesome if the file uses inline SVG.
   Hidden when the page is hidden/stale or a request is pending. Pressing it calls `rpc_explain`
   with the current report id and the chat's session id (as `rpc_ask` passes it), shows the same
   progress row the page uses for other requests with the text "Reading the report…", then shows
   the panel. While it runs the button is disabled; a second press does nothing.
2. **Also the first suggestion chip**: add "Explain this report" as the FIRST chip in the
   suggestions row only when `page.insights` is empty. It does the same as the button (it must NOT
   send the words through `rpc_ask`). Do this in the browser; do not edit `_suggestions`.
3. **Insights panel** at the top of the report document (under the notes, above the report
   content), shown when `page.insights.length`:
   - heading "What this report shows" with a small "AI" pill and a close (×) button that
     collapses the panel for this view only (it comes back when the page is opened again);
   - three groups in this order, each only when it has entries: "Main findings" (`finding`),
     "Unusual values" (`unusual`), "Worth checking" (`check`); each entry one list item;
   - a foot line: "Written by AI from the figures in this report. Every number comes from the
     report itself."
   - look: the premium PayAI look already in `report_page.scss` — white card, the 1.5px gradient
     rim used for AI answers (`linear-gradient(135deg,#b9abff,#8fdfd4)` via padding-box /
     border-box), radius 16px, Inter, existing colour tokens. Group headings small and bold;
     a different small icon or left dot colour per group. Text contrast at least 4.5:1.
     No horizontal overflow from 320 px to 1920 px. Long names must wrap.
   - accessibility: the panel is a `section` with `aria-label`; when insights arrive after a
     press, move focus to the heading (tabindex -1) and announce via the existing status region
     if there is one; the close button has an `aria-label`; visible keyboard focus.
4. **Typed request**: when the compose box (or the chat) gets back a payload with
   `explained: true`, show the panel and scroll it into view. The chat keeps a line
   "I have explained your report: <title>" with the same Open button as the "Your report is ready"
   line — the server already writes it with the same card, so reloading the chat must show it
   like a report line (check `chat_patch.js` `_loadHistory`; it should already work).
5. **Refused**: `ok: false` → show the messages as the page shows other refusals, and keep the
   report on screen (do not blank it). Today a refused line typed in "Changing this report" mode
   prints the message above the old report with no explanation; when a report is on screen,
   show the refusal in the `par-note` alert area of the page instead of as a loose chat line, if
   that is how other refusals in sheet mode already behave (`report.error`). Do not redesign this.
6. **Settings switch**: show `report_insights` next to `desk_enabled` wherever an administrator
   edits the AI connection. Label and help come from the field.
7. **Translations**: add every new user-visible string to `i18n/vi_VN.po` and `i18n/id_ID.po`
   with correct `#. module: pb_payai_reports`, `#. odoo-python` or `#. odoo-javascript`, and
   `#: code:` lines (copy the pattern of existing entries — an entry without them does not load).
   That includes the server strings added by the orchestrator: grep `report_store.py` and
   `report_config.py` for the new `_()` / `string=` / `help=` texts ("Explaining reports with AI
   is switched off…", "PayAI needs an AI connection…", "There are no figures…", "I could not
   explain this report…", "These figures were made for other companies…", "Please make or open a
   report first…", "I have explained your report: %s", "Explain this report", "Report explained",
   "Explain reports with AI" and its help). Vietnamese: natural, full. Indonesian: natural, simple.
8. **Tests**: extend `tests/report_page.test.mjs` (button calls `rpc_explain` with the right
   arguments; panel groups and order; empty insights → no panel; the chip appears only when there
   are no insights; `explained` payload from `rpc_ask` shows the panel; `ok:false` keeps the page)
   and `tests/test_static.py` (no `t-out`/`innerHTML` on insight text; PO entries present with
   their marker lines). Run `node --test pb_payai_reports/tests/report_page.test.mjs` and
   `python3 -m py_compile` on what you touch. You cannot run the Odoo tests (no database in the
   sandbox): say so.
9. **Version**: `pb_payai_reports/__manifest__.py` → `19.0.1.1.0`. Add any new view file to `data`.

## Owner's rules that bind every user-visible string

- Very easy English, short sentences, for someone new to payroll software.
- **The word "Odoo" must never appear in anything a user can see** (labels, help, messages,
  translations). Technical identifiers are not changed.
- No customer name, no internal code names (no "R6", "insights step") in the screen.
- Do not name the AI provider or model anywhere on screen.
- Payobook premium look: Inter, existing tokens, existing button and chip classes.

## Do not touch

- `reports/insights.py`, `models/report_planner.py`, `models/report_store.py`,
  `models/report_config.py`, `reports/wording.py`, `tests/test_insights.py` (orchestrator's).
  If you think one of them is wrong, say so in the report; do not edit.
- Any other module, except a one-line hook if item 6 truly needs it (report it).
- No new dependencies, no network calls, no new Python packages.

## Out of scope

Insights in the PDF / Excel / Word / slides files; insights on charts in the ordinary chat;
any change to what is sent to the AI.

## Report back (300 words or fewer)

Files changed; what you ran and the result; where the switch appears on screen (menu path and
label, so an administrator can find it); anything you could not do or are unsure about.
