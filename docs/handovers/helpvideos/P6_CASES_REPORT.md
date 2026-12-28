# P6 recording scripts after the screen fixes

**Ready for a fresh practice run.** Rebuild the office snapshot from the untouched phone seed first. The current office copy has a clock correction awaiting approval. The recorder still stops before locking a week with an outstanding decision.

I counted **42 passes and 30 failures** in the first results table in [the run log](P6_RUN1_failures.txt). The 72 saved run summaries agree. The brief gives 45 and 27. I reviewed all 30 failures across 11 cases and all 152 caption steps across the 24 active cases, including the sign-in introduction and conditional steps.

## Screens and playback

- The next full run covers **68 screens**. The 20 phone cases use English, Vietnamese and Indonesian. The four office cases use English and Vietnamese. An explicit Indonesian office screen request skips before the database reset.
- Each screen still gets all three voices and all three caption tracks by default. Button names follow the picture. For example, Indonesian narration on the Vietnamese leave approval screen says “Phê duyệt”.
- The runner and catalogue use the same screen list. A screen needs a passing result and at least one recorded voice movie on disk. Failed results remain in their own run summaries. The catalogue keeps case descriptions and parking reasons. Both exporters already select only employee phone cases, whose screen list is unchanged. I left them alone.
- I built a temporary catalogue from the existing files. It listed 41 passing, supported recordings with three voice tracks and three caption tracks each. The four retired office screens account for one previous pass and three failures. The remaining 27 supported screens need a passing recording. Rerecord the full set to pick up wording changes in cases that previously passed.

## Changes by case

| Case | What changed and why |
| --- | --- |
| `answers.ask-hr` | Reviewed all five steps. The form and earlier reply still match. Ask HR and the top-bar assistant are separate controls. |
| `answers.read-policies` | The preview and Read action still match. No changes. |
| `answers.see-your-requests` | The Done label, filter and approved request still match. No caption quotes a numeric date. |
| `leave.add-a-document` | Find the waiting one-day sick request by its printed date and duration. Keep the file picker, file name, link and request ID checks. |
| `leave.ask-for-days-off` | Match the full translated range, its joining word and three days. Still check annual leave, the preview, the waiting badge and the return page. |
| `leave.ask-for-half-a-day` | Use the half-day group and name its selector. Check the selected afternoon, half-day preview and single saved afternoon phrase with no repeated duration. |
| `leave.holidays-and-who-is-away` | The Indonesian employee link is now translated. Corrected its caption. The holiday date, calendar and colleague checks still apply. |
| `leave.see-days-left` | The Leave page still shows separate balances for each kind. No change. |
| `leave.see-where-your-request-is` | Check the waiting sick day and the full earlier Monday-to-Wednesday annual leave range with their separate badges. |
| `leave.withdraw-a-request` | Match the printed day and one-day duration, then verify the same request ID changes from waiting to cancelled. |
| `office.add-an-employee` | The first-day input and saved contract still use calendar values. The story makes no claim about the printed date format or an unfinished step. Kept all 13 captions and saved-hire checks. |
| `office.approve-leave` | Check one printed date, the duration in full words and both visible action labels. Name Approve in the instruction. Still check final approval, the empty queue, Lan, both saved dates and one full day. |
| `office.close-the-time` | Check the outstanding decisions before saying the week is clear. Verify the full week title and clean-week message, both decision rows, payroll totals, translated lock button and locked state. Read the controls from the screen. Confirm all seven dates and all checklist items again after locking. |
| `office.run-a-pay-run` | Check local million abbreviations for gross and deductions. The optional company contribution line comes later and is never assumed. Wait for the submit response and the same card in the pending lane with Bao Do. The board updates in place. Keep the full net, three payslips, balance, month and reviewer checks. |
| `pay.open-your-payslip` | Name and check the translated View payslip action. Check the three Done badges. The existing PDF check still reports an unchecked result on the Mac without a PDF maker. |
| `pay.see-your-tax` | A script error. It always expected English month names. Check each local month and year, the tax heading, each deduction and the newest tax year total. Vietnamese November and Indonesian October now match the printed labels. No extra wait. |
| `pay.understand-your-payslip` | Name and check the new action. Keep the pay line and net amount checks. |
| `start.put-on-your-phone` | The iPhone guide, dismissal and reopening steps still match. No changes. |
| `start.sign-in-and-home` | A script error. Vietnamese greets Lan Nguyen by her full name. English and Indonesian use Lan. Check the annual leave heading and 9 days left out of 12. The caption already says annual leave. No extra wait. |
| `time.ask-for-overtime` | Find the printed day in the named scrolling table. Check two hours, reload and read the translated waiting label on the submitted row. Keep the one-row and one-pending checks. |
| `time.clock-in-and-out` | Verify both translated messages as well as the timer, attendance ID and two punches. The captions already describe those actions. |
| `time.fix-a-clock-time` | Scope the day row to the named scrolling table. The previous-week link, day choice and fix link still use calendar values. The manager and saved times checks remain. |
| `time.read-your-timesheet` | Use the named scrolling table and explain the sideways swipe. Keep weekly totals and all three Monday figures. |
| `time.see-and-confirm-shifts` | The captions describe times and five confirmed shifts without quoting a date format. No changes. |

