# Huddle implementation report

## Build and release status

The approved design pack is on main in `3f2d45286`. All six phases are live on payobook.com only. The owner confirmed iPhone delivery, a single app name in the banner, and navigation to the correct task. No Android phone was available. The final follow-up records the option 3 visual comparison and the first-launch width checks. The code commits are `03fdb6882` for private chat, `428bf5229` for the shared record, `3d7b244e0` for AI suggestions and votes, `77ecdb96c` for voice, `b8707c53b` for Ask and minutes, and `55b7aa879` for alerts. The release notes below record the scope and checks for each phase.

## Tests

The baseline ran against `6a6196ab3` custom code and the local version 19 framework. The first template clone stopped during registry loading because it lacked the payroll-period-input table. A fresh clone of the newer local test fixture ran all seven suites. Counts below are executed test methods, excluding suite setup and teardown.

| Module | Baseline tests | Final tests | Baseline failures / errors | Final failures / errors |
| --- | ---: | ---: | ---: | ---: |
| Payroll AI Insights | 132 | 132 | 1 / 0 | 1 / 0 |
| My Payobook portal | 93 | 93 | 19 / 2 | 19 / 2 |
| Access | 260 | 260 | 0 / 0 | 0 / 0 |
| Branded routing | 14 | 14 | 1 / 4 | 1 / 4 |
| Sidebar | 36 | 36 | 1 / 0 | 1 / 0 |
| Tenants | 386 | 387 | 2 / 0 | 2 / 0 |
| Learn | 422 | 422 | 4 / 1 | 4 / 1 |
| **Existing modules** | **1,343** | **1,344** | **28 / 7** | **28 / 7** |
| Huddle | 0 | 47 | — | 0 / 0 |

The combined run discovered 1,389 methods, including the 45 Huddle methods present when it started. The 35 existing failure and error identities matched the baseline exactly. The final Huddle-only run discovered 47 methods after two more checks were added for removed messages, usage retention and the encrypted notification packet. It passed 46 and skipped one optional browser-driver check. The packet used the shared keys with the network transport mocked.

The final combined Phase 1 run executed 441 tests. The 18 Huddle tests passed, including the check for a change entry after every Phase 1 mutation. All three failures matched the baseline, with zero errors. The separate Learn reachability run passed eight of eight.

## Design decisions

The owner approved reading previously saved chat while offline after membership ends. Reconnection requires a membership check before any queued message can be sent. The detailed access specification and the owner's brief give members read-only model access behind membership rules. The API controls writes. Platform administrators explicitly join before reading. A database superuser can read the underlying tables.

## Shared edits in the Phase 1 worktree

| File | Purpose |
| --- | --- |
| `pb_tenants/models/sync_rules.py` | Exclude Huddle from tenant installation. |
| `pb_tenants/tests/test_tenant_sync.py` | Check that a tenant never receives Huddle through sync. |
| `pb_sidebar/static/src/js/pb_sidebar.js` | Add the chat-bubble rail icon. |
| `pb_sidebar/tests/test_ia_c5.py` | Include the Huddle entry in the expected rail on databases with Huddle installed. |

## Browser checks

Walked the Option 3 design prototype in Chrome, including Catch me up, all three example messages, Keep, Not needed, both decision-change choices, both voice languages, voice recording, sending, task toggles, Calendar, Brief, all four Ask starters and the three-column frame. This walk covers the design reference. On the local clone, two signed-in Chrome windows passed the invitation, chat, reply, edit, removal, attachment and offline-send walks at 390×844 and 1440×900. At both widths a non-member could open the normal web app, saw no Huddle rail entry, and saw the private page at /huddle. The embedded room opened from the desktop rail and resized at both widths with zero horizontal overflow. Its primary action measured 6.84:1 at rest and 8.75:1 on hover, with a visible 3 px keyboard-focus outline.

Both widths passed offline reopening, removal of the disconnected member, and reconnection. Chrome reopened the saved chat offline and held the queued text. On reconnect the member saw the private screen, the saved room and outbox were cleared, and the browser issued zero post attempts. Both widths loaded older messages. The install card exercised both Install and Later with a simulated browser prompt. Real-device checks are scheduled for Phase 6.

Temporary visual evidence was reviewed under `docs/handovers/huddle/shots/`, using `p1-{empty,chat,room,embedded}-{390,1440}.jpg`. Testing screenshots are removed after review. The PWA uses offline English source terms and a user id rendered into the page to reopen the correct room. The test fixture needed its empty signup-page asset restored from the matching local bundle.

## Deployment

The initial read-only inventory found no Huddle module entry in any of the five active databases. Sidebar is installed in all five. Tenants is installed on payobook. On 3 December 2026 the owner narrowed the supporting Sidebar and Tenants release to the payobook database as well. Both release commands require `DBS=payobook`. The signed-in standard web client mounted on payobook and Rize before release. Rize is a read-only check.

### Phase 1 release runs

- Supporting modules, run `pbrel-20261203-082807-59193`, returned `OK` for payobook only. Sidebar version 19.0.3.3.1 and Tenants version 19.0.2.5.1 were installed. All 21 Sidebar files and 77 Tenants files matched the main commit by SHA-256. All 61 previously active jobs remained active. The payobook sign-in page returned HTTP 200.

- Huddle, run `pbrel-20261203-083102-60323`, returned `OK` for payobook only. Version 19.0.1.0.0 is installed there. All 42 files matched commit `03fdb6882` by SHA-256. None of the other four active databases has a Huddle module entry. All three Huddle jobs are active (64 total, previously 61). The public manifest, four icons, worker scope and authenticated page’s signed-out redirect passed the live checks. Rize's ordinary sign-in page returned HTTP 200. After release, fresh navigation in the owner’s signed-in Chrome profile opened the Huddle first-room screen, the regular Payobook web app and the Rize dashboard. The owner approved using their signed-in account for one temporary live room. In Chrome, DEMO Huddle opened, a synthetic message persisted after a fresh load, and the room drawer and invite form worked. No invitation was sent. After cleanup, independent database counts for the test room, membership, message and change rows were all zero. Chrome returned to Start your Huddle.

Server NOTE recorded in /opt/deploy-notes.md:

> 2026-12-03 09:18 UTC | Codex | NOTE | pb_sidebar,pb_tenants,pb_huddle | payobook | HUDDLE P1 verified 03fdb6882; both runs OK; Huddle 19.0.1.0.0 on payobook only, all 3 jobs active; SHA-256 content matched; signed-in Chrome opened Huddle first-room screen, Payobook web client, and Rize dashboard. Rize read-only.

> 2026-12-03 09:39 UTC | Codex | NOTE | pb_huddle | payobook | P1 populated Chrome proof passed: temporary DEMO Huddle chat persisted after reload; room drawer and invite form opened. No invite was sent. Test room, membership, message and change rows removed and first-room screen verified.

## Phase 1 quality score

Phase 1 received 7/10 locally. Chat and the room drawer passed the tested layouts. Later phases supply the record, voice, minutes and alerts, and device acceptance is still pending.

## Ledger

G26 records the baseline clone requirement. G27 records the owner's offline reading decision.

## AI usage

Phase 1 made zero Huddle model, audio or push-provider calls during testing. The AI provider integration belongs to Phase 3.

## Owner decisions

The offline reading decision is recorded above. The post-release signed-in checks passed. Real-device checks remain for Phase 6.

## Phase 2 release

The development checkpoint is `6c94148ce` on `parked/huddle-p2`. On the local clone, a room member can make tasks, dates, decisions, goals and parked ideas by hand. Today shows task progress and overdue work. Calendar shows dates and optional task days. Brief keeps the history of vision and strategy wording. Room members can agree with a decision in Chat and open the source message from an item. Catch me up uses the room records.

The Huddle suite ran 25 methods on the clone, with 24 passing and one browser method skipped because the framework’s optional Chrome driver dependency is absent. A separate real Chrome walk exercised the progress ring, due-date ordering and late-member indicator at 390×844 and 1440×900. At both widths, two signed-in Chrome sessions confirmed another member could agree from Chat. A parked idea became a task linked to a goal, and the goal opened the filtered task list. A source link focused the original message. The catch-up card appeared after a simulated three-hour absence and stayed dismissed after a reload. The Today, Calendar and history screenshots were reviewed under `docs/handovers/huddle/shots/p2-{today,calendar,history}-{390,1440}.jpg` and removed. The normal Payobook web app mounted, with no browser console or page errors in the final walk. All fixtures were synthetic. The tests made zero model, voice or push-provider calls. The only Phase 2 files outside the module are this report and ledger entry G33, which explains the test-runner skip.

The owner approved immediate manual replacement by one founder. Huddle records the signed-in member and their display name at the time of the change, keeps both wordings, and writes a dated entry in Chat. Other members can agree with the new wording. AI-detected conflicts continue to follow the vote design for Phase 3.

At 390×844 and 1440×900, a second signed-in member replaced the agreed wording immediately, read their attribution on both versions, navigated between them and saw the named change in Chat. The owner authorized using their signed-in account for temporary DEMO rooms during the remaining live checks, with synthetic content, no invitations to real people and cleanup after each check.

