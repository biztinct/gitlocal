# Batch 8 · Home · Pulse

On Home, point at People paid to see why a person with two payslips in one month counts once. Point at Average net per person to see how a pay run in another currency can affect the average. Needs you now explains the time-clock alerts button. The Home lesson takes a new payroll clerk through the same screen in nine steps.

The seven older Home field cards have revised explanations. The old help missed the seventh kind of work under Needs you, treated the payslip count as proof of payment, and described the pay scheme component count as belonging only to active schemes. The old lesson also promised an exact match with every payslip, even when Home has left out another currency. The wording now follows the calculation.

## Where the help appeared

| Where | What opened in Chrome on the test copy |
|---|---|
| Needs you and Payroll, month by month | Both cards opened with an example. Used the chart’s arrow key to select another month and saw the figures change. The clock button showed two alert groups and opened Time clocks. |
| Net pay, People paid, Average net per person and Total cost to the company | All four opened for the selected month. |
| Pay schemes | The card near the bottom of the page opened with an example. |
| Home lesson | Walked all nine steps in English and Vietnamese. Every step showed an example. Both quizzes offered three choices and accepted the correct answer. |
| Phone and desktop | Walked seven cards in English at 1,440 pixels and tapped all seven in Vietnamese at 390 pixels. The phone Needs you card stayed between 12 and 378 pixels and scrolled to the end. Its main text measured 17.87:1 against the white background. With Guide off the chart remained and the page showed zero Guide markers. |

Used the isolated demo company, including a synthetic time-clock alert, for the populated alert check. No live clock alert, payslip or pay scheme was changed. The mixed-currency behaviour was traced to the calculation. No mixed-currency payroll was created or recalculated for this test. The exercise did not check every permission, colour or focus state, or involve an independent Vietnamese speaker.

## Checks

Reviewed 43 Home translation rows and 58 lesson rows, including earlier wording. The queue stood at 681 after the final wording check. All 188 field cards passed, with 14 warnings. The source check kept the same 11 earlier findings. The jargon check flagged “component” three times in Pay schemes and twice in its lesson step. The same card and lesson explain that a component is a line used to work out pay and give a lunch allowance as an example. All seven Learn suites passed. Four PayAI suites passed. The fifth repeated its earlier arrival-check failure. The generator and repeat check passed. The Vietnamese overwrite check sampled 147 live values. It found no changed match and one earlier difference in the translation of Menu. No ready-made answer changed in this release. Of the original work list, 46 lessons and 47 answers remain after this batch.

## Release

Commit `2491cf10c` shipped in `pbrel-20261206-133505-21987`. Home 19.0.2.3.3 and Learn 19.0.20.13.11 were installed on payobook, payobook_template, p0clone, rize and sudima. All five upgrades recorded zero errors. All installed custom-module versions matched and all 216 deployed custom modules matched the released files. All seven English cards opened with examples on the live demo. The bilingual lesson and alert checks ran on the isolated copy.

## Three strongest examples

### Average net per person

**English**

> What one person took home on average in the chosen month. It is Net pay divided by People paid.

An average hides differences. A few very high or very low payslips can move it a lot, so use it as a rough guide.

> In November Net pay was 380,000,000 ₫ and People paid was 40. 380,000,000 ÷ 40 = 9,500,000 ₫. Average net per person shows 9.5 M ₫.

> Use the average to compare months. One person’s take-home pay can be very different. To check what they were paid, look at their own payslip.

> Home divides Net pay by People paid for the month you select. Check the currency note if the average looks low. People from a run in another currency can count here even though the money from their run is left out.

> Choose another month to see the average for its group of people. A change can come from the amount of pay, the number of people, or both.

**Tiếng Việt**

> Số tiền trung bình một người mang về trong tháng đang chọn. Nó bằng Lương thực nhận chia cho Số người được trả lương.

Số trung bình che đi sự chênh lệch. Chỉ vài phiếu lương rất cao hoặc rất thấp cũng có thể kéo nó lên xuống nhiều, nên hãy dùng nó như một con số tham khảo.

