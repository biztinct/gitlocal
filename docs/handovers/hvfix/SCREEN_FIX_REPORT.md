# HVFIX screen fixes

All three changes are in the local `hvfix-all` worktree based on `3ed117e65`. The coordinator still needs to check an upgrade and the screens on a practice copy. No commit, push, deployment, service start, database access or browser session. No screenshots were created.

## S1 · Keep corrected translations after an upgrade

An ordinary upgrade keeps existing stored translations. For example, the clock template at `pb_ess_workforce/views/portal_templates.xml:758,761,832` still showed the earlier Indonesian words even though `pb_ess_workforce/i18n/id_ID.po:318,505,1509` had the corrections. The same issue applies to the Vietnamese labels in `pb_close/i18n/vi_VN.po` (including lines 102 and 571) and `pb_mission/i18n/vi_VN.po:718–722`.

I compared the translation files against `d8a3e3fd2`. There were 22 changed files at the start and 24 after S3 added a new term to both Offboarding files. I matched existing English terms and their context, then checked for changed, non-empty translations with stored references. **41 entries cover 46 references**. One entry can supply several records. New terms, changes to references alone and code-only translations need no repair.

| Module and new version | Stored references | Upgrade script |
|---|---:|---|
| `pb_close` 19.0.1.4.3 | 41 | `pb_close/migrations/19.0.1.4.3/post-migrate.py:131` |
| `pb_ess_workforce` 19.0.1.9.4 | 3 | `pb_ess_workforce/migrations/19.0.1.9.4/post-migrate.py:18` |
| `pb_mission` 19.0.1.14.8 | 2 | `pb_mission/migrations/19.0.1.14.8/post-migrate.py:11` |

Each script checks that the language is active, looks up only the named records and checks the model. It matches the English source and the complete old translation. Each view update targets the named term in one language of `arch_db`. The clock includes the live dot in its match. Missing records, missing old words, local edits and already corrected terms are skipped. No language file is reloaded.

## S2 · Payslip status

The badge printed the stored key at `pb_me_portal/views/portal_templates.xml:816`. The list allows only `done` and `cancel` at `pb_me_portal/controllers/portal.py:50,638`. Lines 597 and 613–614 now supply a translated label alongside the key. The badge still uses the key for colour. Both language files now name the controller for **Cancelled** as well as **Done**. The rule at `pb_me_portal/static/src/scss/me_portal.scss:75` keeps the translated capitalisation on those badges. Version **19.0.3.12.5**.

| Key | English | Vietnamese | Indonesian |
|---|---|---|---|
| `done` | Done | Đã xong | Selesai |
| `cancel` | Cancelled | Đã hủy | Dibatalkan |

## S3 · Resignation dates

The template printed dates directly at `pb_offboarding/views/portal_templates.xml:87,115,173,211,215,219,265`. The suggested day, history, approval message, three progress details and checklist due date now use the shared day formatter at `pb_me_portal/models/pb_me_home.py:861`. The pending label at line 220 reads **Not yet**, **Chưa** or **Belum**. The date input at line 129 keeps its original value and minimum so the browser can submit it correctly. Version **19.0.1.6.2**.

## Offline results

- **20 Python checks passed.** The three modules’ `test_screen_terms.py` files cover the forbidden calls, old and new words, inactive languages, edited values and repeat runs. An independent comparison against the base commit matched all 46 references. `test_phone_polish_source.py` checks the two badge labels, keys, styles and translation sources. `test_portal_dates.py` checks all seven date positions, the date picker and the pending label. The payslip test now creates a fresh set of page values for each language after its first run reused the previous response.
- These tests used stand-ins for records and requests. The portal test harness ran the actual list method without its route decorator. A separate check evaluated all seven date expressions for 11 February 2027 in three languages and verified the date, language and format passed to a stand-in for the final formatting function. Actual rendering still needs the application.
- **62 JavaScript checks passed** across 12 test files for employee pages, Weekly Close, leave, hiring and pay runs.
- All 18 changed Python files compiled. Both changed XML files and their template expressions parsed. All 24 translation files passed `msgfmt -c`. The Indonesian Ask HR file still has three header warnings for missing revision date, translator and language team. The stylesheet rule and brace balance passed source checks. The full style build needs the practice copy. Whitespace checks passed.

