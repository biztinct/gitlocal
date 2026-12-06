# Batch 1 · People › Employees › Profile

Open someone from Employees and point at a label on Profile. Its card explains the value for that person. Monthly wage on the Employees board still explains the total for the workforce.

Ten tiles gained help in English and Vietnamese. Each has an example, a note, and an explanation of where the value comes from and what happens if the underlying record changes. No typed fields, lessons or ready-made answers changed. The translation tool recorded all 57 newly exported rows for these cards. The earlier translation queue still has 714 rows.

## What Chrome reached

The checks used a separate copy of the demo database with scheduled jobs, outgoing mail and the AI connection switched off. The two populated records were the first employee in the roster and demo employee 9403. The test copy omitted payslip lines. Opening a card did not require sending employee details to PayAI.

| Label | Where it appeared | Result on the test copy |
|---|---|---|
| Monthly wage | First roster employee | Card and example opened in English and Vietnamese |
| Department | Both employees | Card and example opened in English and Vietnamese |
| Manager | Both employees | Card and example opened in English and Vietnamese |
| Cost centre | Employee 9403 had a cost centre on the current contract | Card and example opened in English and Vietnamese. Tile absent on the first employee |
| Joined | Both employees | Card and example opened in English and Vietnamese. Tapped the help button at 390 px |
| Email | Both employees | Card and example opened in English and Vietnamese |
| Phone | Both employees | Card and example opened in English and Vietnamese |
| Structure | First employee had a named payroll structure | Card and example opened in English and Vietnamese. Tile absent on the second employee |
| Contract dates | Current contract present | Card and example opened in English and Vietnamese |
| On record | Both employees | Card and example opened in English and Vietnamese |

At 1,440 px the floating card was in front of the panel. At 390 px the Joined card extended from 12 to 378 px with no horizontal page overflow. With the Guide off, nine tile labels were visible and none had a marker. The existing Chrome testing session was reused. No screenshot file was saved.

## Wording and evidence

The contract supplies the wage. Its visibility also depends on who is looking. The phone tile looks for a work phone first and falls back to mobile. The date on Joined can fall all the way back to the day someone created the employee record. An earlier code comment says the opposite. The help follows the calculation.

The practice Employees page shows a contract drawer. Five of the employee Profile labels do not appear on that practice page. They are recorded as explicit exceptions in the practice-page check. The real employee labels still have to match the product template and Vietnamese screen words.

## Checks

The offline checks reported the same 13 existing issues before and after. All 109 field cards passed the bilingual text checks. The seven Learn browser-code suites passed (198, 29, 95, 109, 127, 118 and 107 checks). The five PayAI suites kept their earlier results, including the existing failing arrival check. Generating the Learn content produced no file changes. The Vietnamese language file was byte-identical. The Vietnamese overwrite guard checked 138 stored values on the demo database, with zero reworded or unexpected model terms. Both wording-tool suites passed. The jargon audit found seven unexplained terms in older People cards and none in the ten new cards. A new regression check covers editing a line containing both a curly apostrophe and Vietnamese accents.

## Remaining work and limits

The check covered the Profile summary tiles. Header chips, the progress strip, bank and insurance indicators and the other employee tabs are still open. No one edited a real employment contract, wage or joining date to test the examples. A Vietnamese-language browser check confirms the text shown. An independent native-speaker review has not taken place. The older Headcount card still says that the list stops at 240 people. The current screen loads 60 at a time and can fetch more. That correction belongs with the older People cards.

## Six cards from this batch

### Strongest examples

#### Joined

Explains how a record can show a later date than the person actually joined.

**English**

> This is the best date the employee record can give you for when the person joined. Check where it came from if the exact day matters.

> Lan joined on 1 December 2026. You add her record on 5 December and enter 1 December as her joining date. Joined shows 1 December.

> If the record has no joining date and no contract start date, you may see the day someone created the employee record. The person may have started earlier.

> The panel first looks for the recorded joining date. Next it looks for the first contract date, then the earliest start date among the contracts. Its last choice is the day the record was created.

> The panel also uses this date for Tenure, the length of time the person has worked here. Correcting the joining date can change both figures.

