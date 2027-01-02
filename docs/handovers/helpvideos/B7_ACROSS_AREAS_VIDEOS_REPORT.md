# Across areas · ten Back office guides

**Current handover** — [Check fixes](#check-fixes) replaces the run 1 retry list. Rebuild both practice copies and re-record all 20 takes. See [the open items](B7_NEEDS.md).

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

Expect ten folders with 60 MP4 files and 60 VTT files in total. Earlier recordings are unnecessary. The current lengths and tracks come from the earlier recordings. Refresh them from the reviewed replacements.

## Screens and visible proof

Every selector still needs checking in the running app in both languages. The table covers the main targets. For the complete set, including filters on names, dates and translated labels, use the ten scripts named above under `tools/help-video/cases/`, plus `across-story.js` and `leave-story.js`. Home starts on Pulse. Before filming, the script chooses the task in the rail or under More.

| Guide | Path and reason | What to check |
|---|---|---|
| 92 · Approve or return one request | Home → Inbox. Show **Approve**, then use **Send it back** for Minh's Hue trip. | `.pbam-req.is-mine`, `.pbam-detail-chips`, `.pbam-modalbox textarea` and `.pbam-decisions .pbam-drow`. Check Hoa's name, the exact note and the returned status. |
| 93 · Approve several requests | Home → Inbox. Select Hue and Hanoi together. The Time guide covers time requests separately. | `.pbam-pick`, `.pbam-tray-bar` and `.pbam-tray-confirm`. Check the count of two, both saved decisions and the claim left in My approvals. |
| 94 · Prepare a government report | Compliance → Filings. Go back one month and open the participant list for social insurance. | `.gov-period input`, `.gov-tile` for BHXHDSTK01, `.gov-gen`, `.gfw-sec` and `[data-coach=cp-gen-go]`. Check the company, both dates and the waiting reference in `.gfw-msg`. No file or submission to an authority. |
| 95 · Download the monthly payroll report | Payroll → Results has the Excel button. Choose one run and keep every department. | `.pbp-card`, `.pbp-open`, `.pbr-col`, `.pbr-count`, `[data-coach=rs-head] .primary` and `.pbr-totals`. Check three people and the basic pay total. Compare the temporary download byte for byte with the export reply and remove it. End on the Excel confirmation. |
| 96 · Build a report | Insights → Build a report. Choose People, Name and Department. Filter names containing Lan. | `.pbrb-home .pbrb-primary`, `.pbrb-fields`, `.pbrb-editor`, `.pbrb-table` and `.pbrb-card__name`. Check one row and the saved private report. Read it back to check both columns and the filter. |
| 97 · Ask PayAI for a report | PayAI → Chat with PayAI. The full screen supports a typed report without AI. | `.payai-full-input`, `.payai-full-send-btn`, `.par-content table`, `.par-controls` and `.par-mine`. Show Sales with its count, Operations and the Excel option. Reopen the same report from **My reports**. |
| 98 · Answer an HR question | Home → Ask HR. Use **Close with a note** on Lan's staff card question without opening a separate form. | `.pbah-c`, `.pbah-bulk`, `.pbah-note-in`, `.pbah-radio` and `.pbim-st`. Match the ticket number in closed questions and check HR's public reply. |
| 99 · Post an announcement | Home → Announce → Publishing calendar. Use **Create item** to post a Monday entrance notice to the local staff wall. | `.wh-heading .wh-primary`, `fieldset.wh-fields`, `.pbgs-btn--pri`, `.wh-copy` and `.pbwall p[role=status]`. Check sent status, audience, company, title and wall only with email off. |
| 100 · Review an expense | Home → Inbox. Open Lan's claim in its drawer. Check the taxi amount of 150,000 VND, the receipt count and the total. | `.pbam-detail tbody tr`, `.pbam-detail-chips`, `[data-coach=ai-approve]`, `.pbam-decisions` and `.pbam-tl-current`. Check Hoa's saved approval and the next Finance step still waiting. |
| 101 · See who made a change | Compliance → Audit. Search for Lan Nguyen to distinguish the employee from the editor. | `.pbau-search__in`, `.pbau-event`, `.pbau-day__label`, `.pbau-event__time`, `.pbau-empchip` and `.pbau-actorchip`. Check Sales representative → Senior sales representative, the local time and Hoa Pham as editor. |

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

## Check fixes

[Independent review](B7_FIX_ROUND_CHECK.md) · 2 January 2027

**The seed changed.** Rebuild both B7 snapshots from fresh office baselines. Replace all ten English and all ten Vietnamese takes. The first 91 guides, their media and their seed routines are unchanged. No pay, approval, evidence or product access rules changed.

### Product files and versions

Each version is in the module’s `__manifest__.py`. The eight modules with screen text have complete translation templates in `i18n/<module>.pot` and Vietnamese and Indonesian entries in `vi_VN.po` and `id_ID.po`. Existing correct entries were kept.

| Module | New version | Main files |
|---|---|---|
| `pb_audit` | 19.0.1.4.3 | `models/pb_audit_console.py`, `wizards/audit_export.py`, `static/src/js/pb_audit.js`, `static/src/xml/pb_audit.xml`, `tests/test_audit_console.py` |
| `pb_govt_reports` | 19.0.1.4.7 | `static/src/js/{govt_reports,filing_flow}.js`, `static/src/xml/filing_flow.xml`, `models/pb_filing_flow.py`, `tests/test_wdgap_s2a.py` |
| `pb_form_lines` | 19.0.1.1.2 | `models/board.py`, `static/src/js/gov_filing_flow.js`, `static/src/xml/gov_filing_flow.xml`, `tests/{test_s2a_form_lines,test_s2b1_year_end}.py` |
| `pb_help_videos` | 19.0.1.10.1 | `videos.py`, `data/catalog.json`, `tests/{offers.tsv,office_offline.py}` |
| `pb_me_portal_comm` | 19.0.1.2.5 | `static/src/backend/studio.js`, `studio.xml` and `studio.scss` |
| `pb_business_trip` | 19.0.1.7.10 | `models/pb_business_trip_approval.py`, `tests/test_trip.py` |
| `pb_payrun_results` | 19.0.1.5.6 | `static/src/xml/payrun_results.xml` and translations |
| `pb_payroll_ai_insights` | 19.0.3.20.6 | `static/src/components/ai_insight_chat/ai_insight_chat_full.xml` and translations |
| `pb_ask_hr` | 19.0.1.3.4 | `static/src/xml/askhr_lens.xml` and translations |

### Changes by review item

Guide numbers below refer to the matching `tools/help-video/cases/office.<name>.js` files in the [recording commands](#terminal-two--record-all-ten). Shared files are `tools/help-video/across-story.js`, `seed/{seed.py,b7.sh}` and `test/{b7-across.js,b7_seed.py}` under the same folder.

| Item | Change and check |
|---|---|
| 1 | Audit uses the reader’s time zone, then the company calendar, then UTC. The stream, salary changes, logins, charts, date filters, counts and spreadsheets use local days. Each day ends just before the next local midnight. The stored UTC timestamp still determines order. Server tests cover both edges, tile versus list, workbook contents and salary month rollover. |
| 2 | 93 ends on **My approvals**. It checks the active tab, both trip IDs leaving the list and both saved decisions. It outlines the tab and the claim still waiting. |
| 3 | Filings remembers the country and month while returning from another screen. Back within a filing keeps edits to the same form and uses the chosen month for another. Tests cover March 2026, leap February, an edited end date, submission and fresh entry. |
| 4 | Tax tiles pass the month to the form’s calendar. February 2026 opens February on the older 05/KK-TNCN. August opens the third quarter on the newer form. An unavailable period gives an explanation and a way back. Tests cover both layouts and April-based quarters and years. |
| 5 | The announcement test now waits for the original audience button to disappear. The real wait remains in 99. The complete requested test command passed. |
| 6 | The Filings guide checks the screen groups, officer check, feature and explicit locks even with a hidden menu. Tests cover all three eligible groups, denied users, suggestions and direct links. |
| 7 | Added catalogue phrases to 92, 94–96 and 98 and 34 search examples in three languages. Specific leave, overtime, time and pay requests keep their own guides. Reading an HR answer goes to employee help. |
| 8 | Studio gives the preview a white heading on navy, a readable audience choice and a padded summary. The draft prompt disappears after publication. The status and Vietnamese confirmation say it was published. The declared colours give 15.08 to 1 contrast. Check rendered colours in both themes. |
| 9 | The filing reference explains that approval comes before the file. The hidden-field count, three participant labels and payment choices follow the screen language. Tests check the wording, references and original option values. |
| 10 | A trip shows **Trip dates** or **Trip dates and costs**. The server test checks both headings and the original dates. |
| 11 | Fixed Audit user and event labels, **Mở kết quả**, employee counts, the PayAI greeting and the Ask HR search hint. Tests check the translations and how the screens use them. |
| 12 | 98 describes telling Lan about the reply without claiming that email is off. The practice mail block stays in place. |
| 13 | 100 checks the taxi amount, date, receipt count and total. The receipt link is missing from the drawer, as listed in [B7_NEEDS.md](B7_NEEDS.md). The expense and PDF use a day above 12. Reports in 96 and 97 display the actual save date. Both practice languages use year-month-day for those automatic dates. To show a day above 12 there too, record those takes on the 13th or later. |
| 14 | 101 outlines the whole source list. Hoa changes Lan’s title just once. The guide distinguishes the job record’s start date from the change date and checks the displayed local time. The seed test checks one edit across repeated runs. |
| 15 | 97 uses the invented sunrise logo and two departments. It outlines the Sales row including the figure, checks Operations and reopens the saved report. The AI-off claim is gone. |
| 16 | 95 explains that pointing at the card reveals **Open results**. It checks the basic pay total and downloaded file, then holds the Excel success message in view. |
| 17 | 92, 98 and 100 close the ordinary confirmation after a short pause once the response is verified. 93 also closes its confirmation before checking the tab. Other notices still block filming. Measure actual gaps in the replacement takes. |

### Verification and handover

The full requested command passed all 64 tests. The wider run passed 140 JavaScript tests including those 64, 33 help tests, 31 seed tests, 17 review tests and the five recorder helper scripts. The export test used dummy media.

```sh
export NODE_PATH="$PWD/../helpvideos/tools/help-video/node_modules${NODE_PATH:+:$NODE_PATH}"
node --test pb_help_videos/tests/*.cjs tools/help-video/test/b7-across.js
```

Offline checks exercised the actual date helpers for Asia/Ho_Chi_Minh, Australia/Sydney and America/Los_Angeles on 24, 23 and 25 hour days. Monthly, quarterly, yearly and unavailable periods passed. The translation reader, run in isolation with the templates, retained all translated entries. Translation file checks, stylesheet compilation, syntax and whitespace checks passed.

**Still to run** — the server tests listed above, the translation suite `TestTidy3Vietnamese`, browser checks and recordings. No app, database, recorder or deployment was run here. No commit was made.

**Re-record both en and vi for every row** — 92 return a request, 93 approve two trips, 94 government report, 95 payroll download, 96 report builder, 97 PayAI report, 98 HR reply, 99 announcement, 100 expense claim and 101 Audit. Rebuild the two copies with [Prepare and record](#prepare-and-record), run `sh tools/help-video/record-b7.sh`, review all 20 takes and use [Export after checking all 20 takes](#export-after-checking-all-20-takes). Check the three voices and caption tracks per take. Expect 60 movies and 60 caption files.
