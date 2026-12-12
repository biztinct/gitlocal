# OPENROLE — one guided "Open a role" screen for Hiring

Started 2026-12-12. Owner request: opening a role is "a very bad experience" — four
set-up surfaces, no order, cryptic labels. Replace them with ONE guided studio like
Add employee, with mix-and-match templates.

- Mock-up + 24 findings + recommendation: `docs/design/open-role-studio-poc.html`
  (published https://claude.ai/artifact/VtGoEcXj1GVCuv2JZCw5xy). The mock-up is the
  look-and-feel reference; where this file differs from it, THIS FILE WINS.
- Verified plumbing: `OPENROLE_FACTS.md` (2,080 lines, file:line on `a52631b55`).
  **Do not re-derive; open the code before changing it.**
- Rules + gotchas: `OPENROLE_LEDGER.md` — every handover references it.
- Method: Fable designs each phase → Opus builds, tests, self-reviews, reports →
  next phase. Worktree `/Users/adity/Documents/GitHub/gitlocal-worktrees/openrole`
  (branch `openrole`, from `origin/19.1`).

## Owner decisions (2026-12-12, asked interactively)

| # | Question | Answer |
|---|---|---|
| OD1 | May a recruiter choose "No sign-off needed"? | **Only for replacements** (`role_type` in replacement / sensitive_replacement). A new seat always needs sign-off. |
| OD2 | What waits for sign-off? | **Only the offer, as today.** No "must be agreed before publishing" choice on the screen. |
| OD3 | Shortcut after the required steps? | **Yes** — "Open with the usual set-up" once the required steps are answered. |
| OD4 | Who may make/change templates? | **Talent lead only** (`_can_write`). Any recruiter may change things for ONE role. |

## Design rulings (Fable, 2026-12-12)

- **DR1 Nine steps, not ten.** 1 The role · 2 Budget and sign-off · 3 Hiring team
  (Required) · 4 Stages · 5 Interviews · 6 Advert · 7 Application form · 8 Where it
  goes (From the kind of role) · 9 Check and open (Finish). "After the offer" is a
  read-only card on step 9 (nothing about it is stored per role — FACTS §8). Nine
  breaks GS-5 (max 8) by one: recorded exception, the owner saw the grouped rail in
  the mock-up and ordered the build.
- **DR2 The draft is a real role in `state='setup'`.** Created when step 1 is first
  left (title + department are required by the model). It shows on the board as
  "Being set up" with a "Continue set-up" door. Nothing is emailed until Open:
  create passes `recruiter_id` so the country-rule notice does not fire (FACTS §1.3
  row 4, §16.2-8).
- **DR3 Hiring manager = `requested_by_id`.** ("Asked for by" — the person who wants
  the hire; already the approval route's `employee_field` and already read as
  "Hiring manager" by `_pb_manager_targets`.) Default = the department's manager.
- **DR4 Sign-off is four plain choices** stored on the draft and acted on only when
  the role is opened (P1 handover §4).
- **DR5 No per-role stage ORDER and no role-only stage names.** A role keeps a SET
  of the company's stages (FACTS §3 headline 1). Per role: remove a stage, add one
  back from the library. Order and names stay company-wide. (The mock-up's move
  up/down is dropped — it would touch every board/register reader.)
- **DR6 Kind of role = the existing `scorecard_family`** (tech / non_tech /
  operations / gtm / other). From P2 a kind points at a named stage template.
- **DR7 Team heads keep "Raise a hiring request"** (4-step wizard) until P6.
- **DR8 Lessons, the helper's screen description and sentences that name the
  Details tab are updated ONCE, in P6**, when the screens are final (exception to
  "lessons follow screen changes", told to the owner).

## Phases

| Phase | Delivers | Stored-field change |
|---|---|---|
| **P1 The studio** | New client action + facade; steps 1–3 and Check and open; sign-off choices; budget check card; "Continue set-up"; the quick dialog retired; released | 3 fields on the role |
| **P2 Stages** | Named stage templates (make, rename, "Save as a new template" — talent lead); step 4: pick a template, remove/add stages for this role, reset; kind of role → template; candidate's-journey card; recruiter may shape their OWN role's stages; "Open with the usual set-up" shortcut appears | preset fields |
| **P3 Interviews** | Step 5: per interview round — interviewers, scorecard, format, length; kept on `pb.hiring.step`, pre-fills the schedule sheet; interview plan part of the template (format/length/scorecard, never people) | step fields |
| **P4 Advert + form** | Step 6: advert from a template, edit text, share / make final; step 7: pick an application form, role's own copy, questions on/off | save-advert verb |
| **P5 Where it goes + after the offer** | Step 8: channels (ready ones first, the rest folded, no engineer links), "Open and publish"; step 9 card "After the offer" | maybe none |
| **P6 Retire the old screens** | Studio opens any role (edit mode, Close / Open again); Details tab slimmed (offer flow re-homed); nine-step form off every door; "Raise a hiring request" → studio; label renames; small faults (findings list); lessons, helper text, Details-tab sentences | none |
| **P7 Close-out** | vi/id pass, full-suite baseline, close-out doc, memory | none |

Each phase: own handover `OPENROLE_P<n>_HANDOVER.md`, own report
`OPENROLE_P<n>_REPORT.md`, release when its tests and browser walk are clean.