Run `pbrel-20261203-103542-11230` returned OK for payobook alone. Huddle version 19.0.2.0.0 was installed. All 46 deployed files matched main by SHA-256. The three Huddle jobs were active, with 64 active jobs overall before and after. The other four active databases had no Huddle module entry. The final suite had 24 passes, one driver skip and zero failures or errors. Chrome independently covered the skipped assertions.

In live Chrome the owner’s approved test account created a synthetic decision, replaced it, saw who changed it on both versions, opened the original and saw both wordings in Chat. The normal Payobook and Rize web clients both mounted. The test room, both decisions, test messages and membership were removed. Chrome returned to the first-room screen.

> 2026-12-03 10:42 UTC | Codex | NOTE | pb_huddle | payobook | P2 verified 428bf5229; release pbrel-20261203-103542-11230 OK; version 19.0.2.0.0, 46 files matched, all 3 jobs active, absent on other 4 DBs. Signed-in Chrome verified named decision replacement and original wording, both regular web clients mounted; DEMO room removed.

### Voice retention decision for Phase 4

The owner set a three-day limit for a recording that produces zero words. The implementation uses 72 hours from the first empty result. A non-empty retry during that window replaces the recording with text immediately. This supersedes the original handover’s immediate deletion after an empty result.

## Phase 3 capture and votes

The clone suite discovered 33 methods. Thirty-two passed and the same optional browser-driver method skipped, with zero failures or errors. Two signed-in Chrome sessions exercised W4 and W5 at 390×844 and 1440×900. Two simultaneous reads called the mock once. While one read stalled, another member could post. Two members keeping the same card produced one task. The task owner could undo automatic completion. Both members voted, and the room showed the new decision after the vote passed. The regular Payobook client mounted. The walks reported no console or page errors. All AI responses were mocked. External model, audio and push calls during the checks were zero.

Chrome measured a minimum text contrast of 5.81:1 on the task card and its buttons at both widths. The Keep button showed a visible keyboard focus outline. Hover and focus passed the 4.5:1 threshold.

The four reviewed screenshots were `docs/handovers/huddle/shots/p3-{card,vote}-{390,1440}.jpg` and were removed after review. Ledger entries G34 and G35 record the completion retry and Sass compilation findings. The report and ledger are the only Phase 3 edits outside the module.

Commit `3d7b244e0` reached main and release `pbrel-20261203-112232-29154` returned OK for payobook alone. Production reported Huddle 19.0.3.0.0. SHA-256 matched all 52 deployed files. All three Huddle jobs were active and the overall active job count remained 64. The other four active databases had no Huddle module entry. In a temporary DEMO room, signed-in Chrome MCP kept a task, opened the proposed change, voted Yes and displayed the new decision with the vote count. The fixture supplied two simulated responses and verified zero outside calls. Cleanup verified the task, vote and decision, then removed the room and its contents. The regular Payobook and Rize web clients both mounted. Rize was a read-only check.

> 2026-12-03 11:57 UTC | Codex | NOTE | pb_huddle | payobook | P3 verified 3d7b244e0, release pbrel-20261203-112232-29154 OK, version 19.0.3.0.0, 52 files matched, all 3 jobs active, absent on other 4 databases. Signed-in Chrome kept a task and passed a vote, both regular web clients mounted, DEMO room removed. Outside calls zero.

## Phase 4 voice notes

Members can tap to record or hold and release, cancel, play a note, seek through the waveform, read English and switch to the language spoken. Written voice notes enter the same suggestion flow as typed messages. Huddle removes the sound in the transaction that saves the written text. Only a completed write-up with zero words starts the 72-hour timer. An empty retry preserves the deadline. Failed, private and AI-off recordings retain their sound. The expiry check also covers the regular attachment read API.

The clone suite ran 34 test methods with zero failures or errors and one previously documented browser-driver skip. Tests covered WebM and MP4 uploads, elapsed-time limits, partial audio downloads, both language calls, empty retry, expiry, cleanup, rollback and privacy. Chrome W6 passed at 390×844 and 1440×900 with a synthetic microphone. The regular Payobook web app mounted. Each width used four mock audio responses and three mock language responses and made zero outside calls. Playback, seeking, cancellation, hold-to-send, original wording, successful retry and private playback all passed. The written words measured 6.84:1 against the sender’s bubble. Screenshots were reviewed at `docs/handovers/huddle/shots/p4-{recorder,voice}-{390,1440}.jpg` and removed after review.

The report and ledger are the only Phase 4 changes outside the module. Ledger entries G36 and G37 cover audio container detection and access at expiry. Previously duplicated ledger entry numbers were corrected. The language code can accompany the existing reading response. Members can also ask for an English version from a typed message’s actions.

Commit `77ecdb96c` and release `pbrel-20261203-121716-50445` installed version 19.0.4.0.0 on payobook only. All 55 files matched, all three Huddle jobs were active, and all four other active databases had no Huddle module entry. The signed-in Payobook and Rize clients mounted. Live Chrome MCP showed the original Hindi and English wording, a playable zero-word note with its three-day expiry, and an off-the-record note with playback. The sound was a generated two-second tone. Cleanup verified three messages, two retained files and zero outside calls, then removed all test records and audio.

> 2026-12-03 12:20 UTC | Codex | NOTE | pb_huddle | payobook | P4 verified 77ecdb96c, release pbrel-20261203-121716-50445 OK, version 19.0.4.0.0, 55 files matched, three jobs active, absent on other four databases. Signed-in Chrome checked English and original wording, playback, empty expiry and private sound. Both clients mounted. DEMO room and audio removed, no outside calls.

## Phase 5 Ask, meetings and minutes

Members can ask by typing or speaking, follow a source to its message or record, start and end a meeting from Room, and open minutes from the chat or Brief. Minutes include the people present and the decisions, tasks, dates and ideas recorded during the period. Members can copy or share the text. Weekly minutes use the room’s time zone. Ask questions and spoken questions stay out of the chat history. Two record-based starters work with AI off. Free questions and optional summaries use only eligible room material.

The clone suite ran 40 test methods with zero failures or errors and one known optional driver skip. W7 and W8 passed in Chrome at 390×844 and 1440×900. Checks covered all four starters, source links, a missing answer, private spoken Ask, the meeting timer, meeting minutes, weekly and requested minutes, and copying to the clipboard. The regular web client mounted and all provider responses were mocked. The four reviewed screenshots at `docs/handovers/huddle/shots/p5-{ask,minutes}-{390,1440}.jpg` were removed after inspection.

Task state changes are dated from this release onward. For tasks reopened before this release, the older data cannot reconstruct every previous completion. The report and ledger are the only edits outside the module. Ledger entries G38 and G39 cover the summary claim and populated minutes sheets.

> 2026-12-03 12:42 UTC | Codex | NOTE | pb_huddle | payobook | P5 b8707c53b, release pbrel-20261203-123903-59677 OK. All 61 files matched 19.0.5.0.0, three jobs active, absent on other four databases. Signed-in Chrome started and ended a meeting, opened its minutes and followed an Ask source. Both web clients mounted. DEMO records removed, no outside calls.

## Phase 6 phone alerts and final checks

Phone alerts are opt-in under Room → Alerts on this phone. Today offers the choice on a member’s second visit. Members choose Everything, Only what involves me, or Nothing. Tapping a notification opens its source. A queue holds ordinary messages for a minute to combine them. The morning job checks each room’s local day. Removed members, the person who acted and people reading Chat are excluded. Successful deliveries are remembered for each phone so a retry on another phone does not repeat the alert. The service worker rechecks the signed-in member before displaying anything.

At 390×844 and 1440×900, Chrome exercised the second-visit card, explicit permission tap, on and off states, blocked permission copy, task deep link and reduced motion. In a regular browser profile Chrome reported zero installability errors at both sizes. All manifest icons loaded. Chrome’s service worker displayed one locally simulated notification for the room member and suppressed the mismatched membership. The Huddle page requested no outside hosts. W10 passed for both the member’s rail entry and the non-member’s private screen. The embedded client had zero horizontal overflow. The main drawer action measured 6.84:1 at rest and 8.75:1 on hover with a visible 3 px focus ring. Reviewed screenshots under `docs/handovers/huddle/shots/p6-{alert-card,phone-settings,embedded}-{390,1440}.jpg` were removed.

Ledger entries G40 and G41 record the shared sender’s status handling and Chrome’s installation check. The report and ledger are the only Phase 6 edits outside the module. The room’s morning reminders catch up on the first hourly run after 09:00 if the scheduled run was delayed. A browser that cannot verify current membership receives no room text on its lock screen.

### Numbered acceptance checks

| Checks | Result |
| --- | --- |
| 1–37, memberships, chat, attachments, sync and the installable shell | Passed. W1 and W2 exercised a second signed-in browser and offline removal. |
| 38–53, hand-kept records and Today | Passed. The framework browser driver skipped the method covering 50, 51 and 53. Separate real Chrome checks exercised its ring, ordering and per-member assertions. |
| 54–80, AI, captures, votes and protected material | Passed with mocked provider doors. |
| 81–87, voice | Passed. The owner’s three-day retention for successful empty write-ups is the acceptance rule. |
| 88–95, Ask and minutes | Passed with mocked provider doors. |
| 96–101, alerts and reminders | Passed on the clone with a mocked sender. Physical receipt is tracked separately under W9. |

