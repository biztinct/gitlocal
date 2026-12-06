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
        'templates': [_WZ, _WZ_JS],
        'purpose': {
            'en': "Start one month's pay run: pick the pay scheme, add the month's "
                  "pay data, compute the payslips and read what needs a look.",
            'vi': "Bắt đầu đợt lương của một tháng: chọn chương trình lương, thêm dữ "
                  "liệu lương của tháng, tính phiếu lương và đọc những gì cần xem lại.",
        },
        'path': {'tag': 'pb_pay_hub', 'lens': 'run'},
        'before': [
            {'screen': 'mapping',
             'why': {'en': "Every input the scheme reads is connected there.",
                     'vi': "Mọi đầu vào mà chương trình lương đọc được nối ở đó."}},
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
                    'en': "You pick it on the first step; with only one scheme it is "
                          "picked for you. It decides who is paid, by which rulebook "
                          "and in which currency.",
                    'vi': "Bạn chọn ở bước đầu tiên; nếu chỉ có một chương trình lương "
                          "thì hệ thống chọn sẵn. Nó quyết định ai được trả lương, theo "
                          "bộ quy tắc nào và bằng loại tiền nào.",
                },
                'used_by': [
                    {'label': {'en': "The rulebook each payslip is computed by",
                               'vi': "Bộ quy tắc dùng để tính mỗi phiếu lương"},
                     'ref': 'pb_hr_payroll_formula/models/hr_payslip_formula.py:'
                            '_find_formula_config'},
                    {'label': {'en': "The currency the run is priced in",
                               'vi': "Loại tiền dùng cho đợt lương"},
                     'ref': 'pb_payruns/models/hr_payslip_run.py:_pb_scheme_currency'},
                    {'label': {'en': "The division named on Home",
                               'vi': "Bộ phận được nêu trên Trang chủ"},
                     'ref': 'pb_dashboard/models/home_data.py:_home_division'},
                    {'label': {'en': "Analytics Explorer", 'vi': "Khám phá dữ liệu"},
                     'ref': 'pb_explorer/models/pb_fact_builder.py:_coverage'},
                ],
                'if_changed': {
                    'en': "Only a new run can use another scheme: a computed run keeps "
                          "the scheme it was computed with.",
                    'vi': "Chỉ một đợt lương mới mới dùng được chương trình khác: đợt "
                          "đã tính giữ chương trình lương mà nó đã được tính theo.",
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
                    'en': "Filled in from the scheme and the month. You can change it "
                          "before you compute.",
                    'vi': "Được điền sẵn theo chương trình lương và tháng. Bạn có thể "
                          "đổi trước khi tính.",
                },
                'used_by': [
                    {'label': {'en': "The run's card on the Runs board",
                               'vi': "Thẻ của đợt lương trên bảng Các đợt lương"},
                     'ref': 'pb_payruns/models/pb_payruns.py:get_board_data'},
                ],
                'if_changed': {
                    'en': "Only the name people read changes; nothing is recomputed.",
                    'vi': "Chỉ tên mọi người đọc thay đổi; không có gì được tính lại.",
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
                    'en': "The first day of the month, or of the scheme's own cycle.",
                    'vi': "Ngày đầu tiên của tháng, hoặc của chu kỳ riêng của chương "
                          "trình lương.",
                },
                'used_by': [
                    {'label': {'en': "The days every payslip in the run covers",
                               'vi': "Những ngày mà mọi phiếu lương trong đợt bao gồm"},
                     'ref': 'pb_payrun_wizard/models/pb_payrun_wizard.py:prepare_run'},
                    {'label': {'en': "The period on the Runs board",
                               'vi': "Kỳ lương trên bảng Các đợt lương"},
                     'ref': 'pb_payruns/models/pb_payruns.py:get_board_data'},
                ],
                'if_changed': {
                    'en': "Changes which days the payslips cover. Set it before you "
                          "compute: a computed run keeps its dates.",
                    'vi': "Thay đổi những ngày mà phiếu lương bao gồm. Hãy đặt trước "
                          "khi tính: đợt lương đã tính giữ nguyên ngày của nó.",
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
                    'en': "The last day of the month, or of the scheme's own cycle. "
                          "It names the month the run belongs to.",
                    'vi': "Ngày cuối cùng của tháng, hoặc của chu kỳ riêng của chương "
                          "trình lương. Nó cho biết đợt lương thuộc về tháng nào.",
                },
                'used_by': [
                    {'label': {'en': "The month Home files the run under",
                               'vi': "Tháng mà Trang chủ xếp đợt lương vào"},
                     'ref': 'pb_dashboard/models/home_data.py:_home_months'},
                    {'label': {'en': "The month on the Runs board",
                               'vi': "Tháng trên bảng Các đợt lương"},
                     'ref': 'pb_payruns/models/pb_payruns.py:get_board_data'},
                ],
                'if_changed': {
                    'en': "Changes which days the payslips cover and which month the "
                          "run is counted in. Set it before you compute.",
                    'vi': "Thay đổi những ngày mà phiếu lương bao gồm và tháng mà đợt "
                          "lương được tính vào. Hãy đặt trước khi tính.",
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
            {
                'key': 'pay_data_mode', 'derived': True,
                'column': {'en': "What should these values do?",
                           'vi': "Các giá trị này dùng để làm gì?"},
                'from': 'pb_payrun_wizard/static/src/js/payrun_wizard.js:SHEET_MODES',
                'values': {
                    'update': {'en': "Update Payobook", 'vi': "Cập nhật Payobook"},
                    'once': {'en': "This run only", 'vi': "Chỉ đợt này"},
                },
                'how': {
                    'en': "Asked when the scheme reads a spreadsheet. Update Payobook "
                          "also saves the values to employee and contract records; This "
                          "run only uses them for this run and saves nothing else.",
                    'vi': "Được hỏi khi chương trình lương đọc một bảng tính. Cập nhật "
                          "Payobook còn lưu các giá trị vào hồ sơ nhân viên và hợp đồng; "
                          "Chỉ đợt này chỉ dùng chúng cho đợt lương này và không lưu gì "
                          "khác.",
                },
                'used_by': [
                    {'label': {'en': "Whether the file also updates records",
                               'vi': "Tệp có cập nhật cả hồ sơ hay không"},
                     'ref': 'pb_payrun_wizard/models/pb_payrun_wizard.py:attach_spreadsheet',
                     'via': 'hr.payroll.import.batch.one_time'},
                ],
                'if_changed': {
                    'en': "Decided when you continue with the file. To change it, add "
                          "the file again.",
                    'vi': "Được quyết định khi bạn tiếp tục với tệp. Muốn đổi, hãy thêm "
                          "lại tệp.",
                },
                'anchor': 'pw-paymode',
                # PLAINWORDS P1 — plain help (tone B, provisional; S2).
                'plain': {
                    'en': "You have added a spreadsheet with pay figures for this month. The system now "
                          "asks one question: should it remember these figures for next month too, or "
                          "use them this month only?\n\nThis matters because some figures stay the same "
                          "every month, such as a person's wage, and some happen once, such as a bonus.",
                    'vi': "Bạn đã thêm một bảng tính có các số liệu lương của tháng này. Giờ hệ thống "
                          "hỏi bạn một câu: nó nên ghi nhớ các số liệu này cho cả tháng sau, hay chỉ "
                          "dùng chúng cho tháng này thôi?\n\nĐiều này quan trọng vì có những số liệu "
                          "tháng nào cũng giữ nguyên, như lương của một người, và có những số liệu chỉ "
                          "có một lần, như một khoản thưởng.",
                },
                'example': {
                    'en': "An's wage goes up from 15,000,000 ₫ to 16,000,000 ₫ in December, and it stays "
                          "at 16,000,000 ₫ from now on. Choose Update Payobook. The system saves the new "
                          "wage, and January uses it too. But if the spreadsheet only has a December "
                          "bonus that will not be paid again, choose This run only.",
                    'vi': "Lương của An tăng từ 15.000.000 ₫ lên 16.000.000 ₫ vào tháng 12, và giữ ở mức "
                          "16.000.000 ₫ từ nay về sau. Hãy chọn Cập nhật Payobook. Hệ thống lưu mức "
                          "lương mới, và tháng 1 cũng dùng mức đó. Nhưng nếu bảng tính chỉ có một khoản "
                          "thưởng tháng 12 sẽ không trả lại nữa, hãy chọn Chỉ đợt này.",
                },
                'example_short': {
                    'en': "Update Payobook for a pay rise that stays; This run only for a one-off bonus.",
                    'vi': "Cập nhật Payobook cho một lần tăng lương lâu dài; Chỉ đợt này cho một khoản "
                          "thưởng một lần.",
                },
                'values_when': {
                    'update': {
                        'en': "Use the figures this month and remember them. They are saved on each person's "
                              "record, so next month starts with them.",
                        'vi': "Dùng các số liệu cho tháng này và ghi nhớ chúng. Chúng được lưu vào hồ sơ của "
                              "từng người, nên tháng sau bắt đầu với chúng.",
                    },
                    'once': {
                        'en': "Use the figures this month and then forget them. Nothing is saved on anyone's "
                              "record.",
                        'vi': "Dùng các số liệu cho tháng này rồi bỏ đi. Không có gì được lưu vào hồ sơ của "
                              "ai.",
                    },
                },
                'note_kind': 'mistake',
                'note': {
                    'en': "Choosing This run only for a pay rise. Next month the system would go back to "
                          "the old wage. If you chose wrongly, add the spreadsheet again and choose the "
                          "other answer.",
                    'vi': "Chọn Chỉ đợt này cho một lần tăng lương. Tháng sau hệ thống sẽ quay lại mức "
                          "lương cũ. Nếu bạn đã chọn nhầm, hãy thêm lại bảng tính và chọn câu trả lời "
                          "kia.",
                },
            },
            {
                'key': 'coverage', 'derived': True,
                'column': {'en': "Coverage", 'vi': "Mức bao phủ"},
                'from': 'pb_payrun_wizard/models/pb_payrun_wizard.py:preflight_spreadsheet',
                'how': {
                    'en': "How many of the scheme's spreadsheet components have a column in "
                          "this file. The ones with no column are listed and use their "
                          "fallback values.",
                    'vi': "Bao nhiêu thành phần lấy từ bảng tính của chương trình lương có "
                          "cột trong tệp này. Những thành phần không có cột được liệt kê và "
                          "dùng giá trị dự phòng.",
                },
                'if_changed': {
                    'en': "Read-only. Add the missing columns to the file and add the file "
                          "again, or go on and let those components use their fallback "
                          "values.",
                    'vi': "Chỉ xem. Hãy thêm các cột còn thiếu vào tệp rồi thêm lại tệp, "
                          "hoặc đi tiếp và để các thành phần đó dùng giá trị dự phòng.",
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
                    'en': "Your payroll scheme expects 12 components from the spreadsheet. Your "
                          "December file has columns for 9 of them. Coverage shows \"9 of 12 "
                          "spreadsheet components are fed by this file\", and lists the 3 that are "
                          "missing, for example Night shift hours. If nobody worked nights in "
                          "December, that is fine and you can go on. If somebody did, add the "
                          "column to your file and add the file again.",
                    'vi': "Chương trình lương của bạn cần 12 thành phần từ bảng tính. Tệp tháng 12 "
                          "của bạn có cột cho 9 thành phần. Mức bao phủ cho biết 9 trên 12 thành phần "
                          "lấy từ bảng tính đã có số liệu từ tệp này, và liệt kê 3 thành phần còn "
                          "thiếu, ví dụ Giờ làm ca đêm. Nếu trong tháng 12 không ai làm ca đêm thì "
                          "không sao, bạn có thể đi tiếp. Nếu có người làm, hãy thêm cột đó vào tệp "
                          "rồi thêm lại tệp.",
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
                    'en': "A payslip is flagged when take-home pay is zero or below, or "
                          "moved more than the set share (30% unless changed) against "
                          "the person's last payslip on the same scheme. A flag is a "
                          "question, not an error.",
                    'vi': "Một phiếu lương bị gắn cờ khi thực nhận bằng không hoặc âm, "
                          "hoặc thay đổi quá mức đã đặt (30% nếu chưa đổi) so với phiếu "
                          "lương trước của người đó trong cùng chương trình lương. Cờ là "
                          "một câu hỏi, không phải một lỗi.",
                },
                'if_changed': {
                    'en': "Read-only. The share is set in the payroll settings.",
                    'vi': "Chỉ xem. Mức thay đổi được đặt trong cài đặt bảng lương.",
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
