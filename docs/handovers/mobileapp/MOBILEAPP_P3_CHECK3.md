# MOBILEAPP P3 independent check 3 (after fix round 2)

Checked 23 Dec 2026 against the uncommitted diff in the `mobileapp` worktree (HEAD 0846f4918).
Verdict: **send back, for two small patches.** A1, A3 and A5 are fixed and access control held. A2 misses one thing it was
asked for: a payslip alert loses its page when the person has to sign in. The builder's new test for that also fails.
Both patches below were run in a scratch copy and pass.

## Must fix

| # | Where | What is wrong, and the proof |
|---|---|---|
| B1 | `pb_me_portal/controllers/portal.py:685-686` | Signed out, `GET /my/payslips/3016` goes to `/my`, then `/web/login?redirect=/my?`. After sign-in the person is on `/my/wall`, not the payslip. The route is `auth='public'` and answers "no access" with `/my`. The other alert pages opened signed out (leave, schedule, requests, profile request, approval, notice, overtime, expenses, trips) keep their address; the route files for the rest say `auth='user'`. |
| B2 | `pb_me_portal_website/tests/test_phone_app.py:338` | New test `test_signed_out_alert_tap_keeps_destination` fails, in the full run and alone: the real address is `/my/alerts?`, the test expects `/my/alerts`. The product is right here. The test also skips the payslip, so it would not catch B1. |

```diff
--- a/pb_me_portal/controllers/portal.py
+++ b/pb_me_portal/controllers/portal.py
@@ portal_my_payslip_detail
         except (AccessError, MissingError):
+            if request.env.user._is_public():
+                return request.redirect('/web/login?redirect=%%2Fmy%%2Fpayslips%%2F%d' % payslip_id)
             return request.redirect('/my')
--- a/pb_me_portal_website/tests/test_phone_app.py
+++ b/pb_me_portal_website/tests/test_phone_app.py
@@ test_signed_out_alert_tap_keeps_destination
-        login = urlsplit(self.url_open('/my/alerts').url)
-        self.assertTrue(login.path.endswith('/web/login'))
-        self.assertEqual(parse_qs(login.query)['redirect'], ['/my/alerts'])
+        for path in ('/my/alerts', '/my/payslips/999999999'):
+            login = urlsplit(self.url_open(path).url)
+            self.assertTrue(login.path.endswith('/web/login'))
+            self.assertEqual(urlsplit(parse_qs(login.query)['redirect'][0]).path, path)
         self.authenticate(self.employee.login, PASSWORD)
-        self.assertEqual(self._get(parse_qs(login.query)['redirect'][0]).status_code, 200)
+        self.assertEqual(self._get('/my/alerts').status_code, 200)
```

With B1 patched: the owner lands on `/my/payslips/3016` after sign-in (also from `/vi`); another person still lands on `/my/wall`.

## Should fix

**B3 (A4, partly fixed), `pb_me_portal/models/alert_scan.py:225`.** The alert is filed under the approver's main company. The employee
pages use the **website's** company whenever the person has it (`website/models/ir_http.py:250-257`). Over HTTP, approver with
employee records in 1 (website) and 767:

| Approver's main company | Alerts made | Bell | Inbox |
|---|---|---|---|
| 1 | 2, in company 1 | 2 | both |
| 767 | 2, in company 767 | **0** | **empty** |

The phone is registered under company 1 as well, so by the code (`alert_scan.py:308-310`) no push is queued. The builder's test has
no website request, so it cannot see this. With the patch the second approver gets bell 2 and both in the inbox; the 24 alert tests pass.

```diff
--- a/pb_me_portal/models/alert_scan.py
+++ b/pb_me_portal/models/alert_scan.py
@@ _prepare_alert
-            employee = (employees.filtered(lambda e: e.company_id == rec.user_id.company_id)
-                        or employees)[:1]
+            company = rec.user_id.company_id
+            if 'website' in self.env:
+                # The employee pages use the website's company where the person has it.
+                site = self.env['website'].sudo().get_current_website().company_id
+                company = site if site in rec.user_id.company_ids else company
+            employee = (employees.filtered(lambda e: e.company_id == company) or employees)[:1]
```

