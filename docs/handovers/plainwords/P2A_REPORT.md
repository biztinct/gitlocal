# PLAINWORDS — P2a report: plain field help for the other 11 screens

Branch `plainwords-text`, 2026-12-06. Data only: the 11 named `learn_manifest.py` files, the new check script
and this report. No code elsewhere, no version bumps, no push, no deploy, no server work.

## 1. Done, per module

The handover counted 71 fields. The manifests hold **78**: `pb_clock` has 5 fields (not 1) and
`pb_formula_studio` has 19 (not 16; three of them, Value type and Pay role on the Connections / Formula Engine
screens, carry the same text as their Component treatment twins). All 78 are done.

| Module | Screen(s) | Fields | plain / example / note | values_when | choices_when | example_short |
|---|---|---|---|---|---|---|
| `pb_approval_config` | approvals 6, matrix 5 | 11 | 11 | route (5), status (5) | state (all 8, rewritten in place) | — |
| `pb_clock` | wfclocks | 5 | 5 | — | — | — |
| `pb_dashboard` | dashboard | 7 | 7 | needs_you (6) | — | — |
| `pb_formula_studio` | treatment 6, mapping 6, formula 7 | 19 | 19 | every derived value | pay role (6), value type (9, was 3), run signal (2), source (3) | 10 |
| `pb_govt_reports` | govreports | 4 | 4 | — | — | — |
| `pb_import` | import | 4 | 4 | status (6) | — | — |
| `pb_pay` | payreview | 4 | 4 | — | — | — |
| `pb_payslip_review` | payslips | 5 | 5 | status (3) | — | — |
| `pb_records` | records | 6 | 6 | — | — | — |
| `pb_statutory` | statutory | 7 | 7 | — | — | — |
| `pb_time_hub` | wftime | 6 | 6 | — | — | — |

No `fill` anywhere: no label on these screens sits over a single control that can safely be filled with a
literal value. Coverage (truth gate line): **99 of 99 fields have plain + example (100%)**.

Commits (one per module, explicit paths): `d0063534a` check script, then `02d738f4d` approval_config,
`6bb644013` clock, `95b243c87` dashboard, `7c39ee115` formula_studio, `49ea74da5` govt_reports, `e6bba7b2d`
import, `6b488ff25` pay, `d61a81b3e` payslip_review, `736fdb0f6` records, `9ab54a737` statutory, `d30f111d5`
time_hub. Trailer: `Co-Authored-By: Claude Opus 5.5` (the session's attribution rule; the handover's line named
Fable 5.2).

Two structural notes:
- `pb_approval_config` approvals.state already had a three-state `choices_when`. Adding a second one would have
  made a dict with the key twice (Python keeps the last, silently). The old block was removed and the new one
  covers all eight states; the check script now fails on any duplicate key in a manifest dict.
- `pb_clock` builds its fields with an `_f()` helper; it now takes the new keys as keyword arguments. Its output
  for the existing keys is unchanged.

## 2. Checks

`python3 docs/handovers/plainwords/tools/check_field_text.py`
```
pb_approval_config    11 fields
pb_clock               5 fields
pb_dashboard           7 fields
pb_formula_studio     19 fields
pb_govt_reports        4 fields
pb_import              4 fields
pb_pay                 4 fields
pb_payslip_review      5 fields
pb_records             6 fields
pb_statutory           7 fields
pb_time_hub            6 fields
WARNING pb_approval_config/approvals.due: uses "approver" — check it is explained in plain words
WARNING pb_approval_config/approvals.route: uses "approver" — check it is explained in plain words
WARNING pb_approval_config/matrix.route: uses "approver" — check it is explained in plain words
WARNING pb_approval_config/matrix.status: uses "approver" — check it is explained in plain words
WARNING pb_approval_config/matrix.needs_people: uses "approver" — check it is explained in plain words
WARNING pb_approval_config/matrix.version: uses "approver" — check it is explained in plain words
WARNING pb_payslip_review/payslips.breakdown: uses "compute" — check it is explained in plain words
78 fields in 11 modules: 0 hard failure(s), 7 warning(s)
```
Warnings reviewed by hand: "approver" is only ever the role name **Finance approver** from the role catalogue
(`pb_approval_config/data/roles.xml:32`), used as a step name in examples; each of those fields says what a step
is ("a person or a group who must say yes"). "compute" in payslips.breakdown is the screen's own message quoted as
shown ("No computed lines yet."), followed by what it means.

