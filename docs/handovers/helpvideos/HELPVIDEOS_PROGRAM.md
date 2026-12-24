# HELPVIDEOS programme

Started 25 Dec 2026 (Sydney). Orchestrator: Claude (Fable 5.2). Route chosen by the owner: **Fable + Codex**.
Owner-facing plan: `docs/design/help-videos-plan.html` (also a private artifact). Branch `helpvideos`,
worktree `gitlocal-worktrees/helpvideos`. Run log and traps: `HELPVIDEOS_LEDGER.md`. Verified facts: `HELPVIDEOS_FACTS.md`.

## Goal

A library of short how-to videos recorded from the real Payobook screens, each one also a test.
First the employee pages (`/my`, "My Payobook"), then managers, then the office side by area, then harder cases.
The videos are shown on the employee pages ("Show me how" + a Help videos page) and, for office staff,
in PayAI and Learning.

Done for phase 1 = three sample videos (ask for days off, open your payslip, fix a missing clock time),
English and Vietnamese screens, watched by the orchestrator at phone size, then shown to the owner.
**Nothing else is recorded until the owner has seen the samples.**

## Owner decisions (25 Dec 2026)

| # | Decision |
|---|---|
| D1 | Route Fable + Codex. |
| D2 | Languages: English and Vietnamese screens and subtitles. The English recording also gets Indonesian subtitles. Indonesian screens later, after the missing translations are done (separate job). |
| D3 | No voice. Subtitles only. |
| D4 | Employee (portal) videos first; basics before harder cases; the harder list is agreed with the owner first. |
| D5 | The owner approves three samples before the rest is recorded. |

## Design rules (orchestrator)

| # | Rule |
|---|---|
| R1 | One question per video, about one minute (hard ceiling 2 minutes). |
| R2 | Recorded on a local practice database with invented people only. Never a live site, never a customer database, never the local `rize` database. |
| R3 | Each video is a test: silent checks after the steps. A failed check means no video; the product is fixed first (a defect is reported, never edited around). |
| R4 | Employee videos are recorded phone-shaped (390 x 844 CSS px, 2x). Office videos later at 1280 x 720, 1.5x. |
| R5 | Clean frames: no burned caption bar, no badge, no title or end card. A tap marker and a short highlight on the control about to be used are the only overlays. |
| R6 | Subtitles are separate WebVTT files per language (`en`, `vi`, and `id` for the English recording). Chapters come from the steps. |
| R7 | One recording per screen language, from the same script. |
| R8 | Captions use the words on the screen, in very easy English; Vietnamese captions use the product's own Vietnamese labels (from the module `i18n/vi_VN.po` files). |
| R9 | White-label: the word "Odoo" never appears in a caption, title, search phrase or any other text a viewer can see. Technical identifiers in code are left alone. |
| R10 | No passwords in the repo. Logins for recording live in the git-ignored `tools/help-video/accounts.local.json`. |
| R11 | Videos are not committed to git. They are served to signed-in people from a private folder (design in phase 2). |

## Phases

| Phase | Content | State |
|---|---|---|
| P1 | Recorder in learning mode (P1A), practice company seed (P1B), three sample videos (P1C) | in build |
| P2 | Rest of the first set (21 videos) and defect list | waits for the owner's review of P1 |
| P3 | Help videos in My Payobook: "Show me how" links, Help videos page, private media route, search by prepared questions | not started |
| P4 | Remaining employee videos (40) and manager videos (7) | not started |
| P5 | Office side by area, in PayAI and Learning | not started |
| P6 | Harder cases (list agreed with the owner) | not started |

## Who does what (Codex route)

| Work | Model and effort |
|---|---|
| Planning, briefs, running the local app and the recorder, final check | Orchestrator, Fable 5.2 |
| Recorder (P1A), seed (P1B): cross-file tooling | Codex gpt-6.3-astra, high |
| Case scripts from a clear brief, help pages | Codex gpt-6.2-sol, medium |
| Finding things in the code | Explore (Sonnet 5.5 medium for traces, Haiku 5.5 low for look-ups) |
| Walking screens in a browser | Sonnet 5.5, medium |
| Checking routine / hard work | Opus 5.5, medium / high, new agent each time |

The Codex sandbox cannot reach the local database, the running app or a browser. The orchestrator runs
the seed and the recorder and sends failures back to the same Codex session.
