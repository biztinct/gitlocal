# Time videos · batch 2

**Five Time cases passed run 1. The other five need a second recording.** All use classic Workforce, the office role, the Back office group and invented people at DEMO Sunrise Trading. Each has three chapters and 9–11 captions. Each uses a wide 1280 × 720 picture in English and Vietnamese, with English, Vietnamese and Indonesian speech and captions. Indonesian defaults to the English picture.

## Run 1 fixes

- Four cases gave a Time tab keyboard focus, which opened Learn over the tab. The recorder now outlines the tab, clicks its icon away from the help text and waits for the selected state. Both visibility samples and the overlay checks remain in force.
- Hours grid closes the empty filter panel if open, centres Lan's row and uses the pointer to download the workbook. This leaves more room for Monday between the fixed columns. The empty filter message and Today's singular person count are [cosmetic follow-ups](B2_NEEDS.md).
- **pb_today 19.0.1.6.3 → 19.0.1.6.4** restores the tile row below the controls. Another screen's style had pushed the tiles into a column. In a narrow list beside the map, shift details now wrap below the name. The case keeps the pointer on Late and checks the outline around the full name. A layout test covers the header and the narrow list.
- The import wizard test now checks that a refusal allows the same batch to be submitted again. A lost response still blocks another submission. The wizard itself is unchanged.

All 43 JavaScript tests, 20 office tests, three simulated seed tests and the captions, errors, phone, office and voice checks passed. The Today stylesheet compiled. Offline simulations checked the tab pointer paths and the Today and Hours grid steps in both languages, including open and closed filters. Browser access was blocked. The rendered layout and recordings still need checking. No application, database or recorder was run for these fixes.

### Rerun only these five

Keep the normal reset. If the snapshots are still from today in Vietnam, stop the practice app after any recording finishes and restart it from the worktree root with `sh tools/help-video/seed/b2.sh serve` to load the stylesheet. No re-seed is needed for the fixes. If the Vietnam date has changed, prepare fresh office copies and both main snapshots as described below.

In the existing recording terminal, from `tools/help-video`, run these commands.

```sh
node run.js office.see-who-is-late-today --lang all
node run.js office.check-hours-and-download --lang all
node run.js office.upload-a-punch-file --lang all
node run.js office.time-clock-stopped --lang all
node run.js office.match-a-clock-number --lang all
```

## Seed, snapshot and record

Start both terminals at the worktree root. Stop the practice app. Use the private database engine on 127.0.0.1 port 5544, today's verified `hv_office_seeded` and `hv_office_seeded_vi`, and the matching file store. Keep outgoing mail and external connections disabled. If needed, rebuild the originals with the [seed guide](../../../tools/help-video/seed/README.md). Keep the same Vietnam date throughout. Set `HV_PASSWORD` privately in terminal one to match the ignored practice login map.

### Terminal one · prepare both copies and serve

```sh
sh tools/help-video/seed/b2.sh en &&
sh tools/help-video/seed/b2.sh vi &&
sh tools/help-video/seed/b2.sh serve
```

Each language command replaces the disposable `hv_demo` from its office snapshot and refreshes the four modules below on that copy. It runs the seed twice and compares the full `HV SEED OK` lines, including IDs. Only a match saves `hv_b2_main` or `hv_b2_main_vi`. This is one shared starting state per picture language. The source copies and earlier snapshots stay intact. For a single rebuild, stop the app, run `sh tools/help-video/seed/b2.sh vi main` or its English equivalent, then repeat the serve command.

The seed checks the database name, local connection, port, company and office account, disables mail servers and selects classic Workforce. The local service has no scheduled workers and listens on loopback port 8169. Each recording restores its own starting copy. No changes to pay schemes, time calculations or payroll formulas are required.

### Terminal two · record each guide

Use the sibling worktree's existing packages and private account map. Keep the default reset. Each command runs both pictures and all three voices. If a case fails, correct it and resume at its command.

```sh
cd tools/help-video
export NODE_PATH="$PWD/../../../helpvideos/tools/help-video/node_modules"
test -f accounts.local.json || ln -s "$NODE_PATH/../accounts.local.json" accounts.local.json
export HV_BASE=http://127.0.0.1:8169
node run.js office.see-who-is-late-today --lang all &&
node run.js office.check-hours-and-download --lang all &&
node run.js office.approve-several-requests --lang all &&
node run.js office.copy-last-weeks-shifts --lang all &&
node run.js office.ask-overtime-for-someone --lang all &&
node run.js office.make-a-shift-pattern --lang all &&
node run.js office.reopen-a-locked-week --lang all &&
node run.js office.upload-a-punch-file --lang all &&
node run.js office.time-clock-stopped --lang all &&
node run.js office.match-a-clock-number --lang all
```