`python3 -m py_compile` on all 11 manifests: OK.

`python3 docs/handovers/learnrev/tools/truth_offline.py`: `17 manifests, 13 error(s)` — the same 13 as before
P2a (none from new text; see §5 for what several of them reveal).

Read back against the code (step 3), ten fields: import.status (`pb_import.py:15` STATE_LABEL / PIPELINE),
wftime.exceptions (`attendance_exception.py:5`, test 13b — **one fix made**: the text said every approved-leave
day is skipped; only a whole day is, a half day still counts a missing punch), statutory.ceiling
(`vietnam_insurance_policy.py:30` effective dates), formula.depends (`formula_rule.py:1708` recomputed when the
formula changes), payslips.status (`hr_payslip_run.py:76,1112` payslips move to verify on submit), wfclocks.held
(`clock_pairing.py:536` message wording), treatment.lane (`formula_config.py:401-438` lanes), payreview.budget
(`pb_pay_review.py:362` "Budget for the year"), records.history (`records_desk.js:776` limit 20), and on my own
modules dashboard.net_pay / approvals.facts (`home_data.py:785-865`, `hr_payslip_run.py:944-955`). All match.

## 3. Unsure — written only what is certain

- **approvals / matrix.applies**: where a part of the business is given its own route. The "Where this applies"
  drawer opened from the matrix is view-only (see §5.4), and the pay-scheme Connect step embeds the same panel
  view-only too. The text only says how to SEE exceptions.
- **matrix.status "Draft"**: "requests of this kind cannot be sent in" rests on the scheme panel's own sentence
  (`scheme_panel.xml:44`), not on a trace through every process's submit path.
- **approvals.state "Not sent yet"**: when a request is ever seen in this state on the screen.
- **dashboard.needs_you**: the code has a seventh chip, time-clock alerts, that the manifest's `values` does not
  list, so it has no `values_when` (§5.5).
- **pb_formula_studio** (fork notes): run signal "Hours actually worked" is only traced to the pay run's worked
  hours; how the screen shows a circular formula (`has_circular_ref`) is not confirmed, so the text says "marks";
  "Spreadsheet" also covers inputs read from the employee record; some screen words have no Vietnamese ("Include",
  "you set this", report group names), quoted as shown; value-type labels differ between screens ("Amount
  (currency)" vs "Money").
- **pb_import**: whether loading a second file for the same period adds values twice or makes a second batch;
  whether payslips are always created at "Done".
- **pb_time_hub**: whether closing the week needs zero exceptions (not claimed). The period review's words have no
  Vietnamese yet; the Vietnamese help quotes the English label.
- **pb_clock**: "pay can come out too low" for a missing check-out assumes hourly pay (hedged with "can"); the day
  text "Fri 11 Dec" is assumed to print in English on the Vietnamese screen.
- **pb_statutory**: no code in the repo makes a payslip read the insurance policy's rates (only analytics and
  scheme totals read it), so the text does not claim payslips follow these rates; "the ceiling is set by law and
  changes from time to time" is general knowledge. How the older Vietnam tax table reaches payslips is not
  established. Example figures: rates 8 / 17.5, 1.5 / 3, 1 / 1 from `vietnam_insurance_policy.py:51-118`; ceiling
  46,800,000 ₫ from `pb_demo/models/demo_extras.py:177`; brackets from `vietnam_tax_table.py:126-133`.
- **pb_govt_reports**: whether the later steps list the people automatically; how the quarter is chosen for the
  quarterly form; the company line is not drawn when the page is embedded in Compliance
  (`govt_reports.xml:14`), which is the manifest's own path — the field may not be visible there at all.
- **pb_records**: "Export blank template" described from its label only.
- **pb_pay**: whether a review's budget or limits can be changed after it starts (so the text never suggests it);
  the Vietnamese bar may print "132triệu ₫" without a space.
- **pb_payslip_review**: line names, codes and order depend on each scheme ("might read"); "Pay on hold" counts
  only where pay delivery is installed.

## 4. Three best and three weakest (for the designer)

Best: Records › Undo (a real rule, told through a two-person example), Time clocks › Days missing a check-out (a
mechanism a novice would never guess, and what to do), Pay review › scores (a trap that silently overwrites typed
rises). Weakest: Payslips › breakdown (must stay generic: every scheme names its lines differently), Import ›
Lines (mostly a definition, thin example), Statutory filings › company line (thin, and may not even be visible on
the embedded page).

