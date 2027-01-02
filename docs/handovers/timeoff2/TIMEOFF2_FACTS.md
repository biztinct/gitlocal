# TIMEOFF2 — facts study (read-only)

Branch `timeoff2`, worktree `/Users/adity/Documents/GitHub/gitlocal-worktrees/timeoff2`, cut from
`origin/19.1` @ `c1929d3bd` (2026-12-09). Every path below is relative to the worktree unless it starts
with `~/odoo19` (the local stock Odoo 19 checkout; stock addons live in `~/odoo19/odoo/addons`, there is
NO `~/odoo19/addons`). Approved mock-up: `docs/design/time-off-poc.html` (its `<script>`, lines 282-665,
is the behaviour and wording spec).

Status words: **FACT** = read in code at this commit (file:line given). **UNKNOWN** = not decidable from
the repo; the line says how to find out. Nothing here was run against a live database.

Standing rules every handover built on this file must restate:
- White-label: "Odoo" never appears in a user-visible string (labels, toasts, errors, `.po` msgstr,
  menu/action names). Technical identifiers unchanged. (LEAVEPOLICY_LEDGER.md:9 R1.)
- Plain words on screen (AGENTS.md:58-64). Shared screens never name a tenant (AGENTS.md:64) — note the
  existing violation in F44.
- vi_VN + id_ID for every new string (LEAVEPOLICY_LEDGER.md:15 R7; .po rules in F60).
- Tension to note, not to resolve here: AGENTS.md:61 (owner, 2026-12-09) says "Prefer editing in place on
  one page over repeated steps, tabs or drawers". The six-tab mock-up was approved by the owner after that
  line was written (per the brief); the handover should say the approval overrides it for this page.

---------------------------------------------------------------------------------------------------------

## A. The TIME OFF page today

**F1. Module, manifest, assets.** `pb_timeoff/__manifest__.py` version `19.0.1.16.1` (:42). Depends on
`biz_approval_workflow, hr_holidays, om_hr_payroll, pb_sidebar, pb_import_kit, pb_filter_kit, pb_hub,
pb_me_portal, portal, website` (:47-58). NOT on `pb_hiring`, `pb_approval_config`, `pb_contracts`,
`pb_explorer`, `pb_dashboard`, `pb_ess_workforce`, `pb_leave_setup`. Backend assets (:76-85): `pb_timeoff.scss,
pb_holidays.scss, pbto_icons.js, pb_timeoff.js, pb_holidays.js, timeoff_palette.js, pb_timeoff.xml,
pb_holidays.xml`. So the builder should add every new JS/XML/SCSS file to this list AND bump the version
(LP14, LEAVEPOLICY_LEDGER.md:71) — a file not in the bundle never loads.

**F2. Component.** `PbTimeoff` — `pb_timeoff/static/src/js/pb_timeoff.js:24-382`, template
`pb_timeoff.PbTimeoff` (`pb_timeoff/static/src/xml/pb_timeoff.xml:4-315`), registered as client action
`pb_timeoff` (js:384). Props (js:27-40): `action` (Object, opt), `embedded` (Boolean, opt, default false),
`pbCmd` (Object, opt, default `{ name: "", nonce: 0 }`), `"*": true`. State shape (js:48-65):
`loaded, busy, data, queue, queueTotal, queueLoaded, queueMore, month, balancePage, refuseId, refuseNote,
applyOpen, apply{employee_id, employee_name, type_id, date_from, date_to, note}, empQuery, empResults`
(plus ad-hoc `heatDay`, js:186, and apply keys added by `openApply`/`askAgain`, js:288/303-309).
So the builder should treat this as a full rewrite of the template and most of the JS, keeping the pins in
F7.

**F3. How the board loads.** `onWillStart` → `load()` (js:78-99) → `orm.call("pb.timeoff","get_board",
[month, balancePage, false])`. `get_board(month=False, balance_page=0, with_queue=True)`
(`pb_timeoff/models/pb_timeoff.py:124-141`): `_require_officer()` then `self.sudo()` and returns
`{month, month_label, kpis, queue, heatmap, balances, leave_types}`; the queue is left out
(`with_queue=False`) since FILTER W7. Month nav reloads the whole board (js:181-190). `get_kpis()`
(py:143-148) refreshes only the numbers after an approval (js:223-230). `get_balances_page(page)`
(py:693-696) pages the balance board. Other readers of `get_board`/`_balances` exist and must keep working
(F8). So the builder should ADD per-tab methods (`get_overview`, `get_balances(...)`, …) and leave
`get_board`'s signature and payload untouched (ruling R4 quoted at py:126-129).

**F4. Filter kit around the queue.** `useFilterKit({model:"pb.timeoff", noun, onChange: loadQueue})`
(js:72-76); the template wraps ONLY the queue in `<PbFilterLayout kit="kit" coach="'wf-leave-filters'"
searchPlaceholder="searchHint">` (xml:65-164). Server side `pb.timeoff` `_inherit = ['pb.filter.mixin']`
(py:50); `_pbf_records` (gate + sudo, py:464-468), `_pbf_model` 'hr.leave', `_pbf_screen` 'leavequeue'
(py:473-474), base domain company + `_PANEL_STATES` (py:476-478), spec (py:498-567: status, type,
department, employee, from, to, days, backdated, papers, company), sorts (py:484-496), builtin views
(py:569-586: waiting, backdated, week, approved, sent_back, refused), `get_queue_page(filters, search,
sort, offset, limit)` (py:596-617, limit clamped 1..200). A filter-kit screen is ONE per facade model
(`useFilterKit({model})` + `_pbf_screen`), so the builder should either keep the kit on the Overview queue
only and build the mock-up's shared "Country of work / Department / Find a person" line as TIME OFF's own
small control, or add a second AbstractModel (e.g. `pb.timeoff.balance`, `_inherit pb.filter.mixin`) if a
full kit is wanted on Balances. The mock-up's line is three controls, not a kit — the cheaper reading is
TIME OFF's own line feeding every tab, and the kit stays on the queue. Filter-kit changes go through its
coordinator (FILTER_WAVE_COMMON.md:8-24).

**F5. `embedded`.** Template hides only the eyebrow/title/subtitle block when embedded
(xml:20-26, `t-if="!props.embedded"`) and adds class `pbto--embedded` (xml:5). Month nav + "Apply for"
stay (xml:27-36). Mounted by the shell at `pb_mission/static/src/xml/pb_mission.xml:118-119`:
`<PbTimeoff t-key="'lens-timeoff'" embedded="true" pbCmd="state.cmd"/>`. Lens definition
`pb_mission/static/src/js/pb_mission.js:162-167` — groups = the three officer groups, `features` all
false (no shell department/week/person/search chips for TIME OFF). So the builder should keep the
"Country / Department / Find a person" line inside TIME OFF (do not switch on shell `features`, which is
shared `wf_context` state across lenses — W21/W44).

