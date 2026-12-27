# P3 fix round 1 (from an independent review, 27 Dec 2026)

Same rules as P3_PORTAL_BRIEF.md (no commit, no "Odoo" in visible text, do not touch kit.js, run.js, config.js, seed, cases, office.js).

Must fix:
1. "Show me how" opens the wrong video: it takes the first catalogue entry in alphabetical key order. Give every entry an explicit `order` and each page a deliberate first video: `/my/work/leave` → leave.ask-for-days-off; `/my/home` → start.sign-in-and-home; `/my/work/timesheet` → time.read-your-timesheet; payslips → pay.open-your-payslip; choose the plain "what is this page" video first everywhere else. Group order on the Help videos page: Start here, Leave, Pay, Time, Get an answer. The order must live where `export-catalog.js` reads it (a small ordered list inside export-catalog.js or pb_help_videos/data is fine; do not edit case files) so a new export keeps it. The button's accessible name must include the video title. Add tests for the first video on those pages and the group order.
2. The anonymous-access test accepts 404. Assert a redirect to the sign-in page (Location contains `/web/login`).
3. A fault in the help code must never break an employee page: catch and log in `_videos()` (and anything else the page header or More calls) and return nothing. Make `export-catalog.js` refuse an entry with a missing title or phrases in any of en, vi, id.

Also fix:
4. Use one language for both video and captions: if the page language lacks either file, fall back to English for both, or drop the track; never label English captions as another language.
5. Show the link, the More row and the page only to people with a linked employee record (as My Payobook itself does); others see nothing.
6. On the Help videos page list only videos whose page exists on this database (the route for at least one of its `pages` is registered); test it.
7. Add HTTP tests: the button on the Leave page for a portal employee, a `/vi` page, and an internal user with an employee.

Append what you changed to P3_PORTAL_REPORT.md under "Fix round 1".