## Practice checks for the coordinator

1. Upgrade the five versions above from a practice copy with the old words, using ordinary translation settings. Compare the 46 references below before and after. For inherited model names, verify the exact record and any shared aliases. Check that English, other languages, unrelated records and edited wording stay unchanged. Repeat the scripts and check for zero further changes. Also try an inactive language and a missing translation.
2. In Chrome use **390 px and 1280 px**, in English, Vietnamese and Indonesian. Check for clipping, sideways scrolling and unexpected English. Rebuild the page styles and check that translated labels keep their case.
3. **Employee → `/id/my/work/clock`**. Clock in, check the running timer and dot, clock out and check the confirmation. Check the already-clocked-out message too. Compare the three Indonesian messages with the table below.
4. **Attendance manager → Workforce → Weekly Close**. Check the Vietnamese sidebar and action title, issue choices and review labels. As an authorised administrator open the day lock list, search and form using `pb_close.action_pb_wf_lock`. Compare the titles, help and field labels. Check the technical names and constraint messages directly on the practice database.
5. **Employee → `/vi/my/payslips` and `/id/my/payslips`**. Use a completed and a cancelled slip. Compare the status table, colours, period and access to the slip. Switch language, reload and also check the empty list.
6. **Employee → `/my/resignation`**. Check a date such as **11 Feb 2027** against another employee page in each language. Pick a different day, submit, reopen and check the requested day and pending label. Withdraw and check **What happened last time**. Use an approved example to check the agreed day, approval message and a task due date. Check missing dates and a year boundary.

## S1 · Full list of stored references

Each row gives one target. The clock row with markup includes the complete icon as stored in the translation file.