Across the recorded browser iterations the local counters observed 56 mocked readings, 28 mocked audio calls, 18 mocked language responses, 16 mocked Ask calls and 10 mocked summaries. These include reruns. The live DEMO proofs made zero outside AI calls. There was no billable AI usage in these checks.

The owner approved an immediate change to an agreed decision by one founder with the author recorded, continued access to previously saved messages while offline, three-day retention of zero-word recordings, and one real DEMO notification per test phone. No product choice is outstanding.

### Production release and quality score

Commit `55b7aa879` reached `origin/19.1`. Release `pbrel-20261203-130557-71256` returned OK for payobook alone. All 64 deployed files matched the commit byte for byte. Payobook reported version 19.0.6.0.0 with all three Huddle jobs active and 64 active jobs overall before and after. Huddle had no module entry in payobook_template, p0clone, rize or sudima. Signed-in Chrome confirmed that the normal client mounted on both Payobook and Rize. The Huddle sidebar entry appeared only on Payobook. The Rize check was read-only.

In the live DEMO room, Chrome MCP opened phone alert settings at measured 390×844 and 1440×900 with zero horizontal overflow and followed Today to the DEMO task. Lighthouse 13.6.0 scored the current page 100 for accessibility and 100 for best practices in both desktop and mobile snapshot audits. This version has no PWA category. The installability result comes from Chrome’s native manifest and installation check on the clone. Lighthouse reports containing page data were deleted after inspection.

**Quality score: 8/10.** Chat, captures, voice, Ask, minutes, alerts and the shared record passed the phone-width and desktop Chrome walks. Membership removal and off-the-record handling have separate end-to-end coverage. W9 remains open until someone sees and taps a real notification from the home-screen copy on an iPhone and an Android. No physical test phone was connected to this Mac. Browser simulation and provider acceptance alone cannot confirm delivery to the lock screen.

The live DEMO room, its task and chat were removed after the browser checks. At close-out there were zero test iPhone or Android subscriptions and zero real DEMO alerts sent. On each test phone, open the home-screen copy, tap the room name, turn on Alerts on this phone, allow notifications and return to the home screen. The owner has already approved one delivery per phone.

> 2026-12-03 13:13 UTC | Codex | NOTE | pb_huddle | payobook | P6 55b7aa879, release pbrel-20261203-130557-71256 OK. All 64 files matched 19.0.6.0.0, 3 jobs active, absent on other four databases. Real Chrome checked alert settings at both widths. Both regular clients mounted, DEMO room removed. Regression matched baseline, final Huddle suite 46 pass / 1 optional skip. W9 awaiting owner devices; zero live alerts sent.

## 4 December follow-up — profiles, Calendar and notification taps

The owner confirmed receipt of a DEMO alert on an iPhone after explicitly requesting a second delivery. Tapping it opened Chat. The temporary room and its records were removed. The owner then approved one verification delivery after the navigation fix.

Commit `1be758d0a` makes the Off track pale and labels both Off and On. The existing paint and focus behavior were checked at 390×844 and 1440×900. The Off thumb measures 4.59:1 against its track, the track border 3.81:1 and the On thumb 6.84:1. The switch-only suite discovered 47 methods with zero failures or errors and the documented optional browser-driver skip.

Huddle’s invitation now includes an inline, first-party QR image and a link. A new recipient sets up the account before completing the profile. A person who already has a login receives the profile link when an administrator confirms Add. Scanning or following the link opens the same form available from the Huddle user icon and the Payobook user menu. First and last name update the user’s display name. Free-form skill tags and the seven selectable domains are saved privately against that account. The server derives email from the account, and the profile save operation accepts no email or target user ID. Where the account only has a combined name, Huddle puts the first word in First name and the remainder in Last name. Members can correct either field.

Notification titles now describe the event, leaving the app name to the phone. Tapping an alert carries the room and item into the launch URL and briefly saves the destination on the phone in case the installed app launches at its start page. Huddle refreshes membership before opening the target. Calendar shows open dated tasks by default and excludes completed tasks, as the owner clarified. Members can still hide task days. Ledger entries G42–G44 record these changes.

Commit `f60ff6de9` and the earlier switch commit reached main together. Release `pbrel-20261203-203309-45476` returned OK on payobook.com only. All 68 deployed module files matched version 19.0.6.1.0. The three Huddle jobs were active, the other four databases had no Huddle module entry, and the ordinary Payobook and Rize clients mounted. There were no shared-module edits or releases for this follow-up.

The clone suite found 49 Huddle methods. Forty-eight passed, and the previously documented optional browser-driver check skipped. A second clone passed the four focused profile, invite and alert tests on the final source. Chrome decoded the QR from the inline image in an actual test invitation, registered the synthetic portal account and opened its prefilled profile. An existing member entered through the regular Payobook user menu, saved tags at both widths and reopened them. The production proof created a synthetic invite, rendered its email and saved and reloaded the profile inside one transaction, then rolled it back before any mail could leave.

At 390×844 and 1440×900, the live DEMO Calendar marked the task day, showed the open task and omitted the completed task. The live profile had four labelled fields, a read-only email and all seven domain choices. Neither screen overflowed. The clone followed the worker tap from another room, from a fresh launch without a route and from its explicit URL. Chrome opened the live task sheet at the same destination. The iPhone provider accepted the single owner-approved post-fix DEMO alert. The owner saw Huddle displayed once and confirmed that tapping the notification opened the named task. The delivery fixture was then removed. The owner confirmed that no Android phone is available, so physical Android delivery remains unverified. No outside AI call was made for this follow-up. Test screenshots are removed after visual inspection under the repository retention rule.

> 2026-12-03 20:39 UTC | Codex | NOTE | pb_huddle | payobook | f60ff6de9, release pbrel-20261203-203309-45476 OK. All 68 files match 19.0.6.1.0, three jobs active, absent on the other four databases. Both signed-in web clients mounted. Chrome verified profile, open-only Calendar and alert target. Private rollback verified invitation QR and saved profile. 48 tests passed, 1 optional browser-driver skip.

### Calendar follow-up

The owner reported that entering a due date still left the task hard to find. The date had been saved, but the central Calendar list only included events until the member selected a marked day. Calendar now lists open tasks with due dates on entry, alongside dates in chronological order. Overdue open tasks appear under Late. Selecting a day moves its tasks into that day's list without duplicating them below. Turning off task days hides both their rows and their markers. The laptop Calendar summary uses the same upcoming items. Today and the other screens keep their own date lists. An empty upcoming section is omitted from the main Calendar. The home-screen page now supplies the standard mobile app metadata alongside the iPhone-specific setting.

The follow-up Calendar commit was `3d1f794a1`. The full suite again reported 48 passing methods and one optional browser-driver skip. A member edited the due day in the browser form and reopened the Calendar on the clone and on payobook.com. Both phone and desktop showed the open task immediately. The completed task stayed out of the calendar. No console warnings or errors were recorded in the final Calendar walk.

> 2026-12-03 20:54 UTC | Codex | NOTE | pb_huddle | payobook | 3d1f794a1, release pbrel-20261203-204855-51938 OK. All 68 files match 19.0.6.1.1, three jobs active, absent on four other databases. Both regular web clients mounted. Signed-in Chrome saved the DEMO due day and found the open task immediately at both widths, no warnings or errors. iPhone title and task tap confirmed by owner. No Android available.

### Option 3 visual comparison and phone width

The owner pointed out that Today, Brief, Calendar and the message field differed from the original Founders Room prototype. Its option 3 and the checked-in Huddle prototype have the same layout. The product implementation had added a full room header to every phone tab, left rows ungrouped, and crowded the message field with secondary controls.

The room header now belongs to phone Chat. Today leads with the member’s status beside a 66 px team progress ring, followed by rounded task, date, goal and member cards. Calendar leads with the month and shows open dated tasks alongside dates with month-and-day tiles. Brief puts the vision card first, groups strategy and decision rows with outline icons, and moves the goal controls below the room record. Chat has a dedicated round-ended message field, separate mic and send buttons, draft suggestions, and a row for attachments and the off-record switch. Suggestions populate the draft without sending it. Recordings with replacement text retain the transcript and language controls. Live names, percentages and dates come from the room. The operating system supplies the phone status bar.

The standalone page now accounts for the horizontal safe area and measures its initial layout from the viewport. Long names and cards can shrink to the available width. Editable phone fields use 16 px text to avoid automatic focus zoom on iPhone. Pinch zoom remains available. The prototype’s 13.5 px message text is the deliberate visual difference in the phone composer. No shared module changed in this update.

Commit `3163b2e76` was released to payobook.com only as version 19.0.6.2.0 in `pbrel-20261203-211750-62652`. All 68 deployed Huddle files matched the commit. The three jobs were active and the other four databases had no Huddle installation. The regular signed-in Payobook and Rize clients both mounted. The full Huddle suite discovered 49 methods, with 48 passes, one previously documented optional driver skip and zero failures or errors.

