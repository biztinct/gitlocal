# RECRUIT-FIT (RFIT) — programme design, rulings, gotcha ledger

Started 2026-12-01. Purpose: close the gaps between Payobook Hiring (`pb_hiring`
19.0.2.23.9, live on five DBs) and the client-approved requirement sheet
`outputs/rize-recruit-design-20261201/Rize Recruitment - Readiness and Implementation
Design.xlsx` (sheet "Hiring & Recruitment", column E = approved requirement, column F =
client comment). A Codex session tested the product on 30 Nov 2026 (8 Ready / 22 Partial
/ 5 Not Ready) and wrote its own design (`…/Rize Recruitment - Implementation
Handoff.md`). This programme is Fable's independent design; where it differs from
Codex's it says so below.

Workflow: Fable designs → Opus implements, tests and self-reviews each phase in the same
session → Fable reads the phase report only. Every phase handover references THIS file
and `RECRUIT_LEDGER.md` (the older conventions/gotchas RC1–RC103, still binding — read
"Inherited rules", "The design bar" and the gotcha sections before coding).

## Binding rules (repeat in every handover)

1. **White-label**: the word "Odoo" never appears in anything a user can see (labels,
   help, errors, emails, `.po` msgstr). Technical identifiers are untouched.
2. **Plain-English UI**: screen words, short sentences, every refusal names its reason
   and its next step. Few words, one decision per step.
3. **Design bar** (owner, verbatim): "exceptional premium, extreme WOW, a novice can work
   without training". Lucide icons via `ic()` in `pb_import_kit`. Validate in Chrome
   (light AND dark) and read the console before reporting done.
4. **Translations**: every new user-visible string gets `vi_VN.po` and `id_ID.po` entries
   (three comment lines per entry — see RECRUIT_LEDGER "translations"); JS literals inside
   template expressions go through the `tr()` helper.
5. **Work only in the worktree** `/Users/adity/Documents/GitHub/gitlocal-worktrees/recruit2`
   (branch `recruit2`, cut from `origin/19.1` @ 4eb26dfac). Never edit
   `/Users/adity/Documents/GitHub/gitlocal` (stale by 256 commits). Commit per feature
   with explicit `git add <paths>`; never `git add .`; never commit credentials.
6. **Deploy** only with `tools/release.sh <tier> <modules> [upgrade]` run from the
   worktree after `git fetch && git rebase origin/19.1` (other sessions push daily).
   Read `/opt/deploy-notes.md` on the server first; if another START has no DONE, wait.
   Five DBs: payobook, payobook_template, p0clone, rize, sudima. Never abm.
   `WHO=ClaudeRFIT`.
7. **Per-tenant policy = `ir.config_parameter`** (each tenant is its own database). Keys
   are declared in `pb_hiring/models/hiring_common.py:28-70`, defaults in `DEFAULTS`
   (72-134), read with `flag()/number()/text()` (548-562). Switches have NO data record
   (the default lives in code). Do not add res.company booleans for policy.
8. Demo data keeps the DEMO naming rule; never the client's name in a demo record. Do
   not delete existing demo data on payobook. The Codex UAT leftovers on rize (user 2585,
   contact 9110, requisition 77, job 523, form 85, applicant 78, stage log 5) stay until
   the owner says otherwise.

## Live facts read 2026-12-01 (do not re-derive)

- rize: companies 1 "Rize Farms" and 377 "Rize — Employee preview". 4 requisitions (all
  demo/UAT), 4 applicants, 0 interviews, 0 offers, 0 private notes, 0 country rules. No
  legacy data to migrate. Internal users: ash@biztinct.com (2), debalina@rize.farm (653,
  the only Recruiter + Talent lead + Head of hiring), thao (656), komal (938), wildan
  (939), "Indonesia Finance" (936), the UAT demo user 2585.
- rize approval bindings: `hiring_request` = "No approval needed" on company 1 (send-in =
  agreed); `hiring_offer` = the default Offer route (hiring manager → hr_lead) — so today
  an offer cannot be sent until both agree.
- rize parameters: `feedback_hours`=24, `lead_late_days`=0, `urgent_after_hours`=0,
  `referral_announce`=0, `retention_enabled`=0. Outgoing mail server is OFF on purpose.
