# WDGAP — owner rulings of 2026-11-15 evening (binding for steps 4-D2, 5, 6, 8, 9)

All answered by the owner on AskUserQuestion cards. Where a FACTS document lists options,
the option below is the one chosen. Do not re-open these.

## Pay run (W2-D2)
- R1. A past-month difference is paid as BACK-PAY LINES IN THIS MONTH'S PAY RUN carrying
  the exact tax and insurance worked out for the past months. Past months stay closed.
- R2. A re-work re-checks PAY CHANGES ONLY (late contract amount changes + figures the pay
  team types). No attendance, leave or connected-system re-read.
- R3. Demo site only: "Demo User" takes the Head-of-pay seat in Payobook Vietnam JSC only
  (deploy task, not a build task).

## Step 5 — leave and time
- L1. Ready-made leave kinds per country: OFFER NOW for all seven countries, labelled
  "a starting point — please review"; HR reviews and switches each kind on. Nothing is
  switched on by install. Outside `pb_pack_*`.
- L2. Monthly build-up: a SETTING PER LEAVE KIND, default "only what is earned so far";
  HR may allow taking days ahead.
- L3. Time off in lieu: the MANAGER chooses "pay it" or "give time off" when approving
  overtime; HOUR FOR HOUR.
- L4. Unused time off in lieu NEVER RUNS OUT (no expiry, no payout build).
- L5. Late minutes: CONFIRMED FIRST in the weekly attendance close, with an Excuse
  button; only confirmed minutes reach pay.
- L6. Overtime suggestions for people with no rostered shift: compare with their NORMAL
  WORKING HOURS (working schedule).

## Step 6 — employee self-service
- E1. Family member change: HR approves the change; for Vietnam it then shows "waiting
  for HR to confirm for tax" and pay changes ONLY when HR ticks it. Nothing reaches pay
  by itself.
- E2. Certificates: EMPLOYMENT certificate (no pay figures) comes out at once as a PDF;
  SALARY certificate waits for one HR click.
- E3. Consent: asked on FIRST SIGN-IN to My Payobook ("I have read and agree"), asked
  again only when the company changes its notice; HR sees who has not agreed and can
  record paper consent.
- E4. Internal applications: the current manager is told ONLY WHEN AN OFFER IS NEAR.
- E5. PayAI for employees: COMPANY POLICIES ONLY (from files HR uploads), shows which
  policy it used, offers "Ask HR" when unsure, switched on per customer with a daily
  limit. NO personal figures (no leave balance, no payslip) — the owner chose the
  narrower option, not the recommended one.
- E6. Expenses: EACH COMPANY CHOOSES "pay claims in the next pay run" or "finance pays
  them". In the pay run a claim is a separate untaxed line, paid once. Unspent trip
  advance is taken back from the next pay; the employee sees the figure first; take-home
  never below zero.

## Step 8 — job changes, contracts, structure
- J1. Change job: ONE sign-off route for the whole change (manager → HR → Finance only
  if pay is above guidance).
- J2. A change starting on a date already paid: ALLOWED, with a back-pay line on the
  next pay run for the pay team to check (use the Past-month re-work of `pb_retro`; do
  not build a second back-pay engine).
- J3. Fixed-term renewal limit reached: RED WARNING, reason required, "Make it
  permanent" offered beside it. Not blocked.
- J4. Pay scales: BUILD NOW with the design's defaults; new joiners start on the scale;
  legal minimum wages LATER (they belong to the postponed country-numbers step).
- J5. Agency staff: a SEPARATE LIGHT RECORD that can never get into a pay run.
- J6. Pause hiring: stops NEW REQUESTS AND ADVERTS; offers in progress continue with a
  warning.

