# MOBILEAPP P3 — fix round 2 (last round)

Source: `MOBILEAPP_P3_CHECK2.md` (read fully; each finding has file:line, proof, suggested fix). Round 1 items all
passed; do not undo them. Ledger rules R1–R12, traps T1–T11 bind. No commit, push or deploy. The word "Odoo"
never appears in any user-visible string.

## Must fix
- A1 No burst of old alerts, ever. Decisions made while a company's alerts switch is off, or before the person
  had a login, must be treated as already seen: never alerted later, never queued for the phone. Cover: switch
  off -> decisions -> switch on; a new login for an employee with history; a newly installed source module.
  Simplest safe rule on top of what exists: an alert is only created for a decision made after
  max(database baseline, company switch-on time, the person's login creation time); anything older is recorded
  as seen without an alert. Tests for all three cases (0 alerts, 0 push rows).
- A2 Alerts must still arrive when the sign-in has ended (orchestrator decision). Rule: the worker hides a push
  ONLY when it can tell that a DIFFERENT person is signed in on this phone. When nobody is signed in (or the
  check cannot be made, e.g. no network), it shows the alert using the text carried in the push itself, which
  must stay free of private figures as the brief already requires (title + one generic line, no amounts, no
  names of other people). Tapping it goes to the sign-in page and then on to the alert's `/my` page.
  The server-side shared-phone rule from round 1 (device belongs to the last person who signed in on it) stays.
  Mark a push `sent` only for what was handed to the push service; nothing else changes there.

## Should fix (do all)
- A3 The idle scan must be cheap on a large table (280,000 shifts took ~9 s every 5 minutes): bound each source
  query by an indexed column and a small window, skip sources with nothing new, add an index if one is missing.
- A4 An approver with employee records in two companies: the bell count and inbox show the same alerts the
  push announced.
- A5 Leave sent back a second time alerts again (once per send-back).

## Report
Append "Fix round 2" to `MOBILEAPP_P3_REPORT.md`: one line per item with file:line, and what you could not run.
