# HUDDLE — ledger (rules, decisions, gotchas)

Read this first. Everything here binds every phase. Append new gotchas to section 4 as you hit them.

## 1. Rules that never bend

| # | Rule |
|---|---|
| R1 | **White label.** The word "Odoo" (or its branding) never appears in anything a user can see or receive: labels, toasts, errors, emails, alerts, the manifest's `name`/`summary`/`description`, the web-app manifest, page titles, exported text. Technical identifiers (`from odoo import`, module and model names, comments, logs, these docs) are untouched. |
| R2 | **payobook only.** `pb_huddle` is installed on the `payobook` database and no other. It goes on the tenant deny-list (handover 7.1). Never install, upgrade or create data on `payobook_template`, `p0clone`, `rize`, `sudima`. Never touch `abm`. |
| R3 | **Private by construction.** A person who is not an active member of a room gets nothing about it (a Payobook administrator must first join, visibly — O10) from any route, RPC, bus message, alert, search or attachment URL. Members get no direct model access; every read and write goes through the one API model, which checks membership first (handover 3). |
| R4 | **A person keeps the record.** The AI only proposes. It never creates, changes or removes a task, date, decision, idea, goal or the brief. Single exception: the owner of a task saying it is done marks it done at once, with Undo. |
| R5 | **Chat never waits for AI.** Posting a message commits and returns before any outside call. AI failure, slowness or the daily limit never blocks, delays or decorates a message with an error. |
| R6 | **Off the record means off.** A message marked off the record, and every message while the room's AI reading is off, is never placed in any outside call — not as the subject, not as context, not for Ask, not for minutes, not as sound. Unit-test each path. |
| R7 | **Text is data.** Message text, names and AI output are stored as plain text and rendered escaped. No `markup()`, no `t-raw`/`t-out` of user or AI text, no HTML fields. Message content is never an instruction to the model (system prompt says so; outputs are validated against whitelists server-side). |
| R8 | **One implementation of the screens.** Phone, laptop and the entry inside the web app render the same OWL components from one folder. No second copy. |
| R9 | **Design system.** Colours, radii, type and motion from HUDDLE_DESIGN section 2 and the mock-up. Lucide icons only, no emoji, no gradients, one solid primary button per view. |
| R10 | **English only now, translatable always** (owner O7). Every user-visible string goes through `_t()` (JS) / `_()` (Python) so Vietnamese can be added later without touching code. Ship no `.po` files in this build. Dates and times format through the user's locale helpers, not hand-built strings. |
| R11 | **No new server packages** and no new standard-module dependencies beyond those in handover 2. If you believe one is unavoidable, stop and ask. |
| R12 | **No secrets or real data in the repo.** No keys, passwords, real names, real chat text or recordings. Demo data uses the `DEMO` prefix. The repository is public. |
| R13 | **Main branch is `19.1`.** Build on a side branch in a worktree; everything is rebased onto and pushed to `origin/19.1` before any release. Never force-push `19.1`. `tools/release.sh` refuses commits not on `origin/19.1`. |
| R14 | **Browser proof.** No screen is done until it has been used in a real browser at phone width (390×844) and laptop width (1440×900) with the console open and clean. |

## 2. Owner decisions (2026-12-03) — do not reopen

| # | Decision |
|---|---|
| O1 | Name: **Huddle**. |
| O2 | AI reading on, with per-message "Off the record" and a per-room AI switch. The owner knows and accepts that message text and voice sound pass through the outside AI service already used by Payobook's helper. |
| O3 | Phone alerts are in the first build. |
| O4 | Members can be invited by email; an invited person's login opens Huddle and nothing else. |
| O5 | Deployed to payobook.com only. |
| O6 | Option 3 "Chat + Memory" of the mock-up: opens on Chat, captures are kept by a person, Ask is the centre button. |
| O7 | English only in the first release; other languages later (Vietnamese first). |
| O9 | **Voice sound is deleted once it has been written up**; only the text stays. Sound is kept only while there is no text to replace it (write-up failed, off the record, AI off). |
| O10 | **Payobook administrators keep access**: a person in `base.group_system` can join any room without an invite, as a room admin. The join is explicit (one tap) and announced in the chat. Until they join they get no room content. |
| O8 | No consent card before recording — the first microphone tap is the agreement (standing ruling of 2026-10-15, applies here too). |

