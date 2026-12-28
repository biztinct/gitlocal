# PAYAI DESK ledger — rules, facts, traps (every handover points here; add a row when a new trap is hit)

## Rules for every worker
- R1 Work only in `/Users/adity/Documents/GitHub/gitlocal-worktrees/payaidesk` (branch `payai-desk`). Do not commit,
  push, deploy, release or start other agents. Do not touch the server. The orchestrator commits.
- R2 The word "Odoo" never appears in anything a user can see (labels, tooltips, placeholders, toasts, errors,
  `string=`, `help=`, emails, `.po` msgstr). Technical identifiers, comments and logs are exempt.
- R3 Every user-facing sentence: very easy English, short, no code words. Vietnamese beside every new English string
  (the content JSON holds `{en,vi}`; edit `docs/tutorial_poc/author/data.js`, then `gen_learn_data.py` and `--check`,
  never the generated JSON by hand — PAYAICALM C13). Protect `vi_VN.po` (C6).
- R4 Look: Inter, `#5A4BB0` primary / `#EDEAF8` soft, amber `#FDF0DD`/`#B45F06`, Lucide icons from the existing
  sprite, no emoji, no gradients. ONE solid primary button in view per card.
- R5 Never sudo to read business data for an answer. Bookkeeping only (usage rows, sessions) may sudo.
- R6 Screens are shared by all tenants: no customer name or data in code, tests, labels or examples.
- R7 Do NOT bump manifest versions (the orchestrator bumps them in the ship commit; PayAI ledger PA41/PA57). Say in
  your report which modules you changed and whether any got a new stored field or data file. Never edit vendored
  standard addons (`web`, `hr*`, `mail`, `portal`, `website*`, ...).
- R8 Read `docs/handovers/payaicalm/PAYAICALM_LEDGER.md` C1–C17 before touching pb_learn coach files. Key ones:
  controls use `data-act` (C2); new cards are pushed only via `openHelper({card})` (C10); nothing between the
  message loop and its div (C17); PayAI suites stub `guide_panel` (C16); test with the Guide switch on and off (C4).
- R9 Tests: node suites run locally (`PB_SRC_ROOT=<worktree> node pb_learn/tests/js/<name>.test.mjs`). Python tests
  need a local database: the recipe is in `docs/handovers/mobileapp/MOBILEAPP_P1_CHECK.md` and ledger T5 there
  (build a copy from the local database `ts_s5_walk`; base system at `~/odoo19`). Name your copy `pdesk_<phase>`
  and drop it when done. If you cannot run something, write the test anyway and say plainly what was not run.
- R10 Report in 300 words or fewer in `Pn_REPORT.md`: files changed, what was run with results, anything open,
  and a self-score against the design bar in PAYAIDESK_PROGRAM.md. No passwords, keys or customer data anywhere.

## Facts (verified 22 Dec 2026 on base 9a9696f3f — do not work these out again)
- F1 Screen guide data: `pb_learn/models/learn_guide.py` `rpc_guide` :214 → `guide()` :263. Keys: `screen{key,name,
  purpose,path,before,after,country}` :290-305, `right_now{ok,items[{key,count,severity,text,action}],provider}`
  :537-617, `fields[]` (`_field_cards` :407), `actions[]` :529, `doors{station,station_name,lesson,tasks[{key,name,
  modes}],terms[]}` :619-653, `lang`, `missing[]`. Reduced shape when a screen has no manifest :273-288.
- F2 Card: `pb_learn/static/src/coach/guide_panel.js` `guideCardHTML` :431-475 (order: head, purpose, trail
  `trailHTML` :237, tasks `taskRowsHTML` :370, lesson `lessonRowHTML` :384-398, more `moreHTML` :402, footer links).
  Fields card `fieldsCardHTML` :478 / `fieldsListHTML` :322. Amber strip `nowStripHTML` :512 (opening card only
  today). `actionable()` :123. Styles `guide.scss` `.lrn-gcard` :154, `.lrn-nowstrip` :321; bundle
  `web.assets_backend`.
- F3 The long paragraph is the manifest `purpose` (e.g. `pb_time_hub/learn_manifest.py:22`). Shorter text that
  exists: `screens[].blurb` in the content JSON; hub tab lines `hub.tabs[lens].line` (client `tabLine`,
  `coach.js:1591`). No one-line field in manifests.
