# Batch 17 · Formula Engine, Connections and Component treatment

The help now explains which figures make up a pay item and what happens when you change its settings. Clearing Appears on payslip prevents the calculation from creating that line. Another formula can still use the value, but a total that adds up payslip lines can change. Connections shows the first sample saved with the pay rules. Its latest recorded source can belong to a different employee.

Component treatment now explains that money, whole numbers and decimal numbers can have a role that adds to or subtracts from take-home pay. It also covers Mixed and Needs review under Report group. The three screen introductions and the existing cards’ source and change tabs were revised in both languages.

| Screen | Isolated demo check |
|---|---|
| Connections | In English and Vietnamese, opened the six cards and their tabs through PayAI. Opened source order, input sources, sample and storage from their desktop labels. On the phone, opened the sample and input sources directly. |
| Component treatment | Opened all six cards from their labels in English and Vietnamese, and read the tabs. Reached the board through Tools on Mapping. |
| Formula Engine | Opened the Retail end-month configuration. Checked field cards from Cards, Table and the seven entries in PayAI. The Vietnamese phone check included every tab in the seven entries. |

We did not change a live pay rule, activate a configuration or calculate a real employee’s pay. An independent language review remains open. All 212 field cards passed the text check with 12 warnings. The source check went from three findings to zero. In the wording check, the remaining 30 flags all concerned “component”. Each flagged card defines it as “one line of pay”, the wording in the owner's brief. Generation and its repeat check passed. Seven Learn suites and four PayAI suites passed. One PayAI suite repeated its earlier arrival-check failure, with 67 passes and one failure. The translation overwrite check sampled 141 values.

## Release

Changeset 3ca547a4b reached Payobook, its template, the test clone, Rize and Sudima. The release finished successfully and all 216 module content checks matched. In live Chrome, the Retail end-month configuration opened. Every available tab opened for the six Connections cards and the seven Formula Engine cards. All six Component treatment labels opened their help and showed an example. The live walk used English. The Vietnamese phone walk used the isolated copy. The translation work covered 166 distinct entries.

## Three strongest passages

### Appears on payslip

**English**

> When you clear this box, the next calculation skips this payslip line. Other formulas can still use its value. Totals that add up payslip lines can change because they no longer have this line to count.

**Tiếng Việt**

> Khi bạn bỏ dấu, lần tính lương tiếp theo sẽ bỏ qua dòng này trên phiếu lương. Các công thức khác vẫn có thể dùng giá trị đó. Những số tổng được cộng từ các dòng phiếu lương có thể thay đổi vì không còn dòng này để cộng.

### Sample value

**English**

> Connections shows the result for the first sample saved with these pay rules. Look below the list for the sample’s name. If the rules have no sample, the screen says there are no sample values to show.

**Tiếng Việt**

> Mục Liên kết hiển thị kết quả của mẫu đầu tiên được lưu cùng bộ quy tắc lương này. Bạn xem tên mẫu bên dưới danh sách. Nếu bộ quy tắc chưa có mẫu, màn hình sẽ báo không có giá trị mẫu để hiển thị.

### Included in another total

**English**

> Suppose the payslip lists two allowances and a total for both. Mark the two allowances as included in another total so the run can count the combined amount once. A line for take-home pay is always kept when the run adds up take-home pay. Calculate the slips again if an existing run needs the new setting.

**Tiếng Việt**

> Giả sử phiếu lương có hai khoản phụ cấp và một dòng tổng của cả hai. Bạn đánh dấu hai khoản là đã nằm trong một tổng khác để đợt lương chỉ cộng số tiền chung một lần. Khi cộng tiền thực nhận, hệ thống luôn giữ dòng tiền thực nhận. Nếu đợt lương hiện có cần dùng thiết lập mới, hãy tính lại các phiếu.

## Three passages that could be more specific

### Comes from

**English**

> If an item needs to read from a different place, open Connections to check its sources. This column shows what has been set up for the item.

**Tiếng Việt**

> Nếu cần lấy giá trị từ nơi khác, bạn mở Liên kết để kiểm tra các nguồn. Cột này cho biết nguồn đã được thiết lập cho khoản đang xem.

### Run signal

**English**

> When payroll next decides who should have a slip, it can use the item you have chosen. Check the people included in the next run, especially anyone who left during the month.

**Tiếng Việt**

> Lần sau khi xác định ai cần có phiếu lương, hệ thống có thể dùng mục bạn đã chọn. Hãy kiểm tra danh sách người trong đợt tới, nhất là những người nghỉ việc trong tháng.

### Feeds from

**English**

> Edit the formula if it should use another figure. Save it, then read this list again to check which figures it now uses.

**Tiếng Việt**

> Nếu cần dùng con số khác, bạn sửa công thức rồi lưu. Sau đó xem lại danh sách này để kiểm tra công thức hiện dùng những số liệu nào.
