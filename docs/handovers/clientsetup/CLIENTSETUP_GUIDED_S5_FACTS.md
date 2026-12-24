# Stage 5 facts: the 40 pay questions (PY, NS, OP, plus AT-06)

Read-only study of `/Users/adity/Documents/GitHub/gitlocal-worktrees/clientsetup-guided-s5`, HEAD `36d3b2e4f`. Nothing was run, so runtime behaviour is read from code, not observed. Section 7 lists what is not verified. A line number with `~` is approximate.

**File short names** (paths relative to the worktree)

| Short | File |
|---|---|
| SA / PK / LPK / TPK / OTR / RV / QE / PLAN | `pb_client_setup/models/` `setting_adapters.py` / `packs.py` / `leave_packs.py` / `time_packs.py` / `overtime_rules.py` / `review.py` / `question_editor.py` / `plan.py` |
| QX / MQ | `pb_client_setup/data/` `questions.xml` / `more_questions.xml` |
| CAL / PD / BE / BS / BC / BT | `pb_blueprint/models/` `blueprint_calendar.py` / `payday.py` / `blueprint_edit.py` / `blueprint_studio.py` / `blueprint_components.py` / `blueprint_tax.py` |
| FS | `pb_formula_studio/models/pb_formula_studio.py` |
| FC / GATE / PROP | `pb_hr_payroll_formula/models/` `formula_config.py` / `scheme_gate.py` / `scheme_proposal.py` |
| APS / SRC / IMP | `pb_hr_payroll_formula/models/` `application_payroll_source.py` / `application_source_ui.py` / `payroll_import_batch.py` |
| PCAL / PCS | `pb_comp_ben/models/` `payroll_calendar.py` / `pb_paycal.py` |
| NAT | `pb_settings/models/native_sections.py` |
| OTH / BLS / BFL | `pb_pay_delivery/models/` `other_name.py` / `bank_layout_studio.py` / `bank_file_layout.py` |
| BAND / PREV / SCALE | `pb_pay/models/pb_pay_bands.py` / `pb_pay/models/pb_pay_reviews.py` / `pb_pay_scales/models/screen.py` |
| FUND / LOAN / STAT | `pb_fund_payments/models/fund_board.py` / `pb_loans/models/pb_loans_board.py` / `pb_statutory/models/pb_statutory.py` |

**Words.** *Scheme* = `hr.formula.config`. *Draft scheme* = a scheme in state draft with a guided set-up row (`pb.formula.blueprint`). *Scheme calendar* = the JSON saved on that row. *Payroll calendar* = the separate month list `pb.payroll.calendar`. *Asked later* = the pack's `later()`.

## 0. Common facts

### 0.1 What exists today

| | Pack | Old adapter | Link only |
|---|---|---|---|
| Questions | PY-02 (`payday`, PK:398) | PY-03 (`Payday`, SA:464), PY-12 (`ChangeAlert`, SA:668) | The other 37 |
| Client sees | Choices from the real setting | Free-text cells from the hint lines | Free-text cells, a choice, or a file |
| Payload | `{rule, day}` | `{rows: [{'0','1','2'}]}` | `{rows}` / `{choice, words}` / none |
| Apply | `bp_calendar_save`, read back, roll back | Service call. No read-back, undo or ticks | None. Status `manual` with a link (RV `_review_kind`, `_manual_link` :99-138) |

### 0.2 Old adapters, end to end

| | PY-03 cut-off | PY-12 pay change alert |
|---|---|---|
| Client types | Day, or working days before; then a late-change word | One cell: a percentage or "off" |
| Conversion | `_calendar` SA:~490: exactly one row, exactly one of the first two cells. Words "next pay", "next month", "extra pay run", "reopen" plus Vietnamese and Indonesian ones | "15%" to 15; off words to 0 |
| Service | `bp_calendar_save(config_id, calendar, revision)` CAL:300 | `pb_save_section('pay_run_review', …, in_place=True)` NAT:120 |
| Who may save | Payroll configuration rights on the one draft | `base.group_system` |
| Cannot do | "Last working day" cut-off (the setting has it); a time of day; an exception by Finance | Anything per company or per scheme |
| Wrong behaviour | Text in the day box gives the generic "Check the names, numbers and dates". Needs exactly one draft, but says "Choose a single draft pay scheme in Payroll first" even when there is none | Saves for **every company in the database** without saying so (1.6) |

### 0.3 The Payday pack

| Item | Fact |
|---|---|
| Fields and choices | `rule` from `PAYDAY_RULES` (PD), `day` 1-31 only when `fixed` |
| Asked later | The company has **no** scheme at all, archived ones included (`_has_scheme`, PK:~409). Client text: "We will ask this after your pay set-up has started." |
| Blocked | No draft; more than one draft ("Keep just one draft"); the draft already has payslips |
| So | A company whose scheme is already live is still asked, but the answer cannot be saved. A company with two schemes (for example two currencies) can only save while exactly one is a draft |
| Target / undo | The draft's id. `hidden` keeps the earlier `payday_day`; undo saves it again; `same_target` compares the draft id |
| Example | Next three real pay dates, using the company calendar and holidays |
| Rights | Read on the set-up row and scheme; write on the draft (`save_access`) |
| Link | `pb_blueprint.action_pb_blueprint` with `{config_id, mode: 'edit', step: 'rules', rules_tab: 'calendar'}` |

