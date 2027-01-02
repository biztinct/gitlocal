# Batch 15 · Payroll Results

On Results, staff can open help beside the employee search and department filter, see which rows Export to Excel includes, and find out which earlier run is used for comparison. In the pay run picker, the cards explain Status, Year and Period. On a phone, the information buttons beside the two filters open help without typing a name or changing the selected department.

| Where | Isolated demo check |
|---|---|
| Payruns, Export to Excel, vs previous run, Employee, Search employee and All departments | Opened each card, including its example, in English at 1,440 pixels and Vietnamese at 390 pixels. |
| Status, Year and Period | Opened all three cards in both languages. A synthetic December 2025 run made a second year available. |
| Employee search | A search with no matching employee left zero rows and disabled Export to Excel. |
| Display | Neither tested width had horizontal page overflow. The export control had visible keyboard focus. |

The source check now recognises a search label supplied by a placeholder. The practice screen includes Payruns. It shows one run and has no picker to demonstrate the three filters. We did not download a payroll workbook or verify its contents. Vietnamese was reviewed against the controls and has not had an independent language review.

The inventory increased from 203 to 212 field cards and from 19 to 20 screens with cards. The Guide now recognises 80 screens. No lesson or ready-made answer changed. The translation ledger recorded 52 entries. The queue stood at 628. The field check passed with 14 warnings. The source check recorded the same five earlier findings. The wording check found no unexplained terms. All seven Learn suites and four PayAI suites passed. One PayAI suite repeated its earlier arrival-check failure. The Vietnamese overwrite check sampled 142 values.

## Release

Commit `92e26ccfb` shipped in release `pbrel-20261206-211242-7418`. Payroll Results 19.0.1.5.4 and Learn 19.0.20.13.19 were installed on payobook, payobook_template, p0clone, rize and sudima. Each upgrade recorded zero errors. All 216 deployed custom modules matched the release, including the installed versions. On the live demo we opened Results through Payroll, opened both visible picker cards, chose a populated run and opened all six grid cards. All eight showed their examples in English. Year was absent on the live picker and checked on the isolated copy.

## Three strongest examples

### Export to Excel

**English**

> Lan selects the warehouse department. There are 120 matching payslips. Her download includes the 120 matching rows even if she is looking at the first page.

**Tiếng Việt**

> Lan chọn bộ phận kho. Có 120 phiếu lương khớp với lựa chọn này. Tệp tải về gồm cả 120 dòng dù Lan mới xem trang đầu.

### vs previous run

**English**

> An’s earlier overtime pay was 800,000 ₫. This run shows 1,100,000 ₫. The change beside overtime is an increase of 300,000 ₫.

**Tiếng Việt**

> Tiền làm thêm của An trên phiếu trước là 800.000 ₫. Đợt này ghi 1.100.000 ₫. Cạnh khoản làm thêm, bảng hiện mức tăng 300.000 ₫.

### All departments

**English**

> You select the warehouse and search for An. The table keeps matching payslips only for people in the warehouse. Clear the search to see the other warehouse employees in this run.

**Tiếng Việt**

> Bạn chọn bộ phận kho rồi tìm An. Bảng chỉ giữ những phiếu khớp tên trong bộ phận kho. Xóa nội dung tìm kiếm để xem các nhân viên kho khác thuộc đợt lương này.

## Three examples that could be more specific

### Employee

**English**

> An and Bình both have a payslip in December. Find An in the first column and follow that row to the overtime column to read An’s overtime pay.

**Tiếng Việt**

> An và Bình đều có phiếu lương tháng 12. Bạn tìm tên An ở cột đầu rồi dò ngang đến cột làm thêm để xem tiền làm thêm của An.

### Payruns

**English**

> You want to check November overtime. The grid is showing December. Open Payruns and choose the November run before looking for the person’s overtime line.

**Tiếng Việt**

> Bạn muốn kiểm tra tiền làm thêm tháng 11 nhưng bảng đang hiện tháng 12. Hãy mở danh sách đợt lương rồi chọn đợt tháng 11 trước khi tìm khoản làm thêm của nhân viên.

### Status

**English**

> Lan wants to check a run that payroll is still preparing. She chooses Draft and reads the names and dates of the runs left in the list.

**Tiếng Việt**

> Lan muốn kiểm tra một đợt mà bộ phận tiền lương đang lập. Lan chọn Nháp rồi đọc tên và ngày của các đợt còn lại trong danh sách.
