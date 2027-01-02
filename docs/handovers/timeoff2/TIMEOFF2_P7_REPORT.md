# TIMEOFF2 P7 — report ("By person" first; "Fix this" for a holiday that cannot be added yet)

Built from `TIMEOFF2_P7_HANDOVER.md` against `TIMEOFF2_LEDGER.md` (R1–R15, O1–O14, A1–A28, G1–G55). Worktree `timeoff2`,
rebased on `origin/19.1` (`293487bf0`); local only: nothing pushed, nothing released, no server touched.

Hero moment, as built: in the Holiday calendar review a holiday shows "Cannot be added yet". HR presses **Fix this**. A
panel says "Why Tet cannot be added yet" and, per request in the way, one plain sentence ("Vina has a request for 4 days
of Annual leave once this holiday is counted (Mon 8 – Fri 12 Feb), but only 2 days left…") with three buttons: **Add 2
days to Vina's balance** (reason prefilled, editable, required), **Open the request** (refuse it with a reason through the
existing queue) and **Leave it for now**. After a press the panel reads again; when nothing blocks the holiday it says
"Tet can be added now" and the review row is ticked in place. Nothing is ever added or changed automatically.

## Commits

| Commit | What |
|---|---|
| `61be58675` | handover (architect) |
| `391bf041e` | A — Leave calendar opens on "By person" (O14); Learn anchor text |
| `728c1d576` | B — `catchup_blockers`, the review's check made stock-exact, the panel, the writers' plain refusal |
| `f21aa7b76` | C — Vietnamese + Indonesian words, 19 tests |
| `e20970c7a` | test: the review's blocked-check agrees with stock in both directions (deviation 1) |
| `8ee349fe6` | ledger O13, O14, G51–G55 |
| (this commit) | this report |

## What was built (files)

