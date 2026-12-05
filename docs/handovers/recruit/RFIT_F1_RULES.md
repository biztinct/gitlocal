# RFIT F1 — the rules that changed (handover for the implementing agent)

Read first, fully: `docs/handovers/recruit/RFIT_LEDGER.md` (binding rules 1–8, live
facts, rulings RF-D1…D11) and the gotcha sections of
`docs/handovers/recruit/RECRUIT_LEDGER.md`. Work ONLY in
`/Users/adity/Documents/GitHub/gitlocal-worktrees/recruit2` (branch `recruit2`).

Module: `pb_hiring` 19.0.2.23.9 → **19.0.2.24.0**. Touch `pb_doc_studio_hiring` only if
a test proves it needs it. All paths below are relative to `pb_hiring/` unless they
start with another module name. Line numbers were read on `origin/19.1` @ 4eb26dfac;
treat them as verified — do not re-derive, but do open the code before changing it.

## Scope

Eleven small-to-medium behaviour changes, all server-side with thin UI. Build them in
the order A → K; commit per letter.

## Binding non-goals

- No new set-up card (the Countries card is F2). No change to who may MOVE candidates
  (RC-D1). No change to approval-engine modules (`biz_approval_workflow`,
  `biz_approval_chain`) — adapt inside pb_hiring only.
- No change to e-sign provider code beyond the two state/agreement checks named in B.
- Do not touch internal email wording/language (F3). Do not delete any data.
- Do not make any external call, send any real email, or place any real envelope.

---

## A. The interview lock (REC-019, RF-D1) — the hero of this phase

**Rule.** Refuse a forward stage move for an applicant who has, on the same role, an
interview with `state == 'scheduled'` and `stop < now`. "Forward" for a move
`was → to` (both `hr.recruitment.stage`):

- `to.pb_family in ('open', 'done')` AND (`was.pb_family == 'closed'` OR
  `to.sequence > was.sequence`).
- Never locked: `to.pb_family == 'closed'`; same or lower sequence; stages without a
  `pb_key`; applicants with no requisition.

**Facts.**
- Interview model `pb.hiring.interview` (`models/interview.py:59`); `state` (181) with
  values in `hiring_common.py:240-246`; `stop` stored (105); `applicant_id` (68),
  `requisition_id` (65), `round_no` (80). Outcomes: `action_mark_done` (991),
  `action_no_show(by, note)` (949, `by` in `candidate`/`interviewer`), `action_cancel`
  (1018), `reschedule` (814). Nothing sets "done" automatically.
- Stage facts: `pb_key`, `pb_family` (journey.py:211-226), `sequence`; `OUTCOMES`
  (journey.py:41). No "is after" helper exists — add one.
- There is NO single move method. The only choke point is `hr.applicant.write()`
  (override chain: journey.py:388, hr_applicant_ext.py:54, hooks_p8.py:56,
  review_fixes.py ~118, visibility_policy.py:123, workflow_contract.py:246).
- The board verb `_act_journey_stage` (board_p1.py:261-345; overrides facade_p5.py:51,
  hooks_p8.py:289, registers_p9.py:290) moves first and then returns an
  `interview_prompt` (321-327, 343-344). JS: `moveTo` (static/src/js/hiring_board.js
  1847-1877) is optimistic and on an exception calls `fail(e)` + `reloadRole()`.
- Direct writers that bypass the verb: `_move_candidate_stage` (interview.py:795-809,
  inside `leg()` at 485 — errors are swallowed and logged); first-look
  `_pb_shortlist`/`_pb_reject`/`_pb_keep_in_touch`/`_pb_move_role` (journey.py:428-483);
  `action_pb_next_round` (hr_applicant_ext.py:219); automation `move_stage`
  (automation_p8.py:446, inside `leg` 561); offer drafted → `offer` (journey.py:505-510);
  joined (journey.py:512-518 via offer_closure.py:103); signed → `post_offer`
  (joining_p6.py:1030-1038 via leg 1018); did-not-join (joining_p6.py:1133-1150);
  close-other-finalists (hooks_p8.py:228); the stock form statusbar.

