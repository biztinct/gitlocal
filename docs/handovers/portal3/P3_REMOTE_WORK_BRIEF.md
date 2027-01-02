# P3 — Remote work: rules, request, approval, employee page
Read SHARED_NOTES.md in this folder first. Worktree: /Users/adity/Documents/GitHub/gitlocal-worktrees/portal3-remote
P4 (the HR rules screen, the HR list, office days on employee pages) follows in the same worktree. Build P3 so P4 only adds screens.

## The policy in generic words (owner decisions, final)
- "Remote work" = working from outside the home city, or outside the country. Home days inside the city are normal: no request, never counted. The page says so at the top.
- Separate request type. NOT a leave type; it never touches leave balances, timesheets or pay.
- Per calendar year (resets 1 January, no carry forward): 20 working days, 2 requests; one request at most 10 working days. All numbers are fields on the rules record.
- Working days = the person's own working hours, without weekends and public holidays (reuse `pb.timeoff` helpers `_cal_emp_calendars`, `_cal_working`, `_cal_holidays`, `_cal_shown_days`, pb_timeoff/models/timeoff_calendar.py:73-160).
- Place is mandatory: "In <country>, outside <home city>" (allowed) or "Outside <country>" (max 5 hours' time difference, and needs specific approval). More than 5 hours: not eligible; exactly 5 is allowed.
- Over any limit or not eligible: the request cannot be sent; say why in one plain sentence and show the button "Apply for annual leave" (to /my/work/leave).
- Company equipment taken abroad needs prior approval in the same request: destination, travel dates, contact details, list of equipment.
- The employee pays all travel and remote-work costs: a short sentence on the form and an acknowledgement tick. No expense flow.
- Approval: reporting manager, then country head; HR is told, never approves. CEO alone for Leadership Team members and people reporting directly to the CEO. If the manager IS the country head: one approval.
- The CEO may have no login: the rules hold a stand-in who approves until the CEO has one.
- Only people covered by an active rules record see the tile, pill and page. Other countries see nothing.

## Verified facts (do not work these out again)
- Approval engine: biz_approval_workflow. Mixin `biz.approval.adapter.mixin` (adapter.py:19): must implement `_approval_context` :56, `_approval_capabilities` :69, `_approval_coverage_scopes` :74, `_approval_apply` :79; optional `_approval_validate/_advance/_return/_reject/_withdraw/_freeze/_detail/_card_count/_manager_uids/_slot_uids`.
- Catalogue row `biz.approval.process`: copy pb_approval_config/data/processes.xml:226-233; ship it noupdate from YOUR module. Seeding: `_approval_seed_default(company)` with `Seed.lay`, see pb_business_trip/models/pb_business_trip_approval.py:27-109 and biz_approval_workflow seed.py:319-347. New companies and a post-init hook must both get the route.
- Examples to follow: pb_business_trip_approval.py (conditions on facts, `work_abroad` :49-72) and pb_hr_workforce/models/overtime_request_approval.py:44-166 (raw mixin, `seat_user_ids` so approvers can read the record).
- Approver modes (definition.py:31): `manager`, `adapter` (asks `_approval_slot_uids`, adapter.py:206), `role`, `country`, ... Conditions test facts only; a missing fact is False, so ALWAYS supply every fact.
- There is NO automatic collapse of a repeated approver (engine.py:888-910) and no "reports to the CEO" condition. Supply facts: `ceo_route`, `manager_is_head`, `abroad`, `equipment_abroad`. Intended route: step manager when not ceo_route and not manager_is_head; step country head (adapter slot) when not ceo_route; step CEO (adapter slot: CEO login, else stand-in) when ceo_route; step notify HR always.
- Missing manager blocks with `manager_missing` (engine.py:504-510). `notify` steps exist (:1362, :1411).
- Manager portal cards: `/my/team/approvals` (pb_me_team), fed by `_approval_context['title']`, `_approval_card_count`, `_approval_detail` (shape adapter.py:118-126).
- Work pills: `pb_ess_workforce.work_nav` (views/portal_templates.xml:108-126). Inherit it and add the pill after Overtime, only for covered people. Your page must t-call it too.
- Equipment: `pb.asset.assignment` (pb_assets/models/asset_assignment.py:20), `employee_id`, `state='open'`.
- Country of work: `hr.employee.payroll_country` (stored Selection code, may be empty).
- Closest employee page: pb_me_trip (controller, live card, My requests source, Needs you row).

## Build: new module `pb_remote_work`
Models
1. `pb.remote.policy` (one active per company + country): home city name, home time zone, days per year, requests per year, days per request, max time difference, allow_abroad, country head employee, CEO employee, CEO stand-in user, leadership employees (m2m), HR people to tell, equipment rule on/off; office-day fields: on/off, first date, every N weeks, scope by excluded job titles and excluded employees ("existing remote arrangement", with an optional note and end date per person). Validate all numbers and dates.
2. `pb.remote.work`: employee, policy, dates, place kind, country, city, time zone, time difference (frozen), working days (frozen, split per calendar year), purpose, contact phone, contact address, equipment lines + free-text item, cost acknowledgement, abroad approval and equipment approval (who, when), state draft/submitted/approved/refused/cancelled, snapshot of the limits used.
Rules
3. Time difference: countries with one offset need nothing more; countries with several offsets ask for the time zone. Take the LARGEST difference over every day of the request, so daylight saving counts (a place can be 5 h in summer and 6 h in winter).
4. Quota: waiting and approved requests hold days; refused, withdrawn, cancelled give them back. A request across New Year uses each year's days for its own days, and counts as a request in the year it starts. Lock per employee while sending so two quick sends cannot pass the limit. Refuse overlap with another live request, zero working days, and a start before today in the person's zone.
5. Every rule is checked on the SERVER at send and again at approval of a step; the page preview is only a help.
6. Abroad: the LAST approver must tick "I approve working from abroad" and, when equipment is listed, "I approve taking this equipment". Approve is refused without them, through EVERY door (manager portal, HR inbox, any bulk or fast approve: switch those off for such requests). Find how the engine can take extra input on a decision; if it cannot, add the smallest general hook and say so in the report. Record who and when.
7. CEO route applies when the person is in the Leadership list or their manager is the CEO employee. CEO with a login wins over the stand-in. Neither present: the request waits with a plain reason that HR can see. Nobody approves their own request (also the stand-in and the country head): fall to the CEO route, then to the blocked reason.
Employee pages
8. Tile "Remote work" / "Ask to work from another place" at the fixed position, pill "Remote work", page `/my/work/remote`: hero; "Left this year" (days and requests, as a quiet visual meter); the form and, beside it on desktop, a live summary (working days, days left after, time difference, who will approve in names, allowed / not allowed and why); below, the person's requests with status, approver names and dates, and actions Withdraw (waiting) and Cancel (approved and not started).
9. Form shows only what matters: place first, then dates; abroad fields appear only for abroad; equipment as a tick list of the person's own open items plus "Something else". Must work without script.
10. My requests source and a Needs you row for refused / sent back, like pb_me_trip.
Access: record rules for HR (own companies); approvers read through seats; employees only through the facade.

## Limits
Do not edit leave, trips, pay, attendance. Avoid editing other modules; where a hook is unavoidable keep it small and list it. No customer names or people anywhere: the records are filled by an administrator. The module must install cleanly with no rules record (nothing appears).

## Checks
1. Tests for every rule above, including: 10 / 11 days, 20 / 21 days, third request, refused gives back, year crossing, holiday inside, exactly 5 h and 5 h 30, daylight saving change inside a request, several-zone country, two sends at once, forged employee / equipment / policy ids, direct POST that skips the preview, uncovered person gets 404 or /my, approval by each of the four routes, one approval when the manager is the head, CEO login beats stand-in, nobody approves themselves, ticks enforced through every approval door, HR told but not asked.
2. Install on a fresh copy and upgrade twice; both fine. Runs of pb_business_trip, pb_me_trip, pb_ess_workforce, pb_me_portal, pb_me_team, biz_approval_workflow and pb_approval_config suites compared with the base.
3. Chrome as DEMO employee, manager and head: full path in the country, abroad with equipment, not eligible, over limit; 1440 and 390 px; Vietnamese; no console errors.
