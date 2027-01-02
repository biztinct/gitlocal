# Help video review 2 · recorder and practice data

The recorder changes are ready for the operator’s practice run. All five offline test suites passed. The practice database and the 68 new recordings have not been tested here. The browser could not launch in the sandbox, and the dedicated Chrome test profile was already in use.

This report is in `tools/help-video/` because this round allows writes only there. No product module, export script or existing recording was changed. No commit, push or deployment was made.

## Review items

| Item | Status | Change and what to check in the new recording |
| --- | --- | --- |
| K1 | Done in the kit | The actual team and job lists open inline so the page recording can show their options. The selection happens early in the caption. The welcome screen opens before the outline and caption for **Not yet**. The letter outline includes the help line. The switch must be off and stays in view before scrolling. The captions explain that no letter is prepared now, name **Add Linh**, include the Vietnamese no-sign-in note and use the requested Indonesian pay example. The case keeps 13 captions, five chapters, the saved-record checks and the 120-second limit. |
| K2 | Done in the kit, awaits the panel refresh | Filters loses keyboard focus before capture. The status and approval captions were corrected. After approval, both the queue and **Needs you** must be clear. The recorder opens a folded panel to check it. A stale count or card fails the run. |
| K3 | Done in the kit | The pointer parks beside the outlined previous-week arrow. Enter activates it. The final line explains that edits require reopening the week. |
| K4 | Done in the kit | The recorder positions the payroll tabs before capture and checks their top and bottom edges. The Indonesian lines refer to payroll details, a draft payroll run and the exact amount. The Vietnamese lines put tax and insurance under deductions and use “khóa”. The amounts still have to match. |
| K5 | Done in the kit | The recorder taps **Read**. It checks the actual navigation response for an inline PDF, the title and the same rule as the preview. Since the native viewer opens outside the recorded tab, the last shot is page one rendered from those returned bytes. The highlighted rule stays on screen for the entire final caption. |
| K6 | Done in the kit | The timesheet caption compares Monday’s hours and points out the zero difference. It no longer asks for a swipe. |
| K7 | Done in the kit | The overtime list opens with the actual weekday option selected. The caption names that option in the screen language. |
| K8 | Done in the kit | All three tax captions ask for a left swipe. The recorder moves the table over 850 ms and checks both the distance and the final tax cell. The payslip caption uses the screen’s **Net pay** label for every voice. |
| K9 | Done in the kit | Home holds the shifts row, outlines the whole **More** tab including its label and waits through the end of the caption. The reopened phone guide has a separate caption on its three steps. |
| K10 | Done in the kit | The file, selected leave type, Send buttons and approval label are positioned before their captions. The recorder checks the outline at the start, 35%, 85% and end, including clearance above the bottom menu. The half-day example names sick leave. The wording uses “Nhãn”, “pengajuan”, “sif” and **Details (optional)**. The Vietnamese correction explains the missing time. The cases follow the updated week link, fix date, submitted and waiting labels, 24-hour clocks, decimal separators and translated menu names. |
| K11 | Done in the seed, needs two database passes per copy | The HR question, details, reply, Requests title, handbook and preview, holiday, medical appointment, team, shift name, extra fields and their existing help use the screen language. The hire preview reads separate formula names, so those and the scheme are localized as well as the payslip lines. The monthly run has a readable month and year. The original run, routing and pay checks remain. |
| K12 | Done in the seed, needs database checks | A normal day is 08:00–12:00 and 13:00–17:00. The seed checks eight scheduled hours, eight worked and zero difference. The previous week totals 40 worked hours, or 32 when recording on Monday because Friday is missing. The missing day and overtime exercise remain. |
| K13 | Regeneration awaits the new recordings | The catalogue already takes each screen’s duration from the passing run’s `run.json`. An offline test changed a duration and confirmed that rebuilding replaced the old value. The steps below rebuild both catalogues. |

## Operator run

