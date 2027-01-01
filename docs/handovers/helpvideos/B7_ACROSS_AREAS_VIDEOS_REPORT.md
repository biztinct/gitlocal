# Across areas · ten Back office guides

All ten guides use the planned tasks. The orchestrator completed the first practice run. See [the checks still needed](B7_NEEDS.md).

## Run 1 fixes

[Practice run 1](B7_RUN1_failures.txt) on 2 January 2027 passed four guides in both languages. Keep the eight takes for building a report, answering an HR question, checking an expense claim and viewing the audit history. Retry the other six guides in both languages.

**The seed did not change.** Reuse the B7 copies if the Vietnam date is unchanged. Keep reset on. If the day has changed, use the fresh copies and preparation steps below. No product module, version or catalogue change was needed for these fixes.

| Guide | What changed and what to check |
|---|---|
| 92 · Return one request | The first outline now shows the Hue trip title. The second shows Minh Tran on the sender line. Check both dates in the drawer, the return note and Hoa's name beside the saved decision. |
| 93 · Approve two trips | Each city and sender has its own caption. Select the two trip boxes individually. Check the selected IDs before review and match both requests through confirmation. Lan's leave is also eligible. Leave it and the taxi claim waiting. |
| 94 · Government report | The recorder now remembers the separate filing form under Learn's `filing_flow` key. Check the month, both dates and the pending reference. |
| 95 · Payroll download | Wait for the full current month and year in English or Vietnamese. Open only that card, check the employee count and basic pay column, then verify the Excel file and total. |
| 97 · PayAI report | Find **My reports** by its expandable menu in the report header. Check the newest saved title and report ID before opening it and confirm the same department figures return. |
| 99 · Announcement | Learn groups the publishing calendar under `peoplemore`. Remember that visit before opening Home. Use the publishing studio footer for each step and its own success message after publication. Check wall delivery only. |

The six case files are named below. The shared change in `tools/help-video/office.js` affects only B7 practice history. The overlay check stays active. The offline tests in `tools/help-video/test/b7-across.js` check the Learn catalogue, current month, separate trip and sender lines, selected trip IDs and PayAI menu. A test with one trip and one leave request must stop before approval. The corrected takes still need a practice run.

With the private practice app running, start at the worktree root and run only these retries.

```sh
cd tools/help-video &&
export NODE_PATH="$PWD/../../../helpvideos/tools/help-video/node_modules${NODE_PATH:+:$NODE_PATH}" &&
export HV_BASE=http://127.0.0.1:8169 &&
node run.js office.approve-from-the-inbox --lang all &&
node run.js office.approve-several-from-the-inbox --lang all &&
node run.js office.prepare-a-government-report --lang all &&
node run.js office.download-the-payroll-report --lang all &&
node run.js office.ask-payai-for-a-report --lang all &&
node run.js office.send-an-announcement --lang all
```

Review the 12 replacement takes together with the eight saved takes before export.

## Product changes

| Module | Version | Change |
|---|---|---|
| `pb_help_videos` | 19.0.1.9.2 → 19.0.1.10.0 | Guides 92–101, search in three languages, screen help, access checks, Learn links and the translated Across areas heading. The original 91 entries stay intact. |
| `pb_govt_reports` | 19.0.1.4.5 → 19.0.1.4.6 | Filings used the latest payroll dates even after a person changed the month on the board. The form now starts with the chosen month for a date range. Direct entry keeps the usual dates. Going back keeps edits. The offline test checks the form and submission for February 2028, including the 29th. |

No pay calculations, leave balances, approval rules, user permissions or PayAI privacy controls changed. Extra roles apply only to Hoa in the disposable practice copy.

## Prepare and record

Start at the worktree root in two terminals. Follow the [practice instructions](../../../tools/help-video/seed/README.md). Use fresh `hv_office_seeded` and `hv_office_seeded_vi` copies with their private files for the same Vietnam date. Rebuild if the day changes. Stop the practice app and keep the private database engine on 127.0.0.1 port 5544. Keep outside connections, scheduled jobs and outgoing mail off. Set `HV_PASSWORD` privately in terminal one. Use Hoa's ignored practice login map and the recording Mac's local packages and voices.

### Terminal one · build both copies and serve

```sh
sh tools/help-video/seed/b7.sh en &&
sh tools/help-video/seed/b7.sh vi &&
sh tools/help-video/seed/b7.sh serve
```

Each language must print two identical `HV SEED OK` lines, including the record IDs. The script replaces only the disposable `hv_demo` and B7 snapshots `hv_b7_main` and `hv_b7_main_vi`. The practice app serves only `hv_demo` on 127.0.0.1 port 8169 with mail pointed to a closed local port.

