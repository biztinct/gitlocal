# HELPVIDEOS N2 + N3 — PayAI offers the matching video; Learn lessons link to videos

Worker brief. Stands alone. Work only in this worktree (branch `helpvideos-next`, based on `origin/19.1`).
**Do not commit, push, deploy, or touch any server.** You cannot reach the practice app or database: the
orchestrator runs upgrades, Odoo tests and browser checks and sends failures back. Run every offline test you can.

## Standing rules

- **White-label: the word "Odoo" must never appear in anything a user can see or hear** (labels, tooltips,
  messages, translations, captions). Technical identifiers (`from odoo import`, module names) stay as they are.
- User-facing words: very easy English, short. Vietnamese for every new string. Indonesian for every new string
  on employee pages (`/my…`); back-office drawer strings follow the drawer's existing en/vi pairs.
- No customer names, no passwords, no absolute local paths in files.
- Follow the existing Payobook look: reuse existing chip / button classes, Inter, tokens. No new colours.
- Never hand-edit generated files: `pb_help_videos/data/catalog.json` comes from
  `tools/help-video/export-catalog.js`; `pb_learn/static/content/learn_content.json` comes from
  `docs/tutorial_poc/author/data.js` via `gen_learn_data.py`. Avoid touching Learn content at all (see N3).
- `pb_help_videos` depends on `pb_learn`; `pb_learn` must NOT import or depend on `pb_help_videos`.
- In `pb_learn` JS template strings never put a literal space right after `}` (minifier trap; use `${SP}`).
- Bump the manifest version of every module you change (patch level) and note it in the report.

## What exists (verified 30 Dec, pb_help_videos 19.0.1.2.2)

- 24 videos: 20 employee (`role: employee`, `pages`), 4 office (`role: office`, `screen`, `access`).
  Office keys: `office.run-a-pay-run`, `office.add-an-employee`, `office.approve-leave`, `office.close-the-time`.
- `pb.help.videos._guides(user, text=None, screen=None, role=None)` (videos.py ~277): access-checked list of
  described rows; `text` matching is done by `_matches_text` (~262) over the row's `phrases`.
  Described row: `{key, role, group, title, phrases, seconds, lang, page_lang, voices, captions, src, open}`.
- Employee pages: `static/src/videos.js` (Interaction on `.pbhv-hint`); the player and directory are drawn on
  every `/my` page when the person has any video (`views/videos.xml`, `page_help`). A URL hash `#<key>` opens a
  video in place through `hashchange`; there is no open-by-key hook for a click.
- Back office: `useService("pb_help_videos").open(key)` → Dialog player; `office_guides()` public RPC.
- Back-office chat: drawer `pb_learn/static/src/coach/coach.js`; router
  `learn.helper.route(text, screen_key, lang, session_id)` (`pb_learn/models/learn_helper.py` ~1020, layered by
  `_inherit` in `pb_payroll_ai_insights` and `pb_payai_actions`); result may carry
  `extra_chips: [{label:{en,vi}, route, key?|text?, primary?}]`, drawn by `_chipsHTML` (~3360) and run by
  `_runChip` (~1288). `howto_kind(text)` (learn_helper.py ~224) detects how-to questions (en, vi).
  Known gaps: `extra_chips` is ignored on `miss`, `note`, `choose`, `explain`, `practice` turns, and the
  guide-only stream (`_fallbackDispatch`, coach.js ~1760, people without the PayAI group) drops them.
  `pb_learn/tests/test_coach.py` test_08 pins every `data-act="c-…"` to `COACH_ACTIONS`.
- Employee "Ask PayAI" is a server-rendered page: `pb_me_payai/controllers/portal.py` `/my/ask-policy`
  (GET/POST), answer dict `{state, answer, sources, question}`, template `views/portal_templates.xml`
  `portal_ask_policy`. `pb_me_payai` does not depend on `pb_help_videos`.
- Learn outline: `_outlineBody()` in `pb_learn/static/src/journey/journey.js` (~905), beside "Full lesson".
  `office.js` already adds a "Help videos" tab through `LEARN_LENSES` — the same direction of patching applies.

