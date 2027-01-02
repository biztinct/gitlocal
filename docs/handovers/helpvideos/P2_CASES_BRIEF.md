# P2 cases brief: the rest of the first set (18 videos)

You are a worker for the HELPVIDEOS programme. Read `docs/handovers/helpvideos/HELPVIDEOS_PROGRAM.md` (rules),
`HELPVIDEOS_FACTS.md`, `HELPVIDEOS_LEDGER.md` (traps T1-T9), `tools/help-video/README.md`, `kit.js`, and the three
working cases in `tools/help-video/cases/` (they record and pass). Then do ONLY the batch named in your prompt.
Do not start other agents, commit, push, deploy or install packages. You cannot reach the app or a browser; the
orchestrator runs the cases and sends failures back to you.

## What a case is
A short phone-size video (under 60 s, 4 to 8 steps) that shows one employee task on the "My Payobook" pages under
`/my`, signed in as Lan (see FACTS F-PEOPLE). Each step has one caption in English, Vietnamese and Indonesian, which is
also read aloud, so write captions that sound natural when spoken: one or two short sentences, very easy words, no
symbols, no brackets. A caption that names a button or page uses the exact label on screen in that language:
English from the templates, Vietnamese from the module's `i18n/vi_VN.po`, Indonesian from `i18n/id_ID.po` (Indonesian
screens are real now, so Indonesian captions use the Indonesian labels). Never the word "Odoo" anywhere.

## Rules
- One file per case: `tools/help-video/cases/<group>.<slug>.js` with the key given below. Same shape as the examples
  (`meta` with key, group, set 1, role employee, pages, title and ask phrases in en/vi/id; `run`).
- Selectors come from the templates and their scripts (`pb_me_portal`, `pb_ess_workforce`, `pb_timeoff`, `pb_ask_hr`,
  `pb_me_home`, and whatever module really renders the page: find it, do not guess). Prefer `name=`, `data-*`, `href`.
  Never select by visible text that differs by language. Cite template file and line in a comment above each selector.
- Each case has at least two `kit.check()` assertions that prove the screen shows the right thing (a number, a state,
  a saved value), not just that a button exists.
- Typed text: use `t(en, vi, id)` if the helper takes three values; if it takes two, say so in your report and use
  English for id for now.
- Do not edit `kit.js`, `run.js`, `config.js`, `cases/common.js`, the seed, other batches' files or product modules.
  If the kit lacks something (for example granting the browser's location or notification permission, or a file to
  upload), write the case as far as it can go and list the need in your report.
- **Data the case needs.** The practice company is built by `tools/help-video/seed/seed.py` (read it to see what
  exists). For anything more your cases need (a published policy, an answered HR question, a public holiday, a
  colleague on leave, a setting switched on), write it precisely in `docs/handovers/helpvideos/P2_NEEDS_<batch>.md`:
  model, field values, and the file and line that shows why the page needs it. The seed worker reads that file.
- If a task is not possible on the employee pages as built (no such page or button), do not invent it: write no case
  for it and explain in the report, with the nearest thing that does exist.

## Batches
**A (Start here, Get an answer)**
- `start.sign-in-and-home` Sign in and look round your Home page
- `start.put-on-your-phone` Put Payobook on your phone (whatever the product offers inside the page: install hint or
  page; the phone's own menus cannot be recorded)
- `start.turn-on-alerts` Turn on alerts
- `answers.see-your-requests` See everything you have asked for
- `answers.ask-hr` Ask HR a question and read the reply
- `answers.read-policies` Read the company policies

**B (Leave)**
- `leave.see-days-left` See how many days you have left
- `leave.ask-for-half-a-day` Ask for half a day
- `leave.add-a-document` Add a sick note or other document
- `leave.see-where-your-request-is` See where your request is
- `leave.withdraw-a-request` Withdraw or cancel a request
- `leave.holidays-and-who-is-away` See public holidays and who is away

**C (Pay, Time)**
- `pay.understand-your-payslip` Understand your payslip
- `pay.see-your-tax` See your tax for each pay period
- `time.clock-in-and-out` Clock in and clock out
- `time.see-and-confirm-shifts` See your shifts and confirm them
- `time.read-your-timesheet` Read your timesheet
- `time.ask-for-overtime` Ask for overtime

## Checks to run and report
`node --check` on each new file. For every Vietnamese and Indonesian button or page name in a caption: the `.po`
file and msgid it came from.

## Report (final message, at most 350 words)
Per case: file, steps count, what it checks, data it needs (pointer to the NEEDS file), kit needs, anything you could
not confirm by reading, and any product defect you noticed.
