# OPENROLE P8 — Follow-up: the owner's five answers

The programme closed with P7; the owner then answered five of the open
questions (2026-12-13, asked interactively). This phase builds exactly those.

Read first, fully: `OPENROLE_CLOSEOUT.md`, `OPENROLE_LEDGER.md` (R1–R16
binding, every OR row — especially OR1 dark shell, OR15 selection labels,
OR38 request mode, OR43), §1–2 of the P5, P6b and P7 reports, then
`OPENROLE_FACTS.md` §7.4 (what "ready" means for a place), §9.6 (send-in
checklist), §12 (the shell and its three consumers). Open the code before
changing it. Do not re-derive.

Work ONLY in `/Users/adity/Documents/GitHub/gitlocal-worktrees/openrole` (branch
`openrole`; start with `git fetch && git rebase origin/19.1`).

Modules: `pb_hiring` (19.0.2.39.0 → **19.0.2.40.0**), `pb_guided_studio`
(19.0.1.9.5 → next patch), `pb_learn` (lesson words — next patch). Test tag
`openrole_p8`. Tier `normal` unless you add a stored field.

**White label (R1):** the word "Odoo" never appears in anything a user can see
or receive. Technical identifiers and comments keep it.

**Not yours:** a separate translation task is handed to Codex
(`OPENROLE_TRANSLATION_CODEX_PROMPT.md`: raw selection labels, seeded names,
the rest of Indonesian). Do NOT do any of it. You add vi_VN + id_ID only for
the strings THIS phase adds or renames (R5).

## 1. Owner decisions to build

| # | Decision | Build |
|---|---|---|
| D1 | A team head's "Send the request" also starts the sign-off — one press | §2 |
| D2 | Closing a role stays talent-lead only | nothing to build; keep |
| D3 | Job boards you post to by hand count as ready on "Where it goes" | §3 |
| D4 | Rename "Non-tech" → **"Business roles"**, "Go-to-market" → **"Sales and marketing"** — English, Vietnamese, Indonesian, everywhere they show | §4 |
| D5 | Dark look for every guided set-up screen | §5 |
| D6 | The three ready-made stage templates already live get the usual interview settings | §6 |
| D7 | A team head still does not see what is left in the department's budget | nothing to build; keep |

## 2. D1 — one press for team heads

Today `send_request` reproduces the old wizard's end state (`request_state`
`writing`), and the team head then presses "Send it in" on the request's page
(`_request_send_in`). Now: after the existing work, `send_request` also sends
it in through the SAME seam the page's press uses (the verb behind "Send it in
myself" / the manager page — read which one a team head's press calls and its
gate; do not write `request_state` directly, R7), so the request leaves
`writing` exactly as that press would leave it (sent in → on its sign-off
route, or agreed at once where the company's route is "No approval needed").

- The request-mode checks must already demand everything the send-in checklist
  demands (`_missing_for_send_in`, FACTS §9.6) — compare the two lists; if the
  checklist wants something request mode does not ask (e.g. location), add it
  to the right step as required (plain label) rather than letting Send fail
  late. Test 2.
- If sending in is refused after the request was created, nothing may be left
  half-done: the whole call rolls back and the refusal shows on Check and send.
- Idempotent as before. The done card and the "WHAT HAPPENS NEXT" card now say
  the true thing ("Sent for sign-off to <who>" from the route's own words /
  "Agreed — no sign-off is needed for <company>").
- The old `create` verb and the request page's own "Send it in" press are
  unchanged (other doors still use them). The P6b parity test compares against
  `create` + the send-in press now — update it and say so.
- Lessons (`pb_learn`, source `docs/tutorial_poc/author/`, regenerated — read
  P7 report §1.1 for the exact procedure): the team-head lesson/step that
  teaches the second press now teaches one. EN + VI (+ ID where present).

## 3. D3 — hand-posted boards are ready

On step "Where it goes" a board / social channel is ready when it applies to
the role (company, country) and is active — a contact email or a checked board
link is no longer required. Its `does` line: "You post it yourself after
opening — the role's publishing reminds you." Nothing is sent, as today: at
Open it gets its publishing row as "not posted" (P5/P6 seam) and the done card
lists it "Still to do". Feed-only and discovery boards (the catalogue's
`feed` / `discovery` routes, e.g. Careerjet, Jooble, Google jobs) stay as they
are (they are not posted by hand) — say in the report how each catalogue route
is treated. `why_not` remains only for channels that are switched off for the
company or not available in the role's country. Update P5's tests that
asserted "not ready without an email" and list them.

## 4. D4 — the two kind names

The labels come from `SCORECARD_FAMILIES` / `ROLE_FAMILIES`
(`models/hiring_common.py`) — values `non_tech` and `gtm` stay; only the
LABELS change: "Business roles", "Sales and marketing". Follow every place the
label shows: kind tiles in the studio, stage-template kinds (Hiring set-up),
scorecards and the scorecard editor, the role page, seeds that embed the words
(scorecard seed NAMES such as "Non-tech …" are seeded data: rename a seeded
scorecard's name only where the row still has the seed's exact English name —
by `seed_key`; a post-migration, no stored-field change), lessons and the
helper's text if they name them (grep `Non-tech`, `Non tech`, `Go-to-market`,
`GTM` across the repo, user-visible strings only; list every hit and its
fate). Catalogues — keep them short and plain: vi "Khối nghiệp vụ" / "Kinh doanh và
tiếp thị"; id "Peran bisnis" / "Penjualan dan pemasaran" (check they do not clash
with words already used on these screens; adjust if they do and say so). Each
with the three selection `#: model:` lines per model that carries the
selection (OR15), msgid changed where the English changed (old entries
removed, not left as dead blocks).

## 5. D5 — dark look for guided screens (shell)

