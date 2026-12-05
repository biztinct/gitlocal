# Rize India annual leave review

The client workbook contains a historical tracker for January 2024 through March 2025 and a 36-person India sheet covering 2025, 2026 and a projection of 2027. The second sheet contains 32 active and four inactive rows. Employment status and the last working date need to be checked before turning a projection into an allocation.

| Rule | Evidence in the 2026 India sheet | Payobook implementation |
|---|---|---|
| Annual grant | Column K grants 20 days to existing employees. For a joiner, each remaining month earns 20/12. Starting on days 1–15 earns a full joining month, and starting later earns half. | The policy edition sets annual days, joining method and cutoff day. Fractional days flow into the native allocation. |
| Annual carry | Columns J and S use the smaller of unused days, eight times the difference between the opening year and joining year, and 25. Negative carry becomes zero. A December hire reaches the first service step the following January. | Choose a fixed allowance or an allowance per calendar year of service. Set the opening limit to 45. The full annual grant reserves 20 of those days. |
| Opening and usage | Columns L and U add carry and grant, capped at 45. Column N deducts 2026 usage. | Approved allocations and leave requests supply the balance. Reviewed opening balances and the sheet-import review use the same employee carry limit as rollover. |
| Exit | Q and Y prorate through the last working day, allowing half a month through day 15. R omits usage in 24 formulas and deducts it in one. Z deducts it. Multiplying a prorated joiner grant by a January-to-exit fraction can prorate the same service twice. | HR can review partial months or select a half-month rule for actual service. Exit assessment adds carried days and deducts approved usage and pre-cutover usage. Settlement remains a separate approval. |

The workbook’s saved values reconcile in all 36 rows for 2026 carry, grant, opening, closing, projected 2027 carry and projected opening. Thirteen rows exceed eight days of carry into 2026, by 85.2 days combined. The 2027 projection has 20 such rows. These counts include inactive employees and represent workbook comparisons.

## Decisions for cutover

- The earlier sheet uses a flat eight-day carry limit. A prospective edition preserves that history and the existing published policy.
- All 36 grants in column T reference the 2026 grant quantity as a date. Every dated employee shown joined before 2027, which masks the error. Payobook uses the joining date.
- Eleven 2025 grant and closing cells in each column contain entered amounts. Six 2026 usage cells are blank. Blank last-working dates produce errors in 22 calculated 2026 exits and 35 projected 2027 exits. Confirm usage, eligibility and the balance date before importing.
- The live India edition initially had a 20-day grant, flat eight-day carry and HR-reviewed new-joiner proration. At review there were no India policy opening postings or scheduled January openings. Native allocations outside that posting layer require their own reconciliation.
- Kinds of leave supports earning schedules, service increases to annual grants, balance ceilings and warning thresholds. Those controls have different effects from a policy’s January carry calculation. Open **Kinds of leave → Leave policies → Annual balance** to configure the policy edition. Leave warnings continue to use the separately configured alert threshold.
- Rollover requires an approved prior-year balance and resolves prior-year pending leave before posting. A scheduled opening runs carry and grant together and records both native allocations. A missing service date for service-based carry requires HR input.

## Confirmed Rize settings

The owner authorized activation on 1 December 2026. The final balance is earned leave through the last working day, plus carry, less days used. The leaving month counts half through the 15th and a full month from the 16th. The calculation counts service only since joining. The prior edition ends on 30 November. The revision applies to employees assigned to this company and country policy family.

Of the 32 active workbook rows, 26 uniquely matched an employee by workbook ID or work email. Three matched multiple records and three had no match. Of the 26 unique matches, 23 were active in the India family and 23 had a matching service date. Identity, policy eligibility and service dates need reconciliation before posting employee opening balances.
