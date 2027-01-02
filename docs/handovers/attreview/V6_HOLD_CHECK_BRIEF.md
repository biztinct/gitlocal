# V6 — narrow check of the Weekly Close hold (round 3)

You are a CHECKER. Do not fix code, commit, push, deploy or start agents. Report in at most 350 words.
Worktree: /Users/adity/Documents/GitHub/gitlocal-attreview6 (branch attreview-v6, HEAD = round 3).
Baseline to compare against: origin/19.1 (live behaviour).

## What to attack
`pb_time_pay/models/leave_hold.py`, `late_entry.py`, `time_pay.py` (search `held_since_frozen`),
tests in `pb_attendance_policy/tests/test_close_after_leave.py`. Read "Round 3" in
`docs/handovers/attreview/V6_SMALL_REPORT.md` first.

Rule that must hold: a decided late row (`pb.time.late`) keeps its decided minutes ONLY when a
leave became approved while the row's day was already in a frozen week (sent in / approved) or a
locked day. Every other case must behave exactly as origin/19.1: the row reads "Changed" and
blocks locking the week.

Try to break it. At minimum:
1. Leave approved while the week is OPEN, nobody re-answers, week sent in, approved, locked -> must stay "Changed" at every stage (this was the round-2 pay fault).
2. Leave approved after the week is sent in -> held, decided minutes kept, pay takes the decided minutes.
3. Held row, then week reopened (through the normal status change, not a direct database write) and resent -> "Changed".
4. Held row, then a real clock correction on that day -> the correction must not be hidden.
5. Two leaves on one day (one from the open week unanswered, one later) -> not hidden.
6. Leave refused / cancelled / shortened after the hold; leave approved by batch, by write(), by the portal approve path, by sudo; multi-day leave spanning an open and a closed week.
7. Flag never set on rows in other companies or for other employees; approval never fails because of the hook (force an error inside it).
8. No-leave data: Weekly Close rows identical to origin/19.1 on a random set (a few hundred rows).
9. Upgrade from origin/19.1 to this HEAD on a database with existing decided rows: new column defaults False, nothing changes on screen.
Also read the pb_me_team diff (status chip agrees with Today; long chips wrap) for obvious faults only.

## How
Local server: /Users/adity/odoo19, `./venv/bin/python odoo/odoo-bin -c odoo-local.conf --addons-path=/Users/adity/odoo19/odoo/addons,/Users/adity/odoo19/odoo/odoo/addons,<worktree>`.
Create your own throwaway database (demo names only, no client names) and drop it at the end. Prefix long runs with `caffeinate -i`.
Use short plain shell commands. Scratch files only in /private/tmp/claude-502/s/599099632960/scratchpad/v6holdcheck.
Never touch the live server. No passwords or customer data anywhere.
White-label rule: the word "Odoo" must never appear in any user-visible string; report any you see in the diff.

## Report
First line: PASS, PASS WITH NOTES or FAIL. Then each numbered attack with result and, for any fault,
file:line, the exact sequence, expected vs actual. State what you did not check.