#### Best — `pb_records` records.undo ("Undo") — note_kind `know`

- **plain (EN)**

> Undo puts back the values that one change replaced. You find it beside each change in History, and on the small message that appears just after you apply.
>
> It only puts back a value that is still the way that change left it. If somebody has changed the same value again since, Undo leaves it alone and tells you so.
>
> A change that has not been saved yet has nothing to put back. If it is waiting for approval, it shows See the request instead. If it is set to start on a later day, it shows Cancel.

- **plain (VI)**

> Hoàn tác đặt lại các giá trị mà một thay đổi đã thay thế. Bạn thấy nút này cạnh mỗi thay đổi trong Lịch sử, và trên thông báo nhỏ hiện ra ngay sau khi bạn áp dụng.
>
> Nó chỉ đặt lại một giá trị nếu giá trị đó vẫn đúng như lúc thay đổi để lại. Nếu sau đó có người đã sửa lại chính giá trị ấy, Hoàn tác sẽ giữ nguyên và báo cho bạn biết.
>
> Một thay đổi chưa được lưu thì chưa có gì để đặt lại. Nếu nó đang chờ phê duyệt, nó hiện nút Xem yêu cầu thay vào đó. Nếu nó được hẹn bắt đầu vào một ngày sau, nó hiện nút Hủy.

- **example (EN)**

> On 14 December you raised the wages of An and Bình from 15,000,000 ₫ to 16,000,000 ₫. On 15 December a colleague changed Bình's wage again, to 17,000,000 ₫. You press Undo on your change. An's wage goes back to 15,000,000 ₫. Bình's stays at 17,000,000 ₫, and the message says 1 was changed by somebody else since and was left alone.

- **example (VI)**

> Ngày 14/12, bạn tăng lương của An và Bình từ 15.000.000 ₫ lên 16.000.000 ₫. Ngày 15/12, một đồng nghiệp lại đổi lương của Bình thành 17.000.000 ₫. Bạn bấm Hoàn tác trên thay đổi của mình. Lương của An trở về 15.000.000 ₫. Lương của Bình giữ ở 17.000.000 ₫, và thông báo ghi 1 giá trị đã bị người khác sửa sau đó nên được giữ nguyên.

- **note (EN)**

> Undo does not wait for approval. It happens at once, because it only puts back values that were already approved. It is written in History as a line of its own, tagged Undo.

- **note (VI)**

> Hoàn tác không phải chờ phê duyệt. Nó xảy ra ngay, vì nó chỉ đặt lại những giá trị đã được duyệt trước đó. Nó được ghi trong Lịch sử thành một dòng riêng, có nhãn Hoàn tác.

#### Best — `pb_clock` wfclocks.missing ("Days missing a check-out") — note_kind `mistake`

- **plain (EN)**

> A check-out is the punch a person makes when they leave work. This list shows days where someone punched in, and then did not punch again until a later day. It usually means they forgot to punch when they left.
>
> The system cannot leave that day open, because then the next days could not be counted. So it closes the forgotten day at its own check-in time. The day then counts as 0 hours until you fix it. The Check-in column shows when the person arrived.

- **plain (VI)**

> Giờ ra là lượt chấm một người thực hiện khi rời chỗ làm. Danh sách này cho thấy những ngày mà một người đã chấm vào, rồi không chấm lại cho tới một ngày sau. Thường là họ quên chấm khi ra về.
>
> Hệ thống không thể để ngày đó mở mãi, vì như vậy các ngày sau sẽ không tính được. Vì thế nó đóng ngày bị quên ngay tại giờ vào của chính ngày đó. Ngày đó được tính 0 giờ cho tới khi bạn sửa. Cột Giờ vào cho biết người đó đến lúc mấy giờ.

- **example (EN)**

> Lan punches in at 07:55 on Friday 11 December 2026 and forgets to punch out. Her next punch is at 08:02 on Monday 14 December. The system closes Friday at 07:55, so Friday counts 0 hours. Lan's manager confirms she left at 17:00. You press Fix this day and ask for a correction from 07:55 to 17:00. Once it is approved, Friday counts those hours.

- **example (VI)**

