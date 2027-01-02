# Batch 21 · Workforce, Close

Six bilingual field cards cover Payroll handoff, Regular hours, Overtime, Bonus hours, Est. gross and Lock week & send to payroll. The lesson has six worked steps and a quiz. The answer about locking a week now explains that a department filter narrows the review while the lock applies to the current company’s dates. The practice handoff now includes the pay estimate beside the three hour totals.

The code behind Est. gross uses the available hourly rates for recorded attendance. It uses their average for the combined overtime and bonus hours. It does not apply overtime multipliers. A missing rate can leave recorded work out of the estimate. No payslip is calculated by locking the dates.

| Isolated demo | What we checked |
|---|---|
| Warehouse, 2–8 November, English at 1,440 pixels | The board showed both recorded hours and an estimate, with twelve flags still to check. The lock button was disabled. Opened all six field cards and read their tabs. Visually inspected the estimate card and its example. |
| Vietnamese at 390 pixels | Opened all six cards. The board and the cards fitted the phone. The week shown initially had zero hours. |
| Lesson and ready-made answer | Opened all six worked examples, answered the quiz and asked how to lock the week in both languages. |

We did not approve an attendance issue, change a time record, lock company dates, reopen a day or calculate payroll. The flags table still needs dedicated help. Independent Vietnamese review remains open.

The source check passed all 23 manifests. All 236 field cards passed with 12 warnings. The changed help had two uses of “deduction”, explained where used. Seven Learn suites and four PayAI suites passed. A fifth PayAI suite repeated its earlier arrival-check failure with 67 passes and one failure. Generation and the repeat check passed. The translation overwrite guard sampled 139 values. The ledger added or updated 81 translation entries. The translation queue stood at 513.

## Release

Commit a0261d9be shipped in release pbrel-20261207-103658-88483 at e704a0afe. Workforce workspace 19.0.1.14.2 and Learn 19.0.20.13.27 were installed in Payobook, its template, the test clone, Rize and Sudima. All five upgrades completed with zero errors. The 216 deployed custom modules matched, and installed versions matched across all five databases. On the live English demo, all six cards opened directly and all their tabs displayed. The ready-made answer showed its example. All six steps of the lesson showed examples and the quiz gave feedback. Vietnamese was checked on the isolated demo.

## Three strongest passages

### Lock week & send to payroll

**English**

> Lan is looking at the warehouse department on Wednesday. The lock applies to the company’s dates through Wednesday, including other departments. Thursday and Friday are still in the future.

**Tiếng Việt**

> Thứ Tư, Lan đang xem bộ phận kho. Thao tác khóa áp dụng cho các ngày đến hết thứ Tư của cả công ty, kể cả phòng ban khác. Thứ Năm và thứ Sáu chưa tới.

### Est. gross

**English**

> The board adds each person’s recorded hours times their available hourly rate. It then adds the two overtime totals times the average of the available rates.

**Tiếng Việt**

> Bảng nhân số giờ chấm công của từng người với mức lương giờ tìm được rồi cộng các kết quả. Sau đó, bảng nhân tổng giờ tăng ca và giờ thưởng với mức lương giờ bình quân rồi cộng thêm.

### Overtime

**English**

> Hùng has an approved request for three hours. If two hours are within the limit and one is above it, two hours go here and one goes under Bonus hours.

**Tiếng Việt**

> Hùng có đơn tăng ca ba giờ đã được duyệt. Nếu hai giờ trong giới hạn và một giờ vượt, mục này cộng hai giờ, còn Giờ thưởng cộng một giờ.

## Three passages that could be more specific

### Payroll handoff

**English**

> The board adds the hours from attendance and the separate overtime requests for the people and dates in scope.

**Tiếng Việt**

> Bảng cộng giờ từ các bản chấm công và các đơn tăng ca riêng của những người trong khoảng ngày đang xem.

### Bonus hours

**English**

> Check the request’s split when the total differs from the number of hours someone asked to work.

**Tiếng Việt**

> Nếu tổng ở đây khác số giờ nhân viên xin làm thêm, bạn xem cách chia giờ trên đơn.

### Regular hours

**English**

> Check the attendance record when recorded hours differ from the time the person actually worked.

**Tiếng Việt**

> Nếu số giờ ghi nhận khác thời gian người đó thực tế đã làm, bạn kiểm tra bản chấm công.