The seed checks the four Sunrise practice people and their addresses, Hoa's company and role, the three-person pay run and both local report questions. It disables mail servers and AI connections. It uses normal submission for Minh's two trips and Lan's taxi claim with a fictional receipt. The trips allow group approval and the claim requires separate review. It adds Lan's staff card question and records her job title change as Hoa. Repeat runs find these records by stable keys.

### Terminal two · record all ten

```sh
sh tools/help-video/record-b7.sh
```

Keep reset on. Each take restores its own language copy. The wrapper uses the local packages or the sibling `helpvideos` worktree and stops on failure. Expect 20 wide takes, English and Vietnamese screens, with English, Vietnamese and Indonesian speech and captions. Each is Back office, role `office`, set 13, 1280 × 720 at 1.5 scale, with three chapters or four for the announcement. Target 60–120 seconds. Narration is prepared before capture. Captions use the label shown on the current screen.

For a retry run the first three lines and the affected case. Replace `all` with `en` or `vi` for a single screen.

```sh
cd tools/help-video
export NODE_PATH="$PWD/../../../helpvideos/tools/help-video/node_modules${NODE_PATH:+:$NODE_PATH}"
export HV_BASE=http://127.0.0.1:8169
node run.js office.approve-from-the-inbox --lang all
node run.js office.approve-several-from-the-inbox --lang all
node run.js office.prepare-a-government-report --lang all
node run.js office.download-the-payroll-report --lang all
node run.js office.build-your-own-report --lang all
node run.js office.ask-payai-for-a-report --lang all
node run.js office.answer-an-hr-question --lang all
node run.js office.send-an-announcement --lang all
node run.js office.check-an-expense-claim --lang all
node run.js office.see-who-changed-something --lang all
```

### Export after checking all 20 takes

Stop the practice app. Start at the repository root. Choose a fresh private destination outside the repository.

```sh
cd tools/help-video &&
export NODE_PATH="$PWD/../../../helpvideos/tools/help-video/node_modules${NODE_PATH:+:$NODE_PATH}" &&
node catalog.js &&
node export-catalog.js --b7-only &&
sh export-media.sh --b7-only "$HOME/help-video-b7-media"
```

Expect ten folders with 60 MP4 files and 60 VTT files in total. Earlier recordings are unnecessary. The draft rows were generated with `node tools/help-video/export-catalog.js --prepare-b7`. Do not publish the draft. It has no recorded times or tracks.

## Screens and visible proof

Every selector still needs checking in the running app in both languages. The table covers the main targets. For the complete set, including filters on names, dates and translated labels, use the ten scripts named above under `tools/help-video/cases/`, plus `across-story.js` and `leave-story.js`. Home starts on Pulse. Before filming, the script chooses the task in the rail or under More.

| Guide | Path and reason | What to check |
|---|---|---|
| 92 · Approve or return one request | Home → Inbox. Show **Approve**, then use **Send it back** for Minh's Hue trip. | `.pbam-req.is-mine`, `.pbam-detail-chips`, `.pbam-modalbox textarea` and `.pbam-decisions .pbam-drow`. Check Hoa's name, the exact note and the returned status. |
| 93 · Approve several requests | Home → Inbox. Select Hue and Hanoi together. The Time guide covers time requests separately. | `.pbam-pick`, `.pbam-tray-bar` and `.pbam-tray-confirm`. Check the count of two, both saved decisions and the claim left in the Inbox. |
| 94 · Prepare a government report | Compliance → Filings. Go back one month and open the participant list for social insurance. | `.gov-period input`, `.gov-tile` for BHXHDSTK01, `.gov-gen`, `.gfw-sec` and `[data-coach=cp-gen-go]`. Check the company, both dates and the waiting reference in `.gfw-msg`. No file or submission to an authority. |
| 95 · Download the monthly payroll report | Payroll → Results has the Excel button. Choose one run and keep every department. | `.pbp-card`, `.pbp-open`, `.pbr-col`, `.pbr-count`, `[data-coach=rs-head] .primary` and `.pbr-totals`. Check three people and the basic pay total. Compare the temporary download byte for byte with the export reply and remove it. |
| 96 · Build a report | Insights → Build a report. Choose People, Name and Department. Filter names containing Lan. | `.pbrb-home .pbrb-primary`, `.pbrb-fields`, `.pbrb-editor`, `.pbrb-table` and `.pbrb-card__name`. Check one row and the saved private report. Read it back to check both columns and the filter. |
| 97 · Ask PayAI for a report | PayAI → Chat with PayAI. The full screen supports a typed report without AI. | `.payai-full-input`, `.payai-full-send-btn`, `.par-content table`, `.par-controls` and `.par-mine`. Show Sales and the Excel option. Reopen the same report from **My reports**. |
| 98 · Answer an HR question | Home → Ask HR. Use **Close with a note** on Lan's staff card question without opening a separate form. | `.pbah-c`, `.pbah-bulk`, `.pbah-note-in`, `.pbah-radio` and `.pbim-st`. Match the ticket number in closed questions and check HR's public reply. |
| 99 · Post an announcement | Home → Announce → Publishing calendar. Use **Create item** to post a Monday entrance notice to the local staff wall. | `.wh-heading .wh-primary`, `fieldset.wh-fields`, `.pbgs-btn--pri`, `.wh-copy` and `.pbwall p[role=status]`. Check sent status, audience, company, title and wall only with email off. |
| 100 · Review an expense | Home → Inbox. Open Lan's claim in its drawer. Check one taxi receipt for 150,000 VND. | `.pbam-detail tbody tr`, `.pbam-detail-chips`, `[data-coach=ai-approve]`, `.pbam-decisions` and `.pbam-tl-current`. Check Hoa's saved approval and the next Finance step still waiting. |
| 101 · See who made a change | Compliance → Audit. Search for Lan Nguyen to distinguish the employee from the editor. | `.pbau-search__in`, `.pbau-event`, `.pbau-day__label`, `.pbau-event__time`, `.pbau-empchip` and `.pbau-actorchip`. Check Sales assistant → Sales representative, the time and Hoa Pham as editor. |

