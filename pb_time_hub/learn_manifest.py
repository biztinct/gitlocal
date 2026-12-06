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
        'purpose': {
            'en': "See the hours worked for the week, as a timeline or a grid, "
                  "and clear the entries that need a look before the week closes.",
            'vi': "Xem giờ làm trong tuần, dạng dòng thời gian hoặc dạng lưới, và "
                  "xử lý những mục cần xem trước khi chốt tuần.",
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
                'key': 'timeline', 'derived': True,
                'info': False,
                'column': {'en': "Timeline", 'vi': "Dòng thời gian"},
                'from': _JS + ':lenses',
                'how': {
                    'en': "One row per person for the chosen week, with a bar for "
                          "each stretch worked and the regular and overtime hours "
                          "added up.",
                    'vi': "Mỗi người một dòng cho tuần đã chọn, mỗi quãng đã làm là "
                          "một thanh, kèm tổng giờ thường và giờ tăng ca.",
                },
                'if_changed': {
                    'en': "Read-only. Press a name to open that person's week and "
                          "file a correction.",
                    'vi': "Chỉ xem. Bấm vào một tên để mở tuần của người đó và gửi "
                          "một đề nghị chỉnh sửa.",
                },
                'anchor': 'wf-time',
                # PLAINWORDS P2a — plain help (tone B).
                'plain': {
                    'en': "The Timeline tab shows your staff's hours as a calendar. You choose "
                          "Week, Fortnight or Month at the top. Each day is one tile.\n\nEach tile "
                          "says how many people have attendance that day, and adds up their "
                          "hours. Normal hours are the hours worked from punch in to punch out. "
                          "Recorded OT is overtime: extra hours on top of the normal day, which "
                          "are usually paid at a higher rate. A tile also says how many people's "
                          "days need a look, for example a day with a missing check-out.\n\nPress "
                          "a day to see every person's hours and punches for it in a panel at "
                          "the side. The line above the calendar adds up the whole period, and "
                          "Download Excel gives you the same figures as a spreadsheet.",
                    'vi': "Tab Dòng thời gian cho thấy giờ làm của nhân viên dưới dạng lịch. Bạn "
                          "chọn Week (tuần), Fortnight (hai tuần) hoặc Month (tháng) ở phía "
                          "trên. Mỗi ngày là một ô.\n\nMỗi ô cho biết hôm đó có bao nhiêu người có "
                          "chấm công, và cộng giờ làm của họ lại. Giờ thường (normal h) là số "
                          "giờ làm từ lúc chấm vào đến lúc chấm ra. Giờ tăng ca ghi nhận "
                          "(recorded OT h) là giờ làm thêm ngoài ngày làm bình thường, thường "
                          "được trả với mức cao hơn. Mỗi ô cũng cho biết có bao nhiêu ngày công "
                          "cần xem lại, ví dụ một ngày thiếu giờ ra.\n\nBấm vào một ngày để xem "
                          "giờ làm và lượt chấm của từng người trong ngày đó ở khung bên cạnh. "
                          "Dòng phía trên lịch cộng tổng cả kỳ, và nút Download Excel tải các "
                          "con số đó về dưới dạng bảng tính.",
                },
                'example': {
                    'en': "You choose Week and go to 7–13 December 2026. The tile for Wednesday "
                          "9 says 40 people with attendance, 320 normal h and 12 recorded OT h, "
                          "and 2 to review. You press it. The side panel lists each person's "
                          "hours that day and shows that Hà and Minh both have a missing "
                          "check-out.",
                    'vi': "Bạn chọn Week và đến tuần 7–13/12/2026. Ô của thứ Tư ngày 9 ghi 40 "
                          "người có chấm công, 320 giờ thường, 12 giờ tăng ca ghi nhận, và 2 mục "
                          "cần xem lại. Bạn bấm vào ô đó. Khung bên cạnh liệt kê giờ làm của "
                          "từng người trong ngày, và cho thấy Hà và Minh đều thiếu giờ ra.",
                },
                'note_kind': 'know',
                'note': {
                    'en': "Recorded OT includes overtime that nobody has approved yet, so it is "
                          "not the overtime that will be paid. Nothing on this tab changes "
                          "anyone's hours or pay. To change a day, press the person's name on the "
                          "Hours grid tab and send a correction, which is a request to change a "
                          "day's hours.",
                    'vi': "Giờ tăng ca ghi nhận có cả phần tăng ca chưa ai duyệt, nên đó chưa "
                          "phải là giờ tăng ca sẽ được trả lương. Không có gì trên tab này làm "
                          "thay đổi giờ làm hay lương của ai. Muốn sửa một ngày, hãy bấm vào tên "
                          "người đó ở tab Hours grid và gửi một đề nghị chỉnh sửa, tức là yêu cầu "
                          "thay đổi giờ làm của ngày đó.",
                },
            },
            {
                'key': 'week_grid', 'derived': True,
                'labels': [{'en': 'Hours grid', 'vi': 'Hours grid'}],
                'info': False,
                'column': {'en': "Week Grid", 'vi': "Lưới tuần"},
                'from': _JS + ':lenses',
                'how': {
                    'en': "The week as a table, one line per person and one column "
                          "per day, where hours are entered and corrected.",
                    'vi': "Tuần dưới dạng bảng, mỗi người một dòng và mỗi ngày một "
                          "cột, nơi giờ làm được nhập và chỉnh sửa.",
                },
                'if_changed': {
                    'en': "This is where hours are typed in. A change here shows on "
                          "the Timeline and in the Exceptions count.",
                    'vi': "Đây là nơi nhập giờ làm. Thay đổi ở đây hiện trên Dòng "
                          "thời gian và trong số Ngoại lệ.",
                },
                'anchor': 'wf-time',
                # PLAINWORDS P2a — plain help (tone B).
                'plain': {
                    'en': "On the screen this tab is called Hours grid. It is a table of "
                          "everyone's hours: one line per person, one column per day, and the "
                          "Period total at the end. The bottom line adds up all the people that "
                          "match your filters.\n\nShow in each day chooses which number the table "
                          "shows. For example Normal hours are the hours between punch in and "
                          "punch out, and Recorded OT is overtime, the extra hours on top of a "
                          "normal day. A small dot in a cell means that day needs a look. Press "
                          "a cell to see the punches and any overtime requests behind it.\n\nThis "
                          "table only shows hours. To type hours in or change them, press Edit "
                          "weekly entries.",
                    'vi': "Trên màn hình, tab này có tên Hours grid (lưới giờ). Đó là bảng giờ "
                          "làm của mọi người: mỗi người một dòng, mỗi ngày một cột, và cột "
                          "Period total (tổng cả kỳ) ở cuối. Dòng dưới cùng cộng tất cả những "
                          "người khớp với bộ lọc của bạn.\n\nÔ Show in each day chọn con số bảng "
                          "sẽ hiện. Ví dụ Normal hours là giờ làm từ lúc chấm vào đến lúc chấm "
                          "ra, còn Recorded OT là giờ tăng ca, tức giờ làm thêm ngoài ngày làm "
                          "bình thường. Một chấm nhỏ trong ô nghĩa là ngày đó cần xem lại. Bấm "
                          "vào một ô để xem các lượt chấm và yêu cầu tăng ca của ngày đó.\n\nBảng "
                          "này chỉ để xem giờ. Muốn nhập hoặc sửa giờ, hãy bấm Edit weekly "
                          "entries (nhập giờ theo tuần).",
                },
                'example': {
                    'en': "You choose Month for December 2026, and Show in each day: Recorded "
                          "OT. Minh's line shows 2 on 3 December and 3 on 10 December, and a "
                          "Period total of 5. Minh's cell for 15 December has a dot. You press "
                          "it and read \"Missing check-out\".",
                    'vi': "Bạn chọn Month cho tháng 12/2026, và ở Show in each day chọn Recorded "
                          "OT. Dòng của Minh hiện 2 vào ngày 3/12 và 3 vào ngày 10/12, và Period "
                          "total là 5. Ô ngày 15/12 của Minh có một chấm. Bạn bấm vào và đọc "
                          "dòng \"Missing check-out\" (thiếu giờ ra).",
                },
                'note_kind': 'mistake',
                'note': {
                    'en': "Trying to type hours into this table. Its cells only open a panel to "
                          "read. Press Edit weekly entries to enter hours, or send a correction "
                          "from the person's week to change a day that came from a time clock.",
                    'vi': "Cố gõ giờ vào bảng này. Các ô chỉ mở một khung để xem. Hãy bấm Edit "
                          "weekly entries để nhập giờ, hoặc gửi đề nghị chỉnh sửa từ tuần của "
                          "người đó để sửa một ngày lấy từ máy chấm công.",
                },
            },
            {
                'key': 'exceptions', 'derived': True,
                'info': False,
                'column': {'en': "Exceptions", 'vi': "Ngoại lệ"},
                'from': _PY + ':get_hub_summary',
                'how': {
                    'en': "Counts the entries in the week that need a look: a missing "
                          "punch in or out, a late start or an early departure.",
                    'vi': "Đếm các mục trong tuần cần xem: thiếu chấm công vào hoặc "
                          "ra, đi muộn hoặc về sớm.",
                },
                'if_changed': {
                    'en': "Read-only. The count drops as you fix each entry, and the "
                          "banner above disappears at zero.",
                    'vi': "Chỉ xem. Số này giảm khi bạn sửa từng mục, và dải thông "
                          "báo phía trên biến mất khi về không.",
                },
                'anchor': 'wf-time',
                # PLAINWORDS P2a — plain help (tone B).
                'plain': {
                    'en': "An exception is a day that does not look right. The system finds them "
                          "by putting each person's shift next to their punches. A shift is the "
                          "planned working time for a day, for example 08:00 to 17:00. A punch "
                          "is a tap on the time clock when someone arrives or leaves.\n\nThe "
                          "number on the tab counts the exceptions in the chosen week. There are "
                          "four kinds. Missing punch: there was a shift but no punch at all. "
                          "Missing check-out: someone punched in, and the day is still open many "
                          "hours later. Late arrival and Early departure: the punch is later or "
                          "earlier than the shift by more than the minutes your company "
                          "allows.\n\nA whole day of approved leave, or a day on an approved "
                          "business trip, is never counted. Nor are days before the person's "
                          "first contract started. A half day of leave does not hide the other "
                          "half: a missing punch on that day is still counted.",
                    'vi': "Ngoại lệ là một ngày có điều gì đó không đúng. Hệ thống tìm ra chúng "
                          "bằng cách đặt ca làm của mỗi người cạnh các lượt chấm của họ. Ca làm "
                          "là giờ làm đã lên lịch cho một ngày, ví dụ 08:00 đến 17:00. Lượt chấm "
                          "là một lần quẹt máy chấm công khi ai đó đến hoặc về.\n\nCon số trên tab "
                          "đếm các ngoại lệ trong tuần đã chọn. Có bốn loại. Thiếu lượt chấm: có "
                          "ca làm nhưng không có lượt chấm nào. Thiếu giờ ra: ai đó đã chấm vào, "
                          "và nhiều giờ sau ngày đó vẫn còn mở. Đến muộn và về sớm: lượt chấm "
                          "muộn hơn hoặc sớm hơn ca làm quá số phút công ty bạn cho phép.\n\nMột "
                          "ngày nghỉ phép trọn ngày đã duyệt, hoặc một ngày đi công tác đã duyệt, "
                          "không bao giờ bị đếm. Những ngày trước khi hợp đồng đầu tiên của người "
                          "đó bắt đầu cũng không bị đếm. Nghỉ nửa ngày thì không che được nửa ngày "
                          "còn lại: nếu ngày đó thiếu lượt chấm, nó vẫn bị đếm.",
                },
                'example': {
                    'en': "In the week of 7 December 2026, Giang's shift on Tuesday starts at "
                          "08:00 and Giang punches in at 08:40. Dũng has a shift on Thursday and "
                          "no punch at all. The tab shows 2. Dũng says he forgot his card, so "
                          "you press File correction on his row and ask for 08:00 to 17:00. When "
                          "the correction is approved, the number goes down to 1.",
                    'vi': "Trong tuần bắt đầu ngày 7/12/2026, ca làm thứ Ba của Giang bắt đầu "
                          "lúc 08:00 và Giang chấm vào lúc 08:40. Dũng có ca làm thứ Năm nhưng "
                          "không có lượt chấm nào. Tab hiện số 2. Dũng cho biết anh quên mang "
                          "thẻ, nên bạn bấm nút \"Chỉnh sửa tập tin\" (gửi đề nghị chỉnh sửa) trên "
                          "dòng của Dũng và xin 08:00 đến 17:00. Khi đề nghị được duyệt, con số "
                          "giảm xuống 1.",
                },
                'note_kind': 'know',
                'note': {
                    'en': "The number goes down only when the hours themselves change, which is "
                          "when a correction is approved. Sending a correction does not lower it "
                          "straight away. A real late arrival stays on the list, because it is a "
                          "true record of that day.",
                    'vi': "Con số chỉ giảm khi chính giờ làm thay đổi, tức là khi một đề nghị "
                          "chỉnh sửa được duyệt. Chỉ gửi đề nghị thì con số chưa giảm ngay. Một "
                          "lần đến muộn thật vẫn nằm trong danh sách, vì đó là ghi nhận đúng của "
                          "ngày hôm ấy.",
                },
            },
            {
                'key': 'import', 'derived': True,
                'info': False,
                'column': {'en': "Import", 'vi': "Nhập"},
                'from': _JS + ':lenses',
                'how': {
                    'en': "Brings in hours from a file, step by step, and shows what "
                          "was read before anything is saved.",
                    'vi': "Nạp giờ làm từ một tệp, từng bước, và cho thấy những gì "
                          "đã đọc được trước khi lưu bất cứ điều gì.",
                },
                'if_changed': {
                    'en': "Writes the hours you confirm into the week. Check the "
                          "preview first.",
                    'vi': "Ghi các giờ bạn xác nhận vào tuần. Hãy xem phần xem "
                          "trước trước tiên.",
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
                          "person's local time.",
                    'vi': "Tab Nhập đưa giờ làm vào từ một tệp, để không ai phải gõ tay. Có bốn "
                          "bước: Tải lên, Cột, Kiểm tra và Hoàn tất.\n\nTrước tiên bạn chọn loại "
                          "tệp. Ngày công là tệp CSV hoặc Excel, mỗi người mỗi ngày một dòng: "
                          "Nhân viên, Ngày, Giờ vào và, nếu có, Giờ ra. Lượt chấm từ máy chấm "
                          "công là tệp các lần quẹt lấy thẳng từ máy chấm công. Sau đó bạn cho "
                          "hệ thống biết cột nào chứa thông tin gì. Ở bước Kiểm tra, bạn thấy "
                          "trong tệp có gì trước khi bất cứ thứ gì được lưu. Chỉ lần bấm cuối "
                          "cùng mới thêm giờ làm vào.\n\nGiờ trong tệp được hiểu theo giờ địa "
                          "phương của từng người.",
                },
                'example': {
                    'en': "You upload a file with 250 rows, one per person per day for the week "
                          "of 7 December 2026. The system guesses the columns, and you press "
                          "Check the file. It shows 248 valid and 2 flagged, because those two "
                          "rows have no date. You press Import 248 rows. The last screen says "
                          "248 punches imported and 2 skipped of 250 rows.",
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
                          "counted twice, but nothing is corrected either. To change a day that "
                          "is already there, send a correction.",
                    'vi': "Nạp một tệp thứ hai để sửa tệp đầu. Dòng nào có giờ trùng với giờ đã "
                          "ghi cho người đó sẽ bị bỏ qua, nên không có gì bị tính hai lần, nhưng "
                          "cũng không có gì được sửa. Muốn thay đổi một ngày đã có, hãy gửi đề "
                          "nghị chỉnh sửa.",
                },
            },
            {
                'key': 'time_clocks', 'derived': True,
                'info': False,
                'column': {'en': "Time clocks", 'vi': "Máy chấm công"},
                'from': _CLOCK_JS + ':hero',
                'how': {
                    'en': "The attendance machines and the punches they send. Each "
                          "punch is paired into a work day, first punch in and last "
                          "punch out, and a note at the top says what needs a person.",
                    'vi': "Các máy chấm công và lượt chấm chúng gửi về. Mỗi lượt chấm "
                          "được ghép thành một ngày làm việc, lượt đầu là giờ vào và "
                          "lượt cuối là giờ ra, và một ghi chú ở đầu trang cho biết "
                          "việc gì cần người xử lý.",
                },
                'if_changed': {
                    'en': "The days it pairs show in the Week Grid and go to payroll. "
                          "A day from a machine is changed only with a correction.",
                    'vi': "Các ngày được ghép hiện trong Lưới tuần và chuyển sang bảng "
                          "lương. Một ngày từ máy chỉ được thay đổi bằng một đề nghị "
                          "chỉnh sửa.",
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
                'key': 'import_modes', 'derived': True,
                'target': ':root .pbaf-modes > .pbaf-mode:last-child',
                'info': False,
                'column': {'en': "Time-clock punches", 'vi': "Lượt chấm từ máy chấm công"},
                'from': _CLOCK_IMPORT + ':import_modes',
                'how': {
                    'en': "On Import, the second card: a punch file from a machine or "
                          "its program. The punches are paired for you, exactly like "
                          "the ones a machine sends.",
                    'vi': "Ở tab Nhập, thẻ thứ hai: một tệp lượt chấm từ máy hoặc "
                          "chương trình của máy. Lượt chấm được ghép giúp bạn, giống "
                          "hệt lượt chấm máy gửi về.",
                },
                'if_changed': {
                    'en': "Adds the punches to the time clocks; a punch already there "
                          "is kept once.",
                    'vi': "Thêm lượt chấm vào máy chấm công; một lượt chấm đã có chỉ "
                          "được giữ một lần.",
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
        'right_now': None,
        'station': 'wftime',
        'tasks': ['sc_wftime'],
        'terms': ['overtime'],
    },
}
