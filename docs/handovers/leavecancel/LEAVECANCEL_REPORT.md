# Cancel or shorten approved leave

This follow-up updates `pb_timeoff` to **19.0.1.29.1** and `pb_me_portal` to **19.0.3.13.1**. The owner verified both actions, balances, approval state, the 390 px view and the feature’s server tests on the earlier practice copy at `3bee6bea5`. These fixes are local and uncommitted. Repeat the upgrade, server tests and browser checks on a practice copy.

## Where to find it

In **Workforce → Time Off**, open a person and look under **Requests**. Choose **Cancel leave** to take back the entire booking, or **Change dates** to keep a shorter part. Opening a booking from **Leave calendar** brings that request to the top, even if it is older than the latest six. The same actions appear on approved cards in **Overview** and under **Fix this → Open the request** for a holiday that is blocked.

The officer sees the old and new amounts and the effect on the balance before saving. For example, keeping three of five working days can return two days. The officer must enter a reason of up to 250 characters. For leave that allows half days or hours, the form also offers those choices. Moving or extending leave needs a new request.

A shorter request stays approved. A cancelled request shows **Cancelled**. The calendar and balances reload. The person’s record and **Leave records → Every entry** show the change, officer, local date and time, and reason. The original booking supplies the balance amount. The history line adds no second credit. The original approval decisions stay in place.

**Change dates** is hidden when there is no shorter booking to keep, including a single whole day on a whole-day kind. **Cancel leave** stays available. Dates follow the person drawer in the reader’s language, including the preview, history, email and bell. Saving closes the dialog before the shared confirmation appears.

## How to check the employee message

The email uses the existing leave template queue. It goes directly to the work address, falling back to the account or work contact. The parent message belongs to the **leave request**, so searching for a message attached to the employee or addressed to a partner can miss it. The bell has its own table. It requires an active employee with an active linked account and company alerts enabled. The alert omits the reason.

After upgrading both modules, make a new change. The save checks each row independently and records its ID. A warning stays visible if either check fails. A closed mail port can prevent delivery, but the queue does not connect to that port when saving.

Run this read-only query on the practice copy. Replace `123` with the leave request ID. Each change has its own row, newest first.

```sql
SELECT c.id AS change_id, c.create_date, c.leave_id,
       m.id AS mail_id, m.state AS mail_state, m.email_to,
       msg.id AS message_id, msg.model, msg.res_id, msg.subject,
       a.id AS alert_id, a.user_id, a.kind, a.read_at
FROM pb_leave_change c
LEFT JOIN mail_mail m ON m.id = c.mail_id
LEFT JOIN mail_message msg ON msg.id = m.mail_message_id
LEFT JOIN pb_me_alert a ON a.id = c.alert_id
WHERE c.leave_id = 123
ORDER BY c.id DESC;
```

Expect `outgoing` before a delivery attempt, `hr.leave` and the request ID on the parent message, and `leave_cancel` or `leave_trim` for the employee’s bell. A phone subscription is optional. The links are only recorded for new saves. For the original practice copy, use the following lookups. The bell key identifies the exact change. Match the email by request, recipient, subject and time.

```sql
SELECT c.id AS change_id, c.create_date, a.id AS alert_id, a.kind, a.user_id
FROM pb_leave_change c
LEFT JOIN pb_me_alert a ON a.key = 'leave-change:' || c.id::text
WHERE c.leave_id = 123 ORDER BY c.id DESC;

SELECT m.id AS mail_id, m.state, m.email_to, msg.id AS message_id, msg.date, msg.subject
FROM mail_message msg
LEFT JOIN mail_mail m ON m.mail_message_id = msg.id
WHERE msg.model = 'hr.leave' AND msg.res_id = 123 ORDER BY msg.id DESC;
```

## Access and checks

The server checks access for the buttons, preview and save. The user must have the existing Time Off officer access, be able to read and update this request, and pass the company and own-balance rules. A manager title or payroll access alone gives no new rights. Requests still on an open approval route cannot use these actions. **Refuse** is for waiting requests.

The preview runs the normal change and rolls it back. Saving checks the original booking and preview again, then uses the existing cancellation or date update on the same request. A changed balance or booking requires a fresh review. The existing rules calculate the balance, including extra hours and scheduled next-year leave.

