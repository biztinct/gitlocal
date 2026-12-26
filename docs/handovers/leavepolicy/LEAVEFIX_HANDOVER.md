# LEAVEFIX — handover (follow-up to LEAVEPOLICY, owner rulings 2026-12-01)

Read first: `LEAVEPOLICY_LEDGER.md` (rules R1–R12, gotchas LP1–LP28 all still bind), then
`LEAVEPOLICY_DESIGN.md` section 2 (the only vocabulary allowed on screen), then `LEAVEPOLICY_REPORT.md`
(test baseline, the 11 named baseline failures, the local test command). Work ONLY in this worktree
(`/Users/adity/Documents/GitHub/gitlocal-worktrees/leavefix`, branch `leavefix`, from `origin/19.1` @ `994392552`).
Other sessions push to `19.1` all day: `git fetch && git rebase origin/19.1` before every commit.

Standing rules, restated: the word "Odoo" never appears in anything a user can see (labels, messages, `.po`
msgstr); technical identifiers are untouched. English + vi_VN + id_ID for every new or changed string (LP15: append
`.po` entries as text). No credentials in the repo. Never touch `abm`. Nothing is created, published or edited on
rize or sudima by hand. Lucide icons, no emoji.

## 1. Scope — three parts, three commits

### Part A — HR managers can SEE Leave policies (look only)

Owner: "Yes HR Managers see it too." Architect ruling A15: **see, not edit**. An `hr.group_hr_manager` user who is
not a Time Off administrator gets the button, the palette entry, the list and every LIVE policy in the locked studio
(with the playable example). No draft, no Add a policy, no Change from a date, no Ends on. No ACL, record-rule or
`_manager` change: non-administrators already read published policies only (FACTS F75–F77).

Seams (verified at `994392552`):
- `pb_leave_setup/models/leave_setup.py:348` — `manage_policies` is Time-Off-manager only. Add a second key
  `see_policies` = su or Time Off manager or `hr.group_hr_manager`; keep `manage_policies` as is.
- `pb_leave_setup/static/src/xml/leave_setup.xml:41` — button shows on `see_policies`.
- `pb_leave_setup/static/src/js/leave_setup_palette.js:74` — groups become Time Off manager + `hr.group_hr_manager`.
- `pb_leave_setup/models/policy_studio.py:36-37` `_can_manage` stays. Check `home()` (:69-106) and `load()` (:131-150):
  whatever lets a plain reader in today must let the HR manager in the same way; every management control stays
  behind `can_manage`. "Covers N people" already uses elevated rights (A4).
- Any server-side menu/action group on `action_pb_leave_policies` / `pb_timeoff.menu_policy_editions`: find and widen
  the same way if one exists.

### Part B — four leave checks follow the policy instead of fixed values (`pb_timeoff/models/rize_policy.py`)

All four live in `_pb_validate_policy` (:1090-1162) and `_pb_validate_maternity` (:1164-1197). **Hard constraint: with
Rize's live values the outcome of every check must be identical to today.** Live rize values (read 2026-12-01): every
`annual` rule has `max_request_days = 10`; maternity IN `182 calendar`, SG `112 calendar`, VN `6 months`, ID
`3 months`; all five policies `workflow_mode = email_form`. Prove it with a before/after parity test (B5).

B1. **Max-request message** (:1112). Keep the condition; the message states the real number and unit and no longer
says "annual": e.g. `'One request of this kind of leave may be at most %(n)s %(unit)s; record an authorised
exception.'` with unit "working days" / "calendar days". Format the number without a trailing `.0`.

B2. **Notice threshold** (:1135-1136, fixed `>= 10`). New field on `pb.leave.policy.edition`:
`notice_from_days = fields.Float(default=10)`, constraint finite and ≥ 0, **0 = never asks**. Check becomes
`rule.category == 'annual' and edition.notice_from_days and leave.number_of_days >= edition.notice_from_days and
not leave.pb_policy_evidence_ref`; message carries the number. The stored column must hold 10 on every existing row
after upgrade (ORM default fills a new column; assert in a test; published rows are frozen so NEVER use `write()`
for this — LP3). `copy()` must carry it. It is NOT in the list of fields a live policy accepts.
Studio: add it to `POLICY_FIELDS` (`policy_studio.py:16`), step 7 "How people ask" gets one number box, title
"Longer annual leave needs notice on record", one line "From this many days in one request. 0 = never.", unit
"days"; locked view shows it; the step-8 "What changes" list includes it; rail/summary unchanged.

B3. **Maternity length follows the line's amount** (:1171-1178). Replace the fixed values:
- `quantity == 0` → no cap (matches the field help; today SG with 0 would refuse everything).
- `counting == 'months'` → cap = days from the request's first day to first day + `quantity` whole months
  (`relativedelta`). A non-whole number of months → `UserError` asking HR to decide (plain words), unless exception.
