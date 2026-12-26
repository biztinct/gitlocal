# P2 seed brief: data for the 18 new cases

You are a worker for the HELPVIDEOS programme. Read `HELPVIDEOS_PROGRAM.md`, `HELPVIDEOS_FACTS.md`,
`HELPVIDEOS_LEDGER.md`, `P1B_SEED_BRIEF.md`, `P1B_REPORT.md` (all in `docs/handovers/helpvideos/`), then
`tools/help-video/seed/seed.py` and its README. Do this brief only. Do not start other agents, commit, push, deploy,
install packages, or run the seed (you cannot reach the database; the orchestrator runs it and sends errors back).
Files in scope: `tools/help-video/seed/seed.py`, `seed/README.md`, and your report. Do not change cases, the kit or
product modules.

## Goal
Extend `seed.py` so the practice company holds everything the 21 first-set cases need. The needs are written by the
case authors in `P2_NEEDS_A.md`, `P2_NEEDS_B.md`, `P2_NEEDS_C.md`. Read each need, read the product code it points to
and the case file itself (`tools/help-video/cases/*.js`), and seed what makes the case's checks true. Where two cases
want conflicting data (for example the clock case wants today without clock times, while Home must still show exactly
one missing day, and the existing three cases must keep passing), resolve it in the seed if you can and say how; if a
case must change instead, say exactly which line and why in the report, do not edit it.

## Rules (as P1B)
- Refuses any database other than `hv_demo`; safe to run twice; one transaction, roll back on error; ends with one line
  `HV SEED OK {json}`. Use the ORM and the product's own methods, no raw SQL writes unless the ORM cannot do it (say why).
- Only the practice company's records; do not change other companies' data beyond what P1B already does.
- All names in data are natural (people) or prefixed DEMO (company); never a real client's name; never the word
  "Odoo" in any text a user can see. Files (a policy PDF, a sample document) are generated in code, no downloads.
- Names shown to the employee (leave types, policy titles, HR answers, holiday names) get Vietnamese and Indonesian
  translations where the field is translatable. Also translate the three payslip line names and anything P1B seeded
  that still shows in English on Vietnamese or Indonesian screens, where the field allows it.
- The login language reset stays (trap T5).

## Report (final message, at most 300 words; also save as `docs/handovers/helpvideos/P2_SEED_REPORT.md`)
What was added per case, conflicts and how they were resolved, case lines that must change, what you could not confirm
by reading.
