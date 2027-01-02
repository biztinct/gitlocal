# TIMESHEETS stage 1 — second independent check (after fix round 1)

Checker: independent agent, 18 Dec 2026. No product code changed, nothing committed, pushed or deployed.
Method: line-by-line read of the uncommitted diff (`pb_attendance_flow` approval binding, correction, fix, cockpit,
exception, migration, tests; `pb_me_attendance_review/review.py`; `pb_ess_workforce/controllers/portal.py`;
`biz_approval_workflow` and `pb_close` are unchanged — `git diff HEAD` is empty for both). Throw-away `odoo-bin shell`
probes (each in its own savepoint, rolled back) and a headless Chrome walk (playwright-core + system Chrome) on copies of
`ts_s1_walk`: `chk2_a` (probes + browser), `chk2_mig` (migration), `chk2_base` / `chk2_after` (suites). All four copies
and their file stores are dropped. `ts_s1_walk` was only used as a template; it is as it was. Screenshots were looked at
and deleted.

Environment note: the first browser login of each `demo_walk_*` user overwrote that user's time zone with the
browser's (standard first-login behaviour, `base/models/res_users.py:771-774`, the users had no `login_date`). On
`chk2_a` that moved DEMO Chi Le to Sydney time until I set it back and pinned the browser to Asia/Ho_Chi_Minh. Not this
change, but anyone walking `ts_s1_walk` from a Sydney browser will see the same.

**Verdict: fix first (one small item), then ship.** The fix round does what was asked. A manager's fix now goes to HR,
an added clock-out counts its full length through every door, nobody approves their own fix or a fix to their own day
on the route, the migration is safe, and 321 tests pass. The one item to fix before release: HR now approves every
manager's fix through **Review**, and that screen shows the stored UTC time (a 07:30 AM fix reads `2026-12-14 00:30:00`).
The "under 15 minutes" rule is still an open owner decision. It can be chained without limit (measured below).

## Findings (most serious first)

