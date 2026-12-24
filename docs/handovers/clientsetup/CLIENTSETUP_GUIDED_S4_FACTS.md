# Stage 4 facts: the 49 time and attendance questions (WF, AT, NS, OP)

Read-only study of `/Users/adity/Documents/GitHub/gitlocal-worktrees/clientsetup-guided-s4`, HEAD `cb3e23aaa`. Nothing was run, so runtime behaviour is read from code, not observed. Section 7 lists what is not verified.

`area_time` also holds the approval questions AP-09, AP-38, AP-58, AP-64 and AP-66. Stage 3 converted those. They are not counted here.

**File short names** (paths relative to the worktree)

| Short | File |
|---|---|
| SA / PK / LPK / APK / RV / QE / PLAN | `pb_client_setup/models/` `setting_adapters.py` / `packs.py` / `leave_packs.py` / `approval_people.py` / `review.py` / `question_editor.py` / `plan.py` |
| QX | `pb_client_setup/data/questions.xml` (all 49 are in this file) |
| ST / PE / RU / HO / XH / CK / GL | `pb_workforce_setup/models/` `setup.py` / `people.py` / `rules.py` / `holidays.py` / `extra_hours.py` / `clocks.py` / `golive.py` |
| POL / WR / WE / WC / CP | `pb_attendance_policy/` `models/policy.py` / `models/work_rules.py` / `work_rules_engine.py` / `models/work_recalculation.py` / `models/clock_payroll.py` |
| INP / NAT | `pb_settings/models/` `inplace_settings.py` / `native_sections.py` |
| LENS / CONN | `pb_clock/models/` `clock_lens.py` / `clock_connector.py` |
| GRID | `pb_schedule/models/schedule_grid.py` |
| PAT | `pb_shift_patterns/models/patterns_board.py` |
| ATR | `pb_attendance_flow/models/attendance_rule.py` |
| YW | `pb_young_worker/models/young_worker_rule.py` |
| SRC | `pb_hr_payroll_formula/models/application_source_ui.py` |

**Words.** *Rule set* = the company's active `pb.attendance.policy` (late, breaks, night, clock window). *Overtime version* = one dated `pb.work.rules` record. *Asked later* = the pack's `later()`.

## 0. Common facts

### 0.1 Two kinds of row today

| | Pack (WF-01, WF-07) | Old adapter or link only (the other 47) |
|---|---|---|
| Client sees | Guided choices | One text box per hint line (QE:44-53). For a choice with no entry in `CHOICES` (QE:8-19): yes / no (QE:40) |
| Payload | Named fields | `{'rows': [{'0': text, '1': text…}]}` or `{'choice': key}` |
| Admin flow | Confirm and save | Accept (RV:673), then update (RV:581) |
| Ticks | Yes | None |
| Read-back, undo | Yes (RV:752, 779) | None. Only "before" text |
| Bad number or date | Plain message | Generic: "Check the names, numbers and dates…" (RV:735) |

- Errors containing "odoo" or "_" are replaced by a generic sentence (RV:733). Clock services return `{'error': …}` instead of raising, so a pack must turn that into a `UserError`.
- "Update all" applies in the order of RV:591 (WF-07, then WF-06, then WF-08 to WF-11). Rows with a block or a tick are left out (RV:597). A pack draft joins only when it was selected (RV:582).
- The review administrator has `base.group_system`. That passes every service gate below except where the table in section 1 says otherwise. Ordinary model access still applies (`_has_access` pattern, PK:1103).

### 0.2 Old adapters end to end

| Adapter | Questions | Saves through | Cannot do / wrong today |
|---|---|---|---|
| `Weeks` SA:264 | WF-02 | `save_week` | Needs seven shift names typed with commas, Monday to Sunday, `-` for days off (SA:276). The "Days off" box the hint asks for must be empty (SA:277). One-week shapes only. Changes an existing week of the same name with no warning. |
| `Holidays` SA:295 | WF-05 | `add_day_off` | Only the company's own country (SA:305). Kind is matched in English only (SA:308). No `collective` kind. Returns the company id, not the day ids, so nothing can be undone. |
| `People` SA:315 | WF-04, WF-08 | `assign_week`, `set_late_rule` | One exact full name per row. A team or department cannot be named. WF-04 needs a typed ISO date and refuses anyone with another week (SA:339). |
| `WorkforceMenu` SA:353 | WF-30 | `set_workforce_menu` | Works. |
| `ShiftPolicy` SA:365 | WF-06, 09, 10, 11 | `save_rules` + `confirm_rules` | Confirms the **whole** rule set each time. WF-09 refuses the shift and time zone cells its hint asks for (SA:403). WF-11 has no day / night split. `int()` on text gives the generic error (SA:380, 397, 411). |
| `Overtime` SA:428 | WF-15 | `pb.work.rules.save_settings(activate=True)` | One shared start date (SA:458). Group must already exist. No tick for past dates. |
| `DatedAttendance` SA:493 | WF-14, AT-01, 02, 04 | same | Date is added by the administrator (`needs_date`). WF-14 works only with exactly one staff group (SA:537). AT-01 with a shift list and empty minutes gives the generic error (SA:535). |
| `Ceilings` SA:466 | WF-12 | `ot_ceiling_save` | The two yearly limits are typed in one cell with a comma (SA:483). |
| `Section` SA:187 | WF-24, AT-05 | `pb_save_section` | AT-05 saves only half of the question: `pb_timesheet_block_run` is never written (SA:216). |
| none | WF-03, 13, 16-19, 21-23, 25-29; AT-03, 06, 07, 08; all NS; all OP | nothing | Link only (`_manual_link` RV:99-138). WF-28 goes to the to-do list (RV:444). |

