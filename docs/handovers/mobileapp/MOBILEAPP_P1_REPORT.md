# Mobile P1

Local only. No commit, push or deployment.

- `pb_me_portal_website` 19.0.1.2.1 — website.py, pbme_chrome.xml, appbar.js, pbme_appbar.scss, tests/__init__.py and test_phone_shell.py.
- `pb_me_portal` 19.0.3.10.1 — pb_me_home.py, controllers/portal.py, portal_templates.xml, me_home.js, phone_home.scss and test_me_home_cards.py.
- `pb_ess_workforce` 19.0.1.8.1 — controllers/portal.py, ess_workforce.py, clock.js and test_t3b_clock.py.
- Updated all three manifests and both portal modules’ vi_VN and id_ID catalogues.

More moves Home’s original tiles to preserve counters. Back defaults to More. Clock results use a one-time session message and the attendance time zone.

## Words added or reused

Home · Payslips · Leave · Requests · Approvals · More · Main · %s waiting · Back · All pages · Me · Time · Growth · People · The wall · This app · Sign-in and security · My account · Sign out · Search all pages · Search, for example: tax · Nothing found. Try another word.

Clock in · Clock out · Clocked in at · Worked today · Clock out now? · Not yet · Tap to start your day · You are clocked in. Have a good day. · You are clocked out. See you tomorrow.

## Fix round 1

Home opens `/my/home` directly. `/my` keeps its existing behavior. The wall has no active tab or Back arrow. More excludes hidden tiles and shows The wall under People for eligible employees. Clock out uses a keyboard-accessible sheet and submits directly without JavaScript.

Tests now sign out before checking the public page, create a pending approval and request a language-prefixed URL.

Passed compileall, ten XML parses, SCSS, JS syntax, translation checks, 11 source tests, standalone template renders, 40 navigation cases and simulated sheet and location events.

PostgreSQL, SSH and Chrome restrictions prevented HTTP suites, Playwright measurements and browser review. Retest from `ts_s5_walk`. The independent check recorded 21 existing failures.
