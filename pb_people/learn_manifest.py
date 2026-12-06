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
_ROSTER = 'pb_people/models/pb_people.py:_roster_kpis'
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
        'templates': [_XML, _JS, 'pb_employee_vault/static/src/xml/employee_360.xml',
                      'pb_scheme_map/static/src/xml/scheme_map.xml',
                      'pb_training/models/pb_training_required.py'],
        'purpose': {
            'en': "Find an employee, check their bank and contract details, "
                  "and open their contract from the list.",
            'vi': "Tìm nhân viên, kiểm tra thông tin ngân hàng và hợp đồng, "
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
             'why': {'en': "Open the pay run to check who has a payslip for the dates you are paying.",
                     'vi': "Mở đợt lương để xem ai có phiếu lương cho "
                           "kỳ bạn đang tính."}},
        ],
        'fields': [
            {
                'key': 'not_ready', 'derived': True,
                'column': {'en': "Not payroll-ready", 'vi': "Chưa sẵn sàng tính lương"},
                'from': _ROSTER,
                'how': {
                    'en': "The board checks two things for each active employee. Is there a "
                          "bank account number on the record? Is the current contract "
                          "running, meaning it has started and is still in use? It counts the "
                          "employee once if either is missing.",
                    'vi': "Với mỗi nhân viên đang làm việc, bảng kiểm tra hai điều. Hồ sơ đã "
                          "có số tài khoản ngân hàng chưa? Hợp đồng hiện tại đã bắt đầu và "
                          "vẫn có hiệu lực không? Nếu thiếu một trong hai, bảng tính người đó "
                          "một lần.",
                },
                'if_changed': {
                    'en': "After both an account number and a running contract are on the "
                          "record, the person leaves this count.",
                    'vi': "Khi hồ sơ đã có cả số tài khoản và hợp đồng đang hiệu lực, người "
                          "đó không còn nằm trong số này.",
                },
                'used_by': [_BANK_READER, _ELIGIBLE_READER],
                'anchor': 'pe-kpis',
                # PLAINWORDS P1 — plain help (tone B, provisional; S2).
                'plain': {
                    'en': "This number tells you whose record needs a look before you prepare "
                          "pay. The board checks whether the person has a bank account number "
                          "and whether their current contract is running. Someone missing "
                          "either or both counts once.\n\nPress the number to see their "
                          "names. Press it again to go back to everyone.",
                    'vi': "Con số này cho biết bạn cần xem lại hồ sơ của những ai trước khi "
                          "chuẩn bị trả lương. Bảng kiểm tra xem từng người đã có số tài "
                          "khoản ngân hàng chưa và hợp đồng hiện tại có đang hiệu lực không. "
                          "Dù thiếu một hay cả hai điều kiện, mỗi người cũng chỉ được tính "
                          "một lần.\n\nBạn bấm vào số này để xem tên từng người. Bấm lần nữa "
                          "để xem lại toàn bộ danh sách.",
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
                    'en': "Use the list to find the missing detail. To check whether a person "
                          "was included in a particular pay run, open that run and look for "
                          "their payslip.",
                    'vi': "Bạn xem danh sách để biết hồ sơ còn thiếu gì. Nếu muốn biết một "
                          "người có nằm trong đợt lương cụ thể hay không, bạn mở đợt lương đó "
                          "và tìm phiếu lương của họ.",
                },
            },
            {
                'key': 'ready_share', 'derived': True,
                'column': {'en': "Payroll-ready", 'vi': "Sẵn sàng tính lương"},
                'from': _ROSTER,
                'how': {
                    'en': "The percentage uses one question for every active employee. Does "
                          "their record have a bank account number? The tick beside a person "
                          "also checks whether their contract is running.",
                    'vi': "Tỷ lệ ở đây dựa trên một câu hỏi cho từng nhân viên đang làm việc. "
                          "Hồ sơ của họ đã có số tài khoản ngân hàng chưa? Dấu tích cạnh tên "
                          "từng người còn xét xem hợp đồng đã có hiệu lực chưa.",
                },
                'if_changed': {
                    'en': "Adding a missing account number can raise the percentage. Starting "
                          "a contract alone does not change how many people have an account "
                          "number.",
                    'vi': "Bổ sung số tài khoản còn thiếu có thể làm tỷ lệ tăng. Chỉ riêng "
                          "việc bắt đầu hợp đồng không làm thay đổi số người đã có tài khoản.",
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
                    'en': "The board counts active employee records in the companies you have "
                          "selected. The list loads up to 60 people at a time. Filtering the "
                          "list leaves this count alone.",
                    'vi': "Bảng đếm hồ sơ nhân viên đang hoạt động trong các công ty bạn đã "
                          "chọn. Danh sách tải tối đa 60 người mỗi lần. Khi bạn lọc danh "
                          "sách, con số này vẫn giữ nguyên.",
                },
                'if_changed': {
                    'en': "An active employee you add counts here. When you archive the "
                          "record of someone who has left, that record leaves the count.",
                    'vi': "Khi thêm hồ sơ nhân viên đang làm việc, bạn sẽ thấy tổng số tăng "
                          "lên. Khi bạn lưu trữ hồ sơ người đã nghỉ, hồ sơ đó không còn được "
                          "tính.",
                },
                'anchor': 'pe-kpis',
                # PLAINWORDS P1 — plain help (tone B, provisional; S2).
                'plain': {
                    'en': "Headcount is the number of active employee records in the "
                          "companies you are viewing. It tells you how many people are on the "
                          "books, even if you are looking at just one team in the list.",
                    'vi': "Số lượng nhân sự là số hồ sơ nhân viên đang hoạt động trong các "
                          "công ty bạn đang xem. Con số này cho biết có bao nhiêu người trong "
                          "danh sách nhân sự, kể cả khi bạn chỉ đang xem một nhóm.",
                },
                'example': {
                    'en': "180 people work at head office and 95 at the warehouse. Headcount "
                          "shows 275. The list first shows 60 people. Press Show 60 more for "
                          "the next group, or search for the person you need.",
                    'vi': "Có 180 người ở văn phòng chính và 95 người ở kho. Số lượng nhân sự "
                          "là 275. Ban đầu danh sách hiện 60 người. Bạn bấm xem thêm 60 người "
                          "để xem nhóm tiếp theo hoặc tìm theo tên người cần xem.",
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
                    'en': "The board counts contracts marked as running in the companies you "
                          "selected. A running contract is the agreement currently in use "
                          "between the company and the employee. Press the number to list "
                          "people whose current contract is running.",
                    'vi': "Bảng đếm các hợp đồng đang có hiệu lực trong những công ty bạn "
                          "chọn. Đây là thỏa thuận hiện đang áp dụng giữa công ty và nhân "
                          "viên. Bạn bấm vào số này để xem những người có hợp đồng hiện tại "
                          "đang hiệu lực.",
                },
                'if_changed': {
                    'en': "Starting a contract can add it to the count. When a contract is "
                          "marked as finished, it leaves the count.",
                    'vi': "Khi hợp đồng bắt đầu có hiệu lực, con số có thể tăng. Hợp đồng "
                          "được đánh dấu đã kết thúc sẽ không còn được tính.",
                },
                'used_by': [
                    _ELIGIBLE_READER,
                    {'label': {'en': "The Contracts board's running count",
                               'vi': "Số hợp đồng đang hiệu lực trên bảng Hợp đồng"},
                     'ref': 'pb_contracts/models/pb_contracts.py:_step_domains',
                     'via': 'hr.contract.state'},
                ],
                'anchor': 'pe-kpis',
                # PLAINWORDS P1 — plain help (tone B, provisional; S2).
                'plain': {
                    'en': "A contract is the agreement between your company and one employee. "
                          "It says when they start, when they finish, and what they are "
                          "paid.\n\nA running contract is one that has started and has not "
                          "finished. This number counts contracts marked that way. Press it "
                          "to see the people.\n\nIf you are preparing pay for an earlier "
                          "month, check the contract dates for that month. Someone whose "
                          "contract has since ended can still belong on that earlier pay run.",
                    'vi': "Hợp đồng là thỏa thuận giữa công ty và một nhân viên. Trong đó có "
                          "ngày bắt đầu, ngày kết thúc và mức lương của người đó.\n\nHợp đồng "
                          "đang hiệu lực là hợp đồng đã bắt đầu và chưa kết thúc. Ô này đếm "
                          "các hợp đồng đang được ghi nhận ở trạng thái đó. Bạn bấm vào để "
                          "xem danh sách người.\n\nNếu đang làm lương cho một tháng trước "
                          "đây, bạn hãy kiểm tra thời hạn hợp đồng trong tháng đó. Một người "
                          "đã kết thúc hợp đồng vẫn có thể thuộc đợt lương của tháng trước.",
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
                    'en': "If someone finished work last week, check which dates you are "
                          "paying them for. Their contract can still cover work they did "
                          "earlier in the month.",
                    'vi': "Nếu một người nghỉ việc tuần trước, bạn xem lại mình đang trả "
                          "lương cho những ngày nào. Hợp đồng của họ vẫn có thể bao gồm những "
                          "ngày đã làm đầu tháng.",
                },
            },
            {
                'key': 'expiring', 'derived': True,
                'column': {'en': "Expiring within 30 days",
                           'vi': "Hết hạn trong 30 ngày"},
                'from': _ROSTER,
                'how': {
                    'en': "The board looks at active employees whose current contract is "
                          "running. It includes someone if their contract ends today or "
                          "within the next 30 days. Press the number to see those people.",
                    'vi': "Bảng xem những nhân viên đang làm việc theo hợp đồng hiện còn hiệu "
                          "lực. Người có hợp đồng kết thúc hôm nay hoặc trong vòng 30 ngày "
                          "tới được tính vào đây. Bạn bấm vào con số để xem danh sách.",
                },
                'if_changed': {
                    'en': "If you extend a current contract beyond the next 30 days, the "
                          "person leaves this count. A contract can also enter the count as "
                          "its end date draws nearer.",
                    'vi': "Nếu bạn gia hạn hợp đồng hiện tại đến sau 30 ngày tới, người đó "
                          "không còn được tính ở đây. Khi ngày kết thúc đến gần, hợp đồng "
                          "cũng có thể tự lọt vào khoảng 30 ngày này.",
                },
                'used_by': [
                    {'label': {'en': "The Contracts board's ending-soon count",
                               'vi': "Số hợp đồng sắp hết hạn trên bảng Hợp đồng"},
                     'ref': 'pb_contracts/models/pb_contracts.py:_step_domains',
                     'via': 'hr.contract.date_end'},
                ],
                'anchor': 'pe-kpis',
                # PLAINWORDS P1 — plain help (tone B, provisional; S2).
                'plain': {
                    'en': "These people have a current contract that ends today or within the "
                          "next 30 days. The board counts only people whose contract is "
                          "marked as running. Press the number to see who is coming up for "
                          "renewal.",
                    'vi': "Đây là những người có hợp đồng hiện tại sẽ kết thúc hôm nay hoặc "
                          "trong 30 ngày tới. Bảng chỉ tính người có hợp đồng đang được ghi "
                          "nhận là còn hiệu lực. Bạn bấm vào con số để xem sắp đến hạn xem "
                          "xét gia hạn cho ai.",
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
                    'en': "Check the end date with the person responsible for the agreement. "
                          "If the person is staying and the agreement has been extended, "
                          "update that date on their contract.",
                    'vi': "Bạn xác nhận ngày kết thúc với người phụ trách hợp đồng. Nếu nhân "
                          "viên tiếp tục làm việc và hai bên đã gia hạn, hãy cập nhật ngày "
                          "kết thúc trên hợp đồng.",
                },
            },
            {
                'key': 'wage', 'derived': True,
                'column': {'en': "Monthly wage", 'vi': "Lương hàng tháng"},
                'from': _ROSTER,
                'how': {
                    'en': "The board adds the wages on contracts that are running, meaning "
                          "they have started and are still in use. It groups the amounts by "
                          "currency so you can read each total in its own money.",
                    'vi': "Bảng cộng mức lương ghi trên những hợp đồng đã bắt đầu và vẫn còn "
                          "hiệu lực. Các số tiền được cộng riêng theo từng loại tiền để bạn "
                          "đọc đúng tổng của mỗi loại.",
                },
                'if_changed': {
                    'en': "Changing the wage on a running contract changes the total for that "
                          "currency. A contract stops contributing when it is no longer "
                          "running.",
                    'vi': "Nếu mức lương trên một hợp đồng đang hiệu lực thay đổi, tổng của "
                          "loại tiền đó cũng đổi. Khi hợp đồng hết hiệu lực, lương trên hợp "
                          "đồng đó không còn được tính.",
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
                    'en': "The button belongs to the person on that row. It appears when they "
                          "have a contract and your account can open it. Press it to read "
                          "that agreement beside the list.",
                    'vi': "Nút này thuộc về người trên cùng dòng. Nút hiện khi người đó có "
                          "hợp đồng và tài khoản của bạn được phép mở. Bạn bấm vào để đọc "
                          "thỏa thuận ngay cạnh danh sách.",
                },
                'if_changed': {
                    'en': "Opening the contract leaves its terms alone. If you edit an amount "
                          "or a date, check the person’s name before you save.",
                    'vi': "Khi mở hợp đồng để xem, các điều khoản vẫn giữ nguyên. Nếu sửa số "
                          "tiền hoặc ngày tháng, bạn kiểm tra tên người trước khi lưu.",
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
                    'en': "You want to check An’s wage before you prepare December pay. Press "
                          "Contract beside An’s name and read the wage on the agreement. "
                          "Close the side panel to return to the same place in the list.",
                    'vi': "Bạn muốn kiểm tra mức lương của An trước khi tính lương tháng 12. "
                          "Bạn bấm Hợp đồng cạnh tên An để xem mức lương ghi trong hợp đồng. "
                          "Đóng bảng bên để quay lại đúng vị trí đang xem trong danh sách.",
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
            {'key': 'profile_bank',
             'derived': True,
             'column': {'en': 'Bank', 'vi': 'Ngân hàng'},
             'target': ':root .pev-stats .pev-stat:nth-child(1)',
             'use_heading': True,
             'label_source': 'pb_employee_vault/static/src/xml/employee_360.xml',
             'from': 'pb_people/models/pb_people.py:get_employee_detail',
             'note_kind': 'know',
             'plain': {'en': 'This tells you whether this employee has a bank account number saved. If it says Bank '
                             'missing, open their bank details to check what still needs filling in.',
                       'vi': 'Dòng này cho biết hồ sơ nhân viên đã có số tài khoản ngân hàng chưa. Nếu thấy báo thiếu, '
                             'bạn mở phần thông tin ngân hàng của người đó để xem cần bổ sung gì.'},
             'example': {'en': 'An has a bank name on his record but the account number is blank. His panel still says '
                               'Bank missing.',
                         'vi': 'Hồ sơ của An đã có tên ngân hàng nhưng còn trống số tài khoản. Bảng thông tin của An vẫn '
                               'báo thiếu.'},
             'note': {'en': 'A number on file can still contain a typing mistake. Check it against the details the '
                            'employee gave you before using it to pay them.',
                      'vi': 'Số tài khoản đã lưu vẫn có thể bị nhập sai. Trước khi chuyển lương, bạn đối chiếu số đó với '
                            'thông tin nhân viên cung cấp.'},
             'how': {'en': 'The panel looks for an account number on this employee’s record.',
                     'vi': 'Bảng kiểm tra xem trên hồ sơ của người này đã có số tài khoản chưa.'},
             'if_changed': {'en': 'Save the missing account number and reopen the panel to see Bank on file.',
                            'vi': 'Sau khi lưu số tài khoản còn thiếu, bạn mở lại bảng để xem trạng thái đã có thông tin '
                                  'tài khoản.'}},
            {'key': 'profile_tax',
             'derived': True,
             'column': {'en': 'Tax', 'vi': 'Thuế'},
             'target': ':root .pev-stats .pev-stat:nth-child(2)',
             'use_heading': True,
             'label_source': 'pb_employee_vault/static/src/xml/employee_360.xml',
             'from': 'pb_employee_vault/models/employee_vietnam.py:_e360_vietnam',
             'note_kind': 'know',
             'plain': {'en': 'For an employee on Vietnam payroll, PIT means personal income tax. This line tells you '
                             'whether the panel can find their tax number. For other employees the Tax line shows the '
                             'tax setting on their record.',
                       'vi': 'Với nhân viên tính lương tại Việt Nam, đây là mã số thuế thu nhập cá nhân. Dòng này cho '
                             'biết bảng có đọc được mã số thuế của người đó hay không. Với nhân viên khác, dòng Thuế '
                             'hiển thị theo thiết lập thuế trong hồ sơ.'},
             'example': {'en': 'Lan has a tax number, but it has not been entered on her Vietnam payroll record. Her '
                               'panel says PIT number missing.',
                         'vi': 'Lan đã có mã số thuế nhưng hồ sơ lương tại Việt Nam của Lan chưa ghi số đó. Bảng vẫn báo '
                               'thiếu mã số thuế.'},
             'note': {'en': 'If you cannot see tax numbers with your account, ask someone who can see them to check '
                            'before you enter the number again.',
                      'vi': 'Nếu tài khoản của bạn không xem được mã số thuế, hãy nhờ người có quyền xem kiểm tra trước '
                            'khi nhập lại.'},
             'how': {'en': 'For Vietnam, the panel checks the personal income tax number that your account can read on '
                           'this employee.',
                     'vi': 'Đối với Việt Nam, bảng kiểm tra mã số thuế thu nhập cá nhân mà tài khoản của bạn được phép '
                           'đọc trong hồ sơ nhân viên.'},
             'if_changed': {'en': 'Once the number is saved, someone with access to the field can see the status change '
                                  'when they reopen the panel.',
                            'vi': 'Sau khi lưu mã số thuế, người có quyền xem mục này sẽ thấy trạng thái thay đổi khi mở '
                                  'lại bảng.'}},
            {'key': 'profile_insurance',
             'derived': True,
             'column': {'en': 'Insurance', 'vi': 'Bảo hiểm'},
             'target': ':root .pev-stats .pev-stat:nth-child(3)',
             'use_heading': True,
             'label_source': 'pb_employee_vault/static/src/xml/employee_360.xml',
             'from': 'pb_employee_vault/models/employee_vietnam.py:_e360_vietnam',
             'note_kind': 'know',
             'plain': {'en': 'For an employee on Vietnam payroll, SI means social insurance. This line shows whether the '
                             'employee’s current contract says they take part. Review required means the panel could not '
                             'establish a single answer for today. For other employees, Insurance follows the setting on '
                             'the employee record.',
                       'vi': 'Với nhân viên tính lương tại Việt Nam, BHXH là bảo hiểm xã hội. Dòng này cho biết theo hợp '
                             'đồng hiện tại, nhân viên có tham gia BHXH hay không. Khi dòng này báo cần kiểm tra lại, bảng chưa tìm '
                             'được một câu trả lời rõ ràng cho ngày hôm nay. Với nhân viên khác, mục Bảo hiểm hiển thị '
                             'theo thiết lập trong hồ sơ nhân viên.'},
             'example': {'en': 'Minh has one current contract. It says Yes for social insurance. His status shows Yes '
                               'even if his insurance number has yet to be recorded.',
                         'vi': 'Minh có một hợp đồng đang hiệu lực. Hợp đồng ghi Có ở mục bảo hiểm xã hội. Trạng thái '
                               'của Minh hiện Có dù hồ sơ chưa ghi số bảo hiểm.'},
             'note': {'en': 'Review required can mean there are two current contracts or the setting is missing. Check '
                            'the contract before treating the person as enrolled or excluded.',
                      'vi': 'Khi cần xem lại, có thể đang có hai hợp đồng cùng hiệu lực hoặc hợp đồng còn thiếu thông '
                            'tin. Bạn kiểm tra hợp đồng trước khi kết luận người đó có tham gia hay không.'},
             'how': {'en': 'For Vietnam, the panel looks for one running contract covering today and one confirmed Yes '
                           'or No for social insurance on it.',
                     'vi': 'Đối với Việt Nam, bảng tìm một hợp đồng đang có hiệu lực hôm nay và một câu trả lời Có hoặc '
                           'Không đã xác nhận về BHXH trên hợp đồng đó.'},
             'if_changed': {'en': 'After the contract setting is corrected, reopen the panel to check the answer.',
                            'vi': 'Sau khi sửa thông tin trên hợp đồng, bạn mở lại bảng để xem câu trả lời.'}},
            {'key': 'profile_paid_by',
             'derived': True,
             'column': {'en': 'Paid by', 'vi': 'Trả lương theo'},
             'target': ':root .pev-head-extras .smp-paidby__row:first-child small',
             'use_heading': True,
             'label_source': 'pb_scheme_map/static/src/xml/scheme_map.xml',
             'from': 'pb_scheme_map/models/pb_scheme_board.py:paid_by',
             'note_kind': 'know',
             'plain': {'en': 'Read this line to find the set of pay rules that applies to this person’s regular pay. '
                             'That set of rules is called a payroll scheme. If the line says Not covered by any scheme, '
                             'no set of rules was found for this person.',
                       'vi': 'Bạn xem dòng này để biết bộ quy tắc nào áp dụng cho lương thường kỳ của người này. Bộ quy '
                             'tắc đó gọi là chương trình lương. Nếu dòng này báo chưa thuộc chương trình nào, hệ thống '
                             'chưa tìm thấy bộ quy tắc áp dụng cho người đó.'},
             'example': {'en': 'The warehouse team uses a set of pay rules called Warehouse monthly. If those rules '
                               'apply to An, you see Warehouse monthly beside Paid by on An’s record.',
                         'vi': 'Đội kho dùng bộ quy tắc mang tên Lương tháng kho. Nếu An thuộc diện áp dụng, bạn sẽ thấy '
                               'Lương tháng kho ở dòng Trả lương theo trong hồ sơ của An.'},
             'note': {'en': 'This is the name of a set of rules. To see how much the person earned in a particular '
                            'month, open their payslip for that month.',
                      'vi': 'Đây là tên bộ quy tắc tính lương. Để xem người đó được hưởng bao nhiêu trong một tháng cụ '
                            'thể, bạn mở phiếu lương của tháng đó.'},
             'how': {'en': 'The panel uses the pay rules assigned to the person or to a group that covers them.',
                     'vi': 'Bảng dùng bộ quy tắc lương được gán cho cá nhân hoặc cho nhóm có người đó.'},
             'if_changed': {'en': 'If a different set of rules comes to apply to this person, the name shown here can '
                                  'change.',
                            'vi': 'Nếu người này chuyển sang áp dụng bộ quy tắc khác, tên hiển thị ở đây có thể thay '
                                  'đổi.'}},
            {'key': 'profile_advance',
             'derived': True,
             'column': {'en': 'Advance', 'vi': 'Tạm ứng'},
             'target': ':root .pev-head-extras .smp-paidby__row:nth-child(2):not(.smp-paidby--warn) small',
             'use_heading': True,
             'label_source': 'pb_scheme_map/static/src/xml/scheme_map.xml',
             'from': 'pb_scheme_map/models/pb_scheme_board.py:paid_by',
             'note_kind': 'know',
             'plain': {'en': 'An advance is pay prepared ahead of the usual payday. When a separate set of rules covers '
                             'an advance for this employee, its name appears here under Paid by.',
                       'vi': 'Tạm ứng là khoản lương được chuẩn bị trước ngày trả lương thường lệ. Khi nhân viên có bộ '
                             'quy tắc riêng để tính tạm ứng, tên bộ quy tắc đó hiện bên dưới dòng Trả lương theo.'},
             'example': {'en': 'Lan’s regular pay uses Office monthly. Her advance uses Office mid-month. You see Office '
                               'monthly on the first line and Office mid-month beside Advance.',
                         'vi': 'Lương thường kỳ của Lan dùng bộ Lương tháng văn phòng. Tạm ứng dùng bộ Tạm ứng giữa '
                               'tháng. Dòng đầu hiện Lương tháng văn phòng, còn dòng Tạm ứng hiện Tạm ứng giữa tháng.'},
             'note': {'en': 'Seeing a name here tells you which rules apply. To check an actual amount, look at the '
                            'payslip for the advance.',
                      'vi': 'Tên ở đây cho biết bộ quy tắc nào áp dụng. Để kiểm tra số tiền cụ thể, bạn xem phiếu lương '
                            'của đợt tạm ứng.'},
             'how': {'en': 'The panel checks for separate mid-month pay rules that cover this employee.',
                     'vi': 'Bảng kiểm tra xem nhân viên này có thuộc bộ quy tắc riêng để tính lương giữa tháng không.'},
             'if_changed': {'en': 'When there is no separate set of advance rules for the person, the panel leaves out '
                                  'this line.',
                            'vi': 'Nếu người này không có bộ quy tắc riêng để tính tạm ứng, bảng sẽ không hiện dòng '
                                  'này.'}},
            {'key': 'profile_safety',
             'derived': True,
             'column': {'en': 'Safety group', 'vi': 'Nhóm an toàn'},
             'use_heading': True,
             'anchor': 'pe-safety-group',
             'target': ':root [data-coach="pe-safety-group"]',
             'label_source': 'pb_training/models/pb_training_required.py',
             'from': 'pb_training/models/pb_training_required.py:safety_chip',
             'note_kind': 'know',
             'plain': {'en': 'This is the group used for the employee’s safety training. If you see the words by '
                             'default, the company is in Vietnam and no group has been chosen for this person. The panel '
                             'uses group 4, Other workers, in that case.',
                       'vi': 'Đây là nhóm dùng để xác định việc đào tạo an toàn cho nhân viên. Nếu thấy ghi theo mặc '
                             'định thì công ty ở Việt Nam và chưa chọn nhóm riêng cho người này. Khi đó, bảng dùng nhóm '
                             '4 dành cho những người lao động khác.'},
             'example': {'en': 'Lan works for a company in Vietnam. Her employee record has no safety group, so her '
                               'panel shows group 4 by default. When HR records group 2 for her, the panel shows group '
                               '2.',
                         'vi': 'Lan làm cho một công ty ở Việt Nam. Hồ sơ chưa ghi nhóm an toàn nên bảng hiện nhóm 4 '
                               'theo mặc định. Khi bộ phận nhân sự ghi nhóm 2 vào hồ sơ của Lan, bảng sẽ hiện nhóm 2.'},
             'note': {'en': 'The number identifies the group. To find out whether someone has finished their training, '
                            'check their training record.',
                      'vi': 'Con số cho biết nhân viên thuộc nhóm nào. Muốn biết họ đã hoàn thành khóa học chưa, bạn xem '
                            'hồ sơ đào tạo của họ.'},
             'how': {'en': 'The panel reads the safety group on the employee’s record. If that is blank, it checks which '
                           'country the company is in.',
                     'vi': 'Bảng đọc nhóm an toàn trong hồ sơ nhân viên. Nếu mục này còn trống, bảng xét quốc gia của '
                           'công ty.'},
             'if_changed': {'en': 'After HR saves a different group on the employee’s record, reopen the panel to check '
                                  'which group applies.',
                            'vi': 'Khi bộ phận nhân sự đã lưu nhóm khác trong hồ sơ nhân viên, bạn mở lại bảng để xem '
                                  'nhóm đang áp dụng.'}},
            {'key': 'profile_docs_tab',
             'column': {'en': 'Documents', 'vi': 'Tài liệu'},
             'derived': True,
             'label_source': 'pb_employee_vault/static/src/xml/employee_360.xml',
             'from': 'pb_employee_vault/models/pb_people_360.py:get_employee_documents',
             'note_kind': 'know',
             'target': ':root .pev-drawer [data-coach="pe-doc-tab"]',
             'plain': {'en': 'Open the files kept for this employee. They are grouped by what they are for, so you can '
                             'find the right place to put a new file or check one already there.',
                       'vi': 'Bạn mở các tệp đã lưu cho nhân viên này. Các tệp được xếp theo mục đích để bạn dễ tìm đúng '
                             'chỗ thêm tệp hoặc kiểm tra giấy tờ đã có.'},
             'example': {'en': 'Lan gives you a new licence. Open her employee panel, choose Documents and find the '
                               'category for that licence before choosing the file.',
                         'vi': 'Lan nộp giấy phép mới. Bạn mở bảng thông tin của Lan, chọn mục giấy tờ và tìm đúng nhóm '
                               'giấy phép trước khi chọn tệp.'},
             'note': {'en': 'An empty category gives you somewhere to upload a file. It does not tell you that the '
                            'employee owes the company a document.',
                      'vi': 'Nhóm đang trống là nơi bạn có thể tải tệp lên. Chỉ nhìn nhóm trống thì chưa thể kết luận '
                            'nhân viên còn thiếu giấy tờ.'},
             'how': {'en': 'The tab lists the documents stored against the employee you opened. It also shows separate '
                           'links to older ID and licence files when they are available to you.',
                     'vi': 'Thẻ liệt kê giấy tờ đã lưu trong hồ sơ người đang xem. Nếu bạn có quyền xem giấy tờ tùy thân '
                           'hoặc giấy phép lái xe đã lưu theo cách cũ, các tệp đó có liên kết riêng.'},
             'if_changed': {'en': 'After you upload a file successfully, look for its name under the category you chose.',
                            'vi': 'Khi tải tệp lên thành công, bạn tìm tên tệp trong nhóm đã chọn.'}},
            {'key': 'profile_timeline_tab',
             'column': {'en': 'Timeline', 'vi': 'Dòng thời gian'},
             'derived': True,
             'label_source': 'pb_employee_vault/static/src/xml/employee_360.xml',
             'from': 'pb_employee_vault/models/employee_timeline.py:_collect',
             'note_kind': 'know',
             'target': ':root .pev-drawer [data-coach="pe-history-tab"]',
             'plain': {'en': 'Open the history kept for this employee. You can see recorded changes to their details and '
                             'contracts, along with bank or approval history when those records are available.',
                       'vi': 'Bạn mở lịch sử đã ghi cho nhân viên này. Ở đây có thể có thay đổi thông tin cá nhân, hợp '
                             'đồng, tài khoản ngân hàng hoặc các bước duyệt nếu hồ sơ có ghi nhận.'},
             'example': {'en': 'You want to check when Lan’s contract started. Open Timeline and find the contract entry '
                               'among her other dated changes.',
                         'vi': 'Bạn muốn kiểm tra hợp đồng của Lan bắt đầu khi nào. Hãy mở dòng thời gian rồi tìm mục '
                               'hợp đồng trong các thay đổi có ghi ngày của Lan.'},
             'note': {'en': 'Some details depend on what your account is allowed to see. An empty history means the '
                            'panel has no entry to show for this employee.',
                      'vi': 'Một số chi tiết phụ thuộc vào quyền xem của tài khoản. Lịch sử trống có nghĩa là bảng chưa '
                            'có mục nào để hiển thị cho nhân viên này.'},
             'how': {'en': 'The panel brings together the recorded events for this person and sorts the dated entries '
                           'with the newest first.',
                     'vi': 'Bảng tập hợp những sự việc đã ghi cho người này và xếp các mục có ngày từ mới đến cũ.'},
             'if_changed': {'en': 'When a new change is recorded, reopen the history to see where it falls among the '
                                  'other entries.',
                            'vi': 'Khi có thay đổi mới được ghi nhận, bạn mở lại lịch sử để xem thay đổi đó nằm ở đâu '
                                  'trong danh sách.'}},
            {'key': 'profile_doc_total',
             'column': {'en': 'uploaded documents', 'vi': 'tài liệu đã tải lên'},
             'derived': True,
             'label_source': 'pb_employee_vault/static/src/xml/employee_360.xml',
             'from': 'pb_employee_vault/models/pb_people_360.py:_documents_for',
             'note_kind': 'know',
             'target': ':root .pev-drawer .pev-document-summary',
             'plain': {'en': 'This is the number of files uploaded into this employee’s document categories. It counts '
                             'the files already saved, including any that still need to be checked.',
                       'vi': 'Đây là số tệp đã tải lên các nhóm giấy tờ của nhân viên này. Con số tính những tệp đã lưu, '
                             'kể cả tệp chưa được kiểm tra.'},
             'example': {'en': 'An has two files under identity documents and one under qualifications. The total is '
                               'three even if several other categories are empty.',
                         'vi': 'An có hai tệp giấy tờ tùy thân và một tệp văn bằng. Tổng là ba tệp dù các nhóm khác đang '
                               'trống.'},
             'note': {'en': 'Older ID and licence files have their own links below the categories. Those links are '
                            'separate from this count.',
                      'vi': 'Tệp giấy tờ tùy thân và giấy phép lái xe lưu theo cách cũ có liên kết riêng bên dưới. Chúng '
                            'không nằm trong tổng này.'},
             'how': {'en': 'The panel counts the uploaded document records for the person whose name is on the open '
                           'panel.',
                     'vi': 'Bảng đếm các hồ sơ tệp đã tải lên cho đúng người có tên trên bảng đang mở.'},
             'if_changed': {'en': 'Selecting a file on your computer leaves this total as it is. The total changes after '
                                  'the upload succeeds.',
                            'vi': 'Khi chỉ mới chọn tệp trên máy, tổng số vẫn giữ nguyên. Tổng sẽ đổi sau khi tải lên '
                                  'thành công.'}},
            {'key': 'profile_doc_required',
             'column': {'en': 'expiry required', 'vi': 'yêu cầu hết hạn'},
             'derived': True,
             'label_source': 'pb_employee_vault/static/src/xml/employee_360.xml',
             'from': 'pb_employee_vault/models/pb_people_360.py:vault_upload_batch',
             'note_kind': 'know',
             'target': ':root .pev-drawer .pev-cathead .cr',
             'plain': {'en': 'Each file you add to this category needs its own expiry date. That is the last date the '
                             'document is valid. Read it from the document before uploading.',
                       'vi': 'Mỗi tệp thêm vào nhóm này cần có ngày hết hạn riêng, tức ngày cuối cùng giấy tờ còn hiệu '
                             'lực. Bạn xem ngày trên giấy tờ trước khi tải lên.'},
             'example': {'en': 'You select two licences with different expiry dates. Enter the date printed on each '
                               'licence beside its own file name.',
                         'vi': 'Bạn chọn hai giấy phép có ngày hết hạn khác nhau. Hãy nhập ngày ghi trên từng giấy phép '
                               'vào đúng dòng tên tệp tương ứng.'},
             'note': {'en': 'If one file in your selection is missing its required date, the selection cannot be '
                            'uploaded yet.',
                      'vi': 'Nếu một tệp trong nhóm bạn đang chọn chưa có ngày hết hạn bắt buộc, bạn chưa thể tải nhóm '
                            'tệp đó lên.'},
             'how': {'en': 'The document category sets this requirement. The upload checks each selected file against '
                           'the category you chose.',
                     'vi': 'Quy định này thuộc về nhóm giấy tờ. Khi tải lên, hệ thống kiểm tra từng tệp theo nhóm bạn đã '
                           'chọn.'},
             'if_changed': {'en': 'Filling in the missing date lets you continue once the other files and dates also '
                                  'pass the checks.',
                            'vi': 'Sau khi điền ngày còn thiếu, bạn có thể tiếp tục nếu những tệp và ngày còn lại cũng '
                                  'hợp lệ.'}},
            {'key': 'profile_doc_pick',
             'column': {'en': 'Choose files or drop them here', 'vi': 'Chọn tệp hoặc thả tệp vào đây'},
             'derived': True,
             'label_source': 'pb_employee_vault/static/src/xml/employee_360.xml',
             'from': 'pb_employee_vault/static/src/js/employee_360.js:stageFiles',
             'note_kind': 'know',
             'target': ':root .pev-drawer .pev-drop > span',
             'plain': {'en': 'Choose files from your computer or drop them into the box for the right category. You get '
                             'a list of the files to check before uploading them to this employee’s record.',
                       'vi': 'Bạn chọn tệp trên máy hoặc thả vào ô của đúng nhóm giấy tờ. Màn hình sẽ liệt kê các tệp để '
                             'bạn kiểm tra trước khi tải lên hồ sơ của nhân viên.'},
             'example': {'en': 'Lan gives you a certificate as a PDF. Drop it into the qualifications category, check '
                               'its name and add the dates printed on it.',
                         'vi': 'Lan gửi chứng chỉ dạng PDF. Bạn thả tệp vào nhóm văn bằng, kiểm tra tên tệp và nhập các '
                               'ngày ghi trên chứng chỉ.'},
             'note': {'en': 'Choose JPG, PNG or PDF files. Each file can be up to 10 MB. One selection can contain up to '
                            '20 files and up to 50 MB in total.',
                      'vi': 'Bạn chọn tệp JPG, PNG hoặc PDF. Mỗi tệp tối đa 10 MB. Một lần chọn được tối đa 20 tệp, tổng '
                            'dung lượng không quá 50 MB.'},
             'how': {'en': 'The selection belongs to the category where you dropped the files or opened the file picker.',
                     'vi': 'Các tệp đã chọn thuộc nhóm mà bạn vừa thả tệp vào hoặc bấm để chọn tệp.'},
             'if_changed': {'en': 'Choosing files opens a list for checking. Use Upload after the list and its dates are '
                                  'right.',
                            'vi': 'Khi bạn chọn tệp, danh sách hiện ra để kiểm tra. Khi danh sách và các ngày đã đúng, '
                                  'bạn bấm Tải lên.'}},
            {'key': 'profile_doc_issue',
             'column': {'en': 'Issue date (optional)', 'vi': 'Ngày cấp (không bắt buộc)'},
             'derived': True,
             'label_source': 'pb_employee_vault/static/src/xml/employee_360.xml',
             'from': 'pb_employee_vault/models/pb_people_360.py:vault_upload_batch',
             'note_kind': 'know',
             'target': ':root .pev-drawer .pev-upload-dates label:first-child',
             'plain': {'en': 'If the document says when it was issued, you can enter that date beside this file. It is '
                             'the date on the document, which may be much earlier than the day you upload it.',
                       'vi': 'Nếu giấy tờ ghi ngày cấp, bạn có thể nhập ngày đó bên cạnh tệp. Đây là ngày in trên giấy '
                             'tờ, có thể sớm hơn nhiều so với ngày tải lên.'},
             'example': {'en': 'An gives you a certificate in December. It says it was issued on 18 November. Enter 18 '
                               'November as the issue date.',
                         'vi': 'An nộp chứng chỉ vào tháng 12. Trên chứng chỉ ghi cấp ngày 18/11. Bạn điền 18/11 vào ô '
                               'ngày cấp.'},
             'note': {'en': 'You can leave this date empty. If you enter both dates, the expiry date must be on or after '
                            'the issue date.',
                      'vi': 'Bạn có thể để trống ngày cấp. Nếu nhập cả hai ngày, ngày hết hạn phải bằng hoặc sau ngày '
                            'cấp.'},
             'how': {'en': 'The date you enter is saved with this particular document when the upload succeeds.',
                     'vi': 'Ngày bạn nhập sẽ được lưu cùng đúng giấy tờ này khi tải lên thành công.'},
             'if_changed': {'en': 'Changing the date in this row before uploading changes only the date you are about to '
                                  'save for this file.',
                            'vi': 'Nếu sửa ngày trước khi tải lên, bạn chỉ sửa ngày sắp lưu cho tệp trên dòng này.'}},
            {'key': 'profile_doc_expiry',
             'column': {'en': 'Expiry date', 'vi': 'Ngày hết hạn'},
             'derived': True,
             'label_source': 'pb_employee_vault/static/src/xml/employee_360.xml',
             'from': 'pb_employee_vault/models/pb_people_360.py:vault_upload_batch',
             'note_kind': 'know',
             'target': ':root .pev-drawer .pev-upload-dates label:nth-child(2)',
             'use_heading': True,
             'plain': {'en': 'Enter the last day this document is valid. Some categories require the date for every file '
                             'and others let you leave it empty. Read the word beside the date box for this file.',
                       'vi': 'Bạn nhập ngày cuối cùng giấy tờ còn hiệu lực. Có nhóm bắt buộc điền ngày cho từng tệp, có '
                             'nhóm cho phép để trống. Hãy xem ghi chú cạnh ô ngày của tệp này.'},
             'example': {'en': 'A licence is valid until 30 June 2027. Enter 30 June 2027 even if you are uploading the '
                               'file in December 2026.',
                         'vi': 'Giấy phép có hiệu lực đến ngày 30/6/2027. Bạn nhập ngày 30/6/2027 dù tải lên vào tháng '
                               '12/2026.'},
             'note': {'en': 'If you also enter an issue date, the expiry date can be the same day or later. Check the '
                            'year if the upload says the dates are out of order.',
                      'vi': 'Nếu có cả ngày cấp, ngày hết hạn có thể cùng ngày hoặc muộn hơn. Nếu hệ thống báo sai thứ '
                            'tự ngày, bạn kiểm tra lại cả năm.'},
             'how': {'en': 'The saved expiry date is used to show how much time the document has left.',
                     'vi': 'Ngày hết hạn đã lưu được dùng để hiển thị giấy tờ còn hiệu lực bao lâu.'},
             'if_changed': {'en': 'Changing this date before uploading changes the date the employee’s document will '
                                  'show after it is saved.',
                            'vi': 'Nếu sửa ngày này trước khi tải lên, giấy tờ trong hồ sơ nhân viên sẽ hiện ngày mới '
                                  'sau khi được lưu.'}},
            {'key': 'profile_doc_remove',
             'column': {'en': 'Remove', 'vi': 'Bỏ khỏi danh sách'},
             'derived': True,
             'label_source': 'pb_employee_vault/static/src/xml/employee_360.xml',
             'from': 'pb_employee_vault/static/src/js/employee_360.js:removeUploadFile',
             'note_kind': 'know',
             'target': ':root .pev-drawer .pev-upload-name button',
             'plain': {'en': 'Take this file out of the selection you are preparing. Use it if you picked the wrong scan '
                             'or included the same paper twice.',
                       'vi': 'Bạn bỏ tệp này khỏi danh sách đang chuẩn bị tải lên. Dùng nút này nếu chọn nhầm bản quét '
                             'hoặc chọn cùng một giấy tờ hai lần.'},
             'example': {'en': 'You select a licence and an unrelated receipt. Press Remove beside the receipt and keep '
                               'the licence in the selection.',
                         'vi': 'Bạn chọn một giấy phép cùng một biên lai không liên quan. Hãy bấm bỏ ở dòng biên lai để '
                               'giữ lại giấy phép trong danh sách.'},
             'note': {'en': 'Check the name on the same row as the button. Files already stored in the employee’s record '
                            'are separate from this list.',
                      'vi': 'Bạn kiểm tra tên tệp trên cùng dòng với nút. Những tệp đã lưu trong hồ sơ nhân viên nằm '
                            'riêng với danh sách đang chọn.'},
             'how': {'en': 'The button removes the selected row and its dates from the pending upload.',
                     'vi': 'Nút này bỏ dòng đã chọn cùng các ngày trên dòng khỏi danh sách chờ tải lên.'},
             'if_changed': {'en': 'If you remove the wrong file, choose it again and check its dates before uploading.',
                            'vi': 'Nếu bỏ nhầm tệp, bạn chọn lại tệp đó và kiểm tra ngày trước khi tải lên.'}},
            {'key': 'profile_doc_upload',
             'column': {'en': 'Upload', 'vi': 'Tải lên'},
             'derived': True,
             'label_source': 'pb_employee_vault/static/src/xml/employee_360.xml',
             'from': 'pb_employee_vault/models/pb_people_360.py:vault_upload_batch',
             'note_kind': 'know',
             'target': ':root .pev-drawer .pev-upload-buttons button[type=submit]',
             'use_heading': True,
             'plain': {'en': 'Save the selected files to this employee’s record under the category you chose. The number '
                             'on the button is how many files you are about to upload together.',
                       'vi': 'Bạn lưu các tệp đã chọn vào đúng nhóm giấy tờ trong hồ sơ của nhân viên này. Số trên nút '
                             'cho biết bao nhiêu tệp sẽ được tải lên cùng lúc.'},
             'example': {'en': 'You have selected two certificates. Check both names and dates. Press Upload to save '
                               'both in the employee’s qualifications category.',
                         'vi': 'Bạn đã chọn hai chứng chỉ. Hãy kiểm tra tên và ngày của cả hai rồi bấm Tải lên để lưu '
                               'vào nhóm văn bằng của nhân viên.'},
             'note': {'en': 'If an upload fails, read the message and correct the problem before trying again. The panel '
                            'keeps your selection available to retry.',
                      'vi': 'Nếu tải lên không thành công, bạn đọc thông báo và sửa lỗi trước khi thử lại. Bảng giữ lại '
                            'danh sách tệp đã chọn để bạn có thể thử lại.'},
             'how': {'en': 'The system checks the files and required dates before saving the selection together.',
                     'vi': 'Hệ thống kiểm tra các tệp và ngày bắt buộc trước khi lưu cả nhóm đã chọn.'},
             'if_changed': {'en': 'After a successful upload, the files appear under this category. You can open a file '
                                  'there to check the copy that was saved.',
                            'vi': 'Khi tải lên thành công, các tệp hiện trong nhóm này. Bạn có thể mở tệp tại đó để kiểm '
                                  'tra bản đã lưu.'}},
            {'key': 'profile_doc_cancel',
             'column': {'en': 'Cancel', 'vi': 'Hủy'},
             'derived': True,
             'label_source': 'pb_employee_vault/static/src/xml/employee_360.xml',
             'from': 'pb_employee_vault/static/src/js/employee_360.js:uploadSelected',
             'note_kind': 'know',
             'target': ':root .pev-drawer .pev-upload-buttons button[type=button]',
             'plain': {'en': 'Close the list of files you were preparing to upload. Use Cancel if you have chosen the '
                             'wrong employee or category and want to start again.',
                       'vi': 'Bạn đóng danh sách tệp đang chuẩn bị tải lên. Dùng Hủy nếu chọn nhầm nhân viên hoặc nhóm '
                             'giấy tờ và muốn chọn lại.'},
             'example': {'en': 'You picked a licence while looking at An’s record, then realised it belongs to Lan. '
                               'Cancel this selection and open Lan’s record before choosing it again.',
                         'vi': 'Bạn chọn giấy phép khi đang xem hồ sơ An rồi nhận ra giấy đó thuộc về Lan. Hãy hủy lượt '
                               'chọn, mở hồ sơ Lan rồi chọn lại tệp.'},
             'note': {'en': 'Cancel applies to the pending files and dates in this selection. Your original files stay '
                            'on your computer.',
                      'vi': 'Hủy áp dụng cho các tệp và ngày đang chờ trong lượt chọn này. Tệp gốc vẫn ở trên máy của '
                            'bạn.'},
             'how': {'en': 'This button closes the pending upload form before files are saved.',
                     'vi': 'Nút này đóng biểu mẫu chờ tải lên trước khi lưu các tệp.'},
             'if_changed': {'en': 'To add any of those files later, select them again under the correct category.',
                            'vi': 'Muốn thêm tệp sau đó, bạn chọn lại tệp trong đúng nhóm giấy tờ.'}},
            {'key': 'profile_doc_view',
             'column': {'en': 'View', 'vi': 'Chế độ xem'},
             'derived': True,
             'label_source': 'pb_employee_vault/static/src/xml/employee_360.xml',
             'from': 'pb_employee_vault/models/pb_people_360.py:_doc_payload',
             'note_kind': 'know',
             'target': ':root .pev-drawer .pev-doc-actions a',
             'plain': {'en': 'Open the saved file on this document’s row in a separate browser tab. Check the employee '
                             'and file name before you open it.',
                       'vi': 'Bạn mở tệp đã lưu trên dòng giấy tờ này trong một thẻ trình duyệt riêng. Hãy kiểm tra tên '
                             'nhân viên và tên tệp trước khi mở.'},
             'example': {'en': 'Two certificates are on Lan’s record. Press View on the newer certificate to read that '
                               'specific file.',
                         'vi': 'Hồ sơ Lan có hai chứng chỉ. Bạn bấm Xem trên dòng chứng chỉ mới hơn để mở đúng tệp đó.'},
             'note': {'en': 'Opening the file and marking it verified are separate actions. You can read the file first '
                            'and then return to decide whether to verify it.',
                      'vi': 'Mở tệp và xác nhận đã kiểm tra là hai thao tác riêng. Bạn có thể xem tệp trước rồi quay lại '
                            'quyết định có xác nhận hay không.'},
             'how': {'en': 'The link belongs to the attachment saved for the document on this row.',
                     'vi': 'Liên kết mở tệp đính kèm đã lưu cho giấy tờ trên dòng này.'},
             'if_changed': {'en': 'Opening a file leaves its name, dates and verification status as they were.',
                            'vi': 'Mở tệp để xem không làm thay đổi tên, ngày hoặc trạng thái xác nhận của giấy tờ.'}},
            {'key': 'profile_doc_verify',
             'column': {'en': 'Verify', 'vi': 'Xác minh'},
             'derived': True,
             'label_source': 'pb_employee_vault/static/src/xml/employee_360.xml',
             'from': 'pb_employee_vault/models/employee_document.py:action_verify',
             'note_kind': 'know',
             'plain': {'en': 'After checking the document, mark it as verified. The record keeps the name of the account '
                             'that verified it and the time the check was recorded.',
                       'vi': 'Sau khi kiểm tra giấy tờ, bạn đánh dấu đã xác minh. Hồ sơ lưu người thực hiện và thời điểm '
                             'ghi nhận việc xác minh.'},
             'example': {'en': 'Lan’s licence shows the same name and expiry date as her record. After checking the '
                               'copy, the HR reviewer presses Verify on that licence.',
                         'vi': 'Tên và ngày hết hạn trên giấy phép của Lan khớp với hồ sơ. Sau khi đối chiếu bản đã lưu, '
                               'người phụ trách nhân sự bấm Xác minh trên dòng giấy phép.'},
             'note': {'en': 'Verification records a person’s check. The expiry date is tracked separately, so a verified '
                            'document can still expire.',
                      'vi': 'Trạng thái xác minh ghi nhận việc một người đã kiểm tra. Ngày hết hạn được theo dõi riêng '
                            'nên giấy tờ đã xác minh vẫn có thể hết hạn.'},
             'how': {'en': 'The system records who pressed Verify and when they did it.',
                     'vi': 'Hệ thống ghi người đã bấm Xác minh và thời điểm thực hiện.'},
             'if_changed': {'en': 'The shield shows the document as verified. Unverify is then available if the check '
                                  'needs to be withdrawn.',
                            'vi': 'Biểu tượng khiên cho biết giấy tờ đã xác minh. Nút bỏ xác minh sẽ xuất hiện để có thể '
                                  'thu lại xác nhận khi cần.'},
             'target': ':root .pev-drawer [data-coach="pe-doc-verify"]'},
            {'key': 'profile_doc_unverify',
             'column': {'en': 'Unverify', 'vi': 'Hủy xác minh'},
             'derived': True,
             'label_source': 'pb_employee_vault/static/src/xml/employee_360.xml',
             'from': 'pb_employee_vault/models/employee_document.py:action_unverify',
             'note_kind': 'know',
             'target': ':root .pev-drawer [data-coach="pe-doc-unverify"]',
             'plain': {'en': 'Remove the verification mark from this document if it needs checking again. The document '
                             'stays on the employee’s record.',
                       'vi': 'Bạn bỏ dấu xác minh của giấy tờ này nếu cần kiểm tra lại. Giấy tờ vẫn nằm trong hồ sơ nhân '
                             'viên.'},
             'example': {'en': 'A licence was marked verified before the reviewer noticed the name was different. Use '
                               'Unverify on that licence while the difference is investigated.',
                         'vi': 'Giấy phép đã được xác minh nhưng sau đó người kiểm tra nhận thấy tên không khớp. Bạn bỏ '
                               'xác minh trên dòng giấy phép đó trong lúc làm rõ.'},
             'note': {'en': 'This clears the recorded verifier and verification time for the document. Use View if you '
                            'only want to read the saved file.',
                      'vi': 'Thao tác này xóa thông tin người xác minh và thời điểm xác minh của giấy tờ. Nếu chỉ muốn '
                            'đọc bản đã lưu, bạn bấm Xem.'},
             'how': {'en': 'The button applies to the document named on the same row.',
                     'vi': 'Nút này áp dụng cho giấy tờ trên cùng dòng.'},
             'if_changed': {'en': 'After you remove the mark, the file can be verified again following a new check.',
                            'vi': 'Sau khi bỏ dấu xác minh, bạn có thể xác minh lại tệp sau lần kiểm tra mới.'}},
            {'key': 'profile_doc_legacy',
             'column': {'en': 'Existing ID and licence files', 'vi': 'Tệp giấy tờ tùy thân và giấy phép đã có'},
             'derived': True,
             'label_source': 'pb_employee_vault/static/src/xml/employee_360.xml',
             'from': 'pb_employee_vault/models/pb_people_360.py:_legacy_documents_for',
             'note_kind': 'know',
             'target': ':root .pev-drawer .pev-legacy-docs h4',
             'plain': {'en': "Use these links to download a copy of an ID or driving licence "
                             "already saved directly on this employee’s record. You can find "
                             "the earlier copy here even if the document categories above are "
                             "empty.",
                       'vi': "Bạn dùng các liên kết này để tải về bản giấy tờ tùy thân hoặc "
                             "giấy phép lái xe đã lưu trực tiếp trong hồ sơ nhân viên. Bạn "
                             "vẫn tìm được bản cũ ở đây ngay cả khi các nhóm tài liệu phía "
                             "trên còn trống."},
             'example': {'en': "An’s driving licence was saved on his employee record before "
                               "anyone uploaded a file into the categories above. Press "
                               "Driving licence to download that earlier copy.",
                         'vi': "Giấy phép lái xe của An đã được lưu trong hồ sơ trước khi có "
                               "ai tải tệp lên các nhóm phía trên. Bạn bấm vào liên kết giấy "
                               "phép lái xe để tải bản đã lưu đó về."},
             'note': {'en': 'The panel only shows a link when a file is present and your account can see that field.',
                      'vi': 'Bảng chỉ hiện liên kết khi đã có tệp và tài khoản của bạn được phép xem mục tương ứng.'},
             'how': {'en': 'The panel reads the existing employee file and makes a link to it. It keeps the older file '
                           'in its original place.',
                     'vi': 'Bảng đọc tệp có sẵn trong hồ sơ nhân viên rồi tạo liên kết đến tệp. Tệp cũ vẫn nằm ở vị trí '
                           'ban đầu.'},
             'if_changed': {'en': 'Opening the link retrieves the existing file. It does not add another upload to the '
                                  'total above.',
                            'vi': 'Mở liên kết sẽ lấy tệp đã có. Thao tác này không làm tăng số tệp đã tải lên bên '
                                  'trên.'}},
            {'key': 'profile_timeline_more',
             'column': {'en': 'Load more', 'vi': 'Tải thêm'},
             'derived': True,
             'label_source': 'pb_employee_vault/static/src/xml/employee_360.xml',
             'from': 'pb_employee_vault/models/pb_people_360.py:get_timeline_page',
             'note_kind': 'know',
             'target': ':root .pev-drawer .pev-tl-more button',
             'plain': {'en': 'Show the next entries in this employee’s history. The list starts with the most recent '
                             'dated entries, so use this button when you want to look further back.',
                       'vi': 'Bạn xem tiếp các mục trong lịch sử của nhân viên này. Những mục có ngày gần nhất nằm đầu '
                             'danh sách. Bạn bấm nút này khi muốn xem xa hơn về trước.'},
             'example': {'en': 'The panel has shown 100 of 125 entries. Press Load more to bring the remaining 25 into '
                               'the list.',
                         'vi': 'Bảng đang hiện 100 trong 125 mục. Bạn bấm Tải thêm để xem 25 mục còn lại.'},
             'note': {'en': 'Loading more history is a reading action. It leaves the employee’s records as they were.',
                      'vi': 'Tải thêm là thao tác để xem lịch sử. Hồ sơ nhân viên vẫn giữ nguyên.'},
             'how': {'en': 'The panel asks for the next group after the entries it already shows. One group can contain '
                           'up to 100 entries.',
                     'vi': 'Bảng lấy nhóm tiếp theo sau các mục đang hiển thị. Mỗi nhóm có tối đa 100 mục.'},
             'if_changed': {'en': 'After the last entries have loaded, the button disappears.',
                            'vi': 'Khi đã tải hết các mục cuối cùng, nút sẽ biến mất.'}},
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
