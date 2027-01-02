# Batch 5 · Run payroll and Pay data

When a pay run needs a spreadsheet, the help follows the screen you actually see. Coverage counts pay items with matching column headings. It cannot tell you how many people will be paid. After you choose a file, open the card on Compute now. Choose what to keep afterwards. It explains what happens to this month’s payslips, when to review changes, and how a monthly payroll workbook differs from a regular spreadsheet.

With a monthly workbook, a lasting employee, contract or bank change belongs in the employee and contract records. Managers from the file are an exception. With a regular spreadsheet, the review lets someone with payroll access decide which eligible changes to keep. Some changes need approval. The older Coverage explanation had already been corrected in part. This batch corrected its example and both detail tabs.

Updated the tabs on all seven existing Run payroll cards, the example and warning about spreadsheet choices, the practice screen, guidance in the lessons and answers, the glossary and the payroll assistant’s onboarding instructions. The assistant now directs approvers to Home, Inbox, My approvals. Its restrictions on actions and access were preserved. Revised existing Vietnamese text and added Vietnamese for four labels in the real spreadsheet screens.

## What opened in Chrome

| State | Result |
|---|---|
| Regular pay setup without a spreadsheet connection | The demo copy offered Calculate payslips. The spreadsheet step did not appear. |
| A test pay setup with one item connected to a spreadsheet | Used a test-only setup and a locally generated two-column file with one invented employee code. Review pay data opened. Coverage appeared before choosing the file. |
| After choosing the file | Coverage showed one matching pay item out of one, from two column headings. The new explanation appeared on the note above Coverage. Both cards opened with examples in English and Vietnamese. |
| English desktop and Vietnamese phone | In English at 1,440 px, the cards stayed inside the page. At 390 px both Vietnamese cards ran from 12 to 378 px. |
| Guide off | After choosing the file, the note remained on the screen while the entire page had zero markers. |

The test did not calculate or submit a live pay run, send data to an AI provider, or approve a lasting record change. The difference between regular and monthly workbooks was checked in the server code. The monthly decision and its approval process were not carried out in Chrome. The Vietnamese Coverage sentence mixes English and Vietnamese in the product outside the help card.

## Checks and release

The translation ledger recorded 43 changes. The queue after combining the settings update stood at 708 rows. All 173 field cards passed the text check with 15 warnings. The Run payroll jargon check found no unexplained term. The source check had 11 earlier findings, one fewer after tracing the pay period on the Runs board to the method that builds the card. All seven Learn suites passed. Four PayAI suites passed, and the fifth retained its earlier arrival-check failure. The Vietnamese overwrite check covered 364 live values.

Commit `815c15802` shipped in `pbrel-20261206-124802-98586`. The release included the Settings work that had landed during testing. Eight modules upgraded on all five databases with zero errors. Learn 19.0.20.13.8, the pay run wizard 19.0.1.49.2, Payroll templates 19.0.1.7.1 and the payroll assistant 19.0.3.14.4 were verified. All installed custom-module versions matched the release in payobook, payobook_template, p0clone, rize and sudima. All 216 deployed custom modules matched the released files.

On the live demo, the pay scheme, run name and both date cards opened with examples. The other four sites received release and version checks. The matching spreadsheet setup was exercised only on the isolated copy. The browser walk did not cover every review state, keyboard-focus colour or the approval of a lasting change. No independent native speaker has reviewed the translations.

## Wording samples

### Three strongest examples

#### Coverage

**English**

> This tells you whether your spreadsheet has all the columns the system needs. It does not count people. It counts pay items.

Some pay items get their figure from your spreadsheet each month, for example overtime hours or a bonus. Payobook calls each of these a component. The system reads the headings at the top of your spreadsheet and looks for a column for each one. Coverage shows how many it found. Each one it found has a tick. Each one it could not find is listed with a warning sign.

A component with no column is not left empty. The system uses its fallback value, which is the standard figure that was set up for that component.

> Your December pay rules expect 12 items from a spreadsheet. The file has matching headings for 9. Coverage shows 9 of 12 and lists the 3 missing items. One is Night shift hours. If people worked nights, add their hours under a matching heading and load the file again.

