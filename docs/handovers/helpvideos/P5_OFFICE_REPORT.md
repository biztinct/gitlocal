# P5 office videos · handover

The orchestrator's first two phone seed runs passed with identical results. Both office seed runs stopped at the pay runs search. The office permissions have been updated and need a rerun. There are no confirmed browser results yet. No product or export files were changed.

## Run 1 · Payroll access

**Finding.** The standard Payroll officer role can prepare and submit a run, but the Runs board can fail before it displays a card. The [traceback](P5_RUN1_seed_traceback.txt) reaches the search in `pb_payruns/models/pb_payruns.py:368`. Its company filter at lines 101–118 follows both the live payslips and `pb_formula_config_id.company_id`. The query needs permission to read formula configurations even for a draft that already has slips.

**Smallest grant.** The payroll officer and manager groups in `pb_hr_payroll_base/security/payroll_base_security_enhanced.xml:71–87` do not include formula access. The officer gets run and slip access from `pb_payruns/security/ir.model.access.csv:2–4`. The separate **Pay formulas — can look** role in `pb_vendor_access/hooks.py` maps to `pb_hr_payroll_formula.group_formula_user`. Lines 2–3 of `pb_hr_payroll_formula/security/ir.model.access.csv` give this group read access to `hr.formula.config` and reserve editing for the formula manager. The company rule in `pb_hr_payroll_formula/security/formula_security.xml` still limits records to shared and allowed-company configurations.

Only Hoa's office login gets that additional group. The practice seed now checks that she can read formula configurations and cannot edit them. The board search still runs as Hoa. The dependency on a separate formula role is a product access gap for users assigned Payroll officer alone. No administrator grant, product change or access bypass was needed.

**Other access checks.** The following checks use Hoa's normal session. The seed performs no trial submission, hire, approval or lock.

| Task | Access checked in source and in the seed |
|---|---|
| Payroll | The officer role permits run updates and payslip reads. The seed checks write access to this draft, searches for all three saved slips as Hoa, loads the board and calls the run's approval validation. |
| Weekly close | Attendance manager implies attendance officer for `pb.close` and passes the manager check in `pb_close/models/wf_lock.py`. The optional time-to-pay section uses the same read gate. The seed checks that the previous week can be locked by Hoa. |
| Add employee | The guided form uses the HR officer gate in `pb_people_advanced/models/newhire_approval.py`. The seed checks creating an employee and contract and updating the contract for activation, then loads the form and checks that Linh is absent. The new job title is entered on the employee. |
| Leave | The Time Off officer group opens the queue. Because a visible queue card alone cannot prove approval rights, the seed also checks read and write access to Lan's request and verifies Hoa has an active approval seat. |

The offline access review found no further missing group. The orchestrator still needs to run the updated office seed twice from the clean phone baseline and compare both summaries before saving the office snapshot.

## What changed

All paths below are under `tools/help-video/` unless marked otherwise.

- `kit.js` and new `office.js` use the existing desktop profile for wide cases. It gives a 1280 × 720 desktop viewport at 1.5× scale, for 1920 × 1080 output. The dot follows the mouse, the control gets the orange outline and the click pulses. Native select fields show the chosen value with a pulse. The kit waits for visible targets, stable bounds, settled requests, fonts at entry and clear loading indicators.
- Normal sign-in and menu navigation happen before capture. The kit verifies the database, login and single allowed company. It checks the user's saved language, switches it when needed and restores it on exit, including on errors. A first-screen check and a text observer supplement the existing branding checks. No screen text is replaced.
- Caption and speech cues stay together. Only named steps become office chapters. The wide minimum per cue is 5.5 seconds, with the existing reading and speech allowances if longer. The kit checks the 60–120 second range, 3–6 chapters, application errors and speech overruns. Failed office runs keep diagnostics and remove playable copies and subtitle files for that attempt's case and language.
- `run.js`, `reset.sh` and `catalog.js` select the snapshot, refuse office reset skips and carry shape and role into the results. The catalogue keeps the paths, questions and chapter starts. Phones keep the original snapshot, browser defaults, timing, tap marker and one chapter per step.
- `seed/seed.py` adds an opt-in office seed. `seed/README.md` and `README.md` cover preparation and recording. `test/office.js` adds offline checks. The four new case files are listed below. The two handover files are this report and [P5_OFFICE_NEEDS.md](P5_OFFICE_NEEDS.md).

## Practice data

Use the same Vietnam date for both snapshots and filming. The normal phone seed intentionally leaves a clock gap and routes Lan's request to Minh. Save that snapshot first. Run the office seed twice on the untouched working copy with `HV_OFFICE=1` and compare the two `HV SEED OK` summaries. Save it as `hv_office_seeded`. Each case and language restores its own baseline into `hv_demo` on the private engine at `127.0.0.1:5544`. The seed still refuses any other database.

Hoa Pham has only DEMO Sunrise Trading. The office copy adds the payroll officer role, read-only access to pay formulas, contract creation access and attendance lock permission to her HR and leave roles. Bao Do, An Vo and Vy Ho are invented reviewers without passwords. They cover payroll, HR and finance on the standard pay route. The practice hire route permits immediate creation. HR can decide the sick day in one step.

The seed reports officer and reviewer IDs, people, the run and three draft slips, the leave and approval, the week, 15 shifts and 30 clock pairs. It checks the boards as Hoa. The slips use the existing practice amounts. Lan, Minh and Mai each work five eight-hour days with a lunch break. Only the office copy withdraws the old phone request and splits Lan's matching imported workdays at lunch.

## Screen choices and result checks

