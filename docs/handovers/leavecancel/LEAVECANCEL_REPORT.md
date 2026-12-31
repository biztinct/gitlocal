# Cancel or shorten approved leave

Implemented locally in `pb_timeoff` **19.0.1.29.0** and `pb_me_portal` **19.0.3.13.0**. The offline tests passed. The upgrade, server tests and Chrome checks are still needed. Nothing was committed, pushed or deployed.

## Where to find it

In **Workforce → Time Off**, open a person and look under **Requests**. Choose **Cancel leave** to take back the entire booking, or **Change dates** to keep a shorter part. Opening a booking from **Leave calendar** brings that request to the top, even if it is older than the latest six. The same actions appear on approved cards in **Overview** and under **Fix this → Open the request** for a holiday that is blocked.

The officer sees the old and new amounts and the effect on the balance before saving. For example, keeping three of five working days can return two days. The officer must enter a reason of up to 250 characters. For leave that allows half days or hours, the form also offers those choices. Moving or extending leave needs a new request.

A shorter request stays approved. A cancelled request shows **Cancelled**. The calendar and balances reload. The person’s record and **Leave records → Every entry** show the change, officer, local date and time, and reason. The original booking supplies the balance amount. The history line adds no second credit. The original approval decisions stay in place.

The existing leave email queue sends the employee the decision, dates and reason in their language. The officer sees a warning if no email was queued. The employee alert uses the existing bell and phone settings. The reason stays out of the alert.

## Access and checks

The server checks access for the buttons, preview and save. The user must have the existing Time Off officer access, be able to read and update this request, and pass the company and own-balance rules. A manager title or payroll access alone gives no new rights. Requests still on an open approval route cannot use these actions. **Refuse** is for waiting requests.

The preview runs the normal change and rolls it back. Saving checks the original booking and preview again, then uses the existing cancellation or date update on the same request. A changed balance or booking requires a fresh review. The existing rules calculate the balance, including extra hours and scheduled next-year leave.

Only dates losing time are checked. Removing part of a day counts. A retained day can stay locked. The checks use Weekly Close, waiting or approved timesheet weeks, and validated work entries linked to the leave where those features are installed. For hourly leave after midnight the check also covers an overlapping shift that started the previous day. The refusal names the dates and asks the officer to reopen the week or day, or contact payroll.

**Pay coverage is limited by the saved evidence.** The check looks for the same employee, company and approved leave ID in the saved inputs of a finished payslip or pay run. It uses the daily leave hours when present. If that request is linked but daily detail is missing, it protects the overlapping dates. Unreadable saved pay details stop the change for review. Imported pay and time-clock totals without a request link cannot reliably show which leave was used. A matching pay period alone does not block a change.

## Changed files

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
node --test pb_timeoff/tests/*.test.mjs
for f in pb_timeoff/i18n/*.po pb_me_portal/i18n/*.po; do
    msgfmt --check -o /dev/null "$f" || exit 1
done
git diff --check
```

All 4 Python checks and 10 JavaScript tests passed. These cover date boundaries, hours, saved pay evidence, translations, the three entry points, stale responses, failed saves and duplicate clicks. All four translation files passed. Changed Python, JavaScript and XML parsed successfully. A temporary offline rendering check compiled nine templates and both style files. Both forms opened and saved against a simulated server.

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
