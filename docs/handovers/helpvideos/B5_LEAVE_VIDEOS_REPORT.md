# Leave help videos · batch 5

**Rebuild both Leave snapshots, then record guides 74 and 81 in English and Vietnamese.** Nine of the original ten passed both screens in practice run 2. Keep those passes for this rehearsal. The full batch now has eleven guides. Download leave records stays as an extra guide. The first 70 catalogue rows are unchanged.

## Run 2 fixes · 31 December 2026

- **74 · Add days.** Both [failed takes](B5_RUN2_failures.txt) showed **Take days away** selected. The preview went from seven days to six. The guide now chooses **Add days**, checks the selected button and verifies a one-day increase before saving. It checks the signed change in Lan’s row and reads back her balance.
- **81 · Cancel or shorten approved leave.** In **Workforce → Time Off → Balances**, open Minh Tran. Note the starting balance. In **Requests**, open **Change dates** for his three approved days. Keep the first two days, check the one-day return, enter a reason and choose **Save dates** once. The guide checks the same request is still approved and both local notifications were queued. It points out **Cancel leave** without pressing it, checks the higher balance and ends on **Leave shortened** with the reason. The history line must not credit a second day.
- **Two separate forms.** The balance script uses `aside.pbto-person.pbto-change`. The date script uses `dialog.pbto-modal.pbto-change[open]`. The date dialog’s button, focus and phone styles also applied to the balance drawer. They now require the modal class. The recorder draws inside the open dialog so the browser cannot cover the orange outline or pointer with its backdrop.
- **Access and search.** The new guide appears under **Show me how** on Balances and maps to the Time Off lesson. It requires the normal Workforce and Time Off gates, leave officer membership, read and write rights and at least one approved request that passes the same check as the buttons. The check uses the viewer’s companies and record rules, including restrictions on their own leave and unfinished approvals. It also protects direct media links. A personal withdrawal or a waiting decision stays separate.
- **Practice example.** Minh has a linked practice account. The seed picks an open Monday through Wednesday in the recording month, skipping the seeded holiday, locked dates and frozen timesheets. It checks the three dates against the product’s lock and pay rules and runs a preview as Hoa. The preview must leave the original three days intact. For 1 January 2027, with no further locks, expect 25–27 January, shortened to 25–26 January, and nine annual days rising to ten. The second seed pass must return the same booking ID, dates and starting balance.
- **Verification.** The changes below were tested offline. Real saves, notification queues, native dialog outlines, translated screens, sound and playback still need a practice run. See [the remaining checks](B5_NEEDS.md).

## Run 1 fixes · 31 December 2026

The supplied run log and stills show ten passing takes, six startup timeouts and four failed walkthroughs. The changes below passed offline checks. The practice app, database, recordings and playback were unavailable for this review.

- **71 · Apply for someone.** Clicking a result under Employee could also activate the help button inside the label. Learn now keeps the search box as the label's control. The guide keeps focus in that box, outlines the highlighted Lan Nguyen result and presses Enter. It uses the Time and Hiring pointer approach for the leave card, dates and File leave. It checks the selected person and kind before filing. All overlay checks still run, including the check for a card that appeared briefly.
- **78 · Change approvers.** The English search matched two rows. The guide now matches the exact translated name, practice company and whole-day unit. It checks the current manager route and uses the desktop selector on that one row. After saving, it scrolls back from the right-hand columns to the name before reopening the drawer. It checks the saved kind, company, unit and route, then the visible order of reviewers.
- **Startup.** All six navigation failures were on the first Workforce page. Leave takes now allow 120 seconds for navigation during sign-in and initial loading. The limit returns to 45 seconds before filming. Other batches keep their original limits. No extra page is loaded and no save is retried.
- **Other eight guides.** The balance correction picker uses buttons. The balance search, refusal reason and setup editors already click inside their fields. Calendar and download use buttons or table cells. The template and field-help review found no second use of the affected picker. See [practice checks](B5_NEEDS.md).

Run 2 passed both corrected guides and all six takes that had timed out on startup.

## Record on the private practice Mac