**Tiếng Việt**

> Đây là ngày vào làm mà bảng xác định được từ thông tin trong hồ sơ nhân viên. Nếu cần biết chính xác ngày đầu tiên đi làm, bạn hãy kiểm tra ngày này lấy từ đâu.

> Lan bắt đầu làm việc ngày 1/12/2026. Ngày 5/12 bạn thêm hồ sơ và ghi ngày vào làm là 1/12. Ô này hiện ngày 1/12.

> Nếu hồ sơ không có ngày vào làm và cũng không có ngày bắt đầu hợp đồng, bạn có thể thấy ngày tạo hồ sơ. Nhân viên có thể đã đi làm từ trước đó.

> Bảng này tìm ngày vào làm đã ghi trước tiên. Nếu thiếu, bảng dùng ngày hợp đồng đầu tiên trong hồ sơ, rồi mới tìm ngày bắt đầu sớm nhất trong các hợp đồng. Cuối cùng, bảng dùng ngày tạo hồ sơ.

> Bảng cũng dùng ngày này để tính thâm niên, tức thời gian nhân viên đã làm việc tại công ty. Khi sửa ngày vào làm, bạn có thể thấy cả ngày và thâm niên thay đổi.

#### Phone

Explains which of two saved numbers a reader will see.

**English**

> Look here for a number you can use to call this employee. The panel shows the work phone first. If it is empty, you see the mobile number instead.

> An has a mobile number on file. You add his work phone as well. The next time you open his profile, Phone shows the work number.

> If both numbers are empty, you see a dash.

> Both numbers come from the employee record.

> If you remove the work phone, the mobile number will show in its place if one is recorded.

**Tiếng Việt**

> Bạn xem ở đây để tìm số điện thoại liên hệ với nhân viên. Bảng ưu tiên số điện thoại công việc. Nếu ô đó trống, bảng dùng số di động.

> Hồ sơ của An đã có số di động. Bạn bổ sung số điện thoại công việc. Lần sau khi mở hồ sơ của An, bạn sẽ thấy số điện thoại công việc ở đây.

> Nếu cả hai số đều để trống, bạn sẽ thấy dấu gạch ngang.

> Cả hai số đều lấy từ hồ sơ nhân viên.

> Nếu bạn xóa số điện thoại công việc, ô này sẽ hiện số di động nếu hồ sơ có ghi số đó.

#### Contract dates

Separates the current contract from the employee’s first day.

**English**

> These are the dates on the employee’s current contract, the agreement that sets out their work and pay. Read the start date on the left and the end date on the right.

> Lan joined the company in 2025. Her current contract starts on 1 December 2026. You see the December date here even though Lan worked for the company before then.

> If you see “no end date”, this contract has no finish date recorded.

> Both dates come from the current contract shown for this person.

> If you extend this contract, the new end date will show here when you reopen the profile.

**Tiếng Việt**

> Đây là các ngày ghi trong hợp đồng hiện tại của nhân viên. Hợp đồng là thỏa thuận về công việc và tiền lương. Bên trái là ngày bắt đầu, bên phải là ngày kết thúc.

> Lan đã vào công ty từ năm 2025. Hợp đồng hiện tại của Lan bắt đầu ngày 1/12/2026. Ô này hiện ngày 1/12/2026 dù Lan đã làm ở công ty từ trước.

> Nếu ô này cho biết chưa có ngày kết thúc, hợp đồng hiện tại chưa ghi ngày đó.

> Cả hai ngày đều lấy từ hợp đồng hiện tại của nhân viên.

> Khi bạn gia hạn hợp đồng này rồi mở lại hồ sơ, ô này sẽ hiện ngày kết thúc mới.

### Examples with less detail

#### Department

A simple team name illustrates one saved value.

**English**

> Use this to see which part of the company the employee belongs to. This is the department saved on their employee record.

> An and Bình both work at Payobook Foods. An’s record says Packing and Bình’s says Sales. Open An’s profile and you see Packing.

> When no department has been chosen, the panel shows the employee as unassigned.

> The name comes from the department selected for this person.

> If Lan moves from Sales to Packing, her profile shows Packing once her employee record has been updated.

