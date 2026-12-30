# Six back-office guides · 30 December 2026

Six scripts and their practice data are ready for recording. The public catalogue has 30 entries. Its original 24 entries match the previous revision exactly. The new six have no duration or tracks yet. Neither Help nor a direct media link will play them until a validated export replaces those entries. No database, app, recorder, commit, push or deployment was used here.

## What the guides cover

All six use the Back office recording group, 1280 × 720 at 1.5×, English and Vietnamese pictures and English, Vietnamese and Indonesian captions and speech. Indonesian starts on the English picture. Each guide has three or four named chapters. The recorder checks 60–120 seconds and 3–6 chapters. Final lengths, pictures, spoken labels and saved results still need a real run.

| Case | Path and reason for choosing it | Who gets the guide | Learn |
| --- | --- | --- | --- |
| `office.approve-overtime` | Workforce → Overtime → Waiting for a decision → Lan Nguyen → Approve → Processed. The request shows the reason and the regular and bonus hours. Check that both hours were approved for payroll. | Workforce tab plus attendance manager access to the queue. Bonus review alone is insufficient. | `wftime`, `wftoday` |
| `office.fix-a-clock-time` | Workforce → Time → Exceptions → previous week → Minh Tran → Use shift times → Save times. HR can keep the real 1 pm start, supply the missing 5 pm finish and see the row leave the list. Check the recent save, eight hours and no gap. | Time tab, Time officer and attendance correction rights. | `wftime` |
| `office.plan-shifts` | Workforce → Schedule → Week → next week → Monday → Sales → Publish. Starting from an empty week makes the three drafts and all three published shifts easy to count. Check employee access and pending confirmations. | Schedule tab and attendance officer access with shift creation and editing. | No lesson teaches planning and publishing a roster. |
| `office.send-payslips` | Payroll → Pay out → finished Sunrise run → Payslips out → Send payslips. Check all three saved results and switch to Lan’s own My Payobook → Payslips page. The email and employee page are separate ways to get a copy. | Pay out gate for payroll managers, eligible finance roles or administrators with run access. | `afterrun` |
| `office.change-pay` | People → Employees → Contracts → Lan Nguyen → Change pay → Save → Job changes. Use the guided calculation so the current 18 million dong stays in place until 19 million starts next month. Check the saved change and the running contract. | Contract manager with pay visibility, contract editing, job change preparation and the guided panel installed. | `payreview` |
| `office.record-a-leaver` | Search → Resignations → An Bui → Approve → confirm → People → Exits. An has handed in the request and the manager has checked it. HR checks the reason, accepts the requested day and verifies the dated checklist. IT must arrange access removal. Final pay and clearance remain separate. | Lifecycle manager or administrator with the Exits feature enabled and permission to write resignations. | `exits` |

Every guide checks the sidebar item and section, screen permissions and recording availability before listing or streaming. The product library uses the same Payroll, People and Workforce headings as before. All six have a Show me how button with the existing compact style and tooltip at 1000 pixels and below. The shared time lesson offers a list of the authorised guides instead of stopping at the first one.

## Changes and findings