Start both terminals at the worktree root. Use the [practice setup](../../../tools/help-video/seed/README.md) to prepare today's English and Vietnamese office copies, `hv_office_seeded` and `hv_office_seeded_vi`. Use the same Vietnam date for preparation and recording. Rebuild the copies after a date change. Keep the matching practice file store. Stop the practice app and leave the private database engine running on 127.0.0.1 port 5544.

Use only the disconnected practice company and invented people. Keep mail, calendar connections, scheduled jobs and external integrations off. Set the private `HV_PASSWORD` in terminal one. The ignored login map needs Hoa's practice login. The recording Mac needs the existing browser tools and the Samantha, Linh and Damayanti voices.

### Terminal one · seed, compare, save and serve

These commands replace the disposable `hv_demo` and the two Leave snapshots. They do not change the source copies.

```sh
sh tools/help-video/seed/b5.sh en &&
sh tools/help-video/seed/b5.sh vi &&
sh tools/help-video/seed/b5.sh serve
```

The script refreshes the Hub, employee portal, Time Off, Leave set-up, Learn and Help videos packages on the practice copy. Each language must print two identical complete `HV SEED OK` lines, including IDs, before its snapshot is saved. Expect `hv_b5_main` and `hv_b5_main_vi`. Leave the app running on 127.0.0.1 port 8169. The seed checks the actual database, connection, practice company, staff, officer, permissions, dates, approval seat, calendar entries and remaining allowance. The local mail destination is a closed loopback port.

There is one starting point per language. The seed checks the original open-ended grants for Lan, Mai and Minh and never adds another annual grant at New Year. Lan's original 12 annual days cover the three days taken earlier. January 2027 adds approved annual leave for Lan on 5 and 19 January and waiting requests for Mai on 8 and 22 January. The dates move with the month. The seed checks the calendar through Hoa's account. Her assigned sick leave request is on the third Thursday of the next month. Filing annual leave uses Thursday of the next week. The new holiday uses the first Friday in December of the displayed year. All examples reset between takes.

### Terminal two · record all eleven

```sh
sh tools/help-video/record-b5.sh
```

The wrapper checks the private login map, uses local packages or the sibling `helpvideos` worktree and stops on a failed guide. Every take restores the right snapshot. Expect 22 pictures, English and Vietnamese only. Each has English, Vietnamese and Indonesian voice and captions. Each story uses the Back office group, role `office`, set 11, wide 1280 × 720 at 1.5 scale, three to six chapters and a 60–120 second recording limit.

For this rehearsal, use the three setup lines below, followed by only the `add-leave-days` and `cancel-approved-leave` commands. The full wrapper replaces previous takes. Substitute `--lang en` or `--lang vi` to retry one screen. Always reset.

```sh
cd tools/help-video
export NODE_PATH="$PWD/../../../helpvideos/tools/help-video/node_modules${NODE_PATH:+:$NODE_PATH}"
export HV_BASE=http://127.0.0.1:8169
node run.js office.apply-leave-for-someone --lang all
node run.js office.check-a-leave-balance --lang all
node run.js office.see-who-is-off --lang all
node run.js office.add-leave-days --lang all
node run.js office.refuse-a-leave-request --lang all
node run.js office.download-leave-records --lang all
node run.js office.add-public-holidays --lang all
node run.js office.change-who-approves-leave --lang all
node run.js office.add-a-kind-of-leave --lang all
node run.js office.set-leave-rules-for-a-group --lang all
node run.js office.cancel-approved-leave --lang all
```

### After reviewing all 22 takes

Stop the practice app. From the worktree root use a fresh, empty private destination outside the repository.

```sh
cd tools/help-video &&
export NODE_PATH="$PWD/../../../helpvideos/tools/help-video/node_modules${NODE_PATH:+:$NODE_PATH}" &&
node catalog.js &&
node export-catalog.js --b5-only &&
sh export-media.sh --b5-only "$HOME/help-video-b5-media"
```

Expect eleven folders with 66 voiced videos and 66 caption files. No previous recordings are needed for this batch export. The draft command `node tools/help-video/export-catalog.js --prepare-b5` has already run. It preserves earlier rows and completed takes.

## What to check in each guide

