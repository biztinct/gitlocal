# Batch 13 · Insurance and tax · Reading policy rates and payslip amounts

The insurance policy and the payslip totals use different records. Active insurance rates reads the active policy with the latest start date among the open companies. Contributions reads recognised insurance lines from payslips in the run with the latest end date. That run can still be a draft. The earlier help suggested calculating a run again after changing a policy percentage. We found no direct connection that would make that advice true.

| Place on the screen | What changed |
|---|---|
| Active insurance rates | Explains how the screen chooses a policy and where to check its date. |
| Employee, Employer and Ceiling | Explains how to read across a row. Removed a reference to an employee calculation that no longer exists. Verified the two remaining calculations in the insurance analysis and the totals for staff paid under the same rules. |
| Tax brackets and Rate | Explains how the selected country's table is chosen. The rate example distinguishes a table that taxes income in slices from a table that applies one rate to the whole amount. |
| Contributions | Explains where the figure comes from and what to check if a draft run or missing insurance lines show zero. |

On the isolated copy, opened all seven cards in English on the desktop at 1,440 pixels and in Vietnamese on the phone at 390 pixels. Each showed its example. On Employee, opened Where it comes from and read the new explanation. What it changes listed the two verified uses. It no longer named a calculation on the employee record.

We checked the policy selected by the screen, the table selection rules and the way recognised insurance lines are grouped. We did not change a live policy, file an insurance report, set a legal rate, change a pay rule or run payroll again. The worked figures are examples from the help. We did not independently verify statutory rates or commission an independent Vietnamese language review.

## Checks

The translation ledger recorded 44 changed or newly reviewed entries. The remaining translation queue stood at 638. No lesson or ready-made answer changed. All 203 cards passed the field text check with 14 warnings. Removing the three obsolete references reduced the source check from 11 earlier findings to eight. All five jargon matches in this screen were explained. Generation and the repeat check passed. All seven Learn suites and four PayAI suites passed. The fifth PayAI suite repeated its earlier arrival-check failure. The translation overwrite check sampled 168 live values.

## Release status

The changes in `3107e2c31` shipped from the combined main branch at `a37d1ebe8` in release `pbrel-20261206-204838-96103`. Insurance and tax 19.0.1.5.2 was installed on payobook, payobook_template, p0clone, rize and sudima. All five upgrades recorded zero errors. All 216 deployed custom modules matched the released files and every installed version matched. In Chrome on the live demo, all seven English cards opened with examples. Vietnamese was checked on the isolated copy. No policy or employee record was changed.

## Three strongest passages

### Contributions

**English**

> The screen uses the pay run with the latest end date it can see. It adds the recognised insurance amounts on that run’s payslips for employees and for the company. A draft run can appear here.

> This figure comes from amounts already on payslips. Changing a percentage in the policy table does not update those amounts. If you are checking a difference, read the run name and the insurance lines on its payslips.

**Tiếng Việt**

> Hệ thống chọn đợt lương có ngày kết thúc muộn nhất trong số các đợt có thể xem. Sau đó hệ thống cộng những khoản bảo hiểm nhận diện được trên các phiếu, gồm phần nhân viên và phần công ty. Đợt lương còn ở dạng nháp cũng có thể xuất hiện.

> Con số này lấy từ các khoản đã ghi trên phiếu lương. Đổi tỷ lệ trong bảng chính sách không cập nhật các khoản đó. Nếu đang kiểm tra chênh lệch, bạn đọc tên đợt lương rồi xem từng dòng bảo hiểm trên các phiếu của đợt đó.

### Employee

**English**

> Read across from the kind of insurance you want to check. Employee shows the share assigned to the employee on the selected policy. The Total row adds the percentages in this column.

> You can read the policy here. To record a change that begins on a different date, use Insurance policy to enter the new rates and their start date. Check the pay rules separately before relying on a new rate in a payslip.

**Tiếng Việt**

> Bạn tìm dòng của loại bảo hiểm cần xem. Cột Nhân viên hiển thị tỷ lệ người lao động đóng theo chính sách đang chọn. Dòng Tổng cộng cho biết tổng các tỷ lệ trong cột này.

> Bạn xem chính sách ở đây. Nếu mức đóng thay đổi từ một ngày khác, hãy chọn Chính sách bảo hiểm để nhập tỷ lệ mới và ngày bắt đầu. Trước khi dùng phiếu lương tính theo mức mới, bạn cần kiểm tra riêng quy tắc tính lương.

### Active insurance rates

**English**

> The screen looks at active insurance policies for the companies you have open. It picks the one with the latest start date and shows that date above the table. Check the date if you are reviewing an earlier period.

> You can read the policy here. To record a change that begins on a different date, use Insurance policy to enter the new rates and their start date. Check the pay rules separately before relying on a new rate in a payslip.

**Tiếng Việt**

> Hệ thống tìm các chính sách bảo hiểm đang bật trong những công ty bạn đang mở. Chính sách có ngày bắt đầu muộn nhất được chọn. Ngày đó hiện phía trên bảng để bạn đối chiếu khi xem một kỳ trước.

> Bạn xem chính sách ở đây. Nếu mức đóng thay đổi từ một ngày khác, hãy chọn Chính sách bảo hiểm để nhập tỷ lệ mới và ngày bắt đầu. Trước khi dùng phiếu lương tính theo mức mới, bạn cần kiểm tra riêng quy tắc tính lương.

## Three passages that could be more specific

### Employer

**English**

> On each insurance row, Employer shows the percentage assigned to the company in the selected policy. Read the Employee column on the same row to see the separate share assigned to the person.

**Tiếng Việt**

> Trên mỗi dòng bảo hiểm, cột Doanh nghiệp hiển thị tỷ lệ công ty đóng theo chính sách đang chọn. Bạn xem cột Nhân viên trên cùng dòng để biết phần của nhân viên.

### Ceiling

**English**

> A ceiling is the highest salary amount used as the starting figure for that kind of insurance under the policy. Each insurance row has its own ceiling. Read the ceiling on the same row as the percentage you want to check.

**Tiếng Việt**

> Mức trần là số tiền lương cao nhất dùng làm căn cứ tính khoản bảo hiểm đó theo chính sách. Mỗi dòng bảo hiểm có mức trần riêng. Bạn xem mức trần trên cùng dòng với tỷ lệ cần kiểm tra.

### Rate

**English**

> The percentage belongs to the income range on that row. To understand what the percentage applies to, check the method used by the table. Some tables apply a rate to one slice of income. Others use a single rate for the whole amount.

**Tiếng Việt**

> Tỷ lệ phần trăm thuộc về khoảng thu nhập trên cùng dòng. Muốn biết tỷ lệ áp dụng cho số tiền nào, bạn kiểm tra phương pháp của bảng thuế. Có bảng tính riêng từng phần thu nhập. Có bảng dùng một tỷ lệ cho cả số tiền.