`bp_calendar_save` merges a partial dictionary with the saved values (CAL:314-352), so PY-02 and PY-03 can be separate packs on the same row without overwriting each other. Each save adds 1 to `revision`, so read it again before each call.

### 0.4 The pack flow cannot hold a "waiting for approval" answer

`_apply_pack` (RV) saves, then verifies at once. The old path understands `state: 'pending'`; the pack path does not. If the owning service answers "sent for approval" (pay bands, pay-rise guide, reopening a month), the read-back does not match, everything rolls back, **and the approval request is rolled back too**. Any such pack must either refuse while an approval route has steps, or RV needs a pending state for packs first. `pb.access.request` is the only model with the return hooks (`SetupAccessRequest`, end of RV).

### 0.5 Other readers of saved pay answers

`cases.py:103-128` (PY-02/03 cases), `past.py:135-150`, `checks.py:62-66,153`, `ongoing.py:45-46` (PY-12), `controllers/checks.py:40`. They read `requirement.records` as ids of `pb.formula.blueprint`. A new PY-03 pack must keep that.

## 1. The real settings

### 1.1 The scheme gate

| Fact | Where |
|---|---|
| Doors: activate, merge, release, rollback, archive | GATE |
| `_require_proposal(kind)`: no route or a fast route proceeds and writes an applied proposal; a route with steps refuses ("Use 'Propose for approval'") | GATE |
| Fields held on an **active** scheme: `excel_formula`, `python_formula`, `constant_value`, `column_type` | GATE:43 |
| **Not** held: plain scheme settings (part-month, back-pay, sources, tax year, loan item, accounts). They write straight to a live scheme | FS:13775, BE:304 |
| Apply token | `SCHEME_APPLY_KEY`, `SCHEME_APPLY_TOKEN` PROP:48-49, `apply_context` :60. A pack must never use it; tests may |
| Pay-logic lock in guided set-up: not draft, or has payslips | `_pay_logic_block` BE:85-116 |

### 1.2 Scheme basics

| Setting | Values, default | Service | Notes |
|---|---|---|---|
| New scheme | name, `country_code`, `cycle_type`, `template_key`, `effective_from` | `bp_start(vals, token)` BS:354 | Default country is Vietnam. **A second draft blocks PY-02 and PY-03** |
| Frequency `cycle_type` FC:74 | regular "Regular payroll" / mid_cycle "Mid-month advance" / end_cycle "End-month payroll" / full_final "Full and final" | `bp_save` BS:625, `bp_save_settings` BE:304, `save_config_settings` FS:13775 | **No weekly or two-weekly pay.** Two runs a month = two linked schemes plus a carry-over mapping (`hr.payroll.cycle.component.mapping`) |
| Currency FC:134 | Computed from the country | None | Never ask for it separately |
| Country FC:116 | VN ID IN SG MY TH KH PH | `bp_save_settings` | Refused once somebody has been paid |

`bp_save_settings(config_id, values, revision)` works on a live scheme. Screen: "New configuration" (`pb_blueprint.action_pb_blueprint`) and Formula Studio.

### 1.3 Pay calendar: two places that do not talk to each other

| | Scheme calendar (PY-02, PY-03) | Payroll calendar (PY-04) |
|---|---|---|
| Store | `pb.formula.blueprint.calendar_json` | `pb.payroll.calendar` PCAL:36-70, one row per month and company |
| Fields | `cutoff_rule` last_working / before_payday / fixed (default fixed); `cutoff_day` 1-28 (20); `cutoff_days_before` 0-20 (3); `payday_rule` (last_working); `payday_day` 1-31 (25); `late_inputs` next_cycle / off_cycle / reopen (next_cycle); payment `bank_id_type` domestic / swift. Defaults CAL:36-56 | `cutoff_date`, `pay_date`, `reminder_offset_days` ('5,2,0'), `country_id` (label only), `state` upcoming / closed, `notes` |
| Service | `bp_calendar_save` CAL:300; preview `bp_calendar_preview` :144 (writes nothing) | `build_year` PCS:137, `save_month` :163, `set_state` :146, `set_reminders` :181 |
| Refuses | Not a draft, has payslips, out of range | Text that is not a number. **Days above 28 are silently changed to 28** |
| Holidays | Moves to the previous working day | **None**: plain dates, no weekend or holiday move |
| Who may | Payroll configuration rights | `pb_comp_ben.group_comp_head` or administrator |
| Shown on | Guided set-up; the shared hiring calendar (`pb_hiring/models/shared_calendar.py:~190`) for live regular schemes | **Pay runs** (`pb_payruns/models/pb_payruns.py:2303`) and **Home** (`pb_dashboard/models/home_data.py:467, 1253`) |
| Screen | Set up pay › Calendar tab | "Payroll calendar" `pb_comp_ben.action_pb_paycal` |

Consequences:

