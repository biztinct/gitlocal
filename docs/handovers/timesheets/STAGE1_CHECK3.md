# TIMESHEETS stage 1 — third independent check (release gate, after fix round 2)

Checker: independent agent, 18 Dec 2026. No product code changed, nothing committed, pushed or deployed.
Method: read the round-2 diff (files changed after 16:34 by modification time: `attendance_correction_approval.py`,
`attendance_correction.py`, `attendance_fix.py`, `attendance_cockpit.py`, the JS/XML/SCSS of `pb_attendance_flow`,
migration `19.0.1.7.0`, `test_fix_route.py`, `pb_ess_workforce` portal files, `pb_me_attendance_review/review.py`,
`pb_time_hub/learn_manifest.py`, the PO files). Then proved it on copies of `ts_s1_walk`:

- `chk3_probe`: a 216-case shell probe, each case in its own savepoint and rolled back, then a headless Chrome walk.
  The walk used system Chrome through `playwright-core`, with the browser zone set to Asia/Ho_Chi_Minh.
- `chk3_mig`: the migration runs.
- `chk3_suite`: the test suites.
- `chk3_base`: the same tests with the HEAD code of the five changed modules.

All four copies and their file stores are dropped. `ts_s1_walk` was only used as a template. Screenshots were looked
at and deleted.

**Verdict: ship.** No blocker and nothing that must be fixed first.

- **A fix to your own day always waits.** This held through every door, at every size, and for every kind of person
  tried. Nobody can approve their own day, with or without a route.
- **Small fixes for others.** A manager's small fix for a report still applies at once. HR's fix on someone else's
  day still applies at once from the row.
- **Upgrade.** The migration does what the report says.
- **What reviewers read.** The day and times are local everywhere a reviewer looks, and the night-shift and
  other-zone cases read correctly.
- **Tests.** The five suites give 330 of 330 green.

The findings below are small wording points and owner notes.

## Findings (most serious first)

| # | Severity | Where | Finding | How to reproduce |
|---|---|---|---|---|
| 1 | Minor (owner decision, by design) | `biz_approval_workflow/models/seed_helper.py:325` (`set_no_approval_needed`); `attendance_correction_approval.py:627-632` (edited route left alone) | **Own-day fixes still apply at once if the company itself chose it.** This happens in two cases. (a) A company sets attendance corrections to "No approval needed". (b) A company edited its route, for example to "minutes ≥ 30". In both, an employee's 5-minute own-day fix is applied at once. This is the company's own setting, and the brief asked for edited routes to be left alone. The owner's sentence "always waits, however small" is still worth knowing against it. The portal code comment already says so (`controllers/portal.py:64-66`). | Probe: `set_no_approval_needed(company 1)`, then the worker sends a +5 min own fix through More options. State is `approved`. |
| 2 | Minor (wording) | `pb_attendance_flow/static/src/xml/pb_attendance_flow.xml:226`, fed by `_can_fix_now` `attendance_fix.py:501` | **The row hint on your own day says "May need approval."** An own-day fix now always needs approval. The hint is still right for a manager fixing a report, where a fix under 15 minutes applies at once. For the employee, an HR person or a manager on their own day, "Needs approval." would be the true sentence. | As `demo_walk_emp`, open Attendance Control. Chi Le's row says "May need approval.". Saving gives "Sent for approval". |
| 3 | Minor | `pb_ess_workforce/models/ess_workforce.py:353-355` | **The portal's "goes to your manager / HR" wording guesses the route.** It checks only that the manager has an active login that is not the person. The route also needs that manager to be allowed to hold an approval seat in the company (`_fix_manager_can_decide`, `attendance_correction_approval.py:352-358`). It also ignores an edited or "No approval needed" route. In those rare cases the form says "Send to my manager" but the fix goes to HR, or applies at once. In the normal case it is right: walked both ways. | Reading. A manager whose user belongs only to another company would show it. |
| 4 | Minor (older than this stage, now more visible) | `attendance_correction_approval.py:279-280` (fact `from_exception`) | **The approvals inbox tells HR "Raised by the system itself: Yes" for a fix a manager typed.** Every row fix and every portal fix has an `exception_kind`, so the fact is always "Yes". Something like "Started from an exception row" would be true. | Inbox, open "Attendance fix · DEMO Lan Do · Tue 15 Dec": the facts read "Raised by the system itself · Yes". |
| 5 | Minor (scope note) | `reseat_stuck_fixes` `attendance_correction_approval.py:704-713`; engine `_new_route` `biz_approval_workflow/models/engine.py:2010-2018` | **The stuck-fix move covers every company, not only upgraded ones.** It moves every `blocked` correction request whose company now has a different published route, including a company that edited its route. That is the engine's documented "nothing decided yet" door. `blocked` only ever means "nobody could be found" (`engine.py:1311, 1454, 1463`). A request that would end with nobody asked is refused and left alone (`engine.py:2067-2071`). So it does what the report says, just in every company. | Reading, plus the migration run below (moved 1, sender-only 1). |
| 6 | Cosmetic (log only) | `attendance_correction_approval.py:628-631` | The "left alone" log line says "pb_attendance_flow 1.7.0" even when the 1.6.0 script prints it. | `mig1.log`: the line appears under "Running upgrade [19.0.1.6.0>]". |

