# Round 7 — Back-office fixes

All 23 items are fixed in the working tree based on `59f011484`. **FIXED** means the change is in the code. The practice upgrade, browser checks, application tests and recordings are still open. No commits, pushes, deployments, database changes or service actions were made.

## Changes by item

Paths are relative to the repository. The next table lists the matching language files and manifest changes.

| Item | Result | Change and files |
| --- | --- | --- |
| B7-1 | FIXED | **Needs you** and **Approval inbox** show the requested leave date or range, part of day when applicable, and duration. The employee appears once. A different employee’s name stays visible when someone submits on their behalf. See `pb_timeoff/models/hr_leave_approval.py`, `pb_approval_config/models/inbox_facade.py` and `pb_mission/static/src/xml/pb_dock.xml`. |
| B7-2 | FIXED | The same cards show the reader’s weekday and month, with a separate 24-hour sent time in the reader’s time zone. The hover text uses that time too. See `pb_approval_config/models/inbox_facade.py` and `pb_mission/static/src/xml/pb_dock.xml`. |
| B7-3 | FIXED | The manager sees **Waiting for approval**, the standard manager and finance roles, and the decision note in the page language. The list, amount and total use the request currency and the same money formatter as the employee page. Custom step names stay intact. The merged employee page already uses **Your manager**. See `pb_approval_config/models/inbox_facade.py`, `pb_approval_config/static/src/xml/inbox.xml`, `pb_me_expense/models/expense_claim.py`, `pb_me_team/models/pb_me_team.py` and `pb_me_team/views/portal_templates.xml`. |
| B7-4 | FIXED | Older requests use the current translated leave type. Standard leave names have a fallback if the type has no translation. The manager list drops the duplicate sender and shows amounts such as **250.000 ₫**. See the B7-3 files and `pb_timeoff/models/hr_leave_approval.py`. |
| B7-5 | FIXED | Home counts payslips and people separately. For three people and one extra payslip it shows **4 payslips prepared for 3 people**. Progress and missing bank account totals count each person once across runs. See `pb_dashboard/models/home_data.py`, `pb_dashboard/static/src/js/pb_dashboard.js` and `pb_dashboard/tests/test_home_data.py`. |
| B7-6 | FIXED | At 560 px and below, the wizard stacks the dates and run choices. The scheme, controls and footer can wrap within the card. See `pb_payrun_wizard/static/src/scss/payrun_wizard.scss`. |
| B7-7 | FIXED | Translated the existing-run dialog title, buttons and busy text. Clarified which run will be replaced and that other schemes are unaffected. The confirmation is still required. See `pb_payrun_wizard/static/src/js/payrun_wizard.js` and its language files. |
| B7-8 | FIXED | The wizard uses **chế độ lương** consistently across the picker, scope, run choices, help and messages. See `pb_payrun_wizard/learn_manifest.py` and `pb_payrun_wizard/i18n/vi_VN.po`. |
| B7-9 | FIXED | The summary uses local number separators, translated units and a single translated count sentence. Examples are **thực nhận ₫50,2 triệu** and **Đã tính 3 trên 3 phiếu lương**. See `pb_payrun_wizard/static/src/js/payrun_wizard.js` and `pb_payrun_wizard/static/src/xml/payrun_wizard.xml`. |
| B7-10 | FIXED | Suggested extra-run names and the week in the approval warning use the reader’s date format. Existing saved run names stay unchanged. See `pb_payrun_wizard/static/src/js/payrun_wizard.js` and `pb_timesheet_approval/models/timesheet_packet.py`. |
| B7-11 | FIXED | The review note explains that unapproved weeks are advisory when submission is allowed. The closing button reads **Mở đợt lương**. See the language files in `pb_timesheet_approval/i18n` and `pb_payrun_wizard/i18n`. |
| B7-12 | FIXED | The drawer uses the reader’s thousands separator for the full figure and keeps the currency symbol and code. See `pb_payruns/static/src/js/payruns.js` and the recorder case below. |
| B7-13 | FIXED | **Fix** passes both the employee and flagged day to the existing time editor in Exceptions. Both screens use the actual shift end, including overnight shifts, and check for clock times and leave. A stale pending status no longer hides a finished shift. Completed shifts are included, while cancellation stays limited to published shifts. See `pb_mission/static/src/js/pb_close_lens.js`, `pb_time_hub/static/src/js/time_hub.js`, `pb_close/models/close.py` and `pb_attendance_flow/models/{attendance_cockpit,attendance_day_actions,attendance_exception}.py`. |
| B7-14 | FIXED | The same day filter works in Vietnamese. Step labels wrap. The counters and empty state use **ngoại lệ đang mở**, **lượt nhập trong tháng này** and **Không còn gì cần xử lý**. See B7-13, `pb_time_hub/static/src/scss/time_hub.scss` and the language files in `pb_attendance_flow/i18n`. |
| B7-15 | FIXED | Weekly close uses the shared number formatter for hours, signed differences and estimated gross pay. See `pb_mission/static/src/js/pb_close_lens.js`. |
| B7-16 | FIXED | The late-minutes note uses **chế độ lương** and explains when minutes are for information only. See `pb_time_pay/i18n/vi_VN.po` and `pb_time_pay/i18n/id_ID.po`. |
| B7-17 | FIXED | The contract picker supplies translations for 17 standard types when missing. Suggestions use the original category and country so switching language keeps the same choice. See `pb_new_hire/models/studio_welcome.py`. |
| B7-18 | FIXED | The probation tile supplies translations for the five standard rules. Company wording and existing translations remain in place. See `pb_new_hire/models/studio.py`. |
| B7-19 | FIXED | The trip type refreshes when the reader changes language. The Indonesian detail shows **Domestik** or **Internasional** using the saved trip classification. See `pb_business_trip/models/pb_business_trip.py` and `pb_business_trip/i18n/id_ID.po`. |
| B7-20 | FIXED | **Approve as-is** puts the explanation on a new line after the flagged item. See `pb_mission/static/src/xml/pb_close_lens.xml`. |
| B7-21 | FIXED | The pay run checklist omits the hover attribute when there is no message. Real guidance still appears. See `pb_payruns/static/src/xml/payruns.xml`. |
| B7-22 | FIXED | The same shared checklist removes the empty tooltip on **Sẵn sàng gửi duyệt** in Vietnamese. See `pb_payruns/static/src/xml/payruns.xml`. |
| B7-23 | FIXED | The panel builds the request type and dates in the reader’s language when opened. It uses leave dates, overtime dates and hours, trip dates and destination, the correction day or the timesheet week. Saved approval history stays unchanged. See B7-1 to B7-4 plus `pb_hr_workforce/models/overtime_request_approval.py`, `pb_business_trip/models/pb_business_trip_approval.py`, `pb_attendance_flow/models/attendance_correction_approval.py` and `pb_timesheet_approval/models/timesheet_packet.py`. |

