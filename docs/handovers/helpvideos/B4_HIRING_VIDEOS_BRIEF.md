# HELPVIDEOS batch 4 — ten Hiring videos

Owner plan (30 Dec 2026): back-office videos area by area in batches of about ten; this is batch 4 (Hiring).
See `BACKOFFICE_VIDEO_BATCHES.md` row 4. Recorded so far: 60 guides (20 employee, 40 back office).

Everything in `N4_SIX_OFFICE_VIDEOS_BRIEF.md`, `B1_PAY_VIDEOS_BRIEF.md`, `B2_TIME_VIDEOS_BRIEF.md` and
`B3_PEOPLE_VIDEOS_BRIEF.md` applies unchanged — read them and their reports, every "run N fixes" section,
`B2_RUN1_failures.txt`, `B3_RUN1_failures.txt` and `B2_FIX1.md` (what the end-of-batch check sends back: a
caption must never claim something the screen contradicts; end on the visible proof, not on a button; keep
captions clear of the control being pressed; compare values the way a user sees them — an empty field is
'' or false). In short: you write seed additions, case scripts, exporter/catalogue entries (`--b4-only`,
`--prepare-b4`), access rules, matching terms with corpus lines, "Show me how" buttons and tests; you do not
commit, push, deploy, run the app, the recorder or a database. **White-label: the word "Odoo" never appears
in a caption, title, phrase, spoken text or any text a viewer can see or hear.** Owner fault rule: film
around small cosmetic screen faults and LIST them; fix only what a user would trip on — minimal product
fixes, each with a test, a version bump and a report line; never change how pay is calculated; never widen
who can see candidates or offers. The existing 60 videos must record and export exactly as before.

You work in worktree `hv-batch4` (branch `hv-batch4`), cut from batch 3's head. Keep changes additive; do not
edit batch 1–3 cases or their seeds.

## New in this batch: Indonesian screens
The owner's translation priority: Indonesian matters for Hiring and the employee pages. So every Hiring video
is recorded on English, Vietnamese AND Indonesian screens (`--lang all` must cover en, vi, id for these
cases; the office seed must be able to build an Indonesian-screen office snapshot, e.g. `HV_SCREEN=id
HV_OFFICE=1` → `hv_office_seeded_id`, and `seed/b4.sh en|vi|id`). Where an Indonesian label is missing or
wrong on a Hiring screen a recruiter uses in these ten tasks, that IS something a user trips on: fix the
translation (po) and list it. Elsewhere list only.

## The ten videos (60–120 s, wide, 3–6 chapters, role `office`, group "Back office")

| Key (suggested) | Question it answers |
|---|---|
| `office.open-a-role` | How do I open a new role? (the guided "Open a role" studio) |
| `office.add-a-candidate` | How do I add a candidate? |
| `office.move-a-candidate-on` | How do I move a candidate to the next stage? |
| `office.arrange-an-interview` | How do I arrange an interview? |
| `office.chase-interview-feedback` | How do I see and chase interview feedback? |
| `office.send-an-offer` | How do I send an offer? |
| `office.turn-a-candidate-down` | How do I turn a candidate down kindly? |
| `office.publish-a-role` | How do I publish a role on the careers page? |
| `office.confirm-someone-joined` | How do I confirm someone has joined? |
| `office.ask-for-a-hiring-request` | How does a manager ask to hire someone? |

Nothing may send a real email or reach an outside service (calendar, e-signature, job boards): outgoing mail
off in the seed, and if a step only works with an outside service, film up to the point a user can verify on
screen and say so in the caption, or replace the task (put it in `B4_NEEDS.md`) with the next most useful
Hiring task. Practice candidates only (invented names consistent with the existing seed; no real people).
Aim to deliver ten recordable videos.

Seed: as few variants as possible, each seeded twice with identical output; refuse any database but
`hv_demo`; dates relative to "today" in the practice company's time zone (today is 31 Dec 2026 – 1 Jan 2027:
cases must work across the year change).

Learn mapping where a station fits; matching terms en/vi/id with ≥ 8 corpus lines per video (Indonesian
questions matter here: at least 3 of the 8 in Indonesian), watching neighbours (`office.add-an-employee`,
`office.ask-a-new-starter-for-details`, `office.prepare-for-a-joiner`). Access: offered only to people who
can open Hiring.

Tests and report as before: `B4_HIRING_VIDEOS_REPORT.md`, `B4_NEEDS.md`, exact seed/record/export commands.
