# CLIENTSETUP — programme

Client onboarding: one guided flow in which a new tenant's people tell us how they work, and the
answers become configuration. Designed by Claude (Fable) with the owner on 12–13 December 2026.
Built by Codex, phase by phase.

Read with: `CLIENTSETUP_DESIGN_SPEC.md` (what every screen looks like and says),
`CLIENTSETUP_FACTS.md` (verified plumbing, do not re-derive), `CLIENTSETUP_LEDGER.md` (rulings and
gotchas, append as you go), and the prototype `docs/design/client-onboarding-poc.html`.

## 1. The problem

Setting up a tenant today means weeks of questions by email and Word files (overtime, shifts,
rounding, approvals, payslip look …), then the platform administrator retypes the answers into
many Settings pages. Nothing links an answer to the setting it produced. Separately, every
Settings page has two tabs, "First time" and "Later on", that show the same settings twice.

## 2. What we are building

Five stages, one module (`pb_client_setup`), plus one change to `pb_settings`.

| Stage | Who | What |
|---|---|---|
| 1 Plan | Platform administrator | Tick areas, trim the question list, choose who fills it in, Excel out and back. The client never sees this; they get a welcome page. |
| 2 Answers | Client or our analyst | Guided studio. Six answer shapes. "Not relevant to us", "Someone else knows", "Let's talk about this one". |
| 3 Requirements | Client or our analyst | Collect (files, chat threads, notepad pages) and the Requirements document (one line per requirement, by area, source tag, link to setting). PayAI reads everything on one button. |
| 4 Into the system | Platform administrator, analyst | Every setting with what was understood, its source, an "Open it" link, and a to-do list of what the product cannot do yet. One button updates the settings. |
| 5 Check | Client | Six areas. Past data or generated test cases. Decide each line, sign each area off. |
| Settings, one page | Everyone, for good | `pb_settings`: remove the First time / Later on switch. One list, a strip until go-live, filters, a source line. |

## 3. Owner rulings (binding)

R1. **Onboarding only.** The Settings page inside each menu and the platform settings stay for the
long term. After go-live, changes are made there. This flow is not a second settings system.
R2. **The client sees no menus.** Only the guided steps: welcome, answers, requirements, checks.
No sidebar, no hubs, no Settings, until go-live. Enforced on the server, not by hiding with CSS.
R3. **Stage 1 belongs to the platform administrator.** Only they add or remove areas and
questions. The client's first page shows only their own areas and counts.
R4. **Two ways to run it.** Questions go straight to the client, or to our business analyst who
fills them in with the client. Same screens.
R5. **No rigid choices.** Every tap question has "Something else" with free input. Lists and rules
take the client's own names, times and numbers, any number of rows.
R6. **Anything PayAI concludes can be edited** by the client or analyst before it is accepted.
PayAI never saves a setting by itself.
R7. **Wording of the three outcomes** (exact): "Updates the setting" · "We can do this: draft
ready for checking" · "We can't do this yet: on the to-do list". Fourth state: "Question for the
client". Never "goes in by itself", "new: drafted", "not in the product yet".
R8. **Every setting row links to the setting page it updated.**
R9. **The requirements document is a document, not cards.** One line per requirement, numbered
area sections, the contents list on the left, icons at the end of the line, source as a small tag,
filters by source and by status. It must stay usable at 50–60 pages.
R10. **Stage 5 must work with no client data**: test cases generated around the edges and gaps of
their rules. Uploading the client's past data is the other option.
R11. **The question list must be exhaustive**: every setting the product needs, including
platform settings that need client input ("Your workspace"). The build starts with an audit (P0).
R12. **Excel**: download the questions, fill in offline, import back, settings follow.
R13. **Settings as one list**: no First time / Later on tabs (owner said yes, 12 Dec).
R14. Standing rules apply: never the word "Odoo" in anything a user sees; plain words on screen
(no code words); concise screens, one decision per step; Lucide icons, no emoji, no gradients;
Guided Studio standard; invented names only in demo data (no real customer names); EN + vi_VN +
id_ID translations.

R15. **Help for every question (13 Dec).** Give each approved question a plain explanation and a worked sample answer. Let readers show Examples and Details independently for the whole list and individually below each question. Opening help never fills an answer. See CS18 and design case T19.

## 4. Architecture decisions (Claude's calls — challenge in your report if wrong)