## Weekly close and remaining checks

The saved picture for 21–27 December shows one clock correction awaiting approval. The weekly checklist in `pb_close/models/close.py` counts submitted corrections separately from flagged shifts. The 15 clean shifts and 120 regular hours alone cannot prove that all decisions are complete.

The picture does not identify the requester. A Monday phone rehearsal would submit a correction for Lan on the previous Friday. The office seed now returns a single matching request to draft through the normal withdrawal action as Lan. It checks the company, employee, creator, Friday, portal source, request type, status, exact 08:00–17:00 times and one of the three sample reasons. It verifies that the approval closed. Any unrelated pending correction still stops the seed. The source of this particular pending request needs confirmation on the practice copy.

The orchestrator still needs to run the office seed twice, compare the summaries and save a fresh office snapshot. Then run the 68 recordings with all three voices. The practice app and database were unavailable in this sandbox. I made no live app, database or service changes.

## Offline verification

- All five recorder test files passed. They cover the phone examples, office flows, overlay and pointer checks, timing, errors, speech tracks, retries and catalogue filtering.
- Compared the day and month formatters with the local product date library for every date in 2026 and 2027 in each language. All 2,190 pairs matched.
- Checked the seed with simulated records. Each of the three sample reasons worked, a second pass left the record alone and changing any one of the ten matching fields prevented a withdrawal.
- Checked JavaScript and Python syntax, caption markers, visible text and whitespace. No recordings or screenshots were created for the review.

## Caption changes

Each entry shows the old script → the new script for the matching screen language. Unchanged translations appear once. For labels read from the screen, the comparison shows the script’s default wording. The actual label may already have been correct in an earlier recording. Indonesian office captions and speech use the button names on the English or Vietnamese screen.

### `leave.ask-for-half-a-day`

| Step | Language | Old → new |
| --- | --- | --- |
| 4 | English | Choose **Afternoon** to take the second half of the day off. → Under **Part of the day**, choose **Afternoon**. |
| 4 | Vietnamese | Chọn **Buổi chiều** để nghỉ vào nửa ngày sau. → Trong mục **Buổi nghỉ**, chọn **Buổi chiều**. |
| 4 | Indonesian | Pilih **Siang** untuk cuti pada paruh kedua hari itu. → Di bagian **Waktu cuti**, pilih **Siang**. |

### `leave.holidays-and-who-is-away`

| Step | Language | Old → new |
| --- | --- | --- |
| 2 | English | Open **Public holidays**. Pick the year you want to see. (unchanged) |
| 2 | Vietnamese | Mở **Ngày lễ**. Chọn năm bạn muốn xem. (unchanged) |
| 2 | Indonesian | Buka **Public holidays**. Pilih tahun yang ingin Anda lihat. → Buka **Hari libur nasional**. Pilih tahun yang ingin Anda lihat. |

### `office.approve-leave`

