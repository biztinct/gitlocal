# -*- coding: utf-8 -*-
"""LEARNREV P1 — screen manifest for Pay Run › Run (the pay run wizard).

Read by pb_learn's guide; never imported by this module. Plain data only.
Labels, help texts and choice labels come from the fields themselves
(`fields_get()`); what is written here is what the code cannot say: purpose,
how a value is filled, who reads it (file:function, checked by the truth gate)
and what changing it does — every sentence in English and Vietnamese.
"""

_WZ = 'pb_payrun_wizard/static/src/xml/payrun_wizard.xml'
_WZ_JS = 'pb_payrun_wizard/static/src/js/payrun_wizard.js'

MANIFESTS = {
    'runpayroll': {
        'model': 'hr.payslip.run',
        'templates': [_WZ, _WZ_JS, 'pb_payroll_templates/static/src/run_input_review.xml'],
        'purpose': {
            'en': "Choose the rules for the people you are paying, add the month’s "
                  "figures and calculate the payslips. Check anything marked for review.",
            'vi': "Chọn bộ quy tắc cho những người cần trả lương, thêm số liệu "
                  "trong tháng và tính phiếu lương. Kiểm tra từng mục được đánh dấu cần xem lại.",
        },
        'path': {'tag': 'pb_pay_hub', 'lens': 'run'},
        'before': [
            {'screen': 'mapping',
             'why': {'en': "Check where each pay item gets its figures.",
                     'vi': "Kiểm tra xem từng khoản lương lấy số liệu từ đâu."}},
        ],
        'after': [
            {'screen': 'payslips',
             'why': {'en': "Read the payslips before you send the run for approval.",
                     'vi': "Đọc các phiếu lương trước khi gửi đợt lương đi phê duyệt."}},
            {'screen': 'payruns',
             'why': {'en': "The run then waits on the Runs board as a draft.",
                     'vi': "Sau đó đợt lương nằm trên bảng Các đợt lương ở dạng nháp."}},
        ],
        'fields': [
            {
                'key': 'scheme', 'field': 'pb_formula_config_id',
                'column': {'en': "Payroll scheme", 'vi': "Chương trình lương"},
                'filled_by': {
                    'en': "On the first step, choose the set of pay rules for the people you "
                          "want to pay. This is called their payroll scheme. If there is just "
                          "one choice, the screen selects it for you.",
                    'vi': "Ở bước đầu, bạn chọn bộ quy tắc tính lương cho những người cần trả "
                          "lương. Bộ quy tắc này gọi là chương trình lương. Nếu chỉ có một "
                          "lựa chọn, màn hình sẽ chọn sẵn cho bạn.",
                },
                'used_by': [
                    {'label': {'en': "The rules used to calculate each payslip",
                               'vi': "Bộ quy tắc dùng để tính mỗi phiếu lương"},
                     'ref': 'pb_hr_payroll_formula/models/hr_payslip_formula.py:'
                            '_find_formula_config'},
                    {'label': {'en': "The currency shown for this run",
                               'vi': "Loại tiền dùng cho đợt lương"},
                     'ref': 'pb_payruns/models/hr_payslip_run.py:_pb_scheme_currency'},
                    {'label': {'en': "The part of the company named on Home",
                               'vi': "Bộ phận có tên trên Trang chủ"},
                     'ref': 'pb_dashboard/models/home_data.py:_home_division'},
                    {'label': {'en': "Pay figures in Analytics Explorer", 'vi': "Số liệu lương trong Khám phá dữ liệu"},
                     'ref': 'pb_explorer/models/pb_fact_builder.py:_coverage'},
                ],
                'if_changed': {
                    'en': "Before calculating pay, choose another set of rules if you picked "
                          "the wrong one. Check the names in scope and the currency again. "
                          "For an Extra run, choose the people again after changing the "
                          "rules.",
                    'vi': "Trước khi tính lương, nếu đã chọn nhầm thì bạn chọn lại bộ quy "
                          "tắc. Kiểm tra lại danh sách người và loại tiền. Với đợt lương "
                          "thêm, bạn cần chọn lại người sau khi đổi bộ quy tắc.",
                },
                'anchor': 'pw-scheme',
                # PLAINWORDS P1 — plain help (tone B, provisional; S2).
                'plain': {
                    'en': "First choose which group of staff you want to pay. In Payobook each group is "
                          "called a payroll scheme.\n\nA scheme holds the rules for that group: who is "
                          "in it, how their pay is worked out, and what money they are paid in (for "
                          "example đồng or dollars). When you choose a scheme, the system makes payslips "
                          "for the people in that group only. If your company has just one scheme, it is "
                          "chosen for you.",
                    'vi': "Trước tiên, hãy chọn nhóm nhân viên bạn muốn trả lương. Trong Payobook, mỗi "
                          "nhóm được gọi là một chương trình lương.\n\nMột chương trình lương chứa các "
                          "quy tắc cho nhóm đó: ai thuộc nhóm, lương của họ được tính thế nào, và họ "
                          "được trả bằng loại tiền nào (ví dụ đồng hay đô la). Khi bạn chọn một chương "
                          "trình lương, hệ thống chỉ tạo phiếu lương cho những người trong nhóm đó. Nếu "
                          "công ty bạn chỉ có một chương trình lương, hệ thống chọn sẵn cho bạn.",
                },
                'example': {
                    'en': "Your company has two schemes. \"Vietnam office staff\" are paid in đồng. "
                          "\"Singapore sales\" are paid in Singapore dollars. To pay the Vietnam office "
                          "for December, choose Vietnam office staff. Afterwards, do the same again for "
                          "Singapore sales.",
                    'vi': "Công ty bạn có hai chương trình lương. \"Nhân viên văn phòng Việt Nam\" được "
                          "trả bằng đồng. \"Kinh doanh Singapore\" được trả bằng đô la Singapore. Để trả "
                          "lương tháng 12 cho văn phòng Việt Nam, hãy chọn Nhân viên văn phòng Việt Nam. "
                          "Sau đó, làm lại như vậy cho Kinh doanh Singapore.",
                },
                'example_short': {
                    'en': "Vietnam office staff, the group you are paying this time.",
                    'vi': "Nhân viên văn phòng Việt Nam, nhóm bạn trả lương lần này.",
                },
                'note_kind': 'mistake',
                'note': {
                    'en': "Check you chose the right group before you go on. After the pay has been "
                          "worked out, you cannot change the scheme. You would have to start a new pay "
                          "run.",
                    'vi': "Hãy kiểm tra bạn đã chọn đúng nhóm trước khi đi tiếp. Sau khi lương đã được "
                          "tính, bạn không đổi được chương trình lương nữa. Bạn sẽ phải bắt đầu một đợt "
                          "lương mới.",
                },
            },
            {
                'key': 'batch_name', 'field': 'name',
                'column': {'en': "Batch name", 'vi': "Tên đợt"},
                'filled_by': {
                    'en': "The screen suggests a name using the pay rules and the period you "
                          "selected. If the box is open for editing, you can type a name that "
                          "your colleagues will recognise on the Runs board. The demo keeps "
                          "the suggested name.",
                    'vi': "Màn hình gợi ý tên dựa trên bộ quy tắc lương và kỳ bạn chọn. Nếu ô "
                          "tên cho phép sửa, bạn có thể nhập tên để đồng nghiệp dễ nhận ra "
                          "trên bảng Các đợt lương. Ở bản trình diễn, tên gợi ý được giữ "
                          "nguyên.",
                },
                'used_by': [
                    {'label': {'en': "The name on the Runs board",
                               'vi': "Tên trên bảng Các đợt lương"},
                     'ref': 'pb_payruns/models/pb_payruns.py:_board_cards'},
                ],
                'if_changed': {
                    'en': "Changing the name changes what people see on the run’s card. "
                          "Renaming a run leaves the amounts on its payslips as they were.",
                    'vi': "Đổi tên sẽ đổi dòng tên trên thẻ đợt lương. Các số tiền trên phiếu "
                          "lương vẫn giữ nguyên khi bạn đổi tên.",
                },
                'anchor': 'pw-scope',
                # PLAINWORDS P1 — plain help (tone B, provisional; S2).
                'plain': {
                    'en': "This is the name of the pay run. People will see this name on the Pay runs "
                          "board, and the person who checks payroll will see it too.\n\nThe system "
                          "writes a name for you, using the group of staff and the month. You can change "
                          "it if you want.",
                    'vi': "Đây là tên của đợt lương. Mọi người sẽ thấy tên này trên bảng Các đợt lương, "
                          "và người kiểm tra lương cũng sẽ thấy nó.\n\nHệ thống viết sẵn một cái tên cho "
                          "bạn, dựa trên nhóm nhân viên và tháng. Bạn có thể đổi nếu muốn.",
                },
                'example': {
                    'en': "The system writes \"Vietnam office staff · December 2026\". This month you "
                          "are also paying a bonus separately. For that second pay run, change the name "
                          "to \"Vietnam office staff · December 2026 bonus\", so nobody mixes the two up.",
                    'vi': "Hệ thống viết \"Nhân viên văn phòng Việt Nam · Tháng 12 năm 2026\". Tháng này "
                          "bạn còn trả một khoản thưởng riêng. Với đợt lương thứ hai đó, hãy đổi tên "
                          "thành \"Nhân viên văn phòng Việt Nam · Thưởng tháng 12 năm 2026\", để không "
                          "ai nhầm hai đợt với nhau.",
                },
                'example_short': {
                    'en': "Vietnam office staff · December 2026, the name the system writes for you.",
                    'vi': "Nhân viên văn phòng Việt Nam · Tháng 12 năm 2026, tên hệ thống viết sẵn cho "
                          "bạn.",
                },
                'note_kind': 'know',
                'note': {
                    'en': "The name is only a label. Changing it does not change anyone's pay.",
                    'vi': "Tên chỉ là một cái nhãn. Đổi tên không làm thay đổi lương của ai cả.",
                },
            },
            {
                'key': 'date_from', 'field': 'date_start',
                'column': {'en': "From", 'vi': "Từ"},
                'filled_by': {
                    'en': "From is the first day you are paying people for. The screen starts "
                          "with dates for the pay period. Check the dates shown, especially "
                          "if you opened the screen from a pay calendar.",
                    'vi': "Từ là ngày đầu của khoảng thời gian bạn trả lương. Màn hình điền "
                          "sẵn ngày theo kỳ lương. Bạn kiểm tra lại khoảng ngày, nhất là khi "
                          "mở màn hình từ lịch trả lương.",
                },
                'used_by': [
                    {'label': {'en': "When you prepare the run, this becomes the start of its pay period.",
                               'vi': "Khi bạn chuẩn bị đợt lương, ngày này trở thành ngày bắt đầu kỳ lương."},
                     'ref': 'pb_payrun_wizard/models/pb_payrun_wizard.py:prepare_run'},
                    {'label': {'en': "The period on the Runs board",
                               'vi': "Kỳ lương trên bảng Các đợt lương"},
                     'ref': 'pb_payruns/models/pb_payruns.py:_board_cards'},
                ],
                'if_changed': {
                    'en': "If you move the first day, check the people listed for the new "
                          "period. Someone who left before the new start date may no longer "
                          "belong on the run.",
                    'vi': "Nếu dời ngày đầu kỳ, bạn kiểm tra danh sách người của kỳ mới. Một "
                          "người đã nghỉ trước ngày bắt đầu mới có thể không còn thuộc đợt "
                          "lương này.",
                },
                'anchor': 'pw-scope',
                # PLAINWORDS P1 — plain help (tone B, provisional; S2).
                'plain': {
                    'en': "The first day you are paying staff for. Most companies pay for a whole "
                          "calendar month, so this is the 1st of the month.\n\nSome companies count the "
                          "month differently, for example from the 26th of one month to the 25th of the "
                          "next. Then this is the 26th. The system fills it in for you.",
                    'vi': "Ngày đầu tiên mà bạn trả lương cho nhân viên. Hầu hết các công ty trả lương "
                          "theo trọn một tháng dương lịch, nên đây là ngày mùng 1 của tháng.\n\nMột số "
                          "công ty tính tháng theo cách khác, ví dụ từ ngày 26 tháng này đến ngày 25 "
                          "tháng sau. Khi đó, đây là ngày 26. Hệ thống điền sẵn cho bạn.",
                },
                'example': {
                    'en': "You are paying December. From is 1 December 2026. If your company counts from "
                          "the 26th, From is 26 November 2026.",
                    'vi': "Bạn đang trả lương tháng 12. Từ là ngày 1/12/2026. Nếu công ty bạn tính từ "
                          "ngày 26, Từ là ngày 26/11/2026.",
                },
                'example_short': {
                    'en': "1 Dec 2026, the first day you are paying for.",
                    'vi': "Ngày 1/12/2026, ngày đầu tiên của kỳ bạn trả lương.",
                },
                'note_kind': 'mistake',
                'note': {
                    'en': "Check this date before the pay is worked out, because you cannot change it "
                          "afterwards. If the date is wrong, staff are paid for the wrong days. For "
                          "example, a person who started in the middle of the month could be paid for "
                          "days before they joined.",
                    'vi': "Hãy kiểm tra ngày này trước khi tính lương, vì sau đó bạn không đổi được nữa. "
                          "Nếu ngày bị sai, nhân viên sẽ được trả lương cho sai ngày. Ví dụ, một người "
                          "bắt đầu đi làm giữa tháng có thể được trả cả những ngày trước khi họ vào làm.",
                },
            },
            {
                'key': 'date_to', 'field': 'date_end',
                'column': {'en': "To", 'vi': "Đến"},
                'filled_by': {
                    'en': "To is the last day you are paying people for. For a full December "
                          "calendar month, it is 31 December. Check the suggested day against "
                          "the dates you intend to pay.",
                    'vi': "Đến là ngày cuối của khoảng thời gian bạn trả lương. Nếu tính trọn "
                          "tháng 12 theo lịch, ngày cuối là 31/12. Bạn đối chiếu ngày gợi ý "
                          "với kỳ mình định trả lương.",
                },
                'used_by': [
                    {'label': {'en': "Home uses the end date to decide which month a run belongs to.",
                               'vi': "Trang chủ dùng ngày kết thúc để xác định đợt lương thuộc tháng nào."},
                     'ref': 'pb_dashboard/models/home_data.py:_home_months'},
                    {'label': {'en': "The month on the Runs board",
                               'vi': "Tháng trên bảng Các đợt lương"},
                     'ref': 'pb_payruns/models/pb_payruns.py:_board_cards'},
                ],
                'if_changed': {
                    'en': "Moving the last day can change who belongs on the run. The Runs "
                          "board also uses that date to group runs by month. A run ending on "
                          "2 January appears under January.",
                    'vi': "Dời ngày cuối kỳ có thể làm thay đổi danh sách người thuộc đợt "
                          "lương. Bảng Các đợt lương cũng dùng ngày này để xếp đợt lương theo "
                          "tháng. Đợt kết thúc ngày 2/1 sẽ nằm trong tháng 1.",
                },
                'anchor': 'pw-scope',
                # PLAINWORDS P1 — plain help (tone B, provisional; S2).
                'plain': {
                    'en': "The last day you are paying staff for. For a whole calendar month this is the "
                          "last day of the month.\n\nThis date also tells the system which month the pay "
                          "run belongs to. That is how it knows to show it under December and not "
                          "November.",
                    'vi': "Ngày cuối cùng mà bạn trả lương cho nhân viên. Với trọn một tháng dương lịch, "
                          "đây là ngày cuối cùng của tháng.\n\nNgày này còn cho hệ thống biết đợt lương "
                          "thuộc về tháng nào. Nhờ vậy hệ thống biết phải xếp nó vào tháng 12 chứ không "
                          "phải tháng 11.",
                },
                'example': {
                    'en': "You are paying December. To is 31 December 2026. If your company counts from "
                          "the 26th to the 25th, To is 25 December 2026, and the pay run still counts as "
                          "December.",
                    'vi': "Bạn đang trả lương tháng 12. Đến là ngày 31/12/2026. Nếu công ty bạn tính từ "
                          "ngày 26 đến ngày 25, Đến là ngày 25/12/2026, và đợt lương vẫn được tính là "
                          "tháng 12.",
                },
                'example_short': {
                    'en': "31 Dec 2026, the last day you are paying for.",
                    'vi': "Ngày 31/12/2026, ngày cuối cùng của kỳ bạn trả lương.",
                },
                'note_kind': 'mistake',
                'note': {
                    'en': "Do not leave last month's date here. The pay run would then be shown under "
                          "the wrong month, and people looking for December's pay would not find it.",
                    'vi': "Đừng để nguyên ngày của tháng trước ở đây. Khi đó đợt lương sẽ bị xếp vào sai "
                          "tháng, và những ai tìm lương tháng 12 sẽ không thấy nó.",
                },
            },
            {'key': 'pay_data_mode',
             'derived': True,
             'column': {'en': 'Compute now. Choose what to keep afterwards.',
                        'vi': 'Tính lương ngay. Chọn thông tin cần giữ lại sau.'},
             'label_source': 'pb_payroll_templates/static/src/run_input_review.xml',
             'anchor': 'pw-paymode',
             'target': ':root .pw-note > b[data-coach="pw-paymode"]',
             'info': True,
             'from': 'pb_payroll_templates/models/run_input_review.py:attach_spreadsheet',
             'note_kind': 'know',
             'plain': {'en': 'Use this month’s spreadsheet to work out this month’s payslips. You can check the '
                             'results before deciding whether to keep a change for later. After calculating pay, '
                             'open Review input changes to compare the file with the saved records.',
                       'vi': 'Bạn dùng bảng tính tháng này để tính phiếu lương tháng này. Bạn có thể kiểm tra kết '
                             'quả rồi mới quyết định có giữ thay đổi cho kỳ sau hay không. Sau khi tính lương, '
                             'bạn mở Xem lại thay đổi từ tệp để đối chiếu bảng tính với hồ sơ đã lưu.'},
             'example': {'en': 'An usually receives a 500,000 ₫ allowance. His regular spreadsheet gives him '
                               '700,000 ₫ for December. His December payslip can use 700,000 ₫. If that increase '
                               'is only for December, choose This payroll only for that change in the review.',
                         'vi': 'An thường nhận 500.000 ₫ phụ cấp. Bảng tính thông thường ghi 700.000 ₫ cho tháng '
                               '12, nên phiếu lương tháng 12 của An có thể dùng 700.000 ₫. Nếu khoản tăng chỉ áp '
                               'dụng trong tháng 12, khi xem lại bạn chọn Chỉ dùng cho đợt lương này cho riêng '
                               'thay đổi đó.'},
             'how': {'en': 'After pay is calculated, the review shows which values in the file correspond to '
                           'fields on saved records. On a regular spreadsheet, a person who can run payroll can '
                           'select an eligible change to keep for future payrolls. It may need approval.',
                     'vi': 'Sau khi tính lương, màn hình xem lại cho biết số liệu nào trong tệp tương ứng với '
                           'từng mục trên hồ sơ đã lưu. Với bảng tính thông thường, người có quyền chạy lương có '
                           'thể chọn giữ lại một thay đổi đủ điều kiện cho các đợt lương sau. Thay đổi đó có thể '
                           'cần được duyệt.'},
             'if_changed': {'en': 'Choosing to keep a change for future payrolls concerns the saved record. The '
                                  'payslips already calculated for this run keep their figures.',
                            'vi': 'Lựa chọn giữ lại cho kỳ sau áp dụng cho hồ sơ đã lưu. Các phiếu lương đã tính '
                                  'trong đợt này vẫn giữ số liệu đã tính.'},
             'note': {'en': 'A monthly payroll workbook has different rules. It supplies values for this month. '
                            'To make a lasting change to employee, contract or bank details, use Employee & '
                            'contract records. A manager named in the file can still update who the employee '
                            'reports to.',
                      'vi': 'Tệp lương tháng theo mẫu có quy tắc riêng. Tệp cung cấp số liệu cho tháng đang tính. '
                            'Muốn thay đổi lâu dài thông tin nhân viên, hợp đồng hoặc ngân hàng, bạn cập nhật hồ '
                            'sơ nhân viên và hợp đồng. Riêng thông tin quản lý trong tệp vẫn có thể cập nhật '
                            'người mà nhân viên báo cáo trực tiếp.'}},
            {
                'key': 'coverage', 'derived': True,
                'column': {'en': "Coverage", 'vi': "Mức bao phủ"},
                'from': 'pb_payrun_wizard/models/pb_payrun_wizard.py:preflight_spreadsheet',
                'how': {
                    'en': "The screen reads the column headings in your file. For each pay "
                          "item that takes its figures from a spreadsheet, it looks for a "
                          "matching heading. A match adds one to the first number, whether "
                          "the file covers five people or 500.",
                    'vi': "Màn hình đọc tiêu đề cột trong tệp. Với mỗi khoản lương cần lấy số "
                          "liệu từ bảng tính, hệ thống tìm một tiêu đề phù hợp. Mỗi lần tìm "
                          "được thì số đầu tiên tăng một, dù tệp có 5 hay 500 người.",
                },
                'if_changed': {
                    'en': "If a heading is missing, check which amount the pay rules use in "
                          "its place. To supply the figures from your file, add the column "
                          "with a recognised heading and load the file again.",
                    'vi': "Nếu thiếu tiêu đề, bạn kiểm tra xem quy tắc lương sẽ dùng giá trị "
                          "nào thay thế. Muốn dùng số liệu trong tệp, bạn thêm cột với tiêu "
                          "đề mà hệ thống nhận diện được rồi tải lại tệp.",
                },
                'anchor': 'pw-coverage',
                # PLAINWORDS P1 — plain help (tone B, provisional; S2).
                'plain': {
                    'en': "This tells you whether your spreadsheet has all the columns the system "
                          "needs. It does not count people. It counts pay items.\n\nSome pay items "
                          "get their figure from your spreadsheet each month, for example overtime "
                          "hours or a bonus. Payobook calls each of these a component. The system "
                          "reads the headings at the top of your spreadsheet and looks for a column "
                          "for each one. Coverage shows how many it found. Each one it found has a "
                          "tick. Each one it could not find is listed with a warning sign.\n\nA "
                          "component with no column is not left empty. The system uses its fallback "
                          "value, which is the standard figure that was set up for that component.",
                    'vi': "Phần này cho bạn biết bảng tính của bạn đã có đủ các cột mà hệ thống cần "
                          "hay chưa. Nó không đếm người. Nó đếm các khoản lương.\n\nMột số khoản "
                          "lương lấy số liệu từ bảng tính của bạn mỗi tháng, ví dụ số giờ làm thêm "
                          "hoặc tiền thưởng. Payobook gọi mỗi khoản như vậy là một thành phần. Hệ "
                          "thống đọc các tiêu đề ở đầu bảng tính và tìm một cột cho từng thành phần. "
                          "Mức bao phủ cho biết nó tìm được bao nhiêu. Thành phần nào tìm thấy thì có "
                          "dấu tích. Thành phần nào không tìm thấy thì được liệt kê kèm dấu cảnh "
                          "báo.\n\nThành phần không có cột sẽ không bị bỏ trống. Hệ thống dùng giá "
                          "trị dự phòng của nó, tức là con số chuẩn đã được cài sẵn cho thành phần đó.",
                },
                'example': {
                    'en': "Your December pay rules expect 12 items from a spreadsheet. The "
                          "file has matching headings for 9. Coverage shows 9 of 12 and lists "
                          "the 3 missing items. One is Night shift hours. If people worked "
                          "nights, add their hours under a matching heading and load the file "
                          "again.",
                    'vi': "Quy tắc lương tháng 12 cần 12 khoản lấy từ bảng tính. Tệp có tiêu "
                          "đề phù hợp cho 9 khoản. Mục Mức bao phủ hiện 9 trên 12 và liệt kê "
                          "3 khoản còn thiếu, trong đó có số giờ làm ca đêm. Nếu có người làm "
                          "đêm, bạn thêm số giờ vào cột có tiêu đề phù hợp rồi tải lại tệp.",
                },
                'note_kind': 'mistake',
                'note': {
                    'en': "Thinking Coverage is about people. It is about columns. People in your "
                          "file who cannot be matched to an employee are shown later, under Need "
                          "review. Also watch for the line \"No employee code, name or email column "
                          "was recognised\". It means the system cannot tell which row belongs to "
                          "which person.",
                    'vi': "Tưởng rằng Mức bao phủ nói về con người. Nó nói về các cột. Những người "
                          "trong tệp không khớp được với nhân viên nào sẽ hiện ra sau, ở phần Cần "
                          "xem xét. Cũng hãy để ý dòng báo rằng không nhận ra cột mã nhân viên, tên "
                          "hoặc email. Dòng đó nghĩa là hệ thống không biết hàng nào thuộc về ai.",
                },
            },
            {
                'key': 'need_review', 'derived': True,
                'target': '.pw-statpill:last-child > .l',
                'column': {'en': "Need review", 'vi': "Cần xem xét"},
                'from': 'pb_payslip_review/models/review_flags.py:pb_review_flags',
                'how': {
                    'en': "The screen adds the payslips marked for a look, the problems it "
                          "found while preparing pay, and people in the file it could not "
                          "match. A payslip can be marked because the person would take home "
                          "nothing, or because their take-home pay has changed more than the "
                          "company’s review limit.",
                    'vi': "Màn hình cộng số phiếu lương cần xem lại, số vấn đề gặp khi chuẩn "
                          "bị lương và số người trong tệp chưa đối chiếu được với hồ sơ. Một "
                          "phiếu có thể được đánh dấu vì người đó không có tiền thực nhận "
                          "hoặc vì mức thực nhận thay đổi quá ngưỡng công ty đặt ra.",
                },
                'if_changed': {
                    'en': "You cannot type over this count. Check the reason beside each "
                          "item. If a pay figure needs correcting, fix the information it "
                          "came from and calculate the payslips again.",
                    'vi': "Bạn không thể sửa trực tiếp con số này. Hãy xem lý do bên cạnh "
                          "từng mục. Nếu một số tiền bị sai, bạn sửa thông tin dùng để tính "
                          "số đó rồi tính lại phiếu lương.",
                },
                'anchor': 'pw-pills',
                # PLAINWORDS P1 — plain help (tone B, provisional; S2).
                'plain': {
                    'en': "After the system works out everyone's pay, it checks for anything surprising, "
                          "and shows you those payslips so you can look at them.\n\nIt finds a payslip "
                          "surprising for one of two reasons. Either the person would receive nothing at "
                          "all, or less than nothing. Or their pay is very different from last month: "
                          "more than 30% higher or lower. (Your company can change the 30% in the "
                          "payroll settings.)",
                    'vi': "Sau khi hệ thống tính xong lương của mọi người, nó kiểm tra xem có gì bất "
                          "thường không, và cho bạn xem những phiếu lương đó để bạn xem lại.\n\nHệ thống "
                          "thấy một phiếu lương là bất thường vì một trong hai lý do. Hoặc người đó sẽ "
                          "không nhận được đồng nào, thậm chí bị âm. Hoặc lương của họ khác rất nhiều so "
                          "với tháng trước: cao hơn hoặc thấp hơn quá 30%. (Công ty bạn có thể đổi mức "
                          "30% này trong cài đặt bảng lương.)",
                },
                'example': {
                    'en': "Bình received 10,000,000 ₫ in November and 15,000,000 ₫ in December. That is "
                          "half as much again, so the system shows you Bình's payslip. You open it and "
                          "see a year-end bonus. That explains it, so you go on.",
                    'vi': "Bình nhận 10.000.000 ₫ vào tháng 11 và 15.000.000 ₫ vào tháng 12. Tức là tăng "
                          "thêm một nửa, nên hệ thống cho bạn xem phiếu lương của Bình. Bạn mở ra và "
                          "thấy một khoản thưởng cuối năm. Vậy là có lý do, nên bạn đi tiếp.",
                },
                'note_kind': 'know',
                'note': {
                    'en': "This is not an error message. Most of the time the payslip is correct. The "
                          "system is only asking: do you know why this changed?",
                    'vi': "Đây không phải là thông báo lỗi. Phần lớn trường hợp, phiếu lương vẫn đúng. "
                          "Hệ thống chỉ hỏi: bạn có biết vì sao nó thay đổi không?",
                },
            },
        ],
        'actions': [
            {'label': {'en': "Compute payslips", 'vi': "Tính toán phiếu lương"},
             'method': 'pb.payrun.wizard.compute_batch',
             'effect': {'en': "Creates draft payslips only: nothing is paid, sent or "
                              "approved.",
                        'vi': "Chỉ tạo phiếu lương nháp: chưa có gì được chi, gửi hay "
                              "phê duyệt."},
             'writes': True},
            # LEARNING L6 (2026-10-22): "Update records" left the Pay Run screen
            # (163f75c60 — master-record sync stays outside Pay Run), so the
            # Guide no longer names it (ledger rule L3: lessons follow screens).
        ],
        'right_now': None,
        'station': 'runpayroll',
        'tasks': ['sc_payrun'],
        'terms': ['payrun', 'payScheme', 'payData', 'thisRunOnly', 'period', 'draft'],
    },
}