> Thinking Coverage is about people. It is about columns. People in your file who cannot be matched to an employee are shown later, under Need review. Also watch for the line "No employee code, name or email column was recognised". It means the system cannot tell which row belongs to which person.

> The screen reads the column headings in your file. For each pay item that takes its figures from a spreadsheet, it looks for a matching heading. A match adds one to the first number, whether the file covers five people or 500.

> If a heading is missing, check which amount the pay rules use in its place. To supply the figures from your file, add the column with a recognised heading and load the file again.

**Tiếng Việt**

> Phần này cho bạn biết bảng tính của bạn đã có đủ các cột mà hệ thống cần hay chưa. Nó không đếm người. Nó đếm các khoản lương.

Một số khoản lương lấy số liệu từ bảng tính của bạn mỗi tháng, ví dụ số giờ làm thêm hoặc tiền thưởng. Payobook gọi mỗi khoản như vậy là một thành phần. Hệ thống đọc các tiêu đề ở đầu bảng tính và tìm một cột cho từng thành phần. Mức bao phủ cho biết nó tìm được bao nhiêu. Thành phần nào tìm thấy thì có dấu tích. Thành phần nào không tìm thấy thì được liệt kê kèm dấu cảnh báo.

Thành phần không có cột sẽ không bị bỏ trống. Hệ thống dùng giá trị dự phòng của nó, tức là con số chuẩn đã được cài sẵn cho thành phần đó.

> Quy tắc lương tháng 12 cần 12 khoản lấy từ bảng tính. Tệp có tiêu đề phù hợp cho 9 khoản. Mục Mức bao phủ hiện 9 trên 12 và liệt kê 3 khoản còn thiếu, trong đó có số giờ làm ca đêm. Nếu có người làm đêm, bạn thêm số giờ vào cột có tiêu đề phù hợp rồi tải lại tệp.

> Tưởng rằng Mức bao phủ nói về con người. Nó nói về các cột. Những người trong tệp không khớp được với nhân viên nào sẽ hiện ra sau, ở phần Cần xem xét. Cũng hãy để ý dòng báo rằng không nhận ra cột mã nhân viên, tên hoặc email. Dòng đó nghĩa là hệ thống không biết hàng nào thuộc về ai.

> Màn hình đọc tiêu đề cột trong tệp. Với mỗi khoản lương cần lấy số liệu từ bảng tính, hệ thống tìm một tiêu đề phù hợp. Mỗi lần tìm được thì số đầu tiên tăng một, dù tệp có 5 hay 500 người.

> Nếu thiếu tiêu đề, bạn kiểm tra xem quy tắc lương sẽ dùng giá trị nào thay thế. Muốn dùng số liệu trong tệp, bạn thêm cột với tiêu đề mà hệ thống nhận diện được rồi tải lại tệp.

#### Compute now. Choose what to keep afterwards.

**English**

> Use this month’s spreadsheet to work out this month’s payslips. You can check the results before deciding whether to keep a change for later. After calculating pay, open Review input changes to compare the file with the saved records.

> An usually receives a 500,000 ₫ allowance. His regular spreadsheet gives him 700,000 ₫ for December. His December payslip can use 700,000 ₫. If that increase is only for December, choose This payroll only for that change in the review.

> A monthly payroll workbook has different rules. It supplies values for this month. To make a lasting change to employee, contract or bank details, use Employee & contract records. A manager named in the file can still update who the employee reports to.

> After pay is calculated, the review shows which values in the file correspond to fields on saved records. On a regular spreadsheet, a person who can run payroll can select an eligible change to keep for future payrolls. It may need approval.

> Choosing to keep a change for future payrolls concerns the saved record. The payslips already calculated for this run keep their figures.

**Tiếng Việt**

> Bạn dùng bảng tính tháng này để tính phiếu lương tháng này. Bạn có thể kiểm tra kết quả rồi mới quyết định có giữ thay đổi cho kỳ sau hay không. Sau khi tính lương, bạn mở Xem lại thay đổi từ tệp để đối chiếu bảng tính với hồ sơ đã lưu.