> Tháng 11, Lương thực nhận là 380.000.000 ₫ và Số người được trả lương là 40. 380.000.000 ÷ 40 = 9.500.000 ₫. Thực nhận bình quân mỗi người hiện 9,5 triệu ₫.

> Bạn dùng số bình quân để so sánh giữa các tháng. Tiền thực nhận của từng người có thể khác nhiều. Muốn kiểm tra tiền lương của một người, bạn xem phiếu lương của chính họ.

> Trang chủ lấy Lương thực nhận chia cho Số người được trả lương trong tháng bạn chọn. Nếu mức bình quân có vẻ thấp, bạn xem ghi chú về loại tiền. Người có phiếu lương bằng loại tiền khác vẫn có thể được tính vào số người dù tiền của đợt đó không được cộng.

> Bạn chọn tháng khác để xem bình quân của những người được tính trong tháng đó. Mức bình quân có thể thay đổi do tiền lương, số người hoặc cả hai.

### People paid

**English**

> This counts the people who have a payslip in the selected month’s runs. A payslip shows how one person’s pay was worked out. Each person counts once, even if they appear in two runs that month. Cancelled payslips are left out.

> In November 2026, 40 staff were paid in the main pay run. 5 of them were also paid a bonus in a separate pay run in the same month. People paid shows 40, not 45.

> This number comes from payslips. If An has an employee record but no payslip in the selected month, An stays out of the count. A payslip in the count does not tell you whether the money has reached a bank account.

> Home counts the people named on payslips in the runs ending that month. It leaves out cancelled payslips. If An has an advance and a second payslip for the rest of the month, Home counts An once.

> Select a different month to see how many people were counted that month. A second payslip for someone already counted adds no extra person.

**Tiếng Việt**

> Đây là số người có phiếu lương trong các đợt của tháng đang chọn. Phiếu lương cho biết lương của một người được tính như thế nào. Mỗi người chỉ được tính một lần dù có tên trong hai đợt cùng tháng. Hệ thống bỏ qua phiếu lương đã hủy.

> Tháng 11/2026, 40 nhân viên được trả lương trong đợt lương chính. 5 người trong số đó còn được trả thưởng trong một đợt lương riêng cùng tháng. Số người được trả lương hiện 40, không phải 45.

> Con số này lấy từ phiếu lương. Nếu An có hồ sơ nhân viên nhưng tháng đang chọn chưa có phiếu lương, hệ thống sẽ không tính An. Việc có tên trên phiếu lương chưa cho biết tiền đã vào tài khoản ngân hàng hay chưa.

> Trang chủ đếm những người có phiếu lương trong các đợt kết thúc vào tháng đó và bỏ qua phiếu đã hủy. Nếu An có một phiếu tạm ứng và một phiếu cho phần lương còn lại trong tháng, An chỉ được tính một lần.

> Bạn chọn tháng khác để xem số người được tính trong tháng đó. Nếu một người đã được tính, có thêm phiếu lương của họ cũng không làm số người tăng lên.

### Needs you

**English**

> Needs you shows the kinds of work waiting for you. Each button gives a number. For example, “2 pay runs to approve” means two runs need a decision. The red button is for overdue interview notes.

Press a button to open the place where you can look into that work. If there are approvals on your list, a link at the end opens Inbox. When there is nothing waiting, Home says “Nothing needs you right now”. It can also show the next payday if one is set and still ahead.

> You open Home on Monday. Needs you shows three leave requests to approve and two contract renewals to start. Press the leave button to open Inbox and read the requests. The two contract renewals still have their own button on Home.

> The pay run button counts runs in the current pay period that are waiting for you. To read other requests waiting for your decision, open Inbox and choose My approvals.

> Home shows a button for each kind of work that needs attention. The number belongs to that kind of work. For example, three time-clock alerts can refer to several employees if similar clock problems were grouped together.