### 0.3 Other readers of the saved records (keep the record shape)

`past.py:96-121` (WF-02 records are week ids; WF-07), `cases.py:64-101` (WF-07, WF-02), `ongoing.py:54` (WF-01), `reading.py:94,462` (WF-01, 07, 15).

## 1. The real settings

"Att. manager" = `hr_attendance.group_hr_attendance_manager`. All are per company unless noted.

### 1.1 Workforce setup (`pb.workforce.setup`)

Screen "Workforce setup", action `pb_workforce_setup.action_setup_studio`, step chosen by context `pb_wfs_step` (ST:45). Read: attendance officer or system. Edit: att. manager or system (ST:55-75).

| Setting | Service | Fields and bounds | Side effects |
|---|---|---|---|
| Shift (step 1) | `save_shift` ST:333, `remove_shift` ST:364 | start ≠ end, break shorter than the shift, overnight worked out (ST:300) | Shared shifts (no company) are listed but not editable (ST:275) |
| Working week (step 2) | `save_week({name, weeks:[[7 shift ids or False]]}, week_id)` ST:479; `remove_week` ST:553 | 1 to 8 weeks (ST:44). Refuses a rotation that is not whole weeks (ST:494) | New week starts this Monday with Team A. Editing keeps teams and people. Removing archives, and is refused while people are on it |
| Who works what (step 3) | `assign_week_preview` PE:338, `assign_week(employee_ids, week_id, date_from, start_week, mode)` PE:364 | Not in the past (PE:272). `replace` or `keep` | Returns `undo_id`, but that row lasts about an hour and only its creator can use it (`undo.py:7`) |
| Late group | `set_late_rule_preview` PE:713, `set_late_rule(ids, 'worker' or 'manager')` PE:726 | Two groups only. **No start date** | Applies from the next calculation |
| Rule set (step 4) | `rules` RU:405, `change_rules` RU:625, `save_rules({late, shifts, rates, night, clock})` RU:504, `confirm_rules` RU:644, `discard_rules` RU:635 | See 1.2 | See 1.2 |
| Built-in extra hours | `extra_hours_off` XH:82, `extra_hours_on` XH:114 | On / Off | **Removes the rules of the shared default rule set** (XH:56), so other companies in the database are affected. "On" works only after an "Off" (XH:119) |
| Days off (step 5) | `add_day_off(day, name, kind, date_to)` HO:322 returns `ids`; `remove_days_off` HO:358; `restore_days_off` HO:398; `add_suggested` HO:424; `confirm_holidays` HO:459 | kind `public`, `company`, `collective` | Needs a company working calendar (HO:257). Written on every calendar of the company's country. Re-marks planned shifts and re-counts leave requests |
| Clocks (step 6) | `clock_add` CK:321, `confirm_clocks` CK:347 | Office computer connector only | Machines register by calling in |
| Go live (step 7) | `go_live_start(weeks)` GL:587, `go_live_week`, `go_live_finish` GL:731 | 1 to 12 weeks (GL:84), whole company, from today (GL:135). No people choice | Publishes shifts and sends notices |
| Workforce menu | `set_workforce_menu(bool)` ST:178 | `res.company.pb_workforce_workspace_enabled`, default off | System administrator only |

### 1.2 The rule set in detail

- States: `new`, `draft`, `active`, `revision`, `advanced` (RU:100). Advanced = more than one rule set. `Late.blocked` (PK:1086) already refuses advanced, draft and revision, and `new` with no shift in a week.
- Shift line (WF-06): overtime start after the shift start and not after its end; breaks inside the shift; two breaks do not overlap; **break total must equal the shift's own break** (RU:286-312).
- Clock window (WF-09): 0 to 6 hours before and after, default 2 (RU:598). One value for all shifts.
- Night (WF-10): on or off, default 22:00 to 06:00 off (RU:426), extra 0 to 500 %.
- Overtime rates (WF-11): 100 to 1000 % for workday, rest day, holiday (RU:344-356). Defaults 150 / 200 / 300, night 30 (RU:48).
- **Late defaults are not zero** (RU:49-53): worker 10 to 29 minutes takes off 0.5 h, 30 or more takes off 1 h; manager 30 or more takes off 0.5 h.
- `confirm_rules`: activates, retires the old set, points every active person at it, and gives people without a group "Worker" (RU:738). Updates planned shifts from today that are not calculated yet (RU:750-758). Calculated days keep their old rules. New employees join the single active set automatically (`pb_workforce_setup/models/employee.py`).
- There is no service to return to "no rules".
- `pay_example` (RU:805) uses the real engine and writes nothing. Use it for "Try an example".

**Rates are stored elsewhere** (`_write_rates` RU:359). They go on this company's own `hr.overtime.config` rows; a company row is created when only a general one exists. The rate on an overtime request is a *stored related* field (`pb_hr_workforce/models/overtime_request.py:69-71`), and pay reads it (CP:375). So:
- When the company already has its own row, changing the rate also changes the rate on **old requests, approved ones included**.
- When a new row is created, existing requests keep the old row (the link depends only on type and company, `overtime_request.py:92`).

