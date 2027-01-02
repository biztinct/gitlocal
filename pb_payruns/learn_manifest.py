# -*- coding: utf-8 -*-
"""LEARNREV P1 — screen manifest for Payroll › Runs (the pay run board; the menu was
"Pay Run" until NAV P2).

Read by pb_learn's guide; never imported by this module. Plain data only.
Labels, help texts and choice labels come from the fields (`fields_get()`);
what is written here is purpose, how a value is filled, who reads it
(file:function, checked by the truth gate) and what changing it does — every
sentence in English and Vietnamese. "Right now" is
`pb.payruns.learn_right_now` (models/pb_payruns_learn.py).
"""

_BOARD = 'pb_payruns/static/src/xml/payruns.xml'
_BOARD_JS = 'pb_payruns/static/src/js/payruns.js'
# NAV P3b: the card's checklist sentences are built on the server (whole
# sentences for the translator), so the board's words live here too.
_BOARD_PY = 'pb_payruns/models/pb_payruns.py'

MANIFESTS = {
    'payruns': {
        'model': 'hr.payslip.run',
        'templates': [_BOARD, _BOARD_JS, _BOARD_PY],
        'purpose': {
            'en': "Every pay run on one board, from draft to done, and who each "
                  "waiting run is with.",
            'vi': "Mọi đợt lương trên một bảng, từ nháp đến hoàn tất, và mỗi đợt đang "
                  "chờ ở chỗ ai.",
        },
        'path': {'tag': 'pb_pay_hub', 'lens': 'runs'},
        'before': [
            {'screen': 'runpayroll',
             'why': {'en': "A run appears here as a draft once it is computed.",
                     'vi': "Một đợt lương xuất hiện ở đây dưới dạng nháp khi đã được "
                           "tính."}},
        ],
        'after': [
            {'screen': 'approvals',
             'why': {'en': "Approvers decide a submitted run in the one inbox.",
                     'vi': "Người phê duyệt quyết định đợt lương đã gửi trong hộp phê "
                           "duyệt duy nhất."}},
            {'screen': 'treatment',
             'why': {'en': "When a run's figures don't add up, the fix is in its "
                           "scheme's Component treatment.",
                     'vi': "Khi số liệu của một đợt lương không khớp, cách sửa nằm ở "
                           "Xử lý thành phần của chương trình lương đó."}},
        ],
        'fields': [
            {
                'key': 'stage', 'derived': True,
                'target': ':root .pbr-lh-t',
                'info': False,
                'column': {'en': "Where it is", 'vi': "Đang ở đâu"},
                'from': 'pb_payruns/models/hr_payslip_run.py:PB_STATES',
                'values': {
                    'draft': {'en': "Draft", 'vi': "Nháp"},
                    'approval_pending': {'en': "Waiting for approval",
                                         'vi': "Đang chờ phê duyệt"},
                    'done': {'en': "Done", 'vi': "Hoàn tất"},
                    'cancel': {'en': "Rejected", 'vi': "Đã từ chối"},
                },
                'how': {
                    'en': 'Look at the heading above the card. Draft is where you prepare the pay. Waiting for approval means someone has been asked to check it. Done means the run has been approved. You can look up a rejected run under Rejected pay runs when your filters include it.',
                    'vi': 'Bạn xem tiêu đề phía trên thẻ. Ở cột Nháp, bạn chuẩn bị lương. Cột Đang chờ phê duyệt gồm những đợt đã gửi cho người kiểm tra. Hoàn tất nghĩa là đợt lương đã được duyệt. Bạn có thể xem lại đợt đã từ chối trong mục đợt lương bị từ chối nếu bộ lọc có chọn những đợt này.',
                },
                'used_by': [
                    {'label': {'en': 'Home uses the stage to show where pay runs have reached.',
                               'vi': 'Trang chủ dùng trạng thái để cho biết các đợt lương đang ở bước nào.'},
                     'ref': 'pb_dashboard/models/home_data.py:_home_runs',
                     'via': 'hr.payslip.run.state'},
                    {'label': {'en': 'Pay out checks whether the run has reached Done.',
                               'vi': 'Mục Chi trả kiểm tra xem đợt lương đã hoàn tất hay chưa.'},
                     'ref': 'pb_pay_delivery/models/approval_common.py:run_is_approved',
                     'via': 'hr.payslip.run.state'},
                ],
                'if_changed': {
                    'en': 'When you send a draft for approval, follow its card to see who needs to check it. If it comes back for changes, read the reason before sending it again.',
                    'vi': 'Khi gửi bản nháp để duyệt, bạn theo dõi thẻ để biết ai cần kiểm tra. Nếu đợt lương được trả lại để sửa, hãy đọc lý do trước khi gửi lại.',
                },
                'anchor': 'pk-steps',
                # PLAINWORDS P1 — plain help (tone B, provisional; S2).
                'plain': {
                    'en': "A pay run is the job of paying one group of staff for one month. This label "
                          "tells you where that job has got to.\n\nThink of it as three stops on a "
                          "journey. At the first stop, Draft, you are still getting the pay ready. At "
                          "the second stop, Waiting for approval, you have finished and passed it to the "
                          "people who check payroll in your company, and you are waiting for them to say "
                          "yes. At the last stop, Done, they have all said yes, and the staff can now be "
                          "paid.",
                    'vi': "Một đợt lương là công việc trả lương cho một nhóm nhân viên trong một tháng. "
                          "Nhãn này cho bạn biết công việc đó đã đi đến đâu.\n\nHãy hình dung đó là ba "
                          "trạm trên một chặng đường. Ở trạm đầu tiên, Nháp, bạn vẫn đang chuẩn bị "
                          "lương. Ở trạm thứ hai, Đang chờ phê duyệt, bạn đã làm xong và chuyển cho "
                          "những người kiểm tra lương trong công ty bạn, và bạn đang chờ họ đồng ý. Ở "
                          "trạm cuối cùng, Hoàn tất, tất cả họ đã đồng ý, và giờ có thể trả lương cho "
                          "nhân viên.",
                },
                'example': {
                    'en': "You get the December pay ready on the 26th. The card says Draft. On the 27th "
                          "you press Submit for approval, and the card now says Waiting for approval. On "
                          "the 28th your finance manager says yes, and the card says Done.",
                    'vi': "Bạn chuẩn bị lương tháng 12 vào ngày 26. Thẻ ghi Nháp. Ngày 27 bạn bấm Gửi để "
                          "phê duyệt, và thẻ chuyển thành Đang chờ phê duyệt. Ngày 28 trưởng phòng tài "
                          "chính của bạn đồng ý, và thẻ ghi Hoàn tất.",
                },
                'values_when': {
                    'draft': {
                        'en': "You are still working on it. You can still change people's pay.",
                        'vi': "Bạn vẫn đang làm. Bạn vẫn có thể sửa lương của mọi người.",
                    },
                    'approval_pending': {
                        'en': "You have sent it to be checked. Nobody can change it while it is being "
                              "checked.",
                        'vi': "Bạn đã gửi đi để kiểm tra. Trong lúc đang được kiểm tra, không ai sửa được.",
                    },
                    'done': {
                        'en': "Everyone who checks payroll has said yes. The staff can be paid.",
                        'vi': "Tất cả những người kiểm tra lương đã đồng ý. Có thể trả lương cho nhân viên.",
                    },
                    'cancel': {
                        'en': "The pay run was thrown away, with all the payslips in it. You will find it in "
                              "a list below the board.",
                        'vi': "Đợt lương đã bị hủy bỏ, cùng với mọi phiếu lương trong đó. Bạn sẽ thấy nó "
                              "trong một danh sách bên dưới bảng.",
                    },
                },
                'note_kind': 'know',
                'note': {
                    'en': "You cannot change this label yourself. It changes by itself when you press "
                          "Submit for approval, or when the person checking says yes or no.",
                    'vi': "Bạn không tự đổi được nhãn này. Nó tự thay đổi khi bạn bấm Gửi để phê duyệt, "
                          "hoặc khi người kiểm tra đồng ý hay từ chối.",
                },
            },
            {
                'key': 'net', 'field': 'pb_total_net',
                'column': {'en': "Net pay", 'vi': "Thực nhận"},
                'filled_by': {
                    'en': 'Each payslip shows how much the employee is due to receive after money such as tax has been taken out. The board adds those take-home amounts from the payslips in this run, leaving out cancelled slips.',
                    'vi': 'Mỗi phiếu lương ghi số tiền nhân viên sẽ nhận sau khi trừ các khoản như thuế. Bảng cộng tiền thực nhận trên các phiếu của đợt lương này và bỏ qua phiếu đã hủy.',
                },
                'used_by': [
                    {'label': {'en': 'Home uses this amount in its pay figures.',
                               'vi': 'Trang chủ dùng số tiền này khi tổng hợp tiền lương.'},
                     'ref': 'pb_dashboard/models/home_data.py:_home_money'},
                    {'label': {'en': 'Results shows the take-home total for this run.',
                               'vi': 'Mục Kết quả hiển thị tổng tiền thực nhận của đợt lương này.'},
                     'ref': 'pb_payrun_results/models/payrun_results.py:_run_card'},
                    {'label': {'en': 'Analytics Explorer records this amount for the run.', 'vi': 'Khám phá dữ liệu ghi nhận số tiền này cho đợt lương.'},
                     'ref': 'pb_explorer/models/pb_fact_builder.py:_build_chunk'},
                    {'label': {'en': 'Insights uses this amount when it plots take-home pay.', 'vi': 'Mục Phân tích dùng số tiền này để vẽ biểu đồ tiền thực nhận.'},
                     'ref': 'pb_insights/models/pb_insights.py:_run_point'},
                ],
                'if_changed': {
                    'en': 'If the total looks wrong, open the run and compare the take-home amounts on its payslips. A change to those amounts changes the total on the card.',
                    'vi': 'Nếu số tổng có vẻ sai, bạn mở đợt lương và đối chiếu tiền thực nhận trên các phiếu. Khi tiền thực nhận thay đổi, số tổng trên thẻ cũng thay đổi.',
                },
                'anchor': 'pk-card',
                # PLAINWORDS P1 — plain help (tone B, provisional; S2).
                'plain': {
                    'en': "This is the money your staff will really receive. Some money is always taken "
                          "out of a person's pay before they get it, such as tax and insurance. What is "
                          "left is called net pay, or take-home pay.\n\nThe number on the card is the "
                          "take-home pay of everyone in this pay run, added together. It is the amount "
                          "your company's bank will pay out. The system adds it up for you. You do not "
                          "type it.",
                    'vi': "Đây là số tiền nhân viên của bạn thực sự nhận được. Lương của mỗi người luôn "
                          "bị trừ đi một số khoản trước khi đến tay họ, như thuế và bảo hiểm. Phần còn "
                          "lại gọi là lương thực nhận, hay tiền mang về nhà.\n\nCon số trên thẻ là tiền "
                          "thực nhận của mọi người trong đợt lương này, cộng lại với nhau. Đó là số tiền "
                          "ngân hàng của công ty bạn sẽ chi ra. Hệ thống tự cộng cho bạn. Bạn không phải "
                          "gõ con số này.",
                },
                'example': {
                    'en': "Three people are in the pay run. They will receive 12,000,000 ₫, 10,000,000 ₫ "
                          "and 15,000,000 ₫. Net pay on the card shows 37,000,000 ₫.",
                    'vi': "Đợt lương có ba người. Họ sẽ nhận 12.000.000 ₫, 10.000.000 ₫ và 15.000.000 ₫. "
                          "Thực nhận trên thẻ hiển thị 37.000.000 ₫.",
                },
                'note_kind': 'mistake',
                'note': {
                    'en': "You cannot fix this number here. If it looks wrong, one person's payslip is "
                          "wrong. Correct that payslip, then compute the pay run again, and this number "
                          "corrects itself.",
                    'vi': "Bạn không sửa được con số này ở đây. Nếu nó có vẻ sai, tức là phiếu lương của "
                          "một người nào đó bị sai. Hãy sửa phiếu lương đó, rồi tính lại đợt lương, và "
                          "con số này sẽ tự đúng lại.",
                },
            },
            {
                'key': 'gross', 'field': 'pb_total_gross',
                'target': '.pbr-sub',
                'column': {'en': "Gross", 'vi': "Tổng thu nhập"},
                'filled_by': {
                    'en': 'The board adds the pay marked as gross on the payslips. Gross means earnings before amounts such as tax are taken out. If those gross amounts add up to zero, the board uses basic pay plus allowances, such as a meal allowance, instead.',
                    'vi': 'Bảng cộng các khoản được ghi là tổng thu nhập trên phiếu lương. Đây là thu nhập trước khi trừ các khoản như thuế. Nếu cộng lại bằng không, bảng dùng lương cơ bản cộng với phụ cấp, chẳng hạn phụ cấp ăn trưa.',
                },
                'used_by': [
                    {'label': {'en': 'The board uses earnings before deductions to check whether the figures add up.',
                               'vi': 'Bảng dùng thu nhập trước khấu trừ để kiểm tra các số tổng có khớp nhau hay không.'},
                     'ref': 'pb_payruns/models/hr_payslip_run.py:_pb_set_balance'},
                    {'label': {'en': 'Insights uses this total when it plots earnings before deductions.', 'vi': 'Mục Phân tích dùng số tổng này để vẽ biểu đồ thu nhập trước khấu trừ.'},
                     'ref': 'pb_insights/models/pb_insights.py:_run_point'},
                ],
                'if_changed': {
                    'en': 'Open the run to check which earnings its payslips include. When those earnings change, the board adds them up again.',
                    'vi': 'Bạn mở đợt lương để xem phiếu lương đã tính những khoản thu nhập nào. Khi các khoản này thay đổi, bảng sẽ cộng lại.',
                },
                'anchor': 'pk-card',
                # PLAINWORDS P1 — plain help (tone B, provisional; S2).
                'plain': {
                    'en': "This is the pay your staff have earned before anything is taken out. It is "
                          "the wage plus any extras, such as a lunch allowance, overtime or a bonus. "
                          "This is called gross pay.\n\nIt helps to remember it like this: gross pay is "
                          "what a person earns, and net pay is what they receive after tax and insurance "
                          "have been taken out. The number on the card is everyone's gross pay added "
                          "together.",
                    'vi': "Đây là số lương nhân viên của bạn làm ra trước khi bị trừ bất cứ khoản nào. "
                          "Nó gồm lương cộng với các khoản thêm, như phụ cấp ăn trưa, tiền làm thêm giờ "
                          "hay tiền thưởng. Số này gọi là tổng thu nhập.\n\nCó một cách dễ nhớ: tổng thu "
                          "nhập là số tiền một người làm ra, còn thực nhận là số tiền họ nhận được sau "
                          "khi đã trừ thuế và bảo hiểm. Con số trên thẻ là tổng thu nhập của mọi người "
                          "cộng lại.",
                },
                'example': {
                    'en': "An earns a wage of 15,000,000 ₫ and a lunch allowance of 1,000,000 ₫. An's "
                          "gross pay is 16,000,000 ₫. If ten people each earn the same, Gross on the "
                          "card shows 160,000,000 ₫.",
                    'vi': "An có lương 15.000.000 ₫ và phụ cấp ăn trưa 1.000.000 ₫. Tổng thu nhập của An "
                          "là 16.000.000 ₫. Nếu mười người đều có số tiền như vậy, Tổng thu nhập trên "
                          "thẻ hiển thị 160.000.000 ₫.",
                },
                'note_kind': 'know',
                'note': {
                    'en': "Nothing is counted twice. If a payslip lists three allowances and then a line "
                          "with their total, the system counts only the total.",
                    'vi': "Không có khoản nào bị tính hai lần. Nếu một phiếu lương liệt kê ba khoản phụ "
                          "cấp và thêm một dòng tổng của chúng, hệ thống chỉ tính dòng tổng.",
                },
            },
            {
                'key': 'people', 'field': 'pb_employee_count',
                'target': ':root .pbr-hero .pbr-meta',
                'column': {'en': "People", 'vi': "Nhân sự"},
                'filled_by': {
                    'en': 'The board counts one for each payslip in this run and leaves out cancelled slips. If someone has two slips in the same run, both count.',
                    'vi': 'Bảng đếm từng phiếu lương trong đợt này và bỏ qua phiếu đã hủy. Nếu một người có hai phiếu trong cùng đợt, bảng tính cả hai.',
                },
                'used_by': [
                    {'label': {'en': 'Results uses this count on the card for the run.',
                               'vi': 'Mục Kết quả dùng số đếm này trên thẻ của đợt lương.'},
                     'ref': 'pb_payrun_results/models/payrun_results.py:_run_card'},
                    {'label': {'en': 'The check on the totals uses the number of slips to allow for rounding.',
                               'vi': 'Khi kiểm tra các số tổng, hệ thống dựa vào số phiếu để tính mức chênh lệch cho phép do làm tròn.'},
                     'ref': 'pb_payruns/models/hr_payslip_run.py:_pb_set_balance'},
                ],
                'if_changed': {
                    'en': 'Adding a payslip increases the count by one. Cancelling a payslip takes one off. You can open the run to see whose payslips it contains.',
                    'vi': 'Thêm một phiếu lương thì số đếm tăng một. Hủy một phiếu thì số đếm giảm một. Bạn mở đợt lương để xem có phiếu của những ai.',
                },
                'anchor': 'pk-card',
                # PLAINWORDS P1 — plain help (tone B, provisional; S2).
                'plain': {
                    'en': 'This is a count of payslips. For a run with one slip for each person, it tells you how many people the run covers. The board skips any slip that has been cancelled.',
                    'vi': 'Đây là số phiếu lương. Khi mỗi người có một phiếu, con số này cho biết đợt lương có bao nhiêu người. Bảng bỏ qua các phiếu đã hủy.',
                },
                'example': {
                    'en': "You prepare December pay for 48 staff. One of them left the company in "
                          "November, so you reject that payslip. People shows 47.",
                    'vi': "Bạn chuẩn bị lương tháng 12 cho 48 nhân viên. Một người đã nghỉ việc từ tháng "
                          "11, nên bạn từ chối phiếu lương của người đó. Nhân sự hiển thị 47.",
                },
                'note_kind': 'mistake',
                'note': {
                    'en': "This may not be everyone in your company. A pay run pays one group of staff. "
                          "If your company has two groups, for example office staff and factory staff, "
                          "each group has its own pay run and its own number.",
                    'vi': "Con số này có thể không phải là toàn bộ công ty bạn. Một đợt lương trả cho "
                          "một nhóm nhân viên. Nếu công ty bạn có hai nhóm, ví dụ nhân viên văn phòng và "
                          "công nhân nhà máy, mỗi nhóm có đợt lương riêng và con số riêng.",
                },
            },
            {
                'key': 'balance', 'field': 'pb_balance_ok',
                'labels': [{'en': 'Figures do not add up (gap {n})', 'vi': 'Số liệu không khớp (lệch {n})'}],
                'column': {'en': "Figures do not add up", 'vi': "Số liệu không khớp"},
                'filled_by': {
                    'en': 'The board compares what staff earned, less what was taken out, with what the payslips say staff will receive. It allows a small difference for rounding. If the total take-home pay is zero, it skips this check.',
                    'vi': 'Bảng lấy tổng thu nhập trừ các khoản đã khấu trừ rồi so với tổng thực nhận trên phiếu lương. Phép so sánh cho phép một mức chênh lệch nhỏ do làm tròn. Nếu tổng thực nhận bằng không, bảng bỏ qua bước kiểm tra này.',
                },
                'used_by': [
                    {'label': {'en': 'Home reads the same check when it gathers the pay figures.',
                               'vi': 'Trang chủ đọc kết quả kiểm tra này khi tổng hợp số liệu lương.'},
                     'ref': 'pb_dashboard/models/home_data.py:_home_money'},
                    {'label': {'en': 'The run’s card uses the check to show when the totals need a closer look.',
                               'vi': 'Thẻ đợt lương dùng kết quả kiểm tra để báo khi bạn cần xem lại các số tổng.'},
                     'ref': 'pb_payruns/models/pb_payruns.py:_board_cards'},
                ],
                'if_changed': {
                    'en': 'Check the amounts on the payslips before changing a pay rule. If you find that a payment was counted under the wrong heading, correct the rule and calculate the run again.',
                    'vi': 'Bạn kiểm tra các khoản trên phiếu lương trước khi sửa quy tắc tính lương. Nếu thấy một khoản được tính nhầm mục, hãy sửa quy tắc rồi tính lại đợt lương.',
                },
                'anchor': 'pk-card',
                # PLAINWORDS P1 — plain help (tone B, provisional; S2).
                'plain': {
                    'en': 'The totals on this run differ by more than the screen allows. Start with what staff earned before deductions, such as tax. Subtract everything taken out. Compare what is left with the take-home pay on the slips. The gap in the warning is the difference between those two amounts.',
                    'vi': 'Các số tổng của đợt lương lệch nhau quá mức cho phép. Bạn bắt đầu từ tổng thu nhập trước khi trừ các khoản như thuế. Trừ tất cả các khoản khấu trừ rồi so phần còn lại với tiền thực nhận trên phiếu lương. Cảnh báo ghi số chênh giữa hai khoản này.',
                },
                'example': {
                    'en': "Staff earned 100,000,000 ₫. 12,000,000 ₫ was taken out. So they should "
                          "receive 88,000,000 ₫. But the card says they receive 90,000,000 ₫. The "
                          "numbers do not agree, so the warning shows. Often the reason is one extra "
                          "payment, such as a phone allowance, that staff receive but that was not "
                          "counted in what they earned.",
                    'vi': "Nhân viên làm ra 100.000.000 ₫. Đã khấu trừ 12.000.000 ₫. Vậy họ phải nhận "
                          "88.000.000 ₫. Nhưng thẻ lại ghi họ nhận 90.000.000 ₫. Các con số không khớp, "
                          "nên cảnh báo hiện lên. Lý do thường là một khoản tiền thêm, như phụ cấp điện "
                          "thoại, mà nhân viên được nhận nhưng chưa được tính vào số họ làm ra.",
                },
                'note_kind': 'do',
                'note': {
                    'en': 'Open the run and use its payslips to trace the difference before sending the run for approval. The warning gives you the size of the gap. You still need to find which amounts account for it.',
                    'vi': 'Bạn mở đợt lương và đối chiếu các phiếu để tìm nguyên nhân trước khi gửi duyệt. Cảnh báo cho biết số tiền chênh lệch. Bạn cần tìm những khoản tạo ra số chênh đó.',
                },
            },
            {
                'key': 'unsourced', 'field': 'pb_unsourced_count',
                'labels': [{'en': '{n} payslips have no source data', 'vi': '{n} phiếu lương không có dữ liệu nguồn'}, {'en': '1 payslip has no source data', 'vi': '1 phiếu lương không có dữ liệu nguồn'}],
                'column': {'en': "payslips have no source data",
                           'vi': "phiếu lương không có dữ liệu nguồn"},
                'filled_by': {
                    'en': 'The board counts payslips whose calculation recorded where it looked for figures and found none. Cancelled slips and older slips that never recorded this information are left out.',
                    'vi': 'Bảng đếm những phiếu có ghi lại việc tìm dữ liệu để tính lương nhưng không lấy được giá trị nào. Phiếu đã hủy và phiếu cũ chưa từng ghi thông tin này không được tính.',
                },
                'used_by': [
                    {'label': {'en': 'Home reads this count when it gathers the pay figures.',
                               'vi': 'Trang chủ đọc số phiếu này khi tổng hợp số liệu lương.'},
                     'ref': 'pb_dashboard/models/home_data.py:_home_money'},
                    {'label': {'en': 'The run’s card uses the count to tell you how many slips need checking.',
                               'vi': 'Thẻ đợt lương dùng số đếm này để báo có bao nhiêu phiếu cần kiểm tra.'},
                     'ref': 'pb_payruns/models/pb_payruns.py:_board_cards'},
                ],
                'if_changed': {
                    'en': 'Check where this run gets its figures. If you use a pay file, check that it contains the missing employees for this period. After you correct the data, calculate the pay again so the board can check the new slips.',
                    'vi': 'Bạn xem đợt lương lấy số liệu từ đâu. Nếu dùng tệp lương, hãy kiểm tra tệp của kỳ này có những nhân viên đang thiếu dữ liệu hay chưa. Sau khi sửa dữ liệu, hãy tính lại lương để bảng kiểm tra các phiếu mới.',
                },
                'anchor': 'pk-card',
                # PLAINWORDS P1 — plain help (tone B, provisional; S2).
                'plain': {
                    'en': 'A payslip can show amounts even when the calculation found none of the figures it looked for. This warning tells you how many slips in the run have that problem. Check what each person should receive before sending the run for approval.',
                    'vi': 'Phiếu lương vẫn có thể hiện số tiền dù khi tính lương không tìm được giá trị nào cần lấy. Cảnh báo cho biết có bao nhiêu phiếu trong đợt gặp tình trạng này. Bạn kiểm tra từng người đáng lẽ phải nhận bao nhiêu trước khi gửi duyệt.',
                },
                'example': {
                    'en': 'The December run shows three slips with no source data. Lan opens one of them. She checks whether the December pay file includes that employee before relying on the amount shown.',
                    'vi': 'Đợt lương tháng 12 có ba phiếu không có dữ liệu nguồn. Lan mở một phiếu và kiểm tra xem tệp lương tháng 12 có tên nhân viên đó hay chưa trước khi dùng số tiền trên phiếu.',
                },
                'note_kind': 'mistake',
                'note': {
                    'en': 'Check the source for this period even if the amount on a slip looks familiar. A familiar amount alone cannot tell you whether the calculation received the employee’s figures.',
                    'vi': 'Dù số tiền trên phiếu trông quen thuộc, bạn vẫn nên kiểm tra nguồn dữ liệu của kỳ này. Chỉ nhìn số tiền thì chưa biết phép tính đã lấy được số liệu của nhân viên hay chưa.',
                },
            },
            {
                'key': 'waiting_on_you', 'derived': True,
                'target': '.who.me > b',
                'column': {'en': "Waiting on you", 'vi': "Đang chờ bạn"},
                'from': 'pb_payruns/models/hr_payslip_run.py:_pb_runs_awaiting',
                'how': {
                    'en': 'The run has reached a step where you can make a decision. The board also shows this label when you are the person currently covering that step for a colleague.',
                    'vi': 'Đợt lương đã đến bước bạn có thể đưa ra quyết định. Bảng cũng hiện nhãn này khi bạn đang thay một đồng nghiệp phụ trách bước đó.',
                },
                'if_changed': {
                    'en': 'Open the run to check the pay before you decide. After your decision, look at the card again to see where the run is and who, if anyone, needs to check it next.',
                    'vi': 'Bạn mở đợt lương và kiểm tra các khoản trước khi quyết định. Sau đó, xem lại thẻ để biết đợt lương đang ở bước nào và còn ai cần kiểm tra tiếp hay không.',
                },
                'anchor': 'pk-route',
                # PLAINWORDS P1 — plain help (tone B, provisional; S2).
                'plain': {
                    'en': "This means it is your turn. The pay run cannot go any further until you look "
                          "at it and say yes or no.\n\nYou see it when your company has made you one of "
                          "the people who check payroll, and the pay run has reached you. You also see "
                          "it if you are covering for a colleague who is away.",
                    'vi': "Nghĩa là đến lượt bạn. Đợt lương không đi tiếp được cho đến khi bạn xem và "
                          "đồng ý hay từ chối.\n\nBạn thấy dòng này khi công ty đã giao bạn là một trong "
                          "những người kiểm tra lương, và đợt lương đã đến tay bạn. Bạn cũng thấy nó nếu "
                          "bạn đang làm thay cho một đồng nghiệp vắng mặt.",
                },
                'example': {
                    'en': "You are the finance manager, and you are the last person to check payroll. "
                          "The HR lead says yes to the December pay run. Now its card shows Waiting on "
                          "you. You open it, look at the totals, and say yes, or send it back with a "
                          "note saying what to fix.",
                    'vi': "Bạn là trưởng phòng tài chính, và là người kiểm tra lương cuối cùng. Trưởng "
                          "nhóm nhân sự đồng ý với đợt lương tháng 12. Giờ thẻ của nó ghi Đang chờ bạn. "
                          "Bạn mở ra, xem các con số tổng, rồi đồng ý, hoặc gửi trả lại kèm một ghi chú "
                          "nói cần sửa gì.",
                },
                'note_kind': 'know',
                'note': {
                    'en': "You do not decide on this board. Open Approvals to say yes or no. After that "
                          "the pay run moves on by itself.",
                    'vi': "Bạn không quyết định trên bảng này. Hãy mở Phê duyệt để đồng ý hay từ chối. "
                          "Sau đó đợt lương tự đi tiếp.",
                },
            },
        ],
        'actions': [
            {'label': {'en': "Submit for approval", 'vi': "Gửi để phê duyệt"},
             'method': 'hr.payslip.run.action_approval_submit',
             'effect': {'en': "Sends the draft run along its approval route, with its "
                              "figures frozen as they are now.",
                        'vi': "Gửi đợt lương nháp đi theo lộ trình phê duyệt, với số "
                              "liệu được giữ nguyên như hiện tại."},
             'writes': True},
            {'label': {'en': "Reject run", 'vi': "Từ chối đợt lương"},
             'method': 'hr.payslip.run.action_payslip_run_cancel',
             'effect': {'en': "Rejects the run for good, with the reason you give. It "
                              "is kept under the board.",
                        'vi': "Từ chối hẳn đợt lương, kèm lý do bạn đưa ra. Nó được giữ "
                              "lại bên dưới bảng."},
             'writes': True},
            {'label': {'en': "Pay & Deliver", 'vi': "Chi trả & gửi phiếu"},
             'method': 'hr.payslip.run.action_pb_pay_deliver',
             'effect': {'en': "Opens the bank file, payment and payslip sending steps "
                              "for an approved run.",
                        'vi': "Mở các bước tệp ngân hàng, thanh toán và gửi phiếu lương "
                              "cho một đợt lương đã được phê duyệt."},
             'writes': False},
        ],
        'right_now': 'pb.payruns.learn_right_now',
        'station': 'payruns',
        'tasks': ['sc_payslips'],
        'terms': ['payrun', 'draft', 'approvalRoute', 'sentBack', 'reconcile', 'needsYou'],
    },
}


