"""Bilingual field help for Payroll, Results and its pay run picker."""
_XML = 'pb_payrun_results/static/src/xml/payrun_results.xml'
_JS = 'pb_payrun_results/static/src/js/payrun_results.js'
_PY = 'pb_payrun_results/models/payrun_results.py'

MANIFESTS = {
    'results': {
        'model': None,
        'templates': [_XML, _JS],
        'purpose': {'en': 'Choose a pay run and read the amounts calculated on its payslips. You can compare amounts and download the results.',
                    'vi': 'Bạn chọn một đợt lương để xem các khoản đã tính trên phiếu lương. Bạn có thể so sánh số tiền và tải kết quả về.'},
        'path': {'tag': 'pb_pay_hub', 'lens': 'results'},
        'before': [],
        'after': [],
        'fields': [
            {
                'key': 'choose_run',
                'column': {
                    'en': 'Payruns',
                    'vi': 'Các đợt lương',
                },
                'derived': True,
                'from': 'pb_payrun_results/static/src/js/payrun_results.js:openPicker',
                'anchor': 'rs-head',
                'target': ':root .pbr-head-actions > button:first-child',
                'note_kind': 'know',
                'plain': {
                    'en': 'Choose Payruns to find the group of payslips you want to read. The list gives each pay run its own name and dates so you can tell two runs apart, even if they were prepared in the same month.',
                    'vi': 'Bạn chọn Các đợt lương để tìm nhóm phiếu lương cần xem. Danh sách ghi tên và thời gian của từng đợt lương để bạn phân biệt các đợt, kể cả khi hai đợt cùng tháng.',
                },
                'example': {
                    'en': 'You want to check November overtime. The grid is showing December. Open Payruns and choose the November run before looking for the person’s overtime line.',
                    'vi': 'Bạn muốn kiểm tra tiền làm thêm tháng 11 nhưng bảng đang hiện tháng 12. Hãy mở danh sách đợt lương rồi chọn đợt tháng 11 trước khi tìm khoản làm thêm của nhân viên.',
                },
                'how': {
                    'en': 'The picker lists available pay runs. Choose a run to open its saved payslip results.',
                    'vi': 'Danh sách hiển thị các đợt lương có thể xem. Bạn chọn một đợt để mở kết quả đã lưu trên phiếu lương của đợt đó.',
                },
                'if_changed': {
                    'en': 'Choosing another run replaces the results in the grid. It does not start another pay calculation.',
                    'vi': 'Khi bạn chọn đợt khác, bảng chuyển sang kết quả của đợt vừa chọn. Thao tác này không tính lại lương.',
                },
                'note': {
                    'en': 'Read the run name as well as the month. Two runs in the same month can cover different people.',
                    'vi': 'Bạn đọc cả tên đợt và tháng. Hai đợt trong cùng tháng có thể gồm những nhân viên khác nhau.',
                },
            },
            {
                'key': 'export',
                'column': {
                    'en': 'Export to Excel',
                    'vi': 'Xuất ra Excel',
                },
                'derived': True,
                'from': 'pb_payrun_results/models/payrun_results.py:export_grid',
                'anchor': 'rs-head',
                'target': ':root .pbr-head-actions > button.primary',
                'note_kind': 'know',
                'plain': {
                    'en': 'This button downloads a spreadsheet of the results for the run you have open. The file includes the payslips that match your current filters, even when the table shows them on more than one page.',
                    'vi': 'Nút này tải xuống bảng tính kết quả của đợt lương đang mở. Tệp có những phiếu khớp với bộ lọc hiện tại, kể cả khi các phiếu nằm trên nhiều trang.',
                },
                'example': {
                    'en': 'Lan selects the warehouse department. There are 120 matching payslips. Her download includes the 120 matching rows even if she is looking at the first page.',
                    'vi': 'Lan chọn bộ phận kho. Có 120 phiếu lương khớp với lựa chọn này. Tệp tải về gồm cả 120 dòng dù Lan mới xem trang đầu.',
                },
                'how': {
                    'en': 'The spreadsheet uses the selected run, employee search and department filter. It writes the pay values into columns beside the employee and department.',
                    'vi': 'Bảng tính dùng đợt lương đang chọn, nội dung tìm nhân viên và bộ lọc phòng ban. Các khoản lương nằm ở những cột bên cạnh tên nhân viên và phòng ban.',
                },
                'if_changed': {
                    'en': 'Opening or editing the downloaded copy leaves the payslips in Payobook as they were.',
                    'vi': 'Khi bạn mở hoặc sửa bản đã tải, các phiếu lương trong Payobook vẫn giữ nguyên.',
                },
                'note': {
                    'en': 'Before sharing the spreadsheet, check which employees appear in it. Moving to another page alone does not narrow the download.',
                    'vi': 'Trước khi chia sẻ bảng tính, bạn kiểm tra những nhân viên có trong tệp. Việc chuyển sang trang khác không thu hẹp danh sách tải về.',
                },
            },
            {
                'key': 'compare',
                'column': {
                    'en': 'vs previous run',
                    'vi': 'so với lần chạy trước',
                },
                'derived': True,
                'from': 'pb_payrun_results/models/payrun_results.py:_pair_variance',
                'anchor': 'rs-compare',
                'target': ':root .pbr-chip[data-coach=rs-compare]',
                'note_kind': 'know',
                'plain': {
                    'en': 'Choose this to see how much an amount changed. The grid looks for an earlier payslip for the same person under the same pay rules. A change appears beside a value when the screen can compare the two amounts and they differ.',
                    'vi': 'Bạn chọn mục này để xem một khoản đã thay đổi bao nhiêu. Hệ thống tìm phiếu lương trước của cùng nhân viên theo cùng bộ quy tắc tính lương. Nếu hai số tiền so được và khác nhau, mức chênh lệch hiện bên cạnh giá trị.',
                },
                'example': {
                    'en': 'An’s earlier overtime pay was 800,000 ₫. This run shows 1,100,000 ₫. The change beside overtime is an increase of 300,000 ₫.',
                    'vi': 'Tiền làm thêm của An trên phiếu trước là 800.000 ₫. Đợt này ghi 1.100.000 ₫. Cạnh khoản làm thêm, bảng hiện mức tăng 300.000 ₫.',
                },
                'how': {
                    'en': 'The calculation subtracts the earlier value from the current value for the same pay item. Cancelled earlier payslips are excluded.',
                    'vi': 'Với cùng một khoản lương, hệ thống lấy giá trị kỳ này trừ giá trị trên phiếu trước. Phiếu trước đã hủy không được dùng để so sánh.',
                },
                'if_changed': {
                    'en': 'Choose the button again to hide the differences. The pay values on the payslips stay the same.',
                    'vi': 'Bạn chọn lại nút này để ẩn mức chênh lệch. Các số tiền trên phiếu lương vẫn giữ nguyên.',
                },
                'note': {
                    'en': 'A blank beside an amount can mean there is no suitable earlier value. It can also mean the two values are the same.',
                    'vi': 'Nếu bên cạnh số tiền không hiện chênh lệch, có thể không có giá trị kỳ trước phù hợp để so. Cũng có thể hai giá trị bằng nhau.',
                },
            },
            {
                'key': 'employee',
                'column': {
                    'en': 'Employee',
                    'vi': 'Nhân viên',
                },
                'derived': True,
                'from': 'pb_payrun_results/models/payrun_results.py:get_grid',
                'anchor': 'rs-grid',
                'target': ':root .pbr-gridwrap .pbr-corner',
                'note_kind': 'know',
                'plain': {
                    'en': 'The first column tells you whose payslip you are reading. Each row is one payslip from the selected pay run. Read across the row to see that person’s calculated amounts.',
                    'vi': 'Cột đầu cho biết bạn đang xem phiếu lương của ai. Mỗi dòng là một phiếu trong đợt lương đang chọn. Bạn đọc ngang dòng để xem các khoản đã tính cho người đó.',
                },
                'example': {
                    'en': 'An and Bình both have a payslip in December. Find An in the first column and follow that row to the overtime column to read An’s overtime pay.',
                    'vi': 'An và Bình đều có phiếu lương tháng 12. Bạn tìm tên An ở cột đầu rồi dò ngang đến cột làm thêm để xem tiền làm thêm của An.',
                },
                'how': {
                    'en': 'The name and department come from the employee record. The amounts beside them come from the payslip used for that row.',
                    'vi': 'Tên và phòng ban lấy từ hồ sơ nhân viên. Số tiền bên cạnh lấy từ phiếu lương tương ứng với dòng đó.',
                },
                'if_changed': {
                    'en': 'Choose a row to open its payslip. This lets you check the detail behind the amounts shown on that row.',
                    'vi': 'Bạn chọn một dòng để mở phiếu lương tương ứng rồi kiểm tra chi tiết các số tiền trên dòng.',
                },
                'note': {
                    'en': 'More than one payslip can belong to one person. Use the row’s own payslip when checking a figure.',
                    'vi': 'Một người có thể có nhiều phiếu lương. Khi kiểm tra số tiền, bạn mở phiếu của đúng dòng đang xem.',
                },
            },
            {
                'key': 'search_employee',
                'label_source': _XML,
                'column': {
                    'en': 'Search employee…',
                    'vi': 'Tìm kiếm nhân viên…',
                },
                'derived': True,
                'from': 'pb_payrun_results/models/payrun_results.py:_apply_filters',
                'anchor': 'rs-grid',
                'target': ':root [data-coach=rs-employee-search]',
                'note_kind': 'know',
                'plain': {
                    'en': 'Type part of an employee’s name or employee code to find their payslip in this run. The table keeps the rows that match what you typed. You can use the search together with the department choice.',
                    'vi': 'Bạn nhập một phần tên hoặc mã nhân viên để tìm phiếu lương của họ trong đợt này. Bảng giữ lại các dòng khớp với nội dung đã nhập. Bạn có thể tìm theo tên đồng thời với lọc theo phòng ban.',
                },
                'example': {
                    'en': 'You want Bình’s overtime. Type Bình, then find the overtime column on the matching row. If another person’s name also contains Bình, their row may appear too.',
                    'vi': 'Bạn muốn xem tiền làm thêm của Bình. Hãy nhập Bình rồi tìm cột làm thêm trên dòng phù hợp. Nếu tên người khác cũng có chữ Bình, dòng của họ có thể cùng xuất hiện.',
                },
                'how': {
                    'en': 'The search checks the name and employee code without distinguishing capital letters from small letters.',
                    'vi': 'Hệ thống tìm trong tên và mã nhân viên, không phân biệt chữ hoa với chữ thường.',
                },
                'if_changed': {
                    'en': 'Clearing the search brings back rows that still match the other filters. The totals and spreadsheet download follow the filtered rows.',
                    'vi': 'Khi bạn xóa chữ đã nhập, những dòng còn phù hợp với các bộ lọc khác sẽ hiện lại. Số tổng và bảng tính tải về đều dựa trên các dòng phù hợp.',
                },
                'note': {
                    'en': 'Check the department choice if the person you expect is missing.',
                    'vi': 'Nếu chưa thấy người cần tìm, bạn kiểm tra phòng ban đang chọn.',
                },
            },
            {
                'key': 'department',
                'column': {
                    'en': 'All departments',
                    'vi': 'Tất cả phòng ban',
                },
                'derived': True,
                'from': 'pb_payrun_results/models/payrun_results.py:_apply_filters',
                'anchor': 'rs-grid',
                'target': ':root [data-coach=rs-department]',
                'note_kind': 'know',
                'plain': {
                    'en': 'Choose a department to see the payslips for people whose employee record has that department. All departments lets every department appear, subject to any employee search you have entered.',
                    'vi': 'Bạn chọn một phòng ban để xem phiếu của những người có phòng ban đó trong hồ sơ nhân viên. Chọn Tất cả phòng ban để xem mọi phòng ban trong phạm vi tìm kiếm nhân viên đang dùng.',
                },
                'example': {
                    'en': 'You select the warehouse and search for An. The table keeps matching payslips only for people in the warehouse. Clear the search to see the other warehouse employees in this run.',
                    'vi': 'Bạn chọn bộ phận kho rồi tìm An. Bảng chỉ giữ những phiếu khớp tên trong bộ phận kho. Xóa nội dung tìm kiếm để xem các nhân viên kho khác thuộc đợt lương này.',
                },
                'how': {
                    'en': 'The list of departments comes from the employees on the run’s payslips that have pay rules attached.',
                    'vi': 'Danh sách phòng ban lấy từ nhân viên trên các phiếu của đợt lương có bộ quy tắc tính lương đi kèm.',
                },
                'if_changed': {
                    'en': 'Choosing a department changes the rows, their totals and which rows the spreadsheet includes.',
                    'vi': 'Khi bạn chọn một phòng ban, danh sách dòng, số tổng và các dòng trong bảng tính tải về đều thay đổi theo lựa chọn đó.',
                },
                'note': {
                    'en': 'The department is the one on the employee record. This filter reads that record even when you open results from an earlier period.',
                    'vi': 'Phòng ban được lấy từ hồ sơ nhân viên. Bộ lọc vẫn đọc hồ sơ đó khi bạn xem lại kết quả của kỳ trước.',
                },
            },
            {
                'key': 'pick_status',
                'derived': True,
                'from': _JS + ':pRuns',
                'anchor': 'rs-pick-status',
                'target': ':root [data-coach=rs-pick-status]',
                'note_kind': 'know',
                'column': {'en': 'Status', 'vi': 'Trạng thái'},
                'plain': {
                    'en': 'Status tells you how far a pay run has gone. Choose a status to see runs at that stage. This helps when you know that a run is still a draft but cannot remember its name.',
                    'vi': 'Trạng thái cho biết đợt lương đang ở bước nào. Bạn chọn một trạng thái để xem các đợt đang ở bước đó. Cách này giúp bạn tìm đợt còn ở dạng nháp khi không nhớ tên đợt.',
                },
                'example': {
                    'en': 'Lan wants to check a run that payroll is still preparing. She chooses Draft and reads the names and dates of the runs left in the list.',
                    'vi': 'Lan muốn kiểm tra một đợt mà bộ phận tiền lương đang lập. Lan chọn Nháp rồi đọc tên và ngày của các đợt còn lại trong danh sách.',
                },
                'how': {
                    'en': 'The choices come from the saved stages of the runs available in the picker. The number beside each choice counts runs at that stage in the loaded list.',
                    'vi': 'Các lựa chọn lấy từ trạng thái đã lưu của những đợt có trong danh sách chọn. Số bên cạnh mỗi lựa chọn đếm các đợt ở bước đó trong danh sách đã tải.',
                },
                'if_changed': {
                    'en': 'Choosing a status narrows the list. It leaves the stage of each pay run unchanged.',
                    'vi': 'Chọn trạng thái sẽ lọc danh sách. Các đợt lương vẫn ở nguyên bước hiện tại.',
                },
                'note': {
                    'en': 'A department or employee is easier to find after you open a run. This choice helps you find the run first.',
                    'vi': 'Sau khi mở đợt lương, bạn có thể tìm phòng ban hoặc nhân viên. Lựa chọn này giúp bạn tìm đợt lương trước.',
                },
            },
            {
                'key': 'pick_year',
                'derived': True,
                'from': _JS + ':yearFacets',
                'anchor': 'rs-pick-year',
                'target': ':root [data-coach=rs-pick-year]',
                'note_kind': 'know',
                'column': {'en': 'Year', 'vi': 'Năm'},
                'plain': {
                    'en': 'Choose a year to see pay runs whose start date falls in that year. This can help you find an older run when the same name is used each year.',
                    'vi': 'Bạn chọn năm để xem những đợt lương có ngày bắt đầu trong năm đó. Cách này giúp tìm đợt cũ khi tên đợt được dùng lại qua nhiều năm.',
                },
                'example': {
                    'en': 'A run starts on 28 December 2026 and ends on 10 January 2027. Choose 2026 under Year to find it by its start date.',
                    'vi': 'Một đợt lương bắt đầu ngày 28 tháng 12 năm 2026 và kết thúc ngày 10 tháng 1 năm 2027. Bạn chọn năm 2026 để tìm đợt này theo ngày bắt đầu.',
                },
                'how': {
                    'en': 'The list takes the year from the start date on each run. The available years are shown with the most recent first.',
                    'vi': 'Hệ thống lấy năm từ ngày bắt đầu của mỗi đợt. Danh sách hiển thị năm gần nhất trước.',
                },
                'if_changed': {
                    'en': 'Choosing a year changes which runs you can see. The dates saved on each run stay the same.',
                    'vi': 'Lựa chọn năm thay đổi danh sách đợt đang xem. Ngày đã lưu trên từng đợt vẫn giữ nguyên.',
                },
                'note': {
                    'en': 'Other choices, such as Status, can narrow the list further. Check them if the run you expect is missing.',
                    'vi': 'Các lựa chọn khác như Trạng thái có thể lọc tiếp danh sách. Nếu chưa thấy đợt cần tìm, bạn kiểm tra các lựa chọn đó.',
                },
            },
            {
                'key': 'pick_period',
                'derived': True,
                'from': _JS + ':_rangeBounds',
                'anchor': 'rs-pick-period',
                'target': ':root [data-coach=rs-pick-period]',
                'note_kind': 'know',
                'column': {'en': 'Period', 'vi': 'Giai đoạn'},
                'plain': {
                    'en': 'Use Period to find pay runs that overlap the dates you are interested in. Part of a run can fall outside your chosen dates and still match. You can choose a named period or enter the dates yourself.',
                    'vi': 'Bạn dùng mục thời gian để tìm các đợt lương có phần thời gian nằm trong khoảng ngày cần xem. Một đợt vẫn có thể khớp dù một phần của đợt nằm ngoài khoảng đó. Bạn có thể chọn kỳ có sẵn hoặc tự nhập ngày.',
                },
                'example': {
                    'en': 'You want runs covering January 2027. A run from 28 December to 10 January appears because ten days of that run fall in January.',
                    'vi': 'Bạn cần xem các đợt có ngày thuộc tháng 1 năm 2027. Đợt từ 28 tháng 12 đến 10 tháng 1 cũng xuất hiện vì có mười ngày nằm trong tháng 1.',
                },
                'how': {
                    'en': 'The screen compares the start and end dates of each run with your chosen dates. A named period such as This month is based on today’s date.',
                    'vi': 'Màn hình so ngày bắt đầu và kết thúc từng đợt với khoảng ngày bạn chọn. Kỳ có sẵn như Tháng này được xác định theo ngày hiện tại.',
                },
                'if_changed': {
                    'en': 'Changing Period updates the list of matching runs. It leaves the period on each pay run as recorded.',
                    'vi': 'Đổi kỳ tìm kiếm sẽ cập nhật danh sách đợt phù hợp. Khoảng ngày ghi trên từng đợt vẫn giữ nguyên.',
                },
                'note': {
                    'en': 'If you also choose a Year, the run must satisfy both choices. Year checks the start date while Period checks for overlapping dates.',
                    'vi': 'Nếu bạn cũng chọn Năm, đợt lương phải khớp cả hai điều kiện. Mục Năm xét ngày bắt đầu, còn mục thời gian xét các ngày trùng với khoảng đã chọn.',
                },
            },
        ],
        'actions': [],
        'right_now': None,
        'station': 'afterrun',
        'tasks': [],
        'terms': ['payslip'],
    },
}
