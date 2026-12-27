"""Bilingual help for Workforce Today."""

MANIFESTS = {
    'wftoday': {
        'model': None,
        'templates': ['pb_today/static/src/xml/pb_today.xml', 'pb_today/static/src/js/pb_today.js'],
        'purpose': {
            'en': 'Check the day’s shifts, attendance and approved leave for the selected team.',
            'vi': 'Bạn xem lịch ca, chấm công và đơn nghỉ đã duyệt trong ngày của nhóm đang chọn.',
        },
        'path': {
            'tag': 'pb_workforce',
            'lens': 'today',
        },
        'before': [],
        'after': [],
        'fields': [
            {
                'key': 'total',
                'derived': True,
                'column': {
                    'en': 'on the board',
                    'vi': 'trên bảng',
                },
                'anchor': 'wf-today',
                'target': ':root .pbtd-count',
                'note_kind': 'know',
                'from': 'pb_today/models/pb_today.py:get_today_data',
                'plain': {
                    'en': 'This counts the active employees who have a scheduled shift, a check-in or approved leave for the day you selected. Someone with more than one of these still counts once.',
                    'vi': 'Đây là số nhân viên đang làm việc có ca theo lịch, có lần chấm vào hoặc có đơn nghỉ đã duyệt trong ngày bạn chọn. Người có nhiều hơn một trong các mục này vẫn chỉ được tính một lần.',
                },
                'example': {
                    'en': 'Mai has a shift and has checked in. Hùng has approved leave. Together they add two people to the board.',
                    'vi': 'Mai có ca theo lịch và đã chấm vào. Hùng có đơn nghỉ đã duyệt. Hai người được tính là hai nhân viên trên bảng.',
                },
                'how': {
                    'en': 'The board includes published or completed shifts, attendance and approved leave for the chosen day. It counts each active employee once within the selected department.',
                    'vi': 'Bảng dùng ca đã công bố hoặc đã hoàn tất, bản chấm công và đơn nghỉ đã duyệt trong ngày đang xem. Trong phòng ban đã chọn, mỗi nhân viên đang làm việc chỉ được tính một lần.',
                },
                'if_changed': {
                    'en': 'Selecting a department can change this total. Typing a name filters the list below while the total still covers the selected department.',
                    'vi': 'Chọn phòng ban khác có thể làm đổi số tổng. Khi nhập tên, bạn lọc danh sách bên dưới nhưng số tổng vẫn tính cho phòng ban đang chọn.',
                },
                'note': {
                    'en': 'An employee with no shift, check-in or approved leave for that day can be absent from the board. Use People when you need the full employee list.',
                    'vi': 'Nhân viên không có ca, không chấm vào và không có đơn nghỉ đã duyệt trong ngày đó có thể không xuất hiện trên bảng. Bạn mở mục Nhân viên khi cần danh sách nhân viên đầy đủ.',
                },
            },
            {
                'key': 'on_shift',
                'derived': True,
                'column': {
                    'en': 'On shift',
                    'vi': 'Theo ca',
                },
                'anchor': 'wf-today',
                'target': ':root .pbtd-tile--green .pbtd-tile__l',
                'note_kind': 'know',
                'from': 'pb_today/models/pb_today.py:_row',
                'plain': {
                    'en': 'These people have checked in and their latest attendance for the selected day has no check-out. The count comes from recorded attendance, so use it to find open time records.',
                    'vi': 'Những người này đã chấm vào và lần chấm công gần nhất trong ngày đang xem chưa có giờ ra. Con số lấy từ bản chấm công, giúp bạn tìm các lượt chấm chưa kết thúc.',
                },
                'example': {
                    'en': 'Mai checked in at 08:00. At 10:00 she still has no check-out, so the board includes her under On shift.',
                    'vi': 'Mai chấm vào lúc 8 giờ. Đến 10 giờ, Mai vẫn chưa có giờ ra nên bảng tính Mai vào mục Theo ca.',
                },
                'how': {
                    'en': 'The board checks the last attendance for each person. A scheduled shift alone does not put someone in this count.',
                    'vi': 'Bảng kiểm tra lần chấm công cuối của từng người. Chỉ có ca theo lịch thì chưa đủ để được tính ở đây.',
                },
                'if_changed': {
                    'en': 'Choose On shift to see the people behind the number. Recording their check-out changes which group they appear in after the board refreshes.',
                    'vi': 'Bạn chọn Theo ca để xem những người được tính. Sau khi họ chấm ra và bảng được làm mới, họ sẽ chuyển sang nhóm tương ứng.',
                },
                'note': {
                    'en': 'Someone who forgot to check out can still appear here. Check their time record before using this figure to say who is physically at work.',
                    'vi': 'Người quên chấm ra vẫn có thể xuất hiện ở đây. Bạn kiểm tra bản chấm công trước khi dùng con số này để xác nhận ai đang có mặt tại nơi làm việc.',
                },
            },
            {
                'key': 'late',
                'derived': True,
                'column': {
                    'en': 'Late',
                    'vi': 'Trễ',
                },
                'anchor': 'wf-today',
                'target': ':root .pbtd-tile--rose .pbtd-tile__l',
                'note_kind': 'know',
                'from': 'pb_today/models/pb_today.py:_lateness',
                'plain': {
                    'en': 'Late compares the arrival with the scheduled shift start and allows the extra minutes set by the company. On the current day it can also include someone whose shift has started but who has no arrival recorded yet. Approved leave for part of the day is never counted as late.',
                    'vi': 'Mục Trễ so giờ đến với giờ bắt đầu ca, có tính khoảng thời gian công ty cho phép đến muộn. Trong ngày hiện tại, người đã đến giờ vào ca nhưng chưa có giờ đến cũng có thể được tính. Giờ nghỉ đã duyệt trong ngày không bao giờ bị tính là trễ.',
                },
                'example': {
                    'en': 'Mai starts at 08:00 and her company allows five minutes. If her arrival is recorded at 08:09, she appears under Late. She can also appear under On shift.',
                    'vi': 'Mai bắt đầu ca lúc 8 giờ và công ty cho phép đến muộn năm phút. Nếu giờ đến là 8 giờ 9 phút, Mai xuất hiện trong mục Trễ. Mai cũng có thể xuất hiện trong mục Theo ca.',
                },
                'how': {
                    'en': 'The board checks the shift arrival if one is recorded, otherwise the first attendance check-in. It needs a scheduled start to measure lateness.',
                    'vi': 'Bảng dùng giờ đến ghi trên ca nếu có, nếu không thì dùng lần chấm vào đầu tiên. Phải có giờ bắt đầu theo lịch mới tính được độ trễ.',
                },
                'if_changed': {
                    'en': 'Selecting Late narrows the list to people flagged as late. It leaves the shift and the attendance unchanged.',
                    'vi': 'Chọn Trễ sẽ lọc danh sách để chỉ hiện những người được ghi nhận đi trễ. Lịch ca và bản chấm công vẫn giữ nguyên.',
                },
                'note': {
                    'en': 'Late overlaps the other counts. Adding it to On shift can count the same person twice.',
                    'vi': 'Mục Trễ có thể trùng với các nhóm khác. Nếu cộng Trễ với Theo ca thì một người có thể được tính hai lần.',
                },
            },
            {
                'key': 'not_started',
                'derived': True,
                'column': {
                    'en': 'Not started',
                    'vi': 'Chưa bắt đầu',
                },
                'anchor': 'wf-today',
                'target': ':root .pbtd-tile--amber .pbtd-tile__l',
                'note_kind': 'know',
                'from': 'pb_today/models/pb_today.py:_row',
                'plain': {
                    'en': 'These people have a scheduled shift without attendance recorded for this day and without approved leave in its place. Check the shift time before following up.',
                    'vi': 'Những người này có ca theo lịch nhưng chưa có chấm công trong ngày và không có đơn nghỉ đã duyệt cho ngày đó. Bạn xem giờ bắt đầu ca trước khi hỏi nhân viên.',
                },
                'example': {
                    'en': 'Hùng starts at 14:00. At 10:00 his shift can already appear under Not started even though it is still four hours away.',
                    'vi': 'Hùng bắt đầu ca lúc 14 giờ. Lúc 10 giờ, ca của Hùng có thể đã xuất hiện trong mục Chưa bắt đầu dù còn bốn giờ mới đến giờ làm.',
                },
                'how': {
                    'en': 'The board first checks attendance and approved leave. A scheduled person with neither falls into this group.',
                    'vi': 'Bảng kiểm tra chấm công và đơn nghỉ đã duyệt trước. Người có ca theo lịch nhưng không có cả hai được xếp vào nhóm này.',
                },
                'if_changed': {
                    'en': 'Choose the count to read the names and shifts. A later check-in can move a person to On shift when the board refreshes.',
                    'vi': 'Bạn chọn con số để xem tên và ca làm. Sau khi nhân viên chấm vào, người đó có thể chuyển sang Theo ca khi bảng được làm mới.',
                },
                'note': {
                    'en': 'This number alone does not tell you who missed work. An upcoming shift and a missing check-in can both appear here.',
                    'vi': 'Chỉ nhìn con số này chưa thể biết ai đã nghỉ làm. Cả ca chưa đến giờ và trường hợp thiếu lần chấm vào đều có thể xuất hiện ở đây.',
                },
            },
            {
                'key': 'checked_out',
                'derived': True,
                'column': {
                    'en': 'Checked out',
                    'vi': 'Đã về',
                },
                'anchor': 'wf-today',
                'target': ':root .pbtd-tile--cyan .pbtd-tile__l',
                'note_kind': 'know',
                'from': 'pb_today/models/pb_today.py:_row',
                'plain': {
                    'en': 'These employees have a check-out on their latest attendance for the selected day. Use the list to see whose most recent recorded spell of work has ended.',
                    'vi': 'Những nhân viên này có giờ ra trên lần chấm công gần nhất trong ngày bạn chọn. Danh sách cho biết ai đã kết thúc lượt làm việc được ghi nhận gần nhất.',
                },
                'example': {
                    'en': 'Mai checks out at noon and checks in again at 13:00. After the second check-in appears, her latest attendance is open and she appears under On shift.',
                    'vi': 'Mai chấm ra lúc 12 giờ rồi chấm vào lại lúc 13 giờ. Khi lần chấm vào thứ hai xuất hiện, lượt làm việc mới nhất đang mở nên Mai xuất hiện trong mục Theo ca.',
                },
                'how': {
                    'en': 'The board checks the most recent attendance for the day, even when the person checked in several times.',
                    'vi': 'Bảng xem lần chấm công gần nhất trong ngày, kể cả khi một người đã chấm vào nhiều lần.',
                },
                'if_changed': {
                    'en': 'Choose Checked out to filter the names below. Choosing the count leaves the recorded time as it is.',
                    'vi': 'Bạn chọn Đã về để lọc tên bên dưới. Thao tác này giữ nguyên giờ chấm công đã ghi.',
                },
                'note': {
                    'en': 'For a split shift, check the later attendance as well as the morning one before reporting that someone has finished for the day.',
                    'vi': 'Nếu nhân viên có ca làm nhiều đợt trong ngày, bạn kiểm tra cả lần chấm công sau buổi sáng trước khi báo họ đã làm xong trong ngày.',
                },
            },
            {
                'key': 'on_leave',
                'derived': True,
                'column': {
                    'en': 'On leave',
                    'vi': 'Đang nghỉ phép',
                },
                'anchor': 'wf-today',
                'target': ':root .pbtd-tile--slate .pbtd-tile__l',
                'note_kind': 'know',
                'from': 'pb_today/models/pb_today.py:_row',
                'plain': {
                    'en': 'These employees have approved leave covering the selected day and no attendance recorded for that day. Open the list to see who is included.',
                    'vi': 'Những nhân viên này có đơn nghỉ đã duyệt cho ngày bạn chọn và không có chấm công trong ngày đó. Bạn mở danh sách để xem những ai được tính.',
                },
                'example': {
                    'en': 'Hùng has approved leave on Tuesday and no Tuesday check-in. His name appears under On leave on Tuesday’s board.',
                    'vi': 'Hùng có đơn nghỉ đã duyệt cho thứ Ba và không chấm vào hôm đó. Tên Hùng xuất hiện trong mục Đang nghỉ phép trên bảng thứ Ba.',
                },
                'how': {
                    'en': 'The board checks attendance before leave. If the person also has attendance, the latest check-in and check-out decide their group.',
                    'vi': 'Bảng xét chấm công trước đơn nghỉ. Nếu người đó cũng có chấm công, lần chấm vào và ra gần nhất quyết định họ thuộc nhóm nào.',
                },
                'if_changed': {
                    'en': 'Choose On leave to filter the board. The leave request and its approval stay as recorded.',
                    'vi': 'Bạn chọn Đang nghỉ phép để lọc bảng. Đơn nghỉ và kết quả duyệt vẫn giữ nguyên.',
                },
                'note': {
                    'en': 'Use the leave request when you need the dates or approval details. This board groups people for the selected day.',
                    'vi': 'Khi cần ngày nghỉ hoặc thông tin phê duyệt, bạn xem đơn nghỉ. Bảng này phân nhóm nhân viên theo ngày đang chọn.',
                },
            },
            {
                'key': 'updated',
                'derived': True,
                'column': {
                    'en': 'Updated',
                    'vi': 'Đã cập nhật',
                },
                'anchor': 'wf-today',
                'target': ':root .pbtd-upd',
                'note_kind': 'know',
                'from': 'pb_today/models/pb_today.py:get_today_data',
                'plain': {
                    'en': 'This is the time of the last board update. The attendance and leave figures on the page come from that update.',
                    'vi': 'Đây là giờ cập nhật bảng gần nhất. Số liệu chấm công và nghỉ phép đang hiển thị được lấy ở lần cập nhật đó.',
                },
                'example': {
                    'en': 'Mai calls to say she just checked in. Lan looks at Updated, refreshes the board and checks Mai’s row again.',
                    'vi': 'Mai báo vừa chấm vào. Lan xem giờ cập nhật, làm mới bảng rồi kiểm tra lại dòng của Mai.',
                },
                'how': {
                    'en': 'When the board loads successfully, the server sends the time along with the counts.',
                    'vi': 'Khi bảng tải thành công, hệ thống trả về thời điểm cập nhật cùng với số liệu.',
                },
                'if_changed': {
                    'en': 'Refresh now asks for the day’s data again. A new update time can appear even when everyone is still in the same group.',
                    'vi': 'Nút làm mới tải lại dữ liệu của ngày đang xem. Giờ cập nhật có thể đổi dù mọi người vẫn thuộc nhóm cũ.',
                },
                'note': {
                    'en': 'To find an employee’s arrival time, read that person’s attendance. Updated tells you when the board was read.',
                    'vi': 'Muốn biết giờ đến của một nhân viên, bạn xem bản chấm công của người đó. Giờ cập nhật là lúc hệ thống đọc dữ liệu để hiển thị bảng.',
                },
            },
            {
                'key': 'board',
                'derived': True,
                'column': {
                    'en': 'Board',
                    'vi': 'Bảng',
                },
                'anchor': 'wf-today',
                'target': ':root .pbtd-seg__b:first-child > span:last-child',
                'note_kind': 'know',
                'from': 'pb_today/models/pb_today.py:get_today_data',
                'plain': {
                    'en': 'Board shows the list of people for the selected day. Use it to read a person’s shift and attendance together before following up.',
                    'vi': 'Mục Bảng hiển thị danh sách nhân viên của ngày đang chọn. Bạn xem cả ca theo lịch và thông tin chấm công của một người trước khi liên hệ.',
                },
                'example': {
                    'en': 'Lan wants to see whether Mai checked out after her morning shift. She opens Board and finds Mai in the list.',
                    'vi': 'Lan muốn biết Mai đã chấm ra sau ca sáng chưa. Lan mở Bảng và tìm Mai trong danh sách.',
                },
                'how': {
                    'en': 'The list uses the day and department shown in Workforce. A selected count or a search can narrow the rows on screen.',
                    'vi': 'Danh sách dùng ngày và phòng ban đang chọn trong Lực lượng lao động. Khi chọn một số đếm hoặc nhập từ khóa tìm kiếm, số dòng hiển thị có thể ít đi.',
                },
                'if_changed': {
                    'en': 'Choosing Board returns to the list from the map. The same attendance records remain available when you change views.',
                    'vi': 'Chọn Bảng sẽ đưa bạn từ bản đồ về danh sách. Khi chuyển cách xem, bạn vẫn đang xem cùng các bản chấm công.',
                },
                'note': {
                    'en': 'The list can show up to 200 people at a time. If the board reports more, narrow the department to see the people you need.',
                    'vi': 'Danh sách hiển thị tối đa 200 người mỗi lần. Nếu bảng báo còn người khác, bạn thu hẹp phạm vi theo phòng ban để tìm những người cần xem.',
                },
            },
            {
                'key': 'map',
                'derived': True,
                'column': {
                    'en': 'Map',
                    'vi': 'Bản đồ',
                },
                'anchor': 'wf-today',
                'target': ':root .pbtd-seg__b:nth-child(2) > span:last-child',
                'note_kind': 'know',
                'from': 'pb_today/static/src/js/pb_today.js:setView',
                'plain': {
                    'en': 'Map opens the driver map in the main area of Today. Choose Board to return to the people and their attendance rows.',
                    'vi': 'Bản đồ mở bản đồ tài xế trong phần chính của trang Hôm nay. Bạn chọn Bảng để quay lại danh sách nhân viên và thông tin chấm công.',
                },
                'example': {
                    'en': 'Lan is reading the attendance list when a colleague asks about the driver map. She opens Map, then selects Board to continue checking the list.',
                    'vi': 'Lan đang xem danh sách chấm công thì đồng nghiệp hỏi về bản đồ tài xế. Lan mở Bản đồ rồi chọn Bảng để tiếp tục kiểm tra danh sách.',
                },
                'how': {
                    'en': 'The switch displays a different view of the workspace. The map has its own display, and the board has the attendance rows.',
                    'vi': 'Nút chuyển thay đổi phần đang hiển thị. Mục Bản đồ có giao diện riêng, còn mục Bảng hiển thị các dòng chấm công.',
                },
                'if_changed': {
                    'en': 'Opening Map does not record a check-in. To check whether a person has clocked in, return to Board and look at their attendance.',
                    'vi': 'Mở Bản đồ không tạo lần chấm vào. Để kiểm tra một người đã chấm vào hay chưa, bạn quay về Bảng và xem chấm công của người đó.',
                },
                'note': {
                    'en': 'Today remembers the last view in this browser when browser storage is available. Choose Board if the map appears first next time.',
                    'vi': 'Nếu trình duyệt cho phép lưu, trang Hôm nay sẽ nhớ cách xem gần nhất. Lần sau, nếu bản đồ mở trước, bạn chọn Bảng để quay lại danh sách.',
                },
            },
            {
                'key': 'pulse',
                'derived': True,
                'column': {
                    'en': 'Team pulse',
                    'vi': 'Chỉ số đội nhóm',
                },
                'anchor': 'wf-today',
                'target': ':root .pbtd-pulse__b > .l',
                'note_kind': 'know',
                'from': 'pb_ess_workforce/models/shift_pulse.py:get_pulse_tile',
                'plain': {
                    'en': 'Team pulse shows the average of anonymous shift ratings over the last seven days. The number beside it counts ratings submitted in that period.',
                    'vi': 'Mục này cho biết điểm đánh giá ca trung bình trong bảy ngày gần nhất. Nhân viên đánh giá ẩn danh. Con số bên cạnh là số lượt đánh giá trong khoảng thời gian đó.',
                },
                'example': {
                    'en': 'Lan sees six ratings. She reads the average as a summary of six responses, without attributing a rating to any particular employee.',
                    'vi': 'Lan thấy sáu lượt đánh giá. Lan đọc điểm trung bình của sáu lượt phản hồi và không gán điểm nào cho một nhân viên cụ thể.',
                },
                'how': {
                    'en': 'The summary uses ratings in the current companies and the selected department. It appears only when there are at least five ratings.',
                    'vi': 'Phần tổng hợp dùng các lượt đánh giá thuộc những công ty đang chọn và phòng ban đang xem. Phải có ít nhất năm lượt đánh giá mới hiển thị kết quả.',
                },
                'if_changed': {
                    'en': 'Choosing a smaller department may hide the summary when it has too few responses. The attendance counts still use the day you selected.',
                    'vi': 'Khi chọn phòng ban ít người hơn, phần tổng hợp có thể ẩn nếu chưa đủ lượt phản hồi. Số liệu chấm công vẫn tính theo ngày bạn đang xem.',
                },
                'note': {
                    'en': 'The seven-day period is counted from today. Choosing an earlier attendance date does not turn it into a rating for that day.',
                    'vi': 'Khoảng bảy ngày được tính từ hôm nay. Chọn một ngày chấm công trước đó không biến điểm trung bình thành điểm riêng của ngày đó.',
                },
            },
        ],
        'actions': [],
        'station': 'wftoday',
    },
}
