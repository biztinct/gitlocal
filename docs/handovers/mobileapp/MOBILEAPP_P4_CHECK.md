# MOBILEAPP P4 independent check (offline clock + walk fixes L1-L6)

Checked 23 Dec 2026 against the uncommitted diff in the `mobileapp` worktree (HEAD 9c5c53e94).
Verdict: **send back, for one small patch.** The late-punch route is safe: nobody can punch for someone else, replay twice, or go
back more than 24 hours. Two things in it are wrong with pay data, and one existing test now fails. The patch at the end fixes M1-M3
and S1-S3. It was run in a scratch copy: 41 of 41 server tests and 12 of 12 queue tests pass.

## Findings

| # | Level | Where | What is wrong, and the proof | Fix |
|---|---|---|---|---|
| M1 | must-fix | `pb_ess_workforce/models/offline_clock.py:145-156` | A true clock-out can be refused. The code first closes the row at the **receive** time, then corrects it. The daily limit for under-18s is checked on that false long day. Reproduced: age 16, in 14 h ago, out 7 h ago, sent now. The clock-in is saved, the clock-out answers `conflict`, the phone deletes it and the row stays open. The same 7-hour row entered directly is accepted. | Write the real time directly when closing. |
| M2 | must-fix | `pb_ess_workforce/models/hr_attendance.py:47-60` | After HR corrects a clock-in to an earlier time, the "Sent late" text states a false receive time. Tapped 9:11 pm, received 9:54 pm, HR moves the clock-in 27 minutes earlier. The text becomes "The phone showed 9:11 pm. We used the time we received it, **8:28 pm**." It guesses "phone was fast" from the editable clock time. | Store a fast phone as a negative delay and read only that. |
| M3 | must-fix (test) | `pb_me_portal_website/views/pbme_chrome.xml:104`, `pb_ess_workforce/tests/test_t3b_clock.py:482` | The only new failing test, `test_t3b_3b_switch_off_page_and_home`. It looks for the text `pbme-clock`; the new empty `id="pbme-clock-result"` contains it. The product is right. The brief wanted the online tests to pass unchanged. | Change the test line (in the patch), or rename the id. |
| S1 | should-fix | `pb_me_portal_website/models/website.py:35` | The public course feedback link `/my/training/feedback/<token>`, opened signed out, now shows the whole public website menu and footer. On HEAD it had the slim bar and no footer (both fetched). The page scripts already stop without a signed-in person, so this extra check is not needed for L6. | Remove the check. Tried: slim bar back, no worker, no activity or alert call. |
| S2 | should-fix | `static/src/worker/offline_clock.js:291` | A refused punch does not say which one. The person sees only "You are already clocked out." and the saved time is gone. | "Clock out, 5:02 pm: You are already clocked out." No new words to translate. |
| S3 | should-fix | `offline_clock.py:19` | Late times are stored with parts of a second (`21:42:47.486`). Every other clock time is in whole seconds. | Drop the fraction. |
| S4 | should-fix (words) | `offline_clock.js`, `saved` | "It will be sent when you have signal" is only true while the app is open. Nothing is sent in the background on any phone (as the brief decided). A person who closes the app and does not open it for 24 hours loses the punch. | "Saved on this phone. Open the app when you have signal to send it." Needs vi and id. Not in the patch. |
| N1 | note | `offline_clock.py:79-81` | A closed day also answers "This clock time clashes with another one." The brief asked for one message. "Ask your manager" is still the right step. | Optional. |
| N2 | note | `offline_clock.js`, `if (error)` | Any server error says "Sign in again", not only an ended sign-in. The punch is kept. | Test for code 100. |
| N3 | note | `hr_attendance.py`, `late_clock.xml` | The hover text uses the viewer's zone (as briefed) and has no date. In the day sheet it sits beside times in the employee's zone, so the two can differ. | Optional. |
| N4 | note | day sheet, stock lists | In Time, HR sees the chip only after opening the person and the day. The filter is only on the two attendance lists. This follows the brief. | Owner may want more. |
| N5 | note | `offline_clock.js`, `enqueue` | With the offline card, "Clock out" is saved at one tap. The online phone Home asks "Clock out now?" first. | Optional. |
| N6 | note | `hr_attendance.py:33-41` | Two fields share the label "Sent late", which adds a warning to the upgrade log. | Optional. |

## Items