## Notes (no change needed for release)

| # | Where | What |
|---|---|---|
| N1 | `alert_scan.py:259-260` | A decision whose transaction **started** before the switch-on and was saved after it gives no alert, then or later (reproduced, two connections). The cut-off compares start times. It needs a long job, such as confirming a pay run, to overlap the moment of switching on. By the same line, also the moment a login is made. The brief's rule allows it. |
| N2 | `alert_scan.py:414` | A change saved more than 1 hour after its transaction started, or made while the job was stopped for over an hour, waits for the daily pass (first run after midnight UTC). |
| N3 | `alert_scan.py:258-260` | An **old** login linked to an employee: decisions not yet scanned (normally the last 5 minutes) do alert. Reproduced: 3 of 7, inbox only. |
| N4 | `alert_scan.py:242-247` | One leave row sent back, approved, put back to waiting, then truly refused before the next scan: no alert. Rare: "Ask again" makes a new leave row. |
| N5 | `alert_push.py:165` | Every push now reads "You have a new alert.", for every kind. This follows the brief. The owner should know the lock screen no longer says "payslip" or "leave". |

## Items

| Item | Result | Proof |
|---|---|---|
| A1 switch | Fixed | Off, 19 decisions (payslip, shifts, requests; 5 never scanned while off), on: 0 alerts, 0 queued, after a normal and a daily pass. Rows touched: 0. New decision: 1 alert, 1 queued, still 1 after three passes. Saving "on" again does not move the cut-off. |
| A1 new login | Fixed | 11 old decisions (4 never scanned), then a login with a phone: 0 and 0. Touched: 0. New one: 1 and 1. |
| A1 later module | Fixed | Bank source wiped, 25 old approved rows for a person with a phone, module upgraded: 0 and 0. Touched: 0. New one: 1 and 1. `pb_me_letters` and `pb_remote_work` installed later: baselines and indexes made. |
| M1 | Still fixed | Clean upgrade of a `mob_p1` copy; old bank decision recorded, touched, silent. |
| M2 | Still fixed (N1, N2) | Two connections: later decision saved first gives 1; after the earlier one is saved, 2; no duplicates. |
| A2 | **Partly** (B1) | Worker table below. |
| A3 | Fixed | Next section. |
| A4 | **Partly** (B3) | Above. No leak: an approver sees only the submitter's name and request type, which the approval page shows them anyway. Rows are read by own user id only. |
| A5 | Fixed | Real leave row: sent back 1, touched 1, back to waiting 1, sent back again 2, a third time with no scan between 3. Rescans add none. |

## A2: the real `app_sw.js` against a real server

| On the phone | State call | Alert shown | Tap opens |
|---|---|---|---|
| Nobody, or a dead session | session expired | yes | the alert's `/my` page |
| No network | fails | yes | the alert's `/my` page |
| A (owner) | A's tag | yes | the alert's `/my` page |
| B | B's tag | **no**, and no icon number | - |
| Payload address `//evil.example/my` or `https://evil.example/my/x` | any | yes | `/my/alerts` |

- Fields in every push: `title` (app or company name), `body`, `url`, `tag`, `unread`, `device`, `recipient` (64-character code). The
  fields are the same for payslip, leave_ok, leave_no, leave_back, request_ok, request_no, approval, shift and notice. Body: "You have
  a new alert." (vi and id translated). Test: "Alerts are on. This is how they will look." A label holding a name and "12,500,000 VND" never appeared.
- Saving an alert with `//evil.example/x`, `https://...`, `/my/../web`, `/my/%2e%2e/web`, `/my\evil`, `/myevil` or `javascript:` is refused.
  `/my/%2f%2fevil.example` is accepted by the server; the worker turns it into `/my/alerts`.
- `sent` only after the push service answers 201. No phone: `none`. Service down: `queued`, `queued`, `failed`.

## A3: cost of a pass

280,738 shifts, 20,004 leaves and 50,040 approval messages spread over 90 days, all already seen.

