# PAYAI DESK P8 — third independent check (only fix round 2)

Checked 27–28 Dec 2026 on the uncommitted work on top of `46c12eb09`, on an own copy (`pdesk_p8e`). No code was changed.

## Verdict
**Safe to release. No must-fix.** The items of fix round 2 do what the report says. Three should-fix faults are left, all in
sentences. S1 starts to show from 1 January, so fix it before the release or soon after it.

## The items of fix round 2

| Item | Result | How |
|---|---|---|
| N1, part of the month | Fixed | The fact gives the days. Probe and Chrome |
| N1, refund | Fixed, see small 1 | Neutral question, no "newest" fact |
| N1, another company | Not probed again | Builder's test `07f` and reading only |
| N2, old draft | Fixed | Drafts starting before, inside and after the ended contract |
| N3, ended last month | Fixed for the plain case, see S1 and S2 | Asked on 2 and 31 January; silent again on 1 February |
| February | Fixed | 31 January, ends 1 March: February to March, then April |
| Other pay periods | Fixed, see small 2 | 21st to 20th: no month is named that could be wrong |
| "Some requests go another way" | Fixed, see S3 and small 3 | 12 set-ups with approval paths, each against a real request of 1 and of 15 days: all as said. "Days being paid" was not compared with a real request |
| Stand-in wording | Fixed | With and without a stand-in today |
| First quiet card | Fixed | Chrome: bank account, sign in, then pay |

**Pay sentences:** 5 days of asking x 10 end dates x 11 kinds of payslip, 550 answers. The different sentences were read against their facts.

**Who may not see payslips cannot tell.** Three such people, 3 situations, 11 kinds of payslip: the whole first card, every answer, fact
and AI text stayed exactly the same. For one of them the pay answer was also compared in all 550 cases: it never changed with the payslip.

## Faults

### Must
None.

### Should

**S1. A next contract hides the contract that ended, and the answer then contradicts its facts.**
- **Steps:** contract ended 31 Dec 2026. The renewal from 1 Jan 2027 is still a draft. Ask on 2 Jan 2027 as payroll manager.
- **Happens:** "This person's contract with … is still a draft. It is not running, so a pay run for January 2027 leaves them out. A pay run for
  December 2026 can take this person, up to Thu 31 Dec 2026." The facts show one contract only: Draft, starts Fri 1 Jan 2027.
  The same with a started contract from 1 Feb: "has not started yet … A pay run for December 2026 can take this person".
- **Should:** say that the last contract ended on 31 Dec before speaking of December, or show it in the facts.
- **Where:** `check_pay_run` in `desk/checks_people.py`: `later` and `draft` win over `ended`, then `_last_month` is added.
- Seen in the probe with the date set, not in Chrome.

**S2. "Missing from this month's pay run" above a finished payslip for this month.**
- **Steps:** a December payslip, Done. The contract is then ended back on 30 Nov. Ask in December.
- **Happens:** "Why is this person missing from this month's pay run?", and below it "Newest payslip: December 2026, Done". Seen in Chrome.
- **Should:** a neutral question, or a sentence that a payslip for December is there. This is N1 again in the other check. The payslip
  facts there are new in this round.

**S3. "Approved at once. Nobody is asked." can be false.**
- **Steps:** older time off route (no approval paths) where every step has a condition, for example only for more than 5 days.
- **Happens:** the Desk says "Time off for this person is approved at once. Nobody is asked." A real request of 10 days waited for the
  manager and HR. One of 1 day was approved at once.
- **Should:** also name the long request here. `leave_route._ask` looks for other ways only when the ordinary way has steps
  (`if seen[same]`).
- By reading, the same with a step only for days being paid.
- I set the route up in the database, not on the screen. The approval engine has a warning for such a route, not a refusal.

### Small
1. **Refund and then a corrected payslip:** both for December, the new one Done. The answer says only "A pay run for December 2026 can take this
   person", with no word about the new payslip.
2. **Other pay periods, ended last month:** ended 31 Dec, newest payslip 21 Nov to 20 Dec, asked on 2 Jan. Nothing is said about the days
   from 21 to 31 Dec. The check for this month does have a sentence for it.
3. **The "long one" example was left out** on the demo company while the login of its HR and payroll person was switched off. Not false, but a
   long request does go another way there.
4. **Contract picture on the card:** the word "MONTHLY" at the foot is cut in half. The name and the dates are whole.

## In Chrome
1440 x 900 and 390 x 844 as a phone, English and Vietnamese. Part-month payslip, ended last month, ended this month with a finished payslip, next
contract, and both time off cards were seen in all four. Ended last month WITHOUT a payslip was not opened at 1440 in Vietnamese.
- Nothing left in English on the Vietnamese cards, no "Odoo", no sideways scroll, no clipped text in the answers.
- Lowest text contrast in the PayAI panel: 4.93 to 1. No console errors or warnings on the signed-in screens.
- The sign-in page gave two missing picture errors (logo and site icon). Not looked into; not from the Desk.

## Pictures at 390
Eight records, each pressed on its round button (one by click, seven by keyboard). **All eight showed the right record, with its name. None
hit the 8 second limit.**

| Screen | Place | Record | Seconds |
|---|---|---|---|
| Employees | middle | DEMO Person 11 (first after page load) | 2.4 |
| Employees | middle | DEMO Person 14 | 2.3 |
| Employees | end | DEMO Zed Partmonth | 3.0 |
| Employees | end | DEMO Zed Oddperiod | 3.2 |
| Contracts | middle | DEMO Person 18 (first after page load) | 2.0 |
| Contracts | middle | DEMO Person 17 | 1.8 |
| Contracts | end | DEMO Quinn Sample | 3.1 |
| Contracts | end | DEMO Hana Healthy | 2.7 |

Load was 5.9 to 8.1 on 12 cores: other sessions were still working, so not fully quiet, but far below the 18 to 113 of the last walk.
The time is that of the picture itself, from the press until it is ready.

## Not checked
A real AI model, a real phone, other browsers, the full test suites, sending a ticket.

`pdesk_p8` was only read, to make the copy.