## Module versions and translations

Each version changed in the module’s `__manifest__.py`. Language files below are relative to that module’s `i18n/` folder.

| Module | Previous version | New version | Language files changed |
| --- | --- | --- | --- |
| `pb_approval_config` | 19.0.1.18.4 | 19.0.1.18.5 | `id_ID.po`, `pb_approval_config.pot`, `vi_VN.po` |
| `pb_attendance_flow` | 19.0.1.10.4 | 19.0.1.10.5 | `id_ID.po`, `vi_VN.po` |
| `pb_business_trip` | 19.0.1.7.0 | 19.0.1.7.1 | `id_ID.po` |
| `pb_close` | 19.0.1.4.3 | 19.0.1.4.4 | — |
| `pb_dashboard` | 19.0.2.3.5 | 19.0.2.3.6 | `id_ID.po`, `pb_dashboard.pot`, `vi_VN.po` |
| `pb_hr_workforce` | 19.0.4.27.3 | 19.0.4.27.4 | `id_ID.po`, `vi_VN.po` |
| `pb_me_expense` | 19.0.1.2.5 | 19.0.1.2.6 | `id_ID.po` |
| `pb_me_team` | 19.0.1.2.10 | 19.0.1.2.11 | `id_ID.po`, `vi_VN.po` |
| `pb_mission` | 19.0.1.14.10 | 19.0.1.14.11 | `id_ID.po`, `vi_VN.po` |
| `pb_new_hire` | 19.0.1.10.11 | 19.0.1.10.12 | `id_ID.po`, `pb_new_hire.pot`, `vi_VN.po` |
| `pb_payrun_wizard` | 19.0.1.49.4 | 19.0.1.49.5 | `id_ID.po`, `vi_VN.po` |
| `pb_payruns` | 19.0.3.6.7 | 19.0.3.6.8 | — |
| `pb_time_hub` | 19.0.1.12.1 | 19.0.1.12.2 | — |
| `pb_time_pay` | 19.0.1.2.4 | 19.0.1.2.5 | `id_ID.po`, `vi_VN.po` |
| `pb_timeoff` | 19.0.1.28.1 | 19.0.1.28.2 | `id_ID.po`, `vi_VN.po` |
| `pb_timesheet_approval` | 19.0.1.1.2 | 19.0.1.1.3 | `id_ID.po`, `vi_VN.po` |