## Step 9 — performance and listening
- P1. Review form: ONE COMPANY FORM PER GOAL YEAR (goals score, a few rated skills or
  values, up to about eight HR questions; employee's own view first, then the manager).
- P2. Pay review starts from the OVERALL REVIEW RESULT (shares set by HR on the form).
- P3. Disciplinary cases: NAMED PEOPLE ONLY (Access screen); the employee sees only
  their own finished letters and can reply; the line manager sees nothing unless named.
- P4. Surveys: FULLY ANONYMOUS — nobody, not even HR, can see who answered what;
  results and comments only for groups of 5 or more.
- P5. People without a login answer on My Payobook through BULK LOGINS WITH PRINTED
  SLIPS (existing Access feature). No tablet, no paper path.
- P6. People reports: HR ONLY, for the companies they can already see; any group under
  5 people shows as hidden.

## Cross-step contracts (agreed once, here)
- C-1. Internal hire → Change job. Step 8 phase S8-B exposes on its job-change model a
  method `pb_start_for_employee(employee_id, vals=None)` returning a client/window action
  that opens the guided Change job flow prefilled. Step 6 phase S6-B probes for the
  model (`'pb.job.change' in env`) and, when an internal candidate is hired, opens it
  instead of creating a second employee record; when absent it shows a calm note telling
  HR to change the job on the employee record.
- C-2. Pause hiring. S8-C adds boolean `pb_hiring_paused` on `hr.job` (and the
  department/company switch that drives it). S6-B probes
  `'pb_hiring_paused' in env['hr.job']._fields` and hides paused roles from internal
  applicants. Nobody edits `pb_hiring` files; both inherit.
- C-3. Employee home tiles. No phase edits `pb_me_portal`. Use its existing extension
  hooks; where no hook gives a proper tile, the page sits under "More" and the report
  says so (the orchestrator will do one prep commit later).
- C-4. `pb_ess_workforce` leave/overtime method names and return keys stay stable
  (S5 extends them; S6 reads them).
- C-5. `pb_explorer` is edited by nobody in these waves. A cost-centre column in
  Explorer is LEFT FOR LATER (report it).
- C-6. Back pay is owned by `pb_retro` (W2-D2). No other phase writes back-pay inputs.

## Rulings 2026-11-16 (cards, morning)

- SH1 (S5-C): automatic rota leaves public holidays empty unless the site switches on "Work on public holidays" (as built).
- SH2 (S5-C): people near their overtime limit are skipped and listed (as built).
- SC1 (S8-A follow-up): BUILD NEXT "raise the whole scale" — one request, real cost, one sign-off, moves everyone, letters (new phase S8-D after Step 8 is live or once S8-A/B are merged).
- SC2: when a scale rises, people already paid above their step keep their pay (as built).
- TP1 (S5-B): file-paid schemes keep typing overtime/minutes into the file for now (no change).
- TP2: past grace, ALL late minutes count (as built).
- TP3: employees SEE their own confirmed late minutes on My Payobook (to build — S5 follow-up).
- BP1 (W2-D2): a leaver's back pay goes into their final payslip when one is still to come (to build — follow-up).
- LV1 (S5-A): Kinds of leave screen shows only kinds for countries where the customer has a company (to build — S5 follow-up).
- LV2: India ready-made set offered with a clear "figures differ by state" warning, switched off.
- BK1 (S6-A): a bank change typed by HR on the HR screen also needs a second person (to build — S6-A follow-up before Step 6 go-live).
- CT1: salary certificate shows the agreed monthly salary (as built).
- BP2 (W2-D2): owed back pay waits for a month where the whole month fits (as built).
- TP4 (S5-B): the person who accepts an overtime suggestion cannot approve it (as built).
- SC3 (S8-A follow-up): Hiring offer screen gets "Build from a total" so the offer letter shows the split (to build — with S8-D).
- ME1 (S6-A follow-up): "My details" and "Certificates" tiles move under "Me" on My Payobook (to build — needs the home module's test adjusted; do at Step 6 merge).
- CC1 (S8-C): a cost-centre change never rewrites finished payslips (as built, applies to every writer).
- JL1 (S8-C): a job's level does NOT fill the typed "Job level" box on people's records (as built).
- LV3 (S5-A): calendar leave year is fine; no leave-year setting.
- PV1 (S6-A): Rize writes its own privacy notice; nobody is asked until they publish.
- Defaults kept without asking (minor; revisit on request): overtime suggestions rounded down to the quarter hour, nothing under 10 minutes; pay/time-off choice stays on the Overtime desk, Close and form (not inside the Approvals inbox); back pay keeps one Head of pay sign-off; Singapore sick-leave starter stays simplified; no pause switch on the org chart.

### Follow-up build queue from these rulings
1. S6-A-F (running): HR bank edit needs a second person (BK1).
2. S5-F (after Step 5 is merged to 19.1): Kinds of leave shows only the customer's countries (LV1); employee sees own confirmed late minutes on My Payobook (TP3); India warning wording check (LV2).
3. W2-D2-F (after Step 5+back-pay go-live): leaver's back pay into the final payslip (BP1).
4. S8-D (after Step 8 merge): raise the whole scale in one request (SC1) + "Build from a total" on Hiring offers (SC3).
5. Step 6 merge: move "My details"/"Certificates" tiles under "Me" (ME1).
- EX1 (S8-B finding): a contract extension copies the old contract's allowances/pay lines across automatically (to build — S8-D, edits the existing renewal flow; own golden check).
- PC1 (S8-B finding): Pay › Changes keeps its list but a new raise opens Change job (to build — S8-D).
- Open: adviser to confirm Vietnam (2 in a row, 36 months each) and Indonesia (5 years total) fixed-term limits — owner item.
- Queue item 4 (S8-D) now = SC1 + SC3 + EX1 + PC1, launched after the Step 8 merge is on 19.1.
- BK1 DONE on wdgap-s6a. BK2 (2026-11-16 evening): bank changes arriving by pay data file import or the old Vietnam employee import also wait for one second person; "Approve all in this file" for the approver (building on wdgap-s6a, same agent).
- BK2 DONE on wdgap-s6a (also: standard employee form "Bank accounts" read-only; connected-system refresh held too). Gap for Step 6 merge: Run-payroll wizard result screen should show "N bank changes are waiting for approval".
- EC1 (S6-C): file-paid schemes — claims listed for typing + "paid in the file" is enough for now. EC2: advance counts as given only when finance presses the button. EC3: company-card receipts never paid back. TA1: settling a trip advance needs Head of pay approval (building on wdgap-s6c).
- RV1 (S9-A): finished reviews readable only by employee, their manager, HR — closed to payroll staff (building on wdgap-s9a). RV2: "no score" until the manager finishes (as built). RV3: end-of-year only. RV4: "My review" tile on My Payobook home (at Step 9 merge).
- S9-C kept as built without asking: results open only after a survey closes; rating questions must be answered. Deploy note S9-C: survey answers wait sealed in the server's file folder while a round is open — a database restore without its file folder loses them (check nightly backups include the filestore).
- VC1 (S9-C): HR also sees survey results team by team, same 5+ and no-subtraction rules (building on wdgap-s9c). VC2: ready-made question wording goes live as written.
- PA1 (S6-B): HR reads PayAI questions without names (building on wdgap-s6b). IM1: internal hires get no "before you join" emails; new manager gets a note (building on wdgap-s6b).

## Rulings 2026-11-17 (cards, ~05:30 Sydney)
- GL1: Step 6 + S8-D go live now despite bank mismatches (rize 198 incl. 10 archived, sudima 642: bank account on record, bank-file field empty; payobook demo 4,500 the reverse). Go-live changes none of them.
- BG1: close the rize/sudima gap by COPYING each person's recorded bank account into the bank-file field as ONE batch per site; a second person (a site bank approver) reviews the list and presses "Approve all" once; nothing changes until they do. (To build/run after the go-live; demo payobook not included unless asked.)
- BU1: add sudima to the nightly backup, keep 7 days (deploy agent does it after go-live).
- PR1 (REVERSES P6 for people reports only): HR sees everything in People reports — no small-group hiding for HR (still HR only; payroll refused). PR2: add a month-by-month headcount line (with PR1 there is no hiding, so for all groups). Surveys (P4) stay fully anonymous with the 5+ rule — unchanged.
- CD1: conduct decisions (warning, dismissal) need a SECOND named person's sign-off before the letter goes out; no formal appeal step. CD2: country notes written by each customer's HR. CD3: administrators stay out until named (as built).
- TP5: employee sees only "Excused", never the manager's note (as built). BP3: leaver's owed money — whole months only, HR settles the rest by hand (as built).
- IM2: internal movers are not asked for papers at offer time (HR can still request by hand).
- PRV1: the yearly Pay Review waits for its start date (dated amount-change records like Change job; past month → offer the re-work).
- RN1: a renewal copies the Vietnam contract kind (never the trial flag). RN2: the Contracts "Renew" button links new→old FROM NOW ON (no backfill). SC4: scale rise stays wage-only (grade allowances → later list).
- Defaults kept without asking: the 7 demo people who lost allowances at a renewal stay as they are (demo data); closed-survey answers remain in nightly backup copies for the retention period.

### Wave 3 build queue (launched 2026-11-17 morning)
- W3-A `wdgap-w3a`: PR1 + PR2 (`pb_people_reports`), CD1 (`pb_conduct`).
- W3-B `wdgap-w3b`: PRV1 (pay review), RN1 + RN2 (renewals).
- W3-C `wdgap-w3c`: IM2 (`pb_hiring_internal`) + BG1 bank-gap copy batches for rize and sudima (run on live after the Step 6 DONE line; second person approves).

### Rulings 2026-11-17 (morning, after W3-B report)
- RN3: a renewal copies the Vietnam "payroll treatment" = Permanent when the old contract said Permanent; never copies Probation; HR can change it on the Renew screen before saving.
- PRV2: Pay Review with a future start date — a person whose pay changed between Apply and the start date is LEFT OUT on the day and listed on the review (as built in W3-B); newer pay is never overwritten.
- CD4 (after W3-A report): second sign-off may come from ANY other named conduct person (not Head of HR only) — as built.
- CD5: a warning on a case closed before second sign-off is DROPPED (never counts, no letter) — as built.
- CD6: a company with only one named conduct person cannot finish a warning until it names a second — as built.

### Rulings 2026-11-18 (00:30 Sydney, after W3-C BG1 rehearsal hold)
- BG2: Sudima bank copy = ONLY people whose account-holder name matches their own name (358). The other 257 (27 close-name, 230 other-person's-name) are left out and listed for the owner to check with Sudima.
- BG3: Rize bank copy leaves out the 126 people at Indonesian banks the Vietnam bank file does not know (listed; wait for Indonesia bank file work). Fable's reading: the matching-name rule (BG2) applies at Rize too — close-name and other-name rows left out and listed.
- BG4 (Fable engineering call, told to owner): one to-do + at most one email per approver per bank batch; rides wave-3 go-live. Live batches are created only AFTER wave-3 is live.

### Rulings 2026-11-18 (after wave-3 go-live)
- IDB1: build an Indonesian bank payment file NEXT (Rize has 126 people at Indonesian banks); paying bank to be confirmed by the owner before the build.
- DM1: add a few demo contracts on payobook (demo site only, add-only) marked Fixed-term and Permanent (Vietnam) so the Renew screen demonstrates properly.
- BG1 done 2026-11-18: waiting batches live — rize 59 people, sudima 358; nothing approved.
- IDB1a: paying bank unknown → "a general file for now" (plain payment list, any bank).
- IDB2: the payment list needs the SAME second approval as the Vietnamese bank file before download.
- IDB3: payment list shows everyone paid by bank, marked "In the bank file: Yes/No" (as built).
- DM1 done 2026-11-18: six DEMO people with VN contracts on payobook.

### Rulings 2026-11-18 (afternoon) — Step 2 "Government paperwork and bank files" STARTED by owner choice
- IDB1-F done: payment-list access = bank-file access; demo bank accounts on payobook.
- G1: countries first = Indonesia, Vietnam, India, Singapore (owner typed Singapore; Malaysia NOT in the first set).
- G2: files read the CUSTOMER'S OWN pay figures (what their pay runs worked out), not the ready-made country packs; Step 1 (country numbers) stays postponed; never edit pb_pack_*.
- G3: build from published official layouts; each file marked "Check with your adviser before first filing" until a customer confirms one was accepted; samples welcome later.
- G4: employees enter own tax details (tax number, dependants) on My Payobook; nothing reaches a payslip until HR approves (same pattern as bank changes); proof attachment.

## Rulings 2026-11-18 ~15:20 (Step 2, S2-D tax details)

- **TD1** — Employees with no tax number on file DO get a reminder on their My Payobook home ("Add your tax number") until they send one.
- **TD2** — India provident-fund number and Singapore tax residency: HR only. Employees see them, cannot propose a change.
- **TD3** — When HR approves a new Vietnam tax code, update BOTH the employee record and the copy on the current contract. Payslip amounts must not change.
- (Not an owner question) The dependants-mismatch warning must find the dependants figure by what Sudima calls it too — builder to check Sudima's scheme read-only and make the lookup not depend on Rize's label.
- **BL1** (S2-C bank layouts, ~15:25) — An account in someone else's name is LEFT OUT of the bank-specific file, with the reason "Account is in another name" on the screen and in the payment list's Check column; finance pays by hand. The general payment list still lists everyone (IDB3 unchanged).
- **BL2** — No named-bank layout shipped (none of the nine banks publishes its format); one general layout each for ID/IN/SG marked unconfirmed. Exact file follows when Rize finance sends the paying bank's upload template (owner to ask).
- **FG1** (S2-A, ~15:45) — Compliance › Filings (incl. the new tax returns and fund files) is shown to BOTH groups: payroll officers/managers AND holders of the "Government reports" permission (`pb_hr_govt.group_pb_hr_govt_user`). Nobody loses the lens. Generate/download rights follow the lens.
- (Fable default, not an owner question) India ESI number: add an HR-only field on the employee record (S2-D lane, `pb_me_tax`), so the ESI file can be filled. Deployer checks live schemes read-only for the dependants component name.
- **BL3** (~16:45) — Close-but-not-equal account names stay IN the bank layout file, flagged on the payment list (already built; no change).
- **YE1** (S2-B1, ~17:10) — Vietnam: HR ticks "Asked us to settle year-end tax" per person per year; ticked people get no certificate.
- **YE2** — Vietnam certificate is an INFORMATION COPY (says so on the PDF); no official series/number from Payobook.
- **YE3** — India: employees still see Payobook's copy, marked "Information copy — your official certificate comes from the tax department".
- IRAS approved-software application (direct sending of Singapore files) → deferred list (needs an outside account).
- **BL4** (~18:30, owner's own words) — Accounts in another person's name: a COMPANY SETTING only (no per-person approval): "leave out of the bank file" (default, = BL1) or "pay by file" (in the file, flagged). PLUS a flag on the employee that the bank account is in another name; HR presses a button/icon to mark it seen → the message goes away and who/when is recorded. Applies to the new bank layouts only; the live Vietnamese bank file is left alone.
- **TD4** (~20:45, after Step 2 go-live) — Dependants-mismatch note: an EMPTY dependants figure on the contract means "nothing to compare" → no note. The note shows only when the contract HAS a figure and it differs from the confirmed dependant records.
