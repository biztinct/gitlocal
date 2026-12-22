# Mobile app P3 · 23 December 2026

Local on 0846f4918. No commit, push, deployment or stash action.

Section 0 pinned the start language and added activity checks. The initial inbox, bell, settings and push work passed 13 Node and 12 database-free Python tests.

## Fix round 1

- M1 `alert_scan.py:43,117` records sources after registry loading.
- M2 `alert_scan.py:357` catches late commits. See `test_alerts.py:550`.
- M3 `test_phone_app.py:377` checks bell and More only.
- S1 `app_sw.js:95` handles failed navigation.
- S2 `alert_scan.py:285` finds cross-company approvers.
- S3 `alerts.py:126` distinguishes sent-back leave.
- S4 `alert_scan.py:270,409` drains batches.
- S5 `alerts.js:92` retires mismatched subscriptions.
- S6 `alert_scan.py:183` uses notice subjects only.
- S7 `alert_push.py:45` allows eight hours.
- W1 `app.py:49` fills maskable corners.
- W2 `app.py:54` fills touch icons.
- W3 `pbme_chrome.xml:19` removes duplicate icons.
- W4 `phone_app.test.cjs:66` checks login redirects and offline fallback.

Passed 16 Node and 15 database-free Python tests. Independent checks found no new suite failures.

## Fix round 2

`pb_me_portal` 19.0.3.11.2 and `pb_me_portal_website` 19.0.1.4.2.

- A1 `alerts.py:28`, `alert_scan.py:117,258` silently record pre-login, disabled and newly installed source history.
- A2 `app_sw.js:59`, `alerts.py:95`, `alert_push.py:165` show generic alerts offline or signed out, hiding them for another account.
- A3 `alert_scan.py:58,357,409` indexes timestamps, skips idle sources, scans one hour and recovers 90 days daily. Removed cursor writes.
- A4 `alert_scan.py:220` prefers the approver’s primary company.
- A5 `alert_scan.py:87,216,240` tracks waiting and distinct returns.

Passed 20 Node and 18 database-free Python tests, syntax, translations and SQLite query checks with 280,734 synthetic shifts. Process enumeration was mocked during teardown. Sandbox restrictions blocked PostgreSQL and SSH. Upgrade, transactions, PostgreSQL timing, HTTP, Chrome and real-phone delivery remain unverified.