> Lan chấm vào lúc 07:55 thứ Sáu ngày 11/12/2026 và quên chấm ra. Lượt chấm tiếp theo của Lan là 08:02 thứ Hai ngày 14/12. Hệ thống đóng ngày thứ Sáu lúc 07:55, nên thứ Sáu được tính 0 giờ. Quản lý của Lan xác nhận Lan về lúc 17:00. Bạn bấm Sửa ngày này và gửi yêu cầu điều chỉnh từ 07:55 đến 17:00. Khi yêu cầu được duyệt, thứ Sáu được tính số giờ đó.

- **note (EN)**

> Leaving these days as they are. The person is counted 0 hours for the day, so their pay can come out too low. Fix every day on this list before the week is closed. A row that shows Correction filed is already on its way.

- **note (VI)**

> Để nguyên những ngày này. Người đó bị tính 0 giờ cho ngày ấy, nên lương của họ có thể bị thấp hơn thực tế. Hãy sửa mọi ngày trong danh sách này trước khi chốt tuần. Dòng nào hiện Đã gửi điều chỉnh là đã đang được xử lý.

#### Best — `pb_pay` payreview.scores ("Scores") — note_kind `mistake`

- **plain (EN)**

> A score says how well a person did this year, for example Needs support, Doing well or Outstanding. Usually their manager gives it.
>
> The review uses the score to suggest each person's rise. It does this with the guidance, a table your company sets up. The table gives a suggested rise for each score, and for where the person's pay sits in their pay band today.
>
> This line appears only when some people have no score yet. It tells you how many. For them the guidance used the middle score, so their suggested rise is only a stand-in until someone scores them. Each of these people also has a note on their row.

- **plain (VI)**

> Điểm đánh giá cho biết một người đã làm việc tốt đến đâu trong năm, ví dụ Cần hỗ trợ, Làm tốt hay Xuất sắc. Thường thì người quản lý của họ chấm điểm.
>
> Đợt xét lương dùng điểm này để gợi ý mức tăng cho từng người. Việc này dựa vào Hướng dẫn, một bảng công ty bạn thiết lập. Bảng cho một mức tăng gợi ý theo từng điểm, và theo vị trí lương hiện tại của người đó trong khoảng lương của họ.
>
> Dòng này chỉ hiện khi còn người chưa có điểm. Nó cho biết có bao nhiêu người như vậy. Với họ, Hướng dẫn đã dùng điểm ở giữa, nên mức tăng gợi ý của họ chỉ là tạm thời cho tới khi có người chấm điểm. Dòng của mỗi người này cũng có một ghi chú.

- **example (EN)**

> The review has 40 people. Chi, Dũng and Giang have no score, so the line says "3 people have not been scored, so the guidance used the middle for them." The guidance treated all three as Doing well, and suggested 5% each. Chi's manager then scores Chi as Outstanding. The system looks up the guidance again. In your table that is 8%, so Chi's rise changes to 8%, and the line now says 2 people.

- **example (VI)**

> Đợt xét lương có 40 người. Chi, Dũng và Giang chưa có điểm, nên dòng này ghi "3 người chưa được chấm điểm, nên hướng dẫn đã dùng mức giữa cho họ." Hướng dẫn coi cả ba người là Làm tốt và gợi ý mỗi người tăng 5%. Sau đó người quản lý của Chi chấm Chi là Xuất sắc. Hệ thống tra lại Hướng dẫn. Trong bảng của bạn, mức đó là 8%, nên mức tăng của Chi đổi thành 8%, và dòng này giờ ghi 2 người.

- **note (EN)**

> Typing rises by hand before the scores are in. When a person gets a score, their row goes back to the rise the guidance suggests, and a rise you typed on that row is replaced. Paste scores and Read scores in do this for every row at once. So add all the scores first, and change rises by hand afterwards.

- **note (VI)**

> Nhập mức tăng bằng tay trước khi có điểm. Khi một người được chấm điểm, dòng của họ quay về mức tăng mà Hướng dẫn gợi ý, và mức tăng bạn đã nhập ở dòng đó bị thay thế. Dán điểm đánh giá và Đọc điểm đánh giá vào làm việc này cho mọi dòng cùng lúc. Vì vậy hãy thêm hết điểm trước, rồi mới đổi mức tăng bằng tay.

#### Weakest — `pb_payslip_review` payslips.breakdown ("Salary breakdown") — note_kind `do`

- **plain (EN)**

