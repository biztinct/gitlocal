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

- **RF19 (F3) A rehearsal `-u` turns XML jobs back on, and the LIVE server's job runner runs them
  on the copy.** `dbfilter ^%d$` and `list_db False` do not stop the live cron threads, which
  visit every database. On 2026-12-01 02:09 two Hiring jobs (interview reminders, the chase)
  ran inside `rfit_f3_clone` and then blocked the next `-u` ("This cron task is currently being
  executed"). Nothing was queued to go out. Park the copy's jobs with
  `UPDATE ir_cron SET active=false, nextcall='2099-01-01'` after the restore AND after every run
  (the F3 rehearsal script does both).
- **RF20 (F3) `--test-tags /pb_hiring:rfit_f3` runs NOTHING and exits 0** (`/module:Class`).
  The tag alone is `rfit_f3`; one test is `rfit_f3/pb_hiring:Class.test_x`. Read "of N tests".
- **RF21 (F3) An access test on an x2many must clear the cache first.** Values written during
  set-up (as the system) sit in the shared transaction cache, so a later read as a weaker user
  never checks anything and an old bug passes. And prove a fix against the real previous file
  (`git show HEAD:<path>`), never a one-line `sed` that leaves the new prefetch above it — both
  traps hid C1 until the third run.
- **RF22 (F3) THE staff-email seam is `mail.template.send_mail`.** A pb_hiring template on a
  `pb.hiring.*` model whose xml name is in `staff_i18n_f3.STAFF_KEYS` is drawn from the
  company's catalogue row (`audience='staff'`), ONE mail per address in that reader's language;
  no row, no address or any error -> the old template sends exactly as before (context
  `pb_staff_legacy` forces it). Callers, gates, sender and attachments are untouched. A new
  staff email = a key in `STAFF_ORDER` + EN/VI/ID in `STAFF_EMAILS/STAFF_I18N` + its details in
  `_pb_staff_values` (+ a `mail.template` record only if a caller sends by xmlid).
- **RF23 (F3) The reader's language** = the internal login with that address -> its language when
  switched on in this database; otherwise the role's country (VN vi_VN, ID id_ID, else English).
  Every rize/payobook login today is `en_US` (payobook has 7 `vi_VN`), so staff read English
  until a person sets Vietnamese/Bahasa in their preferences; addresses with no login follow the
  role's country.
- **RF24 (F3) The agency email stays on the old English template** (it leaves the company and
  carries the advert as formatted HTML; agency pages and emails are English, RC103). The Emails
  screen lists it under "To agencies · English · the administrator's".
- **RF25 (F3) Debrief redaction residual:** names are removed in full and by every part of three
  letters or more (`_name_parts`, a small common-word list excluded); a two-letter given name on
  its own ("An") is not matched — matching it would eat ordinary words. Emails, phones, money
  and long digit runs go through `generic_scrub`.
- **RF26 (F3) Chrome DevTools MCP profile locked again (RC27).** The checks ran in the
  Claude-in-Chrome extension, which already held the QA admin session. The agent does not type
  a password into the live site, so the talent-lead look at C1 was proven from the server
  (the journey as `demo.talentlead@example.com` in an `odoo-bin shell`, rolled back).

- **RF27 (F3) Never a local named `user` (or `uid`, `context`) in a function that calls `_()`.**
  Odoo's `_()` reads the caller frame's `user` local as the user id: a string there raises
  "invalid literal for int()", a record silently switches the language. Use `env._(...)` with an
  explicit `with_context(lang=...)` when the words must be in somebody else's language.

### F4 should know (keys and verbs F3 added)
- Params: `pb_hiring.ai_debrief` (default 0, OFF on all five; `_by` / `_on` written when turned
  on). Switch key `ai_debrief` in Hiring set-up › Switches (pb_hiring_ai); only Head of hiring
  turns it on; the company's contact record gets the note.
- Model `pb.hiring.message.template.audience` (`candidate|staff`); 20 staff keys per company
  (`staff_i18n_f3.STAFF_KEYS`, incl. new `mail_template_feedback_no_email`). Emails payload:
  `rows` (candidates), `staff`, `internal` (agency only), `staff_missing`.
- Helpers: `pb.hiring._staff_mail(record, key, to, …)`, `_pb_reader(address, record)`,
  `_pb_staff_values(record, key, lang, reader, ctx)`, `staff_mail_f3.seed_staff(env, companies,
  fill)`, `countries_f2.fill_office_clocks(env)`. Interview field `pb_noemail_told_at` (C5).
- pb_hiring_ai: model `pb.hiring.debrief.draft`; verbs `debrief_check`, `debrief_draft`,
  `debrief_save`, `debrief_use`, `debrief_discard`; `get_debrief(id)`; payload flag `ai` on
  drawer scorecards and finalists ONLY while the switch is on; `_ai_send` is the one egress door
  (tests patch it).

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
- **F3 Emails + AI debrief + carry-overs** (handover `RFIT_F3_EMAILS_DEBRIEF.md`) — LIVE ×5
  2026-12-01. Release A (pb_hiring 19.0.2.26.0): pbrel-20261201-023924-98511, tier risky,
  nightly backups, RESULT OK, 159 s down. Release B (pb_hiring 19.0.2.26.0 again + INSTALL
  pb_hiring_ai 19.0.1.0.0): pbrel-20261201-024733-2295, RESULT OK, 146 s down. Commits
  `e7153b6fd` (C1), `7b0ffa0d8` (C3), `fe6d10401` (C4), `17918d09c` (A + C2 + C5), `1565baaa8`
  (C6 + strings), `872e8b482` (tests 1-8, 19-24), `e257daa6c` (B), `8e6b348d9`, `da18ad3e6`,
  `aa8c3fbbd`, `265d3914f` (fixes found in rehearsal), `3f864eb55` (tests 9-18), `ce5cff538`
  (C4c found live). Rehearsed on a copy of rize (2026-11-30 backup, so 2.24 + 2.25 + 2.26
  migrations ran): whole pb_hiring suite 8 failed + 3 errors of 594, all in the pre-existing
  groups (menu/sidebar order ×3, CV-link tokens ×3, two icon-registry tests that cannot find
  the sibling pb_import_kit folder in the rehearsal layout, onboarding words, cover words,
  waiting-automation count) — F2 baseline was 18 + 1 of 580; rfit_f3 24/24 (14 pb_hiring + 10
  pb_hiring_ai). C1's test proven to FAIL on the previous file with the live error. Live after
  release: 20 staff emails × EN/VI/ID on every company of all five DBs (payobook 80 rows); C3
  gave payobook's Vietnam line its office clock (others had one); `ai_debrief` unset (= off) and
  0 drafts everywhere. C1 proven on payobook as DEMO Talent Lead from the server (journey
  answers bgv 6 lines + the offer; before: "Failed to read field …attachment_ids"). Browser
  (QA admin, Claude-in-Chrome; DevTools profile locked, RF26): V1 Emails shows "To candidates
  20" and "To your own people 20", "To agencies 1 · English"; "A hiring request is agreed"
  edited in Vietnamese, preview redrawn, saved, "Reset to the standard text" put it back
  (checked in the database); V2 Switches shows "Draft the debrief with AI", off, with its
  sentence; with it off no AI button on the board or the finalists grid; C4 away dates do not
  move with the picker open, a chosen signer shows in ~0.26 s, "Remove Vietnam" clears the
  assistant button; light and dark; console clean. Put back: the Vietnam signer cleared ("3 to
  fill" as before). F2's V3 named-signer look NOT done: DEMO Farm Supervisor has no country and
  its offer predates F2 — needs a demo data change (F2 test 8 covers it). Copy `rfit_f3_clone`
  dropped, /tmp/rfit_* removed. Gotchas RF19–RF27.

### Hand-on list for F4 (rize set-up, four-country demo walk, client pack)
1. Staff emails go in the reader's login language. Every rize login is English today: ask Rize
   which people want Vietnamese / Bahasa and set it on their login (or tell them in the pack
   that a panellist with no login follows the role's country).
2. The Emails screen now carries "To your own people" (20). The talent lead can reword any of
   them in three languages; the native-reader check below should happen before the client sees
   them.
3. Over-budget email now states asked / budget / over by / currency and who else was told —
   walk one over-budget request on rize and show the email (outgoing mail is OFF on rize on
   purpose: read it from the mail queue, not an inbox).
4. A late panellist with no email: the talent lead now gets a to-do and an email at once (C5).
   Worth one line in the client pack.
5. AI debrief: built, OFF on all five. The client pack answer = "available; your Head of hiring
   turns it on in Hiring set-up once Rize agrees panel notes may go to Rize's AI service; it
   never scores or decides; names, contacts and pay are removed; you check every line". rize
   has an AI service configured? Check `payroll.ai.config` on rize before promising it (the
   sheet says "No AI service is connected" otherwise).
6. F2's V3 (named signer on an offer) still wants a live look: draft a fresh offer on a demo
   role that HAS a country once the Countries line names a signer.
7. Native reader: the VI/ID staff email texts (`staff_i18n_f3.py`) and ~110 new screen strings.


- **RF28 (F4) A role's three moments each mailed the same news.** Named at creation
  (`create` -> `_assign_recruiter(tell=True)` -> `_notify_recruiters`), sent in
  (`_hand_to_country_team`) and opened (`_on_opened` -> `_notify_recruiters`): on the walk the
  talent lead had "A new role for your team to fill" THREE times per role and the recruiter
  "is yours to recruit" twice. Fixed with `pb.hiring.requisition.pb_told` (`r<uid>`/`l<uid>`,
  helpers `_pb_was_told/_pb_mark_told/_pb_forget_told` in requests_p3); `_on_request_declined`
  forgets the lead so a re-send-in tells again (RF-D5). To-dos untouched.
- **RF29 (F4) Two staff emails were outside the catalogue** (`mail_template_requisition_recruiter_manager`,
  `mail_template_requisition_filled`): English to Vietnamese/Bahasa readers. Now in `STAFF_ORDER`
  (22 keys), seeded on upgrade by `data/rfit_f3.xml`. Any future `send_mail` of a pb_hiring
  template to STAFF must be checked against `STAFF_KEYS` — grep `send_mail(` and `_mail(`.
- **RF30 (F4) A rehearsal wrapper that appends to an odoo-owned log fails silently.** `echo >>
  /tmp/...log` as ubuntu into the file odoo-bin created -> "Permission denied", so the EXIT line
  AND the cron re-park after the run never happened; the copy's jobs were active for ~2 min.
  Write the exit marker to your own file and park in its own step; check the park output.
- **RF31 (F4) `--test-tags` needs an http port.** `--no-http` with tests -> "Port 8069 is in use"
  (the live server) and exit 1 before anything runs. Use `--http-port=<free>`.
- **RF32 (F4) Another session's release can land between your dump and your first shell.** The
  copy then has old module versions under new files (`hr_employee.pb_sg_cpf_status does not
  exist`). Read deploy notes right before the dump; if a START appears, wait for DONE and re-dump.
- **RF33 (F4) The suite on a copy of LIVE rize is not comparable with F1-F3's baselines.** Those
  ran on the 30 Nov backup (no country lines, default switches). Live rize now has four country
  lines, `signoff_advisory`=1, `note_sharing`=0, so tests that assume defaults fail
  (offer refused while not agreed, note sharing, country-rule unique key, recruiter from rule).
  Compare old code and new code on the SAME fresh copy (F4 did: see the phase log).
- **RF34 (F4) HTTP tests 404 with "?" as the database** on a copy: `dbfilter ^%d$` + biz_host_db
  map, 127.0.0.1 maps to no database. Environment, not product.
- **RF35 (F4) `cp -al` makes a copy's filestore in a second** (hard links; Odoo never rewrites a
  filestore file in place). Dropping the copy must also `rm -rf filestore/<db>` — F3 left
  `filestore/rfit_f3_clone` (131 MB) behind; F4 removed it.
- **RF36 (F4) rize's offer sign-off "Head of HR" seat is held by ash@biztinct.com** (the walk's
  sign-offs read "agreed by Ash Sohani"). Rize must name their own Head of HR (client pack item 4).
- **RF37 (F4) Shell writes to `ir.config_parameter` on a copy are not seen by the live server's
  workers** (no cache signal from `odoo-bin shell`): the AI switch read "off" in the browser.
  `INSERT INTO orm_signaling_default DEFAULT VALUES` (and `_stable`) on the copy makes them reload.
- **RF38 (F4, FIXED in 19.0.2.29.0 — `pb.hiring._pb_expected_currency`, test 5)** The candidate panel shows expected pay with the COMPANY currency
  (`facade_p4.py` ~470: `app.company_id.currency_id`), so an India/Indonesia/Singapore candidate's
  answer reads "1,000 VND". The form stores the asked currency in `pb_form_answers[expected_pay]`
  (`{'amount', 'currency'}`); read it from there (fallback: role country currency). FIXED: answer
  currency -> role country currency -> request currency -> company currency; never converted.
- **RF39 (F4) Other sessions release every few minutes on 1 Dec** (CodexSingaporeOffer, Opus
  LEAVEFIX, CodexIndiaOffer x3): one F4 rehearsal was killed (EXIT=137) and one pg_dump had to be
  stopped so it could not hold locks during their upgrade. Run long jobs `nohup` with an exit
  marker, re-read deploy notes before EVERY dump/run, re-make the copy after any release that
  touches modules it loads.

- **F4 Proof** (handover `RFIT_F4_PROOF_PACK.md`) — 2026-12-01. Four-country walk
  (`tools/rfit_f4_walk.py`, odoo shell on throw-away copy `rfitf4clone` of live rize, crons parked,
  mail servers removed, AI faked inside the script): 187 checks, IN/VN/ID/SG steps 1-9 all PASS;
  one set-up check FAILED (the talent lead could not save the company story, REC-005) -> fixed.
  Defects found and FIXED: (1) RF28 role notices told the lead 3x / recruiter 2x -> once;
  (2) RF29 two staff emails English-only -> catalogue (22 keys); (3) REC-005 brand save refused
  for the hiring leads -> `res.company.write` whitelist. Releases: pbrel-20261201-051406-34129
  (19.0.2.27.0, RESULT OK, 167 s down) and pbrel-20261201-054315-45408 (19.0.2.28.0, RESULT OK,
  154 s down), risky, nightly backups, five DBs at 19.0.2.28.0, 22 staff rows per company,
  `ai_debrief` off everywhere. Commits `44ae1070e` (told once), `c5d07fc80` (catalogue),
  `79fd242cf` (tests 1-3, 2.27.0), `8a839c7f0` (brand + test 4, 2.28.0). Suite on a fresh copy of
  live rize, SAME copy state: old code 25 failed + 3 errors of 604, new code 25 + 5 of 607 — the
  same set except the two icon-registry tests that cannot see pb_import_kit in the rehearsal
  layout (RF33/RF34 explain why it differs from F3's 8+3/594); rfit_f1..f4 76/76. Browser (Claude
  in Chrome, DEMO Talent Lead on rfitf4clone.payobook.com, light + one dark, console clean): 12
  shots in `outputs/rize-recruit-design-20261201/evidence/`. Restated workbook (Ready 20 / Ready —
  needs Rize to set up 7 / Needs something from Rize 8 / Not built 0; was 8/22/5) and client pack
  written. Live rize untouched (counts before = after). Copy, its filestore, the F3 leftover
  filestore and /tmp/rfit_* removed. Gotchas RF28-RF39.
- **F4b RF38 + dark filter panel** — LIVE ×5 2026-12-01 08:47 UTC: pb_hiring 19.0.2.29.0
  (pbrel-20261201-084409-80518, risky, nightly backups, RESULT OK, 169 s down). Commits
  `88b90892b` (RF38 + test 5), `26ebf7d0f` (filter panel dark tokens under `.pbhr`), `24c81a304`
  (ledger). Rehearsal on fresh rize copies, same state: new code 25 failed + 5 errors of 609, old
  code 25 + 3 of 608 — identical set apart from the two layout-only icon-registry tests; rfit_f4
  5/5. Walk re-run on the copy with the released code: 187 checks, 0 failed (the brand save now
  passes). Chrome: copy as DEMO Talent Lead — "Expects 1,000 INR / IDR / SGD" (evidence 11-*),
  dark filter panel (12-*); payobook.com QA session read-only — a VND candidate still reads
  "5,000,000 VND", console clean, no demo data touched. Copies and /tmp/rfit_* removed; live rize
  counts unchanged (4/4/0/0/0/0/4/32).
- **RF40 (F4b) Administrator-only screens for Rize's list** (read 1 Dec on payobook.com, QA
  session): Settings is locked for a talent lead. Head of HR for offers = Settings › Workflows ›
  Approval Matrix › People & backups (the step is called "HR lead"); outgoing mail = Settings ›
  System › Outgoing email › Outgoing email server; calendar app = Settings › Integrations ›
  Calendars › Calendar providers; login language = Access Studio › People & assignments › the
  person › Language. No screen found for connecting an AI service or for the papers deadline days
  (`pb_hiring.doc_deadline_days`, default 2 working days). The client pack says "send us" for these.
