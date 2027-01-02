# HELPVIDEOS batch 5 — ten Leave videos, plus a "Help videos" link on Learning

Owner go-ahead 31 Dec 2026 (afternoon). Back-office videos go area by area in batches of about ten; this is
batch 5 (Leave). See `BACKOFFICE_VIDEO_BATCHES.md` row 5. Live today: 70 guides (20 employee, 50 back office).

Everything in `N4_SIX_OFFICE_VIDEOS_BRIEF.md`, `B1_PAY_VIDEOS_BRIEF.md`, `B2_TIME_VIDEOS_BRIEF.md`,
`B3_PEOPLE_VIDEOS_BRIEF.md` and `B4_HIRING_VIDEOS_BRIEF.md` applies unchanged — read them and their reports,
every "run N fixes" section, the `B*_RUN*_failures.txt` lists, `B2_FIX1.md` and `B4_FIX1.md` (what the
end-of-batch check sends back: a caption must never claim something the screen contradicts; a caption names a
button exactly as the screen does; end on the visible proof, not on a button; keep captions clear of the
control being pressed; scroll a target into view after focus; dismiss the Learn field-help card; outline whole
cells). In short: you write seed additions (`seed/b5.sh en|vi`), case scripts, exporter/catalogue entries
(`--b5-only`, `--prepare-b5`), access rules, matching terms with corpus lines, "Show me how" buttons and tests;
you do not commit, push, deploy, run the app, the recorder or a database (your sandbox cannot reach them, and
cannot `git add` in this linked worktree). **White-label: the word "Odoo" never appears in a caption, title,
phrase, spoken text, label, translation or any text a viewer can see or hear** (technical identifiers stay).
Owner fault rule: film around small cosmetic screen faults and LIST them in `B5_NEEDS.md`; fix what a user
would trip on — minimal product fixes, each with a test, a version bump and a report line; never change how
leave balances or pay are calculated; never widen who can see or approve someone's leave. The existing 70
videos must record and export exactly as before. No laptop paths (`/Users/...`) in any committed file.

You work in worktree folder `hv-batch4`, branch `hv-batch5`, cut from `origin/19.1`. Keep changes additive; do
not edit batch 1–4 cases or their seeds.

## Languages
Same as batches 1–3 (not Hiring): screens recorded in English and Vietnamese; Voice and Captions in English,
Vietnamese and Indonesian as those batches did. No Indonesian-screen recording for Leave.

## The ten videos (60–120 s, wide, 3–6 chapters, role `office`, group "Back office")

| Key (suggested) | Question it answers |
|---|---|
| `office.apply-leave-for-someone` | How do I put in leave for an employee who cannot do it themselves? |
| `office.check-a-leave-balance` | How do I check how much leave someone has left, and where the number comes from? |
| `office.see-who-is-off` | Who is off this month? (leave calendar) |
| `office.add-leave-days` | How do I give someone extra leave days (or correct a balance)? |
| `office.refuse-a-leave-request` | How do I refuse a request and tell the employee why? |
| `office.cancel-approved-leave` | How do I cancel or shorten leave that was already approved? |
| `office.add-public-holidays` | How do I add a public holiday? |
| `office.change-who-approves-leave` | How do I change who approves leave? |
| `office.add-a-kind-of-leave` | How do I add a new kind of leave? |
| `office.set-leave-rules-for-a-group` | How do I set leave rules for a group of staff? (Leave policies studio) |

`office.approve-leave` already exists — do not duplicate it; keep the matcher from confusing the neighbours
(approve / refuse / cancel / apply-for-someone, and the employee videos about asking for leave). If a task
cannot be done on a premium screen (it lands on a raw list or form), prefer another Leave task that can, and
say so in `B5_NEEDS.md`. Aim to deliver ten recordable videos.

Nothing may send a real email or reach an outside service. Practice people only (invented names consistent
with the existing seed).

Seed: as few variants as possible, each seeded twice with identical output; refuse any database but
`hv_demo`. **Year change:** recording happens on or after 1 Jan 2027 in the practice company's time zone
(Vietnam). Dates relative to "today"; the seed must give the practice people usable 2027 leave balances and a
few requests and approved leave in January 2027, so balances, the calendar and "this month" are not empty.

Learn mapping where a station fits; matching terms en/vi/id with ≥ 8 corpus lines per video. Access: each
video offered only to people who can open that screen (leave officers / HR for requests and balances;
administrators for set-up screens — follow the screen's own gate).

## Also in this batch: "Help videos" link on Learning
The owner looked for the videos under **Learning** (graduation-cap entry, the company-courses hub from
`pb_training`) and did not find them; they live under **Help** (`learn_hub`, tab "Help videos"). Add a small,
clearly visible "Help videos" link on the Learning hub that opens Help on the Help videos tab. Rules: shown
only when the person has at least one back-office video offered; `pb_training` may be absent (no hard
dependency that forces an install — pick the direction that keeps both modules optional); premium Payobook
look (shared tokens/buttons, Lucide icon), works at desktop and phone width, keyboard-focus visible, contrast
4.5:1; label translated in vi and id; a test; version bump of whichever module carries it.

Tests and report as before: `B5_LEAVE_VIDEOS_REPORT.md`, `B5_NEEDS.md`, exact seed/record/export commands,
and the list of product modules changed with versions.
