# PAYAI DESK P8 — independent check

Checked 27 Dec 2026 on the uncommitted work on top of `46c12eb09`, on an own copy of `pdesk_p8`. No code was changed.

## Verdict
**Not ready yet: one must-fix.** The Desk asks why somebody's payroll is not made when their payslip is done. The time off
path, the riskiest part, matched real requests, apart from S2 and S3. No leak and no write was found.

## Must fix

### M1. "Why is this person's payroll not made?" is shown although it was made
- **Steps:** contract closed with end date 22 Dec 2026; December payslip in a pay run, status Done. Open the employee as payroll
  manager.
- **Happened:** first question, marked as a problem: "Why is this person's payroll not made?" Answer: "A pay run for December 2026 can
  still take them, up to that day…". The facts of the same card say: Newest payslip December 2026, Done, December office pay.
- **Should:** when the asker may see a payslip that covers the last day, say it is there (month, run, status), ask the neutral
  question and set no problem. Without a payslip, or when payslips cannot be read, today's text is right.
- **Where:** `desk/checks_people.py` 709–732. `problem` and the sentence never look at what `_payslip_facts` found (305–325).
- **Also:** for somebody still employed who already has this month's payslip, the answer to "Is this person in this month's pay run?"
  is only "can take this person". The real yes is in the facts.

## Should fix

### S1. The question is about this month, the answer about next month
- **Steps:** running contract that ends 15 Jan 2027, asked on 27 Dec 2026.
- **Happened:** "Is this person in this month's pay run?" → "…ends on Fri 15 Jan 2027. A pay run for January 2027 can still take them… A
  pay run for February 2027 leaves them out." December is not mentioned; the pay run's own rule does take them for December.
- **Should:** say this month first, then the end. With an end date of 28 Jan (over 30 days away) the December sentence is there.
- **Where:** `checks_people.py` 709–718: `can` is left out of `said`. `test_02` expects the present text.

### S2. An approver who has handed over their approvals is still named alone
- **Steps:** "Manager only" path; the manager has a hand-over to somebody else that covers today. Compare with a real request.
- **Happened:** Desk: "goes to (manager)". Real request: the place is the manager's, but the person asked to act is the stand-in.
- **Should:** name who is asked today, or both. "Or when somebody is away" softens this, but the product knows it for today.
- **Where:** `desk/leave_route.py` `_walk`, 101–144. The engine does this in `_activate_next` with `biz.approval.delegation.covering`.
  Keep its rule that a stand-in who may not decide is not used.

### S3. While this month's pay is being worked out, an extra payroll step appears for everybody
- **Steps:** company on approval paths, the extra payroll check switched on, a pay run covering today that is no longer a draft.
- **Happened:** Desk: manager, then payroll. A real request for a day next month: manager only.
- **Should:** describe the ordinary request, or say the extra step is only for days in the month being paid. The caveat names a long
  request and somebody away, not this. It would come back in every pay period.
- **Where:** `leave_route.py` 69–77 (the day off is always today).

## Small
1. **Two unmatched questions show the same three buttons twice.** Both quiet cards stay live, above the first card with the same
   questions. A pressed one does leave all of them. `desk_case.js` `_others`, `desk_cards.js` `othersHTML`. Suggest buttons on the
   newest quiet card only.
2. **Long gap before the next contract.** Ended 22 Dec, next one starts 1 Mar: January and February are not said to leave them out,
   and it is no problem. `checks_people.py` 706–708.
3. **Two contracts shown as one.** 1 Jan–10 Dec and 11 Dec–open: the facts say "starts 1 Jan 2026, no end date", while the dates
   answer says 11 Dec. Lines 721–723.
4. **"Goes only to the people on its approval steps"** also shows when most kinds are approved at once and nobody is asked. Only "all
   at once" is excluded (line 809). By reading: it is also the only reply when the person asked about IS on the steps, and the
   support note then says nobody else is asked, which would be wrong.
5. **At most four ways are listed when kinds differ**, with no word that there are more (five were set up, four shown). Line 767.
6. **"…unless their next contract is started"** is close to telling how to fix it (D11). Line 716.
7. **Speed.** About 12 database reads for each kind of leave, again on every question, even "Who is this person's manager?". 60 kinds:
   1.85 s to open and 1.7 s for each question on this busy Mac; few kinds: about 0.3 s.
8. **First names that are also words in the findings reach the AI** when typed alone ("Lý", "Lương", "Duyệt"; "Boss" in English). Full
   names are taken out. The rule is older than P8, but P8 adds words, for example "quản lý" on nearly every person.
   `answer.py` `redact_question`.

## Checked and good
- **Python tests of `pb_payai_desk`: 172 run, 0 failed, 0 errors. Node: Desk 174 passed, 0 failed; eight `pb_learn` suites 904
  passed, 0 failed.** `gen_learn_data.py --check`: up to date.
- **Time off against real requests.** 147 comparisons on random paths (1 to 4 steps, all approval rule presets, seven kinds of
  asker): 131 the same people in the same order, 16 silent, 0 wrong. Set cases also matched: ordinary company route, own paths,
  everybody-must and any-one steps, tell-only step, fast step, named person away with a stand-in, approver who is the employee, head
  of HR, employee without a login, unpaid extra step, a rule on the kind of leave. Where the Desk was silent, the real request was
  stuck or had nobody who could approve it. S2 and S3 are the only differences.
- **Writes nothing:** in a fresh process, for three people, no insert, update or delete, also after a forced flush. A plain error
  inside the engine removes only the time off answers; the card still opens.
- **Pay run months** against the pay run's own list for December, January and February, 14 contract cases: ended on the 1st, on the
  last day of last month, today, on the 31st; starts later this month or next month; two contracts; archived, cancelled and draft
  ones; closed with no end date typed. No month named was wrong; the faults are what is left out (S1, small 2).
- **Access:** a user of another company, a line manager and an ordinary user are refused with no name. An HR officer and a
  narrow contract role get nothing on pay or contract dates; an HR lead without payroll gets no payslip facts. Somebody asking about
  themselves gets only everyday facts.
- **AI message:** in the messages read, no fact, date, company or approver name from the new answers.
- **Set-up answers:** the browser gets one sentence; steps and place stay in the support note (builder's tests, run again).
- **Text:** no forbidden brand name in the new visible text, no customer name in the changed code, tests or notes. The Vietnamese
  reads correctly; no empty entry.

## Not checked
- Browser: not walked here, somebody else was doing that.
- A real AI model with badly written questions.
- Pay scheme answers against real schemes (only the builder's tests), and approval steps by part of the business or by country.
- Whether the tests pass on another date, such as the first of a month.
- A database error (not a plain error) inside the time off check. Checks have no savepoint, so it could spoil the whole card. Not
  seen, and older than P8.
- The Python tests of `pb_learn`.

The copy `pdesk_p8c`, its files and the probe scripts are deleted. `pdesk_p8` was not touched.