### Terminal two · export after reviewing all 20 passes

Stay in `tools/help-video`. Use a new, empty private destination.

```sh
node catalog.js &&
node export-catalog.js --b2-only &&
sh export-media.sh --b2-only "$HOME/help-video-b2-media"
```

Expect 10 folders containing 60 voiced video files and 60 caption files. No existing media is needed for this batch export. The preparation command used for the current unrecorded rows was `node tools/help-video/export-catalog.js --prepare-b2` from the worktree root.

## What each guide proves

All paths start at **Workforce** (`pb_workforce`). The last column names the Learn lesson. The schedule and pattern tasks have no matching station. The clock page has a screen key but no separate lesson.

| Case after `office.` | Screen and reason for using it | Check at the end | Learn |
| --- | --- | --- | --- |
| see-who-is-late-today | Today distinguishes a late arrival from no arrival. | Lan arrived at 08:30 for an 08:00 shift. Minh has no start. Clearing the filter restores both. | wftoday |
| check-hours-and-download | Time → Hours grid shows the whole week and downloads that view. | Last Monday shows 8 hours, Lan has 40 and the team has 120 regular hours. The saved workbook matches the response byte for byte. | wftime |
| approve-several-requests | Approvals → My team offers checkboxes and a final confirmation. | Two different one-day sick requests from Lan are approved and leave the queue. Both saved leave records are checked. | approvals |
| copy-last-weeks-shifts | Schedule → Week → Copy week uses an existing roster. The earlier planning guide creates and publishes shifts. | All 15 shifts are accounted for. Existing shifts are skipped and the new ones remain drafts. | — |
| ask-overtime-for-someone | Overtime → New request lets Hoa submit for another employee. | One two-hour weekday request for Lan is waiting for a decision. The date, reason and saved ID match. | wftime |
| make-a-shift-pattern | Patterns → New pattern saves a reusable cycle. | Mai has a seven-day cycle from next Monday, five weekday shifts and no generated or published shifts. | — |
| reopen-a-locked-week | Close → Reopen asks why the week needs changing. | All seven locks are removed, dates match and the regular hours are unchanged. | wfclose |
| upload-a-punch-file | Time → Import previews the machine log before adding it. | The in-memory `attlog.dat` adds only Minh's two punches for 8042, at 08:00 and 17:00. The batch is read back. | wftime |
| time-clock-stopped | Time → Time clocks shows the last contact and a resend action. | Exactly one resend waits for HV-204 for the selected date. No claim that a machine has responded. | wftime |
| match-a-clock-number | Time → Time clocks shows unassigned numbers and employee search. | Mai owns 7316. Both saved punches link to the same attendance and the unmatched list clears. | wftime |

One seed works because each case resets. Last week's 15 published shifts and 120 hours come from the office copy. Today has separate shifts for Lan and Minh. Minh may also appear under **Late** after his start time, so the lesson makes no fixed claim about that count. Lan's second sick day falls one week after her first. Minh keeps his existing supervisor account. Hoa keeps her normal practice permissions. Only the practice company's reopening route allows an immediate decision.

The disconnected machine last reported on Monday two weeks ago. Its two unmatched punches belong to that day. The file and resend use Tuesday of the same week. The overtime request uses Wednesday. These dates stay outside the locked week even at a month or year boundary. The overtime desk opens the waiting view without a current-month filter. The upload stops at saved punches because background jobs stay off.

## Permissions and help

The sidebar item and its section must be visible, Workforce must be enabled and the user must have internal office access. The attendance officer checks apply to Today, the hours export, Schedule, Patterns and Time tools. Copying also requires permission to create and edit shifts. Patterns checks the maker permission. The import wizard must offer machine punches. Matching needs a clock officer and resending also needs a clock manager. The overtime desk checks manager access, employee reading and request creation. Close checks the lock manager. Team approvals require inbox access and readable requests. The product checks each person's right to approve the selected requests.

**Show me how** uses the existing command bar for Today, Approvals, Patterns and the three new Time tabs. Exceptions keeps its panel. Schedule, Overtime and Close share the earlier controls. Only permitted recordings appear, with a chooser for shared screens. The compact button uses the existing tooltip and a round 44 px target through 1000 px, including focus. Live measurements are pending.

## Viewer wording and product changes