Every selector below was checked against source only. The full locators are in the matching `tools/help-video/cases/office.*.js` files and `leave-story.js`. Recheck all of them on both screens, including the spelling of the live labels. The five Time Off stories start on the Workforce overview and use the real tabs. The shared starting checks use `#pbto-tab-overview.on`, `wf-tabs`, `wf-leave-filters` and the optional `wf-needs` dock.

| Guide | Where to go and why | Targets and final check |
|---|---|---|
| 71 · Apply for someone | Workforce → Time Off → Apply for leave. Use the employee picker to file one day for Lan. | `.pbto-hero`, `.emp-opt`, `.kc button`, `.ap-form`, `.ap-stack`, `.pbto-apply .m-f`, `.q-card`. Check the saved employee, dates, one day and waiting state. |
| 72 · Check a balance | Time Off → Balances → Lan. The drawer explains the total and each deduction. | `.pbto-scope`, `.pbto-bal tr.click`, `.lcard`, `.g2`, `.rec`. Match the last deduction's running total to the annual record. |
| 73 · Who is off | Time Off → Leave calendar → By person. Filter to people with leave, then open Lan. | `.cal-month`, `.pbto-wall .vt`, `.wall .cnt`, dated `td.lv`, `button.who`, `.sent .st.validate`. Match month, employee, approved cell, request ID and dates. |
| 74 · Add days | Time Off → Leave records → Change a balance. Preview a one-day addition and explain it. | `.recs .panel-h`, `.pbto-change` picker, direction, amount, reason, preview and footer. Read back the balance and compare the signed change in `td.pos`. |
| 75 · Refuse a request | Workforce → Approvals → Lan's assigned sick leave → Turn it down. This drawer records the reason for the sender. | `.pbam-req.is-mine`, `.pbam-dh`, `ai-sendback`, `ai-turndown`, `.pbam-modalbox`, `.pbam-mf`, `.pbam-decisions`. Match the refusal, reason and original leave ID. |
| 76 · Download records | Time Off → Leave records → Every entry → Download. Compare the two sheets before sharing. | `.recs .yr`, `.seg`, `table.entries`, `.panel-h`. Check both row counts, no truncation, file name, workbook signature and every downloaded byte against the response. End on Lan's entry. |
| 77 · Add a public holiday | Leave set-up → Holidays → Vietnam → Change holidays → Add a day. This opens the editable calendar. | `ls-rail`, `.pblsu-hol`, `.pbhd-year`, `.pbto-hol`, `.pbhd-form`, `.pbim-modal__foot`, `.hl`. Read back one public day with the chosen name and date. |
| 78 · Change approvers | Leave set-up → Kinds of leave → Annual leave. The row saves a new route for that kind. | `.pblk-row`, visible `.pblk-pathsel`, drawer heading and path selector. Reopen and verify manager followed by HR. |
| 79 · Add a kind | Leave set-up → Kinds of leave → Add a kind. Save Study leave switched off for review. | `.pblk-head-actions`, `.pblk-drawer` names, country, units, route, pay and Save. Check all three names, country, day unit and inactive badge. |
| 80 · Group rules | Leave policies → Add a policy. Make a full-time group draft without applying it to staff. | `.pblp-home`, named fields for group, country, start date, full-time switch and source, `.pbgs-nav`, `.pbgs-big`, `carry_cap`, `.pbgs-steps`. Revisit and read back 14 days and draft status. |
| 81 · Cancel or shorten | Time Off → Balances → Minh Tran → Requests → Change dates. Keep two days. | `.sent .change-acts`, dialog dates, preview, reason and Save dates. Read back the new range, **Cancel leave** location, annual balance and `.rec td.history`. |

Open **Leave set-up** from Workforce settings or search. The recorder uses its standalone address `/bizapp/leave-set-up` and `/bizapp/leave-policies` for the policies board. All other guides open `/bizapp/action-pb_workforce` with the relevant section selected. The scripts read named actions from the screen, scroll after focus, avoid marked help labels, move captions above low controls and finish with visible evidence. The recorder still checks outlines at 35% and 85%, errors, branding and unexpected overlays.

## Product changes

Run 2 updates **pb_help_videos** from **19.0.1.8.0** to **19.0.1.8.1** and **pb_timeoff** from **19.0.1.29.1** to **19.0.1.29.2**. The practice upgrade also includes **pb_me_portal 19.0.3.13.1** from the merged [approved leave work](../leavecancel/LEAVECANCEL_REPORT.md) and **pb_learn 19.0.20.13.71** from run 1. This follow-up changes no leave calculation, approval rights or payroll rules.

