"""Guide for the Add employee screen."""

MANIFESTS = {'newhire': {'model': None,
             'templates': ['pb_new_hire/static/src/xml/new_hire_studio.xml',
                           'pb_new_hire/static/src/js/new_hire_studio.js'],
             'purpose': {'en': 'Prepare an employee’s details and check them before sending the hire.',
                         'vi': 'Bạn chuẩn bị thông tin nhân viên và kiểm tra trước khi gửi đề nghị thêm '
                               'người.'},
             'path': {'xmlid': 'pb_new_hire.action_new_hire_studio'},
             'before': [],
             'after': [],
             'fields': [{'key': 'name',
                         'column': {'en': 'Full name', 'vi': 'Họ và tên'},
                         'derived': True,
                         'anchor': 'nh-step-who',
                         'target': 'label:has(#pbnh-f-name) > span:first-child',
                         'from': 'pb_new_hire/models/studio.py:check_person',
                         'plain': {'en': 'Enter the name as it appears on the person’s identity document. '
                                         'If an active employee in this company has the same name, you may '
                                         'see their team or job here. Use those details to check whether '
                                         'the person already has a record.',
                                   'vi': 'Bạn nhập họ tên theo giấy tờ tùy thân. Nếu công ty có nhân viên '
                                         'đang làm việc trùng tên, bạn có thể thấy phòng ban hoặc chức '
                                         'danh của họ ở đây. Hãy dùng những thông tin này để kiểm tra '
                                         'người sắp vào làm đã có hồ sơ chưa.'},
                         'example': {'en': 'Lan is adding a second person called Nguyễn Văn Minh. The '
                                           'warning shows a Minh in Sales. She checks which team the new '
                                           'Minh is joining before continuing.',
                                     'vi': 'Lan đang thêm một người cũng tên Nguyễn Văn Minh. Cảnh báo cho '
                                           'biết có một anh Minh ở phòng Kinh doanh. Lan kiểm tra người '
                                           'mới sẽ vào phòng nào trước khi tiếp tục.'},
                         'how': {'en': 'The name comes from what you enter or bring across from a signed '
                                       'offer. The check looks for matching names among active employees '
                                       'of this company.',
                                 'vi': 'Tên này do bạn nhập hoặc lấy từ thư mời đã ký. Hệ thống đối chiếu '
                                       'với tên của những nhân viên đang làm việc tại công ty này.'},
                         'if_changed': {'en': 'Changing the name updates the hire you are preparing. The '
                                              'first step needs both the name and the first day.',
                                        'vi': 'Khi bạn sửa tên, bản đang chuẩn bị sẽ dùng tên mới. Bước '
                                              'đầu tiên cần cả họ tên lẫn ngày đầu tiên đi làm.'},
                         'note': {'en': 'Two people can have the same full name. A matching name is a '
                                        'reason to check the existing record.',
                                  'vi': 'Hai người có thể trùng cả họ lẫn tên. Khi thấy tên trùng, bạn nên '
                                        'mở hồ sơ hiện có để đối chiếu.'},
                         'note_kind': 'know',
                         'example_short': {'en': 'For example, Nguyễn Văn Minh',
                                           'vi': 'Ví dụ: Nguyễn Văn Minh'}},
                        {'key': 'first_day',
                         'column': {'en': 'First day', 'vi': 'Ngày đầu tiên'},
                         'derived': True,
                         'anchor': 'nh-step-who',
                         'target': 'label:has(#pbnh-f-date_start) > span:first-child',
                         'from': 'pb_new_hire/models/studio.py:_validate',
                         'plain': {'en': 'Choose the day the person starts work. The same date appears '
                                         'again in Contract and pay. Changing it in either step changes '
                                         'the date on this hire.',
                                   'vi': 'Bạn chọn ngày người này bắt đầu làm việc. Ngày đó cũng xuất hiện '
                                         'ở bước Hợp đồng và lương. Sửa ở bước nào thì ngày bắt đầu của hồ '
                                         'sơ đang lập cũng thay đổi.'},
                         'example': {'en': 'Mai starts on 14 September. Lan chooses 14 September here and '
                                           'checks the same date when she reviews Mai’s contract.',
                                     'vi': 'Mai bắt đầu làm việc ngày 14 tháng 9. Lan chọn ngày 14 tháng 9 '
                                           'ở đây rồi đối chiếu lại khi xem hợp đồng của Mai.'},
                         'how': {'en': 'A fresh draft starts with today’s date. Check it against the '
                                       'agreed start date before continuing.',
                                 'vi': 'Bản nháp mới điền sẵn ngày hôm nay. Trước khi tiếp tục, bạn đối '
                                       'chiếu với ngày bắt đầu đã thỏa thuận.'},
                         'if_changed': {'en': 'For a fixed-term contract the end date must come after this '
                                              'day. If the start moves, check the end date again.',
                                        'vi': 'Hợp đồng có thời hạn phải kết thúc sau ngày này. Nếu đổi '
                                              'ngày bắt đầu, bạn kiểm tra lại ngày kết thúc.'},
                         'note': {'en': 'Use the agreed first day even if you are entering the details '
                                        'earlier.',
                                  'vi': 'Dù nhập hồ sơ trước khi nhân viên đi làm, bạn vẫn dùng ngày bắt '
                                        'đầu đã thỏa thuận.'},
                         'note_kind': 'know',
                         'example_short': {'en': '14 September', 'vi': '14 tháng 9'}},
                        {'key': 'work_email',
                         'column': {'en': 'Work email', 'vi': 'Email công việc'},
                         'derived': True,
                         'anchor': 'nh-step-who',
                         'target': 'label:has(#pbnh-f-work_email) > span:first-child',
                         'from': 'pb_new_hire/models/studio.py:check_person',
                         'plain': {'en': 'Enter the person’s work email if you know it. You can continue '
                                         'without one. When you enter an address, the screen checks '
                                         'whether another active employee in this company already uses it.',
                                   'vi': 'Nếu biết địa chỉ email công việc của người mới, bạn nhập vào '
                                         'đây. Bạn có thể tiếp tục khi chưa có địa chỉ. Khi bạn nhập '
                                         'email, hệ thống kiểm tra xem có nhân viên đang làm việc tại công '
                                         'ty dùng địa chỉ đó hay chưa.'},
                         'example': {'en': 'Mai starts next Monday. Her work mailbox is still being set '
                                           'up, so Lan leaves this box empty and continues with Mai’s team '
                                           'and job.',
                                     'vi': 'Mai bắt đầu vào thứ Hai tới. Hộp thư công việc vẫn đang được '
                                           'tạo nên Lan để trống ô này và tiếp tục chọn phòng ban, chức '
                                           'danh cho Mai.'},
                         'how': {'en': 'The check compares the address with work emails on active employee '
                                       'records in the same company.',
                                 'vi': 'Hệ thống so sánh địa chỉ này với email công việc trên hồ sơ nhân '
                                       'viên đang làm việc tại cùng công ty.'},
                         'if_changed': {'en': 'An address entered here goes into the proposed hire. If the '
                                              'address has the wrong format, the screen asks you to '
                                              'correct it before sending.',
                                        'vi': 'Địa chỉ bạn nhập được đưa vào hồ sơ đề nghị thêm nhân viên. '
                                              'Nếu sai định dạng, hệ thống yêu cầu bạn sửa trước khi gửi.'},
                         'note': {'en': 'If the address already belongs to someone else, check the '
                                        'spelling with the new employee.',
                                  'vi': 'Nếu địa chỉ đã thuộc về người khác, bạn xác nhận lại cách viết '
                                        'với nhân viên mới.'},
                         'note_kind': 'know',
                         'example_short': {'en': 'For example, mai@example.com',
                                           'vi': 'Ví dụ: mai@example.com'}},
                        {'key': 'personal',
                         'column': {'en': 'Personal email or phone',
                                    'vi': 'Email cá nhân hoặc số điện thoại'},
                         'derived': True,
                         'anchor': 'nh-step-who',
                         'target': 'label:has(#pbnh-f-personal) > span:first-child',
                         'from': 'pb_new_hire/models/studio.py:_values',
                         'plain': {'en': 'Use this optional box for one way to reach the new employee '
                                         'outside work. A personal email can receive the welcome email. A '
                                         'phone number is kept as a contact number.',
                                   'vi': 'Ở ô không bắt buộc này, bạn nhập một cách liên lạc với nhân viên '
                                         'mới ngoài công việc. Email cá nhân có thể nhận thư chào mừng. Số '
                                         'điện thoại được lưu làm thông tin liên lạc.'},
                         'example': {'en': 'Mai gives Lan a mobile number while her work email is being '
                                           'set up. Lan records the number here. To send Mai a welcome '
                                           'email, she still needs an email address.',
                                     'vi': 'Mai đưa Lan số di động trong lúc chờ cấp email công việc. Lan '
                                           'ghi số đó vào đây. Để gửi thư chào mừng cho Mai, Lan vẫn cần '
                                           'có địa chỉ email.'},
                         'how': {'en': 'An entry containing an @ sign goes into the personal email field. '
                                       'Other entries go into the personal phone field.',
                                 'vi': 'Nếu thông tin có dấu @, hệ thống lưu vào mục email cá nhân. Các '
                                       'thông tin khác được lưu vào mục số điện thoại cá nhân.'},
                         'if_changed': {'en': 'When a welcome email is sent, the system looks for a valid '
                                              'personal email first, then a valid work email.',
                                        'vi': 'Khi gửi thư chào mừng, hệ thống tìm email cá nhân hợp lệ '
                                              'trước, sau đó mới tìm email công việc hợp lệ.'},
                         'note': {'en': 'Enter the email or the phone number on its own. The box does not '
                                        'split two contact details into separate fields.',
                                  'vi': 'Bạn chỉ nhập email hoặc số điện thoại. Nếu nhập cả hai cùng lúc, '
                                        'hệ thống không tách chúng thành hai mục riêng.'},
                         'note_kind': 'know',
                         'example_short': {'en': 'For example, mai@example.com',
                                           'vi': 'Ví dụ: mai@example.com'}},
                        {'key': 'type',
                         'column': {'en': 'Type it in', 'vi': 'Tự nhập'},
                         'derived': True,
                         'from': 'pb_new_hire/static/src/js/new_hire_studio.js:setSource',
                         'anchor': 'nh-sources',
                         'target': '.pbnh-way:first-child b',
                         'info': False,
                         'plain': {'en': 'Choose Type it in to enter one person’s details yourself. Start '
                                         'with the name and the first day, then choose the team and job in '
                                         'the next step.',
                                   'vi': 'Chọn Tự nhập để tự điền thông tin cho một người. Bạn bắt đầu với '
                                         'họ tên và ngày đầu tiên đi làm, rồi chọn phòng ban và chức danh '
                                         'ở bước tiếp theo.'},
                         'example': {'en': 'Mai accepted her job outside Hiring. Lan chooses Type it in '
                                           'and uses Mai’s agreed start date to begin the draft.',
                                     'vi': 'Mai nhận việc ngoài mục Tuyển dụng. Lan chọn Tự nhập rồi điền '
                                           'ngày bắt đầu đã thỏa thuận với Mai vào bản nháp.'},
                         'how': {'en': 'The name, dates and contact details come from the boxes you fill '
                                       'in. You can begin with the two required boxes on this step.',
                                 'vi': 'Họ tên, ngày tháng và thông tin liên lạc lấy từ các ô bạn điền. Ở '
                                       'bước này, bạn có thể bắt đầu bằng hai ô bắt buộc.'},
                         'if_changed': {'en': 'Choosing Type it in brings you back to entering the details '
                                              'by hand. Check what is already in the boxes before adding '
                                              'more.',
                                        'vi': 'Chọn Tự nhập để quay lại điền thông tin bằng tay. Bạn kiểm '
                                              'tra những ô đã có dữ liệu trước khi điền tiếp.'},
                         'note_kind': 'know',
                         'note': {'en': 'The employee is added through the final step. You can check the '
                                        'details you type here before sending the hire.',
                                  'vi': 'Hồ sơ nhân viên được xử lý ở bước cuối. Bạn có thể kiểm tra lại '
                                        'thông tin đã nhập trước khi gửi đề nghị thêm người.'}},
                        {'key': 'hiring',
                         'column': {'en': 'From Hiring', 'vi': 'Từ Tuyển dụng'},
                         'derived': True,
                         'from': 'pb_new_hire/models/hiring.py:hiring_offers',
                         'anchor': 'nh-sources',
                         'target': '.pbnh-way[aria-pressed]:nth-child(2) b',
                         'info': False,
                         'plain': {'en': 'Choose From Hiring when the person already has a signed offer in '
                                         'Hiring. Open the list and look for that person. Selecting their '
                                         'offer brings available details into the hire you are preparing.',
                                   'vi': 'Chọn Từ Tuyển dụng nếu người mới đã có thư mời nhận việc được ký '
                                         'trong mục Tuyển dụng. Bạn mở danh sách, tìm đúng người rồi chọn '
                                         'thư mời để điền những thông tin đã có vào hồ sơ đang lập.'},
                         'example': {'en': 'Mai has signed her offer. Lan finds Mai under Signed offers, '
                                           'brings the details across and checks the first day against the '
                                           'agreed date.',
                                     'vi': 'Mai đã ký thư mời. Lan tìm Mai trong mục Thư mời đã ký, lấy '
                                           'thông tin sang hồ sơ rồi đối chiếu ngày đầu tiên đi làm với '
                                           'ngày đã thỏa thuận.'},
                         'how': {'en': 'The list shows signed offers for the current company that are '
                                       'still available to bring across. The offers you can see depend on '
                                       'your access.',
                                 'vi': 'Danh sách hiển thị thư mời đã ký của công ty hiện tại còn có thể '
                                       'dùng để lập hồ sơ. Những thư mời bạn thấy phụ thuộc vào quyền truy '
                                       'cập.'},
                         'if_changed': {'en': 'Bringing an offer across fills in the draft. Review the '
                                              'details in each step before sending it.',
                                        'vi': 'Khi lấy dữ liệu từ thư mời, thông tin sẽ được điền vào bản '
                                              'nháp. Bạn kiểm tra lại từng bước trước khi gửi.'},
                         'note_kind': 'know',
                         'note': {'en': 'If the list is empty, check the company and the offer in Hiring '
                                        'before entering the same person again.',
                                  'vi': 'Nếu danh sách trống, bạn kiểm tra công ty và thư mời trong mục '
                                        'Tuyển dụng trước khi nhập lại thông tin cho cùng người đó.'}},
                        {'key': 'bulk',
                         'column': {'en': 'Bulk import', 'vi': 'Nhập hàng loạt'},
                         'derived': True,
                         'from': 'pb_new_hire/models/hiring.py:many_at_once',
                         'anchor': 'nh-sources',
                         'target': '.pbnh-way:not([aria-pressed]) b',
                         'info': False,
                         'plain': {'en': 'Use Bulk import when you have several people in a spreadsheet. '
                                         'It opens Updates so you can choose the work you want to do with '
                                         'the sheet.',
                                   'vi': 'Bạn dùng Nhập hàng loạt khi có danh sách nhiều người trong một '
                                         'bảng tính. Nút này mở mục Cập nhật để bạn chọn việc cần làm với '
                                         'bảng tính đó.'},
                         'example': {'en': 'Lan has a spreadsheet for twelve new starters. She opens Bulk '
                                           'import to work with that list instead of typing twelve '
                                           'separate drafts.',
                                     'vi': 'Lan có bảng tính gồm mười hai người sắp vào làm. Cô mở Nhập '
                                           'hàng loạt để dùng danh sách đó thay vì nhập mười hai bản nháp '
                                           'riêng.'},
                         'how': {'en': 'The button opens the spreadsheet tools if they are available on '
                                       'this site and your account can use Updates.',
                                 'vi': 'Nút này mở công cụ bảng tính nếu trang có chức năng đó và tài '
                                       'khoản của bạn được dùng mục Cập nhật.'},
                         'if_changed': {'en': 'Opening the spreadsheet tools does not import any rows. '
                                              'Choose the job there and check which people the sheet '
                                              'contains before applying an update.',
                                        'vi': 'Mở công cụ bảng tính chưa nhập dòng dữ liệu nào. Bạn chọn '
                                              'việc cần làm rồi kiểm tra bảng gồm những người nào trước '
                                              'khi áp dụng thay đổi.'},
                         'note_kind': 'know',
                         'note': {'en': 'If you see a message about access, an administrator can check '
                                        'your permission for Updates.',
                                  'vi': 'Nếu có thông báo về quyền truy cập, quản trị viên có thể kiểm tra '
                                        'quyền dùng mục Cập nhật của bạn.'}}],
             'actions': [],
             'right_now': None,
             'tasks': [],
             'terms': []}}
