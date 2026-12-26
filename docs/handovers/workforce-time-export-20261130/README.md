# Attendance Excel follow-up

User-approved layout: keep the four existing worksheets and add Daily Regular
(normal hours) plus Daily Overtime (date and weekday above Regular / Bonus).
No separate Daily Bonus worksheet.

Every worksheet now carries the selected period at the top. Daily matrices keep
employee code, name and department pinned, use decimal hours, include all filtered
employees and have date and employee totals. Grey marks Sunday; amber marks a
configured holiday and takes priority. Holiday headers indicate applicability to
at least one included person; body cells follow each employee's holiday scope.
Missing daily records are blank, distinct from recorded zero hours.

Daily Overtime uses stored approved splits for approved requests and the existing
read-only ceiling estimate for pending requests. Night premium is excluded because
it overlaps worked time. These exports neither approve requests nor post payroll.
The Definitions worksheet and the Daily Overtime banner explain these semantics.

Workforce > Settings now includes Overtime Ceilings under Overtime rules. The card
opens the existing configuration action with its existing permissions. It is only
shown when that action exists and the user is an attendance manager or administrator.

Tests cover full filtered export beyond the display limit, period headers on all
six worksheets, date/day/subcolumn structure, mixed pending and approved splits,
night exclusion, blank dates, totals, distinct Sunday/holiday shading, and literal
employee names that begin with an equals sign.

Validation: 84 isolated Odoo post-tests passed (zero failures/errors). All six
worksheets were rendered through LibreOffice and visually inspected with a
synthetic example, including mixed approved/pending OT and a configured holiday.
The test database, filestore and rendered screenshot files were removed.

Deployed application commit: 90781e81b. Release
`pbrel-20261130-001244-59198` completed successfully on payobook,
payobook_template, p0clone, rize and sudima. pb_time_hub is 19.0.1.6.1;
pb_settings had an asset-only change. All existing cron active counts were preserved.
All 213 custom-module trees and installed versions match the combined repository
state. ABM was untouched.

Live Sudima November export: 678 employees; all six worksheets have the period
heading. Daily Regular spans A:AH and Daily Overtime A:BM (30 days plus totals);
both contain all 678 employees. File size at verification: 990,277 bytes.
Chrome verified Workforce > Settings > Overtime Ceilings > Open reaches the
existing cap configuration, showing 4 daily / 40 monthly / 200 annual / 300 special.
No configuration values were changed.
Chrome's Download Excel button returned the same 990,277-byte November XLSX,
with the correct filename and MIME type; browser console errors: none.
The download was intercepted in memory for QA. No customer workbook or browser
screenshots were saved. The temporary QA browser session was logged out.