- **pb_help_videos 19.0.1.3.0** adds the six entries, access checks, buttons and matching in three languages. The player follows the language passed by Learn or the drawer. The Help videos tab follows both switches. The matcher recognises “duyệt đơn xin nghỉ”, final “không?” and “được không?”, “I don't know how to…” and “Why can't I…?”. It still blocks actual refusals, pending decision questions and unrelated record details.
- **pb_pay_delivery 19.0.1.9.3** corrects a misleading completion message, count and employee result on the filmed screen. The product saves a protected PDF and queues email. Its old wording said delivery was complete. The display now says queued for email. The stored status and sending logic are unchanged. With mail disabled the three messages should stay in the private queue. There is no proof of receipt. Lan can see a finished slip without waiting for email. Verify this on the practice host.
- Label checks used the module translations. Vietnamese includes **Duyệt**, **Đã xử lý**, **Dùng giờ của ca**, **Quên chấm công**, **Lưu giờ**, **Tuần**, **Công khai**, **Chi trả**, **Phiếu lương ra**, **Gửi phiếu lương**, **Thay đổi lương**, **Đánh giá hằng năm**, **Lưu**, **Đơn nghỉ việc** and **Nghỉ việc**. The roster count uses “được xuất bản” while the button uses “Công khai”. “Phiếu lương ra” and “Được ký tắt bởi” are awkward. These cosmetic labels are unchanged.
- No local Vietnamese entries were found for **Close**, **Approval history**, **hours**, **regular overtime hours** or **bonus hours** in the overtime detail. The resignation form lacks local entries for **Who**, **When**, **Why they are leaving**, **Approve**, **Reason on the record**, **Last working day asked for** and **Agreed last working day**. Shared translations may supply some of them. Named action captions take the button text from the picture, including the confirmation. Other lines explain what to check without guessing a translated field label.

## Seed, snapshot and record

Use the current worktree root in each terminal. Start with the private database engine on loopback port 5544, today's verified `hv_office_seeded` and `hv_office_seeded_vi`, the matching practice file store and the app stopped. See the [seed guide](../../../tools/help-video/seed/README.md) if rebuilding those originals. Keep external mail disconnected. Export the matching `HV_PASSWORD` privately in terminal one. No password belongs in a command or report.

```sh
sh tools/help-video/seed/n4.sh en &&
sh tools/help-video/seed/n4.sh vi &&
sh tools/help-video/seed/n4.sh serve
```

The first two commands each restore a fresh office copy into the disposable `hv_demo` twice, once per variant. They run the selected seed twice per variant, compare the complete `HV SEED OK` lines including IDs, and save snapshots only on agreement. The five shared cases use `hv_n4_seeded` and `hv_n4_seeded_vi`. Only the leaver uses `hv_n4_exit` and `hv_n4_exit_vi`. The originals stay intact. The last command starts the loopback practice app on 8169 with scheduled jobs disabled.

Hoa stays in DEMO Sunrise Trading. The shared copy gives her the payroll manager role needed for delivery and wage changes. She is Lan’s overtime approver. Mai gains an employee login. The pay change example uses the practice company’s no-approval setting. The exit copy gives Hoa lifecycle manager rights and Minh an internal manager login for the review. Only this copy adds An Bui and a running contract. Both copies reject an active outgoing mail server.

In terminal two, use the existing local packages and ignored account map in the sibling worktree. The link is only needed when this worktree lacks the map. Each named command restores the matching snapshot before each picture. The default voices include all three languages.

```sh
cd tools/help-video
export NODE_PATH="$PWD/../../../helpvideos/tools/help-video/node_modules"
test -f accounts.local.json || ln -s "$NODE_PATH/../accounts.local.json" accounts.local.json
export HV_BASE=http://127.0.0.1:8169
node run.js office.approve-overtime --lang all &&
node run.js office.fix-a-clock-time --lang all &&
node run.js office.plan-shifts --lang all &&
node run.js office.send-payslips --lang all &&
node run.js office.change-pay --lang all &&
node run.js office.record-a-leaver --lang all
```

Stop on any failure. Review the recordings and checks before publishing. From the same recording directory, the following commands validate the two pictures, three voices and three caption files per picture for all six cases, preserve the original 24 entries and copy only the 72 new private files. Use a fresh empty destination outside the repository.

```sh
node catalog.js &&
node export-catalog.js --n4-only &&
sh export-media.sh --n4-only "$HOME/help-video-n4-media"
```

The metadata-only command was `node tools/help-video/export-catalog.js --prepare-n4` from the repository root. It cannot create playable entries or replace recorded timings.

## Selectors awaiting on-screen checks

