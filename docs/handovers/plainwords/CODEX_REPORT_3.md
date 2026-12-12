# Batch 3 · A pay run

Open a pay run to see help for the five stages, pay totals, checks, payroll settings, list of payslips and the payslip side panel. Each of the 34 new cards has an example in English and Vietnamese. The heading above the run counts payslips. One person with two payslips adds two to that number.

## What opened in Chrome

| Where | What was checked |
|---|---|
| Draft run with 400 payslips | Opened the cards for the visible stages, header, totals, checklist, settings, payslip list and actions in English and Vietnamese. Opened More and the payslip side panel. |
| Approved top-up run | Opened help for Pay and deliver. |
| Empty extra run | Opened help for Make payslips. |
| Contract value waiting for a check | Set up this condition on the test copy and opened the extra checklist explanation. |

All 34 cards opened on the test copy across those conditions and both languages. On a 390 px phone the Deductions card ran from 12 to 378 px, with no horizontal overflow. The desktop walk used 1,440 px. Switching the Guide off removed the markers.

## Checks and release

Recorded 180 Vietnamese rows. The field text check covered 167 cards with no hard failures and 15 wording warnings. Generating the content twice produced matching output. The source check had the same 13 existing findings. All seven Learn test suites passed (203, 29, 95, 109, 127, 118 and 107 checks). Four PayAI suites passed. The fifth retained its existing failing arrival check. No lessons or ready-made answers changed.

Commit `024d22345` shipped in `pbrel-20261206-121410-82334`. All five databases upgraded with zero errors. Learn 19.0.20.13.5 and Pay runs 19.0.3.6.2 were confirmed on payobook, payobook_template, p0clone, rize and sudima. All installed custom-module versions matched, and all 216 deployed custom modules matched their released files. The template site answered its internal check. Its public address returned 404.

## Limits

On the live demo, all 27 distinct cards on the populated draft run opened with an explanation and an example in English. The other four sites received release and version checks. No real payments, payslips or accounts entries were sent or posted. The phone walk did not exercise every action or measure every hover and focus state. No independent native speaker has reviewed the translations.

## Wording samples

### Three strongest examples

#### 1 person

**English**

> Use this count to check how many payslips the run includes. The screen says people. It counts one for each payslip that has not been cancelled.

> There is one payslip for Lan and one for An. The count is two. If An’s payslip is cancelled, the count falls to one.

> If one person has two payslips still in the run, both count here.

> Each payslip still in the run adds one. A cancelled payslip contributes zero.

> When a payslip is added or cancelled, check the count again.

**Tiếng Việt**

> Bạn xem con số này để biết đợt lương có bao nhiêu phiếu. Màn hình ghi số người nhưng mỗi phiếu lương chưa hủy được tính là một.

> Lan có một phiếu lương và An có một phiếu. Số đếm là hai. Nếu phiếu của An bị hủy, số đếm còn một.

> Nếu một người có hai phiếu lương chưa hủy trong cùng đợt thì cả hai phiếu đều được tính.

> Mỗi phiếu lương còn hiệu lực trong đợt được tính một lần. Phiếu đã hủy không được tính.

> Khi có phiếu lương mới hoặc có phiếu bị hủy, bạn xem lại số đếm.

#### Take-home

**English**

> This is what the person in the open panel is due to receive on this payslip, after amounts such as tax and insurance have been taken out.

> Lan earns 15,000,000 ₫ before anything is taken out. Her payslip takes out 2,000,000 ₫. Her take-home pay in the panel is 13,000,000 ₫.

> The figure belongs to this person’s payslip. The large take-home figure on the main page covers the whole run.

> This amount comes from the take-home lines counted for this payslip.

**Tiếng Việt**

> Đây là số tiền người đang xem được nhận theo phiếu lương này, sau khi đã trừ những khoản như thuế và bảo hiểm.

> Lan được hưởng 15.000.000 ₫ trước khi trừ các khoản. Phiếu lương trừ 2.000.000 ₫. Bảng bên hiện số thực nhận của Lan là 13.000.000 ₫.

> Số tiền trong bảng bên thuộc phiếu lương của người này. Số thực nhận lớn ở trang chính là tổng của cả đợt.

> Số tiền này lấy từ các dòng lương thực nhận được tính cho phiếu đang xem.

#### The figures add up

**English**

> This compares what staff earn before anything is taken out with the amounts taken out and what they take home. A difference above the allowed margin brings up a warning.

> Staff earn 15,000,000 ₫ before anything is taken out. If 2,000,000 ₫ is taken out, you would expect take-home pay of 13,000,000 ₫.