| New file in `cases/` | Starting screen and reason | What must be true at the end |
|---|---|---|
| `office.run-a-pay-run.js` | Payroll → Runs at `/bizapp/action-pb_pay_hub`. The default board shows this month's draft, its headcount and the totals in the card's detail panel. | The same run has three people, balanced figures and 50,155,500 dong net. After **Submit for approval**, the board and a fresh read show it waiting with Bao Do. Hoa stops at the independent review. No payment is made. |
| `office.add-an-employee.js` | People → Employees → Add employee at `/bizapp/add-employee`. The guided form lets Hoa enter a name, role, team and pay, keep the other defaults, review and add. | The confirmation names Linh Vu and has no failed action. The returned IDs match one saved Sales employee in Vietnam and an open contract starting today at 18 million dong a month. |
| `office.approve-leave.js` | Workforce → Time Off → Approval queue at `/bizapp/action-pb_workforce`. The overview shows the date, balance and team before Hoa decides. | Lan Nguyen's one sick day on the third Thursday next month leaves the queue. The approval response and a fresh read of the same leave show final approval. |
| `office.close-the-time.js` | Workforce → Close at `/bizapp/action-pb_workforce`. The week picker, flags, totals, checklist and lock action are together. | The previous Monday through Sunday have 15 clean workdays, 120 regular hours, zero overtime or bonus hours and no flags. The action returns the same seven dates. A fresh read and all day chips show them locked, with every checklist item done. |

The screen sources were the pay hub and pay runs board, the new hire and guided studio templates and pay builder, the Workforce rail, the Time Off overview, the weekly close lens and the shared week picker. The cases use the signed-in officer's permissions for their final reads. No action is repeated to check its result.

## Selectors awaiting browser verification

Every selector below was traced in source only. Check uniqueness, visibility, clipping and accessible names in all three languages. The exact translated alternatives are in each case.

- **Shared.** Sign-in uses `#login`, `#password[type="password"]`, `form:has(#login) button.btn-primary[type="submit"]` and `.alert-danger` on failure. Check the redirect to `/bizapp`, the three action paths above, `body`, `.o_loading_indicator:visible`, `.o_blockUI:visible` and `[aria-busy="true"]:visible`. Workforce uses buttons inside `[data-coach="wf-tabs"]` named **Time Off** or **Close**.
- **Pay.** Check `.pbr-lane.l-draft`, `.pbr-lh-t`, `[data-coach="pk-card"]`, `[data-card]`, `.pbr-nm` with exact text matching Sunrise · YYYY-MM, `.pbr-pd` and `.pbr-card-main > .pbr-sub`. The dialog has the run name. Check `.pbr-steps3`, `.pbr-fig .f` containing **Gross** or **Deductions**, `.pbr-fig .net .full`, `.pbr-chk:not(.bad)` and the **Submit for approval** button. After submission check `.pbr-lane.l-approval_pending` with the same card ID, `[data-coach="pk-route"] .who` and absence of `.why`.
- **Hire.** Check `[data-coach="nh-step-who"]`, and the IDs beginning with `#pbnh-f-` for `name`, `date_start`, `payroll_country`, `department_id`, `job_id` and `job_title`. Check the **Sales** and **A new job title…** options, **Next: role and place**, **Next: contract and pay**, `[data-coach="nh-step-pay"] .pbpb-box--head input`, the **Permanent** radio and its checked state, and **Skip to the end**. Check the name and job/team rows under `[data-coach="nh-step-check"] .pbnh-check`, **Add Linh** at `[data-coach="nh-send"]`, then `.pbnh-done[role="status"]`, its `h1` and absence of `[role="alert"]`.
- **Leave.** Check `[data-coach="wf-leave-queue"]`, `.panel-h .ttl`, `.q-card` with exact **Lan Nguyen**, `.nm`, `.st`, `.tchip`, `.r2 .span`, `.dur`, `.ctx .cx.ok`, the `.ctx .cx` containing the translated team name, `.acts`, the **Approve** title and exact **Queue clear** text.
- **Close.** Check `.wfctx-weeklabel`, **Previous week**, `[data-coach="wf-close"]` with `.pbmc-title`, `.pbmc-chips`, `.pbmc-chip.is-open`, `.pbmc-pill--green` and `.pbmc-chip.is-locked`. Check `[data-coach="wf-close-flags"] .pbmc-empty`. Under `[data-coach="wf-close-handoff"]` check the first three `.pbmc-tot` rows and the first amount in `b`, the first two `.pbmc-chk` rows and the locks row by checklist key, **Lock week & send to payroll**, `[data-coach="wf-close-locked"] b` and `.pbmc-chk.is-done`.

## Translation gaps and product findings

- **Indonesian payroll.** The owning modules lack translations for Runs, Where it is, The money, Gross, Deductions, Net pay, Employer cost, Net per person, Gross − deductions = net. The figures add up., Open the full run, Submit for approval and With %s. Named controls and amounts in the Indonesian script keep the source labels where needed.
- **Indonesian Workforce.** The rail and weekly close sources lack local translations for Time Off, Close, Previous week, Close week %s, Nothing left to review, This week is clean., Payroll handoff, Regular hours, Overtime, Bonus hours, Est. gross, Overtime all decided, Corrections all decided, No exceptions open, %s day(s) unlocked, Every day locked, Lock week & send to payroll, Week locked and Reopen…. Check the actual loaded translations. Other modules translate Time Off as Cuti and Close as Tutup. Vietnamese Close can be Chốt kỳ in Workforce or Đóng in shared controls. The cases use the owning screen's wording.
- **Other language issues.** The language files cover the hire and queue controls used here. The queue prints ISO dates and a literal “d” after the duration. The close chips hard-code “open” and “locked” in their hover titles. Vietnamese “Tuần này sạch sẽ.” and “Tuần bị khóa” read awkwardly. Practice notes such as “Medical appointment” are entered data.
- **Possible misleading results.** In `pb_mission/static/src/xml/pb_close_lens.xml` the clean message depends on an empty displayed list. Filtering can hide flags. The case checks the whole week's count. In `pb_timeoff/static/src/js/pb_timeoff.js` the success notice says “Leave approved.” after one step, although `pb_timeoff/models/pb_timeoff.py` allows another step to remain. The case requires final approval. Neither issue was reproduced in a browser.
- **Check before filming.** In `pb_payruns/models/pb_payruns.py`, the board domain can include runs with neither live slips nor a company-specific scheme. Inspect the entire board for unrelated demo data. The hire form can warn about a missing pay scheme and still allow a hire. Check any warning against the practice setup. Report problems without hiding them or changing the product.