**F6. URL / "Copy a link".** TIME OFF has no URL state of its own. Facts: (a) the filter kit's "Copy a link
to this list" (`pb_filter_kit/static/src/xml/filter_kit.xml:235-237`) encodes kit state as `?pbf=<b64
{s:screen,f,q,v}>` (`pb_filter_kit/static/src/js/filter_kit.js:30, 978-997`) and is read back only when
`data.s === this.screen` (js:332-343) — it restores the queue filters, not a tab; (b) the shell remembers
the last lens in localStorage (`_restoreLens`, pb_mission.js:511-520) and deep links pick a lens via action
context `pb_shell_lens` and may carry ONE verb `pb_cmd` for that lens (`_arrival`, pb_mission.js:486-509);
(c) Learn reports sub-places with `setPlaceSub("pb_workforce","timeoff","<sub>")`
(`pb_hub/static/src/js/hub_place.js:108`; precedent `pb_clock/static/src/js/clock_lens.js:112,122`).
So the builder should: persist the active tab per user in localStorage (try/catch), accept deep links as
`pb_cmd` verbs on the existing nonce channel (e.g. `tab_balances`), call `setPlaceSub` on tab change, and
keep "Copy a link" as the kit's (queue only). A tab in the link is NEW behaviour; say so in the handover.

**F7. Static pins that constrain the rewrite (tests in other modules read these files).**
- `pb_mission/tests/test_static.py:42` lens `('timeoff','PbTimeoff')`; :523 no `ownsPersonDrawer` on
  timeoff; :665/:755 `pb_timeoff.js` must contain `cmd.name === "apply"`, `cmd.nonce === this._cmdNonce`
  and `pbCmd: { name: "", nonce: 0 }`; :658-660 the shell action list has exactly 9 entries (adding a
  palette verb to `pb_mission.js` breaks this count — keep new verbs inside TIME OFF or update the test).
- `pb_wf_kit/tests/test_p3a_embedding.py:29,44-45,49-74`: `PbTimeoff` keeps a typed `embedded` Boolean
  prop defaulting false, the template branches on `!props.embedded`, and `pb_timeoff.scss` contains
  `pbto--embedded`.
- `pb_schedule/tests/test_sidebar.py:164-166`: `pb_timeoff.xml` must contain `Time Off` and must NOT
  contain `/> Leave</div>`.
- Learn anchors (F59): `data-coach="wf-timeoff"` (xml:15), `wf-outtoday` (xml:44), `wf-leave-queue`
  (xml:57), `wf-leave-filters` (xml:66 + the literal in the comment xml:63-64) must stay literally in
  `pb_timeoff.xml` (`pb_learn/tests/test_anchor_registry.py` test_01).
So the builder should keep `PbTimeoff` as the class and file names, keep the four anchors (queue + filters
on the DEFAULT tab), and run those three foreign test files in its suite.

**F8. Other readers of the `pb.timeoff` facade (do not break).**
`pb_updates/tests/test_updates_p4.py:190-195` reads `_balances(0)['rows'][i]['cells'][type_id]['balance']`;
`pb_leave_setup/tests/test_balances.py:42,71` and `pb_leave_setup/models/earning.py:326` and
`pb_leave_setup/models/ess_workforce.py:43-44` call `_pb_balance_numbers` / `_pb_expired_parts`;
`pb_leave_setup/tests/test_portal.py:38` and `test_setup.py:124-130` call `_apply_types` / `_type_country`;
`pb_time_pay/tests/test_wdgap_s5_merge_seams.py:90-100` calls `_pb_expired_parts`;
`pb_new_hire/models/studio_welcome.py:214` soft-uses `pb.timeoff`; `pb_holidays.py:112,243,399` and
`holiday_journey.py:149,166,192` use `_require_officer`. So the builder should extend, never rename, these.

**F9. Tests in pb_timeoff.** 14 files, 128 `def test_` methods (`pb_timeoff/tests/__init__.py` imports all
14): carry_watch 9, holiday_journey 3, holidays 21, leave_approval 8, leave_rules 15, leavefix_checks 7,
policy_year_opening 2, rize_policy 24, t3b_papers_token 1, timeoff 6, wdgap_qf3_withdraw 4, wf2p2b 9,
wf2p5a 5, wf2p6c_sent_back 14. All `post_install, -at_install`.

**F10. Local test command (verified paths on this Mac).** `~/odoo19/venv/bin/python` and
`~/odoo19/odoo/odoo-bin` exist. `~/odoo19/odoo-local.conf` points `addons_path` at the MAIN checkout
(`/Users/adity/Documents/GitHub/gitlocal`), so a worktree run MUST pass `--addons-path` (precedent
LEAVEPOLICY_REPORT.md:36-41). Local databases present: `lf_base_20261201` (pb_timeoff 1.15.0),
`lp_qa_20261201` (1.14.0), and `sf_t2_base` / `sf_p8c_base` at CURRENT versions (pb_timeoff 19.0.1.16.1,
pb_hiring 19.0.2.31.8, pb_leave_setup 19.0.1.3.4, pb_mission 19.0.1.14.2) — use `sf_t2_base` as the
template. Copy, never test on the template:
```sh
export PATH=/usr/local/opt/postgresql@16/bin:$PATH
createdb -h localhost -U odoo -O odoo -T sf_t2_base tf2_pN_before
cp -R ~/odoo19/data/filestore/sf_t2_base ~/odoo19/data/filestore/tf2_pN_before
cd /Users/adity/Documents/GitHub/gitlocal-worktrees/timeoff2
~/odoo19/venv/bin/python ~/odoo19/odoo/odoo-bin -c ~/odoo19/odoo-local.conf \
  --addons-path="$HOME/odoo19/odoo/addons,$HOME/odoo19/odoo/odoo/addons,$PWD" \
  -d tf2_pN_before -u pb_timeoff,pb_leave_setup,pb_ess_workforce,pb_mission,pb_learn \
  --test-enable --test-tags /pb_timeoff,/pb_leave_setup,/pb_ess_workforce,/pb_mission,/pb_wf_kit,/pb_learn \
  --http-interface=127.0.0.1 --http-port=18861 --gevent-port=18862 --max-cron-threads=0 \
  --stop-after-init --log-level=test