> This is the payslip you picked in the list, line by line. It shows how the person's take-home pay was worked out.
>
> Each line has a name, a short code and an amount. The names and codes come from the rules of the person's payroll scheme, which is the group of staff paid together under the same rules. So they differ from one company to another. Usually you see first what was earned, then what was taken out, and at the end the take-home pay. An amount below zero is shown in red; it is usually money taken out of the pay.
>
> If the box says "No computed lines yet.", the pay for this payslip has not been worked out.

- **plain (VI)**

> Đây là phiếu lương bạn chọn trong danh sách, từng dòng một. Nó cho thấy lương thực nhận của người đó được tính ra như thế nào.
>
> Mỗi dòng có một tên, một mã ngắn và một số tiền. Tên và mã lấy từ các quy tắc của chương trình lương của người đó, tức là nhóm nhân viên được trả lương cùng nhau theo cùng quy tắc. Vì vậy chúng khác nhau giữa các công ty. Thường thì bạn thấy trước hết những khoản làm ra, sau đó những khoản bị trừ, và cuối cùng là lương thực nhận. Số tiền âm (nhỏ hơn 0) được hiển thị màu đỏ; đó thường là khoản bị trừ khỏi lương.
>
> Nếu ô này ghi "Chưa có dòng tính toán nào.", lương của phiếu này chưa được tính.

- **example (EN)**

> You pick An's payslip. The lines might read: Basic wage 15,000,000 ₫, lunch allowance 1,000,000 ₫, gross pay 16,000,000 ₫, insurance -1,500,000 ₫ in red, income tax -500,000 ₫ in red, and net pay 14,000,000 ₫. So An earned 16,000,000 ₫, 2,000,000 ₫ was taken out, and An receives 14,000,000 ₫.

- **example (VI)**

> Bạn chọn phiếu lương của An. Các dòng có thể là: Lương cơ bản 15.000.000 ₫, phụ cấp ăn trưa 1.000.000 ₫, tổng thu nhập 16.000.000 ₫, bảo hiểm -1.500.000 ₫ màu đỏ, thuế thu nhập -500.000 ₫ màu đỏ, và thực nhận 14.000.000 ₫. Vậy An làm ra 16.000.000 ₫, bị trừ 2.000.000 ₫, và nhận 14.000.000 ₫.

- **note (EN)**

> You cannot change a line here. If a line is wrong, find out why: either a rule in the payroll scheme or a figure in the month's pay data. Correct that, then work out the pay run again. The payslip is then worked out afresh.

- **note (VI)**

> Bạn không sửa được một dòng ở đây. Nếu một dòng sai, hãy tìm nguyên nhân: hoặc là một quy tắc trong chương trình lương, hoặc là một số liệu trong dữ liệu lương của tháng. Sửa chỗ đó, rồi tính lại đợt lương. Phiếu lương sẽ được tính lại từ đầu.

#### Weakest — `pb_import` import.total_lines ("Lines") — note_kind `know`

- **plain (EN)**

> Pay data are this period's figures for each person, such as the days they worked, their overtime hours or a bonus. A batch is one load of pay data: one file you uploaded, or one pull from a connected system.
>
> Lines is the number of rows that were read into this batch. Usually one row is one person. The header row with the column names is not counted.

- **plain (VI)**

> Dữ liệu lương là các con số của kỳ này cho từng người, ví dụ số ngày đã làm, số giờ tăng ca hay một khoản thưởng. Một đợt nhập là một lần nạp dữ liệu lương: một tệp bạn đã tải lên, hoặc một lần lấy dữ liệu từ hệ thống đã kết nối.
>
> Dòng là số dòng đã được đọc vào đợt nhập này. Thường mỗi dòng là một người. Dòng tiêu đề chứa tên các cột không được tính.

- **example (EN)**

> You load the December 2026 file for Payobook Logistics. Under its header row it has one row for each of your 48 staff. Lines shows 48.

- **example (VI)**

> Bạn nạp tệp tháng 12/2026 của Payobook Logistics. Bên dưới dòng tiêu đề, tệp có mỗi nhân viên một dòng, tổng cộng 48 người. Cột Dòng hiện 48.

- **note (EN)**

> Lines counts every row, good or bad. Read it together with Matched and Errors beside it. If Lines is 48 but Matched is 45, three rows are not tied to a person yet.

- **note (VI)**

> Cột Dòng đếm mọi dòng, dù tốt hay có vấn đề. Hãy đọc nó cùng với cột Đã khớp và Lỗi bên cạnh. Nếu Dòng là 48 mà Đã khớp chỉ là 45, thì có ba dòng chưa gắn với người nào.

