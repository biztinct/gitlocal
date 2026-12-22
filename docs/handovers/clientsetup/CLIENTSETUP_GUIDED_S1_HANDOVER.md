# CLIENTSETUP GUIDED, stage 1 — handover

Written 22 December 2026 by the orchestrator (Claude Fable) for Codex workers.
Module: `pb_client_setup` (plus small, named touches in the modules that own each setting).
Base: `origin/19.1` at `4b684fbcb`. Work only in this worktree. Branch `clientsetup-guided`.

Read first, in this order:
1. This file.
2. `docs/design/client-setup-guided-poc.html` — the owner-approved mock-up. It is the reference for
   layout, order of steps and every word on screen. Open the file and read its `Q` array, `STEER`
   map, `question()`, `summary()`, `confirmedCard()`, `adminHome()` and `adminItem()`.
3. `docs/handovers/clientsetup/CLIENTSETUP_LEDGER.md` — rulings and traps CS1–CS37. Append new
   traps as CS38+ while you work.
4. `docs/handovers/clientsetup/CLIENTSETUP_FACTS.md` — verified plumbing.

You do NOT commit, push, deploy, start other agents, or touch any server. The orchestrator commits
after checks. Do not run anything against a live database. Never put passwords or customer data in
code, tests, fixtures or reports. The repository is public.

---

## 1. Goal

Today the client's question screen is a form, a PayAI box and a follow-up card at once, the choices
are hand-written in Python, and some choices cannot be saved (payday "5th of the next month" is
offered and marked "Usual", yet only "last working day" can apply).

Owner rulings, 22 December 2026 (binding, they supersede R5 "Something else with free input" for
pack questions):

- G1. The question AND its choices come from the real setting, reworded in very easy English.
  An answer is always a value the setting can hold.
- G2. One question at a time. One primary button, labelled **Submit**. Never "Check my answer".
- G3. If an answer is incomplete, PayAI asks ONE follow-up for the missing part only. If an answer
  is vague, PayAI shows the client's words back and offers the setting's own choices. PayAI never
  guesses and never forces an answer into the nearest choice. "None of these fit" sends the
  client's exact words to our team as a request (existing to-do), and changes nothing.
- G4. Nothing reaches a setting until the client has pressed **Yes, that's right** on a plain-word
  summary AND the platform administrator has pressed **Confirm and save to settings**.
  **Every answer waits as a draft. No setting is saved on the client's confirmation alone.**
- G5. The administrator sees the draft against the setting as it is now (before / after), can try
  an example, saves, sees it read back from the real setting, and can undo.
- G6. The design is for the whole onboarding. Stage 1 builds the shared machinery and four
  questions end to end. Later stages move the other connected questions onto it, so nothing in the
  shared machinery may be specific to these four.

Stage 1 questions:

| Pack | Question (bank key) | Real setting and screen path shown to people |
|---|---|---|
| payday | PY-02 "When do people get paid?" | Payroll › Set up pay › Calendar |
| shifts | WF-01 "Which shifts do you run?" | Workforce › Settings › Workforce setup › Shifts |
| late | WF-07 "What happens when someone is late?" | Workforce › Settings › Workforce setup › Late and overtime rules |
| leave_approval | AP-27 (process_key `leave`) | Workforce › Settings › Leave set-up › Who approves |

Every other question keeps today's screen and behaviour. Do not change them.

Done means: checks in section 8 pass; the four questions work client → draft → administrator →
saved → read back → undo; no other question changed.

---

## 2. Verified facts — do not work these out again

Line numbers are from `ebf47e098`; no commit has touched these modules since. CS = pb_client_setup,
LS = pb_leave_setup.

Client screen
- Editors per `shape` in `CS/views/answers.xml:156-184`; proposal cards `:198-214`; "Check with
  PayAI" block `:216-228`; page script `CS/static/src/answers_page.js`; controller
  `CS/controllers/answers.py`.
- Follow-up today = a `pb.cs.line` of kind `ask` (`CS/models/reading.py:411-422`); reply = one
  `clarification` text field on the answer (`CS/models/answers.py:22-23, :126-131`). No thread.
