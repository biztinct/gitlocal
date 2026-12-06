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

_RECOMPUTE = {
    'en': "Read-only. It changes when the payslips change: recompute the run "
          "after fixing the scheme.",
    'vi': "Chỉ xem. Nó thay đổi khi phiếu lương thay đổi: hãy tính lại đợt lương "
          "sau khi sửa chương trình lương.",
}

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
                    'en': "A run is a draft once it is computed, waits for approval "
                          "once it is submitted, and is done when the last approver "
                          "signs it off. A rejected run leaves the board and is listed "
                          "under it.",
                    'vi': "Một đợt lương là bản nháp khi đã được tính, chờ phê duyệt khi "
                          "đã được gửi, và hoàn tất khi người phê duyệt cuối cùng đồng ý. "
                          "Đợt bị từ chối rời khỏi bảng và được liệt kê bên dưới.",
                },
                'used_by': [
                    {'label': {'en': "Where this month's payroll is, on Home",
                               'vi': "Kỳ lương tháng này đang ở đâu, trên Trang chủ"},
                     'ref': 'pb_dashboard/models/home_data.py:_home_runs',
                     'via': 'hr.payslip.run.state'},
                    {'label': {'en': "Whether a run may be paid",
                               'vi': "Một đợt lương có được chi trả hay không"},
                     'ref': 'pb_pay_delivery/models/approval_common.py:run_is_approved',
                     'via': 'hr.payslip.run.state'},
                ],
                'if_changed': {
                    'en': "Moves with Submit for approval, the approvers' decisions and "
                          "Reject run, never by editing the run.",
                    'vi': "Thay đổi khi bấm Gửi để phê duyệt, khi người phê duyệt quyết "
                          "định và khi Từ chối đợt lương, không bao giờ bằng cách sửa "
                          "đợt lương.",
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
                    'en': "Added up from the payslips' net pay lines, by pay role, "
                          "every time a payslip changes.",
                    'vi': "Được cộng từ các dòng lương thực nhận của phiếu lương, theo "
                          "vai trò trong lương, mỗi khi một phiếu lương thay đổi.",
                },
                'used_by': [
                    {'label': {'en': "The figures on Home",
                               'vi': "Các số liệu trên Trang chủ"},
                     'ref': 'pb_dashboard/models/home_data.py:_home_money'},
                    {'label': {'en': "Payroll › Results",
                               'vi': "Lương › Kết quả"},
                     'ref': 'pb_payrun_results/models/payrun_results.py:_run_card'},
                    {'label': {'en': "Analytics Explorer", 'vi': "Khám phá dữ liệu"},
                     'ref': 'pb_explorer/models/pb_fact_builder.py:_build_chunk'},
                    {'label': {'en': "Insights", 'vi': "Phân tích"},
                     'ref': 'pb_insights/models/pb_insights.py:_run_point'},
                ],
                'if_changed': _RECOMPUTE,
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
                    'en': "Added up from the payslips' lines that add to net pay, "
                          "counting a total once and not its parts.",
                    'vi': "Được cộng từ các dòng cộng vào thực nhận của phiếu lương, "
                          "tính một khoản tổng một lần chứ không tính các phần của nó.",
                },
                'used_by': [
                    {'label': {'en': "The \"Figures do not add up\" check",
                               'vi': "Kiểm tra \"Số liệu không khớp\""},
                     'ref': 'pb_payruns/models/hr_payslip_run.py:_pb_set_balance'},
                    {'label': {'en': "Insights", 'vi': "Phân tích"},
                     'ref': 'pb_insights/models/pb_insights.py:_run_point'},
                ],
                'if_changed': _RECOMPUTE,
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
                    'en': "The number of payslips in the run that are not rejected.",
                    'vi': "Số phiếu lương trong đợt không bị từ chối.",
                },
                'used_by': [
                    {'label': {'en': "Payroll › Results",
                               'vi': "Lương › Kết quả"},
                     'ref': 'pb_payrun_results/models/payrun_results.py:_run_card'},
                    {'label': {'en': "The rounding allowance of the balance check",
                               'vi': "Mức dung sai làm tròn của kiểm tra số liệu"},
                     'ref': 'pb_payruns/models/hr_payslip_run.py:_pb_set_balance'},
                ],
                'if_changed': _RECOMPUTE,
                'anchor': 'pk-card',
                # PLAINWORDS P1 — plain help (tone B, provisional; S2).
                'plain': {
                    'en': "The number of people who are being paid in this pay run. Each person has one "
                          "payslip, which is the page that shows their pay. The system counts the "
                          "payslips.",
                    'vi': "Số người được trả lương trong đợt lương này. Mỗi người có một phiếu lương, là "
                          "trang ghi lương của họ. Hệ thống đếm các phiếu lương.",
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
                    'en': "Checked every time the totals are added up: gross minus "
                          "deductions minus net pay should come to nothing, allowing "
                          "for rounding.",
                    'vi': "Được kiểm tra mỗi lần cộng tổng: tổng thu nhập trừ khấu trừ "
                          "trừ thực nhận phải bằng không, có tính đến làm tròn.",
                },
                'used_by': [
                    {'label': {'en': "The figures on Home",
                               'vi': "Các số liệu trên Trang chủ"},
                     'ref': 'pb_dashboard/models/home_data.py:_home_money'},
                    {'label': {'en': "The run's card on this board",
                               'vi': "Thẻ của đợt lương trên bảng này"},
                     'ref': 'pb_payruns/models/pb_payruns.py:get_board_data'},
                ],
                'if_changed': {
                    'en': "Read-only. Put the components counted under the wrong heading "
                          "right in Mapping › Component treatment, then recompute the run.",
                    'vi': "Chỉ xem. Hãy sửa các thành phần bị tính sai mục ở Ánh xạ › Xử "
                          "lý thành phần, rồi tính lại đợt lương.",
                },
                'anchor': 'pk-card',
                # PLAINWORDS P1 — plain help (tone B, provisional; S2).
                'plain': {
                    'en': "This is a warning. It tells you the three totals on this pay run do not agree "
                          "with each other, so something has been set up wrongly.\n\nHere is the rule "
                          "the system checks. Take what staff earned (gross pay). Take away what was "
                          "taken out (tax, insurance and so on). What is left should be exactly what "
                          "they receive (net pay). If the sum does not work, you see this "
                          "warning.\n\nNobody's money is missing. It means one kind of payment has been "
                          "put in the wrong group when the totals were added up.",
                    'vi': "Đây là một cảnh báo. Nó cho bạn biết ba con số tổng của đợt lương này không "
                          "khớp với nhau, nên có chỗ nào đó đã được thiết lập sai.\n\nĐây là quy tắc hệ "
                          "thống kiểm tra. Lấy số nhân viên làm ra (tổng thu nhập). Trừ đi các khoản đã "
                          "khấu trừ (thuế, bảo hiểm và các khoản khác). Phần còn lại phải đúng bằng số "
                          "họ nhận được (thực nhận). Nếu phép tính này không đúng, bạn sẽ thấy cảnh báo "
                          "này.\n\nKhông ai bị mất tiền cả. Cảnh báo chỉ có nghĩa là một loại khoản tiền "
                          "đã bị xếp nhầm nhóm khi cộng các con số tổng.",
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
                    'en': "Go to Mapping › Component treatment. Find the payment that is in the wrong "
                          "group and move it to the right one. Then compute the pay run again. Do this "
                          "before you send the pay run to be checked.",
                    'vi': "Vào Ánh xạ › Xử lý thành phần. Tìm khoản tiền bị xếp nhầm nhóm và chuyển nó "
                          "sang đúng nhóm. Sau đó tính lại đợt lương. Hãy làm việc này trước khi gửi đợt "
                          "lương đi kiểm tra.",
                },
            },
            {
                'key': 'unsourced', 'field': 'pb_unsourced_count',
                'labels': [{'en': '{n} payslips have no source data', 'vi': '{n} phiếu lương không có dữ liệu nguồn'}, {'en': '1 payslip has no source data', 'vi': '1 phiếu lương không có dữ liệu nguồn'}],
                'column': {'en': "payslips have no source data",
                           'vi': "phiếu lương không có dữ liệu nguồn"},
                'filled_by': {
                    'en': "Counted when the totals are added up: payslips computed by a "
                          "scheme that found none of their input values, so their "
                          "figures are the scheme's defaults.",
                    'vi': "Được đếm khi cộng tổng: các phiếu lương được tính theo chương "
                          "trình lương mà không tìm thấy giá trị đầu vào nào, nên số liệu "
                          "là giá trị mặc định của chương trình.",
                },
                'used_by': [
                    {'label': {'en': "The figures on Home",
                               'vi': "Các số liệu trên Trang chủ"},
                     'ref': 'pb_dashboard/models/home_data.py:_home_money'},
                    {'label': {'en': "The run's card on this board",
                               'vi': "Thẻ của đợt lương trên bảng này"},
                     'ref': 'pb_payruns/models/pb_payruns.py:get_board_data'},
                ],
                'if_changed': {
                    'en': "Read-only. Check the import, or Mapping › Connections, then "
                          "recompute the run.",
                    'vi': "Chỉ xem. Hãy kiểm tra dữ liệu nhập, hoặc Ánh xạ › Liên kết, "
                          "rồi tính lại đợt lương.",
                },
                'anchor': 'pk-card',
                # PLAINWORDS P1 — plain help (tone B, provisional; S2).
                'plain': {
                    'en': "This is a warning with a number, for example \"3 payslips have no source "
                          "data\".\n\nEvery month the system needs some facts about each person before "
                          "it can work out their pay, such as how many days they worked or how many "
                          "hours of overtime they did. These facts come from the spreadsheet you add, or "
                          "from another system that is connected to Payobook.\n\nFor these people, the "
                          "system found no facts at all. So it used a normal month instead. Their "
                          "payslips were made, but they may be wrong.",
                    'vi': "Đây là một cảnh báo kèm một con số, ví dụ \"3 phiếu lương không có dữ liệu "
                          "nguồn\".\n\nMỗi tháng, hệ thống cần một số thông tin về từng người trước khi "
                          "tính được lương của họ, như họ đã làm bao nhiêu ngày hay làm thêm bao nhiêu "
                          "giờ. Những thông tin này lấy từ bảng tính bạn thêm vào, hoặc từ một hệ thống "
                          "khác được kết nối với Payobook.\n\nVới những người này, hệ thống không tìm "
                          "thấy thông tin nào cả. Vì vậy nó đã dùng một tháng bình thường để thay. Phiếu "
                          "lương của họ đã được tạo, nhưng có thể bị sai.",
                },
                'example': {
                    'en': "48 people are in the pay run. Your December spreadsheet has only 45 names. "
                          "The card says \"3 payslips have no source data\". The 3 missing people were "
                          "paid as if they worked a normal month with no overtime.",
                    'vi': "Đợt lương có 48 người. Bảng tính tháng 12 của bạn chỉ có 45 tên. Thẻ ghi \"3 "
                          "phiếu lương không có dữ liệu nguồn\". 3 người bị thiếu đã được trả lương như "
                          "thể họ làm một tháng bình thường, không làm thêm giờ.",
                },
                'note_kind': 'mistake',
                'note': {
                    'en': "Do not ignore this because the payslips look fine. They look fine only "
                          "because the system used normal values. Check that your spreadsheet was added "
                          "and has everyone in it. If the facts come from a connected system, check "
                          "Mapping › Connections. Then compute the pay run again.",
                    'vi': "Đừng bỏ qua cảnh báo này chỉ vì các phiếu lương trông vẫn ổn. Chúng trông ổn "
                          "chỉ vì hệ thống đã dùng các giá trị bình thường. Hãy kiểm tra xem bảng tính "
                          "đã được thêm vào chưa và có đủ mọi người không. Nếu thông tin lấy từ một hệ "
                          "thống được kết nối, hãy kiểm tra Ánh xạ › Liên kết. Sau đó tính lại đợt lương.",
                },
            },
            {
                'key': 'waiting_on_you', 'derived': True,
                'target': '.who.me > b',
                'column': {'en': "Waiting on you", 'vi': "Đang chờ bạn"},
                'from': 'pb_payruns/models/hr_payslip_run.py:_pb_runs_awaiting',
                'how': {
                    'en': "The run is at an approval step that names you, or someone "
                          "you are standing in for.",
                    'vi': "Đợt lương đang ở một bước phê duyệt có tên bạn, hoặc tên "
                          "người mà bạn đang làm thay.",
                },
                'if_changed': {
                    'en': "Read-only. Decide the run in Approvals and it moves on.",
                    'vi': "Chỉ xem. Hãy quyết định đợt lương ở Phê duyệt và nó sẽ đi "
                          "tiếp.",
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
