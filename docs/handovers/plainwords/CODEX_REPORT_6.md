# Batch 6 · Inbox and Approval Matrix

In Inbox, point at the state to see what happened to the request. A red dot can mean the route is stuck or the request was returned. In Approval Matrix, press Needs people to see which kinds of request are missing a reviewer. A pay run route missing two reviewers counts once. Where this applies tells you which requests use a route. Publishing a fix affects new requests. For a stuck request, use Try again after fixing the route.

The six Inbox cards and five Approval Matrix cards now explain the older lines in their tabs. The Inbox lesson has ten steps with examples and a rewritten quiz in both languages. The translation ledger recorded 82 rows, including 58 from the lesson. No ready-made answer was rewritten. Of the original work list, 47 lessons and 47 answers remain.

## What opened in Chrome

| Screen | Result on the test copy |
|---|---|
| Approval Matrix | Five cards opened in both languages. Needs people filtered the table to three kinds of request. Where this applies had no Change action. With Guide off, the matrix still showed its rows and had no Guide markers. |
| Inbox | Opened the state, sender, route, person the request is waiting for and due date on populated requests. The facts card needed a request with a file. Used English at 1,440 pixels and Vietnamese at 390 pixels. The phone card stayed between 12 and 378 pixels. |
| Learn · Inbox | Walked all ten steps in English and Vietnamese and checked that each showed an example. Answered the quiz in both languages on the test copy. |

## Checks and limits

All 173 field cards passed the wording check, with 14 warnings. The 11 outstanding source findings are the same as before this release. The jargon check found explanations for all 19 flagged uses in the two screens and all three in the lesson. All seven Learn suites passed. Four PayAI suites passed. The remaining suite repeated its earlier failure in the arrival check. The repeat generation check passed. The Vietnamese overwrite check sampled 305 values, with no reworded match and one earlier difference in the translation of Companies.

No live requests were approved, returned or retried, and no live approval routes were published. The checks did not cover every account permission or include an independent Vietnamese speaker.

## Release

Commit `3936d0713` shipped in `pbrel-20261206-130731-8712`. Approval Matrix 19.0.1.10.5 and Learn 19.0.20.13.9 were installed on payobook, payobook_template, p0clone, rize and sudima. All five upgrades logged zero errors. The installed custom-module versions matched across all five, and all 216 deployed custom modules matched the released files.

On the live demo, all five Approval Matrix cards opened in English and showed an example. The Inbox lesson, Inbox cards and Vietnamese wording were walked on the isolated copy. The other four sites received release and version checks.

## Three strongest examples

### Needs people

**English**

> This warns you that requests can get stuck. It shows when a published route has a step that cannot find anyone to decide it, in some part of the business.

Here is how that happens. A step often names a job rather than a person, for example "Finance approver". The screen calls such a job a responsibility. For each part of the business, such as each division or pay scheme, the system looks up who holds that job. If nobody is named for one part, requests from that part stop at that step.

The Needs people button above the list counts these processes. Press it to see only them. A line at the top of the page warns about them too, with a Show me button.

> Your pay run route ends with the Finance approver. Minh is named as finance approver for the Office division, but nobody is named for the Factory division. The Pay run row shows Needs people. A Factory pay run sent in now stops at that step, with the label Stuck. You open People & backups and name Lan for the Factory division. New Factory pay runs now go to Lan.

> Name somebody in People & backups. That fixes new requests. A request that is already stuck does not move by itself: open it in Approvals and press Try again now it is set up.

> This counts kinds of request with a published route that still needs an approver. An approver is the person who decides at a step. If the pay run route is missing two people, it still counts once here. Press Needs people to see which rows are included.

> After naming the missing person, check whether any other gaps remain on that route. If a request already stopped there, open the stuck request and use Try again now it is set up. This asks the system to find the reviewer again.

**Tiếng Việt**

> Đây là lời cảnh báo rằng yêu cầu có thể bị kẹt. Nó hiện khi một lộ trình đã ban hành có một bước không tìm được ai để quyết định, ở một phần nào đó của doanh nghiệp.

