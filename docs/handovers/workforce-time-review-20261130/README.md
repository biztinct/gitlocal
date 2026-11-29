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

Validation uses isolated pb_time_review_test_20261129 (copy of p0clone), with all
cron jobs disabled. Functional tests cover cumulative ceiling preview, no writes,
company/persona security, full export beyond page limit, literal employee names,
leap February and unchanged fortnight dates. Shared design gates and existing
schedule/time tests were run. The old Team Approvals title assertion was updated
for the already-existing redirect to the unified approvals inbox.

Deployment and live browser evidence will be recorded after verification.