**Build.**
1. `hiring_common.py`: `P_INTERVIEW_LOCK = 'pb_hiring.interview_lock'`, default `'1'`.
2. New file `models/interview_lock.py` (import it LAST in `models/__init__.py` so its
   `write` runs first):
   - `hr.applicant._pb_open_interviews(self)` → recordset of this applicant's interviews
     on `self.pb_requisition…` (use the applicant's requisition link the board uses) with
     `state='scheduled'` and `stop < now`, oldest first.
   - `hr.recruitment.stage._pb_is_forward(self, was)` → the rule above.
   - `hr.applicant._pb_lock_reason(self, to_stage)` → `''` or the sentence:
     `"%(name)s's %(round)s on %(when)s has no result yet. Say how it went, then move them."`
     (`when` in the user's timezone, `round` = the interview's round/step label as the
     board shows it).
   - `write()` override: when `'stage_id' in vals`, the switch is on and the context
     does not carry `pb_lock_skip`, compute per record BEFORE calling super and raise
     `UserError` listing every locked candidate (one line each) — nothing is written for
     any record of the batch (atomic).
3. Bypass (`with_context(pb_lock_skip=True)`) ONLY in: `_move_to_post_offer`,
   `_mark_applicant_hired`, `_drop_candidate`, `_pb_close_other_finalists`,
   `_retire_stock_stages`. Everything a person triggers is locked, including offer
   drafting (journey.py:505) and the stock statusbar.
4. `schedule()` / booking: booking a NEW interview while an older one is unresolved must
   not half-succeed (today the stage write would be swallowed by `leg`). Pre-check in
   `schedule()` before anything is created: if the step's stage would be a forward move
   and `_pb_lock_reason` is non-empty → raise the same sentence. `reschedule()` is
   untouched (it never moves the stage).
5. Board verb: in base `_act_journey_stage`, BEFORE the loop, collect locked candidates;
   if any → move nobody and return
   `{'ok': False, 'locked': [{'applicant_id', 'name', 'interview_id', 'round', 'when'}]}`.
   Remove the after-the-fact `interview_prompt` branch for forward moves (keep nothing
   that says "moved" when it was not). `_workflow_execute` (workflow_contract.py:233-244)
   and `_act_finalist_decide` (facade_p5.py:728) must turn a `locked` answer into a
   UserError with the sentence. Automation rules: let the UserError reach the rule's
   existing catch so the run log shows the sentence.
6. Board UI (hiring_board.js / hiring_board_p1.xml + a small scss): when the move answer
   carries `locked`, put the card(s) back and open a compact dialog **"How did the
   interview go?"** — one row per locked interview (candidate, round, when) with three
   buttons: **Attended** (`mark_done`), **Candidate didn't come** (`no_show`,
   by=candidate), **Interviewer didn't come** (`no_show`, by=interviewer). When every
   row is answered the dialog retries the original move itself and shows the normal
   "Moved" toast with Undo. Esc/Cancel leaves everything as it was. The register screen
   (hiring_registers_p9.js:244) and the drawer stage-move form (`saveStageMove`, 937)
   use the same dialog. Keyboard: 1/2/3 answer the focused row.
7. Also relabel wherever the product still shows only "It happened / Nobody came" for a
   past interview (drawer Next box, board_p1.py:833-842 and its template) to the same
   three answers, so the vocabulary matches the client's (Attended / Candidate no-show /
   Interviewer no-show).
8. Set-up › Switches: add `interview_lock` to `SWITCHES` (board_p1.py:59-62), payload
   (980/1053), template (static/src/xml/hiring_setup.xml:158-171). Label: "A candidate
   waits until their last interview has a result". Help: "Attended, candidate didn't
   come or interviewer didn't come. The only lock in Hiring."

## B. Sign-offs that never block (REC-025, REC-035, RF-D2)