```
post_install tests run only for modules in `-u` (LP17); never run tests while a live service is stopped
(LP17). Baseline measured for this study: see F11.

**F11. Baseline (this study, local, `tf2_base_20261209` = copy of `sf_t2_base`, `-u pb_timeoff`,
`--test-tags /pb_timeoff`).** Run 2026-12-09, 3 min 49 s: `pb_timeoff: 128 tests`, **1 failed, 9 errors**.
The 9 errors are exactly the 9 pb_timeoff names of the old baseline below. The 1 failure is NEW and
date-dependent, not a code fault: `TestHolidaysFacade.test_a_company_with_a_calendar_can_be_given_a_day`
(`pb_timeoff/tests/test_holidays.py:90-98`) adds a holiday at `today + 30 days` and then reads
`year(today.year)` — from 2 Dec to 31 Dec the day falls in next year and the column is empty. Treat it as
baseline until January (or fix the test to read the holiday's own year). The log line
`duplicate key … pb_timeoff_carry_log_one_per_year` is the SQL-constraint test working, not a failure.
Log kept at the study's scratchpad only (not committed).
Named baseline from earlier programmes (LEAVEPOLICY_REPORT.md:19-31; LEAVEFIX_REPORT.md:29-37: same 11
names before/after): `TestHolidaysFacade.test_a_run_of_days_counts_as_a_run_of_days`;
`TestLeaveRules.{test_a_kind_that_says_do_not_tell_us_does_not, test_a_leave_that_has_not_started_is_still_the_persons_own,
test_sick_leave_can_be_and_says_so_on_the_record, test_the_board_shows_the_backdated_chip,
test_the_hr_lead_is_told_once_and_the_to_do_does_not_mail_twice, test_turning_the_switch_off_puts_the_stock_behaviour_back}`;
`TestTimeoff.{test_03_approve_and_refuse, test_05_balance_math}`; `TestPortalHttp.test_p4_the_page`
(pb_leave_setup); `TestStarters.test_r2_nothing_on_install` (pb_leave_setup). So the builder should take
its own before-run on a fresh copy per phase and compare by NAME.

---------------------------------------------------------------------------------------------------------

## B. Balance truth

**F12. Board rule (`_pb_balance_numbers`, py:416-443).** Per (employee, type): `allocated` = SUM
`number_of_days` of `hr.leave.allocation` with `state='validate'` (ALL years, all validity windows);
`taken` = SUM `number_of_days` of `hr.leave` with `state='validate'` (ALL dates — includes approved FUTURE
leave); then minus `_pb_expired_parts` (py:385-414): for allocations with `date_to < today`, their days and
the days core charged to them (`hr.employee._get_consumed_leaves(..., target_date=today)` →
`leaves_taken`, hours converted to days at py:406-411). `balance = allocated − taken`, both floored at 0
(py:441). Sudo read; caller must have gated. `_balances(page)` (py:319-363): active employees of
`env.companies` ordered by name, 30 per page (`_BALANCE_PAGE`, py:39), types = `requires_allocation=True`
of those companies or shared (py:336-338) — NOT filtered by country; cell `{allocated, taken, balance,
low: balance<=2 and allocated>0}`.

**F13. My Leave rule (`pb_ess_workforce get_my_leave`,
`pb_ess_workforce/models/ess_workforce.py:444-575`).** Same two read_groups for one employee
(:460-475) PLUS `waiting` = SUM days in `('confirm','validate1')` (`_OPEN_LEAVE_STATES`, :61) (:471-475).
Hides a type with no allocation and nothing taken (W64, :487-488). Then `pb_leave_setup` overrides it
(`pb_leave_setup/models/ess_workforce.py:31-70`): for types with an expired allocation it re-reads
`_pb_balance_numbers` so the expiry rule applies, and adds `pb_earned_label` / `pb_next_label` /
`pb_ahead_label` for earning kinds (:72-93, from `pb.leave.earning._posted / _next_credit /
_year_allocation`). Net effect: employee tile == board number. FACT.

**F14. Preview rule (`preview_leave`, ess_workforce.py:971-1034).** Input: `type_id, date_from, date_to,
period_from, period_to, hour_from, hour_to` (route `/my/work/leave/preview`, jsonrpc,
`pb_ess_workforce/controllers/portal.py:185-196`). Builds vals with `_leave_vals` (:656-733; forces the
employee, checks type ∈ `_my_appliable_types`, half-day periods, hour units), `hr.leave.sudo().new(vals)` and
reads its stock duration (`_leave_amount`, :626-631). Balance = stock
`get_allocation_data(emp, request_date_from)` row → `virtual_remaining_leaves` (:1009-1015,
`_allocation_row` :1035-1042). Output keys: `ok, error, amount, unit, amount_label, counted, left_before,
after, after_label, over, blocked, warning, needs_document`. No list of skipped days, no
taken/booked split, no clash, no team.

**F15. Stock Odoo 19 rule.** `hr.leave.type.get_allocation_data(employees, target_date=None)`
(`~/odoo19/odoo/addons/hr_holidays/models/hr_leave_type.py:497-…`) over
`hr.employee._get_consumed_leaves(leave_types, target_date, ignore_future=False)`
(`~/odoo19/odoo/addons/hr_holidays/models/hr_employee.py:415-631`):
- per allocation: `max_leaves` = its days (+ `accrual_bonus` = `_get_future_leaves_on(target_date)` for
  accrual allocations, hr_employee.py:504-516; helper `hr_leave_allocation.py:689-711`, simulates the
  accrual on a `new()` copy, returns 0 for dates ≤ today);
- leaves (`confirm, validate1, validate`, ALL dates unless `ignore_future`) are charged to allocations in
  order: dated allocations by `date_to`, then accrual without end, then regular without end
  (hr_employee.py:527-533), only within the allocation's validity window (:560-577);
- `leaves_taken`/`remaining_leaves` count `validate` only; `virtual_*` count waiting too (:584-590);
- only allocations VALID ON `target_date` are summed into the per-type row (hr_leave_type.py ~:556-567:
  skips `date_from > target_date` and `date_to < target_date`) — this is how stock drops expired days;
- also returns `closest_allocation_remaining`, `closest_allocation_expire` (the next expiry and its
  remaining days), `allows_negative`, `max_allowed_negative`, `exceeding_duration`.

**F16. Where they disagree.**
1. "taken" includes approved FUTURE leave in BOTH rules (board read_group has no date filter; stock has no
   date filter unless `ignore_future`). Nobody today splits "taken to date" from "booked". The mock-up's
   taken/booked split is new arithmetic: split validated leaves on `request_date_from <= today`.
2. Allocation scope: board sums all validated allocations minus expired; stock sums only allocations valid
   on the target date. A FUTURE-dated allocation (e.g. next year's annual credit already posted, or a
   January opening scheduled and run early) counts on the board today but not in stock's row. Same number
   only while no allocation starts in the future.
3. Settlements: `rize_policy._get_consumed_leaves` override (`pb_timeoff/models/rize_policy.py:962-980`)
   zeroes allocations closed by a `pb.leave.policy.settlement` (exit) — stock-based readers see 0; the board
   read_group does NOT look at settlements. Leavers are usually inactive (board lists active only), so this
   bites only for a settled but still-active employee.
4. Waiting: board has none; My Leave has its own `waiting`; preview uses `virtual_remaining_leaves` (already
   net of waiting) — so preview's "left before" = board balance − waiting − (future-dated allocation
   effect). The mock-up's panel shows both "Available now" and "Left if that is approved too"; derive both
   from one method.
5. Accrual allocations (stock plans): board counts the allocation's CURRENT `number_of_days` (what the
   accrual cron has posted); stock with a future target adds `accrual_bonus`. `pb_leave_setup` earning
   kinds are NOT stock accrual (they are `allocation_type='regular'` whose `number_of_days` is SET by the
   monthly job: `pb_leave_setup/models/earning.py:1-35, 293-311`), so stock's future simulation does not
   know about them.

**F17. The single safest method to build (recommendation).** One new server method on `pb.timeoff`,
e.g. `_pb_ledger_numbers(emp_ids, type_ids, today)` returning per (emp, type)
`{given, carried_in, changed_by_hr, expired, taken, booked, waiting, left, left_if_waiting, expiring:
{date, days}}`, built as: keep `_pb_balance_numbers` as the ONE "left" authority (so every existing screen
stays equal), and ADD three read_groups for the split — validated leaves with `request_date_from <= today`
(taken) / `> today` (booked), and `confirm|validate1` (waiting) — plus the allocation classification in F18.
`left = allocated − taken − booked` equals today's `balance` exactly (taken+booked = old taken). Expiry
"next" from stock `get_allocation_data(emp, today)` → `closest_allocation_expire/remaining` (chunk 200 like
`carry_watch.py:42,205`). Hour-unit kinds: convert like py:406-411. So the builder should not introduce a
second balance formula; every new view reads this one method, and `_balances`/`get_my_leave` keep their
numbers.

**F18. What a "leave record" can be built from without a new ledger table.**
Allocation provenance (all `hr.leave.allocation`, `state='validate'`):
- Policy postings: `pb_policy_posting_id` → `pb.leave.policy.posting` (`rize_policy.py:816-858`):
  `kind` ∈ annual / carry / opening, `year`, `days`, `lapsed_days`, `opening_carried_days`,
  `opening_taken_days`, `review_reference`, `create_uid/date`. Carry = kind 'carry' (posted by
  `post_rollover`, rize_policy.py:513-547, which computes `carried = min(limit, remaining)` and stores
  `lapsed_days = remaining − carried`). Postings and their allocations are immutable (:847-858, :867-881).
- Year opening job: `pb.leave.policy.year.opening` (`policy_year_opening.py:10-121`) — `result` text names
  the postings.
- Earned (pb_leave_setup): allocation with `pb_ls_year` (`pb_leave_setup/models/leave_type.py:121-126`) +
  one `pb.leave.earning` row per person/kind/month (`earning.py:76-96`: `period_start, days, base_days,
  extra_days, service_years, worked_share, capped, allocation_id`). This IS a dated ledger of "given"
  for earning kinds. Written quietly (no chatter, `earning.py:52-58`).
- Opening balances from Updates: `pb_updates_leave_line_id` → `pb.updates.leave.line`
  (`pb_updates/models/updates_leave.py:130-160`: `cutover_date, available, carried, taken, way, state,
  reason, note` history) — `carried` and "taken before go-live" are numbers only, no dated entries.
- Stock accrual: `allocation_type='accrual'`, `expiring_carryover_days`, `carried_over_days_expiration_date`,
  `last_executed_carryover_date` (`~/odoo19/odoo/addons/hr_holidays/models/hr_leave_allocation.py:93,
  112-131`). Per-accrual-step history is NOT stored (only chatter if logging on).
- Anything else = allocation made by hand (name, `notes`, `create_uid`, `create_date`).
- Edits to `number_of_days` are tracked in chatter (`tracking=True`, hr_leave_allocation.py:82-83) EXCEPT
  writes made with `tracking_disable`/`mail_notrack` (earning job, Updates `QUIET`
  `updates_leave.py:80-81`).
Leave side: `hr.leave` dated rows with state, `first_approver_id`/`second_approver_id`
(`~/odoo19/odoo/addons/hr_holidays/models/hr_leave.py:186-190`) and the approval request
(`approval_request_id`) for "By".
Expired: `_pb_expired_parts` (unused part of allocations with `date_to < today`), posting `lapsed_days`,
settlement `lapsed_days` (`rize_policy.py:884-900`).
**Cannot be derived honestly:** (a) "Changed by HR" as a NEGATIVE amount — a regular allocation must be
> 0 (`CHECK(number_of_days > 0 AND allocation_type='regular' …)`,
`~/odoo19/odoo/addons/hr_holidays/models/hr_leave_allocation.py:132-133`); (b) dated "taken" before
go-live (Updates stores one number); (c) accrual step-by-step history; (d) a reason for an untracked or
quiet change; (e) carried-in for plain hand-made allocations (no marker). See GAPS L1-L4.

**F19. Balance on a future date.** Stock: `get_allocation_data(emp, target_date)` adds accrual bonus for
stock accrual plans and counts allocations valid on that date (F15). Ours: earning kinds' next credits come
from `pb.leave.earning._next_credit(kind, emp, today)` (used at `pb_leave_setup/models/ess_workforce.py:84`)
— one step only, no simulation to an arbitrary date; next year's grant is knowable only for policy
employees (`edition.annual_days`, `rize_policy.py:117-121`) and `pb_ls_earning='yearly'` kinds
(`pb_ls_days_per_year`); year-end loss only where a real carry rule exists (L4). So the builder should build
"Balance on a date" as: today's left − booked up to that date + (stock accrual bonus | earning schedule
months × days/12) + (next-year grant if knowable) − (loss if a real rule) and label each line; where a rule
is unknown, say "not counted" instead of guessing.

---------------------------------------------------------------------------------------------------------

## C. Day counting

**F20. Stock duration.** `hr.leave._compute_duration` → `_get_durations(check_leave_type=True,
resource_calendar=None)` (`~/odoo19/odoo/addons/hr_holidays/models/hr_leave.py:585-713`): groups by
(date_from, date_to, `include_public_holidays_in_duration`, calendar); domain for leave intervals =
`time_type='leave'`, `company_id in env.companies + allowed_company_ids`, excluding this leave (:600-604);
day-unit kinds: `_list_work_time_per_day(... compute_leaves=not include_ph)` and `ceil(days)` (:664-667,
678-679); half-day: `_get_work_days_data_batch` and round to 0.5 when the calendar is duration-based
(:668-671, :680-681); fully flexible employees: counts calendar days minus public holidays found by
`resource_id=False, calendar_id in [False, cal], company_id = leave.company_id` (:620-662). Holidays are
excluded because `resource.calendar._leave_intervals_batch` includes global rows with
`calendar_id in [False]+self.ids` and `resource_id in [False]+resources` and, when a resource is given,
skips a global row of another company (`~/odoo19/odoo/addons/resource/models/resource_calendar.py:515,
520, 535`).

**F21. Our overrides.** No pb_* module overrides `_get_durations` / `_compute_duration` /
`number_of_days` of `hr.leave` (grep, this commit). Policy "calendar days" / "months" counting
(`rize_policy.py:705-760, 1183-1213`) is used for CAPS and checks only, not for `number_of_days`.
`pb_timeoff/models/workflow_lines.py:44-66` `_pb_request_days()` returns `[(date, hours)]` of the request's
working days the same way stock counts (company-scoped domain, holidays kept only if the kind says so) —
this is the nearest existing "which days count" helper.

**F22. Is there a server call that returns days counted AND skipped days with reasons?** No. Smallest
correct way: a read-only method (e.g. `pb.timeoff.count_days(employee_id, type_id, date_from, date_to,
period_from, period_to)`) that (1) builds the draft with the SAME vals builder as the employee form (move
`_leave_vals`' unit/period logic into a shared helper on `hr.leave` or `pb.timeoff`; today it lives in
`pb.ess.workforce` which pb_timeoff does not depend on — F1), (2) reads `number_of_days` from
`hr.leave.new(vals)` (authoritative), (3) lists each calendar day in the range and labels it: weekend/non-
working = no attendance in `_list_work_time_per_day(compute_leaves=False)`; holiday = in the
`compute_leaves=False` list but not in the `compute_leaves=True` list AND a global row
(`resource_id=False`) covers it (name from the row); the person's own other leave = a resource row with
`holiday_id`. Use the employee's calendar for the date (`employee._get_calendars(date)`, as stock
`_get_hours_per_day` does at hr_employee.py:633-638). Assert in tests that `len(counted days)` (with
half-day adjustments) == `number_of_days`.

**F23. Half-day / hours.** Unit is the KIND's (`request_unit` day / half_day / hour). Employee form rules:
`_leave_vals` (ess_workforce.py:686-727): half_day one day = am/pm/full; several days = first day may
start pm, last may end am; hour kinds = one day with HH:MM from/to. The HR drawer (`apply_on_behalf`,
py:646-691) supports NONE of these today (full days only). The mock-up's "First day: afternoon only / Last
day: morning only" maps exactly to `request_date_from_period='pm'` / `request_date_to_period='am'`.

---------------------------------------------------------------------------------------------------------

## D. Holidays → country of work (the risky part)

**F24. Stock has no country on holidays.** `resource.calendar.leaves` fields: `name, company_id (computed,
stored = calendar.company or env.company), calendar_id, date_from, date_to, resource_id, time_type`
(`~/odoo19/odoo/addons/resource/models/resource_calendar_leaves.py:35-61`) + `holiday_id`,
`elligible_for_accrual_rate` (hr_holidays/models/resource.py:15-17), `work_entry_type_id` (hr_work_entry).
No `l10n_*` inherit; `hr.leave.mandatory.day` has company, calendar, departments, jobs — no country
(hr_holidays/models/hr_leave_mandatory_day.py). The only country-aware holiday model in the repo is OCA
`hr_holidays_public` which cannot load on Odoo 19 (imports `odoo.addons.resource.models.resource`).
Stock filters holidays by CALENDAR (and company when a resource is passed) — F20.

**F25. Stock side effect on every holiday write (blast radius driver).** `resource.calendar.leaves`
`create/write/unlink` call `_reevaluate_leaves` (`~/odoo19/odoo/addons/hr_holidays/models/resource.py:
40-89, 142-163`): every `hr.leave` of that COMPANY (`employee_company_id`) overlapping the dates and not
refused/cancelled is set to `confirm`, its `number_of_days` recomputed, its state written back, re-checked
with `_check_validity` (a now-overdrawn leave is REFUSED), employees notified of "%s day(s) back / extra
day(s) taken", approved leaves' resource rows recreated. `_check_compare_dates` (:19-37) forbids two
global rows overlapping in one company unless they sit on different calendars. So any data move of holiday
rows rewrites past approved leave durations and can refuse leave and send messages.

**F26. Our holiday writers.** `pb.holidays._create_row` (`pb_timeoff/models/pb_holidays.py:270-319`)
ALWAYS writes `calendar_id = company.resource_calendar_id` (:301-306), via a create-100-years-out-then-
write trick to dodge the stock timezone shift (:286-312); its duplicate check is company + name + dates,
NOT calendar (:277-284). `add`/`add_many`/`remove` (:321-413, officer only via `_company_for_write`
:240-253). Import batches `prepare_import / resolve_import / publish_import`
(`pb_timeoff/models/holiday_journey.py:92-188`) — conflict check company-only (:135-139), source workbook
filtered by `company.country_id` (:102-105), publish calls `_create_row` and sets `pb_holiday_kind`
(public / collective / company) and `pb_holiday_batch_id` (:10-13). `pb.holiday.batch`
(:16-45: name, company_id, year, source, rows_json, state, published_by/on — NO country; published = immutable
evidence). Workforce setup step 5 writes through `_create_row` for `env.company`
(`pb_workforce_setup/models/holidays.py:298-422`). Calendar clones copy holidays (F27). Demo seed removes
DEMO batch rows (`pb_demo_seed/seeds/lifecycle.py:99-106`).

**F27. A per-country calendar ALREADY exists in practice (timezone clones).** On employee create,
`pb_hr_payroll_formula/models/employee_work_timezone.py:126-147` derives a timezone from work location or
`payroll_country` (`COUNTRY_TIMEZONES` VN/IN/SG/MY/ID :8-11) and moves the employee onto a private copy
of the company calendar per (origin, company, tz) — `resource.calendar.pb_timezone_origin_id`
(:28, :32-81). The copy takes the holidays that existed AT COPY TIME (`global_leave_ids` `copy=True`) and
re-times them (:52-80). Holidays added later by `_create_row` land on the company calendar only, so stock
counting (calendar-filtered, F20) never applies them to employees on a clone. Local evidence
(`sf_t2_base`, read-only SQL): company 1 calendar 1 (UTC) has 3 holidays; clones 276
(Asia/Ho_Chi_Minh), 277 (Asia/Jakarta, 7 people, all `payroll_country='ID'`), 289 (Asia/Singapore, 1 person,
SG) have 0. Today, therefore, holidays reach only people on the company default calendar, in leave days,
om payroll worked days and work entries. UNKNOWN on live: how many people sit on clones and how many
holidays each clone lacks — run Q3/Q4 in F31.

**F28. Our holiday READERS (full map; R = filters by calendar, C = company only, N = no company).**
Holiday screen `pb.holidays._column` C (pb_holidays.py:177-238; shows company country for display);
`_companies` sudo max 8 (`_MAX_COMPANIES` :43), `year()`, `_next_anywhere` (:96-175); journey `_column`
override (holiday_journey.py:72-80); "Compare entities" is per COMPANY client-side
(`pb_timeoff/static/src/js/pb_holidays.js:80,130`, `xml/pb_holidays.xml:35`); `/my/holidays`
(`pb_timeoff/controllers/portal.py:32-81`, `pb_holidays.py:446-465` `my_year`/`next_one`) C
(`env.company`); home dashboard `pb_dashboard/models/home_data.py:886-902,1216-1223` C; new-hire welcome
`pb_new_hire/models/studio_welcome.py:231-245` C; workforce setup `pb_workforce_setup/models/holidays.py:
130-246` C, golive cache key `golive.py:377` C; shift patterns `pb_shift_patterns/models/pattern_engine.py:
91-133` R (employee calendar or company calendar) → roster day kind `pb_workforce_setup/models/roster.py:
110-137`; clock payroll paid holidays `pb_attendance_policy/models/clock_payroll.py:118-151` R (+ kind in
public/company) → `CLKHOLIDAYS` `pb_hr_payroll_formula/models/clock_source.py:289`; formula payroll
`period.public_holiday_days` `pb_hr_payroll_formula/models/application_payroll_source.py:400-492` R via
calendar-only `get_work_hours_count` (N: no company check); proration
`payroll_import_batch.py:2636` R; om payroll worked days `om_hr_payroll/models/hr_payslip.py:431-450` +
`resource_mixin.py:15-60` R; overtime/attendance `pb_time_pay/models/time_pay.py:150-183` C (no calendar);
overtime grid `pb_time_pay/models/weekentry.py:22-33` C (`env.companies`, no employee); timesheet review
`pb_time_hub/models/time_hub.py:374-391` C, `time_review.py:221-340` R (via clock_payroll); project time
`pb_me_project_time/models/project_time.py:485-508` R (stock); team banner
`pb_me_team/models/pb_me_team.py:361-367` C; probation `pb_probation/models/review_journey.py:90-109` R;
lifecycle `pb_lifecycle/models/workflow_schedule_run.py:103-125` R (UTC days, limit 500);
due dates via `plan_days/plan_hours` (`pb_lifecycle/models/workflow_steps.py:183`, `workflow_people.py:247`,
`biz_approval_workflow/models/engine.py:603`, `pb_hiring/models/docreq.py:203`, `interview.py:397`) R/N;
clock alerts `pb_clock/models/clock_alert.py:250-267` R; payday `pb_blueprint/models/blueprint_calendar.py:
249-280` R/N; leave days `pb_timeoff/models/workflow_lines.py:44-66` R+C; stock leave duration F20.
Dead on 19 (cannot load): `hr_holidays_public`, `hr_shift`, `hr_shift_holidays_public`, `ohrms_overtime`,
`hr_attendance_report_theoretical_time`, `hr_attendance_hour_type_report`; `pb_hr_workforce/models/
attendance_weekentry.py:100-106` reads a missing model and returns nothing. Insights/Learn/PayAI only use
the word "holiday" (no row reads).

**F29. Existing country seams near holidays.** None on rows/batches. Country is always the company's
(pb_holidays.py:224-229; holiday_journey.py:57 `pb.holiday.policy.note.country` is a Char; :102-105;
`pb_workforce_setup/models/holidays.py:36,45-73,231-246`). Employee country of work = `payroll_country`
Selection on `hr.employee` (base `pb_hr_payroll_base/models/hr_payroll_structure_base.py:260-272`: VN, ID,
IN, SG, MY; `selection_add` TH, KH, PH in `employee_work_timezone.py:88-89`; label "Country of Work" in
`pb_employee_form_tidy/models/hr_employee.py:28-31`). Mirror `pbfs_country_of_work_id` is computed,
NOT stored (`pb_form_studio_people/models/hr_employee.py:76-90`) — cannot be used in a domain/SQL.
TIME OFF's own resolver `_emp_country` = absence policy country → `payroll_country` → company country
(py:109-116).

**F30. What must not change.** (1) Stored `number_of_days` of approved leave already paid in a done
payslip/pay run (F25 rewrites it on any holiday row write in that company/date). (2) Done payslips' worked
days lines (stored; only a recompute changes them — never trigger one). (3) Published `pb.holiday.batch`
rows (immutable evidence, holiday_journey.py:33-45) and their `pb_holiday_batch_id` links
(`ondelete='restrict'`). (4) Policy postings/allocations (frozen). (5) The holiday screen's "everyone may
read" rule (pb_holidays.py docstring :1-25). (6) Employees' working-hours calendar (moving someone to
another calendar changes their attendance intervals and timezone → payroll/attendance).

**F31. SQL to run on the server (read-only; per database `payobook, payobook_template, p0clone, rize,
sudima`; never abm).**
```sql
-- Q0 modules
SELECT name, state, latest_version FROM ir_module_module WHERE name IN ('pb_timeoff','pb_hiring',
 'pb_leave_setup','pb_ess_workforce','pb_mission','pb_approval_config','pb_learn','pb_updates',
 'pb_hr_payroll_formula','pb_form_studio_people','pb_workforce_setup','pb_shift_patterns',
 'pb_attendance_policy','pb_time_pay') ORDER BY 1;