- **The cut-off stops nothing.** No pay run code reads `cutoff_*` or `late_inputs`; `late_inputs` appears only in the set-up summary (`blueprint_finish.py:166-190`). It is a team rule shown as a date.
- The payday a client confirms in PY-02 does **not** appear on Pay runs or Home; those read the other calendar.
- One payroll calendar per company, so two schemes with different paydays cannot both be shown there.
- `build_year` skips months that exist and has no matching remove service, so a pack cannot undo new months.
- Reminders are one switch for the **whole database** (`pb_comp_ben.calendar_reminders`), off by default, sent to the pay team; the recipients cannot be chosen.
- Reopening a closed month goes through an approval (`propose_reopen`, PCS:154).
- **Existing bug (outside scope):** `pb_timesheet_approval/models/timesheet_packet.py:425-443` looks for a model `pb.blueprint` that does not exist, and reads the wrong level of the JSON, so timesheets always use the built-in cut-off (15).

### 1.4 Part months, back pay, rounding, tax year

| Setting | Fact | Verdict for a pack |
|---|---|---|
| `use_proration`, `proration_basis` calendar / workdays, components, rounding FC:80-97 | The screen says joiners and leavers are paid for the part worked (`pb_blueprint/static/src/xml/edit_cards.xml:79-131`). The code (IMP:2643-2760) splits pay **only when a contract amount changes inside the period, and only in spreadsheet runs**. Switching it on also **stops payroll from application records**: "Salary-history proration requires a reviewed allocation-aware application provider." (APS:767) | Never switch it on from a client answer |
| `use_auto_retro`, `retro_component_id` FC:102-106 | Spreadsheet runs only (IMP:2774+) | Leave |
| Past-month re-work `pb_retro.action_pb_retro_board` | The newer way: a review per past month, with approval. Takes its part-month basis from the scheme (`retro_review.py:359`) | A task, not a setting. Using both could pay back pay twice (not verified) |
| Rounding | Proration decimals (0-6) and tax rounding `prefs.rounding` nearest / down in a draft (BT:~416). No company rounding rule | Leave |
| `tax_year_start_month` (`tax_year.py:105`) | 1-12, default January, per scheme, any state. `save_tax_year_start(config_id, month, confirmed=False)` FS:13750. With finished payslips the first call returns `needs_confirm` and a `warning`; errors come back as `{'ok': False, 'msg'}`. Screen: Formula Studio › Health, "Tax year starts in" | **Clean, small, reversible** |

### 1.5 Normal days and payroll sources (AT-06, PY-13)

| Field APS:216-242 | Values, default |
|---|---|
| `application_data_enabled` | off |
| `application_effective_from` | date |
| `payroll_basis` | contractual "Contractual monthly pay" / timesheet "Approved timesheets" |
| `standard_day_basis` | calendar "Employee work calendar" / fixed "Fixed monthly days" |
| `fixed_standard_days` | above 0 when fixed (the screen starts at 1, step 0.5) |

- Service: `application_save_sources(stamp, settings, changes)` SRC:90 with `changes=[]`; read `application_source_workspace()` SRC:58 (`stamp`, `can_edit`). A stale stamp is refused ("another session"). Rights: `_application_require_access(certify=True)` APS:359.
- Works on a live scheme and with payslips. It changes the settings stamp (APS:379), which the pay-run check stores (`pb_payrun_wizard/models/application_payroll_wizard.py:53`, `payroll_preparation.py:263`), so a run already checked probably needs checking again.
- Only matters when application records are on. **There is no "normal hours" setting**, so the 7.5-hour example cannot be saved.
- Screen: "Payroll sources", `action_application_source_settings()` SRC:52, tag `pb_application_sources`, needs a scheme id.
- Source switches: `source_api_enabled` / `source_excel_enabled` / `source_records_enabled` FC:447-461 (all on), `source_priority` 'api,excel,records'. The per-item mapping is on the Mapping screen (`pb_formula_studio.action_pb_mapping_studio`).

### 1.6 Company values

| | PY-12 pay change alert | OP-16 account in another name |
|---|---|---|
| Store | System parameter `pb_payslip_review.net_change_pct` (`review_flags.py:31, 188`) | `res.company.pb_other_name_policy` OTH:33 |
| Values | Whole number, 0 = off, default 30, no upper limit | leave_out "Leave out of the bank file" (default) / pay "Pay by file" |
| Scope | **Whole database** | One company |
| Service | `pb_save_section('pay_run_review', {'pb_review_change_pct': n}, in_place=True)` NAT:120; `pb_read_section` :62 | `set_other_name_policy(value)` OTH:73; read `get_board()['other_name']` |
| Rights | `base.group_system` | `om_hr_payroll.group_hr_payroll_manager` or administrator BLS:27-40 |
| Effect | Marks a payslip "Need review". Stops nothing. Compares with the person's last payslip **in the same scheme**; a new joiner is never marked | Only payment-list layouts. **Not** the Vietnamese bank file or the general list. Files already prepared do not change. Written to the change history |
| Screen | Settings › Pay run review, "When should a payslip be checked?" (tiles 10 / 20 / 30 / 50 / Off / Other) | Settings › Payroll › Bank layouts (`pb_pay_delivery.action_pb_bank_layouts`) |

### 1.7 Bank files, payslips, workbooks

