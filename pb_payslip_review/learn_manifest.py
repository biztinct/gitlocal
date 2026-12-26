# -*- coding: utf-8 -*-
"""LEARNREV P1 — screen manifest for Pay Run › Payslips (payslip review).

Read by pb_learn's guide; never imported by this module. Plain data only.
Nothing on this screen is an editable field: the figures are worked out per
call (`pb.payslip.review`), so every entry is `derived` from the function that
computes it, checked by the truth gate. Every sentence in English and
Vietnamese.
"""

_PS = 'pb_payslip_review/static/src/xml/payslip_review.xml'
_PS_JS = 'pb_payslip_review/static/src/js/payslip_review.js'
_PY = 'pb_payslip_review/models/pb_payslip_review.py'

MANIFESTS = {
    'payslips': {
        'model': None,
        'templates': [_PS, _PS_JS],
        'purpose': {
            'en': "Read every payslip in one run before it is approved, starting with "
                  "the ones flagged for a look.",
            'vi': "Đọc mọi phiếu lương trong một đợt trước khi được phê duyệt, bắt đầu "
                  "từ những phiếu được gắn cờ cần xem.",
        },
        'path': {'tag': 'pb_pay_hub', 'lens': 'payslips'},
        'before': [
            {'screen': 'runpayroll',
             'why': {'en': "Payslips appear here once the run is computed.",
                     'vi': "Phiếu lương xuất hiện ở đây khi đợt lương đã được tính."}},
        ],
        'after': [
            {'screen': 'payruns',
             'why': {'en': "Submit the run for approval from the Runs board.",
                     'vi': "Gửi đợt lương đi phê duyệt từ bảng Các đợt lương."}},
        ],
        'fields': [
            {
                'key': 'need_review', 'derived': True,
                'column': {'en': "Need review", 'vi': "Cần xem xét"},
                'from': 'pb_payslip_review/models/review_flags.py:pb_review_flags',
                'how': {
                    'en': 'The check compares take-home pay with the same person’s last eligible payslip under the same pay rules. It skips earlier refunds and cancelled payslips. A percentage change needs an earlier positive amount to compare against.',
                    'vi': 'Hệ thống so lương thực nhận với phiếu gần nhất đủ điều kiện của cùng nhân viên, theo cùng quy tắc tính lương. Hệ thống bỏ qua phiếu hoàn trả và phiếu đã hủy. Muốn tính mức thay đổi theo phần trăm thì phiếu trước phải có số thực nhận lớn hơn không.',
                },
                'if_changed': {
                    'en': 'Choose Need review to show the payslips counted here. Read the reason under a name, then select the person to check their figures. Opening the payslip leaves its amounts and approval stage as they were.',
                    'vi': 'Bạn chọn Cần xem xét để xem các phiếu được đếm ở đây. Đọc lý do bên dưới tên rồi chọn nhân viên để kiểm tra số tiền. Khi bạn mở phiếu, các khoản tiền và bước duyệt vẫn giữ nguyên.',
                },
                # LEARNREV P2: the "Need review" count in the glance strip is
                # always drawn; ps-why appears only for a flagged payslip.
                'anchor': 'ps-kpis',
                # PLAINWORDS P2a — plain help (tone B).
                'plain': {
                    'en': 'A payslip shows how one person’s pay was worked out for a period. Need review counts the payslips that deserve a closer look in the selected pay run. A pay run groups together payslips prepared for the same period.\n\nA payslip can count because take-home pay, the amount due after deductions, is zero or below. It can also count if that amount changed by more than the company’s limit since an earlier payslip. A deduction is money taken out of pay. The usual change limit is 30%. A payslip also counts when someone has put its pay on hold.\n\nChoose the number to see the payslips it counts. The reason appears under the person’s name.',
                    'vi': 'Phiếu lương cho biết cách tính lương của một người trong một kỳ. Mục Cần xem xét đếm những phiếu cần xem kỹ trong đợt lương đang chọn. Một đợt lương gồm các phiếu được lập cho cùng một kỳ.\n\nPhiếu có thể xuất hiện ở đây khi lương thực nhận bằng không hoặc âm. Lương thực nhận là số phải trả sau khi trừ các khoản khấu trừ. Phiếu cũng có thể xuất hiện khi lương thực nhận thay đổi quá mức công ty đã đặt so với phiếu trước. Mức thường dùng là 30%. Nếu có người giữ lương, phiếu đó cũng được đếm.\n\nBạn chọn con số để xem các phiếu liên quan. Lý do xuất hiện dưới tên từng nhân viên.',
                },
                'example': {
                    'en': "Bình received 10,000,000 ₫ in November 2026 and 15,000,000 ₫ in December. "
                          "That is 50% more, which is over 30%, so Bình's payslip is counted. Under "
                          "Bình's name it says \"Net pay up 50% on November 2026\". You open the payslip "
                          "and see a year-end bonus. That explains it, so you move on to the next one.",
                    'vi': "Bình nhận 10.000.000 ₫ vào tháng 11/2026 và 15.000.000 ₫ vào tháng 12. Như "
                          "vậy là nhiều hơn 50%, vượt quá 30%, nên phiếu lương của Bình được đếm. Dưới "
                          "tên Bình ghi \"Thực nhận tăng 50% so với tháng 11 2026\". Bạn mở phiếu lương "
                          "và thấy một khoản thưởng cuối năm. Điều đó giải thích được, nên bạn chuyển "
                          "sang phiếu tiếp theo.",
                },
                'note_kind': 'know',
                'note': {
                    'en': 'A review reason tells you where to start checking. A bonus can explain a large increase. If this is the person’s first payslip under these pay rules, there is no earlier amount to compare. A zero or negative amount can still be flagged.',
                    'vi': 'Lý do hiển thị giúp bạn biết cần kiểm tra điều gì trước. Chẳng hạn, một khoản thưởng có thể giải thích vì sao lương tăng nhiều. Nếu đây là phiếu đầu tiên của người này theo các quy tắc lương đang dùng thì chưa có số trước đó để so. Phiếu vẫn có thể cần xem xét khi số thực nhận bằng không hoặc âm.',
                },
            },
            {
                'key': 'status', 'derived': True,
                'column': {'en': "Waiting for approval", 'vi': "Đang chờ phê duyệt"},
                'from': 'pb_payslip_review/static/src/js/payslip_review.js:STATUS_FLOW',
                'values': {
                    'draft': {'en': "Draft", 'vi': "Nháp"},
                    'verify': {'en': "Waiting for approval", 'vi': "Đang chờ phê duyệt"},
                    'done': {'en': "Done", 'vi': "Hoàn tất"},
                },
                'how': {
                    'en': 'The strip groups the payslips in this run by their saved stage. In each group you can see how many payslips there are and how many have a reason for review.',
                    'vi': 'Các bước phía trên danh sách gom phiếu của đợt này theo trạng thái đã lưu. Ở mỗi bước, bạn thấy số phiếu và số phiếu có lý do cần xem xét.',
                },
                'if_changed': {
                    'en': 'Choose a stage to narrow the list. Choose it again to remove that filter. To send a pay run for approval, open Runs and choose the run you want to send.',
                    'vi': 'Bạn chọn một bước để lọc danh sách. Chọn lại bước đó để bỏ lọc. Muốn gửi duyệt một đợt lương, bạn mở danh sách đợt lương rồi chọn đúng đợt cần gửi.',
                },
                'anchor': 'ps-chips',
                # PLAINWORDS P2a — plain help (tone B).
                'plain': {
                    'en': "A pay run is the job of paying one group of staff for one month. Each person "
                          "in it has a payslip. This strip shows where the payslips have got to, in "
                          "three steps: Draft, Waiting for approval and Done. Each step shows how many "
                          "payslips are at it, and how many of those need review.\n\nA payslip does not "
                          "move on its own. It always follows its pay run. When the pay run is sent to "
                          "the people who check payroll, all its payslips move to Waiting for approval "
                          "together. When they have all said yes, the payslips move to Done.\n\nPress a "
                          "step to see only the payslips at that step. Press it again to see them all. A "
                          "payslip that was rejected is at no step.",
                    'vi': "Một đợt lương là công việc trả lương cho một nhóm nhân viên trong một tháng. "
                          "Mỗi người trong đó có một phiếu lương. Dải này cho thấy các phiếu lương đã đi "
                          "đến đâu, qua ba bước: Nháp, Đang chờ phê duyệt và Hoàn tất. Mỗi bước cho biết "
                          "có bao nhiêu phiếu lương ở đó, và bao nhiêu phiếu trong số đó cần xem lại.\n\n"
                          "Một phiếu lương không tự đi tiếp. Nó luôn đi theo đợt lương của nó. Khi đợt "
                          "lương được gửi tới những người kiểm tra lương, mọi phiếu lương trong đó cùng "
                          "chuyển sang Đang chờ phê duyệt. Khi tất cả họ đã đồng ý, các phiếu lương chuyển "
                          "sang Hoàn tất.\n\nBấm vào một bước để chỉ xem các phiếu lương ở bước đó. Bấm "
                          "lần nữa để xem tất cả. Một phiếu lương đã bị từ chối thì không nằm ở bước nào.",
                },
                'example': {
                    'en': "The December pay run has 48 payslips, all at Draft, and 3 of them need "
                          "review. You read the 3, and they are fine. On the Pay runs board you press "
                          "Submit for approval. Back here, all 48 now sit at Waiting for approval. When "
                          "the finance manager says yes, all 48 move to Done.",
                    'vi': "Đợt lương tháng 12 có 48 phiếu lương, tất cả ở Nháp, và 3 phiếu trong đó cần "
                          "xem lại. Bạn đọc 3 phiếu đó và thấy ổn. Trên bảng Các đợt lương, bạn bấm Gửi "
                          "để phê duyệt. Quay lại đây, cả 48 phiếu giờ ở Đang chờ phê duyệt. Khi trưởng "
                          "phòng tài chính đồng ý, cả 48 phiếu chuyển sang Hoàn tất.",
                },
                'values_when': {
                    'draft': {
                        'en': "The pay has been worked out, but the pay run has not been sent to be "
                              "checked yet. It can still change.",
                        'vi': "Lương đã được tính, nhưng đợt lương chưa được gửi đi kiểm tra. Nó vẫn "
                              "còn thay đổi được.",
                    },
                    'verify': {
                        'en': "The pay run has been sent to the people who check payroll, and they "
                              "have not all said yes yet.",
                        'vi': "Đợt lương đã được gửi tới những người kiểm tra lương, và chưa phải tất "
                              "cả họ đã đồng ý.",
                    },
                    'done': {
                        'en': "Everyone who checks payroll has said yes to the pay run. The staff can "
                              "be paid.",
                        'vi': "Tất cả những người kiểm tra lương đã đồng ý với đợt lương. Có thể trả "
                              "lương cho nhân viên.",
                    },
                },
                'note_kind': 'mistake',
                'note': {
                    'en': "Looking for a button to approve one payslip. There is none: payslips are "
                          "approved together, as a pay run. If one payslip is wrong, fix it before the "
                          "whole pay run is sent in from the Pay runs board.",
                    'vi': "Đi tìm nút để duyệt một phiếu lương. Không có nút đó: các phiếu lương được "
                          "phê duyệt cùng nhau, theo cả đợt lương. Nếu một phiếu lương sai, hãy sửa nó "
                          "trước khi cả đợt lương được gửi đi từ bảng Các đợt lương.",
                },
            },
            {
                'key': 'net_total', 'derived': True,
                'column': {'en': "Net total", 'vi': "Tổng thực nhận"},
                'from': _PY + ':get_review_data',
                'how': {
                    'en': 'The screen finds the take-home amount on each payslip in the run and adds the amounts it finds. It leaves out a missing amount. Choosing a name or a stage does not change which payslips supply this total.',
                    'vi': 'Hệ thống tìm số thực nhận trên từng phiếu trong đợt rồi cộng các số tìm được. Nếu phiếu thiếu khoản này thì không có số để cộng. Chọn tên nhân viên hoặc bước duyệt không làm thay đổi các phiếu dùng để tính tổng.',
                },
                'if_changed': {
                    'en': 'If a payslip is calculated again with a different take-home amount, the run total can change. To check one person’s share, select their payslip and read Net pay beside their name.',
                    'vi': 'Nếu tính lại một phiếu và số thực nhận thay đổi thì số tổng của đợt cũng có thể đổi. Muốn xem phần của một nhân viên, bạn chọn phiếu của họ rồi đọc số thực nhận cạnh tên.',
                },
                'anchor': 'ps-kpis',
                # PLAINWORDS P2a — plain help (tone B).
                'plain': {
                    'en': 'Net pay is the amount the payslip says is due to a person after deductions. Deductions are money taken out of earnings, such as the employee’s share of insurance.\n\nNet total adds the take-home amounts found on the payslips in the selected run for the companies you have open. Filtering the list below leaves that total in place. For example, choosing Need review lets you read just those payslips while the total still covers the run.\n\nThe screen shortens large amounts. M means million and B means billion. A figure of ₫37.0M means about 37,000,000 ₫.',
                    'vi': 'Lương thực nhận là số phải trả cho nhân viên theo phiếu lương sau khi khấu trừ. Khấu trừ là tiền trừ khỏi thu nhập, chẳng hạn phần bảo hiểm nhân viên phải đóng.\n\nTổng thực nhận cộng số thực nhận trên các phiếu thuộc đợt đang chọn, trong phạm vi các công ty bạn đang mở. Khi bạn lọc danh sách bên dưới, con số này vẫn giữ nguyên. Chẳng hạn, chọn Cần xem xét để chỉ đọc các phiếu cần kiểm tra, còn số tổng vẫn tính cho đợt lương.\n\nMàn hình viết gọn các số tiền lớn. M là triệu, B là tỷ. Nếu thấy ₫37.0M thì số tiền vào khoảng 37.000.000 ₫.',
                },
                'example': {
                    'en': "Three people are in the pay run. They will receive 12,000,000 ₫, 10,000,000 ₫ "
                          "and 15,000,000 ₫. Added together that is 37,000,000 ₫, so Net total shows "
                          "₫37.0M. You filter the list to show only An's payslip, and Net total still "
                          "shows ₫37.0M.",
                    'vi': "Đợt lương có ba người. Họ sẽ nhận 12.000.000 ₫, 10.000.000 ₫ và 15.000.000 ₫. "
                          "Cộng lại là 37.000.000 ₫, nên Tổng thực nhận hiển thị ₫37.0M. Bạn lọc danh sách "
                          "để chỉ xem phiếu lương của An, và Tổng thực nhận vẫn hiển thị ₫37.0M.",
                },
                'note_kind': 'mistake',
                'note': {
                    'en': 'If the total surprises you, read the payslips that make it up. Check the selected run, the pay period and the take-home amounts. A total on a payslip tells you what was calculated. To check that money arrived, you need the payment record.',
                    'vi': 'Nếu thấy tổng tiền khác dự kiến, bạn mở các phiếu tạo nên số tổng đó. Kiểm tra đợt lương đã chọn, kỳ lương và số thực nhận. Số trên phiếu cho biết kết quả tính lương. Muốn biết tiền đã về hay chưa, bạn cần kiểm tra chứng từ thanh toán.',
                },
            },
            {
                'key': 'gross_total', 'derived': True,
                'column': {'en': "Gross total", 'vi': "Tổng thu nhập"},
                'from': _PY + ':_slip_totals',
                'how': {
                    'en': 'Gross pay is earnings before deductions. The total adds the amounts marked as gross earnings on the payslips in this run for the companies you have open. A deduction is money taken out of pay.',
                    'vi': 'Tổng thu nhập là thu nhập trước khi khấu trừ. Hệ thống cộng các dòng được xếp vào tổng thu nhập trên các phiếu của đợt này, trong phạm vi các công ty bạn đang mở. Khấu trừ là tiền trừ khỏi thu nhập.',
                },
                'if_changed': {
                    'en': 'Selecting one person or narrowing the list keeps the total for the run on screen. To check one person’s earnings, choose their name and read Salary breakdown.',
                    'vi': 'Khi bạn chọn một người hoặc lọc danh sách, màn hình vẫn hiện số tổng của đợt lương. Để kiểm tra thu nhập của một người, hãy chọn tên họ rồi đọc phần chi tiết lương.',
                },
                'anchor': 'ps-kpis',
                # PLAINWORDS P2a — plain help (tone B).
                'plain': {
                    'en': "Gross pay is what a person has earned before anything is taken out. It is the "
                          "wage plus any extras, such as a lunch allowance, overtime or a bonus.\n\nGross "
                          "total is the gross pay on the payslips of this pay run, added together. Like "
                          "Net total, it counts the whole pay run, even when you have filtered the list, "
                          "and it is written short: ₫160.0M means about 160,000,000 ₫.\n\nAn easy way to "
                          "remember: gross is what staff earn, net is what they receive. The difference "
                          "between Gross total and Net total is the money taken out of their pay, such "
                          "as tax and insurance.",
                    'vi': "Tổng thu nhập là số tiền một người làm ra trước khi bị trừ bất cứ khoản nào. "
                          "Nó gồm lương cộng với các khoản thêm, như phụ cấp ăn trưa, tiền làm thêm giờ "
                          "hay tiền thưởng.\n\nTổng thu nhập ở đây là tổng thu nhập trên các phiếu lương "
                          "của đợt lương này, cộng lại với nhau. Giống Tổng thực nhận, nó tính cả đợt "
                          "lương, kể cả khi bạn đã lọc danh sách, và được viết gọn: ₫160.0M là khoảng "
                          "160.000.000 ₫.\n\nCó một cách dễ nhớ: tổng thu nhập là số nhân viên làm ra, "
                          "thực nhận là số họ nhận được. Phần chênh lệch giữa Tổng thu nhập và Tổng thực "
                          "nhận là số tiền bị trừ khỏi lương của họ, như thuế và bảo hiểm.",
                },
                'example': {
                    'en': "An earns a wage of 15,000,000 ₫ and a lunch allowance of 1,000,000 ₫, so An's "
                          "gross pay is 16,000,000 ₫. Ten people each earn the same, so Gross total "
                          "shows ₫160.0M. After tax and insurance, each of them receives 14,000,000 ₫, "
                          "so Net total shows ₫140.0M. The 20,000,000 ₫ between the two is what was taken "
                          "out.",
                    'vi': "An có lương 15.000.000 ₫ và phụ cấp ăn trưa 1.000.000 ₫, nên tổng thu nhập "
                          "của An là 16.000.000 ₫. Mười người đều có số tiền như vậy, nên Tổng thu nhập "
                          "hiển thị ₫160.0M. Sau khi trừ thuế và bảo hiểm, mỗi người nhận 14.000.000 ₫, "
                          "nên Tổng thực nhận hiển thị ₫140.0M. Khoản 20.000.000 ₫ chênh lệch giữa hai số "
                          "là phần đã bị trừ.",
                },
                'note_kind': 'mistake',
                'note': {
                    'en': 'Gross total includes earnings before money is taken out for items such as tax. Net total shows the take-home amounts on the payslips. Payment is a separate step, so either total may already appear while the employees are still waiting to be paid.',
                    'vi': 'Tổng thu nhập gồm các khoản được hưởng trước khi trừ những khoản như thuế. Tổng thực nhận cộng số phải trả cho nhân viên trên các phiếu lương. Việc thanh toán là một bước riêng nên cả hai số tổng đều có thể đã hiện khi nhân viên còn đang chờ nhận tiền.',
                },
            },
            {
                'key': 'breakdown', 'derived': True,
                'column': {'en': "Salary breakdown", 'vi': "Chi tiết lương"},
                'from': _PY + ':get_slip_detail',
                'how': {
                    'en': 'Each line shows the saved amount for part of this person’s pay calculation. Read the line name, the short code beside it and the amount. A line can be an individual payment, a deduction or a total of other lines.',
                    'vi': 'Mỗi dòng hiện số tiền đã lưu của một phần trong phép tính lương cho nhân viên này. Bạn đọc tên dòng, mã ngắn bên cạnh và số tiền. Một dòng có thể là khoản được hưởng, khoản bị trừ hoặc tổng của các dòng khác.',
                },
                'if_changed': {
                    'en': 'Selecting another person opens that person’s figures. If an amount looks wrong, check the pay rule or the record that supplied it. After the payroll team corrects the source and calculates the payslip again, reopen it to check the same line.',
                    'vi': 'Khi bạn chọn nhân viên khác, màn hình hiện các khoản lương của người đó. Nếu thấy số tiền có vẻ sai, bạn kiểm tra quy tắc tính khoản đó hoặc hồ sơ cung cấp số liệu. Sau khi bộ phận tiền lương sửa nguồn và tính lại phiếu, hãy mở lại để kiểm tra đúng dòng đó.',
                },
                'anchor': 'ps-breakdown',
                # PLAINWORDS P2a — plain help (tone B).
                'plain': {
                    'en': "This is the payslip you picked in the list, line by line. It shows how the "
                          "person's take-home pay was worked out.\n\nEach line has a name, a short code "
                          "and an amount. The names and codes come from the rules of the person's payroll "
                          "scheme, which is the group of staff paid together under the same rules. So "
                          "they differ from one company to another. Usually you see first what was "
                          "earned, then what was taken out, and at the end the take-home pay. An amount "
                          "below zero is shown in red; it is usually money taken out of the pay.\n\nIf "
                          "the box says \"No computed lines yet.\", the pay for this payslip has not been "
                          "worked out.",
                    'vi': "Đây là phiếu lương bạn chọn trong danh sách, từng dòng một. Nó cho thấy lương "
                          "thực nhận của người đó được tính ra như thế nào.\n\nMỗi dòng có một tên, một "
                          "mã ngắn và một số tiền. Tên và mã lấy từ các quy tắc của chương trình lương "
                          "của người đó, tức là nhóm nhân viên được trả lương cùng nhau theo cùng quy tắc. "
                          "Vì vậy chúng khác nhau giữa các công ty. Thường thì bạn thấy trước hết những "
                          "khoản làm ra, sau đó những khoản bị trừ, và cuối cùng là lương thực nhận. Số "
                          "tiền âm (nhỏ hơn 0) được hiển thị màu đỏ; đó thường là khoản bị trừ khỏi "
                          "lương.\n\nNếu ô này ghi \"Chưa có dòng tính toán nào.\", lương của phiếu này "
                          "chưa được tính.",
                },
                'example': {
                    'en': "You pick An's payslip. The lines might read: Basic wage 15,000,000 ₫, lunch "
                          "allowance 1,000,000 ₫, gross pay 16,000,000 ₫, insurance -1,500,000 ₫ in red, "
                          "income tax -500,000 ₫ in red, and net pay 14,000,000 ₫. So An earned "
                          "16,000,000 ₫, 2,000,000 ₫ was taken out, and An receives 14,000,000 ₫.",
                    'vi': "Bạn chọn phiếu lương của An. Các dòng có thể là: Lương cơ bản 15.000.000 ₫, "
                          "phụ cấp ăn trưa 1.000.000 ₫, tổng thu nhập 16.000.000 ₫, bảo hiểm -1.500.000 ₫ "
                          "màu đỏ, thuế thu nhập -500.000 ₫ màu đỏ, và thực nhận 14.000.000 ₫. Vậy An làm "
                          "ra 16.000.000 ₫, bị trừ 2.000.000 ₫, và nhận 14.000.000 ₫.",
                },
                'note_kind': 'do',
                'note': {
                    'en': "You cannot change a line here. If a line is wrong, find out why: either a rule "
                          "in the payroll scheme or a figure in the month's pay data. Correct that, then "
                          "work out the pay run again. The payslip is then worked out afresh.",
                    'vi': "Bạn không sửa được một dòng ở đây. Nếu một dòng sai, hãy tìm nguyên nhân: "
                          "hoặc là một quy tắc trong chương trình lương, hoặc là một số liệu trong dữ liệu "
                          "lương của tháng. Sửa chỗ đó, rồi tính lại đợt lương. Phiếu lương sẽ được tính "
                          "lại từ đầu.",
                },
            },
            {
                'key': 'payslip_count', 'derived': True,
                'from': _PY + ':get_review_head',
                'anchor': 'ps-kpis',
                'note_kind': 'know',
                'column': {
                    'en': 'Payslips',
                    'vi': 'Phiếu lương',
                },
                'plain': {
                    'en': 'This is the number of payslips in the run you have selected for the companies you have open. A payslip shows how one person’s pay was worked out for one period. You can use this number to check how many payslips the run contains before you narrow the list.',
                    'vi': 'Đây là số phiếu thuộc đợt lương đang chọn, trong phạm vi các công ty bạn đang mở. Mỗi phiếu cho biết cách tính lương của một người trong một kỳ. Bạn có thể xem con số này để biết đợt có bao nhiêu phiếu trước khi lọc danh sách.',
                },
                'example': {
                    'en': 'The December run has 40 payslips. You choose Need review and the list shows three. Payslips still shows 40 because the other 37 belong to the same run.',
                    'vi': 'Đợt lương tháng 12 có 40 phiếu. Bạn chọn Cần xem xét thì danh sách còn ba phiếu. Mục Phiếu lương vẫn hiện 40 vì 37 phiếu còn lại cũng thuộc đợt đó.',
                },
                'how': {
                    'en': 'The screen counts the payslip records in the selected run. Each record counts once, including a payslip that has been rejected.',
                    'vi': 'Hệ thống đếm các phiếu lương thuộc đợt đang chọn. Mỗi phiếu được tính một lần, kể cả phiếu đã bị từ chối.',
                },
                'if_changed': {
                    'en': 'Choosing a different run loads its own count. Searching for an employee changes the list below and leaves the run count in place.',
                    'vi': 'Khi bạn chọn đợt khác, hệ thống đếm phiếu của đợt vừa chọn. Tìm tên nhân viên chỉ đổi danh sách bên dưới, số phiếu của đợt vẫn giữ nguyên.',
                },
                'note': {
                    'en': 'This number counts payslips. To check whether one person has a payslip here, look for their name in the list.',
                    'vi': 'Con số này đếm phiếu lương. Muốn biết một người có phiếu trong đợt này hay không, bạn tìm tên người đó trong danh sách.',
                },
            },
            {
                'key': 'hold_count', 'derived': True,
                'from': _PY + ':_held_ids',
                'anchor': 'ps-kpis',
                'note_kind': 'know',
                'column': {
                    'en': 'On hold',
                    'vi': 'Đang giữ lương',
                },
                'plain': {
                    'en': 'This number counts payslips where someone has asked payroll to hold back payment. The payslip stays in the pay run. While the hold is in place, the person is left out of the bank payment file and their payslip email waits.',
                    'vi': 'Con số này đếm các phiếu đã có yêu cầu tạm giữ lương. Phiếu vẫn thuộc đợt lương. Trong thời gian giữ lương, nhân viên chưa được đưa vào tệp chuyển tiền qua ngân hàng và phiếu lương cũng chưa được gửi qua email.',
                },
                'example': {
                    'en': 'The December run has 40 payslips and On hold shows one. Choose On hold to find that payslip. Open it to read the reason for the hold.',
                    'vi': 'Đợt lương tháng 12 có 40 phiếu và mục Đang giữ lương hiện một phiếu. Bạn chọn Đang giữ lương để tìm phiếu đó rồi mở ra xem lý do.',
                },
                'how': {
                    'en': 'The screen counts payslips in the selected run that still have a hold recorded. It checks for a hold separately from the stage of approval.',
                    'vi': 'Hệ thống đếm các phiếu trong đợt đang chọn còn ghi nhận việc giữ lương. Việc kiểm tra giữ lương được thực hiện riêng với việc kiểm tra bước duyệt.',
                },
                'if_changed': {
                    'en': 'Choose On hold to see just those payslips. Selecting this number changes the list. It leaves the hold on the person’s pay in place.',
                    'vi': 'Bạn chọn Đang giữ lương để chỉ xem các phiếu liên quan. Thao tác này lọc danh sách. Lương của người đó vẫn đang bị giữ.',
                },
                'note': {
                    'en': 'Releasing a hold allows the person to be included in a later bank file. The release itself does not transfer their money.',
                    'vi': 'Khi bỏ giữ lương, nhân viên có thể được đưa vào tệp chuyển tiền lần sau. Thao tác bỏ giữ lương chưa chuyển tiền cho nhân viên.',
                },
            },
        ],
        'actions': [],
        'right_now': None,
        'station': 'payslips',
        'tasks': ['sc_payslips'],
        'terms': ['payslip', 'flag', 'net', 'gross'],
    },
}