- **Field help** uses the existing keyboard-accessible help icon inside form labels. A native help button there could receive a click intended for the labelled field. Direct click, Tab, Enter and Space remain available.

- **Learning → Help videos** opens **Help → Help videos**. The optional button attaches to the active Learning header only when the permitted list contains an office video. No training package import or installation is required. It uses the shared ghost button, play icon and existing translations **Video hướng dẫn** and **Video panduan**. Calculated text contrast is 8.75:1 on white and 7.39:1 on hover. The 3 px focus outline has 15.08:1 contrast against white. These are colour calculations, not browser measurements.
- **Show me how** uses the actual Time Off tab, Approvals header, Leave set-up breadcrumb or embedded Settings heading, and Leave policies breadcrumb. The six Time Off guides link to the existing `wftime` lesson and refusal to `approvals`. The four setup guides have no matching lesson. They appear on their screens and under Workforce in Help.
- The server checks menu and section visibility, the Workforce feature and the relevant screen permissions. Filing needs create access, corrections need the leave officer group, and refusal needs inbox access and leave write access. The actual approval still requires an assigned decision. Setup needs the existing administrator gate, plus holiday edit or policy management rights as applicable. Hidden tasks do not fall back to an unrelated personal guide.

## Files and offline checks

- Run 2 changes the Help videos version, catalogue, access and matching in `videos.py` and related tests. Time Off changes its version, `static/src/scss/pb_timeoff.scss` and `tests/leave_change.test.mjs`. Recorder changes cover the two case files, `office.js`, `office-cue.js`, `record-b5.sh`, `export-catalog.js`, both READMEs, the Leave seed and tests for recording, seeding and export.
- Run 1 updates `pb_learn/__manifest__.py`, `static/src/coach/field_info.js` and `tests/js/{field_help.test,mini_dom}.mjs` in Learn. The test DOM now understands the direct child selector used by the picker and hub heading.
- Recorder changes cover the two cases, `leave-story.js`, `kit.js`, `seed/b5.sh` and `test/{b4-start,b5-leave}.js`. The wrapper includes Learn in the practice upgrade. The example data is unchanged.
- `pb_help_videos/` changes cover `__manifest__.py`, `data/catalog.json`, `videos.py`, `static/src/office.{js,xml,scss}`, `static/src/office_logic.js`, and `tests/{offers.tsv,offers.test.cjs,office.test.cjs,office_offline.py,test_videos.py}`.
- `tools/help-video/` adds the eleven case files above, `leave-story.js`, `record-b5.sh`, `seed/b5.sh`, `test/b5-leave.js` and `test/b5_seed.py`. Updates cover both READMEs, `seed/seed.py`, `run.js`, `reset.sh`, `kit.js`, `office.js`, `office-cue.js`, `export-catalog.js`, `export-media.sh` and `test/{export,office,phone}.js`. Earlier case files and batch seed functions are untouched.
- The two handover files are this report and [B5_NEEDS.md](B5_NEEDS.md).

**Passed offline** — 75 Python tests, 128 Node tests including eight Learn suites, and five recorder helper suites. The new checks cover label clicks, direct help access, the focused picker, similar leave names, different companies and units, scrolling back to the name and navigation limits before and during filming. These include 927 matching examples, permitted and denied access, Learning link visibility and navigation, both screen languages with valid and stale outcomes, repeated in-memory seeds across New Year, all month boundaries for 2026–28, and a dummy 132-file Leave export. The export test rejects missing or failed takes, unchecked results, branding, incomplete tracks, invalid duration and missing chapters. The first 70 catalogue rows compare equal to the original. Syntax, XML, JSON and whitespace checks passed. All six translation files passed their format checks with existing translator metadata warnings.