- Single-question PayAI read lives in `CS/models/reading.py`; output items carry
  `kind (set|draft|ask|todo), target, payload` (`:63-65`), cleaned by `_clean_answer` (`:380-398`).
  Numbers must appear in the quote (`:392-396`, CS29). Daily cap 20 reads and a failed try counts
  (`:111-115, :291`).
- With no AI connection the button only echoes text (`answers_page.js:300-309`).

Choices today
- Hand-written in `CS/models/question_editor.py:8-37` (CHOICES for 12 keys; all other choice
  questions get Yes / No); late outcomes `LATE :23`; approver kinds `APPROVERS :26`.

Review and apply
- `CS/models/review.py`: only `base.group_system` may change, analyst may view (`:38-51`); blocked
  once live (`:48-49`); row kinds `:231-246`; decisions `:24-25`; stale token check `:269-270`;
  each row applies in its own savepoint (`:277-285, :317-353`); "before" exists only for a few keys
  (`:147-150`); no undo anywhere. Front end `CS/static/src/review.js`, `review.xml`.
- Adapters and the key → adapter table: `CS/models/setting_adapters.py:973-1001`.
  `adapter_key` on the question is stored but never read (`CS/models/plan.py:36`).

Payday
- Real setting: `pb.formula.blueprint.calendar_json` keys `payday_rule`, `payday_day`. Allowed
  rules `second_last_working`, `last_working`, `fixed` (`payday.py:17` in the pay module). Screen
  labels (`calendar_tab.js:107-112`): "Second last working day", "Last working day", "A fixed day
  of the month" + "Which day" 1–31.
- Saves through `bp_calendar_save` (`blueprint_calendar.py:300-370`) and only on a single DRAFT
  pay scheme. CS25: require exactly one draft; never pick the first of several.
- Today's Payday adapter (`setting_adapters.py:558`) can only apply "last working day"
  (`:587, :593`).

Shifts
- Adapter Shifts → `pb.workforce.setup.save_shift` (`setup.py:333`). Model `hr.shift.template`
  (`pb_hr_workforce/models/shift_template.py:8-50`): `name`, `code` (unique per company),
  `start_hour`, `end_hour`, `break_duration` (hours), `is_overnight`, `shift_type`.
- The question's prefilled Day / Night rows are hard-coded in `CS/controllers/answers.py`, not
  read from the company.

Lateness
- Real: `pb.workforce.setup.save_rules` (`rules.py:504`),
  `late: {worker|manager: [{from, to, hours, pay_late_minutes}]}`. Screen wording: "Between X and Y
  minutes late, take off Z hours." / "N minutes late or more, take off"; checkbox "Pay the missed
  minutes; keep the late-arrival record". Hours: any 0–24 in quarter hours; `from` ≥ 1
  (`setup_studio.xml ~:720-755`, `step_rules.js:126-132`).
- The question's outcome "The attendance bonus is lost for that day" is rejected at apply
  (`setting_adapters.py:381`).

Leave approvals
- Company switch `pb_lp_adopted` = "Use approval paths" (`LS leave_path.py:1035-1037`). Per
  company, not per leave kind. Before it is on, paths do not run.
- When on: the generic Approval adapter refuses leave with "This route is set from Leave set-up."
  (`setting_adapters.py:673`). **No CS adapter writes leave paths today.**
- When off: the Approval adapter (`setting_adapters.py:622-686`) replaces ALL steps of the
  company's single unscoped route and cannot limit to one leave kind. Relative roles `manager` and
  `manager2` are supported (`:636-637`).
- Leave paths (`LS leave_path.py`): up to 6 ordered steps (`:57`); kinds (`:78-88`) "Their
  manager", "Their manager's manager", "Department head", "The HR team", "The payroll team", "A
  named person", "Somebody's responsibility", "Several named people"; ready-made paths (`:59-64`)
  "Manager only", "Manager, then HR", "HR only", "No approval" (cannot be edited, `:337-348`);
  per leave kind via `pb.leave.path.use`, one main path plus exceptions per grouping
  (`:837-913`, resolution `:922-944`); missing or duplicate relative approver → step skipped
  (`:413-425`), HR added for a missing approver (`leave_path_adapter.py:75-124`); "longer than N
  days adds HR" is company-wide (`:1038-1043`).
