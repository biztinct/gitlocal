# -*- coding: utf-8 -*-
"""LEARNREV P5a - screen manifest for Workforce > Time.

Read by pb_learn's guide; never imported by this module. Plain data only.
Nothing on this screen is an editable field of one record: it is four views of
the same week (the lens tabs), and the Exceptions count is worked out per call
by `pb.time.hub`. So every entry is `derived` from the code that produces it,
checked by the truth gate. Every sentence in English and Vietnamese.
"""

_XML = 'pb_time_hub/static/src/xml/time_hub.xml'
_JS = 'pb_time_hub/static/src/js/time_hub.js'
_PY = 'pb_time_hub/models/time_hub.py'
# CLOCK-3: the Time clocks lens (pb_clock) and the Import lens's mode cards
_CLOCK_JS = 'pb_clock/static/src/js/clock_lens.js'
_CLOCK_IMPORT = 'pb_clock/wizards/attendance_import.py'

MANIFESTS = {
    'wftime': {
        'model': None,
        'templates': [_XML, _JS, _CLOCK_JS, _CLOCK_IMPORT],
        # PAYAI DESK P1 - the Screen guide card: its one line, the names of the
        # inner tabs (time_hub.js publishes which one is showing), and a `tab`
        # on each field that belongs to one tab. Exceptions has none: its
        # number is on every tab.
        'line': {
            'en': "Check everyone's hours before payroll.",
            'vi': 'Kiểm tra giờ làm của mọi người trước khi tính lương.',
        },
        'tabs': {
            'timeline': {'en': 'Timeline', 'vi': 'Dòng thời gian'},
            'grid': {'en': 'Hours grid', 'vi': 'Bảng giờ làm'},
            'exceptions': {'en': 'Exceptions', 'vi': 'Ngoại lệ'},
            'import': {'en': 'Import', 'vi': 'Nhập'},
            'clocks': {'en': 'Time clocks', 'vi': 'Máy chấm công'},
        },
        'purpose': {
            'en': 'Choose a week, fortnight or month to review attendance. Timeline groups the hours by date. Hours grid lets you follow one person across the period. Open Exceptions to check why a day needs attention. The line of five steps at the top shows how far the period is from payroll, for the same people as the tab below it; press a step to go where it is done. A step you cannot open says Managers only.',
            'vi': 'Bạn chọn một tuần, hai tuần hoặc một tháng để kiểm tra chấm công. Dòng thời gian nhóm số giờ theo ngày. Bảng giờ làm giúp bạn theo dõi một người trong cả kỳ. Mở Ngoại lệ để xem vì sao một ngày cần kiểm tra. Dòng năm bước ở trên cùng cho biết kỳ này còn cách tính lương bao xa, cho đúng những người mà tab bên dưới đang hiện; bấm vào một bước để đến nơi làm bước đó. Bước nào bạn không mở được sẽ ghi Chỉ dành cho quản lý.',
        },
        'path': {'tag': 'pb_workforce', 'lens': 'time'},
        'before': [
            {'screen': 'wftoday',
             'why': {'en': "Today shows who is in now; Time shows the whole week.",
                     'vi': "Hôm nay cho thấy ai đang có mặt; Chấm công cho thấy cả tuần."}},
        ],
        'after': [
            {'screen': 'wfclose',
             'why': {'en': "Once the week's exceptions are clear, close the week "
                           "so payroll can use it.",
                     'vi': "Khi các ngoại lệ của tuần đã xử lý xong, hãy chốt tuần "
                           "để bảng lương sử dụng."}},
        ],
        'fields': [
            {
                'key': 'timeline', 'derived': True, 'tab': 'timeline',
                'info': False,
                'column': {'en': "Timeline", 'vi': "Dòng thời gian"},
                'from': _JS + ':lenses',
                'how': {
                    'en': 'Each tile is one date. It brings together attendance and recorded overtime for the people who match your filters. Choose Week, Fortnight or Month to set how much of the calendar you see.',
                    'vi': 'Mỗi ô là một ngày. Các ô tổng hợp chấm công và giờ tăng ca đã ghi nhận của những người khớp với bộ lọc. Bạn chọn xem theo tuần, hai tuần hoặc tháng để thay đổi khoảng ngày trên lịch.',
                },
                'if_changed': {
                    'en': 'Open a date to see everyone on that day, one line each, with their clock times. Reading the day changes nothing. To fix a day, use Fix on Exceptions.',
                    'vi': 'Bạn mở một ngày để xem mọi người trong ngày đó, mỗi người một dòng, kèm giờ chấm công. Xem ngày không làm thay đổi gì. Muốn sửa một ngày, hãy dùng Sửa ở Ngoại lệ.',
                },
                'anchor': 'wf-time',
                # PLAINWORDS P2a — plain help (tone B).
                'plain': {
                    'en': "The Timeline tab shows your staff's hours as a calendar. You choose "
                          "Week, Fortnight or Month at the top. Each day is one tile.\n\nEach tile "
                          "says how many people have attendance that day, and adds up their "
                          "hours. Normal hours are the hours worked from clock in to clock out. "
                          "Overtime worked is extra time on top of the normal day, which is "
                          "usually paid at a higher rate. A tile also says how many people's "
                          "days need a look, for example a day with no clock-out.\n\nPress "
                          "a day to open the day view. It has one line per person: the shift, "
                          "clock in and clock out (like 07:30 AM), and a bar that shows the "
                          "shift, the time worked, overtime and night hours. Use the chips "
                          "(Needs a look, Late, No clock times, On leave) or type a name. Open a "
                          "line to see every clock record and where it came from. The arrows, "
                          "or the left and right keys, go to the day before or after. Fix on "
                          "Exceptions takes you to that person's day to fix it.\n\nThe line "
                          "above the calendar adds up the whole period, and Download Excel gives "
                          "you the same figures as a spreadsheet.",
                    'vi': "Tab Dòng thời gian cho thấy giờ làm của nhân viên dưới dạng lịch. Bạn "
                          "chọn Week (tuần), Fortnight (hai tuần) hoặc Month (tháng) ở phía "
                          "trên. Mỗi ngày là một ô.\n\nMỗi ô cho biết hôm đó có bao nhiêu người có "
                          "chấm công, và cộng giờ làm của họ lại. Giờ thường là số giờ làm từ "
                          "lúc chấm vào đến lúc chấm ra. Làm thêm đã làm là giờ làm thêm ngoài "
                          "ngày làm bình thường, thường được trả với mức cao hơn. Mỗi ô cũng cho "
                          "biết có bao nhiêu ngày công cần xem lại, ví dụ một ngày không có giờ "
                          "ra.\n\nBấm vào một ngày để mở màn hình xem ngày. Mỗi người một dòng: "
                          "ca làm, giờ vào và giờ ra (ví dụ 07:30 AM), và một thanh cho thấy ca, "
                          "thời gian đã làm, làm thêm và giờ làm đêm. Dùng các mục lọc (Cần xem "
                          "lại, Đi muộn, Không có giờ chấm công, Nghỉ phép) hoặc gõ tên. Mở một "
                          "dòng để xem mọi lượt chấm và nguồn của nó. Các mũi tên, hoặc phím "
                          "trái và phải, chuyển sang ngày trước hoặc ngày sau. Sửa ở Ngoại lệ "
                          "đưa bạn đến ngày của người đó để sửa.\n\nDòng phía trên lịch cộng "
                          "tổng cả kỳ, và nút Tải Excel tải các con số đó về dưới dạng "
                          "bảng tính.",
                },
                'example': {
                    'en': "You choose Week and go to 7–13 December 2026. The tile for Wednesday "
                          "9 says 40 people with clock records, 320 normal hours, 12 overtime "
                          "worked and 2 to review. You press it. The day view lists all 40 "
                          "people. You press the Needs a look chip: Hà and Minh both show No "
                          "clock-out. You open Hà's line and see one clock record, 07:30 AM from "
                          "the time clock.",
                    'vi': "Bạn chọn Week và đến tuần 7–13/12/2026. Ô của thứ Tư ngày 9 ghi 40 "
                          "người có giờ chấm công, 320 giờ thường, 12 giờ làm thêm đã làm, và 2 "
                          "mục cần xem lại. Bạn bấm vào ô đó. Màn hình xem ngày liệt kê cả 40 "
                          "người. Bạn bấm mục Cần xem lại: Hà và Minh đều hiện Không có giờ ra. "
                          "Bạn mở dòng của Hà và thấy một lượt chấm, 07:30 AM từ máy chấm công.",
                },
                'note_kind': 'know',
                'note': {
                    'en': "Overtime worked includes overtime that nobody has approved yet, so it "
                          "is not the overtime that will be paid. Nothing on this tab changes "
                          "anyone's hours or pay. Times follow each person's work zone, and the "
                          "day view says which zone that is.",
                    'vi': "Làm thêm đã làm có cả phần làm thêm chưa ai duyệt, nên đó chưa phải "
                          "là giờ làm thêm sẽ được trả lương. Không có gì trên tab này làm thay "
                          "đổi giờ làm hay lương của ai. Giờ theo múi giờ nơi làm việc của từng "
                          "người, và màn hình xem ngày ghi rõ múi giờ đó.",
                },
            },
            {
                'key': 'week_grid', 'derived': True, 'tab': 'grid',
                'info': False,
                'column': {'en': 'Hours grid', 'vi': 'Bảng giờ làm'},
                'from': _JS + ':lenses',
                'how': {
                    'en': 'Each row belongs to an employee. Use the buttons above the table to choose what each day shows: Overall, or one or more kinds of hours. Read across to Period total for the sum over the selected dates.',
                    'vi': 'Mỗi dòng là một nhân viên. Dùng các nút phía trên bảng để chọn mỗi ngày hiện gì: Tổng quan, hoặc một hay nhiều loại giờ. Đọc sang cột tổng cuối kỳ để biết tổng trong khoảng ngày đã chọn.',
                },
                'if_changed': {
                    'en': 'Choose a day in someone’s row to open that person’s days, with every clock record. To enter or correct hours in the weekly entry screen, choose Edit weekly entries above the table.',
                    'vi': 'Bạn chọn một ngày trên dòng nhân viên để mở các ngày của người đó, kèm mọi lượt chấm công. Muốn nhập hoặc sửa giờ trên màn hình nhập liệu theo tuần, hãy chọn Nhập giờ theo tuần phía trên bảng.',
                },
                'anchor': 'wf-time',
                # PLAINWORDS P2a — plain help (tone B). TIMESHEETS S4: buttons,
                # Overall, clock times, 8.5 or 8 h 30 min, Excel like the screen.
                'plain': {
                    'en': "On the screen this tab is called Hours grid. It is a table of "
                          "everyone's hours: one line per person, one column per day, and the "
                          "Period total at the end. The bottom line adds up all the people that "
                          "match your filters.\n\nThe buttons above the table choose what each "
                          "day shows. Overall shows the whole day in one small cell: clock in and "
                          "clock out, normal hours with overtime as a \"+\", a thin bar for normal, "
                          "overtime and night hours, and a coloured dot (all good, needs a look, "
                          "leave, day off, absent or public holiday). Or switch on one or more kinds "
                          "of hours: Normal hours, Overtime worked, Overtime approved, Over the "
                          "limit (estimate), Bonus hours approved and Night hours. Clock times adds "
                          "the first clock-in and last clock-out. A purple corner means a time was "
                          "typed in by hand. The 8.5 / 8 h 30 min switch sets how hours are written. "
                          "Payobook remembers your choices.\n\nPress a cell to see that person's "
                          "days and every clock record. Download Excel gives you what is on the "
                          "screen; Full report gives every sheet for payroll checks. To type hours "
                          "in or change them, press Edit weekly entries.",
                    'vi': "Trên màn hình, tab này có tên Bảng giờ làm. Đó là bảng giờ "
                          "làm của mọi người: mỗi người một dòng, mỗi ngày một cột, và cột "
                          "tổng cả kỳ ở cuối. Dòng dưới cùng cộng tất cả những người khớp với "
                          "bộ lọc của bạn.\n\nCác nút phía trên bảng chọn mỗi ngày hiện gì. "
                          "Tổng quan hiện cả ngày trong một ô nhỏ: giờ vào và giờ ra, giờ thường "
                          "kèm giờ làm thêm dạng \"+\", một thanh mảnh cho giờ thường, làm thêm và "
                          "giờ làm đêm, và một chấm màu (ổn cả, cần xem lại, nghỉ phép, ngày nghỉ, "
                          "vắng mặt hoặc ngày lễ). Hoặc bật một hay nhiều loại giờ: Giờ thường, "
                          "Làm thêm đã làm, Làm thêm đã duyệt, Vượt mức (ước tính), Giờ thưởng đã "
                          "duyệt và Giờ làm đêm. Giờ chấm công thêm giờ vào đầu tiên và giờ ra "
                          "cuối cùng. Góc màu tím nghĩa là giờ được nhập tay. Nút 8.5 / 8 g 30 ph "
                          "chọn cách viết số giờ. Payobook nhớ lựa chọn của bạn.\n\nBấm vào một ô "
                          "để xem các ngày của người đó và mọi lượt chấm. Tải Excel cho bạn đúng "
                          "những gì trên màn hình; Báo cáo đầy đủ có mọi trang để kiểm tra lương. "
                          "Muốn nhập hoặc sửa giờ, hãy bấm Nhập giờ theo tuần.",
                },
                'example': {
                    'en': "You choose Month for December 2026 and press Overtime worked and "
                          "Overtime approved. Minh's cell for 3 December shows 2 and 2; his cell "
                          "for 10 December shows 3 and 0, because nobody has approved it yet. You "
                          "switch to 8 h 30 min and a 2.5 reads 2 h 30 min. You press Download "
                          "Excel: the file has the same two kinds of hours, written the same way.",
                    'vi': "Bạn chọn Month cho tháng 12/2026 và bấm Làm thêm đã làm và Làm thêm "
                          "đã duyệt. Ô ngày 3/12 của Minh hiện 2 và 2; ô ngày 10/12 hiện 3 và 0, "
                          "vì chưa ai duyệt. Bạn chuyển sang 8 g 30 ph và số 2,5 thành 2 g 30 ph. "
                          "Bạn bấm Tải Excel: tệp có đúng hai loại giờ đó, viết cùng một cách.",
                },
                'note_kind': 'mistake',
                'note': {
                    'en': "Trying to type hours into this table. Its cells only open a panel to "
                          "read. Press Edit weekly entries to enter hours, or use Fix on "
                          "Exceptions to change a day that came from a time clock.",
                    'vi': "Cố gõ giờ vào bảng này. Các ô chỉ mở một khung để xem. Hãy bấm Nhập "
                          "giờ theo tuần để nhập giờ, hoặc dùng Sửa ở Ngoại lệ để sửa một ngày "
                          "lấy từ máy chấm công.",
                },
            },
            {
                'key': 'exceptions', 'derived': True,
                'info': False,
                'column': {'en': "Exceptions", 'vi': "Ngoại lệ"},
                'from': _PY + ':get_hub_summary',
                'how': {
                    'en': 'The number beside Exceptions counts issues found for the selected week and people. One missing clock-out, for example, means someone’s arrival was recorded but the workday is still open. Open the tab to check the entries behind the number.',
                    'vi': 'Số cạnh mục Ngoại lệ là số vấn đề được phát hiện trong tuần ở những người đang xem. Ví dụ, thiếu giờ ra nghĩa là đã có giờ vào nhưng ngày làm việc vẫn chưa kết thúc trên hệ thống. Bạn mở mục này để xem các trường hợp đang được tính.',
                },
                'if_changed': {
                    'en': 'Pick the right clock-in and clock-out on the row and press Save times. If you work in HR or payroll, a fix to someone else\'s day applies at once and the row leaves the list. A team manager\'s fix for their team goes to HR, unless it moves the time by less than 15 minutes. A fix to your own day always waits for approval, however small: it goes to your manager, or to HR when you have no manager. The row then says who must approve it, for example Waiting for approval · HR, and the recorded hours stay as they were until then. Your own fixes from the last 10 minutes are listed at the top of the tab, each with Undo.',
                    'vi': 'Chọn đúng giờ vào và giờ ra ngay trên dòng rồi bấm Lưu giờ. Nếu bạn làm nhân sự hoặc tiền lương, bản sửa cho ngày của người khác có hiệu lực ngay và dòng đó rời khỏi danh sách. Bản sửa của quản lý nhóm cho người trong nhóm sẽ được gửi cho nhân sự duyệt, trừ khi nó chỉ dời giờ chưa tới 15 phút. Bản sửa cho ngày của chính bạn luôn phải chờ duyệt, dù nhỏ đến đâu: nó được gửi cho quản lý của bạn, hoặc cho nhân sự nếu bạn không có quản lý. Khi đó dòng ghi rõ ai cần duyệt, ví dụ Đang chờ duyệt · Nhân sự, và giờ đã ghi nhận giữ nguyên cho đến lúc ấy. Các bản sửa của bạn trong 10 phút qua được liệt kê ở đầu tab, mỗi bản có nút Hoàn tác.',
                },
                'anchor': 'wf-time',
                # PLAINWORDS P2a — plain help (tone B). TIMESHEETS S1 — fix on the row.
                'plain': {
                    'en': "An exception is a day that does not look right. The system finds them "
                          "by putting each person's shift next to their punches. A shift is the "
                          "planned working time for a day, for example 08:00 AM to 05:00 PM. A "
                          "punch is a tap on the time clock when someone arrives or leaves.\n\n"
                          "The number on the tab counts the exceptions in the chosen week. There "
                          "are four kinds. No clock-in or clock-out: there was a shift but no "
                          "punch at all. No clock-out: someone punched in, and the day is still "
                          "open many hours later. Late arrival and Early departure: the punch is "
                          "later or earlier than the shift by more than the minutes your company "
                          "allows.\n\nThe first two kinds are fixed on the row itself. Pick the "
                          "times with the clock, or press Use shift times, choose a reason and "
                          "press Save times. Tick several rows to fix them together. More options "
                          "opens the full correction form.\n\nWas the person away? Use a link "
                          "under the times. Convert to leave makes a leave request. It goes for "
                          "approval like any other leave request. Mark as day off takes the shift "
                          "off the roster, with a reason. Mark as absent keeps the day as an "
                          "absence for pay and clears the row. A line manager can convert a "
                          "day of their direct reports to leave. Nobody can mark their own "
                          "day as day off, absent or leave here.\n\nA whole day of approved leave, a day on an approved "
                          "business trip, or a paid public holiday with no clock times, is never "
                          "counted. A leave request "
                          "for the whole day that is waiting for approval is not counted either, "
                          "and the day comes back if the leave is refused. Nor are days "
                          "before the person's first contract started. A half day of leave does "
                          "not hide the other half: a missing punch on that day is still counted.",
                    'vi': "Ngoại lệ là một ngày có điều gì đó không đúng. Hệ thống tìm ra chúng "
                          "bằng cách đặt ca làm của mỗi người cạnh các lượt chấm của họ. Ca làm "
                          "là giờ làm đã lên lịch cho một ngày, ví dụ 08:00 AM đến 05:00 PM. "
                          "Lượt chấm là một lần quẹt máy chấm công khi ai đó đến hoặc về.\n\n"
                          "Con số trên tab đếm các ngoại lệ trong tuần đã chọn. Có bốn loại. "
                          "Không có giờ vào và giờ ra: có ca làm nhưng không có lượt chấm nào. "
                          "Không có giờ ra: ai đó đã chấm vào, và nhiều giờ sau ngày đó vẫn còn "
                          "mở. Đến muộn và về sớm: lượt chấm muộn hơn hoặc sớm hơn ca làm quá số "
                          "phút công ty bạn cho phép.\n\nHai loại đầu được sửa ngay trên dòng. "
                          "Chọn giờ bằng đồng hồ, hoặc bấm Dùng giờ của ca, chọn lý do rồi bấm "
                          "Lưu giờ. Đánh dấu nhiều dòng để sửa cùng lúc. Thêm lựa chọn mở biểu "
                          "mẫu chỉnh sửa đầy đủ.\n\nNgười đó vắng mặt? Hãy dùng một liên kết "
                          "dưới ô giờ. Chuyển thành nghỉ phép tạo một đơn nghỉ phép. Đơn được "
                          "gửi duyệt như mọi đơn nghỉ phép khác. Đánh dấu là ngày nghỉ bỏ ca "
                          "đó khỏi lịch làm, kèm lý do. Đánh dấu là vắng mặt giữ ngày đó là "
                          "ngày vắng khi tính lương và xóa dòng khỏi danh sách. Quản lý trực "
                          "tiếp có thể chuyển một ngày của nhân viên báo cáo trực tiếp cho mình "
                          "thành nghỉ phép. Không ai được đánh dấu ngày của chính mình là ngày "
                          "nghỉ, vắng mặt hay nghỉ phép ở đây.\n\nMột ngày "
                          "nghỉ phép trọn ngày đã duyệt, một ngày đi công tác đã duyệt, hoặc một "
                          "ngày lễ có lương không có giờ chấm công, không bao giờ bị đếm. Đơn nghỉ trọn "
                          "ngày đang chờ duyệt cũng không bị đếm, và ngày đó quay lại nếu đơn "
                          "bị từ chối. Những ngày trước "
                          "khi hợp đồng đầu tiên của người đó bắt đầu cũng không bị đếm. Nghỉ nửa "
                          "ngày thì không che được nửa ngày còn lại: nếu ngày đó thiếu lượt chấm, "
                          "nó vẫn bị đếm.",
                },
                'example': {
                    'en': "In the week of 7 December 2026, Giang's shift on Tuesday starts at "
                          "08:00 AM and Giang punches in at 08:40 AM. Dũng has a shift on "
                          "Thursday and no punch at all. The tab shows 2. Dũng says he forgot his "
                          "card. On his row you press Use shift times, which fills 08:00 AM and "
                          "05:00 PM, pick Forgot to clock and press Save times. If you work in HR, "
                          "the row leaves and the number goes down to 1 straight away. If you are "
                          "his manager, the row says Waiting for approval · HR until someone in HR approves it.",
                    'vi': "Trong tuần bắt đầu ngày 7/12/2026, ca làm thứ Ba của Giang bắt đầu "
                          "lúc 08:00 AM và Giang chấm vào lúc 08:40 AM. Dũng có ca làm thứ Năm "
                          "nhưng không có lượt chấm nào. Tab hiện số 2. Dũng cho biết anh quên "
                          "mang thẻ. Trên dòng của Dũng, bạn bấm Dùng giờ của ca để điền 08:00 AM "
                          "và 05:00 PM, chọn Quên chấm công rồi bấm Lưu giờ. Nếu bạn làm nhân sự, "
                          "dòng đó rời đi và con số giảm xuống 1 ngay. Nếu bạn là quản lý của "
                          "Dũng, dòng ghi Đang chờ duyệt · Nhân sự cho đến khi nhân sự duyệt.",
                },
                'note_kind': 'know',
                'note': {
                    'en': "The number goes down when a row is dealt with: the times are saved, "
                          "a leave request is made, or the day is marked as day off or absent. A "
                          "time fix that is waiting for approval does not lower it yet. Undo works "
                          "for 10 minutes, and only for the person who did it. A leave request "
                          "that someone has started to approve is withdrawn in Time off. A real late "
                          "arrival stays on the list, because it is a true record of that day.",
                    'vi': "Con số giảm khi một dòng đã được xử lý: giờ đã được lưu, đơn nghỉ "
                          "phép đã được tạo, hoặc ngày đó được đánh dấu là ngày nghỉ hay vắng mặt. "
                          "Một lần sửa giờ đang chờ duyệt thì chưa làm con số giảm. Hoàn tác dùng "
                          "được trong 10 phút, và chỉ cho người đã làm việc đó. Đơn nghỉ phép đã "
                          "có người bắt đầu duyệt thì rút lại trong Nghỉ phép. Một lần đến muộn thật vẫn nằm trong danh "
                          "sách, vì đó là ghi nhận đúng của ngày hôm ấy.",
                },
            },
            {
                'key': 'import', 'derived': True, 'tab': 'import',
                'info': False,
                'column': {'en': "Import", 'vi': "Nhập"},
                'from': _JS + ':lenses',
                'how': {
                    'en': 'Choose the kind of attendance file you have. The preview shows what can be read from the file and which rows need attention before you confirm the import.',
                    'vi': 'Bạn chọn loại tệp chấm công đang có. Phần xem trước cho biết hệ thống đọc được gì và những dòng nào cần kiểm tra trước khi bạn xác nhận nhập.',
                },
                'if_changed': {
                    'en': 'Check the dates, people and hours in the preview. Confirm only when the rows you intend to bring into attendance are ready.',
                    'vi': 'Bạn đối chiếu ngày, nhân viên và số giờ ở phần xem trước. Chỉ xác nhận khi đã kiểm tra xong các dòng muốn đưa vào dữ liệu chấm công.',
                },
                'anchor': 'wf-time',
                # PLAINWORDS P2a — plain help (tone B).
                'plain': {
                    'en': "The Import tab brings hours in from a file, so nobody has to type "
                          "them. It goes in four steps: Upload, Columns, Check and Done.\n\nFirst "
                          "you choose the kind of file. Attendance days is a CSV or Excel file "
                          "with one row per person per day: Employee, Date, Check-in and, if you "
                          "have it, Check-out. Time-clock punches is a file of taps straight "
                          "from a time clock. Then you tell the system which column holds what. "
                          "At Check you see what the file holds before anything is saved. Only "
                          "the last press adds the hours.\n\nTimes in the file are read as each "
                          "person's local time.\n\nRecent imports, beside the file box, lists "
                          "each import: who, when, the file and the rows added and skipped. "
                          "The latest one has Undo this import. It first tells you in numbers "
                          "what it will do, then removes the clock records the file added and "
                          "puts back any it changed or removed, also those a time-clock file "
                          "joined to another day. Records someone changed afterwards stay, "
                          "and it says how many. Undo is refused when pay for those days is "
                          "already confirmed or paid, or the days are closed.",
                    'vi': "Tab Nhập đưa giờ làm vào từ một tệp, để không ai phải gõ tay. Có bốn "
                          "bước: Tải lên, Cột, Kiểm tra và Hoàn tất.\n\nTrước tiên bạn chọn loại "
                          "tệp. Ngày công là tệp CSV hoặc Excel, mỗi người mỗi ngày một dòng: "
                          "Nhân viên, Ngày, Giờ vào và, nếu có, Giờ ra. Lượt chấm từ máy chấm "
                          "công là tệp các lần quẹt lấy thẳng từ máy chấm công. Sau đó bạn cho "
                          "hệ thống biết cột nào chứa thông tin gì. Ở bước Kiểm tra, bạn thấy "
                          "trong tệp có gì trước khi bất cứ thứ gì được lưu. Chỉ lần bấm cuối "
                          "cùng mới thêm giờ làm vào.\n\nGiờ trong tệp được hiểu theo giờ địa "
                          "phương của từng người.\n\nPhần Các lần nhập gần đây, cạnh ô tải tệp, "
                          "liệt kê từng lần nhập: ai nhập, lúc nào, tệp nào, bao nhiêu dòng được "
                          "thêm và bị bỏ qua. Lần gần nhất có nút Hoàn tác lần nhập này. Trước "
                          "hết nút cho bạn biết bằng con số những gì sẽ xảy ra, rồi xoá các bản "
                          "ghi chấm công tệp đã thêm và trả lại như cũ những bản ghi tệp đã đổi "
                          "hoặc đã xoá, kể cả những bản ghi mà tệp máy chấm công đã gộp sang "
                          "ngày khác. Bản ghi nào có người sửa sau đó thì được giữ nguyên, và "
                          "nút cho biết có bao nhiêu bản ghi như vậy. Không thể hoàn tác khi "
                          "lương của những ngày đó đã được xác nhận hoặc đã trả, hoặc các ngày "
                          "đó đã chốt.",
                },
                'example': {
                    'en': "You upload a file with 250 rows, one per person per day for the week "
                          "of 7 December 2026. The system guesses the columns, and you press "
                          "Check the file. It shows 248 valid and 2 flagged, because those two "
                          "rows have no date. You press Import 248 rows. The last screen says "
                          "248 clock records added and 2 skipped of 250 rows.",
                    'vi': "Bạn tải lên một tệp có 250 dòng, mỗi người mỗi ngày một dòng cho tuần "
                          "bắt đầu 7/12/2026. Hệ thống tự đoán các cột, và bạn bấm Kiểm tra tệp. "
                          "Kết quả là 248 dòng hợp lệ và 2 dòng bị gắn cờ, vì hai dòng đó không "
                          "có ngày. Bạn bấm Import 248 rows (nhập 248 dòng). Màn hình cuối ghi "
                          "đã nhập 248 dòng và bỏ qua 2 trong 250 dòng.",
                },
                'note_kind': 'mistake',
                'note': {
                    'en': "Loading a second file to correct the first. A row whose hours overlap "
                          "hours already recorded for that person is skipped, so nothing is "
                          "counted twice, but nothing is corrected either. If the first file was "
                          "wrong, press Undo this import on it while it is still the latest and "
                          "its days are not closed or paid, then load the right file. To change "
                          "one day that is already there, send a correction.",
                    'vi': "Nạp một tệp thứ hai để sửa tệp đầu. Dòng nào có giờ trùng với giờ đã "
                          "ghi cho người đó sẽ bị bỏ qua, nên không có gì bị tính hai lần, nhưng "
                          "cũng không có gì được sửa. Nếu tệp đầu bị sai, hãy bấm Hoàn tác lần "
                          "nhập này cho tệp đó khi nó vẫn là lần nhập gần nhất và các ngày của "
                          "nó chưa chốt và chưa trả lương, rồi nạp tệp đúng. Muốn thay đổi một "
                          "ngày đã có, hãy gửi đề nghị chỉnh sửa.",
                },
            },
            {
                'key': 'time_clocks', 'derived': True, 'tab': 'clocks',
                'info': False,
                'column': {'en': "Time clocks", 'vi': "Máy chấm công"},
                'from': _CLOCK_JS + ':hero',
                'how': {
                    'en': 'Time clocks shows the taps sent in by attendance machines. For a day with several taps, look at the first and last ones as well as any alert before you rely on the hours shown.',
                    'vi': 'Mục Máy chấm công hiển thị các lượt chấm gửi từ máy. Với ngày có nhiều lượt chấm, bạn xem lượt đầu, lượt cuối và các cảnh báo trước khi dùng số giờ được hiển thị.',
                },
                'if_changed': {
                    'en': 'The attendance day produced from those taps can appear in Hours grid. If someone forgot to tap, check what happened and send a correction for approval.',
                    'vi': 'Ngày công tạo từ các lượt chấm này có thể xuất hiện trên Bảng giờ làm. Nếu nhân viên quên chấm công, bạn kiểm tra tình hình rồi gửi yêu cầu điều chỉnh để được duyệt.',
                },
                'anchor': 'wf-time',
                # PLAINWORDS P2a — plain help (tone B).
                'plain': {
                    'en': "The Time clocks tab is where the attendance machines come in. A time "
                          "clock is the machine at the door where staff tap a card, a finger or "
                          "a code. Each tap is a punch, and the machine sends it to Payobook "
                          "straight away.\n\nThe system turns punches into work days by itself. "
                          "The first punch of the day is when the person started, and the last "
                          "punch is when they finished. Taps in between, such as at lunch, are "
                          "kept and shown, but they do not split the day. These days then show "
                          "in the hours and go to payroll.\n\nAt the top, the Attention strip says "
                          "in plain sentences what needs a person, such as a machine that has "
                          "gone quiet.",
                    'vi': "Tab Máy chấm công là nơi dữ liệu từ các máy chấm công đi vào. Máy "
                          "chấm công là chiếc máy ở cửa ra vào, nơi nhân viên quẹt thẻ, đặt vân "
                          "tay hoặc nhập mã. Mỗi lần quẹt là một lượt chấm, và máy gửi ngay về "
                          "Payobook.\n\nHệ thống tự ghép lượt chấm thành ngày công. Lượt chấm đầu "
                          "tiên trong ngày là lúc người đó bắt đầu làm, lượt cuối cùng là lúc họ "
                          "làm xong. Các lần quẹt ở giữa, ví dụ lúc nghỉ trưa, vẫn được giữ và "
                          "hiển thị, nhưng không chia ngày ra. Các ngày công này hiện trong giờ "
                          "làm và chuyển sang tính lương.\n\nỞ trên cùng, dải Cần chú ý nói bằng "
                          "câu dễ hiểu những việc cần người xử lý, ví dụ một máy đã im lặng.",
                },
                'example': {
                    'en': "On Wednesday 9 December 2026 Minh taps the machine at 07:52, 12:01, "
                          "12:58 and 17:06. The system makes one work day for Minh, from 07:52 "
                          "to 17:06. The two taps at lunch are kept, so you can still see them, "
                          "but the day stays one day.",
                    'vi': "Thứ Tư ngày 9/12/2026, Minh quẹt máy lúc 07:52, 12:01, 12:58 và "
                          "17:06. Hệ thống tạo một ngày công cho Minh, từ 07:52 đến 17:06. Hai "
                          "lần quẹt lúc nghỉ trưa vẫn được giữ để bạn xem, nhưng đó vẫn chỉ là "
                          "một ngày.",
                },
                'note_kind': 'know',
                'note': {
                    'en': "You cannot simply type over a day that came from a time clock. You "
                          "change it with a correction, a request that someone approves. That "
                          "way every change to what the machine recorded is asked for and kept "
                          "on record.",
                    'vi': "Bạn không thể gõ đè lên một ngày lấy từ máy chấm công. Bạn sửa nó "
                          "bằng một đề nghị chỉnh sửa, tức là một yêu cầu cần có người duyệt. "
                          "Nhờ vậy, mọi thay đổi so với dữ liệu máy đã ghi đều được xin phép và "
                          "được lưu lại.",
                },
            },
            {
                'key': 'import_modes', 'derived': True, 'tab': 'import',
                'target': ':root .pbaf-modes > .pbaf-mode:last-child',
                'info': False,
                'column': {'en': "Time-clock punches", 'vi': "Lượt chấm từ máy chấm công"},
                'from': _CLOCK_IMPORT + ':import_modes',
                'how': {
                    'en': 'Choose Time-clock punches for a file of individual taps from a machine or its software. These taps can then be paired into attendance days in the same way as taps received from a connected machine.',
                    'vi': 'Bạn chọn Lượt chấm từ máy chấm công nếu tệp từ máy hoặc phần mềm chấm công ghi từng lượt chấm. Các lượt này có thể được ghép thành ngày công như lượt nhận từ máy đã kết nối.',
                },
                'if_changed': {
                    'en': 'Check the employee and time on the preview rows. When you confirm, a tap already recorded is kept once. Re-importing the same tap does not give the person a second arrival.',
                    'vi': 'Bạn kiểm tra nhân viên và thời điểm chấm trên từng dòng xem trước. Khi xác nhận, lượt chấm đã có vẫn chỉ được ghi một lần. Nhập lại cùng một lượt không tạo thêm một giờ vào cho nhân viên.',
                },
                'anchor': 'wf-time',
                # PLAINWORDS P2a — plain help (tone B).
                'plain': {
                    'en': "On the Import tab you first choose the kind of file. This card, "
                          "Time-clock punches, is for a file of taps that came straight from a "
                          "time clock or from the program that comes with it. Each row is one "
                          "tap: the person's number on the machine, and when they tapped.\n\nThe "
                          "machine's own log file (attlog.dat) and the attendance program's "
                          "daily sheet are recognised by themselves. For any other table you "
                          "choose the column with the number, and the date and time.\n\nAt Check "
                          "you see how many punches, people and days the file holds. You also "
                          "see how many are new, how many are already on record, and which "
                          "numbers match nobody yet. Once added, the punches become work days "
                          "exactly like punches a machine sends itself.",
                    'vi': "Ở tab Nhập, trước tiên bạn chọn loại tệp. Thẻ này, Lượt chấm từ máy "
                          "chấm công, dành cho tệp các lần quẹt lấy thẳng từ máy chấm công hoặc "
                          "từ phần mềm đi kèm máy. Mỗi dòng là một lần quẹt: mã của người đó "
                          "trên máy, và thời điểm quẹt.\n\nTệp nhật ký của chính máy (attlog.dat) "
                          "và bảng chấm công hằng ngày của phần mềm chấm công được tự nhận ra. "
                          "Với bảng khác, bạn chọn cột chứa mã, và cột ngày giờ.\n\nỞ bước Kiểm "
                          "tra, bạn thấy tệp có bao nhiêu lượt chấm, bao nhiêu người và bao "
                          "nhiêu ngày. Bạn cũng thấy bao nhiêu lượt là mới, bao nhiêu đã có sẵn, "
                          "và mã nào chưa khớp với ai. Sau khi thêm, các lượt chấm trở thành "
                          "ngày công giống hệt lượt chấm do máy tự gửi về.",
                },
                'example': {
                    'en': "The warehouse machine lost its network for a week, so you copy its "
                          "attlog.dat file onto a USB stick. You choose Time-clock punches and "
                          "drop the file in. Check shows 1,240 punches from 62 people over 5 "
                          "days: 1,180 new and 60 already on record. You press Add 1,180 "
                          "punches. Only the new ones are added, and they pair into work days.",
                    'vi': "Máy ở kho mất mạng một tuần, nên bạn chép tệp attlog.dat của máy vào "
                          "USB. Bạn chọn Lượt chấm từ máy chấm công và thả tệp vào. Bước Kiểm "
                          "tra hiện 1.240 lượt chấm của 62 người trong 5 ngày: 1.180 lượt mới và "
                          "60 lượt đã có sẵn. Bạn bấm Thêm 1.180 lượt chấm. Chỉ các lượt mới "
                          "được thêm vào, và chúng được ghép thành ngày công.",
                },
                'note_kind': 'know',
                'note': {
                    'en': "Adding the same file twice does no harm. A punch that is already here "
                          "is kept once. A number that matches nobody is kept too: press Assign "
                          "now at the end, match it to a person, and their days are paired "
                          "straight away.",
                    'vi': "Thêm cùng một tệp hai lần cũng không sao. Một lượt chấm đã có chỉ "
                          "được giữ một lần. Mã chưa khớp với ai cũng được giữ lại: ở cuối, bấm "
                          "Gán ngay, khớp mã với một người, và các ngày của họ được ghép ngay.",
                },
            },
        ],
        'actions': [],
        'right_now': 'pb.time.hub.learn_right_now',
        # the count reads a whole week for everybody: never part of the Guide's
        # own call (PAYAI DESK P1)
        'right_now_lazy': True,
        'station': 'wftime',
        'tasks': ['sc_wftime'],
        'terms': ['overtime'],
    },
}