**Migrations added — none.** The changed translations apply to code and screen text. No stored translation entries changed. The new hire and leave screens use translated defaults only when the name still matches the standard English text and there is no different local translation. No upgrade step rewrites saved names, routes or approval records.

## Recording

Only `tools/help-video/cases/office.run-a-pay-run.js` changed. It now checks the full net amount including separators, symbol and currency code. It expects **₫50,155,500 VND** in English and **₫50.155.500 VND** in Vietnamese and Indonesian. The old check discarded all punctuation. No other matching assertions or captions needed changes.

## Offline checks

All of the following passed.

| Check | Result |
| --- | --- |
| New `tools/tests/test_backoffice_review.py` | 12 tests covering approval words, dates, durations, time zone, currency, shift cutoffs and leave, hiring defaults, trip types, wizard wording and layout rules. |
| New `tools/tests/backoffice_review.test.mjs` | 5 tests covering local numbers and dates, the existing-run dialog, payroll totals, the employee and day passed across New Year, and missing tooltips. |
| `tools/tests/test_employee_screen_review.py` and `tests/test_screen_terms.py` in `pb_mission`, `pb_close` and `pb_ess_workforce` | 36 tests passed. |
| `pb_mission/tests/weekly_close.test.mjs` and `pb_mission/tests/approval_dock.test.mjs` | 6 tests passed. |
| `pb_payruns/tests/js/board.test.mjs` and `pb_new_hire/tests/js/studio_display.test.mjs` | 74 and 12 assertions passed respectively. |
| File checks | Python compilation, XML parsing, JavaScript syntax, stylesheet brace balance, translation file and placeholder checks, patch versions and `git diff --check` passed. |

## Still to verify on the practice copy

- Upgrade the 16 modules and run their application tests, including the extended `pb_dashboard/tests/test_home_data.py`. The database query for overlapping runs and missing bank accounts has not run here.
- Check old and new requests across English, Vietnamese and Indonesian accounts, including different sender and reader languages. Confirm the same dates, correct roles and money on the panel, inbox and manager pages. Check the company’s own contract and probation labels.
- Open **Fix** on a finished shift in the week spanning New Year. Enter the missing time and confirm that both screens clear the same item. Check overnight and leave-covered shifts.
- Build the stylesheets and check the wizard at 390 × 844, step labels at 1280 px and the board and drawer at both widths. Check the dialog, hover text and the wizard through the review step. No browser measurements or visual checks ran here.
- Rerun the recordings in all three languages. No recording ran here.

## Round 8

All four follow-ups are fixed locally on top of `640939471`. The four new tests in `tools/tests/test_backoffice_review.py` reproduced the faults before the fixes and passed afterwards.

