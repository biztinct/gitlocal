# Shared deployment log

Codex, Claude and other operators use this log on branch 19.1. Use Sydney dates and times. Keep entries free of credentials and customer data.

## Pending

| Change | State and remaining checks | Commit or draft | Modules and targets | Last update or approval |
|---|---|---|---|---|
| Settings in place, part 3b: formula studio, approvals, integrations and mapping, documents, insurance and tax, bank layouts, group, application forms, review forms, form builder, guided setup and tenants shown inside the Settings page | Ready: local tests and walks passed; checked on Claude's server test copy (copy removed). Releasing now, in hours | [Ready version](https://github.com/biztinct/gitlocal/commit/6967d1f20) | pb_settings, pb_formula_studio, pb_approval_config, pb_integrations, pb_doc_studio, pb_statutory, pb_pay_delivery, pb_group, pb_hiring, pb_review_forms, pb_form_studio, pb_form_studio_portal, pb_blueprint, pb_tenants; all five databases (each where installed) | 8 December 2026, 7:05 am (Opus SETTINGSFLOW P8b) |

## Released

| Change | Released in Sydney | Version and verification |
|---|---|---|
| Settings in place, part 3a: the settings list shrinks to icons while a big screen is open; pay scales, journeys, report definitions, hiring set-up and countries, access and navigation, and vendors shown inside the Settings page | 8 December 2026, 5:12 am | [Released version](https://github.com/biztinct/gitlocal/commit/32e43c789). pb_settings 19.0.1.18.0, pb_hiring 19.0.2.31.4, biz_access 19.0.1.14.3 on all five databases. Files identical, server log clean after the restart, payobook.com looked at (nothing pressed). |
| Settings in place, part 2b: Learning switches and country packs, how claims are paid, calendar connections and providers, young worker rules, support access, what's new and plan, AI providers, and three lists with a side panel (announcement templates, journey checklists, goal templates) changed on the Settings page | 8 December 2026, 4:12 am | [Released version](https://github.com/biztinct/gitlocal/commit/444a8d883). pb_settings 19.0.1.17.0, pb_guided_studio 19.0.1.9.0, pb_payroll_ai_insights 19.0.3.14.9 on all five databases. Files identical, server log clean after the restart, payobook.com looked at (nothing pressed). A first try at 3:50 am waited for the server's storage tidy-up and changed nothing. |
| Settings in place, part 2a: twelve plain lists (pay bands, hiring scoring/checks/joiner papers, per-diem, trip categories, claim limits, goal years, question library, who looks after messages, exchange rates, companies) edited as rows on the Settings page | 8 December 2026, 2:52 am | [Released version](https://github.com/biztinct/gitlocal/commit/59b8f1820). pb_settings 19.0.1.16.0, pb_guided_studio 19.0.1.8.0, pb_pay 19.0.3.10.0, pb_learn 19.0.20.13.29 on all five databases. Files identical, server log clean after the restart, payobook.com looked at (nothing pressed). |
| Pay Review help in English and Vietnamese (Codex; clone-checked earlier) | 8 December 2026, 2:52 am | Carried by the Settings part 2a release, which changed the Pay module that already held it; Learn went with it. Same versions and checks as the row above. |
| Settings in place, part 1: company, email sender, branding, Zoho sign-on, demo data, overtime ceilings, kinds of leave and job structure changed right on the Settings page | 8 December 2026, 1:10 am | [Released version](https://github.com/biztinct/gitlocal/commit/5d7225da9). pb_settings 19.0.1.15.0, pb_guided_studio 19.0.1.7.0, pb_leave_setup 19.0.1.3.3, pb_org_structure 19.0.1.1.0, pb_payroll_ai_insights 19.0.3.14.8 on all five databases; pb_demo_seed 19.0.1.4.0 on payobook and rize. Files identical, server log clean, payobook.com looked at (nothing pressed). |
| Demo-spam bot addresses blocked at the web server (four addresses, every site) | 7 December 2026, 9:32 pm | Server setting only, no code release. Bots now refused with "Forbidden"; payobook.com, rize and the demo form checked available after. Owner asked in conversation. |
| Demo form: each address has its own limit; spam leads and stuck alert emails removed (owner-approved) | 7 December 2026, 9:17 pm | [Released version](https://github.com/biztinct/gitlocal/commit/3dc49c453). pb_demo_portal 19.0.1.7.2 on payobook (only database with it); copy of removed records kept on the server. |
| Settings: Vietnam tax wording on Insurance & Tax | 7 December 2026, 9:00 pm | [Released version](https://github.com/biztinct/gitlocal/commit/8c9c09939). pb_settings 19.0.1.14.1 on all five databases; server log clean. |
| Settings redesign phase 5: Learn practice copy, "Set up a new company" walkthrough, PayAI wording, tax and Workforce done rules | 7 December 2026, 8:40 am | [Released version](https://github.com/biztinct/gitlocal/commit/56571250c). Five database upgrades, versions and file checks passed. |
| Records Desk help, lesson and answer | 7 December 2026, 9:53 pm | [Released version](https://github.com/biztinct/gitlocal/commit/bc6c579bb41e0de68be6426ccac5ee12f097fd1a). Five database upgrades and availability checks passed. |

Add one pending row per independently releasable change. Mark it ready only after the required clone checks. Record any owner hold, failed attempt, or one-time approval beside its row. Move a row to Released after verifying the live result.

The [October deployment log](2026-10-deployment-log.md) preserves the earlier release decisions and receipts. The release rules from that period are historical.