### 1.3 Overtime rules (`pb.work.rules`)

Screen "How should extra hours count?" under Settings › Workforce › Overtime rules (ref `work_overtime/work_rules`, tag `pb_work_rules`). Gate WR:24: att. manager or system.

| Field | Values and bounds | Default | Question |
|---|---|---|---|
| `groups[]` 1 to 30 | key, name | one group, `standard` | WF-13 |
| `basis`, `threshold` | shift / daily / weekly; 0 to 168 | shift, 8 | WF-13 |
| `required_normal`, `allow_late` | 0 to 24 hours; yes / no | 0, yes | WF-13, WF-14 |
| `minimum`, `minimum_mode` | 0 to 1440 minutes; `all` / `above` | 0, all | WF-14 |
| `method`, `block`, `grace` | exact / blocks / finish times; block up to 1440; grace 0 to 60 | exact, 30, 0 | WF-15 |
| `bands[]` | from, to, count, templates, in **minutes after the normal finish** (≤ 2880). Only with basis `shift`. No overlap. Count ≤ from + grace | none | WF-16 |
| `overtime_breaks[]` | clock start and minutes. Whole company, always unpaid | none | WF-17 |
| `shift_choice`, `match_templates`, `match_minutes`, `tie_minutes` | roster / auto; 1 to 360; 1 to 120 | roster, 120, 15 | AT-01 |
| `absence` | unpaid / review | unpaid | AT-02 |
| `allowance_late`, `allowance_absence`, `allowance_days` | unchanged / day / month; 1 to 31 | unchanged, 26 | AT-03 |
| `holiday_base_when_worked` | yes / no | no | AT-04 |
| `exit_repeat_minutes`, `review_shift_change`, `capture_after_hours` | 0 to 10; yes / no; 0 to 18 | 0, no, 0 | not asked |

Bounds: WR:49-98 and WE:17-54, 181. Defaults: WR:14-21.

- Save: `load_settings()` WR:269, then `save_settings(company_id, revision, {name, date_from, values}, activate)` WR:300. It always **creates** a version. Active versions cannot be edited or deleted (WR:108-122).
- `load_settings()` returns the latest version by date, **including drafts and future ones**. A pack must check `state` and `date_from` as SA:458 does.
- In force on a day: latest `date_from`, then highest id (WR:264). So undo = a new version with the same date and the old values.
- **Activation queues every past day from the start date, with no limit, for recalculation** (WR:134-153, WC:29-59). Completed, locked and submitted or approved overtime days are left alone and shown as needing review.
- **With two or more groups, everyone needs a group.** A person with no dated group gets an error on every shift and the day is not calculated (WR:750-757). With one group, everyone falls into it.
- Weekly overtime needs all earlier shifts in the week calculated first (WR:774).
- `preview(values, sample)` WR:315 calculates an example and writes nothing.
- The allowance setting reaches pay only when the pay scheme uses "Attendance allowance factor" (CP:466-479, `clock_source.py:100`).

`pb.work.arrangement` (WR:344-478): per person, dated, needs a reason, cannot overlap, **cannot be deleted, only ended** (WR:411). Kinds: group, afternoon, short_day, early_work, probation, ot_change. Save: `save_employee(company_id, values, record_id)` WR:438. A short day works only with basis `shift` (WR:762).

### 1.4 Other settings

