# Batch 10 · People · Personal

Open an employee in People and choose Personal. Thirteen labels now explain what the record holds and give an example in English and Vietnamese. Twelve are in Identity. Marital Status is in Family. The employee panel now has 44 cards.

| In Personal | What to look for |
|---|---|
| Employee Name, Legal Name, Legal given name and Legal family name | A person can have a familiar name on the employee list and a different name on their papers. The cards explain where to read each part. |
| Birthday and Show to all employees | Birthday holds a full date. The separate sharing choice refers to the month and day. Each label opens its own explanation. |
| Place of Birth, Country of Birth and Nationality (Country) | One field holds a place name. The other two let you choose countries for different purposes. |
| Gender, Religion, Blood type and Marital Status | Each label explains the value recorded for that employee. |

## What we tried

Used the two made-up employees “AAA Plainwords document example” and “AAA Plainwords empty example”. Waited for the editable form to finish opening. On the test copy, all thirteen English cards opened by hovering at 1,440 pixels. All thirteen Vietnamese cards opened by tapping at 390 pixels. Each showed its example. The phone card sat between 12 and 378 pixels and the page had no horizontal overflow. Checked a blank place of birth. Entered a different place of birth in Edit, pressed Cancel and saw the previous value again. With Guide off, the form still opened and had zero help markers.

The first draft followed the labels that appeared briefly while the page was loading. The finished form has different labels, including Birthday. The next draft opened the birthday explanation on the sharing choice too. Both labels now open the right card. Four Vietnamese field names were also corrected on the finished form.

The field check passed all 201 cards with 14 warnings. The source check kept its 11 earlier findings. The wording check flagged two explained terms. All seven Learn checks and four PayAI checks passed. The other PayAI check repeated its earlier failure. The Vietnamese overwrite check sampled 205 live values. The translation ledger recorded 76 rows and the remaining translation queue stood at 681. There are still 46 lessons and 43 ready-made answers to rewrite.

The checks did not include saving a real person's details, checking birthday visibility from another employee’s account, every permissions level or an independent Vietnamese language review. The remaining Personal fields and other employee tabs still need work.

## Release

Commit `be4cb0928` shipped in release `pbrel-20261206-135605-32179`. People 19.0.1.3.11, employee records 19.0.1.6.8 and Learn 19.0.20.13.13 were installed on payobook, payobook_template, p0clone, rize and sudima. All five upgrades recorded zero errors. The 216 deployed custom modules matched the released files and all installed versions matched. On the live demo, twelve cards opened with an example on the finished Personal form. The birthday sharing choice was checked on the isolated copy. No live employee record was edited.

## Three strongest examples

### Show to all employees

**English**

> This choice controls the birthday that the employee record makes available for public display. When the date of birth is saved and the box is selected, the public birthday contains the day and month.

> Mai’s birthday is 8 March 1995. With the box selected, her public birthday gives 8 March. Her birth year stays out of that public value.

> Clearing the choice hides the public birthday. It leaves the birth date stored in the employee record.

> Personal shows the value saved on this employee’s form. The fields you can see and change depend on your access.

> If Edit is available, open it to make a correction. Save keeps your changes on this employee’s record. Cancel leaves the previous entry in place.

**Tiếng Việt**

> Lựa chọn này quyết định thông tin sinh nhật mà hồ sơ cho phép hiển thị cho mọi nhân viên. Khi đã lưu ngày sinh và đánh dấu ô này, sinh nhật công khai gồm ngày và tháng.

> Mai sinh ngày 8 tháng 3 năm 1995. Nếu đánh dấu ô này, sinh nhật công khai của Mai là ngày 8 tháng 3. Phần công khai không có năm sinh.

> Bỏ dấu chọn sẽ ẩn sinh nhật công khai. Ngày sinh đã lưu trong hồ sơ nhân viên vẫn giữ nguyên.

> Thẻ Cá nhân hiện giá trị đã lưu trên biểu mẫu của nhân viên này. Những mục bạn có thể xem và sửa phụ thuộc vào quyền truy cập của bạn.

