# Stage 2 facts: the 18 LEAVE questions (LV-01 … LV-18)

Read-only study of `/Users/adity/Documents/GitHub/gitlocal-worktrees/clientsetup-guided-s2`, HEAD `3ddd4683d`. Nothing was run, so runtime behaviour is read from code, not observed. `hr_holidays` in this repo is an older vendored copy than the server's.

**File short names** (paths relative to the worktree)

| Short | File |
|---|---|
| SA / PK / RV | `pb_client_setup/models/setting_adapters.py` / `packs.py` / `review.py` |
| QX | `pb_client_setup/data/questions.xml` |
| LS / LSU | `pb_leave_setup/models/leave_setup.py` / `leave_set_up.py` (LSU extends the same model, `pb.leave.setup`) |
| LT / LA / LP | `pb_leave_setup/models/leave_type.py` / `leave_attention.py` / `leave_path.py` |
| ST / EA / PS | `pb_leave_setup/models/starters.py` / `earning.py` / `policy_studio.py` |
| RP / LR | `pb_timeoff/models/rize_policy.py` / `leave_rules.py` |
| WH / PH | `pb_workforce_setup/models/holidays.py` / `pb_timeoff/models/pb_holidays.py` |
| HT | `hr_holidays/models/hr_leave_type.py` |
| UI | `pb_leave_setup/static/src/xml/leave_setup.xml` (the drawer for one kind of leave) |

---

## 0. Common facts (read first)

**Today only LV-01 and LV-02 save anything.** `ADAPTERS` (SA:930-940) has `LV-01: StarterLeave` and `LV-02: Leave`. The other 16 have no pack, no `process_key` and no entry, so `adapter_for` (SA:943) returns None and the admin only gets a link (`_manual_link`, RV:105-121).

**Some of those links open the wrong step.** RV:117 sends LV-05/06/07/08/09/13 to step `allowance`. That step edits only days a year, paid or not, and who pays (`allowanceColumns` in `leave_set_up_allowance.js`). Waiting months, service steps, most held, run-out months, taking ahead and the build-up month are only in the kind drawer, on step `kinds` (UI:369-443). A pack's `link()` for these should use `{'pb_ls_step': 'kinds'}`.

**There are two separate rule systems.**
1. *Rules on a kind of leave*: fields on `hr.leave.type`, edited in "Leave set-up", service `pb.leave.setup`.
2. *Leave policy versions*: `pb.leave.policy.edition` + `pb.leave.policy.rule`, edited in "Leave policies", service `pb.leave.policy.studio`. Locked once published.

A kind with `pb_policy_category` set under a published version is "policy bound" (`_policy_bound` LS:282). Pay and earning on it are then refused (LS `_clean`: "How this kind is paid / earned is set by your leave policy."). Stock accrual plans are not used; EA is the product's own engine.

**Screens** (action id → title)
- `pb_leave_setup.action_pb_leave_set_up` → "Leave set-up". Context `pb_ls_step`: `kinds`, `approve`, `rules`, `allowance`, `holidays`, `check` (leave_set_up.js:46-57, 139). There is **no context key to open one kind**: `kindsFocus` is only set by moves inside the page (leave_set_up.js:207-211).
- `pb_leave_setup.action_pb_leave_kinds` → "Kinds of leave" (same page, step kinds)
- `pb_leave_setup.action_pb_leave_policies` → "Leave policies"; `action_pb_leave_policy_studio` → "Leave policy" (context `pb_lp_edition`)
- `pb_timeoff.action_calendar_settings` → "Holiday calendars"; `pb_timeoff.action_pb_holidays` → "Public holidays"; `pb_workforce_setup.action_setup_studio` (context `pb_wfs_step`)
- `pb_updates.action_pb_updates_desk` → "Updates"