| Step | Language | Old → new |
| --- | --- | --- |
| 3 | English | Read the status beside the dates. It says **Waiting for approval**. → Read the status beside the date. It says **Waiting for approval**. |
| 3 | Vietnamese | Xem trạng thái cạnh ngày nghỉ. Đơn này **Đang chờ duyệt**. (unchanged) |
| 3 | Indonesian | Lihat status di samping tanggal. Pengajuan ini **Menunggu persetujuan**. (unchanged) |
| 5 | English | Compare the first and last dates. Here they are the same day next month. → Check the date. Lan wants a day off next month. |
| 5 | Vietnamese | So sánh ngày bắt đầu và ngày kết thúc. Cả hai đều là cùng một ngày vào tháng sau. → Kiểm tra ngày nghỉ. Lan xin nghỉ một ngày vào tháng sau. |
| 5 | Indonesian | Bandingkan tanggal awal dan akhir. Keduanya jatuh pada hari yang sama bulan depan. → Periksa tanggalnya. Lan ingin cuti satu hari bulan depan. |
| 9 | English | To approve only Lan’s request, click the green tick on her row. → Click **Approve** on Lan’s row to approve just her request. |
| 9 | Vietnamese | Để chỉ duyệt đơn của Lan, bấm dấu tích màu xanh lá ở dòng của Lan. → Bấm **Phê duyệt** ở dòng của Lan để chỉ duyệt đơn của Lan. |
| 9 | Indonesian | Untuk menyetujui cuti Lan saja, klik tanda centang hijau di baris Lan. → Klik **Setujui** di baris Lan untuk menyetujui pengajuannya saja. |

### `office.close-the-time`

| Step | Language | Old → new |
| --- | --- | --- |
| 3 | English | Check the number beside **Close week**. You will lock all seven days. (unchanged) |
| 3 | Vietnamese | Kiểm tra số tuần ở dòng **Đóng tuần**. Đây là bảy ngày bạn sẽ khóa. → Kiểm tra số tuần ở dòng **Chốt tuần**. Đây là bảy ngày bạn sẽ khóa. |
| 3 | Indonesian | Periksa nomor di samping **Close week**. Tujuh hari ini akan dikunci bersama. → Periksa nomor di samping **Tutup minggu**. Tujuh hari ini akan dikunci bersama. |
| 5 | English | Under **Payroll handoff**, **Regular hours** shows 120 hours this week. (unchanged) |
| 5 | Vietnamese | Trong **Chuyển giao tiền lương**, mục **Giờ thông thường** hiển thị 120 giờ trong tuần này. → Trong **Chuyển sang tính lương**, mục **Giờ làm bình thường** hiển thị 120 giờ trong tuần này. |
| 5 | Indonesian | Di **Payroll handoff**, **Regular hours** menunjukkan 120 jam minggu ini. → Di **Data untuk penggajian**, **Jam kerja biasa** menunjukkan 120 jam minggu ini. |
| 6 | English | Check **Overtime** and **Bonus hours** separately. Both are zero this week. (unchanged) |
| 6 | Vietnamese | Kiểm tra riêng **Tăng ca** và **Giờ thưởng**. Tuần này cả hai đều bằng không. → Kiểm tra riêng **Làm thêm giờ** và **Giờ thưởng**. Tuần này cả hai đều bằng không. |
| 6 | Indonesian | Periksa **Lembur** dan **Jam bonus** secara terpisah. Keduanya nol minggu ini. (unchanged) |
| 7 | English | Check the **Overtime** row and the clock corrections. All need a decision. → Check that all overtime requests and clock corrections have a decision. |
| 7 | Vietnamese | Kiểm tra các yêu cầu **Làm thêm giờ** và sửa giờ chấm công đã được xử lý. → Kiểm tra xem tất cả yêu cầu làm thêm giờ và sửa giờ chấm công đã được xử lý chưa. |
| 7 | Indonesian | Pastikan semua permintaan **Overtime** dan koreksi absen sudah diputuskan. → Pastikan semua pengajuan lembur dan koreksi absensi sudah diproses. |
| 9 | English | When everything is correct, click **Lock week & send to payroll**. (unchanged) |
| 9 | Vietnamese | Khi mọi thứ đã đúng, bấm **Khóa tuần và gửi vào bảng lương**. → Khi mọi thứ đã đúng, bấm **Khóa tuần và chuyển sang tính lương**. |
| 9 | Indonesian | Jika semuanya benar, klik **Lock week & send to payroll**. → Jika semuanya benar, klik **Kunci minggu dan kirim ke bagian penggajian**. |
| 10 | English | Look for **Week locked**. You can still read these times, but you cannot edit them. (unchanged) |
| 10 | Vietnamese | Tìm dòng **Tuần bị khóa**. Bạn vẫn xem được giờ làm nhưng không thể sửa. → Tìm dòng **Đã khóa tuần**. Bạn vẫn xem được giờ làm nhưng không thể sửa. |
| 10 | Indonesian | Cari **Week locked**. Jam kerja tetap bisa dilihat, tetapi tidak bisa diubah. → Cari **Minggu sudah dikunci**. Jam kerja tetap bisa dilihat, tetapi tidak bisa diubah. |