| Setting | Facts |
|---|---|
| Bank file layout `pb.bank.file.layout` BFL:72-172 | csv / txt / xlsx, columns from a fixed list of sources (BFL:36-58), width, padding, required, currency. Shipped layouts are read-only: `copy_layout`, then `save_layout`, `preview`, `confirm_layout` (BLS:132-197). Until confirmed: "Check with your bank before the first upload" |
| Company account to pay from | No saved setting per scheme or company was found. It is typed on Pay out while preparing the file (`prepare_bank_file(run_id, bank_format, company_account)` `pb_pay_delivery.py:499`) |
| Payslip look | Per scheme in Formula Studio: `save_payslip_theme` FS:13072 (accent, font, logo), `save_payslip_content` :12982, `save_payslip_document` `payslip_document_studio.py:120-215`. Sections carry a second, Vietnamese label |
| Payslip password | System parameter `pb_pay_delivery.pdf_password_pattern` (`payslip_delivery.py:24, 101`), whole database. No screen found. No client question asks for it |
| Workbook columns | "Configure Templates" `pb_payroll_templates.action_templates`; `save_layout(config_id, layout)` `templates.py:463` must list every field |

### 1.8 Statutory, components, final pay, loans, posting

| Setting | Facts |
|---|---|
| Rates in a draft scheme | `bp_tax_save_values` BT:~416, `bp_tax_save_bands` :326, `bp_tax_sync_pack` :530. Draft without payslips only |
| Statutory screen `pb_statutory.action_pb_statutory` | `create_policy` STAT:1077 and `create_tax_table` :1109 write `vietnam.insurance.policy` / `vietnam.tax.table`: **Vietnam only**. They go through a statutory proposal and return `{'error': …}`. Payroll manager |
| Country packs, tax table versions | `hr.formula.legislation.pack`, `hr.payroll.tax.table` (draft / published). Three stores of rates can disagree |
| Pay items | `bp_component_save` BC:849 (draft without payslips) or Pay Builder. A live scheme needs a branch and a proposal. No "13th month" setting: it is a pay item with a formula |
| Awards and benefits | `pb_comp_ben` Awards (`action_pb_incentives`) |
| Final pay | `hr.full.final.settlement` (`full_and_final.py:10`), calculated by a full_final scheme. No list of what belongs in it |
| Loans | `pb.loan` per person: amount or months, first month, on leaving "Take the rest from the final pay" / "Leave it open". `create_loan` LOAN:483. Scheme item `set_loan_item(config_id, rule_id)` :559, live schemes only |
| Accounting entries | `res.company.pb_post_payroll_journal` (`payroll_journal.py:370`), default off, **no screen**. Owner ruling: no posting |

### 1.9 Pay ranges, scales, reviews, fund payments

| | Service | Who and what |
|---|---|---|
| Pay bands `pb.pay.band` | `save_band(values)` BAND:1683; `import_bands` :1537; `set_band_active` :1831 | `pb_pay.group_pay_manager`. Family, level 1-12, country, currency, min / mid / max, dates. **Route `bands` may hold the change.** `save_band` ignores `company_ids`, so a new band applies to **every company in that country**. No service to create a job family except the import. Changes nobody's pay |
| Pay scales `pb.pay.scale` | `save_scale` SCALE:336, `save_grade` :411, `save_cells` :456, `new_version` :489, `remove_scale` :401 | No approval. Can carry `company_ids`; empty = shared. Unknown currency name is ignored. Saving cells writes no contract, but people then show as different from the scale; an **empty** wage is filled from the scale when somebody joins. No rule moves people up a step |
| Pay-rise guide `pb.pay.guidance` | `make_default_guidance` PREV:475, `save_guidance_cell(cell_id, pct)` :488 | Same `bands` route. Grid can be shared. Starting values are filled in already |
| Pay review limits `pb.pay.settings`, `pb.pay.review.limit` | **None** | Fields exist (Finance check above 10%, limits as stop or warning) but there is no menu, screen or save service; only a form view (`pb_pay_review_views.xml:~195`) |
| Fund payees `pb.fund.payee` | `save_payee(vals)` FUND:611, `archive_payee` :645, `suggest` :654 | Payroll manager or finance. Items come from a **live** scheme. Saving replaces the whole item list. A bad due day silently becomes 15 and an unknown currency becomes the company's. Bank details are free text |

### 1.10 Exchange rates

`pb.fx` (`pb_group/models/pb_fx.py:79`) converts for group reports only, with its own approval. No pay question asks for a rate. Payslip money never adds two currencies.

## 2. All 40 questions

File: MQ unless marked QX. Every line is the question's `<record>`. "Screen" is where the administrator should be sent.

