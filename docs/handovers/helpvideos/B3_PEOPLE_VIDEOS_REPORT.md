# People videos · batch 3

## Fix round 1 after recording

**Refresh both People practice copies before recording again.** The original ten guides were recorded. The fixes below need new pictures. Keep the existing batch 2 fixes and the check that accepts either empty value for the original work phone.

### What changed

- **Help videos 19.0.1.6.2** positions captions by line, like the employee player. Normal captions sit above the controls. Captions deliberately moved to the top stay there. The font follows the picture width and height. Existing caption files work without conversion. PayAI now recognises the four questions in [the brief](B3_FIX1.md). The matching tests include adding an employee, first-day instructions and personal questions.
- **Joining 19.0.1.1.7** shows **Copy a reminder** when email is unavailable. A manual copy leaves the sent count and reminder schedule alone. The daily job still limits follow-up tasks for HR. The new sent count starts at zero because the previous total mixed copies, tasks and emails. The board explains what to do without email and refreshes the filtered count with the cards after an invitation.
- **Shared menu 19.0.1.13.5** gives short desktop menus less space between buttons while keeping the labels and at least 44 px per button. The Vietnamese labels **Gia nhập** and **Xoay ca** were already translated. The pinned buttons cut them off. **Employee vault 19.0.1.6.11** changes the Vietnamese document link to **Xem**.
- The first-day guide moves the captions above **More actions** and **First-day details**, reopens the form and checks all five values. The CV guide moves the upload caption above the drop area. The manager guide explains **Undo** while the notice is visible, without clicking it. The contract guide says the checklist uses the end date, uses **Danh sách việc cần làm khi nghỉ việc**, and ends on the recorded choice on Lan’s card. It makes no pay promise. The decision creates or reuses a leaving checklist. Contractual paid days use the contract dates, but the practice scheme uses a manual basic amount. See `contract_review.py` in Contract lifecycle, `application_payroll_source.py` in Payroll formula and `office_scheme` in the seed.

### Which pictures to replace

The player and PayAI changes alone need no new recordings. Menu text, buttons and notices are part of the recorded picture. Record all three voice and caption tracks for each picture below. Indonesian uses the English picture by default.

1. **English and Vietnamese** for the four changed scripts and the invitation guide, which shows the changed Joining screen.
2. **Vietnamese only** for the other five People guides and nine Time guides with the cut-off menu label. The Patterns guide already shows **Xoay ca** in full.
3. **Earlier library**. Four earlier Vietnamese pictures also show the cut-off **Xoay ca**. Their originals are outside this worktree. The separate commands below use the same earlier practice copies when current. The English pictures can stay.

### Commands for this round

Stop the practice service first. Use today's verified office copies, the private local login and matching file store as described below. In terminal one, from the worktree root, rebuild both People copies. The menu change by itself needs no data change for Time or the earlier guides. Use current copies for the same Vietnam date.

```sh
sh tools/help-video/seed/b3.sh en &&
sh tools/help-video/seed/b3.sh vi &&
sh tools/help-video/seed/b3.sh serve
```

In terminal two, from the same root, wait for the practice app to be ready. Keep reset on. Stop on a failure and resume with the failed case after checking its report.

```sh
cd tools/help-video
export NODE_PATH="$PWD/../../../helpvideos/tools/help-video/node_modules"
export HV_BASE=http://127.0.0.1:8169
(
  set -e
  for guide in prepare-for-a-joiner keep-a-document-on-file renew-or-end-a-contract \
    change-a-manager ask-a-new-starter-for-details; do
    node run.js "office.$guide" --lang all
  done
  for guide in find-someone decide-a-probation promote-or-move-someone \
    see-who-reports-to-whom update-people-from-a-file; do
    node run.js "office.$guide" --lang vi
  done
  for guide in see-who-is-late-today upload-a-punch-file check-hours-and-download \
    approve-several-requests copy-last-weeks-shifts ask-overtime-for-someone \
    reopen-a-locked-week time-clock-stopped match-a-clock-number; do
    node run.js "office.$guide" --lang vi
  done
)
```

The earlier four use the office and N4 practice copies. Keep their original English tracks alongside the replacements when assembling that library.

```sh
for guide in approve-leave approve-overtime fix-a-clock-time plan-shifts; do
  node run.js "office.$guide" --lang vi || break
done
```

Review all replacements before exporting. Use the [Time export](B2_TIME_VIDEOS_REPORT.md) and the People export below for their respective batches. Earlier recordings use their original library export.

### Checks for this round