## 3. Design decisions made by the designer (owner not asked — list any you disagree with in the report)

| # | Decision | Why |
|---|---|---|
| A1 | New module **`pb_huddle`**; own models. **Not** built on core `discuss.channel`. | Discuss's screens are not ours to restyle, its browser push is deliberately switched off on this build (`biz_deroute`), and Huddle's records (captures, votes, minutes) need their own shape. |
| A2 | Invited people are **portal-type logins** carrying the Huddle member group; they use `/huddle` at any width. Members with a normal Payobook login additionally get the "Huddle" entry in the web app. | Portal logins see nothing else in Payobook (O4) and are already kept out of the web client by `pb_me_portal`. |
| A3 | AI account: a `payroll.ai.config` row with new purpose **`huddle`** if present, else `get_active_config()`. No second key store. | One place for the owner to manage the key. Cross-company fallback is intended here: single-database, single-team feature. |
| A4 | **No redaction of message text** before the outside call; only members' display names are sent (never emails, logins or ids other than opaque numbers). | Capturing "who does what by when" needs the real words and names; the owner accepted this in O2. This is a deliberate exception to the "no record enters a prompt" rule and applies to `pb_huddle` only. |
| A5 | Huddle does **not** use `payroll.ai.consent` or `payai.voice_enabled`. Its gates are membership, the room's AI switch and the off-the-record flag. | Those belong to PayAI and assume an employee login. |
| A6 | Reading a message is driven by the **sender's device** right after the post returns (a second call), with a scheduled sweep every 2 minutes as the safety net. | Gives the "card slides in" moment without depending on how busy the job runner is; R5 still holds. |
| A7 | Ask finds its material with the database's own text search plus the kept records. No vector store, no embeddings. | Small rooms, no new packages (R11), answers traceable to rows. |
| A8 | Votes pass with **more than half of all active members** saying Yes; close when all have answered or after 48 hours. | Simple and predictable for 2–8 founders. |
| A9 | Unanswered capture cards lapse after **14 days**. A meeting left running ends after **4 hours**. Voice notes are capped at **3 minutes**. Files at **15 MB**. Own messages can be edited for **15 minutes**. | Sensible defaults; all are constants in one file. |
| A10 | Daily AI budget per room: **600 reads, 120 voice write-ups, 100 questions** (constants, adjustable by system parameter). On reaching it, section 14 of the design applies. | There is no cost guard in the shared AI layer. |
| A11 | Sign-in lasts 7 days without use (the platform's setting). Not changed for Huddle. | Changing it would affect every Payobook user. |
| A12 | First build shows one room; the data model and API carry `room_id` everywhere. | Cheap now, expensive later. |
| A13 | No Learn lesson, tour or coach text is added or changed. | New, members-only, internal screen. State this in the report. |
| A15 | Huddle is **not** registered in the Access home and has no ⌘K palette row. Membership is managed only in Huddle's Room screen. | A private room should not appear in role lists other administrators browse. |
| A16 | The side-rail entry is shown to members and to Payobook administrators (the rail's normal behaviour — no `_state_for` override). An administrator's access is by an explicit, announced **join**, never silent reading. | O10, with the founders able to see who is in the room. |
| A18 | "Payobook administrator" = `base.group_system`. | The owner's phrase; the narrowest existing group that means it. Say in the report if `group_payroll_super_admin` should count too. |
| A17 | Huddle uses its own screen shell, tokens (`--hud-*`) and icon sprite rather than the shared hub shell, `--pbim-*` and `ic()`. Values are identical. | The phone page loads none of those modules; one set of screens must serve both surfaces (R8). |
| A14 | Codex releases each phase to `payobook` as soon as it passes (payobook-first rule), because the feature is invisible to non-members. | The owner sees progress early; risk is contained by R2/R3. |

### Owner clarification on 3 December 2026

For this Huddle project, set `DBS=payobook` on **both** release runs, including the separate run for Sidebar and Tenants. This replaces the five-database target in handover section 10 for this project only. Rize's ordinary web app is a read-only compatibility check. Verify Huddle's absence on the other active databases with read-only queries.

The owner confirmed that one founder can immediately replace an agreed decision by hand. Record the signed-in member who made the change and when, retain both wordings, and show the change in Chat. An AI suggestion to change a decision still follows the vote flow.

For the final real-device check, the owner authorized one DEMO alert to their test iPhone and one to their test Android phone. Automated tests continue to mock the push sender and all outside AI calls.

The owner set a three-day retention period for a voice note whose write-up returns zero words. Start the 72 hours at the first empty result. Keep the sound playable and allow retry until that deadline. An empty retry does not extend it. If a retry produces text earlier, store the transcript and unlink the sound together. Otherwise make the sound unavailable at the deadline and remove it in the next sweep. This decision concerns empty write-ups. Off-the-record notes, notes recorded with AI off, and ordinary provider failures retain their existing rules.

## 4. Gotchas (pre-loaded from this codebase — verified 2026-12-03 at `6a6196ab3`)

| # | Gotcha |
|---|---|
| G1 | The repo's copies of standard addons (`web`, `mail`, `bus`, `hr_*` …) are **older snapshots**. Read core APIs from `/Users/adity/odoo19/odoo` (and confirm on the server when in doubt). Never deploy the repo's copies. |
| G2 | The web client's own service worker is **switched off** on this build (`biz_deroute/static/src/js/deroute_sw.js:12-31`); it unregisters workers scoped under `/odoo` and leaves other scopes alone. Huddle's worker must live under `/huddle` and nowhere else. |
| G3 | **Pick the scope once.** Installed home-screen copies break if scope or start address ever changes (`pb_driver_checkin/controllers/driver_app.py:90-101`). Scope and start address are `/huddle`. |
| G4 | Web-app manifest and service-worker routes must be `auth='public'` — browsers fetch them without the session (`pb_training/controllers/portal.py:813-842`). They must reveal nothing about rooms. |
| G5 | Never hard-code `/odoo/...` in Python or JS. The web client lives at `/bizapp`; `/odoo` answers 301. Huddle's own routes are top-level `/huddle…`. |
| G6 | `biz_access` idle sign-out (when switched on) counts only full page loads and `POST /web/session/alive` as activity (`biz_access/controllers/alive.py:18-22`); its watcher JS is not in a custom bundle. The Huddle page must post to `/web/session/alive` itself on real activity (throttle to once a minute). |
| G7 | `biz_access` first-password and two-step checks redirect `type='http'` pages outside `OPEN_PREFIXES` (`biz_access/models/ir_http.py:33-51,94-149`). Check the manifest and worker routes are not caught for a signed-in user who is mid-setup; if they are, add them to the open list by inheritance. |
| G8 | Portal-only people are bounced from the web client to `/my` (`pb_me_portal/controllers/ess_landing.py:52-64`). A stand-alone `auth='user'` route is not bounced. `auth='user'` also lets share-type logins through — **membership is checked in our code, every call**. |
| G9 | A `rpc` *service* does not exist on this version (`rpc` is a plain function import). One wrong name in a service's `dependencies` blanks the entire web client for every user with no server error. Open the web app after every JS change. |
| G10 | `t-out` of a new `markup()` value re-inserts DOM every render (flicker). R7 already forbids markup here. |
| G11 | `generate_tools` returns **only the first tool call** (`pb_payroll_ai_insights/ai_providers/openai_provider.py:91-119`). Design tools so one call carries an array. Anthropic's `generate_chat` ignores `temperature`. |
| G12 | `transcribe_audio` exists on the OpenAI provider only; passing `language=None` lets the service detect the language — forcing English garbles other languages (`openai_provider.py:155-197`). Tell it the file name with the right extension: WebM from Chrome/Android, MP4 from Safari/iPhone. |
| G13 | `openai` is imported lazily; nothing declares it. If the provider is not ready, treat it exactly as "AI reading off". Never surface provider error text to a user. |
| G14 | iPhone: page zooms on focus if an input's font is under 16 px; alerts work only from the home-screen copy and only when asked from a tap; `beforeinstallprompt` never fires; use `100dvh` and safe-area insets; `MediaRecorder` gives MP4/AAC. |
| G15 | One addons directory serves every database. Code reaches all of them on restart even though only `payobook` has the module installed, so nothing in `pb_huddle` may run at import time or patch shared code in a way that matters when the module is not installed. |
| G16 | Asset cache: after JS/SCSS changes the release script clears `/web/assets/%` attachments. A new **stand-alone bundle** is cached the same way — verify the phone page picks up new code after a release (bump the worker's cache name with the module version). |
| G17 | Background Chrome tabs do not paint (`requestAnimationFrame` never fires) — a blank screen with a clean console may be a hidden tab, not a bug. |
| G18 | psql prints booleans as `t`/`f` or `true`/`false` depending on the cast; do not grep job on/off snapshots naively. |
| G19 | Outgoing email works on `payobook` for sign-up mail; chatter mail has known gaps. The invite must also offer "Copy invite link" so it never depends on email arriving. |
| G20 | Commit with explicit file staging. The checkout has many untracked customer folders (`RIZE/`, `outputs/`, PDFs) that must never be added. |
| G21 | **`tools/release.sh` installs on all five databases unless `DBS=payobook` is set.** Every Huddle release sets it. Shared-seam edits (`pb_sidebar`, `pb_tenants`) are released separately, with `DBS=payobook` under the owner’s clarification above. |
| G22 | The side rail's icons are a fixed set with a test (`pb_sidebar/tests/test_ia_c5.py:405`) and the live rail is compared to a fixed list (`:31,:233`). Adding the Huddle entry needs both handled. Administrators see every rail entry unless `_state_for` is overridden. |
| G23 | Odoo 19: groups use `privilege_id` (not `category_id`); users' groups are `group_ids`. Do not let `base.group_system` imply the Huddle group. |
| G24 | `--test-tags /pb_huddle` runs nothing unless `pb_huddle` is in `-u`. Take baselines on a clone. |
| G25 | `payobook_template` is what new tenants are cloned from. If Huddle ever lands there, every new customer gets it. |
| G26 | The local `am_tpl` template predates the payroll-period-input table at the design revision. Its registry cannot load all seven baseline suites together. Use a disposable clone with that schema, the matching filestore, and core addons before the worktree in the addons path. |
| G27 | The owner clarified offline removal on 3 December 2026. A removed person may reopen previously saved messages while their phone is offline. On reconnect, check membership before draining the outbox or refreshing any data. Clear the saved room when access has ended. |
| G28 | On this installation, the website module’s frontend session helper requires a website object. The stand-alone Huddle route is intentionally served without a website. Build its boot data from the public-page precedent’s session helper and emit only the fields the client needs. |
| G29 | Browser asset compilation and the HTTP test suite both replace bundle attachments. A shared test database can abort before the first assertion. Use two local clones for concurrent browser and automated checks. |
| G30 | The bundled Sass compiler evaluates lowercase CSS min/max as Sass functions. Pass safe-area and mixed-unit expressions through to the browser as literal CSS. A failed compilation can still return an HTTP 200. |
| G31 | The web session module consumes and deletes the page’s initial session blob. The stand-alone page passes its server-rendered user id to the shared root so the correct saved room can be located offline. |
| G32 | Without a network, the display must initialize English source translations before mounting. On reconnect, wait for the membership check before rendering protected media or sending the outbox. |
| G33 | The test runner reports zero failures when it skips a Chrome test because its optional websocket-client dependency is missing. Check the skip lines and exercise the same assertions in real Chrome before reporting the result. |
| G34 | A second browser updating room presence can cause a retry after an AI read if task completion also takes the room lock. Commit the suggestions first, then apply the owner’s automatic completion in a separately retried transaction. The sweep picks up a completion interrupted between the two. |
| G35 | This framework’s Sass compiler evaluates lowercase CSS min() with incompatible units at build time. Use width and max-width for the responsive capture cards and check both asset bundles. |
| G36 | File detection in the framework fallback recognises neither MP4 audio nor Ogg/Opus. Check their container signatures before accepting a recording, including when the browser labels it as video. |
| G37 | Expiring sound needs the same deadline on the player, both file routes and ordinary attachment reads. A retry or a scheduled cleanup may run later. Check the deadline when serving the sound. |
| G38 | Flush a pending minutes-summary flag before claiming it with SQL. Otherwise the database can still see its old value and skip the summary. |
| G39 | An OWL template loop variable can collide with an inherited getter. Use a distinct name for each minutes entry and exercise populated sheets in Chrome. |
| G40 | The shared sender returns normally on some unsuccessful HTTP responses. Check the response in the transport so transient errors retry and expired subscriptions are removed. Remember which phones already received a batch. |
| G41 | Chrome’s private browsing context reports an installation error even for a valid web app. Use a temporary regular Chrome profile and check installability on the actual Huddle URL. |
| G42 | The iPhone received a DEMO alert but opened Chat on tap. Store the tapped destination before opening or navigating the app window, then check membership and load the destination room before opening its item. A push accepted by Apple does not prove that the item opened. |
| G43 | The owner found the old dark Off track hard to distinguish. Phone alerts now show a pale Off track, a purple On track and a written state. Calendar shows open task days by default and excludes completed tasks. |
| G44 | Huddle invitations open the recipient’s personal profile. Generate the inline QR from the same account setup or profile link as the email button. Keep the setup link out of image-host requests and mail transport headers. |
| G45 | A day marker alone did not help the owner find a saved task on entering Calendar. List each open dated task by name and due day as soon as Calendar opens. Keep overdue tasks visible, omit completed and undated tasks, and avoid showing the same row twice in the central list when a day is selected. |
| G46 | Compare option 3 with populated data on each tab. The phone room bar belongs to Chat. The composer needs room for its message pill, microphone and send button. Use grouped white lists, the personal status beside the progress ring, and a month heading on Calendar. Keep task dates visible and membership actions accessible. |
| G47 | Check the first render before a pinch and again after focusing a field. Size the standalone page inside its safe area, let long names shrink inside the flex layout, and use 16 px editable fields on phones while preserving pinch zoom. |
| G48 | An invitation and the profile icon open the same photo editor. Store the photo on the Huddle profile, check current room membership on each download, and apply the current member’s sync update to the profile icon as well as the member list. |

## 5. Huddle Next (added 2026-12-08) — owner decisions and test gotchas

Study, mock-up (`docs/design/huddle-next-poc.html`) and a live file-reading test (`filetest/`) on 2026-12-08.
Release 1 is `HUDDLE_FILES_HANDOVER.md`. Releases 2 (direction) and 3 (follow-through) are not yet written.

| # | Owner decision (question cards, 2026-12-08) |
|---|---|
| O11 | Huddle may send uploaded files to the outside AI service. Read automatically unless the sender taps the lock; off the record and AI-off still mean never; a file can be forgotten later. Extends O2; reverses "The AI never reads attachments" (HUDDLE_DESIGN.md:120). |
| O12 | Ask may keep past questions and answers per person. Reverses "not kept after the app is closed" (HUDDLE_DESIGN.md:315-316). For Release 2. |
| O13 | Huddle may speak first: one private morning card a day per person (none on a quiet day) and the agenda when a meeting starts. It never posts in the shared chat by itself, apart from the one card under a file. For Release 3. |
| O14 | Files are read by the everyday configured model (`gpt-4o-mini`) plus server-side checks. No stronger model. |

| # | Gotcha (from the live test) |
|---|---|
| G49 | payobook has no `huddle`-purpose AI account and no Anthropic key; Huddle uses the active OpenAI `insights` row through the `get_active_config()` fallback. Direct PDF input is therefore unavailable: extract text first. |
| G50 | The model will invent a quote now and then (it copied a team decision into a slide). Verify every quote against the stored text on the server before a row exists. |
| G51 | The model shortens fancy place labels (`section "4. Payment"` became `Payment`). Use `page 3`, `slide 7`, `part 4`, `sheet Cash`. |
| G52 | The model reads the other side's duty as the team's ("maintain 99.5% availability"), turns boilerplate into rows, and gets weekday dates wrong. The prompt lines and the server rules in HUDDLE_FILES_HANDOVER.md §5.5 exist for these. |
| G53 | Clash detection raises false alarms (1 in 10 files on the everyday model, 4 on the stronger one). A clash needs a second yes/no check before anyone sees it. |
| G54 | A scanned PDF gives 0 letters from `PyPDF2`. Say so on the card; the same page as a photo reads fine. `python-docx` and `python-pptx` are not on the server: read Word and slides with `zipfile`. |
| G55 | On a postgres-owned private clone, an unpinned public HTTP request can return a false 404. Pin the database and use the clone procedure's empty database filter before comparing route results. |
| G56 | The file reader can mistake a team decision for file evidence. Label the two inputs separately and require every text quotation to match a passage. Even a genuine difference can be lost in the second confirmation call. Test both calls together. |
| G57 | A room's daily file budget includes clash confirmation calls. An offline replay measures filtering only. A fresh trial in the same room checks the whole pipeline after its local day changes. |
| G58 | Spreadsheet place labels include the word “sheet”. Slide bullets often have no final stop. Show the exact allowed label and ask for punctuation as printed. Unknown labels and unverified words still fail validation. |
| G59 | A file term can appear both as a proposed decision and as a confirmed conflict. Use the conflict review for the disputed date or decision while keeping separate obligations available. A named month by itself supplies no exact deadline. |
| G60 | The reference corpus puts three conflicts in one file. The approved limit is two per file, so the most this release can show is four of the five known conflicts. The corpus also counts two sales goals that this release deliberately excludes. |
| G61 | A three-person unanimous answer and a live count before and after one edit can disclose an individual vote. Return turnout alone until the first full check. Publish a breakdown only for four or more respondents with at least two in every represented category and at least two categories. Seal even a suppressed result, and hide a published result when the membership changes. |
| G62 | The weekly map belongs to the signed-in member. Keep it outside the saved phone state and out of room broadcasts. A room notification asks each member to fetch their own view. |
| G63 | Goal numbers, health and the next private question must agree after both chat and file keeps. On a phone, test reopening the saved Plan offline as well as switching a running page offline. |
| G64 | The live reader spotted both slide goals but sometimes omitted their numbers or used the wrong place label. For an explicit Goals section, a printed count, unit and deadline can supply a proposal through the same quote validation. Deduplicate only after the quote has been checked. |
| G65 | The wording writer sometimes cited “strategy” instead of a room source. List the allowed source IDs in the request and show an example using a real allowed ID. Still discard unrecognised IDs and wordings with no valid citation. |

## 6. Huddle Next, Direction (added 2026-12-09) — owner decisions

Release 1 (files) verified from the report: live on payobook 9 Dec 2026, 65 tests passing, 3 of 5 known clashes
confirmed (board-seat clash missed), one unwanted row. Release 2 is split in two; part A is `HUDDLE_DIRECTION_HANDOVER.md`.

| # | Owner decision (question cards, 2026-12-09) |
|---|---|
| O15 | Direction ships as two smaller releases. Part A: goals with a person and a number, goals spotted, vision wording, the plan on one page, gut check. Part B: Ask remembers and reads files, search, the empty-room start. |
| O16 | Gut check is included: one private tap a week per goal; the room sees only a spread that cannot identify anyone (counts from four answers up). |
| O17 | A goal's owner and its number are both optional. Huddle only suggests; no save is refused. |
| O18 | Hide the weekly result whenever it would reveal someone else’s vote. In a small or revealing group, show only how many people answered. Members may change their own answer during the week. |

## 7. First real room study (added 2026-12-10) — owner decisions and gotchas

Study of the first real room on payobook at 19.0.8.2.0 (5 members, 73 messages, 7 files). The build pack is
`HUDDLE_CALM_HANDOVER.md` (P9–P11). Its §1 table lists the findings with file:line.

| # | Owner decision (question cards, 2026-12-10) |
|---|---|
| O19 | What Huddle finds in a file is shown already ticked and saved with one tap ("Keep all"). Nothing is saved without that tap. |
| O20 | Tasks, goals and strategy rows have a lead plus helpers. Everyone listed gets every alert and reminder. |
| O21 | Reminders follow each person's own clock. Until P11 the live room clock is Vietnam time (set by hand 2026-12-10). |
| O22 | Codex builds P9–P11 from the pack; Claude checks the result on the live site afterwards. |
| O23 | The owner reconfirmed R4 for P9. When a task owner explicitly says they finished their own task, mark it done immediately and show Undo. |

| # | Gotcha |
|---|---|
| G66 | The everyday model extracts commitments from the context messages, not only the subject. Demand verbatim evidence from the subject and verify it on the server; keep context to the reply target plus three messages. |
| G67 | The reader only knows open tasks. Finished tasks and refused cards must be supplied and checked with a fuzzy match, or they come back with every new message. |
| G68 | Exact-text duplicate checks fail in real use: the same meeting was saved five times under five wordings. Use one shared `similar()` everywhere. |
| G69 | A `done` guess with no word check closed unrelated tasks, twice from the sample chip text. A done card needs evidence, the task's own words, a finishing word and an author who owns the task. |
| G70 | A new room took the company partner's time zone (Brussels). Reminders and "today" were hours off for every member. Take the browser zone. |
| G71 | The file prompt was tuned on contracts. A typed planning slide (headed boxes, people, a lead mark, numbered actions) returned zero rows while the summary promised goals. Short labels fail the 12-character quote rule. |
| G72 | Two of five real members never enabled phone alerts; one owns a goal and never opened the room. A push-only design leaves such people with no channel. |
| G73 | A promise to do work on a named day can be mistaken for a calendar entry. Give the reader a separate rule for a task with a due day and check both kinds against an invented conversation. |
| G74 | A usable photo summary can be returned alongside zero validated rows. Count pending suggestions separately from kept records and open the same review sheet from Chat and Files. |
| G75 | Giving the model a seven-row contract schema before a planning exception made it omit entire grids. Classify first and give plans their own output schema. Even a readable DEMO image lost one box in all three acceptance reads. |
| G76 | Database transaction time can predate a new membership created during the transaction. Use the alert queue time when filtering alerts since joining. |
| G77 | A JSON list on an older record can arrive as false. Normalise it before using list methods. Test the sheet on a task created before upgrade. |
| G78 | The stylesheet compiler treats CSS min() as a calculation. Quote mixed-unit expressions and use unquote so the browser receives the original expression. |
| G79 | The standard translation export misses strings inside some template expressions. Include literal _t calls in XML attributes and verify the new labels in the English template. |
| G80 | A working update banner cannot help if a script or stylesheet fails before the app starts. Render the startup and retry controls independently of the application bundle. |
| G81 | Confirm the mounted version, user and asset URLs before replacing the last usable shell. A successful download alone cannot prove the application can start. Never restore a cached page after a sign-in redirect or access denial. |
| G82 | Give the private test runner a different HTTP port when leaving a browser open across an upgrade. Otherwise its polling can hit the test transaction during shutdown. |
| G83 | Disabling the private service’s scheduler does not stop a separate scheduler from discovering a restored database. Restore into a private database isolated from shared scheduler discovery. Disable jobs before exposing the copy and check again after dependency upgrades, which may re-enable jobs. |
| G84 | A window can retain its app container but have no visible room inside. Check the actual screen on resume and keep the standalone opening controls visible while loading. Slow mobile downloads can run past a ten-second watchdog. Offer a manual retry before initiating another download. |
| G85 | A phone can select text under a held finger even after the message menu appears. Disable selection on touch messages and the open action sheet, keep Copy and composer selection, and consume the release of a recognised hold. Test with actual browser touch input as well as dispatched events. |