## Offline checks and handoff

JavaScript syntax, shell syntax, Python compilation, whitespace checks and the caption, error and office tests passed. The office test uses mocks and temporary files. It covers the phone default, desktop scale, cue and chapter separation, settling and timeout, practice scope, language recovery after failed navigation, stale file removal and catalogue output. All 47 captions and 17 chapter names have three language versions. The four case files passed the branding scan.

| Case | Cues | Chapters | Minimum seconds from captions and pacing, en / vi / id |
|---|---:|---:|---|
| Pay | 11 | 4 | 60.9 / 60.7 / 60.8 |
| Hire | 14 | 5 | 77.0 / 77.0 / 77.0 |
| Leave | 11 | 4 | 60.7 / 60.5 / 60.7 |
| Close | 11 | 4 | 61.2 / 60.8 / 61.2 |

These are lower bounds. Browser actions and measured speech can extend them. The orchestrator still needs to prepare both snapshots per [the seed guide](../../../tools/help-video/seed/README.md#back-office-snapshot), check Hoa's entry in the ignored login map and run the following from `tools/help-video` with the private practice app pinned to `hv_demo`.

```sh
node run.js office.run-a-pay-run --lang all
node run.js office.add-an-employee --lang all
node run.js office.approve-leave --lang all
node run.js office.close-the-time --lang all
node catalog.js
```

Review each recording, speech track, subtitle and chapter jump. Require all 12 results to pass with no unchecked steps. Confirm language restoration and run the existing phone approval and clock examples from their own snapshot on an eligible day. Return failures with the case, language, step and diagnostic text. No server, app, database, recorder, commit, push or deployment was used for this implementation.

## Run 2

The orchestrator confirmed two identical office seeds after the permission fix. English leave approval passed in 69 seconds and payroll passed in 78 seconds. Hiring stopped at step 13 and weekly close at step 10. Both supplied pictures show the welcome card and the field help tip. The earlier passes need fresh recordings too, since their checks did not detect those overlays.

### Welcome and help

Both choices live in browser storage. The **Later** button writes `pbLearnWelcomeAnswered=later` in `pb_learn/static/src/coach/first_login.js`. The **Got it** button writes `pb_learn.fieldHelpHint.<user ID>=1` in `field_info.js`. The coach passes the signed-in user's ID. The login date is only used to limit repeat offers before an answer. No server preference or tour completion record needs changing.

After verifying the practice session, `office.js` sets both choices on the practice origin before the task page's scripts run. It monitors the page from the first screen and remembers visible welcome cards, field help pop-ups, coach panels, spotlights and tours, even if they disappear before the next caption. `kit.js` checks at every step, before clicks and at the end. A visible overlay fails the recording. The normal launcher, help icons and inline screen controls stay in place. No CSS hides anything.

### Add employee

The disabled **Add Linh** button is explained by the missing custom field in step 6. The warning obscures the field's name in the supplied picture. The code contains no fixed field name for that warning. `pb_new_hire/models/studio_welcome.py` reads custom employee fields from Form Builder and filters by work country. The browser's `ownMissingOf` counts only supported, required fields other than checkboxes. A fresh company has no such built-in requirement. The product's own hire tests also account for required fields inherited from a base copy.

In the private office copy, `seed/seed.py` asks for the Vietnam fields visible to Hoa and prints **HV OFFICE step 6 required field** with each blocking field's actual key and label before making it optional through Form Builder. Capture that line on the first run. The setting is shared across companies within that disposable database. The field and existing answers stay intact. The phone snapshot stays unchanged. The seed reads the welcome step again as Hoa and fails if any blocking fields remain.

The seed now creates **Sunrise monthly pay**, an active Vietnam scheme in dong. Its nine components use the contract wage, the existing fixed practice allowances and deductions, and formulas for gross and take-home pay. Lan, Minh and Mai each get a dated scheme assignment. The draft run and its slips reference the same scheme. The seed checks all three assignments and the Sales hire's scheme choice. The case also requires the **Paid by** panel to show that scheme and reports the on-screen explanation if **Add Linh** is disabled.

### Weekly close

The screenshot shows an enabled lock button and a nested help icon. The pointer is still on the week label. The welcome card has no backdrop. The nested help control has its own accessible name, so the old exact button-name lookup could miss the action before any click. The picture alone cannot prove which event timed out. The case now uses `button[data-coach="wf-close-lock"]` inside the handoff panel, verifies the translated visible wording and enabled state, then clicks the action. It still requires all seven returned dates, the locked chips and a fresh read. Lan's waiting request remains in **Needs you**. The response wait now gives locator failures time to report their own cause.

### Checks and rerun

JavaScript syntax, Python compilation, whitespace and the office, caption and error tests passed offline. Mock checks covered both storage keys, origin and user scope, transient overlays, field selection and repeat runs, scheme reuse and the three-person net total of 50,155,500 dong. These checks did not use the application or database.

Start with the untouched phone baseline, prepare the office snapshot twice as described above and compare the two summaries. Keep the first field diagnostic. Rerun all four English cases before the translated runs. Check the entire frame for overlays, the pay scheme and payslip example, the saved hire and the seven locked dates. The new browser results and actual field label are still pending.

## Run 3

The orchestrator confirmed two identical office seeds. All four English cases stopped at the first screen with `lrn-hmoment first`. The welcome card was gone. The class in the failure identifies a separate first-visit card.

### When the two prompts appear

- **First visit.** In `pb_learn/static/src/coach/coach.js`, `_ground` schedules `_pickMoment` 900 ms after the resolved screen key changes. It checks the current screen. It needs a loaded guide and skips the check while a drawer, another card, a tour, the lesson map or the welcome card is open. Milestones and the dashboard month-end reminder take priority. If the screen key is absent from `pbLearnSeenScreens`, the coach immediately appends it to that JSON array in `localStorage` and displays `lrn-hmoment first`. **Later** closes the card. The visit was already saved when the card appeared. The list is shared across users and databases on the same browser origin. The server's `first_visit` log does not control this decision.
- **Field help.** In `pb_learn/static/src/coach/field_info.js`, `maybeHint` checks for a visible marked field after the help layer runs. If help is available and `hintDone()` is false, the dotted-label tip appears as `lrn-fh-hint`. **Got it** calls `dismissHint(true)` and writes the string `1` to `pb_learn.fieldHelpHint.<user ID>` in `localStorage`. Opening a field card also saves it. The ID comes from the signed-in user. This key is per user and origin, with no database suffix.

### Recording setup and checks

Run 2 installed the welcome and field-help choices after the unrecorded sign-in redirect. The redirect could read them first. The full navigation to the task page ran the preferences before the guide scripts, but the screen history was still missing.

`kit.js` now creates each wide browser context with the practice origin's welcome answer and screen history from `office.js` before sign-in. The list covers Home (`hub_home`, `dashboard`), Payroll (`hub_pay`, `payruns`), Add employee (`newhire`) and Workforce (`hub_workforce`, `wftoday`, `wftimeoff`, `wfclose`). This includes the entry screens before a tab is selected. After verifying Hoa's session, the kit installs her field-help choice before the fresh task document runs any scripts and on subsequent reloads. No extra click, seed change or phone change was needed. A visible help or tour overlay still fails the recording.

JavaScript syntax and the office, caption and error tests passed offline. `test/office.js` checks the stored choices, user and origin scope, reloads and detection of `lrn-hmoment first` even after it disappears. A separate offline check using the product's screen resolver, `_pickMoment` and `hintDone` confirmed all nine saved keys, a first visit and repeat visit to an unrelated screen, an unaffected month-end reminder and a second user's independent field-help state.

The orchestrator still needs to rerun all four English recordings from fresh copies of the successful office snapshot. This change requires no new seed while the practice dates remain current.

## Run 4

The orchestrator's English leave approval passed in 65 seconds and weekly close passed in 68 seconds. Payroll stopped at step 2 after 11 seconds. Add employee reached its confirmation and failed the last check after 93.547 seconds. I reviewed the failure log, both run summaries, all three payroll pictures and the hire picture.

### Payroll hover

The pictures show the pointer parked on **Draft** and the **Where it is** card covering the board. `pb_payruns/learn_manifest.py` marks the stage text (`.pbr-lh-t`) as a dotted help label. In `pb_learn/static/src/coach/field_info.js`, a real mouse move onto the text or an info icon starts a 320 ms timer. Moving away cancels it. **Got it** only dismisses the introductory hint. It has no effect on hover help.

`kit.js` now lets a case outline one element while pointing at another. `office.run-a-pay-run.js` outlines **Draft** and rests the pointer on the adjacent stage number, scoped to the expanded heading at `[data-coach="pk-steps"] .pbr-lh-row .pbr-lh-n`. The phone cases keep their existing targets. No CSS or help settings changed. Even a brief field card still fails the recording.

The first picture also shows a release announcement. The sign-in redirect can finish before the 1.5 second timer in `pb_tenancy/static/src/js/tenancy_service.js` fires. For wide recordings, `office.js` now saves the verified session's current release in `pb_tenancy.seen_release` on the practice origin before loading the task. It leaves other notices alone.

### Add employee

**The count of two was the number of alerts in the confirmation.** The previous zero-alert assertion stopped the check before either saved-record read. The picture shows **Linh Vu is added** and two amber messages. It gives no evidence of a duplicate employee or contract.

**Add Linh** calls `pb.new.hire.send` in `pb_new_hire/models/studio.py` once. The proposal returns the employee and contract IDs. In `create_ext.py` and `welcome_legs.py`, the follow-up actions run separately after creation. A failed follow-up leaves the hire in place. `step_check.js` filters `result.result.legs` for unsuccessful actions and `new_hire_studio.xml` renders one alert per action.

- **Contract letter.** The orchestrator confirmed that the PDF maker is missing on the recording Mac (`HV_NO_PDF_MAKER`). This local environment limitation explains the optional letter warning. The revised case demonstrates printing later and leaves PDF generation untested.
- **Welcome link.** The form left sign-in at **Not yet** and saved seven requests for Linh. With outstanding requests and no sign-in, `_leg_invite` in `pb_new_hire/models/invite.py` returns the no-link warning through the failure handler. The product's `test_v03d_none_and_nothing_asked` checks this exact outcome. No email is needed for this example.

`office.add-an-employee.js` now opens **Welcome and first day** in the step list, verifies **Not yet**, switches off **Prepare the contract letter** and clicks **Next: check and add**. These steps replace **Skip to the end**. The last caption explains how to set up sign-in later in **Access**. The check requires one matching employee without a sign-in and one linked contract, both with the IDs returned by **Add Linh**. It checks Sales, Vietnam, the start date, open status and the monthly wage. The requested details must be saved. Only the exact no-sign-in notice may appear, both in the response and on screen. Any extra, missing or different warning fails the case.

### Checks and next run

JavaScript syntax and the office, caption and error tests passed offline. `test/office.js` covers the pointer destination, transient field cards, release preference, expected invite notice, additional warnings and duplicate employees or contracts. Isolated checks of the product's hover and welcome code reproduced the timer and no-sign-in result. A mock hire in each language checked the new controls and notice against the translation files and called **Add** once. The revised hire has 17 captions and five chapters, with a 93.5 second minimum before speech and browser delays.

Rerun English payroll and hiring from fresh copies of the current office snapshot. No seed change is needed. Verify the pointer beside **Draft**, the absence of the release toast, the step 6 controls, the single explained notice and both saved records. Check the hire stays within 120 seconds.

## Run 5

The two English recordings passed their original checks but need replacing. Both show a release announcement at 3 seconds. In the original leave recording at 24 seconds, the dates break across lines and the decision buttons cover part of the request. At 36 seconds the balance and team details are clipped.

### Release announcement and pointer

`announceRelease` in `pb_tenancy/static/src/js/tenancy_service.js` runs 1.5 seconds after startup. It compares the current release with `pb_tenancy.seen_release` in the browser origin's `localStorage`. On a new release it saves that value and shows **See what's new** for up to 12 seconds. Hovering pauses the timer.

The Run 4 change already presets the release from the verified officer's session before the task page starts. `office.js` now reads it back before filming. The overlay check watches `.o_notification:has(.o_notification_buttons)` and remembers even a brief appearance. The shared notification template uses the same outer class for **Leave approved** and **7 days locked**. Those ordinary confirmations have no action buttons and remain visible.

For every wide case, `kit.js` starts the pointer on the left of the top bar and routes movement around the top-right notification area. It uses keyboard activation for controls inside that area. The phone pointer is unchanged.

### Product layout fault in Time Off

At **1280 × 720 CSS pixels**, **Workforce → Time Off → Overview → Approval queue** leaves too little space for Lan's request with **Filters** and **Needs you** open. Her name wraps, the two dates stack in fragments, **Waiting for approval** overlaps **Approve** and **Refuse**, and the balance is unreadable.

The layout responds to the viewport even when several panels share that width. The Workforce rail takes 80 px and the open approvals dock takes 268 px. In `pb_timeoff/static/src/scss/timeoff_holidays.scss`, `.pbto-cols.with-side` reserves another 300 px for **Next holidays** until the viewport reaches 1100 px. The shared filter layout takes 276 px plus a 16 px gap and switches to its narrow mode at 900 px. In `pb_timeoff/static/src/scss/pb_timeoff.scss`, the card body can shrink to zero while the date and status row stays on one flex line beside the actions. The card only wraps at a viewport width of 760 px or less. `timeoff_apply.scss` clips long balance text. The product needs to respond to the width available inside the queue. No product styles were changed.

### Recording changes

Before the first frame, `office.approve-leave.js` uses the queue's **Hide filters** button if it is expanded. It keeps the waiting-request filter selected. Once the layout settles, the case measures Lan's card. If it is still too narrow, wrapped, clipped or covered, the case activates the **Needs you** collapse arrow with Enter and measures again. It stops if the layout is still unreadable.

The case records the card width in CSS pixels at the dates, balance and **Approve** steps. Each check requires at least 420 px, both decision buttons, no intersection between either button and the status label, and readable fields. A failure stops the case before approval. The pointer rests on Lan's avatar while the outline marks the text, keeping the numbers visible.

The first caption in `office.close-the-time.js` now explains that Close opens on this week and the viewer should go back to last week. The previous-week action and all seven date checks remain in place.

### Checks and next run

JavaScript syntax and the office, caption and error tests passed offline. The tests cover transient notifications, normal confirmations, pointer movement, panel choices, the 420 px boundary, overlapping buttons, wrapped dates and clipped text. An isolated check of the product's announcement code kept the current release quiet and announced a newer one once. Mock leave cases in English, Vietnamese and Indonesian each passed the readable layout and stopped before approval on a simulated failure at any of the three checks.

The orchestrator still needs fresh recordings from the office snapshot. Check all four openings for the release toast, the three recorded leave widths and the full text of the request. Confirm the week change and the ordinary success messages remain visible. No new seed is needed while the practice dates stay current. The revised layout has not yet been measured in a running browser.

## Run 6

The orchestrator's English recordings passed for leave approval (63 seconds), adding an employee (99 seconds) and weekly close (65 seconds). Lan's request measured 696 CSS pixels at the dates, balance and approval checks. The recording Mac lacks the PDF maker (`HV_NO_PDF_MAKER`). The Run 4 entry now identifies the local cause.

Payroll stopped at step 11 after 69.4 seconds. After **Submit for approval**, the new board document had lost `window.hvCheckOverlay`. The same missing function broke the final overlay check. The old branding check could also treat a missing flag as a pass.

`kit.js` and `office.js` now register the wide pointer, click and selection pulses, overlay watcher and branding check through the browser context. The verified officer's preferences also use a context script before the task navigation. Each new top-level practice document gets the helpers before its scripts run. The watcher observes the document so it works before the body exists and after a body replacement. Checks start at the first task screen. The tab's `sessionStorage` retains the first overlay and any branding hit across reloads, navigation and history restores. Each recording gets a fresh context. The final branding check requires an explicit clean result.

Offline syntax, office, caption and error tests passed. The office tests simulate a clean board reload at step 11, transient hits before another navigation, a restored history entry, pointer events, unrelated origins and child frames. No payroll action was retried. The orchestrator still needs to verify the full English payroll recording through **Submit for approval**, Bao Do's review card and the final checks. No seed change is required.

## Run 7

The orchestrator passed leave approval in English and Vietnamese, adding an employee in all three languages and weekly close in English. I read the full failure log and checked both English and both Indonesian payroll pictures, plus the Vietnamese payroll and weekly close pictures.

### First submission

Both English payroll pictures show **A pay run went for approval** after the board reloads. The Vietnamese picture shows the same milestone. In `pb_learn/static/src/coach/coach.js`, the coach asks `learn.path.milestones()` for unseen milestones. In `pb_learn/models/learn_path.py`, the first visit records a baseline. A draft counts as a run, but only a run outside draft or cancelled counts as submitted. Submitting the practice run therefore makes `m_submitted` eligible for the first time.

**Fine, thanks** calls `ack_milestone('m_submitted')`. The product stores a `learn.event` with kind `milestone_seen` and detail `m_submitted` for the current user and company in that database. The office seed now calls that method as Hoa only if the event is missing, then checks that it can be read back. The run stays in draft. Other milestones, other users and the phone seed are unchanged. The recorder still fails on any milestone it sees.

### Pointer movement

The Vietnamese close picture shows the dot on the info icon beside **Giờ thông thường** and the corresponding help card. The previous step left it there long enough to trigger the card. The product checks real mouse moves over icons and over the text of dotted labels, including wrapped lines.

For every wide case and language, `office.js` measures the current icon and glossary boxes and uses text ranges for dotted labels. `kit.js` moves the dot around those areas and the upper-right notification stack. It prefers a clear part of the target, or parks beside a fully marked label while outlining it. The kit measures again before clicking and passes the safe position to the click so the browser cannot move back to the middle of an info icon. Off-camera queue setup uses the keyboard. Help stays enabled and the overlay checks remain active.

### Language and navigation

Both Indonesian payroll pictures show **GROSS**, **POTONGAN**, **NET PAY**, **BIAYA PEMBERI KERJA** and **Submit for approval**. The English-only probe did not reproduce the recorder's session. The recorder sets and verifies Hoa's language through her signed-in account before opening the task. In `web/static/src/core/l10n/translation.js`, a missing module translation can fall back to the shared browser translations. This explains the mix. Capitalisation comes from the stylesheet.

The Workforce rail in `pb_mission` uses the same buttons in all languages. Its internal keys are absent from the button markup. The shared Indonesian browser translations give **Cuti** and **Tutup** for **Time Off** and **Close**. Those two Indonesian failures occurred before filming, so these names are inferred from code. Each fresh office context now supplies Workforce's own remembered tab key in `localStorage` under `pbms.lens.v1`. The cases select `timeoff` or `close` and require the selected rail button and the corresponding queue or weekly close screen. They no longer need a particular button name.

The four cases use the current screen's wording for the recorded language and translated defaults for the other subtitle tracks. The week arrow, handoff totals, lock action, leave decision, payroll submission and hire navigation use control structure or screen anchors. The payroll panel keeps its figure keys internal. The case uses the order in `peekFigures`, checks the gross and deduction amounts against the practice run, and reads the captions from the figure labels. The Indonesian deduction caption now says **Potongan**. English labels still used where shown include **Runs**, **Gross**, **Net pay** and **Submit for approval**. Weekly close reads the selected tab, arrow title, handoff labels and lock wording at runtime, including any labels that remain in English.

I checked Vietnamese against the templates, translations and pictures. **Chốt kỳ** and **Nghỉ phép** are the Workforce choices. Shared controls can use **Đóng** for Close. The payroll labels include **Tổng thu nhập**, **Khấu trừ**, **Thực nhận** and **Gửi để phê duyệt**. The same selectors and live label reads apply in Vietnamese.

### Checks and next run

JavaScript syntax, Python compilation and the office, caption and error tests passed offline. The tests cover wrapped labels, moving icons, click positions, transient milestone and field overlays, and payroll with both Indonesian and English fallback labels. I exercised the product's milestone methods in isolation with a simulated event store. Two seed calls produced one acknowledgement, both before and after a baseline. Other users, companies and later milestones remained independent. I also checked the product's tab restoration and simulated all four case flows in all three languages.

**Rebuild the office snapshot** from the untouched phone baseline. Run the office seed twice and compare both summaries before saving the snapshot. The orchestrator still needs to record all twelve combinations and verify the actual tabs, captions, pointer paths, lock confirmation and Bao Do's review card after submission. The live checks remain outstanding. No app, database or recorder was used for this correction.

## Run 8

The orchestrator seeded the office copy twice with identical results. Leave approval and weekly close passed in English, Vietnamese and Indonesian. Adding an employee passed in Indonesian at 102.3 seconds. English took 138.9 seconds and Vietnamese took 150.5 seconds. Both passed the saved employee and contract checks. All three payroll recordings reached the final check without a help overlay.

### Why the payroll card named nobody

The English failure picture shows **stuck** and **Nobody holds "HR lead" for Sunrise monthly pay yet.** The published route was found. The missing assignment was on its second step.

- In `pb_payruns/models/approval_seed.py`, the default route starts with a company payroll check, then an area HR review, then a company finance decision. Bao Do already held the payroll role.
- In `pb_payruns/models/hr_payslip_run.py`, the draft's approval context now includes `scheme:<id>` for Sunrise monthly pay. The HR lead role in `pb_approval_config/data/roles.xml` has company fallback disabled. In `biz_approval_workflow/models/responsibility.py`, `resolve` drops the company key when a more specific scope is present. The original company-wide HR assignment had covered the run before it had a scheme.
- In `biz_approval_workflow/models/engine.py`, submission builds all included steps before activating the first one. A missing HR reviewer blocks the request at that point. In `pb_payruns/models/pb_payruns.py`, `_approval_chip_data` reads the acting users on open seats of the current step. No step had opened, so `route` in `static/src/js/payruns.js` displayed **With nobody yet**.

This was a gap in the office seed. It now assigns **An Vo** as HR lead for Sunrise monthly pay using the product's scheme key. Hoa's company-wide leave assignment stays in place. The route, independence rules and final recording check are unchanged.

The seed now runs the board's read-only `_screen_route_preview` as Hoa on the actual draft. It checks for a valid route, no blocking issue and the three active reviewers in order, **Bao Do → An Vo → Vy Ho**. It also checks that the run remains in draft with no approval request. No submission is needed.

### Hiring time

Delays accumulated across chapters while the Mac was busy. The last chapter began at 107.4 seconds in English, 118.9 in Vietnamese and 80.4 in Indonesian. The summaries do not isolate the cost of individual browser calls.

- The wide kit rechecks the live control and loading state after moving and before clicking. It reuses the 250 ms quiet period while the same control, position and request history remain unchanged. Movement, a new request or a loading indicator requires a fresh quiet period.
- Pointer movement now shares a small number of mouse events across the full path, including detours. A clear centre avoids a search for alternatives. The watcher skips style changes to the recorder dot alone. It still scans product changes, mixed updates, navigation and the explicit overlay checks.
- Wide clicks and selections use a 900 ms outline. The fixed half-second pause after each wide click is gone. The hire case waits for the letter switch to turn off. Wide typing uses 50 ms between characters. The next voice clip can be prepared during the preceding caption's remaining reading time.
- All 17 hire captions and five chapters remain. The reading and speech minimums, overrun check, **120-second limit** and phone timing are unchanged.

### Checks and next run

Offline JavaScript syntax, Python compilation, office, caption and error checks passed. With in-memory records and the default pay route, the product's resolver reproduced the missing HR lead. Applying the scheme assignment twice left one scheme row, preserved the company HR holder and returned Bao Do, An Vo and Vy Ho. The new check rejected a different first reviewer. The tests also cover changed controls, requests, loading indicators, pointer detours, mixed screen updates and long narration.

With a simulated clock and controls, all three hire cases reached the 93.534-second caption minimum with one **Add** action. This excludes actual speech and Mac delays. The 95–105 second target still needs a recording on a normally loaded Mac.

Start from the untouched phone baseline. Run the office seed twice and compare the summaries before saving the office snapshot. Rerun the twelve recordings because the wide timing changes are shared. Verify **With Bao Do** and the saved pending state, hire durations and the letter switch, and the existing overlay and readability checks. No app, recorder or database was used for these offline checks.

## Product findings from the review

These findings are from the three language reviews and the product code. No product files were changed.

- **Leave queue.** Dates appear in ISO form, for example **2027-01-21**. The duration **1 d** becomes **1 h** in Indonesian, which can read as one hour for a full day. The **Approved this month** tab is cut off. Approve and refuse are icons only.
- **Close week.** The side panel says **No reports** and **Approvals arrive here when someone reports to you** above an approval that is already waiting. The sticky summary bar cuts off the top of both columns. **Approve as…** is clipped. The Vietnamese wording needs review for **Cú đấm thiếu** (missing punch), **khả năng chịu đựng** (tolerance), **Sửa chữa tất cả đã được quyết định**, **7 ngày đã được mở khóa** and **Tuần này sạch sẽ**. The menu says **Chốt kỳ** while the heading says **Đóng tuần**.
- **Add employee.** The same flow uses three date styles. Pay line names and **Shuttle route / Uniform size** remain in English. The review includes **no clocking · late rule: Worker**. After Linh is added the progress count still says **5 of 7 steps**.
- **Pay runs.** Stage labels overlap to the point of being unreadable. **Attendance te…** is cut off. The board says **1 pay runs**. Indonesian **Pada Bao Do** should convey **Menunggu Bao Do**. Both the close-week and pay-run screens are almost entirely in English in an Indonesian session.
- **All four screens.** The floating **Ask PayAI** button covers text and buttons.

### Why submitting reloads the whole workspace

The English recording shows **Opening your workspace** during the second half of the submit caption. This is a full page reload. In `pb_payruns/static/src/js/payruns.js`, `advance` closes the drawer and `_run` executes the action returned by `action_approval_submit`. The success notification in `pb_payruns/models/hr_payslip_run.py` specifies a second action tagged `reload`. In `web/static/src/webclient/actions/client_actions.js` the notification returns that next action and the reload handler asks the router to reload. In `web/static/src/core/browser/router.js` this calls `browser.location.reload()`. The board also calls its own `reloadAll()`. The full workspace restart is a product finding.

### Why the two cost figures differ

**₫19,030,000 is the full monthly cost for one practice employee. ₫0 is the amount of extra employer charges across this run.** Both values follow their calculations, but the labels can suggest that they measure the same thing.

- Add employee shows **Cost to the company**. In `pb_pay_builder/static/src/js/pay_builder.js` that is the `cost` total. In `pb_pay_builder/models/builder.py` it equals gross pay plus employer charges. The practice lines in `tools/help-video/seed/seed.py` give ₫18,000,000 basic pay, ₫730,000 lunch and ₫300,000 phone. There are no extra employer charges.
- The board shows **Employer cost**. In `pb_payruns/models/hr_payslip_run.py` the run totals count employer-only lines under `ERCOST` and default to zero when there are none. `pb_payruns/models/pb_payruns.py` passes that total to `peekFigures` in `pb_payruns/static/src/js/payruns.js`. Gross wages are a separate figure. The three practice payslips total ₫57,090,000 gross and the same amount in full company cost. The ₫0 figure would be wrong as a description of that full cost.

## Review fix round

All twelve recordings passed the earlier automated checks. The frame reviews found that a click could replace the screen while its caption was still playing. In the Indonesian payroll recording the name occupied only the left end of the clickable row. The pointer landed on the empty part. The hire review showed the breadcrumb disappearing and a blank band at the bottom.

### Timing, pointer and checks

- `tools/help-video/kit.js`, `office.js` and the new `office-cue.js` wait for the next target and a settled screen before starting its caption. The pointer moves to the control or beside the explanation. The recorder lets hover movement finish, including the pay card's two-pixel lift, and keeps the orange outline around the target for reading. It shows the press on the original control and releases at the caption end. Selection changes at the end too.
- Each wide caption now has a numbered check at **35% and 85%** of its own duration. The checks cover every outlined target, including paired items. A missing, covered, clipped or detached target, a missing or misplaced orange border, or a missed sample fails the recording. Hire steps also check the top bar at **y = 0** and the sticky breadcrumb at the top of the studio. Saved-result checks remain separate.
- `captions.js` and `voice.js` respect explicit caption ends. Loading and scrolling remain visible between captions without extending speech slots. WebVTT escapes the lock button's ampersand once. Hire uses a five-second reading floor to allow for transitions. The other office cases keep 5.5 seconds. The longest enabled subtitle, speech plus 400 ms, the 120-second ceiling, overlay checks and phone timing still apply.

### Changes to the four cases

- **Add employee.** Only the studio's own scroll area moves. The wage field releases focus without tabbing to another field. The recorder waits for toasts to clear before starting a caption. It keeps each Next button, the letter switch and label, and **Add Linh** visible through the instruction. It checks deferred sign-in and the switched-off letter, outlines both review rows together and uses the requested approval, Vietnamese access and Indonesian sign-in wording.
- **Run a pay run.** The dates, headcount, run name and reviewer use the rendered text bounds. The click lands on the name. Indonesian uses **pay run** as shown. The shared practice snapshot needs last week open for weekly close, so the case explains that hours can still change when the board shows open weeks. With that warning, submit is caption 11 and the reviewer is caption 12. Without it they remain 10 and 11. There is no added delay on the loader. The recorder waits for a new document and the same run in the pending lane, with **Bao Do** visible and outlined before the final caption begins. It still checks the actual reviewer and three balanced payslips.
- **Close the time.** The first caption points to **Chốt kỳ** in Vietnamese, then the arrow moves back one week. The next caption waits for the response, matching week number and all seven rendered day labels. It points to **Đóng tuần** and the days. The remaining captions cover **Fix those first.**, 120 regular hours, separate outlines for overtime and bonus, **Làm thêm giờ**, and the unlocked count alongside the dates.
- **Approve leave.** Each explanation highlights its own part of Lan's request. In all three languages the instruction points to the green tick and the recorder outlines the button before pressing it.

### Verification

The offline suites in `tools/help-video/test/office.js`, `test/captions.js` and `test/errors.js` passed. They exercise both sample times, late samples, covered controls, lost outlines, hover movement, the hire header and scroll area, toast timing, stale week contents, payroll with and without warnings, the new-document wait, caption gaps, speech overruns and ampersand escaping.

With simulated controls, each language produced 17 hire captions in five chapters and one Add action. The caption minimums were 86.7 seconds in English, 86.5 in Vietnamese and 85.9 in Indonesian. Actual speech, typing, loading and transitions add time.

The existing recordings were used for diagnosis. The updated recordings still need the orchestrator's twelve runs from the date-correct practice snapshot and a frame review. In particular, check the hire header and switch label, the actual week chip titles, the payroll name and submit pulse, and the outlined reviewer after reload in each language. No app, recorder or database was used in this fix round. The seed and product were left unchanged.

## Shorter office recordings after the review run

Nine recordings passed. All three hire runs passed the 17 target checks and saved-result checks but took 149.3 seconds in English, 127.4 in Vietnamese and 130.0 in Indonesian. The Mac was under load. The 120-second limit is unchanged.

| Case | Captions before → now | Chapters now | Changes |
|---|---|---|---|
| Add an employee | 17 → 13 | 5 | The first day shares the button instruction. Country and contract type are checked silently. The last caption outlines both the confirmation and the no-sign-in notice. |
| Approve leave | 11 → 10 | 4 | The instruction to approve only Lan's request now points straight to the green tick on her row. |
| Close the time | 11 → 10 | 4 | The clean-week message and the summary that nothing needs review appear together. |
| Run a pay run | 12 → 10 | 4 | Gross and deductions share one caption. The full net amount and the balance check share another. The attendance warning still has its own caption when present. Without it there are nine captions. |

The hire case still enters the name, team, job and wage, checks the review rows, and presses **Add Linh** once. The letter switch needs its own click because the final checks require both letter and sign-in to be deferred. The three Next buttons, the welcome step, the switch and Add still have their own caption and outline before each click. The recorder checks all targets at 35% and 85%, including both items in a paired explanation. The approval, saved records, follow-up actions, locked dates and payroll figures are still checked.

The hire captions now need 65 seconds at the minimum reading speed in each language, down from about 86 seconds. In `office-cue.js`, a fast session gives the viewer more reading time as it goes, aiming for 95 seconds over the 13 hire captions and at least 60 seconds over the shortest other case. Typing, loading and settling count toward that pace. A slow screen uses up the extra time first. Speech plus 400 ms and the full subtitle reading time still take priority.

### Offline checks

- The final hire screenshots show the name and sign-in notice together in all three languages. In the existing recordings, the two payroll pairs and the two weekly close messages also fit on screen together in each language.
- The office, caption and error suites passed. The office tests now run the shortened cases against simulated controls and check the button targets, paired explanations, saved results, caption counts and timing on fast and slow screens.
- A simulated clock with 1.1 or 1.65 seconds between captions and extra time for typing and transitions gave about 97 seconds for hire, 68–73 for leave, 68–74 for weekly close and 72–77 for payroll. These estimates use the subtitle lengths. Actual voice lengths, browser response times and the final checks need the orchestrator's twelve recordings. No recording, seed, product file or database was changed.
