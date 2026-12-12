# Inputs · batch 24

Inputs now explains what Lines, Matched, Errors and Status count. Two rows can belong to the same employee. A batch can finish while individual rows still have errors. The revised lesson explains that loading a file saves a batch for review, and that the final action may request approval. The answer about the import counts includes an example in both languages.

| Clone check | Result |
|---|---|
| Inputs, populated demo batches, English at 1,440 pixels | All four column cards and their tabs opened. Opening a batch row still showed its detail page. |
| Vietnamese at 390 pixels | Status, Lines and Errors appeared on the table. This width hides Matched. The Guide opened all four cards with their examples and tabs, including Matched. The page fitted the width. |
| Lesson and ready-made answer | Walked all eight steps in each language. All eight showed examples, the quiz gave feedback, and asking about the counts returned the worked example. |

We checked the code for matching, skipping and processing rows. We did not import a payroll file, process a batch, approve a request, change any employee pay, measure text contrast or obtain an independent Vietnamese review.

The source check passed for 23 guides. All 236 field cards passed with 12 warnings. The scoped wording check found no unexplained terms. Seven Learn suites and four PayAI suites passed. The other PayAI suite repeated its existing arrival-check failure with 67 passes and one failure. The translation check found no overwritten wording. The release includes 80 bilingual entries reviewed across the cards, lesson and answer; 464 entries remain in the wider review queue.

## Release

[Released version](https://github.com/biztinct/gitlocal/commit/fb61516ed396b914f2707681e926681b482b7a87) passed on 8 December at 7:24 am Sydney time. Inputs 19.0.1.7.3 and Learn 19.0.20.13.30 were installed on payobook, payobook_template, p0clone, rize and sudima. All 216 deployed custom module trees matched the release. Installed custom module versions matched on all five. The three public login pages returned HTTP 200. Browser testing used the private clone.

## Three strongest passages

**Lines**

> Compare Lines with Matched and Errors. If there are 48 rows and 45 matched, open the batch to check the other three. A row marked for a new employee is outside Matched too.

> Bạn so sánh Dòng với Đã khớp và Lỗi. Nếu có 48 dòng và 45 dòng đã khớp, hãy mở đợt nhập để xem ba dòng còn lại. Dòng được đánh dấu dành cho nhân viên mới cũng không được tính vào Đã khớp.

**Matched**

> Check who each row belongs to before processing it. A load for this pay run only needs an existing employee. A load that saves to employee records can also create an employee, so check how the batch was set up before relying on the count.

> Trước khi xử lý, bạn kiểm tra từng dòng thuộc về ai. Nếu chỉ nạp số liệu cho đợt lương này thì nhân viên phải có sẵn trong hệ thống. Nếu đợt nhập được thiết lập để lưu vào hồ sơ thì hệ thống còn có thể tạo nhân viên mới. Hãy kiểm tra cách thiết lập đợt nhập trước khi dùng số liệu này.

**Status**

> Status tells you which stage this batch has reached. Loaded means its data has been read. Matched means the matching step has run. Validated means the checks have run. Look at Errors as well: a checked batch can still contain rows that need attention.
>
> When the batch reaches Done, open it to see the results for the people in it. Some rows can have errors even after processing finishes.

> Trạng thái cho biết đợt nhập đã đến bước nào. Đã tải nghĩa là dữ liệu đã được đọc. Đã khớp nghĩa là hệ thống đã chạy bước đối chiếu nhân viên. Đã kiểm tra nghĩa là hệ thống đã chạy các bước kiểm tra. Bạn xem thêm cột Lỗi vì đợt nhập đã kiểm tra vẫn có thể có dòng cần xử lý.
>
> Khi đợt nhập hiển thị Hoàn tất, bạn mở đợt nhập để xem kết quả của từng người. Một số dòng vẫn có thể có lỗi sau khi quá trình xử lý kết thúc.

## Three passages with room for more detail

**Errors**

> Errors counts rows marked with an error in this batch. If one row has several problems, it still counts as one row.

> Lỗi là số dòng được đánh dấu có lỗi trong đợt nhập. Nếu một dòng có nhiều vấn đề thì dòng đó vẫn chỉ được tính một lần.

**Status**

> Open the batch to check the results for individual people. If the stage changes to Done, check Errors again before relying on the figures.

> Bạn mở đợt nhập để xem kết quả của từng người. Khi trạng thái chuyển sang Hoàn tất, hãy xem lại cột Lỗi trước khi sử dụng số liệu.

**Matched**

> Matched counts each row linked to an existing employee. Rows marked for a new employee are counted separately, even when they have a name.

> Đã khớp đếm từng dòng đã liên kết với nhân viên hiện có. Dòng dành cho nhân viên mới được tính riêng, kể cả khi đã có tên.