| Key | Line | Question (short) | Shape; hint | Verdict | Setting and what is honest |
|---|---|---|---|---|---|
| PY-02 | QX:1183 | When do people get paid? | choice | **A** (built) | Scheme calendar. Extend to say which scheme it is for |
| PY-03 | QX:1195 | When do changes close, and late changes? | rules; day / days before / late | **A** | Scheme calendar, same service. Must say "This is a date for your team. It does not lock anything." |
| PY-04 | QX:1208 | Dates and reminders for this payroll month | list; 6 cells | **A** | Payroll calendar months: closing date, pay date, reminder days. Not holidays, not who is reminded |
| PY-12 | MQ:465 | When to flag a change in take-home pay | list; % or off | **A** | 1.6. Whole database |
| OP-16 | MQ:2141 | Pay into another person's account? | choice | **A** | 1.6 |
| AT-06 | QX:1145 | Normal days and hours for pay | rules; 4 cells | **A** | Per scheme (1.5). Only calendar days or a fixed number of days. In `area_time`; move to `area_pay` |
| PY-25 | MQ:656 | Grades and pay steps | list; 7 cells | **A**, large | Pay scales. No automatic step-up. Recommend a later stage |
| PY-01 | MQ:358 | Which groups need a different pay scheme? | list; 7 cells | **B** | "New configuration" makes each scheme. A pack could safely do nothing but show the list: creating drafts blocks PY-02 |
| PY-05 | QX:1224 | Once a month, or more than one run? | choice | **B** | `cycle_type` on a draft. "Once a month" matches the default; "more than one" needs two linked schemes. Two-weekly pay does not exist |
| PY-13 | MQ:476 | Where each pay value comes from | list; 6 cells | **B** | Pack could set the three source switches and their order. Item-by-item mapping stays on the Mapping screen |
| PY-18 | MQ:543 | Which columns the bank needs | list; 6 cells | **B** | Bank layouts: copy, edit, preview, confirm with the bank |
| PY-19 | MQ:559 | Which funds and tax tables | list; 5 cells | **B** | Only the tax-year start month can be saved (1.4). Funds and tables: Statutory and the scheme's Tax step |
| PY-21 | MQ:591 | Who receives each fund payment | list; 5 cells | **B** | Pack could save name, currency, due day and wording once a live scheme has fund items. Bank details only on Fund and tax payments |
| PY-24 | MQ:638 | Pay range per job level | list; 8 cells | **B** | Pay bands, through its approval route. Pack could safely change or add a range in an existing family, in a one-company country, when no approval step is needed |
| PY-26 | MQ:673 | Rise per rating and position | rules; 4 cells | **B** | Pay-rise guide, same route. Safe: edit cells of a grid that exists and is not shared |
| NS-12 | MQ:1858 | Spreadsheets in, accounting entries out | list; 2 cells | **C** | First half = PY-13. Second half = PY-23 (off) |
| NS-20 | MQ:1915 | Tax, payment formats, reporting controls | rules; 6 cells | **C** | Bundle of PY-14, 17, 18, 19, 20, 23 |
| OP-17 | MQ:2151 | Insurance rates, pay base, ceiling | rules; 7 cells | **C** | Same facts as PY-20 (shares, limits, pay used) |
| OP-19 | MQ:2183 | Deductions and tax bands this year | rules; 7 cells | **C** | Same facts as PY-20, table choice in PY-19 |
| OP-23 | MQ:2240 | How a workbook should look | list; 6 cells | **C** | PY-28 asks order and format of the same columns. Keep-visible and row height have no setting found |
| PY-06 | MQ:375 | What makes up pay? | list; 6 cells | **D** | Set up pay › Components; Pay Builder |
| PY-07 | MQ:391 | Allowances | rules; 7 cells | **D** | As PY-06 (a closer look at part of PY-06) |
| PY-08 | MQ:408 | Deductions and their order | rules; 5 cells | **D** | As PY-06 |
| PY-09 | MQ:423 | Bonus or extra month's salary | rules; 5 cells | **D** | Pay item with a formula, or Awards |
| PY-10 | MQ:438 | Joining or leaving part way | rules; 3 cells | **D** | Scheme formulas. The switch that looks right is the trap in 1.4 |
| PY-11 | MQ:451 | Earlier pay changes | rules; 4 cells | **D** | Past-month re-work |
| PY-14 | MQ:492 | Details on payslips | list; 6 cells | **D** | Formula Studio › Payslip |
| PY-20 | MQ:574 | Rates that differ from country tables | rules; 7 cells | **D** | Scheme Tax step, Statutory. Exclude overtime (WF-11 owns it) |
| PY-22 | MQ:606 | Employer details on government returns | list; 7 cells | **D** | Government filings (`action_pb_filing_flow`) |
| PY-23 | MQ:623 | Accounts to post to | list; 5 cells | **D** | Off by owner ruling; no screen. Hide |
| PY-27 | MQ:687 | Limits on pay reviews | rules; 5 cells | **D** | Setting exists but nobody can reach it (1.9) |
| PY-28 | MQ:702 | Columns in payroll workbooks | list; 6 cells | **D** | Configure Templates |
| PY-29 | MQ:718 | What makes up final pay | rules; 5 cells | **D** | Final-pay scheme. Overlaps LV-13 (unused leave), PY-30 (loans on leaving), the final-pay approval |
| OP-18 | MQ:2168 | Who is exempt from a fund | rules; 5 cells | **D** | Per person and per scheme formula |
| OP-20 | MQ:2200 | Combine several source rows | rules; 6 cells | **D** | Mapping |
| PY-15 | MQ:508 | Payslip example | file | **E** | File for the implementer; Formula Studio › Payslip can read a template |
| PY-16 | MQ:518 | Bank and account per pay run | list; 5 cells | **E** | Nickname only. **No protected banking screen was found** (4.1) |
| PY-17 | MQ:533 | Bank's payment file | file | **E** | Bank layouts |
| PY-30 | MQ:733 | Repaying loans and advances | rules; 5 cells | **E** | One entry per person on Loans and salary advances (`pb_loans.action_pb_loans_board`), with approval |
| OP-21 | MQ:2216 | Trial payslips | file | **E** | Set up pay › Test |

