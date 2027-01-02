# MOBILEAPP P3 independent check

Checked 22-23 Dec 2026 against the uncommitted diff in the `mobileapp` worktree (HEAD 0846f4918).
Verdict: **send back.** Three must-fix items: two faults in the scanner and one wrong test line. Access control held in every probe.

## Findings

| # | Severity | Where | What is wrong, and the proof | Suggested fix |
|---|---|---|---|---|
| M1 | must-fix | `pb_me_portal/models/alert_scan.py:51-53`, called from `data/alerts.xml:2` | The record of old decisions is made while `pb_me_portal` loads. Modules that load later have not added their request types yet, so theirs are skipped and never recorded (`:46` stops a second try). After a real upgrade `pb.bank.change.request` had 1 decided row and 0 recorded. That request (id 24, approved 25 Nov) got a new write date, and the scan made "Your request was approved: Bank account". The brief says nothing before the start line may alert. Same path: expense claims, trips, letters, my details, remote work, ask HR, internal roles. | Record each source the first time the job meets it, with every module loaded, using rows last written before the start line. Test the source list as it is during load. |
| M2 | must-fix | `alert_scan.py:207-237` | The scan position is the newest `write_date`, which is the time a transaction started, not when it was saved. Request 39 was approved in a transaction that stayed open; request 40 was approved and saved after it. Scan 1 alerted 40. After 39 was saved, scans 2 and 3 made nothing for it. The alert is lost for good. A long pay run confirmation is the likely real case. | Re-read an overlap window on every scan (longer than the longest job). Keys and snapshots already stop duplicates. Add a two-cursor test. |
| M3 | must-fix (test) | `pb_me_portal_website/tests/test_phone_app.py:356` | `test_alerts_page_and_privacy` fails. With alerts off, the only `/my/alerts` link on that page is the language menu's own entry (`js_change_lang`). The product is right. The lines after 356 did not run; the same calls were made by hand and answered "off". | Look for the bell and the More row, not any link. |
| S1 | should-fix | `static/src/worker/app_sw.js:78-86` | `client.navigate()` rejects for a page the worker does not control. Run in Node with such a page: the handler rejects after `close`, `focus`, and the alert's page never opens. | Catch it and fall through to `openWindow`. |
| S2 | should-fix | `alert_scan.py:145-146` | The approver's employee is looked up in the request's company only. Approver in company 1, request in company 767: 0 alerts. Same company: 1. | Fall back to the approver's own employee record. |
| S3 | should-fix | `alert_scan.py:103-108` | Leave that was sent back shows "Sent back — your turn" in My requests, but the alert is `leave_no`, "Your leave was not approved". | Skip it, or add a sentence for it. |
| S4 | should-fix | `alert_scan.py:270-272` | Each source overwrites "remaining". With 200 payslips waiting and one leave, the calls were `(200, 1)` then `(1, 0)`, so the job waits 5 minutes. 4,500 payslips would take about 23 runs, near 2 hours. | Add up what remains over all sources. |
| S5 | should-fix | `alert_push.py:130-132`, `alerts.js:102-104` | Shared phone: the browser returns the first person's address, the server refuses it for the second (proven), and the page throws. The second person cannot turn alerts on, and nothing removes the first person's device at sign-out. The page side is read from the code. | When refused, unsubscribe the browser and subscribe again. The old address then dies. |
| S6 | should-fix (decision) | `alerts.py:113-114` | Every notice reads "Notice: Company announcement". The brief asks for the notice title. The builder chose this to keep free text off lock screens. | Orchestrator decides. Option: title in the list, general words in the push. |
| S7 | should-fix | `alert_push.py:43-44` | Core sends with `TTL: 60` (seen in the patched send). A phone offline for over a minute never gets the alert. | Set a longer `TTL` header in `DeliverySession.post`. |
| N1 | note | `alert_scan.py:174-201` | About 9 queries per row: 20 shifts 192, 200 shifts 1,813 (4.9 s). An idle run is 66. Capped at 200 rows per source. | Optional: look up in bulk. |
| N2 | note | `alert_push.py:29` | `https://a..notify.windows.com/x` is accepted. The host still ends in an allowed name, so it cannot reach inside the server's network. | Optional: refuse empty labels. |
| N3 | note | `res_company.py:18-31` | The switch covers only the website's company. Other companies stay on, with no control on screen. | Tell the owner. |
| N4 | note | `alert_scan.py:248-250` | A device with no alert for 60 days is removed, so alerts turn off quietly. The brief asks for this. | None. |

## Acceptance