- payobook (demo): 29 roles, **14 interviews are `scheduled` with `stop` in the past** —
  the new lock will bite there until they are closed (F1 migration handles it).
  `notify_mail`, `candidate_mail`, `offer_mail`, `auto_chase`, `auto_close_finalists`
  are all 0 on payobook.
- sudima: Hiring installed, empty.
- There is NO built-in e-signature: providers are DocuSign (and legacy Documenso). The
  fallback is "upload the signed copy" (`offer.action_record_signed`).
- Nothing in pb_hiring calls an AI model. The shared helper is
  `pb_payroll_ai_insights` (`payroll.ai.config.get_config_for_purpose`, `get_provider()`,
  `generate_chat(messages, max_tokens, temperature)`), example
  `pb_me_payai/models/policy_answer.py:279-284`.

## Fable's rulings for this programme (RF-D)

- **RF-D1 The one lock** (REC-019). A candidate cannot be moved FORWARD while one of
  their interviews on that role is still "Arranged" after its end time. Forward = into an
  open/done stage that is later than the current one, or back into the pipeline from a
  closed stage. Moves INTO closed stages (reject, hold, drop-out) and backward moves are
  never locked — a rejection is not "the next stage" and must stay one click. Consequences
  of a signed offer / confirmed joining bypass the lock (the system must not strand a
  signed hire). Product default ON, switch `pb_hiring.interview_lock` in Set-up ›
  Switches. (Codex asked the client five boundary questions here; we decide.)
- **RF-D2 Sign-offs never block, where the tenant says so** (REC-025, REC-035). New
  switch `pb_hiring.signoff_advisory`, default OFF (keeps RECRUIT ruling RC-D5 for other
  tenants), ON for rize. When ON: no request state and no offer state stops Send or
  e-sign; sign-offs keep running, are recorded on the offer as waiting / agreed /
  objected and the recruiter is told; an objection after sending never un-sends.
- **RF-D3 Who sends a request in** (REC-009/034). Unchanged and deliberate: the manager
  it was asked of, the person it is for, or the hiring team. REC-035 says recruiters move
  requisitions through any stage, so we do not lock the recruiter out; we RECORD when
  someone other than the manager sent it ("sent in by X for Y"). The mandatory list
  grows to the client's list: location, role type and at least one interview step.
  (Codex proposed restricting send-in to the manager; rejected as contradicting REC-035.)
- **RF-D4 Over budget** (REC-010): never blocks; tells the company's budget people AND
  the hiring manager's own manager, once per figure.
- **RF-D5 Country hand-off** (REC-011): at send-in the country's recruiter and Talent
  lead are told once per send-in, even when the recruiter was already on the role or is
  the sender (then only the lead is told). The legacy "recruiter's manager" recipient is
  used only when the rule names no Talent lead. No rule for the country → the role shows
  "No recruiter yet" and every Talent lead gets one to-do.
- **RF-D6 Referrals** (REC-013 + client thread C7): referrals open when a role is open
  AND has a final job description AND is not confidential/sensitive — whichever of
  "open" / "final JD" comes last triggers it, announced once. Competing claims: **first
  in keeps the credit**. A second referral (or a referral of someone who already applied
  to that role by any channel) never creates a second candidate: it is recorded against
  the existing one as a later claim, the recruiter is told, and a Talent lead may move
  the credit with a reason. (Codex proposed a client-approved policy with validity
  periods and agency precedence; we ship first-in + manual override and tell the client.)
- **RF-D7 Finalists** (REC-022): choosing one flags every other open finalist on the role
  "Decide: keep for later or close", cleared by any decision, move or undo. Nothing is
  rejected automatically at selection (closure on the last signature already exists).
- **RF-D8 Late reschedule** (REC-018): stays a flag, never a refusal (REC-035).
- **RF-D9 Feedback chase** (REC-020): the Talent lead is told only after a reminder has
  actually gone to the panellist; rize waits one more day (`lead_late_days`=1).
