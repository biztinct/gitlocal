# HELPVIDEOS batch 7 — ten "Across areas" videos (the last planned batch)

Owner plan (31 Dec 2026, confirmed by the 1 Jan go-aheads): back-office videos area by area in batches of about
ten; remaining after Set-up: Across areas. See `BACKOFFICE_VIDEO_BATCHES.md` row 7. Live today: 91 guides
(20 employee, 71 back office).

Everything in `N4_SIX_OFFICE_VIDEOS_BRIEF.md` and the `B1`…`B6` briefs applies unchanged — read them and their
reports, every "run N fixes" section, the `B*_RUN*_failures.txt` lists, `B2_FIX1.md`, `B4_FIX1.md`,
`B5_FIX_ROUND_CHECK.md`, `B5_FIX_ROUND_2.md` and `B6_FIX_ROUND_CHECK.md` (all three rounds). Lessons the checks
keep sending back — get them right the first time:
- a caption never claims something the screen contradicts, and names a button exactly as the screen shows it,
  in the screen's language for the vi recording; end on the visible proof;
- the vi take must not be slower than the en take (no waits tied to English text; prepare speech before recording);
- a video's "Show me how" sits on the screen where the task is done, fits at 390 px, one button per screen;
- offer a video to everyone who can really open and use its screen (follow the screen's own gate, including
  optional modules' groups) and to nobody else; direct media links follow the same rule;
- a new matcher phrase must not steal questions from existing guides: singular AND plural forms, en/vi/id,
  with corpus lines in `offers.tsv` for the new guide and for the neighbours it could shadow;
- new vi/id entries must actually load (the `.pot` must carry the source; see the tidy3 Vietnamese test);
- practice data must show no error badge, no empty field a caption points at, invented names only.

In short: you write seed additions (`seed/b7.sh en|vi|serve`), case scripts, exporter/catalogue entries
(`--b7-only`, `--prepare-b7`), access rules, matching terms with corpus lines, "Show me how" buttons and tests;
you do not commit, push, deploy, run the app, the recorder or a database (your sandbox cannot reach them and
cannot `git add` in this linked worktree). **White-label: the word "Odoo" never appears in a caption, title,
phrase, spoken text, label, translation or any text a viewer can see or hear** (technical identifiers stay).
Very easy English, with Vietnamese and Indonesian versions.

Owner fault rule: film around small cosmetic screen faults and LIST them in `B7_NEEDS.md`; fix what a user
would trip on — minimal product fixes, each with a test, a version bump and a report line; never change how
pay, leave balances or approvals are decided; never widen who can see or approve anything; never weaken
PayAI privacy rules. The existing 91 videos must record and export exactly as before. No laptop paths
(`/Users/...`) in any committed file.

You work in worktree folder `hv-batch4`, branch `hv-batch7`, cut from `origin/19.1` (which holds batches 1–6).
Keep changes additive; do not edit batch 1–6 cases or their seeds (shared `seed/seed.py` may gain functions;
earlier seeds must give identical output; every `ensure` must tolerate rows made under an earlier "today").

## Languages
Screens recorded in English and Vietnamese; Voice and Captions in English, Vietnamese and Indonesian.

## The ten videos (60–120 s, wide, 3–6 chapters, role `office`, group "Back office")

| Key (suggested) | Question it answers |
|---|---|
| `office.approve-from-the-inbox` | How do I approve a request, or send it back, from my Inbox? |
| `office.approve-several-from-the-inbox` | How do I approve several requests in one go? (must differ from the batch 2 Time video about several time requests) |
| `office.prepare-a-government-report` | How do I prepare a statutory / government report for the month? |
| `office.download-the-payroll-report` | How do I download the payroll report for a month? |
| `office.build-your-own-report` | How do I build my own report (pick columns, filter, save)? |
| `office.ask-payai-for-a-report` | How do I ask PayAI for a report or a chart? (AI must be off or a practice stand-in: no outside call; show a typed question that works without AI, per the PayAI Desk "typed questions without AI" feature) |
| `office.answer-an-hr-question` | How do I answer an employee's HR question (Ask HR)? |
| `office.send-an-announcement` | How do I send an announcement to staff? |
| `office.check-an-expense-claim` | How do I check and approve an expense claim? |
| `office.see-who-changed-something` | How do I see who changed something (history / audit)? |

"Approve a business trip" from the plan row is the reserve: use it to replace any task above that cannot be
done on a premium screen (some Ask HR, Expense claims and "Open full list" links open raw list/form pages —
prefer the premium route; if none exists, swap and say so in `B7_NEEDS.md`). Aim to deliver ten recordable
videos. Nothing may send a real email, announcement, notification to a real address, or reach an outside
service or AI provider. Practice people only.

Learn mapping where a station fits; matching terms en/vi/id with ≥ 8 corpus lines per video. Tests and report
as before: `B7_ACROSS_AREAS_VIDEOS_REPORT.md`, `B7_NEEDS.md`, exact seed/record/export commands, product
modules changed with versions.
