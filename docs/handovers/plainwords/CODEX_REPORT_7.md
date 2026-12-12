# Batch 7 · People · Documents and Timeline

In People, open an employee and choose Documents. The Guide explains which files the total counts, how to prepare an upload and what Verify records. In Timeline, Load more explains how to see earlier entries. All 15 new cards have English and Vietnamese examples. The employee panel now has 31 cards. The other tabs and several details within these tabs still need help.

## Where the cards appeared

| Place | When it appeared | Chrome result on the test copy |
|---|---|---|
| Documents and Timeline tabs | Employee panel open | Both opened with an example even when a number appeared beside the tab name. |
| Uploaded documents, expiry required, choose files | Documents open, with at least one category requiring an expiry date | All three opened. The empty employee showed zero uploaded documents. |
| Issue date, Expiry date, Remove, Upload and Cancel | Chose a sample file | All five opened before upload. Cancel closed the selection. |
| View, Verify and Unverify | A sample PDF was already saved | Opened View and Verify. Pressed Verify on the example, opened Unverify, then removed the verification. |
| Existing ID and licence files | The employee had earlier files saved directly on the record | The card opened and the links were present. Their addresses request a download. |
| Load more | The employee had 103 history entries | Opened the card and pressed Load more. The final three entries loaded and the button disappeared. The empty employee showed the empty history message. |

Used the synthetic employees “AAA Plainwords document example” and “AAA Plainwords empty example”. All 15 cards opened on hover on the English desktop at 1,440 pixels and by tapping the help marker on the Vietnamese phone at 390 pixels. Both sizes had no horizontal page overflow. The Vietnamese file-count card stayed between 12 and 378 pixels. With Guide off, the saved document was present and the screen had zero markers. Chrome reported one existing app-icon size warning.

Four small labels in the screen markup let the Guide distinguish the two tabs and the two verification states. Matching the visible text alone had missed the numbered tabs. Eight new Vietnamese interface strings accompany the help. The translation ledger recorded 88 rows. The remaining translation queue stood at 707 rows. No lesson or ready-made answer changed.

## Checks and limits

All 188 field cards passed the wording check, with 14 warnings. The source check kept its same 11 earlier findings. Both flagged uses of “scheme” in the People material had an explanation. All seven Learn suites passed. Four PayAI suites passed and the existing arrival test in the fifth still failed. Content generation, repeat generation and both translation-tool checks passed. The Vietnamese overwrite check sampled 205 live values and found no reworded match in the three modules.

The phone still showed some English product wording outside the cards, including the size limit and the links for the older ID and licence files. No live employee file was uploaded, downloaded, verified or removed. The time limits, file-size limits and permission rules were read in the source. Browser testing did not exercise each of those limits, every permission or every label on these tabs. There has been no independent native-speaker review.

## Release

Commit `b19ff09d0` shipped in `pbrel-20261206-132310-16392`. People 19.0.1.3.10, the employee document panel 19.0.1.6.7 and Learn 19.0.20.13.10 were installed on payobook, payobook_template, p0clone, rize and sudima. All five upgrades recorded zero errors. All installed custom-module versions matched, and all 216 deployed custom modules matched the released files. On the live demo, both tab cards, the file count, file selection and expiry requirement opened with English examples. The two-language, populated-document and long-history tests ran on the isolated copy.

## Three strongest examples

### uploaded documents

**English**

> This is the number of files uploaded into this employee’s document categories. It counts the files already saved, including any that still need to be checked.

> An has two files under identity documents and one under qualifications. The total is three even if several other categories are empty.

> Older ID and licence files have their own links below the categories. Those links are separate from this count.

> The panel counts the uploaded document records for the person whose name is on the open panel.

> Selecting a file on your computer leaves this total as it is. The total changes after the upload succeeds.

**Tiếng Việt**

> Đây là số tệp đã tải lên các nhóm giấy tờ của nhân viên này. Con số tính những tệp đã lưu, kể cả tệp chưa được kiểm tra.

> An có hai tệp giấy tờ tùy thân và một tệp văn bằng. Tổng là ba tệp dù các nhóm khác đang trống.

> Tệp giấy tờ tùy thân và giấy phép lái xe lưu theo cách cũ có liên kết riêng bên dưới. Chúng không nằm trong tổng này.

> Bảng đếm các hồ sơ tệp đã tải lên cho đúng người có tên trên bảng đang mở.

> Khi chỉ mới chọn tệp trên máy, tổng số vẫn giữ nguyên. Tổng sẽ đổi sau khi tải lên thành công.

### Remove

**English**

> Take this file out of the selection you are preparing. Use it if you picked the wrong scan or included the same paper twice.

> You select a licence and an unrelated receipt. Press Remove beside the receipt and keep the licence in the selection.

> Check the name on the same row as the button. Files already stored in the employee’s record are separate from this list.

> The button removes the selected row and its dates from the pending upload.

> If you remove the wrong file, choose it again and check its dates before uploading.

**Tiếng Việt**

> Bạn bỏ tệp này khỏi danh sách đang chuẩn bị tải lên. Dùng nút này nếu chọn nhầm bản quét hoặc chọn cùng một giấy tờ hai lần.

> Bạn chọn một giấy phép cùng một biên lai không liên quan. Hãy bấm bỏ ở dòng biên lai để giữ lại giấy phép trong danh sách.

