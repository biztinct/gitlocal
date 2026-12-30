# People videos · batch 3

**Eight of ten guides passed run 1.** Rerun the spreadsheet and first-day guides in both screen languages. Keep the eight passing recordings. The catalogue has 60 entries, with the original 50 unchanged.

## Run 1 fixes

- **Updates, step 2.** The bottom bar covered **Choose a file** even though the button was inside the 1280 × 720 picture. The script waits for the sheet to settle, measures the sticky header and bottom bar, and scrolls the Updates panel when a field needs more room. It uses Enter on the upload button to avoid hovering over help. The same scroll check covers matching, review, the update name and the outcome heading.
- **Joining, step 11.** The save succeeded. The banner reached the right edge, leaving no room for the outline. The script now waits for **Saved** or **Đã lưu** and outlines only those words with the pointer parked. It still checks the saved invitation and all five details.

The offline checks passed, including simulated scrolling and the saved message in both languages. The recorder still checks both outlines at 35% and 85% of each caption. The fixes have not been recorded yet. No product, practice data, caption or voice changes were needed.

From the worktree root, with the same practice service running, use the existing language copies. Each recording restores its own copy automatically. No re-seed is needed for these fixes.

```sh
cd tools/help-video
export NODE_PATH="$PWD/../../../helpvideos/tools/help-video/node_modules"
export HV_BASE=http://127.0.0.1:8169
node run.js office.update-people-from-a-file --lang all
node run.js office.prepare-for-a-joiner --lang all
```

Check the four new recordings before export. See [remaining checks](B3_NEEDS.md).

## Run the batch

Start both terminals at the worktree root. Stop the practice app first. Use the private database engine on loopback port 5544 and today’s verified `hv_office_seeded` and `hv_office_seeded_vi` copies with the matching file store. See the [seed guide](../../../tools/help-video/seed/README.md) if either needs rebuilding. Keep the same Vietnam date throughout. Set `HV_PASSWORD` privately in terminal one to match the practice login map.

### Terminal one · prepare and serve

```sh
sh tools/help-video/seed/b3.sh en &&
sh tools/help-video/seed/b3.sh vi &&
sh tools/help-video/seed/b3.sh serve
```

Each language replaces the disposable `hv_demo` from its office copy. It refreshes `pb_joining` and `pb_help_videos`, runs the setup twice and compares the entire `HV SEED OK` lines, including IDs. Only a match saves `hv_b3_main` or `hv_b3_main_vi`. A single starting state serves all ten tasks. The earlier batches and source copies stay intact. To rebuild just one, stop the app, run `sh tools/help-video/seed/b3.sh vi main` or its English equivalent and serve again.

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
- The three-language question list has 625 lines. This batch added 90 positive cases, three per language per guide, and 15 negative cases. Tests distinguish personal questions, adding an employee, changing pay, leaving, invitations, first-day preparations and contract decisions.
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

## Files changed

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