**The service for a kind of leave**
- Read one: `get_kind(kind_id)` LS:532, extended LSU:1624. Keys include name, names, state, company_id, country, unit, counted, hr_only, backdate_ok, backdate_alert, document, carry_cap, pay, pay_pct, funding, employer_pct, earning, days_per_year, waiting_months, max_balance, take_ahead, expire_months, earn_from, steps, locks, path_id, exceptions.
- Read all: `get_kinds_page` LS:493 / LSU:1601. Avoid `get_set_up()` LSU:362 during review: it seeds missing paths, so it can write.
- Save: `save_kind(kind_id, vals, switch_on=False)` LS:757, extended LSU:1636. `_clean` (LS:606-754) touches only the keys present, so **partial saves are safe**.
- On/off: `set_active(kind_id, on)` LS:808. Example text without saving: `preview(vals)` LS:816.
- Labels: `_options()` LS:199-219. Countries: `_countries()` LS:222.
- Company list: `_ls_kind_domain(company)` LSU:82 (own + shared kinds, home countries only). AP-27's pack already uses it (`_kinds`, PK in `LeaveApproval`).
- Gates: read `_require_read` LS:84; write `_require_write` LS:89 / `_can_write` LS:73 = Time Off administrator, HR manager, or system administrator. Pack `apply` (PK:298) already requires `base.group_system`, so the write gate is met.

**Silent clean-ups in `_clean`.** Negative numbers become 0 and fractional months are cut (`max(0, …)`, `int(float())`). For `max_balance` and `expire_months`, 0 means *no limit / never*, so a bad negative answer becomes "no limit". Validate in the pack's `clean`.

**Multi-company hazards**
- Shared kinds (`company_id` empty) are in the list. `save_kind` changes unit, pay, days, etc. on a shared kind **for every company, with no warning**. Only approval path moves ask (`_ls_confirm` LSU:818, `_ls_assign` LSU:829). A kind pack needs its own rule: skip shared kinds, or require a tick (`confirmation`) naming the other companies.
- `_kind` (LS:173) searches all *selected* companies, not just the current one. Use `with_company` plus one allowed company, or check through `_ls_kind(kind_id, company)` LSU:91.
- "No approval" on a shared kind is set or lifted in all companies (`_lp_mirror_out` LP:1000-1029).
- Creating a kind adds its main approval row in every company that can see it (`_lp_ensure_rows` LP:1199).
- Ledger CS57: a new company also sees shared demo kinds.

**No service deletes a kind.** For LV-01 and LV-02 undo can only switch off what was created.

**Who else reads LV-01/LV-02 results**: `cases.py:129,146`, `past.py:96,101`, `ongoing.py:58`, `tests/test_review.py:411`. They expect `records` = kind ids. Keep that.

**Control gap.** Existing pack controls: one, several, ordered, number, optional_number, plus the shift rows and late bands built for those packs. Nothing offers "one value per kind of leave". LV-02, 04, 05, 06, 07, 08 and 13 all need it: build one shared control first.

---

## 1. The questions

### LV-01 — Which country leave lists would you like to start from? (list; QX:871)
- Hint: Home country / Company and kinds to include.
- Today: `StarterLeave` SA:679-694 reads country + comma-separated names, then `starter_apply`. It refuses any country with a warning, and India always has one (`_starter_warning` LS:234), so **India always fails**.
- Setting: ready-made kinds in `pb_leave_setup/data/starters.json`. Screen: Leave set-up › Kinds of leave.
- Read `starter_list(country, company_id=None)` LS:946 → rows with key, name, summary, sources, pay_open, made, made_id. Save `starter_apply(country, company_id=None, keys=None)` LS:955 → `created`.
- Choices: VN 8 kinds, ID 12, IN 5, SG 7, TH 5, KH 5, MY 6 (`COUNTRIES` ST:24). Offer `home` countries first.
- Scope: per company. Created **switched off**, marked for review (`pb_ls_review`); never made twice (`pb_ls_starter_key`).
- **Verdict (a)**: `{country:'VN', keys:['VN.annual', …]}` (take keys from `starter_list`; do not build them by hand). Show the India warning as a warning or tick, not a refusal.

### LV-02 — What kinds of leave can people take? (list; QX:883)
- Hint: Kind / Names in each language / Country / Company / Enabled.
- Today: `Leave` SA:459-494 creates new kinds only, refuses an existing name, never sends pay. **"Enabled = yes" always fails**: a new kind's pay is "Not decided yet" (default RP:1072) and `_switch` LS:798 refuses to switch it on. Same for a blank pay on ready-made kinds with `pay_open`.
- Service: `save_kind(0, {name, names, company_id, country}, …)`; `set_active`. Without `company_id` it uses the current company; new kinds start off. vi/id names are kept only if that language is installed (`_write_names` LS:787).
- Undo: a created kind can only be switched off. Switching on clears `pb_ls_review` and no service puts it back.
- **Verdict (a)**: `{kinds:[{id|False, name, on}]}`. Hold "on" while pay is undecided, and point to LV-13.