> Nếu có nút Sửa, bạn bấm nút đó để chỉnh thông tin. Nút Lưu ghi thay đổi vào hồ sơ nhân viên này. Nếu bỏ thay đổi, thông tin cũ vẫn giữ nguyên.

### Place of Birth

**English**

> This is the place of birth written on the employee record. Read the recorded wording when you compare it with a document. An employee can be born in one place and live or work somewhere else.

> Mai was born in Huế and now lives in Đà Nẵng. Her Place of birth reads Huế. Her current address belongs in the contact details.

> Country of Birth is a separate field beside the place of birth. Check both if you need a city and a country.

> Personal shows the value saved on this employee’s form. The fields you can see and change depend on your access.

> If Edit is available, open it to make a correction. Save keeps your changes on this employee’s record. Cancel leaves the previous entry in place.

**Tiếng Việt**

> Đây là nơi sinh ghi trong hồ sơ nhân viên. Khi đối chiếu với giấy tờ, bạn đọc đúng địa danh đã lưu. Một người có thể sinh ở một nơi và sinh sống hoặc làm việc tại nơi khác.

> Mai sinh ở Huế và hiện sống ở Đà Nẵng. Mục Nơi sinh của Mai ghi Huế. Địa chỉ hiện tại nằm ở phần thông tin liên hệ.

> Quốc gia nơi sinh là một mục riêng bên cạnh nơi sinh. Nếu cần cả thành phố và quốc gia, bạn kiểm tra cả hai mục.

> Thẻ Cá nhân hiện giá trị đã lưu trên biểu mẫu của nhân viên này. Những mục bạn có thể xem và sửa phụ thuộc vào quyền truy cập của bạn.

> Nếu có nút Sửa, bạn bấm nút đó để chỉnh thông tin. Nút Lưu ghi thay đổi vào hồ sơ nhân viên này. Nếu bỏ thay đổi, thông tin cũ vẫn giữ nguyên.

### Legal family name

**English**

> This is the family name recorded separately for this employee. A family name can contain more than one word. Read the whole entry when comparing it with an identity document.

> Mai’s employee record gives Nguyễn as her family name. In the Personal tab, Legal family name shows Nguyễn even if the name above the panel reads Mai.

> The full legal name and the separately recorded family name can be checked on the same form.

> Personal shows the value saved on this employee’s form. The fields you can see and change depend on your access.

> If Edit is available, open it to make a correction. Save keeps your changes on this employee’s record. Cancel leaves the previous entry in place.

**Tiếng Việt**

> Đây là phần họ được lưu riêng cho nhân viên này. Họ có thể gồm nhiều từ. Bạn đọc toàn bộ mục này khi đối chiếu với giấy tờ tùy thân.

> Hồ sơ của Mai ghi họ Nguyễn. Trong thẻ Cá nhân, mục Họ (theo giấy tờ) hiện Nguyễn dù tên ở đầu bảng chỉ ghi Mai.

> Bạn có thể đối chiếu họ tên pháp lý đầy đủ với phần họ lưu riêng ngay trên cùng biểu mẫu.

> Thẻ Cá nhân hiện giá trị đã lưu trên biểu mẫu của nhân viên này. Những mục bạn có thể xem và sửa phụ thuộc vào quyền truy cập của bạn.

> Nếu có nút Sửa, bạn bấm nút đó để chỉnh thông tin. Nút Lưu ghi thay đổi vào hồ sơ nhân viên này. Nếu bỏ thay đổi, thông tin cũ vẫn giữ nguyên.

## Three examples that could be more specific

### Gender

**English**

> This is the gender selected on the employee record. When you open Edit, the field offers the choices available for this record.

> If Gender is empty on An’s record, check the information needed for the record before selecting an entry.

> The value comes from the saved choice. The employee’s name does not establish which entry to select.

> Personal shows the value saved on this employee’s form. The fields you can see and change depend on your access.

> If Edit is available, open it to make a correction. Save keeps your changes on this employee’s record. Cancel leaves the previous entry in place.

**Tiếng Việt**

