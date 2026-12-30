# HELPVIDEOS N4 — six more back-office videos

Owner chose the set on 30 Dec 2026 (Sydney). You write the seed additions, the six case scripts, the catalogue /
exporter entries, the product access rules and the "Show me how" buttons on the six screens. You do not commit,
push, deploy, start the app, run the recorder or touch a database (your sandbox cannot reach them). The
orchestrator records the videos and runs upgrades, and sends failures back to this session.

Read first (do not work these out again): in this folder `HELPVIDEOS_PROGRAM.md` (rules R1–R11),
`HELPVIDEOS_FACTS.md`, `HELPVIDEOS_LEDGER.md` (traps), `P5_OFFICE_BRIEF.md`, `P5_OFFICE_REPORT.md`,
`N1_BACKOFFICE_VIDEOS_BRIEF.md`, `N1_BACKOFFICE_VIDEOS_REPORT.md`, `N2_N3_PAYAI_LEARN_BRIEF.md` and its report;
then `tools/help-video/README.md`, `seed/README.md`, `seed/seed.py`, the four `cases/office.*.js`,
`export-catalog.js`, and `pb_help_videos/videos.py` (`office_allowed`, `_office_videos`, `_offer`, `_score`),
`static/src/office.js`, `office_logic.js`.

## Hard rules

- **White-label: the word "Odoo" never appears in a caption, title, search phrase, spoken text or any other text
  a viewer can see or hear.** Technical identifiers in code stay.
- Captions and titles use the words on the screen, very easy English, short sentences. Vietnamese captions use
  the product's own labels from the modules' `i18n` files; where a back-office label is not translated, say the
  label as the screen shows it and list it in the report. Indonesian: title, phrases, voice and captions as for
  the first four office videos (Indonesian speech over the English screen).
- Invented people only, practice company DEMO Sunrise Trading. No passwords, no customer names, no absolute
  local paths in the repo. The seed still refuses any database but `hv_demo`.
- A failed check means no video. **Owner rule (30 Dec): film around small, cosmetic screen faults and LIST them
  in the report; fix only what a user would trip on** (wrong result, dead button, misleading or wrong words on
  the filmed path, something a caption would have to lie about). A fix needs a version bump and a line in the report.
- The existing 24 videos must record and export exactly as before.
- Only people who can open a screen are offered its video: every new row needs an `access` entry and an
  `office_allowed` rule that follows the screen's real gate (menu visibility + the groups the screen itself
  requires), with tests like the existing four.

## The six videos (each 60–120 s, wide, 3–6 named chapters, role `office`, group "Back office")

Find the real current screens in the code; name every button as the screen names it. Keys are suggestions;
keep the `office.` prefix.

| Key | Question it answers | Notes |
|---|---|---|
| `office.approve-overtime` | How do I approve an overtime request? | Where HR / a time officer sees waiting overtime requests; open one, check hours and reason, approve; show where it goes next (timesheet / pay). |
| `office.fix-a-clock-time` | How do I fix a wrong or missing clock time for someone? | Attendance review (Today / the day's exceptions) or the employee's clock-fix request queue — pick the path an HR officer uses most; show a missing clock-out being fixed and the day turning OK. |
| `office.plan-shifts` | How do I plan next week's shifts? | The shift planning / roster screen: pick the week, give shifts to the three practice people, publish so employees can see and confirm. |
| `office.send-payslips` | How do I send payslips to employees? | From a finished pay run: publish / send payslips, and show where an employee will see it. Must not send real email: the practice copy has no outgoing mail; state in the report what the screen does when mail is off. |
| `office.change-pay` | How do I change someone's pay? | The employee's contract (the editable contract panel): new wage from a date, save, and where the change shows. Use the product's own pay-change path (if there is a guided "pay change" flow, film that). |
| `office.record-a-leaver` | How do I record that someone is leaving? | The product's leaving / offboarding path for an employee: last day, reason, what happens to their access and final pay. Use a fourth practice person created by the seed for this case only. |

If one of these tasks has no screen an HR officer can finish end to end (for example no leaving flow), do not
invent one: say so in `N4_NEEDS.md` with what exists, and propose the nearest real task.

## Seed additions (idempotent; print new ids in the `HV SEED OK` line)

State each case needs, created only if missing, each case starting from a fresh snapshot: a waiting overtime
request from Lan; a day last week where Minh has a clock-in and no clock-out; an empty roster for next week with
shift templates ready; a finished pay run whose payslips are not yet sent; Lan's running contract; a fourth
practice person (invented name, `@sunrise.example`) with a running contract for the leaver case. Hoa keeps only
the practice company and gets only the rights an HR and payroll officer needs.

## Catalogue, matching and product hooks

- Add the six rows through the exporter inputs (never hand-edit `catalog.json`); `screen` {tag, lens?, tab?} of
  the real screen; `access`; `learn: [...]` station keys where a matching Learn station exists (read
  `learn_content.json`; leave out when none fits).
- Matching (`_score` and its corpus `tests/offers.tsv`): add terms for the six in en/vi/id with positive and
  negative lines, at least 8 lines per video. Watch the new neighbours: "approve overtime" vs the employee video
  `time.ask-for-overtime`; "fix a clock time" vs `time.fix-a-clock-time`; "send payslips" vs
  `pay.open-your-payslip`; office people get the office one in the drawer, employees get the employee one on
  their page. The N2 rule that record-detail questions (salary, contract…) do not get the add-employee video
  must still hold, while "how do I change someone's pay" now gets `office.change-pay`.
- "Show me how" button on each of the six screens, exactly like the first four (same component, compact round
  button at ≤1000 px, title tooltip, no header height change at narrow widths). If a screen has no sensible
  header slot, skip the button, keep the video in Help → Help videos, and say so.
- Update every pinned test (key sets, counts 24 → 30) and the offline tests; bump module versions.

## Tests you run (offline)

`python3 -B pb_help_videos/tests/office_offline.py`; `node --test pb_help_videos/tests/*.cjs
tools/help-video/test/export.js`; `cd tools/help-video && node test/captions.js && node test/errors.js &&
node test/phone.js && node test/office.js && node test/voices.js` (say which need local packages);
`python3 -B -m unittest tools/tests/test_backoffice_review.py`; python compiles, XML/JSON/PO parse.

## Report

Write `docs/handovers/helpvideos/N4_SIX_OFFICE_VIDEOS_REPORT.md`: files changed, versions, the screen and menu
path chosen for each video and why, every selector you could not verify without a running app, untranslated
labels met, product faults noticed, the exact commands for the orchestrator to seed, snapshot and record each
case. Open questions go to `N4_NEEDS.md`.

## Small leftovers from the N2 re-check (do these too, with corpus lines)

1. Vietnamese "duyệt đơn xin nghỉ" gets the leave-approval text but no video chip: add the term to the matcher.
2. A plain Vietnamese "…được không?" / "…không?" question ("Tôi thêm nhân viên được không?") loses its video
   because "không" always blocks. Treat "không" as a negation only when it comes before the verb
   ("không khóa tuần"), not as a sentence-final question word. Same for English "I don't know how to add an
   employee" / "why can't I lock the week?" (not a refusal to do it: offer the video).
3. "Is there leave waiting for me to approve?" (a pending-decision question, not a how-to) shows the leave video
   under "I do not have an answer for that": no video for pending-decision questions.
4. With the drawer or Learn switched to Vietnamese on an English account, the player's own labels (Close, Voice,
   Captions) and the Help videos tab stay English: use the passed language for the player's labels if cheap.