| Item | Change and files | Focused check | Still to verify on the practice copy |
| --- | --- | --- | --- |
| R8-1 — FIXED | In `pb_approval_config/models/inbox_facade.py`, **Needs you** skips a count that repeats the name in the heading. This covers trips, clock fixes and other requests that use the same approval rule. | `test_dock_skips_the_employee_name_returned_as_a_count` checks the name appears once and that a real duration stays visible. | Open trip and clock-fix cards in English, Vietnamese and Indonesian. |
| R8-2 — FIXED | Restored the Python reference for **Employee** in `pb_new_hire/i18n/pb_new_hire.pot`. The existing translations **Nhân viên** and **Karyawan** now survive the template merge. | `test_employee_contract_type_survives_the_translation_template_merge` checks both languages. A separate offline run of the picker found all 17 standard types translated in each language. | Check the step 3 list after the upgrade with the installed languages. |
| R8-3 — FIXED | In `pb_timeoff/models/hr_leave_approval.py` and `pb_approval_config/models/inbox_facade.py`, a morning or afternoon title already gives the duration. The panel and queue leave the extra count blank. A half-day without a specified period still shows its duration. | `test_half_day_is_in_the_title_only_on_the_dock_and_inbox` covers both halves in all three languages. Updated the application test in `pb_timeoff/tests/test_wdgap_qf3_withdraw.py` to check the title and count together. | Run the application test and check both the panel and leave queue with morning and afternoon requests. |
| R8-4 — FIXED | In `pb_new_hire/learn_manifest.py`, the name and two email examples now contain only the sample value. The guide supplies the label. | `test_new_hire_examples_leave_the_prefix_to_the_guide` checks the three fields in all three languages. The guide renderer showed **Ví dụ:** once in Vietnamese and **Example:** once in English and Indonesian. Indonesian uses the guide’s existing English fallback. | Focus the three fields in Add employee and check the help line on screen. |

### Module versions

Each module’s `__manifest__.py` received a patch increase. No stored data or translations need a migration. No recording assertion or caption needed an edit.

| Module | Previous | New |
| --- | --- | --- |
| `pb_approval_config` | 19.0.1.18.5 | 19.0.1.18.6 |
| `pb_new_hire` | 19.0.1.10.12 | 19.0.1.10.13 |
| `pb_timeoff` | 19.0.1.28.2 | 19.0.1.28.3 |

### Verification

Passed 52 offline Python tests, 11 JavaScript tests, 12 hiring display checks and 221 field help checks. Python compilation, translation format checks, guide checks, version checks and `git diff --check` also passed.

No application upgrade, database tests, browser walkthrough or recording ran here. No commits, pushes or deployments were made.

## Round 8b

**FIXED — Weekly Close keeps a missing punch open while leave awaits a decision.** Round 7 passed waiting leave to the same check on both screens. This hid the row that should have held the week open.

- In `pb_close/models/close.py`, `_classify` now reads only approved leave. A finished shift with no clock times stays on Weekly Close as `missing_punch` for both `confirm` and `validate1`. An unfinished shift stays off the list. Approved full days or approved parts covering the shift clear the flag.
- The only other caller of `_missing_punch_due` is `_get_exceptions` in `pb_attendance_flow/models/attendance_exception.py`. It still hides the item while leave covering the shift awaits a decision. The shared check and `pb_attendance_flow/tests/test_day_actions.py` are unchanged.
- Bumped `pb_close/__manifest__.py` from `19.0.1.4.4` to `19.0.1.4.5`. No screen text or stored data changed.

The new offline test `test_waiting_leave_holds_weekly_close_but_hides_the_exception` in `tools/tests/test_backoffice_review.py` reproduced the missing row before the fix. It now passes with both screens reading the same shift. It covers both waiting states, leave covering just the shift, approved whole days, two approved halves, one uncovered half, refused leave and unfinished shifts.

All 21 offline Python tests and 10 JavaScript tests run for this follow-up passed. Python compilation and `git diff --check` passed. The application test `TestDayActions.test_23_waiting_leave_filed_elsewhere_and_undo_after_an_approver` still needs the practice-copy rerun. No database, service, commit, push or deployment was involved.
