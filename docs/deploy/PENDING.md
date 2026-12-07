# Shared deployment log

Codex, Claude and other operators use this log on branch 19.1. Use Sydney dates and times. Keep entries free of credentials and customer data.

## Pending

| Change | State and remaining checks | Commit or draft | Modules and targets | Last update or approval |
|---|---|---|---|---|
| Settings in place, part 2a: twelve plain lists (pay bands, hiring scoring/checks/joiner papers, per-diem, trip categories, claim limits, goal years, question library, who looks after messages, exchange rates, companies) edited as rows on the Settings page | Ready after checks. Local tests (same failing names as before, none new), local walks in English and Vietnamese at three widths, and the server test copy (all lists edited, archived and undone; copy dropped) passed. Releasing now. Because it changes the Pay module, it also carries the Pay Review help below, so Learn goes with it. | [Change](https://github.com/biztinct/gitlocal/commit/55f79163b) | pb_settings, pb_guided_studio, pb_pay (+ pb_learn for the Pay Review help); all five sites except abm | 8 December 2026, 2:50 am — Claude |
| Pay Review help in English and Vietnamese | Clone checks passed. All four help cards appeared through People and when Pay Review opened directly, in English at desktop width and Vietnamese at phone width. Switching to Bands and back also selected the correct help. The nine-step lesson, quiz and approval answer passed the earlier clone checks. Awaiting live release. | [Help and lesson](https://github.com/biztinct/gitlocal/commit/f05a693c2), [direct route fix](https://github.com/biztinct/gitlocal/commit/9bba8b087) | Pay and Learn on the five active databases where installed | 7 December 2026 |

## Released

| Change | Released in Sydney | Version and verification |
|---|---|---|
| Settings in place, part 1: company, email sender, branding, Zoho sign-on, demo data, overtime ceilings, kinds of leave and job structure changed right on the Settings page | 8 December 2026, 1:10 am | [Released version](https://github.com/biztinct/gitlocal/commit/5d7225da9). pb_settings 19.0.1.15.0, pb_guided_studio 19.0.1.7.0, pb_leave_setup 19.0.1.3.3, pb_org_structure 19.0.1.1.0, pb_payroll_ai_insights 19.0.3.14.8 on all five databases; pb_demo_seed 19.0.1.4.0 on payobook and rize. Files identical, server log clean, payobook.com looked at (nothing pressed). |
| Demo-spam bot addresses blocked at the web server (four addresses, every site) | 7 December 2026, 9:32 pm | Server setting only, no code release. Bots now refused with "Forbidden"; payobook.com, rize and the demo form checked available after. Owner asked in conversation. |
| Demo form: each address has its own limit; spam leads and stuck alert emails removed (owner-approved) | 7 December 2026, 9:17 pm | [Released version](https://github.com/biztinct/gitlocal/commit/3dc49c453). pb_demo_portal 19.0.1.7.2 on payobook (only database with it); copy of removed records kept on the server. |
| Settings: Vietnam tax wording on Insurance & Tax | 7 December 2026, 9:00 pm | [Released version](https://github.com/biztinct/gitlocal/commit/8c9c09939). pb_settings 19.0.1.14.1 on all five databases; server log clean. |
| Settings redesign phase 5: Learn practice copy, "Set up a new company" walkthrough, PayAI wording, tax and Workforce done rules | 7 December 2026, 8:40 am | [Released version](https://github.com/biztinct/gitlocal/commit/56571250c). Five database upgrades, versions and file checks passed. |
| Records Desk help, lesson and answer | 7 December 2026, 9:53 pm | [Released version](https://github.com/biztinct/gitlocal/commit/bc6c579bb41e0de68be6426ccac5ee12f097fd1a). Five database upgrades and availability checks passed. |

Add one pending row per independently releasable change. Mark it ready only after the required clone checks. Record any owner hold, failed attempt, or one-time approval beside its row. Move a row to Released after verifying the live result.

The [October deployment log](2026-10-deployment-log.md) preserves the earlier release decisions and receipts. The release rules from that period are historical.