> Press the button for the work you want to look at. You can read the details there before deciding what to do. Opening the list leaves the requests waiting for a decision.

**Tiếng Việt**

> Cần bạn cho biết những loại việc đang chờ bạn xử lý. Trên mỗi nút có một con số. Chẳng hạn, “2 đợt lương cần duyệt” nghĩa là có hai đợt đang chờ quyết định. Nút màu đỏ dành cho nhận xét phỏng vấn đã quá hạn.

Bạn bấm nút để mở nơi xem chi tiết công việc. Nếu có yêu cầu chờ duyệt, liên kết cuối hàng sẽ mở Hộp thư. Khi không có việc nào chờ xử lý, Trang chủ báo không có việc cần bạn. Nếu đã đặt ngày trả lương và ngày đó chưa qua, màn hình cũng có thể hiện ngày trả lương sắp tới.

> Bạn mở Trang chủ vào thứ Hai. Mục Cần bạn hiện ba đơn nghỉ phép cần duyệt và hai hợp đồng cần bắt đầu gia hạn. Bạn bấm nút đơn nghỉ phép để mở Hộp thư và đọc các yêu cầu. Hai hợp đồng cần gia hạn vẫn có nút riêng trên Trang chủ.

> Nút đợt lương đếm các đợt thuộc kỳ lương hiện tại đang chờ bạn duyệt. Để đọc các yêu cầu khác đang chờ bạn quyết định, bạn mở Hộp thư rồi chọn Phê duyệt của tôi.

> Trang chủ hiện một nút cho mỗi loại việc cần xử lý. Con số trên nút thuộc về loại việc đó. Chẳng hạn, ba cảnh báo máy chấm công có thể liên quan đến nhiều nhân viên nếu những vấn đề giống nhau được gộp lại.

> Bạn bấm nút của loại việc muốn xem. Ở màn hình mở ra, bạn có thể đọc chi tiết trước khi quyết định cách xử lý. Chỉ mở danh sách thì các yêu cầu vẫn chờ quyết định.

## Three that could be more specific

### Payroll, month by month

**English**

> Each column is one of the last 12 months, including the current month. A run belongs to the month it ends in. The buttons above the chart choose what its height means. Choose Net pay for take-home pay, or People for the number of people with payslips. Deductions are amounts taken from pay, such as tax. Employer cost is money paid by the company on top of gross pay, such as its share of insurance.

Point at a column to read the month’s figures together. Click it or use the arrow keys to choose that month for the figures below. Escape returns to the latest earlier month whose runs are all finished, or to the newest month if none qualify.

> The columns show Net pay. October's column is taller than the others, so you click it. The figures below now show October: Net pay 420.0 M ₫. The small line under it reads "+10.5% vs Sep", because September paid 380,000,000 ₫ and 40,000,000 ₫ more is 10.5% of that. Press Escape to go back to November.

> The current month is marked In progress. Its figures grow as payslips are prepared, so its column is not complete yet. Compare finished months with each other.

> Each column is a month. Home puts a pay run in the month of its end date, so a run ending on 2 December appears in December even if it began in November. Select a month to read its figures below the chart.

> Click a column or use the arrow keys to move between months. This changes the figures you are looking at. It leaves the payslips as they were.

**Tiếng Việt**

> Mỗi cột là một trong 12 tháng gần nhất, tính cả tháng hiện tại. Mỗi đợt lương thuộc về tháng mà đợt đó kết thúc. Bạn dùng các nút trên biểu đồ để chọn ý nghĩa của chiều cao cột. Chọn Lương thực nhận để xem tiền thực nhận hoặc Số người để xem số người có phiếu lương. Khấu trừ là những khoản trừ khỏi lương, chẳng hạn tiền thuế. Chi phí doanh nghiệp là khoản công ty trả thêm ngoài lương trước khấu trừ, như phần bảo hiểm công ty đóng.

