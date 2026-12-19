# APPROVALS P8 — report (several HR leads, stuck requests re-try)

Built from `APPROVALS_P8_HANDOVER.md` (owner rulings O1, O2 of 2026-12-10) plus the coordinator's later design
point (a group of one whose person sends in their own request must say so plainly). Worktree `approvals-p8`,
local only: nothing pushed, nothing released, no server touched. Rebased onto `origin/19.1` after the
"Approval Matrix country rules" landed in the same two modules (see "Rebase").

## What was built

| Part | Where |
|---|---|
| Group helpers: `_members()` (a group's people, else the holder; never the backup), `_first_member()` (the one person a single-holder reader names) | `biz_approval_workflow/models/responsibility.py:51-71` |
| Writers that only know one holder keep working: `create` with a holder only → a group of one; `write` of `user_id` alone REPLACES a group of one and ADDS to a real group; people added to a group are seated on what already waits | `responsibility.py:73-128` |
| Group resolution flags its people (`pool`); a group never reads the stored backup | `biz_approval_workflow/models/engine.py` `_people_payload` (~370), `_resolve_step_people` role branch |
| Independence for a group (`_conflict_pool`): a member who sent it in / prepared it / is its subject steps aside (no seat, no "your turn"); the others decide. Everyone conflicted → all keep their seats, request NOT blocked, one plain note. A group of ONE: "<name> is the only person in the group for this step and sent this in, so nobody can approve it yet. Add a second person to the group in People & backups." | `engine.py` `_conflict_pool` (~559), `_independence_issue` (preview) |
| Escalation to a role that is a group tells its people, not the unused backup | `engine.py` `_escalate_to` |
| `repair` split: gated `repair` + internal `_repair_blocked(request, quiet)` — locks, resolves every stuck step first, all-or-nothing, independence applied, moves on through `_activate_next`; still stuck → nothing written (manual button only refreshes the sentence when it changed) | `engine.py` `repair` / `_repair_blocked` (~1585-1690) |
| Hourly job `_cron_retry_stuck`: one count query when nothing is stuck, oldest first, 200 per run (`_RETRY_BATCH`), a savepoint per request, failures logged and skipped, never raises | `engine.py` (~1693-1728); job `biz_approval_workflow/data/ir_cron_retry.xml` (noupdate, active, 1 hour, "Approvals: re-try stuck requests") |
| Run once at upgrade end | `biz_approval_workflow/migrations/19.0.1.10.0/end-retry_stuck.py` (an `end-` script: other modules decide who can hold a seat) |
| People added to a group get a seat on open requests that resolve to that very row (not joint steps, not a member who was part of the request, never twice); an active step tells them through the usual "your turn"; a stale "nobody can approve it yet" note is dropped | `engine.py` `_seat_added_members` (~1730) |
| HR lead becomes a group: data flag for new installs; existing databases by post-migration (SQL, idempotent, no `write_date`, no write hooks): flag set, each row's holder becomes the only member, backup kept | `pb_approval_config/data/roles.xml`, `models/hr_lead_pool.py`, `migrations/19.0.1.11.0/post-hr_lead_pool.py` |
| People & backups: "Any one of …" from `_members()`, `pool_ids` so Change opens with the group ticked, `pool_single` quiet hint ("Only one person. If they send in their own request, nobody can approve it until a second person is added."), "Covered by" names a whole group; save: every group member must be able to hold a seat (for system administrators too — before P8 they were not checked), at least one person, the stored backup is not wiped by a group save, `added_to_waiting` count drives the new toast | `pb_approval_config/models/matrix_facade.py` (`_seat_payload` ~930-950, `set_responsibility` ~975-1085), `static/src/js/people_tab.js`, `static/src/xml/people.xml` |
| Inbox card: "Nobody can approve it yet" badge + the sentence in place of "Waiting for <them>"; "Move it" candidates include a group's people | `pb_approval_config/models/inbox_facade.py` `_card`, `_move_candidates`; `static/src/xml/inbox.xml` |
| Readers outside the approval modules | see the reader table |
| Words | vi_VN + id_ID (+ `.pot`) for every new string; cron name too |

## Reader table (every place that assumed ONE HR lead)

| Reader | Before | Now |
|---|---|---|
| Engine `_resolve_step_people` (role step) | group → `pool or user_id`; single → holder + backup | group → `_members()`, no backup, flagged as a group |
| Engine `_conflict_swap` / `_independence_issue` | per person: backup swap or "only person named… name a backup" | group → `_conflict_pool` (above) |
| Engine `_escalate_to` (late, `to_role: hr_lead`, used by the leave route) | holder + backup | the group's people (backup unused) |
| Engine `validate_for_publish` "no backup" warning | skipped groups | unchanged (confirmed by test) |
| Engine `_late_reassign` | seat backup | unchanged: group seats carry no backup |
| `exception_grant.permits` | `user_id | pool_user_ids` | unchanged (already group-aware) |
| `seed_helper.fill_role_from_group` (leave, other seeds) | holder + backup | unchanged code; `create` makes it a group of one (backup stored, unused) |
| People & backups grid / Change / save | single holder for HR lead | "Any one of", multi-pick prefilled, hint for one person |
| Inbox `_move_candidates` | `user_id | backup` | `_members() | backup` |
| Inbox card `waiting_for` | seat names | unchanged; plus the "nobody can approve" line |
| Matrix spreadsheet import `resolve_person` | writes `user_id` | unchanged code; `write` replaces a group of one / adds to a group |
| `pb_demo` demo walk seats, `pb_tenants` bank approver | write `user_id` | unchanged code; same `write` rule (bank approver is `finance`, not a group) |
| `pb_hiring` `pb.hiring.requisition._agree_holders_names` | first holder names | every HR lead's name |
| `pb_hiring` `pb.hiring.bgv._hr_lead_users`, `pb.hiring.offer._hr_lead_users` (adverse BGV mail, joining tells) | `mapped('user_id')` | `_members()` |
| `pb_hr_comm` `_hr_lead_for` (default person for announcements) | holder | the first-named person (one person by design) |
| `pb_hr_comm` `_hc_is_hr_lead` (late change window) | holder only | any HR lead (`_hr_leads_for`) |
| `pb_lifecycle` "An existing responsibility" owner (`_resolve_owner_on`, stage check, studio validation, role list) | groups refused → every Studio step naming HR lead would have broken | groups allowed; resolves to the first-named person (same person as before); "A team" still reaches anyone |
| `pb_lifecycle` team / late-role readers | already group-aware | unchanged |
| `pb_training` `_hr_users` | already unions holder, backup, group | unchanged |
| `pb_payruns` `_payroll_owners` | payroll manager, not HR lead | unchanged |
| `pb_records` `_finance_holders` | finance | unchanged |
| `pb_timeoff` `_pb_hr_lead` (backdated-leave alert: "a to-do and an email, to one person, once") | `row.user_id` | unchanged (not touched): `user_id` stays the first-named person, so one person is still told |
| Inbox / PayAI "Needs you", pay-run "waiting for", `pb_me_team` portal approvals | read SEATS | unchanged: several seats were always shown ("A or B") |

## What is sent to whom when a request un-sticks

Exactly the fresh-step path (`_activate_next`), once (outbox dedupe `your_turn-<request>-<step>-<user>`):
- each person now asked on the step that opens gets one "your turn" queue row; the 5-minute delivery job then
  - staff login: a note on the request addressed to them (a mail notification only if their preferences and the
    database's outgoing mail allow it) and a to-do;
  - manager with an employee-home login only (portal supervisor): one email "Your approval is needed: <title>"
    with a link to `/my/team/approvals/<id>` (`pb_me_team`), queued in the mail queue; on databases with outgoing
    mail off it is never sent;
  - a person covering through a hand-over: their "covering" notice instead;
- the request's own trail: two events ("… is waiting for a decision", "… can go ahead again") and the state
  tracking line Stuck → Waiting (an internal note, nobody is notified).
Nothing else; no new mail of any kind was added. A second run finds nothing and sends nothing.
Adding a person to a group: the same single "your turn" for that person when the step is waiting now.

## Per-database effects to expect at release

- HR lead rows: flag set, each row's holder becomes the only member. Nothing changes for anybody until an
  administrator adds a second person. Log line `HR lead is a group now — flag set 1, N row(s), N filled …, B
  active row(s) carry a backup the group will not use`. Live counts were read 2026-12-10 08:08 (handover): rize
  has a company-wide row WITH a backup → B ≥ 1 on rize; the release note must tell the owner to add that person
  to the group if wanted. **Changed behaviour:** before P8, when the HR lead sent in their own request the backup
  decided it; now the request says "nobody can approve it yet" until a second person is in the group.
- Stuck requests (live 2026-12-10: payobook 1, p0clone 2, rize 2): those whose manager can now hold a seat move
  on at the end of the upgrade (log `approval re-try at upgrade: X moved on, Y still stuck`); the rest stay as
  they are and are tried hourly.
- Local proof (T8): one stuck leave on a copy of the released code cleared at upgrade, nothing else changed.

## Tests

Local, `~/odoo19`, fresh copies of `sf_t2_base` per run, modules
`biz_approval_workflow, pb_approval_config, biz_access, pb_timeoff, pb_me_team, pb_hiring, pb_lifecycle,
pb_hr_comm` in `-u` and `--test-tags`.

| Run | Code | Result |
|---|---|---|
| before | `62804adde` (handover commit) modules, exported | 1,606 tests: 20 failed, 18 errors — 30 names |
| after | P8 before the rebase (`3851662b6`) | 1,643 tests: 20 failed, 12 errors — 26 names; **0 new names**; the 37 new tests all pass |
| rebased | P8 on `origin/19.1` (country rules), `biz_approval_workflow` + `pb_approval_config` | 119 + 210 tests: the 4 known names only (see below); the country rules' new test and the 2 interaction tests pass |
| final | after the inbox-card change (last code), same two suites on a fresh copy | 119 + 210 tests: the same 4 known names only; every P8 test passes |

The 4 names failing only in "before" are NOT fixed by P8 — they are artefacts of running the old code from a
partial export: `TestApprovalStaticContract.test_u01_every_icon_exists_in_the_shared_registry`,
`…test_u01_the_area_icons_the_server_sends_all_exist`, `TestRecruitForms.test_20_every_icon_is_in_the_shared_registry`
(read `pb_import_kit/static/src/js/import_icons.js` next to themselves) and
`TestWorkflowStudio.test_wf2p5c_t8_isolation_guards_and_plain_words` (reads `pb_me_expense/…`); the export held
only the 8 tested modules. The files exist in the worktree, so the same tests pass there.

The 26 names failing in both runs (known baseline): TIMEOFF2's names (`TestHolidaysFacade.*` ×2 incl. the
December-only one, `TestLeaveRules.*` ×6, `TestTimeoff.test_03/05`, `TestMyTeamPages.test_mt6*` ×2), plus
`TestApprovalStaticContract.test_the_look_invents_no_colour…`, `TestInboxFacade.test_u10_an_arranged_exception…`,
`TestSeed.test_u12_running_the_seed_again…`, `TestVietnameseIsComplete.test_u13_…` (its list identical before and
after), `TestWorkflowStudio.test_wf2p5b_p1_english_is_byte_identical` (month in a golden file), `TestClientReview…`,
`TestRecruitJoining.test_11…`, `TestRecruitPrivacy*` ×4, `TestTheCover.test_t7…`, `TestTheOffer.test_t4*` ×2.

| # | Test | Result |
|---|---|---|
| T1 | flag set by upgrade, idempotent | Pass — `TestP8HrLead.test_t1_the_upgrade_sets_the_flag_once` (flag reset by SQL; first run sets it and fills; second run 0/0; row `write_date` unchanged); also on the T8 copy: `flag set 1, 2 row(s), 2 filled, 0 with a backup` |
| T2 | holder only member; backup kept, unused | Pass — `TestP8Groups.test_t2_a_group_of_one_from_a_holder_and_the_backup_is_never_used`, `…test_t2_a_holder_written_alone_replaces_a_group_of_one`, `TestP8HrLead.test_t2_the_holder_is_the_only_member_and_the_backup_is_unused`, `…test_t2_saving_a_group_does_not_wipe_the_stored_backup` |
| T3 | the five group rules | Pass — first decision closes for all, nobody twice (`test_t3a_the_first_decision_closes_the_step_for_everyone`, `test_t3a_a_refusal_also_closes_it_for_everyone`); a member who sent it in steps aside, others decide (`test_t3b_…`); everyone conflicted says so (`test_t3c_when_everyone_was_part_of_it_the_request_says_so` — group of one, `test_t3c_two_members_both_part_of_it`, `test_t3c_adding_a_second_person_mends_it_and_drops_the_note`); removal leaves it to the rest (`test_t3d_…`); portal login refused (`TestP8HrLead.test_t3_a_self_service_login_that_cannot_hold_a_seat_is_refused`, client admin AND system administrator); preview (`test_t3_preview_says_nothing_while_somebody_in_the_group_is_free`); screen (`TestP8HrLead.test_t3_any_one_of_on_people_and_backups`); owner's point (`TestP8HrLead.test_p8_a_group_of_one_says_so_on_the_request_and_on_the_screen`) |
| T4 | person added while a request waits | Pass — signatory did nothing before (seat added now): `test_t4_a_person_added_can_decide_what_is_already_waiting`, `test_t4_not_for_someone_who_was_part_of_it_nor_a_joint_step`, `test_t4_a_joint_step_keeps_the_people_it_was_given`, `test_t4_another_company_is_not_touched`, `TestP8HrLead.test_t4_a_person_added_on_screen_can_decide_what_waits` (toast count, both inboxes, first person's list clears) |
| T5 | readers | Pass — `test_t5_escalation_tells_the_whole_group`, `test_t5_validate_does_not_ask_a_group_for_a_backup`, `test_t5_members_and_first_member`, `TestP8HrLead.test_t5_move_it_offers_everybody_in_a_group`, `…test_t5_covered_by_names_the_whole_group`, `pb_hiring TestP8HrLeads.test_p8_every_hr_lead_is_named_and_told`, `pb_hr_comm TestP8HrLeads.test_p8_any_hr_lead_counts_and_one_is_the_default`, `pb_lifecycle TestP8GroupRole.test_p8_the_hr_lead_is_offered_and_a_step_naming_it_runs`. No test needed: `pb_training` / `exception_grant` / seat-based screens (already read every member or every seat); `pb_timeoff` backdate alert (one person by design, `user_id` kept); `pb_payruns`, `pb_records`, `pb_tenants` (not the HR lead) |
| T6 | the job | Pass — `TestP8Retry.test_t6_the_job_exists_hourly_active_and_noupdate`, `…nothing_stuck_costs_one_query` (assertQueryCount 1), `…it_moves_on_once_the_people_can_be_found` (+ second run: snapshot identical), `…still_stuck_is_left_exactly_as_it_was` (snapshot: state, reason, lock, write_date, notes, steps, seats, events, outbox, messages), `…one_that_fails_does_not_stop_the_rest`, `…bounded_oldest_first`, `…the_button_is_still_gated_and_does_the_same` |
| T7 | leave end to end | Pass — `pb_me_team TestP8StuckLeave.test_t7_a_stuck_leave_moves_on_and_the_manager_approves_it`: portal leave approver with no report → leave stuck "No manager is recorded…"; job leaves it; manager gains a direct report; job → manager seat open, `hr_leave_approval_seat_rel` row present (pb_timeoff's own hook, pb_timeoff untouched), one "your turn"; second run nothing; manager approves through `pb.me.team.decide` (what the portal page calls) → leave validated |
| T8 | upgrade run-once on a kept copy | Pass — copy of `sf_t2_base` brought to `origin/19.1` (biz_approval_workflow 19.0.1.9.6, pb_approval_config 19.0.1.10.11), one stuck leave made on it (portal manager, then given a direct report). SQL snapshot of every request, step, seat, leave, leave-seat row, messages per request/leave, outbox, events per request, mail queue, activities; upgrade to P8; snapshot again. `diff`: ONLY that request (blocked → pending, lock 1 → 2), its step (blocked → active), one new open seat for the manager, its leave's mirror row (+ the leave's `write_date` from that mirror write; state unchanged), +1 message on that request (state tracking), +1 outbox "your turn" for the manager, +2 events. Every other row identical. Log: `1 request(s) moved on, 0 still stuck` |
| T9 | full suites | Pass — see the runs above: no new failing name |
| T10 | translations | Pass — `PoFileReader` reads all five files (biz_approval_workflow vi 265 / id 27 rows; pb_approval_config vi/id/pot 1,013 rows), `polib` finds no duplicates, `msgfmt --check-format` clean before and after; no msgstr says "Odoo"; the browser bundle `/web/webclient/translations?lang=vi_VN` carries the new words |
| T11 | browser | Pass with limits — below |

### T11 browser (headless Chrome via Playwright, local P8 copy, walk logins made on the copy only)

Seen, desktop 1,440 px, console clean on every screen:
- People & backups: HR lead "1 · Any one of DEMO Hana Lead · A group — any one of them may decide" with the hint
  "Only one person. If they send in their own request, nobody can approve it until a second person is added."
- As Hana: her own request card "Nobody can approve it yet" badge and "DEMO Hana Lead is the only person in the
  group for this step and sent this in, so nobody can approve it yet. Add a second person to the group in People &
  backups."; the other request "Awaiting your approval · Waiting for DEMO Hana Lead".
- Change opened with Hana ticked; Ben searched and ticked; Save → toast "Saved. The people you added can also
  decide what is already waiting for this group."; the row "2 · Any one of DEMO Ben Lead, DEMO Hana Lead", hint gone.
- As Ben: both requests in his list; approved the waiting one ("Recorded. Thank you."); Hana's list no longer has it
  (her seat closed); Ben approved Hana's own request too.
- Stuck request "Stuck · Nobody holds "Country director" for Walk yet." in the administrator's list; a director
  named, the job run (shell, as the cron would: 1 moved, second run 0) → the card shows "Waiting for DEMO Ben Lead".
- Vietnamese (language switched in the top bar): "Con người & người thay thế", "Bất kỳ ai trong DEMO Ben Lead, DEMO
  Hana Lead", "Một nhóm — bất kỳ ai trong nhóm cũng quyết định được".
- Phone 390 px: People & backups and the inbox — page 390/390 wide, no sideways page scroll; the people table
  scrolls inside its own frame (as before).

Not seen on screen: the one-person hint and the "nobody can approve" line IN Vietnamese (the group had two people
by then; their words are in the Vietnamese bundle, checked); the hourly job firing by itself (run from a shell —
the same method the job calls); the employee-home approve page for a portal manager (T7 covers it in code).
Known, unchanged: a conflicted person keeps "Awaiting your approval" on their own request once somebody else in
the group can decide it (pressing Approve is refused with the existing sentence).

## Rebase onto origin/19.1 (country rules)

`origin/19.1` gained "Route an approval step by the employee country of work" (620bad066, 504f907aa:
biz_approval_workflow 19.0.1.9.6, pb_approval_config 19.0.1.10.11). Conflicts: the two manifest versions (kept
P8's 19.0.1.10.0 / 19.0.1.11.0, above theirs) and `pb_approval_config/tests/__init__.py` (kept both imports).
`engine.py`, `matrix_facade.py`, `definition.py` merged without conflict; both behaviours kept.
Interaction: a country step names ONE person per country (or the employee's manager) — never a responsibility —
so it never resolves a group; an HR-lead step on the same route still reaches the whole group
(`TestP8HrLead.test_p8_a_country_step_and_an_hr_lead_step_together`). A country step stuck for want of a manager is
re-resolved by the hourly job from the request's frozen facts once the manager exists
(`TestP8HrLead.test_p8_a_stuck_country_step_moves_on_by_itself`). Their `TestCountryApprover` passes.

## Deviations (with reasons)

1. **Writers that only set the holder** (import, seeds, demo, tests) keep their meaning through
   `responsibility.write`: a group of one is replaced, a real group gains the person. Without it the engine would
   have kept reading the OLD person from the group list.
2. **A conflicted group member gets no seat** when another member can decide (so no "your turn" they cannot act
   on); when all are conflicted all keep seats with a note (warning, never a block).
3. **"Same sentence the signatory pool uses"**: there was no group sentence — the signatory got the single-holder
   "name a backup" sentence, wrong for a group. Both now share the new group sentences.
4. **Removal does not touch requests already waiting** (the removed person keeps that seat; the others decide), in
   line with "anything already under way keeps the people it was given"; adding does seat (owner's ask).
5. **Re-try is all-or-nothing** (and a pending step with no seats counts as stuck), so a still-stuck request is
   untouched; the manual button keeps its gate and also refreshes the sentence. Repair now also applies the
   independence rule, as at submission.
6. **The job is `noupdate`** (handover) though the two older jobs are not.
7. **Workflow Studio**: a step naming the HR lead goes to the first-named person, not the group ("A team" does);
   every role, groups included, is listed under "An existing responsibility".
8. **System administrators** are now refused a group member who cannot hold a seat (before P8 only a client's admin was).
9. Owner's later point: the "nobody can approve it yet" line on the inbox card and the People & backups hint.

## Modules and versions

`biz_approval_workflow` 19.0.1.10.0, `pb_approval_config` 19.0.1.11.0, `pb_hiring` 19.0.2.31.11, `pb_lifecycle`
19.0.1.22.5, `pb_hr_comm` 19.0.1.2.1. `pb_me_team`: a test file only, no version bump. `pb_timeoff`: untouched.

## Suggested release

`tools/release.sh risky biz_approval_workflow,pb_approval_config,pb_hiring,pb_lifecycle,pb_hr_comm upgrade` — data
migration on approval rows and an at-upgrade re-try that moves live requests on. The release note tells the owner:
which databases had an HR-lead backup (from the log line), that a second HR lead must now be added where the HR lead
files their own requests, and how many stuck requests moved on.
