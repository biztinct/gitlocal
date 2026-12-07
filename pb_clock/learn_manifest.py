# -*- coding: utf-8 -*-
"""CLOCK-3 — screen manifest for Workforce › Time › Time clocks.

Read by pb_learn's guide; never imported by this module. Plain data only.
Every block on this screen is worked out per call by `pb.clock.lens` (and the
Attention strip by the 15-minute watcher, `pb.clock.alert`), so every entry is
`derived` from the code that produces it and checked by the truth gate. Every
sentence in English and Vietnamese, plain words, never the brand name.
"""

_XML = 'pb_clock/static/src/xml/clock_lens.xml'
_JS = 'pb_clock/static/src/js/clock_lens.js'
_PY = 'pb_clock/models/clock_lens.py'
_ALERT = 'pb_clock/models/clock_alert.py'


def _f(key, en, vi, ref, how, if_changed, anchor='wf-clocks', **plain):
    # PLAINWORDS P2a: `plain` carries the plain-help keys (plain, example,
    # note_kind, note, ...) unchanged onto the field.
    return dict({'key': key, 'derived': True, 'column': {'en': en, 'vi': vi},
                 'from': ref, 'how': how, 'if_changed': if_changed, 'anchor': anchor},
                **plain)


MANIFESTS = {
    'wfclocks': {
        'model': None,
        'templates': [_XML, _JS],
        'purpose': {
            'en': "See the attendance machines and their punches, and fix what a "
                  "person must: a machine that went quiet, a clock that is off, a "
                  "number that matches nobody, a day missing a check-out.",
            'vi': "Xem các máy chấm công và lượt chấm của chúng, và xử lý những gì "
                  "cần người làm: một máy im lặng, đồng hồ máy bị lệch, một số chưa "
                  "khớp với ai, một ngày thiếu giờ ra.",
        },
        'path': {'tag': 'pb_workforce', 'lens': 'time'},
        'before': [
            {'screen': 'wftime',
             'why': {'en': "Time clocks is a tab of Time; its days show in the Week Grid.",
                     'vi': "Máy chấm công là một tab của Chấm công; các ngày của nó "
                           "hiện trong Lưới tuần."}},
        ],
        'after': [
            {'screen': 'wfclose',
             'why': {'en': "Once the machines' days are right, close the week so "
                           "payroll can use it.",
                     'vi': "Khi các ngày từ máy đã đúng, hãy chốt tuần để bảng lương "
                           "sử dụng."}},
        ],
        'fields': [
            _f('attention', "Attention", "Cần chú ý", _ALERT + ':_items',
               {'en': 'The attendance checks run every fifteen minutes. This list brings together the open alerts for the companies you can view. Open the line for the machine or day you want to check.',
                'vi': 'Hệ thống kiểm tra chấm công mười lăm phút một lần. Danh sách tập hợp những cảnh báo đang mở tại các công ty bạn được xem. Bạn mở dòng của máy hoặc ngày cần kiểm tra.'},
               {'en': 'An attendance manager can hide an alert for seven days. Hiding it gives you a quieter list while the underlying problem still needs checking. The line clears when a later check finds the problem has gone.',
                'vi': 'Quản lý chấm công có thể ẩn một cảnh báo trong bảy ngày. Khi cảnh báo bị ẩn, danh sách gọn hơn nhưng vấn đề vẫn cần được kiểm tra. Dòng cảnh báo sẽ biến mất sau khi hệ thống kiểm tra lại và thấy vấn đề đã hết.'},
               anchor='wf-clocks-attn',
               # PLAINWORDS P2a — plain help (tone B).
               plain={
                   'en': "A time clock is the machine at the door where staff tap a card, a finger or "
                         "a code when they arrive and when they leave. Each tap is called a punch. "
                         "This strip is a short list of the problems with your time clocks that need "
                         "a person to fix them.\n\nEach line is one plain sentence, such as \"Factory 2 "
                         "gate has not called in since 07:40.\" Beside it is a button that takes you "
                         "to the right place to fix it. The system looks again every 15 minutes. When "
                         "a problem is gone, its line goes away by itself. When there is nothing to "
                         "fix, the strip is grey and says Nothing needs attention.\n\nIt warns you "
                         "about the machines, for example when a machine stops calling in, or when "
                         "its clock is wrong and could not be put right. It also warns you about "
                         "people's days: a day with no check-out for more than two days, and punches "
                         "on hold for more than a day.",
                   'vi': "Máy chấm công là chiếc máy ở cửa ra vào, nơi nhân viên quẹt thẻ, đặt vân "
                         "tay hoặc nhập mã khi đến và khi về. Mỗi lần quẹt như vậy gọi là một lượt "
                         "chấm. Dải này là danh sách ngắn các vấn đề của máy chấm công cần có người "
                         "xử lý.\n\nMỗi dòng là một câu dễ hiểu, ví dụ \"Cổng xưởng 2 chưa liên lạc từ "
                         "07:40.\" Bên cạnh là một nút đưa bạn đến đúng chỗ để sửa. Hệ thống kiểm tra "
                         "lại sau mỗi 15 phút. Khi vấn đề không còn, dòng đó tự biến mất. Khi không "
                         "có gì cần sửa, dải có màu xám và ghi Không có gì cần chú ý.\n\nDải này cảnh "
                         "báo về máy, ví dụ khi một máy ngừng liên lạc, hoặc khi đồng hồ của máy bị "
                         "sai mà không chỉnh lại được. Nó cũng cảnh báo về ngày công của từng người: "
                         "một ngày thiếu giờ ra đã quá hai ngày, và lượt chấm bị tạm giữ đã quá một "
                         "ngày.",
               },
               example={
                   'en': "On Monday 14 December 2026 at 09:00 the strip shows two lines. The first "
                         "says \"Factory 2 gate has not called in since 07:40.\" The cleaners had "
                         "unplugged its network cable. You plug it back in, and within 15 minutes "
                         "the line is gone. The second says \"Lan has no check-out on Fri 11 Dec.\" "
                         "You press the button beside it and fix Lan's Friday.",
                   'vi': "Thứ Hai ngày 14/12/2026 lúc 09:00, dải hiện hai dòng. Dòng đầu ghi \"Cổng "
                         "xưởng 2 chưa liên lạc từ 07:40.\" Người dọn vệ sinh đã rút dây mạng của "
                         "máy. Bạn cắm lại, và trong vòng 15 phút dòng đó biến mất. Dòng thứ hai ghi "
                         "\"Lan không có giờ ra ngày Fri 11 Dec.\" Bạn bấm nút bên cạnh và sửa ngày "
                         "thứ Sáu của Lan.",
               },
               note_kind='know',
               note={
                   'en': "An attendance manager can mute a line for a week with the eye button at the "
                         "end of it. Mute only a problem you already know about, such as a machine "
                         "that is away for repair. After a week the line comes back if the problem is "
                         "still there.",
                   'vi': "Quản lý chấm công có thể tắt một dòng trong một tuần bằng nút hình con mắt "
                         "ở cuối dòng. Chỉ tắt những vấn đề bạn đã biết, ví dụ một máy đang mang đi "
                         "sửa. Sau một tuần, dòng đó sẽ hiện lại nếu vấn đề vẫn còn.",
               }),
            _f('unknown', "Numbers that match nobody", "Mã chưa khớp với ai",
               _PY + ':_unknown',
               {'en': 'The list groups unmatched punches by the number sent by the machine. One number can have several punches. The dates show when the machine first and last sent a punch that is still unmatched.',
                'vi': 'Danh sách nhóm các lượt chấm chưa khớp theo mã mà máy gửi. Một mã có thể có nhiều lượt chấm. Các ngày cho biết lần đầu và lần cuối máy gửi lượt chấm đến nay vẫn chưa khớp của mã đó.'},
               {'en': 'Check the number against the employee’s record before assigning it. Assigning it links the unmatched punches for that number in the employee’s company and tries to put them into attendance days.',
                'vi': 'Trước khi gán mã, bạn đối chiếu mã đó với hồ sơ nhân viên. Khi gán, hệ thống liên kết các lượt chấm chưa khớp của mã đó trong công ty của nhân viên rồi thử ghép chúng thành các ngày công.'},
               # PLAINWORDS P2a — plain help (tone B).
               plain={'en': 'Each time someone taps the machine, it sends a number and a time. The system tries to '
                            'find the employee who uses that number as their clock number, badge number or employee '
                            'identifier. This list shows numbers that still have punches without a matching employee.\n'
                            '\n'
                            'For each number, read when it was first and last seen and how many unmatched punches it '
                            'has. Check the employee before accepting a suggested name. Leading zeros can make two '
                            'numbers look different, and similar numbers can belong to different people.\n'
                            '\n'
                            'Match by employee codes checks numbers against the employee records. A number with more '
                            'than one possible owner needs someone to identify the right person. After a match, check '
                            'the resulting attendance. A punch may still be held if someone has already decided the '
                            'hours for that day.',
                      'vi': 'Mỗi khi một người chấm công, máy gửi mã và thời gian. Hệ thống tìm nhân viên dùng mã đó '
                            'làm mã chấm công, mã thẻ hoặc mã định danh nhân viên. Danh sách này hiển thị những mã còn '
                            'lượt chấm chưa tìm được nhân viên tương ứng.\n'
                            '\n'
                            'Với mỗi mã, bạn xem lần đầu và lần cuối máy gửi mã cùng số lượt chấm còn chưa khớp. Hãy '
                            'kiểm tra đúng nhân viên trước khi chấp nhận tên gợi ý. Các số không ở đầu có thể làm hai '
                            'mã trông khác nhau, còn hai mã giống nhau có thể liên quan đến hai người khác nhau.\n'
                            '\n'
                            'Chức năng ghép theo mã nhân viên đối chiếu mã trên máy với hồ sơ nhân viên. Nếu một mã có '
                            'thể thuộc về nhiều người, cần có người xác định đúng nhân viên. Sau khi ghép, bạn xem lại '
                            'kết quả chấm công. Một lượt chấm vẫn có thể bị giữ nếu giờ làm ngày đó đã được quyết '
                            'định.'},
               example={
                   'en': "Chi starts at Payobook Logistics on Monday 7 December 2026. She is set up "
                         "on the warehouse machine as number 1043, but nobody types 1043 on her "
                         "employee record. By Friday the table shows number 1043 with 10 punches: in "
                         "and out on five days. You press Assign, type Chi and choose her. The message "
                         "says \"Number 1043 is now Chi · 10 punches paired\", and her five work days "
                         "appear.",
                   'vi': "Chi bắt đầu làm ở Payobook Logistics vào thứ Hai ngày 7/12/2026. Chi được "
                         "cài trên máy ở kho với mã 1043, nhưng không ai nhập 1043 vào hồ sơ nhân viên "
                         "của Chi. Đến thứ Sáu, bảng hiện mã 1043 với 10 lượt chấm: giờ vào và giờ ra "
                         "của năm ngày. Bạn bấm Gán, gõ Chi và chọn Chi. Thông báo ghi \"Mã 1043 giờ là "
                         "Chi · đã ghép 10 lượt chấm\", và năm ngày công của Chi hiện ra.",
               },
               note_kind='mistake',
               note={
                   'en': "Giving a number to the wrong person. All of that number's punches become "
                         "that person's work days, so they may be paid for hours somebody else "
                         "worked. Check the name and department in the list before you choose. If the "
                         "person already has a different clock number, the system stops and asks you "
                         "to change it on their employee record first.",
                   'vi': "Gán mã cho nhầm người. Mọi lượt chấm của mã đó sẽ thành ngày công của người "
                         "ấy, nên họ có thể được trả lương cho giờ làm của người khác. Hãy xem kỹ tên "
                         "và phòng ban trong danh sách trước khi chọn. Nếu người đó đã có một mã chấm "
                         "công khác, hệ thống sẽ dừng lại và yêu cầu bạn sửa mã trong hồ sơ nhân viên "
                         "của họ trước.",
               }),
            _f('held', "Punches on hold", "Lượt chấm công tạm giữ", _PY + ':_held',
               {'en': 'The list groups held punches by employee, work day and reason. A row can cover several punches. The heading counts the groups returned, up to 200, across the companies you can see.',
                'vi': 'Danh sách nhóm các lượt chấm bị giữ theo nhân viên, ngày làm việc và lý do. Một dòng có thể gồm nhiều lượt chấm. Số ở đầu mục đếm các nhóm được hiển thị, tối đa 200 nhóm trong các công ty bạn được xem.'},
               {'en': 'Read the reason beside the day before opening Fix this day. That action starts a correction for the employee and date. Enter the actual hours and check the draft before sending it for approval.',
                'vi': 'Bạn đọc lý do bên cạnh ngày công trước khi mở mục sửa ngày đó. Thao tác này bắt đầu yêu cầu điều chỉnh cho đúng nhân viên và ngày. Bạn điền giờ thực tế rồi kiểm tra bản nháp trước khi gửi duyệt.'},
               # PLAINWORDS P2a — plain help (tone B).
               plain={'en': 'A punch is a tap recorded by the attendance machine. When the system can safely use the '
                            'taps, it pairs them into attendance days using the company’s clock settings. If a day is '
                            'closed, corrected, entered by hand or already in the approval process, new punches can be '
                            'held for someone to check.\n'
                            '\n'
                            'Read the employee, date, reason and number of punches on the row. If the recorded hours '
                            'need changing, Fix this day starts a draft correction. Confirm the times with the '
                            'employee, enter the correct hours and check the draft before sending it for approval.',
                      'vi': 'Lượt chấm là một lần máy ghi nhận nhân viên chấm công. Khi có thể sử dụng các lượt chấm, '
                            'hệ thống ghép chúng thành ngày công theo thiết lập chấm công của công ty. Nếu ngày đó đã '
                            'chốt, đã được điều chỉnh, được nhập tay hoặc đã vào quy trình duyệt, lượt chấm mới có thể '
                            'bị giữ lại để kiểm tra.\n'
                            '\n'
                            'Bạn xem tên nhân viên, ngày, lý do và số lượt chấm trên dòng. Nếu cần sửa giờ đã ghi, '
                            'thao tác sửa ngày đó sẽ tạo bản nháp yêu cầu điều chỉnh. Bạn xác nhận thời gian với nhân '
                            'viên, điền đúng giờ rồi kiểm tra bản nháp trước khi gửi duyệt.'},
               example={
                   'en': "Bình's hours for Tuesday 8 December 2026 were typed in by hand as 08:00 to "
                         "17:00. Later the machine sends Bình's punches for that day, 07:58 and 17:30. "
                         "The system does not overwrite what a person typed, so the punches go on "
                         "hold. Why says \"Not applied: a manual entry exists for this day.\" You press "
                         "Fix this day, check the times, and send the correction for 07:58 to 17:30.",
                   'vi': "Giờ làm ngày thứ Ba 8/12/2026 của Bình đã được nhập tay là 08:00 đến 17:00. "
                         "Sau đó máy gửi về lượt chấm của Bình cho ngày này, 07:58 và 17:30. Hệ thống "
                         "không ghi đè lên dữ liệu người khác đã nhập, nên các lượt chấm bị tạm giữ. "
                         "Cột Lý do ghi \"Chưa áp dụng: ngày này đã có dữ liệu nhập tay.\" Bạn bấm Sửa "
                         "ngày này, kiểm tra giờ, rồi gửi yêu cầu điều chỉnh thành 07:58 đến 17:30.",
               },
               note_kind='know',
               note={
                   'en': "Punches on hold are not counted in anyone's hours until the day is fixed, and "
                         "they are never counted twice. Fix this day only starts a correction. The "
                         "day changes when that correction is approved.",
                   'vi': "Lượt chấm đang tạm giữ chưa được tính vào giờ làm của ai cho tới khi ngày đó "
                         "được sửa, và không bao giờ bị tính hai lần. Sửa ngày này chỉ mới bắt đầu một "
                         "yêu cầu điều chỉnh. Ngày đó chỉ thay đổi khi yêu cầu được duyệt.",
               }),
            _f('missing', "Days missing a check-out", "Ngày thiếu giờ ra",
               _PY + ':_missing_checkout',
               {'en': 'The list reads attendance days the clock closed at the original check-in time when it had no check-out. The total covers all matching records, and the list shows up to 200 of the newest.',
                'vi': 'Danh sách lấy các ngày công mà hệ thống đã đóng ngay tại giờ chấm vào vì thiếu giờ ra. Tổng số tính tất cả bản ghi phù hợp, còn danh sách hiển thị tối đa 200 bản ghi mới nhất.'},
               {'en': 'Confirm the employee’s actual finish time before asking for a correction. Check whether a correction is already on file for that person and date before starting another.',
                'vi': 'Trước khi đề nghị điều chỉnh, bạn xác nhận giờ nhân viên thực sự kết thúc công việc. Kiểm tra xem người đó đã có yêu cầu điều chỉnh cho ngày đó hay chưa rồi mới lập yêu cầu mới.'},
               # PLAINWORDS P2a — plain help (tone B).
               plain={
                   'en': "A check-out is the punch a person makes when they leave work. This list "
                         "shows days where someone punched in, and then did not punch again until a "
                         "later day. It usually means they forgot to punch when they left.\n\nThe "
                         "system cannot leave that day open, because then the next days could not be "
                         "counted. So it closes the forgotten day at its own check-in time. The day "
                         "then counts as 0 hours until you fix it. The Check-in column shows when the "
                         "person arrived.",
                   'vi': "Giờ ra là lượt chấm một người thực hiện khi rời chỗ làm. Danh sách này cho "
                         "thấy những ngày mà một người đã chấm vào, rồi không chấm lại cho tới một "
                         "ngày sau. Thường là họ quên chấm khi ra về.\n\nHệ thống không thể để ngày đó "
                         "mở mãi, vì như vậy các ngày sau sẽ không tính được. Vì thế nó đóng ngày bị "
                         "quên ngay tại giờ vào của chính ngày đó. Ngày đó được tính 0 giờ cho tới khi "
                         "bạn sửa. Cột Giờ vào cho biết người đó đến lúc mấy giờ.",
               },
               example={
                   'en': "Lan punches in at 07:55 on Friday 11 December 2026 and forgets to punch out. "
                         "Her next punch is at 08:02 on Monday 14 December. The system closes Friday "
                         "at 07:55, so Friday counts 0 hours. Lan's manager confirms she left at "
                         "17:00. You press Fix this day and ask for a correction from 07:55 to 17:00. "
                         "Once it is approved, Friday counts those hours.",
                   'vi': "Lan chấm vào lúc 07:55 thứ Sáu ngày 11/12/2026 và quên chấm ra. Lượt chấm "
                         "tiếp theo của Lan là 08:02 thứ Hai ngày 14/12. Hệ thống đóng ngày thứ Sáu "
                         "lúc 07:55, nên thứ Sáu được tính 0 giờ. Quản lý của Lan xác nhận Lan về lúc "
                         "17:00. Bạn bấm Sửa ngày này và gửi yêu cầu điều chỉnh từ 07:55 đến 17:00. "
                         "Khi yêu cầu được duyệt, thứ Sáu được tính số giờ đó.",
               },
               note_kind='mistake',
               note={
                   'en': "Leaving these days as they are. The person is counted 0 hours for the day, "
                         "so their pay can come out too low. Fix every day on this list before the "
                         "week is closed. A row that shows Correction filed is already on its way.",
                   'vi': "Để nguyên những ngày này. Người đó bị tính 0 giờ cho ngày ấy, nên lương của "
                         "họ có thể bị thấp hơn thực tế. Hãy sửa mọi ngày trong danh sách này trước khi "
                         "chốt tuần. Dòng nào hiện Đã gửi điều chỉnh là đã đang được xử lý.",
               }),
            _f('machines', "Machines", "Các máy", _PY + ':_devices',
               {'en': 'The list reads the machines recorded in the companies you can see. Each machine’s count for today uses its own local day. An upload appears as a machine in this list once it holds a punch.',
                'vi': 'Danh sách lấy các máy đã ghi nhận tại những công ty bạn được xem. Số lượt hôm nay của mỗi máy tính theo ngày tại địa phương của máy đó. Mục nhập từ tệp xuất hiện trong danh sách máy sau khi có lượt chấm.'},
               {'en': 'Choose a machine to check its details and the punches it sent. A new or blocked terminal can appear in a separate section, so check there before deciding a machine is missing.',
                'vi': 'Bạn chọn máy để xem thông tin và các lượt chấm nó đã gửi. Máy mới hoặc máy bị chặn có thể nằm ở mục riêng. Bạn kiểm tra mục đó trước khi kết luận thiếu máy.'},
               anchor='wf-clocks-machines',
               # PLAINWORDS P2a — plain help (tone B).
               plain={
                   'en': "One card for each time clock that sends its punches to Payobook. A time "
                         "clock is the machine staff tap when they arrive and when they leave. Punch "
                         "files you uploaded get a card of their own too.\n\nEach card shows the "
                         "machine's name, where it is and its time zone. It shows how many punches "
                         "came in today and when the last one came. It says whether the machine is "
                         "Connected right now or has been Silent since a certain time. It also says "
                         "whether the machine's clock shows the right time.\n\nPress a card to see "
                         "only that machine's punches in Recent punches below. Press it again to see "
                         "every machine. A new machine first appears higher up, asking to connect, "
                         "until an attendance manager presses Allow.",
                   'vi': "Mỗi máy chấm công gửi lượt chấm về Payobook có một thẻ. Máy chấm công là "
                         "chiếc máy nhân viên quẹt khi đến và khi về. Các tệp lượt chấm bạn đã tải lên "
                         "cũng có thẻ riêng.\n\nMỗi thẻ cho thấy tên máy, máy đặt ở đâu và múi giờ của "
                         "máy. Thẻ cho thấy hôm nay có bao nhiêu lượt chấm và lượt cuối đến lúc nào. "
                         "Thẻ cho biết máy đang kết nối, hay đã im lặng từ một thời điểm nào đó. Thẻ "
                         "cũng cho biết đồng hồ của máy có đúng giờ không.\n\nBấm vào một thẻ để chỉ "
                         "xem lượt chấm của máy đó trong Lượt chấm gần đây bên dưới. Bấm lần nữa để "
                         "xem tất cả các máy. Một máy mới sẽ hiện ở phía trên trước, đang xin kết nối, "
                         "cho tới khi quản lý chấm công bấm Cho phép.",
               },
               example={
                   'en': "The card for Factory 2 gate shows 212 punches today, says it is connected, "
                         "and says \"Clock 3 min fast · correcting\". The machine is working, and the "
                         "system is putting its clock right by itself. Later the line changes to say "
                         "the clock was corrected and was 3 min fast.",
                   'vi': "Thẻ của Cổng xưởng 2 hiện 212 lượt chấm hôm nay, cho biết máy đang kết nối, "
                         "và ghi \"Đồng hồ nhanh 3 phút · đang chỉnh\". Máy vẫn hoạt động, và hệ thống "
                         "đang tự chỉnh lại đồng hồ của máy. Sau đó dòng này đổi thành thông báo đồng "
                         "hồ đã được chỉnh và trước đó nhanh 3 phút.",
               },
               note_kind='know',
               note={
                   'en': "An attendance manager has a menu on each connected machine's card. Resend "
                         "punches since… asks the machine to send its punches again from a day you "
                         "choose. Punches that are already here are kept once, so nothing is counted "
                         "twice. Ignore this machine stops taking its punches.",
                   'vi': "Quản lý chấm công có một menu trên thẻ của mỗi máy đang kết nối. Gửi lại "
                         "lượt chấm từ ngày… yêu cầu máy gửi lại lượt chấm từ một ngày bạn chọn. Lượt "
                         "chấm đã có ở đây chỉ được giữ một lần, nên không có gì bị tính hai lần. Bỏ "
                         "qua máy này sẽ ngừng nhận lượt chấm của máy đó.",
               }),
            {'key': 'recent',
             'derived': True,
             'column': {'en': 'Recent punches', 'vi': 'Lượt chấm gần đây'},
             'from': 'pb_clock/models/clock_lens.py:_recent',
             'how': {'en': 'The list reads punches in the chosen period and applies the machine, status or number '
                           'you selected. It shows the newest first and loads up to 200 at a time.',
                     'vi': 'Danh sách lấy lượt chấm trong kỳ đã chọn rồi lọc theo máy, trạng thái hoặc mã bạn chọn. '
                           'Lượt mới nhất xuất hiện trước, mỗi lần tải tối đa 200 lượt.'},
             'if_changed': {'en': 'Changing or clearing a filter changes the list you see. It leaves the underlying '
                                  'punches and attendance records as they were.',
                            'vi': 'Khi bạn đổi hoặc xóa bộ lọc, danh sách hiển thị sẽ thay đổi. Các lượt chấm và '
                                  'bản ghi chấm công vẫn giữ nguyên.'},
             'anchor': 'wf-clocks',
             'plain': {'en': 'Use Recent punches to look up the taps sent by a machine. Choose a day or week and '
                             'read the time and status beside the punch you are checking.',
                       'vi': 'Bạn dùng Lượt chấm gần đây để tra những lần quẹt thẻ hoặc chấm công mà máy đã gửi. '
                             'Chọn ngày hoặc tuần rồi đọc giờ và trạng thái bên cạnh lượt chấm cần kiểm tra.'},
             'example': {'en': 'Mai says she tapped in this morning. Lan chooses today and the entrance machine, '
                               'then looks for the time and number that Mai used.',
                         'vi': 'Mai cho biết đã chấm vào sáng nay. Lan chọn hôm nay và máy ở lối vào rồi tìm giờ và '
                               'mã mà Mai đã dùng.'},
             'note_kind': 'know',
             'note': {'en': 'A punch in the list shows a tap reached the system. Read its status before assuming it '
                            'has been counted towards an attendance day.',
                      'vi': 'Có lượt chấm trong danh sách nghĩa là hệ thống đã nhận được lần chấm đó. Bạn xem trạng '
                            'thái trước khi cho rằng lượt chấm đã được tính vào ngày công.'}},
            {'key': 'rules',
             'derived': True,
             'column': {'en': 'How punches become days', 'vi': 'Cách lượt chấm công thành ngày công'},
             'from': 'pb_clock/models/clock_lens.py:_settings',
             'how': {'en': 'These settings belong to the current company. Read the values shown here before '
                           'comparing two attendance days from different companies.',
                     'vi': 'Các thiết lập ở đây thuộc về công ty hiện tại. Bạn đọc các giá trị đang hiển thị trước '
                           'khi so sánh hai ngày công của hai công ty khác nhau.'},
             'if_changed': {'en': 'An attendance manager can save new settings. To apply a change to punches '
                                  'already paired for a week, the screen offers a separate action to pair the week '
                                  'again.',
                            'vi': 'Quản lý chấm công có thể lưu thiết lập mới. Nếu cần áp dụng thay đổi cho các '
                                  'lượt chấm đã ghép trong một tuần, màn hình có thao tác riêng để ghép lại tuần '
                                  'đó.'},
             'anchor': 'wf-clocks',
             'plain': {'en': 'Open this section to check the rules your company uses to turn taps on a clock into '
                             'attendance days. You can see how it handles closely spaced taps and the longest '
                             'permitted span of a day.',
                       'vi': 'Bạn mở mục này để xem quy tắc công ty dùng khi ghép các lượt chấm từ máy thành ngày '
                             'công. Bạn có thể xem cách xử lý hai lượt chấm sát nhau và khoảng thời gian dài nhất '
                             'được phép của một ngày công.'},
             'example': {'en': 'Mai taps twice at the entrance a minute apart. Lan checks the company’s double-tap '
                               'setting before treating the second tap as a check-out.',
                         'vi': 'Mai chấm hai lần tại lối vào, cách nhau một phút. Lan kiểm tra thiết lập về hai '
                               'lượt chấm sát nhau của công ty trước khi coi lượt thứ hai là chấm ra.'},
             'note_kind': 'know',
             'note': {'en': 'Check the company and week before re-pairing. Reading these rules lets you investigate '
                            'a day without changing its attendance.',
                      'vi': 'Trước khi ghép lại, bạn kiểm tra đúng công ty và tuần. Bạn có thể đọc quy tắc để tìm '
                            'hiểu một ngày công mà vẫn giữ nguyên dữ liệu chấm công.'}},
        ],
        'actions': [],
        'right_now': None,
        'tasks': ['sc_wfclocks'],
        'terms': [],
    },
}