| Setting | Model, fields, bounds | Service, permission | Screen | Side effects and limits |
|---|---|---|---|---|
| Overtime limits (WF-12) | `pb.ot.ceiling`: day, week, two weeks, month 40, year 200, special year 300. 0 = no limit. Max day 24, week 168, two weeks 336 | `pb.settings.ot_ceiling_save(changes)` INP:241 | Settings › "Overtime checks and limits"; second editor "Overtime ceilings" (`pb_workforce_workspace/models/ceilings.py:33`) | Hours above the limit become **bonus hours; nothing is blocked** (`ot_ceiling.py:136-140`). First save creates the company's own row; undo cannot return to the shared row. No per-team limit |
| Self-service (WF-24) | `pb_ess_portal_clock`, `pb_me_project_time_enabled` | `pb_save_section('employee_self_service', …, in_place=True)` NAT:120; read NAT:62. System administrator | Settings › Self-service | Whole company, not groups |
| Hours for pay (AT-05) | `pb_timesheet_payroll` (on), `pb_timesheet_block_run` (off): `pb_timesheet_approval/models/res_company.py:22-34` | `pb_save_section('attendance_approvals', …)` | "Which hours does pay read?" | Read by the pay run wizard and payslip (`payrun_wizard.py:32,50,72`) |
| Clock handling (WF-23, OP-14) | longest day 8 to 36 h (21), double tap 0 to 30 min (2), trust direction (off), allow plain (off), alert email on / off (on) | `pb.clock.lens.save_settings(...)` LENS:746. Returns `{'error'}`. First three always required | "Time clocks", `pb_clock.action_pb_clock_lens` | Paired readings stay until re-paired. `allow_plain` is the **opposite** of OP-14 |
| Coverage (WF-26) | `hr.shift.coverage.requirement`: department, weekday or date, shift, headcount | `save_coverage_requirement(vals, id)` GRID:958, `delete_…` GRID:999. Att. or payroll manager | "Schedule", `pb_schedule.action_pb_schedule` | No job, skill or location. Uses the first allowed company, so pin it |
| Weekly budget (OP-13) | `pb.schedule.budget`: department, week (Monday), amount | `set_budget` GRID:1009, `clear_budget` GRID:1037. Same gate | "Schedule" | One week per row; it does not repeat |
| Repeating roster (WF-03) | `pb.shift.pattern`: cycle 1 to 56 days, teams with a day offset, works on holidays | `pb.shift.patterns.save_pattern(vals, id)` PAT:389, `archive_pattern` PAT:501 | "Shift patterns", `action_pb_shift_patterns` | **Replaces teams and members whole** (PAT:481). An edit must send every member back |
| Young workers (WF-27) | `pb.young.worker.rule` + bands: night 22 to 6, ages, hours a day and week, no overtime, no night (YW:31-101) | **No service.** Screen writes records directly. Payroll manager or system | Compliance › Settings › "Young worker rules" | Seeded with Vietnam values for **every** company (`pb_young_worker/models/res_company.py:20`) |
| Flagging and tolerance (AT-07, 08) | `pb.attendance.rule`: grace in and out 0 to 120 (15), open shift 1 to 72 h (16), reading 0 to 240 min (10), week 0 to 40 h (0.5): ATR:50-101 | **No service.** Payroll manager, HR manager or system (access file) | Native list "Attendance Rules", `pb_attendance_flow.action_pb_attendance_rule`. No menu or settings link found | Company row, else one shared row. `count_late_as` is not used by any calculation |
| Normal days for pay (AT-06) | `hr.formula.config`: `payroll_basis` contractual / timesheet, `standard_day_basis` calendar / fixed, `fixed_standard_days`, `application_effective_from` | `application_save_sources(stamp, settings, changes)` SRC:90 | Payroll sources in the pay scheme (`pb_formula_studio/…/application_sources.xml`) | Per pay scheme. Needs the payroll source feature on. No normal hours a day here |
| Usual calendar (NS-03) | `res.company.resource_calendar_id` | None in our modules | Native settings | Holidays (HO:257) and scheduled days for pay depend on it |
| Office computer (WF-22) | CONN:34-47: one source type; interval 5 to 1440 (15); publish off | Paired by IT with an invite | Time clocks | Time zone and group lock once readings exist |
| Machines (WF-21) | `clock_device.py`: serial, place, time zone | `set_device` LENS:771, `allow_device` LENS:816 | Time clocks | The machine must call in first |
| Clock numbers (OP-15) | `hr.employee.pb_clock_code` | `assign_code` LENS:609, `auto_match` LENS:644 | Time clocks | One number per person |

## 2. The 49 questions

Verdicts: **A** maps cleanly. **B** maps, but another owner or no save service. **C** duplicate. **D** nothing a pack can save. **E** list of people, machines, or an action.

QX line in brackets. "Rows" means one text box per hint line today.