These were checked against source only. Verify visibility, translations, uniqueness, scroll position and hit targets after each refresh in both languages. The header anchors below also need the width and access checks in [N4 needs](N4_NEEDS.md).

- **Shared** — `.o_action_manager`, `.pbhvo-hint`, `.pbhvo-label`, `[data-coach="wf-tabs"] button[aria-current="page"]`, `.wfctx-week button.wfctx-nav` with or without `.wfctx-flip`, and `.wfctx-weeklabel`.
- **Overtime** — `[data-coach="wf-ot-queue"] .panel-h`, `.wf-stage.todo`, `.wf-stage.ready`, Lan’s `.ot-card` with `.who`, `.dt`, `button.nm`, `.split`, `.ap`, `.acts button.primary` and `.stchip`. In `.pbot-modal.wf-check` check `.m-h button`, `.m-b > b`, first direct paragraph and `.wf-split`.
- **Clock** — `[data-coach="wf-time"] [role=tab]`, `.pbtimehub-ctx`, `[data-coach="wf-exceptions"] .pbaf-panel.exceptions .panel-h`, Minh’s `.xr` with `.xr-who`, `.xr-day`, locked and editable `.wf-tbox`, `.fix > button.ghost:not(.save)`, `select.why`, `button.save`, `.pbaf-recent-t` and `#pbaf-recent-list li .tm`.
- **Schedule** — `.pbsc .pbsc-tools`, `.pbsc-seg__b[aria-selected=true]`, `.pbms-ctx`, `.pbsc-counts b`, each named `.pbsc-emp .n` and the next sibling cell of the employee block, `button.pbsc-tmpl`, `.pbsc-card.is-draft`, `.is-conflict`, `.is-published` and `.pbsc-tools button.primary .pbsc-badge`.
- **Delivery** — `.pbpd-picker-head`, `.pbpd-run-card` with `.nm`, `.pd`, `.hc`. Under `[data-coach="dl-slips"]` check `.lane-h`, `.ttl`, `.sub`, `.pbpd-recips .txt`, first `.pbpd-send-row button`, `.summary .ok`, `.summary .bad` and Lan’s `.pills .pill`. Under the signed-in employee’s `.pbme-pay-card` check the slip link, `.pbme-pay-top`, `.pbme-badge--done` and `a.pbme-btn--ghost`.
- **Pay** — `[data-coach="ct-head"]`, `[data-coach="ct-roster"] .nm`, `.pbc-head[data-desk-id] .pbc-wage .v`, visible `button.pbpb-change-door`, `.modal-dialog:has(.pbpb-change)`, date input, `.pbpb-change-fields select`, `#change-pbpb-head`, `.pbpb-agreement del`, `.pbpb-header .pbpb-title`, `.modal-footer button.primary` and the matching `tr.pbjc-row .pbjc-badge.is-scheduled`.
- **Leaver** — `.o_data_row td[name=employee_id]`, `.o_form_view`, visible `.o_field_widget` for employee, reason text, departure reason and requested and approved dates, `button[name=action_hr_approve]`, `.modal-dialog .modal-footer button.btn-primary`, `button[name=action_open_case]`, `.exb-head-actions` and An’s `.exb-card` with `.exb-when`, `.exb-when-d`, `.exb-clear`, four `.exb-light` indicators and `.exb-ff .pbim-badge`.

## Offline checks

- `python3 -B pb_help_videos/tests/office_offline.py` passed 17 tests, including the 224-line matching corpus.
- `node --test pb_help_videos/tests/*.cjs tools/help-video/test/export.js` passed 18 tests. Temporary files tested both exports and rejected incomplete or failed guides.
- In `tools/help-video`, `node test/captions.js && node test/errors.js && node test/phone.js && node test/office.js && node test/voices.js` passed. The recorder tests used the existing Playwright and ffmpeg-static packages via the sibling `NODE_PATH`. No installation, browser or recording was needed.
- `python3 -B -m unittest tools/tests/test_backoffice_review.py` passed 17 tests. Python compilation, XML, JSON and PO parsing, message catalogue compilation, shell and JavaScript syntax and whitespace checks passed.
- The shared release log could not be refreshed from this sandbox. No release actions were taken. Practice app and Chrome checks remain with the recording session.

