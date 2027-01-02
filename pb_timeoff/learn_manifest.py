"""Bilingual field help for Workforce, Time Off."""

MANIFESTS = {
    'wftimeoff': {
        'model': None,
        'templates': ['pb_timeoff/static/src/xml/pb_timeoff.xml', 'pb_timeoff/static/src/js/pb_timeoff.js'],
        'purpose': {
            'en': 'Read the leave requests waiting to be checked, see who is away and file leave on behalf of an employee.',
            'vi': 'Bạn xem các đơn nghỉ đang chờ kiểm tra, xem ai đang nghỉ và đăng ký nghỉ thay cho nhân viên.',
        },
        'path': {
            'tag': 'pb_workforce',
            'lens': 'timeoff',
        },
        'before': [],
        'after': [],
        'fields': [
            {
                'key': 'apply',
                'derived': True,
                'column': {
                    'en': 'Apply for leave',
                    'vi': 'Đăng ký nghỉ thay',
                },
                'target': ':root .hero-tools .pbto-btn.primary',
                'anchor': 'wf-timeoff',
                'from': 'pb_timeoff/static/src/js/pb_timeoff.js:openApply',
                'note_kind': 'know',
                'plain': {
                    'en': 'Open this form when you need to request leave for someone else. Choose the employee before choosing the kind of leave. The available choices depend on where the employee works.',
                    'vi': 'Bạn mở mẫu này khi cần đăng ký nghỉ thay một người khác. Hãy chọn nhân viên trước rồi mới chọn loại nghỉ phép. Các lựa chọn phụ thuộc vào nơi nhân viên làm việc.',
                },
                'example': {
                    'en': 'Giang calls to say she is unwell and cannot open the app. Lan chooses Apply for leave, finds Giang and checks the dates with her before filing the request.',
                    'vi': 'Giang gọi báo ốm và không mở được ứng dụng. Lan chọn Đăng ký nghỉ thay, tìm Giang rồi xác nhận ngày nghỉ với Giang trước khi gửi đơn.',
                },
                'how': {
                    'en': 'Apply for leave opens a new form with no employee or dates selected.',
                    'vi': 'Đăng ký nghỉ thay mở một mẫu mới, chưa chọn nhân viên hay ngày nghỉ.',
                },
                'if_changed': {
                    'en': 'Opening the form gives you a place to enter the details. Choose File leave when you are ready to send them.',
                    'vi': 'Mở mẫu để nhập thông tin. Khi đã kiểm tra xong, bạn chọn Gửi đơn nghỉ.',
                },
                'note': {
                    'en': 'If the employee has already filed a request for those dates, check it in the queue before filing another.',
                    'vi': 'Nếu nhân viên đã gửi đơn cho những ngày này, bạn kiểm tra đơn trong hàng chờ trước khi gửi thêm.',
                },
            },
            {
                'key': 'employee',
                'derived': True,
                'column': {
                    'en': 'Employee',
                    'vi': 'Nhân viên',
                },
                'target': ':root .pbto-modal.wide .emp-pick > span',
                'anchor': 'wf-timeoff',
                'from': 'pb_timeoff/models/pb_timeoff.py:search_employees',
                'note_kind': 'know',
                'plain': {
                    'en': 'Type part of the name of the person taking leave. Choose the right person from the suggestions. The department beside each name helps you distinguish people with similar names.',
                    'vi': 'Bạn nhập một phần tên của người cần nghỉ rồi chọn đúng người trong danh sách gợi ý. Phòng ban bên cạnh tên giúp phân biệt những người trùng tên.',
                },
                'example': {
                    'en': 'Lan sees two people called Minh. She checks which one works in the warehouse before choosing the name on the request.',
                    'vi': 'Lan thấy hai người cùng tên Minh. Lan kiểm tra ai làm ở kho rồi chọn đúng người cho đơn nghỉ.',
                },
                'how': {
                    'en': 'The search looks for active employees by name in the companies you are working in.',
                    'vi': 'Hệ thống tìm theo tên trong số nhân viên đang làm việc tại các công ty bạn đang xem.',
                },
                'if_changed': {
                    'en': 'Choosing a name makes the leave types for that employee available. Typing a different name clears the earlier choice and its leave type.',
                    'vi': 'Sau khi chọn tên, bạn sẽ thấy các loại nghỉ phép của nhân viên đó. Khi bạn nhập tên khác, hệ thống xóa lựa chọn nhân viên và loại nghỉ phép trước đó.',
                },
                'note': {
                    'en': 'A name typed in the search box still needs to be selected from the list.',
                    'vi': 'Sau khi gõ tên vào ô tìm kiếm, bạn vẫn cần chọn người đó trong danh sách.',
                },
                'example_short': {
                    'en': 'Choose Giang in the warehouse.',
                    'vi': 'Chọn Giang ở phòng kho.',
                },
            },
            {
                'key': 'type',
                'derived': True,
                'column': {
                    'en': 'Leave type',
                    'vi': 'Loại nghỉ phép',
                },
                'target': ':root .pbto-modal.wide .fld.kinds > span',
                'anchor': 'wf-timeoff',
                'from': 'pb_timeoff/static/src/js/pb_timeoff.js:applyTypes',
                'note_kind': 'know',
                'plain': {
                    'en': 'Choose what kind of leave the employee is asking for. The cards appear after you select the employee, because some leave types only apply in one country. Each card shows the days the employee has left.',
                    'vi': 'Bạn chọn loại nghỉ mà nhân viên đề nghị. Các thẻ chỉ hiện sau khi bạn chọn nhân viên vì có những loại nghỉ chỉ áp dụng ở một quốc gia. Mỗi thẻ cho biết nhân viên còn bao nhiêu ngày.',
                },
                'example': {
                    'en': 'Mai asks for annual leave. Lan chooses Mai and then chooses annual leave from the types available for her.',
                    'vi': 'Mai xin nghỉ phép năm. Lan chọn Mai, rồi chọn nghỉ phép năm trong số các loại nghỉ dành cho Mai.',
                },
                'how': {
                    'en': 'The form offers leave types for the employee’s country and types available across countries. The days left come from the same numbers as the Balances tab.',
                    'vi': 'Mẫu hiển thị các loại nghỉ của quốc gia nơi nhân viên làm việc và các loại dùng chung cho nhiều quốc gia. Số ngày còn lại lấy từ cùng số liệu với tab Số dư.',
                },
                'if_changed': {
                    'en': 'The type you select goes on the request when you file it. Selecting a different employee clears the type you picked.',
                    'vi': 'Khi bạn gửi đơn, loại nghỉ đã chọn sẽ được ghi vào đơn. Nếu đổi nhân viên, bạn cần chọn lại loại nghỉ.',
                },
                'note': {
                    'en': 'Check the employee first if the type you expect is missing.',
                    'vi': 'Nếu thiếu loại nghỉ bạn cần, trước hết hãy kiểm tra xem đã chọn đúng nhân viên chưa.',
                },
                'example_short': {
                    'en': 'Annual leave for Mai’s holiday.',
                    'vi': 'Nghỉ phép năm cho kỳ nghỉ của Mai.',
                },
            },
            {
                'key': 'start',
                'derived': True,
                'column': {
                    'en': 'From',
                    'vi': 'Từ',
                },
                'target': ':root .pbto-modal.wide .fld-row > label:first-child > span',
                'anchor': 'wf-timeoff',
                'from': 'pb_timeoff/models/pb_timeoff.py:apply_on_behalf',
                'note_kind': 'know',
                'plain': {
                    'en': 'Enter the first date the employee is asking to take off. Check the month as well as the day, especially if you are entering a request after the employee has returned.',
                    'vi': 'Bạn nhập ngày đầu tiên nhân viên xin nghỉ. Hãy kiểm tra cả ngày lẫn tháng, nhất là khi bạn nhập đơn sau khi nhân viên đã trở lại làm việc.',
                },
                'example': {
                    'en': 'Mai asks for 12 to 14 August. Lan enters 12 August under From and checks the last date in the box beside it.',
                    'vi': 'Mai xin nghỉ từ ngày 12 đến ngày 14 tháng 8. Lan nhập ngày 12 tháng 8 vào ô Từ rồi kiểm tra ngày cuối ở ô bên cạnh.',
                },
                'how': {
                    'en': 'The first date comes from what you enter on this form.',
                    'vi': 'Ngày bắt đầu lấy từ ngày bạn nhập trên mẫu.',
                },
                'if_changed': {
                    'en': 'When you file the request, this becomes the first date requested for leave.',
                    'vi': 'Khi bạn gửi đơn, đây là ngày đầu tiên nhân viên đề nghị nghỉ.',
                },
                'note': {
                    'en': 'For a single day of leave, use the same date in both boxes.',
                    'vi': 'Nếu chỉ nghỉ một ngày, bạn điền cùng một ngày vào cả hai ô.',
                },
                'example_short': {
                    'en': '12 August is the first day away.',
                    'vi': 'Ngày 12 tháng 8 là ngày nghỉ đầu tiên.',
                },
            },
            {
                'key': 'end',
                'derived': True,
                'column': {
                    'en': 'To',
                    'vi': 'Đến',
                },
                'target': ':root .pbto-modal.wide .fld-row > label:nth-child(2) > span',
                'anchor': 'wf-timeoff',
                'from': 'pb_timeoff/models/pb_timeoff.py:apply_on_behalf',
                'note_kind': 'know',
                'plain': {
                    'en': 'Enter the last date the employee is asking to take off. Include the final day of the absence here. The day the employee expects to return is a different date.',
                    'vi': 'Bạn nhập ngày cuối cùng nhân viên xin nghỉ, gồm cả ngày nghỉ cuối của đợt này. Ngày nhân viên dự kiến trở lại làm việc là một ngày khác.',
                },
                'example': {
                    'en': 'Mai asks for leave through Friday and expects to return on Monday. Lan enters Friday as the last date on the request.',
                    'vi': 'Mai xin nghỉ hết thứ Sáu và dự kiến đi làm lại vào thứ Hai. Lan điền thứ Sáu là ngày cuối trên đơn.',
                },
                'how': {
                    'en': 'The form uses this date together with From to set the requested period.',
                    'vi': 'Mẫu dùng ngày này cùng với ngày ở ô Từ để xác định khoảng ngày xin nghỉ.',
                },
                'if_changed': {
                    'en': 'Changing the last date changes the period on the request you are preparing.',
                    'vi': 'Đổi ngày cuối sẽ đổi khoảng ngày trên đơn bạn đang lập.',
                },
                'note': {
                    'en': 'Read both dates together before filing. For just one day, the first and last dates are the same.',
                    'vi': 'Bạn đọc lại cả hai ngày trước khi gửi. Với đơn chỉ nghỉ một ngày, ngày đầu và ngày cuối trùng nhau.',
                },
                'example_short': {
                    'en': '14 August is the final day away.',
                    'vi': 'Ngày 14 tháng 8 là ngày nghỉ cuối cùng.',
                },
            },
            {
                'key': 'note',
                'derived': True,
                'column': {
                    'en': 'Note',
                    'vi': 'Ghi chú',
                },
                'target': ':root .pbto-modal.wide label.fld:has(textarea) > span',
                'anchor': 'wf-timeoff',
                'from': 'pb_timeoff/models/pb_timeoff.py:apply_on_behalf',
                'note_kind': 'know',
                'plain': {
                    'en': 'Use this space for a short note about the request if one is needed. Choose the employee, type and dates in their own boxes even if you also mention them in the note.',
                    'vi': 'Bạn có thể viết một ghi chú ngắn về đơn nếu cần. Hãy chọn nhân viên, loại nghỉ và ngày nghỉ ở các ô tương ứng, kể cả khi ghi chú cũng nhắc đến các thông tin này.',
                },
                'example': {
                    'en': 'Lan writes “Dates confirmed by phone” after she checks the dates with Giang. She enters the dates themselves in From and To.',
                    'vi': 'Sau khi xác nhận ngày nghỉ với Giang, Lan ghi “Đã xác nhận ngày qua điện thoại”. Lan điền ngày nghỉ vào hai ô Từ và Đến.',
                },
                'how': {
                    'en': 'You write the note on the form. This box is optional.',
                    'vi': 'Bạn tự nhập ghi chú trên mẫu. Có thể để trống ô này.',
                },
                'if_changed': {
                    'en': 'Filing the request keeps the note you entered with the leave request.',
                    'vi': 'Khi bạn gửi đơn, ghi chú đã nhập được lưu cùng đơn nghỉ.',
                },
                'note': {
                    'en': 'You can leave this box empty when the type and dates already give the details you need.',
                    'vi': 'Bạn có thể để trống nếu loại nghỉ và khoảng ngày đã thể hiện đủ thông tin.',
                },
                'example_short': {
                    'en': 'Dates confirmed by phone.',
                    'vi': 'Đã xác nhận ngày qua điện thoại.',
                },
            },
            {
                'key': 'file',
                'derived': True,
                'column': {
                    'en': 'File leave',
                    'vi': 'Gửi đơn nghỉ',
                },
                'target': ':root .pbto-modal.wide .m-f > button.primary',
                'anchor': 'wf-timeoff',
                'from': 'pb_timeoff/models/pb_timeoff.py:apply_on_behalf',
                'note_kind': 'know',
                'plain': {
                    'en': 'Choose File leave after checking who is taking leave, what kind it is and both dates. This sends the request you have filled in. Read the response to see whether the form accepted it.',
                    'vi': 'Bạn chọn Gửi đơn nghỉ sau khi kiểm tra người nghỉ, loại nghỉ và hai mốc ngày. Nút này gửi đơn bạn vừa lập. Hãy đọc thông báo để biết hệ thống có tiếp nhận đơn hay không.',
                },
                'example': {
                    'en': 'Lan has entered Mai’s annual leave dates but has only typed her name. She selects Mai from the suggestions and checks the leave type again before filing.',
                    'vi': 'Lan đã nhập ngày nghỉ phép năm của Mai nhưng mới gõ tên. Lan chọn Mai trong các gợi ý rồi kiểm tra lại loại nghỉ trước khi gửi.',
                },
                'how': {
                    'en': 'The button becomes available once the form has an employee, a leave type and both dates, and the panel beside the form shows that the request can be filed: at least one day is counted and the person has no other leave on those days.',
                    'vi': 'Nút này dùng được khi mẫu đã có nhân viên, loại nghỉ và cả hai ngày, và khung bên cạnh cho thấy đơn có thể gửi: có ít nhất một ngày được tính và nhân viên không có đơn nghỉ khác trong những ngày đó.',
                },
                'if_changed': {
                    'en': 'On success, the leave request is created for the selected employee. If the form reports a problem, read it before trying again.',
                    'vi': 'Khi gửi thành công, hệ thống tạo đơn nghỉ cho nhân viên đã chọn. Nếu có thông báo lỗi, bạn đọc lý do trước khi thử lại.',
                },
                'note': {
                    'en': 'If you opened Ask again on a returned request, this button says Send for approval. Filing creates a new request linked to the earlier one.',
                    'vi': 'Nếu bạn mở mục yêu cầu lại từ đơn đã trả về, nút này có tên Gửi duyệt. Khi gửi, hệ thống tạo một đơn mới liên kết với đơn cũ.',
                },
                'labels': [
                    {
                        'en': 'Send for approval',
                        'vi': 'Gửi duyệt',
                    },
                ],
            },
            {
                'key': 'cancel',
                'derived': True,
                'column': {
                    'en': 'Cancel',
                    'vi': 'Hủy bỏ',
                },
                'target': ':root .pbto-modal.wide .m-f > button.ghost',
                'anchor': 'wf-timeoff',
                'from': 'pb_timeoff/static/src/js/pb_timeoff.js:closeApply',
                'note_kind': 'know',
                'plain': {
                    'en': 'Choose Cancel to close the form while you are preparing a request. Use this when you opened the wrong form or still need to check the dates with the employee.',
                    'vi': 'Bạn chọn Hủy bỏ để đóng mẫu đang lập. Bạn có thể dùng nút này nếu mở nhầm mẫu hoặc cần xác nhận lại ngày với nhân viên.',
                },
                'example': {
                    'en': 'Lan starts filling in Mai’s dates, then learns that Mai has already filed the leave. Lan chooses Cancel and looks for the existing request in the queue.',
                    'vi': 'Lan đang nhập ngày nghỉ của Mai thì biết Mai đã gửi đơn. Lan chọn Hủy bỏ rồi tìm đơn hiện có trong hàng chờ.',
                },
                'how': {
                    'en': 'The button closes the form currently open.',
                    'vi': 'Nút này đóng mẫu đang mở.',
                },
                'if_changed': {
                    'en': 'When you open Apply for leave again you get a fresh form. The details you typed into the closed form were never filed.',
                    'vi': 'Khi mở Đăng ký nghỉ thay lần nữa, bạn sẽ thấy mẫu mới. Thông tin đã nhập trên mẫu vừa đóng chưa được gửi thành đơn.',
                },
                'note': {
                    'en': 'Check the queue if you need to work on a request that has already been filed.',
                    'vi': 'Nếu cần xử lý một đơn đã gửi, bạn kiểm tra hàng chờ.',
                },
            },
        ],
        'actions': [],
        'right_now': None,
        'station': 'wftime',
        'tasks': [],
        'terms': [],
    },
}