```sh
export NODE_PATH="$PWD/../helpvideos/tools/help-video/node_modules"
python3 -B pb_help_videos/tests/office_offline.py
python3 -B pb_timeoff/tests/leave_change_offline.py
python3 -B -m unittest tools/tests/test_backoffice_review.py
python3 -B -m unittest discover -s tools/help-video/test -p 'b*.py'
node --test pb_help_videos/tests/*.cjs tools/help-video/test/{b*,export}.js
node --test pb_learn/tests/js/*.test.mjs pb_me_portal/tests/*.test.cjs
node --test pb_hub/tests/js/*.test.mjs pb_hiring/tests/js/*.test.mjs pb_timeoff/tests/*.test.mjs
(cd tools/help-video && node test/captions.js && node test/errors.js && node test/phone.js && node test/office.js && node test/voices.js)
for f in pb_{timeoff,me_portal,help_videos}/i18n/*.po; do msgfmt --check -o /dev/null "$f" || exit 1; done
git diff --check
```

The app-backed suite, real seed comparison, recordings, playback and visual review remain open. No test screenshots were created.

## Independent check follow-up · 1 January 2027

All eight changes are in the worktree. Re-record **Add a public holiday** and **Add a kind of leave** on both English and Vietnamese screens. These instructions replace the earlier rehearsal list.

| Item | Status | What changed |
| --- | --- | --- |
| 1 | Done | Alerts shows the reason for that particular change. My Leave shows the latest matching reason under the request. Both pages escape the text. The check matches the employee, account, company and request. The private record stays private and the phone notification stays generic. |
| 2 | Done | The alert, email and leave record name the part of the day and its date in English, Vietnamese and Indonesian. For example, a booking can still span 1–2 March but end with “morning only on 2 Mar”. |
| 3 | Done | Escape uses **Go back** and leaves the person drawer open. The dialog restores focus to the opening button. The dates and **Go back** have a clear focus ring. Closing remains disabled during a save. |
| 4 | Done | **Show me how** offers just the public holiday guide on **Holiday calendar** and **Holidays**, including the direct calendar action and the calendar inside Settings. Leave set-up retains its existing list. The button uses the authorised guides only. |
| 5 | Done | Filled the Vietnamese and Indonesian gaps in the holiday forms, calendar views, import controls, validation and notices. A downloaded holiday file can be read in any of the three screen languages. The Vietnamese take checks **Sửa ngày lễ**, **Thêm một ngày** and **Lưu ngày lễ** before using the on-screen wording in captions and speech. |
| 6 | Done | The Save step in all three languages says the new kind stays switched off. |
| 7 | Done | **Fix this → Open the request** explains when to ask another officer, when approval must finish, or when an officer with access is needed. It gives no new editing rights. |
| 8 | Done | The Workforce menu checks attendance roles. The eleven guides now check Time Off access even when that menu is hidden. Explicit locks, the Workforce feature, employee-only restrictions and individual action checks still apply to listings and direct media links. The earlier approval guide keeps its existing access rule. |

The finished-pay rule and Indonesian voice convention are unchanged.

### Files and versions

Each module below also has an updated `__manifest__.py`.

| Module | New version | Files within the module |
| --- | --- | --- |
| `pb_timeoff` | `19.0.1.29.3` | `models/{leave_change,holiday_blockers}.py`, `static/src/js/{leave_change,pb_holidays,pb_timeoff,timeoff_fix}.js`, `static/src/xml/{leave_change,pb_holidays,pb_timeoff,timeoff_fix,timeoff_tabs}.xml`, `static/src/scss/pb_timeoff.scss`, `i18n/{vi_VN,id_ID}.po`, `tests/{leave_change.test.mjs,leave_change_offline.py,test_leave_change.py}` |
| `pb_me_portal` | `19.0.3.13.2` | `models/alerts.py`, `views/alerts.xml` |
| `pb_ess_workforce` | `19.0.1.9.7` | `models/ess_workforce.py`, `views/portal_templates.xml` |
| `pb_help_videos` | `19.0.1.8.2` | `videos.py`, `static/src/office.js`, `tests/{office.test.cjs,office_offline.py}` |

The recording files are `tools/help-video/cases/office.{add-public-holidays,add-a-kind-of-leave}.js`, `tools/help-video/test/b5-leave.js` and `tools/help-video/seed/b5.sh`. The practice upgrade now includes My Leave. This report is the only handover file edited. The recorded media and catalogue remain unchanged.

### Checks and remaining work

