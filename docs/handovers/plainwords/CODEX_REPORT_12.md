# Batch 12 · Payslips · Read a payslip and check what changed

In Payroll, choose Payslips and select a pay run. Point at Payslips or On hold to see what the number counts. All five earlier cards now explain their figures and what happens when you choose a different person or filter the list. The lesson “Read one person’s payslip” walks through one period, then compares two payslips for the same person. All seven steps have an example in both languages.

| Where | What we checked on the test copy |
|---|---|
| Payslips and On hold | Both cards opened. Choosing On hold narrowed the list to an empty result in the example run. The payslip count stayed the same. Choosing On hold again cleared the filter. |
| Need review, Gross total and Net total | The three explanations opened. The help now allows for the company’s own review limit. Net total is money due according to the payslips. Payment happens separately. |
| Waiting for approval and Salary breakdown | With a populated run and a selected employee, both explanations opened with examples. The new text explains why adding every line would count some amounts twice. |
| Help · Read one person’s payslip | All seven steps displayed examples. The quiz used two differences in the practice payslips. An extra 900,000 ₫ in overtime and an extra 45,000 ₫ in tax leave 855,000 ₫ more take-home pay. |

Walked the seven cards and seven lesson steps in English on a desktop at 1,440 pixels and in Vietnamese on a phone at 390 pixels. In both languages, selected the correct quiz answer and saw the explanation. Neither size had horizontal page overflow. The practice run now explicitly has zero payslips on hold and shows the fifth number alongside the four earlier numbers. No real pay was held, approved, transferred or sent.

## Checks and limits

All 203 field cards passed with 14 warnings. The source check retained its 11 earlier findings. An intermediate check found that On hold was missing from the practice screen. The practice screen was updated and the check returned to its earlier result. All 20 jargon matches in the changed group were explained. Content generation and the repeat check passed. All seven Learn suites passed. Four PayAI suites passed. The fifth repeated its earlier arrival-check failure. The translation overwrite check sampled 148 live values. The ledger recorded 96 distinct reviewed rows and the wider translation queue stood at 659. There are 45 lessons and 41 ready-made answers left.

The checks did not include placing an employee’s pay on hold, undoing a payment, changing a company’s review limit or an independent Vietnamese language review. The example concerns the two payslips shown in the lesson. It makes no claim about the tax treatment of another person's pay.

## Release

Commit `1225271d9` shipped in release `pbrel-20261206-141502-41418`. Learn 19.0.20.13.15 and Payslips 19.0.1.6.2 were installed on payobook, payobook_template, p0clone, rize and sudima. All five upgrades logged zero errors. All 216 deployed custom modules matched the released files, and every installed version matched. On the live demo, opened all seven cards in English and read their examples. Completed all seven lesson steps, checked their examples and answered the quiz in English on the desktop. Vietnamese was checked on the isolated copy.

## Three strongest passages

### Payslips

**English**

> This is the number of payslips in the run you have selected for the companies you have open. A payslip shows how one person’s pay was worked out for one period. You can use this number to check how many payslips the run contains before you narrow the list.

> The December run has 40 payslips. You choose Need review and the list shows three. Payslips still shows 40 because the other 37 belong to the same run.

**Tiếng Việt**

> Đây là số phiếu thuộc đợt lương đang chọn, trong phạm vi các công ty bạn đang mở. Mỗi phiếu cho biết cách tính lương của một người trong một kỳ. Bạn có thể xem con số này để biết đợt có bao nhiêu phiếu trước khi lọc danh sách.

> Đợt lương tháng 12 có 40 phiếu. Bạn chọn Cần xem xét thì danh sách còn ba phiếu. Mục Phiếu lương vẫn hiện 40 vì 37 phiếu còn lại cũng thuộc đợt đó.

### Net total

**English**

> Net pay is the amount the payslip says is due to a person after deductions. Deductions are money taken out of earnings, such as the employee’s share of insurance.
>
> Net total adds the take-home amounts found on the payslips in the selected run for the companies you have open. Filtering the list below leaves that total in place. For example, choosing Need review lets you read just those payslips while the total still covers the run.
>
> The screen shortens large amounts. M means million and B means billion. A figure of ₫37.0M means about 37,000,000 ₫.

