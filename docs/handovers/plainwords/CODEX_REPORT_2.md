# Batch 2 · Joining

On Joining, you can point at any of the five counts or four steps to see who is counted. Open a person and point at a heading under What they sent. The card explains the actual section for the person’s country of work. It also explains the progress beside their name, the status beside each section, Copy link and Show a code.

## What Chrome reached

| On screen | Where | Result |
|---|---|---|
| All five numbers and four steps | Populated Joining board | All nine cards opened in English and Vietnamese. Pressing Invited still filtered the cards. |
| Status beside the person’s name, Copy link, Show a code and What they sent | Populated India record, Filling in | All four explanations opened in both languages. Both Copy link buttons had markers. Show a code still produced a code on a separate test invitation. |
| Personal details, Emergency contact, Bank account and Highest certificate | Populated India record | All four opened in both languages. The file section used its actual heading. |
| Identity, tax number, tax choice and insurance sections | India record and three test invitations for Vietnam, Indonesia and Singapore | All applicable headings opened in both languages, including Aadhaar, PAN, Tax regime, PTKP status, Self-help group fund, BPJS and Social insurance number. |
| Status beside each item | India record with both Sent and Not sent yet | Help opened in both languages. The title followed the status on the selected line. The other possible statuses were read in the code. |

The dedicated test copy had scheduled jobs, outbound mail and AI connections disabled. The phone check at 390 px opened Citizen ID card and number. Its edges were at 12 and 378 px, with no horizontal overflow. The board also fit at 1,440 px. With the Guide off, eight item headings were visible and no markers appeared.

## Checks and release

There are 24 new field cards, 161 newly recorded translation rows and 714 older translation rows still to review. No lessons or ready-made answers changed in this batch. The field text check passed for 133 cards. The jargon check found no unexplained term in Joining. The offline check reported the same 13 older source discrepancies. Generating the content and checking it again passed. The seven Learn test suites passed with 201, 29, 95, 109, 127, 118 and 107 checks. The five PayAI suites kept their earlier results, including the existing failing arrival check.

Commit `e926840dc` shipped in `pbrel-20261206-115548-73016`. Joining version 19.0.1.1.2 and Learn version 19.0.20.13.4 were verified on payobook, payobook_template, p0clone, rize and sudima. All five upgrades recorded zero errors. All five sites responded, and 216 custom modules on the server matched the released content. The release took 484 seconds, including 456 seconds of service downtime. An initial launch had an incorrectly formatted database list and exited before changing any site.

On the live demo, Ready for you to check, Aadhaar card and number, PAN card and number, and Bank account opened in Chrome. The Bank account card fit at 1,440 px. Text contrast was 15.08 to 1 for the title, 14.36 to 1 for the explanation and 7.18 to 1 for the example. Chrome reported one warning about the existing app icon and no errors.

## Limits and remaining work

The live browser walk used the demo site. The other four sites had release, availability and installed-version checks. The invitation forms, review actions, signed-paper actions, board row flags and other Joining controls still need their own help. Hiring’s second entrance was connected in the screen map but was not walked separately. The test did not change a real invitation, hire an employee or check every keyboard-focus and hover contrast state. There has been no independent native-speaker review.

## Wording samples

### Three strongest examples

#### joining in the next 30 days

**English**

> This counts people whose first day is due within 30 days and who still need to be added as employees. It includes people whose first day has already passed.

> Today is 1 December. Lan starts on 15 December. An was due to start on 30 November. If neither has been added as an employee, both count here.

> Pressing this number clears the board filters. The list can then include people whose first day is further away.

> The board checks the planned first day for people who are invited, filling in their details or waiting to be checked.

> Once a person has been added as an employee, they leave this count.

**Tiếng Việt**

> Đây là số người có ngày vào làm trong vòng 30 ngày tới mà bạn vẫn cần thêm vào danh sách nhân viên. Con số này cũng tính người đã qua ngày vào làm.

> Hôm nay là ngày 1/12. Lan sẽ vào làm ngày 15/12. An có lịch bắt đầu từ ngày 30/11. Nếu cả hai chưa được thêm làm nhân viên, ô này tính cả hai người.

> Bấm vào số này sẽ bỏ các bộ lọc trên bảng. Khi đó danh sách có thể có cả người còn hơn 30 ngày nữa mới bắt đầu.

> Bảng xem ngày vào làm dự kiến của những người đã được mời, đang điền thông tin hoặc đang chờ kiểm tra.

> Sau khi được thêm làm nhân viên, người đó không còn được tính ở đây.

#### Identity number

**English**

> Use this section to check which identity number the person has given. The country of work determines the name you see. In India it is the Aadhaar number. In Vietnam it is the citizen ID number. In Indonesia it is the NIK. In Singapore it is the NRIC or FIN.

> Lan is joining in India. If an Aadhaar card is requested along with the number, you can open the file she sent and compare the two.

> Long numbers show just the last four characters. The eye beside a hidden number lets you see it for 30 seconds.