-- Q1 companies
SELECT c.id, c.name, co.code AS company_country, c.resource_calendar_id
FROM res_company c LEFT JOIN res_country co ON co.id = c.country_id ORDER BY c.id;
-- Q2 calendars: holidays and people on each
SELECT rc.company_id, rc.id, rc.name, rc.tz, rc.pb_timezone_origin_id AS origin,
 (SELECT count(*) FROM resource_calendar_leaves l WHERE l.calendar_id = rc.id AND l.resource_id IS NULL) AS holidays,
 (SELECT count(*) FROM hr_employee e JOIN hr_version v ON v.id = e.current_version_id
   WHERE e.active AND v.resource_calendar_id = rc.id) AS people
FROM resource_calendar rc ORDER BY 1, 2;
-- Q3 holiday rows by company / calendar / year / kind (calendar NULL = applies to every calendar)
SELECT company_id, calendar_id, extract(year FROM date_from)::int AS yr, pb_holiday_kind, count(*)
FROM resource_calendar_leaves WHERE resource_id IS NULL GROUP BY 1,2,3,4 ORDER BY 1,2,3,4;
-- Q4 people by company x country of work x calendar
SELECT e.company_id, coalesce(e.payroll_country,'(none)') AS country_of_work,
       v.resource_calendar_id AS cal, rc.tz, count(*)
