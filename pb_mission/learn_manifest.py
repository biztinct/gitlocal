"""Bilingual field help for the weekly payroll handoff."""

MANIFESTS = {
    'wfclose': {
        'model': None,
        'templates': ['pb_mission/static/src/xml/pb_close_lens.xml', 'pb_mission/static/src/js/pb_close_lens.js'],
        'purpose': {
            'en': 'Check the week’s attendance, resolve the flags and read the hours before locking company dates for payroll.',
            'vi': 'Bạn kiểm tra chấm công trong tuần, xử lý các cảnh báo và xem lại số giờ trước khi khóa ngày của công ty để tính lương.',
        },
        'path': {
            'tag': 'pb_workforce',
            'lens': 'close',
        },
        'before': [],
        'after': [],
        'fields': [
            {
                'key': 'handoff',
                'derived': True,
                'column': {
                    'en': 'Payroll handoff',
                    'vi': 'Chuyển giao tiền lương',
                },
                'target': ':root .pbmc-rail > h6',
                'anchor': 'wf-close-handoff',
                'from': 'pb_close/models/close.py:_handoff',
                'note_kind': 'know',
                'plain': {
                    'en': 'Read these totals before closing the week. They bring together recorded hours, approved overtime and an estimate of pay for the people included on the board.',
                    'vi': 'Trước khi khóa tuần, bạn đọc các số tổng này. Bảng tập hợp giờ đã ghi nhận, giờ tăng ca đã duyệt và khoản lương ước tính cho những người có trong phạm vi đang xem.',
                },
                'example': {
                    'en': 'Lan wants to check the warehouse team. She checks the department and week at the top of Workforce before using the figures in Payroll handoff.',
                    'vi': 'Lan cần kiểm tra bộ phận kho. Lan xem lại phòng ban và tuần ở đầu màn hình Lực lượng lao động trước khi đọc số liệu trong Chuyển giao tiền lương.',
                },
                'how': {
                    'en': 'The board adds the hours from attendance and the separate overtime requests for the people and dates in scope.',
                    'vi': 'Bảng cộng giờ từ các bản chấm công và các đơn tăng ca riêng của những người trong khoảng ngày đang xem.',
                },
                'if_changed': {
                    'en': 'Filtering the flags table by kind changes which issues you see there. It leaves the handoff totals for the same people and week in place.',
                    'vi': 'Lọc bảng theo loại vấn đề sẽ thay đổi các dòng cảnh báo bạn nhìn thấy. Số tổng bàn giao của cùng nhóm người và cùng tuần vẫn giữ nguyên.',
                },
                'note': {
                    'en': 'Read the note about missing contract rates if it appears. It tells you why the pay estimate can leave out someone who worked.',
                    'vi': 'Nếu có ghi chú về việc thiếu mức lương trong hợp đồng, bạn hãy đọc. Ghi chú cho biết vì sao số lương ước tính có thể bỏ sót người đã đi làm.',
                },
            },
            {
                'key': 'regular',
                'derived': True,
                'column': {
                    'en': 'Regular hours',
                    'vi': 'Giờ thông thường',
                },
                'target': ':root .pbmc-rail .pbmc-tot:nth-of-type(1) > span',
                'anchor': 'wf-close-handoff',
                'from': 'pb_close/models/close.py:_classify',
                'note_kind': 'know',
                'plain': {
                    'en': 'This is the time recorded on attendance for the people and week you are checking. The board adds each person’s recorded hours across the days it checks.',
                    'vi': 'Đây là số giờ chấm công đã ghi nhận cho nhóm người và tuần bạn đang kiểm tra. Bảng cộng số giờ của từng người qua các ngày được xét.',
                },
                'example': {
                    'en': 'Mai was scheduled for eight hours on Tuesday. Her attendance shows seven hours. This figure uses the seven recorded hours for that day.',
                    'vi': 'Mai được xếp lịch tám giờ vào thứ Ba nhưng chấm công ghi nhận bảy giờ. Bảng dùng bảy giờ đã ghi nhận cho ngày đó.',
                },
                'how': {
                    'en': 'The board reads each day’s attendance and adds the hours it can calculate. Future days are skipped.',
                    'vi': 'Bảng đọc dữ liệu chấm công của từng ngày rồi cộng số giờ tính được. Những ngày chưa tới được bỏ qua.',
                },
                'if_changed': {
                    'en': 'If an attendance record changes after an approved correction, check the weekly total again. A change to the schedule alone does not add worked hours.',
                    'vi': 'Nếu bản chấm công thay đổi sau khi yêu cầu điều chỉnh được duyệt, bạn kiểm tra lại số tổng của tuần. Chỉ đổi lịch làm việc thì không làm tăng số giờ đã làm.',
                },
                'note': {
                    'en': 'Check the attendance record when recorded hours differ from the time the person actually worked.',
                    'vi': 'Nếu số giờ ghi nhận khác thời gian người đó thực tế đã làm, bạn kiểm tra bản chấm công.',
                },
            },
            {
                'key': 'overtime',
                'derived': True,
                'column': {
                    'en': 'Overtime',
                    'vi': 'Tăng ca',
                },
                'target': ':root .pbmc-rail .pbmc-tot:nth-of-type(2) > span',
                'anchor': 'wf-close-handoff',
                'from': 'pb_close/models/close.py:_classify',
                'note_kind': 'know',
                'plain': {
                    'en': 'These are overtime hours within the limits, from requests that have been approved. Hours above the limits are shown separately under Bonus hours.',
                    'vi': 'Đây là số giờ tăng ca trong giới hạn trên các đơn đã duyệt. Phần vượt giới hạn được hiển thị riêng ở Giờ thưởng.',
                },
                'example': {
                    'en': 'Hùng has an approved request for three hours. If two hours are within the limit and one is above it, two hours go here and one goes under Bonus hours.',
                    'vi': 'Hùng có đơn tăng ca ba giờ đã được duyệt. Nếu hai giờ trong giới hạn và một giờ vượt, mục này cộng hai giờ, còn Giờ thưởng cộng một giờ.',
                },
                'how': {
                    'en': 'The board adds the approved hours on overtime requests dated in this week for the people included.',
                    'vi': 'Bảng cộng phần giờ trong giới hạn của các đơn tăng ca đã duyệt có ngày làm thêm trong tuần này, cho những người đang được tính.',
                },
                'if_changed': {
                    'en': 'A request still waiting for approval contributes nothing to this total. Read the figures again after a decision.',
                    'vi': 'Đơn còn chờ duyệt chưa đóng góp giờ vào số tổng này. Sau khi có quyết định, bạn xem lại số liệu.',
                },
                'note': {
                    'en': 'Use the date worked when checking a request against this week.',
                    'vi': 'Khi đối chiếu đơn với tuần đang xem, bạn dùng ngày làm thêm trên đơn.',
                },
            },
            {
                'key': 'bonus',
                'derived': True,
                'column': {
                    'en': 'Bonus hours',
                    'vi': 'Giờ thưởng',
                },
                'target': ':root .pbmc-rail .pbmc-tot:nth-of-type(3) > span',
                'anchor': 'wf-close-handoff',
                'from': 'pb_close/models/close.py:_classify',
                'note_kind': 'know',
                'plain': {
                    'en': 'These hours are the part of approved overtime that went above the applicable limits. The number is a length of time. Use payroll to check the amount paid for it.',
                    'vi': 'Đây là phần giờ trên các đơn tăng ca đã duyệt vượt quá giới hạn áp dụng. Con số thể hiện thời gian. Muốn kiểm tra số tiền được trả, bạn xem bảng lương.',
                },
                'example': {
                    'en': 'Mai has one hour above the limit on Monday and half an hour on Friday. If both requests are approved, they contribute one and a half hours here.',
                    'vi': 'Mai vượt giới hạn một giờ vào thứ Hai và nửa giờ vào thứ Sáu. Nếu cả hai đơn đều đã duyệt, mục này cộng một giờ rưỡi.',
                },
                'how': {
                    'en': 'The board adds the hours recorded above the limit on approved requests for the selected people and week.',
                    'vi': 'Bảng cộng phần giờ vượt giới hạn đã ghi trên các đơn được duyệt của nhóm người và tuần đang chọn.',
                },
                'if_changed': {
                    'en': 'If an approved request has no hours above the limit, its regular overtime can increase while this figure stays the same.',
                    'vi': 'Nếu đơn đã duyệt không có giờ vượt giới hạn, tổng giờ tăng ca trong giới hạn có thể tăng còn con số ở đây vẫn giữ nguyên.',
                },
                'note': {
                    'en': 'Check the request’s split when the total differs from the number of hours someone asked to work.',
                    'vi': 'Nếu tổng ở đây khác số giờ nhân viên xin làm thêm, bạn xem cách chia giờ trên đơn.',
                },
            },
            {
                'key': 'estimate',
                'derived': True,
                'column': {
                    'en': 'Est. gross',
                    'vi': 'Tổng thu nhập ước tính',
                },
                'target': ':root .pbmc-rail .pbmc-tot--last > span',
                'anchor': 'wf-close-handoff',
                'from': 'pb_close/models/close.py:_handoff',
                'note_kind': 'know',
                'plain': {
                    'en': 'This is an estimate of pay before deductions, the amounts taken off pay. The board uses each available hourly rate for recorded attendance. For overtime and bonus hours it uses an average rate, without adding the extra overtime rate.',
                    'vi': 'Đây là khoản lương ước tính trước khi trừ các khoản phải khấu trừ. Bảng dùng mức lương giờ tìm được của từng người cho phần giờ chấm công. Với giờ tăng ca và giờ thưởng, bảng dùng mức bình quân và chưa nhân hệ số tăng ca.',
                },
                'example': {
                    'en': 'Mai worked eight hours at 50,000 đồng an hour. Her recorded attendance adds 400,000 đồng to the estimate. Any approved overtime is estimated separately using the average rate.',
                    'vi': 'Mai làm tám giờ với mức 50.000 đồng một giờ. Phần chấm công của Mai đóng góp 400.000 đồng vào số ước tính. Giờ tăng ca đã duyệt được ước tính riêng theo mức bình quân.',
                },
                'how': {
                    'en': 'The board adds each person’s recorded hours times their available hourly rate. It then adds the two overtime totals times the average of the available rates.',
                    'vi': 'Bảng nhân số giờ chấm công của từng người với mức lương giờ tìm được rồi cộng các kết quả. Sau đó, bảng nhân tổng giờ tăng ca và giờ thưởng với mức lương giờ bình quân rồi cộng thêm.',
                },
                'if_changed': {
                    'en': 'If a person worked but has no rate available, their recorded attendance adds no money to this estimate. The note below tells you how many people are in that position.',
                    'vi': 'Nếu một người đã làm việc nhưng chưa tìm được mức lương giờ, phần giờ chấm công của họ chưa được tính thành tiền trong số ước tính. Ghi chú bên dưới cho biết có bao nhiêu người như vậy.',
                },
                'note': {
                    'en': 'Use the calculated payslip when you need the employee’s pay. This estimate uses a simpler calculation.',
                    'vi': 'Khi cần biết tiền lương của nhân viên, bạn xem phiếu lương đã tính. Số ước tính ở đây dùng cách tính đơn giản hơn.',
                },
            },
            {
                'key': 'lock',
                'derived': True,
                'column': {
                    'en': 'Lock week & send to payroll',
                    'vi': 'Khóa tuần và gửi vào bảng lương',
                },
                'target': ':root .pbmc-cta > span:last-child',
                'anchor': 'wf-close-handoff',
                'from': 'pb_close/models/close.py:lock_days',
                'note_kind': 'know',
                'plain': {
                    'en': 'Use this after checking the week’s hours and dealing with the remaining flags. It locks attendance dates for your current company. Look at the week and the company before choosing it.',
                    'vi': 'Bạn dùng nút này sau khi kiểm tra số giờ trong tuần và xử lý các cảnh báo còn lại. Nút khóa các ngày chấm công của công ty đang chọn. Hãy xem lại tuần và công ty trước khi bấm.',
                },
                'example': {
                    'en': 'Lan is looking at the warehouse department on Wednesday. The lock applies to the company’s dates through Wednesday, including other departments. Thursday and Friday are still in the future.',
                    'vi': 'Thứ Tư, Lan đang xem bộ phận kho. Thao tác khóa áp dụng cho các ngày đến hết thứ Tư của cả công ty, kể cả phòng ban khác. Thứ Năm và thứ Sáu chưa tới.',
                },
                'how': {
                    'en': 'The button checks which dates in the week have arrived and are still open. The board also checks whether you can lock dates and whether the flags have been dealt with.',
                    'vi': 'Nút này kiểm tra những ngày trong tuần đã tới và còn mở. Bảng cũng kiểm tra bạn có quyền khóa ngày hay không và các cảnh báo đã được xử lý chưa.',
                },
                'if_changed': {
                    'en': 'Locking protects attendance for those company dates against changes. Check the confirmation after using the button. Running payroll and calculating payslips are separate actions.',
                    'vi': 'Khi khóa, dữ liệu chấm công của những ngày đó trong công ty được bảo vệ khỏi thay đổi. Bạn xem thông báo xác nhận sau khi bấm. Chạy lương và tính phiếu lương là các thao tác riêng.',
                },
                'note': {
                    'en': 'If a locked day needs a correction, use the reopening process and give the reason. Your company may require approval.',
                    'vi': 'Nếu cần điều chỉnh một ngày đã khóa, bạn làm thủ tục mở lại và ghi rõ lý do. Công ty có thể yêu cầu phê duyệt.',
                },
            },
        ],
    },
}