Real Chrome opened the original option 3 file and compared all four phone tabs and the large-screen frame. On a populated clone, the draft suggestions, personal progress, dated task and event rows, three strategy rows, decision, edit drawer, and desktop views were exercised. A simulated first launch and composer focus fitted at 320, 375, 390, 430 and 1440 CSS pixels. The live check used one DEMO room with a task due 9 December, a closed task, a pilot date, vision, strategy, decision, goal and a chat message. The phone and desktop screens and the edit drawer rendered without console warnings or errors. Each live phone viewport had zero horizontal offset and scale 1 before and after focus. The send button ended 10 px inside the edge at every phone width. Its contrast measured 6.84:1 at rest and 8.75:1 on hover, with a 3 px visible keyboard focus outline. Empty Chat, Today, Calendar and Brief also passed at 390×844. The temporary rooms and all generated test screenshots were removed after the checks.

**Quality score: 9/10.** The reference layouts, functional controls, physical iPhone notification and saved task date were verified. The owner reported no Android phone was available. Chrome first-launch measurements are complete. The physical iPhone first-launch width check is awaiting owner feedback. No product decision is open.

> 2026-12-03 21:23 UTC | Codex | NOTE | pb_huddle | payobook | 3163b2e76, pbrel-20261203-211750-62652 OK. 19.0.6.2.0, 68 files identical, three jobs active, absent on all four other databases. Both regular clients mounted. Real Chrome checked option 3 with populated Chat, Today, Calendar and Brief, phone-width first launches and focused inputs. Visible DEMO fixtures cleaned. 48 passed and one optional driver skip.

### Invitation and profile photo

The owner requested a photo or icon on the invitation form that members can change later. Commit `70410b079` adds the optional photo picker to the same profile form opened by the email link, its QR code and the profile icon. Members see a preview before saving. Saved photos appear on the profile icon, in the room’s member list and beside the author’s messages. A member can replace the image, cancel an edit or save **Use default avatar** to restore their Payobook picture or initials.

Uploaded photos belong to the Huddle profile. The server checks the file contents, accepts JPEG, PNG or WebP up to 8 MB and 25 megapixels, applies its orientation, and stores a square 256-pixel PNG without the original metadata. Each image request checks active room membership and tells the browser not to cache the response. An older profile form can save text without clearing a photo. No shared module changed. The ledger records the membership refresh in G48.

The clone suite moved from 48 passes and one optional skip to 49 passes and the same skip. The new HTTP test checked a member’s download, an outsider’s denial, invalid input, removal and an older client’s save. A Chrome walk through a DEMO invitation checked choosing, previewing, saving, reloading, replacing, cancelling and resetting an image. It also checked the room header and member list. At 390 × 844 and 1440 × 900 the form fit the viewport. Its picker and helper text had contrast ratios of 6.84 and 6.32. The Save button measured 6.84 at rest and 8.75 on hover, and the photo picker had a visible keyboard focus ring. The invitation was inspected before delivery and no message was sent externally.

The post-release Chrome walk repeated these checks on payobook.com, with zero console errors or warnings. The regular Payobook and Rize web apps opened. Only Payobook received the Huddle upgrade. Both temporary DEMO accounts and rooms were removed from their respective databases, and all screenshots from this run were deleted. No new AI calls or owner decisions.

> 2026-12-03 23:03 UTC | Codex | NOTE | pb_huddle | payobook | 70410b079, pbrel-20261203-230018-87239 OK. Version 19.0.6.3.0, all 68 files identical, three jobs active, absent from the installed modules of the other four databases. Chrome verified the invitation photo flow at 390 and 1440 pixels, no console warnings or errors. Both regular web apps mounted. DEMO room, member and profile removed. 49 tests passed, one optional driver skip.

## 8 December · File reading, paused before release

P7a added the reader, membership checks, four privacy exclusions, evidence checks and member-controlled Keep. P7b added the file card, findings, source passage, decision comparison and Brief → Files. P7c revised the prompt and filters after the first full real-AI trial. The candidate is parked at `a3e31c770`. Its server and screen commits are `ad9b071ac` and `518a1d2f8`. Only pb_huddle product code changed.

The baseline ran 50 tests with one clone routing failure and one optional browser-driver skip. With private database routing corrected and the browser fixtures isolated, the final suite ran 64 tests with 63 passes, one optional skip and zero failures. This includes cases 102–130. Two simultaneous HTTP requests for the same file produced one provider call.

Chrome on the private copy checked W1–W7 at 390×844 and 1440×900. W1 kept selected PDF dates and opened them in Calendar. W2 opened a vote and kept a second agreed decision standing. W3 locked a staged file and explicitly read it later. W4 forgot a file and denied access to its passage. W5 showed the unreadable scan and the unticked photo findings. W6 left the usage count unchanged for an off-the-record upload. W7 preserved the file card offline and required a connection for its findings. The regular web app mounted at each width with a clean console. Measured label and action contrast ranged from 6.32:1 to 8.79:1. Test screenshots were removed.

The owner approved the existing AI connection for one DEMO room on the private copy. Only invented files went to that connection. Three additional documents were saved from Word, PowerPoint and Excel. The reference trial found 35/37 facts, about eight unwanted suggestions and five genuine clashes with one false clash. In the full private trial the reader found 35/37 facts, seven unwanted suggestions and zero of five clashes. It showed zero unverified text quotations, misplaced quotations or wrong owners. All 13 extraction responses parsed. The scanned PDF required zero calls. Its photo is the version counted toward 37.

| Invented file | Bytes | Seconds | Found / planted | Unwanted | Verified / expected clashes |
|---|---:|---:|---:|---:|---:|
| Vertex term sheet.pdf | 13,958 | 10.51 | 4/5 | 1 | 0/2 |
| Pilot agreement.docx | 1,356 | 6.31 | 4/4 | 2 | 0/3 |
| Pitch deck v2.pptx | 3,284 | 5.58 | 4/4 | 1 | 0/0 |
| Plan 2027.xlsx | 6,246 | 5.96 | 4/4 | 1 | 0/0 |
| Whiteboard.jpg | 69,897 | 4.65 | 4/4 | 0 | 0/0 |
| Office lease.pdf | 35,219 | 7.23 | 6/6 | 0 | 0/0 |
| Founders meeting notes.docx | 782 | 3.87 | 3/4 | 0 | 0/0 |
| Hosting agreement.pdf | 4,658 | 6.21 | 3/3 | 2 | 0/0 |
| Industry newsletter.txt | 421 | 1.38 | 0/0 | 0 | 0/0 |
| Parking licence (scan).pdf | 58,819 | 0.05 | 0/3 | 0 | 0/0 |
| Parking licence photo.jpg | 56,122 | 3.23 | 3/3 | 0 | 0/0 |
| DEMO Review.docx | 26,487 | 2.00 | 1/1 | 0 | 0/0 |
| DEMO Launch.pptx | 32,515 | 1.66 | 1/1 | 0 | 0/0 |
| DEMO Returns.xlsx | 8,355 | 1.83 | 1/1 | 0 | 0/0 |

A subsequent targeted run found two candidate contradictions in the term sheet. The confirmation call rejected both, so neither appeared. The revised filter on stored results retained 33/37 planted facts and three unwanted suggestions. That replay cannot verify the revised prompt or confirmation call. The room had used all 30 daily file calls. The next step when resumed is a fresh private trial after the daily limit resets.

Provisional design score is 7/10. The source passage and Keep flow worked at both widths. The clash explanation takes the most reading, and the real trial missed decision changes. The owner paused before release. The overnight check was cancelled, the private UI service was stopped, and the saved AI connections on the clone are disabled. There is no release NOTE or deployment to any database for P7.

## 9 December · File reading released on payobook.com

Huddle reads files shared in Chat. **See what I found** opens the suggestions, and tapping a page, slide, part or sheet opens its source. A member chooses which items to keep. A proposed change to an agreed decision opens the existing decision review. Members can lock a staged file before sharing it and manage readings in Brief → Files.

| Phase | Main-branch commit | Delivered |
|---|---|---|
| P7a | `bd03a6bf8` | Server models, file readers, privacy and membership checks, file AI entry point, validation, Keep, Forget, passage, clash and numbered tests 102–130 |
| P7b | `21bdb30e5` | File cards, findings and sources, conflict review, per-file lock, room file list, offline states and English translation template |
| P7c | `263993196`, `3a490555f` | Real-file trials, exact labels and evidence, independent confirmation, duplicate prevention, date checks and follow-up regressions |

The full overnight trial used 19 calls on the private copy. It found 30/37 reference facts, offered five unwanted suggestions, and confirmed one of five known conflicts. The confirmation call missed two conflicting pilot terms and the model omitted the word “sheet” from the Excel label. Both left useful results out of the review sheet.

The follow-up used ten real calls on the affected files in the same DEMO room. It tested the revised decision question, exact spreadsheet label and verbatim slide bullets. A disputed term now appears once for review. An independent task or obligation in the same file can still be kept. A replay of the same real answers through the final server checks removed two sales targets that the older fixture counts as facts, and removed an unsupported calendar day from a hiring task. No new outside calls were made for the replay. The full trial and targeted reruns used 29 of the room’s 30 calls for 9 December.