FROM hr_employee e JOIN hr_version v ON v.id = e.current_version_id
LEFT JOIN resource_calendar rc ON rc.id = v.resource_calendar_id
WHERE e.active GROUP BY 1,2,3,4 ORDER BY 1,2,3;
-- Q5 people whose country of work differs from their company's country but who use the company calendar
SELECT e.company_id, e.payroll_country, co.code AS company_country, count(*)
FROM hr_employee e JOIN hr_version v ON v.id = e.current_version_id
JOIN res_company c ON c.id = e.company_id LEFT JOIN res_country co ON co.id = c.country_id
WHERE e.active AND e.payroll_country IS NOT NULL AND v.resource_calendar_id = c.resource_calendar_id
  AND e.payroll_country <> co.code GROUP BY 1,2,3;
-- Q6 leave that a holiday move would re-count (per company, approved/waiting, from 2026)
SELECT employee_company_id, state, count(*), sum(number_of_days) FROM hr_leave
WHERE state NOT IN ('refuse','cancel') AND request_date_to >= '2026-01-01' GROUP BY 1,2 ORDER BY 1,2;
-- Q7 published holiday batches
SELECT company_id, year, state, count(*) FROM pb_holiday_batch GROUP BY 1,2,3;
-- Q8 sizes (K)
SELECT company_id, count(*) FILTER (WHERE active) FROM hr_employee GROUP BY 1 ORDER BY 2 DESC;
SELECT state, count(*) FROM hr_leave GROUP BY 1;
SELECT count(*) FROM hr_leave_allocation WHERE state = 'validate';
SELECT company_id, count(*) FROM hr_leave_type WHERE active AND requires_allocation GROUP BY 1;
```
(`hr_version` and `employee_company_id` verified as columns on local `sf_t2_base`; `pb_holiday_kind` /
`pb_timezone_origin_id` exist where pb_timeoff / pb_hr_payroll_formula are installed — Q0 first.)

**F32. Designs for "a holiday belongs to a country of work".**

*Design A — country field on the holiday row, filter in readers.* Add `pb_country_id` to
`resource.calendar.leaves`; patch `resource.calendar._leave_intervals_batch` (or every reader) to drop a
global row whose country ≠ the resource's employee country. Blast radius: EVERY stock and pb consumer at
once (leave duration, om payroll worked days, work entries, attendance overtime, `plan_days` due dates,
shift patterns) via a core method override; calendar-only calls (no resource: `get_work_hours_count`,
`plan_days`, `_get_unusual_days`) have no employee → country unknown → need a fallback; adding the field
re-evaluates nothing, so stored leave durations silently disagree with the new rule until each is touched.
Highest risk; NOT recommended.

*Design B — country calendars (RECOMMENDED).* A holiday is written to the calendar(s) of its country;
stock's existing calendar filter does the rest. Concretely: (1) add stored `pb_country_id` on
`resource.calendar` (company default calendar = company country; clones = country of their tz, or set when
`_pb_in_work_timezone` creates them for a `payroll_country`) and on `resource.calendar.leaves` (the row's
country, = its calendar's) and on `pb.holiday.batch`; (2) `_create_row` / `publish_import` /
workforce-setup writers take a country and write one row per calendar of that company whose
`pb_country_id` matches (clone calendars included), fixing the company-only duplicate/conflict checks
(pb_holidays.py:277-284, holiday_journey.py:135-139) to company + calendar; (3) holiday screen, `/my/holidays`,
team banner, home/new-hire cards read by country (the employee's calendar's rows, de-duplicated by
name+date across clones) instead of by company; (4) a one-off, owner-approved, DRY-RUN-FIRST sync that
copies missing current/future-year holidays onto clone calendars of the same country, reporting per company
the leaves F25 would re-count (Q6) and excluding any leave inside a closed pay period (or running only for
dates after the last done pay run). Blast radius: the writer + ~6 company-only readers; stock consumers
untouched; payroll changes only where a person was previously NOT given their own country's holiday (which
is the bug being fixed). Employees on the company calendar whose country ≠ company country (Q5) keep their
calendar; they are LISTED with a guided "move to the <country> working hours" action (owner decision,
because it changes timezone and attendance intervals — F30.6).

*Design C — stock only.* No stock mechanism maps holidays to countries (F24). Using `calendar_id = False`
spreads a row to every calendar of the company — the opposite of what is wanted. Not viable.

*Design D — display only (fallback if B is refused).* Tag rows with a country for the Holiday calendar,
compare and Next holidays, but leave counting as today. Cheap, but the Apply panel's "skipped days" would
then contradict stored `number_of_days` for clone-calendar people — not honest; only acceptable if the
panel reads the same calendar stock reads (then it is honest about today's behaviour, just not
country-correct).

**Pick: B.** Smallest blast radius because stock already filters by calendar and the per-country calendars
already exist for every employee created with a known country (F27); the change is in OUR writers/readers.
Highest risk item: the sync's `_reevaluate_leaves` side effect (F25) — needs a dry-run count, a
pay-period guard and owner approval per database; on `rize` (production) a FRESH dump of that DB before the
sync (CLAUDE.md fast-path rule).

---------------------------------------------------------------------------------------------------------

## E. Calendar › Leave calendar

**F34. Where it lives.** NOT a calendar module: `pb_hiring` (released 2026-12-09 08:48 Sydney in
pb_hiring 19.0.2.31.8; commits `a7402607e`, `d360371e9`, `3ed024824`; the Codex worktree
`/private/tmp/pb-leave-cal-1208` still exists, detached at `8d651517a`, all on origin/19.1).
Server: `pb.shared.calendar` (`pb_hiring/models/shared_calendar.py:30-31`), `events(start, stop,
local_start=None, local_stop=None, leave_only=False)` (:87-148; internal users only `_require` :48;
range ≤ 63 days `_range` :56), `_approved_leave(first, last, date_first, date_last)` (:150-178): NO sudo,
`state='validate'` only, `company_id in env.companies`, cap 1000 (+`truncated`), type name shown only to
officers / the employee / their leave manager (:161-163) else "Time off"; `open_record('leave:<id>')`
(:222-260, `check_access('read')`, read-only form dialog). Client: `SharedCalendar` exported
(`pb_hiring/static/src/js/shared_calendar.js:42`), prop `leaveOnly` → month view (:50), loads via orm
itself (:90,:106), 60 s auto refresh; `CalendarGrid` NOT exported (:20, wraps `useFullCalendar`);
`CalendarHub` lens `{key:"leave", label:"Leave calendar", Component: SharedCalendar, props:{leaveOnly:true}}`
(:307-316), client action `pb_shared_calendar` (:316), sidebar for `base.group_user`
(`pb_hiring/views/shared_calendar.xml:3-10`). Visibility = stock `hr.leave` read rules (own; responsible's
team; officers all; multi-company) — no department scoping. No tests cover the leave path
(`pb_hiring/tests/test_shared_calendar.py` last changed 2026-10-28). Leave labels are JS literals inside
`t-esc` → not translated (UNKNOWN until checked in vi; likely English).

**F35. Reuse, not a second copy.** pb_timeoff cannot import `@pb_hiring/js/shared_calendar` without
depending on pb_hiring (it does not, F1) — that would make Time Off require Hiring and auto-install it.
Recommended seam: build the month grid in pb_timeoff (`LeaveMonth` component, `@pb_timeoff/js/leave_month`)
with its own read method on `pb.timeoff` that (a) for officers reads under the officer gate (approved +
waiting, holidays by the person's country — mock-up :551-554), (b) for anyone else reads as the real user
(no sudo; approved only; type name rule copied from shared_calendar.py:161-163). Register it in a registry
category (e.g. `pb_leave_month_view`) and make pb_hiring's `leave` lens look it up at run time and fall back
to `SharedCalendar leaveOnly` when pb_timeoff is absent — the MISSION_LENSES "string literal + test that
both spellings agree" precedent (`pb_mission/static/src/js/pb_mission.js:200-227`). No manifest dependency
either way. UNKNOWN: which databases have pb_hiring and pb_timeoff installed (Q0 in F31).

---------------------------------------------------------------------------------------------------------

## F. Approvals

**F36. `act(leave_id, action, note)`** (py:619-644): officer gate, whitelist approve→`action_approve`,
refuse→`action_refuse` (refuse needs a note, posted as `mt_note`), runs AS THE REAL USER. `hr.leave`
`action_approve/refuse` are overridden (`pb_timeoff/models/hr_leave_approval.py:551-595`): if the company
runs leave through the approval engine (`_leave_engine_managed` :103-113 — an active
`biz.approval.binding` for process key `leave`) and the leave has an open request, the press becomes
`biz.approval.engine.decide(request, active_step.key, 'approve'|'reject')`; otherwise stock. The last
approver's `_approval_apply` (:403-429) calls stock approve as themselves (both tiers). `decide`
(`biz_approval_workflow/models/engine.py:1183-1223`) requires the caller to hold an OPEN SEAT on the active
step ("This step is not waiting for you." AccessError), row lock, lock_revision check, idempotency key.
Second approval = state `validate1` (label "Second approval"). "Sent back" = refused + `pb_sent_back`
mark (`_approval_return` :440-462; `pb_timeoff/models/leave_sent_back.py`); "Ask again" = new request
via `apply_on_behalf(..., again_of)` (py:646-691) / ESS `apply_leave(again_of)`.

**F37. Bulk approve precedent.** `pb.approval.inbox.decide_many(request_ids, revisions, confirmed,
batch_size)` (`pb_approval_config/models/inbox_facade.py:1329-…`): approve only, `MAX_BULK = 50`
(:63), each request in its own savepoint as the real user via `engine.decide`, `_can_bulk` re-asked
server-side (:559), process flag `bulk_ok` / `bulk_confirm` (`biz_approval_workflow/models/process.py:
77-90`), idempotency key per (user, request, step, revision), per-row result list. pb_timeoff does not
depend on pb_approval_config. So the builder should implement `pb.timeoff.act_many(leave_ids)`: officer
gate, ≤ 50, per-leave savepoint calling the SAME `action_approve` as `act` (engine-managed leaves go
through `decide`, so seat/independence rules hold), respect the `leave` process's `bulk_ok` when the
engine manages the company (`'biz.approval.process' in env`, `_by_key('leave')`), return
`[{id, ok, state, error}]`, never sudo. Tick boxes only on cards with `in_queue and can_approve`.

---------------------------------------------------------------------------------------------------------

## G. Access

**F38. Who sees TIME OFF.** Lens groups `hr_holidays.group_hr_holidays_user`, `hr.group_hr_manager`,
`om_hr_payroll.group_hr_payroll_manager` (pb_mission.js:163-165; same tuple `_OFFICER_GROUPS` py:24-28 and
`TIMEOFF_OFFICERS` `timeoff_palette.js`); `_require_officer` also passes `base.group_system` (py:55-65).
All reads are sudo behind this gate, company-scoped by `env.companies` (py:1-15 doctrine; `_co_ids`
py:68-69). The Holidays lens is open to everyone in Workforce (`groups: []`, timeoff_palette.js
registration) and its reads are sudo over public rows only; writes are officer (pb_holidays.py:1-25, 51-53).

**F39. Changing a balance.** Stock: `hr.leave.allocation` CRUD for `hr_holidays.group_hr_holidays_user`
(ir.model.access.csv:6) with rule "officer may create/write any allocation except their own validated one"
(`~/odoo19/odoo/addons/hr_holidays/security/hr_holidays_security.xml:216-229`); approving an allocation
re-checks rights (`_check_approval_update`, hr_leave_allocation.py:938-985: nobody but an Administrator
approves their own). A payroll manager without the holidays group passes `_require_officer` but cannot
create allocations. Policy-managed allocations are frozen (`rize_policy.py:867-881`). Precedent for an HR
officer writing balances: Updates writes as the proposer after rails, elevating only the create+approve
(`pb_updates/models/updates_leave.py:20-35, 265-330`). So "Change a balance" should require
`hr_holidays.group_hr_holidays_user`, create a regular allocation AS THE REAL USER (name = reason, `notes`
= reason + who), approve it with stock `action_approve`, refuse on policy-bound kinds with a sentence
pointing to the policy screen, and hide the button for the other two groups.

**F40. Money.** Contract `wage` has no `groups=` (`hr_contract/models/hr_contract.py:41`); masking is in
code: `_cd_unmask_wage()` = `om_hr_payroll.group_hr_payroll_manager` or admin
(`pb_contracts/models/pb_contract_360.py:46, 261-263`; same rule `pb_employee_vault/models/pb_people_360.py:
40`, `pb_report_builder/models/report_builder.py:163`). An HR officer (`group_hr_holidays_user`) must NOT
see the "value of untaken leave" card. Currency: `hr.contract.currency_id` is computed from the CONTRACT's
`payroll_country` (VND/IDR/INR/SGD/MYR, else company currency)
(`pb_hr_payroll_base/models/hr_payroll_structure_base.py:286-302`). Daily rate: no shared helper; nearest
`hr.contract._pb_hourly_rate()` (display only, `pb_schedule/models/hr_contract.py:55`), structure
`working_days_per_month` default 22 (`pb_hr_payroll_base/models/hr_payroll_structure_base.py:104`), exit
assessment `salary / exit_divisor` (default 30) (`rize_policy.py:120, 550-612`). Never-add-currencies
precedents: `pb_report_builder/models/report_builder.py:1229` `_aggregates`, `pb_pay/models/
pb_pay_fairness.py:378`. So the builder should compute value per country of work, in the contract currency,
`wage / working_days_per_month` (structure value, else 22, and SAY which), only for payroll managers/admins.

**F41. Gating by tab (by precedent).** Overview, Balances, Leave calendar, Holiday calendar (read), Leave
records (read), Reports (non-money) → officer tuple (`_require_officer`). "Change a balance" →
`hr_holidays.group_hr_holidays_user` (F39). Money card → `_cd_unmask_wage` rule (F40). Holiday add/import
→ officer (existing). Multi-company: every read filters `employee_id.company_id in env.companies` (existing
pattern py:155-158).

---------------------------------------------------------------------------------------------------------

## H. Reports and downloads

**F42. Excel precedents.** Shared: `pb.filter.mixin.pbf_export_table(filters, search, sort, columns)`
(`pb_filter_kit/models/filter_mixin.py:683`; writer `_xlsx_bytes` :744, formula-injection guard `_set_text`
:799, `EXPORT_CAP = 10000` :726) + JS `saveFile(res)` (`pb_filter_kit/static/src/js/list_table.js:493`,
importable as `@pb_filter_kit/js/list_table`, already used by `pb_report_builder/.../report_builder.js:25`).
Custom workbook closest in subject: `pb.updates.desk.download_leave_sheet(cutover, type_ids, filters)`
(`pb_updates/models/updates_leave_desk.py:668-782`, returns `{ok, file_b64, filename, mimetype, rows,
total, columns, truncated}`). So the builder should return that same dict shape from
`pb.timeoff.download_balances(...)` / `download_records(...)` (openpyxl, reuse `_xlsx_bytes` if importable,
else copy the guard) and call `saveFile` — no new dependency (pb_filter_kit is already one).

**F43. Charts.** No chart component in pb_timeoff's dependencies. `pb_import_kit` gives `QuietGlance`
(`pb_import_kit/static/src/xml/quiet_board.xml:25`, already used, js:112-125) and `QuietSteps`.
Chart.js helpers live in `pb_explorer/static/src/js/pbex_charts.js` and CSS bar patterns in
`pb_workforce_insights/static/src/js/workforce_insights.js:132,155-214` and `pb_dashboard` `sparkPath`
(js:381) — all would add heavy dependencies. The mock-up's charts are plain CSS bars (`.hb`, `.colc`,
mock-up :204-212, 612-615). So the builder should draw them as CSS bars in pb_timeoff (copy the
`bar()` idea), not import a chart library.

**F44. Existing computations to reuse.** `pb_workforce_insights._leave(scope)`
(`pb_workforce_insights/models/pb_workforce_insights.py:443-…`): out today, pending, `by_type` top 8,
`by_month` (days booked to the month of the FIRST day — a cross-month leave is not split), caps 1000/20000;
gated by payroll-analytics groups only (:41). `pb_insights._pulse_leave` (`pb_insights/models/
pb_insights.py:884`). `pb_report_builder` has a `time_off` subject (`subjects.py:112`) and `leave_days`
count (:277) but no allocation subject. Carry cut-off: `pb.timeoff.carry.log` watch — `_cutoff_for`
(`carry_watch.py:94`, param `pb_timeoff.carry_cutoff` 'MM-DD', default 12-31), `_warn_months` (:111,
default 6), `_watch_company` (:176-235: kinds with `pb_carry_cap_days > 0`, `left >= cap` → warned once per
cut-off year; `_warn` emails employee + manager). "No break lately": nothing exists. So the builder should
compute "month by month" by SPLITTING each leave's days across months (via the F22 day list or calendar
days), not copy insights' first-day rule, and label the cut-off with the configured date, not "31 Dec".
Existing user-visible tenant name to fix when P3 touches the file: `holiday_journey.py:101`
"The supplied reference workbook is for Rize’s 2026 review." (AGENTS.md:64; plus the hard-coded
`dbname != 'rize'` gate).

---------------------------------------------------------------------------------------------------------

## I. Learn and translations

**F45. Anchors on this page.** `pb_learn/static/src/anchors.json:1745-1766` registers `wf-timeoff` (hero +
Apply for), `wf-outtoday` (reserved), `wf-leave-queue`, `wf-leave-filters` (reserved); template in the
scan list (:2751). Lesson L21 steps 3-4 (`docs/tutorial_poc/author/data.js:7213, 7231`, generated into
`pb_learn/static/content/learn_content.json` ~44849/~44890), walkthrough `sc_wftime` step `leave`
(data.js:16729,16753), screen `wftimeoff` (data.js:11167: `action_tags: pb_timeoff`, places
`pb_workforce:timeoff`), hub_workforce task (data.js:11492-11513), generator map
`tools/gen_learn_data.py:226`, contract list `docs/tutorial_poc/author/contract.json:1749-1758`.
Practice copy `pb_learn/static/src/engine/screens.js:2610-2650` (`wftime()`: queue, header+Apply for,
filter chips) and fixture `fixture.js:2086-2098, 2372-2381`.

**F46. Hover help.** `pb_timeoff/learn_manifest.py` screen `wftimeoff` (:4, path `{tag: pb_workforce, lens:
timeoff}` :11-14), fields apply/employee/type/start/end/note/file/cancel with selectors on
`.hero-tools .pbto-btn.primary`, `.pbto-modal.wide …`, `.emp-pick`, `.fld-row`, `.m-f` (:25-275) and
`from` code refs (`openApply`, `closeApply`, `applyTypes`, `search_employees`, `apply_on_behalf`).
`pb_learn/tests/test_guide_truth.py` (tag `learnrev`) + `guide_truth.py:313-352, 419-424`: each column
label must be one text node on the page with matching vi_VN msgstr; `from` names must exist; no "Odoo".
Selectors are NOT tested (fail silently). So the builder should either keep the drawer's class names and
labels (Apply for, Employee, Leave type, From, To, Note, File leave, Cancel) or update the manifest + .po +
Learn content in the same phase (FILTER_WAVE_COMMON.md:22-23; bump `pb_learn`).

**F47. Not covered by Learn today:** Holidays lens (`pb_holidays.xml` has no `data-coach`), Calendar ›
Leave calendar, `/my/work/leave`, `/my/holidays`, Me home leave card (`pb_me_portal/models/pb_me_home.py:
117,121,302,533`). `pb_coach` no longer exists (anchors.json:56-64). `pb_learn/tests/
test_learnrev_lesson_door.py:39` lists `'wftimeoff': ''` (no lesson yet).

**F48. .po rules.** A code entry loads only with `#. module: <m>`, `#. odoo-javascript` (or
`-python`) and `#: code:addons/<m>/…:0`, appended as plain text, never `polib.save()` (LP15
LEAVEPOLICY_LEDGER.md:72; AM147 APPROVAL_MATRIX_LEDGER.md:203; SF107 SETTINGSFLOW_LEDGER.md:140; example
`pb_timeoff/i18n/vi_VN.po:52-56`). msgid must match exactly (SF103); no duplicates
(`polib.pofile(path, check_for_duplicates=True)`, SF104); a word goes in the .po of the module whose code
calls it (SF102); only template text nodes and static `placeholder/title/aria-label/alt/label` are
extracted — English inside an expression needs a `_t()` getter (SF93; W80). `pb_timeoff` has no `.pot`;
`vi_VN.po` 204 msgids, `id_ID.po` 89. Test `pb_timeoff/tests/test_leavefix_checks.py:280-304` requires
non-empty msgstr, no "Odoo", placeholders kept, in BOTH files for its entries. Checks: Odoo's
`PoFileReader` parse per touched file and `msgfmt --check-format`. Code translations need a restart +
asset purge, not just an upgrade (LR76). The "owner parked unwritten Vietnamese" ruling of 2026-12-09
(MEMORY: settings-flow-program) is NOT in the repo; the written rule for NEW strings is still "vi + id from
the start" (R7). UNKNOWN whether the parking applies to TIMEOFF2 — ask once.

