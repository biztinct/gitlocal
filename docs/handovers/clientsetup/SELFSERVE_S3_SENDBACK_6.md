# SELFSERVE S3 — send-back 6 (task 2: keep the draft OUT of the live pay tables)

Independent review of snapshot `e63e5f327` (send-back 5 + task 2): the page fixes are done
server-side (M1–M5, W3, W4 confirmed; none browser-only), the draft logic is sensible on
invented cases (typed gross from 12 people → basic + allowance; flat 10 % tax → 12 of 12 rows;
hand-typed bonus → no suggestion; two months with different formulas → newest wins, older
flagged). **Verdict: NOT READY**, for one structural reason and a few plain faults. My design in
the handover caused the structural one; this file replaces that part of the handover.

Standing rules unchanged (no "Odoo" in anything a user sees, very easy English, no customer
names, nothing to any AI service, do not touch `models/client_apply.py`, `models/access.py`,
`controllers/confirmation.py` or their tests, no commit, no push). Version stays 19.0.21.0.0.
Report under "Send-back 6".

## A. The structural change: no pay-engine records before sign-off

Task 2 stores the draft as a real `hr.formula.config` (flag `cs_pay_private`) with rules and
rate tables, protected by eight GLOBAL record rules and a constraint. The review then found the
draft leaking into places that search `hr.formula.config` without a state filter, and the flag
itself breaking an existing feature:

- `cs_pay_private` is `copy=True, groups='base.group_system'`; core `copy_data` reads every
  copyable field as the current user, so "clone / create branch / variant" of ANY live scheme by
  a formula manager who is not a system administrator raises AccessError
  (`pb_formula_studio.py` about lines 3837, 4169, 4342).
- `pb_hr_fullandfinal/wizards/full_and_final_wizard.py` about line 37 defaults a final
  settlement to the most recently written scheme whatever its state: a fresh draft.
- Import wizards (`pb_import_wizard.py` about line 66, `pb_import_advanced/
  multisheet_wizard.py` about line 21) and the import batch (`payroll_import_batch.py` about
  line 4068) offer and evaluate it; Formula Studio's list, board and "no active scheme"
  fallback (about lines 180, 224, 3772) show it; `explain_formula_ai` / `ai_propose` would send
  its formulas and component names to the AI service; records desk, pay review scopes,
  government forms, time-pay, group counts and field-mapping repair find it under sudo.
- Drafts outlive their file and their plan (orphan schemes), and "Archive" is blocked by the
  constraint.

We will not chase each consumer. **New rule: until a person signs the scheme off (task 4),
nothing about the draft exists in any pay-engine table** (`hr.formula.config`, rules, rule
versions, milestones, rate tables, brackets, notes, rule sources, scheme map, blueprint,
payslips, pay runs, import batches).

A1. Remove from this branch: the field `cs_pay_private`, `_check_pay_draft_state`, all eight
record rules added to `security/access.xml`, the `_convert_excel_to_python` override's private
branch if it only served the flag, and every other change to a pay-engine model. After this
send-back `git diff` must show NO `_inherit` of a pay-engine model in `pb_client_setup`, and
no record rule on one. Keep `depends` only for what is still imported (say which and why; drop
`pb_scheme_map` / `pb_blueprint` if unused).

A2. The draft lives only in `pb.cs.pay.draft` (private, no access grants, as now): its
`account` already holds source columns by month, pay roles, rules and evidence. Store the draft
rules there as data (the same structure you would hand to the engine: code, name, kind, formula
in the engine's language, constants, brackets, order, inputs). The reviewer's page ("check
suggested rules, accept, change pay roles") keeps working from this data. "Build again",
"second draft", removing a file and deleting the plan now only touch `pb.cs.pay.draft` rows:
removing a pay file clears or rebuilds drafts built from it; deleting the plan deletes them
(cascade); no orphan is possible.

A3. When the engine is needed (to check that a draft rule converts, and for the replay of task
3): build the engine records from the draft data **inside a savepoint that is always rolled
back** — a context manager, e.g. `with draft._engine_scheme() as config:` that creates the
`hr.formula.config`, rules and tables, yields, and ALWAYS rolls the savepoint back (also on
success and on exceptions), then invalidates the ORM cache. Nothing may be committed inside it:
no `cr.commit()`, no separate cursor, no mail, no cron trigger, no bus message, no attachment,
no `ir.sequence` with `no_gap` side effects that matter. Prove it with a test that counts rows
in every pay-engine table before and after a build + convert check (equal), and one that
raises inside the block (equal). For task 2, use it only for the conversion check ("this rule
can be expressed in the engine"); the replay is task 3.

A4. Sign-off (task 4, not now) will be the one moment a real scheme is created: an ordinary
scheme in state draft, in the plan's company, made by an administrator or Payroll Manager
pressing a clearly named button, visible in the normal scheme screens, activated only through
the normal screens and gates. Do not build it now; write down in the report what the method
will need.

## B. Plain faults

B1. **One person's pay becomes a "same for everyone" rule.** With one matched row, basic 5137
becomes a constant 5137 shown as "Same amount for everyone"; two people on equal pay do the
same; a test even expects it (`constant_value == 12347`). That is overconfident and it would
store a personal amount as a scheme rule. A constant is proposed only when at least 10 matched
people in a month share it AND it is not a pay amount column that varies elsewhere (other
months); below that the column stays an input ("typed for each person") with a plain note
("Only 2 people in this file: too few to tell if this amount is the same for everyone.").
Apply the same minimum to every suggestion type; show the evidence as "12 of 12 people, 2
months". Fix the test.

B2. **A person's pay still reaches the page through a warning** (`pay_reader.py` about line
2046): "biggest gap is on row 6, 8,650 against 7,416" — that is one person's net pay. Warnings
and notes carry the row, the column and a count or a TOTAL difference, never a person's amount.
Grep every warning/note text in the reader and the page payload for per-row amounts and fix
them all; add a test that feeds a file with a per-row gap and asserts no per-row amount appears
in `warnings`, `review` or the page payload.

B3. **Final settlement default picks any newest scheme** (pre-existing, but sign-off will
create draft schemes): `pb_hr_fullandfinal/wizards/full_and_final_wizard.py` about line 37 —
require `state = 'active'` in that default lookup, and have `_compute_from_config` refuse a
scheme that is not active with a plain message. Bump that module's version (patch level) and
add a test. This is the only change outside `pb_client_setup`.

B4. The database tests of send-back 5 and task 2 have not been run by you; I am running them
and will add failures below.

## C. Tests to add

1. After "Build draft": zero new rows in every pay-engine table (A3), and a formula manager who
   is not a system administrator can still clone, branch and make a variant of an ordinary
   scheme (this guards against the flag ever coming back).
2. Removing the pay file and deleting the plan leave no draft row and no attachment.
3. B1, B2, B3 as described.

## Test results of this snapshot (run by me)

Snapshot `e63e5f327`, local database upgraded from the released stage 2: **204 tests, 0 failures, 0
errors** (`TestPayRead` 21 tests, `TestStartPack`, `TestSetupPlan`, `TestMenuAccess`,
`TestStartFill`, `TestReview`); the upgrade itself has no error. So every fault in this file
is one the tests do not cover yet: add the tests named in C, and after A1–A3 make sure the 21
`TestPayRead` tests still describe what is true (those that expect a private
`hr.formula.config` must be rewritten to the new rule, not deleted without a replacement).
Not run by anyone: the asset build in a browser and a browser walk of this snapshot (I will walk
the next one).
