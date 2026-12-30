# CLIENTSETUP GUIDED — stage 4: TIME AND ATTENDANCE

Owner instruction 25 December 2026: finish every remaining stage in the agreed order without
stopping, then ask before release. Route Fable + Codex.
Read first, in this order: `CLIENTSETUP_GUIDED_S1_HANDOVER.md`, `..._S1B_`, `..._S2_`, `..._S3_HANDOVER.md`
(the pack contract and every standing rule still bind), then `CLIENTSETUP_GUIDED_S4_FACTS.md`
(verified facts per question with file:line — trust it, but re-read the code you call; its
section 7 lists what was not verified), then the ledger.
Worktree `clientsetup-guided-s4`. Do not commit, push or deploy. Do not start other agents.

Standing rules, repeated: the word "Odoo" never appears in a user-visible string; very easy
English for someone new to payroll, short sentences, a generic example that matches what the
setting can really do; no customer names and no clock-program brand names in labels, examples or
tests (say "the attendance program on your office computer"); Lucide icons, no emoji; premium
Payobook look reusing the stage 2/3 table control and styles; every new or changed user-visible
string gets `vi_VN.po` and `id_ID.po` entries with matching placeholders; the server decides
every permission; packs use the signed-in administrator's own rights and the owning module's own
save service, never a direct write; nothing reaches a setting until the administrator presses
Confirm and save to settings; read back, roll back on mismatch; undo only while the current value
equals what was saved; every acknowledgement tick is enforced on the server and keeps the row out
of "save all"; services that return `{'error': …}` are turned into a plain refusal; pack messages
never contain "_" or technical names; values are validated by the pack first with its own
translated sentence (facts 4.6). Never shadow the translation function `_`.

## 1. Decisions (taken from the study's recommendations under the owner's "continue" instruction; listed for the owner in the final report)

| # | Decision |
|---|---|
| O1 | All overtime rules are answered on ONE page with ONE start date (one saved version, one recalculation). |
| O2 | A start date in the past is allowed only with the administrator's tick. The page suggests the first day of next month. |
| O3 | A new company must have its late-arrival answer saved before any other rule-set answer can be saved. We wait; the built-in late deductions are never switched on by another answer. This guard also covers the OLD adapters still in use. |
| O4 | Overtime rate change: show the tick "N earlier overtime requests will also use the new rate." No change to how overtime requests store their rate in this stage. |
| O5 | The overtime-limit question says plainly: hours above the limit are paid as bonus hours; they are not stopped. |
| O6 | Hide from clients NS-01, NS-04, NS-05, NS-06, NS-07, NS-08, NS-25 (no Payobook screen). Stored answers stay readable for the administrator. |
| O7 | "Who works which week" and "late group": the client chooses Everyone, departments, or a few named people. |
| O8 | Per-person items (WF-18 special arrangements, WF-19 probation days, OP-15 clock numbers) and machine items (WF-21, WF-22, WF-29) stay old-style questions for the administrator; only fix their wording and links. |
| O9, AT-07/08, WF-27 | Out of scope for this stage (they need new save services and a new screen in other modules): leave old-style, fix links and wording only. Record as open items. |
| O10 | Remove "close one site" from the days-off example. |
| Moves | AT-06 belongs to the Pay stage and NS-03 to the Company stage: leave both untouched here. WF-25 is retired into AP-09, with a note naming AP-64. WF-28 stays a to-do. |

## 2. Packs

Use the facts file for services, fields, labels, bounds, defaults, side effects, snapshot/undo,
refusals, "asked later" triggers and ticks (its section 3 is the design; follow it unless this
file says otherwise). Summary of what to build:

