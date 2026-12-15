# P2 — Leave calendar (`/my/leave-calendar`)
Read SHARED_NOTES.md in this folder first. Worktree: /Users/adity/Documents/GitHub/gitlocal-worktrees/portal3-cal

Employees see who is on leave among people with the SAME country of work.

## Owner's decision
Colleagues see NAME AND DATES ONLY, and only APPROVED leave (`hr.leave.state == 'validate'`). The kind of leave, its colour, reason, note, documents, waiting or refused requests must never reach the page: not in HTML, attributes, JSON, CSS class or tooltip. One neutral colour for everyone. This is health-related privacy: treat a leak as a blocker.

## Facts (verified, do not work these out again)
- Country of work = `hr.employee.payroll_country` (a short code such as a two-letter country code; may be empty). Display name: `pbfs_country_of_work_id` lives in a module you must not depend on; look the code up in `res.country`.
- Employee pages for leave days: pb_timeoff/controllers/portal.py (`/my/holidays`) is the page to sit beside. Build inside pb_timeoff, models in a new file, facade `pb.leave.calendar.mine` or similar.
- pb_timeoff/models/timeoff_calendar.py has the one rule for days: a request counts on a day only if that day is a working day on the person's own working hours and not a holiday there (helpers `_cal_su`, `_cal_emp_calendars`, `_cal_working`, …). Reuse the helpers; the officer gates in that file are for HR and must stay as they are. Do NOT reuse a method that returns the kind of leave.
- Colleague photo: `pb.me.home._colleague_photo_url(employee)` applies the photo rule; else show initials. `pb.holidays.my_year` gives public holidays.
- pb_me_portal may not be a declared dependency of pb_timeoff: check, and follow how pb_timeoff already places its tile. Do not create a dependency cycle.

## Build
1. Tile "Leave calendar" / "See who is away in your country", icon `calendar` family, at the fixed position.
2. Scope: active employees with the same non-empty `payroll_country` AND the same company as the session employee, the person included (marked "You"). Empty country: a calm message "Your country of work is not set yet. Please ask HR to add it." and no names.
3. Page: hero "Leave calendar", with the country named in the line under it. "Away today" strip (faces, names, "back on <date>"; "Everyone is in today" when nobody). Month grid Monday-first with previous / next / Today: each day shows up to 3 people then "+N more"; holidays and weekends shaded and holidays named; today marked. Choosing a day opens the list of everybody away that day with their dates. Name search. Half days say "Half day".
4. On a phone: no squeezed grid. A small month strip with a mark on days somebody is away, and under it a day-by-day list.
5. Server-rendered with `?month=YYYY-MM`; limit to 12 months back and 12 ahead; a bad value falls back to this month. The script only enhances.
6. It must stay fast with 5,000 employees in one country: set-based reads, no per-person queries. Add a query-count test.

## Out of scope
HR's and managers' calendars; leave requests; work-from-home days; any setting.

## Checks
1. Tests: another country, another company, waiting, refused, cancelled and archived people never appear; approved does; kind of leave and reason are absent from the full rendered HTML (create a kind with a unique name and search for it); weekend and holiday days in a request are not shown as away; half day; month boundaries; timezone; bad month; empty country; no employee record is redirected; query count does not grow with people.
2. Full pb_timeoff test run, compared with the base.
3. Chrome as an ordinary DEMO employee with at least 12 DEMO colleagues away across a month incl. a 5-person day: 1440 and 390 px, day list, search, empty month, Vietnamese, keyboard only, no console errors.
