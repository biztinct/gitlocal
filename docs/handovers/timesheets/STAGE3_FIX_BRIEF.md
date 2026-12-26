# TIMESHEETS stage 3 — fix round 1

Another agent started you: do your brief, do not ask anyone to choose a route,
do not start agents of your own. **Do not commit, push, deploy or touch any
server.** Work only in `/Users/adity/Documents/GitHub/gitlocal-timesheets-s3`
(branch `timesheets-s3`, stage 3 uncommitted on an older origin/19.1 — do not
rebase, I do that). Local system `~/odoo19`; walk DB `ts_s3_walk` (keep,
upgrade); your DBs `ts_s3f_*`, dropped at the end. Leave `ts_s2*` alone.

Read first: `docs/handovers/timesheets/STAGE3_CHECK.md` (findings N1–N9 with
files and lines), then `STAGE3_BRIEF.md`, `STAGE3_REPORT.md`, `STAGE3_DETAIL.md`.

Standing owner rules: the word "Odoo" never appears in a user-visible string
(technical identifiers untouched). User text in very easy English, short, with
Vietnamese in each module's `vi_VN.po`.

## Z — the zone rule (N1, N2). Decision taken on the owner's behalf

Live data (read-only count, 19 Dec): the person's own zone has drifted for real
people — sudima 2 people show Australia/Sydney while their schedule and site are
Asia/Ho_Chi_Minh; rize 3 show Sydney vs Asia/Kolkata; payobook about 24. The
person's own zone is set silently by browser sign-in / login linking, so it must
not be the first thing that decides a shown clock time.

**New single rule: the screen shows what pay uses.** Pay
(`pb.clock.payroll._tz`, `pb_attendance_policy/models/clock_payroll.py:86`)
reads: the person's attendance policy zone → else the shift ladder
(`_pb_shift_tzname`: person → schedule → user → UTC). Make
`hr.attendance._pb_local_tz` (the ONE helper, `pb_hr_workforce`) resolve the
same way: where `pb_attendance_policy` is installed, an override there puts the
person's attendance policy zone FIRST, then falls back to the existing ladder
(person's own zone → company work schedule zone → UTC). No second ladder
anywhere: every screen, the Excel file, the week entry form, import, the stage 1
fix-times code and the zone label go through `_pb_local_tz`. If pay's own `_tz`
and `_pb_local_tz` can differ for any person after this, say exactly when, and
close the gap unless that changes a pay figure (never change a pay figure —
report instead).

Keep the per-call cache correct and cheap (one policy read per batch, not per
person-day; re-time the 400-person day).

Measure and report, on a copy of the base DB and on `ts_s3_walk`, old
origin/19.1 code vs the new rule, for every person-day of three months: shown
clock-in/out, the day a punch belongs to, hours per day/week, exceptions listed,
pay figures. Expected: pay figures identical; shown times now equal to what pay
used. List who changes and by how much.

The zone label users see ("Times shown in … time") must name the zone really
used. N2 (Excel "Clock records" dropping raw taps when zones differ) must be
impossible afterwards — add a test with a person whose own zone differs from the
policy zone, including a night shift and a Sydney daylight-saving day.

Tests for: policy zone wins over a drifted person zone; no policy → person →
schedule → UTC; junk zone name → UTC; stage 1 fix-times stores the right UTC
moment under the new rule.

## Others

- **N3** grey text in the day view ≥ 4.5:1 (measure after).
- **N4** day view column heading translatable + Vietnamese.
- **N5** Vietnamese dates: ONE style everywhere stage 3 touches, through the one
  formatter (week picker month names included — the older English month in the
  Vietnamese week picker is fixed here too).
- **N6** the day view follows the Timeline's "Needs review" / "With entries"
  choice, so its people match the tile.
- **N7** Excel "Period" line in the one date format.
- **N8** phone width: clock-in and clock-out stay visible in the day view
  (stack or pin the columns; no sideways scroll hiding them).
- **N9** "next day" mark on the row's shift text for night shifts.
- Two older wrong Vietnamese strings on the Exceptions screen: the minutes
  label translated as "tôi" (chip reads "40tôi") and "late this week"
  translated as "this weekend". Fix the msgstr only. Do NOT touch Exceptions
  row templates, `attendance_fix.py` or `attendance_day_*.py` (stage 2 owns
  them and is merging).
- Portal "Request a fix" form: if it can show and take times as `07:30 AM`
  with a simple picker without a rewrite, do it; otherwise leave it and say why.

Leave alone: line managers and Timesheets access, tour pop-ups, wider
untranslated Timesheets words (list them in the report for a later pass).

## Prove

New tests pass; the ten suites of the check show the same 23 old failures by
name; Chrome at 1440 and 390 px in English and Vietnamese, console clean,
screenshots deleted; manifest versions bumped for every module changed.

Append "Fix round 1" to `STAGE3_REPORT.md`. Final message: per item what was
done, the zone impact table, test counts, not done and why, modules + versions.