| Item | Result | Proof |
|---|---|---|
| 1 Upgrade, versions, scope | Done | Two clean upgrades. pb_ess_workforce 19.0.1.9.0, pb_me_portal 19.0.3.12.1, pb_me_portal_website 19.0.1.5.1. No edits outside these and `docs/`. |
| 2 Tests | Partly (M3) | See Tests. |
| 3 Late-punch route | Partly (M1) | See Security. |
| 4 "Sent late" for HR | Partly (M2) | Set by the server only. Seen in Chrome in the list, the form and the Time day sheet, and in the data for the correction screen. Filter found on both lists. Kept after an HR edit. Overtime lines and worked hours equal a plain row with the same times. |
| 5 Phone side | Done (S2, S4) | See Phone. |
| 6 Online clock | Done | In, out, in over HTTP from both pages; not marked late. |
| L1 Leave | Done | Tab and shortcut open `/my/work/leave`. Active there and on `/my/leave-calendar`, not on `/my/holidays`. Hidden without the module or an employee (tests). |
| L2 Undated shift | Done | `alerts.py:139`, test. |
| L3 Company name | Done | 390 px screenshot: the name is hidden on Alerts, no sideways scroll. A company with a logo keeps the logo. |
| L4 Device words | Done | "this phone" at an Android phone, "this computer" on a desktop. |
| L5 Desktop header | Done | Same card as My requests, 1280 px screenshot. |
| L6 Signed-out pages | Done (S1) | No activity, alert or worker call on the sign-in page. See Sign-in. |
| 8 Words | Done | No "Odoo" in new text or translations. All seven `.po` files parse. The new entries in `vi.po` and `vi_VN.po` are identical. |
| 9 Extras, leftovers | Done | No debug code. Extra: a cookie at sign-out that clears the saved Home facts (sensible). |

## Security (A and B are portal employees)

| Request to `POST /my/work/clock/offline` | Answer |
|---|---|
| A sends B's `employee_id`, `user_id`, `uid`, `context` | saved for A; B has no row |
| A's session, page belongs to B (`owner` = B) | `signed_out`, nothing saved |
| Signed out | session expired (code 100) |
| `text/plain` or form type from another site; preflight; GET | 415; 415 with no cross-site headers; 405 |
| Same id again; same id four times at once | `done`; one row |
| Two different clock-outs at once | one `done`, one "You are already clocked out." |
| Out listed before in | sorted; one closed row |
| In while in; out while out | `skipped`, with a message |
| Out before in; in inside an earlier shift | `conflict`, with a message |
| 30 days, 25 h, 24 h and 3 s ago | `expired`, nothing saved |
| 23 h 59 min ago | saved, marked late |
| 1 minute ahead | saved as sent, not marked |
| 10 days ahead | saved at the server's time, marked late, phone time kept |
| Closed day | `conflict`, nothing saved |
| Clock switch off; no employee linked | refused; "Ask HR to link your account..." |
| Text, negative, `NaN`, `Infinity`, list, wrong action | "This saved clock time is not valid.", no error page |
| 0 or 21 punches; the 11th call in a minute | refused; "Please wait a minute" |
| Location: company switch off / on / bad values | not kept / kept / dropped, punch still saved |
| A: read, write, create, delete on attendance; private methods; the call counter | `AccessError` |

**What the server trusts.** It trusts the phone's time inside the last 24 hours. A person can claim an earlier clock-in than the real one,
**by up to 24 hours**, by setting the phone's clock back or sending the request by hand. It cannot reach a closed day or overlap another
shift. Over 2 minutes it is marked "Sent late" with both times. Up to 2 minutes it is not marked. A phone with a wrong clock that is
slow gives a wrong time the same way. The server does not compare the phone's clock with its own at sending.

## Phone (real script in Chrome 390 px, connection cut with a local switch)

- Stored: `pbme.punch.queue.<user id>` with random id, action, time, location or empty. `pbme.account`: user id, app name, language,
  location switch. `pbme.home`: first name, clock state, next shift, annual leave days. No pay, no session secret.
- Tap with no signal: dark bar, "Saved on this phone...", "Waiting to send · 9:01 am", next button is Clock out. Opening the app again
  with no signal shows the offline Home with the same card. Back online: "Sent: clock in at 9:01 am." and one closed row.
- A's waiting punch, then B signs in: nothing sent, B has no row, A's punch stays. A signs in again: sent for A.
- Sign-in ended: "Sign in again to send your saved clock times.", punch kept, sent after sign-in.
- Sending is tried at page open, when the connection returns and every 60 seconds. This covers iPhone, by the code.
- The worker store holds six public files. It ignores every POST. Navigation rules are unchanged (Node tests).

## Sign-in (L6)

Could not reproduce the "invalid security token" with a clean cookie jar, a junk cookie, a deleted session, or with the worker, manifest,
icon, alive and alert-state calls made between opening and sending the form. All signed in; none of the calls changed the cookie. It does
appear (400) when the session cookie is replaced between opening and sending. Several local test servers on one host name share that
cookie, so this may be what the walker met. That is a guess.

## Tests

