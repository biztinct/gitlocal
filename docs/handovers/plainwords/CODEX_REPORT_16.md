# Batch 16 · Payroll, Runs

The seven cards on Runs now explain where the figures come from and what changes them. People counts payslips and leaves out cancelled slips. Someone with two slips in the same run counts twice. The warning about figures that do not add up now explains how to investigate the difference. The earlier text promised that nobody’s money was missing. The screen cannot establish that.

The card about payslips with no source data no longer claims people were paid for a normal month. It now explains which slips count and why an older slip may be missing from the check. The card about approval tells you when you can act for someone else.

| Where | Isolated demo check |
|---|---|
| People, stage heading, Net pay and Gross pay | Opened all four directly on the English board at 1,440 pixels. Read every visible tab. |
| Phone at 390 pixels | Opened People, Net pay and Gross pay directly in Vietnamese. The stage heading selects a column on a phone. Its field card opens from the list in PayAI. |
| Fields in PayAI | Opened all seven cards, examples and tabs in both languages, including both warnings and Waiting on you. Those three labels were absent from the board under the tested filters. |
| Layout | The Vietnamese card fitted the phone width. Scrolled to its last tab and inspected the rendered card. |

No pay run was submitted, cancelled, paid or recalculated for this test. We did not manufacture a discrepancy or change a person’s approval assignment. An independent Vietnamese language review is still outstanding.

The translation ledger recorded 56 entries. The queue stood at 600. The field check passed all 212 cards with 12 warnings. The source check now has three earlier findings, down from five. The wording check found no unexplained terms. Generation and its repeat check passed. All seven Learn suites and four PayAI suites passed. One PayAI suite repeated its earlier arrival-check failure. The Vietnamese overwrite check sampled 203 values. The release catalogue already carried a fuller translation for the distinction between Top-up and Extra run than the old stored translation.

## Release

Commit `f6bcb4a2d` shipped in release `pbrel-20261206-212331-11966`. Runs 19.0.3.6.3 and Learn 19.0.20.13.20 were installed across payobook, payobook_template, p0clone, rize and sudima. All five upgrades completed with zero errors. All 216 deployed custom modules matched the release, and the installed versions matched in all five databases. After the separate Settings release finished, we opened the seven cards from PayAI on the live demo in English. Every tab and example appeared. We also opened People, the stage heading, Net pay and Gross pay directly on the populated board. Vietnamese was checked on the isolated demo.

## Three strongest passages

### People

**English**

> The board counts one for each payslip in this run and leaves out cancelled slips. If someone has two slips in the same run, both count.

**Tiếng Việt**

> Bảng đếm từng phiếu lương trong đợt này và bỏ qua phiếu đã hủy. Nếu một người có hai phiếu trong cùng đợt, bảng tính cả hai.

### Figures do not add up

**English**

> The totals on this run differ by more than the screen allows. Start with what staff earned before deductions, such as tax. Subtract everything taken out. Compare what is left with the take-home pay on the slips. The gap in the warning is the difference between those two amounts.

**Tiếng Việt**

> Các số tổng của đợt lương lệch nhau quá mức cho phép. Bạn bắt đầu từ tổng thu nhập trước khi trừ các khoản như thuế. Trừ tất cả các khoản khấu trừ rồi so phần còn lại với tiền thực nhận trên phiếu lương. Cảnh báo ghi số chênh giữa hai khoản này.

### payslips have no source data

**English**

> The December run shows three slips with no source data. Lan opens one of them. She checks whether the December pay file includes that employee before relying on the amount shown.

**Tiếng Việt**

> Đợt lương tháng 12 có ba phiếu không có dữ liệu nguồn. Lan mở một phiếu và kiểm tra xem tệp lương tháng 12 có tên nhân viên đó hay chưa trước khi dùng số tiền trên phiếu.

## Three passages that could be more specific

### Where it is

**English**

> When you send a draft for approval, follow its card to see who needs to check it. If it comes back for changes, read the reason before sending it again.

**Tiếng Việt**

> Khi gửi bản nháp để duyệt, bạn theo dõi thẻ để biết ai cần kiểm tra. Nếu đợt lương được trả lại để sửa, hãy đọc lý do trước khi gửi lại.

### Waiting on you

**English**

> Open the run to check the pay before you decide. After your decision, look at the card again to see where the run is and who, if anyone, needs to check it next.

**Tiếng Việt**

> Bạn mở đợt lương và kiểm tra các khoản trước khi quyết định. Sau đó, xem lại thẻ để biết đợt lương đang ở bước nào và còn ai cần kiểm tra tiếp hay không.

### Gross

**English**

> Open the run to check which earnings its payslips include. When those earnings change, the board adds them up again.

**Tiếng Việt**

> Bạn mở đợt lương để xem phiếu lương đã tính những khoản thu nhập nào. Khi các khoản này thay đổi, bảng sẽ cộng lại.
