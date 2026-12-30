# HELPVIDEOS batch 3 — ten People videos

Owner plan (30 Dec 2026): back-office videos go area by area in batches of about ten; this is batch 3 (People).
See `BACKOFFICE_VIDEO_BATCHES.md`. Recorded so far: 4 first office videos, N4 (six), batch 1 (Pay, ten),
batch 2 (Time, ten): 50 guides exist.

Everything in `N4_SIX_OFFICE_VIDEOS_BRIEF.md`, `B1_PAY_VIDEOS_BRIEF.md` and `B2_TIME_VIDEOS_BRIEF.md` applies
unchanged — read all three and their reports, including every "run N fixes" section and
`B2_RUN1_failures.txt`: those are the lessons from real recording passes. New lessons from batch 2's run:
- Hovering or focusing a label with field help opens a Learn help card that covers the target: point at an
  icon or a safe spot, and never leave the pointer on a help term.
- Do not read ARIA state as the string 'true' straight after a click: many controls render boolean
  attributes as "" and re-render a moment later. Wait for the visible state (a class such as `.is-on`, or a
  locator that includes the state) instead of asserting immediately.
- After clearing a filter or switching a tab, wait for the list rows before checking them.
In short: you write seed additions, case scripts, exporter/catalogue entries (`--b3-only`, `--prepare-b3`),
access rules, matching terms with corpus lines, "Show me how" buttons and tests; you do not commit, push,
deploy, run the app, the recorder or a database. **White-label: the word "Odoo" never appears in a caption,
title, phrase, spoken text or any text a viewer can see or hear.** Owner fault rule: film around small
cosmetic screen faults and LIST them in the report; fix only what a user would trip on — keep product fixes
minimal, each with a test, a version bump and a line in the report; never change how pay, time or leave is
calculated; never widen who can see or change a person's record. The existing 50 videos must record and
export exactly as before.

You work in worktree `hv-batch3` (branch `hv-batch3`), cut from batch 2's head. Keep changes additive: another
session may still be fixing batch 2 files in `hv-batch2` (cases `office.*` of batch 2, `time-story.js`,
`seed/b2.sh`) — do not edit those; add a `people-story.js` of your own if you need shared helpers.

## The ten videos (each 60–120 s, wide, 3–6 chapters, role `office`, group "Back office", en + vi screens,
en/vi/id voice and captions)

| Key (suggested) | Question it answers | Screen (confirm in the code) |
|---|---|---|
| `office.find-someone` | How do I find someone and see what payroll still needs from them? | People → Employees |
| `office.renew-or-end-a-contract` | How do I renew or end a contract? | People → Contracts |
| `office.decide-a-probation` | How do I decide a probation? | People → Probation (or where it is decided) |
| `office.promote-or-move-someone` | How do I promote or move someone? | People → the job change / growth route |
| `office.change-a-manager` | How do I give someone a new manager? | People → Employees / Managers |
| `office.update-people-from-a-file` | How do I update many people from a spreadsheet, and undo it? | People → Updates |
| `office.ask-a-new-starter-for-details` | How do I ask a new starter for their details? | People → Joining |
| `office.prepare-for-a-joiner` | How do I get ready for someone's first day? | People → Joining board / onboarding |
| `office.see-who-reports-to-whom` | How do I see who reports to whom? | People → Org chart (if it is a finished screen) |
| `office.keep-a-document-on-file` | How do I keep someone's document on file? | People → the person's documents |

Must not repeat `office.add-an-employee`, `office.change-pay` or `office.record-a-leaver`. If a task has no
screen an officer can finish end to end with practice data (raw list/form only, needs email or an outside
service, feature off by design), do not invent one: put it in `B3_NEEDS.md` and take the next most useful
People task from `BACKOFFICE_VIDEO_BATCHES.md` row 3. Aim to deliver ten recordable videos. Nothing in a
video may show a real person's data: practice people only (names as in the existing seed).

Seed: as few new variants as possible, each seeded twice with identical output; `seed/b3.sh` like `seed/b2.sh`
(en|vi [variant], serve); deactivate outgoing mail (joining invitations must not send); refuse any database
but `hv_demo`. Dates relative to "today" in the practice company's time zone; cases must still work on the
first days of a month or year (today is 31 Dec 2026).

Learn mapping where a station fits; matching terms en/vi/id with ≥ 8 corpus lines per video, watching the
neighbours (`office.add-an-employee`, `office.change-pay`, `office.record-a-leaver`, employee `profile.*`
videos). Access: each video is offered only to people who can open that screen.

Tests and report as in the earlier briefs; report `B3_PEOPLE_VIDEOS_REPORT.md`, open questions `B3_NEEDS.md`,
and the exact seed/record/export commands for the orchestrator.
