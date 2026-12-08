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
    'label': {'en': 'Home checks the bank details on each employee’s record to find people in a pay run who have no account recorded.',
              'vi': 'Trang chủ kiểm tra thông tin ngân hàng trên hồ sơ từng nhân viên để tìm người trong đợt lương chưa có tài khoản được ghi nhận.'},
    'ref': 'pb_dashboard/models/home_data.py:_home_bank_link',
    'via': 'hr.employee.account_number',
}
_ELIGIBLE_READER = {
    'label': {'en': 'When you start a pay run for a period, the company and contract dates help decide who can receive a payslip for that period.',
              'vi': 'Khi bạn mở đợt lương cho một kỳ, hệ thống dựa vào công ty và thời hạn hợp đồng để xác định những ai có thể được lập phiếu lương cho kỳ đó.'},
    'ref': 'pb_payrun_wizard/models/pb_payrun_wizard.py:_eligible_employees',
    'via': 'hr.contract.state',
}

MANIFESTS = {
    'employees': {
        'model': None,
        'templates': [_XML, _JS, 'pb_employee_vault/static/src/xml/employee_360.xml',
                      'pb_scheme_map/static/src/xml/scheme_map.xml',
                      'pb_training/models/pb_training_required.py',
                      'pb_employee_vault/models/employee_details.py',
                      'pb_employee_vault/models/payroll_profile.py',
                      'hr/models/hr_employee.py', 'hr/i18n/hr.pot',
                      'hr/models/hr_version.py',
                      'pb_form_studio_people/models/premium_section.py',
                      'pb_onboarding/models/hr_employee.py', 'pb_clock/models/hr_employee.py',
                      'pb_hr_payroll_formula/models/hr_employee.py'],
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
                    {'label': {'en': 'Contracts adds the wages on running contracts to show the total wage on the board.',
                               'vi': 'Bảng Hợp đồng cộng tiền lương trên các hợp đồng đang có hiệu lực để hiển thị tổng lương.'},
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
             'label_source': 'pb_employee_vault/static/src/xml/employee_360.xml',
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
            {'key': 'profile_identity_legal_name',
             'derived': True,
             'column': {'en': 'Legal Name', 'vi': 'Tên pháp lý'},
             'from': 'pb_form_studio_people/models/premium_section.py:get_view',
             'label_source': 'hr/i18n/hr.pot',
             'target': ':root .pev-drawer .pb-workspace-section .pb-job-field:has(> .o_field_widget[name="legal_name"]) > label',
             'note_kind': 'know',
             'plain': {'en': 'This is the full name saved in the employee’s legal name field. When that field has no '
                             'name of its own, the employee record starts it with the employee’s name. Check the '
                             'spelling against the document you are using.',
                       'vi': 'Đây là họ tên đầy đủ lưu ở mục tên pháp lý của nhân viên. Khi mục này chưa có tên riêng, '
                             'hồ sơ ban đầu điền tên nhân viên vào đây. Bạn đối chiếu cách viết với giấy tờ đang '
                             'dùng.'},
             'example': {'en': 'The employee list says Mai. Her Legal name reads Nguyễn An Mai. When checking a '
                               'document that gives her full name, read this line.',
                         'vi': 'Danh sách nhân viên ghi Mai. Mục Tên pháp lý ghi Nguyễn An Mai. Khi đối chiếu một giấy '
                               'tờ có đủ họ tên, bạn đọc dòng này.'},
             'note': {'en': 'Seeing a name here does not tell you who checked the person’s papers. This line shows the '
                            'saved name.',
                      'vi': 'Dòng này cho biết tên đã lưu. Chỉ nhìn thấy tên ở đây chưa cho biết ai đã đối chiếu giấy '
                            'tờ của nhân viên.'},
             'how': {'en': 'Personal shows the value saved on this employee’s form. The fields you can see and change '
                           'depend on your access.',
                     'vi': 'Thẻ Cá nhân hiện giá trị đã lưu trên biểu mẫu của nhân viên này. Những mục bạn có thể xem '
                           'và sửa phụ thuộc vào quyền truy cập của bạn.'},
             'if_changed': {'en': 'If Edit is available, open it to make a correction. Save keeps your changes on this '
                                  'employee’s record. Cancel leaves the previous entry in place.',
                            'vi': 'Nếu có nút Sửa, bạn bấm nút đó để chỉnh thông tin. Nút Lưu ghi thay đổi vào hồ sơ '
                                  'nhân viên này. Nếu bỏ thay đổi, thông tin cũ vẫn giữ nguyên.'},
             'use_heading': False},
            {'key': 'profile_identity_pb_legal_first_name',
             'derived': True,
             'column': {'en': 'Legal given name', 'vi': 'Tên (theo giấy tờ)'},
             'from': 'pb_form_studio_people/models/premium_section.py:get_view',
             'label_source': 'pb_employee_vault/models/payroll_profile.py',
             'target': ':root .pev-drawer .pb-workspace-section .pb-job-field:has(> .o_field_widget[name="pb_legal_first_name"]) > label',
             'note_kind': 'know',
             'plain': {'en': 'This is the given name entered separately in the employee record. Some records hold a '
                             'full legal name as well. Use the separate name when you need to check which part was '
                             'recorded as the given name.',
                       'vi': 'Đây là phần tên được nhập riêng trong hồ sơ nhân viên. Một số hồ sơ còn có cả họ tên đầy '
                             'đủ. Khi cần biết phần nào được lưu là tên, bạn xem dòng này.'},
             'example': {'en': 'An employee’s full name is Nguyễn Mai. The separate given name reads Mai. Compare that '
                               'entry with the given name on her document.',
                         'vi': 'Một nhân viên có họ tên đầy đủ là Nguyễn Mai. Mục tên riêng ghi Mai. Bạn so mục này '
                               'với phần tên trên giấy tờ của nhân viên.'},
             'note': {'en': 'The panel reads the separately saved text. It does not split the full name into words to '
                            'produce this line.',
                      'vi': 'Bảng đọc phần tên đã lưu riêng. Hệ thống không tách từng chữ của họ tên đầy đủ để điền '
                            'dòng này.'},
             'how': {'en': 'Personal shows the value saved on this employee’s form. The fields you can see and change '
                           'depend on your access.',
                     'vi': 'Thẻ Cá nhân hiện giá trị đã lưu trên biểu mẫu của nhân viên này. Những mục bạn có thể xem '
                           'và sửa phụ thuộc vào quyền truy cập của bạn.'},
             'if_changed': {'en': 'If Edit is available, open it to make a correction. Save keeps your changes on this '
                                  'employee’s record. Cancel leaves the previous entry in place.',
                            'vi': 'Nếu có nút Sửa, bạn bấm nút đó để chỉnh thông tin. Nút Lưu ghi thay đổi vào hồ sơ '
                                  'nhân viên này. Nếu bỏ thay đổi, thông tin cũ vẫn giữ nguyên.'},
             'use_heading': False},
            {'key': 'profile_identity_pb_legal_last_name',
             'derived': True,
             'column': {'en': 'Legal family name', 'vi': 'Họ (theo giấy tờ)'},
             'from': 'pb_form_studio_people/models/premium_section.py:get_view',
             'label_source': 'pb_employee_vault/models/payroll_profile.py',
             'target': ':root .pev-drawer .pb-workspace-section .pb-job-field:has(> .o_field_widget[name="pb_legal_last_name"]) > label',
             'note_kind': 'know',
             'plain': {'en': 'This is the family name recorded separately for this employee. A family name can contain '
                             'more than one word. Read the whole entry when comparing it with an identity document.',
                       'vi': 'Đây là phần họ được lưu riêng cho nhân viên này. Họ có thể gồm nhiều từ. Bạn đọc toàn bộ '
                             'mục này khi đối chiếu với giấy tờ tùy thân.'},
             'example': {'en': 'Mai’s employee record gives Nguyễn as her family name. In the Personal tab, Legal '
                               'family name shows Nguyễn even if the name above the panel reads Mai.',
                         'vi': 'Hồ sơ của Mai ghi họ Nguyễn. Trong thẻ Cá nhân, mục Họ (theo giấy tờ) hiện Nguyễn dù '
                               'tên ở đầu bảng chỉ ghi Mai.'},
             'note': {'en': 'The full legal name and the separately recorded family name can be checked on the same '
                            'form.',
                      'vi': 'Bạn có thể đối chiếu họ tên pháp lý đầy đủ với phần họ lưu riêng ngay trên cùng biểu '
                            'mẫu.'},
             'how': {'en': 'Personal shows the value saved on this employee’s form. The fields you can see and change '
                           'depend on your access.',
                     'vi': 'Thẻ Cá nhân hiện giá trị đã lưu trên biểu mẫu của nhân viên này. Những mục bạn có thể xem '
                           'và sửa phụ thuộc vào quyền truy cập của bạn.'},
             'if_changed': {'en': 'If Edit is available, open it to make a correction. Save keeps your changes on this '
                                  'employee’s record. Cancel leaves the previous entry in place.',
                            'vi': 'Nếu có nút Sửa, bạn bấm nút đó để chỉnh thông tin. Nút Lưu ghi thay đổi vào hồ sơ '
                                  'nhân viên này. Nếu bỏ thay đổi, thông tin cũ vẫn giữ nguyên.'},
             'use_heading': False},
            {'key': 'profile_identity_birthday',
             'derived': True,
             'column': {'en': 'Birthday', 'vi': 'Ngày sinh'},
             'from': 'pb_form_studio_people/models/premium_section.py:get_view',
             'label_source': 'hr/models/hr_employee.py',
             'target': ':root .pev-drawer .pb-workspace-section .pb-job-field:has(> .o_field_widget[name="birthday"]) > label',
             'note_kind': 'know',
             'plain': {'en': 'This is the employee’s date of birth. Check the month as well as the day when comparing '
                             'a date in another language or on another document.',
                       'vi': 'Đây là ngày sinh của nhân viên. Khi đối chiếu giấy tờ hoặc màn hình dùng ngôn ngữ khác, '
                             'bạn kiểm tra cả ngày lẫn tháng.'},
             'example': {'en': 'Mai was born on 8 March 1995. If you are unsure whether 03/08 means March or August, '
                               'open the date picker in Edit and check which month it shows.',
                         'vi': 'Mai sinh ngày 8 tháng 3 năm 1995. Nếu chưa rõ 03/08 là tháng 3 hay tháng 8, bạn mở '
                               'phần Sửa và xem tháng được chọn trong lịch.'},
             'note': {'en': 'Show to all employees is a separate choice. Read it before changing which birthday '
                            'information is visible to colleagues.',
                      'vi': 'Hiển thị cho tất cả nhân viên là một lựa chọn riêng. Bạn đọc mục đó trước khi thay đổi '
                            'thông tin sinh nhật mà đồng nghiệp có thể xem.'},
             'how': {'en': 'Personal shows the value saved on this employee’s form. The fields you can see and change '
                           'depend on your access.',
                     'vi': 'Thẻ Cá nhân hiện giá trị đã lưu trên biểu mẫu của nhân viên này. Những mục bạn có thể xem '
                           'và sửa phụ thuộc vào quyền truy cập của bạn.'},
             'if_changed': {'en': 'If Edit is available, open it to make a correction. Save keeps your changes on this '
                                  'employee’s record. Cancel leaves the previous entry in place.',
                            'vi': 'Nếu có nút Sửa, bạn bấm nút đó để chỉnh thông tin. Nút Lưu ghi thay đổi vào hồ sơ '
                                  'nhân viên này. Nếu bỏ thay đổi, thông tin cũ vẫn giữ nguyên.'},
             'use_heading': False},
            {'key': 'profile_identity_place_of_birth',
             'derived': True,
             'column': {'en': 'Place of Birth', 'vi': 'Nơi sinh'},
             'from': 'pb_form_studio_people/models/premium_section.py:get_view',
             'label_source': 'hr/models/hr_employee.py',
             'target': ':root .pev-drawer .pb-workspace-section .pb-job-field:has(> .o_field_widget[name="place_of_birth"]) > label',
             'note_kind': 'know',
             'plain': {'en': 'This is the place of birth written on the employee record. Read the recorded wording '
                             'when you compare it with a document. An employee can be born in one place and live or '
                             'work somewhere else.',
                       'vi': 'Đây là nơi sinh ghi trong hồ sơ nhân viên. Khi đối chiếu với giấy tờ, bạn đọc đúng địa '
                             'danh đã lưu. Một người có thể sinh ở một nơi và sinh sống hoặc làm việc tại nơi khác.'},
             'example': {'en': 'Mai was born in Huế and now lives in Đà Nẵng. Her Place of birth reads Huế. Her '
                               'current address belongs in the contact details.',
                         'vi': 'Mai sinh ở Huế và hiện sống ở Đà Nẵng. Mục Nơi sinh của Mai ghi Huế. Địa chỉ hiện tại '
                               'nằm ở phần thông tin liên hệ.'},
             'note': {'en': 'Country of Birth is a separate field beside the place of birth. Check both if you need a '
                            'city and a country.',
                      'vi': 'Quốc gia nơi sinh là một mục riêng bên cạnh nơi sinh. Nếu cần cả thành phố và quốc gia, '
                            'bạn kiểm tra cả hai mục.'},
             'how': {'en': 'Personal shows the value saved on this employee’s form. The fields you can see and change '
                           'depend on your access.',
                     'vi': 'Thẻ Cá nhân hiện giá trị đã lưu trên biểu mẫu của nhân viên này. Những mục bạn có thể xem '
                           'và sửa phụ thuộc vào quyền truy cập của bạn.'},
             'if_changed': {'en': 'If Edit is available, open it to make a correction. Save keeps your changes on this '
                                  'employee’s record. Cancel leaves the previous entry in place.',
                            'vi': 'Nếu có nút Sửa, bạn bấm nút đó để chỉnh thông tin. Nút Lưu ghi thay đổi vào hồ sơ '
                                  'nhân viên này. Nếu bỏ thay đổi, thông tin cũ vẫn giữ nguyên.'},
             'use_heading': False},
            {'key': 'profile_identity_sex',
             'derived': True,
             'column': {'en': 'Gender', 'vi': 'Giới tính'},
             'from': 'pb_form_studio_people/models/premium_section.py:get_view',
             'label_source': 'hr/models/hr_version.py',
             'target': ':root .pev-drawer .pb-workspace-section .pb-job-field:has(> .o_field_widget[name="sex"]) > label',
             'note_kind': 'know',
             'plain': {'en': 'This is the gender selected on the employee record. When you open Edit, the field offers '
                             'the choices available for this record.',
                       'vi': 'Đây là giới tính đã chọn trong hồ sơ nhân viên. Khi bạn mở phần Sửa, mục này cho biết '
                             'các lựa chọn có thể dùng cho hồ sơ đang xem.'},
             'example': {'en': 'If Gender is empty on An’s record, check the information needed for the record before '
                               'selecting an entry.',
                         'vi': 'Nếu mục Giới tính trong hồ sơ của An còn trống, bạn kiểm tra thông tin cần ghi trước '
                               'khi chọn giá trị.'},
             'note': {'en': 'The value comes from the saved choice. The employee’s name does not establish which entry '
                            'to select.',
                      'vi': 'Giá trị này lấy từ lựa chọn đã lưu. Tên nhân viên không đủ để xác định nên chọn mục nào.'},
             'how': {'en': 'Personal shows the value saved on this employee’s form. The fields you can see and change '
                           'depend on your access.',
                     'vi': 'Thẻ Cá nhân hiện giá trị đã lưu trên biểu mẫu của nhân viên này. Những mục bạn có thể xem '
                           'và sửa phụ thuộc vào quyền truy cập của bạn.'},
             'if_changed': {'en': 'If Edit is available, open it to make a correction. Save keeps your changes on this '
                                  'employee’s record. Cancel leaves the previous entry in place.',
                            'vi': 'Nếu có nút Sửa, bạn bấm nút đó để chỉnh thông tin. Nút Lưu ghi thay đổi vào hồ sơ '
                                  'nhân viên này. Nếu bỏ thay đổi, thông tin cũ vẫn giữ nguyên.'},
             'use_heading': False},
            {'key': 'profile_identity_marital',
             'derived': True,
             'column': {'en': 'Marital Status', 'vi': 'Tình trạng hôn nhân'},
             'from': 'pb_form_studio_people/models/premium_section.py:get_view',
             'label_source': 'hr/models/hr_version.py',
             'target': ':root .pev-drawer .pb-workspace-section .pb-job-field:has(> .o_field_widget[name="marital"]) > label',
             'note_kind': 'know',
             'plain': {'en': 'This is the marital status saved in the employee record. The panel shows the selected '
                             'status as a word. The family section can also hold a spouse’s name, which is a separate '
                             'entry.',
                       'vi': 'Đây là tình trạng hôn nhân lưu trong hồ sơ nhân viên. Bảng hiện tên của trạng thái đã '
                             'chọn. Phần gia đình còn có thể lưu tên vợ hoặc chồng ở một mục riêng.'},
             'example': {'en': 'Mai’s record shows Married. If you need her spouse’s name, look in Family and '
                               'emergency. The status alone does not name the person.',
                         'vi': 'Hồ sơ Mai ghi đã kết hôn. Nếu cần tên vợ hoặc chồng của Mai, bạn xem phần gia đình và '
                               'liên hệ khẩn cấp. Chỉ riêng tình trạng hôn nhân chưa cho biết tên người đó.'},
             'note': {'en': 'Use the saved status when checking this record. A missing spouse name does not establish '
                            'a different status.',
                      'vi': 'Khi kiểm tra hồ sơ, bạn xem tình trạng đã lưu. Việc chưa điền tên vợ hoặc chồng không '
                            'chứng minh tình trạng hôn nhân khác.'},
             'how': {'en': 'Personal shows the value saved on this employee’s form. The fields you can see and change '
                           'depend on your access.',
                     'vi': 'Thẻ Cá nhân hiện giá trị đã lưu trên biểu mẫu của nhân viên này. Những mục bạn có thể xem '
                           'và sửa phụ thuộc vào quyền truy cập của bạn.'},
             'if_changed': {'en': 'If Edit is available, open it to make a correction. Save keeps your changes on this '
                                  'employee’s record. Cancel leaves the previous entry in place.',
                            'vi': 'Nếu có nút Sửa, bạn bấm nút đó để chỉnh thông tin. Nút Lưu ghi thay đổi vào hồ sơ '
                                  'nhân viên này. Nếu bỏ thay đổi, thông tin cũ vẫn giữ nguyên.'},
             'use_heading': False},
            {'key': 'profile_identity_country_id',
             'derived': True,
             'column': {'en': 'Nationality (Country)', 'vi': 'Quốc tịch'},
             'from': 'pb_form_studio_people/models/premium_section.py:get_view',
             'label_source': 'hr/models/hr_version.py',
             'target': ':root .pev-drawer .pb-workspace-section .pb-job-field:has(> .o_field_widget[name="country_id"]) > label',
             'note_kind': 'know',
             'plain': {'en': 'This shows the country selected as the employee’s nationality. The employee can have a '
                             'home address or work site in another country. Use the labelled field that matches the '
                             'question you are checking.',
                       'vi': 'Đây là quốc gia được chọn ở mục quốc tịch của nhân viên. Địa chỉ nhà hoặc nơi làm việc '
                             'có thể thuộc nước khác. Bạn đọc đúng mục có tên tương ứng với thông tin cần kiểm tra.'},
             'example': {'en': 'An’s nationality is Vietnamese and his current job is in Singapore. The nationality '
                               'row shows Vietnam. Look at the job details separately to check his work location.',
                         'vi': 'An có quốc tịch Việt Nam và hiện làm việc tại Singapore. Dòng quốc tịch hiện Việt Nam. '
                               'Khi cần kiểm tra nơi làm việc, bạn xem riêng phần công việc.'},
             'note': {'en': 'The row reads the country saved on the employee record. The panel does not decide '
                            'nationality from the person’s name or address.',
                      'vi': 'Dòng này đọc quốc gia lưu trong hồ sơ. Bảng không suy ra quốc tịch từ họ tên hoặc địa chỉ '
                            'của nhân viên.'},
             'how': {'en': 'Personal shows the value saved on this employee’s form. The fields you can see and change '
                           'depend on your access.',
                     'vi': 'Thẻ Cá nhân hiện giá trị đã lưu trên biểu mẫu của nhân viên này. Những mục bạn có thể xem '
                           'và sửa phụ thuộc vào quyền truy cập của bạn.'},
             'if_changed': {'en': 'If Edit is available, open it to make a correction. Save keeps your changes on this '
                                  'employee’s record. Cancel leaves the previous entry in place.',
                            'vi': 'Nếu có nút Sửa, bạn bấm nút đó để chỉnh thông tin. Nút Lưu ghi thay đổi vào hồ sơ '
                                  'nhân viên này. Nếu bỏ thay đổi, thông tin cũ vẫn giữ nguyên.'},
             'use_heading': False},
            {'key': 'profile_identity_pb_religion',
             'derived': True,
             'column': {'en': 'Religion', 'vi': 'Tôn giáo'},
             'from': 'pb_form_studio_people/models/premium_section.py:get_view',
             'label_source': 'pb_employee_vault/models/payroll_profile.py',
             'target': ':root .pev-drawer .pb-workspace-section .pb-job-field:has(> .o_field_widget[name="pb_religion"]) > label',
             'note_kind': 'know',
             'plain': {'en': 'This optional field records the religion entered for this employee. Access to the field '
                             'is restricted. An empty entry supplies no information about the person.',
                       'vi': 'Mục không bắt buộc này ghi tôn giáo đã nhập cho nhân viên. Chỉ người có quyền mới xem '
                             'được mục này. Nếu mục còn trống, hồ sơ chưa cung cấp thông tin đó.'},
             'example': {'en': 'An HR manager opens an employee’s Personal tab. Religion is empty. The manager can see '
                               'that no entry is displayed and has no basis here for recording a belief.',
                         'vi': 'Quản lý nhân sự mở thẻ Cá nhân của một nhân viên và thấy mục Tôn giáo còn trống. Điều '
                               'đó chỉ cho biết chưa có nội dung hiển thị. Hồ sơ không cho biết nên điền tôn giáo '
                               'nào.'},
             'note': {'en': 'The absence of this line tells you nothing about the employee’s beliefs. It can also be '
                            'hidden by access restrictions.',
                      'vi': 'Việc không thấy dòng này không cho biết tín ngưỡng của nhân viên. Dòng này cũng có thể bị '
                            'ẩn do giới hạn quyền xem.'},
             'how': {'en': 'Personal shows the value saved on this employee’s form. The fields you can see and change '
                           'depend on your access.',
                     'vi': 'Thẻ Cá nhân hiện giá trị đã lưu trên biểu mẫu của nhân viên này. Những mục bạn có thể xem '
                           'và sửa phụ thuộc vào quyền truy cập của bạn.'},
             'if_changed': {'en': 'If Edit is available, open it to make a correction. Save keeps your changes on this '
                                  'employee’s record. Cancel leaves the previous entry in place.',
                            'vi': 'Nếu có nút Sửa, bạn bấm nút đó để chỉnh thông tin. Nút Lưu ghi thay đổi vào hồ sơ '
                                  'nhân viên này. Nếu bỏ thay đổi, thông tin cũ vẫn giữ nguyên.'},
             'use_heading': False},
            {'key': 'profile_identity_pb_blood_type',
             'derived': True,
             'column': {'en': 'Blood type', 'vi': 'Nhóm máu'},
             'from': 'pb_form_studio_people/models/premium_section.py:get_view',
             'label_source': 'pb_employee_vault/models/payroll_profile.py',
             'target': ':root .pev-drawer .pb-workspace-section .pb-job-field:has(> .o_field_widget[name="pb_blood_type"]) > label',
             'note_kind': 'know',
             'plain': {'en': 'This optional field records the blood type entered for this employee. Access to the '
                             'field is restricted. An empty entry supplies no information about the person.',
                       'vi': 'Mục không bắt buộc này ghi nhóm máu đã nhập cho nhân viên. Chỉ người có quyền mới xem '
                             'được mục này. Nếu mục còn trống, hồ sơ chưa cung cấp thông tin đó.'},
             'example': {'en': 'An HR manager opens the Personal tab and reads O+ beside Blood type. That is the text '
                               'saved for this example employee.',
                         'vi': 'Một quản lý nhân sự mở thẻ Cá nhân và thấy O+ cạnh mục Nhóm máu. Đó là nội dung đã lưu '
                               'cho nhân viên trong ví dụ.'},
             'note': {'en': 'The panel displays a recorded detail. It contains no test result or verification date for '
                            'this entry.',
                      'vi': 'Bảng hiện thông tin đã ghi trong hồ sơ. Riêng mục này không cung cấp kết quả xét nghiệm '
                            'hoặc ngày xác minh.'},
             'how': {'en': 'Personal shows the value saved on this employee’s form. The fields you can see and change '
                           'depend on your access.',
                     'vi': 'Thẻ Cá nhân hiện giá trị đã lưu trên biểu mẫu của nhân viên này. Những mục bạn có thể xem '
                           'và sửa phụ thuộc vào quyền truy cập của bạn.'},
             'if_changed': {'en': 'If Edit is available, open it to make a correction. Save keeps your changes on this '
                                  'employee’s record. Cancel leaves the previous entry in place.',
                            'vi': 'Nếu có nút Sửa, bạn bấm nút đó để chỉnh thông tin. Nút Lưu ghi thay đổi vào hồ sơ '
                                  'nhân viên này. Nếu bỏ thay đổi, thông tin cũ vẫn giữ nguyên.'},
             'use_heading': False},
            {'key': 'profile_identity_name',
             'column': {'en': 'Employee Name', 'vi': 'Tên nhân viên'},
             'plain': {'en': 'This is the name on the employee record you opened. Check it before changing personal '
                             'details, especially when two employees have similar names.',
                       'vi': 'Đây là tên trên hồ sơ nhân viên bạn đang mở. Bạn kiểm tra tên trước khi sửa thông tin cá '
                             'nhân, nhất là khi có hai người gần trùng tên.'},
             'example': {'en': 'Two employees are called Mai. Before changing a birthday, read the employee name and '
                               'the rest of the identity details to make sure you opened the right record.',
                         'vi': 'Hai nhân viên cùng tên Mai. Trước khi sửa ngày sinh, bạn đọc tên nhân viên và các '
                               'thông tin nhận dạng khác để chắc chắn đang mở đúng hồ sơ.'},
             'note_kind': 'know',
             'note': {'en': 'The legal name has a separate field. Check that field when you need the full name '
                            'recorded for official use.',
                      'vi': 'Tên pháp lý có mục riêng. Bạn xem mục đó khi cần họ tên đầy đủ được ghi cho giấy tờ chính '
                            'thức.'},
             'derived': True,
             'from': 'pb_form_studio_people/models/premium_section.py:get_view',
             'target': ':root .pev-drawer .pb-workspace-section .pb-job-field:has(> .o_field_widget[name="name"]) > label',
             'use_heading': False,
             'label_source': 'hr/models/hr_employee.py',
             'how': {'en': 'Personal shows the value saved on this employee’s form. The fields you can see and change '
                           'depend on your access.',
                     'vi': 'Thẻ Cá nhân hiện giá trị đã lưu trên biểu mẫu của nhân viên này. Những mục bạn có thể xem '
                           'và sửa phụ thuộc vào quyền truy cập của bạn.'},
             'if_changed': {'en': 'If Edit is available, open it to make a correction. Save keeps your changes on this '
                                  'employee’s record. Cancel leaves the previous entry in place.',
                            'vi': 'Nếu có nút Sửa, bạn bấm nút đó để chỉnh thông tin. Nút Lưu ghi thay đổi vào hồ sơ '
                                  'nhân viên này. Nếu bỏ thay đổi, thông tin cũ vẫn giữ nguyên.'}},
            {'key': 'profile_identity_country_of_birth',
             'column': {'en': 'Country of Birth', 'vi': 'Nơi sinh (quốc gia)'},
             'plain': {'en': 'This is the country recorded for the employee’s birth. There is a separate '
                             'place-of-birth field for the wording of the place, such as a city.',
                       'vi': 'Đây là quốc gia nơi nhân viên sinh ra theo hồ sơ. Mục nơi sinh riêng có thể ghi địa danh '
                             'cụ thể, chẳng hạn tên thành phố.'},
             'example': {'en': 'Mai was born in Huế. Her place of birth can read Huế and her country of birth can read '
                               'Vietnam. These are two separate entries.',
                         'vi': 'Mai sinh tại Huế. Mục nơi sinh có thể ghi Huế, còn mục quốc gia nơi sinh có thể ghi '
                               'Việt Nam. Đây là hai mục riêng.'},
             'note_kind': 'know',
             'note': {'en': 'Read Nationality separately when the question is about citizenship. The two countries can '
                            'be different.',
                      'vi': 'Khi cần kiểm tra quốc tịch, bạn xem riêng mục Quốc tịch. Quốc tịch và nước nơi sinh có '
                            'thể khác nhau.'},
             'derived': True,
             'from': 'pb_form_studio_people/models/premium_section.py:get_view',
             'target': ':root .pev-drawer .pb-workspace-section .pb-job-field:has(> .o_field_widget[name="country_of_birth"]) > label',
             'use_heading': False,
             'label_source': 'hr/models/hr_employee.py',
             'how': {'en': 'Personal shows the value saved on this employee’s form. The fields you can see and change '
                           'depend on your access.',
                     'vi': 'Thẻ Cá nhân hiện giá trị đã lưu trên biểu mẫu của nhân viên này. Những mục bạn có thể xem '
                           'và sửa phụ thuộc vào quyền truy cập của bạn.'},
             'if_changed': {'en': 'If Edit is available, open it to make a correction. Save keeps your changes on this '
                                  'employee’s record. Cancel leaves the previous entry in place.',
                            'vi': 'Nếu có nút Sửa, bạn bấm nút đó để chỉnh thông tin. Nút Lưu ghi thay đổi vào hồ sơ '
                                  'nhân viên này. Nếu bỏ thay đổi, thông tin cũ vẫn giữ nguyên.'}},
            {'key': 'profile_identity_birthday_public_display',
             'column': {'en': 'Show to all employees', 'vi': 'Hiển thị cho tất cả nhân viên'},
             'plain': {'en': 'This choice controls the birthday that the employee record makes available for public '
                             'display. When the date of birth is saved and the box is selected, the public birthday '
                             'contains the day and month.',
                       'vi': 'Lựa chọn này quyết định thông tin sinh nhật mà hồ sơ cho phép hiển thị cho mọi nhân '
                             'viên. Khi đã lưu ngày sinh và đánh dấu ô này, sinh nhật công khai gồm ngày và tháng.'},
             'example': {'en': 'Mai’s birthday is 8 March 1995. With the box selected, her public birthday gives 8 '
                               'March. Her birth year stays out of that public value.',
                         'vi': 'Mai sinh ngày 8 tháng 3 năm 1995. Nếu đánh dấu ô này, sinh nhật công khai của Mai là '
                               'ngày 8 tháng 3. Phần công khai không có năm sinh.'},
             'note_kind': 'know',
             'note': {'en': 'Clearing the choice hides the public birthday. It leaves the birth date stored in the '
                            'employee record.',
                      'vi': 'Bỏ dấu chọn sẽ ẩn sinh nhật công khai. Ngày sinh đã lưu trong hồ sơ nhân viên vẫn giữ '
                            'nguyên.'},
             'derived': True,
             'from': 'pb_form_studio_people/models/premium_section.py:get_view',
             'target': ':root .pev-drawer .pb-workspace-section .pb-job-field:has(> .o_field_widget[name="birthday_public_display"]) > label',
             'use_heading': False,
             'label_source': 'hr/models/hr_employee.py',
             'how': {'en': 'Personal shows the value saved on this employee’s form. The fields you can see and change '
                           'depend on your access.',
                     'vi': 'Thẻ Cá nhân hiện giá trị đã lưu trên biểu mẫu của nhân viên này. Những mục bạn có thể xem '
                           'và sửa phụ thuộc vào quyền truy cập của bạn.'},
             'if_changed': {'en': 'If Edit is available, open it to make a correction. Save keeps your changes on this '
                                  'employee’s record. Cancel leaves the previous entry in place.',
                            'vi': 'Nếu có nút Sửa, bạn bấm nút đó để chỉnh thông tin. Nút Lưu ghi thay đổi vào hồ sơ '
                                  'nhân viên này. Nếu bỏ thay đổi, thông tin cũ vẫn giữ nguyên.'}},
            {'key': 'profile_job_job_id',
             'derived': True,
             'column': {'en': 'Job Position', 'vi': 'Vị trí công việc'},
             'label_source': 'hr/i18n/hr.pot',
             'target': ':root .pev-drawer .pb-workspace-section .pb-job-field:has(> .o_field_widget[name="job_id"]) > '
                       'label',
             'note_kind': 'know',
             'from': 'hr/models/hr_version.py:_compute_job_title',
             'plain': {'en': 'Which job is this employee assigned to? Choose the job from the list. Job Title lets you '
                             'describe the role in the words this employee uses.',
                       'vi': 'Nhân viên này được xếp vào công việc nào? Bạn chọn công việc trong danh sách. Ở mục Chức '
                             'danh, bạn có thể ghi tên gọi cụ thể mà nhân viên dùng cho vai trò của mình.'},
             'example': {'en': 'Mai and Hùng both hold the Accountant position. Mai’s job title can still say Senior '
                               'Accountant.',
                         'vi': 'Mai và Hùng cùng giữ vị trí Kế toán. Chức danh của Mai vẫn có thể là Kế toán viên cao '
                               'cấp.'},
             'example_short': {'en': 'Accountant', 'vi': 'Kế toán'},
             'note': {'en': 'Selecting a different position can fill Job Title with the new position’s name. Read both '
                            'fields before saving.',
                      'vi': 'Khi chọn vị trí khác, mục Chức danh có thể được điền bằng tên vị trí mới. Bạn xem lại cả '
                            'hai mục trước khi lưu.'},
             'how': {'en': 'The position comes from the company’s list of jobs. The employee’s form keeps a link to the '
                           'job you choose.',
                     'vi': 'Vị trí được lấy từ danh sách công việc của công ty. Biểu mẫu nhân viên lưu liên kết đến công '
                           'việc bạn chọn.'},
             'if_changed': {'en': 'After selecting a different position, check Job Title again. Save when both the '
                                  'position and title describe the person’s new role.',
                            'vi': 'Sau khi chọn vị trí khác, bạn kiểm tra lại Chức danh. Chỉ lưu khi cả vị trí và chức '
                                  'danh đều đúng với vai trò mới của nhân viên.'}},
            {'key': 'profile_job_job_title',
             'derived': True,
             'column': {'en': 'Job Title', 'vi': 'Chức danh'},
             'label_source': 'hr/i18n/hr.pot',
             'target': ':root .pev-drawer .pb-workspace-section .pb-job-field:has(> .o_field_widget[name="job_title"]) > '
                       'label',
             'note_kind': 'know',
             'from': 'hr/models/hr_version.py:_inverse_job_title',
             'plain': {'en': 'This is the wording used for this employee’s role. It starts with the name of the selected '
                             'job position, and you can enter a more specific title.',
                       'vi': 'Đây là tên gọi cho vai trò của nhân viên này. Ban đầu mục này lấy tên vị trí công việc đã '
                             'chọn. Bạn có thể nhập chức danh cụ thể hơn.'},
             'example': {'en': 'Lan selects Accountant as the position and enters Senior Accountant as Mai’s title. Both '
                               'names belong on the same employment record.',
                         'vi': 'Lan chọn vị trí Kế toán và nhập chức danh Kế toán viên cao cấp cho Mai. Hai tên này cùng '
                               'nằm trên một hồ sơ công tác.'},
             'example_short': {'en': 'Senior Accountant', 'vi': 'Kế toán viên cao cấp'},
             'note': {'en': 'Changing the title keeps the selected position. If you later choose a different position, '
                            'check the title again.',
                      'vi': 'Khi sửa chức danh, vị trí đã chọn vẫn giữ nguyên. Nếu sau đó chọn vị trí khác, bạn hãy kiểm '
                            'tra lại chức danh.'},
             'how': {'en': 'The position supplies a starting title. If you enter different wording, the form records it '
                           'as this person’s own title.',
                     'vi': 'Vị trí cung cấp tên ban đầu. Nếu bạn nhập tên khác, biểu mẫu ghi nhận đó là chức danh riêng '
                           'của nhân viên này.'},
             'if_changed': {'en': 'Save the wording you want on this person’s employment record. Other people holding '
                                  'the same position keep their own titles.',
                            'vi': 'Bạn lưu cách ghi chức danh mong muốn trên hồ sơ công tác của người này. Những người '
                                  'khác cùng vị trí vẫn giữ chức danh của họ.'}},
            {'key': 'profile_job_department_id',
             'derived': True,
             'column': {'en': 'Department', 'vi': 'Phòng ban'},
             'label_source': 'hr/i18n/hr.pot',
             'target': ':root .pev-drawer .pb-workspace-section .pb-job-field:has(> '
                       '.o_field_widget[name="department_id"]) > label',
             'note_kind': 'know',
             'from': 'pb_form_studio_people/models/premium_section.py:get_view',
             'plain': {'en': 'This is the department on the employment record you are viewing. Choose the team the '
                             'person belongs to within the company.',
                       'vi': 'Đây là phòng ban ghi trên hồ sơ công tác bạn đang xem. Bạn chọn phòng ban của nhân viên '
                             'trong công ty.'},
             'example': {'en': 'Mai works in Finance and helps Sales for a day. Lan checks whether Mai actually changed '
                               'departments before editing her record.',
                         'vi': 'Mai thuộc phòng Tài chính và sang hỗ trợ phòng Kinh doanh một ngày. Lan kiểm tra xem Mai '
                               'có thực sự chuyển phòng ban hay không trước khi sửa hồ sơ.'},
             'example_short': {'en': 'Finance', 'vi': 'Tài chính'},
             'note': {'en': 'When a dated employment record is open, check the record named above the form before you '
                            'save a department change.',
                      'vi': 'Nếu đang mở hồ sơ công tác theo ngày, bạn kiểm tra tên hồ sơ phía trên biểu mẫu rồi mới lưu '
                            'thay đổi phòng ban.'},
             'how': {'en': 'The form reads the department selected on this employment record. The same company can have '
                           'several departments with similar names.',
                     'vi': 'Biểu mẫu đọc phòng ban đã chọn trên hồ sơ công tác này. Trong cùng công ty có thể có nhiều '
                           'phòng ban có tên gần giống nhau.'},
             'if_changed': {'en': 'After saving a transfer, reopen the same employment record and check the department '
                                  'shown. Check the manager as well when reporting responsibilities have changed.',
                            'vi': 'Sau khi lưu việc chuyển phòng ban, bạn mở lại đúng hồ sơ công tác rồi xem phòng ban '
                                  'đang hiển thị. Nếu người phụ trách cũng đổi, hãy kiểm tra thêm mục Quản lý.'}},
            {'key': 'profile_job_parent_id',
             'derived': True,
             'column': {'en': 'Manager', 'vi': 'Quản lý'},
             'label_source': 'hr/i18n/hr.pot',
             'target': ':root .pev-drawer .pb-workspace-section .pb-job-field:has(> .o_field_widget[name="parent_id"]) > '
                       'label',
             'note_kind': 'know',
             'from': 'pb_form_studio_people/models/premium_section.py:get_view',
             'plain': {'en': 'Choose the employee this person reports to. The name here records who manages this person '
                             'directly.',
                       'vi': 'Bạn chọn người mà nhân viên này báo cáo trực tiếp. Tên ở đây cho biết ai là quản lý trực '
                             'tiếp của nhân viên.'},
             'example': {'en': 'Mai reports to Lan, who reports to Hùng. On Mai’s record, the manager to choose is Lan.',
                         'vi': 'Mai báo cáo cho Lan, còn Lan báo cáo cho Hùng. Trên hồ sơ của Mai, người quản lý cần '
                               'chọn là Lan.'},
             'example_short': {'en': 'Mai’s manager, Lan', 'vi': 'Lan, quản lý của Mai'},
             'note': {'en': 'If you are checking who can approve a particular request, check the approval rules for that '
                            'request as well.',
                      'vi': 'Nếu cần biết ai được duyệt một yêu cầu cụ thể, bạn kiểm tra thêm quy tắc duyệt dành cho '
                            'loại yêu cầu đó.'},
             'how': {'en': 'The form links this employee to the colleague selected as their direct manager. That link '
                           'tells the organisation chart who reports to whom.',
                     'vi': 'Biểu mẫu liên kết nhân viên này với đồng nghiệp được chọn làm quản lý trực tiếp. Sơ đồ tổ '
                           'chức dùng liên kết đó để thể hiện ai báo cáo cho ai.'},
             'if_changed': {'en': 'When someone moves to a new manager, select that person on the employee’s own record. '
                                  'Check the saved reporting line before updating anyone else.',
                            'vi': 'Khi nhân viên đổi quản lý, bạn chọn quản lý mới trên hồ sơ của chính nhân viên đó. '
                                  'Hãy kiểm tra quan hệ báo cáo đã lưu trước khi sửa hồ sơ của người khác.'}},
            {'key': 'profile_job_work_location_id',
             'derived': True,
             'column': {'en': 'Work Location', 'vi': 'Vị trí làm việc'},
             'label_source': 'hr/i18n/hr.pot',
             'target': ':root .pev-drawer .pb-workspace-section .pb-job-field:has(> '
                       '.o_field_widget[name="work_location_id"]) > label',
             'note_kind': 'know',
             'from': 'pb_form_studio_people/models/premium_section.py:get_view',
             'plain': {'en': 'This identifies the employee’s work location at the selected work address. The address '
                             'helps determine which locations the form offers.',
                       'vi': 'Mục này xác định địa điểm làm việc của nhân viên tại địa chỉ công tác đã chọn. Danh sách '
                             'địa điểm có thể chọn phụ thuộc vào địa chỉ đó.'},
             'example': {'en': 'Mai’s work address is the main office. If two floors have been set up as locations '
                               'there, Lan can choose the floor where Mai works.',
                         'vi': 'Địa chỉ công tác của Mai là văn phòng chính. Nếu hai tầng ở đó đã được khai báo thành '
                               'hai địa điểm, Lan có thể chọn tầng Mai làm việc.'},
             'example_short': {'en': 'Main office, second floor', 'vi': 'Văn phòng chính, tầng hai'},
             'note': {'en': 'If the location you expect is missing, check the work address on the employment record '
                            'before choosing another location.',
                      'vi': 'Nếu danh sách thiếu địa điểm bạn cần, hãy kiểm tra địa chỉ công tác trên hồ sơ trước khi '
                            'chọn địa điểm khác.'},
             'how': {'en': 'Each location can belong to a work address. The picker uses the address on this employment '
                           'record to find matching locations.',
                     'vi': 'Mỗi địa điểm có thể gắn với một địa chỉ công tác. Danh sách dùng địa chỉ trên hồ sơ công tác '
                           'này để tìm địa điểm phù hợp.'},
             'if_changed': {'en': 'After saving, check the selected location on the employee’s record. To record where '
                                  'they work on a particular weekday, use the weekday fields when available.',
                            'vi': 'Sau khi lưu, bạn kiểm tra địa điểm đã chọn trên hồ sơ nhân viên. Nếu cần ghi nơi họ '
                                  'làm việc vào một thứ cụ thể trong tuần, hãy dùng các mục theo ngày trong tuần khi '
                                  'có.'}},
            {'key': 'profile_job_work_email',
             'derived': True,
             'column': {'en': 'Work Email', 'vi': 'Email công việc'},
             'label_source': 'hr/i18n/hr.pot',
             'target': ':root .pev-drawer .pb-workspace-section .pb-job-field:has(> .o_field_widget[name="work_email"]) '
                       '> label',
             'note_kind': 'know',
             'from': 'hr/models/hr_employee.py:_inverse_work_contact_details',
             'plain': {'en': 'Use the email address where colleagues can reach the employee about work. The Personal tab '
                             'has a separate place for a private email address.',
                       'vi': 'Bạn ghi địa chỉ email đồng nghiệp có thể dùng để liên hệ công việc với nhân viên. Thẻ Cá '
                             'nhân có mục riêng cho địa chỉ email cá nhân.'},
             'example': {'en': 'Mai changes her work email when she moves offices. Lan checks the address with Mai and '
                               'updates Work Email, leaving her private email as it was.',
                         'vi': 'Mai đổi email công việc khi chuyển văn phòng. Lan xác nhận địa chỉ với Mai rồi sửa mục '
                               'Email công việc. Email cá nhân của Mai vẫn giữ nguyên.'},
             'example_short': {'en': 'Mai’s company email address', 'vi': 'Địa chỉ email công ty cấp cho Mai'},
             'note': {'en': 'When the employee has a work contact used only by them, saving the address also updates the '
                            'email on that contact.',
                      'vi': 'Nếu liên hệ công việc chỉ gắn với nhân viên này, khi bạn lưu địa chỉ mới, email trên liên '
                            'hệ đó cũng được cập nhật.'},
             'how': {'en': 'The employee’s own linked work contact can supply this address. A contact shared by several '
                           'employees is handled differently, so check each employee’s record.',
                     'vi': 'Địa chỉ này có thể được lấy từ liên hệ công việc riêng của nhân viên. Hệ thống xử lý khác '
                           'khi một liên hệ gắn với nhiều nhân viên, vì vậy bạn nên kiểm tra từng hồ sơ.'},
             'if_changed': {'en': 'After saving an address, check its spelling on the employee form before sending work '
                                  'correspondence to it.',
                            'vi': 'Sau khi lưu địa chỉ, bạn đối chiếu từng ký tự trên biểu mẫu nhân viên trước khi gửi '
                                  'thư công việc đến địa chỉ đó.'}},
            {'key': 'profile_job_work_phone',
             'derived': True,
             'column': {'en': 'Work Phone', 'vi': 'Điện thoại công ty'},
             'label_source': 'hr/i18n/hr.pot',
             'target': ':root .pev-drawer .pb-workspace-section .pb-job-field:has(> .o_field_widget[name="work_phone"]) '
                       '> label',
             'note_kind': 'know',
             'from': 'hr/models/hr_employee.py:_inverse_work_contact_details',
             'plain': {'en': 'This is the telephone number for reaching the employee at work. Work Mobile has a separate '
                             'place for their work mobile number.',
                       'vi': 'Đây là số điện thoại để liên lạc với nhân viên tại nơi làm việc. Mục Di động có chỗ riêng '
                             'cho số điện thoại di động dùng cho công việc.'},
             'example': {'en': 'Mai moves to a desk with a new phone number but keeps the same work mobile. Lan updates '
                               'the desk number under Work Phone.',
                         'vi': 'Mai chuyển sang bàn có số điện thoại mới nhưng vẫn giữ số di động công việc. Lan sửa số '
                               'bàn ở mục Điện thoại công ty.'},
             'example_short': {'en': 'The number for Mai’s desk', 'vi': 'Số điện thoại bàn của Mai'},
             'note': {'en': 'If only this employee uses the linked work contact, saving Work Phone updates the phone on '
                            'that contact as well.',
                      'vi': 'Nếu chỉ nhân viên này dùng liên hệ công việc đã liên kết, khi bạn lưu số điện thoại công '
                            'ty, số điện thoại trên liên hệ đó cũng thay đổi.'},
             'how': {'en': 'The work phone can come from the employee’s linked work contact. A contact used by more than '
                           'one employee is handled separately.',
                     'vi': 'Số điện thoại công ty có thể lấy từ liên hệ công việc gắn với nhân viên. Hệ thống xử lý '
                           'riêng trường hợp nhiều nhân viên dùng cùng một liên hệ.'},
             'if_changed': {'en': 'After changing the desk number, read it back on the saved record. A move to a new '
                                  'desk does not by itself tell you that the employee’s mobile has changed.',
                            'vi': 'Sau khi đổi số điện thoại bàn, bạn đọc lại số trên hồ sơ đã lưu. Việc chuyển bàn chưa '
                                  'cho biết số di động của nhân viên có đổi hay không.'}},
            {'key': 'profile_job_mobile_phone',
             'derived': True,
             'column': {'en': 'Work Mobile', 'vi': 'Di động'},
             'label_source': 'hr/i18n/hr.pot',
             'target': ':root .pev-drawer .pb-workspace-section .pb-job-field:has(> '
                       '.o_field_widget[name="mobile_phone"]) > label',
             'note_kind': 'know',
             'from': 'pb_form_studio_people/models/premium_section.py:get_view',
             'plain': {'en': 'Enter the mobile number the employee uses for work. Use the private phone field on '
                             'Personal when you need to record their personal contact number.',
                       'vi': 'Bạn nhập số di động nhân viên dùng cho công việc. Nếu cần ghi số điện thoại cá nhân, hãy '
                             'dùng mục điện thoại riêng trong thẻ Cá nhân.'},
             'example': {'en': 'Hùng receives a new work SIM and keeps his personal number. Lan checks the new number '
                               'with Hùng before entering it under Work Mobile.',
                         'vi': 'Hùng nhận SIM công việc mới và vẫn giữ số cá nhân. Lan xác nhận số mới với Hùng trước '
                               'khi nhập vào mục Di động.'},
             'example_short': {'en': 'The number on Hùng’s work SIM', 'vi': 'Số trên SIM công việc của Hùng'},
             'note': {'en': 'Check whether the number belongs to the employee or to a desk before choosing between Work '
                            'Mobile and Work Phone.',
                      'vi': 'Bạn kiểm tra đây là số di động của nhân viên hay số điện thoại bàn trước khi chọn mục Di '
                            'động hoặc Điện thoại công ty.'},
             'how': {'en': 'This number comes from the employee’s work mobile field. The employee form also keeps a '
                           'separate work phone field.',
                     'vi': 'Số này lấy từ mục di động công việc của nhân viên. Biểu mẫu có mục riêng cho số điện thoại '
                           'công ty.'},
             'if_changed': {'en': 'When the employee gets a new work mobile number, update this field and check the '
                                  'saved number against the one they supplied.',
                            'vi': 'Khi nhân viên có số di động công việc mới, bạn sửa mục này rồi đối chiếu số đã lưu '
                                  'với số họ cung cấp.'}},
            {'key': 'profile_job_address_id',
             'derived': True,
             'column': {'en': 'Work Address', 'vi': 'Địa chỉ làm việc'},
             'label_source': 'hr/i18n/hr.pot',
             'target': ':root .pev-drawer .pb-workspace-section .pb-job-field:has(> .o_field_widget[name="address_id"]) '
                       '> label',
             'note_kind': 'know',
             'from': 'pb_form_studio_people/models/premium_section.py:_pb_work_address_domain',
             'plain': {'en': 'Choose the office or workplace address associated with this employment record. The list '
                             'offers company addresses and workplaces set up for the companies you can access.',
                       'vi': 'Bạn chọn địa chỉ văn phòng hoặc nơi làm việc gắn với hồ sơ công tác này. Danh sách gồm địa '
                             'chỉ công ty và các nơi làm việc đã thiết lập cho những công ty bạn có quyền truy cập.'},
             'example': {'en': 'Mai works at a branch office. Lan selects the branch address before choosing Mai’s work '
                               'location at that address.',
                         'vi': 'Mai làm việc tại văn phòng chi nhánh. Lan chọn địa chỉ chi nhánh rồi mới chọn vị trí làm '
                               'việc của Mai tại địa chỉ đó.'},
             'example_short': {'en': 'The branch office address', 'vi': 'Địa chỉ văn phòng chi nhánh'},
             'note': {'en': 'Keep the employee’s home address under Personal. If the workplace you need is missing, '
                            'check how that company’s offices and work locations were set up.',
                      'vi': 'Bạn ghi địa chỉ nhà của nhân viên trong thẻ Cá nhân. Nếu thiếu nơi làm việc cần chọn, hãy '
                            'kiểm tra cách công ty đã thiết lập văn phòng và địa điểm làm việc.'},
             'how': {'en': 'The picker includes company office addresses and addresses linked to work locations. The '
                           'addresses you can see depend on the companies you can access.',
                     'vi': 'Danh sách cho chọn địa chỉ văn phòng công ty và địa chỉ gắn với địa điểm làm việc. Những địa '
                           'chỉ bạn thấy phụ thuộc vào các công ty bạn được phép truy cập.'},
             'if_changed': {'en': 'After selecting another address, check Work Location too. A location at the previous '
                                  'address may be unavailable at the new one.',
                            'vi': 'Sau khi chọn địa chỉ khác, bạn kiểm tra cả Vị trí làm việc. Địa điểm tại địa chỉ cũ '
                                  'có thể không có trong danh sách của địa chỉ mới.'}},
            {'key': 'profile_job_resource_calendar_id',
             'derived': True,
             'column': {'en': 'Working Hours', 'vi': 'Giờ làm việc'},
             'label_source': 'hr/i18n/hr.pot',
             'target': ':root .pev-drawer .pb-workspace-section .pb-job-field:has(> '
                       '.o_field_widget[name="resource_calendar_id"]) > label',
             'note_kind': 'know',
             'from': 'hr/models/hr_version.py:_inverse_resource_calendar_id',
             'plain': {'en': 'This is the working schedule assigned to the employment record. Choose the schedule that '
                             'describes the employee’s expected working hours.',
                       'vi': 'Đây là lịch làm việc gắn với hồ sơ công tác. Bạn chọn lịch quy định giờ làm việc dự kiến '
                             'của nhân viên.'},
             'example': {'en': 'Mai switches from five working days a week to four. Lan checks the hours on the new '
                               'schedule and the employment record it belongs to before saving.',
                         'vi': 'Mai chuyển từ làm năm ngày sang bốn ngày mỗi tuần. Trước khi lưu, Lan kiểm tra số giờ '
                               'trong lịch mới và hồ sơ công tác áp dụng lịch đó.'},
             'example_short': {'en': 'The four-day working schedule', 'vi': 'Lịch làm việc bốn ngày mỗi tuần'},
             'note': {'en': 'For the current employment record, saving a different schedule also updates the employee’s '
                            'working calendar. Recorded check-in times are a separate source of information.',
                      'vi': 'Nếu đây là hồ sơ công tác hiện hành, khi bạn lưu lịch khác thì lịch làm việc hiện tại của '
                            'nhân viên cũng đổi. Giờ chấm vào đã ghi nhận là một nguồn thông tin riêng.'},
             'how': {'en': 'The form reads the working schedule attached to the selected employment record. The schedule '
                           'describes expected working time.',
                     'vi': 'Biểu mẫu lấy lịch làm việc gắn với hồ sơ công tác đã chọn. Lịch này quy định thời gian làm '
                           'việc dự kiến.'},
             'if_changed': {'en': 'Before saving a different schedule, check which employment record is open. A change '
                                  'to the current record can affect the calendar used for the person now.',
                            'vi': 'Trước khi lưu lịch khác, bạn kiểm tra hồ sơ công tác nào đang mở. Thay đổi trên hồ sơ '
                                  'hiện hành có thể làm đổi lịch đang dùng cho nhân viên.'}},
            {'key': 'profile_job_barcode',
             'derived': True,
             'column': {'en': 'Badge ID', 'vi': 'Mã số Thẻ'},
             'label_source': 'hr/i18n/hr.pot',
             'target': ':root .pev-drawer .pb-workspace-section .pb-job-field:has(> .o_field_widget[name="barcode"]) > '
                       'label',
             'note_kind': 'know',
             'from': 'pb_form_studio_people/models/premium_section.py:get_view',
             'plain': {'en': 'On the Job tab, RFID/Badge Number is the code used to identify the employee by their '
                             'badge. Copy the code from the badge assigned to this person.',
                       'vi': 'Trên thẻ Công việc, RFID/Badge Number là mã dùng để nhận diện nhân viên bằng thẻ. Bạn chép '
                             'mã từ chiếc thẻ được cấp cho đúng nhân viên này.'},
             'example': {'en': 'Lan has two badges on her desk. She checks which one was issued to Mai before entering '
                               'its code on Mai’s record.',
                         'vi': 'Lan có hai chiếc thẻ trên bàn. Cô kiểm tra thẻ nào được cấp cho Mai rồi mới nhập mã vào '
                               'hồ sơ của Mai.'},
             'example_short': {'en': 'The code on Mai’s badge', 'vi': 'Mã trên thẻ của Mai'},
             'note': {'en': 'The form also has places for other identifiers when they are enabled. Check whether you '
                            'were given a badge code or an employee number before typing it.',
                      'vi': 'Biểu mẫu còn có các mục ghi mã khác nếu công ty dùng chúng. Trước khi nhập, bạn kiểm tra mã '
                            'mình nhận được là mã thẻ hay mã nhân viên.'},
             'how': {'en': 'The badge code is stored on the employee record. Copying the number from the badge helps you '
                           'keep leading zeros and other characters.',
                     'vi': 'Mã thẻ được lưu trên hồ sơ nhân viên. Chép trực tiếp từ thẻ giúp bạn giữ các số không ở đầu '
                           'và những ký tự khác.'},
             'if_changed': {'en': 'If a badge is replaced, read the new code back against the new badge after saving. '
                                  'Check you opened the correct employee before replacing the old code.',
                            'vi': 'Nếu thay thẻ, sau khi lưu bạn đối chiếu mã mới với thẻ mới. Hãy kiểm tra đúng hồ sơ '
                                  'nhân viên trước khi thay mã cũ.'}},
            {'key': 'profile_job_company_id',
             'derived': True,
             'column': {'en': 'Company', 'vi': 'Công ty'},
             'label_source': 'hr/i18n/hr.pot',
             'target': ':root .pev-drawer .pb-workspace-section .pb-job-field:has(> .o_field_widget[name="company_id"]) '
                       '> label',
             'note_kind': 'know',
             'from': 'pb_form_studio_people/models/premium_section.py:get_view',
             'plain': {'en': 'This is the company recorded for this employee. Check the company name as well as the '
                             'person’s name when you look after staff from several companies.',
                       'vi': 'Đây là công ty ghi trên hồ sơ nhân viên. Nếu phụ trách nhân viên của nhiều công ty, bạn '
                             'kiểm tra cả tên công ty lẫn tên người đang xem.'},
             'example': {'en': 'Two employees called Mai work for different companies. Lan checks Company before '
                               'updating the work contacts for the person who asked for a correction.',
                         'vi': 'Hai nhân viên cùng tên Mai làm cho hai công ty khác nhau. Lan kiểm tra mục Công ty trước '
                               'khi sửa thông tin liên hệ công việc của người đã yêu cầu.'},
             'example_short': {'en': 'The company named on Mai’s employment record',
                               'vi': 'Công ty ghi trên hồ sơ công tác của Mai'},
             'how': {'en': 'Job reads the company from the employee form. Department identifies the team within that '
                           'company.',
                     'vi': 'Thẻ Công việc lấy tên công ty từ biểu mẫu nhân viên. Mục Phòng ban cho biết nhân viên thuộc '
                           'nhóm nào trong công ty đó.'},
             'if_changed': {'en': 'A move between departments can take place within the same company. Check the reason '
                                  'for the change before editing either field.',
                            'vi': 'Nhân viên có thể chuyển phòng ban trong cùng công ty. Bạn kiểm tra lý do thay đổi '
                                  'trước khi sửa một trong hai mục.'},
             'note': {'en': 'If a move is between companies, check which employment record should carry the new company '
                            'before saving anything.',
                      'vi': 'Nếu nhân viên chuyển sang công ty khác, hãy kiểm tra hồ sơ công tác nào sẽ ghi công ty mới '
                            'rồi mới lưu thay đổi.'}},
            {'key': 'profile_job_buddy_id',
             'derived': True,
             'column': {'en': 'Buddy', 'vi': 'Người đồng hành'},
             'label_source': 'pb_onboarding/models/hr_employee.py',
             'target': ':root .pev-drawer .pb-workspace-section .pb-job-field:has(> .o_field_widget[name="buddy_id"]) > '
                       'label',
             'note_kind': 'know',
             'from': 'pb_form_studio_people/models/premium_section.py:get_view',
             'plain': {'en': 'Choose the colleague who will help this employee settle in during their first months. '
                             'Another field records their direct manager.',
                       'vi': 'Bạn chọn đồng nghiệp sẽ giúp nhân viên làm quen với công việc trong những tháng đầu. Người '
                             'quản lý trực tiếp được ghi ở mục riêng.'},
             'example': {'en': 'Mai reports to Lan. Hùng is showing Mai how the team works, so Lan enters Hùng as her '
                               'buddy.',
                         'vi': 'Mai báo cáo cho Lan. Hùng đang giúp Mai làm quen với cách làm việc của nhóm nên Lan chọn '
                               'Hùng làm người đồng hành của Mai.'},
             'example_short': {'en': 'Hùng, Mai’s buddy during her first month',
                               'vi': 'Hùng, người đồng hành với Mai trong tháng đầu'},
             'how': {'en': 'The entry links to a colleague’s employee record. Check the name before saving, especially '
                           'if two people have the same first name.',
                     'vi': 'Mục này liên kết với hồ sơ của một đồng nghiệp. Trước khi lưu, bạn kiểm tra tên người được '
                           'chọn, nhất là khi có hai người trùng tên.'},
             'if_changed': {'en': 'After saving another buddy, check the new name on the employee’s Job tab. You can '
                                  'keep the same manager when the buddy changes.',
                            'vi': 'Sau khi lưu người đồng hành mới, bạn kiểm tra lại tên trong thẻ Công việc. Khi đổi '
                                  'người đồng hành, bạn vẫn có thể giữ nguyên quản lý.'},
             'note': {'en': 'Before replacing a buddy, check whether the other colleague is taking over permanently or '
                            'covering an absence. The employee record can also keep a separate stand-in buddy.',
                      'vi': 'Trước khi thay người đồng hành, bạn kiểm tra đồng nghiệp mới sẽ đảm nhận lâu dài hay chỉ hỗ '
                            'trợ trong thời gian người kia vắng mặt. Hồ sơ nhân viên có thể ghi riêng người đồng hành '
                            'thay tạm.'}},
            {'key': 'profile_job_pb_clock_code',
             'derived': True,
             'column': {'en': 'Clock number', 'vi': 'Mã chấm công'},
             'label_source': 'pb_clock/models/hr_employee.py',
             'target': ':root .pev-drawer .pb-workspace-section .pb-job-field:has(> '
                       '.o_field_widget[name="pb_clock_code"]) > label',
             'note_kind': 'know',
             'from': 'pb_clock/models/hr_employee.py:_check_pb_clock_code_unique',
             'plain': {'en': 'This is the employee’s number on the attendance machine. Use it when the number on the '
                             'machine differs from their employee code.',
                       'vi': 'Đây là mã của nhân viên trên máy chấm công. Bạn dùng mục này khi mã trên máy khác với mã '
                             'nhân viên.'},
             'example': {'en': 'Mai’s employee code is A042, but the attendance machine lists her as 2042. Lan checks '
                               'the machine and enters 2042 here.',
                         'vi': 'Mã nhân viên của Mai là A042 nhưng trên máy chấm công cô có mã 2042. Lan đối chiếu với '
                               'máy rồi nhập 2042 vào đây.'},
             'example_short': {'en': '2042 on the machine', 'vi': '2042 trên máy chấm công'},
             'how': {'en': 'The screen stores the clock number on this employee. A number already assigned to another '
                           'employee in the same company cannot be saved here.',
                     'vi': 'Màn hình lưu mã chấm công vào hồ sơ nhân viên này. Bạn không thể lưu một mã đã được gán cho '
                           'nhân viên khác trong cùng công ty.'},
             'if_changed': {'en': 'If the system tells you the number belongs to someone else, check both records '
                                  'against the machine before entering a different number.',
                            'vi': 'Nếu hệ thống báo mã này thuộc về người khác, bạn đối chiếu cả hai hồ sơ với máy chấm '
                                  'công trước khi nhập mã khác.'},
             'note': {'en': 'When the machine uses the employee code itself, the separate clock number can stay empty.',
                      'vi': 'Khi máy chấm công dùng chính mã nhân viên, bạn có thể để trống mục mã chấm công riêng.'}},
            {'key': 'profile_job_date_of_joining',
             'derived': True,
             'column': {'en': 'Date of Joining', 'vi': 'Ngày của Gia nhập'},
             'label_source': 'pb_hr_payroll_formula/models/hr_employee.py',
             'target': ':root .pev-drawer .pb-workspace-section .pb-job-field:has(> '
                       '.o_field_widget[name="date_of_joining"]) > label',
             'note_kind': 'know',
             'from': 'pb_form_studio_people/models/premium_section.py:get_view',
             'plain': {'en': 'Enter the date the employee joined the company. Check the joining record when they have '
                             'signed another contract since starting work.',
                       'vi': 'Bạn nhập ngày nhân viên vào công ty. Nếu từ khi vào làm họ đã ký hợp đồng khác, bạn đối '
                             'chiếu với hồ sơ nhận việc.'},
             'example': {'en': 'Mai started in January and renewed her contract in July. Lan checks the January date '
                               'when reviewing Date of Joining.',
                         'vi': 'Mai bắt đầu làm từ tháng Một và ký gia hạn hợp đồng vào tháng Bảy. Khi xem ngày vào công '
                               'ty, Lan đối chiếu với ngày trong tháng Một.'},
             'example_short': {'en': '8 January, Mai’s first day with the company',
                               'vi': 'Ngày 8 tháng 1, ngày đầu Mai làm tại công ty'},
             'how': {'en': 'Job reads the date saved in the employee’s joining-date field. The contract has its own '
                           'dates.',
                     'vi': 'Thẻ Công việc đọc ngày đã lưu ở mục ngày vào làm của nhân viên. Hợp đồng có các ngày riêng.'},
             'if_changed': {'en': 'If the recorded joining date is incorrect, check the original joining record before '
                                  'correcting and saving the employee’s date.',
                            'vi': 'Nếu ngày vào làm ghi sai, bạn đối chiếu với hồ sơ nhận việc ban đầu rồi mới sửa và '
                                  'lưu ngày của nhân viên.'},
             'note': {'en': 'A new contract can start after someone has already joined. Check which event the date '
                            'describes before copying it into the form.',
                      'vi': 'Hợp đồng mới có thể bắt đầu sau khi nhân viên đã vào công ty. Trước khi chép ngày vào biểu '
                            'mẫu, bạn kiểm tra ngày đó gắn với sự kiện nào.'}},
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
