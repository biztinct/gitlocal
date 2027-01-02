# TIMESHEETS stage 3 — second independent check (after fix round 1 AND the merge onto stage 2)

Another agent started you: do your brief, do not ask anyone to choose a route,
do not start agents of your own. **Do not commit, push, deploy or touch any
server. Do not fix product code: report.** You write ONE file:
`docs/handovers/timesheets/STAGE3_CHECK2.md`.

Worktree `/Users/adity/Documents/GitHub/gitlocal-timesheets-s3`, branch
`timesheets-s3`: ONE commit "TIMESHEETS S3…" on top of `origin/19.1`. Main now
contains stage 2 (released today: Convert to leave / Mark as day off / Mark as
absent on the Exceptions row, row identifiers that include the shift). The
orchestrator resolved the rebase conflicts by hand (five manifests,
`pb_attendance_flow/static/src/js/pb_attendance_flow.js` around `dayLabel` /
`rowKey`, `pb_attendance_flow/i18n/vi_VN.po`,
`pb_attendance_policy/tests/__init__.py`); many other files merged
automatically. Compare with `git diff origin/19.1`.

Local system `~/odoo19`; base DB `or8_walk`; walk DBs `ts_s3_walk` (stage 3,
pre-merge code) and `ts_s2_walk` (stage 2) — copy, never change. Your DBs
`ts_s3c2_*`, dropped at the end. In the shared scratch folder
`/private/tmp/claude-502/s/140109398410/scratchpad` make your own subfolder and
do not overwrite other files.

Read: `STAGE3_CHECK.md` (first check), `STAGE3_FIX_BRIEF.md` (what was ordered),
"Fix round 1" in `STAGE3_REPORT.md` (claims, unproven).

## Prove or break

1. **The merge.** Stage 2's Exceptions actions still work on the merged code:
   fix times, convert to leave (officer and line manager), day off, absent,
   undo, bulk, a two-shift day (row keys), the refusal sentences and their
   dates. Stage 3's day view / formats still work. Look for anything stage 2
   added that still shows a 24-hour time, ISO or US date, or uses its own zone
   ladder instead of `hr.attendance._pb_local_tz` (e.g. the local-day logic in
   `attendance_day_actions.py`, the waiting-leave hide for a Sydney worker).
   Full suites of `pb_attendance_flow`, `pb_attendance_policy`, `pb_close`,
   `pb_time_hub`, `pb_timeoff`, `pb_wf_kit`, `pb_hr_workforce`, `pb_clock`,
   `pb_ess_workforce`, `pb_filter_kit`, `pb_me_attendance_review`,
   `biz_approval_workflow` on the merged code vs plain `origin/19.1`; compare
   failures BY NAME; anything failing only on the merged code is a finding.
2. **The zone rule (most important).** New rule: attendance policy zone →
   person's own zone → work schedule → company schedule → UTC, in ONE helper,
   overridden in `pb_attendance_policy/models/attendance_zone.py`. On a copy of
   the base DB, origin/19.1 vs merged code, every person-day over three months:
   pay figures (must be identical — any difference blocks), the day a punch
   belongs to, hours per day/week, exceptions listed, shown times. The builder
   says exceptions change for people whose policy zone differs from their own
   zone (36 false "missing punch" gone, 14 real ones newly shown): verify each
   direction with examples and say whether the new list is the right one (does
   it now agree with what pay counts?). Stage 1 fix-times and stage 2 actions
   store the right UTC moment / act on the right day under the new rule,
   including a row created before the upgrade (a waiting fix made under the old
   rule: still shown on the right day, approvable). The CLOSE lock
   (`pb_close` `_local_day`) change: can a day that was locked become unlocked,
   or the reverse, for any person? The builder notes screens use the person's
   CURRENT rules while pay uses each shift's rules — find a case where they
   differ and say how bad it is.
3. **Fix round items** N3–N9, the two Vietnamese words, and the portal
   "Request a fix" form (three lists: hour, minutes, AM/PM): 12 AM / 12 PM
   edges, a time after midnight on a night shift, missing AM/PM, tampered
   values by direct POST, the zone line, stored UTC value. Portal access: only
   the person's own days.
4. **Day view** quick re-check: totals vs Timeline tile under each focus choice;
   access by RPC as employee / other team's manager / other company.
5. **Upgrade** a base copy from origin/19.1 to the merged code for all changed
   modules: no new errors; time it.
6. **Chrome** at 1440 and 390 px, English and Vietnamese, as HR officer, line
   manager (My team / portal), employee (portal): Timeline, day view, Hours
   grid, Exceptions (with stage 2 actions), Import, Time clocks, Excel file,
   portal Timesheet / Clock / Request a fix. Six other screens using
   `pb_wf_kit` / `pb_filter_kit` for breakage. Keyboard through the drawer.
   - **White-label rule (owner, standing): the word "Odoo" must never appear in
     anything a user can see** — any occurrence is a finding.
   - Very easy English; contrast 4.5:1 / 3:1; visible focus; no overflow.
   - Console errors. Delete screenshots.

## Report

`STAGE3_CHECK2.md`: verdict first (**ship** / **fix first**); each finding marked
"blocks release" or "can follow later", most serious first, with what you did,
what happened, what should happen, file:line, confidence; new vs older; what
you did NOT check; test counts by module and differing test names.

Final message: verdict, findings in short form with block / can-follow, not
checked, DBs dropped.
