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
               {'en': "One plain sentence per problem, with the door that fixes it: "
                      "a machine that has not called in, a clock that is off, a day "
                      "missing a check-out. Grey when nothing needs attention.",
                'vi': "Mỗi vấn đề một câu, kèm nút mở đúng chỗ cần sửa: một máy chưa "
                      "liên lạc, đồng hồ máy bị lệch, một ngày thiếu giờ ra. Màu xám "
                      "khi không có gì cần chú ý."},
               {'en': "Checked every 15 minutes; each line clears by itself once the "
                      "problem is gone. A manager can mute a line for a week.",
                'vi': "Được kiểm tra mỗi 15 phút; mỗi dòng tự biến mất khi vấn đề "
                      "không còn. Quản lý có thể tắt một dòng trong một tuần."},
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
               {'en': "Numbers a machine sent that no person has as clock number, "
                      "badge ID or ID number, with how many punches each one has.",
                'vi': "Các số máy gửi về mà không ai có làm mã chấm công, mã thẻ hay "
                      "số giấy tờ, kèm số lượt chấm của mỗi số."},
               {'en': "Assigning a number to a person pairs everything it punched.",
                'vi': "Gán một số cho một người sẽ ghép mọi lượt chấm của số đó."},
               # PLAINWORDS P2a — plain help (tone B).
               plain={
                   'en': "Each person who uses a time clock has a number on the machine, for example "
                         "1043. When they punch (tap the machine), it sends only that number and the "
                         "time. The system then looks for the person who has that number as the clock "
                         "number, badge ID or ID number on their employee record.\n\nThis table lists "
                         "the numbers it could not match to anyone. For each number you see when it "
                         "was first and last seen, and how many punches it has. The punches are not "
                         "lost. They wait, and they become work days as soon as you match the number "
                         "to a person.\n\nSometimes the system suggests a person in the Suggested "
                         "column, for example when the numbers differ only by zeros at the front, "
                         "such as 0042 and 42. Press the name to accept it. Match by employee codes "
                         "matches every number that equals one person's badge ID or ID number.",
                   'vi': "Mỗi người dùng máy chấm công có một mã số trên máy, ví dụ 1043. Khi họ "
                         "chấm công (quẹt máy), máy chỉ gửi mã số đó và thời gian. Hệ thống sau đó tìm "
                         "người có mã đó làm mã chấm công, mã thẻ hoặc số giấy tờ trong hồ sơ nhân "
                         "viên.\n\nBảng này liệt kê những mã hệ thống không khớp được với ai. Với mỗi "
                         "mã, bạn thấy lần đầu và lần cuối nó xuất hiện, và nó có bao nhiêu lượt "
                         "chấm. Các lượt chấm không bị mất. Chúng nằm chờ, và trở thành ngày công "
                         "ngay khi bạn gán mã cho một người.\n\nĐôi khi hệ thống gợi ý một người ở cột "
                         "Gợi ý, ví dụ khi hai mã chỉ khác nhau ở các số 0 phía trước, như 0042 và "
                         "42. Bấm vào tên để chấp nhận. Nút Khớp theo mã nhân viên sẽ khớp mọi mã "
                         "trùng với mã thẻ hoặc số giấy tờ của đúng một người.",
               },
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
               {'en': "Punches that were not applied because a person already decided "
                      "about that day: it is closed, under approval, corrected or "
                      "typed in by hand.",
                'vi': "Các lượt chấm chưa được áp dụng vì đã có người quyết định về "
                      "ngày đó: ngày đã chốt, đang chờ duyệt, đã chỉnh sửa hoặc được "
                      "nhập tay."},
               {'en': "Fix this day opens a correction; nothing is changed until it "
                      "is approved.",
                'vi': "Sửa ngày này mở một đề nghị chỉnh sửa; không có gì thay đổi "
                      "cho tới khi được duyệt."},
               # PLAINWORDS P2a — plain help (tone B).
               plain={
                   'en': "Normally punches turn into work days by themselves. The first punch of the "
                         "day is the start, and the last punch is the end. But sometimes a person has "
                         "already made a decision about that day. Then the system does not change the "
                         "day. It keeps the new punches on hold instead.\n\nThis happens when the day "
                         "is already closed, when its week has been approved or is waiting for "
                         "approval, when a correction exists for that day, or when someone typed the "
                         "hours in by hand. A correction is a request to change a day's hours. The Why "
                         "column tells you which reason it is.",
                   'vi': "Thông thường, lượt chấm tự trở thành ngày công. Lượt chấm đầu tiên trong "
                         "ngày là giờ bắt đầu, lượt cuối cùng là giờ kết thúc. Nhưng đôi khi đã có "
                         "người quyết định về ngày đó rồi. Khi đó hệ thống không thay đổi ngày ấy, mà "
                         "tạm giữ các lượt chấm mới lại.\n\nViệc này xảy ra khi ngày đó đã chốt, khi "
                         "tuần của nó đã được duyệt hoặc đang chờ duyệt, khi ngày đó đã có yêu cầu "
                         "điều chỉnh, hoặc khi có người đã nhập tay giờ làm. Yêu cầu điều chỉnh là "
                         "một đề nghị thay đổi giờ làm của một ngày. Cột Lý do cho bạn biết là lý do "
                         "nào.",
               },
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
               {'en': "Someone punched in and not again until a later day. That day "
                      "was closed at its check-in, 0 hours, so the later days count.",
                'vi': "Một người chấm vào rồi không chấm lại cho tới một ngày sau. Ngày "
                      "đó được đóng tại giờ vào, 0 giờ, để các ngày sau được tính."},
               {'en': "Fix it with a correction before the week is closed.",
                'vi': "Hãy sửa bằng một đề nghị chỉnh sửa trước khi chốt tuần."},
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
               {'en': "One card per machine: connected or silent since when, punches "
                      "today, whether its clock is right, and history still arriving.",
                'vi': "Mỗi máy một thẻ: đang kết nối hay im lặng từ lúc nào, lượt chấm "
                      "hôm nay, đồng hồ máy có đúng không, và dữ liệu cũ còn đang gửi về."},
               {'en': "A manager can resend a machine's punches or ignore a machine "
                      "from its card.",
                'vi': "Quản lý có thể yêu cầu máy gửi lại lượt chấm hoặc bỏ qua một máy "
                      "từ thẻ của nó."},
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
        ],
        'actions': [],
        'right_now': None,
        'tasks': ['sc_wfclocks'],
        'terms': [],
    },
}