- "Try an example" service already exists on Leave set-up (`leave_set_up.py:1250-1277`; kind,
  person, days, date; saves nothing). Reuse it.
- The Leave set-up screen opens on a step via context `pb_ls_step` or `?step=`
  (`leave_set_up.js:139-144`; `pb_guided_studio/static/src/js/guided_studio.js:18-28`).

If any fact above turns out wrong in the code, stop that part, follow the code, and say so in your
report.

---

## 3. Design

### 3.1 Question packs (shared machinery, Task 1)

Add a pack layer in `pb_client_setup` (new file `models/packs.py`, registered beside the adapters).
A pack is the single place that connects one question to one real setting. Contract — every pack
implements all of these, and the screens call ONLY these (no pack-specific code in controllers,
templates or scripts beyond a generic renderer per control type):

| Method | Returns |
|---|---|
| `screen(company)` | Plain path words (table in section 1) and the action/context to open the real settings screen on the right step. |
| `blocked(company, payload=None)` | `False`, or a plain-English reason why this cannot be saved now, plus what the administrator should do. |
| `choices(company)` | The allowed values **read from the owning module at run time** (selection lists, module constants, company records such as leave kinds and existing shifts), each with a friendly label. Import the owning module's list; never copy values into this module. Friendly labels may live in the pack, keyed by the real value; a real value with no friendly label must still appear, using the owning screen's own label. |
| `current(company)` | The setting as it is now, in the same payload shape an answer uses; or `None` with a reason when it cannot be read reliably (CS37). |
| `steps(payload)` | The ordered follow-ups for this pack. Given a partial payload, `next_step` returns the first unanswered one: `{id, question, control, choices, hint}` or nothing when complete. Deterministic; no AI. |
| `clean(payload)` | The normalised payload, or an error naming the first missing or invalid part. Strict: any value not in `choices()` is rejected. |
| `lines(payload, company)` | The value in plain words, as ordered `(label, text)` rows. Used for "Is this right?", Before and After. Same function for all three so they always compare like with like. |
| `apply(payload, company)` | Saves through the owning module's own save service, the same one its settings screen uses. Never writes fields directly. |
| `example(payload, company, inputs)` | "Try an example": a worked result in plain words. Saves nothing. |
| `warnings(payload, company)` | Things the administrator should know before saving, counted from real records (for example how many people have no manager). |

Rules for the machinery:
- Map question → pack through the question's existing `adapter_key` field (it is already stored and
  unused), so later stages add packs by data, not by editing a second list.
- The answer stores the pack payload in the existing answer value storage. Reuse existing models
  and states wherever one fits; do not build a parallel review system. Add fields only where
  nothing fits, and say which in the report.
- `equal(a, b)` on normalised payloads decides "Already set this way", read-back and undo safety.
- Apply flow (administrator only, existing permission and existing "not after go-live" rule):
  1. re-check token/revision (existing), `blocked`, `clean`;
  2. snapshot `before = current()`;
  3. `apply`; 4. read back `current()` and compare with the payload. If different, roll back the
  savepoint and report the difference in plain words;
  5. store `before` and the saved payload on the decision.
- Undo: allowed only for the platform administrator, only before go-live, and only while
  `current()` still equals what was saved. Then `apply(before)` and read back. Otherwise refuse
  with: "This setting has been changed since. Open it in settings to change it." If `before` was
  unreadable, there is no undo and the screen says so before saving.
- A pack question never uses the old editors, the old CHOICES entry, or free text as a final
  answer. Remove the PY-02 entry from CHOICES and the late outcome that cannot be applied.
- Excel import (existing): a pack question's imported answer must pass `clean`, otherwise it stays
  unanswered with the existing "needs review" behaviour. Do not extend the workbook in stage 1.

### 3.2 The four packs (Task 1)