> An thường nhận 500.000 ₫ phụ cấp. Bảng tính thông thường ghi 700.000 ₫ cho tháng 12, nên phiếu lương tháng 12 của An có thể dùng 700.000 ₫. Nếu khoản tăng chỉ áp dụng trong tháng 12, khi xem lại bạn chọn Chỉ dùng cho đợt lương này cho riêng thay đổi đó.

> Tệp lương tháng theo mẫu có quy tắc riêng. Tệp cung cấp số liệu cho tháng đang tính. Muốn thay đổi lâu dài thông tin nhân viên, hợp đồng hoặc ngân hàng, bạn cập nhật hồ sơ nhân viên và hợp đồng. Riêng thông tin quản lý trong tệp vẫn có thể cập nhật người mà nhân viên báo cáo trực tiếp.

> Sau khi tính lương, màn hình xem lại cho biết số liệu nào trong tệp tương ứng với từng mục trên hồ sơ đã lưu. Với bảng tính thông thường, người có quyền chạy lương có thể chọn giữ lại một thay đổi đủ điều kiện cho các đợt lương sau. Thay đổi đó có thể cần được duyệt.

> Lựa chọn giữ lại cho kỳ sau áp dụng cho hồ sơ đã lưu. Các phiếu lương đã tính trong đợt này vẫn giữ số liệu đã tính.

#### To

**English**

> The last day you are paying staff for. For a whole calendar month this is the last day of the month.

This date also tells the system which month the pay run belongs to. That is how it knows to show it under December and not November.

> You are paying December. To is 31 December 2026. If your company counts from the 26th to the 25th, To is 25 December 2026, and the pay run still counts as December.

> Do not leave last month's date here. The pay run would then be shown under the wrong month, and people looking for December's pay would not find it.

> Moving the last day can change who belongs on the run. The Runs board also uses that date to group runs by month. A run ending on 2 January appears under January.

**Tiếng Việt**

> Ngày cuối cùng mà bạn trả lương cho nhân viên. Với trọn một tháng dương lịch, đây là ngày cuối cùng của tháng.

Ngày này còn cho hệ thống biết đợt lương thuộc về tháng nào. Nhờ vậy hệ thống biết phải xếp nó vào tháng 12 chứ không phải tháng 11.

> Bạn đang trả lương tháng 12. Đến là ngày 31/12/2026. Nếu công ty bạn tính từ ngày 26 đến ngày 25, Đến là ngày 25/12/2026, và đợt lương vẫn được tính là tháng 12.

> Đừng để nguyên ngày của tháng trước ở đây. Khi đó đợt lương sẽ bị xếp vào sai tháng, và những ai tìm lương tháng 12 sẽ không thấy nó.

> Dời ngày cuối kỳ có thể làm thay đổi danh sách người thuộc đợt lương. Bảng Các đợt lương cũng dùng ngày này để xếp đợt lương theo tháng. Đợt kết thúc ngày 2/1 sẽ nằm trong tháng 1.

### Three that could be more specific

#### Batch name

**English**

> This is the name of the pay run. People will see this name on the Pay runs board, and the person who checks payroll will see it too.

The system writes a name for you, using the group of staff and the month. You can change it if you want.

> The system writes "Vietnam office staff · December 2026". This month you are also paying a bonus separately. For that second pay run, change the name to "Vietnam office staff · December 2026 bonus", so nobody mixes the two up.

> The name is only a label. Changing it does not change anyone's pay.

> Changing the name changes what people see on the run’s card. Renaming a run leaves the amounts on its payslips as they were.

**Tiếng Việt**

> Đây là tên của đợt lương. Mọi người sẽ thấy tên này trên bảng Các đợt lương, và người kiểm tra lương cũng sẽ thấy nó.

Hệ thống viết sẵn một cái tên cho bạn, dựa trên nhóm nhân viên và tháng. Bạn có thể đổi nếu muốn.

> Hệ thống viết "Nhân viên văn phòng Việt Nam · Tháng 12 năm 2026". Tháng này bạn còn trả một khoản thưởng riêng. Với đợt lương thứ hai đó, hãy đổi tên thành "Nhân viên văn phòng Việt Nam · Thưởng tháng 12 năm 2026", để không ai nhầm hai đợt với nhau.

> Tên chỉ là một cái nhãn. Đổi tên không làm thay đổi lương của ai cả.

