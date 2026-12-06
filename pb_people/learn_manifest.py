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
        'templates': [_XML, _JS, 'pb_employee_vault/static/src/xml/employee_360.xml'],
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
            {'key': 'profile_wage',
             'column': {'en': 'Monthly wage', 'vi': 'Lương hàng tháng'},
             'derived': True,
             'anchor': 'pe-profile-tiles',
             'plain': {'en': 'Here you can see the wage written in this person’s current contract. A contract is the '
                             'agreement between the employee and the company about their work and pay.',
                       'vi': 'Ô này cho bạn biết mức lương ghi trong hợp đồng hiện tại của nhân viên. Hợp đồng là thỏa '
                             'thuận giữa nhân viên và công ty về công việc và tiền lương.'},
             'example': {'en': 'An’s contract says 15,000,000 ₫ a month. His December payslip also includes a bonus. You '
                               'still see 15,000,000 ₫ here because the bonus did not change his contract.',
                         'vi': 'Hợp đồng của An ghi mức lương 15.000.000 ₫ mỗi tháng. Phiếu lương tháng 12 của An có '
                               'thêm tiền thưởng. Ô này vẫn hiện 15.000.000 ₫ vì mức lương trong hợp đồng vẫn như cũ.'},
             'note_kind': 'know',
             'note': {'en': 'A row of dots means the amount is hidden from you. It gives you no information about how '
                            'much the person earns.',
                      'vi': 'Nếu bạn thấy một hàng dấu chấm, bạn không có quyền xem số tiền. Bạn không thể dựa vào các '
                            'dấu chấm để biết người này được trả bao nhiêu.'},
             'how': {'en': 'The panel reads the wage from the employee’s current contract. Your access decides whether '
                           'you can see the amount.',
                     'vi': 'Bảng này lấy mức lương từ hợp đồng hiện tại của nhân viên. Bạn có xem được số tiền hay không '
                           'tùy vào quyền truy cập của bạn.'},
             'if_changed': {'en': 'If the wage on the current contract changes, you see the new amount the next '
                                   'time you open Profile.',
                             'vi': 'Khi mức lương trong hợp đồng hiện tại thay đổi, bạn sẽ thấy mức mới vào lần sau '
                                   'khi mở hồ sơ.'},
             'from': 'pb_people/models/pb_people.py:get_employee_detail'},
            {'key': 'profile_department',
             'column': {'en': 'Department', 'vi': 'Phòng ban'},
             'derived': True,
             'anchor': 'pe-profile-tiles',
             'plain': {'en': 'Use this to see which part of the company the employee belongs to. This is the department '
                             'saved on their employee record.',
                       'vi': 'Bạn xem ở đây để biết nhân viên thuộc bộ phận nào trong công ty. Đây là phòng ban đã ghi '
                             'trong hồ sơ của họ.'},
             'example': {'en': 'An and Bình both work at Payobook Foods. An’s record says Packing and Bình’s says Sales. '
                               'Open An’s profile and you see Packing.',
                         'vi': 'An và Bình cùng làm việc ở Payobook Foods. Hồ sơ của An ghi bộ phận Đóng gói, còn hồ sơ '
                               'của Bình ghi bộ phận Kinh doanh. Khi mở hồ sơ của An, bạn sẽ thấy Đóng gói.'},
             'note_kind': 'know',
             'note': {'en': 'When no department has been chosen, the panel shows the employee as unassigned.',
                      'vi': 'Nếu chưa ai chọn phòng ban cho nhân viên, ô này cho biết họ chưa được xếp vào phòng ban '
                            'nào.'},
             'how': {'en': 'The name comes from the department selected for this person.',
                     'vi': 'Tên này lấy từ phòng ban đã chọn cho nhân viên.'},
             'if_changed': {'en': 'If Lan moves from Sales to Packing, her profile shows Packing once her employee '
                                   'record has been updated.',
                             'vi': 'Nếu Lan chuyển từ Kinh doanh sang Đóng gói, hồ sơ của Lan sẽ hiện Đóng gói sau '
                                   'khi thông tin phòng ban được cập nhật.'},
             'from': 'pb_people/models/pb_people.py:get_employee_detail'},
            {'key': 'profile_manager',
             'column': {'en': 'Manager', 'vi': 'Quản lý'},
             'derived': True,
             'anchor': 'pe-profile-tiles',
             'plain': {'en': 'This is the person the employee reports to. Look here when you need the name of their '
                             'manager.',
                       'vi': 'Đây là người quản lý trực tiếp của nhân viên. Khi cần biết nhân viên báo cáo cho ai, bạn '
                             'xem tên ở đây.'},
             'example': {'en': 'Lan manages Minh. Lan’s name appears under Manager when you open Minh’s profile.',
                         'vi': 'Lan quản lý Minh. Khi mở hồ sơ của Minh, bạn sẽ thấy tên Lan ở ô Quản lý.'},
             'note_kind': 'know',
             'note': {'en': 'A dash means there is no manager recorded here. It does not tell you who else you should '
                            'contact.',
                      'vi': 'Dấu gạch ngang cho biết hồ sơ chưa ghi người quản lý. Bạn chưa thể dựa vào ô này để biết '
                            'nên liên hệ với ai.'},
             'how': {'en': 'The panel reads the manager’s name from the employee record.',
                     'vi': 'Bảng này lấy tên người quản lý từ hồ sơ nhân viên.'},
             'if_changed': {'en': 'If someone else takes over as manager, update the employee record. The new '
                                   'manager’s name will then appear here.',
                             'vi': 'Nếu nhân viên đổi quản lý, hãy cập nhật người quản lý trong hồ sơ nhân viên. '
                                   'Sau đó bạn sẽ thấy tên người quản lý mới ở đây.'},
             'from': 'pb_people/models/pb_people.py:get_employee_detail'},
            {'key': 'profile_cost',
             'column': {'en': 'Cost centre', 'vi': 'Trung tâm chi phí'},
             'derived': True,
             'anchor': 'pe-profile-tiles',
             'plain': {'en': 'A cost centre is a name or code your company uses to group costs. Look here to see the one '
                             'written on this person’s current contract.',
                       'vi': 'Trung tâm chi phí là tên hoặc mã công ty dùng để nhóm các khoản chi. Bạn xem ở đây để biết '
                             'hợp đồng hiện tại của nhân viên ghi trung tâm chi phí nào.'},
             'example': {'en': 'Chi’s contract says Warehouse. When you open Chi’s profile, you see Warehouse under Cost '
                               'centre.',
                         'vi': 'Hợp đồng của Chi ghi Kho hàng. Khi bạn mở hồ sơ của Chi, ô Trung tâm chi phí hiện Kho '
                               'hàng.'},
             'note_kind': 'know',
             'note': {'en': 'The tile appears only when the current contract supplies a value. You may see it for one '
                            'person and see no tile for another.',
                      'vi': 'Ô này chỉ xuất hiện khi hợp đồng hiện tại có ghi trung tâm chi phí. Vì vậy bạn có thể thấy '
                            'ô này ở hồ sơ người này nhưng không thấy ở hồ sơ người khác.'},
             'how': {'en': 'The panel reads the cost centre from the current contract.',
                     'vi': 'Bảng này lấy trung tâm chi phí từ hợp đồng hiện tại.'},
             'if_changed': {'en': 'If the cost centre is removed from the contract, this tile disappears the next '
                                   'time you open the profile.',
                             'vi': 'Nếu hợp đồng không còn ghi trung tâm chi phí, lần sau khi bạn mở hồ sơ, ô này '
                                   'sẽ không xuất hiện.'},
             'from': 'pb_employee_vault/models/pb_people_360.py:_costcenter'},
            {'key': 'profile_joined',
             'column': {'en': 'Joined', 'vi': 'Đã tham gia'},
             'derived': True,
             'anchor': 'pe-profile-tiles',
             'plain': {'en': 'This is the best date the employee record can give you for when the person joined. Check '
                             'where it came from if the exact day matters.',
                       'vi': 'Đây là ngày vào làm mà bảng xác định được từ thông tin trong hồ sơ nhân viên. Nếu cần biết '
                             'chính xác ngày đầu tiên đi làm, bạn hãy kiểm tra ngày này lấy từ đâu.'},
             'example': {'en': 'Lan joined on 1 December 2026. You add her record on 5 December and enter 1 December as '
                               'her joining date. Joined shows 1 December.',
                         'vi': 'Lan bắt đầu làm việc ngày 1/12/2026. Ngày 5/12 bạn thêm hồ sơ và ghi ngày vào làm là '
                               '1/12. Ô này hiện ngày 1/12.'},
             'note_kind': 'know',
             'note': {'en': 'If the record has no joining date and no contract start date, you may see the day someone '
                            'created the employee record. The person may have started earlier.',
                      'vi': 'Nếu hồ sơ không có ngày vào làm và cũng không có ngày bắt đầu hợp đồng, bạn có thể thấy '
                            'ngày tạo hồ sơ. Nhân viên có thể đã đi làm từ trước đó.'},
             'how': {'en': 'The panel first looks for the recorded joining date. Next it looks for the first contract '
                           'date, then the earliest start date among the contracts. Its last choice is the day the '
                           'record was created.',
                     'vi': 'Bảng này tìm ngày vào làm đã ghi trước tiên. Nếu thiếu, bảng dùng ngày hợp đồng đầu tiên '
                           'trong hồ sơ, rồi mới tìm ngày bắt đầu sớm nhất trong các hợp đồng. Cuối cùng, bảng dùng ngày '
                           'tạo hồ sơ.'},
             'if_changed': {'en': 'The panel also uses this date for Tenure, the length of time the person has '
                                   'worked here. Correcting the joining date can change both figures.',
                             'vi': 'Bảng cũng dùng ngày này để tính thâm niên, tức thời gian nhân viên đã làm việc '
                                   'tại công ty. Khi sửa ngày vào làm, bạn có thể thấy cả ngày và thâm niên thay '
                                   'đổi.'},
             'from': 'pb_people/models/pb_people.py:_join_date'},
            {'key': 'profile_email',
             'column': {'en': 'Email', 'vi': 'Email'},
             'derived': True,
             'anchor': 'pe-profile-tiles',
             'plain': {'en': 'Look here for the email address recorded for work. Use it when you need to contact this '
                             'employee at work.',
                       'vi': 'Khi cần gửi thư cho nhân viên về công việc, bạn xem địa chỉ email công việc đã ghi ở đây.'},
             'example': {'en': 'Lan has given the company a personal email and a work email. When you open her profile, '
                               'Email shows her work address.',
                         'vi': 'Lan đã cung cấp cả email cá nhân và email công việc. Khi bạn mở hồ sơ của Lan, ô Email '
                               'hiện địa chỉ dùng cho công việc.'},
             'note_kind': 'know',
             'note': {'en': 'A dash means the work email is empty. The panel does not look up a personal address to fill '
                            'the gap.',
                      'vi': 'Dấu gạch ngang cho biết hồ sơ chưa có email công việc. Bảng không tự điền email cá nhân vào '
                            'chỗ trống này.'},
             'how': {'en': 'This comes from the work email on the employee record.',
                     'vi': 'Địa chỉ này lấy từ mục email công việc trong hồ sơ nhân viên.'},
             'if_changed': {'en': 'If you update the work email on the employee record, the new address appears '
                                   'here when you reopen the profile.',
                             'vi': 'Khi bạn cập nhật email công việc trong hồ sơ nhân viên rồi mở lại bảng này, ô '
                                   'Email sẽ hiện địa chỉ mới.'},
             'from': 'pb_people/models/pb_people.py:get_employee_detail'},
            {'key': 'profile_phone',
             'column': {'en': 'Phone', 'vi': 'Điện thoại'},
             'derived': True,
             'anchor': 'pe-profile-tiles',
             'plain': {'en': 'Look here for a number you can use to call this employee. The panel shows the work phone '
                             'first. If it is empty, you see the mobile number instead.',
                       'vi': 'Bạn xem ở đây để tìm số điện thoại liên hệ với nhân viên. Bảng ưu tiên số điện thoại công '
                             'việc. Nếu ô đó trống, bảng dùng số di động.'},
             'example': {'en': 'An has a mobile number on file. You add his work phone as well. The next time you open '
                               'his profile, Phone shows the work number.',
                         'vi': 'Hồ sơ của An đã có số di động. Bạn bổ sung số điện thoại công việc. Lần sau khi mở hồ sơ '
                               'của An, bạn sẽ thấy số điện thoại công việc ở đây.'},
             'note_kind': 'know',
             'note': {'en': 'If both numbers are empty, you see a dash.',
                      'vi': 'Nếu cả hai số đều để trống, bạn sẽ thấy dấu gạch ngang.'},
             'how': {'en': 'Both numbers come from the employee record.', 'vi': 'Cả hai số đều lấy từ hồ sơ nhân viên.'},
             'if_changed': {'en': 'If you remove the work phone, the mobile number will show in its place if one '
                                   'is recorded.',
                             'vi': 'Nếu bạn xóa số điện thoại công việc, ô này sẽ hiện số di động nếu hồ sơ có ghi '
                                   'số đó.'},
             'from': 'pb_people/models/pb_people.py:get_employee_detail'},
            {'key': 'profile_structure',
             'column': {'en': 'Structure', 'vi': 'Cấu trúc'},
             'derived': True,
             'anchor': 'pe-profile-tiles',
             'plain': {'en': 'This name tells you which set of pay rules is recorded on the contract. A pay rule '
                             'describes how one part of someone’s pay is worked out.',
                       'vi': 'Tên này cho bạn biết hợp đồng ghi bộ quy tắc tính lương nào. Mỗi quy tắc cho biết cách '
                             'tính một khoản trong lương của nhân viên.'},
             'example': {'en': 'Minh’s contract names a set of rules called Office staff. You see Office staff here when '
                               'you open his profile.',
                         'vi': 'Hợp đồng của Minh ghi bộ quy tắc có tên Nhân viên văn phòng. Khi mở hồ sơ của Minh, bạn '
                               'sẽ thấy tên Nhân viên văn phòng ở đây.'},
             'note_kind': 'know',
             'note': {'en': 'You only see this tile when the contract gives the panel a name to show.',
                      'vi': 'Bạn chỉ thấy ô này khi hợp đồng có tên bộ quy tắc hoặc tên loại để hiển thị.'},
             'how': {'en': 'The panel first looks for the name of the pay structure on the contract. If that is missing, '
                           'it uses the name of the structure type, the broader group of rules.',
                     'vi': 'Bảng tìm tên cấu trúc lương trong hợp đồng trước. Nếu thiếu, bảng dùng tên loại cấu trúc '
                           'lương, tức nhóm quy tắc rộng hơn.'},
             'if_changed': {'en': 'A different set of rules on the current contract can change the name you see '
                                   'here. You cannot pick another set from this tile.',
                             'vi': 'Nếu hợp đồng hiện tại dùng bộ quy tắc khác, tên ở đây có thể thay đổi. Bạn '
                                   'không thể chọn bộ quy tắc khác ngay trong ô này.'},
             'from': 'pb_people/models/pb_people.py:get_employee_detail'},
            {'key': 'profile_dates',
             'column': {'en': 'Contract dates', 'vi': 'Thời hạn hợp đồng'},
             'derived': True,
             'anchor': 'pe-profile-tiles',
             'plain': {'en': 'These are the dates on the employee’s current contract, the agreement that sets out their '
                             'work and pay. Read the start date on the left and the end date on the right.',
                       'vi': 'Đây là các ngày ghi trong hợp đồng hiện tại của nhân viên. Hợp đồng là thỏa thuận về công '
                             'việc và tiền lương. Bên trái là ngày bắt đầu, bên phải là ngày kết thúc.'},
             'example': {'en': 'Lan joined the company in 2025. Her current contract starts on 1 December 2026. You see '
                               'the December date here even though Lan worked for the company before then.',
                         'vi': 'Lan đã vào công ty từ năm 2025. Hợp đồng hiện tại của Lan bắt đầu ngày 1/12/2026. Ô này '
                               'hiện ngày 1/12/2026 dù Lan đã làm ở công ty từ trước.'},
             'note_kind': 'know',
             'note': {'en': 'If you see “no end date”, this contract has no finish date recorded.',
                      'vi': 'Nếu ô này cho biết chưa có ngày kết thúc, hợp đồng hiện tại chưa ghi ngày đó.'},
             'how': {'en': 'Both dates come from the current contract shown for this person.',
                     'vi': 'Cả hai ngày đều lấy từ hợp đồng hiện tại của nhân viên.'},
             'if_changed': {'en': 'If you extend this contract, the new end date will show here when you reopen '
                                   'the profile.',
                             'vi': 'Khi bạn gia hạn hợp đồng này rồi mở lại hồ sơ, ô này sẽ hiện ngày kết thúc mới.'},
             'from': 'pb_people/models/pb_people.py:get_employee_detail'},
            {'key': 'profile_records',
             'column': {'en': 'On record', 'vi': 'Trong hồ sơ'},
             'derived': True,
             'anchor': 'pe-profile-tiles',
             'plain': {'en': 'This tells you how many contracts and payslips the panel found for this person. A contract '
                             'records the agreement about their work and pay. A payslip shows one calculation of their '
                             'pay.',
                       'vi': 'Ô này cho biết bảng tìm thấy bao nhiêu hợp đồng và phiếu lương của nhân viên. Hợp đồng ghi '
                             'thỏa thuận về công việc và tiền lương. Phiếu lương cho biết tiền lương của một lần tính '
                             'được tính như thế nào.'},
             'example': {'en': 'Chi has two contracts and three payslips on file. The first number is 2 and the second '
                               'is 3. Both counts belong to Chi.',
                         'vi': 'Hồ sơ của Chi có hai hợp đồng và ba phiếu lương. Số đầu là 2, số sau là 3. Cả hai số đều '
                               'chỉ tính riêng Chi.'},
             'note_kind': 'know',
             'note': {'en': 'A payslip can exist before money reaches the employee. This count alone cannot tell you '
                            'whether someone has been paid.',
                      'vi': 'Có thể đã có phiếu lương dù nhân viên chưa nhận được tiền. Chỉ nhìn số phiếu lương thì bạn '
                            'chưa biết nhân viên đã nhận được tiền hay chưa.'},
             'how': {'en': 'The panel counts the employee’s linked contracts and looks up payslips filed under that '
                           'employee.',
                     'vi': 'Bảng đếm các hợp đồng gắn với nhân viên rồi tìm số phiếu lương đứng tên người đó.'},
             'if_changed': {'en': 'If you add another contract for this person, the contract count goes up. The '
                                   'payslip count changes separately.',
                             'vi': 'Nếu bạn thêm một hợp đồng cho người này, số hợp đồng sẽ tăng. Số phiếu lương '
                                   'được đếm riêng.'},
             'from': 'pb_people/models/pb_people.py:get_employee_detail'},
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
