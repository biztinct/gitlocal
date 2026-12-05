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

_READ_ONLY = {
    'en': "Read-only. It follows the pay runs: change a run, and this changes "
          "with it.",
    'vi': "Chỉ xem. Nó đi theo các đợt lương: một đợt lương thay đổi thì số này "
          "thay đổi theo.",
}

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
                'filled_by': {
                    'en': "Added up from the month's pay runs that are not rejected, in "
                          "the company's own currency only; a run in another currency "
                          "is left out and named.",
                    'vi': "Được cộng từ các đợt lương của tháng không bị từ chối, chỉ "
                          "theo loại tiền của công ty; đợt lương bằng loại tiền khác "
                          "được để riêng và nêu tên.",
                },
                'used_by': [
                    {'label': {'en': "The month's figures on Home",
                               'vi': "Số liệu của tháng trên Trang chủ"},
                     'ref': _DATA + ':_home_money'},
                    {'label': {'en': "Insights", 'vi': "Phân tích"},
                     'ref': 'pb_insights/models/pb_insights.py:_hero'},
                ],
                'if_changed': _READ_ONLY,
                'anchor': 'dash-kpis',
                # PLAINWORDS P2a — plain help (tone B).
                'plain': {
                    'en': "The take-home pay of everyone paid in the chosen month, added "
                          "together. Take-home pay, also called net pay, is what people receive "
                          "after tax and insurance have been taken out.\n\nThe month is the one "
                          "chosen on the chart. When you open Home, it is the last month whose "
                          "pay runs are all finished. A pay run is the job of paying one group "
                          "of staff, and it counts in the month it ends in.\n\nBig numbers are "
                          "written short: M means million and bn means billion. Only pay runs in "
                          "your company's own currency are added. If a pay run is in another "
                          "currency, a line above the figures says it was not added.",
                    'vi': "Tiền thực nhận của mọi người được trả lương trong tháng đang chọn, "
                          "cộng lại với nhau. Tiền thực nhận, còn gọi là lương thực nhận, là số "
                          "tiền mọi người nhận được sau khi đã trừ thuế và bảo hiểm.\n\nTháng ở "
                          "đây là tháng đang được chọn trên biểu đồ. Khi bạn mở Trang chủ, đó là "
                          "tháng gần nhất mà mọi đợt lương đều đã xong. Một đợt lương là công "
                          "việc trả lương cho một nhóm nhân viên, và nó được tính vào tháng mà "
                          "nó kết thúc.\n\nSố lớn được viết gọn: triệu và tỷ. Chỉ các đợt lương "
                          "bằng loại tiền của công ty bạn mới được cộng. Nếu có đợt lương bằng "
                          "loại tiền khác, một dòng phía trên các con số sẽ cho biết đợt đó "
                          "không được cộng vào.",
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
                'how': {
                    'en': "Everyone with a payslip in the month's pay runs, each person "
                          "counted once.",
                    'vi': "Mọi người có phiếu lương trong các đợt lương của tháng, mỗi "
                          "người chỉ được đếm một lần.",
                },
                'if_changed': _READ_ONLY,
                'anchor': 'dash-kpis',
                # PLAINWORDS P2a — plain help (tone B).
                'plain': {
                    'en': "The number of people who got a payslip in the chosen month. A payslip "
                          "is the page that shows one person's pay.\n\nEach person is counted "
                          "once, even if they were paid in two pay runs that month. Payslips "
                          "that were rejected are not counted.",
                    'vi': "Số người có phiếu lương trong tháng đang chọn. Phiếu lương là trang "
                          "cho thấy lương của một người.\n\nMỗi người chỉ được đếm một lần, kể "
                          "cả khi họ được trả lương trong hai đợt lương của tháng đó. Các phiếu "
                          "lương đã bị từ chối không được đếm.",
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
                    'en': "This counts people who were paid, not everyone who works for you. "
                          "Someone whose contract had not started yet, for example, had no "
                          "payslip that month and is not counted.",
                    'vi': "Con số này đếm những người đã được trả lương, không phải mọi người "
                          "làm việc cho bạn. Ví dụ, một người mà hợp đồng chưa bắt đầu thì không "
                          "có phiếu lương tháng đó và không được đếm.",
                },
            },
            {
                'key': 'average_net', 'derived': True,
                'column': {'en': "Average net per person",
                           'vi': "Thực nhận bình quân mỗi người"},
                'from': _DATA + ':_home_months',
                'how': {
                    'en': "Net pay divided by people paid, for the month chosen on the "
                          "chart.",
                    'vi': "Lương thực nhận chia cho số người được trả lương, cho tháng "
                          "được chọn trên biểu đồ.",
                },
                'if_changed': _READ_ONLY,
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
                'note': {
                    'en': "Reading this as the average wage. It is take-home pay, so tax and "
                          "insurance have already been taken out. The average wage is higher.",
                    'vi': "Hiểu nhầm đây là mức lương trung bình. Đây là tiền thực nhận, nên "
                          "thuế và bảo hiểm đã bị trừ rồi. Mức lương trung bình sẽ cao hơn.",
                },
            },
            {
                'key': 'total_cost', 'derived': True,
                'column': {'en': "Total cost to the company",
                           'vi': "Tổng chi phí của công ty"},
                'from': _DATA + ':_home_months',
                'how': {
                    'en': "Gross pay plus the employer's cost, such as the company's "
                          "insurance share: what the month costs the company.",
                    'vi': "Tổng thu nhập cộng chi phí doanh nghiệp, như phần bảo hiểm "
                          "công ty đóng: tháng đó tốn của công ty bao nhiêu.",
                },
                'if_changed': _READ_ONLY,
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
                'how': {
                    'en': "The last 12 months of pay runs, filed under the month each "
                          "run ends in. Click a month, or use the arrow keys, to read "
                          "its figures below.",
                    'vi': "Các đợt lương của 12 tháng gần nhất, xếp theo tháng mà mỗi "
                          "đợt kết thúc. Bấm vào một tháng, hoặc dùng phím mũi tên, để "
                          "xem số liệu của tháng đó bên dưới.",
                },
                'if_changed': _READ_ONLY,
                'anchor': 'dash-period',
                # PLAINWORDS P2a — plain help (tone B).
                'plain': {
                    'en': "A bar chart of the last 12 months. Each column is one month, and its "
                          "height shows how much was paid that month. Each pay run counts in the "
                          "month it ends in.\n\nThe buttons above the chart choose what the "
                          "columns measure: Net pay, Gross pay, Deductions, Employer cost, or "
                          "People. Deductions are the tax and insurance taken out of staff pay. "
                          "Employer cost is what the company pays on top, such as its share of "
                          "insurance.\n\nThe chart is also how you choose a month. Click a column, "
                          "or use the arrow keys, and the figures below change to that month. "
                          "Escape takes you back to the latest finished month. Point at a column "
                          "to see all its figures at once. A month that holds the lunar new year "
                          "holiday has \"Tet\" written above it.",
                    'vi': "Biểu đồ cột của 12 tháng gần nhất. Mỗi cột là một tháng, và chiều cao "
                          "của cột cho biết tháng đó đã trả bao nhiêu. Mỗi đợt lương được tính "
                          "vào tháng mà nó kết thúc.\n\nCác nút phía trên biểu đồ chọn thứ mà "
                          "các cột thể hiện: Lương thực nhận, Tổng thu nhập, Khấu trừ, Chi phí "
                          "doanh nghiệp, hoặc Số người. Khấu trừ là thuế và bảo hiểm bị trừ "
                          "khỏi lương nhân viên. Chi phí doanh nghiệp là khoản công ty trả thêm, "
                          "như phần bảo hiểm công ty đóng.\n\nBiểu đồ cũng là cách bạn chọn tháng. "
                          "Bấm vào một cột, hoặc dùng phím mũi tên, và các con số bên dưới đổi "
                          "sang tháng đó. Phím Esc đưa bạn về tháng đã xong gần nhất. Trỏ chuột "
                          "vào một cột để xem mọi con số của tháng đó cùng lúc. Tháng có kỳ nghỉ "
                          "Tết âm lịch được ghi chữ \"Tết\" ở phía trên.",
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
                    'writeups_overdue': {'en': "Interview write-ups overdue",
                                         'vi': "Nhận xét phỏng vấn quá hạn"},
                },
                'how': {
                    'en': "One chip for each kind of thing waiting for you, in the order "
                          "to do them. A chip shows only when its count is above zero.",
                    'vi': "Mỗi loại việc đang chờ bạn là một nhãn, theo thứ tự nên làm. "
                          "Nhãn chỉ hiện khi có ít nhất một việc.",
                },
                'if_changed': {
                    'en': "Read-only. Press a chip to open the place where it is done.",
                    'vi': "Chỉ xem. Bấm vào một nhãn để mở nơi xử lý việc đó.",
                },
                # LEARNREV P2: the "Needs you" line sits outside the hero.
                'anchor': 'dash-needs',
                # PLAINWORDS P2a — plain help (tone B).
                'plain': {
                    'en': "A row of small buttons that shows what is waiting for you, like a "
                          "to-do list. Each button is one kind of task, with how many there are, "
                          "for example \"2 pay runs to approve\". To approve means to check "
                          "something and say yes to it.\n\nThe buttons are in the order to do "
                          "them. A button appears only when there is at least one task of that "
                          "kind. A red button means the task is already late. Press a button to "
                          "go straight to the place where you do the task.\n\nWhen nothing is "
                          "waiting, the row says \"Nothing needs you right now\", with the next "
                          "payday if one is set. At the end of the row, a link opens all your "
                          "approvals.",
                    'vi': "Một hàng nút nhỏ cho thấy những việc đang chờ bạn, giống một danh "
                          "sách việc cần làm. Mỗi nút là một loại việc, kèm số lượng, ví dụ \"2 "
                          "đợt lương cần duyệt\". Duyệt nghĩa là kiểm tra một việc rồi đồng ý "
                          "với nó.\n\nCác nút được xếp theo thứ tự nên làm. Một nút chỉ hiện khi "
                          "có ít nhất một việc loại đó. Nút màu đỏ nghĩa là việc đó đã trễ. Bấm "
                          "một nút để đến thẳng nơi làm việc đó.\n\nKhi không có gì đang chờ, "
                          "hàng này ghi \"Lúc này không có việc gì cần bạn\", kèm ngày trả lương "
                          "tiếp theo nếu đã được đặt. Ở cuối hàng có một liên kết mở tất cả các "
                          "yêu cầu phê duyệt của bạn.",
                },
                'example': {
                    'en': "You open Home on Monday 14 December 2026. The row shows \"1 pay run "
                          "to approve\", \"3 leave requests to approve\" and \"2 contract "
                          "renewals to start\". You press the first button, and the December pay "
                          "run opens for you to check. Then you press the leave button, and "
                          "Approvals opens.",
                    'vi': "Bạn mở Trang chủ vào thứ Hai ngày 14/12/2026. Hàng này hiện \"1 đợt "
                          "lương cần duyệt\", \"3 đơn nghỉ phép cần duyệt\" và \"2 hợp đồng cần "
                          "bắt đầu gia hạn\". Bạn bấm nút đầu tiên, và đợt lương tháng 12 mở ra "
                          "để bạn kiểm tra. Sau đó bạn bấm nút nghỉ phép, và màn hình Phê duyệt "
                          "mở ra.",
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
                    'en': "The pay run button counts only this month's pay runs. To see every "
                          "request waiting for you, of every kind and every month, press the "
                          "link at the end of the row, or open Approvals.",
                    'vi': "Nút đợt lương chỉ đếm các đợt lương của tháng này. Để xem mọi yêu cầu "
                          "đang chờ bạn, thuộc mọi loại và mọi tháng, hãy bấm liên kết ở cuối "
                          "hàng, hoặc mở Phê duyệt.",
                },
            },
            {
                'key': 'pay_schemes', 'derived': True,
                'column': {'en': "Pay schemes", 'vi': "Chương trình lương"},
                'from': _DATA + ':_home_schemes',
                'how': {
                    'en': "The schemes in use, how many components they hold, and "
                          "whether every test passed on their last check.",
                    'vi': "Các chương trình lương đang dùng, chúng có bao nhiêu thành "
                          "phần, và mọi bài kiểm tra có đạt ở lần kiểm tra gần nhất "
                          "không.",
                },
                'if_changed': {
                    'en': "Read-only. Open Formula Studio to change a scheme.",
                    'vi': "Chỉ xem. Hãy mở Xưởng công thức để thay đổi một chương trình "
                          "lương.",
                },
                'anchor': 'dash-formula',
                # PLAINWORDS P2a — plain help (tone B).
                'plain': {
                    'en': "A pay scheme is the rulebook for one group of staff. It says how each "
                          "line of their pay is worked out. Every payslip is worked out by a pay "
                          "scheme.\n\nThis card is a quick health check. It shows how many "
                          "schemes are in use, and how many components they hold altogether. A "
                          "component is one line of pay, such as the wage, a lunch allowance or "
                          "income tax.\n\nIt also tells you whether the scheme tests passed. A "
                          "test checks a scheme against a worked example: for a sample person, "
                          "the amount each line should come to. If the scheme gives a different "
                          "amount, that test fails.",
                    'vi': "Chương trình lương là bộ quy tắc cho một nhóm nhân viên. Nó quy định "
                          "từng dòng lương của họ được tính ra thế nào. Mọi phiếu lương đều được "
                          "tính theo một chương trình lương.\n\nThẻ này là một lần kiểm tra "
                          "nhanh. Nó cho biết có bao nhiêu chương trình lương đang dùng, và tổng "
                          "cộng chúng có bao nhiêu thành phần. Một thành phần là một dòng lương, "
                          "như lương cơ bản, phụ cấp ăn trưa hay thuế thu nhập.\n\nThẻ cũng cho "
                          "biết các phép thử của chương trình lương có đạt không. Một phép thử "
                          "so chương trình lương với một ví dụ đã tính sẵn: với một người mẫu, "
                          "mỗi dòng phải ra bao nhiêu tiền. Nếu chương trình lương tính ra số "
                          "khác, phép thử đó không đạt.",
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