Line numbers are hints; read the code.

## N2a — a better matcher (shared, in pb_help_videos)

Today's `_matches_text` fails on plain questions (ran 30 Dec):

| Question | Today | Wanted |
|---|---|---|
| How do I ask for time off? | none | leave.ask-for-days-off |
| How do I see my payslip? | none | pay.open-your-payslip |
| How do I run payroll? / run a pay run | none | office.run-a-pay-run |
| How do I close / lock the week? | none | office.close-the-time |
| What is the holiday policy? | leave.ask-for-days-off (wrong) | none, or leave.holidays-and-who-is-away at most |
| How do I approve leave? | office.approve-leave | same |

Build one scoring matcher, e.g. `pb.help.videos._offer(user, text, role=None, screen=None, limit=2)`:

- Returns at most `limit` described rows, best first, **only from `_guides`** (so access, installed pages and
  missing recordings are always respected). Never return a row the caller could not open.
- Works for English, Vietnamese and Indonesian questions (titles + phrases of all three languages, accent-folded
  for Vietnamese, plus a small synonym table kept in python: time off / leave / day off / holiday / vacation / nghỉ
  phép / cuti; payslip / pay slip / salary slip / phiếu lương / slip gaji; payroll / pay run / run pay; clock in /
  punch / chấm công / absen; overtime / OT / tăng ca / lembur; and so on for each of the 24 videos).
- Precision before recall: a wrong video is worse than no video. Require a clear lead over the runner-up or
  return both when they are siblings (same group). A question that is not about doing something on a screen
  ("what is the holiday policy", "why is my tax higher") returns nothing unless a video is plainly about it
  (pay.understand-your-payslip, pay.see-your-tax may answer "what is…/why…" about a payslip or tax — judge by score).
- When `screen` is given and a video belongs to that screen, a how-to question with no better match may return it.
- Keep the directory search on `/my/help-videos` working as it does (it may use the new scorer if results are a
  superset in sensible order; otherwise leave `_matches_text` for it).
- Add an offline test corpus (at least 60 lines across en/vi/id, positive and negative, including every row of the
  table above and at least one question for each of the 24 keys) to the offline tests in
  `pb_help_videos/tests/` so it runs without the app.

## N2b — back-office drawer offers the video

When a person types a question in the helper drawer and `_offer` (role office… but see next line) finds a video
they may open, show a chip under the answer: play icon + **"Watch: <video title> · <length>"** (length as
"1 min 41 s" / "45 s"; Vietnamese pair too). Pressing it plays the video in the existing Dialog over the drawer.

- Back-office people who are also linked employees may be offered employee videos only if the Dialog player can
  play them for that person; if not, offer office videos only. Say which you did.
- Must appear on every kind of turn where an answer is shown: guide answers, PayAI (AI) answers, and also on
  `miss` turns ("I could not find that" + the video chip is a good answer). Must also appear in the guide-only
  stream for people without the PayAI group.
- Choose the hook that is robust to module load order. Two acceptable designs; pick one and explain:
  (1) server: an override of `learn.helper.route` placed where it is guaranteed to wrap the outermost result
  (mind early returns in `pb_payroll_ai_insights`), adding `{label, route:'video', key}` chips; plus the client
  branches. (2) client: `pb_help_videos` patches the drawer so that, after a question is sent, it asks a new
  public, access-checked RPC `pb.help.videos.offer(text, screen)` and appends the chip to that turn.
  All video-specific JS belongs in `pb_help_videos` assets where possible; if `pb_learn` needs a small generic
  seam (e.g. a registry of extra chip routes, like `LEARN_LENSES`), add the seam there, generic, with a test.
- Known wrong answer to fix on the way: "How do I approve leave?" routes to the guide intent `approve`, which is
  about approving a pay run. At minimum the video chip must be the leave video. If a small, safe router fix makes
  the text answer right too, do it and add corpus lines; if not, report it.