| Run | Tests | Failed | Errors |
|---|---|---|---|
| Three changed modules + `pb_me_attendance_review` | 347 | 16 | 6 |
| `pb_time_hub`, `pb_attendance_flow`, `pb_timesheet_approval`, `pb_clock`, `pb_close` | 491 | 30 | 6 |
| Scratch copy with the patch: offline, phone app, shell, switch-off | 41 | 0 | 0 |

- Run 1: **1 new (M3), 21 old**, all on the known list.
- Run 2: **0 new.** These modules are not on the old list, so every failing name was run on a clean HEAD copy, and each fails there too:
  `TestDayActions` (27; the ones read say today is a public holiday), `TestConnectorHttp` (5) and `TestDisableHttp` (2; "HTTPS required"),
  `TestAttendanceFlow.test_02_trip_and_leave_exclusion`, `TimesheetPacketCase.test_s02_approving_the_week_approves_its_overtime`.
- All new tests pass and none is skipped. Node: 35 of 35.
- Weak spots: `test_batch_order_and_failure_isolation` uses stand-ins, but the clash test covers the same on real rows. No test has an
  under-18 person, an HR edit, a closed day, or a public `/my` page, so M1, M2 and S1 went unseen.

## Decisions for the owner

1. The phone's own time is believed for up to 24 hours, always marked for HR when over 2 minutes. Keep 24 hours, or make it shorter (for example 12)?
2. A punch sent within 2 minutes is not marked, even if it was saved with no signal. Is that fine?
3. A refused punch is shown to the person once and leaves no trace for HR. Should HR see it?
4. Is it enough that HR sees "Sent late" inside a person's day, or should Time have its own filter?

## Not checked

- A real phone, an iPhone, a real loss of signal, the location question on a phone.
- The correction screen and the vi and id screens in Chrome (data and translation files only).
- In one of the browser runs the page's other scripts did not start on the very first load (no worker, no activity call). It did not
  happen again in later runs with new profiles. Cause not found.
- The live server was not touched.

## Tested patch

Applies on the current worktree with `git apply`. Bump `pb_ess_workforce` and `pb_me_portal_website` if P4 was already installed anywhere.