Chuyện đó xảy ra như sau. Một bước thường ghi một vị trí công việc thay vì một người, ví dụ "Người duyệt tài chính". Màn hình gọi vị trí đó là một trách nhiệm. Với từng phần của doanh nghiệp, như từng bộ phận hay từng chương trình lương, hệ thống tìm xem ai giữ vị trí đó. Nếu một phần chưa có ai được ghi tên, yêu cầu từ phần đó sẽ dừng ở bước ấy.

Nút Cần bổ sung người phía trên danh sách đếm những quy trình như vậy. Bấm vào để chỉ xem chúng. Một dòng ở đầu trang cũng cảnh báo về chúng, kèm nút Cho tôi xem.

> Lộ trình đợt lương của bạn kết thúc ở bước Người duyệt tài chính. Minh được ghi tên làm người duyệt tài chính cho bộ phận Văn phòng, nhưng bộ phận Nhà máy chưa có ai. Dòng Kỳ lương hiện Cần bổ sung người. Một đợt lương của Nhà máy gửi đi lúc này sẽ dừng ở bước đó, với nhãn Đang kẹt. Bạn mở Con người & người thay thế và ghi tên Lan cho bộ phận Nhà máy. Từ giờ các đợt lương mới của Nhà máy sẽ đến Lan.

> Hãy ghi tên một người trong Con người & người thay thế. Việc đó sửa được cho các yêu cầu mới. Một yêu cầu đã bị kẹt thì không tự đi tiếp: hãy mở nó trong Phê duyệt và bấm Thử lại, giờ đã thiết lập xong.

> Đây là số loại yêu cầu có lộ trình đã công bố nhưng vẫn thiếu người duyệt. Người duyệt là người có trách nhiệm quyết định ở một bước. Dù lộ trình đợt lương thiếu hai người, ở đây vẫn chỉ tính một lần. Bạn bấm Cần bổ sung người để xem các dòng được tính.

> Sau khi chỉ định người còn thiếu, bạn kiểm tra xem lộ trình còn thiếu ai nữa không. Nếu đã có yêu cầu bị kẹt ở bước đó, người phụ trách thiết lập mở yêu cầu rồi bấm Thử lại, giờ đã thiết lập xong. Hệ thống sẽ tìm lại người duyệt.

### Version

**English**

> The number of the route that is in use. Each time someone publishes a change to a route, it gets the next number: v1, then v2, and so on.

If the route has never been published, this says Draft. If there is no route at all, it is empty.

Older versions are not lost. History, the third tab on this screen, records what was published, by whom and when.

> Your pay run route shows v2. You add a finance approver, the person who checks the figures for Finance, then publish version 3. The matrix shows v3. A request submitted under v2 still shows v2.

> Every card in Approvals shows the version it follows, for example "· v2" after the route's name. That is why two requests of the same kind can show different steps.

> A number beside a route tells you which published version you are reading. Draft means the row has a working copy and no published version to show.

> After a revised route is published, the row shows the published version number. An older request can still show its earlier number because it keeps the route it was sent in under.

**Tiếng Việt**

> Số thứ tự của lộ trình đang được dùng. Mỗi lần có người ban hành một thay đổi cho lộ trình, nó nhận số tiếp theo: v1, rồi v2, cứ thế tiếp tục.

Nếu lộ trình chưa từng được ban hành, ô này ghi Nháp. Nếu chưa có lộ trình nào, ô này để trống.

Các phiên bản cũ không bị mất. Lịch sử, thẻ thứ ba trên màn hình này, ghi lại những gì đã được ban hành, do ai và vào lúc nào.

> Lộ trình duyệt đợt lương đang ghi v2. Bạn thêm người duyệt tài chính, tức người kiểm tra số liệu thay mặt bộ phận Tài chính, rồi công bố phiên bản 3. Ma trận hiện v3. Yêu cầu đã gửi theo v2 vẫn hiện v2.