> Đổi tên sẽ đổi dòng tên trên thẻ đợt lương. Các số tiền trên phiếu lương vẫn giữ nguyên khi bạn đổi tên.

#### From

**English**

> The first day you are paying staff for. Most companies pay for a whole calendar month, so this is the 1st of the month.

Some companies count the month differently, for example from the 26th of one month to the 25th of the next. Then this is the 26th. The system fills it in for you.

> You are paying December. From is 1 December 2026. If your company counts from the 26th, From is 26 November 2026.

> Check this date before the pay is worked out, because you cannot change it afterwards. If the date is wrong, staff are paid for the wrong days. For example, a person who started in the middle of the month could be paid for days before they joined.

> If you move the first day, check the people listed for the new period. Someone who left before the new start date may no longer belong on the run.

**Tiếng Việt**

> Ngày đầu tiên mà bạn trả lương cho nhân viên. Hầu hết các công ty trả lương theo trọn một tháng dương lịch, nên đây là ngày mùng 1 của tháng.

Một số công ty tính tháng theo cách khác, ví dụ từ ngày 26 tháng này đến ngày 25 tháng sau. Khi đó, đây là ngày 26. Hệ thống điền sẵn cho bạn.

> Bạn đang trả lương tháng 12. Từ là ngày 1/12/2026. Nếu công ty bạn tính từ ngày 26, Từ là ngày 26/11/2026.

> Hãy kiểm tra ngày này trước khi tính lương, vì sau đó bạn không đổi được nữa. Nếu ngày bị sai, nhân viên sẽ được trả lương cho sai ngày. Ví dụ, một người bắt đầu đi làm giữa tháng có thể được trả cả những ngày trước khi họ vào làm.

> Nếu dời ngày đầu kỳ, bạn kiểm tra danh sách người của kỳ mới. Một người đã nghỉ trước ngày bắt đầu mới có thể không còn thuộc đợt lương này.

#### Payroll scheme

**English**

> First choose which group of staff you want to pay. In Payobook each group is called a payroll scheme.

A scheme holds the rules for that group: who is in it, how their pay is worked out, and what money they are paid in (for example đồng or dollars). When you choose a scheme, the system makes payslips for the people in that group only. If your company has just one scheme, it is chosen for you.

> Your company has two schemes. "Vietnam office staff" are paid in đồng. "Singapore sales" are paid in Singapore dollars. To pay the Vietnam office for December, choose Vietnam office staff. Afterwards, do the same again for Singapore sales.

> Check you chose the right group before you go on. After the pay has been worked out, you cannot change the scheme. You would have to start a new pay run.

> Before calculating pay, choose another set of rules if you picked the wrong one. Check the names in scope and the currency again. For an Extra run, choose the people again after changing the rules.

**Tiếng Việt**

> Trước tiên, hãy chọn nhóm nhân viên bạn muốn trả lương. Trong Payobook, mỗi nhóm được gọi là một chương trình lương.

Một chương trình lương chứa các quy tắc cho nhóm đó: ai thuộc nhóm, lương của họ được tính thế nào, và họ được trả bằng loại tiền nào (ví dụ đồng hay đô la). Khi bạn chọn một chương trình lương, hệ thống chỉ tạo phiếu lương cho những người trong nhóm đó. Nếu công ty bạn chỉ có một chương trình lương, hệ thống chọn sẵn cho bạn.

> Công ty bạn có hai chương trình lương. "Nhân viên văn phòng Việt Nam" được trả bằng đồng. "Kinh doanh Singapore" được trả bằng đô la Singapore. Để trả lương tháng 12 cho văn phòng Việt Nam, hãy chọn Nhân viên văn phòng Việt Nam. Sau đó, làm lại như vậy cho Kinh doanh Singapore.

> Hãy kiểm tra bạn đã chọn đúng nhóm trước khi đi tiếp. Sau khi lương đã được tính, bạn không đổi được chương trình lương nữa. Bạn sẽ phải bắt đầu một đợt lương mới.

> Trước khi tính lương, nếu đã chọn nhầm thì bạn chọn lại bộ quy tắc. Kiểm tra lại danh sách người và loại tiền. Với đợt lương thêm, bạn cần chọn lại người sau khi đổi bộ quy tắc.