```diff
--- a/pb_ess_workforce/models/offline_clock.py
+++ b/pb_ess_workforce/models/offline_clock.py
@@ -17,12 +17,12 @@
     if type(ms) not in (float, int) or not 0 <= ms < 253402300800000:
         raise ValueError
-    captured = EPOCH + timedelta(milliseconds=ms)
+    captured = (EPOCH + timedelta(milliseconds=ms)).replace(microsecond=0)
     delay = (now - captured).total_seconds()
     if delay < -2147483647:  # Not representable in the seconds field.
         raise ValueError
-    # A fast phone still needs an audit trail. Store the size of the discrepancy
-    # and keep its original time, but use receipt time for the attendance.
+    # A fast phone still needs an audit trail. A negative delay says the phone
+    # was ahead. Keep its original time, but use receipt time for the attendance.
     if delay < -120:
-        return captured, now, math.ceil(-delay)
+        return captured, now, math.floor(delay)
     return captured, captured, max(0, math.ceil(delay))
 
@@ -143,15 +143,12 @@
         if action == 'in':
             values['pb_entry_source'] = 'portal'
-        # The stock toggle stamps "now". A tolerated fast clock can put the
-        # open row after now, in which case its temporary checkout would fail.
-        if opened and opened.check_in > now:
+        # The stock toggle stamps "now" first. That long temporary day can break
+        # a daily limit although the real clock-out does not, so close directly.
+        if opened:
             opened.write(dict(values, **{'out_' + k: v for k, v in geo.items()}))
         else:
             emp.invalidate_recordset(['attendance_state', 'last_attendance_id'])
-            if (emp.attendance_state == 'checked_in') != bool(opened):
+            if emp.attendance_state == 'checked_in':
                 raise ValueError
-            row = emp._attendance_action_change(geo)
-            if opened and row != opened:
-                raise ValueError
-            row.write(values)
+            emp._attendance_action_change(geo).write(values)
         return 'done', ''
--- a/pb_ess_workforce/models/hr_attendance.py
+++ b/pb_ess_workforce/models/hr_attendance.py
@@ -43,10 +43,10 @@
     def _compute_pb_sent_late(self):
         for row in self:
-            row.pb_sent_late = row.pb_in_late_seconds > 120 or row.pb_out_late_seconds > 120
+            row.pb_sent_late = abs(row.pb_in_late_seconds) > 120 or abs(row.pb_out_late_seconds) > 120
 
     def _late_details(self, side):
         captured = self[f'pb_{side}_captured_at']
         delay = self[f'pb_{side}_late_seconds']
-        if not captured or delay <= 120:
+        if not captured or abs(delay) <= 120:
             return ''
 
@@ -54,14 +54,13 @@
             return fields.Datetime.context_timestamp(self, value).strftime('%I:%M %p').lstrip('0').lower()
 
-        applied = self['check_' + side]
-        if applied and captured > applied + timedelta(seconds=120):
+        received = captured + timedelta(seconds=delay)
+        if delay < 0:
             return self.env._("The phone showed %(tap)s. We used the time we received it, %(received)s.",
-                              tap=local(captured), received=local(captured - timedelta(seconds=delay)))
+                              tap=local(captured), received=local(received))
         return self.env._("Clocked at %(tap)s on the phone with no signal. Received at %(received)s.",
-                          tap=local(captured), received=local(captured + timedelta(seconds=delay)))
+                          tap=local(captured), received=local(received))
 
     @api.depends_context('tz', 'uid', 'lang')
-    @api.depends('pb_in_captured_at', 'pb_out_captured_at', 'pb_in_late_seconds', 'pb_out_late_seconds',
-                 'check_in', 'check_out')
+    @api.depends('pb_in_captured_at', 'pb_out_captured_at', 'pb_in_late_seconds', 'pb_out_late_seconds')
     def _compute_pb_late_note(self):
         for row in self:
--- a/pb_ess_workforce/tests/test_offline_clock.py
+++ b/pb_ess_workforce/tests/test_offline_clock.py
@@ -33,5 +33,5 @@
             self.assertEqual(tap, captured)
             self.assertEqual(used, now if lag < -120 else captured)
-            self.assertEqual(delay, -lag if lag < -120 else max(lag, 0))
+            self.assertEqual(delay, lag if lag < -120 else max(lag, 0))
         for bad in (None, {}, True, '1', -1, 253402300799000, 10**100, float('nan')):
             with self.assertRaises(ValueError):
--- a/pb_ess_workforce/tests/test_t3b_clock.py
+++ b/pb_ess_workforce/tests/test_t3b_clock.py
@@ -480,5 +480,5 @@
         home = self.url_open('/my', timeout=60)
         self.assertEqual(home.status_code, 200)
-        self.assertNotIn('pbme-clock', home.text)
+        self.assertNotIn('class="pbme-clock ', home.text)
         self.assertNotIn('Clocked in since', home.text)
         self.assertNotIn('Not clocked in', home.text)
--- a/pb_me_portal_website/models/website.py
+++ b/pb_me_portal_website/models/website.py
@@ -33,5 +33,5 @@
         no website footer. Exception-safe — the page can never 500 on it."""
         try:
-            return bool(request and request.session.uid and _EMPLOYEE_PAGE.match(request.httprequest.path or ''))
+            return bool(request and _EMPLOYEE_PAGE.match(request.httprequest.path or ''))
         except Exception:               # noqa: BLE001
             return False
--- a/pb_me_portal_website/static/src/worker/offline_clock.js
+++ b/pb_me_portal_website/static/src/worker/offline_clock.js
@@ -289,5 +289,6 @@
                     const answer = answers.get(p.uid);
                     if (!answer || !["done", "expired", "skipped", "conflict"].includes(answer.result)) return true;
-                    messages.push(answer.result === "done" ? text("sent_" + p.action, time(p.captured_ms)) : answer.message);
+                    messages.push(answer.result === "done" ? text("sent_" + p.action, time(p.captured_ms)) :
+                        text(p.action) + ", " + time(p.captured_ms) + ": " + answer.message);
                     return false;
                 });
--- a/pb_me_portal_website/tests/offline_clock.test.cjs
+++ b/pb_me_portal_website/tests/offline_clock.test.cjs
@@ -159,5 +159,5 @@
     } });
     await tick();
-    assert.equal(visit.result(), "M0\nM1\nM2");
+    assert.match(visit.result(), /^Clock in, .+: M0\nClock out, .+: M1\nClock in, .+: M2$/);
     assert.deepEqual(get(app.store).map(p => p.uid), ["next"]);
 });
--- a/pb_me_portal_website/tests/test_phone_shell.py
+++ b/pb_me_portal_website/tests/test_phone_shell.py
@@ -38,10 +38,10 @@
                 self.assertEqual(leave, [('/my/work/leave', active)] if model == 'pb.ess.workforce' else [])
 
-    def test_signed_out_pages_never_start_the_employee_shell(self):
+    def test_only_employee_pages_use_the_slim_bar(self):
         for uid in (None, 7):
             for path in ('/web/login', '/vi/web/login', '/my/home', '/vi/my/alerts'):
                 req = SimpleNamespace(httprequest=SimpleNamespace(path=path), session=SimpleNamespace(uid=uid))
                 with patch.object(website, 'request', req):
-                    self.assertEqual(website.Website._pbme_bare_page(None), bool(uid and '/my/' in path))
+                    self.assertEqual(website.Website._pbme_bare_page(None), '/my/' in path)
 
 
```