---------------------------------------------------------------------------------------------------------

## J. Other sessions / conflicts

**F49.** `origin/19.1` == `c1929d3bd` (last fetch 2026-12-09 12:56). `docs/deploy/PENDING.md` on
origin/19.1: one Pending row "Workforce attendance and overtime settings" (`codex/workforce-rules-20261209`,
pb_attendance_policy + pb_settings, "Do not release this row yet") — touches no TIME OFF module. Released
today and touching our area: Leave calendar (pb_hiring 19.0.2.31.8, PENDING.md:21), Settings tidy
(pb_hiring, :19), pb_leave_setup 19.0.1.3.4 (:23). Active worktree `/private/tmp/payobook-workforce-rules-
20261209` (3 unpushed commits + edits) touches biz_approval_workflow, pb_approval_config,
pb_attendance_policy, pb_hr_payroll_formula, pb_settings — overlap risk with P2 (bulk approve reads
`biz.approval.process`) and with Design B (`pb_hr_payroll_formula/employee_work_timezone.py`,
`pb_attendance_policy/clock_payroll.py` are holiday readers/writers). Commits since 2026-12-02 on our
modules are all already on origin/19.1: pb_leave_setup `6c3c6187f, 3a1b970a5, 3ab4633f3, 53ed7afdb`;
pb_mission `a0261d9be` (learn_manifest); pb_timeoff `11f6d9e3d` (learn_manifest + vi_VN.po); nothing on
pb_ess_workforce, pb_me_portal, pb_filter_kit, pb_import_kit. No parked branch or other worktree has
unpushed work on pb_timeoff/pb_leave_setup/pb_ess_workforce/pb_mission/pb_hiring. The main checkout's
local `19.1` is 306 commits behind origin (do not build from it).

