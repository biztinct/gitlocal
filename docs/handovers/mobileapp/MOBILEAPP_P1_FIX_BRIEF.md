# MOBILEAPP P1 fix round 1

The independent check is in `MOBILEAPP_P1_CHECK.md` (read it fully; it has file:line evidence). Fix the items below
in the same work folder. Same rules as before (ledger R1-R12). Do not commit, push or deploy.

1. MUST. Remove the client-side bounce from the wall to `/my/home` (`pb_me_portal_website/static/src/interactions/appbar.js:15-20`).
   Orchestrator decision (the owner asked for clock in / out first on Home): the bar's Home tab links to `/my/home`,
   which is the personal home and is not redirected to the wall. Home is active on `/my` and `/my/home`.
   No JavaScript redirect anywhere. `/my` itself keeps today's behaviour (it may still redirect to the wall).
2. MUST. Fix `pb_me_portal_website/tests/test_phone_shell.py:62-63`: sign out before checking that the public page `/` has no bar.
3. The wall page (`/my/wall`): no back arrow and no active tab. Make sure the wall is reachable from the More page
   (a row with the wall's existing name, in the People group, only when the wall module is installed and the person
   can open it; reach it without a dependency from pb_me_portal on pb_me_portal_comm).
4. More page: do not list pages the Home hides for that person (`/my/pay`, `/my/work/leave`, `/my/payslips`,
   anything with the hidden flag or hidden by `portal_docs_entry_pbme`). Tighten the More test so hidden tiles are
   not counted on either side.
5. Clock-out confirm sheet: it must work on browsers without the features it uses today (older iPhones before
   Safari 15.4). Build the sheet from plain elements (a backdrop div and a panel with `role="dialog"`,
   `aria-modal="true"`, focus moved in and returned, Escape and backdrop close). If JavaScript fails entirely, the
   Clock out button must still submit the form directly.
6. Replace the two stand-in tests where practical: use a real waiting approval if the existing test helpers of
   pb_me_team make that reasonable (otherwise keep the patch and say why in the report); test the language prefix
   with a real installed language prefix if one is available in tests (otherwise keep and say why).

Test database note for whoever runs tests: build from `ts_s5_walk`, not `or8_walk` (see the check file).
Update `MOBILEAPP_P1_REPORT.md` with a short "Fix round 1" section (150 words or fewer).