**Facts.**
- `pb.hiring.offer` (`models/offer.py:83`), states `hiring_common.py:380-392`: draft,
  submitted, manager_ok, hr_ok ("Agreed"), sent, accepted, declined, signed, joined,
  dropped, refused. Chain registered `offer_approval.py:39-47` (`submit_state=
  'submitted'`, `driven=('manager_ok','hr_ok')`); own ladder `offer.py:92-99`;
  `action_submit` (504-520); `_after_approval_transition` → `_on_approved` at hr_ok
  (535-567).
- Blocks: `action_send_to_candidate` (offer.py:600-637: `_offer_block_reason()` at 610,
  state in ('hr_ok','sent') at 613; `force` is accepted and ignored);
  `esign.py:97-104` (`action_send_esign`); `docusign.py:106-115`
  (`action_prepare_esign`, does not call super); `esign.py:52,103,168`.
- `_offer_block_reason` `requests_p3.py:1130-1153`; surfaced at facade_p3.py:73-77,200;
  board_p1.py:645,656,881-886; pb_hiring_a3.py:339; requests_p3.py:1202.
- Candidate link shows a closed page while state in draft/submitted/manager_ok/hr_ok/
  refused (offer.py:675).
- Engine: with a binding, `_approval_freeze` writes `submitted`
  (biz_approval_workflow/models/chain_shim.py:440-453) and `_approval_apply` writes the
  driven/final state (479-493); refusal writes `refused`; "send back" reverses to
  `draft` (93-94, 556). Final apply compares `_chain_revision_values`
  (offer_approval.py:101-111; engine.py:1108-1126).
- UI: Send button `static/src/xml/hiring_board.xml:1274` (only at hr_ok, disabled by
  `journey.offer_block_reason`), lock banner 1245-1248, empty-column text
  hiring_board.js:1732-1736, request page banner hiring_requests_p3.xml:46-52, back-office
  form offer_views.xml:70-72, signing button connections_views.xml:29.

