# TIMESHEETS stage 4 — Hours grid: buttons, Overall, clock times, hours your way, easier names, Excel follows the screen

Another agent started you: do your brief, do not ask anyone to choose a route,
do not start agents of your own. **Do not commit, push, deploy or touch any
server.** Work only in `/Users/adity/Documents/GitHub/gitlocal-timesheets-s4`
(branch `timesheets-s4`, cut from stage 3's commit, which sits on origin/19.1
with stages 1–2 released). Stage 3 is being checked in a sibling worktree; do
not touch it. Local system `~/odoo19`; base DB `or8_walk`; make and keep ONE walk
DB `ts_s4_walk` (copy of `ts_s3_walk` upgraded to this code, with demo data that
shows every case); other DBs `ts_s4_*`, dropped at the end. In the shared
scratch folder `/private/tmp/claude-502/s/140109398410/scratchpad` use your own
subfolder.

Read first: `docs/handovers/timesheets/RUNLOG.md`, `PLAN.md` (facts section),
`STAGE3_BRIEF.md` and `STAGE3_REPORT.md` (the one formatter, the one zone rule,
the day sheet — reuse them, add no second formatter or zone ladder), and the
owner-approved mock-up `docs/design/timesheets-redesign-poc.html` — open it in
Chrome and study the **Hours grid** screen: it is the design to build.
`docs/design/GUIDED_STUDIO_STANDARD.md` and AGENTS.md "Payobook UI standard" bind.

## Owner rules (standing)

- **The word "Odoo" never appears in any user-visible string** (labels, help,
  errors, toasts, Excel cells, translation msgstr). Technical identifiers stay.
- Very easy English, few words, "less chaos and less for the user to read". No
  helper sentences the screen does not need. Vietnamese for every new string in
  the module's `vi_VN.po`.
- Every time `07:30 AM`, every date `Mon 14 Dec` (stage 3 formatter).
- Tenant-neutral: no customer names; demo records prefixed DEMO.
- Premium Payobook look: shared tokens, Inter, Lucide icons, existing button and
  chip components; 4.5:1 contrast; visible keyboard focus; works at 390 px.

## Build (owner's requests, in their words where quoted)

1. **"Show in each day" drop-down → multi-select buttons.** A row of toggle
   buttons, one per measure; several can be on at once; each cell then shows
   the chosen measures stacked with a small label/colour key. The choice is
   remembered per user. Measures (easier names, owner-approved):
   Normal hours · Overtime worked (was Recorded OT) · Overtime approved (was
   Approved OT) · Over the limit (estimate) (was Estimated excess) · Bonus hours
   approved (was Approved bonus) · Night hours (was Night premium).
2. **"Overall" — an innovative option.** One more button that turns each cell
   into a compact whole-day picture: clock in – clock out, total hours, a thin
   bar split by measure (normal / overtime / night), and a status dot (fine /
   needs review / leave / day off / absent / public holiday). Follow the
   mock-up. Clicking a cell opens stage 3's day sheet focused on that person.
3. **Clock in / clock out visible per employee** in the grid: a "Clock times"
   button shows first in and last out in each cell (`07:30 AM – 04:30 PM`,
   `+1` for next day); the full raw records are one click away (the day sheet's
   expanded row). Edited times carry stage 1's "Edited" mark.
4. **Hours your way**: a switch `8.5` / `8 h 30 min`, remembered per user,
   applied to every hours figure on Timeline, Hours grid, day sheet and totals
   (and to the Excel file, see 6). One helper; no screen formats hours itself.
5. **Easier names everywhere**: the six names above replace the old ones on
   every Timesheets screen (Timeline tiles, Hours grid, day sheet, one-person
   view, Exceptions where they appear, Close & send to payroll labels that show
   the same measures, the overtime desk labels in `pb_hr_workforce` if they use
   the old names), in the lessons (`learn_manifest.py`, en + vi) and in Excel.
   Grep for every old name incl. translations; list what you changed and what
   you deliberately left (other products' screens).
6. **Excel that matches the screen**: "Download Excel" exports what is on
   screen — the same period, filters, people, the measures switched on (and
   Overall / Clock times when on), the same names, the same hours style, times
   as real time cells formatted `hh:mm AM/PM`, dates as real dates. Keep the
   existing fuller workbook reachable as "Full report" if it carries sheets
   payroll teams rely on (check `attendance_export.py` and its tests; do not
   break the nine-sheet November reconciliation).
7. Small leftover from stage 3: "Fix on Exceptions" from the day sheet opens
   Exceptions filtered to that person AND that single day.

Performance: the grid must stay fast for 400 people × a month — measure server
time and query count before and after; no per-cell queries.

Access: unchanged — the grid shows only people the caller may see; verify by
RPC as employee, line manager, other company.

## Prove

- Tests for every new server path and the hours helper; run the suites of
  `pb_time_hub`, `pb_hr_workforce`, `pb_attendance_flow`, `pb_close`,
  `pb_wf_kit`, `pb_ess_workforce`, `pb_attendance_policy` before and after;
  compare failures BY NAME; nothing new may fail.
- Chrome on `ts_s4_walk` at 1440, 1280 and 390 px, English and Vietnamese, as
  HR officer: every button combination, Overall, Clock times, the switch, Excel
  opened and read cell by cell against the screen, keyboard only, empty period,
  loading and error states. Measure contrast. Console clean. Delete screenshots.
- Bump manifest versions of every module changed (above stage 3's numbers).

## Report

Write `docs/handovers/timesheets/STAGE4_REPORT.md` (short) with: what was built
per item, decisions you had to take, test counts before/after with differing
names, timings, what was not done and why, modules + versions, the walk DB's
logins and demo cases. Final message to me: the same in short form.
