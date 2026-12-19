# RFIT F2 — the Countries card (handover for the implementing agent)

Read first, fully: `docs/handovers/recruit/RFIT_LEDGER.md` (binding rules, rulings —
RF-D12 is this phase; the F1 phase-log entry and gotchas RF1… tell you what F1 left),
then the gotcha sections of `RECRUIT_LEDGER.md`. Work ONLY in
`/Users/adity/Documents/GitHub/gitlocal-worktrees/recruit2` (branch `recruit2`).

Module: `pb_hiring` 19.0.2.24.0 → **19.0.2.25.0**. Paths are relative to `pb_hiring/`.
Line numbers were read on `origin/19.1` @ 4eb26dfac BEFORE F1; F1 moved some — find the
symbol, trust the fact.

## Why

Rize hires in four countries (India, Vietnam, Indonesia, Singapore). Today the per-country
facts live in five places a Talent lead cannot find: a raw "Hiring rules" list (recruiter,
Talent lead, cover stand-in), a company-wide budget list, an admin-only "Country offer
setup" form (signer, letter), the retention card, and stage presets. None is filled on
rize, which is why five acceptance rows read "Not ready". One card fixes the lot and
makes the client self-serve: **Hiring set-up › Countries**.

Owner decisions that bind this phase: offer signing stays DocuSign-or-upload (no
built-in signing); we build the per-country signer so it works the day Rize connects
DocuSign.

## Scope

### 1. Data (extend `pb.hiring.country.rule`, `models/country_rule.py:27-100`,
cover fields in `models/cover_routing.py:8-20`)

Existing: `company_id`, `country_id` (empty = the company's fallback row),
`recruiter_id` (required), `recruiter_manager_id`, `ta_lead_id`, `cover_hr_fallback_id`,
`ta_absent_from/until`, `active`, `note`; unique (company, country); one fallback.

Add:
- `budget_user_ids` M2M res.users ("Told when a request is over budget").
- `signer_id` M2O res.users ("Signs offers for the company").
- `stage_preset_id` M2O `pb.hiring.stage.preset` (optional; `models/board_p1.py:68`,
  `_match(company, department, country)` at 116).
- `tz` Selection of timezones ("Office time zone"), default by country:
  IN Asia/Kolkata, VN Asia/Ho_Chi_Minh, ID Asia/Jakarta, SG Asia/Singapore.
- Retention is NOT duplicated: the card reads/writes the existing
  `pb.hiring.retention.rule` row for the same (company, country)
  (`models/privacy_p4.py:228-294`, `_months_for` 266-272).
- `recruiter_id` stays required at the model level.

Wire the new fields into behaviour:
- **Budget** (`_budget_people`, requests_p3.py; F1 made it company list ∪ manager's
  manager): add the role-country rule's `budget_user_ids`. The company list stays as the
  all-countries list.
- **Signer**: when an offer is drafted (`draft_for`) and when its role/country is known,
  default `pb_company_signer_id` (`models/esign.py:18`) from the country rule's
  `signer_id` unless a cost profile already set one (`models/offer_cost.py:66-67` keeps
  precedence when a profile is applied). `_sign_recipients` (esign.py:37-45) is
  unchanged. The offer panel shows "Signs for the company: <name>" (or "nobody set —
  the candidate signs alone") with a link to the Countries card for a Talent lead.
- **Stage set**: a new role whose country rule has `stage_preset_id` starts with that
  preset; otherwise `_match` as today. Existing roles are not touched.
- **Time zone**: interview times in emails to candidates of a role use the role
  country's `tz` when the candidate has none (find where the candidate email renders the
  time — `models/comms_p8.py` / `models/interview.py` — and apply; internal users keep
  their own). Scheduling dialog shows a one-line helper "10:00 your time · 09:30 in
  India" when the role's country tz differs from the user's.

### 2. Readiness (pure function, one place)

`pb.hiring.country.rule._readiness(self)` → list of `{key, ok, label, hint}` for:
recruiter, Talent lead, cover stand-in (`cover_hr_fallback_id`), budget contact (rule or
company list non-empty), offer signer, keep-data period (a retention rule row exists for
the country — the 12-month company fallback counts as "using the company default",
amber not red), stage set (preset chosen or "Standard"; always ok), and three
connection facts read-only from `pb.hiring.connection` (`models/connections.py:52-83`,
`_for_company`, `_ready()`): calendar (google/microsoft), e-signature (docusign), email
sending (an active `ir.mail_server` exists). Connection items are informational
("Rize IT") and never make a country red. Status per country: `ready` (all people +
signer set), `almost` (1–2 missing), `todo`.

### 3. The card (clone the "Before they join" set-up card end to end:
payload/card `models/facade_p6.py:574-592`, verbs 594-660, JS
`static/src/js/hiring_p6.js:443-489`, XML `static/src/xml/hiring_p6.xml:348-380`
included at `static/src/xml/hiring_setup.xml:148`, SCSS
`static/src/scss/hiring_p6.scss:174-190`, assets `__manifest__.py:277-327`; card list
`models/board_p1.py:1016-1034`)

