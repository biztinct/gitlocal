# TIMEOFF2 — close-out (the SECOND release: P5 only)

P1–P4 were released to all five databases on 2026-12-09 20:19 Sydney (commit `7d38a537e`, `pb_timeoff`
19.0.1.20.0 — owner ruling O8). This note covers the release that remains: **P5 only**, on top of what is live.
Built and tested locally (worktree `timeoff2`); nothing was pushed or released by the builder.

## 1. What the second release brings (plain words)

- TIME OFF gets its last two tabs: **Leave records** (a year summary per person, every entry newest first, a year
  switch, a download) and **Reports** (five figures, taken and left by department, month by month, by kind of leave,
  days to use before the cut-off with a Remind button, "No break lately", and — only for people who can see pay — the
  value of annual leave not yet taken).
- **Change a balance**: HR adds days (an ordinary approved allocation) or takes days away (a "Balance correction" with a
  reason). A correction lowers the balance everywhere it is read: Balances, the person panel, My Leave, both request
  panels and the system's own check when someone asks for leave. Undo = the days added back, once.
- Overview's fourth quiet number "Days that will expire by <cut-off>", and the quiet line "N people have no Country of
  Work set; their company's country is used" on the shared filter line.
- Leave calendar › By person: "too many people off" is judged per department (it never lit up before).
- Calendar › Leave calendar opens a request read-only (no Save / Discard).
- Vietnamese and Indonesian for all of it; Indonesian for the older TIME OFF strings; the rest of the Holidays screen in
  both languages.

## 2. Modules and versions changed since `7d38a537e`

| Module | Live now | This release | What changed |
|---|---|---|---|
| `pb_timeoff` | 19.0.1.20.0 | **19.0.1.21.0** | new table, stock balance override, Leave records + Reports tabs, Change a balance, A10 line, A20 mark, read-only request form, Holidays screen language, `.po` |
| `pb_ess_workforce` | 19.0.1.7.0 | **19.0.1.7.1** | My Leave's balance follows a correction; "Taken away by HR" step on the employee's request form (portal template) |
| `pb_leave_setup` | 19.0.1.3.4 | **19.0.1.3.5** | the employee tile reads the balance itself (a correction lowers it) |
| `pb_hiring` | 19.0.2.31.9 | **19.0.2.31.10** | Calendar opens a leave request in Time Off's read-only form |
| `pb_learn` | 19.0.20.13.40 | **19.0.20.13.41** | anchors `wf-leave-records`, `wf-leave-reports` (reserved); L21 / sc_wftime wording; the practice copy draws six tabs |

No other module changed. `docs/tutorial_poc/author/data.js` (the Learn source) changed and is not deployed.

## 3. Data shape

- **New table `pb_leave_correction`** (model `pb.leave.correction`): employee, kind of leave, company, change (`add` /
  `remove`), days (> 0), reason, date, allocation (for `add`), undoes (for an undo; unique). Created EMPTY by the upgrade.
  Access: time off officers read + create; HR managers and payroll managers read; nobody edits or deletes (the model
  refuses); one company rule.
- New view `pb_timeoff.hr_leave_view_form_read_only` (priority 99, never the default form).
- New assets: `timeoff_records.js/.xml/.scss` (listed in the manifest).
- **No migration, no stored field, no data written by the upgrade.** Silent-upgrade test (released code → this code):
  every `hr.leave`, every allocation, every holiday row and the message / mail / notification / tracking / bus /
  activity / carry-log counts identical before and after, on a fresh copy and on the 4,520-person seeded copy
  (`TIMEOFF2_P5_REPORT.md` §T0).

## 4. Release

Tier: **normal** — new code and one new empty table, no data change at upgrade. The balance override only acts when a
correction row exists, and there are none until HR saves one. (If the owner prefers, "risky" costs only the time of the
fresh dumps; nothing here needs them.)

```
tools/release.sh normal pb_timeoff,pb_ess_workforce,pb_leave_setup,pb_hiring,pb_learn upgrade
```