`pb_guided_studio` only; token-level, as OR1 describes: no screen may need its
own dark CSS.

- Give the shell a dark palette that follows the same switch the rest of the
  app uses (find how the app decides dark today — the theme's own attribute /
  class / media query that `pbhr-dark-tokens` and the other cockpits follow;
  do not introduce a second switch). All colours through `--pbgs-*` tokens:
  page, cards, rail, borders, text, muted text, inputs, choice tiles
  (`.pbgs-choice` is hard-coded white today — move it to a card token), the
  example card (`GsExample`: give it its own explicit dark-surface tokens so a
  consumer's palette cannot turn it pale), big number, switch rows, checklist,
  split bar, done card, the in-page question, focus rings, the saving
  indicator, skeletons. Indigo stays the accent; contrast AA for text.
- Additive (R14): with the app light, every guided screen renders pixel-for-
  pixel as before (compare screenshots before/after at 1440 for one step of
  each consumer).
- Then remove P1's light-pinning from the Open a role screen (OR1) and fix any
  `pbor-` colour that was written assuming a light page (use tokens). Check
  the other consumers the same way and fix THEIR hard-coded colours only where
  they break in dark (additive edits in `pb_leave_setup`, `pb_new_hire`,
  Workforce setup, the Leave set-up page, Updates flow if it uses the shell —
  list consumers by grepping `useGuidedStudio`; bump and release each module
  you touch).
- Walk every consumer in dark AND light, every step of Open a role (three
  modes), 1440 and 390. No bare Sass `min()`/`max()` (LP13).

## 6. D6 — the usual interview settings on live starter templates

A post-migration in `pb_hiring`: for each company's starter template made by
`_ensure_starters` (find them by the starter's seed mark / exact starter name
+ kind, as P2 recorded) that has NO interview-plan rows at all and whose stage
set still equals the starter's — add `STARTER_PLANS` (P3) for its round
stages. Never touch a template that has any plan row, a changed stage set, a
changed name, or is archived. Existing roles are not changed. Report rows
added per database (read-only SQL after release).

## 7. Numbered tests (`tests/test_role_studio_p8.py`, tag `openrole_p8`)

1. Team head `send_request` → request is sent in on its route (state as the
   "Send it in" press leaves it); where the route is "No approval needed" →
   agreed; second call changes nothing.
2. Every item of `_missing_for_send_in` is asked and required by request mode;
   with one missing, `send_request` is refused on its step and NO role exists.
3. A refusal inside send-in rolls the whole call back (patch the seam).
4. The old `create` verb and the page's send-in press behave as before.
5. A board with no contact email that applies to the role is `ready`, can be
   planned, gets a "not posted" publishing row at Open, sends no mail.
6. A board switched off for the company, or not in the role's country, is
   still not ready with its plain `why_not`; feed / discovery routes as §3.
7. Kind labels: `_description_selection` gives the new English words and the
   vi / id words for `non_tech` and `gtm` on every model that has the
   selection; values unchanged; a seeded scorecard still named as the seed is
   renamed, a company-renamed one is not.
8. Static: no user-visible "Non-tech" / "Go-to-market" left in `pb_hiring`,
   `pb_learn` content, the helper text (allow technical ids and migrations);
   catalogues carry the new msgids with their model lines and no dead old
   blocks.
9. Starter plan migration: fills an untouched starter; skips one with a plan
   row, one with a changed stage set, a renamed one, an archived one; running
   it twice adds nothing.
10. Shell static (in `pb_guided_studio`): `.pbgs-choice` no longer sets a
    literal white; the dark block defines every token the light block
    defines; no bare `min()`/`max()`.
11. Open a role static: the light-pinning is gone; no literal colours in
    `role_studio.scss` outside tokens.
12. All `openrole_p1`…`p7` and `openrole_p6b` pass (list every assertion
    changed for D1 and D3).

Also run: the `pb_guided_studio`, `pb_leave_setup`, `pb_new_hire` suites and
every other consumer you touched, `pb_learn` (content + anchor lints),
`recruit_p1`, `recruit_p3`, `recruit_p7`, `rfit_f1`–`f4`, and whole-suite
old-vs-new on the same copy for every module changed (the known pre-existing
failures are named in `OPENROLE_CLOSEOUT.md`).

## 8. Verify, release, report

Browser walk: D1 as a DEMO team head on the local copy (send → request page
shows it sent for sign-off; the route's approver got ONE notice); D3 an
Indonesia and a Vietnam role; D4 every place the two names show, en/vi/id; D5
as §5 (this is the widest change — every guided screen, both looks); D6 a new
role from an untouched starter shows the plan on step 5. Console clean. The
changed lesson to its quiz in EN and VI.

Clone etiquette (OR14). Rebase, push `19.1`, PENDING row (say "about 8 minutes
down — shared guided screen"), release with `tools/release.sh` (all modules
changed) taking every other ready row with no hold. Live check on
payobook.com as the demo recruiter and demo team head: look, in dark and
light; send, open, close, publish NOTHING. Nothing by hand on rize or sudima.
Sydney window: Mon–Fri 1:00 am–12:59 pm and all weekend; outside it STOP
before the release and report the rest as done. **Do not release if anything
failed.**

Report `OPENROLE_P8_REPORT.md` (P1's headings + the D4 hit table, the D5
consumer table, D6 counts ×5). Update `OPENROLE_CLOSEOUT.md` (what is live,
questions answered removed from the open list, "light-only" limit removed),
the ledger (gotchas, phase-log row — Codex waits for this row), the programme
file's phase table. Commit trailer: your own truthful model attribution.

Final message: report path; "N of M" per tag/suite + baseline; released?
versions ×5 per module; deviations with reasons; owner decisions needed.
