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

## Phases (as built — all released to the five databases)

| Phase | Released (Sydney) | Delivered | Stored-field change |
|---|---|---|---|
| **P1 The studio** | 12 Dec, 6:50 pm | The guided screen (client action + facade); steps 1–3 and Check and open; four sign-off choices; budget check card; "Being set up" + "Continue set-up"; the five-field quick dialog retired | 3 fields on the role |
| **P2 Stages** | 12 Dec, 7:52 pm | Named stage templates (three starters per company + the company's own; talent lead makes/renames); step 4 (pick, remove/add for this role, reset); kind of role → template; candidate's-journey card; recruiter shapes their OWN role; "Open with the usual set-up" | preset fields |
| **P3 Interviews** | 12 Dec, 9:10 pm | Step 5 per round (interviewers, format, length, scorecard, focus) on `pb.hiring.step`; schedule sheet pre-fill; the plan travels with the template (never people) | step + template-round fields |
| **P4 Advert + form** | 12 Dec, 10:25 pm | Step 6 Advert (template, page, edit dialog, share, final at Open); step 7 Application form (pick, take out / put back, required, reset, preview) | none |
| **P5 Where it goes + after the offer** | 13 Dec, 1:24 am | Step 8 (ready places first, rest folded, quiet roles locked, usual plan); "Open and publish"; read-only "After the offer" card on step 9; done card | none (risky tier: opening changed) |
| **P6 Retire the old screens** | 13 Dec, 3:17 am | Edit mode for any role ("Edit the set-up", locks say why, Close / Open it again on Summary); the nine-step form off every door; role page Offers tab + slimmer Details; Escape on the shell's question | none |
| **P6b The team head's request** | 13 Dec, 4:32 am | "Raise a hiring request" = the same screen in request mode (four steps, nothing stored until Send the request); the 4-step pop-up retired | none |
| **P7 Close-out** | 13 Dec, 6:40 am | Lessons (L16, L39, L40, sc_hiring, practice replica) and the helper's description follow the screens; Activity tab shows the role's notes; the sheet's people search asks the server; Ctrl+Enter fixed for Mac on the live server; catalogue tidy + vi/id pass; close-out document | none (a translation-only migration) |
| **P8 The owner's five answers** | 13 Dec, RELEASE_TIME | One press for a team head's request (sent in for sign-off by Send the request); boards posted by hand count as ready; "Business roles" / "Sales and marketing"; a dark look for every guided set-up screen (shared shell, tokens only); the usual interview plan on the untouched live starter templates | none (post-migration: scorecard names, starter plans) |

The plan had DR8 "lessons and helper text in P6"; they moved to P7 once P6
was split (P6 / P6b). See `OPENROLE_CLOSEOUT.md` for the finished picture.

Each phase: own handover `OPENROLE_P<n>_HANDOVER.md`, own report
`OPENROLE_P<n>_REPORT.md`, release when its tests and browser walk are clean.