| Key | Question (short) | Shape; hint | Verdict | Setting and service |
|---|---|---|---|---|
| WF-01 (461) | Which shifts | list; none | **A done** | `Shifts` PK:624 |
| WF-02 (473) | Days and shifts in a week | list; 3 rows | **A** | `save_week`. Overlaps WF-03 for whole-week rotations |
| WF-03 (486) | Repeating rosters and teams | list; 6 rows | **B** | `save_pattern`. Members belong in WF-04 |
| WF-04 (502) | Who works each week, from when | list; 3 rows | **A** | `assign_week`. People list |
| WF-05 (515) | Holidays and closure days | list; 5 rows | **A** | `add_day_off`. LV-18 already retired into it |
| WF-06 (530) | Normal finish and breaks per shift | rules; 6 rows | **A** | rule set `shifts` |
| WF-07 (546) | Late arrival | rules; none | **A done** | `Late` PK:909 |
| WF-08 (558) | Late group per person | list; 2 rows | **A** | `set_late_rule`. People list |
| WF-09 (570) | How far from a shift a reading counts | rules; 4 rows | **A** | rule set `clock`, two numbers |
| WF-10 (584) | Night hours and extra pay | rules; 4 rows | **A** | rule set `night` + `rates.night` |
| WF-11 (598) | Overtime rates | rules; 2 rows | **A** | rule set `rates` |
| WF-12 (610) | Overtime limits | rules; 6 rows | **A** | `ot_ceiling_save` |
| WF-13 (626) | When overtime starts per group | rules; 4 rows | **A** | `pb.work.rules` groups |
| WF-14 (640) | Minimum extra time | rules; 3 rows | **A** | same |
| WF-15 (653) | Exact minutes or blocks | rules; 5 rows | **A** | same |
| WF-16 (668) | Finishing times that earn a set amount | rules; 5 rows | **A** | same, `bands`. Clock times must be converted |
| WF-17 (683) | Breaks in extra time | rules; 4 rows | **A** | same, `overtime_breaks` |
| WF-18 (697) | Shorter days, special arrangements | list; 5 rows | **E** | `save_employee`, per person |
| WF-19 (712) | Probation days | rules; 4 rows | **E** | `save_employee` kind probation. Per person, not a company rule |
| WF-20 (726) | Show the clock's extra hours | choice; none | **A** | `extra_hours_on/off`. Not a display switch: see 4.1 |
| WF-21 (737) | Which clocks, which time zone | list; 5 rows | **E** | Machines call in |
| WF-22 (752) | How the office computer sends readings | list; 6 rows | **E** | IT pairs it |
| WF-23 (768) | Repeated taps, long gaps | rules; 4 rows | **A** | `pb.clock.lens.save_settings` |
| WF-24 (782) | Clock in or project time on own page | choice; none | **A** | `pb_save_section` |
| WF-25 (793) | Who corrects a reading or unlocks a day | path; none | **C** | AP-09 (corrections) + AP-64 (unlock) |
| WF-26 (804) | People and skills per shift | list; 5 rows | **A** | Coverage. Headcount only |
| WF-27 (819) | Young worker limits | rules; 5 rows | **B** | Compliance. No service |
| WF-28 (834) | Other rest rules | rules; 3 rows | **D** | Nothing enforces this. Stays a to-do |
| WF-29 (846) | First published roster | list; 4 rows | **E** | An action for the administrator (step 7) |
| WF-30 (860) | Workforce as one menu | choice; none | **A** | `set_workforce_menu` |
| AT-01 (1078) | Rota or closest shift | rules; 3 rows | **A** | `pb.work.rules` shift choice |
| AT-02 (1091) | Nobody clocks in | choice; none | **A** | same, `absence` |
| AT-03 (1102) | Attendance allowance | rules; 3 rows | **A** | same, `allowance_*` |
| AT-04 (1115) | Keep holiday pay when working | choice; none | **A** | same |
| AT-05 (1126) | Which hours pay reads; missing approvals | choice; none | **A** | Hours for pay, both switches |
| AT-06 (1137) | Normal days and hours for pay | rules; 4 rows | **B** | Pay scheme sources. Belongs with the Pay stage |
| AT-07 (1151) | When to flag late, early, missing out | rules; 3 rows | **B** | `pb.attendance.rule`. No service |
| AT-08 (1164) | Allowed difference from the roster | rules; 1 row | **B** | same record as AT-07 |
| NS-01 (1294) | How to tell someone is at work | rules; 5 rows | **D** | Native presence settings only |
| NS-03 (1309) | Usual working-hours calendar | list; 4 rows | **B** | `resource_calendar_id`. No service |
| NS-04 (1323) | Badge or PIN at a shared clock | choice; none | **D** | Native kiosk settings only |
| NS-05 (1334) | Clock in from the top bar; location | choice; none | **D** | Native settings. Two questions in one yes / no |
| NS-06 (1345) | Clock out automatically | rules; 3 rows | **D** | Native settings only |
| NS-07 (1358) | Extra minutes ignored | rules; 3 rows | **D** | Native settings. Overlaps WF-15, WF-20, AP-38 |
| NS-08 (1371) | Recording project time, reminders | rules; 4 rows | **D** | Native settings only |
| NS-25 (1469) | Time off on a project timesheet | choice; none | **D** | Native settings only |
| OP-13 (1524) | Team schedule and cost limit | list; 2 rows | **A** | `set_budget`. The "schedule" half is WF-04 |
| OP-14 (1536) | Encrypted clock connection | choice; none | **A** | `save_settings(allow_plain=…)`, reversed |
| OP-15 (1547) | Clock number per person | list; 2 rows | **E** | `assign_code` / `auto_match` |

**Count:** A 28 (2 done, 26 to build), B 6, C 1, D 8, E 6 = 49.

**Overlaps with other areas:** WF-10 and WF-11 rates feed the overtime premium hours in pay (CP:381); PY-20 (`more_questions.xml:574`) asks about rates that differ from the country tables, so its wording should exclude overtime. AT-06 overlaps AT-05: `payroll_basis = timesheet` and `pb_timesheet_payroll` both say "use approved timesheets". WF-05 is the only owner of holidays (LV-18, CS68). WF-12 and the leave policy both hold monthly and yearly overtime limits (section 4.4).

## 3. Pack patterns

### P1. Company rule set: WF-06, WF-09, WF-10, WF-11 (with the finished `Late`)

- **Base:** move `blocked`, `can_open`, `save_access`, `not_set_yet`, `_save` from `Late` (PK:1086-1175) into a shared `RuleSetPack(WorkforcePack)`. Each pack supplies one `save_rules` key.
- **Screens:** WF-06 a table, one line per shift that is in a week. WF-09 two numbers. WF-10 yes / no, two times, one percentage. WF-11 three percentages.
- **Snapshot:** only the pack's own part of `rules()`, plus rates as read by `_pb_pick`. **Undo:** `change_rules` → `save_rules(old part)` → `confirm_rules`. No undo for the first-ever save. A created rate row stays; undo writes the old percentage into it.
- **Refuse or show fixed:** states draft, revision, advanced; WF-06 breaks that do not match the shift's break (offer to change the shift under WF-01); shared shifts; a time zone per shift.
- **Hard rule:** while the state is `new`, block these four with "Confirm the late-arrival answer first". Otherwise the default late deductions go live (section 4.2). Use `blocked()`, not `later()`, so the client can still answer.
- **Asked later:** WF-06 until a shift is in a week.
- **Ticks:** "This applies to N people from today." "N people without a group will be treated as Worker." For WF-11 when the company already has its own rate: "N earlier overtime requests will also use the new rate."