> Mỗi thẻ trong Phê duyệt đều ghi phiên bản nó đi theo, ví dụ "· v2" sau tên lộ trình. Đó là lý do hai yêu cầu cùng loại có thể có các bước khác nhau.

> Số bên cạnh lộ trình cho biết bạn đang xem phiên bản đã công bố nào. Nếu ghi Bản nháp thì dòng này có bản đang soạn và chưa có phiên bản đã công bố để hiển thị.

> Khi công bố lộ trình đã sửa, dòng sẽ hiện số phiên bản đã công bố. Một yêu cầu cũ vẫn có thể hiện số trước đó vì yêu cầu giữ lộ trình đã dùng lúc gửi.

### Waiting for a decision

**English**

> Some things in Payobook need a yes from someone before they happen. A pay run is one of them. Asking for that yes is called a request. Saying yes is called approving it, and the person who decides is the one who approves.

This screen is the one place where those requests wait. Each card is one request. The small label on the card tells you where it has got to: waiting for a decision, sent back, turned down, stuck, or done.

You do not set this label. It changes by itself when someone decides, sends the request back, or takes it back.

> On 26 December 2026 Chi presses Submit for approval on the December pay run. A card for it appears here, waiting for a decision. On the 27th Minh, the finance manager, opens the card and presses Approve. Minh was the last person who had to decide, so the card now says Done. On the Pay runs board the pay run is Done too.

> Waiting for a Stuck request to sort itself out. It does not move by itself. Someone who sets up approvals must name the missing person, then open the request and press Try again now it is set up.

> This tells you where the request has got to since it was sent in. It changes as the people on its approval route make decisions. An approval route is the order in which people are asked to decide.

> "Waiting on you" on the Runs board · Where a run's approval has got to, on its card · The run's own approval status · The route shown after Compute

> Read the status before deciding what to do. If a request is waiting for your decision, open it to see the actions available to you.

**Tiếng Việt**

> Có những việc trong Payobook cần một người đồng ý trước khi được thực hiện. Đợt lương là một ví dụ. Việc xin cái gật đầu đó gọi là một yêu cầu. Đồng ý gọi là phê duyệt, và người quyết định là người phê duyệt.

Màn hình này là nơi duy nhất các yêu cầu đó nằm chờ. Mỗi thẻ là một yêu cầu. Nhãn nhỏ trên thẻ cho bạn biết yêu cầu đã đi đến đâu: đang chờ quyết định, bị trả lại, bị từ chối, đang kẹt, hay đã hoàn tất.

Bạn không tự đặt nhãn này. Nó tự thay đổi khi có người quyết định, trả lại yêu cầu, hoặc thu hồi nó.

> Ngày 26/12/2026, Chi bấm Gửi để phê duyệt cho đợt lương tháng 12. Một thẻ cho đợt lương đó hiện ra ở đây, đang chờ quyết định. Ngày 27, Minh, trưởng phòng tài chính, mở thẻ và bấm Phê duyệt. Minh là người cuối cùng cần quyết định, nên thẻ giờ ghi Hoàn tất. Trên bảng Các đợt lương, đợt lương cũng chuyển sang Hoàn tất.

> Chờ một yêu cầu Đang kẹt tự hết kẹt. Nó không tự đi tiếp. Người thiết lập phê duyệt phải ghi tên người còn thiếu, rồi mở yêu cầu và bấm Thử lại, giờ đã thiết lập xong.

> Dòng này cho biết yêu cầu đang ở đâu kể từ khi được gửi đi. Trạng thái thay đổi khi những người trên lộ trình phê duyệt đưa ra quyết định. Lộ trình là thứ tự những người được hỏi ý kiến.

> "Đang chờ bạn" trên bảng Các đợt lương · Việc phê duyệt một đợt lương đã đến đâu, trên thẻ của nó · Trạng thái phê duyệt của chính đợt lương · Lộ trình hiện ra sau khi Tính lương

> Bạn đọc trạng thái trước khi quyết định cần làm gì. Nếu yêu cầu đang chờ bạn quyết định, hãy mở yêu cầu để xem mình có thể làm gì.