**Count: A 7, B 8, C 5, D 15, E 5 = 40.**

**Overlaps with other areas:** AT-05 (`hours_for_pay` pack, TPK:803) and AT-06 both speak about approved timesheets: `payroll_basis = timesheet` is a third switch. WF-10, WF-11 and WF-12 own night, overtime rates and overtime limits, so PY-07 and PY-20 must say "not overtime". LV-13 owns unused leave. No approval (AP) question is in this area; "Approval" cells in PY-11 and PY-29 and "Finance threshold" in PY-27 should point to Approvals instead.

## 3. Pack patterns

| | P1 Scheme calendar | P2 Company values | P3 One row per scheme | P4 Rows by month or name |
|---|---|---|---|---|
| Questions | PY-02 (move), PY-03 | PY-12, OP-16 | AT-06, PY-19 (tax-year month only) | PY-04; later PY-21, PY-24, PY-26, PY-25 |
| Base to reuse | Lift `SchemeCalendar` out of `Payday` PK:398; two packs, one service | `CompanyValues` TPK:524 (as `HoursForPay` :803 / `SettingsSwitches` :757) | New `SchemeRows`, modelled on `LeaveKindPack` LPK:149 (choices, locks, merge, partial rows, own undo per row) | `Shifts` PK:635 (undo removes only what it made) with the LPK table |
| Row or key | The one draft | None | Scheme id; show name, country, currency, "Live" or "Draft" | Month, or payee / band id |
| Snapshot | PY-03: all of `cutoff_rule`, `cutoff_day`, `cutoff_days_before`, `late_inputs` (unused numbers in `hidden`) | The value; OP-16 the company value | Per scheme: `standard_day_basis`, `fixed_standard_days`; or the month | Per month: `cutoff_date`, `pay_date`, `reminder_offset_days`; and which months were made |
| Undo | Save the snapshot with a fresh `revision`; refuse if the draft went live | Save the old value | Save old values with a fresh `stamp`; refuse a row whose scheme was archived | Edited months: `save_month`. Made months: **no service**; add a small `remove_month` in `pb_comp_ben` or refuse undo |
| Refuse or show fixed | No draft, two drafts, has payslips | PY-12: no refusal, tick. OP-16: no payroll manager right | Archived scheme; `can_edit` false; a scheme of another company; AT-06 fixed days not above 0 | Closed month; pay date before closing date (the pack must check; the service does not) |
| Asked later | No scheme for the company (as today) | PY-12: never. OP-16: never (the setting exists from day one) | No scheme for the company; AT-06 also when no scheme uses application records | PY-04: until PY-02 is answered, so the dates can be suggested |
| Ticks | PY-03: "This is a date for your team. It does not lock payroll." | PY-12: "This applies to every company here" when there is more than one. OP-16 "pay": "N people have an account in another name. They will be paid into it." | Live scheme: "This pay scheme is in use. The next pay run will use the new answer." Tax year: the service's own `warning`, then call with `confirmed=True` | "N people on the pay team will get reminder emails" only if reminders are switched on (leave the switch alone) |
| Company | `env.company` | PY-12 is shared by all | Only schemes with `company_id` = the plan's company | `build_year` uses `env.company` |

Details that decide correctness:

- **P1.** Pass only the pack's own keys. Offer all three cut-off rules. `cutoff_days_before` needs its own field; do not reuse `day`. Do not send `payment`.
- **P2.** `pb_save_section` accepts any number of zero or above; the pack should limit PY-12 to 0-100. An old answer "15%" converts to 15 for display.
- **P3 AT-06.** Send only `standard_day_basis` and `fixed_standard_days`. Never switch on `application_data_enabled`, change `payroll_basis` or move `application_effective_from`. Read `stamp` immediately before each save, one scheme at a time, all in one savepoint.
- **P3 tax year.** Never pass `confirmed=True` unless the tick was given on the server; `{'unchanged': True}` is a match, not a save.
- **P4 PY-04.** Suggest dates from the PY-02 and PY-03 rules with `payday_for` (PD), which moves for holidays, then `build_year` for the months and `save_month` for the exact dates. This makes both calendars agree. With two schemes, ask which scheme's dates to show.
- **Money** is shown with the scheme's or band's own currency; never add or compare across rows.

## 4. Traps

### 4.1 Wording that promises too much

| Key | Says | Truth |
|---|---|---|
| PY-03 | "By noon on the 20th … unless Finance accepts an exception" | A day only. Nothing is locked, no time, no exception step |
| PY-04 | "Any holiday that moves a deadline", "who needs a reminder", a manager date and a bank-file date | Two dates and reminder days. No holiday move, no choice of people |
| PY-05 | "Hourly staff receive a payment every two weeks" | Not possible today |
| AT-06 | "A normal day is 7.5 hours" | Days only |
| PY-10 | Joiners and leavers | The scheme's part-month switch does not do this |
| PY-16 | "Can enter bank numbers in the protected banking screen" | No such screen found. The account is typed on Pay out when a file is prepared |
| PY-16 | "The workshop account for weekly wages" | No weekly pay |
| PY-19 | Singapore example | The Statutory create buttons are Vietnam only |
| PY-23, NS-12 | Accounting entries | Switched off, no screen |
| PY-24, PY-25 | "Moves to the next step only after an approved review" | No step-up rule |
| PY-27 | Division budget, Finance check | No screen |
| OP-16 | "May a payment go to another name?" | Payment lists only, not the Vietnamese bank file |