- **RF-D10 Private notes** (REC-037): new switch `pb_hiring.note_sharing`, default ON
  (today's behaviour), OFF for rize → author + Talent lead only, no share control, old
  shares ignored (not deleted).
- **RF-D11 Role opening date** (REC-029): stamped whenever a role becomes open by any
  path; existing open/filled/closed roles with no date get their creation date.
- **RF-D12 Countries card** (REC-011/028/010/026/033/007 + market scope), phase F2: one
  set-up card where the Talent lead names, per country, the recruiter, Talent lead, cover
  stand-in approver, budget contact, offer signer, months to keep candidate data and the
  stage set, with a readiness mark per country. rize is seeded with IN/VN/ID/SG rows
  naming the one hiring user that exists (Debalina) so every flow works on day one; Rize
  changes names on the screen. This replaces Codex's "collect a sheet from four market
  owners first" step.
- **RF-D13 External connections are Rize's to supply, not ours to build**: Google
  calendar admin approval, a DocuSign account, job-board accounts, an agency to invite,
  a working outgoing mail domain. The product side exists; F4 lists them for the client.

## Phase plan

| Phase | What | Requirement rows |
|---|---|---|
| F1 Rules | interview lock, advisory sign-offs, request list + audit, budget recipients, country hand-off notices, referral opening + competing claims, finalist flags, feedback chase order, note-sharing switch, opening date | REC-019, 035, 025, 009/034, 010, 011, 013, 022, 020, 037, 029 |
| F2 Countries | Countries set-up card + per-country signer/budget contact/retention/stage set, readiness, rize seed; "who sees what" recommended set | REC-011, 028, 010, 026, 033, 007, 008, market scope |
| F3 Emails | internal notices editable by the Talent lead and sent in the reader's language (EN/VI/ID); optional AI debrief draft (owner decision pending) | REC-032, 021, 022 |
| F4 Proof | rize set-up applied, one demo hire per country walked end to end with evidence, workbook statuses re-stated, client pack (private-notes guide, AI debrief answer, list of what only Rize can supply) | all |

## Gotchas found (RF1…)

- **RF1 (F1) The lock bypass is a Python context variable, not a context key.** The handover
  named `with_context(pb_lock_skip=True)`; a browser can send any context key with any call
  (RC42), so a key would let the network tab skip the lock. `interview_lock.lock_skipped()`
  (a `contextvars.ContextVar`, set only by server code for the `with` block) wraps the five
  system moves: `_move_to_post_offer`, `_mark_applicant_hired`, `_drop_candidate`,
  `_pb_close_other_finalists`, `_retire_stock_stages`. Tests use the same `with lock_skipped():`.
  `install_mode` also skips. A second module, `pb_hiring_internal`, overrides
  `hr.applicant.write` too (seen in a traceback) — the lock still runs first for every path.
- **RF2 (F1) Sending an offer while its request is open withdraws the request — unless told
  not to.** The shim's `write` cancels an open approval request when `state` changes "by
  another door", which is exactly what an advisory send at `submitted` is. The send (and the
  e-sign send) writes `sent` with the shim's own `ENGINE_WRITE` flag via context
  `pb_rf_sending` (`signoff_advisory.HiringOfferSignoff.write`). By the shim's own contract that
  flag can only stop a withdrawal, never decide anything.
- **RF3 (F1) THE KERNEL is the four record hooks, not a write guard.** The engine tells a record
  about decisions only through `_approval_advance / _approval_apply / _approval_reject /
  _approval_return`; the shim implements each by writing the status. Once an offer is
  sent (or further) pb_hiring's overrides record the opinion (`signoff_state`, by, on, note,
  revision) and return without calling the shim, so `state` is never written; the engine
  still closes its own request (`applied` / `rejected` / `returned`). The own-ladder buttons
  (`action_manager_agree/hr_agree/refuse`) do the same for a sent offer.
- **RF4 (F1) `models/` starts with `model`.** A .po helper that treated any occurrence starting
  with "model" as a model term wrote `#: models/requests_p3.py` (no `code:` prefix, no
  `odoo-python`): "malformed po file: unknown occurrence", the entry dropped in silence. Test
  for `model_terms:` / `model:` exactly.
