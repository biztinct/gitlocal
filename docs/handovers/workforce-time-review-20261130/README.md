# Attendance period review

Implements the approved Time workspace design using the actual shared filter
panel, Inter typography, pbim tokens, Lucide icons and WfDrawer chassis.

- Timeline and Hours grid share Week, Fortnight and calendar Month periods.
- Read-only period facade scopes employees to allowed companies and attendance
  officers; search/facets use pb.filter.mixin. Pages contain 100 people; period
  totals, calendar summaries and XLSX exports include all matching employees.
- Normal hours use the existing week-entry calculation hook. Policy attendance
  uses the roster work date and the stored calculated normal hours.
- Draft/submitted excess is a preview, allocated by employee/date/request ID.
  Approved usage reserves capacity first. Pending earlier requests participate
  even outside the displayed dates. Night premium is shown separately because
  it overlaps worked time. No split, state, payment or payroll record is written.
- Workbook: employee summary, daily detail, review items, definitions. Numeric
  hours, frozen headings, filters and formula-injection protection.
- Roster has an explicit date slider/arrows plus month overview. Existing weekly
  copy and publish remain in Week/Fortnight to preserve their approval contract.
- Existing weekly editing, corrections, imports, time clocks and approvals stay
  reachable. No manual workshop/cash hours are inferred.

Validation used isolated pb_time_review_test_20261129 (copy of p0clone).
Cron jobs were initially disabled; module upgrade reactivated jobs, so they were
disabled again and the test database and its filestore were removed after testing. Functional tests cover cumulative ceiling preview, no writes,
company/persona security, full export beyond page limit, literal employee names,
leap February and unchanged fortnight dates. Shared design gates and existing
schedule/time tests were run. The old Team Approvals title assertion was updated
for the already-existing redirect to the unified approvals inbox.

## Deployment and verification

Implementation: `445b4766f`; runtime template/drawer fix: `01e204756`.
The latter is the final deployed application commit. Both were pushed to 19.1.

- Normal release `/tmp/pbrel-20261129-130834-98905`: all five active databases
  passed upgrades, asset warming and health checks.
- UI follow-up `/tmp/pbrel-20261129-131318-761`: all five passed; no restart.
- Targets: payobook, payobook_template, p0clone, rize, sudima.
- Installed versions: pb_time_hub 19.0.1.6.0, pb_schedule 19.0.1.11.0,
  pb_mission 19.0.1.14.1.
- Final parity audit: all 213 tracked custom-module trees match the combined
  repository state; installed custom-module versions match in all five databases.
  The existing runtime Windows installer ZIP was preserved. ABM was untouched.
- Regression suite plus focused reruns passed after correcting the month helper,
  template expression and static gate issues discovered during verification.
- Live read-only November verification: 678 employees, 30 days, disjoint pages,
  daily/period totals consistent; XLSX has four sheets and all 678 employees.
- Chrome on Sudima: shared filters, clearing a department, searching employee 586,
  month Hours grid, estimated-excess measure, pinned grid scrolling, cell drawer,
  month Timeline and day drawer verified. Inter font and shared Payobook styling
  confirmed visually. No console errors after the runtime fix.
- Browser export produced Attendance-2026-11-01-to-2026-11-30.xlsx (769,348 bytes).
  The download was intercepted in memory for QA; no employee workbook was retained.
- Roster fortnight showed 16–29 November, 14 columns and full rightward scrolling;
  Month showed 1–30 November, 30 columns and full rightward scrolling.
- Live November snapshot: 97,747.49 normal hours, 41,237.51 recorded OT,
  19,644.28 estimated excess, zero approved bonus, 1,419 days to review.
  These are received/posted records, not an assertion of payroll readiness.
- Screenshots were inspected in memory; no screenshot or PNG test files were saved.

The new views are read-only. Existing weekly edit, correction and approval doors
remain available. Pending excess is an estimate under configured ceilings, not a
new payment entitlement. Manual workshop/cash hours still require their existing
recording and approval process.