**payday** — payload `{rule, day}`. Choices = the three real rules, read from the pay module.
`day` 1–31 only when rule is fixed; when day > 28 add the line "In shorter months, pay is on the
last day." only if that is what the pay module really does — check, and otherwise use its real
behaviour. `blocked` when the company does not have exactly one draft pay scheme (CS25), with the
reason in plain words. Rewrite the Payday adapter path so all three rules save. Example: the next
three pay dates, from the pay module's own date logic. PY-03 is untouched.

**shifts** — payload `{rows: [{name, start, end, break_minutes}]}`. `current` reads the company's
real shifts (remove the hard-coded prefill; an empty company starts with one empty row). Apply:
match an existing shift by name, case-insensitive and trimmed → update; else create. Never delete
or archive a shift that is not in the answer, and say so in `lines`: "Shifts you did not list stay
as they are." Overnight is worked out (end earlier than start) and shown as "ends the next day".
Validate: name needed, times valid, break shorter than the shift, no duplicate names. Example:
paid hours per shift.

**late** — payload `{mode: 'none'|'bands', groups: {<group>: [{from, to, hours, pay_late_minutes}]}}`
using the real groups of the setting (`worker`, `manager`, or one answer for everyone copied to
both — keep the existing "Everyone" convenience). Hours any quarter hour 0–24, `from` ≥ 1, bands
must not overlap, last band may be open-ended. Steps: first "Is any time taken off their pay when
someone is late?" (No → mode none), then the bands. Example: "Someone arrives N minutes late" →
hours taken off, computed by the workforce module's own rule code if it exposes one, otherwise by
the same band lookup with a test proving they agree.

**leave_approval** — payload
`{scope: 'all' | [leave kind ids], steps: [{kind}], long_days: int|False}`.
- Step kinds offered in stage 1: their manager, their manager's manager, department head, the HR
  team, the payroll team — read from the leave path kinds list, filtered to these five. 0 steps =
  "No approval" (must be chosen explicitly). At most what the leave path allows.
- Leave kinds in `scope` come from the company's own active leave kinds.
- First step offers the ready-made paths plus "Two levels" / "Something else" which opens the
  ordered step builder, exactly as the mock-up.
- `long_days`: "HR also checks leave longer than N days". This rule is company-wide in the
  product. When scope is not `all`, the summary line must say "for every kind of leave".
- Apply when the company uses approval paths (`pb_lp_adopted`): through Leave set-up's own save
  methods, use the matching ready-made path if the steps equal one, else find a path with exactly
  these steps or create one named from its steps; make it the MAIN path for each leave kind in
  scope. Do not touch exceptions for groupings or leave kinds outside the scope. Set the long-leave
  rule only if `long_days` was answered.