- F4 Tabs: `_resolveScreen`/`_ground` `coach.js:573-640` use `hubPlace`; inner tabs are published with `setPlaceSub`
  (`pb_hub/static/src/js/hub_place.js:108`). In Time only Time clocks publishes (`pb_clock/static/src/js/
  clock_lens.js:118`). Timeline / Hours grid / Exceptions / Import publish nothing (state is `state.lens`,
  `pb_time_hub/static/src/js/time_hub.js:440`). Fields and tasks carry no tab key.
- F5 Right now: manifest `right_now` names `model.method`, run by `_right_now_raw` `learn_guide.py:564`; six providers
  exist (matrix, treatment, import, payruns, records, statutory). Time has none.
- F6 Tasks: manifest `tasks` → content scenarios `learn_guide.py:635`. No access filtering for rows (`_offers`
  `coach.js:3348` checks the mode only); access is checked at run time (`scenario_service.js:246-300`);
  `reachable()` `engine/places.js:198` exists and is unused for rows. Buttons: `data-act="c-scenario"` + `data-key`,
  `data-mode`, handled `coach.js:3705`.
- F7 Lesson: "Start the lesson" (`c-lpstart`, `startPanelLesson` `coach.js:2519`, plays in the drawer) shows when
  `doors.lesson` exists; "Open the lesson" (`c-lesson`, `openLesson` :1944, goes to the Learn page) ALWAYS shows when
  there is a station, and resolves the station from `state.screen`, not `doors.station` (they can differ).
- F8 Tests that pin today's card order/classes: `pb_learn/tests/js/calm.test.mjs:91-114`,
  `guide_panel.test.mjs:110-118`. Python: `pb_learn/tests/test_guide*.py`, `test_payaicalm_p1/p2.py`,
  `guide_truth.py` + `test_guide_truth.py`.
- F9 Helpdesk Add Ticket: `pb_helpdesk/static/src/launcher.js:46` → `report.js:2-37 openDesk(url,path,
  onUnavailable)` (iframe, `/my/helpdesk?view=report`) → `desk.js:580-588 reportProblem`. One screenshot
  (`desk.js:553`), html2canvas-pro (`desk.js:346-370`), editor Hide details / Crop / Undo (`desk.js:442-455`),
  context card (`desk.js:287-306`). No pre-fill entry point.
- F10 PayAI sends only `screen_key`, `lang`, `session_id` with a question (`coach.js:1705`); never a record. Tool
  calling exists (`pb_payai_actions/payai/runner.py:444-470`, `registry.py:251-266`, gate `gate.py:575-614`), runs
  as the user ("never sudo" `runner.py:15`). No AI usage log, no per-user limit. Default model `gpt-6-luna`
  (`pb_payroll_ai_insights/models/payroll_ai_config.py:43`).
- F11 Approvals: manager step reads `employee.parent_id.user_id` (`biz_approval_workflow/models/adapter.py:214-224`);
  leave reads `leave_manager_id or parent_id.user_id` (`pb_timeoff/models/hr_leave_approval.py:290-295`); manager
  "missing" when no user / inactive / is the requester / cannot hold a seat → HR step added
  (`pb_leave_setup/models/leave_path_adapter.py:62-110`); no manager at all → blocked `manager_missing`
  (`engine.py:504-527`), state label "Stuck — needs setting up" (`request.py:24`), inbox buttons "Open the employee
  record", "Try again now it is set up" (`pb_approval_config/static/src/xml/inbox.xml:673`). Reasons stored on
  `block_reason` / `include_reason` and `blocked` events. Reassigning a waiting step needs `group_approval_admin`.

- F12 PayAI message path: client `pb_payroll_ai_insights/static/src/components/ai_insight_chat/ai_insight_chat.js`
  `_routeAndDispatch` (~2500) → `learn.helper.route` (`pb_learn/models/learn_helper.py:1020`) → `rpc_send_message`
  (`pb_payai_actions/models/payai_conversation.py:127`) → `process_message` (`models/payai_engine.py:59`) →
  `runner.handle` (`payai/runner.py:1860`); `envelope(card,intent)` :766; `ask_model` :444; `run` :779. Actions:
  `Action` subclass + `@payai_action` (`registry.py:79-209`), pattern `actions_green.py:106-163`. Questions get
  `ask_only` and `ask_model` rejects them — a "why" needs its own path.
