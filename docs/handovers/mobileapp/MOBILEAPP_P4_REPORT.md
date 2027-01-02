# MOBILEAPP P4 · Offline clock

Built locally on P3 `9c5c53e94`. No commit, push, deployment or stash changes.

## Changes

- `pb_ess_workforce` 19.0.1.9.0 adds authenticated replay in `controllers/portal.py` and `models/offline_clock.py`. It locks the signed-in employee, checks duplicates, limits calls and isolates punches. Phones over two minutes fast keep their original time for HR. Attendance uses receipt time and flags the discrepancy.
- `models/hr_attendance.py`, `views/late_clock.xml` and `static/src/late_clock/` add **Sent late** filters to both attendance lists and local-time tooltips to lists, forms, corrections and day sheets. Standalone team review remains unchanged.
- `pb_me_portal` 19.0.3.12.1 limits saved Home facts to first name, clock state and time, next published shift within two weeks and leave classified as annual.
- `pb_me_portal_website` 19.0.1.5.1 adds the connection notice, offline Home, account cleanup and four-punch queue. The worker caches only public assets. Updated Vietnamese and Indonesian catalogues.

## Walk fixes L1-L6

- L1 `pb_me_portal/models/pb_me_home.py:261` and `pb_me_portal_website/controllers/app.py:90` link Leave to employee leave when Workforce is installed.
- L2 `pb_me_portal/models/alerts.py:139` falls back to “Your shift changed”.
- L3 `pb_me_portal_website/views/pbme_chrome.xml:77` hides the company name on phone Alerts.
- L4 `pb_me_portal/views/alerts.xml:3`, `pb_me_portal_website/views/phone_app.xml:31` and `pb_me_portal_website/static/src/interactions/alerts.js:32` share device wording.
- L5 `pb_me_portal/views/alerts.xml:10` reuses the My requests header on desktop.
- L6 `pb_me_portal_website/models/website.py:35`, `pb_me_portal_website/static/src/interactions/phone_app.js:44` and `pb_me_portal_website/static/src/interactions/alerts.js:21` require sign-in. The worker skips login and POST. App-start already saves no session. `pb_me_portal/controllers/alerts.py:17` prevents background state checks saving one.

## Verification

Passed 35 Node and 27 database-free Python tests, mock replay, QWeb fragments, inheritance, syntax, Sass, translations and whitespace. Process enumeration was mocked during teardown. Catalogue header warnings remain.

PostgreSQL and SSH blocked upgrades, database and HTTP tests, online clock regressions, clone cleanup verification, Chrome checks and real-phone testing. First-sign-in cause remains unconfirmed. No screenshots created.
