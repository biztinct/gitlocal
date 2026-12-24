# P1B practice company seed and check report

Run from the worktree root on the local demo copy with outgoing mail and scheduled jobs disabled.
Export `HV_PASSWORD` privately for the three practice logins. Keep it out of files and shell history.

```sh
~/odoo19/venv/bin/python ~/odoo19/odoo/odoo-bin shell -c ~/odoo19/odoo-local.conf \
  --addons-path="$HOME/odoo19/odoo/addons,$HOME/odoo19/odoo/odoo/addons,$PWD" \
  -d hv_demo --no-http < tools/help-video/seed/seed.py
```

The seed creates DEMO Sunrise Trading, its Vietnam calendar, four Sales employees, three logins, manager approvals, four leave grants, two approved absences, Lan’s contract, three payslips, 15 shifts and closed clock times with one missing day. It adds Vietnamese and Indonesian to every website and keeps each default language.

## Checks

1. `python3 -m py_compile tools/help-video/seed/seed.py` passed.
2. All models and fields were confirmed. See source lines in the script. Stock paths start at `~/odoo19/odoo/addons` or `~/odoo19/odoo/odoo/addons`. Other paths start at the repository root.
3. Earnings of 19,030,000 less deductions of 2,311,500 give 16,718,500 VND. Annual leave is 12 − 3 = 9 days.
4. The credential grep found only lines reading `HV_PASSWORD`. No secret is stored.

Company import mode prevents automatic installation during the transaction. Login invitations and leave meetings are disabled. Fast creation skips new requests and backdating checks for previously approved leave. Hoa and Minh use elevated model approvals. Grants extend across New Year only to cover the examples. The contract starts open. Fixed payslip lines and direct `done` status avoid payroll processing. Earlier shifts use the acknowledgment method with a simulated time before work.

Simulations passed for 3,653 dates, 383 repeated rosters, five rollback guards and five portal mismatches. The payslip domain and net method used simulated records.

The orchestrator must run twice on `hv_demo`, compare `HV SEED OK` summaries and check the employee pages. Restore the verified snapshot between recordings.