- **RF5 (F1) A last approver without a Hiring role never finished an offer route** (RC54's class,
  pre-existing). The engine re-reads `_chain_amount()` (`annual_total`, group-gated) as the
  acting approver at the final apply; a Head of HR seat with only `base.group_user` hit an
  AccessError, the apply was swallowed, the request sat `approved` with a block reason and the
  offer one rung short. Fixed: `offer_approval._chain_amount` reads as the system.
- **RF6 (F1, pre-existing, not fixed)** In the same situation `_on_approved` prepares the letter
  as that approver; `_placeholder_values` reads `monthly_total` and the leg fails quietly
  (logged WARNING). Send prepares the letter when it is missing, so nothing is lost; a later
  phase can run `_on_approved`'s legs as the system.
- **RF7 (F1) Odoo's test `assertRaises` does not take a tuple.** `odoo/tests/common.py`
  `_assertRaises` calls `issubclass(exception, AccessError)` → TypeError for `(A, B)`.
- **RF8 (F1) The lead-late rule needs a reminder to have GONE.** `_tell_lead_late_feedback` now
  requires `urgent_sent_at`; a panellist with no email address is never chased, so the lead is
  never told about that opinion (RF-D9 as written). Watch for it in F4.
- **RF9 (F1) Referrals no longer open on "open" alone.** Every test (and demo script) that opened
  a role and then referred somebody must make a final job description first
  (`pb.hiring.jd` create + `action_make_final()`). Existing roles were not touched.

### F2 should know (keys and verbs F1 added)
- Params (defaults in code, `hiring_common.DEFAULTS`): `pb_hiring.interview_lock` (1),
  `pb_hiring.signoff_advisory` (0; rize 1), `pb_hiring.note_sharing` (1; rize 0); rize also
  `lead_late_days` 1. All three are in Set-up › Switches (`board_p1.SWITCHES`).
- Fields: `pb.hiring.offer.signoff_state/by_id/on/note/revision`, `pb_advisory` (compute);
  `pb.hiring.requisition.handed_on`, `referral_announced_on`; `pb.hiring.referral.is_later_claim`,
  `credit`; `hr.applicant.pb_decide_flag`. Selection `REFERRAL_STATES` gains `later_claim`.
- Methods: `hr.applicant._pb_lock_reason(stage)`, `_pb_lock_rows`, `_pb_open_interviews`;
  `hr.recruitment.stage._pb_is_forward(was)`; requisition `_request_checklist()`,
  `_hand_to_country_team()`, `_budget_manager_above()`, `_budget_figures_line()`,
  `_pb_referral_refusal()`, `_offer_signoff_note()`; offer `_pb_signoff_chip()`,
  `_pb_send_question()`, `_pb_send_states/_pb_esign_states/_pb_line_edit_states`.
- Payload keys: journey_stage answers `{ok: False, locked: [{applicant_id, name, interview_id,
  round, when}], message}`; interview rows `past_open`; Next box `tertiary`; offer rows
  `signoff`, `advisory`, `send_question`; journey `offer_signoff_note`; request facts
  `offer_signoff_note`; role rows `no_recruiter`; role board `signoff_advisory`; candidate
  `referral_line`, `referral_claims`, `can_move_credit`; finalists `decide`, decide answer
  `flagged`; notes payload `sharing`. Verb `referral_credit {referral_id, reason}` (no screen
  button yet — F2/F4 may add one). F2's per-country Talent lead should feed
  `_hand_to_country_team` (today `country.rule.ta_lead_id`).

- **RF10 (F2) A release kills every rehearsal run.** `ops/pb_release.sh` ends with
  `pgrep -f "[o]doo-server/odoo-bin" | xargs -r kill -9` — that matches a test run on a
  throw-away copy too (it uses the same odoo-bin). F2's first tagged run was killed at 00:49
  when another session's release started (journal: "Killed", the log just stops, no EXIT
  line). Read `/opt/deploy-notes.md` immediately before every run, and treat a log with no
  `EXIT=` as killed, not as a result.
- **RF11 (F2) The board's `act()` only followed WINDOW actions.** `_act_open_rules` now answers
  a client action (Countries); `hiring_f2.js` patches `act` to `doAction` an
  `ir.actions.client` answer too. Any later verb that answers a client action gets this free.