**Tiếng Việt**

> Bạn xem ở đây để biết nhân viên thuộc bộ phận nào trong công ty. Đây là phòng ban đã ghi trong hồ sơ của họ.

> An và Bình cùng làm việc ở Payobook Foods. Hồ sơ của An ghi bộ phận Đóng gói, còn hồ sơ của Bình ghi bộ phận Kinh doanh. Khi mở hồ sơ của An, bạn sẽ thấy Đóng gói.

> Nếu chưa ai chọn phòng ban cho nhân viên, ô này cho biết họ chưa được xếp vào phòng ban nào.

> Tên này lấy từ phòng ban đã chọn cho nhân viên.

> Nếu Lan chuyển từ Kinh doanh sang Đóng gói, hồ sơ của Lan sẽ hiện Đóng gói sau khi thông tin phòng ban được cập nhật.

#### Manager

The example names the reporting relationship. It does not cover changes in approval responsibility.

**English**

> This is the person the employee reports to. Look here when you need the name of their manager.

> Lan manages Minh. Lan’s name appears under Manager when you open Minh’s profile.

> A dash means there is no manager recorded here. It does not tell you who else you should contact.

> The panel reads the manager’s name from the employee record.

> If someone else takes over as manager, update the employee record. The new manager’s name will then appear here.

**Tiếng Việt**

> Đây là người quản lý trực tiếp của nhân viên. Khi cần biết nhân viên báo cáo cho ai, bạn xem tên ở đây.

> Lan quản lý Minh. Khi mở hồ sơ của Minh, bạn sẽ thấy tên Lan ở ô Quản lý.

> Dấu gạch ngang cho biết hồ sơ chưa ghi người quản lý. Bạn chưa thể dựa vào ô này để biết nên liên hệ với ai.

> Bảng này lấy tên người quản lý từ hồ sơ nhân viên.

> Nếu nhân viên đổi quản lý, hãy cập nhật người quản lý trong hồ sơ nhân viên. Sau đó bạn sẽ thấy tên người quản lý mới ở đây.

#### Email

The example distinguishes the two addresses without showing a real address.

**English**

> Look here for the email address recorded for work. Use it when you need to contact this employee at work.

> Lan has given the company a personal email and a work email. When you open her profile, Email shows her work address.

> A dash means the work email is empty. The panel does not look up a personal address to fill the gap.

> This comes from the work email on the employee record.

> If you update the work email on the employee record, the new address appears here when you reopen the profile.

**Tiếng Việt**

> Khi cần gửi thư cho nhân viên về công việc, bạn xem địa chỉ email công việc đã ghi ở đây.

> Lan đã cung cấp cả email cá nhân và email công việc. Khi bạn mở hồ sơ của Lan, ô Email hiện địa chỉ dùng cho công việc.

> Dấu gạch ngang cho biết hồ sơ chưa có email công việc. Bảng không tự điền email cá nhân vào chỗ trống này.

> Địa chỉ này lấy từ mục email công việc trong hồ sơ nhân viên.

> Khi bạn cập nhật email công việc trong hồ sơ nhân viên rồi mở lại bảng này, ô Email sẽ hiện địa chỉ mới.


## Release

Released commit `cbb8e70d5` in `pbrel-20261206-110657-50196`. Versions were People 19.0.1.3.8, Employee Vault 19.0.1.6.6 and Learn 19.0.20.13.3. All five upgrades exited successfully with zero logged errors. The 216 repository custom modules present in the server addons directory matched the checkout by content.

All three installed versions matched on payobook, payobook_template, p0clone, rize and sudima. Each site passed its availability check. The demo site was the only live site walked in Chrome. Its Profile cards opened for all ten labels across the two records. On Cost centre, all three tabs showed their own text. At 1,440 px the lowest measured text contrast on that card was 5.90 to 1. No horizontal overflow appeared. Chrome logged one warning about the existing app icon size and no errors on the first demo page. The Guide was on in four databases. The clone named p0clone has no saved Guide setting, so its default is off.

The test copy and its temporary login were removed. The release took 478 seconds end to end, including 464 seconds of service downtime. Hover and keyboard-focus contrast for each action were not measured.