**Build.** New parameter `P_SIGNOFF_ADVISORY = 'pb_hiring.signoff_advisory'`, default
`'0'`. Helper `advisory(env)` in hiring_common. When OFF nothing below changes.
When ON:
1. `_offer_block_reason()` returns `''`. Add `_offer_signoff_note()` returning the
   former sentence reworded as information ("The request for this role is still with
   … — recorded, it does not hold the offer.") for the payloads that want to show it.
2. New stored fields on the offer: `signoff_state` Selection `none / waiting / agreed /
   objected` (default none), `signoff_by_id`, `signoff_on`, `signoff_note`,
   `signoff_revision` (Char: hash of `_chain_revision_values()` when the opinion was
   given). Keep them in step in BOTH modes from the chain events (submitted → waiting,
   hr_ok → agreed, refused → objected) so the chip is always true.
3. Sending: `action_send_to_candidate` and the two e-sign entry points accept states
   `draft, submitted, manager_ok, hr_ok` (+ the existing later ones). Sending from
   `draft` first runs `action_submit()` so the sign-off is asked and people are told,
   then sends. All other checks stay (documents ready, candidate email, letter PDF,
   connection, signer review, hash, envelope).
4. **The kernel — a chain decision arriving after the offer went out must not move the
   offer backwards.** Once state is in `sent, accepted, declined, signed, joined,
   dropped`: an approval step/final → update `signoff_state='agreed'` (+ by/on), post
   "Sign-off recorded: agreed by X", leave `state` alone; a refusal → `signoff_state=
   'objected'` + note, to-do for the recruiter "X objected to the offer for Y: <note>",
   leave `state` alone; a send-back → same as objected. Read
   `chain_shim.py` `_approval_freeze/_approval_apply/_chain_state_write` and the refuse/
   reverse paths and implement this by overriding the offer's state-writing hook in
   pb_hiring (a `write`-level guard keyed on a chain context flag is acceptable if the
   shim offers no finer hook) — never by editing the shim. The engine's own request
   record must still end approved/refused normally. `_on_approved` must not re-prepare
   the letter or create a "Send the offer" to-do for an offer already sent.
5. Revision: if lines or start date change after an opinion (`signoff_revision` differs
   from the current hash), the chip reads "Agreed on an earlier version" and the offer is
   re-submitted for opinion on the next send. In advisory mode line edits are allowed in
   `draft, submitted, manager_ok, hr_ok` (today: draft only, pb_hiring_a3.py:548-566);
   e-sign locks (esign.py:200-207) stay.
6. UI: Send button shows in every pre-sent state; while `signoff_state` is waiting or
   objected the click asks once, in the existing confirm pattern: "Sign-off is still
   open (waiting for X). Send anyway?" / "X objected: <note>. Send anyway?" — the
   existing `force` argument carries the yes. Replace the lock banner and the "waits for
   the request" texts with a calm chip on the offer panel: `Sign-off: waiting for X` /
   `agreed by X · date` / `objected by X` / `agreed on an earlier version`. Same chip in
   the offers register row. Back-office form buttons follow the same visibility.
7. Switch in Set-up › Switches: "Sign-offs are recorded, they never hold an offer".
   Help: "Off: an offer waits until the request and the offer are agreed."

## C. Hiring request list + audit (REC-009/034, RF-D3)

Facts: validator `_missing_for_send_in` (requests_p3.py:701-722); page checklist
`_page_questions` (685-699) already knows `city`→`location`, `why`→`role_type`; rounds
are `step_ids` (requisition.py:42-83,199) saved from `focus_1..3` by `_save_focus`
(794-811); `remarks` (requisition.py:162) is in the autosave whitelist (64) but
`views/request_pages.xml` has no input; `_request_send_in` (835-866);
`_may_send_in` (requisition.py:508-522); the emailed page runs sudo
(controllers/request_pages.py:213-239).

Build: add to the validator `location` ("where the role is based"), `role_type` ("why
the role is needed") and "at least one interview step" (`step_ids`). Make
`_page_questions` and the validator read ONE shared list so they cannot drift. Add a
"Anything else we should know" (`remarks`, optional) textarea to the emailed page and
show it on the role's Details tab. New field `sent_in_for_id` is not needed — use the
existing `sent_in_by_id`/`manager_agreed_by_id` columns (check what they hold today) and
log on the role "Sent in by X for Y" whenever the sender is not the asked manager /
requester. Permissions unchanged.

## D. Over budget (REC-010, RF-D4)

Facts: `_flag_budget` (requests_p3.py:1027-1069), `_budget_people` (1023-1025),
signature dedupe `budget_flag_sig`; manager-of-user precedent `offer_approval.py:172-173`.

Build: `_budget_people()` = company list ∪ the hiring manager's manager, where hiring
manager = `asked_employee_id or requested_by_id`, manager = `.parent_id.user_id`
(active, internal, same company access); de-duplicate; if that manager is missing, log
one line on the role ("No manager is recorded above X, so only the budget people were
told"). Never raise. The mail/to-do body must carry requested, confirmed and excess
figures with currency (check the template; add what is missing).

## E. Country hand-off at send-in (REC-011, RF-D5)

Facts: `pb.hiring.country.rule` (country_rule.py:27-100; `ta_lead_id` etc. in
cover_routing.py:8-11); `_apply_country_rule` (requisition.py:763-787);
`_assign_recruiter` (requests_p3.py:410-421; silent when unchanged or self);
`_tell_recruiter_sent_in` (895-902); `_notify_recruiters` (requisition.py:789-839;
returns early — to-do included — when `notify_mail` is off; to-do has no dedupe);
`_on_opened` (692-694) notifies again; `_talent_leads()` (requests_p3.py:654-662);
`_todo` helper (68-81).

Build: one method `_hand_to_country_team()` called once per successful send-in (key the
dedupe on `manager_agreed_on`/a new `handed_on` datetime so a second send-in after
"not approved" tells again, a repeated call does not): apply the rule; give the
recruiter (unless they are the sender) and the rule's Talent lead (else, only when no
lead is named, `recruiter_manager_id`) a to-do "New hiring request: <role> (<country>)"
ALWAYS, and the existing emails only when `notify_mail` is on. No rule and no recruiter
→ write nothing to `recruiter_id`, give every `_talent_leads()` user one to-do "Choose a
recruiter for <role> — no one is set for <country>", and expose `no_recruiter: True` in
the role payloads so the board row/chip reads "No recruiter yet" (amber). `_on_opened`
keeps its email but its "Start hiring" to-do is de-duplicated through `_todo`.

## F. Referrals open on the final job description (REC-013, RF-D6 part 1)

Facts: `_open_referrals` (requisition.py:841-848) called from `_on_opened` (695);
announce `_announce_referrals` (requests_p3.py:438-467, gated by `referral_announce`);
`action_make_final`/`_become_current` (jd.py:111-178) do not touch referrals;
`_apply_confidential` (requests_p3.py:502-517); manual toggles `_act_toggle_referrals`
(pb_hiring.py:685-693, no confidentiality check) and `_act_p7_referrals`
(facade_p7.py:237-245); portal list `_open_roles` (controllers/portal.py:61-71).

Build: `wanted` additionally requires `state == 'open'` and a current final JD
(`jd_current_id` in state `final`). Call `_open_referrals()` from `_become_current` as
well as `_on_opened`; announce only on the False→True edge and only once per role (new
`referral_announced_on`). `_act_toggle_referrals` refuses a confidential/sensitive role
with a sentence and, when there is no final JD, answers "Referrals open by themselves
when the job description is final." Existing roles: no data change (rize has none open
with referrals; payobook demo roles keep their current flag — do not flip them in a
migration).

## G. Competing referral claims (client thread C7, RF-D6 part 2)

Facts: `pb.hiring.referral` (referral.py:28; extra fields journey.py:548-558); `refer`
chain (hooks_p8.py:265 → journey.py:561-599 → requests_p3.py:1387-1392 →
referral.py:108-146 → `_make_applicant` 149-183); duplicate matcher
`_pb_find_duplicate` (forms_p2.py:859-874: email_normalized OR phone, same company, 6
months, any role).

Build: in the base `refer` (referral.py), before `_make_applicant`, look for an existing
applicant ON THE SAME ROLE (active or not) by normalised email, else sanitised phone.
If found: create the referral row linked to that applicant with new fields
`is_later_claim=True`, `credit=False`; do not create an applicant, do not change its
source; tell the recruiter once ("<employee> also referred <candidate>, who is already
on this role (first: <who/what>, <date>)"); the employee's "My referrals" row reads
"Already put forward — recorded". Otherwise as today with `credit=True`. Guard the
race: take a row lock on the requisition (`SELECT … FOR UPDATE`) around match + create.
Talent-lead verb `referral_credit` (payload `referral_id`, `reason` required) moves
`credit` to the chosen claim and logs who/why on the candidate. Show on the candidate
drawer's source line: "Referred by A (credit) · also B, 2 Dec". Agency submissions keep
their own existing cooling rule — untouched.

## H. Finalist flags (REC-022, RF-D7)

Facts: `_act_finalist_decide`/`_undo` (facade_p5.py:728-781), `FINALIST_KEYS` (37),
`get_finalists` (661-726), `selected_applicant_id` (requisition.py:212).

Build: stored Boolean `pb_decide_flag` on hr.applicant. On `choose`: set it on every
other active applicant of the role whose stage key is in `FINALIST_KEYS`; return their
count so the toast says "2 other finalists are waiting for your decision". Clear on:
any stage move of that applicant, `warm`/`no` decision, undo of the selection. Show an
amber chip "Decide" on the board card and in the finalists view next to the two existing
actions (keep for later / not selected). No mail.

## I. Feedback chase order (REC-020, RF-D9)

Facts: `_tell_lead_late_feedback` (hiring_automation.py:372-393), fields
`urgent_sent_at`, `lead_told_at` (panel_feedback.py:122,151), `_chase` (600-635).

Build: the lead query additionally requires `urgent_sent_at` set and
`urgent_sent_at <= now - lead_late_days`. (rize value set in the migration.)

## J. Private-note sharing switch (REC-037, RF-D10)

Facts: record rule `rule_note_own` (security/recruit_p4_security.xml:26-31), reader
filter facade_p4.py:757-763, `_notes_payload` (766-794), `_act_note_add` (819),
`_act_note_share` (842-854), JS/XML hiring_privacy_p4.js:193-243,
hiring_privacy_p4.xml:84-125.

Build: `P_NOTE_SHARING = 'pb_hiring.note_sharing'` default `'1'`. When off: payload
`can_share=False` and no share targets; add/share verbs ignore/refuse user ids ("Notes
here are for you and the talent lead only."); the facade reader filter ignores
`shared_user_ids`; the record rule stays (ORM-level reads of old shares are not
reachable from any screen once the facade filters — state this in the report; do NOT
delete share rows). Switch in Set-up › Switches: "A recruiter's note can be shared with
a manager or panellist".

## K. Role opening date + migration (REC-029, RF-D11)

Facts: only `_on_opened` stamps `opened_on` (requisition.py:682-683).

Build: in the requisition `write`, when `state` becomes `open` and `opened_on` is empty,
stamp today. Migration `migrations/19.0.2.24.0/post-10_rfit_f1.py`:
1. roles in `open/filled/closed` with no `opened_on` → `create_date::date`;
2. initialise `signoff_state` from the current offer state;
3. `if cr.dbname == 'rize'`: set `pb_hiring.signoff_advisory`='1',
   `pb_hiring.note_sharing`='0', `pb_hiring.lead_late_days`='1'.
Idempotent; logs counts.

---

## Tests (new file `tests/test_rfit_f1.py`, tag `rfit_f1`; fixtures: clone
`InterviewCase` tests/test_interviews.py:38-135, `OfferCase` tests/test_offer.py:44-128,
`P3Case` tests/test_requests_p3.py:20-95; past interviews are made by scheduling for
tomorrow then `sudo().write({'start':…, 'stop':…})`)

1. Past arranged interview → board move forward returns `locked`, stage unchanged, no
   stage log, no mail.
2. Same → direct `write({'stage_id'})` raises; `action_pb_next_round` raises.
3. After Attended / candidate no-show / interviewer no-show (three sub-tests) the same
   move succeeds.
4. Move to a closed stage and a backward move succeed with the interview still open.
5. Future interview, cancelled interview, rescheduled-away interview do not lock.
6. Bulk of three with one locked → nobody moves, answer names the one.
7. Switch off → no lock anywhere.
8. Booking the next round while the last is unresolved raises before creating anything.
9. Signed offer still moves the candidate to Post-offer with an open past interview.
10. Automation `move_stage` on a locked candidate: no move, run log carries the sentence.
11. Advisory OFF: existing behaviour (request not agreed → refused; offer not hr_ok →
    refused).
12. Advisory ON: request `writing`, offer `draft` → send works, offer ends `sent`,
    `signoff_state='waiting'`, approvers were asked.
13. Advisory ON: approver agrees after sending → state stays `sent`, signoff `agreed`,
    no second letter, no "Send the offer" to-do.
14. Advisory ON: approver refuses after sending → state stays `sent`, `objected`,
    recruiter to-do with the note.
15. Advisory ON: e-sign prepare + send from `submitted` pass the agreement checks
    (provider mocked as in tests/test_docusign.py).
16. Advisory ON: lines changed after agreement → chip data says earlier version.
17. Unauthorised user (not recruiter/lead) still cannot send; missing candidate email
    still refuses.
18. Send-in refuses without location / role type / a step, names each; passes with them;
    emailed page and in-app use the same list.
19. Recruiter sends in for a manager → role log says who for whom.
20. Over budget → budget people + manager's manager told once; same figure again → no
    second; no manager above → still succeeds, one log line.
21. Send-in with a country rule → recruiter + Talent lead to-dos once; sender-recruiter
    gets none but the lead does; repeated call tells nobody; no rule → Talent leads
    to-do + `no_recruiter`.
22. Open then final JD, and final JD then open → referrals open exactly once, announce
    once (with `referral_announce` on); confidential → never; made confidential later →
    closes.
23. Two employees refer the same person to one role → one applicant, two referral rows,
    first has credit; a person who applied through careers then is referred → no second
    applicant, referral is a later claim.
24. `referral_credit` moves credit, needs a reason, Talent lead only.
25. Choose a finalist → others flagged; undo → cleared; deciding one → cleared for it.
26. Lead is told about late feedback only after the reminder and the delay.
27. Note sharing off → share refused, shared reader no longer sees the note, author and
    lead do.
28. Any path to `open` stamps `opened_on`; migration backfill is idempotent.

Then update the existing tests that assert the old behaviour — expected:
`test_board_p1.py` (direct write has no gates 140-145), `test_journey.py` (29-43),
anything asserting `interview_prompt`, and the three `_offer_block_reason` tests keep
passing because the default is OFF. Run the WHOLE pb_hiring suite, not only the new tag.
Known pre-existing failures to expect (Codex, 30 Nov, do not chase beyond a note):
3 CV-sharing token tests, 4 menu/set-up-card order tests, 1 board onboarding branding
text, 1 cover approver wording, 1 waiting-automation count.

## Running tests / rehearsal

Use a throw-away copy of rize on the server (recipe: RECRUIT_LEDGER RC22, RC23, RC50
and the "October 2026 client workbook review" clone notes): restore last night's rize
backup (`sudo ls /odoo/nightly-backups`) as `rfit_f1_clone`, revoke CONNECT / switch
`ir_cron` and `ir_mail_server` off immediately, run odoo-bin with
`--addons-path=/tmp/rfit_f1_addons,/odoo/odoo-server/addons -d rfit_f1_clone -u
pb_hiring --test-tags …  --stop-after-init --http-port=<free> ` so the live addons are
never touched. **Drop the clone (`dropdb --force`) and `/tmp/rfit_f1_addons` when
done** — every database on that box is reachable from the internet. The server has
3.8 GB RAM: one test run at a time, and not while another session's release is running
(check `/opt/deploy-notes.md`).

## Release

`git fetch && git rebase origin/19.1`, re-run the new tag, then from the worktree:
`WHO=ClaudeRFIT tools/release.sh risky pb_hiring pb_hiring` (tier risky: stored fields +
migration; it uses last night's backups). Read its RESULT line and timings.

## Verify live (Chrome, QA login in memory note "payobook-qa-login" — ask the parent
session if you do not have it; do not invent credentials)

On payobook.com (demo data, light and dark, console clean):
- V1 drag a demo candidate with a past arranged interview forward → the "How did the
  interview go?" dialog; answer → the card lands; reload → still there.
- V2 Set-up › Switches shows the three new switches; toggling Undo works.
- V3 finalists: choose one → the others show "Decide".
On rize (read-only checks by SQL/RPC, no browser walk needed): the three parameters are
set; `latest_version` = 19.0.2.24.0 on all five DBs (the script prints this).

## Report back (your final message — this is all Fable reads)

1. Per letter A–K: done / partial / not done, with the commit hash.
2. Test numbers 1–28: pass/fail each; whole-suite totals before and after; every
   existing test you changed and why.
3. The exact mechanism you used for the B.4 kernel (which hook, why it cannot
   regress a sent offer, what the engine record ends as).
4. Release RESULT line, per-DB versions, down time; clone dropped (yes/no).
5. V1–V3 results with what you saw; console errors if any.
6. Every deviation from this document and every string you were unsure of.
7. New gotchas (also appended to RFIT_LEDGER.md as RF1…), and anything F2 should know
   (fields/verbs/payload keys you added).
If you are blocked on anything destructive or ambiguous, stop and report instead of
guessing.