- F13 Doors (navigation): `cards.door_action` → `{id:'door', door_id, label, style, hub:{tag|xmlid, lens, focus,
  context}, auto}`; client `_payaiRunDoor` (`pb_payai_actions/static/src/js/chat_patch.js` ~755) → `openHub`
  (`pb_hub/static/src/js/hub_nav.js:94`); `focus` arrives as `context.pb_focus`. Inbox focus format
  `request:<id>[:me|team|org]` (`pb_approval_config/static/src/js/inbox.js:55-70`). Spotlight utilities:
  `flashRing(key)`, `PanelSpot.show(key)`, `Spot.show(key, html)` in `pb_learn/static/src/engine/spotlight.js`,
  targeting `[data-coach="key"]`. `pb_payai_actions` does not depend on `pb_learn`.
- F14 AI layer (`pb_payroll_ai_insights/models/payroll_ai_config.py`): fields `provider_type`, `purpose`
  (insights|doc_ocr), `api_key`, `onboarding_model`, `model_name` (default `gpt-6-luna`), `base_url`, `timeout` 120,
  `max_tokens` 2000, `temperature`, `is_active`, `company_id`; `get_active_config()` is company first. Calls:
  `generate_text`, `generate_chat(messages, …)`, `generate_tools(messages, tools, max_tokens=300)` → first tool call
  only, no tool-result round trip. No per-call model argument (copy `pb_client_setup/models/reading.py:208-214`).
  Token usage from the provider is dropped. Settings: `settings_provider_panel`, `settings_save_provider`,
  `static/src/components/provider_settings/provider_settings.js` (+ XML `ProviderEditor`); model list :16-24.
- F15 Storage: `payroll.ai.conversation`, `payroll.ai.message` (`card` JSON), `payai.task` (audit). New card kind:
  `pb_payai_actions/payai/cards.py`, `static/src/xml/cards.xml`, tone/icon in `chat_patch.js` ~480-510.
- F16 Approval data: `biz.approval.request` (`biz_approval_workflow/models/request.py:47`): `state` draft, pending,
  approved, applied, returned, rejected, cancelled, blocked; `block_reason`, `version_id`, `res_model/res_id`,
  `subject_user_ids`, `current_step_key`. Step: `status` pending, active, done, skipped, returned, blocked; `kind`,
  `included`, `include_reason` (leave uses `lp_…` codes), `block_reason`. Seat: `user_id`, `acting_user_id`,
  `resolved_via`, `status`. Events `event.py:16-34`. Delegation `covering()` `delegation.py:151`. Plain words
  already exist: `pb.approval.inbox.get_request(id, scope)` (`pb_approval_config/models/inbox_facade.py:806`),
  `_route_reason` :1231, `_blocked_message` :620. `hr.leave.approval_request_id` is computed under sudo, not stored
  (`biz_approval_workflow/models/adapter.py:36-60`).
- F17 ACCESS FACTS (security): request read rule = submitter, maker or seat holder (not the subject); the set-up
  group and "See everyone's approvals" see all. Steps, seats, decisions and events have ONLY company rules — any
  staff login can read them directly. The inbox's team/org scopes read under sudo after their own checks. Odoo 19:
  `check_access('read')` raises, `has_access('read')` returns a bool.
- F18 PayAI ledger traps that apply: PA12 tests run as superuser — gate with `with_user`; PA6/PA31/PA33 check the
  reader's rights and never show raw AccessError text; never open or explain Settings › Access
  (`gate.access_request` :204, `scrub_card`); PA9 redact people's names before every model call; PA23 a new stored
  field on a shared module needs upgrading on every database; PA58 update the `.pot` where one exists.
  Tests: `pb_payai_actions/tests/` (fake AI `_FakeProvider` `test_payai_p1.py:45-79`, patched :147-155),
  `biz_approval_workflow/tests/`.

## Traps
- T1 (P1) Naming an inner tab with `setPlaceSub`: the shell clears every inner tab when it takes the place over
  (after its children mount), and Time clocks says "" as it goes. Publish from an effect plus `queueMicrotask`, never
  from `setup` (`time_hub.js` `_publishTab`).
- T2 (P1) `learn_content.json` also carries text taken from the modules' `learn_manifest.py`. A manifest edit without
  `docs/tutorial_poc/author/tools/gen_learn_data.py` leaves it stale: it was stale before P1 started.
- T3 (P1) What the Screen guide card has open lives in `state.gCard` and must stay in `chatPlace` (PAYAICALM C9), or
  a press changes nothing on screen inside the PayAI chat.
- T4 (P1) Red before P1, not caused by it: `lesson_panel` ("a field step shows the field's real readers"),
  `client_fix` (`arrivalSuite`), `check_contract.py` (`PRACTICE.govreports`).