### P2. One dated overtime version: WF-13, 14, 15, 16, 17, AT-01, 02, 03, 04

- **Base:** new `WorkRulesPack(Pack)`. Pattern for a row per group: `LeaveKindPack` table (LPK:149, `choices` :241, `review_cells` :423). Example: `preview` WR:315.
- **Screens:** one table with a line per staff group (WF-13 + WF-14 + WF-15 as columns), a finishing-times table shown only for that method (WF-16), and one page for the company choices (WF-17, AT-01 to AT-04).
- **One start date for all of them.** Nine separate saves would make up to nine versions and nine recalculations.
- **Snapshot:** latest version id, state, date, and only this pack's keys. **Undo:** new version, same date, this pack's old keys put back onto the current values. This keeps other answers saved in between. Undo recalculates again. If there was no version before, undo can only save the default values, not "no rules".
- **Refuse or show fixed:** latest version is a draft or starts later than the chosen date; finish times with a daily or weekly start; auto shift matching with a shift that has no rules; removing a group that still has people; breaks "after N hours", paid breaks, breaks per shift.
- **Asked later:** groups and finishing times after WF-01; auto matching after the rule set is active; AT-03 until a pay scheme uses the allowance factor.
- **Ticks:** past start date ("Hours already recorded from DATE will be worked out again. Closed days and approved overtime stay as they are."). Two or more groups ("N people have no group. Their days cannot be calculated until each one has a group."). AT-02 review ("Pay will wait until each empty day is checked").

### P3. A few values per company: WF-12, WF-20, WF-23 + OP-14, WF-24, WF-30, AT-05, AT-07 + AT-08

- **Base:** plain `Pack` with `number` and `one` controls (as `Payday`). One small `_read` / `_write` per pack.
- **Snapshot:** the values. **Undo:** save the old values. For WF-12 and AT-07/08 also record whether the company had its own row; the row stays after undo.
- **Refuse or show fixed:** WF-20 "On" with nothing saved to put back (XH:119). WF-23 alert address (it is on / off). WF-24 per group.
- **Needs work first:** AT-07/08 need a small save service on `pb.attendance.rule` that copies the shared row into a company row and never edits the shared one. They also need a real screen (AGENTS.md "Administrator self-service").
- **Asked later:** WF-23 and OP-14 until a clock is connected. AT-08 only when the weekly close is used.
- **Ticks:** WF-12 "Hours above the limit are paid as bonus hours. They are not stopped." WF-20 "This changes extra hours for every company in this system" when there is more than one. WF-24 "Everyone in this company sees this tomorrow". AT-05 "Weeks that are not approved are left out of pay" or "A pay run cannot start while a week is waiting". OP-14 off "Clock readings can be read by others on the network".

### P4. One row per named thing: WF-02, WF-03, WF-05, WF-26, OP-13, WF-27

- **Base:** `Shifts` (PK:624) for save-by-name and "undo removes only what was created". Shift cells use a list of real shifts, never typed names.
- **Snapshot:** full old value of every row touched, and the ids created. Undo per pack:

| Pack | Undo |
|---|---|
| WF-02 | `save_week` with old weeks; `remove_week` for new ones, refused once people are on them |
| WF-05 | `remove_days_off(ids)`. Days that already existed are not touched |
| WF-26, OP-13 | delete or clear new rows; save old values |
| WF-03 | `archive_pattern` for new. For a changed one, send back every team and member, because the save replaces them |
| WF-27 | restore bands; needs a service first |

- **Refuse or show fixed:** WF-05 other countries and single sites; WF-02 a rotation that is not whole weeks (use WF-03); WF-26 skill, job, location.
- **Asked later:** WF-02 after WF-01. WF-05 until the company has a working calendar. WF-26 and OP-13 after departments.
- **Ticks:** WF-02 on a week people already use: "N people follow this week. Their planned shifts will change." WF-05: "N planned shifts become holiday shifts" and "N leave requests are counted again".

### P5. People lists: WF-04, WF-08 (and WF-18, WF-19, OP-15 if wanted)

- **Base:** `ApprovalPeople` (APK:15): typed names stay as a draft, the administrator picks the real person through `resolve_people` (RV:627). It searches system users today; this needs the **employee** list.
- **Better shape for the client:** "Everyone", a department, or named people. The adapters resolve people one by one, but `assign_week` and `set_late_rule` take a list of ids.
- **Snapshot:** each person's member rows or late group. Do not rely on `undo_id`. **Undo** of WF-04 must refuse once shifts were published from it.
- **Asked later:** WF-04 after weeks exist and staff are loaded. WF-08 only when workers and managers have different late rules.
- **Ticks:** WF-04 "N people move from another week on DATE". WF-08 "This starts now. There is no start date."

## 4. Traps

### 4.1 Wording that promises what the setting cannot do