- Paths that bypass the router (an open PayAI Desk record, PayAI reports questions, the full-page chat): leave
  them alone; list them in the report as not covered.
- Chips are not saved with history; that is accepted.
- No new AI calls. No video data goes into any AI prompt.
- Stacking/keyboard: the Dialog opens above the drawer, Escape closes only the Dialog, focus returns to the chip.

## N2c — employee "Ask PayAI" page offers the video

On `/my/ask-policy`, after a question is posted, show up to two matching videos in a small "Show me how" block
under the result, for every result state that shows the question back (`answered`, `not_found`, `failed`,
`limit_person`, `limit_company`). Each is a button "Watch: <title> · <length>" that plays in place with the
page's existing player (add a delegated `[data-pbhv-open="<key>"]` click hook in `videos.js`; a second press on
the same video must work; return focus to the pressed button on close; do not force captions on unless the
person's saved choice says so).

- `pb_me_payai` must keep working without `pb_help_videos` installed: soft check
  (`'pb.help.videos' in request.env`) in the controller; the template block is only drawn when videos exist.
  If a QWeb inherit from `pb_help_videos` is cleaner than editing `pb_me_payai`, do that instead (then
  `pb_help_videos` must not hard-depend on `pb_me_payai`; use the existing pattern in the repo for optional
  inherits, or put the block in `pb_me_payai` with the soft check). Explain the choice.
- The question is matched as typed (before any scrubbing is fine; it never leaves the server for this purpose).
- en / vi / id strings; `pb_me_payai/tests/test_static.py` requires every page term translated — keep it green.
- Also add the same `data-pbhv-open` hook anywhere else it is free to use; do not add new entry points beyond this.

## N3 — Learn lessons link to the video

In the Learn lesson outline (journey `_outlineBody`), beside "Full lesson", show **"Watch the video · <length>"**
when the station has a matching video the person may open. Pressing it plays the Dialog player.

- Mapping lives on the video side, not in Learn content: add an optional `learn: ["<station key>", …]` to the
  four office rows in the exporter source (`tools/help-video/export-catalog.js` and its inputs), regenerate
  `catalog.json`, update the pinned tests. Mapping: `office.run-a-pay-run` → `runpayroll`, `payruns`;
  `office.close-the-time` → `wfclose`; `office.approve-leave` → `wftime`; `office.add-an-employee` →
  `employees` (verify each station key exists; if one does not fit when you read the station, leave it out and say so).
- `office_guides()` (or a sibling) exposes the mapping only for rows the person may open; `pb_help_videos`
  patches the journey from its own assets (a generic seam in `pb_learn` is fine, with a node test).
- If cheap, show the same link in the Learn library row for those stations; otherwise skip and say so.
- No button, no gap, no error when there is no video, no access, or `pb_help_videos` is absent.

## Tests you must add or keep green (offline)

- `python3 -B pb_help_videos/tests/office_offline.py`
- `node --test pb_help_videos/tests/*.cjs tools/help-video/test/export.js`
- `python3 pb_payai_actions/tests/offline/test_onechat_oc1.py`
- `node pb_payai_actions/tests/js/onechat_oc2.test.mjs` (and `oc3`, `rich`), `pb_learn/tests/js/*.test.mjs`
- `python3 -B -m unittest tools/tests/test_backoffice_review.py` if you touch anything it covers
- New: matcher corpus test; a node test for the chip/seam; Odoo tests (which the orchestrator will run) for
  `offer` access (employee cannot get office rows; office person without the menu gets none; portal user calling
  the public RPC gets only their own), for the ask-policy block (with and without videos), and for the Learn mapping.
- Python must compile; XML must parse; `.po` files must parse (msgfmt-style check script in the repo if present).

## Report

Write `docs/handovers/helpvideos/N2_N3_PAYAI_LEARN_REPORT.md`: what you built, design choices and why, files
changed, versions bumped, every test run with its real result, what is not covered, anything you could not verify
without the app (list exact screens and steps for the orchestrator's browser check), and any screen fault you
noticed but did not fix.