- T5 (P1) The minifier also eats a space at the START of a nested template: "` ${x}`" shipped as `gcardstill`. Write
  `SP + x`. Node suites read the unminified source and cannot see it; only the browser showed it.
- T6 (P1) The scratchpad folder is shared by the builders. Use your own subfolder: P2 overwrote P1's `t1.log`.
- T7 (P1 fix) Workforce hands Time the SAME arrival props on every return to the tab, and Back or a reload does too. An
  arrival that changes the person's filters needs a name per press (`this_week:<press>`), used up once.
- T8 (P1 fix) A slow Right now: put `'right_now_lazy': True` in the manifest. The Guide then only announces it, and the
  drawer calls `rpc_right_now` while a Screen guide or Right now card is on screen.
- T13 (P3) The camera library (`html2canvas-pro`) froze Approvals for 24 seconds or more. It measures a small
  `<boundtest>` it adds to the body; our body is a flex column and squeezes it, so the library thinks the browser
  cannot measure text and rewrites the page word by word. `boundtest { flex: none !important; }` (`desk.scss`) brings
  it to about 2 seconds, for the Helpdesk's own camera on back-office screens too. Never drop that line.
- T14 (P3) We have some 900 `:has()` rules. One write to a `style` attribute can cost over 100 ms. Avoid loops that
  write inline styles, and avoid new `:has()` rules.
- T15 (P3) An empty standard list is drawn with made-up rows with real-looking ids. Check
  `props.list.model.useSampleModel` before adding anything to a row.
- T16 (P3) A note in PayAI's saved chat (`_marker`) needs its words in `docs/tutorial_poc/author/data.js`, then
  `gen_learn_data.py`. Without a note after a Desk answer, a spoken "go ahead" could start an older plan.
- T17 (P3) Desk cards live in the `payai_desk` service, not in the drawer: a chat turn holds only the card's number.
- T18 (P3) Signing in sets the person's language back to English on a local copy. Set it after signing in.
- T19 (P3 fix 2) While a case is open nothing reaches ordinary PayAI and only `deskAsked` (a real Desk answer) is saved.
  What was drawn but not saved is tagged `underDesk`; `_extraSendKwargs` then sends a spoken "go ahead" as typed, so an
  older plan never starts by voice (OC-R3, T16). Keep both when touching `desk_chat.js`.
- T20 (P3 fix 2) `learn.intent.probe` breaks ties by key: "How do I approve overtime?" finds the pay-run lesson `approve`,
  not `approveot`. Same in ordinary PayAI.

## Run log
| When (Sydney) | Task | Who | Model, effort | Checked by | Result |
|---|---|---|---|---|---|
| 22 Dec 11:40 | First look: PayAI, Helpdesk, approvals | 3 finders | Haiku 5.5 low ×2, Sonnet 5.5 medium | orchestrator | used for the mock-up |
| 22 Dec 12:16 | Mock-up check | walker + checker | Sonnet 5.5 medium, Opus 5.5 high | orchestrator re-ran the flow | 9 findings fixed |
| 22 Dec 19:36 | Deep studies: guide, PayAI engine, Helpdesk + rows | 3 finders | Sonnet 5.5 medium | orchestrator | facts F1–F11 |
| 22 Dec 20:00 | P1 calmer Screen guide (folder payaidesk) | builder | Opus high | pending | running |
| 22 Dec 20:12 | P2 Desk server (folder payaidesk-p2, branch payai-desk-p2) | builder | Opus high | pending | running |
| 22 Dec 20:25 | P4 items 1-7, Helpdesk only (folder payaidesk-p4, branch payai-desk-p4) | builder | Opus high | pending | running |
| 22 Dec 20:25-22:25 | P4 check → FIX FIRST → fix round 1 → committed 4728afe61 (branch payai-desk-p4); P1 check → FIX FIRST → fix round 1 sent; P2 check → FIX FIRST (no leak) → round 2 sent with CHANGE_D7; P4 round 2 (CHANGE_D7 ticket part) sent | builders Opus high, checkers Opus high (new each) | | orchestrator read P4 plain() and the P2 gate | see handover below |

## Handover to the visible window (written 22 Dec 22:27 Sydney by the background copy, pid 90481; updated as rounds finish)
The background copy starts nothing new and commits nothing more. Completion notices for the three running builders
arrive in the background copy, which then updates this section.

Owner decisions since the mock-up: D5 (pictures as seen + Black out an area), D7/D8/D9 (`CHANGE_D7.md`). Orchestrator
decisions: v1 never changes data; the AI only PICKS a ready-made answer (no free-text reply); count wording "entries";
versions bumped only in the ship commit; a new module `pb_payai_desk` (must be installed on all six databases at release).

