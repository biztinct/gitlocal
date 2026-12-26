# PAYAI DESK P7 — second independent check (26 Dec 2026)

Checked: the uncommitted work against HEAD, after "Fix round 1". Nothing was fixed or committed.
**Verdict: FIX FIRST.** No blocker. B1, S1 to S7 and P1 are fixed. Two should-fix, both small: one is a side effect of the
B1 fix, one is older and was missed by the first check.

How: own database `pdesk_p7c`, 20 own tests in a throwaway module outside the repository. They use the builder's fixture for
people and contracts, but their own approval routes and own attacks. "Proof" lines are printed results.

## Should fix

### C1. Pay below 10,000 reaches the support note
`pb_payai_desk/desk/checks_people.py:481-488` (`_why_failed`)
- Only runs of five or more characters are masked. The reason of a failed contract change quotes the pay, and whole amounts are
  written without a separator. So any monthly pay from 0 to 9,999 passes through, as in dollars or ringgit. E3 forbids an
  amount in a verdict, and the file's own header says the numbers are taken out.
- New with the B1 fix: before it, a real failure never put a reason in the note.
- Reproduce: pay 4500, propose 4800, somebody sets 4600, approve every step, ask "Why was the change not made?".
- Proof: note reason "…wage (was 4500, now 4600). Send it back and propose it again…".
- Also not masked: `950`, `73 519`, `73'519`. Masked: `4,500`, `28.50`, `73519`, `12.500.000`.
- Who gets it: the support note only. It was in no answer, dot, case, AI message or log. By reading the code, the Helpdesk copies the
  note to the ticket and shows it to Payobook's support inbox, not to the client.
- The builder's test uses 73,519, so it cannot see this.
- Done when: a real failure with 4-digit pay, and with a space as separator, leaves no amount in the note. Masking the whole
  "(was …, now …)" part is safer than a longer number pattern.

### C2. A pay change that was taken back is still said to start
`checks_people.py:63` (`SCHEDULED`), `:672-691` (`check_employee_scheduled`)
- "Take back" puts a pay change back to `approved` (`pb_pay/models/pb_pay_change.py`, `action_undo`). The Desk reads `approved`
  as "waits for its first day".
- Reproduce: a pay change that starts in 20 days, approved, applied, then taken back.
- Proof: pay is back at the old amount; the Desk says "A change is approved. It starts on Fri 15 Jan 2027."
- The same sentence is doubtful for every approved pay change: I found no job that applies one. A person has to press Apply.
  Only job changes start by themselves.
- Not from the fix round; it was in P7 from the start.
- Done when: a pay change that was taken back gives no "It starts on", and an approved one is not promised to start by itself.

## Each earlier finding

| Item | Result | Proof |
|---|---|---|
| B1 | Fixed | All six kinds are now covered by a real failing approval: I ran job, contract, pay, personal details and extension; the builder's own bank test passed here too. All give `change_failed`, never `change_waiting` |
| S1 | Fixed | A person moved to B while the contract runs with A: silent for HR of B and for HR of both. After the old one ended, HR of both reads "last contract with AW Beta ended…" |
| S2 | Fixed | Compared with the pay run's own list: first day, last day, this month = silent; last month, its last day, next month = "missing". The Desk and the pay run agree on every one |
| S3 | Fixed | HR officer + contract manager with a hidden later change: no answer, no dot |
| S4 | Fixed at `rpc_case` | Full and bare administrators: refused for their employee record and their contract. Direct reading: see below |
| S5 | Fixed | Two logins of one person, own record archived, own record in a company they do not work in: silent. Two people with no person link are not mixed up |
| S6 | Fixed | Five typed questions, one of them empty: `other`, no text. A ready-made question in other capitals and spacing still answers |
| S7 | Fixed | "Tháng", and every answer of a new employee is in Vietnamese |
| P1 | Fixed | The real hourly job on three days: twice "tried again by itself", then sent back with "send it in again" |

**Other roads tried for B1**, all true: approver without the right to carry it out; two steps; nobody holds the step (still
"waiting"); no-approval route that fails; withdrawn; sent back; turned down; failed then cancelled; failed with a second one waiting.

## Attacks on the fixes
- **Company switching:** four combinations of ticked companies gave one and the same answer.
- **A report in a company the asker does not work in:** readable, but no dot and `no_access`.
- **`rpc_case`:** if the administrator's own records cannot be read for certain, every employee and contract case of somebody
  else is refused. That is the safe side. Cases about other people and about approvals open as before.
- **Speed, 705 demo people:** 17 queries for a full page of 80 (25 on the first), 0.42 to 0.74 seconds on a busy laptop.
  Against the pay run's list: 0 people with a dot who would be paid, 0 not paid without a dot.
- **One odd person on the page** (contractor type) loses only their own dot.
- **Known limit confirmed:** somebody who may not open the approval gets the answer but no dot (report, point 2).

## The stated limit: an administrator reading the case model directly
Tried as a full and as a bare administrator, about their own record. They can read:
- who asked, when, the company, the kind of record and its title;
- **the question exactly as it was typed**, for example "Is her pay cut to 4000 agreed yet?";
- the sentences given: "A change is waiting for approval…", "…It starts on Fri 15 Jan 2027.", "…could not be made yet.";
- the steps pressed afterwards and the ticket number.

They cannot read the support note. The facts (kind of change, who it waits for) are not stored on the case.

Who: only the system administrator role (`base.group_system`). HR manager, payroll manager, approvals administrator and access
rights administrator were tried and have no access. On this copy three logins hold the role, and one is a customer-style HR
administrator, so it is not only Payobook staff.

**Judgement: acceptable, if the owner knows it.** The same administrator, even without an HR role, could read the job change
and pay change about themselves directly, new pay included. The Desk's own sentences add nothing to that. The one new thing
is what a colleague typed about them.

## Approvals and leave
`checks_approvals.py` is unchanged. Every result of `rpc_look`, `rpc_ask`, `rpc_case`, `rpc_spot` and the support note was
recorded while the existing approval, leave, case, company, security and AI tests ran, once on the HEAD code and once on this
code: 294 + 96 results. Times and record numbers were blanked before comparing. All are the same except one, which is about an
employee ("cannot explain this kind" is now "cannot open this record"). Two extra lines come from a changed test.

## Tests as run
| What | Result |
|---|---|
| Upgrade of the six modules on `pdesk_p7c` | 0 errors |
| `pb_payai_desk` Python | 144 run, 0 failed, 0 errors |
| The five other modules, Python | 121 run, 2 failed: `TestCd1Contract360.test_01`, `TestEmployeeVault.test_11`. Both fail with the same message on the HEAD code |
| Own attack tests | 20 tests. 3 stopped on mistakes in my own tests; corrected and run again, all passed |
| Node: Desk | 161 passed, 0 failed |
| Node: eight `pb_learn` suites | 0 failed |

## Not tested
- Browser and screens; a real AI model; a ticket sent end to end (the note was read on the server, the Helpdesk part by code).
- `pb_learn` Python tests, not run again.
- A bank failure of my own (the builder's test was run instead).
- The two new dependencies on each live site (report, difference 1).
