# Batch 18 · Time and Time Off

On Time, the guide now shows where to check hours and where to edit them. Choosing Hours grid displays the hours for the period. Edit weekly entries opens the place where you can enter them. The lesson and ready-made overtime answer explain what approval records. Each has worked examples in English and Vietnamese.

On Time Off, eight new cards cover Apply for, Employee, Leave type, From, To, Note, File leave and Cancel. They explain why typing a name is only the first step and when the button becomes available. The last date now reads Đến in Vietnamese.

| Isolated demo | What we checked |
|---|---|
| Time | At 1,440 pixels in English, opened all six cards from the screen, including Time-clock punches inside Import. At 390 pixels in Vietnamese, read all six through PayAI. Checked the Hours grid and the separate Edit weekly entries action. |
| Lesson and ready-made answer | In English and Vietnamese, walked all seven steps, checked their examples, answered the quiz and asked PayAI how to approve overtime. |
| Apply for | Opened all eight cards from the form or board in both languages. Selected a demo employee, chose a leave type and dates, and saw File leave become available. Cancelled, opened the form again and verified it had cleared the dates. The Vietnamese phone form fitted the screen. |

We did not file leave, import attendance, approve overtime or send anything to payroll. The Time Off queue, balances and calendar still need their own field help. Independent Vietnamese review is still pending.

The inventory now lists 81 guide screens, of which 21 have field cards. All 220 cards passed the wording checks with 12 warnings. All 21 screen manifests passed the offline source checks. All seven Learn suites and four PayAI suites passed. One PayAI suite repeated its earlier arrival-check failure. The translation ledger added or updated 141 entries. The translation queue stood at 513. The translation overwrite checks sampled 142 values for Time with Learn and 228 for Time Off with Learn. The older stored Vietnamese name for Time Off differed from the catalogue before this work.

## Release

Commit d8f103cea combined the Time changes (ba72a78c1 and 44f858aff) with the new leave form help (11f6d9e3d). Release pbrel-20261207-100319-73628 installed Time Off 19.0.1.16.1, Time 19.0.1.6.3 and Learn 19.0.20.13.24 on Payobook, the template, the test clone, Rize and Sudima. All five upgrades finished with zero errors. All 216 deployed custom modules matched the release, and installed versions matched in all five databases. In live Chrome at 1,440 pixels, all six Time cards and their examples opened in PayAI. We opened all eight Apply for cards on the board or the form and read their tabs. The overtime answer appeared with its worked example. The seven-step lesson showed seven examples and gave feedback on the quiz. The live browser used English.

## Three strongest passages

### Employee

**English**

> Lan sees two people called Minh. She checks which one works in the warehouse before choosing the name on the request.

**Tiếng Việt**

> Lan thấy hai người cùng tên Minh. Lan kiểm tra ai làm ở kho rồi chọn đúng người cho đơn nghỉ.

### File leave

**English**

> If you opened Ask again on a returned request, this button says Send for approval. Filing creates a new request linked to the earlier one.

**Tiếng Việt**

> Nếu bạn mở mục yêu cầu lại từ đơn đã trả về, nút này có tên Gửi duyệt. Khi gửi, hệ thống tạo một đơn mới liên kết với đơn cũ.

### Hours grid

**English**

> On the screen this tab is called Hours grid. It is a table of everyone's hours: one line per person, one column per day, and the Period total at the end. The bottom line adds up all the people that match your filters.

Show in each day chooses which number the table shows. For example Normal hours are the hours between punch in and punch out, and Recorded OT is overtime, the extra hours on top of a normal day. A small dot in a cell means that day needs a look. Press a cell to see the punches and any overtime requests behind it.

This table only shows hours. To type hours in or change them, press Edit weekly entries.

**Tiếng Việt**

> Trên màn hình, tab này có tên Bảng giờ làm. Đó là bảng giờ làm của mọi người: mỗi người một dòng, mỗi ngày một cột, và cột Period total (tổng cả kỳ) ở cuối. Dòng dưới cùng cộng tất cả những người khớp với bộ lọc của bạn.

Ô Show in each day chọn con số bảng sẽ hiện. Ví dụ Normal hours là giờ làm từ lúc chấm vào đến lúc chấm ra, còn Recorded OT là giờ tăng ca, tức giờ làm thêm ngoài ngày làm bình thường. Một chấm nhỏ trong ô nghĩa là ngày đó cần xem lại. Bấm vào một ô để xem các lượt chấm và yêu cầu tăng ca của ngày đó.

Bảng này chỉ để xem giờ. Muốn nhập hoặc sửa giờ, hãy bấm Edit weekly entries (nhập giờ theo tuần).

## Three passages that could be more specific

### Cancel

**English**

> The button closes the form currently open.

**Tiếng Việt**

> Nút này đóng mẫu đang mở.

### Import

**English**

> Check the dates, people and hours in the preview. Confirm only when the rows you intend to bring into attendance are ready.

**Tiếng Việt**

> Bạn đối chiếu ngày, nhân viên và số giờ ở phần xem trước. Chỉ xác nhận khi đã kiểm tra xong các dòng muốn đưa vào dữ liệu chấm công.

### Note

**English**

> You write the note on the form. This box is optional.

**Tiếng Việt**

> Bạn tự nhập ghi chú trên mẫu. Có thể để trống ô này.