Bạn trỏ vào cột để xem cùng lúc các số liệu trong tháng. Bấm vào cột hoặc dùng phím mũi tên để chọn tháng cho các số liệu bên dưới. Phím Esc đưa bạn về tháng gần nhất trước tháng hiện tại mà các đợt lương đều đã xong, hoặc về tháng mới nhất nếu chưa có tháng nào như vậy.

> Các cột đang thể hiện Lương thực nhận. Cột tháng 10 cao hơn các cột khác, nên bạn bấm vào nó. Các con số bên dưới giờ hiện tháng 10: Lương thực nhận 420,0 triệu ₫. Dòng nhỏ bên dưới ghi "+10.5% so với T9", vì tháng 9 trả 380.000.000 ₫ và 40.000.000 ₫ tăng thêm bằng 10,5% của số đó. Bấm Esc để quay về tháng 11.

> Tháng hiện tại được đánh dấu Đang thực hiện. Số liệu của nó tăng dần khi phiếu lương được chuẩn bị, nên cột của tháng này chưa đầy đủ. Hãy so sánh giữa các tháng đã xong với nhau.

> Mỗi cột là một tháng. Trang chủ xếp đợt lương theo ngày kết thúc. Vì vậy, đợt kết thúc ngày 2 tháng 12 nằm ở tháng 12 dù ngày bắt đầu thuộc tháng 11. Bạn chọn một tháng để xem số liệu bên dưới biểu đồ.

> Bạn bấm vào một cột hoặc dùng phím mũi tên để đổi tháng. Màn hình sẽ hiện số liệu của tháng bạn vừa chọn. Các phiếu lương vẫn giữ nguyên.

### Net pay

**English**

> The take-home pay of everyone paid in the chosen month, added together. Take-home pay, also called net pay, is what people receive after tax and insurance have been taken out.

The month is the one chosen on the chart. Home normally starts with the latest earlier month whose runs are all finished. If there is no such month, it shows the newest month on the chart. A pay run is the job of paying one group of staff, and it counts in the month it ends in.

Big numbers are written short: M means million and bn means billion. Only pay runs in your company's own currency are added. If a pay run is in another currency, a line above the figures says it was not added.

> You open Home on 5 December 2026. November's pay is finished, so the figures show November. Two pay runs ended in November: office staff received 250,000,000 ₫ and factory staff received 130,000,000 ₫. Net pay shows 380.0 M ₫, which is the two added together.

> The small line under the figure compares it with the month before, for example "+5.0% vs Oct". The month still in progress shows "so far · no comparison yet" instead, because its pay runs are not finished.

> Home adds the take-home pay from the runs ending in the selected month. Take-home pay is what remains after amounts such as tax have been taken out. The total uses the company currency. A run in another currency still counts as a run, but its money is left out.

> Choose another month on the chart to see that month’s total. To check why a person’s amount changed, open their payslip for that month.

**Tiếng Việt**

> Tiền thực nhận của mọi người được trả lương trong tháng đang chọn, cộng lại với nhau. Tiền thực nhận, còn gọi là lương thực nhận, là số tiền mọi người nhận được sau khi đã trừ thuế và bảo hiểm.

Tháng ở đây là tháng đang được chọn trên biểu đồ. Trang chủ thường hiện tháng gần nhất trước tháng hiện tại mà mọi đợt lương đều đã xong. Nếu chưa có tháng nào như vậy, biểu đồ hiện tháng mới nhất. Một đợt lương là công việc trả lương cho một nhóm nhân viên, và nó được tính vào tháng mà nó kết thúc.

Số lớn được viết gọn: triệu và tỷ. Chỉ các đợt lương bằng loại tiền của công ty bạn mới được cộng. Nếu có đợt lương bằng loại tiền khác, một dòng phía trên các con số sẽ cho biết đợt đó không được cộng vào.

> Bạn mở Trang chủ ngày 5/12/2026. Lương tháng 11 đã xong, nên các con số hiện tháng 11. Có hai đợt lương kết thúc trong tháng 11: nhân viên văn phòng nhận 250.000.000 ₫ và nhân viên nhà máy nhận 130.000.000 ₫. Lương thực nhận hiện 380,0 triệu ₫, là tổng của hai đợt đó.