**Known items that are still open (owner-accepted or out of scope, not new):**

- The review stepper and the inbox route list name every HR person: "HR = everyone with HR or payroll rights". On the
  walk copy that is a long list with repeated DEMO names. The row and the title say "HR".
- The portal week header still shows `2026-12-14 → 2026-12-20` and takes typed `HH:MM` times.
- The draft composer (More options, before sending) still shows the stored value with a `YYYY-MM-DD HH:MM:SS`
  placeholder. Reviewers no longer see it; only the person filing a draft does.

**Not a finding.** In the probe, a worker could "write" `approval_request_id`. That field is computed and has no
stored value (`biz_approval_workflow/models/adapter.py:36-38`), so the write changes nothing. The state still read
`submitted`.

## 1. A fix to your own day always waits — proven

Shell probe on `chk3_probe` with the published route (revision 3, `needs_check = yes`), then again with company 1's
binding switched off (no route, the module's own ladder). Each case checked four things:

- the fix is `submitted`;
- the punch did not move;
- the actor holds no seat;
- the actor's own Approve is refused.

**216 cases, 215 passed.** The one "failure" is the computed-field write above.

| Who sends it (own day) | Doors × sizes | With route | No route |
|---|---|---|---|
| Employee | More options adjust +1, +14 and +15 min. Remove an open clock-in (0 min). Remove a 14-min punch. Backend form create of 1 min. Row: missing punch of 14 min, and missing clock-out +1 min. Portal: clock-in only 10 min ago, both times 14 min, clock-in later today (0 min), and clock-out only (a draft; HR then adds a clock-in and sends it) | all wait; seat = their manager | all wait; nobody can approve their own |
| Line manager (manager above) | same 12 | all wait; seat = their manager | all wait |
| Line manager, nobody above | same 12 | all wait; 41 HR seats, not them | all wait |
| HR officer (no manager) | same 12 | all wait; 40 HR seats, not them | all wait |
| Payroll manager | same 12 | all wait; seat = their manager | all wait |
| Manager who is also HR | same 12 | all wait; seat = their manager | all wait |
| Own manager (`parent_id` = self) | same 12 | all wait; HR, not them | all wait |
| Administrator (system + attendance manager) | same 12 | all wait; HR, not them | all wait (fix round 2, B3) |

**Others' days (must still apply at once):**

- A manager's 5-minute fix for a report: `approved`.
- A manager's 15-minute fix: waits for HR (41 seats, not the manager).
- HR from the row on someone else's day: `applied`.
- A manager who is HR, fixing a report from the row: `applied`.
- A manager's 10-minute fix for a report with no login: `applied`.
- No route: an administrator approves an employee's fix, and it is `approved` (the legitimate flow still works).

**Chained 14-minute cases (check 2, finding 2):**

- 10 × "clock-out +14 min" through More options: 10 × `submitted`, and the clock-out is unchanged at 04:00 PM.
- 10 back-to-back 14-minute punches on an empty own day: 10 × `submitted`, 0 punches written.
- A missing clock-out picked 14 min after the clock-in on the row: `waiting`, still open.

**Can the "own day" fact be dodged? No.**

- HR files a 5-minute draft for the worker and the worker sends it: waits. The `env.uid` at submit catches it.
- The manager files a draft and the worker sends it: waits, and the manager who filed it is not seated (HR is).
- The worker files a draft and HR sends it: waits. `create_uid` catches it.
- The manager drafts for a report, changes `employee_id` to himself, then sends it: waits.
- Changing `employee_id` after sending: refused ("A submitted correction can no longer be edited").
- An employee filing for a colleague: refused by the record rules.
- `create_uid` cannot be forged. The ORM strips it on create (`odoo/orm/models.py:4786-4808`).
- RPC writes are all refused: `state` (chain seal), `applied_direct` (fix seal), and the request's `facts` and
  `state` (engine lock).
- A user with two employees in two companies fixing the second company's day: waits.
- An employee with no login: their day is never "own day" for anyone else, which is correct.

**Other notes:**

- My team > Attendance cannot open your own day (`pb_me_attendance_review/review.py:72`).
- No other module approves a correction under `sudo()`, so the B3 change (own day refused before the `su` shortcut,
  `attendance_correction.py:154-160`) breaks no caller.

## 2. Migration 19.0.1.7.0 — proven

On `chk3_mig` the routes were put back to these states, with the module marked 1.5.0:

| Company | Route state before the upgrade |
|---|---|
| Company 1 | old default, Vietnamese title "Quản lý của họ" |
| 542 | round-1 default |
| 767 | edited (30 minutes) |
| New 768 (partner language `vi_VN`) | old English default |
| New 769 | round-1 default with Vietnamese title and label |
| New 770 | no route |

Requests in flight on the old route:

- a pending employee fix seated to the manager;
- a blocked fix by a person with no manager;
- a manager's own fix for a report, with only the sender seated;
- a 5-minute own-day fix already applied under the old rule.

Then `-u pb_attendance_flow`:

- The 1.6.0 script logged `{1: 'changed', 542: 'changed', 767: 'edited', 768: 'changed', 769: 'changed', 770: 'none'}`
  plus the "left alone" line for 767.
- The 1.7.0 script logged `{1: 'current', 542: 'current', 767: 'edited', 768: 'current', 769: 'current', 770: 'none'}`
  and `stuck fixes moved {'moved': 1, 'left': 0, 'sender_only': 1}`.

Results:

- **Step words.** Companies 1, 768 and 769 got "Quản lý trực tiếp hoặc Nhân sự", with the Vietnamese label. 542 got
  "Their manager, or HR".
- **New revisions.** Each changed company got a new published revision with `needs_check = yes`, and the old revision
  was superseded. The edited route 767 was untouched.
- **The request in flight** kept revision 3. The manager approved it and it applied (04:30 PM).
- **The blocked fix** moved to revision 4 with 36 HR seats. HR approved it and it applied.
- **The sender-only fix** was left exactly as it was, as the report says.
- **Running twice.** `upgrade_default_routes` + `reseat_stuck_fixes` twice more: `current` everywhere, 0 moved.
- **Coming from 1.6.0.** Company 542 was put back to the round-1 route and the module marked 1.6.0. Only the 1.7.0
  script ran: `{542: 'changed'}`, the rest `current`.

Not done: a fresh install of the whole module set on an empty database. The seed path (`_approval_seed_default`
publishes `default_definition`) was read; check 2 simulated it.

## 3. Administrator refusal with no route

- The refusal does not break the legitimate flows: an administrator approving someone else's fix with no route →
  `approved`.
- `test_20` adds the case, and no existing assertion was changed to make room.
- In `test_attendance_flow.py` the only change against HEAD is still the round-1 `setUpClass` binding switch-off.
- `test_fix_on_row.py` was not touched this round (modified 12:53).
- In `test_fix_route.py`:
  - tests 15–23 are new;
  - test_01 now expects the new rule (`needs_check`), which is the intended change;
  - test_08 gained the round-1 cases;
  - nothing was deleted, and the only `skipTest`s are environment guards (missing module or language, midnight,
    past days).

## 4. What a reviewer reads — proven in Chrome

Walk at 1440 and 1280 px, as HR, the manager and the employee, with the browser in Ho Chi Minh City time. A Sydney
person (DEMO Khanh Bui) was reviewed by an HR reviewer in Ho Chi Minh City time.

**HR, Review summary:**

| Person | What the summary shows |
|---|---|
| Lan Do, night shift | "Add a punch · Clock in 10:00 PM · Clock out 06:00 AM, Wed 16 Dec · Ho Chi Minh City time (GMT+7) · Reason Forgot to clock". Heading "DEMO Lan Do / Tue 15 Dec", no ATC number. |
| Khanh Bui, Sydney | "Clock in 11:25 AM · Clock out 08:30 PM · Sydney time (GMT+11)". The day's punches read "11:25 AM → —". |

**Approvals inbox:**

- The titles read "Attendance fix · DEMO Lan Do · Tue 15 Dec".
- Chips for Lan Do: "Day: Tue 15 Dec · Minutes: 480 · Clock in: 10:00 PM · Clock out: 06:00 AM, Wed 16 Dec · Time
  zone: Ho Chi Minh City time (GMT+7)".
- Chips for Khanh Bui: "… Time zone: Sydney time (GMT+11)".
- The rule line reads "Included: Their own day, or 15 minutes or more is yes."
- The facts show "A fix to their own day · No".

**"Approved, not saved"** (DEMO Dung Pham set to age 16; the manager saved 06:00 AM – 08:00 PM; HR approved):

- HR's row shows the pill "Approved, not saved" with "This fix was approved, but it could not be saved: DEMO Dung Pham
  is under 18: daily working time is capped at 8 h (Vietnam Labor Code). This day totals 14.0 h. DEMO Walk Manager can
  withdraw it and save times that fit." There is no Review button.
- The manager's row ends "… Withdraw it, then save times that fit." with Withdraw.

**Employee:**

- The boxes are blank (`""`).
- Keyboard Enter opens the picker: hours 01–12, minutes in 5s, "1 minute earlier/later", AM/PM, Clear, Done.
- 07:30 AM – 07:40 AM → toast "Sent for approval: DEMO Chi Le, Tue 15 Dec." with Undo.
- The row then reads "Waiting for approval · DEMO Walk Manager" with Withdraw. Stored: `own_day = true`, 10 minutes,
  pending.

**Manager:**

- Review of Chi Le's fix shows the summary 07:30 AM / 07:40 AM in Ho Chi Minh City time. "Approve & apply" → "Done.".
- Hoa Dang with "Use shift times" → 07:30 AM / 04:30 PM → "Sent for approval: DEMO Hoa Dang, Mon 14 Dec." The row
  reads "Waiting for approval · HR" with Withdraw.
- The recent list reads "Saved in the last 10 minutes · 1", then "DEMO Hoa Dang Mon 14 Dec 07:30 AM – 04:30 PM
  Waiting Undo".

**Portal:**

- Chi Le: "This goes to your manager…" / "Send to my manager".
- DEMO Walk HR (no manager): "This goes to HR for approval…" / "Send for approval".
- A clock-in-only fix 10 minutes ago gave "Your fix request was sent for approval." Stored: pending, own day.

**Keyboard focus:** a solid 2 px `#5A4BB0` outline on Approve & apply and on Withdraw.

**Text scan of every page at both widths:** no "Odoo", no seconds, no 24-hour time, no `ATC/`, no `needs_check`, no
"UTC", none of the removed helper sentences. The one hit is the known portal week header ISO date.

**Layout and console:**

- No page overflow at 1440 or 1280, the drawers included.
- The console is clean, after filtering the copy's missing-file 500s.
- The Time hub's Timeline, Hours grid, Exceptions, Import and Time clocks tabs load clean.

**Contrast (rendered):**

| Text | Ratio |
|---|---|
| Review kind | 6.84:1 |
| Review labels and zone (12 px) | 4.76:1 |
| Review times | 17.26:1 |
| "Approved, not saved" pill | 5.58:1 |
| Reason sentence | 6.45:1 |
| "Waiting for your approval" pill | 6.23:1 |
| Zone line and row zone | 6.45:1 |
| Recent line | 17.26:1 |
| Recent times | 6.45:1 |
| Inbox chips (10.5 px, existing inbox style) | 5.53:1 |

## 5. Regressions — the suites, my own run

`-u biz_approval_workflow,pb_attendance_flow,pb_close,pb_me_attendance_review,pb_time_hub,pb_ess_workforce,pb_wf_kit`
with `--test-tags` for the five modules plus `pb_ess_workforce`, on a copy of `ts_s1_walk`:

| Module | Tests | Result |
|---|---|---|
| biz_approval_workflow | 112 | green |
| pb_attendance_flow | 73 | green |
| pb_close | 104 | green |
| pb_me_attendance_review | 9 | green |
| pb_time_hub | 32 | green |
| **Five suites** | **330** | **0 failed, 0 errors** (matches the report) |
| pb_ess_workforce | 139 | 8 failed, 1 error |

**The `pb_ess_workforce` problems are not caused by this change.** The same tests were run with the HEAD code of all
five changed modules on a fresh copy of the same database. That run gave **9 failed, 2 errors of 139**. This change's
9 are a subset of those 11; it removes two (`test_request_fix_files_a_correction_for_me_and_submits_it`,
`test_the_cockpit_renders_the_badge_behind_a_presence_guard`).

What the 9 are:

- The clock-page, "ask again" and half-day page tests get the copy's DEMO privacy-notice page instead of the page.
- The half-day leave counts differ on this database.

These are about the walk copy, not the code. The builder's report did not run this module's suite; it should be
counted on the release clone.

## 6. Release readiness

- **Versions above HEAD:**

  | Module | HEAD | Now |
  |---|---|---|
  | `pb_attendance_flow` | 19.0.1.4.0 | 19.0.1.7.0 |
  | `pb_ess_workforce` | 19.0.1.7.3 | 19.0.1.7.5 |
  | `pb_me_attendance_review` | 19.0.1.1.1 | 19.0.1.1.3 |
  | `pb_time_hub` | 19.0.1.6.7 | 19.0.1.6.10 |
  | `pb_wf_kit` | 19.0.1.5.2 | 19.0.1.6.1 |

- **Modules with changed files (for the release command):** `pb_attendance_flow`, `pb_ess_workforce`,
  `pb_me_attendance_review`, `pb_time_hub`, `pb_wf_kit`. `biz_approval_workflow` and `pb_close` are unchanged.
- **Language files:** all five parse with polib and with the server's own PO reader. No duplicates, nothing
  untranslated, no "Odoo" in any msgstr, no placeholder mismatch:

  | File | Entries |
  |---|---|
  | `pb_attendance_flow/i18n/vi_VN.po` | 470 |
  | `pb_wf_kit/i18n/vi_VN.po` | 55 |
  | `pb_time_hub/i18n/vi_VN.po` | 32 |
  | `pb_ess_workforce/i18n/vi_VN.po` | 322 |
  | `pb_ess_workforce/i18n/vi.po` | 139 |

  Every round-2 string checked has its Vietnamese entry: the rule, the facts, the "approved, not saved" sentences,
  the chips, the portal sentences and buttons.
- **`git status`:** only the stage-1 files and the handover documents. The new `__pycache__` folders under
  `migrations/` are ignored by `.gitignore:3`. No screenshots, customer names, data or secrets. The demo names are
  `DEMO`-prefixed.

## Could not check

- The live databases: how many sender-only stuck fixes exist (the 1.7.0 log line `sender_only` will say), and how many
  people hold HR or payroll rights.
- The Vietnamese screens in the browser. A language switch by SQL did not reach the running server's cache. The PO
  entries and the builder's shell check of the Vietnamese words stand.
- A fresh install of the whole module set on an empty database.
- The 400-row timing (not re-measured since check 2).
