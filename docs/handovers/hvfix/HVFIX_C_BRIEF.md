# HVFIX C: Payroll back office (Pay runs), Add employee, roles, the Ask PayAI button

Read `HVFIX_COMMON.md` in this folder first, then `OFFICE_FINDINGS.md` (the video builder's notes with file
references). Your modules: `pb_payruns`, `pb_pay_hub`, `pb_hr_payroll_base` (security), `pb_hr_payroll_formula`
(security only), the guided "Add employee" module(s) (`pb_new_hire` / the guided studio pieces it owns), the module
that draws the floating "Ask PayAI" button in the back office, and their `i18n` files.

| # | Fault (seen at 1280 x 720 as a payroll / HR officer) |
|---|---|
| C1 | **Roles.** A user with only Payroll Officer (or Payroll Manager) cannot open Payroll > Runs: the board search needs read access to `hr.formula.config` (see OFFICE_FINDINGS.md), which only "Pay formulas — can look" gives. Fix it the safest way: either the board must not need that model for a plain officer (preferred if the board only uses it to filter by company), or Payroll Officer implies the read-only formula group. No write access may be added. Test: an officer-only user loads the board. |
| C2 | **Employer cost.** The pay run detail shows "Employer cost ₫0" while Add employee shows a company cost of about 19,030,000 for one person. OFFICE_FINDINGS.md explains that the two are computed differently. Make the pay run figure truthful: if the run has no employer-side lines, do not show a misleading 0 (hide the tile or show "Not worked out for this pay scheme" with a short hint); if it can be computed from the payslip lines the scheme marks as employer cost, compute it. Never add two currencies. Put any real business choice in NEEDS. |
| C3 | After "Submit for approval" the whole workspace reloads with a full-screen "Opening your workspace" page. Refresh only the board. |
| C4 | The stage labels at the top of the run detail overlap and cannot be read at 1280 px. |
| C5 | "Attendance te…" (the owner chip on a warning) is cut off; "1 pay runs" has wrong grammar (singular and plural per language). |
| C6 | Indonesian: the pay runs board, its detail panel and the Payroll side menu are almost wholly English (list in OFFICE_FINDINGS.md). Add id translations and make hard-coded strings translatable. "Pada Bao Do" must read like "Menunggu Bao Do" (with <name>). Check vi for the same strings; "Payroll check" was seen in English there. |
| C7 | Add employee: three date styles on one screen (27/12/2026, "Sun, Dec 27", "27 Dec 2026"): use one friendly localised style in every text the screen prints itself (leave the native date input). The done page still says "5 of 7 steps done" after the person is added: show it as complete. "no clocking · late rule: Worker" is unclear: reword in plain language. Vietnamese "cả tháng tháng 12" / "trọn tháng tháng 12" doubles the word. Step 3 repeats nearly the same start-date note twice: keep one. |
| C8 | The floating "Ask PayAI" button covers text and buttons in the bottom-right corner of back-office screens (the Refuse button on pay runs, the payslip example on Add employee, a panel button on Workforce). Give page content bottom padding equal to the button's height where it floats, or let the button move out of the way; it must never cover a control. Check the three screens named. |

Letter for your report files: C.