# A single open run, reached from its card on the Runs board.
MANIFESTS['payrun_detail'] = {'model': None,
 'templates': ['pb_payruns/static/src/xml/payrun_screen.xml',
               'pb_payruns/static/src/js/payrun_screen.js',
               'pb_payruns/models/pb_payruns.py'],
 'path': {'tag': 'pb_pay_hub', 'lens': 'runs'},
 'purpose': {'en': 'Check who is being paid in this run, how much they are due and what still needs doing before '
                   'their payslips are sent.',
             'vi': 'Bạn xem ai được trả lương trong đợt này, họ được nhận bao nhiêu và còn phải làm gì trước khi '
                   'gửi phiếu lương.'},
 'fields': [{'key': 'money',
             'column': {'en': 'Take-home pay this run', 'vi': 'Lương thực nhận trong đợt lương này'},
             'derived': True,
             'target': ':root .pb-prs .pb-prs-money .eyebrow',
             'from': 'pb_payruns/models/pb_payruns.py:get_run_screen',
             'plain': {'en': 'This is how much the people in this pay run are due to receive between them. Their '
                             'payslips have already taken off amounts such as tax and the employee’s own '
                             'insurance.',
                       'vi': 'Đây là tổng số tiền những người trong đợt lương này được nhận. Trên từng phiếu '
                             'lương, thuế và những khoản nhân viên tự đóng, như bảo hiểm, đã được trừ.'},
             'example': {'en': 'Lan is due 12,000,000 ₫ and An is due 10,000,000 ₫. If these are the only two '
                               'payslips, the total is 22,000,000 ₫.',
                         'vi': 'Lan được nhận 12.000.000 ₫, An được nhận 10.000.000 ₫. Nếu đợt lương chỉ có hai '
                               'phiếu này thì tổng thực nhận là 22.000.000 ₫.'},
             'note_kind': 'know',
             'note': {'en': 'You can see this figure before anyone has been paid. Look at Pay above it to see '
                            'whether payment has been recorded.',
                      'vi': 'Bạn có thể thấy số tiền này trước khi có ai được trả lương. Hãy xem bước Chi trả ở '
                            'phía trên để biết việc thanh toán đã được ghi nhận chưa.'},
             'how': {'en': 'The page adds the pay figures on the payslips in this run. Cancelled payslips leave '
                           'the total.',
                     'vi': 'Trang này cộng số tiền trên các phiếu lương trong đợt. Phiếu đã hủy không được tính '
                           'vào tổng.'},
             'if_changed': {'en': 'When you work out the payslips again, the amounts on this page can change.',
                            'vi': 'Khi bạn tính lại các phiếu lương, số tiền trên trang này có thể thay đổi.'}},
            {'key': 'net',
             'column': {'en': 'Take-home', 'vi': 'Thực nhận'},
             'derived': True,
             'target': ':root .pb-prs .pb-prs-money .lg:nth-child(1) .k',
             'from': 'pb_payruns/models/pb_payruns.py:get_run_screen',
             'plain': {'en': 'This part of the company’s cost is the money staff actually receive. The amount is '
                             'the total take-home pay on the payslips that count in this run.',
                       'vi': 'Trong tổng chi phí công ty bỏ ra, đây là phần nhân viên thực nhận. Số tiền bằng tổng '
                             'thực nhận trên các phiếu lương được tính trong đợt này.'},
             'example': {'en': 'Lan earns 15,000,000 ₫ before anything is taken out. If 2,000,000 ₫ is taken out, '
                               'her share of Take-home is 13,000,000 ₫.',
                         'vi': 'Lan được hưởng 15.000.000 ₫ trước khi trừ các khoản. Nếu bị trừ 2.000.000 ₫ thì '
                               'phần thực nhận của Lan là 13.000.000 ₫.'},
             'note_kind': 'know',
             'note': {'en': 'The percentage here compares take-home pay with the whole cost to the company, '
                            'including what the company pays on top.',
                      'vi': 'Tỷ lệ ở đây so sánh lương thực nhận với toàn bộ chi phí của công ty, kể cả phần công '
                            'ty đóng thêm.'},
             'how': {'en': 'The page adds the pay figures on the payslips in this run. Cancelled payslips leave '
                           'the total.',
                     'vi': 'Trang này cộng số tiền trên các phiếu lương trong đợt. Phiếu đã hủy không được tính '
                           'vào tổng.'},
             'if_changed': {'en': 'When you work out the payslips again, the amounts on this page can change.',
                            'vi': 'Khi bạn tính lại các phiếu lương, số tiền trên trang này có thể thay đổi.'}},
            {'key': 'ded',
             'column': {'en': 'Deductions', 'vi': 'Khấu trừ'},
             'derived': True,
             'target': ':root .pb-prs .pb-prs-money .lg:nth-child(2) .k',
             'from': 'pb_payruns/models/pb_payruns.py:get_run_screen',
             'plain': {'en': 'Deductions are amounts taken out of what staff earn, such as tax or the employee’s '
                             'own insurance. This figure adds up those amounts across the run.',
                       'vi': 'Khoản khấu trừ là tiền trừ vào lương của nhân viên, chẳng hạn tiền thuế hoặc phần '
                             'bảo hiểm nhân viên tự đóng. Ô này cộng các khoản đó của cả đợt lương.'},
             'example': {'en': 'Lan has 1,200,000 ₫ taken out for tax and 800,000 ₫ for insurance. Her payslip '
                               'adds 2,000,000 ₫ to this figure.',
                         'vi': 'Lan bị trừ 1.200.000 ₫ tiền thuế và 800.000 ₫ tiền bảo hiểm. Phiếu lương của Lan '
                               'góp 2.000.000 ₫ vào tổng ở đây.'},
             'note_kind': 'know',
             'note': {'en': 'For the part the company pays from its own money, look at Company contributions.',
                      'vi': 'Muốn xem phần công ty đóng bằng tiền của mình, bạn xem mục khoản đóng góp của công '
                            'ty.'},
             'how': {'en': 'The page adds the pay figures on the payslips in this run. Cancelled payslips leave '
                           'the total.',
                     'vi': 'Trang này cộng số tiền trên các phiếu lương trong đợt. Phiếu đã hủy không được tính '
                           'vào tổng.'},
             'if_changed': {'en': 'When you work out the payslips again, the amounts on this page can change.',
                            'vi': 'Khi bạn tính lại các phiếu lương, số tiền trên trang này có thể thay đổi.'}},
            {'key': 'employer',
             'column': {'en': 'Company contributions', 'vi': 'Phần công ty đóng'},
             'derived': True,
             'target': ':root .pb-prs .pb-prs-money .lg:nth-child(3) .k',
             'from': 'pb_payruns/models/pb_payruns.py:get_run_screen',
             'plain': {'en': 'This is money the company pays on top of staff earnings, such as its own share of '
                             'insurance. It adds to the company’s cost.',
                       'vi': 'Đây là khoản công ty phải trả thêm ngoài tiền nhân viên được hưởng, chẳng hạn phần '
                             'bảo hiểm do công ty đóng. Khoản này làm tăng chi phí của công ty.'},
             'example': {'en': 'Lan earns 15,000,000 ₫ before tax and insurance. If the company pays another '
                               '3,000,000 ₫ for its share of insurance, that 3,000,000 ₫ appears here.',
                         'vi': 'Lan được hưởng 15.000.000 ₫ trước thuế và bảo hiểm. Nếu công ty đóng thêm '
                               '3.000.000 ₫ cho phần bảo hiểm của mình, số tiền hiện ở mục này là 3.000.000 ₫.'},
             'note_kind': 'know',
             'note': {'en': 'The employee’s own share comes out of their pay. Find that share under Deductions.',
                      'vi': 'Phần bảo hiểm nhân viên tự đóng được trừ vào lương. Bạn xem phần đó ở mục khấu trừ.'},
             'how': {'en': 'The page adds the pay figures on the payslips in this run. Cancelled payslips leave '
                           'the total.',
                     'vi': 'Trang này cộng số tiền trên các phiếu lương trong đợt. Phiếu đã hủy không được tính '
                           'vào tổng.'},
             'if_changed': {'en': 'When you work out the payslips again, the amounts on this page can change.',
                            'vi': 'Khi bạn tính lại các phiếu lương, số tiền trên trang này có thể thay đổi.'}},
            {'key': 'cost',
             'column': {'en': 'Total cost', 'vi': 'Tổng chi phí'},
             'derived': True,
             'target': ':root .pb-prs .pb-prs-money .lg.total .k',
             'from': 'pb_payruns/models/pb_payruns.py:get_run_screen',
             'plain': {'en': 'This is what the company spends on the run. Start with what staff earn before '
                             'anything is taken out. Add the company’s own contributions, such as its share of '
                             'insurance.',
                       'vi': 'Đây là tổng chi phí của công ty cho đợt lương. Bạn lấy tiền nhân viên được hưởng '
                             'trước khi trừ các khoản, rồi cộng phần công ty đóng thêm, chẳng hạn phần bảo hiểm do '
                             'công ty đóng.'},
             'example': {'en': 'Staff earn 30,000,000 ₫ before tax and insurance. The company pays another '
                               '6,000,000 ₫ for its own contributions. Total cost is 36,000,000 ₫.',
                         'vi': 'Nhân viên được hưởng tổng cộng 30.000.000 ₫ trước thuế và bảo hiểm. Công ty đóng '
                               'thêm 6.000.000 ₫ cho phần của mình. Tổng chi phí là 36.000.000 ₫.'},
             'note_kind': 'know',
             'note': {'en': 'Tax taken out of staff pay is already part of their earnings. Adding it again would '
                            'count the same money twice.',
                      'vi': 'Tiền thuế trừ vào lương đã nằm trong số tiền nhân viên được hưởng ban đầu. Nếu cộng '
                            'thêm tiền thuế một lần nữa, bạn sẽ tính trùng.'},
             'how': {'en': 'The page adds the pay figures on the payslips in this run. Cancelled payslips leave '
                           'the total.',
                     'vi': 'Trang này cộng số tiền trên các phiếu lương trong đợt. Phiếu đã hủy không được tính '
                           'vào tổng.'},
             'if_changed': {'en': 'When you work out the payslips again, the amounts on this page can change.',
                            'vi': 'Khi bạn tính lại các phiếu lương, số tiền trên trang này có thể thay đổi.'}},
            {'key': 'stage_1',
             'column': {'en': 'Prepare', 'vi': 'Chuẩn bị'},
             'derived': True,
             'target': ':root .pb-prs .pb-prs-journey li:nth-child(1) > b',
             'from': 'pb_payruns/models/pb_payruns.py:_screen_journey',
             'plain': {'en': 'See whether this run has payslips yet. A payslip is one person’s statement of what '
                             'they earn and what comes out of their pay.',
                       'vi': 'Bạn xem đợt này đã có phiếu lương chưa. Phiếu lương ghi số tiền một người được hưởng '
                             'và các khoản trừ vào lương của họ.'},
             'example': {'en': 'If you start a run for Lan and An and make a payslip for each, Prepare shows two '
                               'payslips made.',
                         'vi': 'Nếu bạn tạo đợt lương cho Lan và An rồi lập một phiếu cho mỗi người, bước Chuẩn bị '
                               'cho biết đã lập hai phiếu.'},
             'note_kind': 'know',
             'note': {'en': 'Making payslips gives you figures to check. It does not pay anyone.',
                      'vi': 'Lập phiếu lương giúp bạn có số liệu để kiểm tra. Tiền chưa được chuyển cho nhân '
                            'viên.'},
             'how': {'en': 'This line follows the current pay run. Read the short message under the step for its '
                           'progress.',
                     'vi': 'Dòng này lấy thông tin từ đợt lương đang mở. Bạn đọc lời nhắn dưới tên bước để biết '
                           'tiến độ.'}},
            {'key': 'stage_2',
             'column': {'en': 'Check', 'vi': 'Kiểm tra'},
             'derived': True,
             'target': ':root .pb-prs .pb-prs-journey li:nth-child(2) > b',
             'from': 'pb_payruns/models/pb_payruns.py:_screen_journey',
             'plain': {'en': 'Look here to see whether the figures need attention before someone agrees to the '
                             'pay. Read the checklist below for the reason.',
                       'vi': 'Bạn xem ở đây để biết số liệu nào cần kiểm tra trước khi người có trách nhiệm đồng ý '
                             'với đợt lương. Danh sách kiểm tra bên dưới sẽ cho biết lý do.'},
             'example': {'en': 'A payslip has no pay lines yet. Check can show a problem. The checklist tells you '
                               'that the payslip still needs to be worked out.',
                         'vi': 'Một phiếu lương chưa có dòng tiền nào. Bước Kiểm tra có thể báo vấn đề. Danh sách '
                               'bên dưới cho biết phiếu đó vẫn cần được tính.'},
             'note_kind': 'know',
             'note': {'en': 'A note and a problem mean different things. Open the checklist and read the words '
                            'beside the mark.',
                      'vi': 'Lưu ý và vấn đề cần sửa có ý nghĩa khác nhau. Bạn xem lời giải thích bên cạnh dấu báo '
                            'trong danh sách kiểm tra.'},
             'how': {'en': 'This line follows the current pay run. Read the short message under the step for its '
                           'progress.',
                     'vi': 'Dòng này lấy thông tin từ đợt lương đang mở. Bạn đọc lời nhắn dưới tên bước để biết '
                           'tiến độ.'}},
            {'key': 'stage_3',
             'column': {'en': 'Approve', 'vi': 'Phê duyệt'},
             'derived': True,
             'target': ':root .pb-prs .pb-prs-journey li:nth-child(3) > b',
             'from': 'pb_payruns/models/pb_payruns.py:_screen_journey',
             'plain': {'en': 'This tells you where the run stands with the people who must agree to the pay. A '
                             'draft can still say that it has not been sent.',
                       'vi': 'Bước này cho biết đợt lương đã đến đâu trong quá trình xin ý kiến những người phải '
                             'đồng ý với việc trả lương. Nếu đợt lương còn là bản nháp, bạn có thể thấy thông báo '
                             'chưa gửi.'},
             'example': {'en': 'Lan sends the run for two people to check in order. While it waits for the first '
                               'person, this step can show who has it and that it is at step one of two.',
                         'vi': 'Lan gửi đợt lương để hai người lần lượt xét duyệt. Trong lúc chờ người đầu tiên, '
                               'bước này có thể hiện tên người đang giữ yêu cầu và cho biết đây là bước một trong '
                               'hai.'},
             'note_kind': 'know',
             'note': {'en': 'Once this step says Approved, read Pay to see whether payment has also been recorded.',
                      'vi': 'Khi bước này hiện Đã phê duyệt, bạn xem tiếp bước Chi trả để biết việc trả tiền đã '
                            'được ghi nhận chưa.'},
             'how': {'en': 'This line follows the current pay run. Read the short message under the step for its '
                           'progress.',
                     'vi': 'Dòng này lấy thông tin từ đợt lương đang mở. Bạn đọc lời nhắn dưới tên bước để biết '
                           'tiến độ.'}},
            {'key': 'stage_4',
             'column': {'en': 'Pay', 'vi': 'Chi trả'},
             'derived': True,
             'target': ':root .pb-prs .pb-prs-journey li:nth-child(4) > b',
             'from': 'pb_payruns/models/pb_payruns.py:_screen_journey',
             'plain': {'en': 'This shows what has been recorded about paying the people in this run. After '
                             'approval, it can tell you whether the bank file has been made or the run has been '
                             'marked as paid.',
                       'vi': 'Bước này cho biết việc trả lương cho nhân viên đã được ghi nhận đến đâu. Sau khi đợt '
                             'lương được duyệt, bạn có thể xem đã tạo tệp gửi ngân hàng chưa và đã đánh dấu trả '
                             'tiền chưa.'},
             'example': {'en': 'Lan makes the bank file on 28 December. Until payment is recorded, this step can '
                               'still say the file is made and the run has not been paid.',
                         'vi': 'Lan tạo tệp ngân hàng ngày 28/12. Trước khi việc thanh toán được ghi nhận, bước '
                               'này vẫn có thể báo đã tạo tệp nhưng chưa trả tiền.'},
             'note_kind': 'know',
             'note': {'en': 'Making a bank file prepares the instructions for the bank. Record payment after the '
                            'bank confirms it.',
                      'vi': 'Tạo tệp ngân hàng là chuẩn bị thông tin chuyển tiền. Bạn ghi nhận đã trả tiền sau khi '
                            'ngân hàng xác nhận.'},
             'how': {'en': 'This line follows the current pay run. Read the short message under the step for its '
                           'progress.',
                     'vi': 'Dòng này lấy thông tin từ đợt lương đang mở. Bạn đọc lời nhắn dưới tên bước để biết '
                           'tiến độ.'}},
            {'key': 'stage_5',
             'column': {'en': 'Send payslips', 'vi': 'Gửi phiếu lương'},
             'derived': True,
             'target': ':root .pb-prs .pb-prs-journey li:nth-child(5) > b',
             'from': 'pb_payruns/models/pb_payruns.py:_screen_journey',
             'plain': {'en': 'This shows whether staff have been sent their payslips. The payslip tells each '
                             'person what they earned, what came out and what they take home.',
                       'vi': 'Bước này cho biết phiếu lương đã được gửi cho nhân viên chưa. Trên phiếu, mỗi người '
                             'thấy tiền mình được hưởng, các khoản bị trừ và số thực nhận.'},
             'example': {'en': 'The run is paid and the payslips have not gone out. Pay can say Paid while Send '
                               'payslips still says Not sent yet.',
                         'vi': 'Đợt lương đã trả tiền nhưng chưa gửi phiếu. Bước Chi trả có thể hiện đã trả trong '
                               'khi bước Gửi phiếu lương vẫn hiện chưa gửi.'},
             'note_kind': 'know',
             'note': {'en': 'Read the line beneath the step for the number of people recorded as sent once '
                            'delivery is complete.',
                      'vi': 'Sau khi gửi xong, bạn xem dòng dưới tên bước để biết số người được ghi nhận là đã gửi '
                            'phiếu.'},
             'how': {'en': 'This line follows the current pay run. Read the short message under the step for its '
                           'progress.',
                     'vi': 'Dòng này lấy thông tin từ đợt lương đang mở. Bạn đọc lời nhắn dưới tên bước để biết '
                           'tiến độ.'}},
            {'key': 'status',
             'column': {'en': 'Draft', 'vi': 'Nháp'},
             'derived': True,
             'target': ':root .pb-prs .pb-prs-chips .pill',
             'from': 'pb_payruns/models/pb_payruns.py:_screen_status',
             'plain': {'en': 'Look here to see whether people can still work on the figures, whether the run is '
                             'waiting for someone to agree to it, or whether a decision has already been made.',
                       'vi': 'Bạn xem ở đây để biết đợt lương còn đang được chuẩn bị, đang chờ người xét duyệt hay '
                             'đã có quyết định.'},
             'example': {'en': 'An sends a draft for someone to check. While it is waiting for their decision, the '
                               'words at the top change to Waiting for approval.',
                         'vi': 'An gửi bản nháp để người có trách nhiệm kiểm tra. Trong lúc chờ quyết định, dòng '
                               'chữ phía trên đổi thành Chờ phê duyệt.'},
             'note_kind': 'know',
             'note': {'en': 'Approved means the pay was agreed to. Check the Pay step to see whether the money has '
                            'been recorded as paid.',
                      'vi': 'Đã phê duyệt nghĩa là đợt lương đã được đồng ý. Bạn xem bước Chi trả để biết việc '
                            'thanh toán đã được ghi nhận chưa.'},
             'use_heading': True,
             'how': {'en': 'The page reads the run’s progress and, on a draft, checks whether someone sent it back '
                           'with a note.',
                     'vi': 'Màn hình đọc trạng thái của đợt lương. Nếu là bản nháp, màn hình còn kiểm tra xem có '
                           'ghi chú trả về để sửa hay không.'}},
            {'key': 'kind',
             'column': {'en': 'Top-up', 'vi': 'Bổ sung'},
             'derived': True,
             'target': ':root .pb-prs .pb-prs-chips .chip[class*="kind-"]',
             'from': 'pb_payruns/models/pb_payruns.py:_screen_kind_chip',
             'plain': {'en': 'This label tells you when a pay run is outside the normal run for the month. A '
                             'top-up adds a separate run on top of the normal month. An extra run is for the '
                             'people picked for it.',
                       'vi': 'Nhãn này cho biết đây là đợt lương ngoài đợt thường lệ của tháng. Đợt bổ sung được '
                             'lập thêm bên cạnh đợt thường lệ. Đợt riêng dành cho những người được chọn vào đợt '
                             'đó.'},
             'example': {'en': 'Lan and An are picked for an extra run. Their pay on this run stays separate from '
                               'the regular run.',
                         'vi': 'Lan và An được chọn vào một đợt riêng. Tiền của hai người trong đợt này được giữ '
                               'riêng với đợt lương thường lệ.'},
             'note_kind': 'know',
             'note': {'en': 'A regular run has no extra label here. A top-up is compared only with another top-up. '
                            'An extra run has no comparison.',
                      'vi': 'Đợt thường lệ không có nhãn riêng ở đây. Đợt bổ sung chỉ được so với đợt bổ sung '
                            'khác. Đợt riêng không có số so sánh.'},
             'use_heading': True,
             'how': {'en': 'This label comes from the kind of run selected for this record.',
                     'vi': 'Nhãn này lấy từ loại đợt lương đã chọn cho hồ sơ này.'}},
            {'key': 'dates',
             'column': {'en': 'Work dates %(dates)s', 'vi': 'Ngày làm việc %(dates)s'},
             'derived': True,
             'anchor': 'run-work-dates',
             'from': 'pb_payruns/models/pb_payruns.py:_screen_work_dates',
             'plain': {'en': 'These are the first and last days of work covered by the run. Use them to check '
                             'which period you are preparing.',
                       'vi': 'Đây là ngày làm việc đầu tiên và cuối cùng được tính trong đợt lương. Bạn xem hai '
                             'ngày này để kiểm tra mình đang làm lương cho kỳ nào.'},
             'example': {'en': 'If the dates are 16 December to 15 January, this run covers work on both sides of '
                               'New Year.',
                         'vi': 'Nếu ngày làm việc là từ 16/12 đến 15/1, đợt lương này bao gồm cả những ngày trước '
                               'và sau Tết Dương lịch.'},
             'note_kind': 'know',
             'note': {'en': 'Read the dates even if the run has a month in its name. The name and the actual work '
                            'dates can disagree.',
                      'vi': 'Ngay cả khi tên đợt lương có ghi tháng, bạn vẫn nên xem ngày làm việc. Tháng trong '
                            'tên và kỳ làm việc thực tế có thể khác nhau.'},
             'use_heading': True,
             'target': ':root .pb-prs [data-coach="run-work-dates"]',
             'how': {'en': 'The run’s start date comes first, followed by its end date.',
                     'vi': 'Màn hình lấy ngày bắt đầu của đợt lương trước rồi đến ngày kết thúc.'},
             'if_changed': {'en': 'If you correct the work dates on the run, the dates printed here change too.',
                            'vi': 'Nếu bạn sửa kỳ làm việc của đợt lương, ngày hiện ở đây cũng đổi theo.'}},
            {'key': 'people',
             'column': {'en': '1 person', 'vi': '1 người'},
             'derived': True,
             'target': ':root .pb-prs .pb-prs-chips > .chip:nth-last-child(2)',
             'from': 'pb_payruns/models/pb_payruns.py:get_run_screen',
             'plain': {'en': 'Use this count to check how many payslips the run includes. The screen says people. '
                             'It counts one for each payslip that has not been cancelled.',
                       'vi': 'Bạn xem con số này để biết đợt lương có bao nhiêu phiếu. Màn hình ghi số người nhưng '
                             'mỗi phiếu lương chưa hủy được tính là một.'},
             'example': {'en': 'There is one payslip for Lan and one for An. The count is two. If An’s payslip is '
                               'cancelled, the count falls to one.',
                         'vi': 'Lan có một phiếu lương và An có một phiếu. Số đếm là hai. Nếu phiếu của An bị hủy, '
                               'số đếm còn một.'},
             'note_kind': 'know',
             'note': {'en': 'If one person has two payslips still in the run, both count here.',
                      'vi': 'Nếu một người có hai phiếu lương chưa hủy trong cùng đợt thì cả hai phiếu đều được '
                            'tính.'},
             'use_heading': True,
             'how': {'en': 'Each payslip still in the run adds one. A cancelled payslip contributes zero.',
                     'vi': 'Mỗi phiếu lương còn hiệu lực trong đợt được tính một lần. Phiếu đã hủy không được '
                           'tính.'},
             'if_changed': {'en': 'When a payslip is added or cancelled, check the count again.',
                            'vi': 'Khi có phiếu lương mới hoặc có phiếu bị hủy, bạn xem lại số đếm.'}},
            {'key': 'currency',
             'column': {'en': 'Paid in %(name)s (%(symbol)s)', 'vi': 'Trả bằng %(name)s (%(symbol)s)'},
             'derived': True,
             'target': ':root .pb-prs .pb-prs-chips > .chip:last-child',
             'from': 'pb_payruns/models/pb_payruns.py:get_run_screen',
             'plain': {'en': 'This names the currency used for the money on this run. Read it before comparing the '
                             'figures with a different run.',
                       'vi': 'Đây là đơn vị tiền tệ dùng để ghi các số tiền của đợt lương. Bạn xem đơn vị này '
                             'trước khi so sánh với đợt khác.'},
             'example': {'en': 'A run in Vietnamese đồng shows ₫ beside its money figures. A take-home total of '
                               '15,000,000 on that run means 15,000,000 ₫.',
                         'vi': 'Đợt lương bằng đồng Việt Nam hiện ký hiệu ₫ cạnh các số tiền. Tổng thực nhận '
                               '15.000.000 trên đợt đó nghĩa là 15.000.000 ₫.'},
             'note_kind': 'know',
             'note': {'en': 'Paid in names a currency. Look at Pay to find out whether payment has been recorded.',
                      'vi': 'Dòng này cho biết loại tiền dùng để trả lương. Muốn biết đã ghi nhận trả tiền chưa, '
                            'bạn xem bước Chi trả.'},
             'use_heading': True,
             'how': {'en': 'The page uses the currency on the run. If the run has none, it uses the company’s '
                           'currency.',
                     'vi': 'Trang này dùng loại tiền của đợt lương. Nếu đợt lương chưa có loại tiền, trang dùng '
                           'loại tiền của công ty.'}},
            {'key': 'downloads',
             'column': {'en': 'Downloads', 'vi': 'Tải xuống'},
             'derived': True,
             'target': ':root .pb-prs .pb-prs-actions .pb-prs-dd:has(.pb-prs-menu-btn:not([aria-label])) > button',
             'from': 'pb_payruns/models/pb_payruns.py:_screen_actions',
             'plain': {'en': 'Open this menu to see which copies of this run you can get. Depending on the run, it '
                             'can offer an Excel workbook, a payroll report or payslips in a PDF file.',
                       'vi': 'Bạn mở danh sách này để xem có thể lấy những bản nào của đợt lương. Tùy đợt, bạn có '
                             'thể thấy sổ Excel, báo cáo lương hoặc các phiếu lương trong tệp PDF.'},
             'example': {'en': 'Lan wants to check the payslips before sending a draft for approval. If Payslips '
                               'as PDF is offered, she can open a copy for checking.',
                         'vi': 'Lan muốn kiểm tra phiếu lương trước khi gửi duyệt bản nháp. Nếu thấy mục tải phiếu '
                               'dạng PDF, Lan có thể mở bản đó để kiểm tra.'},
             'note_kind': 'know',
             'note': {'en': 'Opening the menu does not send payslips to staff. Pick the file or report you need '
                            'from the list.',
                      'vi': 'Mở danh sách này chưa gửi phiếu lương cho nhân viên. Bạn chọn loại tệp hoặc báo cáo '
                            'mình cần.'},
             'info': False,
             'how': {'en': 'The menu checks whether the run has payslips, whether any have pay lines and which '
                           'downloads are available on this site.',
                     'vi': 'Danh sách này phụ thuộc vào việc đợt lương đã có phiếu chưa, phiếu đã có các dòng tiền '
                           'chưa và trang có những chức năng tải xuống nào.'}},
            {'key': 'more',
             'column': {'en': 'More', 'vi': 'Thêm'},
             'derived': True,
             'target': ':root .pb-prs .pb-prs-actions .pb-prs-menu-btn[aria-label]',
             'from': 'pb_payruns/models/pb_payruns.py:_screen_actions',
             'plain': {'en': 'Open More to see what else you can do with this run. The choices depend on its '
                             'progress and on what you are allowed to do.',
                       'vi': 'Bạn mở Thêm để xem các việc khác có thể làm với đợt lương này. Các lựa chọn tùy theo '
                             'đợt lương đã đến bước nào và bạn được phép làm gì.'},
             'example': {'en': 'You fixed an amount for Lan and the run is still a draft. If Recalculate everyone '
                               'appears here, it lets you ask for the pay on the payslips to be worked out again.',
                         'vi': 'Bạn vừa sửa một khoản tiền của Lan và đợt lương vẫn là bản nháp. Nếu thấy mục tính '
                               'lại cho mọi người, bạn có thể yêu cầu tính lại tiền trên các phiếu lương.'},
             'note_kind': 'know',
             'note': {'en': 'Read the choice before you press it. Some choices open another view of the figures. '
                            'Others can change the run.',
                      'vi': 'Bạn đọc kỹ tên lựa chọn trước khi bấm. Có mục mở thêm thông tin để xem, cũng có mục '
                            'làm thay đổi đợt lương.'},
             'info': False,
             'how': {'en': 'The run’s progress, your access and the tools installed on this site decide which '
                           'choices are offered.',
                     'vi': 'Các lựa chọn tùy theo tiến độ đợt lương, quyền của bạn và các chức năng đang dùng trên '
                           'trang.'}},
            {'key': 'submit',
             'column': {'en': 'Send for approval', 'vi': 'Gửi phê duyệt'},
             'derived': True,
             'target': ':root .pb-prs [data-coach="run-primary-submit"], .pb-prs '
                       '[data-coach="run-primary-resubmit"]',
             'from': 'pb_payruns/models/pb_payruns.py:_screen_primary',
             'plain': {'en': 'Use this when the draft is ready for the people who check the pay. The first press '
                             'opens a question so you can read what will happen before you send it.',
                       'vi': 'Bạn dùng nút này khi bản nháp đã sẵn sàng cho người xét duyệt kiểm tra. Lần bấm đầu '
                             'mở hộp xác nhận để bạn đọc điều sẽ xảy ra trước khi gửi.'},
             'example': {'en': 'Lan sees that An must check the run first. She reads the confirmation and sends '
                               'it. The run then waits for the required decision.',
                         'vi': 'Lan thấy An là người kiểm tra đầu tiên. Lan đọc nội dung xác nhận rồi gửi. Đợt '
                               'lương sẽ chờ quyết định cần thiết.'},
             'note_kind': 'know',
             'note': {'en': 'If the screen says that no one needs to sign off, confirming can approve the run '
                            'straight away. Read that message before sending.',
                      'vi': 'Nếu màn hình báo không cần người ký duyệt, khi bạn xác nhận gửi thì đợt lương có thể '
                            'được duyệt ngay. Hãy đọc lời nhắn trước khi gửi.'},
             'info': False,
             'how': {'en': 'A draft with payslips can offer this button to someone allowed to send it. The '
                           'confirmation uses the checks and the order of the people asked to decide.',
                     'vi': 'Với bản nháp đã có phiếu lương, người được phép gửi có thể thấy nút này. Nội dung xác '
                           'nhận dựa vào kết quả kiểm tra và thứ tự người cần xét duyệt.'},
             'if_changed': {'en': 'Confirming sends the run for a decision or approves it immediately when no step '
                                  'applies. Closing the question leaves the draft where it was.',
                            'vi': 'Khi xác nhận, bạn gửi đợt lương để xét duyệt. Nếu không có bước nào áp dụng, '
                                  'đợt lương có thể được duyệt ngay. Nếu đóng hộp xác nhận, đợt lương vẫn là bản '
                                  'nháp.'}},
            {'key': 'check_data',
             'column': {'en': "Every payslip has this period's data",
                        'vi': 'Mọi phiếu lương đều có dữ liệu kỳ này'},
             'derived': True,
             'target': ':root .pb-prs [data-coach="run-check-data"] .grow > b',
             'from': 'pb_payruns/models/pb_payruns.py:_screen_checks',
             'plain': {'en': 'This check looks for payslips worked out by a formula with no pay figures brought in '
                             'for this period. A formula is a rule for working out pay. Without figures to use, it '
                             'can use the standard amounts set up for the group.',
                       'vi': 'Mục này tìm các phiếu tính theo công thức nhưng chưa lấy được số liệu lương của kỳ '
                             'này. Công thức là quy tắc tính lương. Khi thiếu số liệu, công thức có thể dùng các '
                             'mức có sẵn của nhóm.'},
             'example': {'en': 'Lan usually earns a changing allowance. If her payslip used only the standard '
                               'amounts, open the people shown by the warning and check her pay data.',
                         'vi': 'Lan thường có khoản phụ cấp thay đổi. Nếu phiếu chỉ dùng các mức có sẵn, bạn mở '
                               'danh sách người trong cảnh báo và kiểm tra số liệu lương của Lan.'},
             'note_kind': 'know',
             'note': {'en': 'This check relies on the payslip having recorded where its figures came from. An '
                            'older payslip without that record can pass this check.',
                      'vi': 'Việc kiểm tra cần thông tin đã lưu về nguồn số liệu của phiếu lương. Phiếu cũ chưa '
                            'lưu thông tin đó vẫn có thể qua mục kiểm tra này.'},
             'use_heading': True,
             'how': {'en': 'The check counts payslips that record a formula calculation with no pay figures '
                           'brought in. Cancelled payslips are left out.',
                     'vi': 'Mục này đếm phiếu có ghi nhận đã tính theo công thức mà không lấy được số liệu lương '
                           'nào. Phiếu đã hủy không được tính.'}},
            {'key': 'check_balance',
             'column': {'en': 'The figures add up', 'vi': 'Số liệu khớp'},
             'derived': True,
             'target': ':root .pb-prs [data-coach="run-check-balance"] .grow > b',
             'from': 'pb_payruns/models/pb_payruns.py:_screen_checks',
             'plain': {'en': 'This compares what staff earn before anything is taken out with the amounts taken '
                             'out and what they take home. A difference above the allowed margin brings up a '
                             'warning.',
                       'vi': 'Mục này đối chiếu thu nhập ban đầu với các khoản bị trừ và tiền thực nhận. Nếu chênh '
                             'lệch vượt mức cho phép, màn hình sẽ báo.'},
             'example': {'en': 'Staff earn 15,000,000 ₫ before anything is taken out. If 2,000,000 ₫ is taken out, '
                               'you would expect take-home pay of 13,000,000 ₫.',
                         'vi': 'Nhân viên được hưởng 15.000.000 ₫ trước khi trừ các khoản. Nếu bị trừ 2.000.000 ₫ '
                               'thì số tiền thực nhận dự kiến là 13.000.000 ₫.'},
             'note_kind': 'know',
             'note': {'en': 'The company’s own insurance is an extra cost to the company. Leave it out when '
                            'comparing earnings with take-home pay.',
                      'vi': 'Phần bảo hiểm công ty đóng là chi phí thêm của công ty. Khi đối chiếu thu nhập ban '
                            'đầu với lương thực nhận, bạn không cộng phần này vào.'},
             'use_heading': True,
             'how': {'en': 'The check allows the larger of two amounts. One is 1% of earnings before anything is '
                           'taken out. The other is one unit of the run’s currency for each payslip counted, with '
                           'a minimum of one unit. If there is no take-home figure to compare, this check passes.',
                     'vi': 'Mục kiểm tra cho phép chênh lệch đến mức lớn hơn trong hai mức sau. Mức thứ nhất là 1% '
                           'tổng thu nhập trước khi trừ các khoản. Mức thứ hai là một đơn vị tiền của đợt lương '
                           'cho mỗi phiếu được tính, tối thiểu một đơn vị. Nếu không có số thực nhận để so sánh '
                           'thì mục này vẫn báo đạt.'}},
            {'key': 'check_calculated',
             'column': {'en': 'The payslip is calculated', 'vi': 'Phiếu lương đã được tính'},
             'derived': True,
             'target': ':root .pb-prs [data-coach="run-check-calculated"] .grow > b',
             'from': 'pb_payruns/models/pb_payruns.py:_screen_checks',
             'plain': {'en': 'This tells you whether each payslip still in the run has any pay lines. A pay line '
                             'is one amount on a payslip, such as wages or tax.',
                       'vi': 'Mục này kiểm tra mỗi phiếu lương chưa hủy trong đợt đã có dòng tiền nào chưa. Mỗi '
                             'dòng là một khoản trên phiếu, chẳng hạn tiền lương hoặc tiền thuế.'},
             'example': {'en': 'An has a payslip in the run but it has no pay lines yet. This check can flag An '
                               'even though his name is already in the list.',
                         'vi': 'An đã có phiếu lương trong đợt nhưng trên phiếu chưa có dòng tiền nào. Mục kiểm '
                               'tra này vẫn có thể báo phiếu của An dù đã thấy tên An trong danh sách.'},
             'note_kind': 'know',
             'note': {'en': 'A slip with a pay line passes this particular check. You still need to read the '
                            'amount to see whether it is right.',
                      'vi': 'Chỉ cần đã có một dòng tiền, phiếu lương có thể qua mục kiểm tra này. Bạn vẫn cần xem '
                            'số tiền trên phiếu có đúng không.'},
             'use_heading': True,
             'how': {'en': 'The screen looks for any payslip still in this run with no pay lines. It skips '
                           'cancelled payslips.',
                     'vi': 'Màn hình tìm các phiếu còn trong đợt nhưng chưa có dòng tiền nào. Phiếu đã hủy được bỏ '
                           'qua.'}},
            {'key': 'check_route',
             'column': {'en': 'Who signs it off is not settled', 'vi': 'Chưa xác định người ký duyệt'},
             'derived': True,
             'target': ':root .pb-prs [data-coach="run-check-route"] .grow > b',
             'from': 'pb_payruns/models/pb_payruns.py:_screen_checks',
             'plain': {'en': 'This line tells you whether the system can tell who must agree to this pay run. Read '
                             'the sentence beneath it. It can name the steps, explain why a decision is missing or '
                             'say that nobody needs to approve the run.',
                       'vi': 'Dòng này cho biết hệ thống đã xác định được ai phải đồng ý với đợt lương chưa. Bạn '
                             'đọc lời giải thích bên dưới để biết các bước duyệt, lý do chưa xác định được hoặc vì '
                             'sao đợt lương không cần người duyệt.'},
             'example': {'en': 'Lan needs to send January’s pay for checking. If this line says who signs it off '
                               'is not settled, she reads the reason before sending. If Set who signs it off is '
                               'offered, it opens the place to review the setup.',
                         'vi': 'Lan cần gửi lương tháng 1 để kiểm tra. Nếu thấy chưa xác định người ký duyệt, Lan '
                               'đọc lý do trước khi gửi. Nếu có nút thiết lập người ký duyệt, Lan có thể bấm để '
                               'xem lại cài đặt.'},
             'note_kind': 'know',
             'note': {'en': 'A message that nobody needs to sign is different from a problem finding the right '
                            'person. When no step applies, sending can approve the run immediately.',
                      'vi': 'Thông báo không cần người ký khác với thông báo chưa tìm được người ký. Khi không có '
                            'bước duyệt nào áp dụng, đợt lương có thể được duyệt ngay khi gửi.'},
             'use_heading': True,
             'how': {'en': 'For a draft, the system checks which people and steps would apply if the run were sent '
                           'now.',
                     'vi': 'Với bản nháp, hệ thống xác định sẽ cần những người nào xét duyệt và theo những bước '
                           'nào nếu gửi ngay lúc này.'}},
            {'key': 'scheme',
             'column': {'en': 'Payroll scheme', 'vi': 'Chế độ lương'},
             'derived': True,
             'target': ':root .pb-prs .pb-prs-chips .chip-t',
             'from': 'pb_payruns/models/pb_payruns.py:get_run_screen',
             'plain': {'en': 'This is the name of the group of people paid by the same set of rules. The screen '
                             'calls those rules a payroll scheme. Check the name before you check the figures.',
                       'vi': 'Đây là tên nhóm nhân viên được trả theo cùng một bộ quy tắc. Trên màn hình, bộ quy '
                             'tắc đó được gọi là phương án lương. Bạn xem tên nhóm trước khi kiểm tra số tiền.'},
             'example': {'en': 'Lan and An are paid under the same monthly rules. When you open their group’s run, '
                               'its name appears beside the work dates.',
                         'vi': 'Lan và An được trả lương tháng theo cùng quy tắc. Khi mở đợt lương của nhóm này, '
                               'bạn thấy tên nhóm cạnh ngày làm việc.'},
             'note_kind': 'know',
             'note': {'en': 'The name is shown when this run has a named set of pay rules attached to it. Some '
                            'runs have no name in this spot.',
                      'vi': 'Tên chỉ hiện khi đợt lương có gắn một phương án lương có tên. Có đợt lương không hiện '
                            'tên nhóm tại đây.'},
             'use_heading': True,
             'how': {'en': 'The name is taken from the set of pay rules attached to the run.',
                     'vi': 'Tên này lấy từ phương án lương được gắn với đợt đang mở.'}},
            {'key': 'attendance',
             'column': {'en': 'Attendance week of %s not closed', 'vi': 'Tuần chấm công %s chưa khóa'},
             'derived': True,
             'target': ':root .pb-prs [data-coach="run-check-close_week"] .grow > b',
             'from': 'pb_payruns/models/pb_payruns.py:_screen_checks',
             'plain': {'en': 'The attendance records for this week can still change. Closing a week locks its '
                             'attendance. Read the date to see which week the pay run is asking you to check.',
                       'vi': 'Dữ liệu chấm công của tuần này vẫn có thể thay đổi. Khi chốt tuần, dữ liệu chấm công '
                             'của tuần đó được khóa. Bạn xem ngày ghi trên dòng này để biết cần kiểm tra tuần '
                             'nào.'},
             'example': {'en': 'You have checked December pay, but the week beginning 7 December is still open. If '
                               'the link to Close appears, use it to review that week.',
                         'vi': 'Bạn đã kiểm tra lương tháng 12 nhưng tuần bắt đầu ngày 7/12 vẫn chưa chốt. Nếu có '
                               'nút mở phần chốt công, bạn bấm vào đó để xem lại tuần này.'},
             'note_kind': 'know',
             'note': {'en': 'This is a reminder. The open week alone does not prevent you from sending the run for '
                            'approval.',
                      'vi': 'Đây là lời nhắc. Riêng việc tuần chưa chốt không ngăn bạn gửi duyệt đợt lương.'},
             'use_heading': True,
             'how': {'en': 'The date comes from an attendance week that still shows as open for this run. More '
                           'than one week can appear.',
                     'vi': 'Ngày trên dòng này lấy từ một tuần công chưa chốt liên quan đến đợt lương. Có thể có '
                           'nhiều tuần như vậy.'}},
            {'key': 'usual_answers',
             'column': {'en': 'Open Contracts › To check', 'vi': 'Mở Hợp đồng › Cần kiểm tra'},
             'derived': True,
             'target': ':root .pb-prs [data-coach="run-check-fillin"] .grow > b',
             'from': 'pb_payruns/models/pb_payruns.py:_screen_checks',
             'plain': {'en': 'Some contract answers were filled in automatically and still need a person to check '
                             'them. This line tells you how many people in the run have one of those answers.',
                       'vi': 'Một số thông tin trên hợp đồng đã được điền tự động và vẫn cần người kiểm tra. Dòng '
                             'này cho biết trong đợt lương có bao nhiêu người còn thông tin như vậy.'},
             'example': {'en': 'A standard insurance answer was used on An’s contract. Open Contracts and check '
                               'whether that answer applies to An.',
                         'vi': 'Hợp đồng của An được điền sẵn một lựa chọn về bảo hiểm. Bạn mở Hợp đồng và kiểm '
                               'tra xem lựa chọn đó có đúng với An không.'},
             'note_kind': 'know',
             'note': {'en': 'One person can have more than one answer to check. The count is of people. You can '
                            'still send the run for approval.',
                      'vi': 'Một người có thể có nhiều thông tin cần kiểm tra. Con số ở đây đếm theo người. Bạn '
                            'vẫn có thể gửi duyệt đợt lương.'},
             'use_heading': True,
             'how': {'en': 'The run counts people with a contract answer that was filled in automatically and has '
                           'no recorded check yet.',
                     'vi': 'Đợt lương đếm những người có thông tin hợp đồng được điền tự động mà chưa được ghi '
                           'nhận đã kiểm tra.'}},
            {'key': 'route',
             'column': {'en': 'Who signs it off', 'vi': 'Ai ký duyệt'},
             'derived': True,
             'target': ':root .pb-prs .pb-prs-route h2',
             'from': 'pb_payruns/models/pb_payruns.py:_screen_route',
             'plain': {'en': 'Look here to see who must agree to the pay and in what order. On a draft, the screen '
                             'works out who would be asked if you sent the run now.',
                       'vi': 'Bạn xem ở đây để biết ai phải đồng ý với đợt lương và theo thứ tự nào. Với bản nháp, '
                             'màn hình xác định những người sẽ được hỏi nếu bạn gửi ngay lúc này.'},
             'example': {'en': 'A draft shows Lan first and An second. That tells you the order before you send '
                               'it. Lan has not received a request just because her name appears here.',
                         'vi': 'Bản nháp hiện Lan trước, An sau. Đó là thứ tự xét duyệt nếu bạn gửi. Tên Lan xuất '
                               'hiện ở đây chưa có nghĩa là Lan đã nhận yêu cầu.'},
             'note_kind': 'know',
             'note': {'en': 'If the screen says that no step applies, read the message before sending. It can mean '
                            'the run will be approved straight away.',
                      'vi': 'Nếu màn hình báo không áp dụng bước duyệt nào, bạn đọc kỹ lời nhắn trước khi gửi. Đợt '
                            'lương có thể được duyệt ngay.'},
             'how': {'en': 'For a draft the page previews the steps. While a decision is pending it shows the '
                           'steps on the actual request.',
                     'vi': 'Khi còn là bản nháp, trang cho xem trước các bước. Khi đang chờ quyết định, trang hiện '
                           'các bước của yêu cầu đã gửi.'}},
            {'key': 'roster',
             'column': {'en': 'People on this run', 'vi': 'Những người trong đợt lương này'},
             'derived': True,
             'target': ':root .pb-prs .pb-prs-people > .card-h h2',
             'from': 'pb_payruns/models/pb_payruns.py:_screen_people',
             'plain': {'en': 'Use this list to check one person’s pay in this run. Press a row to see the amounts '
                             'on that payslip beside the list.',
                       'vi': 'Bạn dùng danh sách này để kiểm tra lương của từng người trong đợt. Bấm vào một dòng '
                             'để xem các khoản trên phiếu lương ngay cạnh danh sách.'},
             'example': {'en': 'Lan asks about her January pay. Search for Lan, then press her row to see the '
                               'earnings and the amounts taken out.',
                         'vi': 'Lan muốn hỏi về lương tháng 1. Bạn tìm Lan rồi bấm vào dòng của Lan để xem tiền '
                               'được hưởng và các khoản bị trừ.'},
             'note_kind': 'know',
             'note': {'en': 'The team and search choices narrow the list. They do not remove anyone from the pay '
                            'run.',
                      'vi': 'Chọn nhóm hay nhập từ tìm kiếm chỉ thu hẹp danh sách đang xem. Thao tác đó không loại '
                            'ai khỏi đợt lương.'},
             'how': {'en': 'Each row belongs to a payslip. Opening a row opens that payslip’s details.',
                     'vi': 'Mỗi dòng ứng với một phiếu lương. Khi mở dòng nào, bạn xem chi tiết phiếu đó.'}},
            {'key': 'flagged',
             'column': {'en': 'Needs a look', 'vi': 'Cần xem lại'},
             'derived': True,
             'target': ':root .pb-prs .pb-prs-people .seg > button:nth-child(2)',
             'from': 'pb_payruns/static/src/js/payrun_screen.js:filteredRows',
             'plain': {'en': 'Press here to see payslips marked for checking. A payslip can appear here because it '
                             'has no data for the period or has not had its pay worked out.',
                       'vi': 'Bạn bấm vào đây để xem những phiếu lương được đánh dấu cần kiểm tra. Có thể phiếu '
                             'thiếu dữ liệu của kỳ hoặc chưa được tính lương.'},
             'example': {'en': 'An’s payslip has no pay lines. Choose Needs a look and open his row to check what '
                               'is missing.',
                         'vi': 'Phiếu của An chưa có dòng tiền nào. Bạn chọn Cần xem lại rồi mở dòng của An để '
                               'kiểm tra còn thiếu gì.'},
             'note_kind': 'know',
             'note': {'en': 'A change compared with last month has a separate view when a comparison is available. '
                            'It does not by itself put the payslip in this list.',
                      'vi': 'Nếu có số liệu để so sánh, những thay đổi so với tháng trước có danh sách riêng. Chỉ '
                            'riêng việc tiền lương thay đổi chưa làm phiếu xuất hiện ở mục này.'},
             'info': False,
             'how': {'en': 'The list keeps rows with a warning, then applies any team and search choices you have '
                           'made.',
                     'vi': 'Danh sách lấy các dòng có cảnh báo rồi lọc tiếp theo nhóm và từ tìm kiếm bạn đã chọn.'},
             'if_changed': {'en': 'Choose Everyone to include rows without warnings again. Other filters can still '
                                  'limit the list.',
                            'vi': 'Bạn chọn Mọi người để xem lại các dòng không có cảnh báo. Các bộ lọc khác vẫn '
                                  'có thể giới hạn danh sách.'}},
            {'key': 'shown',
             'column': {'en': 'Take-home shown:', 'vi': 'Thực nhận đang hiện:'},
             'derived': True,
             'target': ':root .pb-prs .pb-prs-people .tfoot > span.num',
             'from': 'pb_payruns/static/src/js/payrun_screen.js:shownNet',
             'plain': {'en': 'This adds up the take-home pay for the people who match your current team, search '
                             'and other filters. Take-home is what a person receives after tax and other amounts '
                             'have been taken out.',
                       'vi': 'Đây là tổng thực nhận của những người khớp với nhóm, từ tìm kiếm và các bộ lọc bạn '
                             'đang dùng. Thực nhận là số tiền còn lại sau khi trừ thuế và các khoản khác.'},
             'example': {'en': 'Three payslips match your search. Their take-home amounts are 10,000,000 ₫, '
                               '12,000,000 ₫ and 13,000,000 ₫. The total here is 35,000,000 ₫.',
                         'vi': 'Ba phiếu khớp với tìm kiếm, có số thực nhận lần lượt là 10.000.000 ₫, 12.000.000 ₫ '
                               'và 13.000.000 ₫. Tổng ở đây là 35.000.000 ₫.'},
             'note_kind': 'know',
             'note': {'en': 'The total includes all matching rows, even when you need Show more to see the last of '
                            'them.',
                      'vi': 'Tổng này tính mọi dòng khớp với bộ lọc, kể cả những dòng phải bấm xem thêm mới thấy.'},
             'how': {'en': 'The list adds the take-home amounts after it applies the team, search and status '
                           'filters, before it limits how many rows to display.',
                     'vi': 'Danh sách cộng lương thực nhận sau khi lọc theo nhóm, từ tìm kiếm và trạng thái, trước '
                           'khi giới hạn số dòng hiện ra.'},
             'if_changed': {'en': 'Changing the team or clearing the search can change this subtotal while the '
                                  'total for the whole run stays the same.',
                            'vi': 'Khi đổi nhóm hoặc xóa từ tìm kiếm, tổng đang xem có thể thay đổi dù tổng của cả '
                                  'đợt vẫn giữ nguyên.'}},
            {'key': 'make',
             'column': {'en': 'Make payslips', 'vi': 'Tạo phiếu lương'},
             'target': ':root .pb-prs [data-coach="run-primary-make"], .pb-prs .pb-prs-empty button.primary',
             'derived': True,
             'from': 'pb_payruns/models/pb_payruns.py:_screen_primary',
             'plain': {'en': 'Start here when the run has no payslips. A payslip is the record of one person’s '
                             'earnings and the money taken out. This button opens the next screen for making those '
                             'records.',
                       'vi': 'Bạn bắt đầu ở đây khi đợt lương chưa có phiếu. Phiếu lương là bản ghi thu nhập và '
                             'các khoản trừ của một người. Nút này mở màn hình lập phiếu.'},
             'example': {'en': 'The January run is empty. You open Make payslips to start preparing January’s pay '
                               'for the people in that run.',
                         'vi': 'Đợt lương tháng 1 chưa có phiếu. Bạn bấm Tạo phiếu lương để bắt đầu chuẩn bị lương '
                               'tháng 1 cho những người thuộc đợt này.'},
             'note_kind': 'know',
             'note': {'en': 'After making the payslips you can check the amounts. Making them does not send them '
                            'to employees.',
                      'vi': 'Sau khi lập phiếu, bạn có thể kiểm tra số tiền. Phiếu chưa được gửi cho nhân viên.'},
             'info': False,
             'how': {'en': 'On an empty draft, the run looks for the screen that can make payslips and checks '
                           'whether you may change the run.',
                     'vi': 'Với bản nháp chưa có phiếu lương, hệ thống kiểm tra xem có chức năng lập phiếu không '
                           'và bạn có quyền sửa đợt lương không.'}},
            {'key': 'delivery',
             'column': {'en': 'Pay and deliver', 'vi': 'Thanh toán và gửi'},
             'target': ':root .pb-prs .pb-prs-card:has(.deliver) > .card-h h2',
             'derived': True,
             'from': 'pb_payruns/models/pb_payruns.py:_screen_delivery_steps',
             'plain': {'en': 'After a run is approved, this section shows the work left to get staff paid, give '
                             'them their payslips and record the pay in the company’s accounts. Read the steps '
                             'from left to right.',
                       'vi': 'Sau khi đợt lương được duyệt, mục này cho biết những việc còn lại để trả tiền, gửi '
                             'phiếu cho nhân viên và ghi tiền lương vào sổ kế toán. Bạn đọc các bước từ trái sang '
                             'phải.'},
             'example': {'en': 'The bank file has been made and payment is still waiting for the bank to confirm. '
                               'The next step is Mark as paid. Payslips can still be waiting to go out.',
                         'vi': 'Đã tạo tệp ngân hàng và đang chờ ngân hàng xác nhận thanh toán. Bước tiếp theo là '
                               'Đánh dấu đã chi trả. Phiếu lương có thể vẫn đang chờ gửi.'},
             'note_kind': 'know',
             'note': {'en': 'Making the bank file and recording payment are separate steps. Use the bank’s '
                            'confirmation when you record that people have been paid.',
                      'vi': 'Tạo tệp ngân hàng và ghi nhận đã trả tiền là hai bước riêng. Bạn dựa vào xác nhận của '
                            'ngân hàng khi ghi nhận nhân viên đã được trả lương.'},
             'how': {'en': 'The run checks its approval, bank file, payment, payslip delivery and accounting '
                           'records. It marks the first unfinished step as next.',
                     'vi': 'Trang kiểm tra tình trạng phê duyệt, tệp ngân hàng, thanh toán, gửi phiếu lương và ghi '
                           'sổ. Bước đầu tiên chưa xong được đánh dấu là bước kế tiếp.'}},
            {'key': 'open_payslip',
             'column': {'en': 'Open full payslip', 'vi': 'Mở toàn bộ phiếu lương'},
             'target': ':root .pb-prs-panel .panel-f .primary',
             'derived': True,
             'from': 'pb_payruns/static/src/js/payrun_screen.js:openSlip',
             'plain': {'en': 'Open the payslip whose figures you are reading in this side panel. You leave the '
                             'short view and see that person’s full payslip.',
                       'vi': 'Bạn mở phiếu lương có số liệu đang xem trong bảng bên. Màn hình chuyển từ phần tóm '
                             'tắt sang phiếu lương đầy đủ của người đó.'},
             'example': {'en': 'Lan has a payslip on the January run. Open her row and then press Open full '
                               'payslip to see her January payslip.',
                         'vi': 'Lan có một phiếu lương trong đợt tháng 1. Bạn mở dòng của Lan rồi bấm Mở toàn bộ '
                               'phiếu lương để xem phiếu tháng 1 của Lan.'},
             'note_kind': 'know',
             'note': {'en': 'This opens the existing payslip. It does not make a new copy or send it to the '
                            'person.',
                      'vi': 'Nút này mở phiếu hiện có. Thao tác mở không tạo phiếu mới hay gửi phiếu cho nhân '
                            'viên.'},
             'info': False,
             'how': {'en': 'The button opens the payslip belonging to the row you selected.',
                     'vi': 'Nút này mở đúng phiếu lương của dòng bạn đã chọn.'}},
            {'key': 'panel_net',
             'column': {'en': 'Take-home', 'vi': 'Thực nhận'},
             'target': ':root .pb-prs-panel .netbox > span',
             'derived': True,
             'from': 'pb_payruns/models/pb_payruns.py:_screen_people',
             'plain': {'en': 'This is what the person in the open panel is due to receive on this payslip, after '
                             'amounts such as tax and insurance have been taken out.',
                       'vi': 'Đây là số tiền người đang xem được nhận theo phiếu lương này, sau khi đã trừ những '
                             'khoản như thuế và bảo hiểm.'},
             'example': {'en': 'Lan earns 15,000,000 ₫ before anything is taken out. Her payslip takes out '
                               '2,000,000 ₫. Her take-home pay in the panel is 13,000,000 ₫.',
                         'vi': 'Lan được hưởng 15.000.000 ₫ trước khi trừ các khoản. Phiếu lương trừ 2.000.000 ₫. '
                               'Bảng bên hiện số thực nhận của Lan là 13.000.000 ₫.'},
             'note_kind': 'know',
             'note': {'en': 'The figure belongs to this person’s payslip. The large take-home figure on the main '
                            'page covers the whole run.',
                      'vi': 'Số tiền trong bảng bên thuộc phiếu lương của người này. Số thực nhận lớn ở trang '
                            'chính là tổng của cả đợt.'},
             'how': {'en': 'This amount comes from the take-home lines counted for this payslip.',
                     'vi': 'Số tiền này lấy từ các dòng lương thực nhận được tính cho phiếu đang xem.'}},
            {'key': 'trace',
             'column': {'en': 'Trace', 'vi': 'Truy nguồn'},
             'target': ':root .pb-prs-panel .panel-f button.outline',
             'derived': True,
             'from': 'pb_payruns/static/src/js/payrun_screen.js:traceFromPanel',
             'plain': {'en': 'Use Trace when you want to look for the source of a figure. It closes this person’s '
                             'side panel and opens Where the numbers come from for the run.',
                       'vi': 'Bạn dùng Truy nguồn khi muốn tìm số tiền được lấy từ đâu. Bảng bên của người này sẽ '
                             'đóng và mục Số liệu lấy từ đâu của đợt lương sẽ mở ra.'},
             'example': {'en': 'An asks where his allowance came from. Open Trace to look for the figure in the '
                               'run’s sources.',
                         'vi': 'An hỏi tiền phụ cấp của mình lấy từ đâu. Bạn bấm Truy nguồn để tìm số tiền đó '
                               'trong các nguồn dữ liệu của đợt lương.'},
             'note_kind': 'know',
             'note': {'en': 'The button is offered when the run has a way to open its sources. You may need to '
                            'find the person or item again on the next screen.',
                      'vi': 'Nút chỉ xuất hiện khi đợt lương cho phép mở nguồn số liệu. Bạn có thể cần tìm lại tên '
                            'người hoặc khoản lương trên màn hình tiếp theo.'},
             'info': False,
             'how': {'en': 'The side panel uses the same source view offered under More on this run.',
                     'vi': 'Bảng bên mở cùng màn hình nguồn số liệu mà bạn có thể mở từ mục Thêm của đợt lương.'}}]}
