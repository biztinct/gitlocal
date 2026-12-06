# -*- coding: utf-8 -*-
"""LEARNREV P5a — screen manifest for People › Employees.

Read by pb_learn's guide; never imported by this module. Plain data only.
The numbers line is worked out per call by `pb.people.get_roster_data`, so every
entry is `derived` from it (or from the JS that opens the row's contract) and is
checked by the truth gate. No "right now" list: the numbers line is already the
screen's own to-do list. Every sentence in English and Vietnamese.
"""

_XML = 'pb_people/static/src/xml/people.xml'
_JS = 'pb_people/static/src/js/people.js'
_ROSTER = 'pb_people/models/pb_people.py:get_roster_data'
_BANK_READER = {
    'label': {'en': "Pay run: people with no bank account, on Home",
              'vi': "Đợt lương: người chưa có tài khoản ngân hàng, trên Trang chủ"},
    'ref': 'pb_dashboard/models/home_data.py:_home_bank_link',
    'via': 'hr.employee.account_number',
}
_ELIGIBLE_READER = {
    'label': {'en': "Who a new pay run includes",
              'vi': "Ai được đưa vào một đợt lương mới"},
    'ref': 'pb_payrun_wizard/models/pb_payrun_wizard.py:_eligible_employees',
    'via': 'hr.contract.state',
}