> Đây là giới tính đã chọn trong hồ sơ nhân viên. Khi bạn mở phần Sửa, mục này cho biết các lựa chọn có thể dùng cho hồ sơ đang xem.

> Nếu mục Giới tính trong hồ sơ của An còn trống, bạn kiểm tra thông tin cần ghi trước khi chọn giá trị.

> Giá trị này lấy từ lựa chọn đã lưu. Tên nhân viên không đủ để xác định nên chọn mục nào.

> Thẻ Cá nhân hiện giá trị đã lưu trên biểu mẫu của nhân viên này. Những mục bạn có thể xem và sửa phụ thuộc vào quyền truy cập của bạn.

> Nếu có nút Sửa, bạn bấm nút đó để chỉnh thông tin. Nút Lưu ghi thay đổi vào hồ sơ nhân viên này. Nếu bỏ thay đổi, thông tin cũ vẫn giữ nguyên.

### Blood type

**English**

> This optional field records the blood type entered for this employee. Access to the field is restricted. An empty entry supplies no information about the person.

> An HR manager opens the Personal tab and reads O+ beside Blood type. That is the text saved for this example employee.

> The panel displays a recorded detail. It contains no test result or verification date for this entry.

> Personal shows the value saved on this employee’s form. The fields you can see and change depend on your access.

> If Edit is available, open it to make a correction. Save keeps your changes on this employee’s record. Cancel leaves the previous entry in place.

**Tiếng Việt**

> Mục không bắt buộc này ghi nhóm máu đã nhập cho nhân viên. Chỉ người có quyền mới xem được mục này. Nếu mục còn trống, hồ sơ chưa cung cấp thông tin đó.

> Một quản lý nhân sự mở thẻ Cá nhân và thấy O+ cạnh mục Nhóm máu. Đó là nội dung đã lưu cho nhân viên trong ví dụ.

> Bảng hiện thông tin đã ghi trong hồ sơ. Riêng mục này không cung cấp kết quả xét nghiệm hoặc ngày xác minh.

> Thẻ Cá nhân hiện giá trị đã lưu trên biểu mẫu của nhân viên này. Những mục bạn có thể xem và sửa phụ thuộc vào quyền truy cập của bạn.

> Nếu có nút Sửa, bạn bấm nút đó để chỉnh thông tin. Nút Lưu ghi thay đổi vào hồ sơ nhân viên này. Nếu bỏ thay đổi, thông tin cũ vẫn giữ nguyên.

### Marital Status

**English**

> This is the marital status saved in the employee record. The panel shows the selected status as a word. The family section can also hold a spouse’s name, which is a separate entry.

> Mai’s record shows Married. If you need her spouse’s name, look in Family and emergency. The status alone does not name the person.

> Use the saved status when checking this record. A missing spouse name does not establish a different status.

> Personal shows the value saved on this employee’s form. The fields you can see and change depend on your access.

> If Edit is available, open it to make a correction. Save keeps your changes on this employee’s record. Cancel leaves the previous entry in place.

**Tiếng Việt**

> Đây là tình trạng hôn nhân lưu trong hồ sơ nhân viên. Bảng hiện tên của trạng thái đã chọn. Phần gia đình còn có thể lưu tên vợ hoặc chồng ở một mục riêng.

> Hồ sơ Mai ghi đã kết hôn. Nếu cần tên vợ hoặc chồng của Mai, bạn xem phần gia đình và liên hệ khẩn cấp. Chỉ riêng tình trạng hôn nhân chưa cho biết tên người đó.

> Khi kiểm tra hồ sơ, bạn xem tình trạng đã lưu. Việc chưa điền tên vợ hoặc chồng không chứng minh tình trạng hôn nhân khác.

> Thẻ Cá nhân hiện giá trị đã lưu trên biểu mẫu của nhân viên này. Những mục bạn có thể xem và sửa phụ thuộc vào quyền truy cập của bạn.

> Nếu có nút Sửa, bạn bấm nút đó để chỉnh thông tin. Nút Lưu ghi thay đổi vào hồ sơ nhân viên này. Nếu bỏ thay đổi, thông tin cũ vẫn giữ nguyên.
