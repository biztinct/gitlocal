"""English and Vietnamese help for Contracts and the contract panel."""

MANIFESTS = {
    'contracts': {
        'model': None,
        'templates': [
            'pb_contracts/static/src/xml/contracts.xml',
            'pb_contracts/static/src/js/contracts.js',
            'pb_contracts/static/src/xml/contract_360.xml',
            'pb_form_studio_contracts/static/src/xml/contract_workspace.xml',
        ],
        'purpose': {
            'en': 'Check which contracts are running or ending soon, then open one to read its terms, pay items and history.',
            'vi': 'Bạn kiểm tra hợp đồng nào đang hiệu lực hoặc sắp hết hạn rồi mở từng hợp đồng để xem điều khoản, các khoản lương và lịch sử.',
        },
        'path': {
            'xmlid': 'pb_people_hub.action_pb_people_contracts',
        },
        'before': [],
        'after': [],
        'fields': [
            {
                'key': 'running',
                'column': {
                    'en': 'Running',
                    'vi': 'Đang hiệu lực',
                },
                'derived': True,
                'anchor': 'ct-kpis',
                'note_kind': 'know',
                'from': 'pb_contracts/models/pb_contracts.py:get_board',
                'plain': {
                    'en': 'This counts contracts that are marked as running in the companies you are viewing. A running contract that ends within the next thirty days is included here as well.',
                    'vi': 'Mục này đếm các hợp đồng được ghi là đang hiệu lực tại những công ty bạn đang xem. Hợp đồng đang hiệu lực sắp hết hạn trong vòng ba mươi ngày cũng được tính ở đây.',
                },
                'example': {
                    'en': 'Lan sees twelve running contracts, three of which end this month. Those three are already part of the twelve.',
                    'vi': 'Lan thấy mười hai hợp đồng đang hiệu lực, trong đó có ba hợp đồng hết hạn trong tháng này. Tổng số mười hai đã bao gồm cả ba hợp đồng đó.',
                },
                'how': {
                    'en': 'The total uses each contract’s saved status. One person can have more than one contract record, so check the rows before reporting a count of people.',
                    'vi': 'Tổng số dựa trên trạng thái đã lưu của từng hợp đồng. Một người có thể có nhiều hồ sơ hợp đồng, vì vậy bạn kiểm tra các dòng trước khi báo số người.',
                },
                'if_changed': {
                    'en': 'Choose Running to see contracts with that status. Choose it again to clear that selection.',
                    'vi': 'Bạn chọn Đang hiệu lực để xem các hợp đồng có trạng thái đó. Chọn lần nữa để bỏ bộ lọc này.',
                },
                'note': {
                    'en': 'A contract can still be marked as running after its recorded end date. Open its terms and check that date if the status looks unexpected.',
                    'vi': 'Hợp đồng có thể vẫn được ghi là đang hiệu lực dù đã qua ngày kết thúc trên hồ sơ. Nếu thấy trạng thái khác dự kiến, bạn mở Điều khoản để kiểm tra ngày đó.',
                },
            },
            {
                'key': 'expiring',
                'column': {
                    'en': 'Expiring within 30 days',
                    'vi': 'Hết hạn trong 30 ngày',
                },
                'derived': True,
                'anchor': 'ct-kpis',
                'note_kind': 'know',
                'from': 'pb_contracts/models/pb_contracts.py:get_board',
                'plain': {
                    'en': 'This counts running contracts with an end date from today through the day thirty days from now. Open the list to see whose contract you may need to renew.',
                    'vi': 'Mục này đếm các hợp đồng đang hiệu lực có ngày kết thúc từ hôm nay đến hết ngày thứ ba mươi kể từ hôm nay. Bạn mở danh sách để xem hợp đồng của ai có thể cần gia hạn.',
                },
                'example': {
                    'en': 'If today is 1 June, a running contract ending on 1 July is included. One ending on 2 July is outside this check.',
                    'vi': 'Nếu hôm nay là ngày 1 tháng 6, hợp đồng đang hiệu lực hết hạn ngày 1 tháng 7 được tính. Hợp đồng hết hạn ngày 2 tháng 7 nằm ngoài khoảng kiểm tra này.',
                },
                'how': {
                    'en': 'The board checks both the saved status and the end date. Running contracts with no end date stay outside this count.',
                    'vi': 'Bảng kiểm tra cả trạng thái đã lưu lẫn ngày kết thúc. Hợp đồng đang hiệu lực chưa ghi ngày kết thúc không được tính vào mục này.',
                },
                'if_changed': {
                    'en': 'Choose the figure to see the matching contracts. Open a row and read its dates before following up with the person who handles renewals.',
                    'vi': 'Bạn chọn con số để xem các hợp đồng tương ứng. Mở một dòng và xem ngày trên hợp đồng trước khi trao đổi với người phụ trách gia hạn.',
                },
                'note': {
                    'en': 'The list includes contracts ending today. A contract whose end date was yesterday has already passed this window, even if its status still says Running.',
                    'vi': 'Danh sách có cả hợp đồng hết hạn hôm nay. Hợp đồng đã hết hạn hôm qua nằm ngoài khoảng này dù trạng thái vẫn là Đang hiệu lực.',
                },
            },
            {
                'key': 'draft',
                'column': {
                    'en': 'Draft',
                    'vi': 'Nháp',
                },
                'derived': True,
                'anchor': 'ct-kpis',
                'note_kind': 'know',
                'from': 'pb_contracts/models/pb_contracts.py:get_board',
                'plain': {
                    'en': 'This is the number of contracts saved as drafts. You can open a draft to see which terms have been entered before deciding what still needs attention.',
                    'vi': 'Đây là số hợp đồng đã lưu ở trạng thái nháp. Bạn có thể mở bản nháp để xem những điều khoản đã nhập rồi xác định phần nào còn cần xử lý.',
                },
                'example': {
                    'en': 'Mai’s contract has a start date next Monday and still says Draft. Lan opens it to check the terms before following up about its status.',
                    'vi': 'Hợp đồng của Mai ghi ngày bắt đầu là thứ Hai tới và vẫn ở trạng thái Nháp. Lan mở hợp đồng để xem điều khoản rồi mới hỏi về trạng thái.',
                },
                'how': {
                    'en': 'The board counts contracts by the status saved on each record. A future start date alone does not tell you that a contract is a draft.',
                    'vi': 'Bảng đếm theo trạng thái đã lưu trên từng hợp đồng. Chỉ nhìn ngày bắt đầu trong tương lai thì chưa thể biết hợp đồng có phải bản nháp hay không.',
                },
                'if_changed': {
                    'en': 'Choose Draft to narrow the list. Opening a draft gives you its details and leaves its status as it was.',
                    'vi': 'Bạn chọn Nháp để thu hẹp danh sách. Khi bạn mở bản nháp để xem chi tiết, trạng thái hợp đồng vẫn giữ nguyên.',
                },
                'note': {
                    'en': 'Check the dates on the actual contract before telling anyone that work is due to start. The count gives no start date of its own.',
                    'vi': 'Trước khi thông báo ngày bắt đầu làm, bạn kiểm tra các ngày trên hợp đồng. Con số ở đây không cho biết ngày bắt đầu.',
                },
            },
            {
                'key': 'expired',
                'column': {
                    'en': 'Expired',
                    'vi': 'Đã hết hạn',
                },
                'derived': True,
                'anchor': 'ct-kpis',
                'note_kind': 'know',
                'from': 'pb_contracts/models/pb_contracts.py:get_board',
                'plain': {
                    'en': 'This counts contracts whose saved status is closed. It helps you find contracts that have been recorded as ended.',
                    'vi': 'Mục này đếm các hợp đồng đã được ghi nhận là kết thúc. Bạn có thể dùng nó để tìm lại những hợp đồng đã đóng.',
                },
                'example': {
                    'en': 'Hùng’s contract ended last Friday and has been closed. It appears under Expired. A contract with the same end date that still says Running stays in Running.',
                    'vi': 'Hợp đồng của Hùng kết thúc thứ Sáu tuần trước và đã được đóng. Hợp đồng đó nằm trong mục Đã hết hạn. Hợp đồng khác có cùng ngày kết thúc nhưng vẫn ghi Đang hiệu lực thì vẫn nằm trong nhóm đang hiệu lực.',
                },
                'how': {
                    'en': 'The board checks the status recorded on the contract. It does not move a contract into this count just because its end date has passed.',
                    'vi': 'Bảng kiểm tra trạng thái ghi trên hợp đồng. Chỉ riêng việc đã qua ngày kết thúc không làm hợp đồng được tính vào mục này.',
                },
                'if_changed': {
                    'en': 'Choose Expired to see the closed contracts. Open the one you need to check its end date and history.',
                    'vi': 'Bạn chọn Đã hết hạn để xem các hợp đồng đã đóng. Mở hợp đồng cần kiểm tra để xem ngày kết thúc và lịch sử.',
                },
                'note': {
                    'en': 'An employee can have an old closed contract and a different contract that is running. Check which contract you opened before discussing whether the person still works here.',
                    'vi': 'Một nhân viên có thể vừa có hợp đồng cũ đã đóng vừa có hợp đồng khác đang hiệu lực. Bạn kiểm tra đúng hợp đồng trước khi kết luận người đó còn làm việc ở đây hay không.',
                },
            },
            {
                'key': 'wage',
                'column': {
                    'en': 'Monthly wage',
                    'vi': 'Lương hàng tháng',
                },
                'derived': True,
                'anchor': 'ct-kpis',
                'note_kind': 'know',
                'from': 'pb_contracts/models/pb_contracts.py:get_board',
                'plain': {
                    'en': 'This adds up the wages on running contracts. Read the currency beside each amount before using this figure to describe a month’s contract wages.',
                    'vi': 'Mục này cộng các mức lương trên hợp đồng đang hiệu lực. Bạn xem đơn vị tiền bên cạnh từng số trước khi dùng số đó để báo tổng lương theo hợp đồng trong tháng.',
                },
                'example': {
                    'en': 'Two running contracts have wages of 10 million and 12 million đồng. Together they add 22 million đồng to the monthly figure.',
                    'vi': 'Hai hợp đồng đang hiệu lực ghi lương 10 triệu và 12 triệu đồng. Hai hợp đồng này đóng góp 22 triệu đồng vào tổng lương tháng.',
                },
                'how': {
                    'en': 'When the board has pay currencies for the contracts, it groups wages by currency and adds each group separately.',
                    'vi': 'Khi có thông tin về đồng tiền trả lương cho từng hợp đồng, bảng nhóm lương theo đồng tiền rồi cộng riêng từng nhóm.',
                },
                'if_changed': {
                    'en': 'Filtering the rows below helps you find a particular contract. This monthly figure still covers running contracts in the companies you are viewing.',
                    'vi': 'Bộ lọc danh sách bên dưới giúp bạn tìm hợp đồng cụ thể. Tổng lương tháng vẫn tính các hợp đồng đang hiệu lực tại những công ty bạn đang xem.',
                },
                'note': {
                    'en': 'To find what someone actually received, check their payslip and payment record. The wage saved on their contract is only one part of that calculation.',
                    'vi': 'Để biết một người thực nhận bao nhiêu, bạn xem phiếu lương và thông tin thanh toán. Lương ghi trên hợp đồng chỉ là một phần của phép tính đó.',
                },
            },
            {
                'key': 'avg',
                'column': {
                    'en': 'Average wage',
                    'vi': 'Lương trung bình',
                },
                'derived': True,
                'anchor': 'ct-kpis',
                'note_kind': 'know',
                'from': 'pb_contracts/models/pb_contracts.py:get_board',
                'plain': {
                    'en': 'This shows the average wage on running contracts. Use it to compare the wages recorded for a group, keeping the currency alongside the figure.',
                    'vi': 'Mục này hiển thị mức lương trung bình trên các hợp đồng đang hiệu lực. Khi dùng để so sánh lương đã ghi của một nhóm, bạn đọc cả đồng tiền bên cạnh con số.',
                },
                'example': {
                    'en': 'Two running contracts in the same currency record 10 million and 14 million đồng. The average of the two monthly wages is 12 million đồng.',
                    'vi': 'Hai hợp đồng đang hiệu lực cùng dùng tiền đồng, một hợp đồng ghi 10 triệu và hợp đồng kia ghi 14 triệu. Mức lương tháng trung bình là 12 triệu đồng.',
                },
                'how': {
                    'en': 'For each currency shown, the board divides the total contract wage by the number of running contracts in that group. A contract with a zero wage still counts.',
                    'vi': 'Với mỗi đồng tiền hiển thị, bảng lấy tổng lương hợp đồng chia cho số hợp đồng đang hiệu lực trong nhóm đó. Hợp đồng ghi mức lương bằng không vẫn được tính.',
                },
                'if_changed': {
                    'en': 'Changing a filter on the list leaves this average for the companies you are viewing. Check the contract if an individual wage looks unexpected.',
                    'vi': 'Khi bạn đổi bộ lọc danh sách, số trung bình vẫn tính cho những công ty đang xem. Nếu thấy mức lương của một người khác dự kiến, bạn kiểm tra hợp đồng của người đó.',
                },
                'note': {
                    'en': 'The calculation counts contracts. Before comparing it with an average per employee, check whether anyone in the group has more than one running contract.',
                    'vi': 'Phép tính đếm hợp đồng. Trước khi so với mức trung bình theo nhân viên, hãy kiểm tra trong nhóm có ai có hơn một hợp đồng đang hiệu lực hay không.',
                },
            },
            {
                'key': 'terms',
                'column': {
                    'en': 'Terms',
                    'vi': 'Điều khoản',
                },
                'derived': True,
                'anchor': 'cd-tabs',
                'note_kind': 'know',
                'target': ':root .pbc-drawer .pbc-tabs > button:nth-of-type(1)',
                'from': 'pb_contracts/models/pb_contract_360.py:_cd_terms',
                'plain': {
                    'en': 'Open Terms to read the dates and pay terms saved on this contract. Check which person and contract you opened before using a figure.',
                    'vi': 'Bạn mở Điều khoản để xem các ngày và điều kiện về lương đã lưu trên hợp đồng này. Trước khi dùng một con số, bạn kiểm tra tên nhân viên và hợp đồng đang mở.',
                },
                'example': {
                    'en': 'Mai has an old contract and a renewal. Lan opens the renewal and checks its start date before looking at the wage.',
                    'vi': 'Mai có một hợp đồng cũ và một hợp đồng gia hạn. Lan mở hợp đồng gia hạn rồi kiểm tra ngày bắt đầu trước khi xem lương.',
                },
                'how': {
                    'en': 'The panel reads this contract. The fields and amounts you can see or change depend on your access.',
                    'vi': 'Khung này đọc hợp đồng đang mở. Những mục và số tiền bạn có thể xem hoặc sửa phụ thuộc vào quyền truy cập của bạn.',
                },
                'if_changed': {
                    'en': 'Switching to Terms shows the contract information. It leaves the contract as it was.',
                    'vi': 'Khi chọn Điều khoản, bạn sẽ thấy thông tin của hợp đồng. Thao tác mở thẻ vẫn giữ nguyên hợp đồng.',
                },
                'note': {
                    'en': 'If an amount is hidden for your account, ask someone with access to check it. A hidden wage does not tell you the employee earns zero.',
                    'vi': 'Nếu tài khoản của bạn không thấy số tiền, hãy nhờ người có quyền kiểm tra. Lương bị ẩn không có nghĩa là lương nhân viên bằng không.',
                },
            },
            {
                'key': 'components',
                'column': {
                    'en': 'Components',
                    'vi': 'Thành phần',
                },
                'derived': True,
                'anchor': 'cd-tabs',
                'note_kind': 'know',
                'target': ':root .pbc-drawer .pbc-tabs > button:nth-of-type(2)',
                'from': 'pb_contracts/models/pb_contract_360.py:_cd_components',
                'plain': {
                    'en': 'Open Components to see the pay items on this contract. Read the item’s name, value and source before using it to explain someone’s pay.',
                    'vi': 'Bạn mở Thành phần để xem các khoản lương trên hợp đồng này. Hãy đọc tên khoản, giá trị và nguồn của nó trước khi dùng để giải thích lương cho nhân viên.',
                },
                'example': {
                    'en': 'Lan wants to understand a meal allowance. She checks the allowance on Mai’s contract, then opens the relevant payslip to see what was included that month.',
                    'vi': 'Lan muốn tìm hiểu khoản phụ cấp ăn trưa. Cô xem khoản đó trên hợp đồng của Mai rồi mở phiếu lương tương ứng để biết tháng đó đã tính bao nhiêu.',
                },
                'how': {
                    'en': 'The panel reads the items stored on this contract and checks the pay rules that apply. An expected item can appear separately when the contract has no saved value for it yet.',
                    'vi': 'Khung này đọc các khoản đã lưu trên hợp đồng và kiểm tra quy tắc lương áp dụng. Nếu quy tắc có một khoản mà hợp đồng chưa lưu giá trị, khoản đó có thể được hiện riêng.',
                },
                'if_changed': {
                    'en': 'Opening the tab lets you compare entries. To change a value, first check whether you can edit the contract and whether the change needs approval.',
                    'vi': 'Bạn mở thẻ để đối chiếu các khoản. Nếu cần sửa giá trị, hãy kiểm tra quyền sửa hợp đồng và xem thay đổi có cần phê duyệt không.',
                },
                'note': {
                    'en': 'Read the kind of value as well as its number. A percentage and a money amount can look similar when you copy only the digits.',
                    'vi': 'Bạn đọc cả loại giá trị và con số. Nếu chỉ chép các chữ số, một tỷ lệ phần trăm có thể trông giống một khoản tiền.',
                },
            },
            {
                'key': 'history',
                'column': {
                    'en': 'History',
                    'vi': 'Lịch sử',
                },
                'derived': True,
                'anchor': 'cd-tabs',
                'note_kind': 'know',
                'target': ':root .pbc-drawer .pbc-tabs > button:nth-of-type(3)',
                'from': 'pb_contracts/models/pb_contract_360.py:_cd_history',
                'plain': {
                    'en': 'Open History to read changes recorded for this contract. Start with the newest entry and check the date of the change you are investigating.',
                    'vi': 'Bạn mở Lịch sử để xem những thay đổi đã ghi cho hợp đồng này. Hãy bắt đầu từ mục mới nhất rồi kiểm tra ngày của thay đổi cần tìm.',
                },
                'example': {
                    'en': 'Mai asks when her allowance changed. Lan opens the history of the relevant contract and looks for an entry about that allowance.',
                    'vi': 'Mai hỏi khoản phụ cấp của mình thay đổi khi nào. Lan mở lịch sử của đúng hợp đồng rồi tìm mục liên quan đến phụ cấp đó.',
                },
                'how': {
                    'en': 'The panel collects available changes to contract fields and pay items, together with recorded back-pay changes. It sorts the entries with the newest first and shows up to 120.',
                    'vi': 'Khung tập hợp các thay đổi đã ghi về thông tin hợp đồng, các khoản lương và phần điều chỉnh truy lĩnh. Các mục được xếp từ mới đến cũ và hiển thị tối đa 120 mục.',
                },
                'if_changed': {
                    'en': 'Reading an entry leaves the contract unchanged. Use the contract terms and the relevant payslip when you also need to check the effect on pay.',
                    'vi': 'Xem một mục lịch sử vẫn giữ nguyên hợp đồng. Nếu cần kiểm tra ảnh hưởng đến tiền lương, bạn xem cả điều khoản hợp đồng và phiếu lương tương ứng.',
                },
                'note': {
                    'en': 'If you cannot find an older change, check the contract and the period first. The panel shows the entries available to it within its display limit.',
                    'vi': 'Nếu không tìm thấy thay đổi cũ, bạn kiểm tra lại hợp đồng và thời kỳ trước. Khung chỉ hiển thị những mục có sẵn trong giới hạn số dòng.',
                },
            },
            {
                'key': 'agreement',
                'column': {
                    'en': 'Agreement details',
                    'vi': 'Chi tiết thỏa thuận',
                },
                'derived': True,
                'anchor': 'cd-tabs',
                'target': ':root .pbc-drawer .pbc-tabs > button:nth-of-type(4)',
                'note_kind': 'know',
                'label_source': 'pb_form_studio_contracts/static/src/xml/contract_workspace.xml',
                'from': 'pb_form_studio_contracts/models/record_workspace.py:get_view',
                'plain': {
                    'en': 'Open Agreement details to read the contract reference, the employee and the signed terms available on this form. Check the reference when one employee has several contracts.',
                    'vi': 'Bạn mở Chi tiết thỏa thuận để xem mã tham chiếu hợp đồng, tên nhân viên và những điều khoản đã ký có trên biểu mẫu. Khi một nhân viên có nhiều hợp đồng, hãy đối chiếu mã tham chiếu.',
                },
                'example': {
                    'en': 'Mai has signed a renewal. Lan opens the renewal’s Agreement details and checks the employee and contract reference before looking for the signing date.',
                    'vi': 'Mai đã ký gia hạn. Lan mở Chi tiết thỏa thuận của hợp đồng gia hạn, kiểm tra tên nhân viên và mã tham chiếu rồi mới tìm ngày ký.',
                },
                'how': {
                    'en': 'The panel uses fields from the contract form. The fields available to you depend on the company’s setup and your access.',
                    'vi': 'Khung này lấy các mục từ biểu mẫu hợp đồng. Những mục bạn thấy phụ thuộc vào cách công ty thiết lập và quyền truy cập của bạn.',
                },
                'if_changed': {
                    'en': 'Opening the tab displays the agreement. If you are allowed to edit it, check the changes and the response after you save.',
                    'vi': 'Khi mở thẻ, bạn sẽ thấy thông tin thỏa thuận. Nếu có quyền sửa, bạn kiểm tra nội dung thay đổi rồi đọc phản hồi sau khi lưu.',
                },
                'note': {
                    'en': 'Check the signing date and the contract start date separately. Someone can sign a contract before the day it starts.',
                    'vi': 'Bạn xem riêng ngày ký và ngày bắt đầu hợp đồng. Nhân viên có thể ký trước ngày hợp đồng bắt đầu có hiệu lực.',
                },
            },
        ],
        'actions': [],
        'right_now': None,
        'station': 'employees',
        'tasks': [],
        'terms': [],
    },
}