> Dòng nhỏ dưới con số so sánh nó với tháng trước, ví dụ "+5.0% so với T10". Tháng đang thực hiện thì ghi "đến nay · chưa có so sánh", vì các đợt lương của tháng đó chưa xong.

> Trang chủ cộng tiền thực nhận của các đợt lương kết thúc trong tháng bạn chọn. Tiền thực nhận là phần còn lại sau khi trừ các khoản như thuế. Tổng dùng loại tiền của công ty. Đợt lương dùng loại tiền khác vẫn được tính là một đợt, nhưng số tiền của đợt đó không được cộng.

> Bạn chọn tháng khác trên biểu đồ để xem tổng của tháng đó. Nếu muốn biết vì sao tiền của một người thay đổi, bạn mở phiếu lương của người đó trong tháng cần xem.

### Pay schemes

**English**

> A pay scheme is the set of rules used to work out pay for a group of employees. Home shows how many schemes are in use. Beside that number is the number of components across the schemes included here. A component is a line used to work out pay, such as a lunch allowance.

The test results help you check those rules. A test uses a worked example. It compares the amount the rule gives with the amount someone expected for the example employee.

> The card reads "2 schemes in use · 46 components" and "All 12 tests passed, 3 days ago". Then someone changes the overtime rule, and the tests are run again. This time one sample person's overtime does not match the expected amount. The card now says "1 test failing". You press Open Formula Studio to find out why.

> When the card shows a failing test, find out why before you run payroll. A failing test means a scheme may no longer work out pay the way you expect. You change schemes in Formula Studio, not here.

> A pay scheme is a set of rules for working out pay. The first number counts schemes marked active. The component count adds up the pay lines in all the schemes included here. The test results tell you whether sample calculations gave the expected amounts.

> Open Formula Studio to inspect the rules or their tests. For example, if a lunch allowance test failed, compare the amount the rule worked out with the amount in the example.

**Tiếng Việt**

> Chương trình lương là bộ quy tắc dùng để tính lương cho một nhóm nhân viên. Trang chủ cho biết có bao nhiêu chương trình đang hoạt động. Bên cạnh là tổng số thành phần của các chương trình được tính ở đây. Thành phần là một dòng dùng để tính lương, chẳng hạn phụ cấp ăn trưa.

Kết quả phép thử giúp bạn kiểm tra các quy tắc. Mỗi phép thử dùng một ví dụ đã tính sẵn để so kết quả của quy tắc với số tiền dự kiến cho nhân viên trong ví dụ.

> Thẻ ghi "2 chương trình lương đang dùng · 46 thành phần" và "Cả 12 phép thử đều đạt, 3 ngày trước". Sau đó có người đổi quy tắc làm thêm giờ, và các phép thử được chạy lại. Lần này tiền làm thêm giờ của một người mẫu không khớp với số mong đợi. Thẻ giờ ghi "1 phép thử không đạt". Bạn bấm Mở Xưởng công thức để tìm hiểu nguyên nhân.

> Khi thẻ báo có phép thử không đạt, hãy tìm hiểu nguyên nhân trước khi chạy lương. Phép thử không đạt nghĩa là chương trình lương có thể không còn tính lương đúng như bạn mong đợi. Bạn sửa chương trình lương trong Xưởng công thức, không phải ở đây.

> Chương trình lương là bộ quy tắc dùng để tính lương. Số đầu tiên đếm các chương trình đang hoạt động. Số thành phần là tổng số dòng tính lương của mọi chương trình được tính ở đây. Kết quả phép thử cho biết các phép tính mẫu có ra số tiền mong đợi hay không.

> Bạn mở Xưởng công thức để xem các quy tắc hoặc phép thử. Chẳng hạn, nếu phép thử phụ cấp ăn trưa không đạt, bạn so số tiền quy tắc tính ra với số tiền trong ví dụ mẫu.
