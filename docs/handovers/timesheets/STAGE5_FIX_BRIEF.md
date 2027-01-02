# TIMESHEETS stage 5 — fix round 1

Same rules as the stage 5 brief: no commit, push, deploy or sub-agents; work only
in `/Users/adity/Documents/GitHub/gitlocal-timesheets-s5`; DBs `ts_s5_*`
(`ts_s5_walk` kept and upgraded); no "Odoo" in any user-visible string; very easy
English + Vietnamese; simple shell commands (scripts written as files, short
plain commands, no long heredocs, no inline file rewrites, no chained rm).

Read `docs/handovers/timesheets/STAGE5_CHECK.md` first (findings with file:line
and the reproduction steps).

## A. Blocks release

**A1 (finding 1) Undo must never lose a real worked day.** Everything an import
does to clock records must be on its record — including what the PAIRING step
does afterwards because of that import: records it deletes, merges or rewrites
(a stray tap joined to the next day's machine record). Record them with their
full "before" values, so an undo restores them exactly (same values; where the
original row id cannot be kept, restore and re-link what hung on it, and say so
in the report). If pairing runs later (not in the import's own transaction),
its changes still belong to the import that caused them. The confirm box counts
them ("Puts 3 back as they were"). If for any reason a record the import (or
its pairing) deleted cannot be restored, the undo is REFUSED with one plain
sentence naming the day — never a silent loss. Reproduce the checker's two
cases as tests (stray evening tap + hand fix on another day; and without the
hand fix), and assert the before-import and after-undo snapshots are identical
(clock records, worked hours, overtime, exceptions, clock pay figures, payslip
fingerprint).

**A2 (finding 2) The strip and the screen show the same count.** The strip
follows the same period AND the same filters (person, department, search…) as
the tab under it, and uses the same count as the Exceptions tab ("N to fix") —
one function, shared with stage 4's "to fix" count where that exists on this
branch; otherwise structure it so the merge is trivial and say how. Remove the
yellow banner where the strip now says the same thing (mock-up: the strip
replaces it); the Timeline's "N days to review" line must not contradict the
strip — same number and words, or remove it.

## B. Decisions taken for the owner

**B1 (finding 3) Pay already worked out.**
- A day covered by a payslip / pay run that is confirmed, done or paid: the
  undo is refused ("… is already paid. It cannot be undone here."), nothing
  changes. Same for a closed day (keep), and the refusal words say "closed"
  for a day that is only closed and "sent to payroll" only when it was.
- A day covered by a payslip that is only a draft or calculated: allowed; the
  confirm box says so in one short line ("Pay for Dec must be calculated
  again.") and after the undo the strip / pay run shows it needs recalculating
  (use whatever "needs recompute" signal pay already has — the fingerprint).
**B2 (finding 6)** "Overtime approved" counts overtime that still blocks the
pay run, including requests not yet submitted, in plain words ("12 not sent
yet", "3 waiting"); a tick only when nothing blocks.
**B3 (finding 5)** The strip never shows a count the reader could not see on
the target screen: no access → the step shows no number and no link.

## C. Other findings

- **4** approved overtime that existed BEFORE the import and does not depend on
  the imported record does not block undoing that record; the sentence is true.
- **7** a record deleted by someone after the import is counted in the confirm
  ("1 was deleted since and stays deleted"); a malformed import id gives one
  plain sentence; the import "Check" table rows (squashed and faded by a style
  clash) are fixed if it is a small scoped style fix.

## Prove

Tests for A1 (both cases), A2 (count equality with each filter), B1 (each pay
state), B2, B3, C4, C7. The stage 5 suites: same old failures by name, nothing
new. Import time for 2,000 rows and strip timings re-measured. Chrome at
1440/1280/390 px (resize the real window; if it will not resize, say so),
English and Vietnamese, on `ts_s5_walk`; console clean; screenshots and test
files deleted. Bump versions.

Append "Fix round 1" to `STAGE5_REPORT.md`. Final message: per item what was
done, test counts, timings, not done and why, modules + versions. No passwords.