| Phase | Folder / branch | State at 22:27 | Still owed |
|---|---|---|---|
| P1 guide | `payaidesk` / `payai-desk`, uncommitted | builder in FIX ROUND 1 (P1_CHECK.md items 1-4) | read its updated P1_REPORT.md; light re-check of the 4 items (new Opus checker); commit `pb_learn`, `pb_time_hub`, `docs/tutorial_poc/author/data.js`, generated JSON, docs |
| P2 Desk server | `payaidesk-p2` / `payai-desk-p2`, uncommitted, new module untracked | builder in ROUND 2: CHANGE_D7 server section + P2_CHECK.md findings 1, 2, 4, 5, 7, 8 + "AI only picks" | read P2_REPORT.md "Round 2"; NEW independent security check (Opus high) focused on: no rpc returns any support-note string; `_support_note` only for the case owner; leave approver vs manager; `_desk_settings` per company; hard limit; orchestrator reads every sudo/with_user left; then commit |
| P4 Helpdesk | `payaidesk-p4` / `payai-desk-p4`, 4728afe61 committed (pre-D7), round 2 uncommitted | builder in ROUND 2: `_desk_support_note(case_id, uid)` on `pb.desk`, `payai_support` stored + shown ONLY in the support inbox, card "PayAI's suggested fix" | read P4_REPORT.md "Round 2 (D7)" — especially where the note is stored when a ticket is relayed from a client database and who can read it (if D8 cannot be guaranteed the builder was told to STOP: then it is an owner decision); NEW independent check; commit |
| P3 Desk on screen | not started | brief `P3_HANDOVER.md` + `CHANGE_D7.md` "Screen" section (the latter wins) | first merge P1 + P2 + P4 into `payai-desk`; rewrite the brief's items 7-9 per CHANGE_D7 before launching (Opus high); it also wires P4 item 8 (openTicket: prefill with `payai.case_id`, listen for `pb-desk-created` checking event.origin AND event.source, then `rpc_step(case,'ticket',ref)`); new Opus check + Sonnet Chrome walk |
| P5 | not started | | lessons + VI, version bumps, PENDING row, server clone check (risky: new module, new stored fields on `pb_payroll_ai_insights`, asset changes), release only on the owner's word |

Test databases: `pdesk_p4`, `pdeskp4b` belong to the P4 builder (in use until it reports; then drop if it has not).
`pdesk_p2c*` are gone. Builders were told to drop `pdesk_p1`, `pdesk_p2`, `pdesk_p4` themselves — verify with
`psql -l | grep pdesk` at the end.
Open items for the owner (not yet told, the background copy has no window): P1 check result and my "entries" wording;
P2 check result (no leak; wrong-person and off-switch bugs being fixed); the AI-only-picks decision; "Send this to an
administrator" is gone with D7 so its mail-off weakness no longer matters.