The offline checks above passed, including **85 Python tests, 136 Node tests and five recorder helper suites**. This total includes the My Leave checks below. All nine translation files in the four modules passed the format check, with existing header warnings. The Time Off stylesheet compiled. Python, XML, JavaScript, shell syntax and whitespace checks passed.

```sh
python3 -B -m unittest discover -s pb_ess_workforce/tests -p 'test_screen_terms.py'
node --test pb_ess_workforce/tests/js/*.test.mjs
```

Added coverage for separate change reasons, escaping, owner checks, partial days in three languages, keyboard handling, holiday translations and file imports, blocked actions, screen-specific help, hidden menus, media access and the revised captions. The database test also covers shortening and then cancelling the same booking with different reasons.

The practice app and database were unavailable. The database test, actual upgrades, rendered pages, keyboard walkthrough, queued email, recordings and playback remain for the practice run. Check the date input focus ring during **Cancel or shorten approved leave**. Its filmed example uses whole days and its instructions have not changed.

Rebuild both snapshots using the terminal one commands above. In terminal two, run only these two cases, then review the new tracks before exporting the batch.

```sh
cd tools/help-video
export NODE_PATH="$PWD/../../../helpvideos/tools/help-video/node_modules${NODE_PATH:+:$NODE_PATH}"
export HV_BASE=http://127.0.0.1:8169
node run.js office.add-public-holidays --lang all
node run.js office.add-a-kind-of-leave --lang all
```

No changes were committed, pushed or deployed. No screenshots or recordings were created.

## Second fix round · 1 January 2027

All five changes are in the worktree. This updates the earlier notes about approval help and finished pay. No recording, script or catalogue entry changed.

1. **Waiting for another approver — done.** The earlier check stopped at Approved before looking for an open approval step. **Fix this → Open the request** now shows the same waiting sentence that **Refuse** returns when the step belongs to someone else. It also explains why the approved leave cannot be edited. No Refuse button is offered for approved leave. The original server regression test is unchanged.
2. **Days covered by finished pay — done.** Both **Change dates** and **Cancel leave** check only removed days that counted towards the employee’s leave. The check uses their working hours and the leave type’s public holiday setting. In the January example, keeping 28–29 January is allowed. Cancelling lists only those two paid workdays. The separate lock checks are unchanged.
3. **Draft slips — done.** A finished run (`done` or `close`) covers draft slips too. Cancelled and rejected slips are excluded. A draft slip outside a finished run still allows the change. See [the leave change report](../leavecancel/LEAVECANCEL_REPORT.md).
4. **Approve a leave request — done.** The recording opens **Time Off → Overview**. The Time Off entry in search and the Workforce lens both accept a leave officer without an attendance role. The officer check also accepts that role. The approval guide now follows the same menu rule as the eleven Leave guides.
5. **Hidden Workforce menu — done.** If a role hides the Workforce entry, an officer can still get the guides through the Time Off entry in search or an available standalone Time Off menu. With neither entry, the guides, suggestions and direct media links are withheld. Employee-only and hiring-only restrictions, explicit locks, the Workforce feature and each action’s checks still apply. Screen permissions did not change.

### Files and versions

| Module | Version | Files |
| --- | --- | --- |
| `pb_timeoff` | `19.0.1.29.5` | `__manifest__.py`, `models/holiday_blockers.py`, `models/leave_change.py`, `models/workflow_lines.py`, `static/src/xml/timeoff_fix.xml`, `tests/leave_change_offline.py`, `tests/test_leave_change.py` |
| `pb_help_videos` | `19.0.1.8.3` | `__manifest__.py`, `videos.py`, `tests/office_offline.py` |

Both handover reports were updated. The existing English, Vietnamese and Indonesian wording is reused.

### Checks

Passed offline — 91 Python tests, 136 Node tests and five recorder helper suites. The waiting-message check exercised the refusal and compared its exact text. A separate check passed 540 pay-period combinations. Python, XML, translation format, shell syntax and whitespace checks passed. Existing translation header warnings remain.

The practice app and database were unavailable, so the server tests and Chrome checks remain open. Run the unchanged `TestTimeoff2P7.test_t4_a_request_waiting_for_someone_else_says_so` and the `leavecancel` tests on the practice copy. No commit, push or deployment was made.
