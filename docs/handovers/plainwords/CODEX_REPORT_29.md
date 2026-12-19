# Time clocks · batch 29

Five existing cards now explain which punches need attention and what happens if someone asks for a correction. Two new cards cover Recent punches and How punches become days. Opening Time clocks from its direct link used to show help for the neighbouring Time tabs. The clone reproduced the problem. Reopening the same link showed all seven correct cards after the fix.

| Private clone check | Result |
|---|---|
| English desktop, 1,440 pixels | All seven headings opened their own cards. All three tabs on every card displayed their English text. |
| Vietnamese phone, 390 pixels | All seven cards and three tabs per card displayed Vietnamese. The Recent punches card fitted between 12 and 378 pixels. The page had no horizontal overflow. The lowest measured text contrast on that card was 5.90 to 1. |
| Guide switched off | Seven original headings remained, with zero help markers. The recent punch count changed from 229 for the week to zero for today and back to 229 for the week. |
| Guide restored | The clone returned to English and all seven help markers reappeared. |

We did not match an employee, change a machine, save company settings, re-pair punches or send a correction. We did not check a manager without settings access or the screen before a company has added its first machine. The Vietnamese wording has not had an independent review.

The content checks passed for 278 fields and 26 guides, with 13 existing wording warnings. The translation review recorded 37 entries. Seven Learn suites and four PayAI suites passed. One PayAI suite repeated its existing arrival-check failure.

## Release

Tested on the private clone and recorded for release. Live verification is pending.

## Three strongest passages

**Punches on hold**

> The list groups held punches by employee, work day and reason. A row can cover several punches. The heading counts the groups returned, up to 200, across the companies you can see.

> Danh sách nhóm các lượt chấm bị giữ theo nhân viên, ngày làm việc và lý do. Một dòng có thể gồm nhiều lượt chấm. Số ở đầu mục đếm các nhóm được hiển thị, tối đa 200 nhóm trong các công ty bạn được xem.

**Numbers that match nobody**

> Check the number against the employee’s record before assigning it. Assigning it links the unmatched punches for that number in the employee’s company and tries to put them into attendance days.

> Trước khi gán mã, bạn đối chiếu mã đó với hồ sơ nhân viên. Khi gán, hệ thống liên kết các lượt chấm chưa khớp của mã đó trong công ty của nhân viên rồi thử ghép chúng thành các ngày công.

**Recent punches**

> Mai says she tapped in this morning. Lan chooses today and the entrance machine, then looks for the time and number that Mai used.

> Mai cho biết đã chấm vào sáng nay. Lan chọn hôm nay và máy ở lối vào rồi tìm giờ và mã mà Mai đã dùng.

## Three passages worth another review

**Attention**

> The attendance checks run every fifteen minutes. This list brings together the open alerts for the companies you can view. Open the line for the machine or day you want to check.

> Hệ thống kiểm tra chấm công mười lăm phút một lần. Danh sách tập hợp những cảnh báo đang mở tại các công ty bạn được xem. Bạn mở dòng của máy hoặc ngày cần kiểm tra.

**Days missing a check-out**

> Confirm the employee’s actual finish time before asking for a correction. Check whether a correction is already on file for that person and date before starting another.

> Trước khi đề nghị điều chỉnh, bạn xác nhận giờ nhân viên thực sự kết thúc công việc. Kiểm tra xem người đó đã có yêu cầu điều chỉnh cho ngày đó hay chưa rồi mới lập yêu cầu mới.

**How punches become days**

> An attendance manager can save new settings. To apply a change to punches already paired for a week, the screen offers a separate action to pair the week again.

> Quản lý chấm công có thể lưu thiết lập mới. Nếu cần áp dụng thay đổi cho các lượt chấm đã ghép trong một tuần, màn hình có thao tác riêng để ghép lại tuần đó.
