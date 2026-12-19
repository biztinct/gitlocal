# LEAVEFIX — report

Built from `LEAVEFIX_HANDOVER.md` including the section 7 addendum (ruling A15). Ledger updated: A15, LP29–LP32.

## Commits (fast-forwarded onto `19.1`, no history rewritten)

| Commit | Part |
|---|---|
| `46eb613e0` | LEAVEFIX A: HR managers can change leave policies (ruling A15) — handover title "…open leave policies read-only" predates the addendum |
| `3f9da5574` | LEAVEFIX B: leave checks follow the policy's own numbers |
| `48ad7a141` | LEAVEFIX C: studio polish (released commit) |
| this commit | report + ledger |

`origin/19.1` had not moved since `994392552` + the two handover commits, so the three commits were pushed as a
fast-forward (`994392552..48ad7a141`).

## Starting state

The six uncommitted files from the stopped run were reviewed against the addendum:

- Kept: `_number`, `notice_from_days` field and constraint, `_pb_days_from`, `_pb_maternity_cap`.
- Replaced: the read-only `see_policies` key and button, the menu override in `pb_leave_setup` (the menu group now
  lives on the `pb_timeoff` menuitem itself) and the "Ends on" hiding for readers (reverted to today's behaviour).
- The three `pre_*.log` files were incomplete (two ended in `KeyboardInterrupt` / partial runs); new baselines were
  generated and the old logs left untracked, not committed.

## Tests (local only, `~/odoo19`, fresh copies of `lf_base_20261201`)

| Module | Before (base commit) | After (`48ad7a141`) |
|---|---|---|
| pb_timeoff | 121 run, 9 errors | 128 run, 9 errors |
| pb_leave_setup | 69 run, 2 failed (+1 artefact, below) | 78 run, 2 failed |
| pb_guided_studio | 2 run, 0 | 2 run, 0 |

The failing names before and after are the same 11 named baseline failures of `LEAVEPOLICY_REPORT.md`. No
non-baseline failure. The "+1 artefact" in the before run is `TestPolicyStatic.test_22_policy_assets`, which looks for
`pb_import_kit` next to the module; the baseline ran from an archive of the base commit, so that sibling was missing.
It passes after.

New test classes: `TestLeavefixChecks` (7, pb_timeoff: T1–T5, T7), `TestLeavefixAccess` (7, pb_leave_setup: the
addendum's T6), `TestLeavefixStudio` (2, pb_leave_setup: step 7 box). No existing test asserted the two old message
texts, so no existing test was changed.

## Maternity parity (T3)

`test_t3_maternity_parity_with_live_values` compares the new cap with a verbatim copy of the old arithmetic for the
live amounts (IN 182 calendar, SG 112 calendar, VN 6 months, ID 3 months) over 28 start dates (every month end of
2027, 29/30/31 Jan and 29/30/31 Aug, 28 and 29 Feb 2028, leap year ends, mid-month) and the child variants IN 0/1/2/5
surviving, VN 1/2/3 in the birth: 252 comparisons, all identical. `test_t3b` runs the full approval check per country
at cap and cap + 1 day: same outcomes and messages as before (ID still stops at its interpretation refusal).

The Indonesia-only `elif` disappeared because the cap is now computed in one helper; parity holds for every case above.

## Access (Part A, addendum)

`_policy_editor` (superuser, Time Off administrator or HR manager) replaces `_manager` only in edition
write/create/unlink/action_new_edition/action_publish and rule create/write/unlink. `action_publish` and `copy()` call
no `_manager`-gated helper, so no restructuring was needed. Everything else stays Time-Off-only and is proven by
test a5: `post_annual_credit`, `post_opening_balance`, `post_rollover`, `assess_exit`, `action_execute`, creating an
operation, and read/write of the six restricted request fields all refuse an HR manager. A plain user is refused every
studio action and direct model write and still sees live policies only; another company's policies and drafts stay
invisible to the HR manager.

Extra, inside the same rule: the list's "Also here" links (year opening, grants, balance history, final pay-outs)
lead to screens an HR manager still cannot use, so they follow a new Time-Off-only flag (`can_operate`) instead of
`can_manage`.

Proof on the server after release — on payobook, payobook_template, p0clone, rize and sudima:
`policy_edition_manager_rule`, `policy_rule_manager_rule` and `menu_policy_editions` each carry
`hr_holidays.group_hr_holidays_manager, hr.group_hr_manager`; both new access rows exist with 1,1,1,1. The security
file has no `noupdate`, so the change landed on upgrade.

## Release

`/opt/deploy-notes.md` showed no open START or HOLD. `WHO="Opus LEAVEFIX" tools/release.sh risky
pb_guided_studio,pb_timeoff,pb_leave_setup` → **RESULT: OK** (unit `pbrel-20261201-052428-38197`, 158 s down, 179 s
total, nightly backups 9 h old). Installed versions on all five databases: pb_guided_studio 19.0.1.0.1, pb_timeoff
19.0.1.16.0, pb_leave_setup 19.0.1.3.0. Server module trees hash-identical to the commit. Sites answer 200. The only
traceback in the server log after the start is a scheduled job trying a database `rfitf4clone` that no longer exists
(another session's clone), unrelated to this release.

rize, before vs after (full row dumps of both tables, ignoring the new column and write metadata): 5 policies and 52
lines identical; write dates unchanged; `notice_from_days is distinct from 10` = 0.

## Deviations

1. Commit A title changed to match the addendum (see table).
2. C1 needed more than bottom padding: the side column was `100vh - 88px` tall but sits under the 46px app bar, so its
   last 30px were always below the screen. Height now subtracts the bar (`--pbgs-chrome-top`, default 46px) and keeps
   76px bottom room. Measured locally: last card bottom 842px, "Ask PayAI" top 858px.
3. The "Also here" links use a new Time-Off-only flag (above).
4. Lines counted in months: a part-month `max_request_days` or amount is refused for HR to decide, as B3 does for
   maternity. The max-request message for such a line says "months".
5. Step 7's number box uses the label "Days"; the existing "Days" catalogue entry was flagged for the web client
   instead of adding a duplicate.

## What was checked in a browser (local copy only; nothing on rize or sudima)

HR-manager-only user: Leave policies list with Add a policy and no "Also here" links; a new policy showed "0 of 8
steps done", no ticks and step 8 "Finish step 1 first"; step 1 saved, step 7 box saved 7 and kept it after reload;
deleting a draft with no live version said "This cannot be undone.", with a live version "The live policy is not
touched."; the IN maternity note read "12 weeks from the third child."; step 8 listed "Longer annual leave needs
notice on record 10 → 12". Administrator in Vietnamese: same screens, the "Also here" links present; the Vietnamese and
Indonesian web catalogues return every new string. Browser console: no errors.

Not done in the browser: a viewport of exactly 1568×717 (the owner's Chrome kept a zoomed 1920×934 page; the fix is
height-independent and was measured there); keyboard-only and reduced-motion passes; the Indonesian screens
themselves (catalogue checked instead — Chrome's auto-translate also rewrote the Vietnamese page text on screen).

## For the owner

- HR managers can now create and change leave policies like a leave administrator. They still cannot grant leave,
  post opening balances, roll a year over, work out leaving pay-outs or record exceptions.
- Nothing changed for Rize's live policies: same rules, same answers. Each policy now has a "notice from" number (10
  days on every existing policy, matching today).
- Nothing to decide.
