# People → Job · batch 27

In the employee panel, the Job tab now explains fifteen fields for the employee’s role, manager and buddy, workplace, work contacts, badge and clock numbers, working hours and joining date. Each has an example and three help tabs in both languages. We reviewed 101 new or changed translation entries. The wider translation queue held 464.

| Private clone check | Result |
|---|---|
| English desktop at 1,440 pixels | On the synthetic employee “AAA Plainwords document example”, opened Job from the employee list. All 15 markers opened their cards and all three tabs had text. Edit opened the form. Cancel returned to the record without saving. |
| Vietnamese phone at 390 pixels | Opened the same 15 cards and checked every tab. The clock-number card fitted from 12 to 378 pixels, with no horizontal page overflow. Its lowest measured text contrast at rest was 5.90 to 1. |
| Guide off | Job displayed 44 form fields and no help markers. Restored the switch and reopened all fifteen cards. |

The form showed fields with values and fields that were blank. The help distinguishes the recorded work address from a location at that address, and a clock number from other employee identifiers. The attendance add-on calls the badge field RFID/Badge Number in both interface languages. The card explains that wording in Vietnamese and English.

Coach, Contract Start Date, Contract End Date and End of Trial Period were absent from the clone’s Job form. We left these out. Other Job fields, other employee tabs and custom layouts still need review. We did not change a real employee, save a change, check every permission, test every focus and hover state or obtain an independent Vietnamese review. Chrome showed an existing app-icon warning and no error on the checked page.

All 266 cards passed with 12 warnings. The source check passed for 25 guides. Seven Learn suites and four PayAI suites passed. The remaining PayAI suite repeated its arrival-check failure with 67 passes and one failure. The translation guard found no changes among the sampled People translations. The practice roster opens a contract rather than this employee form, so the source check records the employee-panel fields separately.

## Release

[Released version](https://github.com/biztinct/gitlocal/commit/e311a245f9bd4ff889241f4491ff18ed481125db) finished on 8 December at 8:05 am Sydney time. Release pbrel-20261207-205735-58936 installed People 19.0.1.3.12 on payobook, payobook_template, p0clone, rize and sudima. All 216 deployed custom module trees matched. Installed versions matched on all five databases. The three public login pages returned HTTP 200.

## Three strongest passages

**Clock number**

> Mai’s employee code is A042, but the attendance machine lists her as 2042. Lan checks the machine and enters 2042 here.

> Mã nhân viên của Mai là A042 nhưng trên máy chấm công cô có mã 2042. Lan đối chiếu với máy rồi nhập 2042 vào đây.

**Job Position**

> Selecting a different position can fill Job Title with the new position’s name. Read both fields before saving.

> Khi chọn vị trí khác, mục Chức danh có thể được điền bằng tên vị trí mới. Bạn xem lại cả hai mục trước khi lưu.

**Work Email**

> When the employee has a work contact used only by them, saving the address also updates the email on that contact.

> Nếu liên hệ công việc chỉ gắn với nhân viên này, khi bạn lưu địa chỉ mới, email trên liên hệ đó cũng được cập nhật.

## Three passages to revisit

**Company**

> Job reads the company from the employee form. Department identifies the team within that company.

> Thẻ Công việc lấy tên công ty từ biểu mẫu nhân viên. Mục Phòng ban cho biết nhân viên thuộc nhóm nào trong công ty đó.

**Work Mobile**

> When the employee gets a new work mobile number, update this field and check the saved number against the one they supplied.

> Khi nhân viên có số di động công việc mới, bạn sửa mục này rồi đối chiếu số đã lưu với số họ cung cấp.

**Department**

> The form reads the department selected on this employment record. The same company can have several departments with similar names.

> Biểu mẫu đọc phòng ban đã chọn trên hồ sơ công tác này. Trong cùng công ty có thể có nhiều phòng ban có tên gần giống nhau.