| Key | Promise | Fact |
|---|---|---|
| WF-05 | Close one site while the office stays open | Days off are for the whole company |
| WF-07 | A supervisor checks the arrival | Late rules only take time off or not. Checking is AT-07 |
| WF-08 | "Flexible start times", "from their first day" | Two groups, no date |
| WF-09 | A window for each shift; a supervisor checks a 5 am tap | One window for all shifts; no check step |
| WF-10 | "For our team" | Whole company |
| WF-11 | $30, $40, $50 an hour | Percentages only. Also asks day or night, which cannot be split |
| WF-12 | A limit for one team; the supervisor checks first | Company limit; hours above become bonus hours |
| WF-16 | "Finishing at 6 pm" | Stored as minutes after the normal finish. Convert with the shift chosen |
| WF-17 | A break after two hours of extra work | Fixed clock time, whole company, always unpaid |
| WF-19 | A company rule for probation | Per person only |
| WF-20 | Show the clock's hours beside the accepted ones | "Off" removes the built-in calculation. It is not a display choice |
| WF-22 | IT checks the connection | No setting |
| WF-23 | Send to the supervisor | One on / off email switch, no address |
| WF-24 | Delivery staff clock in, project staff record time | Whole company |
| WF-26 | A person trained on the lift | Headcount only |
| WF-29 | Different start for the night team | Whole company, from today |
| AT-01 | Rota for office, matching for rotating staff | One choice for the company |
| AT-06 | A normal day is 7.5 hours | Only normal **days** can be set |
| AT-07 | "How lateness is counted" | `count_late_as` is not used |
| OP-13 | The team needs two evening shifts | Budget only; shifts are WF-26 |
| NS-06 | "Then flag the day for checking" | Native setting only clocks out |

### 4.2 Default late deductions switch on by accident (highest risk)

A new company that accepts WF-06, 09, 10 or 11 but has not confirmed WF-07 gets the default deductions in RU:49-53 for everyone. The bulk order in RV:591 does not prevent this: WF-07 is a pack draft and is left out of "update all" unless selected (RV:582). This can happen **today**, before any stage 4 work.

### 4.3 Wrong or weak review links (`_manual_link` RV:99-138)

| Key | Goes to | Should go to |
|---|---|---|
| WF-03 | Workforce setup, weeks step | Shift patterns, for cycles that are not whole weeks |
| WF-23, OP-14, OP-15 | Workforce setup, clocks step | Time clocks |
| WF-26, OP-13 | Settings home | Schedule |
| WF-27 | Settings home | Compliance › Settings › Young worker rules |
| AT-06 | Overtime rules | The pay scheme |
| AT-07, AT-08 | Overtime rules | Attendance Rules (native list; no settings link found) |
| WF-20, all NS | Settings home | WF-20: Workforce setup, rules step |

### 4.4 One thing set in two places

| Subject | Places | Risk |
|---|---|---|
| Overtime limits | `pb.ot.ceiling`; leave policy monthly and yearly limits with fixed 1.5 / 2 / 3 rates (`pb_hr_workforce/models/overtime_extended.py:44-67`); `max_hours_*` on `hr.overtime.config` (never enforced) | When the leave policy check is on, WF-11 rates other than 150 / 200 / 300 stop approval |
| Late minutes | Rule set bands (WF-07); `pb.attendance.rule` grace (AT-07) | Pay takes time off for a late arrival the board does not flag |
| Night | Rule set (WF-10); young worker night window; rate row time (fixed 22 to 6, RU:399) | Three different nights |
| Repeated taps | Clock setting (WF-23); `exit_repeat_minutes` | Two windows |
| Time after the shift | Rule set clock `after` (WF-09); `capture_after_hours` (WR:595) | The second wins when it is not 0 |
| Approved hours | AT-05; pay scheme `payroll_basis` (AT-06) | Can disagree |

### 4.5 Product name, customer names, tenant values

- No user-visible "Odoo" found in the time modules' views and scripts searched. Python strings were not searched one by one.
- "Mitaco" is on screen: source type label (CONN:36), `pb_clock/views/connector_setup.xml:21-22`, and the error at CONN:361. It is a clock program's name, not our product. Do not repeat it in client questions; say "the attendance program on your office computer".
- `pb_young_worker` and `pb_attendance_flow` manifests name a customer. Users do not see manifest text in our screens.
- Vietnam young-worker values are given to every company (1.4).
- Calculation messages in WR:757-780 are plain English and are not translated.

### 4.6 Smaller traps

- Validation text in WE is raised as `str(e)` in English (WR:331, 341). Packs must check the values first and give their own translated sentence.
- `rate_multiplier` must be at least 1.0 (`overtime_config.py:146`), so a night extra of 0 % is allowed and stored as 1.0.
- A week, shift or pattern can share a name. Save by id from a list, not by name.
- When the clock number is empty, shift matching uses the employee's badge number instead (WR:533). Some OP-15 answers may already be on the badge field.

## 5. Tests to copy

