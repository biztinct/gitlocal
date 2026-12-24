# HELPVIDEOS facts (verified by reading at origin/19.1 f1e6609d6, 25 Dec 2026; do not work these out again)

"UNVERIFIED" = not proven by reading; the orchestrator confirms it on the first local run and updates this file.
Module short names: MP = `pb_me_portal`, EW = `pb_ess_workforce`, MT = `pb_me_team`.

## F-LOCAL The local practice copy (orchestrator runs it)

- Local runtime: `~/odoo19` (README there). Run with `~/odoo19/venv/bin/python ~/odoo19/odoo/odoo-bin -c ~/odoo19/odoo-local.conf
  --addons-path="$HOME/odoo19/odoo/addons,$HOME/odoo19/odoo/odoo/addons,<this worktree>" -d hv_demo --db-filter '^hv_demo$'
  --http-interface=127.0.0.1 --http-port=8169 --gevent-port=8170 --max-cron-threads=0`.
- Base database: a copy of the local `mob_p1` (demo data only: companies "DEMO Farms" and "DEMO P6 One Calendar",
  invented people), upgraded to this branch. Name `hv_demo`; the seeded snapshot is `hv_seeded`.
- The local core is newer than the server's. Never xpath into a stock template for this work.
- Languages active in the base: `en_US`, `vi_VN`, `id_ID`.
- Not installed in the base: `pb_remote_work`, `pb_me_payai`, `pb_demo`.

## F-LANG Screen language

- `/my` pages are website pages. A language prefix in the URL selects the language (`/vi/my/home`), and prefixed
  app routes require the language in the website's `language_ids` (`pb_me_portal_website/models/ir_http.py:23`).
- Tests make Vietnamese pages by activating `vi_VN` and setting `user.lang` (`MP/tests/test_me_home.py:302-305`).
- Which wins between the user's language, the URL prefix and the website default is UNVERIFIED.
- Recorder config therefore keeps it in one place: `langs = { en: {code:'en_US', locale:'en-US', prefix:''},
  vi: {code:'vi_VN', locale:'vi-VN', prefix:'/vi'} }`, and the kit opens `prefix + path` for every page it
  navigates to itself. The seed adds `vi_VN` and `id_ID` to the website languages and leaves `user.lang = en_US`.

## F-PEOPLE The practice company and its people (invented; the seed builds them)

| Who | Name on screen | Login | Kind of login |
|---|---|---|---|
| Company | DEMO Sunrise Trading (Vietnam, VND) | | |
| Employee | Lan Nguyen | `lan@sunrise.example` | portal login linked to her employee record (employee-only) |
| Manager | Minh Tran (Lan reports to him) | `minh@sunrise.example` | portal login, manager of two people |
| Colleague | Mai Le (same team, one approved leave next month) | no login | |
| HR | Hoa Pham | `hoa@sunrise.example` | internal user, time off officer and HR officer |

- Passwords are never in the repo. The seed reads `HV_PASSWORD` from the environment and gives it to the three
  logins; the recorder reads the same value from the git-ignored `tools/help-video/accounts.local.json`
  (`{"lan@sunrise.example": "...", ...}`).
- Baseline the cases rely on ("today" = the day the seed runs, Asia/Ho_Chi_Minh):
  - Annual leave: 12 days given this year, 3 taken in an approved leave two months ago, so **9 days available**.
    Sick leave: 30 days given, none taken. No waiting requests.
  - Payslips: three finished monthly payslips for the last three whole months, lines Basic salary 18,000,000;
    Lunch allowance 730,000; Phone allowance 300,000; Social insurance -1,440,000; Health insurance -270,000;
    Unemployment insurance -180,000; Personal income tax -421,500; **Net 16,718,500** (VND). An open contract at 18,000,000.
  - Shifts: published 08:00-17:00 Monday to Friday for last week, this week and next week; next week's are not yet confirmed.
  - Clock-ins: an 08:00-17:00 attendance for every past working day of last week and this week, **except the last
    working day before today, which has a shift and no clock-in** (the "missing" day). Nothing open.

## F-PAY Payslips (finder, 25 Dec)

- `/my/payslips` lists the employee's own payslips in state `done` or `cancel`, with `pb_pay_hold = False` when that
  field exists; the employee is picked for the current company first (`MP/controllers/portal.py:49,55-64,622-629`,
  `MP/models/hr_payslip_ess.py:25-37`).
- The detail page shows every `line_ids` row: code, name, total, category (`MP/controllers/portal.py:694-707`).
- Net comes from `pb_net_line()`: `pay_role='net'`, else code `NET`, else category `NET`; if lines have roles but none
  is net there is no Net (`om_hr_payroll/models/pay_bands.py:168-189`).
- Show / Hide amounts is browser only: the button appears below 768 px and the choice is in sessionStorage
  (`MP/static/src/interactions/pay_amounts.js:8-70`).
- "Explain my pay" is `pb_pay` `/my/pay` (`pb_pay/controllers/portal.py:60-82`); needs `pb.pay.settings.portal_enabled`
  (default on) and an `hr.contract` in state `open` (`:112-146`).

## F-LEAVE Leave (finder, 25 Dec)

- Balances: `pb.ess.workforce.get_my_leave` = validated allocations minus validated leaves minus corrections, for
  `requires_allocation` types; a type shows only with an allocation or taken leave (`EW/models/ess_workforce.py:501-575`).
- A type is selectable when its company is empty or the employee's and its country is empty or the employee's (`:700-713`).
- `POST /my/work/leave/apply`: `type_id`, `date_from`, `date_to`; optional `note`, `period_from`, `period_to`,
  `hour_from`, `hour_to`, `again_of`, files `doc` / `doc_cam` (`EW/controllers/portal.py:194-230`).