| # | Severity | Where | Finding | How to reproduce |
|---|---|---|---|---|
| 1 | **Should fix — do before release** | `pb_attendance_flow/models/attendance_cockpit.py:691-692` (`_fmt`), shown by `xml/pb_attendance_flow.xml:415`; same in the inbox detail `models/attendance_correction_approval.py:332-337` | **The approver sees UTC clock times.** The new row sends HR (and a manager, for an employee's fix) to **Review**, which opens the old composer. Its Check-in / Check-out boxes show the stored UTC value as a raw 24-hour timestamp. A fix picked as 07:30 AM – 04:30 PM in Ho Chi Minh City reads `2026-12-14 00:30:00` / `2026-12-14 09:30:00`: 7 hours off, with seconds and an ISO date. The approvals inbox chips (`str(self.new_check_in)`) show the same raw value. The code is older than this stage. But the fix round makes this the screen where HR approves every manager's fix, so HR is asked to approve times that look wrong. It also breaks the owner's time-format rule. | As `demo_walk_mgr`, save DEMO Hoa Dang, Mon 14 Dec, 07:30 AM – 04:30 PM. As `demo_walk_hr`: the row shows "Waiting for your approval", then Review. The composer shows `2026-12-14 00:30:00` and `2026-12-14 09:30:00`. Seen the same way as the manager reviewing an employee's fix. |
| 2 | **Open owner decision (measured)** | rule: `attendance_correction_approval.py:62, 90-92`; measure `:161-176` (adjust = sum of the changes), `:150-160` (create), `:145-149` (delete) | **The "small fix" rule can be chained without limit on your own day.** Each fix under 15 minutes is applied at once, and nothing limits how many. Measured as `demo_walk_emp` on own days, all applied with no approval: **10 × "clock-out +14 min"** through More options raised one record from 9.17 h to **11.5 h** (+140 min). **10 back-to-back 14-minute punches** on an empty day added **2.33 h**. On the row, a missing clock-in **and** clock-out of 07:30–07:44 AM is applied at once and clears the exception. A missing clock-out picked 14 minutes after the clock-in is applied at once too. Further 14-minute moves then grow the day. About 37 saves make a full fake day. Related doors with the same rule: the portal **Request a fix** with only a clock-in up to 14 minutes ago, or later today, is applied at once (`create` with an open punch counts `now − clock-in`, and a future time counts 0). Removing your own **open** punch counts 0 and is applied at once. The fix round closed the zero-minute added clock-out. Everything here is the route's own condition, which the report lists as open item 1. | Shell probes L, L2, L3, B2, M, M3, N (rolled back). |
| 3 | Should fix (owner decision) | `attendance_correction_approval.py:71-74, 238-258`; reminders `biz_approval_workflow/models/engine.py:2371-2377` | **"HR" means every active internal user with attendance officer, attendance admin, payroll manager or HR manager rights.** In DEMO Farms that is **36 people** (35 when HR itself sent it in). Each gets a seat and the item in their approvals inbox. Once the step is overdue, the engine queues one reminder per open seat, so 36 reminders per late manager fix. The composer's stepper lists all 36 names in one paragraph. The row itself just says "HR", which is good. No mail activities or notifications are created on submit (counted: 0 / 0). Consider a named HR group or role (People & backups) instead. | Manager saves any report's day; count the open seats: 36. |
| 4 | Should fix | `attendance_fix.py:546-549` (`_waiting_who` else branch); apply refusal `attendance_correction_approval.py:366-383` | **"Approved but could not be applied" shows as "Waiting for approval · HR" for ever.** For example, a manager saves 06:00 AM – 08:00 PM for an under-18 worker and HR approves. The request ends `approved`, and its block reason says the 8-hour young-worker cap refused it. The fix stays `submitted`. The row still says "Waiting for approval · HR" to the manager and to HR, gives no reason, and HR gets no Review button. Only Withdraw moves it on. A locked day hits the same path. The engine behaviour is older; the row's wording is new. | Probe R1: set DEMO Binh Tran's birthday to age 16, manager saves 15 Dec 06:00 AM – 08:00 PM, HR approves. Both rows show "Waiting for approval · HR". |
| 5 | Should fix (pre-existing, owner rule) | `pb_attendance_flow/models/attendance_correction.py:146-147` | **On a company with no published route, a system administrator can approve and apply a fix to their own day.** The module's own ladder keeps its "admin excepted" rule. The owner's rule is "nobody, whatever their groups". With the route (every current company) the engine refuses them: checked, "This step is not waiting for you". New companies get the route only when the seed runs (`post_init_hook`). No hook runs it when a company is created later. | Probe P: bindings off, a `base.group_system` user files an own-day fix in the composer, presses Approve: applied. |
| 6 | Minor | `attendance_correction_approval.py:452-457` | The upgrade publishes the new step with English words ("Their manager, or HR"). A company whose old route was laid in Vietnamese ("Quản lý của họ") is still recognised and changed, which is right, but its step title turns English. | `chk2_mig`: Vietnamese title on company 1, upgrade → title "Their manager, or HR". |
| 7 | Minor | `pb_time_hub/learn_manifest.py:170` (en + vi) | The lesson says a fix to your own day goes to your manager "and the recorded hours stay as they were until then". That is not true for a fix under 15 minutes (finding 2). | Read. |
| 8 | Minor (known, report §open 3) | `pb_ess_workforce/views/portal_templates.xml:314, 331` | The portal still says "This goes to your manager" and "Send to my manager". The confirmation is now honest: "Your fix request was sent for approval." / "Your fix was saved." (walked, both seen in the right case). | Portal, My Timesheet. |
| 9 | Minor | `attendance_fix.py:699-733` | `fix_times` reads the officer cohort and the exceptions for the whole span between the earliest and latest item date. One crafted call with a 2020 item and a 2026 item makes the exception engine scan years. Only officers can do this. | Reading. |
| 10 | Minor (pre-existing) | `attendance_correction_approval.py` migration scope | Manager fixes that were already "Stuck" before the upgrade keep the old revision and stay stuck. They must be withdrawn and sent again. The report says so. I could not count them on the live databases. | Reading. |

### Checked and holding (no finding)

**Who can approve or apply what.** These probes ran on `chk2_a` with the new route and were rolled back:

| Who sends the fix | Day | Result | Who sits in the approval seat | Who is refused |
|---|---|---|---|---|
| Employee | Own, missing clock-in and clock-out | waits, 540 min | their manager only | the employee ("This step is not waiting for you"), HR who is not seated ("top-secret records") |
| Employee | Own, missing clock-out | waits, **545 min** (it used to count 0) | their manager | — |
| Line manager | A report's missing punch, and a report's missing clock-out | waits; row says "HR" | 36 HR people; not the manager, not the employee | manager through `correction_action`, `action_approve` and `_apply_direct`; the employee |
| HR | Approves the manager's fix | applied, source "correction" | — | — |
| Line manager | Own day, no manager above them | waits | HR | the manager |
| HR | Own day, missing punch and missing clock-out | waits | 35 others; not HR themselves | HR through approve and `_apply_direct` ("You cannot fix your own day") |
| HR | Someone else's day, from the row | applied at once (`applied_direct`) | no request | — |
| HR | Someone else's day, through the composer | waits | that person's manager | — |
| Manager who is also HR | A report | applied at once (owner decision: HR applies at once) | — | — |
| Manager who is also HR | Own day | waits | HR, without them | — |
| Employee whose manager is themselves | Own day | waits | HR, without them | — |
| Two managers | Each other's day | the fix to B's day, where B's manager is the sender, goes to HR | — | B (the subject) |
| System administrator, with the route | Own day | waits | HR | the administrator |

- **Who lands in the HR seat.** Excluded: an archived user, a user who belongs only to another company, portal accounts
  (`share` filter), the filer, the sender and the person whose day it is. Included: a user from another company who also
  has access to this one (`_can_hold_approval_seat`). That is correct.
- **The honest "stuck" case.** When everyone else in the pool is archived, HR's own-day fix shows **Stuck** with
  "Nobody else in HR or payroll can approve this fix…". A manager's fix with exactly one other HR person gets that one
  seat.
- **The sudo read added in `_correction_minutes`** (`attendance_correction_approval.py:144`) only reads one punch to
  return a number. It cannot write anything. `_check_coherent` still refuses a target punch that belongs to someone
  else, and creating a fix is still limited by the record rules. The punch write at apply time was already sudo before
  this change (`attendance_correction.py:263-307`).
- **An added clock-out counts its full length through every door:**
  - the row: 545 min;
  - the composer (More options): 545;
  - the backend form path (`create` + `action_submit` as the employee): 545;
  - the My team > Attendance shape (adjust with both times, sent by an attendance manager for a report): 545, and it
    goes to the report's manager;
  - the portal has no adjust door; it creates only (finding 2 covers its clock-in-only case).
- **Withdraw.** The manager withdraws, and the request is cancelled; HR's approve is then refused. The composer flags
  for the manager who sent the fix are all False, so there is no Approve button.
- **Engine conflict rule.** Unchanged (`engine.py:717-724`). Every refusal above came from the engine itself.

## Migration (finding area 2)

On `chk2_mig` the three companies were put back to the old published route. Company 1's step title was set to the
Vietnamese "Quản lý của họ", company 542's condition was edited to 30 minutes, and company 767 was left with no
published route. `pb_attendance_flow` was then marked 1.5.0 and upgraded with this code.

- Log: `correction routes {1: 'changed', 542: 'edited', 767: 'none'}`, plus the "left alone" line for DEMO Builder Empty.
- Company 1 got revision 2 (published, adapter slot `manager_or_hr`); revision 1 was superseded, not edited. Its binding
  note was updated. The edited route and its note were untouched.
- Running `upgrade_default_routes` twice more gave `{1: 'current', 542: 'edited', 767: 'none'}`. Nothing new was
  published.
- **Fresh install.** A new company seeded the way `post_init_hook` does gets the new route, in English and with a
  Vietnamese context, and `_upgrade_default_route` then reports `current`.
- Side note (pre-existing): `seed_all` catches exceptions without a savepoint. One company failing makes the rest of the
  loop fail. It is only reachable on install.

## First check's findings — status

| # (STAGE1_CHECK) | Status | Proof |
|---|---|---|
| 1 Missing clock-out applied at once | **Fixed** | Employee's own day waits for the manager (545 min). The manager's fix and HR's own day wait for HR. Tests `test_fix_route` 02–06 pass. The under-15-minutes rule remains (finding 2). |
| 2 Legal given name leaks to managers | **Fixed** | With `pb_legal_first_name='SecretGiven'` and `barcode='SECRETBC'`, the manager's row gives `first_name` "DEMO Dung Pham", an empty code and the public avatar. HR gets both values. The manager's rows list only self + direct reports; the employee sees only themselves. |
| 3 Manager's fix "Stuck" | **Fixed** | Manager's row: "Waiting for approval · HR" + Withdraw. HR's row: "Waiting for your approval" + Review, then Approve & apply, then "Done.", and the row leaves. Seen in Chrome. |
| 4 Undo only 4 seconds | **Fixed** | The toast stays about 8 s, and was still there after 10 s with the mouse on it (gone 9 s after leaving). "Saved in the last 10 minutes · N" survives a reload. It lists only the caller's own fixes: the manager's list is empty while HR has one. At 9.5 min it is still listed (30 s left); at 10.5 min it is gone and undo is refused with a plain sentence. Undo from the line brings the row back with blank boxes. |
| 5 Undo ignores a later clock-in change | **Fixed** | Moving the clock-in after a clock-out fix gives "These times were changed after the fix…". Undo on an untouched punch restores it open, with the source back to `grid` exactly. Undo of a create fix after its clock-out moved is refused. |
| 6 Night shift wrong night / 24 h punch | **Fixed** | Lan Do 10:00 PM–06:00 AM shift: 12:30 AM–06:00 AM is stored 16 Dec 00:30–06:00 local, with the hint "Clock in and out are after midnight." on the row. 10:00 PM–10:00 PM and 06:00–06:00 give "Clock out must be after clock in." 05:30→05:00 is refused. 09:00 PM→05:00 PM gives "That makes 20 hours…". Day 07:25 AM→11:55 PM gives "That makes 16.5 hours in one clock record. A record can be at most 16 hours, so check the times." 12:00 AM–11:59 PM gives "24 hours". |
| 7 Raw error text | **Fixed** | A blocked `get_control_data` shows "The exceptions could not be loaded · Check your connection, then try again. · Try again". |
| 8 "See the hours grid" | **Fixed** | Next week shows "All clear" with the button, which switches to the Hours grid tab (`is-on`). |
| 9 Zone label uses today's offset | **Fixed** | For a Sydney person: 14 Dec and 4 Oct read GMT+11; 10 Jun and 5 Apr read GMT+10. |
| 10 DST times silently moved | **Fixed** | 4 Oct 02:30 AM: "…does not exist on Sun 4 Oct, because the clocks moved forward that night. Pick another time." 5 Apr 02:30 AM: "…happens twice…". The Vietnamese text is translated. |
| 11 400-row speed | Partly (reported ~12 %) | Not re-timed. |
| 12 `undo_fix` bad ids | **Fixed** | `['x', True, None]` each give "This fix could not be found."; unknown ids give "This correction no longer exists."; `'123'` is now one id. |
| 13 English server text for Vietnamese users | **Fixed** | Day names, the DST sentences and the zone ("Giờ TP Hồ Chí Minh (GMT+7)") are Vietnamese for a `vi_VN` reader. |
| 14 Route-applied undo leaves request "applied" | Not fixed (accepted, report open 2) | Reading. |
| 15 Old composer shows ATC and ISO date | Not fixed (known) | Now more visible: finding 1 above (UTC times). |
| 16 Focus ring / minutes by keyboard | **Fixed** | Settled ring on Save times, Withdraw and Review: solid 2 px `#5A4BB0`, offset 2 px (6.84:1). A reading taken immediately after Tab shows the transition (3 px white), as the report says. Each picker grid has one tab stop; Enter on an hour moves to the minutes; Esc returns focus to the box. |
| Minors (young worker) — "not checked" last time | **Holds** | HR on the row, minor 14 h and 9 h: refused with the law sentence (cap 8 h). Manager's fix: see finding 4. |

## Regressions (the five suites)

My own runs, at the same time, on two copies of `ts_s1_walk`:

- **Base** = HEAD code for the five changed modules (from `git archive HEAD`), with the old route put back.
- **After** = this worktree.

| Module | Base | After |
|---|---|---|
| `biz_approval_workflow` | 112 | 112 |
| `pb_attendance_flow` | 36 | 64 (36 + 14 `test_fix_on_row` + 14 `test_fix_route`) |
| `pb_close` | 104 | 104 |
| `pb_me_attendance_review` | 9 | 9 |
| `pb_time_hub` | 32 | 32 |
| **Total** | **1 failed, 3 errors of 293** | **0 failed, 0 errors of 321** |

- **Base failures.** `TestAttendanceFlow.test_04` FAIL, and test_05, test_07, test_13 ERROR. **The "321 pass" claim is
  confirmed.**
- **How the four were fixed.** Diffing `tests/test_attendance_flow.py` shows one change only: `setUpClass` switches off
  the `correction` bindings inside the test transaction, with a comment. No assertion was removed or weakened, and no
  test was deleted or skipped. The log shows no skips in these classes. The four now test the module's own ladder, which
  is still what a company without a route uses. The route itself is covered by `test_fix_route`.
- **Honest, with one note.** Because the bindings are off, these four no longer show that the ladder and the route agree.
  For example, the ladder's admin exception (finding 5) is never checked against the route.

## Screen (Chrome, headless, Asia/Ho_Chi_Minh, 1440 and 1280 px)

- **HR, Time hub → Exceptions.**
  - Zone line "Times follow each person's work schedule: Ho Chi Minh City time (GMT+7)". Empty boxes are truly blank
    (`""`).
  - Keyboard only: Enter opens the picker, Arrow keys move, Enter picks, Tab to Done, Esc returns focus, Tab to Save
    times, Enter.
  - Toast "Times saved for DEMO Giang Vo, Thu 17 Dec." with Undo. The badge went from 9 to 8 without a reload, and the
    "Saved in the last 10 minutes · 1" line appeared.
  - Use shift times filled 07:30 AM / 04:30 PM.
  - The No clock-out row showed 07:25 AM locked and saved with one pick.
  - Error row: 05:00 PM → 08:00 AM gave "Clock out must be after clock in." with both boxes marked. The picks survived
    another row's save.
  - Empty state, error state and "See the hours grid" all worked.
- **Line manager, Attendance screen.**
  - "Sent for approval: DEMO Hoa Dang, Mon 14 Dec." The row reads "Waiting for approval · HR" + Withdraw.
  - The recent list shows the fix with a "Waiting" pill and Undo.
  - For an employee's fix the manager sees "Waiting for your approval" + Review, then Approve & apply, and the punch is
    written 07:30 AM–04:30 PM local.
- **Employee.**
  - "Waiting for approval · DEMO Walk Manager" + Withdraw, then "Withdrawn. You can fix the day again."
  - The row's hint reads "May need approval.".
- **Other screens load with no console errors:**
  - Portal My Timesheet: "Request a fix" worked and showed "Your fix request was sent for approval.".
  - My team > Attendance (empty, "No days here").
  - The standalone Attendance flow, as HR and as the manager.
  - The Time hub's Timeline, Hours grid, Import and Time clocks tabs.
- **Text scan of every page and width.** No "Odoo", no 24-hour time, no ISO date, no seconds, no "ATC/". None of the
  removed sentences: "Did not work that day?", "Type a time", "at once" cards, "730a". The exception is the composer
  behind Review and More options (finding 1). No page overflow at 1280 or 1440. Console clean apart from the known
  missing-filestore 500s, which were filtered.
- **Contrast** (measured on the rendered page):

  | Text | Ratio |
  |---|---|
  | Recent line | 17.26:1 |
  | Recent day and times | 6.45:1 |
  | Zone line | 6.45:1 |
  | "Waiting for approval · HR" / "Waiting for your approval" pill | 6.23:1 |
  | Kind pill | 5.58:1 |
  | Chip counts | ≥ 5.78:1 |
  | Withdraw | 6.45:1 at rest and on hover |
  | Review | 15.08:1, or 12.73:1 on hover |

- **Translation files.** All parse with polib, with no duplicates, nothing untranslated, no "Odoo" in any msgstr and no
  placeholder mismatch:

  | File | Entries |
  |---|---|
  | `pb_attendance_flow/i18n/vi_VN.po` | 458 |
  | `pb_wf_kit/i18n/vi_VN.po` | 55 |
  | `pb_time_hub/i18n/vi_VN.po` | 32 |
  | `pb_ess_workforce/i18n/vi_VN.po` | 320 |
  | `pb_ess_workforce/i18n/vi.po` | 137 |

  New strings checked by hand: the portal sentences, "HR", and the stuck sentence.

## Could not check

- The live databases: how many people hold the HR / payroll groups there (finding 3), and whether any manager fixes are
  already stuck (finding 10).
- The Vietnamese screen in the browser. Only the server sentences and the language files were checked.
- A fresh install of the whole module set on an empty database. The seed was simulated on new companies instead.
- The 400-row timing was not re-measured.
- The approvals inbox screen itself. Finding 1's inbox part is from reading `_approval_detail`.
