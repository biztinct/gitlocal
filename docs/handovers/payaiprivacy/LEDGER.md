# PAYAIPRIVACY — findings ledger

Engineering record. One row per gap. "Fixed" means fixed in this change and covered by a test in
`pb_payroll_ai_insights/tests/test_payaiprivacy.py` (T1…T13, T10b) or
`pb_payai_actions/tests/test_payaiprivacy.py` (A1…A3). Gaps that change what PayAI answers, or sit outside PayAI, go to the owner as choices and are
NOT touched here (see "C and D").

## A. Fixed in this change (who can read or change what)

| # | Gap (before) | Fix | Test |
|---|---|---|---|
| P1 | `payroll.ai.message` had no record rule: any PayAI user read every message by id or search | global rule `rule_payai_message_owner` | T1 |
| P2 | PayAI Manager rule `[(1,'=',1)]` on conversations (noupdate): managers read and wrote every chat | global rule `rule_payai_conversation_owner` (a global rule is AND-ed, so the old group rule can stay) | T2 |
| P3 | `user_id` could be set on create/write of a conversation, dashboard or consent row: plant a record in a colleague's account, or hand yours over | `create`/`write` guards (superuser only) | T2, T5, T10 |
| P4 | `get_or_create_session(user_id=…)` opened anyone's chat; `rpc_send_message` / `rpc_get_history` / `rpc_clear_history` took any session id | foreign `user_id` ignored; `_session_or_own`; `_check_owner` | T3 |
| P5 | `add_message`, `load_redaction_map`, `store_redaction_map`, `add_widget_from_chat`, `run_anomaly_detection`, `get_provider`, `get_provider_config_dict` callable from the browser | `@api.private` (+ owner check) | T4 |
| P6 | widgets had no rule; dashboards readable when `is_shared` (never offered on screen); widget ids from the browser not checked | global rules `rule_payai_dashboard_owner`, `rule_payai_widget_owner`; `_own_widget`; no moving a widget or message to another parent | T5 |
| P7 | alerts (`payroll.ai.pulse`) readable and editable by every PayAI user (= every staff member on five sites); gate `has_access('read')` was true for all | ACL rows only for payroll manager / payroll officer / demo role; `_may_read_alerts`; `_put_away`; menu groups | T6 |
| P8 | alerts without a company passed the company rule for everyone | rule domain `[('company_id','in',company_ids)]`; company filter in `rpc_get_active_alerts` | T6 |
| P9 | alert summaries for every company were sent with one company's AI connection | one call per company with the connection that company's own chat would use; a company whose own connection is switched off gets no summary; company-less alerts skipped. A company with NO connection of its own still uses the shared one (open owner decision) | T7 |
| P10 | provider key readable by PayAI managers; no company rule on `payroll.ai.config`; an admin could switch or test another company's connection | `groups=` on `api_key`; global rule `rule_payai_config_company`; `_settings_own` | T8 |
| P11 | service models (`payroll.ai.engine`, `payroll.data.query`, `payroll.chart.schema`) writable by users | ACL read-only | T9 |
| P12 | consent rows could be created for another person | guards | T10 |
| P13 | generated report rows (`payroll.ai.report.wizard`, transient) and their PDF readable by any PayAI user; the platform puts no creator limit on transient rows (proved: T10b failed before the rule existed) | global rule `rule_payai_report_owner` | T10b |
| P14 | `process_message` did not check the PayAI role; `_conversation(context)` trusted a session id from the browser | role check; owner check | T11 |
| P15 | `payroll.data.query` searches had no company filter (payslips of every company on the site were reachable through a question) | `_reach()` on every search | T12 |
| P16 | `payroll.data.query` ignored the "who sees what" limit (`pb.group.visibility`) | `_reach()` narrows companies and departments; a division-limited person gets nothing from a search that cannot be narrowed by department | T13 |
| P17 | PayAI Manager read every `payai.task` (card, params, one-time key) | manager rule and ACL row removed; own rule only | A1 |
| P18 | Audit console PayAI source and its counter were not limited to the ticked companies | company condition | A2 |
| P19 | `hr.formula.config` `schemes_for_employee`, `component_rule_codes`, `component_scope_for_employee` (sudo inside) callable from the browser | `@api.private` | A3 |
| P20 | `payai.desk.case` readable directly by administrators (rule + ACL) | both removed; `rpc_case` reads under sudo after its own check | `pb_payai_desk/tests/test_desk_case.py` |