MANIFESTS = {
    'employees': {
        'model': None,
        'templates': [_XML, _JS],
        'purpose': {
            'en': "See everyone the company employs, whether each person can be paid, "
                  "and open any contract from its row.",
            'vi': "Xem mọi người công ty đang thuê, từng người có trả lương được không, "
                  "và mở hợp đồng ngay từ dòng của họ.",
        },
        'path': {'tag': 'pb_people_hub', 'lens': 'employees'},
        'before': [
            {'screen': 'import',
             'why': {'en': "People usually arrive here from an import of your staff list.",
                     'vi': "Nhân viên thường đến đây từ việc nhập danh sách nhân sự của bạn."}},
        ],
        'after': [
            {'screen': 'runpayroll',
             'why': {'en': "Anyone who is not payroll-ready is computed in a run but not paid.",
                     'vi': "Người chưa sẵn sàng tính lương vẫn được tính trong đợt lương "
                           "nhưng không nhận được tiền."}},
        ],
        'fields': [
            {
                'key': 'not_ready', 'derived': True,
                'column': {'en': "Not payroll-ready", 'vi': "Chưa sẵn sàng tính lương"},
                'from': _ROSTER,
                'how': {
                    'en': "Counts people with no running contract or no bank details. "
                          "Press it to list only them; press it again for everyone.",
                    'vi': "Đếm những người chưa có hợp đồng đang hiệu lực hoặc chưa có thông "
                          "tin ngân hàng. Bấm vào để chỉ liệt kê họ; bấm lần nữa để xem "
                          "mọi người.",
                },
                'if_changed': {
                    'en': "Read-only. It drops when a contract becomes running or bank "
                          "details are added.",
                    'vi': "Chỉ xem. Con số giảm khi một hợp đồng trở thành đang hiệu lực "
                          "hoặc khi thêm thông tin ngân hàng.",
                },
                'used_by': [_BANK_READER, _ELIGIBLE_READER],
                'anchor': 'pe-kpis',
                # PLAINWORDS P1 — plain help (tone B, provisional; S2).
                'plain': {
                    'en': "The number of staff you cannot pay yet, because something is missing.\n\nTwo "
                          "things must be in place before a person can be paid. First, a contract that "
                          "has started, because the contract holds their wage. Second, their bank "
                          "details, because that is where the money is sent. If either one is missing, "
                          "the person is counted here.\n\nPress the number to see who they are. Press it "
                          "again to see everyone.",
                    'vi': "Số nhân viên bạn chưa trả lương được, vì còn thiếu một thứ gì đó.\n\nCần có "
                          "đủ hai thứ trước khi trả lương cho một người. Thứ nhất, một hợp đồng đã bắt "
                          "đầu, vì hợp đồng ghi mức lương của họ. Thứ hai, thông tin ngân hàng của họ, "
                          "vì tiền sẽ được chuyển vào đó. Nếu thiếu một trong hai, người đó được đếm ở "
                          "đây.\n\nBấm vào con số để xem đó là những ai. Bấm lần nữa để xem lại mọi "
                          "người.",
                },
                'example': {
                    'en': "The number is 4. You press it. You see Chi, who has no bank details, and "
                          "Dũng, Giang and Hà, whose contracts have not started yet. You add Chi's bank "
                          "account, and the number goes down to 3.",
                    'vi': "Con số là 4. Bạn bấm vào. Bạn thấy Chi, người chưa có thông tin ngân hàng, và "
                          "Dũng, Giang, Hà, những người có hợp đồng chưa bắt đầu. Bạn thêm tài khoản "
                          "ngân hàng cho Chi, và con số giảm xuống 3.",
                },
                'note_kind': 'mistake',
                'note': {
                    'en': "Do not run payroll before you have looked at this list. A person whose "
                          "contract has not started will be left out, and will not be paid.",
                    'vi': "Đừng chạy lương trước khi xem danh sách này. Một người có hợp đồng chưa bắt "
                          "đầu sẽ bị bỏ ra ngoài, và sẽ không được trả lương.",
                },
            },
            {
                'key': 'ready_share', 'derived': True,
                'column': {'en': "Payroll-ready", 'vi': "Sẵn sàng tính lương"},
                'from': _ROSTER,
                'how': {
                    'en': "The share of people with bank details on file. A row's tick "
                          "also needs a running contract, so this can read higher.",
                    'vi': "Tỷ lệ người đã có thông tin ngân hàng. Dấu tích trên mỗi dòng còn "
                          "cần hợp đồng đang hiệu lực, nên con số này có thể cao hơn.",
                },
                'if_changed': {
                    'en': "Read-only. It rises as bank details are added.",
                    'vi': "Chỉ xem. Con số tăng khi thông tin ngân hàng được thêm vào.",
                },
                'used_by': [_BANK_READER],
                'anchor': 'pe-kpis',
                # PLAINWORDS P1 — plain help (tone B, provisional; S2).
                'plain': {
                    'en': "This shows how many of your staff have bank details saved, as a percentage. "
                          "100% means everyone has them.",
                    'vi': "Phần này cho thấy bao nhiêu phần trăm nhân viên của bạn đã lưu thông tin ngân "
                          "hàng. 100% nghĩa là ai cũng có.",
                },
                'example': {
                    'en': "You have 50 staff. 46 of them have a bank account saved. 46 out of 50 is 92%, "
                          "so Payroll-ready shows 92%.",
                    'vi': "Bạn có 50 nhân viên. 46 người trong số đó đã lưu tài khoản ngân hàng. 46 trên "
                          "50 là 92%, nên Sẵn sàng tính lương hiển thị 92%.",
                },
                'note_kind': 'know',
                'note': {
                    'en': "This number looks at bank details only. The tick beside each person's name "
                          "checks two things: bank details and a contract that has started. So you may "
                          "see 92% here but fewer ticks in the list.",
                    'vi': "Con số này chỉ xét thông tin ngân hàng. Dấu tích cạnh tên mỗi người kiểm tra "
                          "hai thứ: thông tin ngân hàng và một hợp đồng đã bắt đầu. Vì vậy bạn có thể "
                          "thấy 92% ở đây nhưng ít dấu tích hơn trong danh sách.",
                },
            },
            {
                'key': 'headcount', 'derived': True,
                'column': {'en': "Headcount", 'vi': "Số lượng nhân sự"},
                'from': _ROSTER,
                'how': {
                    'en': "Everyone active in your companies, not only the people listed "
                          "below. The list shows the first 240.",
                    'vi': "Mọi người đang làm việc trong các công ty của bạn, không chỉ những "
                          "người được liệt kê bên dưới. Danh sách hiển thị 240 người đầu.",
                },
                'if_changed': {
                    'en': "Read-only. Add an employee or archive one to change it.",
                    'vi': "Chỉ xem. Hãy thêm hoặc lưu trữ một nhân viên để thay đổi nó.",
                },
                'anchor': 'pe-kpis',
                # PLAINWORDS P1 — plain help (tone B, provisional; S2).
                'plain': {
                    'en': "The number of people who work for you now. It counts everyone in all your "
                          "companies in Payobook.\n\nThe list under it shows only the first 240 people, "
                          "to keep the page fast. The number still counts everybody.",
                    'vi': "Số người đang làm việc cho bạn hiện nay. Nó đếm mọi người trong tất cả các "
                          "công ty của bạn trên Payobook.\n\nDanh sách bên dưới chỉ hiện 240 người đầu "
                          "tiên, để trang chạy nhanh. Con số vẫn đếm đủ mọi người.",
                },
                'example': {
                    'en': "180 people work at head office and 95 at the warehouse. Headcount shows 275. "
                          "The list shows 240 of them. Use the search box to find anyone else.",
                    'vi': "180 người làm ở văn phòng chính và 95 người ở nhà kho. Số lượng nhân sự hiển "
                          "thị 275. Danh sách hiện 240 người trong số đó. Hãy dùng ô tìm kiếm để tìm "
                          "những người còn lại.",
                },
                'note_kind': 'know',
                'note': {
                    'en': "The number goes up when you add a new employee. It goes down when you archive "
                          "someone who has left.",
                    'vi': "Con số tăng lên khi bạn thêm một nhân viên mới. Nó giảm xuống khi bạn lưu trữ "
                          "một người đã nghỉ việc.",
                },
            },
            {
                'key': 'running', 'derived': True,
                'column': {'en': "Running contracts", 'vi': "Hợp đồng đang hiệu lực"},
                'from': _ROSTER,
                'how': {
                    'en': "Contracts that are running now, counted over every contract. "
                          "Press it to list the people who have one.",
                    'vi': "Các hợp đồng đang hiệu lực, đếm trên mọi hợp đồng. Bấm vào để "
                          "liệt kê những người có hợp đồng đó.",
                },
                'if_changed': {
                    'en': "Read-only. It follows each contract's status.",
                    'vi': "Chỉ xem. Con số thay đổi theo trạng thái của từng hợp đồng.",
                },
                'used_by': [
                    _ELIGIBLE_READER,
                    {'label': {'en': "The Contracts board's running count",
                               'vi': "Số hợp đồng đang hiệu lực trên bảng Hợp đồng"},
                     'ref': 'pb_contracts/models/pb_contracts.py:get_board',
                     'via': 'hr.contract.state'},
                ],
                'anchor': 'pe-kpis',
                # PLAINWORDS P1 — plain help (tone B, provisional; S2).
                'plain': {
                    'en': "A contract is the agreement between your company and one employee. It says "
                          "when they start, when they finish, and what they are paid.\n\nA running "
                          "contract is one that has started and has not finished. In other words, it is "
                          "in use today. This number counts them. Press it to see the people.\n\nThis is "
                          "important: when you run payroll, the system pays only the people who have a "
                          "running contract.",
                    'vi': "Hợp đồng là thỏa thuận giữa công ty bạn và một nhân viên. Nó ghi khi nào họ "
                          "bắt đầu, khi nào họ kết thúc, và họ được trả bao nhiêu.\n\nMột hợp đồng đang "
                          "hiệu lực là hợp đồng đã bắt đầu và chưa kết thúc. Nói cách khác, nó đang được "
                          "dùng hôm nay. Con số này đếm các hợp đồng đó. Bấm vào để xem những người có "
                          "hợp đồng.\n\nĐiều này quan trọng: khi bạn chạy lương, hệ thống chỉ trả lương "
                          "cho những người có hợp đồng đang hiệu lực.",
                },
                'example': {
                    'en': "You have 275 staff. 268 have a contract in use today. 5 are new and their "
                          "contracts start next month. 2 had contracts that finished last week. Running "
                          "contracts shows 268.",
                    'vi': "Bạn có 275 nhân viên. 268 người có hợp đồng đang dùng hôm nay. 5 người mới "
                          "vào và hợp đồng của họ bắt đầu từ tháng sau. 2 người có hợp đồng đã kết thúc "
                          "tuần trước. Hợp đồng đang hiệu lực hiển thị 268.",
                },
                'note_kind': 'mistake',
                'note': {
                    'en': "Do not think everyone on the list will be paid. The other 7 people will not "
                          "be paid until their contract starts or you renew it.",
                    'vi': "Đừng nghĩ rằng ai có trong danh sách cũng sẽ được trả lương. 7 người còn lại "
                          "sẽ không được trả lương cho đến khi hợp đồng của họ bắt đầu hoặc bạn gia hạn "
                          "nó.",
                },
            },
            {
                'key': 'expiring', 'derived': True,
                'column': {'en': "Expiring within 30 days",
                           'vi': "Hết hạn trong 30 ngày"},
                'from': _ROSTER,
                'how': {
                    'en': "Running contracts whose end date falls in the next 30 days. "
                          "Each person's row also shows the days left.",
                    'vi': "Các hợp đồng đang hiệu lực có ngày kết thúc trong 30 ngày tới. "
                          "Dòng của mỗi người cũng hiện số ngày còn lại.",
                },
                'if_changed': {
                    'en': "Read-only. Renew or end the contract; the count follows its "
                          "end date.",
                    'vi': "Chỉ xem. Hãy gia hạn hoặc kết thúc hợp đồng; con số theo ngày "
                          "kết thúc của nó.",
                },
                'used_by': [
                    {'label': {'en': "The Contracts board's ending-soon count",
                               'vi': "Số hợp đồng sắp hết hạn trên bảng Hợp đồng"},
                     'ref': 'pb_contracts/models/pb_contracts.py:get_board',
                     'via': 'hr.contract.date_end'},
                ],
                'anchor': 'pe-kpis',
                # PLAINWORDS P1 — plain help (tone B, provisional; S2).
                'plain': {
                    'en': "The number of contracts that will finish in the next 30 days. Each of these "
                          "people also has a note on their row that says how many days are left.\n\nIt "
                          "is a reminder, so you have time to renew a contract before it finishes.",
                    'vi': "Số hợp đồng sẽ kết thúc trong 30 ngày tới. Dòng của mỗi người này còn có một "
                          "ghi chú cho biết còn bao nhiêu ngày.\n\nĐây là lời nhắc, để bạn có thời gian "
                          "gia hạn hợp đồng trước khi nó kết thúc.",
                },
                'example': {
                    'en': "Today is 6 December. Lan's contract finishes on 20 December. That is 14 days "
                          "from now, so Lan is counted. Minh's finishes on 2 January, 27 days from now, "
                          "so Minh is counted too. A contract that finishes on 15 January is not counted "
                          "yet.",
                    'vi': "Hôm nay là ngày 6/12. Hợp đồng của Lan kết thúc ngày 20/12. Tức là còn 14 "
                          "ngày, nên Lan được đếm. Hợp đồng của Minh kết thúc ngày 2/1, còn 27 ngày, nên "
                          "Minh cũng được đếm. Một hợp đồng kết thúc ngày 15/1 thì chưa được đếm.",
                },
                'note_kind': 'mistake',
                'note': {
                    'en': "Forgetting to renew. When a contract finishes, the person no longer has a "
                          "running contract, so they are left out of the next pay run.",
                    'vi': "Quên gia hạn. Khi hợp đồng kết thúc, người đó không còn hợp đồng đang hiệu "
                          "lực, nên họ bị bỏ ra khỏi đợt lương tiếp theo.",
                },
            },
            {
                'key': 'wage', 'derived': True,
                'column': {'en': "Monthly wage", 'vi': "Lương hàng tháng"},
                'from': _ROSTER,
                'how': {
                    'en': "The wages of all running contracts added up, shown in short "
                          "form such as 1.2B.",
                    'vi': "Tổng lương của mọi hợp đồng đang hiệu lực, hiển thị dạng rút "
                          "gọn như 1,2B.",
                },
                'if_changed': {
                    'en': "Read-only. It follows the wage on each contract.",
                    'vi': "Chỉ xem. Con số thay đổi theo mức lương trên từng hợp đồng.",
                },
                'used_by': [
                    {'label': {'en': "The Contracts board's wage total",
                               'vi': "Tổng lương trên bảng Hợp đồng"},
                     'ref': 'pb_contracts/models/pb_contracts.py:get_board',
                     'via': 'hr.contract.wage'},
                ],
                'anchor': 'pe-kpis',
                # PLAINWORDS P1 — plain help (tone B, provisional; S2).
                'plain': {
                    'en': "The wages of all your staff with a running contract, added together. It gives "
                          "you a quick idea of how much the company pays in wages each month.\n\nBig "
                          "numbers are written short to fit. M means million and B means billion. So 55M "
                          "is 55,000,000 and 1.2B is 1,200,000,000.",
                    'vi': "Tổng lương của tất cả nhân viên có hợp đồng đang hiệu lực, cộng lại với nhau. "
                          "Nó cho bạn biết nhanh công ty trả bao nhiêu tiền lương mỗi tháng.\n\nNhững số "
                          "lớn được viết gọn cho vừa chỗ. M nghĩa là triệu và B nghĩa là tỷ. Vậy 55M là "
                          "55.000.000 và 1,2B là 1.200.000.000.",
                },
                'example': {
                    'en': "Three people have wages of 15,000,000 ₫, 20,000,000 ₫ and 20,000,000 ₫. Added "
                          "together that is 55,000,000 ₫. Monthly wage shows 55M.",
                    'vi': "Ba người có lương 15.000.000 ₫, 20.000.000 ₫ và 20.000.000 ₫. Cộng lại là "
                          "55.000.000 ₫. Lương hàng tháng hiển thị 55M.",
                },
                'note_kind': 'know',
                'note': {
                    'en': "This is wages only. It does not include extras such as allowances and "
                          "overtime, or the insurance the company pays for its staff. So the real cost "
                          "of payroll is higher.",
                    'vi': "Đây chỉ là lương. Nó không gồm các khoản thêm như phụ cấp và làm thêm giờ, "
                          "hay tiền bảo hiểm công ty đóng cho nhân viên. Vì vậy chi phí lương thực tế "
                          "cao hơn.",
                },
            },
            {
                'key': 'contract_button', 'derived': True,
                'info': False,
                'column': {'en': "Contract", 'vi': "Hợp đồng"},
                'from': _JS + ':openContract',
                'how': {
                    'en': "Shown on a row when the person has a contract and you may open "
                          "contracts. It opens that contract in a side panel.",
                    'vi': "Hiện trên dòng khi người đó có hợp đồng và bạn được mở hợp đồng. "
                          "Nó mở hợp đồng ấy trong một khung bên cạnh.",
                },
                'if_changed': {
                    'en': "Nothing is saved from the panel until you press Save there.",
                    'vi': "Không có gì được lưu từ khung đó cho đến khi bạn bấm Lưu ở đó.",
                },
                'anchor': 'pe-rowcontract',
                # PLAINWORDS P1 — plain help (tone B, provisional; S2).
                'plain': {
                    'en': "A button beside a person's name. Press it to see that person's "
                          "contract.\n\nThe contract opens at the side of the screen. The list stays "
                          "where it is, so you do not lose your place. You see this button only if the "
                          "person has a contract and you are allowed to look at contracts.",
                    'vi': "Một nút cạnh tên một người. Bấm vào để xem hợp đồng của người đó.\n\nHợp đồng "
                          "mở ra ở một bên màn hình. Danh sách vẫn ở nguyên chỗ, nên bạn không bị mất "
                          "chỗ đang xem. Bạn chỉ thấy nút này nếu người đó có hợp đồng và bạn được phép "
                          "xem hợp đồng.",
                },
                'example': {
                    'en': "You want to check An's wage before you run payroll. You press Contract beside "
                          "An's name. The contract opens at the side and shows the wage, the start date "
                          "and the payroll scheme. You close it, and you are back on the list.",
                    'vi': "Bạn muốn kiểm tra lương của An trước khi chạy lương. Bạn bấm Hợp đồng cạnh "
                          "tên An. Hợp đồng mở ra ở bên cạnh và cho thấy mức lương, ngày bắt đầu và "
                          "chương trình lương. Bạn đóng lại, và bạn quay về danh sách.",
                },
                'note_kind': 'know',
                'note': {
                    'en': "If you change something in the contract, press Save there. Nothing is saved "
                          "until you do.",
                    'vi': "Nếu bạn đổi gì đó trong hợp đồng, hãy bấm Lưu ở đó. Không có gì được lưu cho "
                          "đến khi bạn bấm.",
                },
            },
        ],
        # The screen's buttons (Contract, Select, Add employee, Bulk update) act
        # in the browser or open other screens; none calls a server method of
        # its own, so there is nothing to list here. Add employee opens the
        # guided Add employee screen (pb_new_hire, seven steps) where that
        # module is installed, else the older three-step window.
        'actions': [],
        'right_now': None,
        'station': 'employees',
        'tasks': ['sc_people'],
        'terms': ['contract', 'headcount', 'payrollReady'],
    },
}
