# SELFSERVE S3: send-back 11 (after send-back 10, snapshot `d8ed5e8f5`)

Review 7 confirmed M2, M3, S1–S6 and both "Also" points. Two must-fix faults came in with
send-back 10, plus nine smaller ones. Do exactly this list and nothing else. Every fix gets a
plain test that fails on the present code.

The checker changed two things in the worktree after your round; keep them: `constant_value` is
rounded to 6 decimals in `pay_draft.py`, and the "two simultaneous sign requests" test was
replaced by `test_second_sign_request_with_the_same_page_is_refused` (the test server cannot
serve two requests at once).

## Must fix

MF1. **Some drafts ask to be built again for ever.** `pay_draft.py` ~403 calls a draft stale when
an item has `unavailable` but no `typed_months`; `pay_scheme.py` ~378-380 adds `unavailable` for
any column, ~389-391 sets `typed_months` only when the newest month is `formula` or `mixed`.
Cases: (1) Bonus typed in December; in October typed except for 2 people with `=B*5%`.
(2) Bonus typed in December; October has `=IF(A2="x",0,B2*5%)`. Both rebuild to the same stale
answer, and behind that October replays 0 of 14 although Bonus is a typed input.
Fix: record `changed` / `unavailable` only when the newest month's kind is `formula` or `mixed`.
A column that is typed in the newest month is an input in every month: its own value is used.
Stale must be decided by a stored draft format number, not by the shape of an item.

MF2. **Totals of hours, days or rates are forced to money, so a real difference passes.**
`value_kind` returns currency for any `is_sum`; `arithmetic_roles` marks every `A+B` column
`is_sum` and makes its parts `earning`, then reformats all. Case: Total leave days = Paid leave
days + Sick days, row 5 half a day too high: 13 of 14 before, 14 of 14 now (tolerance went from
0.00015 to 0.5), and sign-off copies "currency" into the scheme. Same for "Normal hours +
Overtime hours" and "Pension rate % + Health rate %".
Fix: in `arithmetic_roles`, skip an addition when all its parts are hours, percentage or integer
by heading or cell format and none has a pay role chosen by a reviewer. The total then takes the
kind of its parts. Test all three layouts, and a money total beside them that stays money.

## Should fix

SF1. "Use this fix" leaves pasted months on the old rule (`pay_compare.py` ~215, 226;
`pay_scheme.py` ~439-449). December and November rounded by the file, October pasted with the
same rounding: after the fix October stays 0 of 14. `apply_fix` also covers `typed_months` whose
current rule equals the newest one.
SF2. A blank or "-" in a pasted column outside the three totals passes quietly
(`pay_compare.py` ~91, 113). In a typed month a blank against a rule result other than zero is a
difference.
SF3. A month pasted except for one leftover formula fails for everyone (`pay_scheme.py` ~347,
378). When the reason is `minority` and most cells are typed, treat the month as typed.
SF4. Pasted months have no bulk note (`pay_replay.py` ~406, `pay_review.xml`). Allow one note for
all people of the month when the kind is `pasted` and every difference is at most 2 currency
units. Larger differences keep one note per person.
SF5. Exact half-unit ties fail at random with 0.01 rounding (`pay_compare.py` ~28): 50.13 against
50.125 differs, 333.33 against 333.325 matches. Add an allowance of about 1e-9 × amount; the cap
of 1 stays.
SF6. A fixed cell "Meal rate" of 30,000 becomes a percentage (printed ×100 by the engine);
"Hourly rate", "Daily rate" and "Exchange rate" inputs as well. For "rate" without "%", use
percentage only when every value is between 0 and 1.
SF7. Headings: "Jam lembur" is hours again when it has no pay role from a formula; "Tax rate",
"Insurance rate", "Tỷ lệ bảo hiểm" and "Tarif pajak" are rates (with SF6's value test), not
deductions; "Deduction for unpaid days" and "Salary for 26 days" keep their pay role.
SF8. `pay_compare.py` ~36-38: the unit for keeping a note is `min(1, rounding)` for money, so a
note never survives a change of sign.
SF9. `r.dropped` in `pay_review.xml`: when a fix removes the difference completely, say nothing
about checking the note again.

## Stop
Run the plain tests and the Node screen cases, add a "Send-back 11" section to
`SELFSERVE_S3_REPORT.md`, then STOP. No commit, push, deploy or agents. Never the word "Odoo" in
anything a user can read; every new or changed user-visible string gets its Vietnamese and
Indonesian entry.