| Pass | Time |
|---|---|
| Idle, every 5 minutes | **0.03-0.04 s** (was 9.3-9.9 s) |
| 20,000 seen shifts changed in the last hour | 0.18-0.22 s |
| Daily 90-day pass | 2.8-3.0 s |
| First pass, recording all old rows | 3.5 s |

- `EXPLAIN ANALYZE`: shifts, leaves and approval messages use the new `<table>_pbme_<date>_idx` on `(write_date|create_date|sent_on, id)`,
  then the unique index on the snapshot table. One-hour shift query: 139 ms for 20,738 rows. Payslips and notices had 3 and 0 rows, so
  Postgres read those tables directly.
- 15 indexes made on upgrade, 17 after the two later installs. Each is in its own savepoint, skipped when a usable one exists, and on
  a date column of a model that is installed. The build locks the table for writes; the release stops the service first.

## Security probes (A and B are portal employees)

| Request | Answer |
|---|---|
| Signed out: `GET /my/alerts`; POST `state`, `push` | 303 `/web/login?redirect=/my/alerts?`; `SessionExpiredException` |
| A: `state` with `user_id`, `uid`, `context` of someone else | A's own count (8) |
| A opens `/my/alerts` | A 0, B still 1; `private, no-store` |
| A: `state` with B's address and device | `subscribed: false` |
| A: `subscribe` B's address with B's keys, with own keys, or `previous` = B's address | `ok: false` |
| A: `unsubscribe` B's address | `ok: true`; B still `subscribed: true` |
| A: 14 `call_kw` methods on the 4 models | refused. `web_read` asking only for `id` echoes the id, even for one that does not exist; core does the same on every model |
| A: 7 private methods by name | `AccessError` |
| http, 127.0.0.1, localhost, 169.254.169.254, `[::1]`, port 8443, `u@`, look-alike hosts, `a..notify`, `file:`, a number | refused |
| Switch: employee, HR, manager | `AccessError` on the method and on a direct write |
| Switch: tenant administrator (not a system administrator) | works on the method; direct write refused |
| `/my/app-start`, `/vi/my/app-start` with cookie `vi_VN` | 303 `/my/home?source=app` (`en_US`); 303 `/vi/my/home?source=app` (`vi_VN`) |
| `?redirect=https://evil.example`; forged Host | 303 `/my/home?source=app` |
| `/xx/my/app-start`, `//evil.example/...`, `/%2fevil.example/...` | 404 |

- Push keys: made once, then reused. With either one missing, the answer is `false` and the other is kept. No code deletes `mail.push.device`.
- The shared-phone hand-over in `alerts.js` (B opens Home, the browser drops A's address) was checked by its Node test only this time.
- Icons 180, 192, 512 and maskable-512: every edge pixel is (90, 75, 176). One `apple-touch-icon` on `/my/home`, `/my/alerts`, `/my/more`, `/my/security`.
- Words: no "Odoo" in new visible text or translations. `msgfmt -c` returns 0 on all four files. No new entry is empty.
- Scope: only `pb_me_portal` (19.0.3.10.1 to 19.0.3.11.2) and `pb_me_portal_website` (19.0.1.3.1 to 19.0.1.4.2) changed. No debug code, nothing unasked for.

## Tests

| Run | Tests | Failed | Errors |
|---|---|---|---|
| `-u` the two changed modules, 7 modules tagged | 343 | 25 | 7 |
| `-u` the other five, 7 modules tagged | 552 | 34 | 7 |
| Scratch copy with the B1, B2, B3 patches: `TestEmployeeApp` | 13 | 0 | 0 |
| Same copy: the alert classes | 24 | 0 | 0 |

- By name: **1 new (B2), 40 old.** Check 2 lists most old names by class and count; every class and count matches, so HEAD was not run again.
- Node: 20 of 20.

## Not checked

- A real phone, a real push service, the number on the icon.
- Chrome: layout, contrast, focus, the switch on screen.
- Cost on a copy of live data; payslip and notice queries on large tables. The live server was not touched.