Removed records (`rule_payai_task_manager`, `access_payai_task_manager`,
`rule_payai_desk_case_system`, `access_payai_desk_case_system`, `access_payroll_ai_pulse_user`,
`access_payroll_ai_pulse_manager`) were all updatable (`noupdate = false`), so an upgrade deletes
them. Checked on the local database after `-u`: gone.

## B. Behaviour changes the owner must hear before release

1. PayAI Managers no longer read other people's chats ("Chat History" shows their own only).
2. Payroll alerts are for payroll managers and payroll officers only. Old alerts without a company:
   on a database with one active company the upgrade files them under it (they stay on the list);
   on a database with several (payobook: 73) the upgrade closes them.
3. A payroll manager no longer reads other people's PayAI requests from the table; the Audit console
   still lists them, by ticked company. An Audit export file is its maker's only.
4. An administrator changes the AI connection of the company they are working in only. A company
   that runs on a connection shared from another company cannot pause it itself; the screen says so.
5. PayAI commands, go-ahead buttons and voice ask for the PayAI role (24 of payobook's 215 internal
   logins do not hold it; the chat screen already refused them).
6. A pay run of a company the person does not work in no longer opens by its number, and PayAI's
   pay-run commands offer only the runs of the person's companies.

## C and D. Open items (not in this repository)

Gaps that change what PayAI answers (owner choices) and gaps found outside PayAI are NOT listed
here: this repository is public, and a list of open gaps is a map for misuse. The orchestrator
keeps them in its private project notes and puts them to the owner directly. Counts only: 6
answer-changing choices; 1 critical, 5 high and several medium or low items outside PayAI, all
confirmed by independent reviewers.

## E. Independent attack on the fix

### Round 1 (workflow `payai-privacy-attack`, 5 attackers + 5 refuters, new agents, Opus high)

41 findings, 40 confirmed by the second reviewer, 1 refuted (demo users and the alerts menu: the
whole PayAI menu tree is pruned for them by the product shell, nothing lost). Many were the same
point seen from several lenses. What was done with each:

| # | Finding | Kind | Done |
|---|---|---|---|
| R1 | the PayAI role check sat only in the base `process_message`; the `pb_payai_actions` override runs the command path first, and confirm / progress / undo / cancel never asked | bypass | `_check_payai_role()` on the engine, called first in both `process_message` methods, in `_payai_call`, and in `rpc_transcribe_voice`; `rpc_voice_status` draws no microphone without the role. Tests T11, A4 |
| R2 | `_is_owner` read the owner as the caller: on a cold cache a foreign id raised an access error naming the record (and told real ids from made-up ones). The test passed on a warm cache | regression | owner read under sudo; `_own_session`, `rpc_register_doors`, `action_clear` use `_is_owner`; T3 now clears the cache before every foreign call |
| R3 | payroll alerts ignored "Who sees what" | missed | `rule_payai_pulse_company` follows `user.pb_vis_kind` (company or country limit: those companies; division limit: none). Test T6c |
| R4 | alert summaries of a company with its own connection switched off went out on another company's account | missed | such a company gets no summary. Test T7. The no-connection-at-all case is an open owner decision |
| R5 | a PayAI administrator could save a connection in their company and then move it into another (the rule is asked before a write) | bypass | `write` guard on `company_id`. Test T8 |
| R6 | PayAI pay-run commands: when the company look-up failed every run was shown (reachable by an honest single-company manager whenever a month held a run whose scheme belongs to a company they had not ticked); "Who sees what" ignored; a run was placed by one company of its payslips only | missed, high | `pb_payruns._run_companies` reads the scheme's company under sudo; `resolve._visible_runs` fails closed, narrows by `reach(ctx)`, drops runs whose readable payslips reach outside the list; `resolve_person` narrows the same way. Test A5 |
| R7 | settings panel still drew Disable / Test for another company's connection (now always refused); settings card "In use" went blank for a company on a shared connection | regression | `manageable` flag and a plain sentence instead of the buttons; the card reads `get_active_config()` after `check_access('read')`. Test T8 |
| R8 | payslips with no company counted for every company | missed | `_reach(owner_path=…)`: such a payslip counts for the employee's company only. Test T14. Live: no such payslips on any of the six databases |
| R9 | individual-salary answer looked up the contract with no company term | missed | contract of the person's own company |
| R10 | Audit console export files (temporary records) readable by every payroll manager | missed | global rule `rule_pb_audit_export_owner` (new updatable file). Test in `pb_audit/tests/test_audit_export_owner.py` |
| R11 | a request about a person was filed under the top-bar company, so the Audit console's company filter showed it to the wrong managers | missed | `runner._file_by_person` files it under the person's company. Test A6 |
| R12 | a report silently left out the ticked alerts section | regression | a refused section with one plain sentence. Test T10c |
| R13 | the data-question path returned the provider's raw error text and saved it in the chat | missed | provider failure is re-raised to the generic sentence; nothing of the provider is shown or saved |
| R14 | old alerts with no company vanish and stay open for ever; the comment claimed they had been raised again | upgrade | `migrations/19.0.3.19.0/post-migrate.py`: one active company → filed under it (five live sites); several → closed (payobook: 73, and its nightly scan is switched off there). Comment corrected |
| R15 | older tests asserting the old behaviour (onechat 1_14c, p0_gates pulse, egress 02c, desk sudo count, desk settings) | test | updated; egress 02c now pins `_summarise` and that the outer method sends nothing itself |
| R16 | new tests that proved too little (T7, T11, T12 lines, T13 skip, no division case, no officer / no-company alert case) | test | T6b, T6c, T7, T11, T12 (`_lines_stay_in_the_company`), T13, T13b, T14 |
| R17 | ten new sentences had no Vietnamese line | missed | twelve entries added to `vi_VN.po`, read back with `PoFileReader` |