- otherwise cap = `quantity` days (calendar span, as today).
- Country modifiers that are law, not settings, stay and are documented in a comment: Vietnam adds one month per
  extra child in the same birth to the months above; India caps at `min(quantity, 84)` from the third child
  (`pb_policy_surviving_children >= 2`). Keep the existing "record the count" refusals, the lead-day window and the
  Indonesia interpretation refusal exactly as they are. Drop the Indonesia-only `elif` asymmetry only if parity holds.
- Studio: wherever step 5 says Maternity days are fixed for India / Vietnam / Indonesia (grep the maternity note in
  `policy_words.js` / `policy_studio.xml`), replace with ONE honest line per country only where a modifier remains
  (IN: "12 weeks from the third child." VN: "One more month for each extra child in the birth."); nothing for ID.

B4. **Lines counted in months** (:1108 `units`). For `counting == 'months'`: `units` = calendar days of the request,
related requests summed in calendar days, and `quantity` / `max_request_days` are converted to days as in B3 (months
from the request's first day) before comparing. Working/calendar paths unchanged. Maternity keeps its own path.

B5. **Tests** (new class in `pb_timeoff/tests/test_rize_policy.py` or a sibling file; all existing tests pass
unchanged except ones asserting the two old message texts, which you update and list in the report):
- T1 message names 10 working days with the seed; names 7 when a draft policy sets 7; calendar unit when calendar.
- T2 notice: default 10 on a pre-existing row; 9 days no notice ok, 10 refused, with evidence ok; threshold 5 → 5
  refused; 0 → 30 days ok.
- T3 maternity parity table, old vs new cap, for IN (0, 1, 2 surviving children), SG, VN (1 and 2 children in birth),
  ID, with the seeded quantities, over several start dates incl. month ends and a leap February: identical caps.
  Compute "old" from a copy of today's arithmetic inside the test.
- T4 maternity follows a changed amount: IN 200 → 200 days allowed, 201 refused; VN 4 months; quantity 0 → no cap;
  1.5 months → HR-decides refusal.
- T5 months line (non-maternity, e.g. a draft `unpaid` line of 2 months): 59 calendar days from 1 Jan ok, 60 refused
  (non-leap), related requests add up.
- T6 Part A: an HR manager without the Time Off group gets `see_policies` true, `manage_policies` false, can `home()`
  and `load()` a live policy read-only, and `save` / `publish` / `start_change` / `set_end` refuse.
- T7 static: new strings present in both `.po` files with msgstr; no "Odoo"; no banned word (R4).

### Part C — three polish fixes seen on the live site

C1. On a short screen (viewport ~717 px high) the floating "Ask PayAI" button covers the bottom lines of the Try it
card. Give the shell's side column enough bottom room (about 76 px) so its last content scrolls clear — in
`pb_guided_studio` (generic, not leave-specific). No change to PayAI.
C2. A brand-new, unsaved policy shows "5 of 8 steps done", green ticks on untouched steps and step 8 "Everything is
ready". Until step 1 is saved: 0 of 8, steps 2–7 show their status line without a tick, step 8 line "Finish step 1
first". After that, today's behaviour.
C3. Deleting a draft that has no live version: the dialog line reads "This cannot be undone." Keep "The live policy
is not touched." only when a live version exists.

## 2. Non-goals (binding)

No ACL / record-rule / `_manager` change. No change to posting, year opening, settlements, payroll, the frozen-once-
live rule, publish flow or any other check in `_pb_validate_policy` (paternity, adoption, childcare, marriage,
exception authority, overtime limits stay). No edits to Add employee, Workforce setup, Updates. No new module. No
new font, no restyle.

## 3. Versions and commits

`pb_timeoff` 19.0.1.15.0 → 19.0.1.16.0; `pb_leave_setup` 19.0.1.2.0 → 19.0.1.3.0; `pb_guided_studio` 19.0.1.0.0 →
19.0.1.0.1. Commits, explicit file staging: "LEAVEFIX A: HR managers can open leave policies read-only",
"LEAVEFIX B: leave checks follow the policy's own numbers", "LEAVEFIX C: studio polish". Append new gotchas and
ruling A15 to `LEAVEPOLICY_LEDGER.md`.

## 4. Test and verify locally

Use the report's commands (`~/odoo19`, a fresh copy of a local QA database; never the live server for tests — LP17).
Full suites of `pb_timeoff`, `pb_leave_setup`, `pb_guided_studio`: only the 11 named baseline failures may remain.
Browser walk locally with the console open: (a) HR-manager-only user: button, list, live policy locked, no management
controls, example plays; (b) administrator: step 7 new box saves, reload keeps it, step 8 shows it in What changes;
(c) C1 at 1568×717, C2 on Add a policy, C3 both dialog variants; (d) vi_VN and id_ID for the new strings.

## 5. Release

Rebase, rerun the suites, merge `leavefix` into `19.1` without rewriting history, push. Then
`ssh Payobook19v2 'tail -20 /opt/deploy-notes.md'` — a START without DONE or a HOLD → wait and retry for up to 20
minutes, then stop and report. From a checkout whose HEAD is the merged commit:

    WHO="Opus LEAVEFIX" tools/release.sh risky pb_guided_studio,pb_timeoff,pb_leave_setup

(tier risky: new column + pay-adjacent checks; all five databases). Not `OK` → stop and report the log; do not
improvise. Verify: three module trees byte-identical to the commit; installed version = manifest on payobook,
payobook_template, p0clone, rize, sudima; on rize
`select count(*) from pb_leave_policy_edition where notice_from_days is distinct from 10` = 0 and the five policies
and their lines otherwise unchanged (compare a dump of both tables before and after, ignoring the new column and
write metadata); no new ERROR/Traceback after the start; sites answer 200. No browser work on rize or sudima.

## 6. Report back (final message, and `docs/handovers/leavepolicy/LEAVEFIX_REPORT.md`, committed)

Commits; test counts before/after with any non-baseline failure named; the parity result (T3) and the rize
before/after table comparison; every deviation from this handover and why; tests whose expected text you changed;
release result line; anything the owner must decide, in plain non-technical English.

## 7. ADDENDUM 2026-12-01 (owner ruling, supersedes Part A's "look only" and the "no ACL change" non-goal)

Owner: "HR managers should also be able to change leave policies." Ruling A15 is now: an `hr.group_hr_manager`
user may do everything in the Leave policies studio that a Time Off administrator may do — create, edit a draft,
publish, Change from a date, set Ends on, delete a draft — and NOTHING else new.

Exact widening (verified at `994392552`, `pb_timeoff/models/rize_policy.py`):
- Add `HR_MANAGER = 'hr.group_hr_manager'` and a second gate `_policy_editor(env)`: superuser, `MANAGER` or
  `HR_MANAGER`; else `AccessError` "Only an HR manager or a leave administrator can change leave policies."
- Replace `_manager` by `_policy_editor` ONLY in: edition `write` (:205), `create` (:216), `unlink` (:222),
  `action_new_edition` (:237), `action_publish` (:244); rule `create` (:713), `write` (:720), `unlink` (:728).
- Every other `_manager` call stays: `_seed_rize_policy`, `_bind_policy_types`, all `post_*`, `assess_exit`,
  `post_exit_settlement`, the classes at :769-:874, `action_record_policy_exception`, `action_execute`, and the
  `groups=MANAGER` fields. If `action_publish` (or `copy`) internally calls a `_manager`-gated helper, do not widen
  the helper for direct callers: restructure so the publish path works for an HR manager while a direct call by an
  HR manager is still refused, and describe what you did in the report.
- `pb_timeoff/security/policy/ir.model.access.csv`: two new rows, `hr.group_hr_manager` 1,1,1,1 on edition and on
  rule. `pb_timeoff/security/rize_policy_security.xml`: add `hr.group_hr_manager` to `policy_edition_manager_rule`
  and `policy_rule_manager_rule` (check `noupdate`: the change must actually land on upgrade in all five databases;
  verify on the server after release by reading the rule's groups). Company boundary rules unchanged.
- `pb_leave_setup/models/policy_studio.py:36-37` `_can_manage` includes `hr.group_hr_manager`;
  `leave_setup.py:348` `manage_policies` likewise (drop the separate `see_policies` key if nothing else needs it);
  palette entry and any action/menu groups likewise. Check `pb_timeoff` depends on `hr` (for the group xmlid).
- Tests replace T6: an HR-manager-only user (no Time Off group) can create, save every step, publish, start a
  change, publish it (previous version ends the day before), set an end date and delete a draft through the studio
  methods; the same user is refused by `post_annual_credit`, `post_opening_balance`, `post_rollover`, `assess_exit`,
  `action_execute` and cannot read or write the `groups=MANAGER` fields; a plain internal user is still refused
  everything and still sees only live policies; another company's policies stay invisible to the HR manager.

The worktree contains UNCOMMITTED part-done edits from a stopped earlier run (six files; `git diff`). Review them
against this handover INCLUDING this addendum: keep what is right, fix or discard the rest. The three `pre_*.log`
files are that run's baseline logs: reuse if complete, else regenerate; never commit them.