- **RF12 (F2) `group_ids` on an act_window is not a lock in this build.** `/web/action/load`
  and `_for_xml_id` never check it (only bindings/menus filter on it). The raw "Hiring rules"
  list is "system administrators only" because no screen door leads to it any more; its
  `group_ids` = base.group_system keeps it out of menus and bindings.
- **RF13 (F2) The department's head may send a request in — and so write its interview
  steps.** `_may_send_in` admits the requester, the asked manager AND `department_id.manager_id`'s
  login. In `P3Case` that is `stranger` (head of "P3 Sales"), so "a stranger is refused" tests
  must use a login that is none of those.
- **RF14 (F2) A rize-only migration never runs on a rehearsal copy** (`cr.dbname` is the copy's
  name). F2's seed is a plain `seed(env, company_id, login)` function: tested by tag, and run
  by hand on the copy through `odoo-bin shell` (stdin file, RC24) — 4 lines, 14 visibility
  rules, a second run (0, 0).
- **RF15 (F2) Last night's rize backup can predate the last release.** The 2026-11-30 19:30
  backup is pb_hiring 2.23.9, so the copy ran BOTH the 2.24.0 and the 2.25.0 migrations.
- **RF16 (F2) Who sees what rows are created in ONE `create` call** — every policy
  create/write/unlink runs `_expire_links()`, which blanks every tokenised file link of every
  candidate in the company; one batch = one expiry, not fourteen.

- **RF17 (F2, found live, pre-existing, not fixed)** On payobook the DEMO Talent Lead's
  "Offer & joining" section on DEMO Farm Supervisor is blank: `_journey` -> `_bgv_payload`
  (`len(i.attachment_ids)`) raises "not enough rights to access the field company_id on
  Applicant" (biz_access "custom field access rules" on that login), and `_safe` answers {}.
  The QA admin sees the panel. F4 should read the check's file count as the system.
- **RF18 (F2)** A country line made BEFORE F2 has no office clock (payobook's Vietnam line
  shows "Not set"); its candidates' interview emails keep the recruiter's clock until the
  Talent lead picks one. No backfill on purpose (non-goal: do not rewrite existing lines).

### F3/F4 should know (keys and verbs F2 added)
- Fields on `pb.hiring.country.rule`: `budget_user_ids`, `signer_id`, `stage_preset_id`, `tz`;
  methods `_readiness()` -> [{key, ok, state ok/warn/missing, label, hint}], `_pb_status()` ->
  (ready|almost|todo, missing), `_pb_budget_people()`, `_pb_retention_row()`. Helpers in
  `countries_f2.py`: `default_tz(country, company)`, `usable_user(user, company)`,
  `hiring_team(user)`, `COUNTRY_TZ`, `PEOPLE_KEYS`.
- Requisition: `_pb_country_rule()`, `_pb_country_signer()`, `_pb_office_tz()`,
  `_budget_named()` (new hook in requests_p3). Interview `_pb_tz()` = candidate's own tz ->
  role country office tz -> recruiter's -> company's. Policy model:
  `_pb_recommended_plan()`, `_pb_apply_recommended(company)`.
- Verbs: `get_countries` (public), `country_people {q}`, `country_add {country_id|fallback,
  recruiter_id}`, `country_save {id, field, value}` (fields recruiter, lead, standin, budget,
  away {from, until}, signer, months, preset, tz; returns `before`), `country_remove`,
  `country_restore`, `visibility_recommended` (returns `ids`), `visibility_undo {ids}`,
  `request_steps {requisition_id, focus_1..3}` (returns `missing`), `open_rules {country_id?}`
  now answers the Countries client action.
- Payload keys: set-up `countries`, `visibility`, cards `countries` + `visibility` (first two,
  with `chip`, `chip_tone`); offer rows `signer {name, set, country_id, can_setup}`;
  schedule defaults `office {tz, country}`; request block `missing_steps`, `focus`,
  `can_steps`; journey_stage answer `cards {applicant_id: card}` on a successful move.
- Client action `pb_hiring.action_pb_hiring_countries` (tag pb_hiring_setup, context
  `pb_setup_focus: countries`, optional `pb_setup_country`); the hub passes
  `setupFocus/setupCountry` props to the set-up lens.