### 4.2 Highest risk

1. **Part-month switch (1.4).** Turning it on from PY-10 would not pay joiners correctly and would stop application-record payroll.
2. **Settings that reach further than one company.** PY-12 and calendar reminders cover the whole database; a new pay band covers every company in its country; scales and rise guides are shared when no company is set.
3. **Live schemes.** Tax year, sources and normal days save straight to a scheme in use, outside the scheme approval gate. The pack's tick is the only stop.
4. **Two pay calendars.** PY-02 says one payday while Pay runs and Home show another or nothing.
5. **Waiting for approval (0.4).** A band or rise-guide pack would fail with a confusing message and lose the request.
6. **More than one draft.** Any pack that creates a scheme breaks PY-02 and PY-03.

### 4.3 Wrong review links (`_manual_link` RV:99-138)

| Keys | Goes to now | Should go to |
|---|---|---|
| PY-06 to 11, 14 to 30 | "Payroll" = New configuration, which starts a **new** scheme | See section 2. PY-14/15 Formula Studio; PY-16/17/18 Bank layouts; PY-19/20 Statutory; PY-21 Fund and tax payments; PY-22 Government filings; PY-24 Pay bands (`pb_pay.action_pb_pay`); PY-25 Pay scales (`pb_pay_scales.action_pb_pay_scales`); PY-28 Configure Templates; PY-30 Loans; PY-11 Past-month re-work; PY-13 Mapping |
| PY-03 | "Pay calendar" (right action, no tab) | Same, with `rules_tab: 'calendar'` as PY-02 has |
| AT-06 | Settings › Overtime rules | Payroll sources of the scheme |
| NS-12, NS-20, OP-16 to 23 | Settings home | OP-16 Bank layouts; OP-17/18/19 Statutory; OP-20 Mapping; OP-21 the scheme's Test step; OP-23 Configure Templates |

`_setting_names` (RV:81) has only PY-02; add a short name per new pack.

### 4.4 The same fact in two places

| Fact | Places |
|---|---|
| Payday and cut-off | Scheme calendar; payroll calendar; the timesheet cut-off (broken read, 1.3) |
| Approved hours | AT-05 switches; scheme `payroll_basis` |
| Back pay | Scheme switch; Past-month re-work |
| Rates | Insurance policies, tax table versions, scheme constants |
| Accounts | Scheme accounts; company posting switch |

### 4.5 Product name, customer names, fixed values

- No visible "Odoo" string was found by a text search of XML, JS and Python in 16 pay modules. Translation files were searched only in `pb_client_setup`.
- Customer names appear only in code comments and manifests of the pay modules, not in screen text found by the search. The questions themselves use generic examples.
- Vietnam defaults: `bp_start` country (BS:~382) and seed inputs (BS:73); payslip second label `label_vi`; the statutory create services. Packs must pass the scheme's own country and never assume a currency.

### 4.6 Smaller points

- Silent changes: month days above 28 become 28; a bad fund due day becomes 15; an unknown scale currency is ignored. The pack must validate first.
- Services answer in different ways: `{'ok': False, 'reason'}` (blueprint), `{'ok': False, 'msg'}` (Formula Studio), `{'error'}` (Statutory), `UserError` (the rest). Turn each into a plain sentence.
- `application_save_sources` compares a stamp, so two rows saved with one stamp will fail on the second.
- PY-05 `split` was stored by old answers; keep it readable.

## 5. Tests to copy

| Need | File |
|---|---|
| Pack round trip, ticks, undo, stale token | `pb_client_setup/tests/test_packs.py`: `pack` :40, `confirm` :48, `change` :52, `round_trip` :56, `scheme` :88 |
| Payday rules, one draft | same file :97 |
| **Scheme gate token** | same file :124-133: `config.with_context(**{SCHEME_APPLY_KEY: SCHEME_APPLY_TOKEN})` stands in for an approved change, then `action_activate` / `action_archive`. Tests only |
| Hidden numbers survive undo | same file :731 |
| A draft scheme fixture | `pb_client_setup/tests/common.py:4` `start_pay_scheme` (a blank Vietnam draft) |
| Old PY-03 and PY-12 answers | `pb_client_setup/tests/test_review.py:331, 362` |
| Company-value packs | `pb_client_setup/tests/test_time_packs.py` |
| Rows per named thing | `pb_client_setup/tests/test_leave_packs.py` |
| Cut-off rules, holidays, limits | `pb_blueprint/tests/test_tax_calendar.py:284-452` |
| Settings on a live scheme, stale revision | `pb_blueprint/tests/test_edit_mode.py:184, 301, 359, 477` |
| Tax year: at once, warning, refusals | `pb_formula_studio/tests/test_wdgap_w2f.py:~64-107` |
| Normal days, stale stamp, rights | `pb_hr_payroll_formula/tests/test_application_payroll_source.py:380-395`; `pb_payrun_wizard/tests/test_application_payroll_wizard.py:92` |
| Pay change alert | `pb_settings/tests/test_settings_inline.py:64`, `test_native_sections.py` |
| Account in another name | `pb_pay_delivery/tests/test_wdgap_s2c_bank_layouts.py`, class `TestS2cBl4OtherName` (default, effect, rights, history) |
| Bands and the route | `pb_pay/tests/test_settings_bands.py:35, 61, 75` |
| Scales; fund payees | `pb_pay_scales/tests/test_wdgap_s8a_scales.py`; `pb_fund_payments/tests/test_fund_payments.py:536, 636` |
| Payroll calendar months | **None found.** `build_year` and `save_month` have no tests; write them |