- New files: `models/facade_f2.py`, `static/src/js/hiring_f2.js`,
  `static/src/xml/hiring_f2.xml`, `static/src/scss/hiring_f2.scss`.
- Card key `countries`, title **"Countries"**, sub-line "Who looks after hiring in each
  country", placed FIRST in the card list (before "Hiring connections"), with a count
  chip "3 of 4 ready".
- Body: one row per country rule (flag + country name, status mark, the recruiter and
  Talent lead as avatars), expanding in place to the editor — **one decision per line,
  few words** (owner's standing form rule):
  Recruiter · Talent lead · Stands in when the Talent lead is away (+ optional away
  dates) · Told when over budget · Signs offers · Keep candidate data for [n] months ·
  Stage set · Office time zone. Each line is a people-picker (internal users of the
  company, search by name) or a small select; saves on change with an Undo toast (the
  set-up screen's existing pattern, `hiring_setup.js` `call(verb, …)` :74). Missing items
  show as quiet amber lines "Not set — <consequence in six words>", e.g. "Not set —
  cover requests cannot be approved".
- "Add a country" (searchable country list; pre-selects the company's payroll
  countries) and an "All other countries" row (the fallback rule) pinned last.
  Removing a country archives the rule (Undo).
- A one-line footer per country for the three connection facts with a link to
  "Hiring connections".
- Empty state (no rules): "No country has a hiring team yet" + button "Set up
  <company country>".
- Verbs (all `_require_write()` = Talent lead / Head of hiring):
  `get_countries`, `_act_country_add`, `_act_country_save` (field, value, returns
  `before` for Undo), `_act_country_remove`, `_act_country_restore`.
- The old doors ("Hiring rules" buttons `static/src/xml/hiring_board.xml:66,148`,
  palette `static/src/js/hiring_palette.js:150-155,310-318`, "Cover approvers" in
  `static/src/xml/hiring_connections.xml:22`) now open the Countries card. The raw list
  action stays for system admins only.
- The cover error `cover_routing.py:45-46` ("Set the TA Lead and Head of HR fallback in
  Hiring rules…") becomes "Nobody is set to approve cover for <country>. A Talent lead
  can set this in Hiring set-up › Countries."
- The F1 "No recruiter yet" chip links here for a Talent lead.

### 4. Who sees what — a recommended set (REC-008)

Facts: `pb.hiring.visibility.policy` (`models/visibility_policy.py:7-93`), one row per
(stage, audience manager|panel|group) with part ticks (profile, cv, portfolio,
assignment, attachments, answers, scorecards, expected_pay); no rows = only explicit
shares apply; edited from a raw list behind Hiring connections
(`views/connections_views.xml:18-21`, `static/src/xml/hiring_connections.xml:21`).

Build: verb `_act_visibility_recommended` (+ Undo) that creates, for the user's
company, rows only where none exist:
- Hiring manager audience, stages `panel_review` (Hiring manager review) through
  `post_offer`: profile, CV, portfolio, assignment, answers, scorecards, expected pay.
- Panel audience, stages `assignment`, `discussion_1/2/3`, `reference`: profile, CV,
  portfolio, assignment, answers. No expected pay, no other people's scorecards.
- Nothing for the résumé bank (it is hiring-team only already).
Add a set-up card **"Who sees what"** (after Countries) that shows the matrix read-only
as a compact grid (rows = stages in board order, two columns Manager / Panel, small
part icons) with two actions: "Use the recommended set" (when empty) and "Change" (opens
the existing list). Keep it small; a full matrix editor is out of scope.

### 5. rize seed (migration `migrations/19.0.2.25.0/post-10_rfit_f2.py`,
`if cr.dbname == 'rize'` only, idempotent, company 1 "Rize Farms")

- Country rules for IN, VN, ID, SG: recruiter and Talent lead = the user with login
  `debalina@rize.farm` (the only hiring user; skip the whole seed and log if absent).
  Signer, budget contact and cover stand-in are left EMPTY on purpose (they show as
  "Not set" for Rize to fill). tz per country as above.
- No retention rows (company default 12 months stays; shows amber).
- Apply the recommended "Who sees what" set.
- No change on any other database.

## Binding non-goals

No built-in signing. No change to DocuSign code beyond the signer default. No job-board
or calendar connector work. No internal-email changes (F3). No change to what F1
shipped except the two hook points named (budget people, cover error text, chip link).
Do not delete or rewrite existing country rules, presets, policies or retention rows on
any database.

## Tests (new `tests/test_rfit_f2.py`, tag `rfit_f2`; fixtures from
`tests/test_requests_p3.py:20-95` `P3Case` and `tests/test_offer.py:44` `OfferCase`)

1. `get_countries` returns one row per rule with readiness; a rule with everything set is
   `ready`; missing signer + stand-in is `almost`; nothing set but recruiter is `todo`.
2. `_act_country_save` each field → stored, returns `before`; Undo restores.
3. Recruiter (not Talent lead) cannot save; hiring manager cannot read the card payload.
4. A user from another company cannot be picked (refused with a sentence).
5. Add a second rule for the same country → refused plainly; fallback row unique.
6. Remove → archived; restore → back; a role already assigned keeps its recruiter.
7. Over-budget request in country A tells A's budget people + company list + manager's
   manager, not B's.
8. Offer drafted for a role in country A → signer defaulted from A's rule;
   `_sign_recipients` has two signers in order; no rule signer → candidate only.
9. A cost profile with its own signer still wins when applied.
10. New role in a country with a stage preset starts with that preset's stages.
11. Keep-data months saved from the card create/update the retention rule and
    `_months_for` returns it.
12. Cover request with no stand-in/lead → the new sentence; with them set → resolves
    (existing behaviour).
13. Candidate interview email shows the time in the role country's time zone.
14. `_act_visibility_recommended` creates the rows once (second call creates none); a
    hiring manager then sees CV + expected pay at Hiring manager review; a panellist
    sees no expected pay; Undo removes exactly what it created.
15. Migration on a rize copy: four rules, Debalina on each, policies seeded; second run
    changes nothing. On a non-rize database name: no rows.

Run the whole pb_hiring suite; report totals against F1's baseline.

## Rehearsal, release, verify

Same recipe as F1 (throw-away restore of rize, own addons path, crons and mail off,
**drop it afterwards**). Release: rebase on origin/19.1, then
`WHO=ClaudeRFIT tools/release.sh risky pb_hiring pb_hiring`.

Verify in Chrome on payobook.com (demo logins from the parent session; light and dark;
console clean; also at 1280 px wide):
- V1 Hiring set-up shows "Countries" first with a count chip; open it; add Vietnam; set
  every line; the mark turns green; Undo one line.
- V2 "Who sees what" shows the grid; "Use the recommended set" fills it.
- V3 Draft an offer on a demo role in that country → "Signs for the company" shows the
  name.
On rize, by SQL/RPC only: four country rules exist for company 1; version 19.0.2.25.0
on all five DBs.

## Report back (final message)

1. Each scope item 1–5: done / partial / not done + commit hash.
2. Tests 1–15 pass/fail; suite totals vs F1 baseline; existing tests changed and why.
3. Release RESULT line, versions, down time; clone dropped.
4. V1–V3 results; console.
5. Design-bar self-score (hero moment, zero dead-ends, plain words, keyboard) with what
   is weakest.
6. Deviations; strings you were unsure of.
7. New gotchas (appended to RFIT_LEDGER as RF…) and what F3/F4 need to know (verbs,
   payload keys, card keys).

---

## Addendum 2026-12-01 (after the F1 report) — binding, part of scope

F1 is live (pb_hiring 19.0.2.24.0, all five DBs). Read RF1–RF9 in RFIT_LEDGER. In
particular: the lock bypass is the server-only context variable `lock_skipped()` (never
a context key); referrals need a final job description (RF9) — fixtures must make one.

### 6. Three F1 leftovers to close in this phase

a. **Move referral credit — give it a button.** The verb `referral_credit` exists and is
   tested but has no screen control. On the candidate drawer's source line, when the
   candidate has more than one referral claim and the user is a Talent lead, show
   "Change who gets the credit" → a small sheet listing the claims (who, when), pick
   one, reason required, Save with Undo. Recruiters see the line read-only.
b. **Interview steps when sending a request in from the app.** Send-in now needs at
   least one interview step. When the in-app send-in is refused for that reason, the
   refusal must carry a one-click way forward: an inline "Add interview steps" control
   on the role's Details tab (the same three "what each discussion is about" inputs the
   emailed page has, saved through `_save_focus`), focused automatically. No dead-end.
c. **Stale "Outcome to log" chip.** After the "How did the interview go?" dialog records
   a result and re-runs the move, the card can still show "Outcome to log" until a
   reload. Make the dialog's success path refresh that card's data before the toast.

Tests 16–18: (16) credit sheet verb path as a Talent lead moves credit with a reason and
is refused for a recruiter; (17) the Details-tab steps control saves steps and send-in
then passes; (18) a JS-free server check that the move answer after a recorded outcome
carries the refreshed card facts (no pending-outcome flag).

Verify V4 in Chrome: drag a demo candidate with a past interview, answer in the dialog,
and confirm the card shows no "Outcome to log" without reloading.

Suite baseline to compare against (new code, rize copy): 19 failed + 1 error
pre-existing, of 562.