## Three that could be more specific

### Applies to

**English**

> This tells you where the route on this row is used.

Usually it shows your company's name and "everywhere". That means every request of this kind in your company follows this route. Some parts of a business need a different route. For example, one pay scheme, which is one group of staff paid under the same rules, might need an extra check. A part with its own route is called an exception. The number of exceptions is shown under the text.

You may also see: "Not set up yet", when the process has no route in your company. "Decided with …", when another process already covers it. Or "Paused — nothing new is accepted", when no new requests can be sent in for now.

> The Pay run row reads "Payobook Logistics — everywhere", and under it "1 exception". All pay runs follow the company's route, except the "Factory staff" scheme, which has its own route with an extra step. Press the small building button at the end of the row to see that exception.

> The most specific route always wins. A pay run for Factory staff follows the exception's route, not the company's.

> This tells you which part of the company the row covers. A route can cover the whole company or just one part. Under the main line you may also see how many parts have their own arrangements.

> Open Where this applies to read the arrangements for this row. The panel on the Approval Matrix lets you inspect them. Opening or closing it leaves the route as it was.

**Tiếng Việt**

> Ô này cho bạn biết lộ trình của dòng này được dùng ở đâu.

Thường nó ghi tên công ty bạn kèm "mọi nơi". Nghĩa là mọi yêu cầu loại này trong công ty bạn đều đi theo lộ trình này. Có những phần của doanh nghiệp cần lộ trình khác. Ví dụ, một chương trình lương, tức là một nhóm nhân viên được trả lương theo cùng quy tắc, có thể cần thêm một bước kiểm tra. Một phần có lộ trình riêng gọi là ngoại lệ. Số ngoại lệ được ghi ngay bên dưới.

Bạn cũng có thể thấy: "Chưa thiết lập", khi quy trình chưa có lộ trình trong công ty bạn. "Được quyết định cùng …", khi một quy trình khác đã bao gồm nó. Hoặc "Đang tạm dừng — không nhận yêu cầu mới", khi tạm thời không gửi được yêu cầu mới.

> Dòng Kỳ lương ghi "Payobook Logistics — mọi nơi", bên dưới là "1 ngoại lệ". Mọi đợt lương đi theo lộ trình của công ty, trừ chương trình lương "Nhân viên nhà máy", có lộ trình riêng với thêm một bước. Bấm nút nhỏ hình tòa nhà ở cuối dòng để xem ngoại lệ đó.

> Lộ trình cụ thể nhất luôn được ưu tiên. Một đợt lương của Nhân viên nhà máy đi theo lộ trình của ngoại lệ, không theo lộ trình của công ty.

> Dòng này cho biết phạm vi áp dụng trong công ty. Một lộ trình có thể dùng cho cả công ty hoặc chỉ một bộ phận. Bên dưới có thể hiện số bộ phận có cách duyệt riêng.

> Bạn mở Nơi áp dụng để xem cách duyệt của dòng này. Bảng bên trên Ma trận phê duyệt cho phép bạn xem các thiết lập. Mở hoặc đóng bảng không làm thay đổi lộ trình.

### Due

**English**

> The date by which the step the request is on now should be decided. A step is one stop on the request's way, such as "HR lead" or "Finance approver".

Not every step has a date. Your company decides this when it sets up the route, so many cards show no Due at all.

When the date has passed and nobody has decided, the date turns red. The people who must decide then get a reminder. If it is still not decided, the person who looks after that route is told it is late.

> The finance step of the December pay run is due on 28 December 2026. Minh has not decided by then, so the date turns red. With the usual settings, Minh gets a reminder on the 29th: "Still waiting for your approval". If Minh still has not decided by the 30th, the person who looks after the route is told.

> The date is set when the step starts. If someone changes the deadlines of the route later, the dates on requests already waiting stay as they were.

> When the current step has a deadline, you see it here. It tells the approver, the person who decides at this step, when the decision is due.

> Reminders sent before and after the deadline

> You can read the deadline here. When the request moves to another step, check again because that step can have its own deadline.