Every pack needs: an administrator who is not the superuser, a second company left untouched, and a test with two schemes in two currencies.

## 6. Recommended split

| Order | Task | Contents | Risk |
|---|---|---|---|
| 1 | Clean-up | Fix links (4.3); reword (4.1); retire NS-12 into PY-13, OP-17 and OP-19 into PY-20, OP-23 into PY-28; hide PY-23 and NS-20; move AT-06 to `area_pay`; question bank, check scripts, translations | Low |
| 2 | P2 | PY-12, OP-16 | Low |
| 3 | P1 | Shared calendar base, PY-03 pack, PY-02 names its scheme | Low to medium |
| 4 | P3 | `SchemeRows`: PY-19 reworded to "Which month does your tax year start?", then AT-06 | Medium: live schemes |
| 5 | P4 | PY-04 with suggested dates, plus `remove_month` and tests in `pb_comp_ben` | Medium |
| 6 | Screens, translations, browser and phone checks | Reuse the stage 2 to 4 table | Medium |

**Leave out of this stage**

| What | Why |
|---|---|
| PY-06 to PY-11, PY-14, PY-20, PY-22, PY-28, PY-29, OP-18, OP-20 | Pay formulas and mappings. The payroll implementer builds and tests them; a form cannot do this safely |
| PY-01, PY-05 | Creating schemes from a form blocks the calendar answers |
| PY-13, PY-18 | A part-answer would look finished while the real mapping or bank check is still open |
| PY-15, 16, 17, 30, OP-21 | Files, bank details, per-person lists |
| PY-21 | Needs a live scheme, which most clients do not have during set-up |
| PY-24, PY-26 | Need the "waiting for approval" state (0.4) and a company choice on bands |
| PY-25 | A large grid, not a question |
| PY-27 | Needs a screen and a save service first |

Net result: six more questions become guided (PY-03, PY-04, PY-12, OP-16, AT-06, and PY-19 cut down to the tax-year month). PY-02 is already guided.

### Owner decisions

| # | Question | Recommendation |
|---|---|---|
| Q1 | The closing day for pay changes does not lock anything today. Ask it as a date for the team, or wait until payroll can really close? | Ask now and say so plainly |
| Q2 | Pay dates are kept in two places. Should set-up fill the Payroll calendar from the payday answer, so Pay runs and Home show the same date? | Yes |
| Q3 | "Flag a pay change above X%" is one number for all companies on the site. Keep it, with a tick, or give each company its own? | Keep with a tick now; per company later |
| Q4 | An administrator can change tax-year start and normal days on a pay scheme in use. Is a tick enough, or should it go for approval like other scheme changes? | Tick now, as the existing screens allow it without approval |
| Q5 | Clients may ask for two-weekly pay, and Payobook has none. Remove the example and tell them early? | Yes. Treat two-weekly pay as its own project |
| Q6 | Accounting entries are switched off. Hide both questions? | Yes |
| Q7 | Where should a client's own bank account be kept? Today finance types it for each payment file. | Ask only for a nickname; decide later on a safe place to store it |
| Q8 | Pay review limits have no screen. Build one? | Later, outside this stage; keep the question as a note |
| Q9 | Should normal hours a day also be a setting (for example 7.5)? | Not now; remove it from the question |

**For another team (not this stage):** the timesheet cut-off lookup (1.3) and the misleading part-month text (1.4).

## 7. Not verified

- Nothing was run: no server, no tests, no screens opened.
- Whether closing a payroll calendar month blocks anything. No blocking code was seen, although the month's history then says "This month is closed to changes." (PCAL:108).
- Whether an already checked pay run must be checked again after an AT-06 change (inferred from the stamp).
- Whether the scheme back-pay switch and Past-month re-work can pay the same change twice.
- The pay run steps for who prepares, locks and reopens (`pb_payruns`): only method names were read. No client question asks about them directly.
- `spreadsheet_columns.py`, `api_transformation_rule.py`, the government filing screens and the full `pb_retro` flow were not read in depth. "No setting found" for OP-23 rests on a search.
- "No protected banking screen" and "no screen" for posting, payslip password and pay review limits rest on searches of actions, views and JS.
- Whether the `bands` route has steps on any live site.
- Rights of a real client administrator for payroll configuration, payroll manager and compensation head: the pack must check, and a new company may lack them.
- The three languages of every question; only English was read.