## Files changed

- `docs/handovers/helpvideos/N4_NEEDS.md`
- `docs/handovers/helpvideos/N4_SIX_OFFICE_VIDEOS_REPORT.md`
- `pb_help_videos/__manifest__.py`
- `pb_help_videos/data/catalog.json`
- `pb_help_videos/static/src/offers.js`
- `pb_help_videos/static/src/office.js`
- `pb_help_videos/static/src/office.scss`
- `pb_help_videos/static/src/office.xml`
- `pb_help_videos/tests/offers.test.cjs`
- `pb_help_videos/tests/offers.tsv`
- `pb_help_videos/tests/office.test.cjs`
- `pb_help_videos/tests/office_offline.py`
- `pb_help_videos/tests/test_videos.py`
- `pb_help_videos/videos.py`
- `pb_pay_delivery/__manifest__.py`
- `pb_pay_delivery/i18n/id_ID.po`
- `pb_pay_delivery/i18n/vi_VN.po`
- `pb_pay_delivery/static/src/js/pb_pay_delivery.js`
- `pb_pay_delivery/static/src/xml/pb_pay_delivery.xml`
- `tools/help-video/README.md`
- `tools/help-video/cases/office.approve-overtime.js`
- `tools/help-video/cases/office.change-pay.js`
- `tools/help-video/cases/office.fix-a-clock-time.js`
- `tools/help-video/cases/office.plan-shifts.js`
- `tools/help-video/cases/office.record-a-leaver.js`
- `tools/help-video/cases/office.send-payslips.js`
- `tools/help-video/export-catalog.js`
- `tools/help-video/export-media.sh`
- `tools/help-video/kit.js`
- `tools/help-video/office-story.js`
- `tools/help-video/office.js`
- `tools/help-video/reset.sh`
- `tools/help-video/run.js`
- `tools/help-video/seed/README.md`
- `tools/help-video/seed/n4.sh`
- `tools/help-video/seed/seed.py`
- `tools/help-video/test/export.js`
- `tools/help-video/test/office.js`

## Run 1 fixes

I reviewed the ten failed run records and all 17 failure pictures. The Vietnamese overtime attempt stopped before recording and has no picture. Both leaver recordings passed. Its script, seed branch, snapshots and recordings are unchanged.

| Guide | What happened | What changed |
| --- | --- | --- |
| Approve overtime | The English drawer put **Close** in the corner reserved for notifications. The Vietnamese start check required Lan’s exact name within 20 seconds. The log cannot tell us whether loading or a saved filter hid the card. | Wait for the queue controls, choose the waiting stage, collapse the filter panel and find Lan’s name button inside the queue. Allow 60 seconds for the controls and 45 for the card. Use Enter on **Close** and **Processed**, with both visibility checks and the pointer kept out of the corner. |
| Fix a clock time | The recorder could take the reply from opening Exceptions while waiting for the previous week. In both languages the second picture shows 21–27 December, Minh’s Friday row and the missing clock-out. | Match the request’s Monday and Sunday, verify the dates in the reply and wait for Minh’s row to settle. The existing punch and the loaded screen were correct. No attendance change was needed. |
| Plan shifts | All three shifts were published. Twelve captions and the waits between them took 148.11 and 149.577 seconds. | Nine captions in three chapters combine the week and arrow, then the draft count and **Publish**. Check next Monday in the reply and on screen. Keep all three assignments, publication and confirmation checks. Only this guide uses a 3.5-second minimum when loading already takes time. Longer speech, reading time and the 35% and 85% checks still take priority. |
| Send payslips | Both later pictures show the PDF maker was missing. The failed send rolled back before any delivery rows were saved. The app still announced approval and showed **Waiting for approval**. The bank preview separately excluded the three employees because the practice records lacked bank details. | The recorder reports PDF creation or protection errors without printing private data. The main seed fills missing bank details with invented values and checks that three are eligible and none are left out. The recording checks that preview too. **pb_pay_delivery 19.0.1.9.4** shows **Payslip sending stopped** and the reason when a pending batch has a blocking error. A genuine approval wait keeps its usual message. Approval rules and email delivery are unchanged. |
| Change pay | The highlighted wage was the copy at the top right of the drawer. Every pointer position around it was inside the reserved notification area. | Highlight the wage on the Terms card above **Change pay** before and after saving. Select the previous base wage separately from any other pay amounts in the comparison. |