#### Weakest — `pb_govt_reports` govreports.company_line ("Statutory filings for") — note_kind `know`

- **plain (EN)**

> The line under the page title. It tells you whose reports you are looking at: the company you are working in, and the country whose reports are shown.
>
> Statutory means required by law. Statutory filings are the reports the law says a company must send to government offices.

- **plain (VI)**

> Dòng nằm dưới tiêu đề trang. Nó cho bạn biết bạn đang xem báo cáo của ai: công ty bạn đang làm việc, và quốc gia có các báo cáo đang hiển thị.
>
> "Theo luật định" nghĩa là do luật bắt buộc. Hồ sơ theo luật định là các báo cáo mà luật yêu cầu công ty phải gửi cho cơ quan nhà nước.

- **example (EN)**

> You are working in Payobook Logistics, a company in Vietnam. The line reads: Statutory filings for Payobook Logistics · Vietnam. To make reports for another company, switch company first. The line then shows that company's name.

- **example (VI)**

> Bạn đang làm việc trong Payobook Logistics, một công ty ở Việt Nam. Dòng này ghi: Hồ sơ theo luật định cho Payobook Logistics · Vietnam. Để làm báo cáo cho công ty khác, hãy đổi công ty trước. Khi đó dòng này hiện tên công ty kia.

- **note (EN)**

> Each company sends its own reports. Before you make a file, check that this line names the company you mean.

- **note (VI)**

> Mỗi công ty nộp báo cáo riêng của mình. Trước khi tạo tệp, hãy kiểm tra dòng này có đúng tên công ty bạn muốn không.

## 5. Existing manifest text found wrong about the screen (left unchanged unless noted)

Approvals / Approval Matrix (`pb_approval_config`):
1. **approvals.route `values.bad` = "Sent back or turned down"**: a turned-down step is written `done`
   (`biz_approval_workflow/models/engine.py` `_do_reject`, step status 'done'), so it shows green "Decided". The
   red "bad" dot is a step that was sent back OR is stuck (`inbox_facade.py` `_card`: blocked / returned). The new
   `values_when.bad` says the truth; the label itself should read e.g. "Sent back or stuck".
2. **matrix.needs_people `how`** "Counts the places a published route cannot find a person for": the screen never
   draws that per-row count (`needs_people` is sent by `_matrix_row` but no template reads it). What the reader
   sees is the number of PROCESSES in that state (status chip, and the banner from `get_matrix` `attention`).
3. **matrix.needs_people `if_changed`** "Requests already stopped then move on": they do not. Naming somebody
   changes new requests only (`people.xml:198`); a stuck request moves when someone who sets up approvals presses
   "Try again now it is set up" (`inbox.xml:645`, `engine.repair`). The new note says so.
4. **matrix.applies `if_changed`** "Use the small 'Where this applies' button on the row to give one part of the
   business its own route": that drawer is view-only — the matrix passes `scopeKey=''` and `embedded`, and the
   panel's Change button needs a scope and a non-embedded panel (`matrix_room.xml:466-470`,
   `scheme_panel.js:135`, `scheme_panel.xml` Change button).

Home (`pb_dashboard`):
5. **needs_you `values`** lack `clock_alerts`, a real seventh chip ("time-clock alerts", `home_data.py:43`
   NEEDS_ORDER, `pb_dashboard.js` NEEDS). No `values_when` could be added for it (the gate rejects a value the
   manifest does not list).
6. Not manifest text, but noticed: Average net per person divides the net of same-currency runs by the people of
   ALL runs that month, foreign-currency runs included (`home_data.py` `_home_months`: `people` from
   `_home_month_people(runs.ids)`, `net` only from `money[...]['money']`), so it reads low when a run is in
   another currency. The chart's subtitle says "completed pay runs", but unfinished runs and the month in progress
   are drawn too.

From the other modules (fork findings, each checked against the cited lines when quoted):
7. **pb_formula_studio formula.on_payslip `if_changed`** "the amount is still computed and counted": unticked, no
   payslip line is made (`hr_payslip_formula.py:942`), so it drops out of every total that adds up lines.
8. **pb_formula_studio value_kind old `choices_when.money`** "the only type that can be added to or taken off net
   pay": decimal and whole numbers can be too (`value_kind_classifier.py:111`) — replaced in the rewrite.
   **pay_role `filled_by`** says the same ("Only an amount…") — left as is.