The offline tests cover cue placement, the matching questions, the invitation count and message wording, both menu layouts, the document link and the four revised scripts. Width estimates use all 2,561 caption lines in 240 local tracks, measured in regular and bold Arial from 320 to 2560 px. These are estimates. Check real playback at 320, 390, 768, 1280, 1440 and 2560 px, with controls shown and hidden. Check the right edge, the two-line limit and the highlighted controls. Verify the invitation count and reminder history on a practice copy. No app, recorder or database was started for this round.

## Run 1 fixes (earlier recording pass)

- **Updates, step 2.** The bottom bar covered **Choose a file** even though the button was inside the 1280 × 720 picture. The script waits for the sheet to settle, measures the sticky header and bottom bar, and scrolls the Updates panel when a field needs more room. It uses Enter on the upload button to avoid hovering over help. The same scroll check covers matching, review, the update name and the outcome heading.
- **Joining, step 11.** The save succeeded. The banner reached the right edge, leaving no room for the outline. The script now waits for **Saved** or **Đã lưu** and outlines only those words with the pointer parked. It still checks the saved invitation and all five details.

Both cases were recorded after these corrections. The later changes above require fresh People copies. See [remaining checks](B3_NEEDS.md).

## Run the batch

Start both terminals at the worktree root. Stop the practice app first. Use the private database engine on loopback port 5544 and today’s verified `hv_office_seeded` and `hv_office_seeded_vi` copies with the matching file store. See the [seed guide](../../../tools/help-video/seed/README.md) if either needs rebuilding. Keep the same Vietnam date throughout. Set `HV_PASSWORD` privately in terminal one to match the practice login map.

### Terminal one · prepare and serve

```sh
sh tools/help-video/seed/b3.sh en &&
sh tools/help-video/seed/b3.sh vi &&
sh tools/help-video/seed/b3.sh serve
```

Each language replaces the disposable `hv_demo` from its office copy. It refreshes `pb_joining`, `pb_help_videos`, `pb_employee_vault` and `pb_hub`, runs the setup twice and compares the entire `HV SEED OK` lines, including IDs. Only a match saves `hv_b3_main` or `hv_b3_main_vi`. A single starting state serves all ten tasks. The earlier batches and source copies stay intact. To rebuild just one, stop the app, run `sh tools/help-video/seed/b3.sh vi main` or its English equivalent and serve again.

The setup checks the database name, loopback connection, port, company, staff and officer. It disables outgoing servers and candidate, contract and probation mail. The service uses loopback port 8169 with scheduled jobs off. Keep external connections disabled. Only the practice copy gives Hoa the HR manager and Lifecycle manager roles and allows the two example changes without a further approval. She has no system administrator rights. This does not change customer settings or access to employee records.

### Terminal two · record

Wait until the practice service is ready. Use the existing sibling packages and ignored practice account map. Every case restores the appropriate language copy. Keep reset enabled. Each command makes two pictures with English, Vietnamese and Indonesian speech and captions. Indonesian defaults to the English picture. Stop on a failure and resume at that case once corrected.

```sh
cd tools/help-video
export NODE_PATH="$PWD/../../../helpvideos/tools/help-video/node_modules"
test -f accounts.local.json || ln -s "$NODE_PATH/../accounts.local.json" accounts.local.json
export HV_BASE=http://127.0.0.1:8169
node run.js office.find-someone --lang all &&
node run.js office.renew-or-end-a-contract --lang all &&
node run.js office.decide-a-probation --lang all &&
node run.js office.promote-or-move-someone --lang all &&
node run.js office.change-a-manager --lang all &&
node run.js office.update-people-from-a-file --lang all &&
node run.js office.ask-a-new-starter-for-details --lang all &&
node run.js office.prepare-for-a-joiner --lang all &&
node run.js office.see-who-reports-to-whom --lang all &&
node run.js office.keep-a-document-on-file --lang all
```

### Terminal two · export after reviewing all 20 passes

Stay in `tools/help-video`. Use a fresh private folder outside the repository.

```sh
node catalog.js &&
node export-catalog.js --b3-only &&
sh export-media.sh --b3-only "$HOME/help-video-b3-media"
```

Expect ten folders, 60 voiced videos and 60 caption files. No earlier recordings are needed for this export. The draft catalogue was prepared from the root with `node tools/help-video/export-catalog.js --prepare-b3`. That step is already done.

## What the guides cover

Each key below starts with `office.`. All ten use the **Back office** group, the office role, the wide 1280 × 720 picture at 1.5× and set 9. All start at **People**. The last column names the Learn lesson where one fits.