**Access warning.** None of the five scripts calls the failing access method directly. Office sign-in, session data and Help visibility use the shared access checks. The portal-only check catches this error, logs it and returns false. The payslip guide also signs in as Lan and opens her own employee page. The error could affect access or loading, but the recordings do not establish it as a cause of these failures. No access or portal code changed.

### Run 2

Refresh the changed pay delivery module on the practice copies for the new status and translations. With the app stopped, the original office copies current and the private login already set, run only these commands from the worktree root.

```sh
sh tools/help-video/seed/n4.sh en main &&
sh tools/help-video/seed/n4.sh vi main
```

Each command tests the seed twice and saves only the matching main snapshot, `hv_n4_seeded` or `hv_n4_seeded_vi`. The N4 seed deactivates active outgoing servers and verifies none remain active. Keep mail and scheduled jobs off. Start the practice app with the PDF maker on its search path and PDF protection available. Repeat only the first five recording commands above. Skip both exit seeds and the leaver recording.

### Checks and files

All offline suites listed above passed again, including 17 office tests, 18 library and export tests, 17 review tests and the five recorder test scripts. The new checks cover a late week reply, keyboard activation, PDF failures, genuine approval waits, queued email and the real roster script with simulated delays. Nine captions fit 60–120 seconds with both zero and eight seconds of loading per caption and four seconds of sample speech. Separate offline checks covered the account format, a second pass without bank writes, variant selection, syntax, XML, JSON, translations and whitespace. No practice app, database, recorder or browser was run. Actual timing, the Vietnamese overtime start, the pay change, corrected Friday and protected PDFs still need the next recordings.

- Five case scripts under `tools/help-video/cases/` for overtime, clock time, shifts, payslips and pay changes.
- `tools/help-video/office.js`, `office-cue.js`, `office-story.js`, `test/office.js`, `seed/seed.py` and `seed/n4.sh`.
- `pb_pay_delivery/__manifest__.py`, `static/src/js/pb_pay_delivery.js`, `static/src/xml/pb_pay_delivery.xml`, `i18n/vi_VN.po` and `i18n/id_ID.po` in that module.
- This report.

## Fix round 1 (batch check)

All six guides passed recording before this review. Re-record only **Record a leaver** and **Fix a clock time**, with both screen languages and all three voice and caption tracks. Keep the recordings of Approve overtime, Plan shifts, Send payslips and Change pay.