### LV-03 — Who can request each kind, and which kinds can only HR enter? (rules; QX:898)
- Hint: Eligibility / Country / Company / HR-only choice. Today: nothing saved.
- Field: `pb_ls_hr_only` LT:52 "Only HR can enter this". Also country and company on the kind.
- Save: `save_kind(id, {'hr_only': bool})`, or `set_request_option(company_id, kind_id, country, option, value, previous)` LA:400 (refuses a stale `previous`, but the kind must be **on** and of a home country).
- Missing: eligibility by team, grade, gender or length of service on a kind. Policies have only `full_time_only` and fixed category checks (RP:1305-1328).
- Hazard: writing country also sets `country_id`; changing company makes core recompute the country. Leave both out of the pack.
- **Verdict (a)** for the HR-only part: `{hr_only:[kind ids]}`. Other eligibility → "None of these fit".

### LV-04 — Do people request whole days, half days or hours? (choice; QX:912)
- Today: nothing saved. The editor's stored choices are `day / half / hours` (`question_editor.py:14`); the real values are **`day / half_day / hour`**. Old draft answers need mapping.
- Field: `request_unit` HT:105. Labels: Whole days / Half days / Hours (LS:201). It is **per kind**, not one per company; the example itself names two kinds.
- Locked once anyone has asked for that kind (LS `_clean`: "People have already asked for this kind of leave…").
- Trap: "hours cannot build up" is checked only when `earning` is in the same save. Changing just the unit to hours on a kind that builds up is accepted, and the build-up then stops silently (`_pb_ls_earns` LT:80-88). The pack must check this itself.
- **Verdict (a)**: `{units:{kind_id:'day'|'half_day'|'hour'}}`.

### LV-05 — How many days does a person get and when are they added? (rules; QX:923)
- Hint: Kind / Days each year / When days are added / First date. Today: nothing saved.
- Fields: `pb_ls_earning` LT:24 (Given by HR / All at once each year / A share each month), `pb_ls_days_per_year` LT:30 (0–366), `pb_ls_earn_from` LT:46 (first of a month), `requires_allocation` ("Counted against an allowance", locked once used).
- Rules (LS `_clean`): must be counted, not in hours, days above 0, not policy bound. With no start month it uses this month. `earn_from` can be changed but not cleared.
- **Real effect**: the daily job (`_cron_post` EA:442, `data/ir_cron.xml`) adds real leave days for every eligible employee. Posted rows cannot be changed or deleted (EA:107-111). Undo stops future days only.
- "All at once each year" gives the current year whatever the start month (EA:182-206, 402-403), so it can **double-count with opening balances (LV-17)**.
- **Verdict (a)**: `{kinds:{id:{earning, days_per_year, earn_from}}}`, with a tick saying days are added from tonight's run.

### LV-06 — How soon after joining can someone start earning leave? (rules; QX:937)
- Field: `pb_ls_waiting_months` LT:32, 0–120 months (LT:73). Save: `save_kind(id, {'waiting_months': n})`. Only matters when the kind builds up.
- People with no joining date get nothing (EA:166-169, 192-195; listed by `_no_start_people` LS:380).
- Missing: "may first *request* it after N months". The question's example asks exactly for that, so change the example.
- **Verdict (a)**, best as one more column in LV-05's table: `{waiting:{kind_id:months}}`.

### LV-07 — Does someone earn more leave after working here longer? (rules; QX:948)
- Model: `pb.leave.service.step` LT:101-118: after_years 1–60, extra_days above 0 up to 60. Save: `save_kind(id, {'steps':[{years, days}]})`; it **replaces all steps**. Two steps with the same years are refused.
- The highest step reached applies; steps are not added together (LT:90). Ask for total extra days, not "one more each time". There is no "years to".
- **Verdict (a)**: `{steps:{kind_id:[{years, days}]}}`. Needs a building-up kind (LV-05).