| Key | Screen and reason for using it | Result checked | Learn |
| --- | --- | --- | --- |
| find-someone | Employees shows the roster warning and the employee’s details together. | Lan is the single search result. Her contract is open and her bank details are missing. | employees |
| renew-or-end-a-contract | Contracts shows the consequences before the officer decides. | Preview three extra months, cancel, then choose Let it end. Check the original end date and linked leaving checklist. No resignation is entered. | contractends |
| decide-a-probation | Probation lets HR review a manager’s recommendation. | Read Mai’s strengths and next steps. Approve with a note. Check the saved note, closed review and passed status. | probation |
| promote-or-move-someone | Employees → Change job lets the officer schedule a promotion. | Schedule a title change for next Monday. Check the new title, date and reason, with the current title still in place. No pay change. | No dedicated job change lesson |
| change-a-manager | Org chart shows the current manager, impact and new line. | Move Lan from Minh to Hoa. Check the new manager and unchanged links for Mai and Hoa. | orgchart |
| update-people-from-a-file | Updates has a preview, saved history and Undo. | Match two staff codes and phone numbers from an in-memory CSV. Check both changes, undo once, then check original values and history. | records |
| ask-a-new-starter-for-details | Joining → Invite someone accepts a mobile number. | Create one request for Linh Vu. Check the job, date, country and manual handoff. No email, link copy or code display. | joiners |
| prepare-for-a-joiner | Joining → More actions → First-day details works with an existing invitation. | Check all five saved details for An Bui and the unchanged first day. | joiners |
| see-who-reports-to-whom | Org chart has a complete search and person panel. | Trace Lan to Minh, open Mai, then check the Peers list and both reporting lines. | orgchart |
| keep-a-document-on-file | Employees → Documents stores a private file under its own category. | Upload an invented one-page CV for Mai. Read it back byte for byte and check category, date and unverified status. | employees |

The practice date is calculated in Vietnam. Lan’s contract ends 14 days later, Mai’s trial ends seven days later, An starts next Monday and Linh the Monday after that. The CV is dated seven days earlier. The appointment and document checks use calendar dates across month and year boundaries.

## Access, matching and product changes

- **Help videos 19.0.1.6.0** adds the ten entries, the People header buttons and the shared Contracts chooser. The existing pay change guide stays available through Contracts. The compact button reuses the existing location bar and the dedicated Contracts header. No new screen or style was needed.
- Discovery and playback check internal status, portal restrictions, sidebar section and item visibility, tab groups and the screen’s own rights. Employee details need the HR drawer and read access. Filing also needs document creation. Job changes need permission to prepare one. Chart readers can see the chart lesson without being offered a move. Updates requires employee editing. Contracts, Probation and Joining check Lifecycle availability and each board’s own permissions. Actual decisions remain subject to the record’s existing checks.
- The original People pass brought the three-language question list to 625 lines. This batch added 90 positive cases, three per language per guide, and 15 negative cases. Tests distinguish personal questions, adding an employee, changing pay, leaving, invitations, first-day preparations and contract decisions.
- **Joining 19.0.1.1.6** fixes two misleading sentences. The Invited step said an offer was signed and the link had gone out even for a manual invitation. The drawer blamed email availability even when only a mobile number was supplied. The step now describes the wait. The drawer asks the officer to send the link and code separately. The emailed status is unchanged. English, Vietnamese and Indonesian wording is covered by a regression test. No sending, approval, payroll, time, leave or record-access logic changed.
- The recorder allows only the expected manager change notification with both practice names and a single Undo action in the picture language. Other notices with actions, Learn pop-ups, tours and branding still fail the run. The notice remains visible until it closes.

## Recording review checklist

The exact locators are in the ten corresponding case files and `people-story.js`. Review the timing, scroll position, button labels and outline checks in both screen languages.

| Task | Controls and visible states to check |
| --- | --- |
| Every task | `/bizapp/action-pb_people_hub`, saved People tab, language, practice account, loaded fonts and first populated row. Check `.pbhub-location` and `.ctl-head-actions` after media is available. |
| Find | `.pbf-search input`, `[data-coach=pe-roster] .ppl-card[data-desk-id]`, name, job, contract badge, warning, drawer heading, manager tile and three status badges. |
| Contract | `.ctl-card`, name, date, drawer reference, Extend it and Let it end choices, reason, months, refreshed preview lines, Cancel, confirmation and drawer status. |
| Probation | `.prb-card[data-desk-id]`, name, date, Review recommendation, `.prb-review-gate` paragraphs, Request changes, notes, approval and final heading. |
| Promotion | Employee name, `.pbjc-door`, selected promotion and job section, primary buttons, title, date, reason, preview response and scheduled banner. |
| Manager | Chart search, suggestion avatar, current chain, Change manager footer, picker input, selected row, Continue, both names, impact, Move now, Undo notice and refreshed chain. |
| Updates | Existing people tile and icon, file chooser, column selectors and folded rows, enabled footer, both review values, name, outcomes, apply, undo, confirmation dialog and history chip. |
| Invitation | `.jnb-actions`, invite form name, date, country, job, mobile, language and submit. Check the returned title, Copy link and Show a code buttons without pressing either. |
| First day | An’s card, date and name, More actions, First-day details, four text inputs, manager note, Save, name and saved notice. |
| Chart | `.pboc-search`, suggestion, profile, chain buttons, direct reports, selected name, Peers tab and Lan’s row after the list changes. |
| Document | Employee drawer, Documents tab and selected class, summary, CV category, file chooser, filename, both date fields, upload, document row and Verify. Leave Verify untouched. |