- Helpers to copy: `EW/tests/test_timeoff2_p2_ess.py:70-100`, `EW/tests/test_wdgap_qf3.py:70-91`,
  `_alloc` at `pb_timeoff/tests/test_timeoff2_p1.py:159`.
- "Waiting" needs only state `confirm` (`ess_workforce.py:716-723`).
- The manager's page `/my/team/approvals` needs a `biz.approval.request`; there is no `parent_id` fallback
  (`MT/models/pb_me_team.py:132-192`). A request is submitted only when the company has an active
  `biz.approval.binding` for the leave process (`pb_timeoff/models/hr_leave_approval.py:135-147,655-672`).
  The default route is laid by `env['hr.leave']._approval_seed_default(company)`; it runs for existing companies at
  install, **a new company needs it called** (`:896-936`). The manager step applies to `leave_validation_type`
  `manager` / `both`. The approver is `leave_manager_id`, else `parent_id.user_id` (`:346-351`).
- A portal-login manager also needs `base.group_portal` and an active direct report in the same company
  (`biz_approval_workflow/models/portal_supervisor.py:16-50`).

## F-TIME Timesheet, schedule, clock (finder, 25 Dec)

- Week data = published or completed `hr.shift.planning` plus `hr.attendance`, with holidays and trips
  (`pb_time_hub/models/time_hub.py:336-459`); the resource calendar is not read for scheduled hours.
- Flags: `open` = attendance without `check_out`; `missing` = shift on or before today with no attendance;
  `over` / `under` = entered differs from scheduled (`:416-427`).
- "Request a fix" creates `hr.attendance.correction` (type `create`), submitted only when a check-in time is given;
  fields `day`, `reason`, `check_in*`, `check_out*`, `week` (`EW/models/ess_workforce.py:389-454`, `EW/controllers/portal.py:143-179`).
- Schedule: `hr.shift.planning` (`pb_hr_workforce`). Confirm writes `ack_state='acked'` and `acked_at`, only for
  published, pending, future-start shifts (`EW/models/shift_planning_ack.py:182-205`).
- Helpers to copy: `_shift(..., state='published')` and `_utc` at `EW/tests/common.py:63-82` (template at `:52`);
  attendance is a direct `create` (`EW/tests/test_t3b_clock.py:80`).
- Clock switch: parameter `pb_ess_workforce.portal_clock.<company_id>`; unset means on; `0`, `false`, `off` turn it off
  (`ess_workforce.py:73,1274-1290`).
- Trap (MOBILEAPP T6): a stale or future-dated open `hr.attendance` row makes the clock answer "changed" or "already".

## F-USERS Logins (finder, 25 Dec)

- A portal login for an employee: `base.group_portal` only, plus `hr.employee.user_id` and `company_id`
  (`MP/tests/test_portal_accounts.py:30-42`). A share user with an employee record counts as employee-only
  (`MP/models/ess_landing.py:66-93`).
- Ask HR needs only a linked employee and a subject (`pb_ask_hr/controllers/portal.py:145-222`).
- Home: Pay card = `done`, non-held payslips with a Net line (`MP/models/pb_me_home.py:588-633`); Leave card = the
  balance rows (`:635-657`); Needs you = unconfirmed shifts, pending overtime, expired or expiring documents,
  missing timesheet days, training, goals, profile changes (`:759-840`).

## F-SEEDS Existing seeds to learn from (do not run them)

- `docs/handovers/mehome/m2_walk_seed.py`: payslips, pay runs, allocation, leave, shifts and attendance for one
  hard-coded employee; Odoo shell; forces some states by SQL.
- `pb_demo/models/demo_ess.py`: passwordless demo logins and overtime requests, from the demo generator.

## F-CASE1 Captions for `leave.ask-for-days-off` (use as written)

| # | en | vi | id (shown over English screens, so button names stay in English) |
|---|---|---|---|
| 1 | Tap Leave at the bottom of the screen. | Chạm Nghỉ phép ở cuối màn hình. | Ketuk Leave di bagian bawah layar. |
| 2 | Here you see how many days you have left. | Ở đây bạn thấy mình còn bao nhiêu ngày nghỉ. | Di sini Anda melihat sisa hari cuti Anda. |
| 3 | Go to Request time off. Choose the type of leave. | Đến phần Xin nghỉ phép. Chọn loại nghỉ. | Buka Request time off. Pilih jenis cuti. |
| 4 | Choose your first day and your last day. | Chọn ngày đầu và ngày cuối. | Pilih hari pertama dan hari terakhir. |
| 5 | Check how many days you will have left after this request. | Xem số ngày còn lại sau đơn này. | Periksa sisa hari Anda setelah permintaan ini. |
| 6 | Tap Send for approval. | Chạm Gửi duyệt. | Ketuk Send for approval. |
| 7 | Done. Your request is under My requests, waiting for approval. | Xong. Đơn của bạn nằm trong Đơn của tôi, đang chờ duyệt. | Selesai. Permintaan Anda ada di My requests dan menunggu persetujuan. |

Title: en "Ask for one or more days off" · vi "Xin nghỉ một hoặc nhiều ngày" · id "Mengajukan cuti satu hari atau lebih".
Ask phrases: en ["ask for leave", "day off", "request time off", "holiday"], vi ["xin nghỉ phép", "nghỉ phép", "xin nghỉ"],
id ["cuti", "ajukan cuti", "izin"]. Pages: `/my/work/leave`. Group "Leave", set 1, role employee.
