# Shared deployment log

Codex, Claude and other operators use this log on branch 19.1. Use Sydney dates and times. Keep entries free of credentials and customer data.

## Pending

| Change | State and remaining checks | Commit or draft | Modules and targets | Last update or approval |
|---|---|---|---|---|
| Pay Review help in English and Vietnamese | Held after clone checks. All four cards and their tabs worked through People → Pay → Review in English at 1,440 pixels and Vietnamese at 390 pixels. All nine lesson steps had examples, the quiz responded, and the approval answer included its example in both languages. Opening Pay Review directly showed help for Bands instead. Correct and retest that route before release. No pay changes were submitted or applied. | [Tested draft](https://github.com/biztinct/gitlocal/commit/f05a693c2b83b2668f888c5e89fd51563db37688) | Pay and Learn on the five active databases where installed | 7 December 2026 |

## Released

| Change | Released in Sydney | Version and verification |
|---|---|---|
| Demo-spam bot addresses blocked at the web server (four addresses, every site) | 7 December 2026, 9:32 pm | Server setting only, no code release. Bots now refused with "Forbidden"; payobook.com, rize and the demo form checked available after. Owner asked in conversation. |
| Demo form: each address has its own limit; spam leads and stuck alert emails removed (owner-approved) | 7 December 2026, 9:17 pm | [Released version](https://github.com/biztinct/gitlocal/commit/3dc49c453). pb_demo_portal 19.0.1.7.2 on payobook (only database with it); copy of removed records kept on the server. |
| Settings: Vietnam tax wording on Insurance & Tax | 7 December 2026, 9:00 pm | [Released version](https://github.com/biztinct/gitlocal/commit/8c9c09939). pb_settings 19.0.1.14.1 on all five databases; server log clean. |
| Settings redesign phase 5: Learn practice copy, "Set up a new company" walkthrough, PayAI wording, tax and Workforce done rules | 7 December 2026, 8:40 am | [Released version](https://github.com/biztinct/gitlocal/commit/56571250c). Five database upgrades, versions and file checks passed. |
| Records Desk help, lesson and answer | 7 December 2026, 9:53 pm | [Released version](https://github.com/biztinct/gitlocal/commit/bc6c579bb41e0de68be6426ccac5ee12f097fd1a). Five database upgrades and availability checks passed. |

Add one pending row per independently releasable change. Mark it ready only after the required clone checks. Record any owner hold, failed attempt, or one-time approval beside its row. Move a row to Released after verifying the live result.

The [October deployment log](2026-10-deployment-log.md) preserves the earlier release decisions and receipts. The release rules from that period are historical.