| For | File | Use |
|---|---|---|
| Pack round trip | `pb_client_setup/tests/test_packs.py:30` | `pack` :40, `confirm` :48, `change` :52, `round_trip` :56 (save, read back, undo, stale undo). Late :160, permissions :1136, bulk result :1015, undecided state :1196 |
| Table packs | `pb_client_setup/tests/test_leave_packs.py:21` | Table, shared record refusal :126, asked later :163, tick required :309, undo keeps other data :403 |
| Name matching | `pb_client_setup/tests/test_approval_people.py` | Typed name, administrator picks |
| Old behaviour to replace | `pb_client_setup/tests/test_review.py` | Overtime :108, week and staff :196, breaks and night :226, dated attendance and limits :248, more settings :352, midnight :416 |
| Rule set | `pb_workforce_setup/tests/test_rules.py:32` | First save :156, breaks :218, rates :267, confirm points everyone :321, revision :365, two rule sets :404, example :474 |
| Weeks, people, days off | `pb_workforce_setup/tests/test_setup.py:12`, `test_people.py:25` | Create, shrink, assign, replace, keep, undo |
| Overtime version | `pb_attendance_policy/tests/test_work_rules.py:10,126`; `test_work_recalculation.py:8` | Dated versions :133, backdated :144, company scope :154; protected day :56, submitted overtime :79. Fixture base `TestPolicy` (`test_policy.py:12`) |
| Clocks | `pb_clock/tests/common.py:17` (`ClockCase`), `test_clock_lens.py:87` | Settings rights and bounds |
| Limits, self-service | `pb_settings/tests/test_settings_inplace.py:193`, `test_native_sections.py:7`; `pb_workforce_workspace/tests/test_ceilings.py:6` | Own company row, administrator only |
| Coverage, budget | `pb_schedule/tests/test_coverage.py:26`, `test_budget.py:24` | Fixtures; `_cov` :68 |
| Patterns | `pb_shift_patterns/tests/test_patterns.py:39` | `_save` :100; four on, four off :196 |
| Young workers | `pb_young_worker/tests/test_young_worker.py:18` | Bands; config integrity :264 |
| Tolerance | `pb_attendance_flow/tests/test_close_tolerance.py:22` | Company beats shared :59, one active row :128 |
| Hours for pay | `pb_timesheet_approval/tests/test_timesheet_packet.py:47` | Weekly timesheet fixture |

Missing tests to add: rule set confirmed with WF-07 unanswered; rate change on approved requests; second group with unassigned people; undo of an overtime version after another answer was saved.

## 6. Recommended build tasks (highest risk first)

| Task | Contents | Why here |
|---|---|---|
| 1 | P1 rule set. Fix 4.2 first, for old adapters too. | Affects everyone's pay. The fault is live today |
| 2 | P2 overtime version, including the group table, one date, recalculation tick | Recalculates past days |
| 3 | P3 small settings: WF-12, 20, 23 + OP-14, 24, 30, AT-05 | Simple, separate |
| 4 | P4: WF-02, 05, 26, OP-13, then WF-03 | Reuses `Shifts` |
| 5 | P5: WF-04, WF-08 with an employee picker | Needs weeks and staff |
| 6 | Owner services: AT-07 + AT-08 (service and screen), WF-27 (service) | Changes other modules |
| 7 | Question clean-up: retire WF-25 into AP-09; hide NS-01, 04, 05, 06, 07, 08, 25; keep WF-28 as a to-do; reword the examples in 4.1; fix links in 4.3; move AT-06 and NS-03 to the Pay and Company stages; check scripts and translations | Can run beside the others |

`retired_into` points to one question (PLAN:49), but WF-25 covers two. Point it at AP-09 and mention AP-64 in the note.

### Owner decisions

| # | Question in plain words | Recommendation |
|---|---|---|
| O1 | Should the client answer all overtime rules on one page with one start date, or on nine separate pages? | One page, one date |
| O2 | If a client picks a start date in the past, should recorded hours be worked out again? | Allow it only with a tick. Suggest the first day of next month |
| O3 | A new company must have a late-arrival rule before other time rules can be saved. If they have not answered, should we wait, or save "nothing is taken off"? | Wait for the answer. Never use the built-in deductions |
| O4 | When the overtime rate changes, old requests can change too. Is a warning enough, or must old requests keep their rate? | Old requests should keep their rate. It needs a small fix in overtime; until then, show the warning |
| O5 | Hours above the overtime limit are paid as bonus hours, not stopped. May the question say so? | Yes |
| O6 | Seven questions are about settings that have no Payobook screen (badge or PIN, top bar, automatic clock-out and similar). Hide them from clients? | Hide until there is a screen |
| O7 | For who works which week, should the client type names, or choose "everyone" and departments? | Everyone, departments, and a few names. Use the staff file for long lists |
| O8 | Special days, probation and clock numbers are per person. Ask in the form, or let the administrator do them on the time screens? | Leave them with the administrator |
| O9 | Young worker limits start with Vietnam values in every country. Keep, or start empty elsewhere? | Start empty outside Vietnam, and ask the client |
| O10 | A closure day for one site cannot be set. Remove it from the example? | Yes |

## 7. Not verified

- Nothing was run. The effect of a rate change on approved requests (1.2) and the default late deductions (4.2) are read from code. Prove both with a test before building.
- The server's own copies of `hr_attendance`, `hr` and `hr_timesheet` may be newer than the copies here. NS-01 and NS-04 to NS-08 fields must be checked there. `extra_hours.py:25-28` suggests the extra-minute tolerances moved to the overtime rules on the server, which WF-20 "Off" removes.
- Whether the "default values" version (undo of a first overtime version) gives exactly the same hours as having no version.
- Whether a native "Attendance Rules" menu exists through another module. Only the action was found.
- Whether `application_save_sources` is reachable for a draft pay scheme in the guided pay set-up.
- `golive.py` was read in parts only.
- User-visible strings in Python files were not fully searched for the product-name rule.
- Line numbers in the time modules were read at this HEAD. Re-check them after any merge.