---------------------------------------------------------------------------------------------------------

## K. Performance

**F50. Sizes and caps in force.** Biggest tenant ≈ 4,500 employees (payobook demo world;
`_BALANCE_PAGE` comment py:39, ess_workforce.py:451-453, carry_watch.py:42-45). Caps: heatmap scan 3000
(py:38), balance page 30 (py:39), Out-today cards 16 (py:40), queue page 30 (max 200, py:45, 606),
ESS list 120 (ess_workforce.py:66), shared calendar 1000 rows / 63 days (shared_calendar.py:56-63,159),
holiday companies 8 (pb_holidays.py:43), export 10,000 rows (filter_mixin.py:726), carry watch chunk 200
(carry_watch.py:45), bulk approve 50 (inbox_facade.py:63). `_pb_expired_parts` calls stock
`_get_consumed_leaves` for every employee holding an expired allocation (py:393-400) — with year-end
expiry that can be most of a company; measure.
**F51. New views that need paging/caps.** Balances (page 30–50 rows, but the TOTALS row and the quick
filters "2 days or less", "has a request waiting", "will lose days", "nothing taken" must be computed
server-side over the whole filtered set — read_groups, not per-row Python); By-person wall chart (page
people, 50 per page; one leave scan per month capped like the heatmap); Month grid (reuse 1000 cap +
"more" note); Leave records "Every entry" (page 80, newest first, mock-up :588); Year summary (paged
like Balances); Reports (aggregate read_groups only; value card reads one contract per person — 4,500
reads → one `search_read` with fields `wage, payroll_country, structure` then group in Python); Holiday
calendar (≤ 2 years × countries, small). Measure with Q8 sizes on payobook before fixing caps.

