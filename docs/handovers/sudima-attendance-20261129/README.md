# Sudima attendance posting — 29 November 2026

Owner requested posting retained punches into employee attendance, investigating
161 people without working weeks, and readable normal/overtime records. Owner
selected operational attendance from 1 November and requested September/October
historical attendance without using it in payroll.

Read-only source audit found 678 active employee profiles, 517 existing working
weeks and 161 missing. The latter are 91 current people, 7 source leavers and
63 outside the latest employee list. Five client PCs have successful recent
reports. Test connector 1 is not a live client source.

Seventy of the 91 current people have strong November day-shift evidence:
at least ten complete daily pairs, at least 80% day-like pairs, and at least
two observations of every Monday–Saturday. Assign the client-confirmed
07:30–16:30 working week, Sunday rest. The remaining 21 need review; never
invent their missing punches or night rotation. Seventy older/leaver profiles
are not automatically added to current payroll or future scheduling.

Configuration script defaults to rollback and has separate resumable phases.
It uses the same assignment, roster publication/calculation, connector switch
and formula settings methods/fields available from the existing front end.
The business configuration uses existing UI workflows. The first large backfill
also exposed a shared processing gap: the old cron attempted the whole backlog
in one transaction. The released job now saves each result, honours the Odoo
cron time budget, and resumes the oldest unchecked rows first. Incomplete
punches do not starve other employees. Only published shifts using an active
calculation policy enter this job; other tenants' attendance rules are unchanged.
A company/person/time index speeds retained-punch lookup. Policy roster forms
show their calculated hours and last automatic check, without the unrelated
manual-attendance section falsely showing Absent/zero hours.

* Assign the 70 new supported weeks from today using Workforce setup, preserving
  the existing 504 current employees' approved weeks. Historical dates use
  explicit dated roster rows; the setup wizard's past-date guard is not bypassed.
* Reconstruct September/October only on dates with actual source evidence.
  Use the confirmed rules and label these reconstructed rows as historical review.
  November and December receive scheduled days through 27 December.
* Outside-window/overnight/early-shift punches and taps separated by less than
  two minutes stay in roster review. A single punch cannot produce attendance.
* Publish supported dates and calculate first/last punches through the policy.
  Overtime requests remain draft/unapproved. No cash/excess-payment feature added.
* Enable accepted-record publication on the five client connectors only.
* Set scheme 7844's clock sourcing date to 1 November. September/October stay
  in `before` mode, preserving workbook-based pay. Do not calculate a pay run.
* Hash-protect payslips, runs, lines, contracts, recurring components, formula
  rules, leave and leave allocations. VNATT and VNATTPLUS remain as instructed.

Private plans, employee evidence, receipts and progress belong under
`/odoo/backups/sudima-posting-20261129` and the untracked local
`outputs/sudima-posting-20261129`, not in git.

UI routes: Workforce setup step 3 for assignments; step 6 for connector
switches; Workforce > Schedule / Roster review for dated shift publication
and calculation detail; Workforce > Time > Week Grid for normal-hour entries
and overtime rows; payroll scheme Connect/Settings for Hours from clocks from.
Roster forms show worked hours, unpaid breaks, lateness deduction, normal and OT.

Pre-application verification: 40 representative roster cases exercised across
months, existing/new assignments, normal/rest days, one-punch and review cases.
11 generated attendance records validated their retained calculation proof,
then the transaction rolled back. Assignment and clock-start settings also
passed rollback verification, with all eight protected table digests unchanged.

Shared release: `db78b0d6b`, run `/tmp/pbrel-sudima-posting-20261129`, completed
successfully on `payobook`, `payobook_template`, `p0clone`, `rize`, and `sudima`.
`pb_clock` is 19.0.1.6.1 and `pb_attendance_policy` is 19.0.1.2.1 on all five.
All 213 custom-module trees and installed versions match the combined branch;
the existing Windows installer ZIP, intentionally outside git, was preserved.
The retired ABM database/hostname were not changed.

Regression coverage: the full 140-test connector/policy run passed all business
tests. Two pre-existing alert-label tests depended on the real date despite
fixed November fixtures; their helper now uses the fixture clock while saving
the labels. All 17 alert tests passed on rerun. The new queue tests cover batch
limits, resumption, time-budget yield, failed rows, later rows and duplicate
prevention. All five deployed module upgrades completed without errors; live
site checks passed (template internally 200, deliberately public 404).

