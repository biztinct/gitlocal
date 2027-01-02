# P6 — bring the video scripts in line with the fixed screens

You are the builder of `tools/help-video` (same session as P5 and P6 Part K). Work only
inside `tools/help-video/` and this handover folder. Do not commit, push, deploy, start or
stop services, or touch product modules. Do not start other agents.

White-label rule: the word "Odoo" must never appear in anything a viewer can see or hear
(captions, titles, spoken text, search phrases). Captions and spoken text are very easy
English / Vietnamese / Indonesian; button names follow the screen language.

## What happened
The product screens were fixed (HVFIX rounds, merged into this branch). The orchestrator
ran `node run.js all --lang all --voices en,vi,id` on a practice database upgraded to the
fixed code. Results and failure lines: `P6_RUN1_failures.txt` in this folder. 45 of 72
passed. The failures are scripts that still expect the old screens.

## Screen changes the scripts must follow (source: `docs/handovers/hvfix/*_REPORT.md`)
- Employee pages print days as "7 Jan 2027" in the page language ("7 thg 1 2027",
  "7 Jan 2027" id), ranges as "11 Jan 2027 to 13 Jan 2027" / "đến" / "sampai"; raw
  `2027-01-11` no longer appears. Native date inputs are unchanged.
- Home leave card shows annual leave only ("9 days left of 12"); kinds are never added.
- Payslip row action is "View payslip" / "Xem" / "Lihat"; payslip status is translated.
- Overtime status badge is a translated label ("Waiting for approval" ...), not a key.
- Leave form: the half-day choice is its own group (Full day / Morning / Afternoon);
  history no longer repeats "Half a day" beside "Half day, morning".
- Timesheet and overtime tables sit in a named sideways-scroll region with a hint line.
- Indonesian clock messages: "Anda sudah absen masuk. Selamat bekerja." /
  "Anda sudah absen pulang. Jam kerja Anda tercatat di lembar waktu."
- Time Off approval queue: each date shown once, duration in full words ("1 day",
  "1 ngày", "1 hari"), visible "Approve" / "Refuse" text on the buttons, tabs wrap,
  approval notice names the next step when one remains.
- Weekly Close: summary scrolls with the table; clean-week and empty-selection messages
  differ; Vietnamese uses "Chốt kỳ", "Chốt tuần"; Indonesian shell and Close are translated
  (e.g. "Tutup minggu", "DATA UNTUK PENGGAJIAN", lock button and locked state are now
  Indonesian — read them from the screen, do not hard-code English).
- Pay runs: "Company contributions" appears only when there is an employer charge line,
  otherwise a "not worked out" state; submitting no longer reloads the workspace; stage
  labels wrap; Indonesian board and drawer are translated ("Draf", "Ajukan untuk disetujui").
- Add employee: printed dates are "27 Dec 2026" style; an applied hire completes all
  seven steps.
- "Ask PayAI" lives in the top bar.

## What to do
1. Fix every failing case in `P6_RUN1_failures.txt` so its checks and selectors match the
   fixed screens in all three screen languages. Keep checks strict (assert the new exact
   words), language-proof (prefer `data-coach`/structure over visible text), and never
   weaken a check just to pass.
2. Read every caption of ALL 24 cases (also the ones that passed) against the list above
   and correct any sentence that now describes the screen wrongly (for example a caption
   that says "click the green tick" when the button now says "Approve", or names a button
   by an old label).
3. Office (wide) cases: screen languages are now **en and vi only** (owner decision,
   28 Dec 2026: Indonesian back-office screens are not a priority; Indonesian viewers pick
   the Indonesian voice and captions on the English recording). Make the runner skip `id`
   as a SCREEN language for `shape: 'wide'` cases (a `meta.screens` allow-list or similar)
   while still producing the `id` voice and `id` captions for the en and vi recordings.
   Phone cases keep en, vi, id screens.
4. `pay.see-your-tax` failed in 2 of 3 languages and `start.sign-in-and-home` in 1 of 3:
   find out whether these are timing faults or script faults and make them steady.
5. Update `catalog.js` / exporters if the screen-language list per case changed, so the
   catalogue lists only the recordings that exist.

You cannot reach the practice app from your sandbox; reason from the failure text, the
product source in this worktree and the hvfix reports. The orchestrator will run the
recordings and send back anything that still fails.

## Report
`P6_CASES_REPORT.md` in this folder: per case what changed and why; captions changed
(old → new, three languages); anything you could not decide.