The final results were **30/37 reference facts, one unwanted suggestion, three confirmed conflicts, zero false conflicts, zero wrong owners, zero unverified text quotations and zero misplaced quotations**. All three Office-saved documents yielded their intended date. All extraction responses parsed. A scanned PDF made zero calls and its photo yielded three facts. Photo findings are identified as such and start unticked. The older trial found 35/37, about eight unwanted suggestions and all five conflicts with one false conflict. The approved two-per-file limit makes four the most the new feature can show across the two conflict fixtures. The board-seat conflict was missed. The remaining unwanted suggestion interpreted a staffing forecast as a hiring task.

Each row uses the latest actual run for its file. Byte counts and seconds are measured. Counts include the final deterministic replay. The office, image and PDF fixtures contained invented material.

| Invented file | Bytes | Reading time (s) | Found / planted | Unwanted | Confirmed / expected conflicts |
|---|---:|---:|---:|---:|---:|
| Vertex term sheet.pdf | 13,958 | 12.81 | 4/5 | 0 | 1/2 |
| Pilot agreement.docx | 1,356 | 12.57 | 3/4 | 0 | 2/3 |
| Pitch deck v2.pptx | 3,284 | 10.46 | 2/4 | 0 | 0/0 |
| Plan 2027.xlsx | 6,246 | 6.67 | 3/4 | 1 | 0/0 |
| Whiteboard.jpg | 69,897 | 5.17 | 4/4 | 0 | 0/0 |
| Office lease.pdf | 35,219 | 6.71 | 5/6 | 0 | 0/0 |
| Founders meeting notes.docx | 782 | 4.41 | 3/4 | 0 | 0/0 |
| Hosting agreement.pdf | 4,658 | 5.66 | 3/3 | 0 | 0/0 |
| Industry newsletter.txt | 421 | 1.29 | 0/0 | 0 | 0/0 |
| Parking licence (scan).pdf | 58,819 | 0.03 | 0/3 | 0 | 0/0 |
| Parking licence photo.jpg | 56,122 | 3.73 | 3/3 | 0 | 0/0 |
| DEMO Review.docx | 26,487 | 2.66 | 1/1 | 0 | 0/0 |
| DEMO Launch.pptx | 32,515 | 2.40 | 1/1 | 0 | 0/0 |
| DEMO Returns.xlsx | 8,355 | 8.17 | 1/1 | 0 | 0/0 |

The final module suite ran 66 tests on the private server copy. **65 passed, one optional browser-driver test skipped, zero failures and zero errors.** The original baseline ran 50 cases with one clone-routing failure and the same optional skip. The routing case passed after the clone was pinned correctly. Automated checks mocked AI and push. Two simultaneous independent HTTP requests to read a single attachment triggered one mocked file call.

At 390×844 and 1440×900, signed-in Chrome completed W1 (PDF passage, untick, Keep, Calendar), W2 (keep the current decision and open a vote on another file), W3 (lock before sending and read later), W4 (forget and refuse the previous passage), W5 (explain the scanned PDF and mark photo suggestions unticked), W6 (off-the-record upload left usage unchanged) and W7 (offline card with connection prompt). The ordinary web app mounted at both widths with a clean console. Checks found no horizontal overflow. Measured contrast for the primary action, helper text, source chip, hover and focus was 6.84:1, 6.32:1, 8.79:1, 8.75:1 and 8.75:1 respectively. The dedicated Chrome processes were closed and the test screenshots removed.

**Decisions and scope.** The owner authorised real AI only for the invented files in one private DEMO room. The automated suite remained mocked and the clone’s saved AI connections stayed disabled. Targeted real-file reruns covered the changed prompts, and the final deterministic checks were replayed across the full set of real answers. Beyond pb_huddle, only the deployment log, handover report and ledger changed. G55–G60 record the findings. The source link, prospective Keep and lock behavior met the design. Self-score is 8/10. The comparison of two full decision statements takes the most reading, and the board-seat miss limits how much members can rely on automatic conflict detection.

**Release.** `DBS=payobook tools/release.sh normal pb_huddle` returned OK for `a58adfebd`. A byte comparison matched all 75 deployed module files. Payobook reported version `19.0.7.0.0` with the sweep, hourly and alerts jobs active. Huddle was uninstalled on payobook_template, p0clone, rize and sudima. After the release, Chrome loaded the public sign-in paths for Huddle and the ordinary Payobook and Rize web apps. The signed-in functional checks ran on the private copy. All task-owned DEMO rooms were removed. No owner decision is pending.

> 2026-12-08 17:36 UTC | Codex | NOTE | pb_huddle | payobook | P7 a58adfebd, release pbrel-20261208-173444-66161 OK. Version 19.0.7.0.0, 75 files matched, three jobs active, uninstalled on the other four databases. Private Chrome walks passed at both widths. Public availability checked in Chrome. DEMO rooms removed.

## 9 December · Direction, part A

### What changed

| Phase | Work | Commit |
|---|---|---|
| P8a | Optional goal owner, number and strategy link, migration, progress and health, chat and file proposals, source-checked vision drafts, and weekly answers. | `3e3285e8c` |
| P8a | Hide revealing results, seal the first full check and cover a lone dissenting vote and later edits. | `78219a401`, `3015e5cdb` |
| P8b | Phone Brief chips, wide Plan, goal and number sheets, owner choices, source chips, Today and signed-in weekly answers. Retain the existing Numbers-panel task shortcut. | `1a82a34be`, `cd0878a9a` |
| P8c | Use printed counts on goal slides, preserve month-only deadlines, and give the wording writer the exact allowed source IDs. | `b16921102`, `2466ef495` |

All product changes are in `pb_huddle`. The ledger, this report and the deployment queue are the only documentation changes outside it. No new package or provider account. Version `19.0.8.0.0` includes migration of strategy keys and existing goal touch dates.

### Checks on the private copy

Baseline on 19.0.7.0.0 was 65 passed and one optional skip. The final suite recorded 78 passes, one optional skip, and zero failures or errors. Requirements 141–166 are grouped into 13 Direction test methods. The existing HTTP test 50/51/53 still skips because the clone lacks the optional websocket client package. The suite mocked external calls. The large-room test loaded 200 goals and 2,000 weekly answers and counted one query against the answers table.

Chrome used invented members in DEMO rooms, at 390 × 844 and 1440 × 900. Both widths mounted the regular Payobook web client with a clean console. No horizontal overflow was observed. Screenshots were inspected and removed.

| Walk | Observed at both widths |
|---|---|
| W8 | Sent a goal in Chat and tapped an avatar. The Plan showed the goal with the chosen owner. A separate run changed a spotted goal's name and target before keeping it. |
| W9 | Opened an unnumbered goal, requested a number, used the suggestion and updated it to 3 of 5. The bar moved to 60%. |
| W10 | Uploaded the invented pitch deck. A goal with no named owner began unticked. Choosing a founder ticked it and Keep put it on the Plan. |
| W11 | Cycled through three wordings, opened the deck source, used the third wording and found the previous vision in its history. |
| W12 | On desktop the selected goal, strategy and task were outlined together. Escape cleared the selection. At 390 px all five Brief chips fit on one line without scrolling and each displayed only its selected section. |
| W13 | Four separate accounts answered. A 2–2 split appeared only after the fourth answer. After a member left, the previous spread was hidden. Three people all answering yes saw turnout only. The server suite also covered unanimity with four, a lone dissent, changing a vote and access to the underlying rows. |
| W14 | Switching off AI removed both suggestion controls. A goal saved with no owner or number. The saved Plan reopened offline, with edits disabled. |

Measured selected goal text was at least 15.7:1, the green health label 7.2:1 and the wording action 5.8:1 at rest, hover and keyboard focus. The primary Save button measured 6.8:1 at rest and 8.8:1 on hover and focus.

### Real-AI trial

The private copy used the existing Payobook AI connection for one invented room. Nine of ten files were read. The scanned parking licence had no readable text. The two pitch-deck goals were 10 paying customers by 31 March 2027 and 50 paying customers by December 2027. The second had no day. Neither was assigned to a member or saved as a goal. The deck's stated vision was traced to slide 2. The AI initially treated an assigned list of ten prospects on the whiteboard as a goal. A regression test replays that case. The validator now treats a requested list as a task and leaves the photo row unticked. The final list correction was exercised with a mock, without another paid photo call.

The chat reader spotted 5 of 5 team goals and classified 0 of 5 ordinary messages as goals. All three number requests produced suggestions. The quoted units and targets below are the actual answers.

- 5 · number of clinics to start with
- 5 · number of payroll tasks completed
- 5 · sales processes

The first run discarded all three sets of vision options because too few had valid citations. The next prompt returned two usable wordings per run. Providing the exact source IDs and a response example produced three per run. The wording is shown verbatim. Some alternatives sound similar even though their text differs.

**Run 1**

1. We aim to create a payroll solution that small businesses can complete in just ten minutes, making their lives easier.
2. Our goal is to simplify payroll for small companies, allowing them to focus on what really matters: their business.
3. By starting with smaller clinics, we will learn how to streamline payroll processes for small businesses effectively.