**P1 `RuleSetPack` family (facts §3 P1)** — shared base lifted out of `Late` without weakening it:
`rule_shifts` (WF-06, table: one line per shift that is in a week), `rule_clock_window` (WF-09),
`rule_night` (WF-10), `rule_rates` (WF-11). Hard rule O3 via `blocked()` ("Confirm the
late-arrival answer first.") while the rule set state is `new`; the same guard added to the old
`ShiftPolicy` adapter path and to "update all" so no route can activate the default late bands.
FIRST write a failing test that proves facts 4.2 on today's code, then fix. Also prove facts 1.2
(rate change on approved requests) with a test and base the O4 tick count on the real behaviour.

**P2 `overtime_rules` (facts §3 P2)** — ONE pack and ONE question page covering WF-13, WF-14,
WF-15, WF-16, WF-17, AT-01, AT-02, AT-03, AT-04 with one start date: WF-13 becomes the owning
question; the other eight are retired into it (answers kept, "Now asked under …"; old `rows`
answers convert for display only). Sections on the page: staff groups table (when overtime
starts, minimum, exact minutes or blocks), finishing times (only for that method and basis
`shift`; the client types clock times, converted with the chosen shift to minutes after the
normal finish), breaks in extra time, then "Other choices" (rota or closest shift, nobody clocks
in, attendance allowance, holiday pay when working). Everyday choices first; the rest in clearly
named expanders on the same page. Snapshot/undo per facts (new version, same date, only this
pack's keys). Ticks: past start date; two or more groups with N people in no group; AT-02
"review". Example: `preview` (writes nothing). Refuse a save when the latest version is a draft
or starts after the chosen date.

**P3 small company values (facts §3 P3)** — `ot_limits` (WF-12, with O5 sentence and tick),
`clock_extra_hours` (WF-20; reworded to what it really does; tick when more than one company
shares the default rule set; refuse "On" when nothing can be put back), `clock_handling`
(WF-23 + OP-14 retired into it; `allow_plain` is the opposite of the question — test it; Later
until a clock is connected), `self_service_time` (WF-24), `workforce_menu` (WF-30),
`hours_for_pay` (AT-05, BOTH switches).

**P4 named rows (facts §3 P4)** — `work_weeks` (WF-02; shift cells are a list of real shifts by
id, 1 to 8 weeks; tick when people already follow the week), `days_off` (WF-05; own country
only; kinds public / company / collective; ticks for planned shifts and leave requests
re-counted; Later until the company has a working calendar), `shift_cover` (WF-26, headcount
only), `schedule_budget` (OP-13, budget only), `repeating_roster` (WF-03; cycles that are not
whole weeks; an edit sends every team and member back). Company pinned explicitly on every call.

**P5 people (facts §3 P5)** — `week_people` (WF-04) and `late_groups` (WF-08): Everyone /
departments / named people (O7), resolved to EMPLOYEES (not sign-ins) of this company through one
shared employee matcher modelled on the stage 3 person matcher (clear refusal naming the box).
Previews from the owning services (`assign_week_preview`, `set_late_rule_preview`) feed the
ticks. Own snapshot per person; do not rely on the one-hour `undo_id`. WF-04 undo is refused
once shifts were published from it. WF-04 date not in the past.

**Clean-up (facts §6 task 7)** — retire/hide per section 1; reword every example and hint in
facts 4.1 so none promises what the setting cannot do; fix the review links in facts 4.3; keep
`CLIENTSETUP_QUESTION_BANK.md`, the check scripts and the rendered bank consistent; other readers
of saved records keep working (facts 0.3).

## 3. Tasks (do them in this order, one run each; stop after each and report)

**Task 1:** P1 + the O3 guard on old paths + P3. Tests per pack (copy the files in facts §5):
choices and bounds from the real setting; clean refuses bad values with a plain sentence; save +
read back; rollback on forced mismatch; undo and its refusals; ticks required server-side;
blocked while the rule set is new; Later triggers; real administrator user, not superuser;
second company untouched.
**Task 2:** P2 + its retirement and migration.
**Task 3:** P4 + P5 + clean-up.
**Task 4:** screens for everything above on the client page and the administrator review
(reuse the stage 2/3 controls; one page for overtime rules; 386 px stacked cards; contrast
4.5:1), all translations, client-page and HOOT tests.

Housekeeping: `pb_client_setup` version bumps per task with migration folders where data
changes; ledger rows continue from the last CS number; bump the version of any other module you
must touch and say why (behaviour for existing callers unchanged unless this file says so — the
O3 guard is the one intended change). You cannot run database tests in your sandbox; write them
anyway and run every offline check you can. Report after each task in at most 300 words: done /
partly / not done per pack, files, assumptions, anything in the facts file you found wrong.