1. Apply the companion product fixes and translations to the private practice copy. Keep mail and scheduled jobs off. Check that Poppler provides `pdftotext` and `pdftoppm`. The payslip PDF maker is a separate local dependency. A run with `HV_NO_PDF_MAKER=1` still leaves the payslip PDF check open if the maker is missing.
2. Follow [Screen languages](seed/README.md#screen-languages) from the repository root. Use the same Vietnam date for all copies and filming. Run each row twice on the private `hv_demo` database and compare the two final `HV SEED OK` summaries before saving a snapshot. Stop on any error or difference.

| Starting point | Seed settings | Save as |
| --- | --- | --- |
| Untouched phone baseline | `HV_SCREEN=en HV_OFFICE=0` | `hv_seeded` |
| Same English phone data | `HV_SCREEN=en HV_OFFICE=1` | `hv_office_seeded` |
| Restore `hv_seeded` | `HV_SCREEN=vi HV_OFFICE=0` | `hv_seeded_vi` |
| Same Vietnamese phone data | `HV_SCREEN=vi HV_OFFICE=1` | `hv_office_seeded_vi` |
| Restore `hv_seeded` | `HV_SCREEN=id HV_OFFICE=0` | `hv_seeded_id` |

3. Start the pinned practice app. From `tools/help-video/`, run the full batch. The runner chooses the snapshot by screen language. Indonesian office narration uses the English picture. Do not use `--no-reset` for the batch.

```sh
node run.js all --lang all --voices en,vi,id
```

4. Require 68 passes and inspect any unchecked results. Recheck the selections, tab row, letter switch, **Needs you** refresh, Send button clearance, tax movement and handbook ending on the resulting pictures. Retry a failure with `node run.js CASE --lang SCREEN --voices en,vi,id`. Replace CASE and SCREEN with the failed case key and screen language.
5. After the last successful retry, run `node catalog.js` in the kit. It rebuilds `out/catalog.json` from the current run files. The product catalogue owner then runs `node export-catalog.js` to refresh **Show me how**. Check a changed duration against the same screen’s `run.json`, rounded to whole seconds for the button. No exporter was run here.

## Offline checks

- All recorder and case JavaScript syntax checks, the seed’s Python syntax, shell syntax and the whitespace check passed.
- `node test/captions.js`, `node test/errors.js`, `node test/phone.js`, `node test/office.js` and `node test/voices.js` passed. The phone timing test also rejected a Send button covered by the menu.
- Each handbook was generated twice with identical bytes. The first rule was extracted in each language. All three rendered pages were inspected. A simulated click response passed the recorder’s PDF checks and produced a three-second video of each page. Test images and temporary media were removed.
- In-memory attendance tests covered all seven recording weekdays, repeated seeding and replacement of the old single punch. All five snapshot choices were checked without connecting to a database.

## Round 3

Both recorder fixes passed offline checks. The orchestrator still needs to verify five recordings against the practice app.

- **K3-1 · Read policies** — `kit.js` and `cases/answers.read-policies.js` block the service worker only for this case, so the recorder can see the new tab’s request when **Read** is tapped. The existing PDF, title and rule checks remain. The recorder still shows page one from that response during the final caption. `test/phone.js` checked the browser settings across all cases and simulated the guide opening before the final caption in all three languages. The real request and last picture still need checking in English, Vietnamese and Indonesian.
- **K3-2 · Add an employee** — `cases/office.add-an-employee.js`, `kit.js` and `office-cue.js` use the wage caption for the instruction to open **Welcome and first day**. The recorder outlines both controls, types the wage and clicks the rail button at the end of the caption. **Not yet** is selected and outlined before its own caption starts. `test/office.js` checked the live rail wording for all three voices on both screen languages, the action order, both outlines at 35% and 85%, 13 captions, five chapters and the saved result. Actual timing and pointer placement still need checking on the English and Vietnamese recordings with all three voices.

`cases/office.run-a-pay-run.js` already uses “đợt lương” and was left unchanged. The captions, errors, phone and office tests passed, along with syntax and whitespace checks. No recording, reset, seed, database, service, commit, push or deployment was involved in these checks.

## Round 4

Shortened the Vietnamese review, Add and confirmation captions in `cases/office.add-an-employee.js`. The button names, sign-in instructions and Indonesian wage line are unchanged. The shorter confirmation brought the Vietnamese screen’s estimated reading time from 68,467 ms to 67,867 ms. English now measures 67,467 ms. Both fit the unchanged 68,000 ms limit.

All five offline suites passed — **captions**, **errors**, **office**, **phone** and **voices**. These are reading estimates. No new video was recorded.

## Round 5

The saved Vietnamese run passed steps 1–6 and stopped at 54.663 seconds after missing the 35% check on step 7. The failure picture shows the wage and **Chào đón và ngày đầu** in view. The old check counted the time it took to return the browser’s answer. The early stop also left the caption and duration checks incomplete.

- `office.js` and `office-cue.js` now wait for all targets to settle, scroll them into view and show their outlines before each office caption starts. The rail can scroll separately. If typing or selecting an option takes longer than planned, the recorder allows the result to settle by 30% of the caption. It sets the final length before taking either sample.
- The browser checks every outline at 35% and 85% of that length. A real delay over 150 ms still fails. `kit.js` allows up to 90 seconds for the office page to load after sign-in, off camera. The 120-second recording limit stays in place.
- **captions**, **errors**, **office**, **phone** and **voices** all passed offline. `test/office.js` simulated slow typing, hover and browser replies, moving targets and wrapped rail labels. It still rejected a 151 ms delay at either sample, covered controls, missing outlines and a shifted top bar.

The Vietnamese recording still needs a practice rerun to confirm the timing under load. No recording, reset or seed was run. Existing files in `out/` were preserved.