> The company’s own insurance is an extra cost to the company. Leave it out when comparing earnings with take-home pay.

> The check allows the larger of two amounts. One is 1% of earnings before anything is taken out. The other is one unit of the run’s currency for each payslip counted, with a minimum of one unit. If there is no take-home figure to compare, this check passes.

**Tiếng Việt**

> Mục này đối chiếu thu nhập ban đầu với các khoản bị trừ và tiền thực nhận. Nếu chênh lệch vượt mức cho phép, màn hình sẽ báo.

> Nhân viên được hưởng 15.000.000 ₫ trước khi trừ các khoản. Nếu bị trừ 2.000.000 ₫ thì số tiền thực nhận dự kiến là 13.000.000 ₫.

> Phần bảo hiểm công ty đóng là chi phí thêm của công ty. Khi đối chiếu thu nhập ban đầu với lương thực nhận, bạn không cộng phần này vào.

> Mục kiểm tra cho phép chênh lệch đến mức lớn hơn trong hai mức sau. Mức thứ nhất là 1% tổng thu nhập trước khi trừ các khoản. Mức thứ hai là một đơn vị tiền của đợt lương cho mỗi phiếu được tính, tối thiểu một đơn vị. Nếu không có số thực nhận để so sánh thì mục này vẫn báo đạt.

### Three that could be more specific

#### Top-up

**English**

> This label tells you when a pay run is outside the normal run for the month. A top-up adds a separate run on top of the normal month. An extra run is for the people picked for it.

> Lan and An are picked for an extra run. Their pay on this run stays separate from the regular run.

> A regular run has no extra label here. A top-up is compared only with another top-up. An extra run has no comparison.

> This label comes from the kind of run selected for this record.

**Tiếng Việt**

> Nhãn này cho biết đây là đợt lương ngoài đợt thường lệ của tháng. Đợt bổ sung được lập thêm bên cạnh đợt thường lệ. Đợt riêng dành cho những người được chọn vào đợt đó.

> Lan và An được chọn vào một đợt riêng. Tiền của hai người trong đợt này được giữ riêng với đợt lương thường lệ.

> Đợt thường lệ không có nhãn riêng ở đây. Đợt bổ sung chỉ được so với đợt bổ sung khác. Đợt riêng không có số so sánh.

> Nhãn này lấy từ loại đợt lương đã chọn cho hồ sơ này.

#### Paid in %(name)s (%(symbol)s)

**English**

> This names the currency used for the money on this run. Read it before comparing the figures with a different run.

> A run in Vietnamese đồng shows ₫ beside its money figures. A take-home total of 15,000,000 on that run means 15,000,000 ₫.

> Paid in names a currency. Look at Pay to find out whether payment has been recorded.

> The page uses the currency on the run. If the run has none, it uses the company’s currency.

**Tiếng Việt**

> Đây là đơn vị tiền tệ dùng để ghi các số tiền của đợt lương. Bạn xem đơn vị này trước khi so sánh với đợt khác.

> Đợt lương bằng đồng Việt Nam hiện ký hiệu ₫ cạnh các số tiền. Tổng thực nhận 15.000.000 trên đợt đó nghĩa là 15.000.000 ₫.

> Dòng này cho biết loại tiền dùng để trả lương. Muốn biết đã ghi nhận trả tiền chưa, bạn xem bước Chi trả.

> Trang này dùng loại tiền của đợt lương. Nếu đợt lương chưa có loại tiền, trang dùng loại tiền của công ty.

#### Downloads

**English**

> Open this menu to see which copies of this run you can get. Depending on the run, it can offer an Excel workbook, a payroll report or payslips in a PDF file.

> Lan wants to check the payslips before sending a draft for approval. If Payslips as PDF is offered, she can open a copy for checking.

> Opening the menu does not send payslips to staff. Pick the file or report you need from the list.

> The menu checks whether the run has payslips, whether any have pay lines and which downloads are available on this site.

**Tiếng Việt**

> Bạn mở danh sách này để xem có thể lấy những bản nào của đợt lương. Tùy đợt, bạn có thể thấy sổ Excel, báo cáo lương hoặc các phiếu lương trong tệp PDF.

> Lan muốn kiểm tra phiếu lương trước khi gửi duyệt bản nháp. Nếu thấy mục tải phiếu dạng PDF, Lan có thể mở bản đó để kiểm tra.

> Mở danh sách này chưa gửi phiếu lương cho nhân viên. Bạn chọn loại tệp hoặc báo cáo mình cần.

> Danh sách này phụ thuộc vào việc đợt lương đã có phiếu chưa, phiếu đã có các dòng tiền chưa và trang có những chức năng tải xuống nào.