Working-week result: 70 supported new assignments; 91 profiles still unassigned,
of which 21 are current employees and 70 are older/leaver profiles. Ten of the
21 have no November punches; eleven have incomplete/unusual day patterns. The
private HTML review lists codes, names, departments, weekday evidence, median
first/last times and recommendations. No absence was assumed to be a rest day.

Chrome checks after deployment: Time > Week Grid shows separate normal and OT
hours in September and November. Selecting a department avoids the existing
200-person list limit. Clicking a day opens Regular hours and the draft OT
breakdown. The policy roster form shows the retained calculation detail and no
longer displays the conflicting legacy Absent section. No OT was submitted or
approved during testing.

Additional live checks found two presentation gaps. The clock setup summary
called overdue but enabled client PCs "switched off" because the separate test
PC was disabled; it now names the overdue-contact condition. Policy-generated
Saturday overtime was stored correctly but hidden by the generic grid's
Monday-Friday filter. The policy extension now displays generated overtime on
its roster day and makes that sealed value read-only, with a correction
instruction. Generic manually entered attendance retains its existing behavior.

Historical reconstruction also includes the 13 older employee profiles which
already had accepted working weeks, only for September/October punch dates.
It does not create November/future rosters for these people. September yielded
1,898 attendance records for 86 people. November yielded 12,354 attendance
records for 574 current employees; 1,419 published dates require review (978
with no punches, 439 with one punch, and two with no overlap with the shift).
These are calculation results, not an approval or payroll-ready declaration.

The owner confirmed that the factory was closed on 24 November. All 574 roster
notes now state that fact and retain paid/unpaid/holiday treatment as pending.
No holiday, leave entry, paid hours or deduction was invented for the closure.
November still has 190 unmatched punches across 15 clock codes; those need
employee matching in Time clocks. The client PCs' last contacts differ; do not
describe all of them as currently online simply because they have synced before.

October completed with 14,498 attendance records for 578 people (including
322 historical records from older profiles); 336 published dates require
review. Across September–November there are 28,750 calculated attendance
records before resuming the normal cron. All protected payroll/contract/leave
table digests stayed unchanged in every apply phase. Every test-laptop punch
also has an exact client-PC counterpart; it contributes no unique evidence.

Pre-release follow-up tests: 26 policy tests (including Saturday grid display)
and all five clock setup tests pass. Seventeen of the eighteen legacy Week
Grid tests pass; the older direct approval test conflicts with the installed
weekly-timesheet freeze after submission. The identical failure was reproduced
on the unchanged deployed code. Do not weaken the weekly approval lock to make
that obsolete direct approval path pass; this release changes no approval flow.

Final deployment and verification:

* Release `aa4fafc19`, `/tmp/pbrel-20261129-113603-71187`, succeeded on all
  five active databases with zero upgrade errors. Policy 19.0.1.2.2 and setup
  19.0.1.8.1 are installed everywhere they were already installed. All 213
  custom-module trees and installed versions match the combined repository;
  the existing connector installer ZIP is preserved. ABM remains untouched.
* The verifier checked all 28,750 stored calculation proofs, found no duplicate
  calculated employee/day attendance, revalidated 42 representative cases
  against live sources and checked 43 weekly-grid cells against their stored
  normal/OT records. September/October are `before`, November is `clock`.
* Chrome verified November and October weekly grids, the Saturday calculated
  OT breakdown and read-only correction instruction, 91 missing working weeks,
  the factual closure note, and overdue-contact labels on the clock screen.
  No browser console errors. Example: NHIEN's 2–8 November week displays 48
  normal hours and 24.15 OT; Saturday contributes 8 normal and 4.02 OT hours.
  Draft OT is not approved pay. No approval was performed during testing.
* Policy cron 100 was restored active and triggered at 11:38:37 UTC. Its
  saved checks advanced from 43 to 198 to 315; intake cron 91 stays active.
  This verifies automatic progress rather than merely an enabled switch.
* November full-month readiness is still blocked by unfinished shifts, missing
  punches, 21 current people without rosters, punches on unscheduled days and
  unapproved OT. Closure pay treatment and allowance entitlements remain pending.
* The temporary QA account is disabled, its original groups/language restored,
  its password rotated and the private login file removed. The browser is
  logged out. The dedicated test database, its filestore and temporary dump
  were removed. No screenshots/PNGs were generated by this test run.

Final private evidence: `verification.json`, `deployment-parity.json`,
`cron-restored.json`, and `Sudima_Working_Week_Review.html` in the local output
directory. Server receipts and pre-change/fresh deployment backups are retained.
