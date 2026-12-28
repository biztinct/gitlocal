## Translation gaps and product findings

- **Indonesian payroll.** The owning modules lack translations for Runs, Where it is, The money, Gross, Deductions, Net pay, Employer cost, Net per person, Gross − deductions = net. The figures add up., Open the full run, Submit for approval and With %s. Named controls and amounts in the Indonesian script keep the source labels where needed.
- **Indonesian Workforce.** The rail and weekly close sources lack local translations for Time Off, Close, Previous week, Close week %s, Nothing left to review, This week is clean., Payroll handoff, Regular hours, Overtime, Bonus hours, Est. gross, Overtime all decided, Corrections all decided, No exceptions open, %s day(s) unlocked, Every day locked, Lock week & send to payroll, Week locked and Reopen…. Check the actual loaded translations. Other modules translate Time Off as Cuti and Close as Tutup. Vietnamese Close can be Chốt kỳ in Workforce or Đóng in shared controls. The cases use the owning screen's wording.
- **Other language issues.** The language files cover the hire and queue controls used here. The queue prints ISO dates and a literal “d” after the duration. The close chips hard-code “open” and “locked” in their hover titles. Vietnamese “Tuần này sạch sẽ.” and “Tuần bị khóa” read awkwardly. Practice notes such as “Medical appointment” are entered data.
- **Possible misleading results.** In `pb_mission/static/src/xml/pb_close_lens.xml` the clean message depends on an empty displayed list. Filtering can hide flags. The case checks the whole week's count. In `pb_timeoff/static/src/js/pb_timeoff.js` the success notice says “Leave approved.” after one step, although `pb_timeoff/models/pb_timeoff.py` allows another step to remain. The case requires final approval. Neither issue was reproduced in a browser.
- **Check before filming.** In `pb_payruns/models/pb_payruns.py`, the board domain can include runs with neither live slips nor a company-specific scheme. Inspect the entire board for unrelated demo data. The hire form can warn about a missing pay scheme and still allow a hire. Check any warning against the practice setup. Report problems without hiding them or changing the product.

### Product layout fault in Time Off

At **1280 × 720 CSS pixels**, **Workforce → Time Off → Overview → Approval queue** leaves too little space for Lan's request with **Filters** and **Needs you** open. Her name wraps, the two dates stack in fragments, **Waiting for approval** overlaps **Approve** and **Refuse**, and the balance is unreadable.

The layout responds to the viewport even when several panels share that width. The Workforce rail takes 80 px and the open approvals dock takes 268 px. In `pb_timeoff/static/src/scss/timeoff_holidays.scss`, `.pbto-cols.with-side` reserves another 300 px for **Next holidays** until the viewport reaches 1100 px. The shared filter layout takes 276 px plus a 16 px gap and switches to its narrow mode at 900 px. In `pb_timeoff/static/src/scss/pb_timeoff.scss`, the card body can shrink to zero while the date and status row stays on one flex line beside the actions. The card only wraps at a viewport width of 760 px or less. `timeoff_apply.scss` clips long balance text. The product needs to respond to the width available inside the queue. No product styles were changed.

## Product findings from the review

These findings are from the three language reviews and the product code. No product files were changed.

- **Leave queue.** Dates appear in ISO form, for example **2027-01-21**. The duration **1 d** becomes **1 h** in Indonesian, which can read as one hour for a full day. The **Approved this month** tab is cut off. Approve and refuse are icons only.
- **Close week.** The side panel says **No reports** and **Approvals arrive here when someone reports to you** above an approval that is already waiting. The sticky summary bar cuts off the top of both columns. **Approve as…** is clipped. The Vietnamese wording needs review for **Cú đấm thiếu** (missing punch), **khả năng chịu đựng** (tolerance), **Sửa chữa tất cả đã được quyết định**, **7 ngày đã được mở khóa** and **Tuần này sạch sẽ**. The menu says **Chốt kỳ** while the heading says **Đóng tuần**.
- **Add employee.** The same flow uses three date styles. Pay line names and **Shuttle route / Uniform size** remain in English. The review includes **no clocking · late rule: Worker**. After Linh is added the progress count still says **5 of 7 steps**.
- **Pay runs.** Stage labels overlap to the point of being unreadable. **Attendance te…** is cut off. The board says **1 pay runs**. Indonesian **Pada Bao Do** should convey **Menunggu Bao Do**. Both the close-week and pay-run screens are almost entirely in English in an Indonesian session.
- **All four screens.** The floating **Ask PayAI** button covers text and buttons.

### Why submitting reloads the whole workspace

The English recording shows **Opening your workspace** during the second half of the submit caption. This is a full page reload. In `pb_payruns/static/src/js/payruns.js`, `advance` closes the drawer and `_run` executes the action returned by `action_approval_submit`. The success notification in `pb_payruns/models/hr_payslip_run.py` specifies a second action tagged `reload`. In `web/static/src/webclient/actions/client_actions.js` the notification returns that next action and the reload handler asks the router to reload. In `web/static/src/core/browser/router.js` this calls `browser.location.reload()`. The board also calls its own `reloadAll()`. The full workspace restart is a product finding.

### Why the two cost figures differ

**₫19,030,000 is the full monthly cost for one practice employee. ₫0 is the amount of extra employer charges across this run.** Both values follow their calculations, but the labels can suggest that they measure the same thing.

- Add employee shows **Cost to the company**. In `pb_pay_builder/static/src/js/pay_builder.js` that is the `cost` total. In `pb_pay_builder/models/builder.py` it equals gross pay plus employer charges. The practice lines in `tools/help-video/seed/seed.py` give ₫18,000,000 basic pay, ₫730,000 lunch and ₫300,000 phone. There are no extra employer charges.
- The board shows **Employer cost**. In `pb_payruns/models/hr_payslip_run.py` the run totals count employer-only lines under `ERCOST` and default to zero when there are none. `pb_payruns/models/pb_payruns.py` passes that total to `peekFigures` in `pb_payruns/static/src/js/payruns.js`. Gross wages are a separate figure. The three practice payslips total ₫57,090,000 gross and the same amount in full company cost. The ₫0 figure would be wrong as a description of that full cost.