### `office.run-a-pay-run`

| Step | Language | Old → new |
| --- | --- | --- |
| 1 | English | In **Runs**, start with the draft for this month. (unchanged) |
| 1 | Vietnamese | Trong **Các đợt lương**, tìm bản nháp của tháng này. (unchanged) |
| 1 | Indonesian | Di **Runs**, cari draf gaji bulan ini. → Di **Daftar penggajian**, cari draf gaji bulan ini. |
| 6 | English | Check **Gross** and **Deductions**. Deductions include tax and insurance. (unchanged) |
| 6 | Vietnamese | Kiểm tra **Tổng thu nhập** và **Khấu trừ**, gồm thuế và bảo hiểm. (unchanged) |
| 6 | Indonesian | Periksa **Gross** dan **Potongan**. Potongan mencakup pajak dan asuransi. → Periksa **Gaji bruto** dan **Potongan**. Potongan mencakup pajak dan asuransi. |
| 7 | English | Check the full **Net pay** amount. Gross minus deductions should match it. (unchanged) |
| 7 | Vietnamese | Đối chiếu số tiền **Thực nhận** với tổng thu nhập trừ các khoản khấu trừ. (unchanged) |
| 7 | Indonesian | Periksa jumlah **Net pay**. Hasilnya harus sama dengan gaji kotor dikurangi potongan. → Periksa jumlah **Gaji bersih**. Hasilnya harus sama dengan gaji kotor dikurangi potongan. |
| 9 | English | When the figures are right, click **Submit for approval**. (unchanged) |
| 9 | Vietnamese | Khi các số đã đúng, bấm **Gửi để phê duyệt**. (unchanged) |
| 9 | Indonesian | Jika angkanya sudah benar, klik **Submit for approval**. → Jika angkanya sudah benar, klik **Ajukan untuk disetujui**. |

### `pay.open-your-payslip`

| Step | Language | Old → new |
| --- | --- | --- |
| 3 | English | Tap **View** to open the payslip for that month. → Tap **View payslip** to open the payslip for that month. |
| 3 | Vietnamese | Chạm **Chế độ xem** ở tháng bạn muốn mở. → Chạm **Xem** ở tháng bạn muốn mở. |
| 3 | Indonesian | Ketuk **Tampilan** pada bulan yang ingin Anda buka. → Ketuk **Lihat** pada bulan yang ingin Anda buka. |

### `pay.understand-your-payslip`

| Step | Language | Old → new |
| --- | --- | --- |
| 3 | English | Tap **View** on the latest payslip. → Tap **View payslip** on the latest payslip. |
| 3 | Vietnamese | Chạm **Chế độ xem** trên phiếu lương mới nhất. → Chạm **Xem** trên phiếu lương mới nhất. |
| 3 | Indonesian | Ketuk **Tampilan** pada slip gaji terbaru. → Ketuk **Lihat** pada slip gaji terbaru. |

### `time.ask-for-overtime`

| Step | Language | Old → new |
| --- | --- | --- |
| 8 | English | Look for **Submitted** at the end of the row. → Swipe sideways to see **Waiting for approval** at the end of the row. |
| 8 | Vietnamese | Tìm chữ **Submitted** ở cuối dòng. → Vuốt ngang để xem trạng thái **Đang chờ duyệt** ở cuối dòng. |
| 8 | Indonesian | Cari tulisan **Submitted** di ujung baris. → Geser ke samping untuk melihat **Menunggu persetujuan** di ujung baris. |

### `time.read-your-timesheet`

| Step | Language | Old → new |
| --- | --- | --- |
| 5 | English | Each row shows the same numbers for one day. Look across to see how they compare. → Each row shows one day. Swipe sideways to compare the hours. |
| 5 | Vietnamese | Mỗi dòng cho biết các số đó cho một ngày. Nhìn sang bên để so sánh. → Mỗi dòng là một ngày. Vuốt ngang để so sánh số giờ. |
| 5 | Indonesian | Setiap baris menampilkan angka itu untuk satu hari. Lihat ke samping untuk membandingkannya. → Setiap baris menunjukkan satu hari. Geser ke samping untuk membandingkan jam kerja. |
