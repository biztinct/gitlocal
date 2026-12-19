# Batch 4 · People and the employee panel

On People, point at the bank, tax and insurance labels in the employee’s Profile. The card explains what the panel checked. The same help is available for Paid by, Advance and Safety group. In the People list, seven earlier cards now explain their figures or controls in more detail.

The old help said someone with an ended contract would be left out of the next pay run. The run checks dates, so someone who has since left can still have a payslip for work earlier in the pay period. The old headcount explanation also used the wrong list size. The screen initially loads 60 people and can show more in groups of up to 60. Headcount covers all active employees in the selected companies.

## What opened in Chrome

| Where | What was checked on the test copy |
|---|---|
| Bank, Tax and Insurance | All three opened on a populated employee profile in English and Vietnamese. On a Vietnam payroll record, the headings reflected whether the panel could find the tax number and establish the social insurance setting. |
| Paid by and Advance | Opened Paid by on the first record. On a second employee who had separate advance rules, both explanations opened in English and Vietnamese. |
| Safety group | Opened in both languages. A small label was added to the screen markup so the Guide can tell this group apart from the work site beside it. |
| Guide off | Opened the employee panel. Three bank, tax and insurance chips were present and no Guide markers were present anywhere on the screen. |
| Phone and desktop | On a 390 px phone, pressing the Vietnamese Bank marker opened a card from 12 to 378 px. On a 1,440 px desktop, the Vietnamese insurance card reached from 1,036 to 1,408 px. Neither page overflowed horizontally. |

## Wording and checks

The employee panel now has 16 cards, including the 10 Profile tiles from the first release. The translation ledger recorded 60 reviewed rows across the People wording changes. The programme translation queue stood at 705 after this batch. No lessons or ready-made answers changed. All 173 field cards passed the field text check. The jargon check found two uses of “scheme” in the People material and both had an explanation. The source check fell from 13 earlier findings to 12 when the Contracts count was traced to the code that actually sets its date range. A regression check confirmed that the source check detects a missing employee status label.

All seven Learn test suites passed. Four PayAI suites passed and the fifth kept its existing arrival-check failure. The content generation and repeat check passed. The Vietnamese overwrite check sampled 680 live values and found no changed translation among the matching entries in People, Learn and Training.

## Limits

The Vietnamese screen kept English words in “Ngân hàng on file”, “PIT number missing” and “SI: Review required”. The help explains the meanings in Vietnamese. The profile test did not edit bank details, insurance enrolment or pay rules. It did not exercise every account permission, employee tab or hover and keyboard-focus contrast state. There has been no independent native-speaker review.

## Release

Commit `6bbc78de7` shipped in `pbrel-20261206-123158-90662`. People 19.0.1.3.9, Learn 19.0.20.13.6 and Training 19.0.1.15.1 were verified on payobook, payobook_template, p0clone, rize and sudima. All five upgrades recorded zero errors. All installed custom-module versions matched the release, and all 216 deployed custom modules matched the released files. The template site answered internally. Its public address returned 404.

On the live demo, all six new cards opened in English on a populated employee record with separate advance rules. The four other sites received release and version checks. The other seven People cards had source and text checks in this batch. Their revised tabs were not all opened separately on the live demo.

## Wording samples

### Three strongest examples

#### Insurance

**English**

> For an employee on Vietnam payroll, SI means social insurance. This line shows whether the employee’s current contract says they take part. Review required means the panel could not establish a single answer for today. For other employees, Insurance follows the setting on the employee record.

> Minh has one current contract. It says Yes for social insurance. His status shows Yes even if his insurance number has yet to be recorded.

> Review required can mean there are two current contracts or the setting is missing. Check the contract before treating the person as enrolled or excluded.

> For Vietnam, the panel looks for one running contract covering today and one confirmed Yes or No for social insurance on it.

> After the contract setting is corrected, reopen the panel to check the answer.

**Tiếng Việt**

> Với nhân viên tính lương tại Việt Nam, BHXH là bảo hiểm xã hội. Dòng này cho biết theo hợp đồng hiện tại, nhân viên có tham gia BHXH hay không. Khi dòng này báo cần kiểm tra lại, bảng chưa tìm được một câu trả lời rõ ràng cho ngày hôm nay. Với nhân viên khác, mục Bảo hiểm hiển thị theo thiết lập trong hồ sơ nhân viên.