**Tiếng Việt**

> Ngày mà bước hiện tại của yêu cầu cần được quyết định. Một bước là một trạm trên đường đi của yêu cầu, ví dụ "Trưởng bộ phận Nhân sự" hay "Người duyệt tài chính".

Không phải bước nào cũng có hạn. Công ty bạn quyết định điều này khi thiết lập lộ trình, nên nhiều thẻ không có Hạn.

Khi đã quá hạn mà chưa ai quyết định, ngày hạn chuyển sang màu đỏ. Những người cần quyết định sẽ nhận được lời nhắc. Nếu vẫn chưa quyết định, người phụ trách lộ trình đó sẽ được báo là đã trễ.

> Bước tài chính của đợt lương tháng 12 có hạn ngày 28/12/2026. Đến hạn mà Minh chưa quyết định, nên ngày hạn chuyển sang màu đỏ. Với cài đặt thông thường, Minh nhận lời nhắc vào ngày 29: "Vẫn đang chờ bạn phê duyệt". Nếu đến ngày 30 Minh vẫn chưa quyết định, người phụ trách lộ trình sẽ được báo.

> Ngày hạn được đặt khi bước bắt đầu. Nếu sau đó có người đổi thời hạn của lộ trình, ngày hạn trên các yêu cầu đang chờ vẫn giữ nguyên.

> Nếu bước hiện tại có hạn xử lý, hạn đó hiện ở đây để người duyệt biết khi nào cần đưa ra quyết định.

> Lời nhắc gửi trước và sau hạn

> Bạn có thể xem hạn xử lý ở đây. Khi yêu cầu chuyển sang bước khác, hãy xem lại vì bước đó có thể có hạn riêng.

### sent in by

**English**

> The name of the person who asked for the approval, and when they did it. To send something in means to pass it on to be checked. For a pay run, this is the person who pressed Submit for approval.

You see it on every card, in the line under the title. Only this person, or someone who looks after approvals, can take the request back while it is still waiting.

> Chi prepares the December pay run and presses Submit for approval on 26 December 2026. The line under the card's title then reads "sent in by Chi", followed by when she did it.

> If you sent something in by mistake, open it and press Withdraw it while it is still waiting. A pay run goes back to Draft, and you can send it in again later.

> This is the person who submitted this request. On a pay run, it is the person who pressed Submit for approval. It can be someone other than the person now being asked to approve it.

> Who sent a run in, named on Home · The approval trail on the record

> The sender’s name stays with this request as it passes from one person to the next. Look at Waiting for to find out whose decision is needed now.

**Tiếng Việt**

> Tên người đã xin phê duyệt, và thời điểm họ gửi. Gửi một việc đi nghĩa là chuyển nó cho người khác kiểm tra. Với đợt lương, đây là người đã bấm Gửi để phê duyệt.

Bạn thấy thông tin này trên mọi thẻ, ở dòng dưới tiêu đề. Chỉ người này, hoặc người phụ trách phê duyệt, mới thu hồi được yêu cầu khi nó còn đang chờ.

> Chi chuẩn bị đợt lương tháng 12 và bấm Gửi để phê duyệt vào ngày 26/12/2026. Dòng dưới tiêu đề của thẻ khi đó ghi "người gửi Chi", kèm thời điểm Chi gửi.

> Nếu bạn lỡ gửi nhầm, hãy mở yêu cầu và bấm Thu hồi khi nó còn đang chờ. Đợt lương trở về Nháp, và bạn có thể gửi lại sau.

> Đây là người đã gửi yêu cầu. Với đợt lương, đó là người đã bấm Gửi để phê duyệt. Người gửi có thể khác với người hiện được mời duyệt.

> Ai đã gửi đợt lương, được nêu trên Trang chủ · Dấu vết phê duyệt trên hồ sơ

> Tên người gửi vẫn đi cùng yêu cầu khi yêu cầu chuyển từ người này sang người khác. Bạn xem mục Đang chờ để biết hiện cần ai quyết định.