Only dates losing time are checked. Removing part of a day counts. A retained day can stay locked. The checks use Weekly Close, waiting or approved timesheet weeks, and validated work entries linked to the leave where those features are installed. For hourly leave after midnight the check also covers an overlapping shift that started the previous day. The refusal names the dates and asks the officer to reopen the week or day, or contact payroll.

**Pay coverage is limited by the saved evidence.** The check looks for the same employee, company and approved leave ID in the saved inputs of a finished payslip or pay run. It uses the daily leave hours when present. If that request is linked but daily detail is missing, it protects the overlapping dates. Unreadable saved pay details stop the change for review. Imported pay and time-clock totals without a request link cannot reliably show which leave was used. A matching pay period alone does not block a change.

## Changed files across both rounds

Paths are grouped by folder. Both modules also changed `__manifest__.py`, `i18n/vi_VN.po` and `i18n/id_ID.po`.

| Folder | Files |
| --- | --- |
| `pb_timeoff/models` | `__init__.py`, `leave_change.py`, `leave_change_rules.py`, `leave_messages.py`, `pb_timeoff.py`, `holiday_blockers.py`, `rize_policy.py`, `timeoff_records.py`, `timeoff_tabs.py` |
| `pb_timeoff/data` | `mail_template.xml` |
| `pb_timeoff/static/src/js` | `leave_change.js`, `leave_month.js`, `pb_timeoff.js`, `timeoff_calendar.js`, `timeoff_fix.js`, `timeoff_records.js`, `timeoff_tabs.js` |
| `pb_timeoff/static/src/xml` | `leave_change.xml`, `pb_timeoff.xml`, `timeoff_fix.xml`, `timeoff_records.xml`, `timeoff_tabs.xml` |
| `pb_timeoff/static/src/scss` | `pb_timeoff.scss`, `timeoff_fix.scss` |
| `pb_timeoff/tests` | `__init__.py`, `approval_queue.test.mjs`, `leave_change.test.mjs`, `leave_change_offline.py`, `test_leave_change.py`, `test_leave_approval.py`, `test_timeoff2_p7.py` |
| `pb_me_portal/models` | `alert_scan.py`, `alerts.py` |
| `docs/handovers/leavecancel` | `LEAVECANCEL_REPORT.md` |

## Repeat the offline checks

Run from the repository root with Node, Python with `polib`, and GNU gettext available.

```sh
python3 pb_timeoff/tests/leave_change_offline.py -v
node --test pb_timeoff/tests/*.test.mjs pb_me_portal/tests/*.test.cjs
for f in pb_timeoff/i18n/*.po pb_me_portal/i18n/*.po; do
    msgfmt --check -o /dev/null "$f" || exit 1
done
git diff --check
```

All 6 offline Python checks and 18 JavaScript tests passed. The Python checks run the original white-label test unchanged. The tests cover minimum booking lengths, all three entry points, both confirmations, warnings for missing notifications, stale responses, failed saves and duplicate clicks. All four translation files passed. A separate simulated date check used the three languages and both actions. No database or browser was used for this follow-up.

## Still to verify on an isolated copy

Use a private test database with outgoing mail, integrations and scheduled jobs disabled. Set the three variables to the test executable, private configuration and test database. Check the database name first. Include Weekly Close for the lock test, which skips if it is absent.

```sh
"$APP_BIN" -c "$CLONE_CONFIG" -d "$CLONE_DB" -u pb_me_portal,pb_timeoff \
  --test-enable --test-tags /pb_timeoff,/pb_me_portal --stop-after-init --max-cron-threads=0
```