> Minh có một hợp đồng đang hiệu lực. Hợp đồng ghi Có ở mục bảo hiểm xã hội. Trạng thái của Minh hiện Có dù hồ sơ chưa ghi số bảo hiểm.

> Khi cần xem lại, có thể đang có hai hợp đồng cùng hiệu lực hoặc hợp đồng còn thiếu thông tin. Bạn kiểm tra hợp đồng trước khi kết luận người đó có tham gia hay không.

> Đối với Việt Nam, bảng tìm một hợp đồng đang có hiệu lực hôm nay và một câu trả lời Có hoặc Không đã xác nhận về BHXH trên hợp đồng đó.

> Sau khi sửa thông tin trên hợp đồng, bạn mở lại bảng để xem câu trả lời.

#### Bank

**English**

> This tells you whether this employee has a bank account number saved. If it says Bank missing, open their bank details to check what still needs filling in.

> An has a bank name on his record but the account number is blank. His panel still says Bank missing.

> A number on file can still contain a typing mistake. Check it against the details the employee gave you before using it to pay them.

> The panel looks for an account number on this employee’s record.

> Save the missing account number and reopen the panel to see Bank on file.

**Tiếng Việt**

> Dòng này cho biết hồ sơ nhân viên đã có số tài khoản ngân hàng chưa. Nếu thấy báo thiếu, bạn mở phần thông tin ngân hàng của người đó để xem cần bổ sung gì.

> Hồ sơ của An đã có tên ngân hàng nhưng còn trống số tài khoản. Bảng thông tin của An vẫn báo thiếu.

> Số tài khoản đã lưu vẫn có thể bị nhập sai. Trước khi chuyển lương, bạn đối chiếu số đó với thông tin nhân viên cung cấp.

> Bảng kiểm tra xem trên hồ sơ của người này đã có số tài khoản chưa.

> Sau khi lưu số tài khoản còn thiếu, bạn mở lại bảng để xem trạng thái đã có thông tin tài khoản.

#### Not payroll-ready

**English**

> This number tells you whose record needs a look before you prepare pay. The board checks whether the person has a bank account number and whether their current contract is running. Someone missing either or both counts once.

Press the number to see their names. Press it again to go back to everyone.

> The number is 4. You press it. You see Chi, who has no bank details, and Dũng, Giang and Hà, whose contracts have not started yet. You add Chi's bank account, and the number goes down to 3.

> Use the list to find the missing detail. To check whether a person was included in a particular pay run, open that run and look for their payslip.

> The board checks two things for each active employee. Is there a bank account number on the record? Is the current contract running, meaning it has started and is still in use? It counts the employee once if either is missing.

> After both an account number and a running contract are on the record, the person leaves this count.

**Tiếng Việt**

> Con số này cho biết bạn cần xem lại hồ sơ của những ai trước khi chuẩn bị trả lương. Bảng kiểm tra xem từng người đã có số tài khoản ngân hàng chưa và hợp đồng hiện tại có đang hiệu lực không. Dù thiếu một hay cả hai điều kiện, mỗi người cũng chỉ được tính một lần.

Bạn bấm vào số này để xem tên từng người. Bấm lần nữa để xem lại toàn bộ danh sách.

> Con số là 4. Bạn bấm vào. Bạn thấy Chi, người chưa có thông tin ngân hàng, và Dũng, Giang, Hà, những người có hợp đồng chưa bắt đầu. Bạn thêm tài khoản ngân hàng cho Chi, và con số giảm xuống 3.

> Bạn xem danh sách để biết hồ sơ còn thiếu gì. Nếu muốn biết một người có nằm trong đợt lương cụ thể hay không, bạn mở đợt lương đó và tìm phiếu lương của họ.

> Với mỗi nhân viên đang làm việc, bảng kiểm tra hai điều. Hồ sơ đã có số tài khoản ngân hàng chưa? Hợp đồng hiện tại đã bắt đầu và vẫn có hiệu lực không? Nếu thiếu một trong hai, bảng tính người đó một lần.

> Khi hồ sơ đã có cả số tài khoản và hợp đồng đang hiệu lực, người đó không còn nằm trong số này.

### Three that could be more specific

#### Paid by

**English**

> Read this line to find the set of pay rules that applies to this person’s regular pay. That set of rules is called a payroll scheme. If the line says Not covered by any scheme, no set of rules was found for this person.

> The warehouse team uses a set of pay rules called Warehouse monthly. If those rules apply to An, you see Warehouse monthly beside Paid by on An’s record.

