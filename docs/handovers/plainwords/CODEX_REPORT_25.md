# Workforce Today · batch 25

Today now explains which employees appear on the board, what each attendance count includes and when Team pulse can show a rating. Late can include someone who has already checked out. The five lesson steps each have an example in English and Vietnamese.

| Private clone check | Result |
|---|---|
| Workforce → Today, English at 1,440 pixels | All ten cards and their tabs opened. The board showed 24 people on 2 November. Pressing Late filtered the list and pressing it again cleared the filter. Switching from Board to Map and back restored the list. |
| Today, Vietnamese at 390 pixels | The attendance cards and controls opened. Team pulse was absent with insufficient ratings. Six temporary ratings made the tenth card available and the screen showed 4 out of 5. The six test entries were removed. |
| Learn | Walked five steps with examples and answered the quiz in each language. |

Some header controls extended beyond the visible area on the phone. The help card fitted between 12 and 378 pixels. We did not measure contrast, test with Guide switched off or obtain an independent Vietnamese review. We did not change live attendance or approve requests.

All 246 cards passed the field check with 12 warnings. The source check passed for 24 guides. The wording check found no unexplained terms in the batch. Seven Learn suites and four PayAI suites passed. The other PayAI suite repeated its existing arrival-check failure with 67 passes and one failure. We reviewed 95 bilingual entries. The wider translation review queue held 464. The translation guard found no overwritten entries.

## Release

[Released version](https://github.com/biztinct/gitlocal/commit/5d79146b378b7745dd1629e4c77f745e6acb71f2) finished on 8 December at 7:37 am Sydney time. Today 19.0.1.6.1 and Learn 19.0.20.13.31 passed on payobook, payobook_template, p0clone, rize and sudima. All 216 deployed custom module trees matched. Installed versions matched on all five databases. The three public login pages returned HTTP 200. Browser testing used the private clone.

## Three strongest passages

**Late**

> Late overlaps the other counts. Adding it to On shift can count the same person twice.

> Mục Trễ có thể trùng với các nhóm khác. Nếu cộng Trễ với Theo ca thì một người có thể được tính hai lần.

**on the board**

> The board includes published or completed shifts, attendance and approved leave for the chosen day. It counts each active employee once within the selected department.

> Bảng dùng ca đã công bố hoặc đã hoàn tất, bản chấm công và đơn nghỉ đã duyệt trong ngày đang xem. Trong phòng ban đã chọn, mỗi nhân viên đang làm việc chỉ được tính một lần.

**Team pulse**

> The seven-day period is counted from today. Choosing an earlier attendance date does not turn it into a rating for that day.

> Khoảng bảy ngày được tính từ hôm nay. Chọn một ngày chấm công trước đó không biến điểm trung bình thành điểm riêng của ngày đó.

## Three passages to revisit

**Board**

> Choosing Board returns to the list from the map. The same attendance records remain available when you change views.

> Chọn Bảng sẽ đưa bạn từ bản đồ về danh sách. Khi chuyển cách xem, bạn vẫn đang xem cùng các bản chấm công.

**Map**

> Lan is reading the attendance list when a colleague asks about the driver map. She opens Map, then selects Board to continue checking the list.

> Lan đang xem danh sách chấm công thì đồng nghiệp hỏi về bản đồ tài xế. Lan mở Bản đồ rồi chọn Bảng để tiếp tục kiểm tra danh sách.

**Updated**

> When the board loads successfully, the server sends the time along with the counts.

> Khi bảng tải thành công, hệ thống trả về thời điểm cập nhật cùng với số liệu.