**Wording and cosmetic issues left in place.** The probation panel uses English text inside expressions for “Awaiting HR lead review”, “Confirm” and “Outcome approved”. The captions explain the decision and use the actual translated button labels. Check those headings on the Vietnamese picture. The CV category may read “Résumé / CV”, the upload button uses “file(s)” and the practice names and stored job titles keep their original spelling. The guide points at the category and reads the live upload label. Check the long Vietnamese controls and the short expiry badge on the roster. No visual defect is claimed as verified offline.

## Offline results

- `python3 -B pb_help_videos/tests/office_offline.py` passed 21 tests. `python3 -B -m unittest tools/tests/test_backoffice_review.py` passed 17.
- `python3 -B tools/help-video/test/b3_seed.py` passed two tests, including repeated simulated setup in both languages on 31 December, 1 January and 1 February. It checks local-only guards, one invitation, one recommendation, disabled mail and unexpected employees. The earlier Pay and Time seed suites passed seven and three tests. Pay used its existing basic formula fallback.
- `node --test pb_help_videos/tests/*.cjs tools/help-video/test/export.js tools/help-video/test/b1-retries.js tools/help-video/test/b2-time.js tools/help-video/test/b3-people.js` passed 54 tests. These include both pictures of all ten scripts with simulated screens, failed readbacks, caption timing estimates, buttons, translations and a dummy 120-file export. Missing, failed, branded, out-of-range and chapterless runs were rejected.
- From `tools/help-video`, `node test/captions.js && node test/errors.js && node test/phone.js && node test/office.js && node test/voices.js` passed. All five import the kit, which needs Playwright and ffmpeg-static. The sibling packages were used through `NODE_PATH`. Nothing was installed.
- Python, JavaScript and shell syntax, XML, JSON, translations, the Joining source-only brand and translation checks, catalogue comparison and `git diff --check` passed. No test PNGs or screenshots were created. Actual speech length, real double seeding and the rendered UI are still open.

## Files changed in the original batch

```text
docs/handovers/helpvideos/B3_NEEDS.md
docs/handovers/helpvideos/B3_PEOPLE_VIDEOS_REPORT.md
pb_help_videos/__manifest__.py
pb_help_videos/data/catalog.json
pb_help_videos/static/src/office.js
pb_help_videos/static/src/office_logic.js
pb_help_videos/tests/offers.test.cjs
pb_help_videos/tests/offers.tsv
pb_help_videos/tests/office.test.cjs
pb_help_videos/tests/office_offline.py
pb_help_videos/tests/test_videos.py
pb_help_videos/videos.py
pb_joining/__manifest__.py
pb_joining/i18n/id_ID.po
pb_joining/i18n/pb_joining.pot
pb_joining/i18n/vi_VN.po
pb_joining/static/src/js/joining_board.js
tools/help-video/README.md
tools/help-video/cases/office.ask-a-new-starter-for-details.js
tools/help-video/cases/office.change-a-manager.js
tools/help-video/cases/office.decide-a-probation.js
tools/help-video/cases/office.find-someone.js
tools/help-video/cases/office.keep-a-document-on-file.js
tools/help-video/cases/office.prepare-for-a-joiner.js
tools/help-video/cases/office.promote-or-move-someone.js
tools/help-video/cases/office.renew-or-end-a-contract.js
tools/help-video/cases/office.see-who-reports-to-whom.js
tools/help-video/cases/office.update-people-from-a-file.js
tools/help-video/export-catalog.js
tools/help-video/export-media.sh
tools/help-video/office.js
tools/help-video/people-story.js
tools/help-video/reset.sh
tools/help-video/run.js
tools/help-video/seed/README.md
tools/help-video/seed/b3.sh
tools/help-video/seed/seed.py
tools/help-video/test/b3-people.js
tools/help-video/test/b3_seed.py
tools/help-video/test/export.js
tools/help-video/test/office.js
```

