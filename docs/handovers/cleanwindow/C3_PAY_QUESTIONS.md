# CLEANWIN C3: the chat's pay questions, overtime, and the ticket link

Owner, 2 January 2027: "yes, go ahead with the speed work, the overtime fix and the ticket link".
Written by Claude, checked by gpt-6.3-astra (high, read-only). Not released until the owner says so.

## What was wrong (payobook, read-only counts)
1. Payroll cost, trend, forecast, payroll periods, overtime and deductions read payslips or their lines one
   by one. A 12-month forecast there covers about 21,000 payslips.
2. "How many employees received overtime last month?" matched "how many employee" and gave today's headcount.
3. The chat's overtime figure added every allowance line (category ALW). June 2026: 14.5 billion VND of
   allowances beside under 1.7 billion of overtime. It also ignored the month asked for.
4. The reports' "Overtime pay" skipped every line marked `component_detail`. All overtime lines of the demo
   schemes are marked so: the figure was nothing.
5. The forecast's "total cost" added every positive line of a payslip: gross, its parts, net and bases.
6. The daily overtime alert took any rule code with the letters OT in it, "VNDEDTOTAL" included.

## What changed
- `pb_payroll_ai_insights/pay_figures.py`: `slip_totals` (moved from the reports), `overtime_domain`,
  `overtime_by_slip`. Chat, reports and the alert use the same rule. `info` lines are working figures
  (a mid-month advance repeats the overtime the end-of-month payslip pays) and do not count.
- `headcount.asked_months`: the months an overtime question names; otherwise the last three and this one.
- Forecast cost = gross + employer cost, the reports' "Total payroll cost", one row per month and currency.
- Desk answer card: "Raise a ticket" (or "View ticket") beside Yes and No.

- After review: deductions and the overview's wages are kept apart by currency, refunds and back pay
  follow the payslip's own total, hours codes (OTHOURS, OTHRS150) and OTTAX are never money.

## Left as it is
- Cost, trend and deduction questions still use their fixed periods (six months, this month).
- "June and August" is read as June to August.
- Overtime items without an OT code (a few old imported schemes) are not recognised.
- A named subtotal beside a separate overtime item outside it: only the subtotal counts.
- "View ticket" opens the list of tickets, as before.

## Checks
- Codex gpt-6.3-astra high, two rounds: eleven and six findings; fixed except those listed above.
- Local tests: chat 222 (one older failure, TestEgressSeams.test_04e), reports 68, Desk 201, Desk window 211.
  After the last fixes: 40 chat tests and the 68 report tests again, no failure.
- Speed, 6,000 invented payslips, processor time: cost 2.5 s and forecast 2.3 s (about 40 s one by one),
  overtime 1.9 s, deductions 0.4 s, periods 0.0 s.
- Chrome, 1556 px: the link shows beside Yes and No and opens the filled-in form (nothing sent). At 300 px
  card width, English and Vietnamese, nothing runs over. No real AI answer was asked for.
