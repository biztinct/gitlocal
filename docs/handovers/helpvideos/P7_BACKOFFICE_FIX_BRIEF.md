# HELPVIDEOS P7: back-office screen faults (round 7)

Branch `helpvideos` (HEAD 59f011484, already merged with origin/19.1). Product is Odoo 19 with custom `pb_*` modules.
An independent browser walk on 29 Dec 2026 confirmed the faults below on the practice copy. Fix them in the product code.

## Rules (binding)
- Do not commit, push or deploy. Do not start other agents.
- White-label: the word "Odoo" must never appear in anything a user can see or hear (labels, messages, translations). Technical identifiers stay as they are.
- User-facing wording is very easy English; Vietnamese and Indonesian strings must be natural, not word-for-word. Decisions already made, keep them: a pay run is "đợt lương" in Vietnamese ("kỳ lương" only for a pay period); the pay scheme has ONE Vietnamese name everywhere, use the one the Pay scheme menu/screen title already uses and replace the other two; status wording for a sent request is "Waiting for approval" everywhere; employee pages say "Your manager".
- Numbers, money and dates must follow the user's language (grouping, decimal mark, month and weekday names, 24-hour time for vi/id). Use the existing shared formatters in the code base; do not add new ad-hoc ones.
- Stored translations must not be overwritten by a module upgrade: only targeted, guarded post-migrations (same pattern as the ones already added in this branch). Bump the manifest version of every module you change (patch level) and name the migration folder to match.
- No personal paths, passwords or customer data in any file.
- You cannot reach the practice database or browser; I run upgrades, tests and recordings and will send failures back. Add or update offline tests where a fault can be tested offline.
- The help-video recordings assert exact on-screen text. If you change a string that a case in `tools/help-video/cases/office.*.js` (or any other case) checks or shows in a caption, update that case in the same change and list it in the report.
- Each item below must be fixed for every language and every tenant (no company names in code).

## Items
Each item gives the screen, what is shown, what is expected, how to reproduce and a likely file (a hint, verify it).

### B7-1 (should-fix)
- **url**: /bizapp/pb_workforce (Needs you panel) and /bizapp/action-951 (Home > Approval inbox)
- **width**: 1280
- **shown**: English, hoa. Every waiting leave request from the same person looks identical. Needs you panel cards all read 'Lan Nguyen / today / Sick leave · Lan Nguyen · Tue, Dec 29, 08:29 AM' (the name twice, and only the time it was sent). Approval inbox cards all read 'Sick leave · Lan Nguyen ... 1 day'. Neither shows which day the leave is for, so with four requests (3, 10, 17, 24 Mar 2027) the approver cannot tell which one the tick or cross will decide.
- **expected**: Each card should show the leave dates (for example '17 Mar 2027 · 1 day') and not repeat the person's name.
- **how_to_reproduce**: As lan send two or more sick-leave requests for different days; as hoa open Workforce > Time Off and look at the Needs you panel, then Home > 'All N approvals'.
- **likely_file**: pb_mission/static/src/js/pb_dock.js and the approval inbox card template (pb.approval.inbox)