- **Server tests** — Confirm the upgrade, permissions, balance read-back, approval history, calendars, queued email and employee alert. The finished-pay refusal test simulates a match. Also exercise a real saved pay run, a frozen timesheet, a locked day kept during shortening and a locked day removed. Check attendance and work entries after saving.
- **Chrome workflow** — As a leave officer, shorten five working days to three, reopen, then cancel. Check balances, records, calendar, email and alert after each save. Repeat for a half day, hours and an older calendar booking. Confirm the buttons are hidden for an unauthorised user. Check both translations, loading, errors and empty lists.
- **Chrome measurements** — At 1440, 1280, 768 and 390 px check focus, text, scrolling, spacing, overflow and contrast in each state. The source colours give 5.05 to 1 for white on green, 6.53 to 1 on hover, 6.29 to 1 for white on red and 6.15 to 1 for disabled text. Rendered contrast still needs measurement.
- **Visual review** — Compare the person drawer and both forms with the existing **Change a balance** screen at each width. Check the last action is reachable and the selected employee and dates stay clear. No browser screenshots were created offline.

## Finished pay · owner decision of 1 January 2027

**Refuse the change if any date losing leave falls inside finished pay for the same employee and company.** This replaces the earlier rule about saved leave evidence. The payslip's first and last dates both count. A leave link, a saved payroll snapshot and recorded leave hours are no longer required.

A payslip counts when its state is `done` or `paid`, or its pay run is `done` or `close`. A finished run covers **even a draft slip**. Cancelled and rejected slips never count. The base payroll module uses `cancel` for a rejected slip. Without pay runs, the check uses the slip's own status. Without payslips, the other leave locks still apply.

For example, shortening 2–4 November to 2–3 November checks only 4 November. Removing part of a day also checks that date. Keeping the paid days in the middle of a request is allowed. The previous day's overnight shift can still affect the separate lock checks.

Preview and Save each make at most one search for overlapping payslips, reading only their dates. Save checks again before changing the request. The dialog names the affected dates, asks the officer to contact payroll and disables Save. The existing English, Vietnamese and Indonesian messages are unchanged.

### Files and version

- `pb_timeoff/__manifest__.py` raises **pb_timeoff** from **19.0.1.29.3** to **19.0.1.29.4**.
- `pb_timeoff/models/leave_change.py` checks finished periods. `pb_timeoff/models/leave_change_rules.py` drops the old snapshot reader.
- `pb_timeoff/tests/test_leave_change.py` adds server tests. `pb_timeoff/tests/leave_change_offline.py` replaces the superseded snapshot test with period, search-count, optional payroll and overnight shift checks.
- This report records the decision and checks. No payroll module, screen or translation file changed.

### Verification

**Passed offline** — 87 Python tests, 136 Node tests and five recorder helper suites. These include the 11 checks in `leave_change_offline.py`. A separate simulation checked 1,080 combinations of slip and run status, dates, employee and company. A dialog simulation confirmed that a refusal on preview or save shows the message and disables Save. Python syntax, translation format and whitespace checks passed. Unchanged translation files still have some missing header details.

**Still to run on the practice copy** — The app and database were unavailable. The server tests now create payslips without leave links. They cover pay finishing between preview and save for both actions, unchanged leave, balance, calendar meeting and history after refusal, draft and rejected slips, a finished run, another employee, and paid days kept during shortening. The existing half-day test now uses a real payslip fixture. Run the server tests above and check the rendered dialog in Chrome after upgrading. No commit, push or deployment was made.

## Second check · 1 January 2027 · pb_timeoff 19.0.1.29.5

**Change dates** and **Cancel leave** check only the days being removed that counted towards the employee’s leave. The check uses the same working hours and holiday setting as the request. It ignores the request’s own absence when reading the calendar. A weekend shift counts for someone scheduled to work it. A public holiday that cost no leave does not count. The workflow display limit and empty rows have no effect on pay checks. The separate shift, timesheet and work-entry locks still check the full span.

For example, take Thursday 28 January to Tuesday 2 February with January pay finished and Saturday and Sunday off. Keeping Thursday and Friday returns two February days and is allowed. Cancelling the whole request lists only 28 and 29 January. A draft slip in a finished run protects those two days too. A draft slip outside a finished run does not.

The changes are in `models/workflow_lines.py`, `models/leave_change.py` and the module manifest. All 14 tests in `tests/leave_change_offline.py` passed. A separate offline check passed 540 combinations of payslip status, run status, employee, company and date. The new and revised server cases in `tests/test_leave_change.py` cover a pay period ending on Sunday, a public holiday and draft and rejected slips in a finished run. They still need a practice database.
