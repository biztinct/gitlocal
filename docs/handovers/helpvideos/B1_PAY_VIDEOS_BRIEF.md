# HELPVIDEOS batch 1 — ten Pay videos

Owner plan (30 Dec 2026): after the six N4 videos, back-office videos go area by area in batches of about ten;
this is batch 1 (Pay). See `BACKOFFICE_VIDEO_BATCHES.md` for the whole plan.

Everything in `N4_SIX_OFFICE_VIDEOS_BRIEF.md` applies unchanged — read it and its report (including "Run 1
fixes": the lessons from the first recording passes: wait for the right week/response before reading a list,
keep pointers clear of the notification area, product toasts are part of the task, 120 s ceiling, PDF maker is
now available on the practice machine). In short: you write seed additions, case scripts, exporter/catalogue
entries, access rules, matching terms with corpus lines, "Show me how" buttons and tests; you do not commit,
push, deploy, run the app, the recorder or a database. **White-label: the word "Odoo" never appears in a
caption, title, phrase, spoken text or any text a viewer can see or hear.** Owner fault rule: film around small
cosmetic screen faults and LIST them in the report; fix only what a user would trip on (version bump + report line).
The existing 30 videos must record and export exactly as before.

You are working in a separate worktree (`hv-batch1`, branch `hv-batch1`), cut from the N4 commit. The N4
videos are being checked in another folder; a small fix round may land there later and will be merged in by
the orchestrator — keep your changes additive (new cases, new seed variant(s), new rows) and avoid rewriting
shared code where an addition will do, so the merge stays simple.

## The ten videos (each 60–120 s, wide, 3–6 chapters, role `office`, group "Back office", en + vi screens,
en/vi/id voice and captions)

Find the real screens in the code (Payroll hub `pb_pay_hub` lenses) and name every button as the screen does.

| Key (suggested) | Question it answers | Screen |
|---|---|---|
| `office.load-pay-data` | How do I load this month's pay data? | Payroll → Inputs |
| `office.check-a-payslip` | How do I check one person's payslip? | Payroll → Payslips |
| `office.compare-with-last-month` | How do I compare this month with last month and download it? | Payroll → Results |
| `office.send-run-for-approval` | How do I send a pay run for approval, and approve it? | Payroll → Runs (must not repeat `office.run-a-pay-run`: start from a calculated run) |
| `office.download-the-bank-file` | How do I download the bank file? | Payroll → Pay out (Money out) |
| `office.check-final-pay` | How do I check a leaver's final pay? | Payroll → Settle (only if the feature can be on for the practice company) |
| `office.hold-someones-pay` | How do I hold someone's pay? | Payroll → Payslips |
| `office.back-pay-and-part-months` | How do I check back pay and part-month pay? | Payroll → Adjust (feature switch) |
| `office.pay-a-bonus` | How do I pay a one-off bonus? | Payroll → Awards |
| `office.give-a-loan` | How do I give a loan or salary advance? | Payroll → Loans |

If a task has no screen an officer can finish end to end with practice data (feature off by design, raw
list/form only, needs an outside system), do not invent one: put it in `B1_NEEDS.md` with what exists and
propose the next most useful Pay task from `BACKOFFICE_VIDEO_BATCHES.md` (for example: reject a pay run, mark
someone as paid another way, resend payslips that failed, work out insurance and tax owed, see payroll dates).
Aim to deliver ten recordable videos.

Seed: one new variant per distinct starting state, as few as possible (share a state between cases wherever a
case does not change what another needs); each seeded twice with identical output; print ids in `HV SEED OK`;
deactivate outgoing mail; refuse any database but `hv_demo`. Provide `seed/b1.sh` like `seed/n4.sh` (en|vi
[variant], serve) and say in the report exactly which commands the orchestrator runs, in order.

Learn mapping (`learn`) where a station fits; matching terms en/vi/id with ≥ 8 corpus lines per video, watching
neighbours (`office.send-payslips`, `office.run-a-pay-run`, `office.change-pay`, employee `pay.*` videos).

Tests and report as in the N4 brief; report file `B1_PAY_VIDEOS_REPORT.md`, open questions `B1_NEEDS.md`.
