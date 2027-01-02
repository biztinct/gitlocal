# -*- coding: utf-8 -*-
"""LEARNREV P1 — screen manifest for Home › Pulse (the home dashboard).

Read by pb_learn's guide; never imported by this module. Plain data only.
Pulse draws figures, not fields: one of them is a stored pay run total
(`hr.payslip.run.pb_total_net`, labelled by its field), the rest are worked out
per call in `home_data.py` and are declared `derived` from the function that
computes them, checked by the truth gate. Every sentence in English and
Vietnamese.
"""

_HOME = 'pb_dashboard/static/src/xml/pb_dashboard.xml'
_HOME_JS = 'pb_dashboard/static/src/js/pb_dashboard.js'
_DATA = 'pb_dashboard/models/home_data.py'

MANIFESTS = {
    'dashboard': {
        'model': 'hr.payslip.run',
        'templates': [_HOME, _HOME_JS],
        'purpose': {
            'en': "See where this month's payroll is, what is waiting for you, and "
                  "twelve months of figures that match the payslips.",
            'vi': "Xem kỳ lương tháng này đang ở đâu, việc gì đang chờ bạn, và số liệu "
                  "mười hai tháng khớp với phiếu lương.",
        },
        'path': {'tag': 'pb_home_hub', 'lens': 'pulse'},
        'after': [
            {'screen': 'runpayroll',
             'why': {'en': "The one solid button opens the pay run that needs you next.",
                     'vi': "Nút đặc màu duy nhất mở đợt lương cần bạn tiếp theo."}},
            {'screen': 'approvals',
             'why': {'en': "Approvals waiting for you are decided in the one inbox.",
                     'vi': "Các phê duyệt đang chờ bạn được quyết định trong hộp phê "
                           "duyệt duy nhất."}},
        ],
        'fields': [
            {
                'key': 'net_pay', 'field': 'pb_total_net',
                'column': {'en': "Net pay", 'vi': "Lương thực nhận"},
                'filled_by': {'en': 'Home adds the take-home pay from the runs ending in the selected month. '
                       'Take-home pay is what remains after amounts such as tax have been taken out. The '
                       'total uses the company currency. A run in another currency still counts as a '
                       'run, but its money is left out.',
                 'vi': 'Trang chủ cộng tiền thực nhận của các đợt lương kết thúc trong tháng bạn chọn. '
                       'Tiền thực nhận là phần còn lại sau khi trừ các khoản như thuế. Tổng dùng loại '
                       'tiền của công ty. Đợt lương dùng loại tiền khác vẫn được tính là một đợt, nhưng '
                       'số tiền của đợt đó không được cộng.'},
                'used_by': [
                    {'label': {'en': 'Home uses the net totals saved on pay runs to show the month’s net pay in the company currency.',
                               'vi': 'Trang chủ lấy tổng thực lĩnh đã lưu của các đợt lương để hiển thị tiền thực lĩnh trong tháng theo đơn vị tiền tệ của công ty.'},
                     'ref': _DATA + ':_home_money'},
                    {'label': {'en': 'Insights adds up net pay for each month so you can compare the latest month shown with the month before.',
                               'vi': 'Mục Phân tích cộng tiền thực lĩnh theo từng tháng để bạn so sánh tháng gần nhất trên màn hình với tháng liền trước.'},
                     'ref': 'pb_insights/models/pb_insights.py:_hero'},
                ],
                'if_changed': {'en': 'Choose another month on the chart to see that month’s total. To check why a '
                       'person’s amount changed, open their payslip for that month.',
                 'vi': 'Bạn chọn tháng khác trên biểu đồ để xem tổng của tháng đó. Nếu muốn biết vì sao '
                       'tiền của một người thay đổi, bạn mở phiếu lương của người đó trong tháng cần '
                       'xem.'},
                'anchor': 'dash-kpis',
                # PLAINWORDS P2a — plain help (tone B).
                'plain': {
                    'en': "The take-home pay of everyone paid in the chosen month, added "
                          "together. Take-home pay, also called net pay, is what people "
                          "receive after tax and insurance have been taken out.\n\nThe month "
                          "is the one chosen on the chart. Home normally starts with the "
                          "latest earlier month whose runs are all finished. If there is no "
                          "such month, it shows the newest month on the chart. A pay run is "
                          "the job of paying one group of staff, and it counts in the month "
                          "it ends in.\n\nBig numbers are written short: M means million and "
                          "bn means billion. Only pay runs in your company's own currency are "
                          "added. If a pay run is in another currency, a line above the "
                          "figures says it was not added.",
                    'vi': "Tiền thực nhận của mọi người được trả lương trong tháng đang chọn, "
                          "cộng lại với nhau. Tiền thực nhận, còn gọi là lương thực nhận, là "
                          "số tiền mọi người nhận được sau khi đã trừ thuế và bảo "
                          "hiểm.\n\nTháng ở đây là tháng đang được chọn trên biểu đồ. Trang "
                          "chủ thường hiện tháng gần nhất trước tháng hiện tại mà mọi đợt "
                          "lương đều đã xong. Nếu chưa có tháng nào như vậy, biểu đồ hiện "
                          "tháng mới nhất. Một đợt lương là công việc trả lương cho một nhóm "
                          "nhân viên, và nó được tính vào tháng mà nó kết thúc.\n\nSố lớn "
                          "được viết gọn: triệu và tỷ. Chỉ các đợt lương bằng loại tiền của "
                          "công ty bạn mới được cộng. Nếu có đợt lương bằng loại tiền khác, "
                          "một dòng phía trên các con số sẽ cho biết đợt đó không được cộng "
                          "vào.",
                },
                'example': {
                    'en': "You open Home on 5 December 2026. November's pay is finished, so the "
                          "figures show November. Two pay runs ended in November: office staff "
                          "received 250,000,000 ₫ and factory staff received 130,000,000 ₫. Net "
                          "pay shows 380.0 M ₫, which is the two added together.",
                    'vi': "Bạn mở Trang chủ ngày 5/12/2026. Lương tháng 11 đã xong, nên các con "
                          "số hiện tháng 11. Có hai đợt lương kết thúc trong tháng 11: nhân viên "
                          "văn phòng nhận 250.000.000 ₫ và nhân viên nhà máy nhận 130.000.000 ₫. "
                          "Lương thực nhận hiện 380,0 triệu ₫, là tổng của hai đợt đó.",
                },
                'note_kind': 'know',
                'note': {
                    'en': "The small line under the figure compares it with the month before, "
                          "for example \"+5.0% vs Oct\". The month still in progress shows \"so "
                          "far · no comparison yet\" instead, because its pay runs are not "
                          "finished.",
                    'vi': "Dòng nhỏ dưới con số so sánh nó với tháng trước, ví dụ \"+5.0% so với "
                          "T10\". Tháng đang thực hiện thì ghi \"đến nay · chưa có so sánh\", vì "
                          "các đợt lương của tháng đó chưa xong.",
                },
            },
            {
                'key': 'people_paid', 'derived': True,
                'column': {'en': "People paid", 'vi': "Số người được trả lương"},
                'from': _DATA + ':_home_month_people',
                'how': {'en': 'Home counts the people named on payslips in the runs ending that month. It '
                       'leaves out cancelled payslips. If An has an advance and a second payslip for the '
                       'rest of the month, Home counts An once.',
                 'vi': 'Trang chủ đếm những người có phiếu lương trong các đợt kết thúc vào tháng đó và '
                       'bỏ qua phiếu đã hủy. Nếu An có một phiếu tạm ứng và một phiếu cho phần lương còn '
                       'lại trong tháng, An chỉ được tính một lần.'},
                'if_changed': {'en': 'Select a different month to see how many people were counted that month. A '
                       'second payslip for someone already counted adds no extra person.',
                 'vi': 'Bạn chọn tháng khác để xem số người được tính trong tháng đó. Nếu một người đã '
                       'được tính, có thêm phiếu lương của họ cũng không làm số người tăng lên.'},
                'anchor': 'dash-kpis',
                # PLAINWORDS P2a — plain help (tone B).
                'plain': {
                    'en': "This counts the people who have a payslip in the selected month’s "
                          "runs. A payslip shows how one person’s pay was worked out. Each "
                          "person counts once, even if they appear in two runs that month. "
                          "Cancelled payslips are left out.",
                    'vi': "Đây là số người có phiếu lương trong các đợt của tháng đang chọn. "
                          "Phiếu lương cho biết lương của một người được tính như thế nào. "
                          "Mỗi người chỉ được tính một lần dù có tên trong hai đợt cùng "
                          "tháng. Hệ thống bỏ qua phiếu lương đã hủy.",
                },
                'example': {
                    'en': "In November 2026, 40 staff were paid in the main pay run. 5 of them "
                          "were also paid a bonus in a separate pay run in the same month. "
                          "People paid shows 40, not 45.",
                    'vi': "Tháng 11/2026, 40 nhân viên được trả lương trong đợt lương chính. 5 "
                          "người trong số đó còn được trả thưởng trong một đợt lương riêng cùng "
                          "tháng. Số người được trả lương hiện 40, không phải 45.",
                },
                'note_kind': 'know',
                'note': {
                    'en': "This number comes from payslips. If An has an employee record but "
                          "no payslip in the selected month, An stays out of the count. A "
                          "payslip in the count does not tell you whether the money has "
                          "reached a bank account.",
                    'vi': "Con số này lấy từ phiếu lương. Nếu An có hồ sơ nhân viên nhưng "
                          "tháng đang chọn chưa có phiếu lương, hệ thống sẽ không tính An. "
                          "Việc có tên trên phiếu lương chưa cho biết tiền đã vào tài khoản "
                          "ngân hàng hay chưa.",
                },
            },
            {
                'key': 'average_net', 'derived': True,
                'column': {'en': "Average net per person",
                           'vi': "Thực nhận bình quân mỗi người"},
                'from': _DATA + ':_home_months',
                'how': {'en': 'Home divides Net pay by People paid for the month you select. Check the currency '
                       'note if the average looks low. People from a run in another currency can count '
                       'here even though the money from their run is left out.',
                 'vi': 'Trang chủ lấy Lương thực nhận chia cho Số người được trả lương trong tháng bạn '
                       'chọn. Nếu mức bình quân có vẻ thấp, bạn xem ghi chú về loại tiền. Người có phiếu '
                       'lương bằng loại tiền khác vẫn có thể được tính vào số người dù tiền của đợt đó '
                       'không được cộng.'},
                'if_changed': {'en': 'Choose another month to see the average for its group of people. A change can '
                       'come from the amount of pay, the number of people, or both.',
                 'vi': 'Bạn chọn tháng khác để xem bình quân của những người được tính trong tháng đó. '
                       'Mức bình quân có thể thay đổi do tiền lương, số người hoặc cả hai.'},
                'anchor': 'dash-kpis',
                # PLAINWORDS P2a — plain help (tone B).
                'plain': {
                    'en': "What one person took home on average in the chosen month. It is Net "
                          "pay divided by People paid.\n\nAn average hides differences. A few "
                          "very high or very low payslips can move it a lot, so use it as a "
                          "rough guide.",
                    'vi': "Số tiền trung bình một người mang về trong tháng đang chọn. Nó bằng "
                          "Lương thực nhận chia cho Số người được trả lương.\n\nSố trung bình "
                          "che đi sự chênh lệch. Chỉ vài phiếu lương rất cao hoặc rất thấp cũng "
                          "có thể kéo nó lên xuống nhiều, nên hãy dùng nó như một con số tham "
                          "khảo.",
                },
                'example': {
                    'en': "In November Net pay was 380,000,000 ₫ and People paid was 40. "
                          "380,000,000 ÷ 40 = 9,500,000 ₫. Average net per person shows 9.5 M ₫.",
                    'vi': "Tháng 11, Lương thực nhận là 380.000.000 ₫ và Số người được trả lương "
                          "là 40. 380.000.000 ÷ 40 = 9.500.000 ₫. Thực nhận bình quân mỗi người "
                          "hiện 9,5 triệu ₫.",
                },
                'note_kind': 'mistake',
                'note': {'en': 'Use the average to compare months. One person’s take-home pay can be very '
                       'different. To check what they were paid, look at their own payslip.',
                 'vi': 'Bạn dùng số bình quân để so sánh giữa các tháng. Tiền thực nhận của từng người '
                       'có thể khác nhiều. Muốn kiểm tra tiền lương của một người, bạn xem phiếu lương '
                       'của chính họ.'},
            },
            {
                'key': 'total_cost', 'derived': True,
                'column': {'en': "Total cost to the company",
                           'vi': "Tổng chi phí của công ty"},
                'from': _DATA + ':_home_months',
                'how': {'en': 'Home adds gross pay and the amounts the company pays on top, such as its share '
                       'of insurance. Gross pay is what employees earned before anything was taken out '
                       'of their pay. The figure uses runs ending in the selected month and money in the '
                       'company currency.',
                 'vi': 'Trang chủ cộng lương trước khấu trừ với các khoản công ty phải trả thêm, chẳng '
                       'hạn phần bảo hiểm do công ty đóng. Lương trước khấu trừ là khoản nhân viên được '
                       'hưởng trước khi trừ thuế và các khoản khác. Số liệu lấy từ các đợt kết thúc '
                       'trong tháng đang chọn và chỉ cộng tiền theo loại tiền của công ty.'},
                'if_changed': {'en': 'Choosing another month shows the cost for that month. The figure can rise even '
                       'when take-home pay stays the same, for example if the company pays a larger '
                       'share of insurance.',
                 'vi': 'Bạn chọn tháng khác để xem chi phí của tháng đó. Tổng chi phí có thể tăng dù '
                       'tiền thực nhận giữ nguyên, chẳng hạn khi phần bảo hiểm công ty đóng tăng.'},
                'anchor': 'dash-kpis',
                # PLAINWORDS P2a — plain help (tone B).
                'plain': {
                    'en': "What the chosen month's pay cost your company altogether.\n\nIt is "
                          "gross pay plus the employer cost. Gross pay is what staff earned "
                          "before anything was taken out. The employer cost is money the company "
                          "pays on top, which staff do not receive, such as the company's share "
                          "of insurance and the union fee.\n\nThe bar under the figures, Where "
                          "the money goes, splits this total into three parts: net pay to "
                          "people, deductions, and employer cost. Deductions are the tax and "
                          "insurance taken out of staff pay.",
                    'vi': "Tổng số tiền mà lương của tháng đang chọn khiến công ty bạn phải "
                          "chi.\n\nNó bằng tổng thu nhập cộng chi phí doanh nghiệp. Tổng thu "
                          "nhập là số nhân viên làm ra trước khi bị trừ bất cứ khoản nào. Chi "
                          "phí doanh nghiệp là khoản công ty trả thêm mà nhân viên không nhận, "
                          "như phần bảo hiểm công ty đóng và phí công đoàn.\n\nThanh nằm dưới "
                          "các con số, Tiền đi đâu, chia tổng này thành ba phần: lương thực nhận "
                          "của mọi người, khấu trừ, và chi phí doanh nghiệp. Khấu trừ là thuế và "
                          "bảo hiểm bị trừ khỏi lương nhân viên.",
                },
                'example': {
                    'en': "In November staff earned 450,000,000 ₫ in gross pay. They received "
                          "380,000,000 ₫ of it, and 70,000,000 ₫ was taken out for tax and "
                          "insurance. On top of that the company paid 90,000,000 ₫ for its share "
                          "of insurance and the union fee. Total cost to the company shows 540.0 "
                          "M ₫, because 450,000,000 + 90,000,000 = 540,000,000.",
                    'vi': "Tháng 11, tổng thu nhập của nhân viên là 450.000.000 ₫. Họ nhận "
                          "380.000.000 ₫, còn 70.000.000 ₫ bị trừ cho thuế và bảo hiểm. Ngoài ra "
                          "công ty trả thêm 90.000.000 ₫ cho phần bảo hiểm của công ty và phí "
                          "công đoàn. Tổng chi phí của công ty hiện 540,0 triệu ₫, vì "
                          "450.000.000 + 90.000.000 = 540.000.000.",
                },
                'note_kind': 'mistake',
                'note': {
                    'en': "Using Net pay as the cost of payroll. The company pays more than what "
                          "reaches staff: the employer cost comes on top of gross pay. For a "
                          "budget, use this figure.",
                    'vi': "Lấy Lương thực nhận làm chi phí lương. Công ty chi nhiều hơn số tiền "
                          "đến tay nhân viên: chi phí doanh nghiệp còn cộng thêm vào tổng thu "
                          "nhập. Khi lập ngân sách, hãy dùng con số này.",
                },
            },
            {
                'key': 'month_chart', 'derived': True,
                'column': {'en': "Payroll, month by month",
                           'vi': "Lương, theo từng tháng"},
                'from': _DATA + ':_home_months',
                'how': {'en': 'Each column is a month. Home puts a pay run in the month of its end date, so a '
                       'run ending on 2 December appears in December even if it began in November. '
                       'Select a month to read its figures below the chart.',
                 'vi': 'Mỗi cột là một tháng. Trang chủ xếp đợt lương theo ngày kết thúc. Vì vậy, đợt '
                       'kết thúc ngày 2 tháng 12 nằm ở tháng 12 dù ngày bắt đầu thuộc tháng 11. Bạn chọn '
                       'một tháng để xem số liệu bên dưới biểu đồ.'},
                'if_changed': {'en': 'Click a column or use the arrow keys to move between months. This changes the '
                       'figures you are looking at. It leaves the payslips as they were.',
                 'vi': 'Bạn bấm vào một cột hoặc dùng phím mũi tên để đổi tháng. Màn hình sẽ hiện số '
                       'liệu của tháng bạn vừa chọn. Các phiếu lương vẫn giữ nguyên.'},
                'anchor': 'dash-period',
                # PLAINWORDS P2a — plain help (tone B).
                'plain': {
                    'en': "Each column is one of the last 12 months, including the current "
                          "month. A run belongs to the month it ends in. The buttons above "
                          "the chart choose what its height means. Choose Net pay for "
                          "take-home pay, or People for the number of people with payslips. "
                          "Deductions are amounts taken from pay, such as tax. Employer cost "
                          "is money paid by the company on top of gross pay, such as its "
                          "share of insurance.\n\nPoint at a column to read the month’s "
                          "figures together. Click it or use the arrow keys to choose that "
                          "month for the figures below. Escape returns to the latest earlier "
                          "month whose runs are all finished, or to the newest month if none "
                          "qualify.",
                    'vi': "Mỗi cột là một trong 12 tháng gần nhất, tính cả tháng hiện tại. "
                          "Mỗi đợt lương thuộc về tháng mà đợt đó kết thúc. Bạn dùng các nút "
                          "trên biểu đồ để chọn ý nghĩa của chiều cao cột. Chọn Lương thực "
                          "nhận để xem tiền thực nhận hoặc Số người để xem số người có phiếu "
                          "lương. Khấu trừ là những khoản trừ khỏi lương, chẳng hạn tiền "
                          "thuế. Chi phí doanh nghiệp là khoản công ty trả thêm ngoài lương "
                          "trước khấu trừ, như phần bảo hiểm công ty đóng.\n\nBạn trỏ vào cột "
                          "để xem cùng lúc các số liệu trong tháng. Bấm vào cột hoặc dùng "
                          "phím mũi tên để chọn tháng cho các số liệu bên dưới. Phím Esc đưa "
                          "bạn về tháng gần nhất trước tháng hiện tại mà các đợt lương đều đã "
                          "xong, hoặc về tháng mới nhất nếu chưa có tháng nào như vậy.",
                },
                'example': {
                    'en': "The columns show Net pay. October's column is taller than the others, "
                          "so you click it. The figures below now show October: Net pay 420.0 M "
                          "₫. The small line under it reads \"+10.5% vs Sep\", because September "
                          "paid 380,000,000 ₫ and 40,000,000 ₫ more is 10.5% of that. Press "
                          "Escape to go back to November.",
                    'vi': "Các cột đang thể hiện Lương thực nhận. Cột tháng 10 cao hơn các cột "
                          "khác, nên bạn bấm vào nó. Các con số bên dưới giờ hiện tháng 10: "
                          "Lương thực nhận 420,0 triệu ₫. Dòng nhỏ bên dưới ghi \"+10.5% so với "
                          "T9\", vì tháng 9 trả 380.000.000 ₫ và 40.000.000 ₫ tăng thêm bằng "
                          "10,5% của số đó. Bấm Esc để quay về tháng 11.",
                },
                'note_kind': 'know',
                'note': {
                    'en': "The current month is marked In progress. Its figures grow as payslips "
                          "are prepared, so its column is not complete yet. Compare finished "
                          "months with each other.",
                    'vi': "Tháng hiện tại được đánh dấu Đang thực hiện. Số liệu của nó tăng dần "
                          "khi phiếu lương được chuẩn bị, nên cột của tháng này chưa đầy đủ. Hãy "
                          "so sánh giữa các tháng đã xong với nhau.",
                },
            },
            {
                'key': 'needs_you', 'derived': True,
                'column': {'en': "Needs you", 'vi': "Cần bạn"},
                'from': _DATA + ':NEEDS_ORDER',
                'values': {
                    'runs_to_approve': {'en': "Pay runs to approve",
                                        'vi': "Đợt lương cần phê duyệt"},
                    'leave_to_approve': {'en': "Leave requests to approve",
                                         'vi': "Đơn nghỉ phép cần phê duyệt"},
                    'other_to_approve': {'en': "Other approvals",
                                         'vi': "Các phê duyệt khác"},
                    'settlements_to_check': {'en': "Final settlements to check",
                                             'vi': "Quyết toán nghỉ việc cần kiểm tra"},
                    'renewals_to_start': {'en': "Contract renewals to start",
                                          'vi': "Gia hạn hợp đồng cần bắt đầu"},
                    'clock_alerts': {'en': "Time-clock alerts", 'vi': "Cảnh báo máy chấm công"},
                    'writeups_overdue': {'en': "Interview write-ups overdue",
                                         'vi': "Nhận xét phỏng vấn quá hạn"},
                },
                'how': {'en': 'Home shows a button for each kind of work that needs attention. The number '
                       'belongs to that kind of work. For example, three time-clock alerts can refer to '
                       'several employees if similar clock problems were grouped together.',
                 'vi': 'Trang chủ hiện một nút cho mỗi loại việc cần xử lý. Con số trên nút thuộc về '
                       'loại việc đó. Chẳng hạn, ba cảnh báo máy chấm công có thể liên quan đến nhiều '
                       'nhân viên nếu những vấn đề giống nhau được gộp lại.'},
                'if_changed': {'en': 'Press the button for the work you want to look at. You can read the details '
                       'there before deciding what to do. Opening the list leaves the requests waiting '
                       'for a decision.',
                 'vi': 'Bạn bấm nút của loại việc muốn xem. Ở màn hình mở ra, bạn có thể đọc chi tiết '
                       'trước khi quyết định cách xử lý. Chỉ mở danh sách thì các yêu cầu vẫn chờ quyết '
                       'định.'},
                # LEARNREV P2: the "Needs you" line sits outside the hero.
                'anchor': 'dash-needs',
                # PLAINWORDS P2a — plain help (tone B).
                'plain': {
                    'en': "Needs you shows the kinds of work waiting for you. Each button "
                          "gives a number. For example, “2 pay runs to approve” means two "
                          "runs need a decision. The red button is for overdue interview "
                          "notes.\n\nPress a button to open the place where you can look into "
                          "that work. If there are approvals on your list, a link at the end "
                          "opens Inbox. When there is nothing waiting, Home says “Nothing "
                          "needs you right now”. It can also show the next payday if one is "
                          "set and still ahead.",
                    'vi': "Cần bạn cho biết những loại việc đang chờ bạn xử lý. Trên mỗi nút "
                          "có một con số. Chẳng hạn, “2 đợt lương cần duyệt” nghĩa là có hai "
                          "đợt đang chờ quyết định. Nút màu đỏ dành cho nhận xét phỏng vấn đã "
                          "quá hạn.\n\nBạn bấm nút để mở nơi xem chi tiết công việc. Nếu có "
                          "yêu cầu chờ duyệt, liên kết cuối hàng sẽ mở Hộp thư. Khi không có "
                          "việc nào chờ xử lý, Trang chủ báo không có việc cần bạn. Nếu đã "
                          "đặt ngày trả lương và ngày đó chưa qua, màn hình cũng có thể hiện "
                          "ngày trả lương sắp tới.",
                },
                'example': {
                    'en': "You open Home on Monday. Needs you shows three leave requests to "
                          "approve and two contract renewals to start. Press the leave button "
                          "to open Inbox and read the requests. The two contract renewals "
                          "still have their own button on Home.",
                    'vi': "Bạn mở Trang chủ vào thứ Hai. Mục Cần bạn hiện ba đơn nghỉ phép "
                          "cần duyệt và hai hợp đồng cần bắt đầu gia hạn. Bạn bấm nút đơn "
                          "nghỉ phép để mở Hộp thư và đọc các yêu cầu. Hai hợp đồng cần gia "
                          "hạn vẫn có nút riêng trên Trang chủ.",
                },
                'values_when': {
                    'runs_to_approve': {
                        'en': "This month's pay runs that have reached you and need your yes or "
                              "no. The button opens the pay run.",
                        'vi': "Các đợt lương của tháng này đã đến lượt bạn và cần bạn đồng ý "
                              "hoặc từ chối. Nút này mở đợt lương đó.",
                    },
                    'leave_to_approve': {
                        'en': "Requests for time off work, such as a holiday, that wait for your "
                              "decision. The button opens Approvals.",
                        'vi': "Các đơn xin nghỉ làm, như nghỉ phép năm, đang chờ bạn quyết định. "
                              "Nút này mở màn hình Phê duyệt.",
                    },
                    'other_to_approve': {
                        'en': "Everything else in Approvals that waits for your decision, such "
                              "as a change to someone's bank details. The button opens Approvals.",
                        'vi': "Mọi yêu cầu khác trong Phê duyệt đang chờ bạn quyết định, như "
                              "việc đổi tài khoản ngân hàng của một người. Nút này mở màn hình "
                              "Phê duyệt.",
                    },
                    'settlements_to_check': {
                        'en': "A final settlement is the last pay of someone who is leaving the "
                              "company. These have been worked out and are waiting for someone "
                              "to check them.",
                        'vi': "Quyết toán thôi việc là khoản lương cuối cùng của một người sắp "
                              "rời công ty. Các quyết toán này đã được tính xong và đang chờ "
                              "người kiểm tra.",
                    },
                    'renewals_to_start': {
                        'en': "Contracts that end in the next 30 days and have no new contract "
                              "after them yet. If nobody renews them, those people are left out "
                              "of pay runs after the end date.",
                        'vi': "Các hợp đồng sẽ kết thúc trong 30 ngày tới mà chưa có hợp đồng "
                              "mới nối tiếp. Nếu không ai gia hạn, những người đó sẽ không có "
                              "trong các đợt lương sau ngày kết thúc.",
                    },
                    'clock_alerts': {
                        'en': "An attendance officer sees this button when there are open time-clock alerts. Press it to look at the clocks. Similar problems for several employees can appear together as one alert.",
                        'vi': "Người phụ trách chấm công thấy nút này khi còn cảnh báo máy chấm công cần xử lý. Bạn bấm nút để xem máy chấm công. Các vấn đề giống nhau ở nhiều nhân viên có thể được gộp thành một cảnh báo.",
                    },
                    'writeups_overdue': {
                        'en': "Interviews with a job candidate where the interviewer has not "
                              "written their notes in time. This button is red, because these "
                              "are already late.",
                        'vi': "Các buổi phỏng vấn ứng viên mà người phỏng vấn chưa viết nhận xét "
                              "đúng hạn. Nút này màu đỏ, vì những việc này đã trễ.",
                    },
                },
                'note_kind': 'know',
                'note': {
                    'en': "The pay run button counts runs in the current pay period that are "
                          "waiting for you. To read other requests waiting for your decision, "
                          "open Inbox and choose My approvals.",
                    'vi': "Nút đợt lương đếm các đợt thuộc kỳ lương hiện tại đang chờ bạn "
                          "duyệt. Để đọc các yêu cầu khác đang chờ bạn quyết định, bạn mở Hộp "
                          "thư rồi chọn Phê duyệt của tôi.",
                },
            },
            {
                'key': 'pay_schemes', 'derived': True,
                'column': {'en': "Pay schemes", 'vi': "Chương trình lương"},
                'from': _DATA + ':_home_schemes',
                'how': {'en': 'A pay scheme is a set of rules for working out pay. The first number counts '
                       'schemes marked active. The component count adds up the pay lines in all the '
                       'schemes included here. The test results tell you whether sample calculations '
                       'gave the expected amounts.',
                 'vi': 'Chương trình lương là bộ quy tắc dùng để tính lương. Số đầu tiên đếm các chương '
                       'trình đang hoạt động. Số thành phần là tổng số dòng tính lương của mọi chương '
                       'trình được tính ở đây. Kết quả phép thử cho biết các phép tính mẫu có ra số tiền '
                       'mong đợi hay không.'},
                'if_changed': {'en': 'Open Formula Studio to inspect the rules or their tests. For example, if a lunch '
                       'allowance test failed, compare the amount the rule worked out with the amount in '
                       'the example.',
                 'vi': 'Bạn mở Xưởng công thức để xem các quy tắc hoặc phép thử. Chẳng hạn, nếu phép thử '
                       'phụ cấp ăn trưa không đạt, bạn so số tiền quy tắc tính ra với số tiền trong ví '
                       'dụ mẫu.'},
                'anchor': 'dash-formula',
                # PLAINWORDS P2a — plain help (tone B).
                'plain': {
                    'en': "A pay scheme is the set of rules used to work out pay for a group "
                          "of employees. Home shows how many schemes are in use. Beside that "
                          "number is the number of components across the schemes included "
                          "here. A component is a line used to work out pay, such as a lunch "
                          "allowance.\n\nThe test results help you check those rules. A test "
                          "uses a worked example. It compares the amount the rule gives with "
                          "the amount someone expected for the example employee.",
                    'vi': "Chương trình lương là bộ quy tắc dùng để tính lương cho một nhóm "
                          "nhân viên. Trang chủ cho biết có bao nhiêu chương trình đang hoạt "
                          "động. Bên cạnh là tổng số thành phần của các chương trình được "
                          "tính ở đây. Thành phần là một dòng dùng để tính lương, chẳng hạn "
                          "phụ cấp ăn trưa.\n\nKết quả phép thử giúp bạn kiểm tra các quy "
                          "tắc. Mỗi phép thử dùng một ví dụ đã tính sẵn để so kết quả của quy "
                          "tắc với số tiền dự kiến cho nhân viên trong ví dụ.",
                },
                'example': {
                    'en': "The card reads \"2 schemes in use · 46 components\" and \"All 12 "
                          "tests passed, 3 days ago\". Then someone changes the overtime rule, "
                          "and the tests are run again. This time one sample person's overtime "
                          "does not match the expected amount. The card now says \"1 test "
                          "failing\". You press Open Formula Studio to find out why.",
                    'vi': "Thẻ ghi \"2 chương trình lương đang dùng · 46 thành phần\" và \"Cả 12 "
                          "phép thử đều đạt, 3 ngày trước\". Sau đó có người đổi quy tắc làm "
                          "thêm giờ, và các phép thử được chạy lại. Lần này tiền làm thêm giờ "
                          "của một người mẫu không khớp với số mong đợi. Thẻ giờ ghi \"1 phép "
                          "thử không đạt\". Bạn bấm Mở Xưởng công thức để tìm hiểu nguyên nhân.",
                },
                'note_kind': 'do',
                'note': {
                    'en': "When the card shows a failing test, find out why before you run "
                          "payroll. A failing test means a scheme may no longer work out pay the "
                          "way you expect. You change schemes in Formula Studio, not here.",
                    'vi': "Khi thẻ báo có phép thử không đạt, hãy tìm hiểu nguyên nhân trước khi "
                          "chạy lương. Phép thử không đạt nghĩa là chương trình lương có thể "
                          "không còn tính lương đúng như bạn mong đợi. Bạn sửa chương trình "
                          "lương trong Xưởng công thức, không phải ở đây.",
                },
            },
        ],
        'actions': [],
        'right_now': None,
        'station': 'dashboard',
        'tasks': ['sc_welcome'],
        'terms': ['needsYou', 'payrun', 'net', 'headcount'],
    },
}
