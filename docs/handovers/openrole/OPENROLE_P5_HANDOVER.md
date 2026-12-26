# OPENROLE P5 — Where it goes (step 8) and "After the offer" (card on step 9)

Read first, fully: `OPENROLE_PROGRAM.md`, `OPENROLE_LEDGER.md` (R1–R16 binding,
every OR row), §1–2 of the P1–P4 reports (as-built names: facade
`pb.hiring.role.studio`, `_gate`, `_shape_gate`, `_checks`, `open()` and its
order of work, the queued save pattern, the words file, the static test), then
`OPENROLE_FACTS.md` §7 (all), §8 (all), §9.6, §11, §15, §16. FACTS line numbers
were read on `a52631b55` — open the code before changing it. Do not re-derive.

Work ONLY in `/Users/adity/Documents/GitHub/gitlocal-worktrees/openrole` (branch
`openrole`; start with `git fetch && git rebase origin/19.1`). Mock-up
(read-only, never copy into the repo):
`/Users/adity/Documents/GitHub/gitlocal/docs/design/open-role-studio-poc.html`,
steps 8–10.

Module `pb_hiring` → next minor version (P4's + 0.1.0; pin "at least" in the
static test, OR11). Test tag `openrole_p5`. Tier `risky` (one stored relation).

**White label (R1):** the word "Odoo" never appears in anything a user can see
or receive. Technical identifiers and comments keep it.

## 1. Scope

1. **Step 8 "Where it goes"** (last step of "From the kind of role", after
   `form`): choose the places this role will be seen. The choice is a PLAN kept
   on the draft; it is acted on when the role is opened.
2. **Open and publish**: when the plan includes the careers page, the final
   button reads "Open and publish" and does both.
3. **"After the offer"** read-only card on step `check` (DR1): which letter,
   who signs, which checks, which documents, the pre-joining list.
4. Done card: the places that still need a press, with one door to each.
5. Check rows, side cards, rail status, en + vi_VN + id_ID, tests, walk, release.

With this phase the rail has all nine steps (DR1).

## 2. Binding non-goals

- No change to `publish_for`, the publish panel, tracked links, the board
  catalogue, API listings, the pack emails, agencies' portal, referrals.
- **Nothing is sent to an outside job board from the studio.** No pack email,
  no API listing, no agency invitation is triggered by Open. Those stay
  explicit presses on the role's own publishing panel (the done card points
  there).
- No set-up of channels or connections here; no engineer-facing words or links
  (connection, API, feed, token, environment) on this step. A place that is not
  ready shows one plain line.
- Nothing in "After the offer" becomes editable per role (FACTS §8: none of it
  is stored on the role). Read-only + a link to where it is set, for the talent
  lead only.
- No dark studio (OR1). No lessons (DR8). Studio still edits only `setup` roles.

## 3. Data

`pb.hiring.requisition.pb_plan_channel_ids` — Many2many `pb.hiring.channel`,
own relation table `pb_hiring_role_plan_channel_rel`, string "Places planned",
`copy=False`. Meaning only while the role is being set up; never read by the
board or the publish panel.

`pb_plan_set` Boolean (`copy=False`, default False): True once the person has
saved step 8 — until then the plan shown is the usual one (§4.1) and Open uses
the usual one. (This is how "Open with the usual set-up" publishes without the
person ever visiting step 8.)

## 4. Server (`models/role_studio.py`)

### 4.1 Block (`load()`; `blank()` carries the usual plan for reading)

```
places: {
  rows: [{channel_id, name, kind, kind_line,
          ready: bool, why_not: str,          # one plain sentence when not ready
          on: bool,                           # in the plan
          locked: bool, locked_why: str,      # e.g. quiet replacement
          does: str}],                        # the true sentence of what Open does for it
  ready_n, planned_n, confidential: bool,
  agencies: {chosen: [{id, name}], all: [{id, name}]},   # only when an agency channel applies
  can_setup: bool (= _can_write())
}
```

- Rows = the company's channels that apply to this role (`channel._applies_to(req)`),
  ordered: ready first (careers, referral, then boards/social that are ready),
  then not ready. Never list a channel that does not apply to the role's country.