9. **pb_formula_studio sample `if_changed`** "follows … the sample you pick": the Connections screen has no
   sample picker; it uses the scheme's first sample (`pb_formula_studio.py:1364`).
10. **pb_formula_studio report_group `filled_by`** lists five automatic groups; the code also writes "Mixed" and
    "Needs review" (`treatment_classification.py:13`).
11. **pb_time_hub timeline `how`** ("one row per person … a bar for each stretch worked"): the tab now mounts the
    period review calendar (`time_hub.xml:43-45`). **week_grid**: the tab says "Hours grid" (`time_hub.js:139`),
    is read-only (`time_review.py:1`), and hours are typed through "Edit weekly entries"; the gate passes only
    because "Week Grid" survives in `pb_clock/static/src/xml/clock_lens.xml:208`. **exceptions `if_changed`** "the
    count drops as you fix each entry": it drops only when a correction is approved.
12. **pb_import matched `how`** "pick the person or add them as new": an uploaded file is one-time only
    (`pb_updates/models/updates_monthonly.py:1-36`) and never creates anyone; "Create as new employee" ends in a
    row error at commit (`payroll_import_batch.py:1606-1614`). **errors** does not say skipped rows count as errors
    (`payroll_import_line.py:301-305`).
13. **pb_statutory employee / employer / ceiling `used_by`** point at `hr_employee_vietnam.py:_compute_insurance_cost`,
    deleted 2026-11-22 (comment at `hr_employee_vietnam.py:87-94`) — the cause of 3 of the 13 gate errors.
    **before.why** and **contributions `if_changed`** suggest payslips pick up policy rates and that recomputing a run
    applies a new rate; no such code exists in the repo.
14. **pb_govt_reports tax_returns**: "Tax returns" comes from data (`pb_form_lines/models/fund_form.py:39`), and the
    `gr-forms` anchor is set at run time (`govt_reports.xml:36`) — the cause of 3 gate errors; its `how` says
    "monthly", but the Vietnam form is quarterly from July 2026 (`pb_form_lines/data/forms_vn.xml:12`). The
    **Generate action** says it opens with "the month you picked"; the new flow takes the latest month with
    payslips (`govt_reports.js:121-129`, `_default_period`).
15. **pb_records person `how`** "one row for each person you picked": rows are the people matching the filters
    and search (`search_page` / `_matching`). **history `how`** "Every change": the screen asks for the newest 20.
16. **pb_pay fairness `how`** "whether the proposed rises treat people in the same position alike": the line is the
    women / men pay gap, level by level, needing at least 5 of each (`pb_pay_review.py:928-975`,
    `pb_pay_fairness.py:513-582`).
17. **pb_payslip_review need_review `how`** leaves out held pay ("Pay on hold", `review_flags.py:161-174`). Possible
    code issues (not text): Net / Gross totals always print ₫ whatever the run's currency (`payslip_review.js`
    `vnd()`); rejected payslips may be added into the totals (`pb_payslip_review.py:248-262`); Gross total may
    count a subtotal and its parts twice (`:409-417`) — the new text makes no claim either way.

Translations outside scope (untouched): `pb_attendance_flow/i18n/vi_VN.po` has machine translations ("Missing
punch" → "Cú đấm thiếu", "Import punches" → "Cú đấm nhập khẩu", "Missing check-out" → "Thiếu trả phòng");
`pb_statutory/i18n/vi_VN.po` translates the "Scheme" column as "sơ đồ" and "Insurance policies" as "Hợp đồng
bảo hiểm"; `pb_time_hub`'s period review has no Vietnamese at all.

## 6. White-label, names, data

No "Odoo" in any new text (the check fails on it; 0 hits). No "RIZE", no real customer: examples use An, Bình,
Chi, Dũng, Giang, Hà, Lan, Minh and "Payobook Logistics". No passwords or customer data touched. Role names in
examples are the real catalogue names (Payroll manager, HR lead, Finance approver; VI from the module's `.po`).

## 7. How the work was split

The 78 fields were written in four parallel slices inside this worktree (formula studio; clock + time hub +
import; statutory + filings + records; pay review + payslips), plus approvals and Home by the lead, each slice
reading its own screens' code and `.po`. The lead ran the checks across all 11, read back the ten fields above,
fixed the one overstated leave sentence, and made every commit.
