# MOBILEAPP P3 independent check 2 (after fix round 1)

Checked 23 Dec 2026 against the uncommitted diff in the `mobileapp` worktree (HEAD 0846f4918).
Verdict: **send back.** All 14 items from round 1 are fixed and access control held. Two new must-fix items came
from how M2 and S5 were fixed: old alerts arrive in one burst, and a signed-out phone gets nothing.

## New findings

| # | Severity | Where | What is wrong, and the proof | Suggested fix |
|---|---|---|---|---|
| A1 | must-fix | `pb_me_portal/models/alert_scan.py:307`, `:317-318`, `:291` | "Anything unseen in the last 90 days" is alerted, however old. Rows are skipped, and not recorded, while a company is off or a person has no login. Reproduced: 40 decisions from November made while the switch was off gave 0 alerts; switching on gave **40 alerts at once, all 40 queued for the phone**, the oldest from 1 Nov ("You have a new shift on 1 Nov"). An employee given a login today got **35** old alerts in the inbox. | Record what happens while a company is off or a person has no login, without alerting. Or alert only when the change is recent (a day or two), and record older rows silently. |
| A2 | must-fix (or owner decision) | `pb_me_portal_website/static/src/worker/app_sw.js:59-75` | The worker shows an alert only if the phone has a live sign-in. When it has ended, the alert is dropped, and the server still marks it `sent`. A sign-in lasts 7 days without a visit (cookie measured: 7.0 days), or 15-120 minutes where "sign out when idle" is on. Reproduced: idle rule 15 min, app last used 20 min ago: the state call answers "Session expired". Same after the session file is gone. With the real worker, that answer shows nothing. A person who opens the app less than weekly misses the monthly payslip alert. The card promises alerts "even when the app is closed". | Keep hiding when **another** person is signed in. When **nobody** is signed in because the sign-in ran out, show the alert, or a general line such as "You have a new alert". Remove the device on a real sign-out. |
| A3 | should-fix | `alert_scan.py:306-329` | Cost of an idle pass. The date window covers up to 90 days, so each 5-minute run reads the whole window. With 280,734 shifts (about 4,500 people for 90 days), a pass that found nothing took **9.3-9.9 s**. The table read alone was 1.6 s; the rest was a poor plan on my lopsided test data (37 employees with logins). No index on `write_date`. | Scan a short overlap (for example 24 h) every 5 minutes, and the full window once a day. |
| A4 | should-fix | `alert_scan.py:183-185` | An approver with employee records in two companies: the alert is filed under the request's company, but their bell counts their own. Reproduced: alert made, bell count 0. | Prefer the company the person's bell uses. |
| A5 | should-fix | `alert_scan.py:209`, `:140` | Leave sent back, sent in again, then sent back a second time gives no second alert (reproduced: count stays 1). Sent back, then refused, then approved works (3 alerts). | Reset the record when the request goes back to waiting. |
| N1 | note | `alert_scan.py:10`, `:335` | The `alerts_cursor.*` parameter is written on every batch and never read (only tests touch it). Writing a parameter also clears a shared cache. | Remove it. |
| N2 | note | `alert_push.py:165` | Not asked for: a notice title with an amount, a long number or "24.12" shows as "Company announcement" on the phone. The inbox shows the real title. Sensible, but the owner should know. | None. |

## Items from round 1

| Item | Result | Proof |
|---|---|---|
| M1 | Fixed (see A1) | Real upgrade of a `mob_p1` copy: bank request 24 recorded. Every old decision (1 payslip, 4 leave, 734 shifts, 7 overtime, 1 bank) recorded, then touched after the upgrade: 0 alerts. Bank source wiped and its module upgraded later: recorded again, touched, 0 alerts. `pb_me_letters` installed later: its baseline was made. `alert_scan.py:42-47`, `:88-112`. |
| M2 | Fixed (see A1, A3) | Two connections. Request 39 approved first and kept open; 40 saved. Scan: 40. After 39 was saved: 39 and 40. Three more scans: no duplicates. |
| M3 | Fixed | `test_phone_app.py:369` passes. In a scratch copy with the bell always drawn, it fails ("is not false"). |
| S1 | Fixed | `app_sw.js:93-102`. Node tests: with a page it controls, without one, and with one that refuses. Outside addresses go to `/my/alerts`. |
| S2 | Fixed (see A4) | Approver in company 1, request in another: 1 alert, bell count 1, submitter 0. The row is readable only by that approver through `/my/alerts`; it holds the submitter's name and the request type, which the approver already sees. |
| S3 | Fixed (see A5) | Real leave row. en "Your leave request was sent back (18 Jan – 22 Jan)", vi "Đơn nghỉ phép của bạn đã được gửi lại để bạn chỉnh sửa", id "Permohonan cuti Anda dikembalikan untuk diperbaiki". |
| S4 | Fixed | 1,100 waiting requests drained in one job run: 200 a batch, a commit after each, 22 s. It ends because each pass only moves forward (`:323`). |
| S5 | Fixed for display (see A2) | Probes below. |
| S6 | Fixed | `alert_scan.py:145-147` copies the subject only. |
| S7 | Fixed | The sent request carried `TTL: 28800`. |
| W1, W2 | Fixed | Every edge pixel of 180, 192, 512 and maskable-512 is (90, 75, 176). Drawing inside the centre 80%. An uploaded company picture still works on all four (white border, as before). |
| W3 | Fixed | Exactly one on `/my/home`, `/my/alerts`, `/my/more`, `/my/security`. The website and sign-in page keep theirs. |
| W4 | Fixed | Node test: sign-in addresses are never handled; only the offline page and four icons are stored. |

