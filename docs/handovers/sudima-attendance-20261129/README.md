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
No shared application feature is needed for this configuration.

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