| Item | Result | Evidence |
|---|---|---|
| Upgrade | Done | Clean on a copy of `mob_p1`: no ERROR, CRITICAL or traceback. Versions 19.0.3.11.0 and 19.0.1.4.0. |
| F-1 start address | Done | See the table below. Sets only `frontend_lang`. |
| F-2 activity | Done | Node test: once a minute per tab. `biz_access` is not changed. |
| 1 One alert per event | Partly | Tests pass; M2 loses events. |
| 2 Nothing before the start line | Not done | M1. |
| 3 Held and cancelled payslips | Done | `test_actual_scans`, `test_event_filters`. |
| 4 Draft, ok, no | Done, except S3 | `test_actual_scans`. |
| 5 Switch off | Done | No bell, no More row, "Alerts are off.", both routes answer `off`. |
| 6 Other people's alerts and devices | Done | Probes below. |
| 7 Subscribe checks | Done (N2) | Probes below. |
| 8 Sending | Done (S7) | Real encryption with the network patched: 201 gives `sent`. 410 and 500 pass in `test_delivery`. No keys: `failed` after 3 tries, device kept, no error for the employee. Sent by the job only, 5 s limit, no redirects. |
| 9 Page, count, empty state | Done | Count 3, then 0 after opening; "New" becomes "Earlier"; empty text shown. Same bell on desktop, as the brief asks. |
| 10 Worker | Partly | No personal caching added; outside addresses fall back to `/my/alerts`. S1. |
| 11 Words | Done (S6) | 39+6 vi and 46+6 id new entries, none empty or fuzzy; `msgfmt -c` returns 0. No "Odoo" in new visible text. No amounts. |
| VAPID keys | Done | Core's creator is called only when both keys are missing. One key missing gives `key: false` and creates nothing. No other delete of `mail.push.device`. |
| Setting | Done | Default on. Tenant administrator can change it. HR manager and employee refused on the method and on a direct write. |
| Scope | Done | Only the two modules and the builder's report changed. No debug code found. |

## Tests

| Run (7 modules) | Tests | Failed | Errors |
|---|---|---|---|
| With the diff | 537 | 34 | 7 |
| HEAD | 523 | 33 | 7 |

- By name: **1 new (M3), 39 old**. The old ones end in the same error message on both sides.
- Stage 3 adds 14 Python tests: 13 pass, 1 fails, none skipped. Node: 13 of 13.
- Weak test: `test_upgrade_baseline_and_retention` runs with every module loaded, so it cannot see M1.
- Modules: pb_me_portal, pb_me_portal_website, pb_ess_workforce, pb_me_privacy, pb_settings, pb_me_team, pb_me_portal_comm.
- The database owner of both copies was changed near the start of the runs. Both sides had the same change.

## Start address (signed out unless noted)

| Request | Answer |
|---|---|
| `/my/app-start`, cookie `vi_VN` | 303 `/my/home?source=app`, cookie `en_US` |
| `/my/app-start`, no cookie, `Accept-Language: vi` | the same |
| `/vi/my/app-start`, cookie `en_US` | 303 `/vi/my/home?source=app`, cookie `vi_VN` |
| `/xx/my/app-start`, `/fr/my/app-start` | 404 |
| `?redirect=https://evil.example&next=//evil.example`; forged Host | 303 `/my/home?source=app` |
| `//evil.example/my/app-start`, `/%2fevil.example/my/app-start` | 404 |
| POST | 405 |
| Followed through | sign-in with `redirect=/my/home?source=app`. From `/vi`, signing in ends on `/vi/my/home?source=app`. |
| Signed in, cookie `vi_VN`, `/my/app-start` | ends on `/my/home?source=app` |

## Security probes (A and B are portal employees)

| Request | Answer |
|---|---|
| Signed out: GET `/my/alerts`; POST state, push | 303 to sign-in; session expired |
| A: state with `user_id`, `uid` and `context` of B | A's own count |
| A opens the list | B's count stays 3 |
| A: `call_kw` search_read, read, search_count, write, create, unlink, read_group on `pb.me.alert`, `pb.me.push.device`, `pb.me.push.rate`, `pb.me.alert.snapshot` | AccessError each time; export_data refused too |
| A: `_open_inbox`, `_state`, `_cron_scan`, `_operation`, `_deliver` and others | "Private methods cannot be called remotely" |
| A: subscribe with `user_id` of B | saved for A |
| A: subscribe B's address; `previous` = B's address | `ok: false` |
| A: unsubscribe B's address | `ok: true`, B's device still there |
| http, 127.0.0.1, localhost, 169.254.169.254, port 8443, user@host, look-alike hosts, `file:` | `ok: false` |
| GET on state/push; form or text body | 405; 415 |
| Sixth `test` in a minute | `limited: true` |

## Not checked

- Delivery to a real phone or push service; real iPhone or Android; the number on the icon.
- Chrome: layout, contrast, focus, the settings switch on screen.
- Scan cost on a database the size of the live ones.
- The live server was not touched.