> Bạn kiểm tra tên tệp trên cùng dòng với nút. Những tệp đã lưu trong hồ sơ nhân viên nằm riêng với danh sách đang chọn.

> Nút này bỏ dòng đã chọn cùng các ngày trên dòng khỏi danh sách chờ tải lên.

> Nếu bỏ nhầm tệp, bạn chọn lại tệp đó và kiểm tra ngày trước khi tải lên.

### Load more

**English**

> Show the next entries in this employee’s history. The list starts with the most recent dated entries, so use this button when you want to look further back.

> The panel has shown 100 of 125 entries. Press Load more to bring the remaining 25 into the list.

> Loading more history is a reading action. It leaves the employee’s records as they were.

> The panel asks for the next group after the entries it already shows. One group can contain up to 100 entries.

> After the last entries have loaded, the button disappears.

**Tiếng Việt**

> Bạn xem tiếp các mục trong lịch sử của nhân viên này. Những mục có ngày gần nhất nằm đầu danh sách. Bạn bấm nút này khi muốn xem xa hơn về trước.

> Bảng đang hiện 100 trong 125 mục. Bạn bấm Tải thêm để xem 25 mục còn lại.

> Tải thêm là thao tác để xem lịch sử. Hồ sơ nhân viên vẫn giữ nguyên.

> Bảng lấy nhóm tiếp theo sau các mục đang hiển thị. Mỗi nhóm có tối đa 100 mục.

> Khi đã tải hết các mục cuối cùng, nút sẽ biến mất.

## Three that could be more specific

### Documents

**English**

> Open the files kept for this employee. They are grouped by what they are for, so you can find the right place to put a new file or check one already there.

> Lan gives you a new licence. Open her employee panel, choose Documents and find the category for that licence before choosing the file.

> An empty category gives you somewhere to upload a file. It does not tell you that the employee owes the company a document.

> The tab lists the documents stored against the employee you opened. It also shows separate links to older ID and licence files when they are available to you.

> After you upload a file successfully, look for its name under the category you chose.

**Tiếng Việt**

> Bạn mở các tệp đã lưu cho nhân viên này. Các tệp được xếp theo mục đích để bạn dễ tìm đúng chỗ thêm tệp hoặc kiểm tra giấy tờ đã có.

> Lan nộp giấy phép mới. Bạn mở bảng thông tin của Lan, chọn mục giấy tờ và tìm đúng nhóm giấy phép trước khi chọn tệp.

> Nhóm đang trống là nơi bạn có thể tải tệp lên. Chỉ nhìn nhóm trống thì chưa thể kết luận nhân viên còn thiếu giấy tờ.

> Thẻ liệt kê giấy tờ đã lưu trong hồ sơ người đang xem. Nếu bạn có quyền xem giấy tờ tùy thân hoặc giấy phép lái xe đã lưu theo cách cũ, các tệp đó có liên kết riêng.

> Khi tải tệp lên thành công, bạn tìm tên tệp trong nhóm đã chọn.

### View

**English**

> Open the saved file on this document’s row in a separate browser tab. Check the employee and file name before you open it.

> Two certificates are on Lan’s record. Press View on the newer certificate to read that specific file.

> Opening the file and marking it verified are separate actions. You can read the file first and then return to decide whether to verify it.

> The link belongs to the attachment saved for the document on this row.

> Opening a file leaves its name, dates and verification status as they were.

**Tiếng Việt**

> Bạn mở tệp đã lưu trên dòng giấy tờ này trong một thẻ trình duyệt riêng. Hãy kiểm tra tên nhân viên và tên tệp trước khi mở.

> Hồ sơ Lan có hai chứng chỉ. Bạn bấm Xem trên dòng chứng chỉ mới hơn để mở đúng tệp đó.

> Mở tệp và xác nhận đã kiểm tra là hai thao tác riêng. Bạn có thể xem tệp trước rồi quay lại quyết định có xác nhận hay không.

> Liên kết mở tệp đính kèm đã lưu cho giấy tờ trên dòng này.

> Mở tệp để xem không làm thay đổi tên, ngày hoặc trạng thái xác nhận của giấy tờ.

### Cancel

**English**

> Close the list of files you were preparing to upload. Use Cancel if you have chosen the wrong employee or category and want to start again.

> You picked a licence while looking at An’s record, then realised it belongs to Lan. Cancel this selection and open Lan’s record before choosing it again.

> Cancel applies to the pending files and dates in this selection. Your original files stay on your computer.

> This button closes the pending upload form before files are saved.

> To add any of those files later, select them again under the correct category.

**Tiếng Việt**

> Bạn đóng danh sách tệp đang chuẩn bị tải lên. Dùng Hủy nếu chọn nhầm nhân viên hoặc nhóm giấy tờ và muốn chọn lại.

> Bạn chọn giấy phép khi đang xem hồ sơ An rồi nhận ra giấy đó thuộc về Lan. Hãy hủy lượt chọn, mở hồ sơ Lan rồi chọn lại tệp.

> Hủy áp dụng cho các tệp và ngày đang chờ trong lượt chọn này. Tệp gốc vẫn ở trên máy của bạn.

> Nút này đóng biểu mẫu chờ tải lên trước khi lưu các tệp.

> Muốn thêm tệp sau đó, bạn chọn lại tệp trong đúng nhóm giấy tờ.
