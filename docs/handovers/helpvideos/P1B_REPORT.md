Implemented P1B in [seed.py](tools/help-video/seed/seed.py), with the check report in [README.md](tools/help-video/seed/README.md).

All four requested checks passed. Additional simulations covered 3,653 dates, 383 repeated rosters and five portal error cases.

**Still pending:** The orchestrator must run the seed against `hv_demo` and verify the employee pages. Database access was unavailable in this sandbox.

No commits, pushes, deployments or package installations were made, as instructed by the brief.

## Recording follow-up

The picker offers shared types by company and work country, even without allocations. The seed removes unrelated allocations only for the four practice employees. It restricts the six shared defaults to the company with history, or the main demo company if unused. For multiple companies it uses a common work country outside the practice group where possible. Otherwise the type becomes HR-only across the recording database. The seed checks that all four people see only Annual leave and Sick leave.

Allocations have no end date. Both names have Vietnamese and Indonesian translations through the ORM. Home sums both balances, so 9 annual days plus 30 sick days still shows **39 of 42**. Showing annual leave alone requires a Home change.

Today was the extra gap. The seed records 08:00–17:00 on weekdays through today, skipping only the previous working day. On Mondays, Friday falls outside Home’s week.

The recording website gets a Payobook name and generated PNG. The logo tooltip and alt text still use its company’s name.

Static checks passed. One `HV SEED OK` line remains. No seed run, commit or push.