| Module | Language | Reference | Old words | New words |
|---|---|---|---|---|
| `pb_close` | `vi_VN` | `model:ir.model.fields,field_description:pb_close.field_pb_wf_lock__message_needaction` | `Hành động Cần` | `Cần xử lý` |
| `pb_close` | `vi_VN` | `model:ir.model.fields,field_description:pb_close.field_pb_wf_lock__message_attachment_count` | `Tệp đính kèm Số lượng` | `Số tệp đính kèm` |
| `pb_close` | `vi_VN` | `model:ir.model,name:pb_close.model_pb_attendance_import_wizard` | `Nhập số lượng lớn chấm công` | `Nhập hàng loạt dữ liệu chấm công` |
| `pb_close` | `vi_VN` | `model:ir.model,name:pb_close.model_hr_attendance_correction` | `Yêu cầu sửa điểm danh` | `Yêu cầu sửa giờ chấm công` |
| `pb_close` | `vi_VN` | `model:ir.model,name:pb_close.model_pb_close_review` | `Đóng đánh giá (cờ được miễn nguyên trạng)` | `Rà soát khi chốt tuần (chấp nhận nguyên trạng)` |
| `pb_close` | `vi_VN` | `model:ir.model.fields,field_description:pb_close.field_pb_close_review__kind` | `Cờ` | `Vấn đề` |
| `pb_close` | `vi_VN` | `model:ir.model.fields,field_description:pb_close.field_pb_wf_lock__message_partner_ids` | `Người theo dõi (Partners)` | `Người theo dõi (liên hệ)` |
| `pb_close` | `vi_VN` | `model:ir.model.fields,field_description:pb_close.field_pb_wf_lock__has_message` | `Có Thông báo` | `Có tin nhắn` |
| `pb_close` | `vi_VN` | `model:ir.model.fields,help:pb_close.field_pb_wf_lock__message_needaction` | `Nếu đã chọn, mới thông báo yêu cầu của bạn chú ý.` | `Nếu đã chọn, có tin nhắn mới cần bạn xử lý.` |
| `pb_close` | `vi_VN` | `model:ir.model.fields,help:pb_close.field_pb_wf_lock__message_has_error` | `Nếu đã chọn, một số thông báo có giao lỗi.` | `Nếu đã chọn, một số tin nhắn không gửi được.` |
| `pb_close` | `vi_VN` | `model:ir.model.fields,help:pb_close.field_pb_wf_lock__message_has_sms_error` | `Nếu đã chọn, một số thông báo có giao lỗi.` | `Nếu đã chọn, một số tin nhắn không gửi được.` |
| `pb_close` | `vi_VN` | `model:ir.model.fields,field_description:pb_close.field_pb_wf_lock__message_is_follower` | `Là Follower` | `Đang theo dõi` |
| `pb_close` | `vi_VN` | `model:ir.model.fields,field_description:pb_close.field_pb_wf_lock__locked_by_id` | `Bị khóa bởi` | `Người khóa` |
| `pb_close` | `vi_VN` | `model:ir.model.fields,field_description:pb_close.field_pb_wf_lock__locked_on` | `Đã khóa` | `Ngày khóa` |
| `pb_close` | `vi_VN` | `model:ir.model.fields,field_description:pb_close.field_pb_wf_lock__message_has_error` | `Thông báo Giao lỗi` | `Lỗi gửi tin nhắn` |
| `pb_close` | `vi_VN` | `model:ir.model.fields,field_description:pb_close.field_pb_wf_lock__message_ids` | `Thông báo` | `Tin nhắn` |
| `pb_close` | `vi_VN` | `model:ir.model.fields.selection,name:pb_close.selection__pb_close_review__kind__missing_checkout` | `Thiếu thanh toán` | `Thiếu giờ ra` |
| `pb_close` | `vi_VN` | `model:ir.model.fields.selection,name:pb_close.selection__pb_close_review__kind__missing_punch` | `Cú đấm thiếu` | `Thiếu giờ chấm công` |
| `pb_close` | `vi_VN` | `model:ir.model.fields,field_description:pb_close.field_pb_wf_lock__message_needaction_counter` | `Số của Hành động` | `Số việc cần làm` |
| `pb_close` | `vi_VN` | `model:ir.model.fields,field_description:pb_close.field_pb_wf_lock__message_has_error_counter` | `Số của lỗi` | `Số lỗi` |
| `pb_close` | `vi_VN` | `model:ir.model.fields,help:pb_close.field_pb_wf_lock__message_needaction_counter` | `Số của thông báo yêu cầu hành động` | `Số tin nhắn cần xử lý` |
| `pb_close` | `vi_VN` | `model:ir.model.fields,help:pb_close.field_pb_wf_lock__message_has_error_counter` | `Số của thông báo với giao lỗi` | `Số tin nhắn không gửi được` |
| `pb_close` | `vi_VN` | `model:ir.model.fields.selection,name:pb_close.selection__pb_close_review__kind__ot_pending` | `Đang chờ xử lý` | `Làm thêm giờ chờ duyệt` |
| `pb_close` | `vi_VN` | `model:ir.model,name:pb_close.model_pb_payrun_wizard` | `Payobook Run Payroll Wizard điều phối` | `Quy trình tính lương Payobook` |
| `pb_close` | `vi_VN` | `model:ir.model.fields,field_description:pb_close.field_pb_close_review__reviewer_id` | `Xem xét bởi` | `Người rà soát` |
| `pb_close` | `vi_VN` | `model:ir.model.fields,field_description:pb_close.field_pb_close_review__reviewed_at` | `Đã đánh giá vào` | `Ngày rà soát` |
| `pb_close` | `vi_VN` | `model:ir.model.fields,field_description:pb_close.field_pb_wf_lock__message_has_sms_error` | `SMS Giao lỗi` | `Lỗi gửi SMS` |
| `pb_close` | `vi_VN` | `model:ir.model.constraint,message:pb_close.constraint_pb_wf_lock_company_day_uniq` | `Ngày đó đã có hàng khóa lao động rồi.` | `Ngày này đã có thông tin khóa.` |
| `pb_close` | `vi_VN` | `model:ir.model.constraint,message:pb_close.constraint_pb_close_review_flag_uniq` | `Lá cờ đó đã được xem xét.` | `Vấn đề này đã được rà soát.` |
| `pb_close` | `vi_VN` | `model:ir.model.fields,help:pb_close.field_pb_wf_lock__date` | `Ngày dương lịch mà khóa này đóng lại, theo nghĩa nhân viên-địa phương.` | `Ngày bị khóa theo giờ địa phương của nhân viên.` |
| `pb_close` | `vi_VN` | `model:ir.model.fields.selection,name:pb_close.selection__pb_close_review__kind__unscheduled_day` | `Ngày không hẹn trước` | `Ngày không có lịch làm` |
| `pb_close` | `vi_VN` | `model:ir.model.fields.selection,name:pb_close.selection__pb_close_review__kind__variance_over` | `Phương sai trên` | `Chênh lệch vượt mức cho phép` |
| `pb_close` | `vi_VN` | `model:ir.model.fields.selection,name:pb_close.selection__pb_close_review__kind__week_variance` | `phương sai tuần` | `Chênh lệch giờ trong tuần` |
| `pb_close` | `vi_VN` | `model:ir.model,name:pb_close.model_pb_close` | `Đóng buồng lái hàng tuần` | `Chốt tuần` |
| `pb_close` | `vi_VN` | `model:ir.model,name:pb_close.model_hr_attendance_weekentry` | `API lưới mục nhập hàng tuần` | `Dịch vụ nhập giờ theo tuần` |
| `pb_close` | `vi_VN` | `model:ir.model.fields,help:pb_close.field_pb_wf_lock__reason` | `Tại sao ngày cuối cùng bị khóa hoặc mở lại. Bắt buộc phải mở lại.` | `Lý do khóa hoặc mở lại ngày này gần nhất. Phải nhập lý do khi mở lại.` |
| `pb_close` | `vi_VN` | `model:ir.model,name:pb_close.model_pb_wf_lock` | `Khóa ngày lực lượng lao động` | `Khóa ngày làm việc` |
| `pb_close` | `vi_VN` | `model_terms:ir.ui.view,arch_db:pb_close.view_pb_wf_lock_form` | `Khóa ngày lực lượng lao động` | `Khóa ngày làm việc` |
| `pb_close` | `vi_VN` | `model:ir.actions.act_window,name:pb_close.action_pb_wf_lock` | `Khóa ngày lao động` | `Khóa ngày làm việc` |
| `pb_close` | `vi_VN` | `model_terms:ir.ui.view,arch_db:pb_close.view_pb_wf_lock_list` | `Khóa ngày lao động` | `Khóa ngày làm việc` |
| `pb_close` | `vi_VN` | `model_terms:ir.ui.view,arch_db:pb_close.view_pb_wf_lock_search` | `Khóa ngày lao động` | `Khóa ngày làm việc` |
| `pb_ess_workforce` | `id_ID` | `model_terms:ir.ui.view,arch_db:pb_ess_workforce.portal_my_work_clock` | `Anda sudah absen keluar.` | `Anda sudah absen pulang.` |
| `pb_ess_workforce` | `id_ID` | `model_terms:ir.ui.view,arch_db:pb_ess_workforce.portal_my_work_clock` | `<i class="pbew-livedot" aria-hidden="true"/>Anda sudah masuk jam masuk. Pengatur waktu terus berjalan sampai Anda keluar jam kerja.` | `<i class="pbew-livedot" aria-hidden="true"/>Anda sudah absen masuk. Waktu kerja terus dihitung sampai Anda absen pulang.` |
| `pb_ess_workforce` | `id_ID` | `model_terms:ir.ui.view,arch_db:pb_ess_workforce.portal_my_work_clock` | `Anda kehabisan waktu. Jam kerja Anda ada di lembar waktu Anda.` | `Anda sudah absen pulang. Jam kerja Anda tercatat di lembar waktu.` |
| `pb_mission` | `vi_VN` | `model:ir.actions.client,name:pb_mission.action_pb_workforce` | `Lực lượng lao động` | `Nhân sự` |
| `pb_mission` | `vi_VN` | `model:pb.sidebar.item,name:pb_mission.item_workforce` | `Lực lượng lao động` | `Nhân sự` |
