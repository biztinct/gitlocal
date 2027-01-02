# TIMESHEETS stage 4 — fix round 1

Same rules as the stage 4 brief: no commit, push, deploy or sub-agents; work only
in `/Users/adity/Documents/GitHub/gitlocal-timesheets-s4`; DBs `ts_s4_*`
(`ts_s4_walk` kept and upgraded); no "Odoo" in any user-visible string; very easy
English + Vietnamese; simple shell commands (scripts written as files, short
plain commands, no long heredocs, no inline rewrites, no chained rm).

Read `docs/handovers/timesheets/STAGE4_CHECK.md` first (findings with file:line).

## A. Blocks release

**A1 (finding 1) One status, one count.** The Overall dot/tag, the Excel
"Status" column, the day sheet and the Exceptions tab must say the same thing
for the same person-day. Delete stage 4's own status rules
(`time_grid.py` ~156-181) and derive the cell status from the SAME function the
day sheet uses (move it to one shared place if needed). A day that Exceptions
still lists ("No clock-in or clock-out", late, overtime to approve…) is never
"All good" and never a calm "Day off" tag. The grid's count of days needing a
look, the Exceptions tab count and the summary line ("N days to review") must
be the same number for the same period and filters, or be clearly different
things with different words — prefer one number. Test: for the walk week and a
400-person month, every cell's status == the day sheet's status for that
person-day (assert in a test, not only by eye).

**A2 (finding 2) "Overtime approved" must mean one number.** On Close & send to
payroll the figure also counts approved night requests, so it is NOT the grid's
"Overtime approved". Decision (taken for the owner): on Close restore the
label "Overtime" for that figure (en/vi/id), keep a renamed label there only
where the figure is exactly the grid's measure (prove "Normal hours" and "Bonus
hours approved" are the same figures; if not, restore those too). Bring the
Close lesson in line with the labels actually on the screen.

## B. Decisions taken for the owner

**B1 (finding 5) No "+" that invites adding.** In Overall the main number is the
clocked hours (it matches the clock times beside it). Overtime is shown as a
small labelled tag, e.g. `OT 5 h` (vi equivalent), with the full name on
hover — never "9.17 +5". "Normal hours" keeps its stage 3 meaning.

**B2 (finding 10) Calmer screen, closer to the mock-up.**
- Clock times can be switched off in Overall (rows then go back to one line);
  default stays on.
- Remove the 37-word note above the buttons (at most a short line, or nothing).
- The buttons fit on one line at 1440 px (shorter labels with the full name on
  hover / in the legend, or a compact style) and wrap cleanly below that.
- Days to fix show the mock-up's small "Fix" chip, which opens Exceptions on
  that person and day.

## C. Other findings

- **3** the single-day filter from "Fix on Exceptions": once cleared it stays
  cleared; it is dropped when the day is outside the period in view.
- **4** `8 h 30 min` style: a total equals the sum of the cells the user sees
  (sum the rounded minutes), on screen and in Excel.
- **6** "Full report": identical to before stage 4 including the two warning
  texts and their language (file language rules as before).
- **7** "Edited" mark and the day sheet's "By hand" agree (one rule, one word).
- **8** no "-0"; the decimal comma follows the user's chosen language; the Excel
  title line follows the hours style and language; Excel shows `8 h` where the
  screen shows `8 h`.
- **9** "Regular hours" → "Normal hours" on the weekly entry screen (en + vi).

## D. Stage 3 follow-ups (older faults, small)

- Portal "Request a fix" for a night shift (10:00 PM in, 06:00 AM out): it fails
  and still saves a broken draft, one more per retry. Make the night-shift
  request work (out on the next day, shown as "+1"), and make any refusal save
  nothing. Clean-up is not needed for old drafts unless trivial and safe.
- A tampered day on the portal shows raw technical error text → one plain
  sentence.
- The lock message writes "15 Sep 2026" → the one date format.
- Portal "Draft" badge contrast 4.2:1 → at least 4.5:1.

## Prove

New tests for A1, A2, B1, C3, C4, D (night shift, nothing saved on refusal);
the stage 4 suites plus `pb_ess_workforce` and `pb_close`: same old failures by
name, nothing new. Chrome at 1440/1280/390 px, English and Vietnamese, on
`ts_s4_walk`; console clean; screenshots deleted. Bump versions.

Append "Fix round 1" to `STAGE4_REPORT.md`. Final message: per item what was
done, test counts, not done and why, modules + versions. No passwords.
