"""Bilingual field help for Overtime and Bonus Hours."""

MANIFESTS = {
    'wfovertime': {
        'model': None,
        'templates': ['pb_hr_workforce/static/src/xml/pb_ot_desk.xml', 'pb_hr_workforce/static/src/js/pb_ot_desk.js', 'pb_import_kit/static/src/xml/quiet_board.xml'],
        'purpose': {
            'en': 'Read the overtime requests waiting for a decision and see how many hours fit within the limits.',
            'vi': 'Bạn xem các đơn tăng ca đang chờ quyết định và kiểm tra bao nhiêu giờ còn trong giới hạn.',
        },
        'path': {
            'tag': 'pb_workforce',
            'lens': 'overtime',
        },
        'before': [],
        'after': [],
        'fields': [
            {
                'key': 'pending',
                'derived': True,
                'column': {
                    'en': 'pending approvals',
                    'vi': "chờ duyệt",
                },
                'target': ':root .pbim-glance .pbim-gl:nth-child(1) .pbim-gl-l',
                'anchor': 'wf-overtime',
                'from': 'pb_hr_workforce/models/ot_desk.py:_kpis',
                'note_kind': 'know',
                'plain': {
                    'en': 'This is the number of overtime requests waiting for a decision in the companies you are viewing. It includes earlier requests that are still waiting.',
                    'vi': 'Đây là số đơn tăng ca đang chờ quyết định tại các công ty bạn đang xem. Những đơn cũ chưa được duyệt vẫn được tính.',
                },
                'example': {
                    'en': 'Lan sees three pending approvals on Monday. One request is for the previous Friday. She can find it here because it is still waiting.',
                    'vi': 'Thứ Hai, Lan thấy có ba đơn chờ duyệt. Một đơn xin tăng ca cho thứ Sáu tuần trước. Đơn này vẫn xuất hiện vì chưa có quyết định.',
                },
                'how': {
                    'en': 'Each submitted request counts once. The board counts requests across dates.',
                    'vi': 'Mỗi đơn đã gửi và còn chờ duyệt được tính một lần. Bảng đếm đơn ở tất cả các ngày.',
                },
                'if_changed': {
                    'en': 'Select this number to see the requests waiting for a decision. Choosing the number changes which requests you see in the queue.',
                    'vi': 'Bạn chọn con số này để xem các đơn đang chờ quyết định. Khi chọn, bạn sẽ thấy các đơn đó trong hàng chờ.',
                },
                'note': {
                    'en': 'One employee can have several requests waiting. Read the date on each one.',
                    'vi': 'Một nhân viên có thể có nhiều đơn chờ duyệt. Bạn xem ngày trên từng đơn.',
                },
            },
            {
                'key': 'limit',
                'derived': True,
                'column': {
                    'en': 'near or over the ceiling',
                    'vi': "gần hoặc vượt mức trần",
                },
                'target': ':root .pbim-glance .pbim-gl:nth-child(2) .pbim-gl-l',
                'anchor': 'wf-overtime',
                'from': 'pb_hr_workforce/models/ot_desk.py:_over_ceiling_count',
                'note_kind': 'know',
                'plain': {
                    'en': 'This counts people whose overtime hours have reached at least nine tenths of their monthly limit. The board checks hours from the first day of this month through today.',
                    'vi': 'Đây là số người đã dùng ít nhất chín phần mười giới hạn giờ tăng ca trong tháng. Bảng kiểm tra số giờ từ đầu tháng đến hôm nay.',
                },
                'example': {
                    'en': 'Mai has a monthly limit of 40 hours. When the hours counted for Mai reach 36, the figure includes her. More overtime this month still counts Mai as one person.',
                    'vi': 'Giới hạn của Mai là 40 giờ mỗi tháng. Khi số giờ được tính của Mai đạt 36, bảng sẽ tính Mai vào đây. Nếu làm thêm trong tháng, Mai vẫn chỉ được tính là một người.',
                },
                'how': {
                    'en': 'The board adds the regular overtime hours recorded on each person’s submitted and approved requests. It compares the result with that person’s monthly limit.',
                    'vi': 'Bảng cộng số giờ tăng ca trong giới hạn đã ghi trên các đơn đang chờ và đã duyệt của từng người. Sau đó bảng so số giờ đó với giới hạn tháng của người ấy.',
                },
                'if_changed': {
                    'en': 'As the recorded hours change, someone can enter or leave the count. Employees with no monthly limit set are left out.',
                    'vi': 'Khi số giờ được ghi nhận thay đổi, một người có thể được thêm vào hoặc ra khỏi số đếm. Nhân viên chưa có giới hạn tháng sẽ được bỏ qua.',
                },
                'note': {
                    'en': 'The date of the overtime determines which month it belongs to. This figure gives you a count of people. It does not open a list of their names.',
                    'vi': 'Ngày làm thêm xác định số giờ thuộc tháng nào. Con số này cho biết có bao nhiêu người. Bạn không thể mở danh sách tên từ đây.',
                },
            },
            {
                'key': 'queue',
                'derived': True,
                'column': {
                    'en': 'Overtime requests',
                    'vi': 'Yêu cầu làm thêm giờ',
                },
                'target': ':root .pbot-queuepanel .panel-h .ttl',
                'anchor': 'wf-overtime',
                'from': 'pb_hr_workforce/models/ot_desk.py:_queue_cards',
                'note_kind': 'know',
                'plain': {
                    'en': 'Find the employee and the date of the overtime before you decide. On a waiting request, the hours after the arrow show how much fits within the limits. An extra amount marked b shows hours above the limits.',
                    'vi': 'Trước khi quyết định, bạn kiểm tra tên nhân viên và ngày tăng ca. Với đơn đang chờ, số giờ sau mũi tên cho biết phần còn trong giới hạn. Nếu có số giờ kèm chữ b, đó là phần vượt giới hạn.',
                },
                'example': {
                    'en': 'Hùng asks for three hours. If only two fit within his limits, the card can show two hours after the arrow and one extra hour alongside them.',
                    'vi': 'Hùng xin tăng ca ba giờ. Nếu chỉ còn hai giờ trong giới hạn, thẻ đơn có thể hiện hai giờ sau mũi tên và thêm một giờ bên cạnh.',
                },
                'how': {
                    'en': 'For a waiting request, the split uses actual hours if recorded and otherwise uses planned hours. For a decided request, the card reads the split saved on the request.',
                    'vi': 'Với đơn đang chờ, hệ thống chia số giờ theo số giờ thực tế nếu có, hoặc dùng số giờ dự kiến. Với đơn đã có quyết định, thẻ hiện phần giờ đã lưu trên đơn.',
                },
                'if_changed': {
                    'en': 'If other requests use up more of the allowance before you decide, the split on a waiting request can change.',
                    'vi': 'Nếu các đơn khác dùng thêm giờ trong giới hạn trước khi bạn quyết định, phần giờ trên đơn đang chờ có thể thay đổi.',
                },
                'note': {
                    'en': 'Use the date and the type of overtime to tell two requests from the same person apart.',
                    'vi': 'Nếu một người có hai đơn, bạn xem ngày và loại tăng ca để phân biệt.',
                },
            },
            {
                'key': 'rules',
                'derived': True,
                'column': {
                    'en': 'Overtime rules & ceilings',
                    'vi': 'Quy định và mức trần làm thêm giờ',
                },
                'target': ':root [data-coach=wf-ot-rules] .panel-h .ttl',
                'anchor': 'wf-overtime',
                'from': 'pb_hr_workforce/models/ot_desk.py:_config_gallery',
                'note_kind': 'know',
                'plain': {
                    'en': 'Read the hour limits for your current company here. Below them, each rule shows the days it covers. A rule can also show its time window and whether it requires approval.',
                    'vi': 'Bạn xem giới hạn giờ tăng ca của công ty đang chọn tại đây. Bên dưới, mỗi quy định cho biết những ngày áp dụng. Quy định cũng có thể hiện khung giờ và yêu cầu phê duyệt.',
                },
                'example': {
                    'en': 'Lan needs to check which days a weekend rule covers. She finds the rule by name and reads the highlighted days on its card.',
                    'vi': 'Lan cần kiểm tra quy định tăng ca cuối tuần áp dụng cho ngày nào. Lan tìm thẻ theo tên quy định rồi xem các ngày được tô đậm.',
                },
                'how': {
                    'en': 'The hour limits come from the settings used for your current company. The cards below show active overtime rules.',
                    'vi': 'Các giới hạn giờ lấy từ thiết lập đang áp dụng cho công ty bạn chọn. Các thẻ bên dưới hiển thị quy định tăng ca đang dùng.',
                },
                'if_changed': {
                    'en': 'Open a rule card to inspect that rule. Opening it leaves the hours on the requests you were reviewing as they were.',
                    'vi': 'Bạn mở thẻ quy định để xem chi tiết. Việc mở thẻ không làm thay đổi số giờ trên các đơn đang xem.',
                },
                'note': {
                    'en': 'A dash means the board has no positive limit to display for that period. Check the other periods too when reviewing a request.',
                    'vi': 'Dấu gạch ngang nghĩa là bảng không có giới hạn lớn hơn 0 để hiện cho kỳ đó. Khi xem đơn, bạn cũng nên kiểm tra giới hạn của các kỳ khác.',
                },
            },
            {
                'key': 'bonus',
                'derived': True,
                'column': {
                    'en': 'Bonus Hours',
                    'vi': 'Giờ Thưởng',
                },
                'target': ':root [data-coach=wf-ot-bonus] > span:last-child',
                'anchor': 'wf-overtime',
                'from': 'pb_hr_workforce/models/ot_desk.py:_bonus_domain',
                'note_kind': 'know',
                'plain': {
                    'en': 'Open Bonus Hours to review overtime recorded above the limits. The review includes approved requests that have hours in this part. You can narrow the list to the dates or employee you want to check.',
                    'vi': 'Bạn mở Giờ Thưởng để xem phần tăng ca vượt giới hạn đã được ghi nhận. Danh sách gồm các đơn đã duyệt có phần giờ này. Bạn có thể lọc theo ngày hoặc nhân viên cần kiểm tra.',
                },
                'example': {
                    'en': 'Hùng has one hour above the limit on an approved request. Lan opens Bonus Hours and searches for Hùng to find that hour.',
                    'vi': 'Một đơn đã duyệt của Hùng có một giờ vượt giới hạn. Lan mở Giờ Thưởng rồi tìm tên Hùng để xem giờ đó.',
                },
                'how': {
                    'en': 'The review reads the hours above the limit saved on approved requests in the companies you are viewing.',
                    'vi': 'Danh sách lấy số giờ vượt giới hạn đã lưu trên các đơn được duyệt tại các công ty bạn đang xem.',
                },
                'if_changed': {
                    'en': 'Changing the dates or applying a filter changes which requests appear in the review.',
                    'vi': 'Khi bạn đổi khoảng ngày hoặc áp dụng bộ lọc, danh sách sẽ hiện các đơn phù hợp.',
                },
                'note': {
                    'en': 'If you need to check a payment, look at the payslip as well. This review shows overtime hours.',
                    'vi': 'Nếu cần kiểm tra tiền đã trả, bạn xem thêm phiếu lương. Mục này cho biết số giờ tăng ca.',
                },
            },
            {
                'key': 'date',
                'derived': True,
                'column': {
                    'en': 'Date',
                    'vi': 'Ngày',
                },
                'target': ':root .pbot-bonus .rail-sec:first-child .rl-h',
                'anchor': 'wf-overtime',
                'from': 'pb_hr_workforce/models/ot_desk.py:_preset_range',
                'note_kind': 'know',
                'plain': {
                    'en': 'Choose the dates when the overtime was worked. This week runs from Monday through Sunday. This month starts on the first day of the month and runs through today.',
                    'vi': 'Bạn chọn khoảng ngày nhân viên đã làm thêm. Tuần này tính từ thứ Hai đến hết Chủ nhật. Tháng này tính từ ngày đầu tháng đến hôm nay.',
                },
                'example': {
                    'en': 'On Wednesday, Lan chooses This week to look for Monday’s overtime. To check the previous week, she chooses Custom range and enters its dates.',
                    'vi': 'Vào thứ Tư, Lan chọn Tuần này để tìm giờ tăng ca hôm thứ Hai. Muốn xem tuần trước, Lan chọn khoảng ngày tùy chỉnh rồi nhập ngày đầu và ngày cuối.',
                },
                'how': {
                    'en': 'The review compares your dates with the date on each approved request that has hours above the limit.',
                    'vi': 'Danh sách đối chiếu khoảng ngày bạn chọn với ngày tăng ca trên từng đơn đã duyệt có giờ vượt giới hạn.',
                },
                'if_changed': {
                    'en': 'A preset refreshes the review straight away. After entering your own dates, choose Apply to refresh it.',
                    'vi': 'Khi chọn một khoảng ngày có sẵn, danh sách cập nhật ngay. Nếu tự nhập ngày, bạn chọn Áp dụng để cập nhật.',
                },
                'note': {
                    'en': 'A request approved today can belong to last month if that is when the person worked the hours.',
                    'vi': 'Đơn được duyệt hôm nay vẫn có thể thuộc tháng trước nếu nhân viên đã làm thêm vào tháng trước.',
                },
            },
            {
                'key': 'minimum',
                'derived': True,
                'column': {
                    'en': 'Min bonus (h)',
                    'vi': 'Số giờ vượt giới hạn tối thiểu',
                },
                'target': ':root .pbot-bonus .fld:has(input[type=number]) > span',
                'anchor': 'wf-overtime',
                'from': 'pb_hr_workforce/models/ot_desk.py:_bonus_domain',
                'note_kind': 'know',
                'plain': {
                    'en': 'Enter the smallest number of hours above the limit you want to see on a single request. Requests with exactly that many hours are included.',
                    'vi': 'Bạn nhập số giờ vượt giới hạn ít nhất cần có trên một đơn. Đơn có đúng số giờ bạn nhập cũng sẽ xuất hiện.',
                },
                'example': {
                    'en': 'Lan enters 2. A request with two hours above the limit appears. Two separate requests with one hour each fall below the minimum.',
                    'vi': 'Lan nhập 2. Đơn có hai giờ vượt giới hạn sẽ xuất hiện. Nếu có hai đơn riêng, mỗi đơn chỉ vượt một giờ, cả hai đều dưới mức lọc.',
                },
                'how': {
                    'en': 'The review checks the hours above the limit recorded on each approved request.',
                    'vi': 'Danh sách kiểm tra số giờ vượt giới hạn đã ghi trên từng đơn được duyệt.',
                },
                'if_changed': {
                    'en': 'Choose Apply after changing this number. Clear the box and choose Apply again to see smaller amounts too.',
                    'vi': 'Sau khi đổi số giờ, bạn chọn Áp dụng. Muốn xem cả các đơn có ít giờ hơn, bạn xóa số trong ô rồi chọn Áp dụng lần nữa.',
                },
                'note': {
                    'en': 'Enter hours here. You can enter half an hour as 0.5.',
                    'vi': 'Bạn nhập số giờ vào đây. Nếu là nửa giờ, bạn có thể nhập 0,5.',
                },
                'example_short': {
                    'en': '2 hours on one request.',
                    'vi': '2 giờ trên một đơn.',
                },
            },
            {
                'key': 'group',
                'derived': True,
                'column': {
                    'en': 'Group by',
                    'vi': 'Nhóm theo',
                },
                'target': ':root .pbot-bonus .grp-switch .lbl',
                'anchor': 'wf-overtime',
                'from': 'pb_hr_workforce/models/ot_desk.py:_group_key',
                'note_kind': 'know',
                'plain': {
                    'en': 'Choose how to add the hours together. Employee shows a separate total for each person. Department combines the requests from each department. You can also group them by day, week or month.',
                    'vi': 'Bạn chọn cách cộng giờ. Nhân viên cho biết tổng số giờ của từng người. Phòng ban gộp các đơn theo từng phòng ban. Bạn cũng có thể nhóm theo ngày, tuần hoặc tháng.',
                },
                'example': {
                    'en': 'Mai and Hùng each have one hour above the limit in the warehouse. Group by Department to see two hours together. Choose Employee to see one hour beside each name.',
                    'vi': 'Mai và Hùng ở cùng bộ phận kho, mỗi người có một giờ vượt giới hạn. Bạn chọn nhóm theo Phòng ban để thấy tổng hai giờ, hoặc chọn Nhân viên để thấy một giờ bên cạnh từng tên.',
                },
                'how': {
                    'en': 'Each group adds up the hours above the limit on the matching requests in the review.',
                    'vi': 'Mỗi nhóm cộng số giờ vượt giới hạn trên các đơn phù hợp trong danh sách.',
                },
                'if_changed': {
                    'en': 'Choosing a group refreshes the review and takes you to the first page of requests.',
                    'vi': 'Khi chọn cách nhóm, danh sách cập nhật và đưa bạn về trang đầu tiên của các đơn.',
                },
                'note': {
                    'en': 'Read the request count alongside the hours. One person can have more than one approved request.',
                    'vi': 'Bạn xem số đơn cùng với số giờ. Một người có thể có nhiều đơn đã duyệt.',
                },
            },
            {
                'key': 'total',
                'derived': True,
                'column': {
                    'en': 'total bonus h',
                    'vi': 'Tổng số giờ vượt giới hạn',
                },
                'target': ':root .pbot-bonus .totals .tot:first-child span',
                'anchor': 'wf-overtime',
                'from': 'pb_hr_workforce/models/ot_desk.py:get_bonus_hours',
                'note_kind': 'know',
                'plain': {
                    'en': 'This total adds the hours above the limits on the approved requests included in the review. The number beside it tells you how many requests were counted.',
                    'vi': 'Đây là tổng số giờ vượt giới hạn trên các đơn đã duyệt được tính trong danh sách. Số bên cạnh cho biết đã tính bao nhiêu đơn.',
                },
                'example': {
                    'en': 'Lan sees three hours and two requests. She reads the detail rows to see whether the requests belong to the same employee.',
                    'vi': 'Lan thấy ba giờ và hai đơn. Lan xem các dòng chi tiết để biết hai đơn có thuộc cùng một nhân viên hay không.',
                },
                'how': {
                    'en': 'The review reads up to 5,000 matching requests, starting with the most recent overtime dates. The total includes requests beyond the current page within that limit.',
                    'vi': 'Danh sách đọc tối đa 5.000 đơn phù hợp, bắt đầu từ ngày tăng ca gần nhất. Tổng số giờ bao gồm cả đơn ở các trang sau trong giới hạn đó.',
                },
                'if_changed': {
                    'en': 'Change the dates or apply a narrower filter to see the hours for a smaller set of requests.',
                    'vi': 'Bạn đổi khoảng ngày hoặc áp dụng bộ lọc cụ thể hơn để xem tổng số giờ của một nhóm đơn nhỏ hơn.',
                },
                'note': {
                    'en': 'If you see the warning that the scan reached its limit, narrow the date range before using the total for a report.',
                    'vi': 'Nếu thấy thông báo đã đạt giới hạn số đơn được đọc, bạn thu hẹp khoảng ngày trước khi dùng số tổng để lập báo cáo.',
                },
            },
            {
                'key': 'export',
                'derived': True,
                'column': {
                    'en': 'Export CSV',
                    'vi': 'Xuất CSV',
                },
                'target': ':root .pbot-sub-head .pbot-btn > span:last-child',
                'anchor': 'wf-overtime',
                'from': 'pb_hr_workforce/models/ot_desk.py:export_bonus_csv',
                'note_kind': 'know',
                'plain': {
                    'en': 'Download the matching requests as a file you can open in a spreadsheet. Each row shows an employee, department, overtime date and type, and the hours recorded within and above the limits.',
                    'vi': 'Bạn tải các đơn phù hợp về dưới dạng tệp có thể mở trong bảng tính. Mỗi dòng cho biết nhân viên, phòng ban, ngày và loại tăng ca, cùng số giờ trong và vượt giới hạn.',
                },
                'example': {
                    'en': 'Lan needs the warehouse requests for August. She chooses those dates, enters the department and checks the results before downloading the file.',
                    'vi': 'Lan cần các đơn của bộ phận kho trong tháng Tám. Lan chọn khoảng ngày đó, nhập phòng ban rồi kiểm tra kết quả trước khi tải tệp.',
                },
                'how': {
                    'en': 'The file uses the current filter values. It includes matching requests beyond the page on screen, up to 20,000 rows.',
                    'vi': 'Tệp dùng các giá trị lọc hiện tại. Tệp có cả các đơn phù hợp ở những trang khác, tối đa 20.000 dòng.',
                },
                'if_changed': {
                    'en': 'Downloading makes a copy of the request details. The requests keep their recorded hours and approval status.',
                    'vi': 'Khi tải xuống, bạn nhận một bản sao chi tiết các đơn. Số giờ và trạng thái duyệt trên đơn vẫn được giữ nguyên.',
                },
                'note': {
                    'en': 'If the download message says it reached the row limit, choose a shorter date range and download that part separately.',
                    'vi': 'Nếu thông báo tải xuống cho biết đã đạt giới hạn số dòng, bạn chọn khoảng ngày ngắn hơn rồi tải riêng phần đó.',
                },
            },
        ],
    },
}
