"""Field help for Joining in People and Hiring."""

MANIFESTS = {'joining': {'model': None,
             'templates': ['pb_joining/static/src/xml/joining_board.xml',
                           'pb_joining/static/src/js/joining_board.js',
                           'pb_joining/models/joining.py',
                           'pb_joining/models/board_review.py',
                           'pb_new_hire/models/studio_docs.py',
                           'pb_me_tax/models/tax_rules.py'],
             'path': {'tag': 'pb_people_hub', 'lens': 'joining'},
             'purpose': {'en': 'Follow the people preparing to start work. Open a person’s card to see what they '
                               'have sent and what they still need to do.',
                         'vi': 'Theo dõi những người chuẩn bị vào làm. Bạn mở thẻ của từng người để xem họ đã gửi '
                               'thông tin gì và còn cần làm gì.'},
             'fields': [{'key': 'soon',
                         'derived': True,
                         'column': {'en': 'joining in the next 30 days', 'vi': 'nhận việc trong 30 ngày tới'},
                         'plain': {'en': 'This counts people whose first day is due within 30 days and who still '
                                         'need to be added as employees. It includes people whose first day has '
                                         'already passed.',
                                   'vi': 'Đây là số người có ngày vào làm trong vòng 30 ngày tới mà bạn vẫn cần thêm '
                                         'vào danh sách nhân viên. Con số này cũng tính người đã qua ngày vào làm.'},
                         'example': {'en': 'Today is 1 December. Lan starts on 15 December. An was due to start on '
                                           '30 November. If neither has been added as an employee, both count here.',
                                     'vi': 'Hôm nay là ngày 1/12. Lan sẽ vào làm ngày 15/12. An có lịch bắt đầu từ '
                                           'ngày 30/11. Nếu cả hai chưa được thêm làm nhân viên, ô này tính cả hai '
                                           'người.'},
                         'note_kind': 'know',
                         'note': {'en': 'Pressing this number clears the board filters. The list can then include '
                                        'people whose first day is further away.',
                                  'vi': 'Bấm vào số này sẽ bỏ các bộ lọc trên bảng. Khi đó danh sách có thể có cả '
                                        'người còn hơn 30 ngày nữa mới bắt đầu.'},
                         'how': {'en': 'The board checks the planned first day for people who are invited, filling '
                                       'in their details or waiting to be checked.',
                                 'vi': 'Bảng xem ngày vào làm dự kiến của những người đã được mời, đang điền thông '
                                       'tin hoặc đang chờ kiểm tra.'},
                         'if_changed': {'en': 'Once a person has been added as an employee, they leave this count.',
                                        'vi': 'Sau khi được thêm làm nhân viên, người đó không còn được tính ở đây.'},
                         'from': 'pb_joining/models/board_review.py:get_board',
                         'target': ':root .jnb .pbim-glance > button:nth-of-type(1) .pbim-gl-l',
                         'info': False},
                        {'key': 'waiting',
                         'derived': True,
                         'column': {'en': 'waiting for your check', 'vi': 'chờ bạn kiểm tra'},
                         'plain': {'en': 'These people have sent their joining details for someone to check. Press '
                                         'the number to see their cards. Open a card to read what that person sent.',
                                   'vi': 'Những người này đã gửi thông tin nhận việc và đang chờ kiểm tra. Bạn bấm '
                                         'vào con số để xem danh sách rồi mở từng thẻ để đọc thông tin họ gửi.'},
                         'example': {'en': 'Lan sends her details on 4 January. Her card appears here so you can '
                                           'check them before she starts on 11 January.',
                                     'vi': 'Lan gửi thông tin ngày 4/1. Thẻ của Lan xuất hiện ở đây để bạn kiểm tra '
                                           'trước khi Lan vào làm ngày 11/1.'},
                         'note_kind': 'know',
                         'note': {'en': 'Sending details for checking does not create an employee record.',
                                  'vi': 'Khi người nhận việc gửi thông tin để kiểm tra, hệ thống chưa tạo hồ sơ nhân '
                                        'viên.'},
                         'how': {'en': 'The board counts people at the step called Ready for you to check.',
                                 'vi': 'Bảng đếm những người đang ở bước Chờ bạn kiểm tra.'},
                         'if_changed': {'en': 'If you send an item back for a correction, the person returns to '
                                              'Filling in and leaves this count.',
                                        'vi': 'Nếu bạn trả lại một mục để người nhận việc sửa, họ quay về bước Đang '
                                              'điền và không còn được tính ở đây.'},
                         'from': 'pb_joining/models/board_review.py:get_board',
                         'target': ':root .jnb .pbim-glance > button:nth-of-type(2) .pbim-gl-l',
                         'info': False},
                        {'key': 'risk',
                         'derived': True,
                         'column': {'en': 'at risk of missing first pay', 'vi': 'có nguy cơ trễ kỳ lương đầu'},
                         'plain': {'en': 'Look here for people who start soon and still have something to finish '
                                         'before their first pay. Press the number to see whom you need to follow up '
                                         'with.',
                                   'vi': 'Bạn xem ở đây để tìm những người sắp vào làm mà vẫn còn việc cần hoàn tất '
                                         'trước kỳ lương đầu. Bấm vào con số để biết cần liên hệ với ai.'},
                         'example': {'en': 'An starts in two days. He has sent his details but left his bank account '
                                           'for later. His card can appear here so you can ask about the missing '
                                           'account.',
                                     'vi': 'An sẽ vào làm sau hai ngày. An đã gửi thông tin nhưng hẹn bổ sung tài '
                                           'khoản ngân hàng sau. Thẻ của An có thể xuất hiện ở đây để bạn hỏi thêm '
                                           'về tài khoản.'},
                         'note_kind': 'know',
                         'note': {'en': 'This is an early warning. It does not tell you that the person has already '
                                        'missed a payment.',
                                  'vi': 'Đây là lời nhắc sớm. Bạn chưa thể kết luận rằng nhân viên đã bị trễ trả '
                                        'lương.'},
                         'how': {'en': 'The usual warning period is seven days. Near the first day, the board checks '
                                       'whether the person has sent their details and whether anything needed for '
                                       'first pay is still missing or left for later.',
                                 'vi': 'Thông thường bảng bắt đầu nhắc trước bảy ngày. Khi gần đến ngày vào làm, '
                                       'bảng kiểm tra người đó đã gửi thông tin chưa và còn mục nào cần cho kỳ lương '
                                       'đầu đang để trống hoặc hẹn bổ sung sau.'},
                         'if_changed': {'en': 'The warning clears when the board no longer finds the reason for it.',
                                        'vi': 'Khi bảng không còn thấy lý do cần nhắc, cảnh báo sẽ biến mất.'},
                         'from': 'pb_joining/models/board_review.py:get_board',
                         'target': ':root .jnb .pbim-glance > button:nth-of-type(3) .pbim-gl-l',
                         'info': False},
                        {'key': 'pass',
                         'derived': True,
                         'column': {'en': 'link to pass on', 'vi': 'liên kết cần chuyển'},
                         'plain': {'en': 'This counts joining links someone still needs to pass to the person '
                                         'starting work. Press the number to find the cards.',
                                   'vi': 'Đây là số liên kết nhận việc đang chờ người chuyển cho nhân viên sắp vào '
                                         'làm. Bạn bấm vào con số để tìm các thẻ đó.'},
                         'example': {'en': 'Lan gave you a mobile number. Her invitation is waiting for you to pass '
                                           'it on. Open her card and use Copy link to get her own link.',
                                     'vi': 'Lan đã cho bạn số di động. Lời mời của Lan đang chờ bạn chuyển đi. Bạn '
                                           'mở thẻ của Lan và bấm Sao chép liên kết để lấy đúng liên kết của Lan.'},
                         'note_kind': 'know',
                         'note': {'en': 'Copying a link does not deliver it. You still need to send it to the right '
                                        'person.',
                                  'vi': 'Sao chép liên kết chưa gửi được liên kết cho ai. Bạn vẫn cần chuyển liên '
                                        'kết đến đúng người.'},
                         'how': {'en': 'The board counts links marked for someone to pass on that have no recorded '
                                       'copy time.',
                                 'vi': 'Bảng đếm các liên kết cần người chuyển mà chưa ghi nhận lần sao chép nào.'},
                         'if_changed': {'en': 'A recorded copy takes the card out of this count, even if the person '
                                              'has not opened the link.',
                                        'vi': 'Khi đã ghi nhận việc sao chép, bảng không còn tính thẻ này ở đây dù '
                                              'người nhận chưa mở liên kết.'},
                         'from': 'pb_joining/models/board_review.py:get_board',
                         'target': ':root .jnb .pbim-glance > button:nth-of-type(4) .pbim-gl-l',
                         'info': False},
                        {'key': 'week',
                         'derived': True,
                         'column': {'en': 'started filling in this week', 'vi': 'bắt đầu điền trong tuần này'},
                         'plain': {'en': 'This number tells you how many people first opened their joining form this '
                                         'week. The week starts on Monday.',
                                   'vi': 'Con số này cho biết có bao nhiêu người mở biểu mẫu nhận việc lần đầu trong '
                                         'tuần này. Tuần được tính từ thứ Hai.'},
                         'example': {'en': 'Lan opens her form on Monday and sends her details on Tuesday. She still '
                                           'counts among the people who started this week.',
                                     'vi': 'Lan mở biểu mẫu vào thứ Hai rồi gửi thông tin vào thứ Ba. Lan vẫn được '
                                           'tính vào số người bắt đầu điền trong tuần này.'},
                         'note_kind': 'know',
                         'note': {'en': 'Pressing the number shows people who are still filling in their forms. '
                                        'Someone who already sent theirs can count in the number and be absent from '
                                        'that list.',
                                  'vi': 'Khi bấm vào số này, bạn sẽ thấy những người vẫn đang điền. Người đã gửi '
                                        'biểu mẫu vẫn được tính vào con số nhưng có thể không xuất hiện trong danh '
                                        'sách đó.'},
                         'how': {'en': 'The board uses the first recorded opening time for each person.',
                                 'vi': 'Bảng dùng thời điểm mở biểu mẫu lần đầu đã ghi nhận cho từng người.'},
                         'if_changed': {'en': 'Opening the same form again does not add a second person to the '
                                              'count.',
                                        'vi': 'Mở lại cùng một biểu mẫu sẽ không làm số người tăng thêm.'},
                         'from': 'pb_joining/models/board_review.py:get_board',
                         'target': ':root .jnb .pbim-glance > button:nth-of-type(5) .pbim-gl-l',
                         'info': False},
                        {'key': 'invited',
                         'derived': True,
                         'column': {'en': 'Invited', 'vi': 'Đã mời'},
                         'plain': {'en': 'The person has a joining invitation. They can use it to give the company '
                                         'the details it needs before they start.',
                                   'vi': 'Người này đã có lời mời nhận việc. Họ có thể dùng lời mời đó để cung cấp '
                                         'thông tin công ty cần trước ngày đi làm.'},
                         'example': {'en': 'You invite An to start on 4 January. While he has yet to open his form '
                                           'with a code, his card says Invited.',
                                     'vi': 'Bạn mời An vào làm ngày 4/1. Khi An chưa dùng mã để mở biểu mẫu, thẻ của '
                                           'An hiện Đã mời.'},
                         'note_kind': 'know',
                         'note': {'en': 'If the link needs to be passed on, someone still has to send it to the '
                                        'person.',
                                  'vi': 'Nếu liên kết đang chờ chuyển, vẫn cần có người gửi liên kết cho người nhận '
                                        'việc.'},
                         'how': {'en': 'A new joining record starts at this step.',
                                 'vi': 'Khi mới tạo, hồ sơ nhận việc bắt đầu ở bước này.'},
                         'if_changed': {'en': 'The first successful code check moves an invited person to Filling '
                                              'in.',
                                        'vi': 'Khi người nhận việc nhập đúng mã lần đầu, thẻ chuyển sang Đang điền.'},
                         'from': 'pb_joining/models/joining.py:create',
                         'info': False,
                         'target': ':root .jnb .pbim-steps > button:nth-of-type(1) .pbim-st-t'},
                        {'key': 'filling',
                         'derived': True,
                         'column': {'en': 'Filling in', 'vi': 'Đang điền'},
                         'plain': {'en': 'The person has started their form or has something to fix. Open their card '
                                         'to see which details have arrived.',
                                   'vi': 'Người này đã bắt đầu điền biểu mẫu hoặc cần sửa thông tin. Bạn mở thẻ để '
                                         'xem họ đã gửi những gì.'},
                         'example': {'en': 'Bình opens his form and saves his emergency contact. He is still filling '
                                           'in the rest, so his card stays here.',
                                     'vi': 'Bình mở biểu mẫu và lưu người liên hệ khẩn cấp. Bình vẫn đang điền các '
                                           'mục còn lại nên thẻ vẫn ở bước này.'},
                         'note_kind': 'know',
                         'note': {'en': 'A person can come back to this step after sending the form if someone asks '
                                        'for a correction.',
                                  'vi': 'Sau khi gửi biểu mẫu, người nhận việc có thể quay lại bước này nếu được yêu '
                                        'cầu sửa.'},
                         'how': {'en': 'The board reads the current step saved on the person’s joining record.',
                                 'vi': 'Bảng lấy bước hiện tại từ hồ sơ nhận việc của người này.'},
                         'if_changed': {'en': 'Once the person sends the completed sections for checking, the card '
                                              'moves to Ready for you to check.',
                                        'vi': 'Khi người nhận việc gửi các mục đã hoàn thành để kiểm tra, thẻ sẽ '
                                              'chuyển sang Chờ bạn kiểm tra.'},
                         'from': 'pb_joining/models/codes.py:_verify',
                         'info': False,
                         'target': ':root .jnb .pbim-steps > button:nth-of-type(2) .pbim-st-t'},
                        {'key': 'check',
                         'derived': True,
                         'column': {'en': 'Ready for you to check', 'vi': 'Chờ bạn kiểm tra'},
                         'plain': {'en': 'The person has sent their form. Open the card and read the information '
                                         'under What they sent. If you look after hiring details, you can check each '
                                         'item there.',
                                   'vi': 'Người nhận việc đã gửi biểu mẫu. Bạn mở thẻ rồi đọc mục Thông tin đã gửi. '
                                         'Nếu phụ trách hồ sơ tuyển dụng, bạn có thể kiểm tra từng mục ở đó.'},
                         'example': {'en': 'Chi sends her form on 5 January. You open her card and check the account '
                                           'she gave for her pay.',
                                     'vi': 'Chi gửi biểu mẫu ngày 5/1. Bạn mở thẻ của Chi và kiểm tra tài khoản Chi '
                                           'đã cung cấp để nhận lương.'},
                         'note_kind': 'know',
                         'note': {'en': 'This step tells you the form is ready for checking. It does not mean every '
                                        'detail has been accepted.',
                                  'vi': 'Bước này cho biết biểu mẫu đã sẵn sàng để kiểm tra. Điều đó không có nghĩa '
                                        'là mọi mục đều đã được chấp nhận.'},
                         'how': {'en': 'The person reaches this step when they send their sections for checking.',
                                 'vi': 'Người nhận việc đến bước này khi họ gửi các mục thông tin để kiểm tra.'},
                         'if_changed': {'en': 'Sending an item back moves the person to Filling in so they can '
                                              'correct it.',
                                        'vi': 'Khi bạn trả lại một mục, người nhận việc quay về bước Đang điền để '
                                              'sửa.'},
                         'from': 'pb_joining/models/joining.py:_send_to_hr',
                         'info': False,
                         'target': ':root .jnb .pbim-steps > button:nth-of-type(3) .pbim-st-t'},
                        {'key': 'added',
                         'derived': True,
                         'column': {'en': 'Ready for day one', 'vi': 'Sẵn sàng cho ngày đầu'},
                         'plain': {'en': 'The company has added this person as an employee. Open their card to reach '
                                         'Joiners, where the team can follow their first days.',
                                   'vi': 'Công ty đã thêm người này làm nhân viên. Bạn có thể mở thẻ rồi sang mục '
                                         'theo dõi nhân viên mới để xem những ngày đầu đi làm.'},
                         'example': {'en': 'Lan’s details have been checked and her employee record has been made. '
                                           'Her card shows Ready for day one, even if her first day is next Monday.',
                                     'vi': 'Thông tin của Lan đã được kiểm tra và hồ sơ nhân viên đã được tạo. Thẻ '
                                           'hiện Sẵn sàng cho ngày đầu dù đến thứ Hai tuần sau Lan mới đi làm.'},
                         'note_kind': 'know',
                         'note': {'en': 'This step confirms that the employee record exists. It does not confirm '
                                        'that the person arrived at work.',
                                  'vi': 'Bước này xác nhận đã có hồ sơ nhân viên. Bạn chưa thể dựa vào đây để biết '
                                        'người đó đã đến làm việc hay chưa.'},
                         'how': {'en': 'The board reads the step from the joining record after the employee has been '
                                       'added.',
                                 'vi': 'Sau khi nhân viên được thêm, bảng lấy bước hiện tại từ hồ sơ nhận việc.'},
                         'if_changed': {'en': 'The card leaves the earlier checks. You can use Open in Joiners to '
                                              'open the Joiners board.',
                                        'vi': 'Thẻ không còn nằm trong các bước kiểm tra trước đó. Bạn có thể bấm Mở '
                                              'trong Nhân viên mới để mở bảng theo dõi nhân viên mới.'},
                         'from': 'pb_joining/models/board_review.py:_card',
                         'info': False,
                         'target': ':root .jnb .pbim-steps > button:nth-of-type(4) .pbim-st-t'},
                        {'key': 'copy',
                         'derived': True,
                         'column': {'en': 'Copy link', 'vi': 'Sao chép liên kết'},
                         'plain': {'en': 'Use this to give the person their own joining form. The button copies '
                                         'their link so you can paste it into a message to them.',
                                   'vi': 'Bạn dùng nút này để chuyển đúng biểu mẫu nhận việc cho từng người. Nút sẽ '
                                         'sao chép liên kết riêng của họ để bạn dán vào tin nhắn.'},
                         'example': {'en': 'You open An’s card and press Copy link. Paste that link into a message '
                                           'to An. For Bình, open Bình’s own card and copy the link there.',
                                     'vi': 'Bạn mở thẻ của An, bấm Sao chép liên kết rồi dán vào tin nhắn gửi An. '
                                           'Khi gửi cho Bình, bạn mở thẻ của Bình để lấy liên kết riêng.'},
                         'note_kind': 'know',
                         'note': {'en': 'Send the link and the code separately. A copied link has not yet reached '
                                        'the person.',
                                  'vi': 'Hãy gửi liên kết và mã bằng hai tin riêng. Chỉ sao chép thì người nhận việc '
                                        'vẫn chưa nhận được liên kết.'},
                         'how': {'en': 'The link belongs to the joining record open in this panel.',
                                 'vi': 'Liên kết thuộc hồ sơ nhận việc bạn đang mở trong bảng này.'},
                         'if_changed': {'en': 'The board records the time you ask to copy the link. It does not send '
                                              'a message for you.',
                                        'vi': 'Bảng ghi nhận thời điểm bạn yêu cầu sao chép liên kết. Bạn vẫn phải '
                                              'tự gửi tin nhắn.'},
                         'from': 'pb_joining/models/board_review.py:copy_link',
                         'anchor': 'joining-copy',
                         'info': False},
                        {'key': 'code',
                         'derived': True,
                         'column': {'en': 'Show a code', 'vi': 'Hiển thị mã'},
                         'plain': {'en': 'Use this when you need to give the person a code to open their joining '
                                         'form. It makes a new six-digit code. You can copy it from this panel.',
                                   'vi': 'Bạn dùng nút này khi cần đưa mã để người nhận việc mở biểu mẫu. Nút tạo '
                                         'một mã mới gồm sáu chữ số. Bạn có thể sao chép mã ngay trong bảng.'},
                         'example': {'en': 'Lan already has her joining link. You open Lan’s card, press Show a code '
                                           'and give her the new code separately. She enters it on her form.',
                                     'vi': 'Lan đã có liên kết nhận việc. Bạn mở thẻ của Lan, bấm Hiển thị mã rồi '
                                           'gửi riêng mã mới cho Lan. Lan nhập mã vào biểu mẫu.'},
                         'note_kind': 'know',
                         'note': {'en': 'A code made here works once and expires after 48 hours. If you make another '
                                        'code, give the person the new one.',
                                  'vi': 'Mã tạo tại đây chỉ dùng được một lần và hết hạn sau 48 giờ. Nếu tạo mã '
                                        'khác, bạn cần đưa mã mới cho người nhận việc.'},
                         'how': {'en': 'The system makes a fresh code for the person whose card is open.',
                                 'vi': 'Hệ thống tạo mã mới cho người có thẻ đang mở.'},
                         'if_changed': {'en': 'Making a new code replaces the previous one. The person stays at the '
                                              'same step until they use the form.',
                                        'vi': 'Khi bạn tạo mã mới, mã cũ sẽ được thay thế. Việc tạo mã không tự '
                                              'chuyển người nhận việc sang bước khác.'},
                         'from': 'pb_joining/models/codes.py:_issue',
                         'anchor': 'joining-code',
                         'info': False},
                        {'key': 'sent',
                         'derived': True,
                         'column': {'en': 'What they sent', 'vi': 'Thông tin đã gửi'},
                         'plain': {'en': 'Look here to see which parts of this person’s joining form have arrived '
                                         'and which still need attention. Each section has its own status.',
                                   'vi': 'Bạn xem ở đây để biết người nhận việc đã gửi những phần nào và phần nào '
                                         'còn cần xử lý. Mỗi mục có trạng thái riêng.'},
                         'example': {'en': 'Chi has sent her personal details but will give her bank account later. '
                                           'Read both sections before you decide what to ask Chi for.',
                                     'vi': 'Chi đã gửi thông tin cá nhân nhưng hẹn bổ sung tài khoản ngân hàng sau. '
                                           'Bạn đọc cả hai mục để biết cần hỏi thêm Chi thông tin nào.'},
                         'note_kind': 'know',
                         'note': {'en': 'The sections depend on the country of work and the papers the company asks '
                                        'for. Two people can have different lists.',
                                  'vi': 'Các mục phụ thuộc vào quốc gia làm việc và giấy tờ công ty yêu cầu. Hai '
                                        'người có thể thấy hai danh sách khác nhau.'},
                         'how': {'en': 'The panel lists the available items on this joining record. People with '
                                       'permission to check the details can also see the values and files submitted.',
                                 'vi': 'Bảng liệt kê các mục đang dùng cho hồ sơ nhận việc này. Người có quyền kiểm '
                                       'tra còn xem được thông tin và tệp đã gửi.'},
                         'if_changed': {'en': 'Checking an item changes its status here. Adding the person as an '
                                              'employee is a separate step.',
                                        'vi': 'Khi bạn kiểm tra một mục và chấp nhận hoặc trả lại, trạng thái của '
                                              'mục đó sẽ thay đổi. Thêm người này làm nhân viên là một bước riêng.'},
                         'from': 'pb_joining/models/board_review.py:get_one',
                         'anchor': 'joining-board'},
                        {'key': 'personal',
                         'column': {'en': 'Personal details', 'vi': 'Thông tin cá nhân'},
                         'plain': {'en': 'Check the details that identify the person and tell you how to reach them '
                                         'at home. This section can show their date of birth, gender, home address, '
                                         'city and personal phone number.',
                                   'vi': 'Bạn xem thông tin của người sắp vào làm và cách liên lạc với họ ở nhà. '
                                         'Phần này có thể hiện ngày sinh, giới tính, địa chỉ nhà, thành phố và số '
                                         'điện thoại cá nhân.'},
                         'example': {'en': 'Lan sends her home address and phone number. You can check both here '
                                           'even if she left her city blank.',
                                     'vi': 'Lan gửi địa chỉ nhà và số điện thoại. Bạn có thể kiểm tra cả hai ở đây '
                                           'dù Lan chưa điền thành phố.'},
                         'note_kind': 'know',
                         'note': {'en': 'Only details with a value appear. A missing phone number leaves no phone '
                                        'line to read.',
                                  'vi': 'Chỉ những mục đã có thông tin mới hiện ra. Nếu chưa có số điện thoại, bạn '
                                        'sẽ không thấy dòng số điện thoại.'},
                         'how': {'en': 'Under What they sent, the hiring team sees the saved details for this '
                                       'person.',
                                 'vi': 'Trong mục thông tin đã gửi, nhóm tuyển dụng có thể xem những thông tin đã '
                                       'lưu của người này.'},
                         'derived': True,
                         'anchor': 'joining-item-personal',
                         'target': ':root .jnb [data-coach="joining-item-personal"] .jnb-item-head > b',
                         'from': 'pb_joining/models/board_review.py:_item_row'},
                        {'key': 'emergency',
                         'label_source': 'pb_new_hire/models/studio_docs.py',
                         'column': {'en': 'Emergency contact', 'vi': 'Người liên hệ khẩn cấp'},
                         'plain': {'en': 'This is the person to call if something happens to the joiner at work. '
                                         'Look here for the contact’s name and phone number.',
                                   'vi': 'Nếu người mới gặp sự cố ở nơi làm việc, bạn gọi cho người có tên trong mục '
                                         'này. Ở đây có tên và số điện thoại của người cần gọi.'},
                         'example': {'en': 'Lan names An as her emergency contact. If Lan needs help at work, this '
                                           'is where you find An’s phone number.',
                                     'vi': 'Lan ghi An là người liên hệ khẩn cấp. Nếu Lan gặp sự cố ở chỗ làm, bạn '
                                           'tìm số điện thoại của An tại đây.'},
                         'note_kind': 'know',
                         'note': {'en': 'The joiner needs to give both the contact’s name and their phone number to '
                                        'save this section.',
                                  'vi': 'Người sắp vào làm cần điền cả tên và số điện thoại của người liên hệ mới '
                                        'lưu được phần này.'},
                         'how': {'en': 'Under What they sent, the hiring team sees the saved details for this '
                                       'person.',
                                 'vi': 'Trong mục thông tin đã gửi, nhóm tuyển dụng có thể xem những thông tin đã '
                                       'lưu của người này.'},
                         'derived': True,
                         'anchor': 'joining-item-emergency',
                         'target': ':root .jnb [data-coach="joining-item-emergency"] .jnb-item-head > b',
                         'from': 'pb_joining/models/board_review.py:_item_row'},
                        {'key': 'id_number',
                         'use_heading': True,
                         'column': {'en': 'Identity number', 'vi': 'Số định danh'},
                         'plain': {'en': 'Use this section to check which identity number the person has given. The '
                                         'country of work determines the name you see. In India it is the Aadhaar '
                                         'number. In Vietnam it is the citizen ID number. In Indonesia it is the '
                                         'NIK. In Singapore it is the NRIC or FIN.',
                                   'vi': 'Ở đây bạn kiểm tra số giấy tờ tùy thân người mới đã cung cấp. Tên của số '
                                         'này tùy theo nước làm việc. Ở Ấn Độ là số Aadhaar, ở Việt Nam là số căn '
                                         'cước công dân, ở Indonesia là số NIK, còn ở Singapore là số NRIC hoặc '
                                         'FIN.'},
                         'example': {'en': 'Lan is joining in India. If an Aadhaar card is requested along with the '
                                           'number, you can open the file she sent and compare the two.',
                                     'vi': 'Lan sắp vào làm tại Ấn Độ. Nếu công ty yêu cầu cả thẻ Aadhaar và số trên '
                                           'thẻ, bạn có thể mở tệp Lan đã gửi để đối chiếu.'},
                         'note_kind': 'know',
                         'note': {'en': 'Long numbers show just the last four characters. The eye beside a hidden '
                                        'number lets you see it for 30 seconds.',
                                  'vi': 'Với số dài, bạn chỉ thấy bốn ký tự cuối. Bạn có thể bấm vào hình con mắt '
                                        'bên cạnh để xem đầy đủ trong 30 giây.'},
                         'how': {'en': 'Under What they sent, the hiring team sees the saved details for this '
                                       'person.',
                                 'vi': 'Trong mục thông tin đã gửi, nhóm tuyển dụng có thể xem những thông tin đã '
                                       'lưu của người này.'},
                         'derived': True,
                         'anchor': 'joining-item-id_number',
                         'target': ':root .jnb [data-coach="joining-item-id_number"] .jnb-item-head > b',
                         'from': 'pb_joining/models/board_review.py:_item_row'},
                        {'key': 'tax_number',
                         'use_heading': True,
                         'column': {'en': 'Tax number', 'vi': 'Mã số thuế'},
                         'plain': {'en': 'Check the number that identifies this person for tax. The name depends on '
                                         'the country where they will work. In India it is the PAN, in Indonesia it '
                                         'is the NPWP and in Vietnam it is the personal tax code.',
                                   'vi': 'Bạn kiểm tra mã số dùng để nhận diện người này khi làm thủ tục thuế. Tên '
                                         'gọi tùy theo nước họ làm việc. Ở Ấn Độ là PAN, ở Indonesia là NPWP, còn ở '
                                         'Việt Nam là mã số thuế cá nhân.'},
                         'example': {'en': 'An is joining in India. If you asked for his PAN card as well as the '
                                           'number, open the file he sent to check the number against the card.',
                                     'vi': 'An sắp vào làm tại Ấn Độ. Nếu đã yêu cầu cả thẻ PAN và số trên thẻ, bạn '
                                           'mở tệp An gửi để đối chiếu.'},
                         'note_kind': 'know',
                         'note': {'en': 'The tax number and the identity number have their own sections. Read the '
                                        'heading before you check a number.',
                                  'vi': 'Mã số thuế và số giấy tờ tùy thân có hai mục riêng. Bạn xem tên mục trước '
                                        'khi đối chiếu số.'},
                         'how': {'en': 'Under What they sent, the hiring team sees the saved details for this '
                                       'person.',
                                 'vi': 'Trong mục thông tin đã gửi, nhóm tuyển dụng có thể xem những thông tin đã '
                                       'lưu của người này.'},
                         'derived': True,
                         'anchor': 'joining-item-tax_number',
                         'target': ':root .jnb [data-coach="joining-item-tax_number"] .jnb-item-head > b',
                         'from': 'pb_joining/models/board_review.py:_item_row'},
                        {'key': 'tax_regime',
                         'column': {'en': 'Tax regime', 'vi': 'Chế độ thuế'},
                         'plain': {'en': 'Someone joining in India can tell you which set of income tax rules they '
                                         'have chosen. The screen calls that choice their tax regime.',
                                   'vi': 'Người sắp vào làm tại Ấn Độ có thể cho bạn biết họ chọn cách tính thuế thu '
                                         'nhập nào. Trên màn hình, lựa chọn đó có tên là Chế độ thuế.'},
                         'example': {'en': 'Lan chooses the old rules. You can check that her choice says Old before '
                                           'you accept her details.',
                                     'vi': 'Lan chọn cách tính cũ. Trước khi xác nhận thông tin, bạn có thể xem Lan '
                                           'đã chọn chế độ cũ hay chưa.'},
                         'note_kind': 'know',
                         'note': {'en': 'You are checking the person’s choice here. This section does not work out '
                                        'how much tax they owe.',
                                  'vi': 'Bạn kiểm tra lựa chọn của người mới tại đây. Phần này không tính số tiền '
                                        'thuế họ phải nộp.'},
                         'how': {'en': 'Under What they sent, the hiring team sees the saved details for this '
                                       'person.',
                                 'vi': 'Trong mục thông tin đã gửi, nhóm tuyển dụng có thể xem những thông tin đã '
                                       'lưu của người này.'},
                         'derived': True,
                         'anchor': 'joining-item-tax_regime',
                         'target': ':root .jnb [data-coach="joining-item-tax_regime"] .jnb-item-head > b',
                         'from': 'pb_joining/models/board_review.py:_item_row'},
                        {'key': 'tax_status',
                         'column': {'en': 'PTKP status', 'vi': 'Tình trạng PTKP'},
                         'plain': {'en': 'For someone joining in Indonesia, PTKP describes the family circumstances '
                                         'used to work out how much income is free of tax. The letters describe the '
                                         'family situation. The number gives the count of dependants, meaning people '
                                         'the employee supports.',
                                   'vi': 'Với người vào làm tại Indonesia, PTKP cho biết hoàn cảnh gia đình dùng để '
                                         'tính phần thu nhập được miễn thuế. Phần chữ chỉ tình trạng gia đình. Phần '
                                         'số cho biết có bao nhiêu người phụ thuộc, tức là những người nhân viên '
                                         'phải nuôi.'},
                         'example': {'en': 'An chooses K/1. The choice means he is married and has one dependant.',
                                     'vi': 'An chọn K/1. Lựa chọn này có nghĩa là An đã kết hôn và có một người phụ '
                                           'thuộc.'},
                         'note_kind': 'know',
                         'note': {'en': 'Check the letters as well as the number. Two people with one dependant can '
                                        'have different family circumstances.',
                                  'vi': 'Bạn xem cả phần chữ lẫn phần số. Hai người cùng có một người phụ thuộc vẫn '
                                        'có thể có hoàn cảnh gia đình khác nhau.'},
                         'how': {'en': 'Under What they sent, the hiring team sees the saved details for this '
                                       'person.',
                                 'vi': 'Trong mục thông tin đã gửi, nhóm tuyển dụng có thể xem những thông tin đã '
                                       'lưu của người này.'},
                         'derived': True,
                         'anchor': 'joining-item-tax_status',
                         'target': ':root .jnb [data-coach="joining-item-tax_status"] .jnb-item-head > b',
                         'from': 'pb_joining/models/board_review.py:_item_row'},
                        {'key': 'tax_fund',
                         'column': {'en': 'Self-help group fund', 'vi': 'Quỹ tự lực cộng đồng'},
                         'plain': {'en': 'For someone joining in Singapore, this shows their choice of community '
                                         'fund. The money for these funds can be taken out of pay.',
                                   'vi': 'Với người vào làm tại Singapore, mục này cho biết họ chọn quỹ cộng đồng '
                                         'nào. Tiền đóng vào quỹ có thể được trích từ lương.'},
                         'example': {'en': 'Lan sends her fund choice before her first day. Open this section to '
                                           'check which fund she named.',
                                     'vi': 'Lan gửi lựa chọn quỹ trước ngày vào làm. Bạn mở mục này để kiểm tra tên '
                                           'quỹ Lan đã chọn.'},
                         'note_kind': 'know',
                         'note': {'en': 'The choice tells you which fund the person named. It does not show a '
                                        'payment amount.',
                                  'vi': 'Ở đây bạn thấy tên quỹ người mới đã chọn. Mục này không hiện số tiền đóng '
                                        'vào quỹ.'},
                         'how': {'en': 'Under What they sent, the hiring team sees the saved details for this '
                                       'person.',
                                 'vi': 'Trong mục thông tin đã gửi, nhóm tuyển dụng có thể xem những thông tin đã '
                                       'lưu của người này.'},
                         'derived': True,
                         'anchor': 'joining-item-tax_fund',
                         'target': ':root .jnb [data-coach="joining-item-tax_fund"] .jnb-item-head > b',
                         'from': 'pb_joining/models/board_review.py:_item_row'},
                        {'key': 'insurance',
                         'use_heading': True,
                         'column': {'en': 'Insurance numbers', 'vi': 'Số bảo hiểm'},
                         'plain': {'en': 'Look here for the numbers that link this person to their insurance '
                                         'records. The names follow the country of work. India shows UAN for the '
                                         'provident fund, where money is set aside for retirement, and ESI for '
                                         'employee insurance. Indonesia shows BPJS numbers for employment and health '
                                         'insurance. Vietnam shows the social insurance number.',
                                   'vi': 'Bạn xem ở đây các số dùng để tìm hồ sơ bảo hiểm của người mới. Tên số tùy '
                                         'theo nước làm việc. Ở Ấn Độ, UAN là số của quỹ tích lũy cho lúc nghỉ hưu, '
                                         'còn ESI là số bảo hiểm nhân viên. Ở Indonesia, các số BPJS dùng cho bảo '
                                         'hiểm việc làm và bảo hiểm y tế. Ở Việt Nam, bạn sẽ thấy số bảo hiểm xã '
                                         'hội.'},
                         'example': {'en': 'Lan will work in Vietnam. If she has given her social insurance number, '
                                           'look for it here when you check her details.',
                                     'vi': 'Lan sẽ làm việc tại Việt Nam. Nếu Lan đã cung cấp số bảo hiểm xã hội, '
                                           'bạn tìm số đó tại đây khi kiểm tra hồ sơ.'},
                         'note_kind': 'know',
                         'note': {'en': 'A number that has not been given is left out of the list. You can still '
                                        'read the status beside the heading.',
                                  'vi': 'Số nào chưa được cung cấp sẽ không xuất hiện trong danh sách. Bạn vẫn xem '
                                        'được trạng thái cạnh tên mục.'},
                         'how': {'en': 'Under What they sent, the hiring team sees the saved details for this '
                                       'person.',
                                 'vi': 'Trong mục thông tin đã gửi, nhóm tuyển dụng có thể xem những thông tin đã '
                                       'lưu của người này.'},
                         'derived': True,
                         'anchor': 'joining-item-insurance',
                         'target': ':root .jnb [data-coach="joining-item-insurance"] .jnb-item-head > b',
                         'from': 'pb_joining/models/board_review.py:_item_row'},
                        {'key': 'bank',
                         'column': {'en': 'Bank account', 'vi': 'Tài khoản ngân hàng'},
                         'plain': {'en': 'This is the account the person has given for their pay. Check the bank and '
                                         'the account number together. The other details you see depend on the '
                                         'country of the account.',
                                   'vi': 'Đây là tài khoản người mới đã cung cấp để nhận lương. Bạn đối chiếu cả tên '
                                         'ngân hàng lẫn số tài khoản. Những thông tin còn lại tùy theo nước nơi mở '
                                         'tài khoản.'},
                         'example': {'en': 'Lan has sent her bank details. Use the last four digits beside the '
                                           'account number to check you are looking at the account she meant.',
                                     'vi': 'Lan đã gửi thông tin ngân hàng. Bạn xem bốn số cuối của tài khoản để đối '
                                           'chiếu với tài khoản Lan muốn dùng.'},
                         'note_kind': 'know',
                         'note': {'en': 'The person can leave their bank details for later. If they do, the section '
                                        'can have a status even though there is no account number to check.',
                                  'vi': 'Người mới có thể bổ sung thông tin ngân hàng sau. Khi đó mục này vẫn có '
                                        'trạng thái dù chưa có số tài khoản để bạn đối chiếu.'},
                         'how': {'en': 'Under What they sent, the hiring team sees the saved details for this '
                                       'person.',
                                 'vi': 'Trong mục thông tin đã gửi, nhóm tuyển dụng có thể xem những thông tin đã '
                                       'lưu của người này.'},
                         'derived': True,
                         'anchor': 'joining-item-bank',
                         'target': ':root .jnb [data-coach="joining-item-bank"] .jnb-item-head > b',
                         'from': 'pb_joining/models/board_review.py:_item_row'},
                        {'key': 'paper',
                         'use_heading': True,
                         'column': {'en': 'What they sent', 'vi': 'Thông tin đã gửi'},
                         'target': ':root .jnb [data-coach^="joining-item-paper-"] .jnb-item-head > b',
                         'derived': True,
                         'plain': {'en': 'Look here for the copy of the paper requested for this person. The heading '
                                         'names the paper. When a file is available to you, press its name to open '
                                         'it.',
                                   'vi': 'Bạn xem ở đây bản chụp giấy tờ được yêu cầu cho người mới. Tên mục cho '
                                         'biết đó là giấy tờ gì. Nếu thấy tên tệp, bạn bấm vào đó để mở.'},
                         'example': {'en': 'Lan sends a copy of her highest certificate. Open the file under that '
                                           'heading to check the name and qualification on it.',
                                     'vi': 'Lan gửi bản chụp bằng cấp cao nhất của mình. Bạn mở tệp trong mục đó để '
                                           'đối chiếu họ tên và bằng cấp.'},
                         'note_kind': 'know',
                         'note': {'en': 'A heading can appear before a file arrives. Read the status beside it to '
                                        'see whether the person has sent anything.',
                                  'vi': 'Tên mục có thể hiện ra trước khi có tệp. Bạn xem trạng thái bên cạnh để '
                                        'biết người mới đã gửi gì chưa.'},
                         'how': {'en': 'The company’s list of papers for the country of work determines which papers '
                                       'can appear here.',
                                 'vi': 'Danh sách giấy tờ công ty yêu cầu tại nước làm việc quyết định những mục '
                                       'giấy tờ có thể xuất hiện ở đây.'},
                         'from': 'pb_new_hire/models/studio_docs.py:_detail_items'},
                        {'key': 'item_state',
                         'use_heading': True,
                         'column': {'en': 'Not sent yet', 'vi': 'Chưa gửi'},
                         'target': ':root .jnb .jnb-item-head .jnb-status',
                         'derived': True,
                         'plain': {'en': 'Read this beside each heading to see what has happened to that part of the '
                                         'person’s details. Each part has its own status.',
                                   'vi': 'Bạn đọc trạng thái cạnh tên từng mục để biết thông tin trong mục đó đã đến '
                                         'đâu. Mỗi mục có trạng thái riêng.'},
                         'example': {'en': 'Lan has sent her emergency contact but left her bank account for later. '
                                           'The two lines show different statuses on the same card.',
                                     'vi': 'Lan đã gửi thông tin người liên hệ khẩn cấp và để phần tài khoản ngân '
                                           'hàng điền sau. Hai mục trên cùng thẻ có hai trạng thái khác nhau.'},
                         'note_kind': 'know',
                         'note': {'en': 'A person can send one part while another still needs work. Check the status '
                                        'on the line you are reading.',
                                  'vi': 'Người mới có thể đã gửi một mục trong khi vẫn cần bổ sung mục khác. Bạn xem '
                                        'trạng thái ngay trên dòng mình đang đọc.'},
                         'how': {'en': 'The status follows what the person has sent and what the hiring team has '
                                       'checked.',
                                 'vi': 'Trạng thái thay đổi theo thông tin người mới đã gửi và phần nhóm tuyển dụng '
                                       'đã kiểm tra.'},
                         'from': 'pb_joining/static/src/js/joining_board.js:itemState',
                         'values_when': {'Not sent yet': {'en': 'Not sent yet means this part has not been sent.',
                                                          'vi': 'Chưa gửi nghĩa là người mới chưa gửi phần này.'},
                                         'Sent': {'en': 'Sent means the person has supplied this part for checking.',
                                                  'vi': 'Đã gửi nghĩa là người mới đã cung cấp phần này để kiểm '
                                                        'tra.'},
                                         'Accepted': {'en': 'Accepted means the hiring team has accepted this part.',
                                                      'vi': 'Đã được chấp nhận nghĩa là nhóm tuyển dụng đã xác nhận '
                                                            'phần này.'},
                                         'In the record': {'en': 'In the record means the person has been added as '
                                                                 'an employee and this part was accepted.',
                                                           'vi': 'Khi người mới đã được thêm làm nhân viên và mục '
                                                                 'này đã được xác nhận, màn hình cho biết thông tin '
                                                                 'đã vào hồ sơ.'},
                                         'Sent back to fix': {'en': 'Sent back to fix means the team asked for a '
                                                                    'correction. Read the note under this item to '
                                                                    'see what needs changing.',
                                                              'vi': 'Đã gửi lại để sửa nghĩa là nhóm tuyển dụng đã '
                                                                    'yêu cầu sửa. Bạn đọc ghi chú dưới mục này để '
                                                                    'biết cần sửa gì.'},
                                         'They will add it later': {'en': 'They will add it later means the person '
                                                                          'has left this part to finish later.',
                                                                    'vi': 'Người mới đã để mục này lại và sẽ bổ sung '
                                                                          'sau.'},
                                         'They do not have one yet': {'en': 'They do not have one yet means the '
                                                                            'person said they do not yet have a '
                                                                            'number requested here.',
                                                                      'vi': 'Người mới cho biết họ chưa có số được '
                                                                            'hỏi trong mục này.'}},
                         'values': {'Not sent yet': {'en': 'Not sent yet', 'vi': 'Chưa gửi'},
                                    'Sent': {'en': 'Sent', 'vi': 'Đã gửi'},
                                    'Accepted': {'en': 'Accepted', 'vi': 'Đã được chấp nhận'},
                                    'In the record': {'en': 'In the record', 'vi': 'Đã vào hồ sơ'},
                                    'Sent back to fix': {'en': 'Sent back to fix', 'vi': 'Đã gửi lại để sửa'},
                                    'They will add it later': {'en': 'They will add it later',
                                                               'vi': 'Họ sẽ bổ sung sau'},
                                    'They do not have one yet': {'en': 'They do not have one yet',
                                                                 'vi': 'Họ chưa có'}}},
                        {'key': 'person_stage',
                         'use_heading': True,
                         'column': {'en': 'Filling in', 'vi': 'Đang điền'},
                         'target': ':root .jnb .jnb-drawer-head .jnb-chip',
                         'derived': True,
                         'plain': {'en': 'The words beside the person’s name tell you how far they have got before '
                                         'starting work. Use them to tell whose turn it is to act.',
                                   'vi': 'Dòng chữ cạnh tên cho biết người mới đã làm đến đâu trước ngày vào làm. '
                                         'Bạn xem ở đây để biết đến lượt ai cần làm tiếp.'},
                         'example': {'en': 'An opens his link and starts giving his details. His card shows Filling '
                                           'in. Once he sends them for checking, the card says Ready for you to '
                                           'check.',
                                     'vi': 'An mở liên kết và bắt đầu điền thông tin. Thẻ của An hiện Đang điền. Khi '
                                           'An gửi thông tin để kiểm tra, thẻ hiện Chờ bạn kiểm tra.'},
                         'note_kind': 'know',
                         'note': {'en': 'Ready for day one means an employee record has been made. You can open that '
                                        'person in Joiners.',
                                  'vi': 'Sẵn sàng cho ngày đầu nghĩa là hồ sơ nhân viên đã được tạo. Bạn có thể mở '
                                        'thông tin của người đó ở mục nhân viên mới.'},
                         'how': {'en': 'The board reads the person’s current step each time you open their card.',
                                 'vi': 'Mỗi khi bạn mở thẻ, bảng hiện bước hiện tại của người đó.'},
                         'from': 'pb_joining/static/src/js/joining_board.js:steps',
                         'values_when': {'Invited': {'en': 'The person has a joining invitation. They can use it to '
                                                           'give the company the details it needs before they start.',
                                                     'vi': 'Người này đã có lời mời nhận việc. Họ có thể dùng lời '
                                                           'mời đó để cung cấp thông tin công ty cần trước ngày đi '
                                                           'làm.'},
                                         'Filling in': {'en': 'The person has started their form or has something to '
                                                              'fix. Open their card to see which details have '
                                                              'arrived.',
                                                        'vi': 'Người này đã bắt đầu điền biểu mẫu hoặc cần sửa thông '
                                                              'tin. Bạn mở thẻ để xem họ đã gửi những gì.'},
                                         'Ready for day one': {'en': 'The company has added this person as an '
                                                                     'employee. Open their card to reach Joiners, '
                                                                     'where the team can follow their first days.',
                                                               'vi': 'Công ty đã thêm người này làm nhân viên. Bạn '
                                                                     'có thể mở thẻ rồi sang mục theo dõi nhân viên '
                                                                     'mới để xem những ngày đầu đi làm.'},
                                         'Ready for you to check': {'en': 'The person has sent their form. Open the '
                                                                          'card and read the information under What '
                                                                          'they sent. If you look after hiring '
                                                                          'details, you can check each item there.',
                                                                    'vi': 'Người nhận việc đã gửi biểu mẫu. Bạn mở '
                                                                          'thẻ rồi đọc mục Thông tin đã gửi. Nếu phụ '
                                                                          'trách hồ sơ tuyển dụng, bạn có thể kiểm '
                                                                          'tra từng mục ở đó.'}},
                         'values': {'Invited': {'en': 'Invited', 'vi': 'Đã mời'},
                                    'Filling in': {'en': 'Filling in', 'vi': 'Đang điền'},
                                    'Ready for you to check': {'en': 'Ready for you to check',
                                                               'vi': 'Chờ bạn kiểm tra'},
                                    'Ready for day one': {'en': 'Ready for day one',
                                                          'vi': 'Sẵn sàng cho ngày đầu'}}}]}}
