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
                    'en': "A payslip is flagged when take-home pay is zero or below, or "
                          "moved more than the set share (30% unless changed) against "
                          "the person's last payslip on the same scheme. The reason is "
                          "written under the name.",
                    'vi': "Một phiếu lương bị gắn cờ khi thực nhận bằng không hoặc âm, "
                          "hoặc thay đổi quá mức đã đặt (30% nếu chưa đổi) so với phiếu "
                          "lương trước của người đó trong cùng chương trình lương. Lý do "
                          "được ghi dưới tên.",
                },
                'if_changed': {
                    'en': "Read-only. A flag is a question, not an error: read the "
                          "payslip, then sample a few ordinary ones too.",
                    'vi': "Chỉ xem. Cờ là một câu hỏi, không phải một lỗi: hãy đọc phiếu "
                          "lương đó, rồi lấy mẫu thêm vài phiếu bình thường.",
                },
                # LEARNREV P2: the "Need review" count in the glance strip is
                # always drawn; ps-why appears only for a flagged payslip.
                'anchor': 'ps-kpis',
                # PLAINWORDS P2a — plain help (tone B).
                'plain': {
                    'en': "A payslip is the page that shows one person's pay for the month. After the "
                          "system works out everyone's pay, it looks for payslips that seem surprising. "
                          "This number counts them, so you know which ones to look at first.\n\nA "
                          "payslip counts here for one of these reasons. The person would receive "
                          "nothing at all, or less than nothing. Or their take-home pay, which is the "
                          "money they actually receive, is more than 30% higher or lower than on their "
                          "last payslip in the same payroll scheme. A payroll scheme is the group of "
                          "staff that is paid together under the same rules. If your company puts a "
                          "person's pay on hold, that payslip is counted here too.\n\nThe reason is "
                          "written under the person's name in the list. Press the number to see only "
                          "these payslips.",
                    'vi': "Phiếu lương là trang cho thấy lương trong tháng của một người. Sau khi hệ "
                          "thống tính lương cho mọi người, nó tìm những phiếu lương có vẻ bất thường. Con "
                          "số này đếm các phiếu đó, để bạn biết nên xem phiếu nào trước.\n\nMột phiếu "
                          "lương được đếm ở đây vì một trong các lý do sau. Người đó sẽ không nhận được "
                          "gì, hoặc nhận số âm. Hoặc lương thực nhận của họ, tức là số tiền họ thật sự "
                          "nhận, cao hơn hay thấp hơn quá 30% so với phiếu lương trước của họ trong cùng "
                          "chương trình lương. Chương trình lương là nhóm nhân viên được trả lương cùng "
                          "nhau theo cùng quy tắc. Nếu công ty bạn giữ lại lương của một người, phiếu "
                          "lương đó cũng được đếm ở đây.\n\nLý do được ghi dưới tên người đó trong danh "
                          "sách. Bấm vào con số để chỉ xem những phiếu lương này.",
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
                    'en': "This is not an error message. Most flagged payslips are correct; the system "
                          "is only asking whether you know why. A new joiner is never counted for a "
                          "change, because they have no earlier payslip to compare with. Your company can "
                          "change the 30%, or switch this check off with 0, in Settings under Pay run "
                          "review.",
                    'vi': "Đây không phải thông báo lỗi. Hầu hết phiếu lương bị gắn cờ đều đúng; hệ "
                          "thống chỉ hỏi bạn có biết lý do không. Người mới vào làm không bao giờ bị đếm "
                          "vì thay đổi, vì họ chưa có phiếu lương trước để so sánh. Công ty bạn có thể "
                          "đổi mức 30%, hoặc tắt việc kiểm tra này bằng số 0, trong Cài đặt, mục Soát xét "
                          "đợt lương.",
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
                    'en': "Each payslip follows its run: draft when computed, waiting "
                          "once the run is submitted, done when the run is approved.",
                    'vi': "Mỗi phiếu lương đi theo đợt lương của nó: nháp khi được tính, "
                          "chờ khi đợt lương được gửi, hoàn tất khi đợt lương được phê "
                          "duyệt.",
                },
                'if_changed': {
                    'en': "Payslips are approved as a run, never one by one: submit the "
                          "run from the Runs board.",
                    'vi': "Phiếu lương được phê duyệt theo cả đợt, không bao giờ từng "
                          "phiếu: hãy gửi đợt lương từ bảng Các đợt lương.",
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
                    'en': "The take-home pay of the payslips in this run, added up.",
                    'vi': "Tổng thực nhận của các phiếu lương trong đợt này.",
                },
                'if_changed': {
                    'en': "Read-only. It follows the payslips.",
                    'vi': "Chỉ xem. Nó thay đổi theo các phiếu lương.",
                },
                'anchor': 'ps-kpis',
                # PLAINWORDS P2a — plain help (tone B).
                'plain': {
                    'en': "Net pay, or take-home pay, is the money a person really receives, after "
                          "things such as tax and insurance have been taken out of their pay.\n\nNet "
                          "total is the take-home pay on the payslips of this pay run, added together. "
                          "The system adds it up for you. It always counts the whole pay run, even when "
                          "you have filtered the list below.\n\nTo fit, the number is written short: M "
                          "means million and B means billion. So ₫37.0M is about 37,000,000 ₫.",
                    'vi': "Lương thực nhận là số tiền một người thật sự nhận được, sau khi các khoản như "
                          "thuế và bảo hiểm đã bị trừ khỏi lương của họ.\n\nTổng thực nhận là tiền thực "
                          "nhận trên các phiếu lương của đợt lương này, cộng lại với nhau. Hệ thống tự "
                          "cộng cho bạn. Nó luôn tính cả đợt lương, kể cả khi bạn đã lọc danh sách bên "
                          "dưới.\n\nĐể vừa chỗ, con số được viết gọn: M là triệu và B là tỷ. Vậy ₫37.0M "
                          "là khoảng 37.000.000 ₫.",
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
                    'en': "You cannot fix this number here. If it looks wrong, one or more payslips are "
                          "wrong. Start with the ones under Need review. Correct the rule or the pay "
                          "figures behind the wrong payslip, then work out the pay run again, and this "
                          "number corrects itself.",
                    'vi': "Bạn không sửa được con số này ở đây. Nếu nó có vẻ sai, tức là một hay vài "
                          "phiếu lương bị sai. Hãy bắt đầu từ các phiếu trong Cần xem xét. Sửa quy tắc "
                          "hoặc số liệu lương đứng sau phiếu lương sai, rồi tính lại đợt lương, và con số "
                          "này sẽ tự đúng lại.",
                },
            },
            {
                'key': 'gross_total', 'derived': True,
                'column': {'en': "Gross total", 'vi': "Tổng thu nhập"},
                'from': _PY + ':_slip_totals',
                'how': {
                    'en': "The gross pay of the payslips in this run, added up.",
                    'vi': "Tổng thu nhập của các phiếu lương trong đợt này.",
                },
                'if_changed': {
                    'en': "Read-only. It follows the payslips.",
                    'vi': "Chỉ xem. Nó thay đổi theo các phiếu lương.",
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
                    'en': "Reading Gross total as the money that leaves the company's bank. Staff "
                          "receive the Net total. The money taken out, such as tax and insurance, does "
                          "not go to them.",
                    'vi': "Hiểu Tổng thu nhập là số tiền rời khỏi tài khoản ngân hàng của công ty. Nhân "
                          "viên nhận Tổng thực nhận. Số tiền bị trừ, như thuế và bảo hiểm, không đến tay "
                          "họ.",
                },
            },
            {
                'key': 'breakdown', 'derived': True,
                'column': {'en': "Salary breakdown", 'vi': "Chi tiết lương"},
                'from': _PY + ':get_slip_detail',
                'how': {
                    'en': "Every line of the selected payslip with its code: the "
                          "working behind its net pay.",
                    'vi': "Mọi dòng của phiếu lương đang chọn kèm mã của nó: phần tính "
                          "toán đứng sau lương thực nhận.",
                },
                'if_changed': {
                    'en': "Read-only. A wrong line is fixed in the scheme or the pay "
                          "data, then the run is recomputed.",
                    'vi': "Chỉ xem. Một dòng sai được sửa trong chương trình lương hoặc "
                          "dữ liệu lương, rồi tính lại đợt lương.",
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
        ],
        'actions': [],
        'right_now': None,
        'station': 'payslips',
        'tasks': ['sc_payslips'],
        'terms': ['payslip', 'flag', 'net', 'gross'],
    },
}
