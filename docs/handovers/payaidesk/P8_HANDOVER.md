# PAYAI DESK P8 — a person or contract always has an answer (build brief)

Read first: `P7_HANDOVER.md` (rules E1–E6, D7, D11, white label, easy English + Vietnamese: ALL still bind), `P7_REPORT.md`,
then `pb_payai_desk/desk/checks_people.py`, `registry.py`, `answer.py`, `models/payai_desk.py`. Work only in
`/Users/adity/Documents/GitHub/gitlocal-worktrees/payaidesk`.

## What went wrong on a live site (27 Dec 2026)
P7 only has verdicts for PROBLEMS. A person with a bank account, login, manager and a contract that ended on 22 December
(closed, end date set) has none: the pay run still takes them for December, so the pay run check is rightly silent. Result:
no ready-made questions, the AI is never called (it only picks among verdicts), and every typed question ends in "I have no
answer for that here". Real questions that got this: "Why is this employee payroll not getting generated", "Why does his
leave approval not going to CEO", "who is his manager".

## Goal
Every employee and contract the asker may open has true answers to the everyday questions, whether or not something is wrong.

## Server
1. **Pay run, always** (employee): keep the P7 problem verdicts; when they are silent, say what is certain:
   - ended this month: "This person's contract ended on 22 Dec 2026. A pay run for December 2026 can still take them, up to
     that day. A pay run for January 2027 leaves them out." (`problem=True`; only when no later contract follows);
   - ends in the coming 30 days: the same idea; runs all month: it can take them.
   - Facts, only what the asker may read: the newest payslip for them (month, pay run name, status) or "No payslip for
     <month> yet". Never an amount. If the pay run screens limit who sees payslips, use that rule. If payslips cannot be read
     for certain (E5), leave the payslip out. Never claim to know why one particular run left them out.
   - Question: "Why is this person's payroll not made?" when it is a problem; "Is this person in this month's pay run?" when not.
2. **Manager**: "Who is this person's manager?" with the name (as the asker may read it).
3. **Time off approval**: "Who approves this person's time off?" Name the steps in order, from the product's own answer for
   this person (look at `pb_leave_setup` `effective_path`, `pb_timeoff` `preview_request`, `biz.approval.engine.preview`).
   Only use a route that is read-only, creates nothing and does not widen the asker's rights. If kinds of leave differ, use
   the path most kinds share and say so, or say it differs by kind. If it cannot be known for certain, no verdict.
   Plus a `setup` verdict: "Why does this person's time off not go to somebody else?" Soft sentence: "Time off for this person
   goes only to the people on its approval steps." The steps and where to change them go to the support note (D7).
4. **Waiting time off**: a request of this person that is waiting, and for whom, through the approvals pack's own gate only.
5. Good news is an answer too (info, not a problem): has a login that is on, has a bank account saved, which pay scheme covers
   them (name), contract dates. One verdict each; same privacy rules (never a number of an account).
6. Contract: running → "This contract is running", dates, end; who the person is paid by (scheme name).
7. Order: problems first, then pay run, time off approval, manager, the rest. Up to 5 ready-made questions for these two
   subjects (3 stays for approvals and leave). Questions must be distinct.
8. E4 for all change-related answers is unchanged. Time off facts about the asker's own record are theirs to see.
9. The AI prompt stays pick-only. Make each verdict's question and `ai_reason` clear enough to match badly written
   questions (the three above must be matchable). Do not send more personal data than today.

## Screen
- The quiet card (`other`) must not be a dead end: under the sentence show up to 3 of the ready-made questions as buttons
  ("I can answer these about this person:"), then Raise a ticket and Close the Desk. EN + VI. Approvals and leave get the same
  card with their own questions. Unsure answers too.
- Reword "I have no answer for that here…" in easy English that says PayAI could not match the question to this record.

## Tests and checks
Every new verdict: present when true, absent when it cannot be known. The live case above as a fixture (made-up names).
A healthy person has at least 4 questions. Access and leak tests of P7 extended to every new verdict: wage, account number,
typed reason of a leave request, leave kind that is private (sick, medical) never shown to somebody who may not see it. Fixed query
count for the dots unchanged. FakeProvider test: the three real questions reach the model with the right code on offer.
All Desk Python tests, node suites, `gen_learn_data.py --check`. Lesson `askdesk`: one line that PayAI also answers everyday
questions; edit `docs/tutorial_poc/author/data.js`, then generate.
Browser: walk on a local copy in English and Vietnamese at 1440 and 390 px; remove screenshots.
Local copy: `createdb -T ts_s5_walk pdesk_p8` (recipe as in P7; jobs and mail off, 127.0.0.1). Leave it for the checker.
Run independent slow parts side by side, at most two Odoo processes.

## Limits
No commit, push, server, version bumps or other agents. Write `docs/handovers/payaidesk/P8_REPORT.md`; reply in 300 words or fewer.
