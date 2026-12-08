# SETTINGSFLOW — one home per setting, then a guided flow everywhere

Owner programme started 2026-12-06. Architect: Fable/Opus in-session. Builders: Opus subagents, one per phase.
Ledger (binding for every phase): `SETTINGSFLOW_LEDGER.md` in this folder.
Mock-ups (the owner has seen and approved the direction):
- `docs/design/settings-flow-poc.html` — the first three options (Option 1 "Guided set-up" is the chosen flow).
- `docs/design/settings-guided-poc.html` — Option 1 applied to the main Settings AND to each menu's own Settings,
  with "First time" and "Later on" modes. This is the target look for P2–P4.

## Words used here

- **Main Settings** = the client action `pb_settings_hub` (the cog at the bottom of the left rail). Rail groups
  Company / Access / Payroll / HR / Workflows / Connect / System; each group lists categories of cards.
- **Menu Settings** = the `Settings` lens each menu's hub gets from `pb_settings/static/src/js/workspace_settings.js`
  (`catalogue` + `shortcuts`, rendered by `WorkspaceSettings`). Today it COPIES cards out of the main Settings
  registry, so every card it lists is shown twice. That copying is the duplication the owner wants gone.

## Owner decisions (2026-12-06, all final — do not re-ask)

1. **No duplicates.** A setting that belongs to one area lives ONLY in that menu's Settings. Main Settings keeps only
   what affects the whole workspace.
2. Leave main Settings, kept only in their menu (Table A): Hiring ×6 (Hiring), Documents (People), Workforce setup,
   Kinds of leave, Attendance connectors (Workforce), Announcements ×2 (Home), Review forms and Survey question
   library (Talent), Learning ×5 (Learning), Bank layouts (Payroll), Insurance and tax (Payroll ONLY — also leaves
   Compliance › Settings), Calendar providers (Calendar).
3. Stay in main Settings: Formula Studio, Pay run review, Attendance approvals, Mapping, Guided setup (New
   configuration), plus everything workspace-wide (Your company, Companies, Tenants, Group, Exchange rates, Access
   and delegation, The left menu, Vendors, Approval matrix, Workflow Studio, Integrations, Zoho single sign-on,
   Outgoing email, Branding, Form builder, My Payobook page, PayAI can act, Demo data, About Payobook).
4. Cards removed altogether (data and screens untouched): **Salary structures** (the formula engine never needs a
   structure — live check 2026-12-06: rize 487/487 payslips by formula, none with a structure), **Payroll settings**
   (two old switches: post to accounting, kept off; payroll from spreadsheet, never set), **Approvals inbox** (a
   to-do list, reachable from Pay runs, Records, Statutory, Tenants, Fund board and ⌘K), **Survey action plans**
   (already a tab on the Talent surveys board).
5. Moves: **Employee self-service** → Workforce › Settings. **Journeys** → People › Settings (beside Journey
   checklists). **Ask HR** ("who answers staff questions") → Home › Settings (the Ask HR queue is a Home lens), and
   it becomes a premium step, not the stock settings form (P3).
6. **Everything that stays in main Settings, and every menu's Settings page, follows the Option 1 guided flow**
   (steps rail / one decision / where it shows; First time and Later on).