**Handover update 22 Dec ~22:40 — P4 round 2 FINISHED (uncommitted on top of 4728afe61).** 19 server tests pass.
The support note lives in ONE place: new field `pb.desk.ticket.payai_support` in the database where the ticket was
raised (no relay; the main site's inbox reads the client database live). Shown only to the support-inbox role
(platform system administrator on the main site); requester, client HR lead, Tenant administrator, lists: never.
OWNER DECISION NEEDED (D8): a CLIENT login holding full system rights (`base.group_system`) could read it by writing
server code (same limit as today's private support notes). Before release: check on each live database whether any
client login holds that right, and ask the owner whether D8 accepts this. Also to tell the owner: if the user presses
Remove on the PayAI block, support does not get the fix; adding to an already open ticket carries no fix.
Release note: new stored field → upgrade `pb_helpdesk` on every database. Desk override must check the case belongs
to `uid` (`case_id` arrives as an integer). Nobody has LOOKED at the new support card (image viewer failed; measured
only). Still owed for P4: new independent check (visibility), a visual look at the card, commit.

**Handover update 22 Dec ~22:55 — P1 fix round 1 FINISHED (uncommitted).** All four P1_CHECK.md items fixed: Show
applies once per press (test added); wording "9 entries need fixing this week"; the Time count is lazy via a
per-provider flag `right_now_lazy` (Time only) and is asked for only while a Screen guide / Right now card shows;
colours back to the set. Side effect to tell the owner: Time's OPENING card shows no amber strip until the Screen
guide card has been shown. Node suites pass except the old `lesson_panel` failure; 139 Python tests, 2 failures both
also at base. Not run: full pb_learn Python suite again, server clone, timing with 1,000 people, Guide switch off /
no-access login in a browser. Still owed for P1: a light re-check of the four items (new Opus checker), then commit.

**Take-over 22 Dec 23:50 by the visible window (session d64a44).** The background copy (pid 90481) was found gone
at 23:48 with no "handover ready"; the P2 round-2 builder died with it (code part-written, no report, last change
22:42, leftover database `pdesk_p2`). Launched from the visible window: P2 round-2 FINISHER (new Opus high builder,
folder payaidesk-p2, writes a fresh P2_REPORT.md with the exact rpc contract); P4 round-2 independent check (Opus
high, P4_CHECK2.md, visibility of `payai_support`); P1 light re-check (Opus medium, P1_CHECK2.md). Owed after:
independent security check of P2 round 2; commits; merge into `payai-desk`; rewrite P3 brief items 7-9 per CHANGE_D7;
P3 build.

### (P2 traps) carried from the payaidesk-p2 folder
- T1 (P2) A request seen through "My team" / "Everyone" is NOT readable through the ORM by that same person (F17).
  After `get_request` says yes, never read a field of the request record as the user: it raises. Use the payload.
- T2 (P2) `record.exists()` and `has_access()` cost a query per row. For lists use `browse(ids)._filtered_access('read')`
  once and keep a map; `test_dots_do_not_ask_once_per_row` holds this.
- T3 (P2) `engine.repair` needs the approvals set-up group. HR managers cannot press "Try again now it is set up";
  their fix waits for the hourly re-try. The support note says both.
- T4 (P2) PayAI's name scan (PA9) knows full names from the staff directory only. The Desk also takes out single parts
  of names the case already knows, and bare numbers of 5+ digits (`answer.redact_question`). A name the case does not
  know, or a name part that is also a word of the findings ("manager"), still goes out.
- T5 (P2) Builders share one scratchpad. Give yours its own folder: two runs wrote the same `t1.log`.
- T6 (P2) Browser checks on 127.0.0.1 share cookies across ports. Open `http://<your-copy>.localhost:<port>` instead.
- T7 (P2) On a copy of `ts_s5_walk` the insights and payai_actions suites already fail 52 tests on the base commit
  (fixtures and AI set-up of that database). Compare with the base before blaming a change.
- T8 (P2) Leave asks the Time Off Approver (`leave_manager_id`) and the manager's login only when that box is empty.
  Take name, login and box from the ONE box the engine used; `_manager_case` does.
- T9 (P2) Counting inside the main transaction cannot make a hard limit: every request reads its own old snapshot.
  `payai.desk.usage` counts in its own short transaction, so tests must be in registry test mode.
- T10 (P2) `_desk_row` decides everything for the Desk: this company's own insights row, even switched off or without a
  key; only with no such row, the row PayAI chat uses (`get_active_config()`), unless it is a document-reading one.
- T11 (P2) A field with `groups=fields.NO_ACCESS` can be read by server code only, not even by administrators.
- T12 (P2) For general requests the engine still asks a manager whose login is already switched off when the request is
  sent in. The request then waits for somebody who cannot sign in, and the Desk only says who it waits for.

**State 23 Dec 07:05 (visible window).** Committed, not pushed: P1 `1e70d06e1` (re-check SHIP), P4 `4728afe61` +
round 2 `5a03d4125` (check 2: clean on all screen paths), P2 `655ac6862` (round 2 finished, 90/90). All merged into
`payai-desk` (`f952991a6`). Owner 23 Dec: ACCEPTS that a role able to write pay-formula code can technically read
the hidden fix (same as any stored field); D8 stands otherwise. Orchestrator rule for AI: own insights row decides;
no own row → the row PayAI chat uses; OCR row never. Running: P3 builder (Opus high, folder payaidesk, brief
rewritten for D7) and P2 round-2 security check (Opus high, folder payaidesk-p2, P2_CHECK2.md). Owed: read both;
fixes from P2_CHECK2 go to the P2 finisher then cherry-pick into payai-desk; P3 independent check + Sonnet Chrome
walk; P5 (lessons, VI, version bumps, PENDING row, server clone check, release on the owner's word).

**P2 check 2 back (23 Dec).** FIX FIRST: (1) ticked company decided instead of the record's company; (3) switched-off
approver got a safe answer; (4) retry could call the AI several times; (5) failed hard model kept a guess. No screen
route to the support note. Finding 2 (system administrator with server-side code can read it) is covered by the
owner's 23 Dec acceptance. Orchestrator decision: the RECORD's company decides everything. Fix builder (Opus high)
running in payaidesk-p2 → P2_FIX3_REPORT.md; then commit, merge into payai-desk, short re-check.

**P2 fix round 3 committed `75f91eee9` on payai-desk-p2 (23 Dec 07:47), 99/99.** NOT yet merged into payai-desk:
wait until the P3 builder stops (it is working in this folder), then `git merge payai-desk-p2`, re-run the Desk
tests, and give the P3 checker a short re-check of the four fixes. T12 is out of date (approver without a working
login is now a setup verdict). Usage count is now per person PER COMPANY.

**State 23 Dec 08:35.** P3 committed `6c9507fa2`; P2 fix round 3 merged (`a0e493485`); node Desk 71/71 after merge.
Running: P3 independent check (Opus high, DB pdesk_p3c → P3_CHECK.md, also re-checks P2 fix 3) and Chrome walk
(Sonnet medium, DB pdesk_walk port 8079 → P3_WALK.md). Owed after: fix round if needed; P5.

**P3 check + walk back (23 Dec).** No leak for `setup`; FIX FIRST: with a case open an `other` question went to
ordinary chat and showed settings steps. OWNER DECISION 23 Dec (D10): "Offer a ticket" — while the Desk is open on
a record PayAI never explains a set-up change; ordinary chat with the Desk closed stays as today. Also: buttons off
screen with drawer docked, no dots after row 80, two solid buttons, memory, focus after Escape, repeat ticket offer,
wording, VI leftovers. Fix builder (Opus high) running → P3_FIX1_REPORT.md; then commit + short re-check + P5.
Note for the owner: the Approvals row itself already prints the real reason ("No manager is recorded…") — old
screen text, a reason not a fix.

**P3 check 2 (23 Dec): FIX FIRST.** Browser-side filtering of ordinary chat is not safe (history replay, steps inside
figures answers, false "set-up change" on access refusals). ORCHESTRATOR DECISION: with a case open, `other` never
reaches ordinary chat: only an allow-listed everyday lesson, or a quiet card "PayAI can only answer about this
record while the Desk is open" + Raise a ticket / Close the Desk and ask PayAI. Fix round 2 (second and last before
escalating) running → P3_FIX2_REPORT.md. Accepted as is: inbox Screen guide field-help text (old content).

**P3 check 3 (23 Dec 12:00): FIX FIRST (2 items), both fixed by the orchestrator in `git log -1` (fix 3).** Set-up
steps: none from 26 questions; no chat calls with a case open; ticket_ref own-only. Owed: see fix 3 in Chrome
(late answer; "How do I reject this leave?" → quiet card) during the P5 walk. Accepted: buttons on an OLDER PayAI
card still call ordinary chat; "First time on Inbox?" pop-up covers one row button until closed.
Next = P5: lessons for the Desk + calmer Screen guide, VI check, version bumps, docs commit, then ask the owner
about push/PENDING/release (phone-app hold question).

**State 23 Dec 13:40.** P5 committed `888b25e3b` (lessons, VI, ready-made questions without AI; Desk server 92/92,
settings 14/14, pb_helpdesk 19/19, Desk node 143/143); docs committed `6b2c25638`; origin/19.1 (53 commits) merged
locally `d1c144694` (only learn_content.json clashed → regenerated; node suites pass). NOT pushed. Owed, all on the
owner's word: version bumps (ship commit), push HEAD:19.1, PENDING row, risky-tier check on my own server clone
(install pb_payai_desk on all six; upgrade pb_payroll_ai_insights, pb_helpdesk, pb_learn, pb_time_hub,
pb_approval_config, pb_settings), release, live read-only check, clean worktrees. Release notes must carry: the
accepted gap (roles that can run server-side code can read the hidden fix); Remove on the PayAI block = no fix for
support; no Desk button on Time off's own approval queue; real AI model never tested.

**P6 server clone check, 23 Dec 14:10–14:35.** `ops/claude_clone.sh up` at `5e91b2bf9`: upgrade 0 errors, pb_payai_desk
installed 19.0.1.0.0, six modules on their new versions. Sonnet Chrome walk (P6_CLONE_WALK.md): GO, no blocker.
SHOULD FIX found and fixed: one pb_settings line stayed English in Vietnamese (msgid missing from the .pot;
`0f8d947ea`; PoFileReader on the box now reads it; PO gate 0 failing files). Polish left: round button half outside
the row; two amber strips on Time; blank "i" circles in pictures. Guide switch is on at the five real sites (off on
p0clone). Clone removed by hand (tool asked for a review), deploy note written. Not tested anywhere: a real AI model,
the support inbox on the server. Waiting for the owner's word to push to 19.1 and release (risky tier).

**RELEASED 24 Dec 2026, 06:37–06:48 Sydney.** Owner: "Release all deployments from backlog which can be safely
released". Combined risky release pbrel-20261223-193709-30890 at 1b4f45bb3 with three other ready rows; RESULT OK,
six upgrades errors=0, versions verified ×6, sign-in pages 200, 0 server ERROR lines since. Desk is ON by default
(desk_enabled default True; luna; no hard model; limit 100). Not done: signed-in live walk, real AI, support inbox
on the server. Left: remove worktrees payaidesk-p2 and payaidesk-p4 (and payaidesk after the owner's first look).

**P7 employees and contracts (26 Dec 2026).** Owner: "Teach PayAI Desk to explain employees and contracts"; D11 chosen on
a card. Opus (high) built it 08:35–15:09. Orchestrator read `checks_people.py` in full: E1–E6 present. New Opus (high)
check (P7_CHECK.md): FIX FIRST, B1 + S1–S7, no private value leaked. Fix round 1 sent to the same builder 15:43 with
decisions for each item. Then: short re-check by a new agent, Sonnet Chrome walk EN + VI, commit, server clone, ask owner.
Trap: an approval that fails to apply rolls back `block_note`; the reason lives on the request (`approved` + `block_reason`).
Fix round 1 confirmed by a new checker (P7_CHECK2.md): B1, S1–S7, P1 fixed; new C1 (digits in the block reason) and C2
(pay change "starts on"). Chrome walk (P7_WALK.md): answers right, layout faults. Fix round 2 sent to the same builder.

**P7 ready, 26 Dec 2026 17:37 Sydney.** Fix round 2 and a second walk done; the orchestrator fixed the last phone faults
(Probation cards 399 px wide in a 278 px column, drawer X, small picture). Merged with main (24 commits, no conflict).
Server clone at 72c163965 together with Codex's translations: 34 modules, 0 errors. Clone and local copies removed.
Trap: `platform.recovery` on the clone has no HR role: People then shows a headcount and an empty list. Give it the roles.

**P7 RELEASED 26 Dec 2026, 20:28–20:41 Sydney**, with Codex's translations (pb_training left out: hold on the name). Six sites OK.
Owed: signed-in live walk, real AI model. Seen, older than P7: one probation review on a live site fails to be put together every night
(`probation_review.py:581`, an answer stored as a number, not a dictionary).

**P8 everyday answers (27-28 Dec 2026).** Owner, with a live picture: "Whatever question i ask PayAI Desk it gives response as
I have no answer for that". Cause: only problems had a verdict, so a person with nothing wrong offered nothing and the AI was never
called. Built by Opus (high), three checks by new agents (P8_CHECK, 2, 3), two walks. The walk found a fault that is LIVE since P7:
on a phone the record picture (card and ticket) could show ANOTHER person. Cause: the page keeps room for PayAI's round button with
a `:has()` rule; the picture leaves the button out, the room goes, the list in the copy slides. Fixed in `desk_pictures.js`
(`keepPlace`, `twin`, measured in the copy). After two fix rounds the orchestrator fixed the last three sentences itself
(S1-S3 of P8_CHECK3). Final code: 208 Python tests at 0 failed, 201 node tests. Owed: a real AI model, a signed-in live walk.

**P8 RELEASED 28 Dec 2026, 06:49 Sydney**, six sites OK, 534s down. No ticket had been sent on any site since the Desk went live
(checked 28 Dec, about 1 am), so no wrong picture reached a ticket. Owed: signed-in live walk, a real AI model.

**P9 typed questions without AI (28 Dec 2026).** Owner, live on one site: ready-made questions answer, a typed one never does. Cause: that
site's connection is off and has no key, so the AI was never asked, and the card blamed the question. Built by the orchestrator:
`desk/common_words.py` (strict: every word must be known, else nothing; only used without the AI), `dates_ended` (when the last
contract ended), `rpc_ask` carries `ai` = off / failed / limit, and the card and the ticket say so. Keys stay the owner's own job.
200 Desk + 14 settings Python tests, 206 node, Learn node suites: 0 failed. Chrome 1440 EN and 390 VI on a local copy with AI off.
Owed: a real AI model, a signed-in live walk.
