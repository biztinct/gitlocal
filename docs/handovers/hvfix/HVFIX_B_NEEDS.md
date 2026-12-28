# Employee holiday privacy and Workforce · remaining checks

**No owner decision or known code gap remains for A4 or B1–B11.** The shared week picker, filters and Close counts previously listed here are now covered. The coordinating session still needs to verify the changes on the practice copy. This worktree did not start the app, open a database or run Chrome.

1. **Check holiday privacy first.** Run the new tests in `pb_timeoff/tests/test_timeoff2_p4.py` and `test_portal3_leave_calendar.py`. Use the linked and unlinked accounts in [the A4 walkthrough](HVFIX_B_REPORT.md#a4--employee-holiday-privacy). Check the page source, home count, next holiday, year changes, Leave calendar and staff comparison. The page tests need the practice copy with the employee country field installed.
2. **Check the shared translations and counts.** Run `pb_close/tests/test_close.py` and the two-step approval test in `pb_timeoff/tests/test_timeoff2_p2.py`. Check the actual loaded Vietnamese and Indonesian text, date labels, filters and pending counts. Names entered by staff come from the practice data.
3. **Check the screens in Chrome.** Follow [the report](HVFIX_B_REPORT.md) for the roles, example records, widths and languages. The style build, layout, focus, contrast, scrolling and saved approval states need the running app.

All work remains local and uncommitted. No push or deployment.