All five databases (`payobook`, `payobook_template`, `p0clone`, `rize`, `sudima`) — one addons directory serves them all.
Never `abm`. The script handles the order (dependencies upgrade `pb_timeoff` before `pb_ess_workforce` /
`pb_leave_setup`), the asset purge and the restart (code translations need the restart). Before releasing: rebase on the
latest `origin/19.1`, push `HEAD:19.1`, add the PENDING row (combined-release rule: take every ready row).

### Per-database checks after release

1. Versions: `ir_module_module.latest_version` = the five versions above (normalise the `19.0.` prefix).
2. `SELECT count(*) FROM pb_leave_correction;` → 0.
3. Content hash of the five module trees equals the repo's (skip `__pycache__`, `*.pyc`, `.DS_Store`).
4. No new error lines for `pb_timeoff` in the server log during the upgrade.
5. Browser walk (rize first, then payobook): Workforce › Time off shows six tabs; Overview has the fourth number;
   Leave records › Vietnam (or the tenant's country) shows the year summary and Every entry; Reports loads, the money
   card shows for a payroll manager / administrator and NOT for an HR officer without pay rights; Calendar › Leave
   calendar → a name opens with no Save / Discard; one person's Balances number equals Leave records' "Left".
6. Do NOT save a test correction on rize or sudima (R12: nothing is created by hand on tenant databases). Test
   corrections only on `p0clone` / `payobook_template`, and undo them.

### Rollback

Put the five modules back at `7d38a537e` and upgrade them. The `pb_leave_correction` table stays (harmless; nothing
reads it then). **Warning:** if HR has saved any balance correction after this release, rolling back makes those days
count again (balances jump back up) — check `SELECT count(*) FROM pb_leave_correction WHERE kind = 'remove'` first and
tell HR before rolling back. Allocations added through "Add days" stay, as ordinary allocations.

## 5. Open owner decisions (plain words)

1. **Pay and attendance by the person's country.** Overtime pay rates, the overtime week grid and the timesheet
   "holiday" flag still treat a holiday of ANY country of the company as a holiday for everyone in it. Should they use
   only the person's own country's holidays? (Table in `TIMEOFF2_P4_REPORT.md`; affects companies with people in more
   than one country, e.g. rize.) Not built (ruling A24).
2. **Optional holidays** (a day a person may choose to take, India). Storing one as an ordinary holiday would move pay
   days and due dates, so it needs its own small list that pay and attendance never read. Build it or drop it? Not built.
3. **Calendars nobody works on** still receive every new holiday of their country, and each one re-counts the company's
   leave over that day. Skip them (and let the catch-up add them when someone moves onto that calendar)? Not built.
4. **A request over its balance blocks a holiday.** The system refuses to add or remove a holiday while one request
   over those dates is over its balance; the review now says who. Should HR get a guided "fix that request" path? Not built.
5. **Countries outside the list** (Hong Kong and others in the mock-up). Adding a country needs the country list and
   its currency extended. Only on request.
6. **Taking days away from an accrual plan is refused** ("builds up through an accrual plan … change the plan's
   allocation instead"): the plan's own build-up and carry-over read the same numbers, so a correction could change
   what the plan adds. Every other kind with a balance — including kinds that allow going below zero — can be
   corrected and is checked to match the system's own request check exactly. Keep this refusal?
7. **Earlier years in Leave records** show what happened in that year (given, carried in, changed by HR, expired,
   taken) but not "left": a past year-end balance is not stored anywhere. Fine?
8. **Value of leave not yet taken** uses monthly pay ÷ the pay structure's working days a month, 22 when none is set —
   the card says which. On the demo copy most people have no running contract, so the card mostly counts them as "not
   included". Is 22 the right fallback for every country?
9. **People whose Country of Work differs from their calendar's country** (P4 question 6) — moving them to their
   country's working hours changes attendance and time zone, so it stays an owner decision.
10. **The employee's own pages in Indonesian** (`pb_ess_workforce`) still lack most of their words (older debt outside
    TIME OFF). A separate sweep?