Further same-family items outside this change were added to the private open list.

Live facts used (read-only, 29 Dec): 24 of payobook's 215 internal logins do not hold the PayAI
role (they could reach the command path by calling the server directly; the chat screen already
refused them); no "Who sees what" limit exists on any of the six databases yet; no pay run with
payslips in two companies; five of six databases have one active company.

### Round 2 (workflow `payai-privacy-attack-2`, 5 attackers + 5 refuters, new agents, Opus high)

26 findings, 25 confirmed, 1 refuted (debug-mode refusal text: the platform's, not this change's).
None reopened a round-1 repair for another person's data; the confirmed ones were completions,
honest-user regressions, and tests.

| # | Finding | Done |
|---|---|---|
| S1 | the report generator still printed and saved the provider's raw error text (R13 covered the chat only) | fixed sentence, exception logged. Test T11b |
| S2 | R11 filed a request by its person only when every later detail resolved | filed as soon as the person is known (inside the loop). The wiring through `runner.run` is read, not covered by a test; `_file_by_person` itself is (A6) |
| S3 | R4: a company whose PayAI connection is off but whose document reader is on still had summaries sent; the never-set-up starter row counted as "switched off" | the company's own SET-UP PayAI connections decide first. Test T7 (both cases) |
| S4 | the sudo read in `_run_companies` removed the accidental refusal that kept another company's run screen closed by id | `get_run_screen` refuses a run of a company the person does not work in. Test A5 |
| S5 | `_visible_runs` read payslips as the person (useless for roles with few payslip rights; hid every run from roles with none) and hid every run from a division-limited person, including the one they prepared | payslips read as the server (ids only); a division-limited person keeps the runs whose payslips are all for their departments. Test A5 |
| S6 | a division-limited payroll manager got a report with the alerts section silently missing | `_may_read_alerts` is False for a division limit, so the section says why |
| S7 | settings panel told an administrator on a shared connection to do what the server now refuses | two sentences reworded; the help line shows only when every row is manageable |
| S8 | T12 failed on the patched code (the lines helper added a month of payslips); T7 depended on leftover alerts; microphone assertions passed on unpatched code; R6 / R13 / R14 had no test | T12b split out; T7 starts clean; `switch_on` asserted with a positive control; T11b, T11c (upgrade step, run twice, one company and several), A5 (scheme of another company, a role with few payslip rights) |
| S9 | the stand-alone command-path suite (`tests/offline`) could not import since 5 Dec (missing `ConcurrencyError` in its stub) and its fakes lacked the new role and owner methods | stub and fakes updated: 53 tests run, 1 failure that is also on unpatched main (`test_1_19_contract`, a content check in other modules) |
| S10 | the ledger listed open gaps in a public repository | removed (see "C and D") |

Not covered by a test, read only: the settings card (`pb_settings` step facts), the wiring of S2.
Recorded as open (private list): the Learn composer and Explorer "Ask" do not ask for the PayAI
role; "run payroll" and filing preparation ignore "Who sees what" (as the Payroll screens do); the
"can prepare" switch is judged on the top-bar company.