### B7-2 (should-fix)
- **url**: /bizapp/action-pb_workforce (Nghỉ phép), right-hand panel "Chờ bạn xử lý", hoa, Vietnamese
- **width**: 1280
- **shown**: Each card's second line reads "Nghỉ ốm · Lan Nguyen · Tue, Dec 29, 07:26 AM" (and "... 08:34 AM"): English weekday and month, 12-hour time with AM. The name is printed twice (card title and second line). The line shows when the request was sent, not the leave dates, so three requests from one person look identical (three cards all reading "Nghỉ ốm · Lan Nguyen · Tue, Dec 29, 08:34 AM") and the user cannot tell which one the tick will approve.
- **expected**: Vietnamese date and 24-hour time (for example "Th 3, 29 thg 12, 07:26"), no repeated name, and the leave dates on the card (for example "Nghỉ ốm · 3 thg 3 2027 · 1 ngày") so cards can be told apart.
- **how_to_reproduce**: Sign in as hoa from /vi/web/login, open Nhân sự > Nghỉ phép with at least one sick leave request from Lan waiting, read the card in the right-hand panel.
- **likely_file**: pb_mission (dock card subtitle built from the approval request's stored title)

### B7-3 (should-fix)
- **url**: /vi/my/team/approvals/3471 (manager's approval page for an expense claim; minh has no back office, so this is where the approver sees the claim status), Vietnamese
- **width**: 1280
- **shown**: Status chip in English: "Waiting for a decision". Step names in English: "Their manager", "Finance approver". Footer line in English: "Your decision is recorded under your name." Money in two formats on one page: "Số tiền 250,000 VND" and "Tổng số tiền 250,000 VND" at the top, "Tổng cộng: 250.000 ₫" below. The employee's own page /vi/my/expenses/76 also shows "Đã gửi tới Minh Tran (Their manager).", "Đang ở chỗ Minh Tran (Their manager)" and the steps "Their manager" / "Finance approver" (its status itself is correct: "Đang chờ duyệt").
- **expected**: "Đang chờ quyết định" (or "Đang chờ duyệt"), "Quản lý trực tiếp", "Người duyệt tài chính", "Quyết định của bạn được ghi lại dưới tên bạn.", and "250.000 ₫" in both places.
- **how_to_reproduce**: As lan submit a claim at /vi/my/expenses/new (one receipt, 250000). As minh open /vi/my/team/approvals and click the claim.
- **likely_file**: pb_me_expense (approval route step names) and the shared approval page of the employee portal (status label and footer not translated, amount formatted with comma groups)

### B7-4 (minor)
- **url**: /vi/my/team/approvals (manager's approval list, minh), Vietnamese
- **width**: 1280
- **shown**: Two older leave rows read "Annual leave · Lan Nguyen" in English while a new one reads "Nghỉ phép năm · Lan Nguyen". The claim row shows "250,000 VND" (comma groups) and repeats the name: "Từ Lan Nguyen · 29 thg 12, 08:31 · Lan Nguyen".
- **expected**: Leave kind in the reader's language on every row, "250.000 ₫", name once. (The two English rows are practice requests dated 25 thg 12; they may have been stored in English when made.)
- **how_to_reproduce**: Sign in as minh from /vi/web/login and open /vi/my/team/approvals.

### B7-5 (should-fix)
- **url**: /bizapp/action-674 (Home)
- **width**: 1280
- **shown**: English, hoa. After a second pay run exists for the month (an Extra run for 1 person beside the regular run for 3 people) the 'December so far' card reads '4 of 3 payslips prepared', and 'December, step by step' reads '4 people have no bank account' although the company pays 3 people (it read 3 before the extra run).
- **expected**: A count that cannot exceed its total, for example '4 payslips prepared for 3 people', and people without a bank account counted once each (3).
- **how_to_reproduce**: As hoa: Payroll > Run payroll > Extra run, tick Lan Nguyen, Compute the extra payslips. Open Home.
- **likely_file**: pb.dashboard get_home_data (home dashboard model)

### B7-6 (should-fix)
- **url**: /bizapp/action-940 (Payroll > Run payroll)
- **width**: 390
- **shown**: English, phone width. The wizard card is wider than the screen and is cut at the right edge with no sideways scroll on the page (page width measures 390 of 390): the scheme box, the 'To' date ('31/12/202' cut), and 'Everybody this scheme pays, once a…' / 'Something on top of the normal mon…' run off the edge.
- **expected**: The wizard card should fit inside 390 px with From and To stacked or narrowed.
- **how_to_reproduce**: As hoa at 390x844 open Payroll > Pay runs and press Run payroll.
- **likely_file**: pb_payrun_wizard stylesheet (.pw-root)

### B7-7 (should-fix)
- **url**: /bizapp/action-940 (Lương > Chạy lương, Run payroll wizard step 1), hoa, Vietnamese
- **width**: 1280
- **shown**: Pressing "Tính toán phiếu lương" for a month that already has a regular run opens a dialog with an English title "Payroll already exists" and English buttons "Clean and Run" and "Cancel". The body is Vietnamese but calls the pay run "Bảng lương" and the pay scheme "chương trình trả lương": "Bảng lương Lương tháng Sunrise của tháng này đã tồn tại. Đó là Sunrise · Tháng 12 năm 2026. Bạn có muốn xóa nó và chạy lại bảng lương này không? Không có gì thuộc về chương trình trả lương khác được chạm vào."
- **expected**: Vietnamese title and buttons (for example "Đợt lương đã tồn tại", "Xóa và chạy lại", "Hủy"), body using "đợt lương" and "chế độ lương" in natural wording (for example "Đợt lương của Lương tháng Sunrise cho tháng này đã có: ... Bạn có muốn xóa và chạy lại không? Các chế độ lương khác không bị ảnh hưởng.").
- **how_to_reproduce**: With a draft regular December run present, open Chạy lương, leave "Thường kỳ" selected, press "Tính toán phiếu lương".
- **likely_file**: pb_payrun_wizard (dialog title/buttons not translated; pb_payrun_wizard/i18n/vi_VN.po line ~2297 for the body)

### B7-8 (should-fix)
- **url**: /bizapp/action-940 (Run payroll wizard step 1 "Chọn kỳ lương"), hoa, Vietnamese
- **width**: 1280
- **shown**: The pay scheme has three names on this one page: field label "Chương trình lương" (left card and again in the "PHẠM VI" card), "phương án lương" in the run-kind texts ("Mọi người do phương án lương này trả, mỗi tháng một lần", "Đợt lương thêm tính mọi khoản có trong phương án lương này ... hãy chọn một phương án lương chỉ gồm khoản thưởng đó"), and "chế độ lương" in the note ("... những người thuộc chế độ lương này").
- **expected**: One term everywhere: "Chế độ lương" / "chế độ lương" (S3 decision).
- **how_to_reproduce**: Open Lương > Chạy lương in Vietnamese and read step 1; select "Đợt lương thêm" to see the extra texts.
- **likely_file**: pb_payrun_wizard/i18n/vi_VN.po (msgids "Payroll scheme", "Everybody this scheme pays, once a month", "Regular — everybody this scheme pays...", extra-run notes)

### B7-9 (should-fix)
- **url**: /bizapp/action-940 (Run payroll wizard step 2 "Tính lương"), hoa, Vietnamese
- **width**: 1280
- **shown**: "Bảng lương tháng 12 2026 · tổng ròng ₫50.2M" (regular run) and "Đợt lương thêm — Lương tháng Sunrise — 29 Dec 2026 · tổng ròng ₫16.7M" (extra run): decimal point and English "M"; "tổng ròng" is not the word used elsewhere. Heading reads "Đã tính toán 3 của 3 phiếu lương".
- **expected**: "· thực nhận ₫50,2 triệu" (comma decimal, "triệu", same word "thực nhận" as the board). Heading "Đã tính 3 trên 3 phiếu lương" (or "3/3").
- **how_to_reproduce**: Run the wizard to step 2 (regular: confirm the already-exists dialog; or extra run with one person ticked).
- **likely_file**: pb_payrun_wizard/static/src/js/payrun_wizard.js line ~203 ((v / 1e6).toFixed(1) + "M"); pb_payrun_wizard/i18n/vi_VN.po ("· net total")

### B7-10 (should-fix)
- **url**: /bizapp/action-940 (Run payroll wizard, steps 1 and 3) and /bizapp/action-pb_pay_hub, hoa, Vietnamese
- **width**: 1280
- **shown**: English month names inside Vietnamese text: the default name of an extra run is "Đợt lương thêm — Lương tháng Sunrise — 29 Dec 2026" (the name then shows on the board card, in the reject dialog and in the rejected list); step 3 "Soát ngoại lệ" lists "Tuần 21 Dec chưa được gửi đi phê duyệt." three times, right under rows that correctly say "Tuần bắt đầu ngày 21 thg 12 chưa chốt".
- **expected**: "... — 29 thg 12 2026" and "Tuần 21 thg 12 chưa được gửi đi phê duyệt."
- **how_to_reproduce**: In Chạy lương choose "Đợt lương thêm" and read "Tên đợt"; then run a regular run through to step 3.
- **likely_file**: pb_payrun_wizard (dates formatted with an English strftime pattern on the server)

### B7-11 (should-fix)
- **url**: /bizapp/action-940 (Run payroll wizard step 3 "Soát ngoại lệ"), hoa, Vietnamese
- **width**: 1280
- **shown**: "3 tuần trong giai đoạn này chưa được phê duyệt. Quá trình chạy vẫn được tính toán - đây là một ghi chú, không phải một khối." The pay run is called "Quá trình chạy", the period "giai đoạn", and "không phải một khối" is a word-for-word rendering of "not a block" that makes no sense in Vietnamese. The closing button reads "Mở bảng lương".
- **expected**: For example "3 tuần trong kỳ lương này chưa được phê duyệt. Đợt lương vẫn được tính, đây chỉ là ghi chú, không chặn việc gửi." Button "Mở đợt lương".
- **how_to_reproduce**: Run a regular pay run in the wizard and press "Soát ngoại lệ" on step 2.
- **likely_file**: pb_payrun_wizard/i18n/vi_VN.po (and "Open Payroll" at line ~115)

### B7-12 (should-fix)
- **url**: /bizapp/action-pb_pay_hub (Lương > Các đợt lương), quick-look drawer opened by clicking a pay run name, hoa, Vietnamese
- **width**: 1280
- **shown**: Under "CHI TIẾT TIỀN LƯƠNG / THỰC NHẬN" the drawer shows "₫50,2 triệu" and directly under it the full figure "₫50,155,500 VND" with comma groups. On the same screen and on the open pay run the same figure is "₫50.155.500".
- **expected**: "₫50.155.500 VND" (dot groups), same as the open pay run screen.
- **how_to_reproduce**: Open Lương > Các đợt lương in Vietnamese, click the name of a pay run card, read the small figure under the large net pay amount.
- **likely_file**: pb_payruns/static/src/js/payruns.js (drawer full figure) or the server value it prints

### B7-13 (should-fix)
- **url**: /bizapp/pb_workforce (Workforce > Close, then the Fix button)
- **width**: 1280
- **shown**: English, hoa. Close week 53 flags 'Lan Nguyen · Mon 28 Dec · 8.0 scheduled, 0.0 actual · Missing punch' with a Fix button and says '1 open exception'. Pressing Fix opens Time > Exceptions filtered to Lan Nguyen, which says '0 open exceptions', 'All clear. Every day here has its clock times.' and the step strip says 'Exceptions: All fixed'. There is nothing to fix on the screen the button leads to.
- **expected**: Fix should land on the flagged day with a way to add the missing clock time, and the two screens should agree on whether the day has an open exception.
- **how_to_reproduce**: As hoa open Workforce > Close for 28 Dec – 3 Jan (before reviewing the row) and press Fix on the Lan Nguyen row.
- **likely_file**: pb_mission/static/src/xml/pb_close_lens.xml and pb_attendance_flow/static/src/xml/pb_attendance_flow.xml

### B7-14 (minor)
- **url**: /bizapp/action-pb_workforce (Chấm công > Ngoại lệ, reached with "Điều chỉnh" on the weekly close row), hoa, Vietnamese
- **width**: 1280
- **shown**: Weekly close lists Lan, Th 2 28 thg 12, "Thiếu giờ chấm công"; pressing "Điều chỉnh" opens Exceptions filtered to Lan, which says "Tất cả đều rõ ràng — Mọi ngày ở đây đã có giờ chấm công" with 0 items. The five step chips at the top are cut with "…" ("Đã có giờ …", "Đã xử lý n…", "Làm thêm…", "Đã gửi tín…", "Không có g…"). Counters read "0 mở ngoại lệ" and "75 nhập khẩu trong tháng này" ("nhập khẩu" means importing goods).
- **expected**: The button lands on the day that needs fixing; chips readable at 1280; "0 ngoại lệ đang mở", "75 lượt nhập trong tháng này", "Không còn gì cần xử lý".
- **how_to_reproduce**: Open Chốt kỳ for the current week (28 thg 12 – 3 thg 1) and press "Điều chỉnh" on Lan's row.
- **likely_file**: pb_attendance_flow/i18n/vi_VN.po ("All clear", "imports this month", "open exceptions")

### B7-15 (should-fix)
- **url**: /bizapp/action-pb_workforce (Nhân sự > Chốt kỳ, weekly close), hoa, Vietnamese
- **width**: 1280
- **shown**: Numbers use English marks. Card "CHUYỂN SANG TÍNH LƯƠNG": "Ước tính lương trước khấu trừ ₫12,461,538", "Giờ làm bình thường 120.0", "Làm thêm giờ 0.0", "Giờ thưởng 0.0". Check row for Lan: "8.0", "0.0", "−8.0".
- **expected**: "₫12.461.538"; hours with a decimal comma or no trailing zero ("120", "8", "−8" or "120,0").
- **how_to_reproduce**: Open Nhân sự > Chốt kỳ, go back one week with the arrow (week 52, 21–27 thg 12) and scroll to the bottom card; for the hours row look at the current week.
- **likely_file**: pb_mission/static/src/xml/pb_close_lens.xml and its JS/server formatter

### B7-16 (should-fix)
- **url**: /bizapp/action-pb_workforce (Nhân sự > Chốt kỳ), section "Đi muộn và về sớm", hoa, Vietnamese
- **width**: 1280
- **shown**: "Chỉ để tham khảo: chưa có chính sách lương nào có khoản phút đi muộn, nên số phút này không giữ tuần lại." The pay scheme is called "chính sách lương" (one of the three names S3 asked to remove).
- **expected**: "... chưa có chế độ lương nào có khoản phút đi muộn ..."
- **how_to_reproduce**: Open Chốt kỳ and read the grey note in the "Đi muộn và về sớm" card.
- **likely_file**: pb_time_pay/i18n/vi_VN.po line ~713

### B7-17 (should-fix)
- **url**: /bizapp/add-employee?step=pay (Thêm nhân viên, step 3 "Hợp đồng và lương"), hoa, Vietnamese
- **width**: 1280
- **shown**: The required field "Loại hợp đồng" is pre-filled with "Vietnam Permanent Monthly" and its whole list is English: "Vietnam Permanent Monthly, Vietnam Contract Hourly, Indonesia Permanent Monthly, India Permanent Monthly, Permanent, Temporary, Interim, Seasonal, Full-Time, Part-Time, Intern, Student, Apprenticeship, Thesis, Statutory, Employee, Fixed-term contractor". The hint under it is Vietnamese ("Gợi ý cho Việt Nam").
- **expected**: Vietnamese names for the contract types (at least the shipped Payobook ones, for example "Việt Nam – không xác định thời hạn, lương tháng").
- **how_to_reproduce**: Add employee > fill name > step 2 choose Kinh doanh and a job > step 3, read "Loại hợp đồng".
- **likely_file**: contract type records (hr.contract.type names not translated)

### B7-18 (should-fix)
- **url**: /bizapp/add-employee?step=role (Thêm nhân viên, step 2, tile "THỜI GIAN THỬ VIỆC"), hoa, Vietnamese
- **width**: 1280
- **shown**: Under "2 tháng, đến 28 thg 2 2027" the tile shows the English rule name "Vietnam — two months". With country Indonesia: "Indonesia — three months"; Singapore: "Singapore — three months". The neighbouring tiles are Vietnamese ("Bằng tiếng Việt", "Hợp đồng lao động — Việt Nam").
- **expected**: "Việt Nam — hai tháng", "Indonesia — ba tháng", "Singapore — ba tháng".
- **how_to_reproduce**: Add employee > step 2 > read the third tile under "Mục này quyết định gì"; change "Quốc gia làm việc" to see the others.
- **likely_file**: pb_new_hire (shipped probation rule names not translated)

### B7-19 (minor)
- **url**: /id/my/trips/55
- **width**: 390
- **shown**: Trip detail shows the English word "Domestic" under the place name (both widths). The form before sending says "Domestik".
- **expected**: "Domestik".
- **how_to_reproduce**: As lan open a sent trip.
- **likely_file**: pb_me_trip/models/me_trip.py (trip_type_label, used near line 867)

### B7-20 (minor)
- **url**: /bizapp/pb_workforce (Workforce > Close > Approve as-is dialog)
- **width**: 1280
- **shown**: English. The dialog text runs two sentences together: 'Lan Nguyen · Mon 28 Dec · Missing punchYou accept this item. It stays on the list and no longer blocks closing.'
- **expected**: A space or a line break between 'Missing punch' and 'You accept this item.'
- **how_to_reproduce**: As hoa open Workforce > Close and press 'Approve as-is' on a flagged row.
- **likely_file**: pb_mission/static/src/xml/pb_close_lens.xml (line ~330)

### B7-21 (minor)
- **url**: /bizapp/pb_pay_hub (Payroll > Pay runs board, and the pay run side panel)
- **width**: 1280
- **shown**: English. The green 'Ready to send in' line on each pay run card carries the hover text 'null' (in the page: <li class="pbr-chl green" title="null">). Pointing at the line shows a tooltip that says 'null'. Same at 390.
- **expected**: No tooltip when there is nothing to say.
- **how_to_reproduce**: As hoa open Payroll > Pay runs and point at 'Ready to send in' on a draft run's card.
- **likely_file**: pb_payruns/static/src/xml/payruns.xml line 335 (t-att-title="c.tip or null")

### B7-22 (minor)
- **url**: /bizapp/action-pb_pay_hub (pay run card on the board), hoa, Vietnamese
- **width**: 1280
- **shown**: The green check line "Sẵn sàng gửi duyệt" on every pay run card carries title="null", so hovering it shows a browser tooltip with the word "null".
- **expected**: No tooltip, or a real sentence.
- **how_to_reproduce**: Open Các đợt lương and hover the line "Sẵn sàng gửi duyệt" on a draft card (DOM: li.pbr-chl.green[title="null"]).
- **likely_file**: pb_payruns/static/src/xml/payruns.xml line ~334 (title bound to a missing value)

### B7-23 (should-fix)
- **screen**: Workforce, right-hand "Needs you" panel (back office), any language.
- **shown**: card lines mix languages and show raw values. Vietnamese screen: "Overtime · Lan Nguyen · 2027-01-02 · Tue, Dec 29, 07:08 AM", "Trip · …", "Annual leave · …". English and Vietnamese screens: "Attendance fix · Lan Nguyen · Sen 28 Des" (Indonesian date words, i.e. the text was built in the requester's language and stored).
- **expected**: kind, dates and times shown in the READER's language and date style, built at read time; no raw ISO dates; the person's name once; the leave/overtime/trip dates rather than only the sent time (same fix as B7-1/B7-2).

## Report
Append nothing to old reports. Write `docs/handovers/helpvideos/P7_BACKOFFICE_FIX_REPORT.md`: per item FIXED / PARTLY / NOT FIXED with files changed, module versions bumped, migrations added, recorder cases touched, offline tests run and what is unverified.