### LV-08 — What is the most leave someone can hold or take in advance? (rules; QX:962)
- Fields: `pb_ls_max_balance` LT:34 (0 = no limit), `pb_ls_take_ahead` LT:38 (yes/no; works only for "A share each month", EA:271, UI:426).
- "Borrow up to N days" has no product control. Stock `allows_negative` / `max_allowed_negative` (HT:121-123) are obeyed by `pb_ess_workforce/models/ess_workforce.py:1092`, `pb_attendance_flow/models/attendance_day_actions.py:420,583` and `pb_timeoff/models/holiday_blockers.py:238`, but are editable only on the native leave type form. `save_kind` has no key for them.
- **Verdict (a)** for the two real fields: `{kinds:{id:{max_balance, take_ahead}}}`. A borrow number → "None of these fit".

### LV-09 — How many days can someone carry forward, and when do they expire? (rules; QX:973)
- On a kind: only `pb_ls_expire_months` LT:43 (0–60; 0 = never). It is applied when the year's days are created (EA:301-303), so a later change does not touch days already given.
- **Trap**: `save_kind`'s `carry_cap` (`pb_carry_cap_days` LR:76) is only a **warning** ("Warn people holding more than this many days", UI:436; monthly job `pb_timeoff/models/carry_watch.py`). It limits nothing. Do not map this answer to it.
- A real carry limit exists only in a policy version, for annual leave: `carry_basis`, `carry_cap`, `opening_cap` (RP:105-119), applied by `post_rollover` RP:525. Carried days end 31 December (RP:572). "Expire on 31 March", as in the example, cannot be set.
- **Verdict (d)**: missing a carry limit and carried-days expiry date on a kind. `expire_months` alone could join LV-05's table, worded "days run out after N months".

### LV-10 — Can someone enter leave after the date, and who needs to be told? (choice; QX:986)
- Today: Yes/No only; nothing saved.
- Fields: `pb_backdate_ok` LR:63 "Allow requests for past dates"; `pb_backdate_alert` LR:69 "Tell HR when it is" (default on). Per kind.
- Save: `save_kind(id, {'backdate_ok', 'backdate_alert'})` or `set_request_option` LA:400 (alert only when past dates are allowed).
- Missing: how many days back, and telling the *manager*. The example ("up to seven days… Their manager receives a notice") asks for both; only the HR lead is told (`_pb_hr_lead` LR:208). A company-wide switch `pb_timeoff.lock_past` also exists.
- **Verdict (a)**: `{past:[kind ids], tell_hr:[kind ids]}`. Change the example.

### LV-11 — What proof is needed and when must someone supply it? (rules; QX:997)
- On a kind: `support_document` HT:113, "A document is needed". It is a **reminder only**; sending is never blocked (UI:334-337). Save: `save_kind(id, {'document': bool})`.
- Rules that do block approval (`medical_after_days`, `event_evidence_required`, RP:736-737, enforced RP:1270-1278) exist only on policy versions.
- **Verdict (a)** for yes/no: `{document:[kind ids]}`, with a line saying it reminds, it does not block. "After N days" → needs a policy pack.

### LV-12 — Which days count toward a leave limit? (rules; QX:1010)
- Policy version lines only: `counting` (Working days / Calendar days / Months), `quantity`, `limit_period` (Each year / Each time), `max_request_days` (RP:731-735).
- On a kind: stock `include_public_holidays_in_duration` HT:110 is obeyed by `timeoff_request.py:274`, `holiday_catchup.py:204`, `workflow_lines.py:56` but is editable only on the native leave type form; no product service.
- **Verdict (d)**: missing a service and screen field on kinds, or a policy pack.

### LV-13 — How much pay continues during leave and who pays it? (rules; QX:1022)
- Fields RP:1072-1075: `pb_pay_treatment`, `pb_paid_fraction`, `pb_pay_funding`, `pb_employer_paid_fraction`.
- Save: `save_kind(id, {pay, pay_pct, funding, employer_pct})`, percentages 0–100. Labels: Paid / Partly paid / Unpaid; The company / An outside fund / Both / Nobody (unpaid) (LS:207-215). Do not offer "Not decided yet".
- Rules: unpaid forces "Nobody"; paid needs a payer; company share cannot exceed the paid part; refused when policy bound.
- Trap: core's own `unpaid` flag is set only on **new** kinds. Changing an existing kind to Unpaid does not change it (deliberate, comment in LS `_clean`).
- **Verdict (a)**: `{kinds:{id:{pay, pay_pct, funding, employer_pct}}}`. Must come before a kind can be switched on.