- When the company does NOT use approval paths: if the answer is expressible on the company route
  (scope `all`, steps only manager / manager's manager, no `long_days`), save through the existing
  Approval adapter. Otherwise `blocked`: "This needs approval paths. Turn on Use approval paths in
  Leave set-up › Who approves, then come back." **Never turn approval paths on from onboarding.**
- `current`: read the same way (paths when adopted, the company route when not); `None` with a
  reason when leave kinds in scope currently differ from each other in a way one payload cannot
  hold — then Before shows one line per leave kind and there is no undo.
- `warnings`: number of active employees with no manager, with no manager's manager, or with no
  department head, only for kinds the answer uses, with what the product will do (step skipped,
  HR asked instead) in plain words.
- Example: reuse Leave set-up's "Try an example" with a real employee picked by the
  administrator; it must be able to run against the DRAFT steps without saving. If the service
  cannot take unsaved steps, add an optional argument to it in `pb_leave_setup` (smallest change,
  covered by a test) rather than copying its logic.

### 3.3 Client screen (Task 2)

For a pack question the page shows the mock-up's client layout inside the existing guided shell:
left rail unchanged; centre = the question; right = help and "Your answers so far".

- Centre: question as the heading, one lead sentence, then the control for the current step
  (generic renderers: pick one / pick several / rows / ordered steps / number). Under it a single
  text box "Or tell us in your own words". One primary button **Submit**. Secondary: "Someone
  else knows", "Not relevant to us" (existing behaviour, kept), "Previous question".
- A typed answer goes to the existing single-question PayAI read with the pack's steps and allowed
  values in the prompt. The reply is used ONLY if it passes `clean` for the parts it fills; every
  existing guard stays (quote word for word, numbers must be in the client's words, CS29). Parts it
  could not fill become the next follow-up. If nothing usable comes back, or there is no AI
  connection, or the read fails, show the steering follow-up: label "One more thing", the line
  `You said “<their words>”. Pick the closest one.`, and the choices of the first unanswered step,
  plus **None of these fit**. A failed read must not count against the daily limit.
- Follow-ups appear one at a time in the same place, label "One more thing". Earlier parts of the
  answer stay listed above with an **Edit** link each. Editing one part keeps the other parts
  unless they no longer make sense.
- **None of these fit** → screen "This one needs a person" with their words in an editable box and
  **Send this request to our administrator** → creates the existing to-do line with the client's
  exact words; the question shows as sent, the setting is untouched, the client can still answer
  later.
- When the payload is complete: "Is this right?" with `lines(payload)` and the example sentence;
  buttons **Yes, that's right** (primary) and "Change my answer".
- After confirming: status pill **Draft · not in the settings yet**, the three-step line
  "You confirmed → Draft for your administrator → Saved in settings", and "See the draft"
  which shows, read only, the same Before / After the administrator will see. The client never
  gets a link into the settings menus (R2, enforced on the server). When the administrator has
  saved it the pill reads **Saved in settings**. If the answer equals the current setting, pill
  **Already set this way**.
- Changing a confirmed answer makes a new revision and the draft goes back for a new check
  (existing revision rule). Changing an answer whose setting was already saved does not undo the
  setting; it creates a new draft and the administrator sees Before = the saved value.
- Autosave of partial answers, keyboard use, focus moved to the new question or follow-up, visible
  focus, 4.5:1 text contrast, works at 390 px wide with no sideways scroll.

### 3.4 Administrator (Task 3)

On the existing "Settings from the set-up" screen:
- Pack rows form a section **Drafts that need your check**, each with the question, the plain
  summary, the pill "Draft · needs your check", a tick box and **Check draft**. The existing
  tick-several button keeps working for them, labelled **Save the ones I ticked to settings**; it
  runs the same apply flow per row and skips blocked rows with their reason.
- **Check draft** opens the check view (drawer or in-page, your call, follow the screen's existing
  pattern): the settings path as a breadcrumb, pill "Draft · not in the settings yet", a switch
  **With the draft / As it is now**, Before and After from `lines()` with changed rows marked,
  warnings, "What the client said" (their words and who, when), **Try an example**, primary
  **Confirm and save to settings**, secondary "Send back to the client" (reuse the existing
  "ask the client" route) and "Open in settings" (opens the real screen on the right step in a new
  tab; saving happens here, not there).
- After saving: "Saved and read back" with the read-back lines and the time, **Undo this change**,
  and "Open in settings". After undo: back to draft, with a note that it was undone.
- Acknowledgements (ledger CS46): when a save needs the administrator to accept something the
  owning screen also asks for (for example one person approving alone), show it as a tick box
  with the owning screen's own wording above the save button; the button stays disabled until it
  is ticked. A ticked-several save skips such rows and says why.
- Blocked: the reason from `blocked()` in place of the save button, with the link that fixes it.
- "Already set this way": no save button; the row moves to done.
- The analyst can view all of this and change nothing (existing rule).
- Naming: this screen currently has four names (audit flag). Do NOT rename it in stage 1.

Note for the report: the mock-up draws the draft inside the real settings screen. Stage 1 shows
the same comparison in the check view and links to the real screen after saving. Marking a draft
inside each settings screen is a later stage.

---

## 4. Words on screen (all tasks)

- Very easy English, short sentences, for someone new to payroll software. Use the mock-up's
  wording unless it is wrong for the real setting.
- The word "Odoo" must never appear in anything a user can see or receive (labels, help, errors,
  toasts, emails, exported files, `.po` msgstr). Technical identifiers stay as they are.
- No customer or company names in code, labels, help or demo data. Examples use generic or
  invented names. Company-specific values appear only from that company's own data.
- No code words on screen (no field names, keys, "payload", "adapter", "pack").
- Lucide-style SVG icons, never emoji. Existing tokens: Inter, indigo `#5A4BB0`, no gradients.
  One primary button per bar. Reuse `pb_guided_studio` and the module's existing components.
- Every new user string goes through translation (`_()` / `_t()`), and gets entries in
  `i18n/vi_VN.po` and `i18n/id_ID.po` (and the `.pot` if the module has one). Each entry needs all
  three: `#. module: pb_client_setup` first, then `#. odoo-python` or `#. odoo-javascript`, then
  `#: code:addons/pb_client_setup/<path>:0`. Copy an existing entry of the same kind exactly.
  Translations are done in Task 3 for all three tasks' strings.

## 5. Files

In scope: `pb_client_setup/**`; the mock-up is read only. Smallest possible, test-covered touches
are allowed in the owning modules ONLY to (a) expose an allowed-values list or a read method that
already exists privately, (b) let the Leave set-up example run on unsaved steps. List each such
touch in your report with the reason. Bump `pb_client_setup` to `19.0.11.0.0` in Task 1 (and bump
any other module you touch by one patch level).

Do not touch: any other question's data or behaviour; `docs/deploy/PENDING.md`; `tools/`; other
handover files except appending to the LEDGER; vendored standard addons (`web`, `hr`, `hr_*`, …).

Out of scope: the other 348 questions; renaming screens; drafts marked inside the real settings
screens; named-person approvers; a question editor; anything after go-live; deployment.

## 6. Tasks (run in order, same worktree)

- **Task 1 — packs and saving (hard).** Sections 3.1 and 3.2, plus Python tests. No screen work
  beyond what tests need.
- **Task 2 — client screen (routine).** Section 3.3, on top of Task 1. Controller routes,
  template, page script, styles, tests for the routes.
- **Task 3 — administrator screen and translations (routine).** Section 3.4 and the `.po` work.

## 7. Tests to write

Add to `pb_client_setup/tests/` (new files, tagged like the existing ones). The sandbox may not be
able to start the database; write the tests anyway, run what you can (at least `python -m
py_compile` on every changed Python file and a syntax check of changed JS/XML), and say exactly
what you ran and what you could not. The orchestrator runs the suite on a local database.

1. For each pack: `choices` come from the owning module (patch the owning list in the test and see
   the new value appear); `clean` rejects a value that is not offered; `lines(current)` is stable.
2. For each pack: apply → read back equal; "Already set this way" when equal; undo restores the
   exact earlier value; undo refused after the setting is changed elsewhere.
3. payday: all three rules save; fixed day 31; blocked with zero and with two draft schemes.
4. shifts: update by name ignoring case; unlisted shift untouched; overnight; duplicate names and
   break longer than shift rejected.
5. late: none; open-ended last band; overlapping bands rejected; quarter-hour check.
6. leave, approval paths on: annual leave only → other kinds' main paths unchanged; ready-made
   path reused; new path created once and reused the second time; grouping exceptions untouched;
   long-leave rule set only when answered.
7. leave, approval paths off: manager then manager's manager for all leave saves on the company
   route; one-kind scope, department head, or long-leave rule → blocked with the stated reason;
   approval paths never switched on.
8. Permissions: client and analyst cannot apply or undo; refused after go-live; stale revision
   refused; a failed read-back rolls back.
9. Steps: partial payload → correct next step for each pack; editing one part keeps the others.
10. "None of these fit" creates one to-do with the exact words and changes no setting.
11. PayAI output that names a value not on offer is discarded and the steering step is returned; no
    AI connection gives the steering step; a failed read does not use up the daily count.
12. Existing tests still pass unchanged, except ones that asserted the removed PY-02 / late
    choices — update those and list them.

## 8. Report back (300 words or fewer, to the report file)

What changed (files), touches outside `pb_client_setup` and why, what you ran and the result, what
you could not run, anything where the code disagreed with section 2, any design point you think is
wrong, and what is open. Long output goes in a file under the scratch folder you were given, not
in the report.