> Three people are in the pay run. They will receive 12,000,000 ₫, 10,000,000 ₫ and 15,000,000 ₫. Added together that is 37,000,000 ₫, so Net total shows ₫37.0M. You filter the list to show only An's payslip, and Net total still shows ₫37.0M.

**Tiếng Việt**

> Lương thực nhận là số phải trả cho nhân viên theo phiếu lương sau khi khấu trừ. Khấu trừ là tiền trừ khỏi thu nhập, chẳng hạn phần bảo hiểm nhân viên phải đóng.
>
> Tổng thực nhận cộng số thực nhận trên các phiếu thuộc đợt đang chọn, trong phạm vi các công ty bạn đang mở. Khi bạn lọc danh sách bên dưới, con số này vẫn giữ nguyên. Chẳng hạn, chọn Cần xem xét để chỉ đọc các phiếu cần kiểm tra, còn số tổng vẫn tính cho đợt lương.
>
> Màn hình viết gọn các số tiền lớn. M là triệu, B là tỷ. Nếu thấy ₫37.0M thì số tiền vào khoảng 37.000.000 ₫.

> Đợt lương có ba người. Họ sẽ nhận 12.000.000 ₫, 10.000.000 ₫ và 15.000.000 ₫. Cộng lại là 37.000.000 ₫, nên Tổng thực nhận hiển thị ₫37.0M. Bạn lọc danh sách để chỉ xem phiếu lương của An, và Tổng thực nhận vẫn hiển thị ₫37.0M.

### On hold

**English**

> This number counts payslips where someone has asked payroll to hold back payment. The payslip stays in the pay run. While the hold is in place, the person is left out of the bank payment file and their payslip email waits.

> The December run has 40 payslips and On hold shows one. Choose On hold to find that payslip. Open it to read the reason for the hold.

**Tiếng Việt**

> Con số này đếm các phiếu đã có yêu cầu tạm giữ lương. Phiếu vẫn thuộc đợt lương. Trong thời gian giữ lương, nhân viên chưa được đưa vào tệp chuyển tiền qua ngân hàng và phiếu lương cũng chưa được gửi qua email.

> Đợt lương tháng 12 có 40 phiếu và mục Đang giữ lương hiện một phiếu. Bạn chọn Đang giữ lương để tìm phiếu đó rồi mở ra xem lý do.

## Three passages that could be more specific

### Gross total

**English**

> Selecting one person or narrowing the list keeps the total for the run on screen. To check one person’s earnings, choose their name and read Salary breakdown.

**Tiếng Việt**

> Khi bạn chọn một người hoặc lọc danh sách, màn hình vẫn hiện số tổng của đợt lương. Để kiểm tra thu nhập của một người, hãy chọn tên họ rồi đọc phần chi tiết lương.

### Salary breakdown

**English**

> Selecting another person opens that person’s figures. If an amount looks wrong, check the pay rule or the record that supplied it. After the payroll team corrects the source and calculates the payslip again, reopen it to check the same line.

**Tiếng Việt**

> Khi bạn chọn nhân viên khác, màn hình hiện các khoản lương của người đó. Nếu thấy số tiền có vẻ sai, bạn kiểm tra quy tắc tính khoản đó hoặc hồ sơ cung cấp số liệu. Sau khi bộ phận tiền lương sửa nguồn và tính lại phiếu, hãy mở lại để kiểm tra đúng dòng đó.

### Waiting for approval

**English**

> Choose a stage to narrow the list. Choose it again to remove that filter. To send a pay run for approval, open Runs and choose the run you want to send.

**Tiếng Việt**

> Bạn chọn một bước để lọc danh sách. Chọn lại bước đó để bỏ lọc. Muốn gửi duyệt một đợt lương, bạn mở danh sách đợt lương rồi chọn đúng đợt cần gửi.
