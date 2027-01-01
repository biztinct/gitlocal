# HELPVIDEOS batch 6 — ten Set-up videos

Owner go-ahead 1 Jan 2027 (afternoon): "start the Set-up batch". Back-office videos go area by area in batches
of about ten; this is batch 6 (Set-up). See `BACKOFFICE_VIDEO_BATCHES.md` row 6. Live today: 81 guides
(20 employee, 61 back office).

Everything in `N4_SIX_OFFICE_VIDEOS_BRIEF.md`, `B1_PAY_VIDEOS_BRIEF.md`, `B2_TIME_VIDEOS_BRIEF.md`,
`B3_PEOPLE_VIDEOS_BRIEF.md`, `B4_HIRING_VIDEOS_BRIEF.md` and `B5_LEAVE_VIDEOS_BRIEF.md` applies unchanged —
read them and their reports, every "run N fixes" section, the `B*_RUN*_failures.txt` lists, `B2_FIX1.md`,
`B4_FIX1.md`, `B5_FIX_ROUND_CHECK.md` and `B5_FIX_ROUND_2.md` (what the end-of-batch checks send back: a
caption must never claim something the screen contradicts; a caption names a button exactly as the screen
does, in the screen's own language for the vi recording; end on the visible proof, not on a button; keep
captions clear of the control being pressed; scroll a target into view after focus; dismiss the Learn
field-help card; outline whole cells; a video's "Show me how" belongs on the screen where the task is done;
offer a video to everyone who can really open its screen and to nobody else). In short: you write seed
additions (`seed/b6.sh en|vi|serve`), case scripts, exporter/catalogue entries (`--b6-only`, `--prepare-b6`),
access rules, matching terms with corpus lines, "Show me how" buttons and tests; you do not commit, push,
deploy, run the app, the recorder or a database (your sandbox cannot reach them, and cannot `git add` in this
linked worktree). **White-label: the word "Odoo" never appears in a caption, title, phrase, spoken text,
label, translation or any text a viewer can see or hear** (technical identifiers stay). All viewer-facing
text in very easy English with Vietnamese and Indonesian versions.

Owner fault rule: film around small cosmetic screen faults and LIST them in `B6_NEEDS.md`; fix what a user
would trip on — minimal product fixes, each with a test, a version bump and a report line. **Set-up screens
are sensitive:** never widen who can see or change access, approvals, pay schemes, rates or bank details;
never change how pay is calculated; do not touch `biz_access` policy logic (another session owns Access
Studio — list any fault you find there in `B6_NEEDS.md` instead of fixing it). The existing 81 videos must
record and export exactly as before. No laptop paths (`/Users/...`) in any committed file.

You work in worktree folder `hv-batch4`, branch `hv-batch6`, cut from `origin/19.1` (which holds batch 5).
Keep changes additive; do not edit batch 1–5 cases or their seeds (the shared `seed/seed.py` may gain new
functions; the batch 1–5 seeds must give identical output).

## Languages
Screens recorded in English and Vietnamese; Voice and Captions in English, Vietnamese and Indonesian. No
Indonesian-screen recording.

## The ten videos (60–120 s, wide, 3–6 chapters, role `office`, group "Back office")

| Key (suggested) | Question it answers |
|---|---|
| `office.give-someone-access` | How do I give a colleague access to a part of the system (a role)? |
| `office.hand-over-access-while-away` | How do I hand my access or approvals to someone while I am away? |
| `office.change-a-sign-in` | How do I change someone's sign-in email, reset their password link, or switch a sign-in off? |
| `office.change-who-approves-something` | How do I change who approves a kind of request (approval routes)? |
| `office.update-company-details-and-logo` | How do I change the company name, address and logo? |
| `office.set-up-shifts-and-working-weeks` | How do I set up a shift or a working week? |
| `office.set-up-a-pay-scheme` | How do I set up (or copy) a pay scheme? |
| `office.update-an-insurance-rate` | How do I update a social insurance / statutory rate from a date? |
| `office.change-a-letters-wording` | How do I change the wording of a letter or document template? |
| `office.set-up-the-bank-file` | How do I set up the bank's payment file format? |

`office.change-who-approves-leave` (batch 5) already exists — the approvals video here must be about a
non-leave request and the matcher must keep the two apart. If a task cannot be done on a premium screen (it
lands on a raw list or form), or the screen is platform-only (Tenants, Companies, Client set-up, Updates
desk, Navigation), prefer another everyday Set-up task that a client administrator can do on a premium
screen, and say so in `B6_NEEDS.md`. Use the Access screens as they are on `origin/19.1` today (People →
Access keeps four tabs; Access Studio keeps seven; roles are given to people from the People/Access side, not
from Screens). Aim to deliver ten recordable videos.

Nothing may send a real email or reach an outside service (password links, bank files and letters stay
inside the practice copy; a password reset must not send mail — show the screen up to the point of sending,
or use a practice mail catcher the existing seed already provides). Practice people only (invented names
consistent with the existing seed). No real bank names' logos or account numbers; invented sample values.

Seed: as few variants as possible, each seeded twice with identical output; refuse any database but
`hv_demo`. Dates relative to "today". **Month change lesson from batch 5:** a snapshot seeded in one month is
re-seeded in the next; every `ensure` must tolerate rows created under an earlier "today" (look up by the
stable key, not by a date that moves). Screens that take their year from the server clock (UTC) must not be
compared with the practice company's local date.

Learn mapping where a station fits; matching terms en/vi/id with ≥ 8 corpus lines per video. Access: each
video offered only to people who can open that screen — most of these are administrator screens; follow each
screen's own gate exactly, and add tests that a payroll officer, an HR officer, a manager and an employee
without the gate are not offered it.

Tests and report as before: `B6_SETUP_VIDEOS_REPORT.md`, `B6_NEEDS.md`, exact seed/record/export commands,
and the list of product modules changed with versions.