| Module | Version change | Reason and test |
| --- | --- | --- |
| pb_help_videos | 19.0.1.4.1 → 19.0.1.5.0 | Ten new rows, permissions, offers and shared header controls. Offline catalogue, access, matching and header tests cover them. |
| pb_today | 19.0.1.6.2 → 19.0.1.6.3 | The Vietnamese minutes suffix said “one minute” after every number. Clock times used inside and outside, a missing start implied absence and Clear sounded like cleaning. The wording test checks the actual suffix, time placeholders, missing start and filter reset. |
| pb_schedule | 19.0.1.11.0 → 19.0.1.11.1 | The Vietnamese confirmation pointed to the next day. It now explains the next period, drafts and skipped conflicts. The test checks all three. |
| pb_attendance_flow | 19.0.1.10.5 → 19.0.1.10.6 | The Vietnamese file drop prompt used the word for a physical punch. The test checks the attendance file prompt and the add count. |

The last three changes affect Vietnamese words only. The tests are in `pb_help_videos/tests/office.test.cjs`. No change to how pay or time is calculated.

The Vietnamese menu labels checked in source include Hôm nay, Chấm công, Bảng giờ làm, Phê duyệt, Lịch ca, Làm thêm giờ, Xoay ca, Chốt kỳ, Nhập and Máy chấm công. **New overtime request**, **Find an employee**, **Search by name**, **Choose a person** and **Send for approval** have no exact entry in the overtime module's Vietnamese file. They may remain English. Button captions read the live text and use the picture's wording in all three tracks.

Cosmetic findings from source remain for visual review. The Today list and upload preview can show “1 people” in English. The guides highlight the individual and punch count. Schedule's copy dialog and skipped rows, and the overtime card, can show year-month-day dates. The captions describe the day or week. The clock menu can display the device time zone. The pending-approval reopening notice is a separate, unfilmed path described in [the needs file](B2_NEEDS.md).

## Controls to verify on the real screens

All selectors below were checked against source only. Each case file is the exact executable list, including nested locators and language-specific filters. Check both languages, especially the longer Vietnamese controls. The shared start checks the current rail button under `[data-coach="wf-tabs"]`. Time tabs use `[data-coach="wf-time"] [role=tab]` with exact picture text and selected state.

| Screen | Controls, dynamic matches and results to inspect |
| --- | --- |
| Today | `.pbtd-prow` with the person's `.n`, `.pbtd-meta .pbtd-icbtn`, `.pbtd-upd`, `.pbtd-tile--rose`, `.pbtd-tile--amber`, `.pbtd-story`, `.pbtd-latepill`, `.pbtd-clear`, `.pbtd-tile.is-on` |
| Hours grid | `.pbtr-scroll[aria-busy=false]`, `.pbtr-segment .active`, first direct toolbar button, `.pbtr-date`, Lan's `.pbtr-table tbody tr`, `.pbtr-name`, Monday's `data-cell` suffix, `.pbtr-total`, second `.pbtr-strip` span, `.pbtr-toolbar button.primary` and browser download |
| Approvals | `.pbam-pickall`, `.pbam-scope.is-on`, two `.pbam-req.is-mine` cards with enabled `.pbam-pick-in`, desk IDs, `.pbam-reqt`, checkboxes, `.pbam-req--sel`, tray count, bar and confirmation primary buttons, `.pbam-tray-q`, normal empty heading and absence of `.pbam-bulkfail` |
| Schedule | Selected `.pbsc-seg__b`, previous and next `.wfctx-week button.wfctx-nav` using `.wfctx-flip`, first `.pbsc-counts b`, `.pbsc-date-scroll > span`, translated Copy week button, `.pbsc-modal__h .sub`, `.pbsc-modal__actions button.primary` before and after copy, `.pbsc-report__h`, first row's `.why`, publish badge |
| Overtime | `.wf-stage.todo.active`, filter toggle, `.pbot-hero button.primary`, `.pbot-modal.wf-check` search, exact employee option, first and last select, date, number, reason and primary button. Find the refreshed `.ot-card` by name and date and inspect `.who` and `.split`. |
| Patterns | `.pbsp-head-actions button.primary`, text and date in `.pbsp-field`, first `.pbsp-chip`, seven `.pbsp-day` cells, HV brush, first brush tool, two off days, `.pbsp-week`, drawer search, Mai in `.pbsp-found-b` then `.pbsp-mb`, `.pbsp-dr-foot button.primary`, saved `.pbsp-card-id` |
| Close | `[data-coach="wf-close"] .pbmc-title`, previous week arrow, `.pbmc-chips`, locked and open chip counts, `wf-close-locked` bold label, `.pbmc-reopen`, modal heading, text area and warning button, `wf-close-lock` |
| Import | Second `.pbaf-mode` label and checked state, `.pbaf-drop .s`, file label and chooser, preview metadata, first large punch count, facts, match confirmation, primary button and `.pbaf-pp-done > .t` |
| Time clocks · resend | Sunrise `.pbck-dev`, name, last punch row, grey dot line, more button, first serial and menu option, date, `.pbck-menu__s`, primary button and busy command line |
| Time clocks · number | Unknown section heading, `.pbck-unk .pbck-tr` for 7316, code, punch count, Assign button, `.pbck-ta__in`, Mai's `.pbck-ta__opt .s`, selected result and the unknown card's `.pbck-zero` |

