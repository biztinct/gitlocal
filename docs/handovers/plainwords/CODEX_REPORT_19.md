# Batch 19 · Overtime and Bonus Hours

On Overtime, five cards explain the requests waiting for a decision, the number of people nearing their monthly limit, the split on each request, the rules and limits, and the way into Bonus Hours. A person with a 40-hour monthly limit appears in the near-limit count at 36 hours. The queue counts requests instead of people.

Five more cards explain Date, Min bonus (h), Group by, total bonus h and Export CSV on Bonus Hours. The Vietnamese minimum and total previously described money. Both now say hours above the limit. The overtime-type filter also has its Vietnamese name. A displayed month runs from the first through today. The minimum applies to each request. The review reads up to 5,000 requests and the download includes up to 20,000.

| Where | Isolated demo check |
|---|---|
| English at 1,440 pixels | Opened five cards on the populated Overtime board and five on Bonus Hours. All available tabs opened. The default month showed the empty state. |
| Vietnamese at 390 pixels | Opened the same ten cards and read their tabs. Choosing a custom date range showed eight hours across four requests. Grouping by department showed four groups. The review fitted the screen. |
| Readability | The white text on Apply originally measured below the required contrast. The darker amber now measures 6.45 to 1. Keyboard focus shows a dark outline three pixels wide. |

We did not approve or refuse overtime, change a rule, export employee records or make 20,000 requests to exercise the download limit. People with restricted access were not separately logged in for these checks. The optional refusal note is passed by the screen, but the decision code does not use the note. We could not establish that its text reaches the employee. Other controls in the queue, filters and detailed rows still need their own help. Independent Vietnamese review is pending.

The translation ledger recorded 64 entries. There are 22 guide screens with field cards, out of 81. The field-text check passed all 230 cards with 12 warnings. The source check passed all 22 manifests with zero findings. The wording audit found no unexplained terms in the changed help. Seven Learn suites and four PayAI suites passed. One PayAI suite repeated its earlier arrival-check failure with 67 passes and one failure. The Vietnamese overwrite check sampled 465 values.

## Release

Commit 983e0c0e8 shipped in release pbrel-20261207-101549-79423. Workforce 19.0.4.25.1 and Learn 19.0.20.13.25 were installed across Payobook, the template, the test clone, Rize and Sudima. Each upgrade finished with zero errors. All 216 deployed custom modules matched the released files and installed versions matched across all five databases. In live Chrome at 1,440 pixels the approval queue had five requests. All five board labels and all five labels on Bonus Hours opened their cards and all available tabs in English. Vietnamese was checked on the isolated demo.

## Three strongest passages

### near or over the ceiling

**English**

> Mai has a monthly limit of 40 hours. When the hours counted for Mai reach 36, the figure includes her. More overtime this month still counts Mai as one person.

**Tiếng Việt**

> Giới hạn của Mai là 40 giờ mỗi tháng. Khi số giờ được tính của Mai đạt 36, bảng sẽ tính Mai vào đây. Nếu làm thêm trong tháng, Mai vẫn chỉ được tính là một người.

### Approval queue

**English**

> Find the employee and the date of the overtime before you decide. On a waiting request, the hours after the arrow show how much fits within the limits. An extra amount marked b shows hours above the limits.

**Tiếng Việt**

> Trước khi quyết định, bạn kiểm tra tên nhân viên và ngày tăng ca. Với đơn đang chờ, số giờ sau mũi tên cho biết phần còn trong giới hạn. Nếu có số giờ kèm chữ b, đó là phần vượt giới hạn.

### Min bonus (h)

**English**

> Lan enters 2. A request with two hours above the limit appears. Two separate requests with one hour each fall below the minimum.

**Tiếng Việt**

> Lan nhập 2. Đơn có hai giờ vượt giới hạn sẽ xuất hiện. Nếu có hai đơn riêng, mỗi đơn chỉ vượt một giờ, cả hai đều dưới mức lọc.

## Three passages that could be more specific

### pending approvals

**English**

> Select this number to see the requests waiting for a decision. Choosing the number changes which requests you see in the queue.

**Tiếng Việt**

> Bạn chọn con số này để xem các đơn đang chờ quyết định. Khi chọn, bạn sẽ thấy các đơn đó trong hàng chờ.

### Bonus Hours

**English**

> Changing the dates or applying a filter changes which requests appear in the review.

**Tiếng Việt**

> Khi bạn đổi khoảng ngày hoặc áp dụng bộ lọc, danh sách sẽ hiện các đơn phù hợp.

### Date

**English**

> The review compares your dates with the date on each approved request that has hours above the limit.

**Tiếng Việt**

> Danh sách đối chiếu khoảng ngày bạn chọn với ngày tăng ca trên từng đơn đã duyệt có giờ vượt giới hạn.