### LV-14 — Which leave path applies to each kind and division? (path; QX:1036)
- Same setting as **AP-27** "Who should sign off on leave?" (pack `leave_approval`, PK:1184).
- AP-27 cannot hold two things: a different path for one part of the business (`save_path(path_id, vals)` LSU:985 with `unit_key`, `set_kind_path(kind_id, path_id, division_id=False, …)` LSU:896, `remove_exception(use_id)` LSU:926) and a named person as approver (pack allows manager, manager2, head, hr, payroll).
- **Verdict (c)** duplicate of AP-27. Retire it, or later add "a different path for one part of the business" to AP-27.

### LV-15 — Which absences need an extra check? (rules; QX:1047)
- Fields on `res.company` (LP:1038-1045): `pb_lp_long_on`, `pb_lp_long_days` (at least 1, default 10), `pb_lp_unpaid_on`, `pb_lp_payrun_on`.
- Save: `set_extras({long_on, long_days, unpaid_on, payrun_on})` LSU:1175. Screen: Leave set-up › Who approves, "Extra checks".
- Company-wide, all kinds. It saves even when the company has not switched to approval paths (`pb_lp_adopted`), but then has **no effect**. Block or warn in that case.
- **AP-27's payload already contains `long_days`.** Two questions must not own one field.
- **Verdict (a)**: `{long_days:int|False, unpaid:bool, payrun:bool}`, after AP-27. Recommended: move `long_days` from AP-27 to here, or limit LV-15 to the unpaid and pay run checks.

### LV-16 — When does each leave policy begin or end? (list; QX:1060)
- Fields: `effective_from` / `effective_to` RP:97-98 on a policy version.
- Service `pb.leave.policy.studio`: `home` PS:79, `load` PS:141, `blank` PS:217, `save(edition_id, vals, kinds)` PS:268 (needs name, country, start date, source document), `start_change(edition_id, start_date)` PS:511, `publish` PS:535, `set_end` PS:560, `delete_draft` PS:578 (drafts only).
- Published versions are locked (RP:229-237): no undo.
- Gate `_can_manage` PS:36 = Time Off administrator or HR manager; it does **not** list system administrator, unlike every other leave service here.
- A policy reaches people only through `hr.leave.type.pb_policy_category` and `hr.employee.pb_leave_policy_id` (RP:953). The guided screens set neither: the first is written by `_bind_policy_types` RP:379 (called only from the Rize seed code) and by the native leave type form; the second by the native employee form.
- **Verdict (d)**: dates alone change nothing. Needs a full policy pack plus a guided way to link kinds and people.

### LV-17 — What leave balances should people start with? (file; QX:1073)
- One figure per person and kind, as at a date. Screen: Updates (People), leave sheet. Service `pb.updates.desk` with `kind='leave'` (`pb_updates/models/updates_leave_desk.py`: `download_leave_sheet` :668, `review` :1431, `apply` :1444 → `_leave_apply`).
- It sends **one approval**, so balances go in only after someone approves. Sending: HR officer or Time Off administrator (`_leave_may_set` :68). Undo: Time Off administrator only. The date must be within the last 366 days, not in the future.
- **Verdict (b)**: stay a file question that opens Updates. Load last.

### LV-18 — Which public holidays do your leave calculations use? (list; QX:1083)
- Same setting as **WF-05** "Which holidays and company closure days should the calendar show?" (adapter `Holidays`, SA:201).
- Service `pb.workforce.setup`: `holidays(year)` WH:196, `add_day_off(day, name, kind, date_to)` WH:322, `remove_days_off(row_ids)` WH:358, `add_suggested(year)` WH:424, `confirm_holidays(year)` WH:459.
- That service covers the company's own country. Other countries of work: `pb.holidays.add(company_id, name, date_from, date_to=False, country=False, kind='public')` PH:526, which refuses when no working-hours calendar has that country (`_write_calendars` PH:186).
- Saving re-counts leave already booked. The Holidays step in Leave set-up is read-only with a link.
- "Holidays that vary by site" (QX detail) is not supported: a holiday goes on every calendar of that country in the company.
- **Verdict (c)** duplicate of WF-05. Add the country choice there.