| Item | Change |
|---|---|
| T1 | The first caption now starts on the Resignations list and asks the viewer to open An Bui’s request. It no longer describes a search. |
| T2 | The script waits for the splash to clear, opens People from the sidebar, waits for the Employees view to settle and clicks Exits. It scrolls the rail into view or opens More first if Exits is folded. The date check starts on An’s card. This removes the full page reload. |
| T3 | The last caption in all three languages describes the saved Friday afternoon entry from 1 pm to 5 pm and the cleared exception. The recording still checks eight hours for the whole day. |
| T4 | Added Vietnamese translations for the Resignations title, list, search, form, buttons, fields, stages and confirmation messages. The captions use the matching labels. Each click reads the wording from the actual button. |
| T5 | At 1000 px and below, Exceptions puts the round help button beside the title. Schedule puts it beside the period selector and Exits groups it with the first controls. Tighter horizontal spacing leaves room for the 44 px button. |
| T6 | Contracts ending soon and All contracts now offer the same Change pay video to people with access. The guide still starts in All contracts. |
| T7 | Exits and Pay review can show **Video · length** alongside Guide, Watch and Try. The actions wrap in narrow columns. A screen marked **Not in your menu** gets no video link in the row or the outline. |
| T8 | Added English, Vietnamese and Indonesian ways of asking what to do when someone leaves. The tests cover the three reported questions, resignation, quitting, last days and unrelated or personal requests. |
| C8 | Runs and Close a week use the same round button and translated tooltip as the other guides at 1000 px and below. Close keeps it by the title. The Time off batch tip can wrap beside its button on tablets. |
| Pay out | Corrected the Vietnamese translation of **Money out** from “Hết tiền” to “Tiền chi ra”. The existing Vietnamese Send payslips recording retains the old wording as requested. |

### Upgrades and recording

Upgrade **pb_offboarding 19.0.1.6.3**, **pb_pay_delivery 19.0.1.9.5**, **pb_learn 19.0.20.13.67** and **pb_help_videos 19.0.1.3.1** on the practice copy used for the screen check. Refresh Vietnamese translations and the browser assets.

**No seed variants need to be rerun.** No practice data or seed code changed. Apply the pb_offboarding upgrade to the saved Vietnamese exit copy `hv_n4_exit_vi` before filming. The recorder restores it over `hv_demo` for that picture, so upgrading only the disposable database would lose the translations. If the workflow only upgrades the original office snapshot, upgrade `hv_office_seeded_vi` and rebuild just that exit copy with `sh tools/help-video/seed/n4.sh vi exit` while the practice app is stopped. Keep the English exit and both main snapshots.

With the existing recording setup from above, run these in `tools/help-video`.

```sh
node run.js office.record-a-leaver --lang all &&
node run.js office.fix-a-clock-time --lang all
```

After reviewing the new pictures, captions and sound, refresh the catalogue and private media using the N4 export steps above so the displayed lengths match the new recordings.

### Checks

- All 17 offline office tests passed, including all 240 matching examples. All 18 library and export tests, 17 back-office review tests, 122 Learn library checks and the five recorder test scripts passed. The recorder tests used the sibling worktree’s local packages.
- Simulated both languages with the actual case scripts. The leaver used 13 captions with a scrolling rail and 14 with More. The clock correction used 12. Checked the three caption languages and the saved result checks with sample replies.
- Python and JavaScript syntax, XML, JSON, both Vietnamese files, duplicate checks, `msgfmt --check`, stylesheet compilation and whitespace checks passed. Verified 71 references for 64 resignation terms against the views, action, fields and selection values. The marked caption labels match the translation entries.
- The practice app, recorder and databases were left alone. The local browser launch stalled and the dedicated browser tool required approval, so there are no new measured header heights. On the practice copy, compare the ten buttons at 1001, 1000, 768 and 390 px with and without help, including tooltip, focus and wrapping. Check Contracts, both Learn access states, the translated prompt and the filmed People menu path.

### Leftovers from the batch check

- Raw dates “2026-12-23” and “2027-01-04…”, “1 requests” and “request(s)”.
- “Needs you” still lists an approved request.
- Pay out shows the `{account_last4}{birth_year}` pattern. The breadcrumb says “Payments and delivery” while the menu says “Pay out”.
- The Change pay dialog has tiny unstyled Save and Close buttons and a cut-off take-home figure. It also shows “What changes: Pay, pay”.
- Empty-filter text “Nothing matches “” here”.
- Mixed “làm thêm giờ” and “tăng ca”, blank Vietnamese menu labels for Joiners and one Workforce item, and “Thoát khỏi cuộc trò chuyện”.
- The Saturday column cuts off at “SAT 9 Ja”.