7. Build in phases with Opus builders (owner's phased workflow).

## Phases

| Phase | What the owner sees | State |
|---|---|---|
| P1 One home | Every setting appears in exactly one place. Main Settings drops from ~47 cards to ~21; the HR group disappears; 4 cards retired; 3 moves. Same card look as today. | LIVE ×5 2026-12-06 (`58dc61dd5`, carried by Codex release `815c15802`); report `SETTINGSFLOW_P1_REPORT.md` |
| P2 Guided pages | Main Settings and every menu Settings page become the three-column guided studio in "Later on" mode: left rail of steps grouped by section with "Find a setting", middle = what is set today + Open, right = where it shows. One shared component. | LIVE ×5 2026-12-06 15:02 UTC (`657d94b0d`); report `SETTINGSFLOW_P2_REPORT.md` |
| P3 Inline steps | Small settings are answered in the middle column instead of opening the stock form: Pay run review, Attendance approvals, Employee self-service, Ask HR (premium), Outgoing email (+ Send a test), PayAI can act (+ test question), Zoho sign-on, Branding, Demo data. Each step shows a few live facts. | LIVE ×5 2026-12-07 (report `SETTINGSFLOW_P3_REPORT.md`) |
| P4 First time | "Needed first" steps, defaults folded away, Check and go live; a new tenant lands here after sign-up; main Settings "At a glance" lists every menu's set-up progress. | LIVE ×5 2026-12-06 20:19 UTC (`90848dd7d`); live flags on payobook, p0clone, rize, sudima (template not); quiet email on sudima, p0clone; report `SETTINGSFLOW_P4_REPORT.md` |
| P5 Learn catch-up | Learn's practice copy of Settings redrawn to the guided page; lessons that walk Settings re-checked against the final screens; PayAI's Settings paragraph learns First time. | LIVE ×5 2026-12-06 21:40 UTC (`56571250c`), with the §4.6 owner rulings (SF-R17: Insurance & Tax confirmable where the country has no tax tables; Set up Workforce done by one shift); report `SETTINGSFLOW_P5_REPORT.md` |
| P6 In place: fields + list editor | Your company, Outgoing email, Branding, Zoho sign-on, Demo data, Overtime ceilings changed in place; shared list editor; Kinds of leave and Job structure as lists. Claude's server test copy script. | LIVE ×5 2026-12-07 14:10 UTC (`5d7225da9`); report `SETTINGSFLOW_P6_REPORT.md` |
| P7a In place: plain lists | 12 plain lists (pay bands, hiring criteria/checks/joiner papers, per-diem, trip categories, claim limits, goal years, question library, comms owner, exchange rates, companies) as rows. Handover `SETTINGSFLOW_P7_HANDOVER.md` §2. | LIVE ×5 2026-12-07 15:52 UTC (`59b8f1820`); report `SETTINGSFLOW_P7A_REPORT.md` |
| P7b In place: choices, embeds, row-panel lists | Learning ×5, claims paid, calendar ×2, young workers, About, AI providers, Templates, Journey checklists, Goal templates. Handover §3. | **LIVE ×5 2026-12-08 4:12 am Sydney** (`SETTINGSFLOW_P7B_REPORT.md`; embeds + `GsRowPanel` notes for P8 in its §10) |
| P8a Builders inside Settings: seam + slim rail + embed-ready builders | Pay scales, Journeys, Report definitions, Hiring set-up/Countries, Access & delegation/Navigation, Vendors inside the page; list shrinks to icons. Handover `SETTINGSFLOW_P8_HANDOVER.md`. | LIVE ×5 2026-12-08 5:12 am Sydney (`32e43c789`); report `SETTINGSFLOW_P8A_REPORT.md` |
| P8b Builders needing an embedded mode | Formula Engine, Approvals, Integrations+Mapping, Documents, Insurance & Tax, Bank layouts, Group room, Application forms, Review forms, Form builder, Guided setup, Tenants. | LIVE ×5 2026-12-08 7:12 am Sydney (`471653ce3`); report `SETTINGSFLOW_P8B_REPORT.md` |
| P8c The two hard builders | Workflow Studio, Set up Workforce (+ Attendance connectors). Final list of any remaining Open buttons; Learn anchors. | **LIVE ×5 2026-12-09 1:32 am Sydney** (`6c83b8113`, released together with the independent-review fixes, `SETTINGSFLOW_REVIEWFIX_REPORT.md`); report `SETTINGSFLOW_P8C_REPORT.md` |

## Programme state

**COMPLETE 2026-12-09 1:32 am Sydney.** Every phase P1–P8c is live on all five databases. Open buttons left on purpose: "Original application settings" (platform only), the main-page Hiring group (on none of the five sites), and the five hidden attendance-calculation steps. Later clean-up (not scheduled): Vietnamese names for the steps "Attendance connectors" and "Workflow Studio"; other approval-kind labels cannot be translated; a faint grey line in the Workforce rail; no Vietnamese on the calendar connections screen; removing demo people leaves 3 refused leave requests when the person removing them is not a Time Off admin.