> This is the name of a set of rules. To see how much the person earned in a particular month, open their payslip for that month.

> The panel uses the pay rules assigned to the person or to a group that covers them.

> If a different set of rules comes to apply to this person, the name shown here can change.

**Tiếng Việt**

> Bạn xem dòng này để biết bộ quy tắc nào áp dụng cho lương thường kỳ của người này. Bộ quy tắc đó gọi là chương trình lương. Nếu dòng này báo chưa thuộc chương trình nào, hệ thống chưa tìm thấy bộ quy tắc áp dụng cho người đó.

> Đội kho dùng bộ quy tắc mang tên Lương tháng kho. Nếu An thuộc diện áp dụng, bạn sẽ thấy Lương tháng kho ở dòng Trả lương theo trong hồ sơ của An.

> Đây là tên bộ quy tắc tính lương. Để xem người đó được hưởng bao nhiêu trong một tháng cụ thể, bạn mở phiếu lương của tháng đó.

> Bảng dùng bộ quy tắc lương được gán cho cá nhân hoặc cho nhóm có người đó.

> Nếu người này chuyển sang áp dụng bộ quy tắc khác, tên hiển thị ở đây có thể thay đổi.

#### Advance

**English**

> An advance is pay prepared ahead of the usual payday. When a separate set of rules covers an advance for this employee, its name appears here under Paid by.

> Lan’s regular pay uses Office monthly. Her advance uses Office mid-month. You see Office monthly on the first line and Office mid-month beside Advance.

> Seeing a name here tells you which rules apply. To check an actual amount, look at the payslip for the advance.

> The panel checks for separate mid-month pay rules that cover this employee.

> When there is no separate set of advance rules for the person, the panel leaves out this line.

**Tiếng Việt**

> Tạm ứng là khoản lương được chuẩn bị trước ngày trả lương thường lệ. Khi nhân viên có bộ quy tắc riêng để tính tạm ứng, tên bộ quy tắc đó hiện bên dưới dòng Trả lương theo.

> Lương thường kỳ của Lan dùng bộ Lương tháng văn phòng. Tạm ứng dùng bộ Tạm ứng giữa tháng. Dòng đầu hiện Lương tháng văn phòng, còn dòng Tạm ứng hiện Tạm ứng giữa tháng.

> Tên ở đây cho biết bộ quy tắc nào áp dụng. Để kiểm tra số tiền cụ thể, bạn xem phiếu lương của đợt tạm ứng.

> Bảng kiểm tra xem nhân viên này có thuộc bộ quy tắc riêng để tính lương giữa tháng không.

> Nếu người này không có bộ quy tắc riêng để tính tạm ứng, bảng sẽ không hiện dòng này.

#### Safety group

**English**

> This is the group used for the employee’s safety training. If you see the words by default, the company is in Vietnam and no group has been chosen for this person. The panel uses group 4, Other workers, in that case.

> Lan works for a company in Vietnam. Her employee record has no safety group, so her panel shows group 4 by default. When HR records group 2 for her, the panel shows group 2.

> The number identifies the group. To find out whether someone has finished their training, check their training record.

> The panel reads the safety group on the employee’s record. If that is blank, it checks which country the company is in.

> After HR saves a different group on the employee’s record, reopen the panel to check which group applies.

**Tiếng Việt**

> Đây là nhóm dùng để xác định việc đào tạo an toàn cho nhân viên. Nếu thấy ghi theo mặc định thì công ty ở Việt Nam và chưa chọn nhóm riêng cho người này. Khi đó, bảng dùng nhóm 4 dành cho những người lao động khác.

> Lan làm cho một công ty ở Việt Nam. Hồ sơ chưa ghi nhóm an toàn nên bảng hiện nhóm 4 theo mặc định. Khi bộ phận nhân sự ghi nhóm 2 vào hồ sơ của Lan, bảng sẽ hiện nhóm 2.

> Con số cho biết nhân viên thuộc nhóm nào. Muốn biết họ đã hoàn thành khóa học chưa, bạn xem hồ sơ đào tạo của họ.

> Bảng đọc nhóm an toàn trong hồ sơ nhân viên. Nếu mục này còn trống, bảng xét quốc gia của công ty.

> Khi bộ phận nhân sự đã lưu nhóm khác trong hồ sơ nhân viên, bạn mở lại bảng để xem nhóm đang áp dụng.