---

## 2. Summary

| Q | Verdict | Owning service | Payload sketch | Main risk |
|---|---|---|---|---|
| LV-01 | a | `pb.leave.setup.starter_apply` LS:955 | `{country, keys[]}` | Cannot delete; India refused by today's adapter |
| LV-02 | a | `save_kind` LSU:1636, `set_active` LS:808 | `{kinds:[{id\|False, name, on}]}` | Cannot switch on before pay is set; no delete |
| LV-03 | a (HR-only part) | `save_kind` | `{hr_only:[ids]}` | No eligibility rules on a kind |
| LV-04 | a | `save_kind` | `{units:{id:unit}}` | Old choice values wrong; hours silently stop build-up; locked once used |
| LV-05 | a | `save_kind` | `{kinds:{id:{earning, days_per_year, earn_from}}}` | Nightly job adds permanent days |
| LV-06 | a (join LV-05) | `save_kind` | `{waiting:{id:months}}` | No "may request after" rule; joining dates needed |
| LV-07 | a | `save_kind` | `{steps:{id:[{years, days}]}}` | Replaces all steps; steps do not add up |
| LV-08 | a (two fields) | `save_kind` | `{kinds:{id:{max_balance, take_ahead}}}` | 0 = no limit; no borrow number |
| LV-09 | d | none on a kind; policy `carry_*` RP:105 | – | `carry_cap` is only a warning |
| LV-10 | a | `save_kind` | `{past:[ids], tell_hr:[ids]}` | No day limit; manager not told |
| LV-11 | a (yes/no) | `save_kind` | `{document:[ids]}` | Reminder only |
| LV-12 | d | policy lines RP:731 only | – | No service on kinds |
| LV-13 | a | `save_kind` | `{kinds:{id:{pay, pay_pct, funding, employer_pct}}}` | Pay impact; refused when policy bound |
| LV-14 | c → AP-27 | `save_path`, `set_kind_path` | – | Division paths and named people not in AP-27 |
| LV-15 | a | `set_extras` LSU:1175 | `{long_days, unpaid, payrun}` | Overlaps AP-27 `long_days`; no effect until paths are in use |
| LV-16 | d | `pb.leave.policy.studio` | – | Publishing is final; no guided link to kinds or people |
| LV-17 | b | `pb.updates.desk` (leave) | – | Goes through approval; double-count with LV-05 |
| LV-18 | c → WF-05 | `pb.workforce.setup.add_day_off` WH:322 | – | Re-counts booked leave; one country only |

**Counts: a = 12, b = 1, c = 2, d = 3.**

## 3. What depends on what

- LV-02 to LV-13 need kinds to exist: LV-01 or LV-02 first.
- LV-04 before LV-05: hours cannot build up.
- LV-05 before LV-06, LV-07, LV-08: those only act on kinds that build up.
- LV-13 before switching any kind on.
- LV-15 after AP-27 has switched the company to approval paths.
- LV-17 after LV-05 is settled, so the same days are not given twice.

## 4. Suggested build order

1. Shared "one row per kind of leave" control + the shared-kind rule (skip or tick).
2. LV-01, then LV-02 (create, leave off).
3. LV-04.
4. LV-13.
5. LV-05 with LV-06, LV-07 and LV-08 as one "allowance" group (one pack class could serve all four).
6. LV-02's switch-on step.
7. LV-03, LV-10, LV-11 (three "tick the kinds" packs, almost the same code).
8. LV-15, after deciding who owns `long_days`.
9. Retire LV-14 and LV-18 into AP-27 and WF-05; keep LV-17 as a file.
10. Later, as separate work: a leave policy pack (LV-16, LV-12, LV-09's limit, LV-11's doctor's note).

## 5. NOT VERIFIED

- Runtime behaviour of any of the above (nothing was run).
- Whether the server's newer `hr_holidays` differs in the HT fields cited.
- How existing saved or draft answers to LV-03 … LV-18 on real databases look, and so what a move to packs must convert.
