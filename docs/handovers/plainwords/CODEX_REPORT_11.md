# Batch 11 · Finding and reading a payslip

Three answers in PayAI now explain how to find the reason for a change in pay, how to read Net pay and how to find an employee’s own payslip. The old answer about net pay said it was money that had reached the employee's bank account. Payroll calculates the amount before payment. Another answer described only email delivery. Employees with portal access can also open their own available payslips in Payslips.

| Ask PayAI | What appeared |
|---|---|
| Why is this pay different from last month? | An’s pay before deductions rises by 1,000,000 ₫ while tax rises by 100,000 ₫. The answer shows why take-home pay rises by 900,000 ₫. |
| What is net pay? | An’s example starts with 16,000,000 ₫ and takes out insurance and tax to arrive at 14,020,000 ₫. |
| How does an employee get their own payslip? | Lan's example explains how payroll can trace a missing work email. The answer also covers the employee portal and a payslip whose pay is on hold. |

On the isolated demo, typed all three questions into chat in English at 1,440 pixels and in Vietnamese at 390 pixels. All six written replies showed the example. The Vietnamese phone example fitted between 26 and 364 pixels, with no horizontal scrolling. Asking in Vietnamese *where* employees can see their payslip returned the written explanation. Asking PayAI to *send* payslips instead invoked the separate delivery action, which found no matching run on the test copy. No payslip was emailed, no payment was made and no live employee record was edited.

The checks covered the code that selects personal payslips, omits held payslips and checks work emails when sending. We did not test actual delivery to a mailbox, payment arriving in an account, every account permission or independent Vietnamese language review.

## Checks and release

The translation ledger recorded 12 bilingual entries and the queue stood at 677. There are 46 lessons and 41 ready-made answers left. Net pay was a correction to an answer from an earlier batch. The 201 field cards passed with 14 warnings. The source check retained its 11 earlier findings. All four jargon hits in these answers were explained. Generation and the repeat check passed, as did all seven Learn suites and four PayAI suites. The fifth PayAI suite repeated its earlier arrival-check failure. The translation overwrite check sampled 138 live values.

Commit `508661416` shipped with the employee Personal report at `2a79eb118` in release `pbrel-20261206-140455-36341`. Learn 19.0.20.13.14 was installed on payobook, payobook_template, p0clone, rize and sudima. All five upgrades reported zero errors. All 216 deployed custom modules matched the release and all installed versions matched. Typed the three questions on the live demo in English. Each displayed its worked example. Vietnamese was checked on the isolated demo.

## Three strongest examples

### Why is this pay different from last month?

**English**

> An’s November payslip shows 12,000,000 ₫ in net pay, the amount the payslip says is due to An. December adds a 1,000,000 ₫ bonus and takes out 100,000 ₫ more in tax. Everything else stays the same. The extra pay after tax is 900,000 ₫, so the December payslip shows 12,900,000 ₫.

**Tiếng Việt**

> Phiếu tháng 11 của An ghi thực nhận 12.000.000 ₫. Đây là số tiền phải trả cho An theo phiếu lương. Tháng 12 An có thêm 1.000.000 ₫ tiền thưởng và bị trừ thêm 100.000 ₫ tiền thuế. Các khoản khác giữ nguyên. An được thêm 900.000 ₫ sau thuế nên phiếu tháng 12 ghi thực nhận 12.900.000 ₫.

### What is net pay?

**English**

> An earns 16,000,000 ₫ before deductions. The payslip takes out 1,680,000 ₫ for insurance and 300,000 ₫ for income tax. An’s net pay is 14,020,000 ₫. That figure can already appear on the payslip while An is still waiting to be paid.

**Tiếng Việt**

> Thu nhập của An trước khi khấu trừ là 16.000.000 ₫. Phiếu lương trừ 1.680.000 ₫ tiền bảo hiểm và 300.000 ₫ tiền thuế thu nhập. Lương thực nhận của An là 14.020.000 ₫. Phiếu có thể đã hiện số tiền này khi An vẫn đang chờ được trả lương.

### How does an employee get their own payslip?

**English**

> Lan has a completed December payslip. The delivery record says her work email is missing. Payroll checks the address with Lan and adds it to her employee record before trying the delivery again.

**Tiếng Việt**

> Lan có phiếu lương tháng 12 đã hoàn tất. Nhật ký gửi phiếu cho biết hồ sơ của Lan còn thiếu email công việc. Bộ phận tiền lương xác nhận địa chỉ với Lan, bổ sung vào hồ sơ rồi thử gửi lại.

## Three passages that could be more specific

### Why is this pay different from last month?

**English**

> The dates, Net pay and Salary breakdown on each selected payslip.

**Tiếng Việt**

> Ngày, số tiền thực nhận và chi tiết các khoản trên từng phiếu lương bạn chọn.

### What is net pay?

**English**

> Net pay and Salary breakdown on the selected payslip.

**Tiếng Việt**

> Số tiền thực nhận và chi tiết từng khoản trên phiếu lương đang chọn.

### How does an employee get their own payslip?

**English**

> Payslips in the employee portal and the delivery record for each payslip in the pay run.

**Tiếng Việt**

> Mục Phiếu lương trên cổng nhân viên và nhật ký gửi từng phiếu của đợt lương.