---------------------------------------------------------------------------------------------------------

## L. GAPS — mock-up items the data model cannot support honestly today

| # | Mock-up item | Why not | Cheapest honest alternative |
|---|---|---|---|
| L1 | "Changed by HR" negative (take days away) | regular allocation must be > 0 (F18 CHECK) | "Take away" lowers the number on the person's newest hand-made allocation of that kind (tracked in chatter, reason posted as a note); refuse on policy/earned/opening allocations with a sentence; or record a validated HR-filed leave of a "Balance correction" kind — owner choice |
| L2 | "Carried in" column for everyone | only policy carry postings, Updates `carried`, stock accrual carry-over are marked | show the number where marked, "—" elsewhere, with a one-line note |
| L3 | Dated "Leave taken" before go-live (passbook chunks) | Updates stores one `taken` number per cutover | one line "Taken before <cutover date> (opening balance)" |
| L4 | "Days that will be lost on 31 Dec" (number + quick filter + report + "Will lose days" chip + Apply warning) | no general "how many carry over" per kind: `pb_carry_cap_days` is a WARNING threshold (`leave_rules.py:76-83`); real loss exists only for allocations with `date_to` (incl. `pb_ls_expire_months`), policy editions (`_carry_limit`), stock accrual carry-over; cut-off date is a parameter, not 31 Dec | count only real rules (allocation expiry via stock `closest_allocation_expire`, policy `_carry_limit`, accrual plan); for kinds with only a warning threshold say "above the carry-over warning"; label with the configured cut-off date |
| L5 | Hong Kong (and any country outside VN/ID/IN/SG/MY/TH/KH/PH) | `payroll_country` selection lacks HK (F29); contract currency map lacks it (F40) | example data only; a new country needs `selection_add` + currency map — out of scope unless the owner asks |
| L6 | Country-of-work chips/filter for everybody | many people have no `payroll_country` (local `sf_t2_base`: 19 of 27); resolver `_emp_country` uses policy → payroll → company country and is not a stored field | filter domain = `payroll_country = X OR (payroll_country IS NULL AND company.country = X)`; show "(country from company)" note; UNKNOWN share on live (Q4) |
| L7 | Holidays by country of work in leave counting | holidays sit on company calendars; clones miss later holidays (F27) | Design B (F32) in P3; until then the Apply panel must read the SAME calendar stock reads |
| L8 | "Optional holiday" kind (India) | `pb_holiday_kind` = public / collective / company only (holiday_journey.py:10) | add `optional` kind (excluded from counting) in P3, or drop optional from the screen |
| L9 | Collective leave taken from annual leave (Indonesia) | stored as a holiday kind; counting treats it as a day off; clock payroll excludes it from paid holidays (`clock_payroll.py:118-151`) | show as "Collective leave" in the Holiday calendar only; no balance deduction in this programme |
| L10 | "Goes to <name> for approval" before a request exists | engine `preview` needs config rights (`engine.py:213-…` `_require_config`) | officer drawer: engine preview under sudo after the officer gate (read-only); employee form: `leave_manager_id` name, or omit |
| L11 | Approve in bulk with second approvals | engine decides one step per press; `bulk_ok` may be off for `leave` | F37: per-row result, "N approved, M need you to open them" |
| L12 | "Balance on a date" for earning kinds / next year | no simulation to an arbitrary date for pb_ls kinds; next-year grant known only for policy/yearly kinds (F19) | show the steps that are knowable and one line "later months not shown" |
| L13 | Value of untaken leave "monthly pay ÷ 22" | no per-person daily-rate field; divisor differs (22 structure default vs 30 exit divisor) | wage ÷ structure `working_days_per_month` (else 22), stated on the card; payroll managers only; per currency |
| L14 | Month-by-month report exact per month | insights books a leave to its first month (F44) | split days by month via the day list (F22) |
| L15 | "Remind" button on cut-off list | carry watch warns once per person per cut-off year (`carry.log`) | reuse `_warn` and its log row; button disabled after a warning with the date shown |
| L16 | "Others in the team off then" on the EMPLOYEE form | privacy: employees cannot read colleagues' leave (stock rules) | employee form shows a count only ("2 people in your team are off then"), names for officers/managers only — owner confirm |

---------------------------------------------------------------------------------------------------------

## Phase-plan notes (for the designer)

1. P1 should also carry F17 (the one balance method) — every later tab reads it.
2. P2 needs the shared vals/day-count helper (F22/F23) that both the HR drawer and `/my/work/leave` call;
   pb_timeoff must not import pb_ess_workforce (dependency direction), so put it on `hr.leave` /
   `pb.timeoff` and let pb_ess_workforce call it (FACT: `pb_ess_workforce/__manifest__.py` depends on
   `pb_timeoff`, ~:64; `pb_leave_setup` depends on both, :37-38).
3. P3 (holidays by country) is the only data-changing phase: split it into P3a (country fields, writers,
   readers, Holiday calendar, Leave calendar views — no data move) and P3b (the dry-run + owner-approved sync
   per database, fresh `rize` dump). P3b is "risky" tier.
4. The Leave calendar move touches pb_hiring (another session's recent work): registry seam, no manifest
   change (F35).
5. Learn (F45-F47) and .po (F48) belong in EVERY phase that changes text, not only P4.