> Under What they sent, the hiring team sees the saved details for this person.

**Tiếng Việt**

> Ở đây bạn kiểm tra số giấy tờ tùy thân người mới đã cung cấp. Tên của số này tùy theo nước làm việc. Ở Ấn Độ là số Aadhaar, ở Việt Nam là số căn cước công dân, ở Indonesia là số NIK, còn ở Singapore là số NRIC hoặc FIN.

> Lan sắp vào làm tại Ấn Độ. Nếu công ty yêu cầu cả thẻ Aadhaar và số trên thẻ, bạn có thể mở tệp Lan đã gửi để đối chiếu.

> Với số dài, bạn chỉ thấy bốn ký tự cuối. Bạn có thể bấm vào hình con mắt bên cạnh để xem đầy đủ trong 30 giây.

> Trong mục thông tin đã gửi, nhóm tuyển dụng có thể xem những thông tin đã lưu của người này.

#### Bank account

**English**

> This is the account the person has given for their pay. Check the bank and the account number together. The other details you see depend on the country of the account.

> Lan has sent her bank details. Use the last four digits beside the account number to check you are looking at the account she meant.

> The person can leave their bank details for later. If they do, the section can have a status even though there is no account number to check.

> Under What they sent, the hiring team sees the saved details for this person.

**Tiếng Việt**

> Đây là tài khoản người mới đã cung cấp để nhận lương. Bạn đối chiếu cả tên ngân hàng lẫn số tài khoản. Những thông tin còn lại tùy theo nước nơi mở tài khoản.

> Lan đã gửi thông tin ngân hàng. Bạn xem bốn số cuối của tài khoản để đối chiếu với tài khoản Lan muốn dùng.

> Người mới có thể bổ sung thông tin ngân hàng sau. Khi đó mục này vẫn có trạng thái dù chưa có số tài khoản để bạn đối chiếu.

> Trong mục thông tin đã gửi, nhóm tuyển dụng có thể xem những thông tin đã lưu của người này.

### Three that could be more specific

#### What they sent

**English**

> Look here for the copy of the paper requested for this person. The heading names the paper. When a file is available to you, press its name to open it.

> Lan sends a copy of her highest certificate. Open the file under that heading to check the name and qualification on it.

> A heading can appear before a file arrives. Read the status beside it to see whether the person has sent anything.

> The company’s list of papers for the country of work determines which papers can appear here.

**Tiếng Việt**

> Bạn xem ở đây bản chụp giấy tờ được yêu cầu cho người mới. Tên mục cho biết đó là giấy tờ gì. Nếu thấy tên tệp, bạn bấm vào đó để mở.

> Lan gửi bản chụp bằng cấp cao nhất của mình. Bạn mở tệp trong mục đó để đối chiếu họ tên và bằng cấp.

> Tên mục có thể hiện ra trước khi có tệp. Bạn xem trạng thái bên cạnh để biết người mới đã gửi gì chưa.

> Danh sách giấy tờ công ty yêu cầu tại nước làm việc quyết định những mục giấy tờ có thể xuất hiện ở đây.

#### Personal details

**English**

> Check the details that identify the person and tell you how to reach them at home. This section can show their date of birth, gender, home address, city and personal phone number.

> Lan sends her home address and phone number. You can check both here even if she left her city blank.

> Only details with a value appear. A missing phone number leaves no phone line to read.

> Under What they sent, the hiring team sees the saved details for this person.

**Tiếng Việt**

> Bạn xem thông tin của người sắp vào làm và cách liên lạc với họ ở nhà. Phần này có thể hiện ngày sinh, giới tính, địa chỉ nhà, thành phố và số điện thoại cá nhân.

> Lan gửi địa chỉ nhà và số điện thoại. Bạn có thể kiểm tra cả hai ở đây dù Lan chưa điền thành phố.

> Chỉ những mục đã có thông tin mới hiện ra. Nếu chưa có số điện thoại, bạn sẽ không thấy dòng số điện thoại.

> Trong mục thông tin đã gửi, nhóm tuyển dụng có thể xem những thông tin đã lưu của người này.

#### Self-help group fund

**English**

> For someone joining in Singapore, this shows their choice of community fund. The money for these funds can be taken out of pay.

> Lan sends her fund choice before her first day. Open this section to check which fund she named.

> The choice tells you which fund the person named. It does not show a payment amount.

> Under What they sent, the hiring team sees the saved details for this person.

**Tiếng Việt**

> Với người vào làm tại Singapore, mục này cho biết họ chọn quỹ cộng đồng nào. Tiền đóng vào quỹ có thể được trích từ lương.

> Lan gửi lựa chọn quỹ trước ngày vào làm. Bạn mở mục này để kiểm tra tên quỹ Lan đã chọn.

> Ở đây bạn thấy tên quỹ người mới đã chọn. Mục này không hiện số tiền đóng vào quỹ.

> Trong mục thông tin đã gửi, nhóm tuyển dụng có thể xem những thông tin đã lưu của người này.
