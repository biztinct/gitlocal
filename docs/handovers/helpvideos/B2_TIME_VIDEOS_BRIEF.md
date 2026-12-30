# HELPVIDEOS batch 2 — ten Time videos

Owner plan (30 Dec 2026): back-office videos go area by area in batches of about ten; this is batch 2 (Time).
See `BACKOFFICE_VIDEO_BATCHES.md`. Batch 1 (Pay, ten videos) and N4 (six) are recorded; 40 guides exist.

Everything in `N4_SIX_OFFICE_VIDEOS_BRIEF.md` and `B1_PAY_VIDEOS_BRIEF.md` applies unchanged — read both and
their reports, including every "run N fixes" section: those are the lessons from real recording passes (wait
for the right response before reading a list; scroll targets into view on the Vietnamese screen, labels are
longer; product toasts are part of the task; do not write to a live pay scheme from the seed; seed people the
way a real customer role is built; 60–120 s; PDF maker is available; the round help button must share the
existing header row from 320 to 1000 px and stay round on focus). In short: you write seed additions, case
scripts, exporter/catalogue entries, access rules, matching terms with corpus lines, "Show me how" buttons and
tests; you do not commit, push, deploy, run the app, the recorder or a database. **White-label: the word
"Odoo" never appears in a caption, title, phrase, spoken text or any text a viewer can see or hear.** Owner
fault rule: film around small cosmetic screen faults and LIST them in the report; fix only what a user would
trip on — and keep product fixes minimal, each with a test, a version bump and a line in the report; never
change how pay or time is calculated. The existing 40 videos must record and export exactly as before.

You work in worktree `hv-batch2` (branch `hv-batch2`), cut from batch 1's head. Keep changes additive.

## The ten videos (each 60–120 s, wide, 3–6 chapters, role `office`, group "Back office", en + vi screens,
en/vi/id voice and captions). Workforce hub `pb_workforce`, CLASSIC layout (not the grouped one).

| Key (suggested) | Question it answers | Screen |
|---|---|---|
| `office.see-who-is-late-today` | How do I see who is late or missing today? | Workforce → Today |
| `office.check-hours-and-download` | How do I check hours and download them? | Workforce → Time → Timeline / Hours grid |
| `office.approve-several-requests` | How do I approve several team requests at once? | Workforce → Approvals |
| `office.copy-last-weeks-shifts` | How do I copy last week's shifts? | Workforce → Schedule (must not repeat `office.plan-shifts`) |
| `office.ask-overtime-for-someone` | How do I ask for overtime for someone? | Workforce → Overtime |
| `office.make-a-shift-pattern` | How do I make a repeating shift pattern? | Workforce → Patterns |
| `office.reopen-a-locked-week` | How do I reopen a locked week? | Workforce → Close |
| `office.upload-a-punch-file` | How do I upload a punch file? | Workforce → Time → Import |
| `office.time-clock-stopped` | What do I do when a time clock stops sending? | Workforce → Time → Time clocks |
| `office.match-a-clock-number` | How do I match a clock number to a person? | Workforce → Time → Time clocks |

If a task has no screen an officer can finish end to end with practice data (needs a real device, feature
off by design, raw list/form only), do not invent one: put it in `B2_NEEDS.md` and propose the next most
useful Time task (for example: see who is working remotely, add a public holiday for the roster, refuse an
overtime request, set a labour budget, see where field staff checked in). Aim to deliver ten recordable videos.

Seed: as few new variants as possible, each seeded twice with identical output; `seed/b2.sh` like `seed/b1.sh`
(en|vi [variant], serve); deactivate outgoing mail; refuse any database but `hv_demo`. Dates are relative to
"today" in the practice company's time zone: make sure cases still work if recorded on the first days of a
month or of a year (today is 30–31 Dec 2026).

Learn mapping where a station fits; matching terms en/vi/id with ≥ 8 corpus lines per video, watching the
neighbours (`office.plan-shifts`, `office.approve-overtime`, `office.fix-a-clock-time`, `office.close-the-time`,
`office.approve-leave`, employee `time.*` videos).

Tests and report as in the earlier briefs; report `B2_TIME_VIDEOS_REPORT.md`, open questions `B2_NEEDS.md`,
and the exact seed/record/export commands for the orchestrator.