| Part | Files |
|---|---|
| A. View order + default | `pb_timeoff/static/src/js/timeoff_calendar.js:29-42` (`VIEWS = ["person","month","dept"]`, `DEFAULT_VIEW = "person"`, both fallbacks of `recallView()`; a remembered view still wins), the `views` getter; `timeoff_calendar.xml`. The Calendar › Leave calendar door in pb_hiring and the `tab_calendar` verb are unchanged. `pb_learn/static/src/anchors.json:1770` (wf-leave-calendar description) |
| B. Server read | new `pb_timeoff/models/holiday_blockers.py`: `catchup_blockers` :289 (same gate as the review + `_require_fix_gate` :95), `_blocking_groups` :124, `_group_refused` :165, `_probe_allocation` :190, `_short_by` :230, `_who_decides` :269 (P3's "waiting for <name>"), `_blocker_cards` :342 |
| B. The review's check | `pb_timeoff/models/holiday_catchup.py`: `_place_holiday` :106 (new), `_would_refuse` :142 now runs with the holiday in place (deviation 1) |
| B. Writers | `holiday_blockers.py`: `PbHolidayBlocked` :69 (a `UserError` carrying the panel target in `context`, G53), `_blocked_error` :407, overrides of `_create_row` :447 / `_create_one_row` :465 / `add_many` :483 / `remove` :495. Reached by Add a day (`pb_holidays.py:448/524`), Paste a list (`:574`), import publish (`holiday_journey.py:205`) and the review's own apply (`holiday_catchup.py:496`) |
| B. Add days seam | `pb_timeoff/models/timeoff_records.py:556` `change_balance(…, valid_from=False)`: an EARLIER first day for the added days (never later than today), so the days reach a request that started before today |
| B. Screen | new `pb_timeoff/static/src/{js,xml,scss}/timeoff_fix.*` (`PbtoHolidayFix`, `blockedPayload`); `timeoff_holidays.js:276-` + `.xml` ("Fix this" on a blocked review row, tick in place); `pb_holidays.js:24,74` + `.xml` (the writers' dialog: plain sentence + "Fix this") |
| C. Words | `pb_timeoff/i18n/{vi_VN,id_ID}.po` +31 entries each |
| C. Tests | new `pb_timeoff/tests/test_timeoff2_p7.py` (20 tests) |

Versions: `pb_timeoff` **19.0.1.23.0**, `pb_learn` **19.0.20.13.42**. No new field, no data file, no migration. New asset
files `timeoff_fix.{js,xml,scss}` (in the manifest), existing asset files changed → clear the asset cache and restart.

## The exact stock condition that refuses (handover §2)

Stock's holiday re-count (`hr_holidays/models/resource.py` `_reevaluate_leaves`) writes `state='confirm'` on EVERY request
of the company over the holiday's dates, outside its own try, and `hr.leave.write` runs `_check_validity`
(`hr_holidays/models/hr_leave.py:806`); one refusal stops the whole holiday write (G28). Per kind that
`requires_allocation`, per (kind, first day), per person:

- no allocation of that kind valid on the request's first day at all → "You do not have any allocation…";
- a kind that may go below zero (`allows_negative`): refused when the remaining balance on that day is below
  `-max_allowed_negative`;
- any other kind: refused when the request adds "excess" days to the balance.

States: waiting, first approval and approved all count. A kind with no allocation needed never blocks. Accrual plans count
through the same numbers (what has built up by that day). P5's corrections count like taken leave (G44). The check runs
**with the holiday in place** — the request's days are counted again first (G51).

## Deviations from the handover

1. **The review's blocked-check changed (already live since P4).** P4 checked a request's days as they stood; stock checks
   them with the holiday counted. So P4 showed "Cannot be added yet" for a request over its balance by no more than the
   holiday's own day back, which stock accepts. The review now places the holiday by SQL inside a rolled-back savepoint and
   re-counts first (`_place_holiday`), so it says "blocked" exactly when stock refuses, and `short_by` is exact. Proof:
   - `test_t2_the_review_agrees_with_stock_both_ways` — 8 balances on both sides of the line (day kind: 2, 3, 3.5 left →
     stock refuses; 4, 5 left → stock accepts; half-day kind: 1.5 → refuses, 2 → accepts; a request over its balance that
     the holiday's dates do not touch → stock accepts). For each, stock's OWN holiday write is run (rolled back) and both
     the review row and the panel must say blocked exactly when stock refuses. Both outcomes are asserted to occur.
   - `test_t2_short_by_is_exact_against_stock_itself` — stock's own write refuses with `short_by − 0.5` added, accepts with
     `short_by`.
   - `test_t2_the_holidays_own_day_back_is_counted` — the case P4 got wrong: stock accepts, the review agrees, apply adds it
     (5 → 4 days).
   Effect live: some holidays now shown as "Cannot be added yet" will show as ready to add. None goes the other way.
2. **Taking a holiday off** (`remove`) gets the plain sentence but no "Fix this": the panel is built for a holiday being
   added; for a removal the review has no row to tick.
3. **Refusing an approved request needs timesheet read access** (G52) — already true on the existing approval queue.
4. Writers: Time Off administrators get "Fix this" in the dialog; officers (who cannot open the panel) get the plain
   sentence and a pointer to the Holiday calendar review (handover §2, last bullet: "say which").

## Tests

| # | Test | Result |
|---|---|---|
| T1 | `test_t1_by_person_first_and_the_default` | Pass |
| T2 | `test_t2_one_blocking_request_and_short_by_is_exact`, `…_short_by_is_exact_against_stock_itself`, `…_the_holidays_own_day_back_is_counted`, `…_the_review_agrees_with_stock_both_ways`, `…_two_blocking_requests_on_the_same_holiday`, `…_half_day_and_hour_kinds`, `…_add_days_refused_says_why`, `…_other_company_and_access`, `…_not_blocked_and_kinds_without_a_balance` | Pass |
| T3 | `test_t3_add_days_through_the_panel_path_then_the_holiday_goes_on` (leave 5 → 4 days, balances == stock's), `test_t3_valid_from_reaches_a_request_before_today` | Pass |
| T4 | `test_t4_after_refusing_the_request_the_holiday_is_no_longer_blocked`, `test_t4_a_request_waiting_for_someone_else_says_so` | Pass |
| T5 | `test_t5_add_a_day_says_it_plainly_and_opens_the_fix`, `…_paste_and_import_keep_the_fix`, `…_a_plain_overlap_is_still_said_as_before`, `…_taking_a_holiday_off_is_said_plainly` | Pass |
| T6 | silent upgrade from the live versions | **Pass** — below |
| T7 | foreign suites, before vs after by name | **Pass** — no test fails after that passed before; below |
| T8 | browser | **Pass** — below |
| T10 | `test_t10_new_words_in_both_languages`, `test_t10_no_tenant_name_and_no_odoo_in_new_files` | Pass |

### T6 silent upgrade

A copy of the seeded database `tf2_p5_seed` (9,226 leave requests, 11,859 allocations, 6 holiday rows, 12,120 messages)
was first brought to the LIVE versions (pb_timeoff 19.0.1.22.0, pb_learn 19.0.20.13.41, code at `293487bf0`), snapshotted,
then upgraded to 19.0.1.23.0 / 19.0.20.13.42 and snapshotted again. Snapshot = every `hr_leave` row (state, days, write
date, dates), every `hr_leave_allocation` row, every `resource_calendar_leaves` row (with write date), and the counts of
messages, mails, notifications, tracking values, bus rows, activities, the highest message id, carry log. `diff`: **no
difference**. Upgrade log: no ERROR. Copy dropped.

### T7 foreign suites (fresh copies of `sf_t2_base`, before = `pb_timeoff` + `pb_learn` at `293487bf0` put ahead of the worktree in the addons path, G55)

Suites: pb_timeoff, pb_leave_setup, pb_ess_workforce, pb_mission, pb_wf_kit, pb_learn, pb_workforce_setup, pb_hiring
`TestSharedCalendar` + `TestLeaveMonthSeam`.

| | Before | After |
|---|---|---|
| Tests run | 1,117 | 1,137 (+20 = the P7 file) |
| Failed / errors | 27 / 15 | 27 / 12 |
| Distinct failing test names | 42 | 39 |
| pb_timeoff | 285 tests | 307 tests |

By name: **38 names fail in both** (the known baseline, G2 and earlier phases: TestAnchorRegistry 3, TestAssets, TestBundle,
TestCoach 3, TestComposer, TestFeatureGate 4, TestHolidaysFacade 2, TestLearnrevLessonDoor 2, TestLearnrevP2,
TestLearnrevP5b, TestLeaveRules 6, TestP3aEmbeddability 2, TestPlainwordsP1, TestPortalHttp, TestStarters,
TestT3bClockPages 4, TestTimeoff 2, TestWdgapQf3Http, TestWf2p6cAskAgainHttp). Every TIMEOFF2 test (P1–P7) passes after;
`TestTimeoff2P5.test_t4_undo_restores_every_number` passed in both runs this time (it depends on the time of day, G54).

- **4 fail before only** — artefacts of the small "before" copy (G55), not code: pb_learn tests that open a sibling module's
  file relative to their own folder (`pb_import/models/import_learn.py`, `pb_statutory/models/statutory_learn.py`,
  `pb_hub/static/src/js/hub_shell.js`, and the library node suite: `ENOENT`). They pass after.
- **1 fails after only** — `TestLearnrevP4.test_d5_the_lesson_panel_runs_in_node`. Not caused by P7: in the before run it
  was SKIPPED (it skips when `pb_hub` is not beside `pb_learn`, which the small copy is not). Run directly with node on
  both codes (before = `pb_learn` + `pb_timeoff` at `293487bf0`, every other module from the worktree): the same single
  check fails in both, "a field step shows the field's real readers (Used by) as chips", 117 passed / 1 failed. It belongs
  to the baseline.

Translations: `PoFileReader` parses `pb_timeoff/i18n/{vi_VN,id_ID}.po`; `msgfmt --check-format` reports only the two old
duplicate msgids per file (G12).

### T8 browser (local copy `tf2_p7_walk`, headless Chrome)

By person opens first on a fresh profile and a remembered view wins; blocked holiday → Fix this → add days → "can be added
now" → row ticked → added → "H" on By person for that country; the refuse path; a kind where adding days is refused (P5's
sentence, no button); the Add a day path (plain sentence + Fix this); Vietnamese; phone width (no sideways scroll); loading,
read failure with "Try again", a request fixed by someone else meanwhile (re-read shows it gone). Console clean.

## Release

`tools/release.sh normal pb_timeoff,pb_learn upgrade` — no migration, no field; new and changed asset files, so the asset
cache is cleared and the server restarted (the script does both). Before: run the live read of how many holidays now
show differently in the review (deviation 1) if the owner wants it — it can only turn "Cannot be added yet" into "ready".

## Open for the architect / owner

- Deviation 1 changes a screen that is live (see above); deviation 2 (no "Fix this" on removal).
- `TestTimeoff2P5.test_t4_undo_restores_every_number` depends on the time of day (G54); a fix of that test is not in scope.