- **Ready** (reuse the existing meanings, FACTS §7.4 — do not invent new ones):
  careers → the careers page exists for the company (always, unless the role is
  confidential); referral → always (it opens only once the advert is final —
  say so in `does`); agency → at least one agency exists to choose from;
  board/social → what the catalogue/panel already calls ready for that channel
  (`can_send`, or the API connection's `_ready()`; read `_p7_row_payload`,
  `job_boards.py` override and `board_catalogue.py` status and reuse their
  helpers — a role in set-up has no job yet, so call only the parts that do
  not need one; if a helper needs a job, factor the job-free part out without
  changing its result).
- `why_not`: plain words by case — "Not set up for <company> yet" / "Not
  available in <country>". Never the catalogue's engineer strings.
- **Usual plan** (when `pb_plan_set` is False): careers + referral, each only if
  it applies and is not locked. Confidential role (`role_type ==
  'sensitive_replacement'` / the model's own confidential test — read
  `publish_for`'s check and use the same one): every advertising row locked
  with "A quiet replacement is never advertised"; plan empty.
- `does` per kind: careers "Goes on your careers page when you open the role";
  referral "Staff can refer people once the advert is in use"; board/social
  "You post it from the role's page after opening — nothing is sent now";
  agency "Chosen agencies can be invited from the role's page".

### 4.2 Verbs

| Method | Detail |
|---|---|
| `places_save(role_id, channel_ids, agency_ids=None)` | gate: `_gate()` + role access + company + `_require_recruit(req)` + role in `setup` (the rule publishing has today). Keeps only channels that apply, are ready and are not locked; writes `pb_plan_channel_ids` (6,0) and `pb_plan_set=True`. `agency_ids` (when given, and only when an agency channel is in the plan) → written to `agency_vendor_ids` through the SAME seam `p7_agency_add` / `p7_agency_remove` use (no invitation is sent — verify by reading those verbs; if adding an agency there sends anything, do not use it and store nothing for agencies: show the agency row as "choose agencies from the role's page after opening" instead, and say so in the report). Returns the block. |
| `places_reset(role_id)` | back to the usual plan (`pb_plan_set=False`, relation cleared). |
| `after_offer(role_id=False, vals=None)` | gate `_gate()`; saves nothing. For the role (or company + country from vals): `{letter: {name}|False, signer: {name}|False, checks: {n, required_n, names[≤5]}, documents: {n, names[≤5], when_label}, prejoin: {n, names[≤5]}, sign: {ready: bool}, links: {...} only for _can_write()}`. Read each with the product's own chooser so it cannot disagree with what happens later: letter = the logic of `offer._pick_template(req)` (factor it into a helper that takes the role, used by both; same result — test 14); signer = `req._pb_country_signer()`; checks = `bgv.template.lines_for(company)`; documents = `doc.template.lines_for(company)` + the label of `pb_hiring.docreq_trigger`; pre-joining = the company's active `pb.hiring.prejoin.template` rows; sign = whether the e-sign path the offer really uses has a ready connection for the company (read `docusign.py` / `esign.py` — FACTS §8 last row; report exactly which provider check you used). |

### 4.3 At Open

Extend `open()` (keep P1's idempotence and P4's advert step; read the current
order first):

1. sign-off work (P1) and advert made final (P4) as today;
2. plan = `pb_plan_channel_ids` when `pb_plan_set`, else the usual plan;
3. careers in the plan → `pb.hiring.posting.publish_for(role)` (it opens the
   role itself, FACTS §7.1) — otherwise `_open_for_candidates()` as today;
4. referral in the plan and the advert is final → switch referrals on through
   the body of `p7_referrals` (same refusal rules); not final → skip, and the
   done card says "Referrals open once the advert is written";
5. boards / social / agency in the plan → nothing is sent. Make sure each has
   its `pb.hiring.role.channel` row in `not_posted` (the way the publish panel
   creates it — reuse its seam) so the panel lists them first;
6. `open()`'s reply gains `places: [{name, done: bool, line, door: 'panel'|False}]`
   for the done card.

A failure inside publishing must not leave the role half-open with the person
told it worked: `publish_for` raises → the whole `open()` call rolls back and
the refusal is shown on the Check step (plain sentence, step `places`).

`_checks`: `ok` row "Where it goes: Careers page, Referrals" / "Where it goes:
nowhere yet — it opens without being advertised" (step `places`), never `bad`.
The "When you open it" numbered list gains the true lines for the plan.

## 5. Client

### 5.1 Step `places` (`StepPlaces`)

- Heading "Where should this role be seen?" · lead "Pick the places. It goes
  out when you open the role."
- Card 1 **Ready now**: one `GsSwitchRow` (or the shell's switch part) per ready
  row — name, the `does` line, switch. Locked rows show the lock icon and
  `locked_why`, switch disabled.
- When an agency row is on: a compact chooser of agencies (chips + add from the
  list) under it.
- Card 2 folded **"Not ready yet (N)"** — closed by default: each row name +
  `why_not`. For `can_setup` one quiet link at the bottom "Set up places" →
  the existing Hiring set-up / job boards screen (find the action in FACTS §14;
  same tab after the pending save). Nobody else sees a link.
- Quiet line "The usual places" / "Changed for this role" + "Reset".
- Rail status: "Careers page + 1 more" / "Not advertised". Seen-pattern as the
  other optional steps.
- Side card 2 — "WHO WILL SEE IT" (`GsExample` look): one line per planned
  place with what happens; ONE big line: "2 places when you open it" (the real
  count). For a quiet replacement: "Kept quiet — only the hiring team sees it".
- Side card 1: fact "Where it goes".

### 5.2 Step `check`

- Final button: "Open and publish" when the plan has the careers page, else
  "Open the role" (one solid primary either way; the P2 shortcut still lands
  here).
- New read-only card **"After the offer"** under the checks, from
  `after_offer`: five quiet rows with an icon each — Offer letter · Who signs ·
  Background checks (n) · Documents asked for (n, when) · Before the first day
  (n). Empty values say what happens in plain words ("No letter template yet —
  the recruiter writes the letter"). Lead line: "Set once for the company or
  country. The same for every role." For the talent lead each row has a small
  "Change" link to where it is set (existing screens only; if a row has no
  screen of its own, no link). Loads after the checks; a failure to load shows
  nothing but a quiet "Could not read this" line and never blocks Open.
- Done card: under the existing lines, "Where it went": each planned place with
  a tick or "Still to do" and, for those, one door "Open the role's publishing"
  (the role page's publish panel — find how the board opens it; OR17).

Saves queue behind pending saves (P2–P4 pattern); refusal keeps the person on
the step.

## 6. Numbered tests (`tests/test_role_studio_p5.py`, tag `openrole_p5`)

1. `load().places.rows` = only channels that apply to the role's country and
   company; ready rows come first; a VN-only board is absent for an ID role.
2. Usual plan on a fresh studio role = careers + referral on, `pb_plan_set`
   False, nothing stored.
3. `places_save` keeps only applying + ready + unlocked ids (a not-ready id and
   another company's id are dropped silently), sets `pb_plan_set`.
4. Confidential role: every advertising row locked; `places_save` with careers
   stores nothing; Open does not publish.
5. Gate: plain employee → AccessError; recruiter of another company →
   AccessError; an open role → refused.
6. `places_reset` → usual plan, `pb_plan_set` False.
7. Open with careers planned → role `open`, `published` True, the job is on
   the careers page, ONE posting set as `publish_for` makes; a second `open()`
   changes nothing and sends nothing.
8. Open with careers switched off → role `open`, `published` False, job not
   published.
9. Open never visited step 8 (`pb_plan_set` False) → behaves as the usual plan
   (published).
10. Referral planned + advert written → referrals open after Open; advert not
    written → referrals not open, reply line says so, Open succeeds.
11. A board in the plan → after Open a `pb.hiring.role.channel` row exists in
    `not_posted`; no mail was sent to any board; no API call (assert the
    posting/pack state and `mail.mail` count).
12. Agencies (only if the seam sends nothing): chosen agencies are on the role;
    no invitation mail.
13. `publish_for` raising (patch it) → `open()` refuses, role still `setup`,
    request state unchanged.
14. `after_offer` letter == what `_pick_template` gives for an offer of that
    role (company with a country-named template, and with none); signer ==
    `_pb_country_signer()`; counts == `lines_for(company)`; it writes nothing.
15. `after_offer` links present only for the talent lead.
16. `checks()` has the Where-it-goes row, never `bad`; all four sign-off ways
    still open (P1–P4 tests pass unchanged, adjusted ONLY where they asserted
    `published` False after a default Open — list every such change in the
    report).
17. The other doors are unchanged: `_act_new_role`, board Publish (`publish`
    verb) and `republish` behave as before; `copy()` does not carry the plan.
18. Rail: `blank()`/`load()` list nine steps in DR1's order.

Static (extend the static file): strings in both catalogues with the right
flags (OR5, OR15); no engineer word on this step's templates and words
(`connection`, `API`, `feed`, `token`, `environment`, `connector`, `catalogue`
— case-insensitive, user-visible strings only); no `pbgs-` restyle; icons
exist; no vendor word.

Also run `openrole_p1`–`p4`, `recruit_p1`, `recruit_p3`, the publishing tests
(`recruit_p7` or whatever tag `tests/test_*p7*.py` and the job-board tests
carry), `rfit_f2`, and the whole `/pb_hiring` suite old-vs-new on the same copy.

## 7. Verify, release, report

Same procedure as P1 §7 / P3 §8. Browser walk: recruiter and talent lead; every
switch; the folded card; a quiet replacement; an Indonesia role vs a Vietnam
role (different boards); Reset; "Open and publish" → the role page shows it
advertised and the careers page of the LOCAL copy lists the job; Open with
careers off; the done card doors; the After-the-offer card (talent lead with
links, recruiter without); the usual-set-up shortcut straight to Open; widths
1440/1180/820/390; vi, id; keyboard; console clean (OR13, OR17).

Clone etiquette (OR14, strictly): before `ops/claude_clone.sh up` and before
`tools/release.sh` read `/opt/deploy-notes.md`; if another session has a
`claude_clone up` START with no DONE, wait and re-check (up to 20 minutes).
Write your own START/DONE lines. Stored relation → check the upgrade on your
own server clone, then drop it.

Then rebase, push `19.1`, PENDING row, `WHO=ClaudeOPENROLE tools/release.sh
risky pb_hiring pb_hiring` with every other ready row that has no hold.

**Live check on payobook.com — careful:** as the demo recruiter make a DEMO-
prefixed role, walk step 8 and the After-the-offer card, then **cancel the
set-up. Do NOT press Open / Open and publish on the live site** (it would put
a test job on the public careers page and could notify people). Nothing by
hand on rize or sudima. PENDING → Released, push. Sydney window: Mon–Fri
1:00 am–12:59 pm and all weekend; outside it STOP before the release and
report the rest as done. **Do not release if anything failed.**

Report `OPENROLE_P5_REPORT.md` (P1's headings; state which provider check
`sign.ready` uses and whether the agency chooser was built). Ledger: new
gotchas, phase-log row. Commit trailer: your own truthful model attribution.

Final message: report path; "N of M" per tag + baseline; released? versions ×5;
deviations with reasons; owner decisions needed.

## 8. Addendum after the P4 report (2026-12-12) — THIS SECTION WINS over the text above

P4 is released (`pb_hiring` 19.0.2.35.0 ×5). P5 version = **19.0.2.36.0**.
Read `OPENROLE_P4_REPORT.md` §1–2 and ledger OR20–OR24 before coding.

1. **Referrals and the plan (changes §4.3 step 4).** Since P4, Open makes a
   written advert final, and `_become_current` → `_open_referrals` already
   opens referrals where the company's automatic-referral setting is on. From
   P5 the PLAN decides: referral in the plan → as §4.3 step 4; referral NOT in
   the plan → after Open the role's referrals are closed (use the off-branch
   of `p7_referrals`' body; do not change `_open_referrals` for the other
   doors). The "When you open it" list and the done card say the true thing in
   both cases. Tests 10 covers on; add 10b: referral switched off + written
   advert → referrals closed after Open, no referral announcement mail.
2. P4's advert and form steps, their verbs and all `openrole_p4` tests stay
   unchanged, except assertions touched by item 1 or by §6 test 16 — list each.
3. The in-page confirm questions do not close on Escape (shared shell; P4
   owner question 1). Not in P5 — P6 fixes it in the shell. Do not work around
   it per screen.
4. Live check: as §7 — do NOT press Open on the live site, and do not press the
   advert share button.