A1. **Where it runs.** Inside the tenant's own database. `pb_client_setup` is installed like any
other module on all five databases. "Platform administrator" = a user in that database with the
platform/super-admin group. No cross-database writes. Answers for settings that live in the apex
database (`pb.tenant`: web address, custom domain, plan) are recorded and listed for the platform
administrator as "Needs you" lines with the value to enter in Tenant Mission Control.
A2. **"Practice copy" = the tenant before go-live.** There is no in-product sandbox (FACTS §8).
A tenant that is not live (`pb_settings.live` unset) is, in effect, the practice copy: stage 4
writes real settings there, stage 5 checks them, and go-live happens after sign-off. On a tenant
that is already live the flow is read-only for stage 4 (button disabled with a plain reason),
per R1. On screen, do not say "practice copy": say "Update N settings" and, under the table,
"Nothing reaches your people until you go live."
A3. **Client access (owner decision, 13 December).** Invite clients to restricted accounts with
normal sign-in and a menu-free welcome page. Use server-side access control for engagement data
and redirect backend links to that page. At launch a platform administrator completes a separate,
logged handover for staff access. Public token access is outside this programme.
A4. **One record per answer and per requirement, both carrying their target.** The question bank
ships as data (XML), keyed by area. Each question names an answer shape and an adapter key.
A requirement (from PayAI, a note, or a form answer) has: number, area, statement, kind
(`set` / `draft` / `ask` / `todo`), sources (with verbatim quote), adapter key + payload, state.
A5. **Adapters, not raw writes.** One Python adapter per target. `apply(payload)` calls the
existing facade method listed in FACTS §4 (for example `pb.workforce.setup.save_shift`,
`pb.approval.matrix.create_workflow` → `save_draft` → `publish`). `link()` returns the action and
a readable path for "Open it". `preview(payload)` returns the plain sentence shown in stage 4.
Where a facade refuses or routes to approval, the adapter reports that state; it never bypasses.
A6. **Where the product has no setting, the adapter does not exist** and the requirement is
`todo`. Known today (FACTS §5): company languages, receipt rules
by amount, creating departments. Do not add fields for these inside this programme without the
owner's go-ahead. Existing full-block overtime uses the dated Workforce rules, with administrator review before application (CS14).
A7. **Source of a setting.** New small model in `pb_settings` (so Settings does not depend on the
new module): which Settings step, one plain sentence, who, when, link back to the requirement.
`pb.settings.step_facts` returns it; Settings shows it as the source line.
A8. **AI.** Follow the Huddle wrapper pattern (FACTS §6): own purpose with fallback to the active
provider, a gate, per-day budget, verbatim-quote check, JSON validated server-side, usage log.
With no provider connected the "Read everything" button is disabled with a plain reason and
people can still add requirement lines by hand.
A9. **Reuse before build**: `pb_guided_studio` shell and parts, `DocEditor`/`DocToolbar` for the
notepad, the Updates-desk Excel pattern, the conduct-board upload pattern, the approval proposal
mixin where a target demands approval.

## 5. Phases

Each phase is one handover-sized piece: build, test, browser walk, report, PENDING row, release in
the Sydney window. Do them in order. Stop only for a destructive action or a scope question only
the owner can answer.

| Phase | Scope | Notes |
|---|---|---|
| P0 Audit | Read-only. Inventory every setting (each menu's Settings page, main Settings, platform, studios) into `CLIENTSETUP_QUESTION_BANK.md`: area, question in plain words, answer shape, target (model/facade), who usually knows, or "no setting". | Deliverable is the document. The owner reviews it before P3 data is written. |
| P1 Settings, one page | `pb_settings` only. Remove the mode switch, add the strip, filters, source line (model from A7, empty for now). | Small. Independent of everything else. Spec §8. |
| P2 Skeleton, Plan, client door | New module. Engagement, areas, question bank loader, Plan screen (admin), welcome page (client), fence (A3), invite a client person. | Security review items in spec §9. |
| P3 Answers | Guided studio with the six shapes, statuses, skip / pass / talk, worked-example cards. Question bank data for Workforce, Approvals, Time off, Pay day, Company, Workspace. | "In your own words" shape ships with manual confirm only; AI arrives in P6. |
| P4 Into the system | Adapters for the P3 areas, stage 4 screen, Update settings, Open-it links, to-do list, source lines written (A7). | Adapter contract in spec §6. |
| P5 Requirements without AI | Collect (files, threads, notepad pages) and the document view (lines from form answers + hand-added lines, filters, icons, edit, drop, Word download). | |
| P6 PayAI reads everything | Reading, quotes, four outcomes, questions for the client, read again keeps edits, clash between sources. | Hard limits in spec §5.4. |
| P7 Excel and the remaining areas | Download / import; question bank + adapters for Payroll, Claims, People, Hiring, Talent, Learning as P0 found them. | |
| P8 Check with test cases | Generated cases per area, decisions, per-area sign-off, go-live hand-over to `pb.settings.go_live`. | Start with Attendance and Approvals (engines exist), then the rest. |
| P9 Check with past data | Upload, column matching, differences only. | Payroll comparison last; report feasibility first. |

## 6. Non-goals

- No change to how any existing Settings page edits its own values (beyond P1).
- No cross-database writes; no changes to tenant provisioning.
- No public (no-login) client link in these phases.
- No new payroll or attendance features to satisfy a to-do line (those are separate programmes).
- No use of this flow on a tenant that is already live, other than reading it.
- Never deploy to `abm`.

## 7. Report back (every phase)

`docs/handovers/clientsetup/CLIENTSETUP_P<n>_REPORT.md`: what was built, numbered test results,
browser-walk notes with the console clean, deviations from the spec and why, new ledger rows,
versions per module, release state, and the Guided Studio section-10 checklist scored.