## Help, access and search

**Show me how** uses the existing hub header or the full PayAI chat header. One button opens the available guides for the current screen. Inbox shares one button for 92, 93 and 100. Payroll → Results keeps its existing button and library section. The other nine guides appear under Across areas.

The list, suggestions and direct links check the signed-in person's access. Check Inbox read access and the installed expense feature. The approval engine still decides who can act on each record. Check the Ask HR action permission, announcement creation rights, Payroll Results access, the optional government reporting role as well as payroll officers and managers, Audit manager or system access, and report creation in Insights. Check locked features and a portal login too. Full chat checks both the action and the report service. The questions are “Report on headcount by department” and “Báo cáo số nhân viên theo phòng ban”. The seed requires local rules for both.

Learn links use `approvals` for 92, 93 and 100, `govreports` for 94, `afterrun` for 95, `reportbuilder` for 96 and `compliancemore` for 101. There was no close station for 97–99. The 177 added search examples include single and multiple requests, employee questions and HR replies, claims, time requests, payroll files and neighbouring reports in all three languages.

## Files

- `pb_help_videos/` includes `__manifest__.py`, `data/catalog.json`, `videos.py`, `i18n/{pb_help_videos.pot,vi_VN.po,id_ID.po}`, `static/src/{office.js,office_logic.js,office.scss}` and `tests/{office.test.cjs,offers.test.cjs,offers.tsv,office_offline.py,test_videos.py}`.
- `pb_govt_reports/` includes `__manifest__.py` and `static/src/js/{govt_reports.js,filing_flow.js}`. The filing test is in `tools/help-video/test/b7-across.js`.
- `tools/help-video/` includes the ten `cases/office.*.js` files named in the retry commands, `across-story.js`, `seed/{b7.sh,seed.py,README.md}`, `record-b7.sh`, `reset.sh`, `run.js`, `kit.js`, `office.js`, `export-catalog.js`, `export-media.sh`, `README.md` and `test/{b1-retries.js,b7-across.js,b7_seed.py,export.js,office.js,phone.js}`.
- `docs/handovers/helpvideos/` contains this report and `B7_NEEDS.md`.

## Offline checks

After the run 1 fixes, 136 JavaScript tests, 32 help tests, 31 seed tests, 17 review tests and all five recorder helper checks passed. The recorder checks use local Playwright and ffmpeg-static packages. The simulated walks covered both languages and rejected incorrect results. The export test used dummy media. The seed tests covered a year change, practice safeguards and both questions with the actual local report rules.

```sh
export NODE_PATH="$PWD/../helpvideos/tools/help-video/node_modules${NODE_PATH:+:$NODE_PATH}"
python3 -B pb_help_videos/tests/office_offline.py
python3 -B -m unittest discover -s tools/help-video/test -p 'b*.py'
python3 -B -m unittest tools/tests/test_backoffice_review.py
node --test pb_help_videos/tests/*.cjs tools/help-video/test/b*.js tools/help-video/test/export.js
(cd tools/help-video && node test/captions.js && node test/errors.js && node test/phone.js && node test/office.js && node test/voices.js)
```

Python, JavaScript, shell syntax, XML, JSON, stylesheet compilation and whitespace checks passed. All 34 messages match the translation template in each language. The translation checker flagged existing missing revision date, translator and language team headers. The first 91 catalogue entries and all 71 earlier seed helpers match the starting revision. No test screenshots were created. Browser checks, actual sound, elapsed time, live permissions and saved practice results remain for the orchestrator.
