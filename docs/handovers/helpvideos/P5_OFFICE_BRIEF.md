# P5 brief: first back-office videos (wide, computer shape)

Owner approved on 27 Dec 2026 (Sydney): start back-office videos with the four tasks done most often.
You write the recorder changes, the seed additions and the case scripts. You do not commit, push, deploy, start
the app, run the recorder or touch a database (your sandbox cannot reach them). The orchestrator runs everything
and sends failures back to this session.

Read first (do not work these out again): `HELPVIDEOS_PROGRAM.md` (rules R1 to R11), `HELPVIDEOS_FACTS.md`,
`HELPVIDEOS_LEDGER.md` (traps T1 to T13), `P2_FIX_BRIEF.md` in this folder; `tools/help-video/README.md`, `kit.js`,
`run.js`, `config.js`, `cases/common.js`, two finished cases, `seed/seed.py` and `seed/README.md`.

## Hard rules

- **White-label: the word "Odoo" never appears in a caption, title, search phrase, spoken text or any other text
  a viewer can see or hear.** Technical identifiers in code stay as they are.
- Captions and titles use the words on the screen, in very easy English, short sentences. Vietnamese and
  Indonesian captions use the product's own labels from the modules' `i18n` files where the screen is translated;
  where a back-office label is not translated, say the label as the screen shows it and list it in the report.
- Invented people only, the practice company DEMO Sunrise Trading. The seed still refuses any database but `hv_demo`.
- No passwords in the repo. A failed check means no video; a product fault is reported, never edited around.
- Existing phone cases must keep recording exactly as before. Do not change their behaviour.

## 1. Recorder: a wide mode

- A case sets `meta.shape = 'wide'` (default stays the phone shape). Wide = 1280 x 720 CSS px at 1.5x (rule R4),
  a desktop browser identity, mouse pointer instead of the tap ring: show a clear pointer dot that moves to the
  control, the same orange highlight, and a click pulse.
- The back office is a single-page app: add what the kit needs to wait for it to settle (no loading bar, no
  pending requests, the target visible and not moving) before highlight and click, and to open a menu path by its
  visible names. Keep selectors based on roles, names and stable data attributes, never on generated class hashes.
- Sign-in for wide cases goes through the normal sign-in page and is not recorded; the recording starts on the
  first screen of the task. The screen language comes from the user's language setting; the seed or the kit sets
  it for the run and puts it back (see how the phone run handles `user.lang`).
- `run.json` and `catalog.json` carry `shape` and `role: 'office'`. Chapters come from the steps as today, and
  each wide case names 3 to 6 chapters in plain words (these become the "jump to a step" list in the product).
- Voice, subtitles, error checks and the overrun rule work as for phone cases.

## 2. Seed additions (idempotent, same file)

- Hoa Pham (`hoa@sunrise.example`) gets what an HR and payroll officer needs to do the four tasks, and only the
  practice company in her allowed companies so no other demo company shows on screen.
- State each case needs, created only if missing: a pay run for the current month that is ready to work on with
  the three practice people; one waiting leave request from Lan for a date next month; a complete set of clock
  times for the last whole week or month so that it can be reviewed and closed. Print the new ids in the
  `HV SEED OK` line. Each case must also start from a fresh copy of the seeded database, so do not rely on order.

## 3. Four cases, each 1 to 2 minutes (hard ceiling 2 minutes), in en, vi and id

Find the real current screens in the code and name every button as the screen names it.

| File | Question the video answers | Starts at |
|---|---|---|
| `cases/office.run-a-pay-run.js` | How do I run this month's pay? | the Payroll area, pay runs |
| `cases/office.add-an-employee.js` | How do I add a new employee? | the guided "Add employee" screen |
| `cases/office.approve-leave.js` | How do I approve a leave request? | where an HR officer sees waiting requests |
| `cases/office.close-the-time.js` | How do I check and close the time for a period? | Attendance review / Weekly close |

For each: title, search phrases, group "Back office", role `office`, the pages or menu path it belongs to (kept in
the catalogue so the product can later show the video beside that screen), steps with captions in three
languages, and silent checks after the steps that prove the result (for example the pay run state, the new
employee's name in the list, the leave request state, the period marked closed).

## Report

Write `docs/handovers/helpvideos/P5_OFFICE_REPORT.md`: files changed, the screens and menu paths you chose and
why, every selector you could not verify without a running app, untranslated back-office labels you met, and any
product fault you noticed while reading. Write open questions to `P5_OFFICE_NEEDS.md`.