## Shared phone (real server, real `alerts.js` and `app_sw.js`, stand-in browser and push service)

| Step | Server sent to the phone | Phone showed |
|---|---|---|
| A signed in, alerts on | yes | the alert |
| A signed out | yes | nothing |
| B signed in, no page opened yet | yes | nothing |
| B opens Home: the browser drops A's address | yes; the push service answers 410 and A's device is deleted | nothing |
| B turns alerts on: new address | B's alert only | B's alert |
| Alert for A after that | no | nothing |

| Request | Answer |
|---|---|
| B: `state` with A's address, with and without device ids | `subscribed: false` |
| B: `subscribe` A's address with A's keys, own keys, or `previous` = A's address | `ok: false` |
| B: `unsubscribe` A's address | `ok: true`, A's device still there |
| A: the same three against B's address | `ok: false`, `ok: true`; B still `subscribed: true` |

Sign-out itself does not remove the device. The server keeps sending (encrypted) and the worker keeps quiet.
Every `sudo()` in the alert files was read: each is limited to the caller's own id, or runs only in the job.

## Other probes (A and B are portal employees)

| Request | Answer |
|---|---|
| Signed out: GET `/my/alerts`; POST state, push | 303 to sign-in; session expired |
| A: `state` with `user_id`, `uid`, `context` of B | A's own count |
| A opens the list | A 0, B's count unchanged; `private, no-store` |
| A: 11 `call_kw` methods on each of the 4 models | refused every time |
| A: 7 private methods by name | "cannot be called remotely" |
| A: `subscribe` with `user_id` of B | saved for A |
| http, 127.0.0.1, localhost, 169.254.169.254, port 8443, `u@`, look-alike hosts, `a..notify`, `file:`, non-text | `ok: false` |
| GET on state/push; form body; sixth `test` in a minute | 405; 415; `limited: true` |
| Switch: employee, HR manager, HR manager direct write | refused |
| Switch: system administrator off, then on | off: no bell, "Alerts are off.", routes answer `off`. On: back |
| `/my/app-start`, `/vi/my/app-start` with cookie `vi_VN` | 303 `/my/home?source=app` (`en_US`); 303 `/vi/my/home?source=app` (`vi_VN`) |
| `?redirect=https://evil.example`; forged Host | 303 `/my/home?source=app` |
| `/xx/my/app-start`, `/%2fevil.example/...`, `//evil.example/...`; POST | 404; 405 |

- Push keys: created only when both are missing (`alert_push.py:96-101`, test passes). No code deletes `mail.push.device`.
- Words: no "Odoo" in new visible text or translations. vi 40+6 and id 47+6 new entries, none empty or fuzzy, `msgfmt -c` returns 0.
- Scope: only `pb_me_portal` 19.0.3.11.1 and `pb_me_portal_website` 19.0.1.4.1 changed. No debug code.

## Tests

| Run | Tests | Failed | Errors |
|---|---|---|---|
| With the diff, `-u` the two changed modules, 7 modules tagged | 334 | 24 | 7 |
| With the diff, `-u` the other five modules (some tests run in both) | 401 | 23 | 3 |
| HEAD, only the three names missing from the P2 list | 7 | 3 | 0 |

- Node: 16 of 16.
- All 28 tests in the alert and phone app classes pass.
- By name: **0 new, 40 old.** 37 are on the saved list from the P2 HEAD run. Three were not, so I ran them on a clean
  HEAD copy and they fail there too: `TestMyTeamPages.test_mt6_pages_for_a_manager`,
  `TestWdgapQf3Team.test_12b_balance_after_skips_a_kind_that_is_not_counted`,
  `TestT3bPoGate.test_t3b_11_every_page_word_has_a_vietnamese_line`.
- The other old names, by class: TestMeHome (1), TestMeHomePage (2), TestMeHomeCards (1), TestMeHomeCardsPage (1),
  TestMeHomeSource (1), TestMyRequestsPage (1), TestPbMePortal (1), TestEmployeeLoginPages (4), TestPortalOnlyDoors (1),
  TestPbmeTopbarPage (1), TestS6aPrivacy (4), TestS6aPrivacyDoor (3), TestT3bClockPages (3), TestWdgapQf3 (3),
  TestWf2p6cAskAgainHttp (1), pb_settings word and layout checks (9).

## Not checked

- A real phone, a real push service, the number on the icon. Apple may cancel a phone that gets pushes and shows nothing, which would make A2 worse; not tested.
- Chrome: layout, contrast, focus, the switch on screen.
- Scan cost on a copy of live data. The idle setting on the live databases.
- The live server was not touched.