## Offline results

- All 20 tests in `python3 -B pb_help_videos/tests/office_offline.py` passed. The 439 questions include 97 additions, with 83 positive and 14 negative examples. Each new guide has at least eight positives. Earlier neighbouring guides and the employee and officer split were checked.
- All 17 tests in `python3 -B -m unittest tools/tests/test_backoffice_review.py` passed.
- All three tests in `python3 -B tools/help-video/test/b2_seed.py` passed. In-memory records cover guards, repeated requests and 28 picture/date combinations from 28 December 2026 through 10 January 2027. These use simulated services. Real double seeding is pending. The five earlier Pay seed tests also passed with the built-in formula fallback.
- All 37 tests in `node --test pb_help_videos/tests/*.cjs tools/help-video/test/export.js tools/help-video/test/b1-retries.js tools/help-video/test/b2-time.js` passed. They include simulated exports of 120 files, rejection of invalid runs, shared buttons, screen-language labels, a stale reopened week and a duplicate or wrong-date resend.
- In `tools/help-video`, `node test/captions.js && node test/errors.js && node test/phone.js && node test/office.js && node test/voices.js` passed with the sibling packages via `NODE_PATH`. The kit tests use Playwright and ffmpeg-static. No installation was performed.
- Checked Python, JavaScript and shell syntax, 15 XML files, one JSON catalogue and eight translation files. The translation checker warned about pre-existing missing translator, team or revision headers in unchanged files. Help styles compiled with the shared tokens and a stand-in for the visually hidden mixin. The actual asset bundle and rendered layout remain unchecked. Catalogue comparison, blocked-word scan and `git diff --check` passed. No test screenshots or PNG files were produced.

## Files changed

```text
docs/handovers/helpvideos/B2_NEEDS.md
docs/handovers/helpvideos/B2_TIME_VIDEOS_REPORT.md
pb_attendance_flow/__manifest__.py
pb_attendance_flow/i18n/vi_VN.po
pb_help_videos/__manifest__.py
pb_help_videos/data/catalog.json
pb_help_videos/static/src/office.js
pb_help_videos/static/src/office.scss
pb_help_videos/tests/offers.test.cjs
pb_help_videos/tests/offers.tsv
pb_help_videos/tests/office.test.cjs
pb_help_videos/tests/office_offline.py
pb_help_videos/tests/test_videos.py
pb_help_videos/videos.py
pb_schedule/__manifest__.py
pb_schedule/i18n/vi_VN.po
pb_today/__manifest__.py
pb_today/i18n/vi_VN.po
pb_today/static/src/scss/pb_today.scss
tools/help-video/README.md
tools/help-video/cases/office.approve-several-requests.js
tools/help-video/cases/office.ask-overtime-for-someone.js
tools/help-video/cases/office.check-hours-and-download.js
tools/help-video/cases/office.copy-last-weeks-shifts.js
tools/help-video/cases/office.make-a-shift-pattern.js
tools/help-video/cases/office.match-a-clock-number.js
tools/help-video/cases/office.reopen-a-locked-week.js
tools/help-video/cases/office.see-who-is-late-today.js
tools/help-video/cases/office.time-clock-stopped.js
tools/help-video/cases/office.upload-a-punch-file.js
tools/help-video/export-catalog.js
tools/help-video/export-media.sh
tools/help-video/office.js
tools/help-video/reset.sh
tools/help-video/run.js
tools/help-video/seed/README.md
tools/help-video/seed/b2.sh
tools/help-video/seed/seed.py
tools/help-video/test/b2-time.js
tools/help-video/test/b2_seed.py
tools/help-video/test/export.js
tools/help-video/test/office.js
tools/help-video/time-story.js
```