**Run 2**

1. We aim to create a payroll solution that small firms can complete in just ten minutes, making their lives easier.
2. Our goal is to simplify payroll for small businesses, allowing them to focus on what they do best instead of paperwork.
3. By starting with smaller clinics, we will learn how to streamline payroll processes for small companies effectively.

**Run 3**

1. We aim to create a payroll solution that small businesses can complete in just ten minutes, making their operations smoother and more efficient.
2. Our goal is to simplify payroll for small companies, allowing them to focus more on their business and less on administrative tasks.
3. By starting with smaller clinics, we will learn how to make payroll easier for small businesses and refine our approach for broader applications.

Across the full trial and targeted retries, the private copy invoked the file door 14 times, the chat-capture door 10 times, and the wording/number door 12 times. The scan made no provider call. The trial room was removed. The copy retained no active AI account.

### Decisions and quality

The owner's privacy ruling supersedes the small-room and live-count examples in §5.7 and W13. The room sees turnout until everyone answers. A breakdown requires four or more respondents, at least two choices represented, and at least two people in each represented choice. The first full result is fixed for that week, including when it is hidden. This prevents someone from revealing a peer's vote by changing their own answer and comparing totals. A membership change hides a previously published spread. The Plan labels a published result “At the first full check.”

The desktop highlight fades unrelated card backgrounds to 40% and keeps their text readable. Brief uses compact chip padding to fit all five choices on a 390 px phone. A goal sheet stays editable when AI is unavailable. The ledger records G61–G65 and O18.

I would score this release 8/10. The clearest moments are picking an owner directly from Chat and seeing the matching strategy and tasks together. I would tighten the goal sheet so updating one number takes less space. The nine drafts also show that three technically different wordings can have a similar tone.

### Release

Released to payobook.com on 10 December 2026 at 6:30 am Sydney time after the owner approved a separate restart. The normal release ran with `DBS=payobook` at commit `570eb0409` and returned OK. The live database has version `19.0.8.0.0`. All 80 deployed module files matched the commit. The hourly job, alert sender and sweep were active. Huddle remained uninstalled on payobook_template, p0clone, rize and sudima.

Chrome loaded Huddle's room-join screen and the updated service worker on payobook.com. The signed-in Payobook web client mounted and the Rize sign-in page loaded. Member-only Plan and gut-check interactions were checked on the private copy. The live browser check made no membership changes.

Server release record:

`2026-12-09 19:30 UTC | Codex | NOTE | pb_huddle | payobook | Direction part A, version 19.0.8.0.0, commit 570eb0409, release pbrel-20261209-192932-66263 OK. All 80 module files matched. Three jobs active. Huddle uninstalled on the other four databases. Live Chrome loaded the Huddle join screen, Payobook web client and Rize sign-in page.`

## Reusable room QR registration — 10 December 2026

Room admins can open **Room → Room QR code**, create a code, download it, copy its link or turn it off. A forwarded code admits the holder to that specific room after sign-in or registration and a profile save. The owner chose immediate admission. Turning the code off invalidates printed copies and outstanding joining sessions. Current members keep their access.

Existing members use their Payobook sign-in. Their own profile appears after authentication. New members enter a first name, optional last name and email, verify an eight-digit code and choose their password. The existing Payobook mail queue wakes immediately for verification codes. The profile includes editable names, optional key skills, domains and photo, and a read-only account email. New accounts use portal access. Finishing adds Huddle membership to the selected room and opens its chat. A later scan by the same member can update their profile.

| Check | Result |
|---|---|
| Product commit | `a8ab317de`. Product code and the translation catalogue are confined to pb_huddle. One existing file-reader test now fixes its reference date so the fixture remains valid over time. |
| Private server clone | Full suite ran 81 tests, with 80 passing and one optional websocket check skipped because the websocket-client test package is absent. Zero failures or errors in the final run. |
| Chrome on the private copy | At 390 × 844 and 1440 × 900 the QR and both joining paths worked. Checks covered an incorrect email code, native password setup, existing profile prefill, skill and domain tags, an uploaded photo, opening the requested room, disabling an existing code, horizontal fit and the regular Payobook web client. The registration walk used the private mail queue. |
| Payobook release | 19.0.8.1.0 from `2a18e5b2f`, run `pbrel-20261209-210638-11265`, approved for a separate restart. The release returned OK with zero upgrade errors. All 86 module files matched the release commit, all three Huddle jobs were active, and the other four databases reported Huddle uninstalled. |
| Live checks | Decoded the delivered QR image and checked the selected room, both welcome choices, registration fields and sign-in return path at phone and laptop widths with a clean console. A signed-in Chrome session showed its own prefilled profile and locked email. The regular Payobook web app mounted. No production test registration or verification email was submitted. |
| Owner delivery | The reusable image was delivered privately outside the public repository. No QR secret, private room name or account detail is in this report. |

## Registration without an emailed code — 10 December 2026

A new member scans the existing room QR, enters their name, email and chosen password, then taps **Create account and join**. They can add a photo, skills and domains on the same form or later from their profile. The account and membership become active together. The submitted email is unverified. If the address already has a Payobook account, the form directs the person to normal sign-in before showing their profile. The standard authentication and room access rules still apply.

Product commit `261e634ed`. The form accepts a previously open registration page and offers the new form when the old code page is submitted or reopened. The upgrade cancels outstanding Huddle verification emails. Invalid profile input rolls back the entire registration. The browser walk also caught an unavailable optional image decoder on the server. Huddle now offers an actionable photo error in that case.

The private suite reported 80 passes, one optional websocket skip, zero failures and zero errors. Chrome at 390 × 844 and 1440 × 900 covered single-submit entry, optional profile details, incorrect password confirmation, invalid photo rollback, an existing address, closing a QR, the old form route and the regular Payobook client. The upgrade test cancelled queued and failed code emails and preserved an unrelated email.

The owner approved a separate release after testing. Run `pbrel-20261210-014254-39706` from `74107595a` returned OK. Only payobook received version 19.0.8.2.0. All 86 module files matched the commit, all three Huddle jobs were active and the four other databases reported the module uninstalled. The original QR opened the new form on the live site at both widths. No live test registration was submitted. The owner received a private list of recovered members and personal first-password links for the new accounts.

## 10 December 2026 · P9 Calm and correct

The implementation is `1131c53bb` with Tidy up spacing in `f699753a8`. Code changes are confined to `pb_huddle`. Chat suggestions need evidence from the message. The reader checks earlier answers, task ownership and finishing words. Keeping a look-alike offers the existing task. Tasks have optional times, new rooms use the browser clock, long runs of notices fold, and Tasks offers a permission-checked merge.

| Private check | Result |
|---|---|
| Baseline on 19.0.8.2.0 | 81 suite entries, zero failures or errors, one optional websocket skip |
| Final private suite | 87 entries, zero failures or errors, one optional websocket skip |
| P9 numbered cases | Cases 201–222 grouped into six test methods, alongside the previous suite |
| W20 and W21 | At 390 × 844 and 1440 × 900, twelve DEMO messages produced zero repeated suggestions and zero unrelated completions |
| W22 | Six notices folded to one line and expanded in place |
| W23 | Keeping a look-alike showed “Already on the list”. Open it opened the existing task |
| W24 | Three look-alikes merged into the oldest. The empty group disappeared |
| Regular Payobook web app | Mounted in Chrome at both widths with a clean console |
| Real AI, original prompt | Three 25-message runs caught 9, 7 and 7 of 10 commitments. All three had zero repeats and zero wrong completions |
| Real AI, revised prompt | Three more 25-message runs caught 10, 10 and 10. Each had zero repeats and zero wrong completions. The model also proposed 2, 1 and 2 extra ideas or dates respectively |
| File check | The 87 module files on the private service matched the committed tree |

The first real replay sometimes classified a promise with a deadline as an event. The revised prompt distinguishes an appointment from work due on a day. G73 records that finding. Duplicate-alert and midnight tests now explicitly create a second task to keep their original scenarios. One run overlapped the replay with the hourly-job test and hit a database concurrency error. The final suite and browser checks ran separately. The Merge button measured 6.84:1 contrast at both widths. Test screenshots were reviewed and removed.

The private build scores 8/10. The weakest point is that the reader sometimes offers an idea or date for a casual remark. Members can dismiss it.

The owner confirmed that when a task owner explicitly says they finished their own task, Huddle marks it done immediately and offers Undo. This confirms R4 and is the behavior verified on the private copy.


At 12:08 am Sydney time on 11 December, release `pbrel-20261210-130724-72734` returned OK for commit `cc32b26e6`. The owner approved the immediate restart at 12:07 am. Payobook received version 19.0.9.0.0. The service recorded 50 seconds of downtime. All 87 deployed module files matched the release commit and all three Huddle jobs were active. Read-only checks confirmed the module remained uninstalled in payobook_template, p0clone, rize and sudima.

Chrome opened the live Huddle sign-in page at 390 × 844 and 1440 × 900. There was no horizontal overflow or console warning or error. The manifest identified Huddle and the server returned the P9 service worker. The regular Payobook and Rize entry URLs also reached their sign-in screens. Signed-in feature walks were performed on the private copy. No production room was opened or changed during these checks.