- F3 (staff emails): the country line's people are the natural recipients for internal
  notices per country; the cover refusal and the readiness hints are English + vi + id.
- F4 (proof): rize's four lines read "3 to fill" each (stand-in, budget contact, signer) —
  that is the list Rize fills on the Countries card; e-signature/calendar/email facts on
  each row read "not connected" until Rize's IT connects them (RF-D13).

## Phase log

- **F1 Rules** (handover `RFIT_F1_RULES.md`) — LIVE ×5 2026-12-01 00:13 UTC: pb_hiring
  19.0.2.24.0 on payobook, payobook_template, p0clone, rize, sudima (release
  pbrel-20261201-001047-41771, tier risky, nightly backups, RESULT OK, 160 s down). Commits
  `768ffbba0` (A) … `5a8c97d47` (K), test 28 `19c395ae5`, fixes `165c3b885` (B, RF5),
  `b8d52410a` (two older tests and the lock), `b0c00f57d` (request-page term). Rehearsed on a
  copy of rize: whole suite 19 failed + 3 errors of 562, the 20 pre-existing baseline
  failures (19 + 1, taken on the old code on the same copy) plus two older tests the lock
  rightly refused — both fixed; the rfit_f1 tag + those two classes then 43/43. Migration:
  payobook 1 opening date + 6 offer sign-offs; rize 1 opening date + 3 switches
  (signoff_advisory 1, note_sharing 0, lead_late_days 1); others nothing. Live walk on
  payobook as DEMO Talent Lead: V1 dragging Nhung Le forward opened "How did the interview
  go?", key 1 = Attended, she landed in Discussion 1 with Undo (interview 319 done); dark
  mode + Esc on DEMO Tran Van Khoa left everything as it was; V2 three new switches, on →
  Undo → off; V3 choosing DEMO Sam Rivera flagged DEMO Alex Morgan "Decide" (toast "1 other
  finalist is waiting"), then put back with the undo verb (no-one selected, flag cleared).
  Console clean. Rehearsal copy dropped, /tmp/rfit_* removed. Gotchas RF1–RF9.
- **F2 Countries** (handover `RFIT_F2_COUNTRIES.md`) — LIVE ×5 2026-12-01 01:26 UTC: pb_hiring
  19.0.2.25.0 on payobook, payobook_template, p0clone, rize, sudima (release
  pbrel-20261201-012359-69663, tier risky, nightly backups, RESULT OK, 153 s down). Commits
  `cc80f1317` (1+2), `1fc8fb22e` (3+4 + shared UI files + .po), `abe7421e8` (5), `af8d3a388` (6),
  `735e3e5b8` (tests), `0cda228cd` (ledger). Rehearsed on a copy of rize: whole suite 18 failed
  + 1 error of 580 (F1 baseline 19 + 1 of 562; the same pre-existing set minus test_stages_p1
  test_13, updated for the new card order); rfit_f2 18/18, rfit_f1 30/30; the seed on the copy
  (4, 14) then (0, 0). Live rize: four lines IN/VN/ID/SG, Debalina recruiter + lead, office
  clocks set, 14 visibility rules, every line "3 to fill". Other DBs: no seed. Live walk on
  payobook (DEMO Talent Lead, then QA admin for the offer panel): V1 Countries first with
  chip, added Indonesia, set every line, mark rose -> amber -> green "Ready", Undo on months;
  dark mode and ~1280 px clean; V2 recommended set filled the grid (12 rules) and was taken
  back (payobook stays "Shares only"); V3 offer panel line "nobody set — the candidate signs
  alone" + Countries link opening Vietnam (the named-signer case is test 8 only: no demo role
  can draft a fresh offer without changing demo data); V4 drag with past interview -> dialog
  -> 1 -> card in Offer, "Outcome to log" gone with the toast, no reload. Put back: the
  Indonesia line is archived (Remove), the demo candidate moved back to Discussion 2 and
  interview 266 set back to Arranged. Console clean. Copy dropped, /tmp/rfit_* removed.
  Gotchas RF10–RF16.