## 11 December 2026 · P10 Plan from files and shared ownership

Chat and Files now open the same review, including when an earlier read produced only a summary. Clear planning images and typed plans can offer strategy points from headed boxes, tasks from action lists and measurable goals. Members can change the lead and helpers, untick rows and tap Keep. Opening the review saves no records. The sender or a room administrator can request a fresh plan reading from the sheet or by replying in Chat. Old files are reread only on request. Private, locked, removed and forgotten files are excluded from Look again.

Private baseline: P9 had 87 suite entries and one optional websocket skip. The P10 suite includes the existing coverage and the numbered requirements 231–252. The changed defaults for photo selections and the document budget are reflected in the corresponding old tests. No automated test called an outside service.

| Invented slide, existing model | Strategy headings out of 9 | Actions out of 7 | Correct leads out of 9 | Numeric goal | Invented people |
|---|---:|---:|---:|---|---:|
| First prompt, each of three reads | 0 | 6 | 0 | Yes | 0 |
| Revised prompt, read 1 | 8 | 7 | 7 | Yes | 0 |
| Revised prompt, read 2 | 8 | 6 | 8 | Yes | 0 |
| Revised prompt, read 3 | 8 | 6 | 7 | Yes | 0 |

The first prompt missed all nine boxes and the last numbered action each time. The revised prompt missed the finance box in every read, the catalogue action in reads 2 and 3, and the quality lead in reads 1 and 3. No invented person was returned. The revised prompt met every per-read release threshold. The image, people and content were invented on the private copy. Six image reads used the same existing model and account. No production file or room was submitted.

For W25 the controlled Chrome fixture had three extra printed actions so the interface could be checked with exactly 20 proposals. The real-model trial retained the specified nine boxes, seven actions and one target. Chrome MCP independently confirmed that Chat and Files exposed the same Keep 20 review, while Files showed both the pending count and the kept count. The previous real room upload was left alone.

Quality score: 8/10. The weakest result was consistently missing one printed box. A member can correct a lead and review the suggestions against the image before keeping them.

Implementation commit `60eb5ea28`. The final isolated suite recorded 91 entries with zero failures or errors and one optional websocket skip. At 390 × 844 and 1440 × 900, W25 kept 20 printed items and opened Plan, W26 changed the lead, W27 opened the room QR from an unknown name, W28 reread an earlier empty file from a chat reply and W29 showed the same shared task in each helper’s Today view. The regular web app mounted at both widths, both consoles were clean, and the screenshots were reviewed and removed. Ledger entries G74–G75 describe the two reader issues.

Production release `pbrel-20261210-220722-12334` returned OK at 9:08 am Sydney time on 11 December. Release commit `0b9dbea1e` installed Huddle 19.0.10.0.0 on payobook only. All 87 module files matched the commit. All three Huddle jobs were active. The module was uninstalled on payobook_template, p0clone, rize and sudima. Live Chrome checked the Huddle sign-in page at 390 and 1440 pixels with no horizontal overflow or console errors and verified the P10 service worker. Authenticated file workflows used DEMO rooms on the private copy.

## 19 December 2026 · P11 personal alerts and original files

Commit 3a57fc670. Private P10 baseline 91 entries, P11 95 entries. Zero failures or errors after correcting the join-time check. W30–32 passed on the isolated service with two invented members, simulated clocks, two 30-minute reminders and a queued email. No external delivery. W33 Chrome at 390 × 844 showed channel status and queued a nudge. At 1440 × 900 a DEMO image opened from Files while AI was off. The regular web client mounted. Follow-up visual and console checks remain before release. No production deployment yet.

Decisions. Original files use the existing member-only route, with image and PDF previews and explicit downloads. Removing a message still removes its attachments. Email omits even the room name. Each timed reminder has a key for its member and scheduled time because one flag would silence later time zones. The new creation clock prevents transaction start time from hiding an alert issued immediately after joining. Test 100 now expects the approved 8 am combined note. No new AI calls. Provisional 8/10 because Office originals need a local viewer.

## 19 December 2026 · P12 chat and notifications

f44b04adb. Private suite 97 entries, zero failures or errors. Chrome DEMO Launch at 390 × 844 and 1440 × 900. Selected a person, confirmed @everyone, opened the inbox, searched, pinned and reacted. Fixed an empty mention list triggering legacy name matching and a stylesheet compilation issue. Normal web client mounted. Phone pushes were mocked. Notifications show the last 100 within 30 days. @me posts to the room with a personal one-hour reminder. It does not make the message private. Provisional 8/10. The search entry is inside Notifications. Release held for approval.

## 19 December 2026 · P13 file library

806e3594f. Private suite 98 entries, zero failures or errors. At 1440 × 900, opened Original, Summary, Actions and Ask with AI off. Pinned a DEMO image, assigned a collection and reopened from Brief at 390 × 844. The regular web client mounted. The AI call in the version comparison test was mocked. Locked, excluded and forgotten sources were withheld. The user links a previous upload using Organise this file. Answers cite extracted passages or photo notes, with up to 16 excerpts per question. Room-wide Ask looks through the latest 30 eligible read or partly read files. Provisional 8/10. Office files require a separate viewer. Release held for approval.

## 19 December 2026 · P14 questions and task status

1ece1d95d. 100 private test entries, zero failures or errors. A Chrome check revealed an empty confirmation field on an older DEMO task could break the task sheet. Corrected in aaf0bbfd2. Repeated at 1440 × 900 and 390 × 844. Confirmed the task, marked it blocked, verified Today showed it after refresh and checked a directed question appeared under Waiting for a reply. No new AI call. Questions use explicit person or pillar mentions with a question mark. A direct reply from each addressee clears their part. The sender can resolve or remind, at most daily. Score 8/10. An answer sent without Reply cannot be matched reliably. Not live.

## 19 December 2026 · P15 meeting preparation and commitments

3fbbed53c and aaf0bbfd2. 101 private test entries, zero failures or errors. Chrome on the private service at 1440 × 900 and 390 × 844. Created a DEMO topic, verified a blocked task and unanswered question appeared as suggestions, started a meeting, marked the topic discussed, ended the meeting and checked minutes. The test for unfinished topics confirmed they carry to the next meeting. Existing minutes logic retained. No external calls in tests. Score 8/10. Suggested topics depend on recorded status and linked replies. Not live.

## 19 December 2026 · P16 plan and workload

750e6af06. 102 private test entries, zero failures or errors. Chrome DEMO Launch at 390 × 844 and 1440 × 900. Saved a plan snapshot and compared numbers, checked a member's workload, shared a public forecast as goal lead and verified the at-risk goal appeared under Team workload. The private weekly gut check is separate and its answers never enter snapshots. Quarters follow calendar target dates. Plan snapshots are explicit and number history begins with changes made after upgrade. A milestone is a task linked to a goal. Score 8/10. The comparison is strongest for numeric goals. Not live.

## 19 December 2026 · Combined candidate 19.0.16.1.0

64bd372f6 adds one-choice polls, scheduled text, quiet hours, Seen by, linked replacement uploads and an update prompt. Test baseline 91, final suite 105, zero failures or errors on the private server. The original clone needed its older dependencies brought up to date before the baseline. All preparation was confined to the disposable copy. The final upgrade loaded the registry in 16.8 seconds, with an earlier phase taking 20.2 seconds. No changes to other product modules. The template has 1,226 English entries. No translated language file ships.

Chrome at 1440 × 900 on DEMO Launch posted and voted on a poll, scheduled and cancelled a text, saved quiet hours, supplied an invented file to the upload input, checked the staged replacement in Chat, sent it and opened the previous image. At 390 × 844, checked the poll, Seen by with no viewers, Brief → Files, the new upload, previous image and poll composer. The image loaded at its original 640-pixel width. Page widths were 390 and 1440 with no horizontal overflow. The file sheet's lowest measured text contrast was 6.32 to 1. Post poll measured 6.84 to 1 at rest and 8.75 to 1 on hover with a visible focus outline. Huddle's console had no warnings or errors on the final walk. The regular web client mounted. Screenshots were inspected in memory. No test screenshots retained.

For an existing upload, open Files and choose its name. Original opens first. Upload new version returns to Chat so the sender can check the file and reading setting before sending. The previous file stays available. The automated test compared original bytes before and after forgetting the AI findings. Removing the source message still removes the attachment. Deleted uploads cannot be recovered. Only the sender or room admin can organise a file.

Use @ in Chat and choose a name, strategy point, @everyone or @me. The last choice adds a personal reminder to a room-visible message. The bell opens Notifications and search. Use the chat tools menu for polls or scheduled messages. Scheduled posts support text only and can take up to two minutes to appear. They do not send mention alerts. Seen by means someone opened the chat at or beyond the post. It cannot prove they read the words.

Score 8/10. Push, email and outside AI were isolated or mocked. The checks do not establish real device delivery or live AI accuracy. Photo answers use extracted notes. No automatic skills matching, automatic detection of arbitrary dependencies, private direct messages, cross-room forwarding or voice/video calls in this release. Existing members' time zones are initialised on upgrade. Production was at 19.0.10.0.0 during testing. All new behaviour above was tested on the private copy.

## 19 December 2026 · Production release 19.0.16.1.0

The owner approved one immediate shared restart at 11:20 am Sydney. Commit `04b1420bf` contains the same Huddle files as tested revision `a553d2281` and the approval log. The release used the standard risky tier with a fresh payobook backup because the upgrade initialises member time zones. Run `pbrel-20261219-002039-60203` returned OK at 11:22 am Sydney. The backup took 35 seconds, the upgrade 25 seconds and the full run 103 seconds, including 56 seconds of downtime. No upgrade errors. All P11–P16 sections above are now released together.

Verified 97 of 97 files by SHA-256. Payobook runs 19.0.16.1.0 with all three Huddle jobs active and 67 total active jobs before and after. The other four databases have Huddle uninstalled. All five sites gave their expected responses, including the template's public 404 and internal 200. The public service worker identifies 19.0.16.1.0. Chrome verified the sign-in pages reached from Huddle and the Payobook and Rize web apps. Authenticated workflows were exercised only on the private copy. No real room was used for verification.

## 19 December 2026 · Phone updates and startup recovery

Implementation `7915e5c0c`, version 19.0.16.2.1. Only pb_huddle product files changed. There are 1,244 entries in the English translation template.

**What members see.** Huddle shows a branded opening screen before the app scripts load. If the room cannot open, it shows Try again and checks for a connection automatically. Once this version is running it checks at startup, on return, on reconnection and every five minutes while visible. It stages the replacement on the device and switches when safe on return or while idle. Active members see Update now and Later. The app waits during drafts, uploads, recordings, edits, unsent messages and meetings. Later defers the change for the current session. The top-right profile icon opens App version, Check for updates, Refresh Huddle and What’s new. A refresh tries to restore the room, tab and chat scroll position.

**Safety and support.** Keep the last working shell until the new one has mounted with matching files. Block reuse across accounts and after denied access. Limit automatic reload attempts to avoid a loop. Only fixed event categories reach the application log after an authorised connection, with no room, message text, account details or file data in the logged event. This maintenance release sends no notification. Future explicitly announced major releases can use the existing alert channel for members who chose all alerts. The 48-hour announcement window respects quiet hours and suppresses duplicate notifications across rooms. No live alerts or outside services were used for testing.

**Checks.** On the private server, 105 baseline tests and 109 final tests passed. Five additional worker tests passed in Node, including bad and interrupted downloads, login isolation, offline fallback, restart recovery and file exclusion. An early run with a browser on the test port showed requests after the test cursor closed. The final run used a separate port with zero errors and zero failures. The upgrade took about 15 seconds. Chrome at 390 × 844 and 1440 × 900 used DEMO Updates. The old version stayed open across the server change. A second upgrade from the first private build to 19.0.16.2.1 kept a draft, offered Later, checked manually and switched on a simulated return to Today. An unsaved profile edit blocked refresh. Chrome recovered without a tap after removing the app root and after opening Huddle during a real stop of the isolated service. The normal web client mounted. The final console checks were clean. No horizontal overflow. Profile update buttons had a 7.63 to 1 contrast ratio, underlined hover and a visible 3-pixel focus ring. Status text measured 10.14 to 1. Screenshots were inspected in memory only.

**Limits.** No physical iPhone or Android test. The installed copy must load this release once before it has the new recovery logic. The older build may still need its existing Refresh button or a one-time reopen. The phone controls when a suspended app resumes. Offline access depends on a previous working load and retained browser storage. The browser's simulated network loss left its online flag true, so Chrome showed the connecting page and recovered on reconnect. The saved offline shell path was verified separately in the worker tests. Score 8/10 pending device feedback.

**Production release.** Approved on 19 December 2026 at 12:04 pm Sydney and completed at 12:06 pm. The standard release of `45be864aa` included the tested Huddle files from `7915e5c0c`. Run `pbrel-20261219-010439-66310` returned OK. The fresh backup took 39 seconds and the upgrade took 22 seconds with zero errors. Total time was 108 seconds with a 52-second interruption.

Payobook is on 19.0.16.2.1. All 99 Huddle files matched by SHA-256. All three Huddle jobs are active and the overall active job count stayed at 67. Huddle remains uninstalled on payobook_template, p0clone, rize and sudima. The five sites returned their expected responses, including the template’s public 404 and internal 200. A clean Chrome session reached the Huddle, Payobook and Rize sign-in pages, verified HTTP 200 for the recovery page with Try again and confirmed the live service worker reports 19.0.16.2.1. Signed-in tests used the private copy only. No release notification was sent.

**Test isolation finding.** The private service had zero scheduler threads and blocked external network access. During cleanup, the disposable database showed 40 jobs with last-run times in the test window and 37 active after dependency upgrades. All three Huddle job times were during initial clone preparation. The copy recorded zero newly sent emails, sent Huddle alerts or Huddle AI calls during the window. Those counts do not establish whether any unrelated jobs contacted an outside service. Disabled the remaining jobs and removed the test database, its private files and the dedicated service. No live room was used for testing.

## 19 December 2026 · Reactions and mobile startup

Implementation `7ef470fef`, release `2ce26fee4`, version 19.0.16.3.0. Only pb_huddle product files changed. The English template has 1,255 entries. The owner requested emoticons specifically for reactions. The 12 choices use the device’s emoji font. Existing Agree, Thanks, Concern and Got it reactions retain their original keys and counts. A member can choose multiple different reactions, one of each, and tap again to remove their own. No reaction alerts. Hold a message on the phone or tap it and select the smile button. On a laptop, hover, right-click or focus a message and press Enter. Open Who reacted to see names.

An anonymous startup event was recorded near the reported incident. It cannot identify the affected phone or establish the cause. The opening page now gives the browser time to paint before loading the bundles. It checks for an actual visible screen after returning to the app, including a missing or zero-height room. A slow connection offers Try again after nine seconds and allows 45 seconds before automatically retrying. Explicit loading errors still trigger recovery immediately. The application log accepts only fixed failure categories.

**Checks.** Baseline 109 module tests. Final 112 module tests and five worker tests with zero failures or errors. Private PostgreSQL instance on a separate socket. No scheduled jobs ran. Chrome on the private DEMO Reactions room at 390 × 844 and 1440 × 900. A simulated return switched from 19.0.16.2.1 and displayed an existing reaction. Tested long press, tap, keyboard and context menu, selection and removal, counts from two members and Who reacted. Visible focus, hover and no horizontal overflow. The names measured 6.32 to 1 contrast and the summary 6.84 to 1. A simulated missing layout and a zero-height layout both recovered automatically. The initial slow-network run showed an early timeout, so we extended the automatic retry interval. On the final build the opening screen stayed visible during a forced 14-second script delay and the room opened without a tap. The regular web client mounted. Console checks clean. Screen captures were inspected in memory. The test services and their data were removed. No physical iPhone test, so device-specific behaviour remains to be confirmed.

**Release.** Owner approval recorded at 12:26 pm Sydney. Standard run `pbrel-20261219-012635-69970` returned OK at 12:28 pm. Fresh backup 37 seconds, upgrade 22 seconds, 55 seconds down and 109 seconds total. All 99 files matched by SHA-256. Payobook has all three Huddle jobs active and 67 active jobs overall before and after. Huddle remains uninstalled on payobook_template, p0clone, rize and sudima. All five site checks returned their expected responses. Chrome reached the Huddle, Payobook and Rize sign-in pages and verified the live recovery document and worker. Signed-in tests used only the private copy.

## 19 December 2026 · Chat gestures and multiline drafts

Implementation `e1c725614`, version 19.0.16.3.1. Only pb_huddle product files changed. A smile beside the lower right of each delivered message opens the same sheet as a half-second hold. Reply, Edit and Remove appear first when permitted. The existing 15-minute edit limit and removal confirmation still apply. Touch users can use Copy. The draft grows with line breaks and wrapping, up to eight lines or a smaller limit with the keyboard open. Longer drafts scroll inside the box.

**Private checks.** DEMO Touch in Chrome at 390 × 844 and 1440 × 900. A browser touch press held for 920 ms and released left 12 reactions visible and no text selected. Direct tap, reaction count, own and other member actions, scroll cancellation, swipe reply, edit, removal, keyboard focus, phone Enter, desktop Shift+Enter and desktop Enter passed. A restored three-line draft grew from 40 to 80 px. A long wrapped draft stopped at 180 px and clearing or sending returned to 40 px. Both widths fit without horizontal scrolling. Normal Payobook mounted and the updated screens had no console errors. No saved screenshots or live room changes. Physical phone behaviour remains unverified.

**Tests.** Baseline 112 discovered, 111 passed and one skipped. Final 113 discovered, 111 passed and two skipped. Both skipped checks ran separately in Chrome because the server test runner lacks websocket-client. The older Today assertion expected team progress. Updated that test to the P10 personal ring rule and confirmed the ordering and per-member totals at both widths. No Today product change. Five phone worker tests passed. The smile had contrast of 6.84 to 1 at rest and 5.78 to 1 on focus. No new translatable text. See G85.

**Release.** Ready for payobook only, awaiting approval for the shared restart.
