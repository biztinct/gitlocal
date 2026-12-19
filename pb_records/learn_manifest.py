# -*- coding: utf-8 -*-
"""LEARNREV P5a — screen manifest for People › Records Desk.

Read by pb_learn's guide; never imported by this module. Plain data only.
The desk's columns are its own controls, not model fields, so every entry is
`derived` from the server method behind the control, checked by the truth gate.
"Right now" is `pb.records.desk.learn_right_now` (models/records_learn.py):
changes waiting to be applied. Every sentence in English and Vietnamese.
"""

_XML = 'pb_records/static/src/xml/records_desk.xml'
_JS = 'pb_records/static/src/js/records_desk.js'
_GRID = 'pb_records/static/src/js/records_grid.js'
_DESK = 'pb_records/models/pb_records_desk.py'
_IO = 'pb_records/models/pb_records_io.py'

MANIFESTS = {
    'records': {
        'model': None,
        'templates': [_XML, _JS, _GRID],
        'purpose': {
            'en': 'Review proposed changes to employee, contract and bank details. Master records lets you work on general details. You can also choose the fields linked to a particular set of pay rules.',
            'vi': 'Bạn xem lại các thay đổi được đề nghị cho thông tin nhân viên, hợp đồng và ngân hàng. Hồ sơ gốc cho phép cập nhật các thông tin chung. Bạn cũng có thể chọn những mục gắn với một bộ quy tắc lương cụ thể.',
        },
        'path': {'tag': 'pb_people_hub', 'lens': 'records'},
        'before': [
            {'screen': 'mapping',
             'why': {'en': 'When you select a set of pay rules, its connections determine which fields you can choose. Master records has its own list of fields.',
                     'vi': 'Khi bạn chọn một bộ quy tắc lương, các liên kết của bộ đó xác định những mục thông tin có thể chọn. Hồ sơ gốc có danh sách riêng.'}},
        ],
        'after': [
            {'screen': 'approvals',
             'why': {'en': "Approvers decide a waiting change in the one inbox.",
                     'vi': "Người phê duyệt quyết định một thay đổi đang chờ trong hộp "
                           "phê duyệt duy nhất."}},
        ],
        'fields': [
            {
                'key': 'person', 'derived': True,
                'target': ':root .rd-hcell.rd-c-id .lb',
                'column': {'en': "Person", 'vi': "Người"},
                'from': _GRID + ':IDENTITY_COLUMNS',
                'how': {
                    'en': 'Each row shows one employee from the people found by your filters. Read Person, Code and Department together when two people have similar names.',
                    'vi': 'Mỗi dòng hiển thị một nhân viên tìm được theo bộ lọc. Nếu hai người có tên giống nhau, bạn đọc cùng lúc tên, mã và phòng ban để phân biệt.',
                },
                'if_changed': {
                    'en': 'Changing the search or the people filters changes which rows you see. To change a detail, find the right person first, then use the column for that detail.',
                    'vi': 'Đổi từ tìm kiếm hoặc bộ lọc nhân viên sẽ thay đổi các dòng đang hiển thị. Muốn sửa thông tin, trước hết bạn tìm đúng người rồi dùng cột dành cho thông tin đó.',
                },
                # PLAINWORDS P2a — plain help (tone B).
                'plain': {
                    'en': "The Records desk works like a spreadsheet of your staff, where you "
                          "can change their details. Each row is one person. This first column "
                          "shows the person's name. The next two columns, Code and Department, "
                          "show their employee code and department, so you can tell people "
                          "apart.\n\nWhich people are listed depends on the filters and the "
                          "search box on the left. The columns after these three are the details "
                          "you choose under Fields.",
                    'vi': "Bàn hồ sơ giống như một bảng tính về nhân viên của bạn, nơi bạn có "
                          "thể sửa thông tin của họ. Mỗi dòng là một người. Cột đầu tiên này "
                          "hiển thị tên người đó. Hai cột tiếp theo, Mã và Phòng ban, hiển thị "
                          "mã nhân viên và phòng ban của họ, để bạn phân biệt mọi "
                          "người.\n\nNhững ai được liệt kê phụ thuộc vào bộ lọc và ô tìm kiếm "
                          "bên trái. Các cột sau ba cột này là những thông tin bạn chọn ở mục "
                          "Trường.",
                },
                'example': {
                    'en': "You filter on the Warehouse department and see 12 rows. Two of them "
                          "are called Minh. One has the code E-0041 and the other E-0107. The "
                          "code tells you which Minh is which before you change anything.",
                    'vi': "Bạn lọc theo phòng Kho và thấy 12 dòng. Hai người trong đó cùng tên "
                          "Minh. Một người có mã E-0041, người kia mã E-0107. Mã cho bạn biết "
                          "Minh nào là Minh nào trước khi bạn sửa gì.",
                },
                'note_kind': 'mistake',
                'note': {
                    'en': "Changing the wrong person when two people share a name. Look at the "
                          "Code column before you type in a row.",
                    'vi': "Sửa nhầm người khi hai người trùng tên. Hãy xem cột Mã trước khi gõ "
                          "vào một dòng.",
                },
            },
            {
                'key': 'review', 'derived': True,
                'target': '.rd-review-btn',
                'info': False,
                'column': {'en': "Review your changes", 'vi': "Xem lại thay đổi"},
                'from': _DESK + ':preview_changes',
                'how': {
                    'en': 'The review compares the values you entered with the values on the records. Read the old value, the proposed value and the reason beside any change the desk cannot accept.',
                    'vi': 'Mục xem lại đối chiếu giá trị bạn nhập với giá trị trong hồ sơ. Bạn đọc giá trị cũ, giá trị đề nghị và lý do bên cạnh những thay đổi chưa thể chấp nhận.',
                },
                'if_changed': {
                    'en': 'Opening the review lets you check your work. When you choose Apply, read the response. An accepted change can take effect now or go to someone for approval.',
                    'vi': 'Mở mục xem lại để kiểm tra những gì đã nhập. Khi chọn Áp dụng, bạn đọc thông báo kết quả. Thay đổi được chấp nhận có thể có hiệu lực ngay hoặc được chuyển cho người duyệt.',
                },
                'anchor': 'rd-review',
                # PLAINWORDS P2a — plain help (tone B).
                'plain': {
                    'en': "When you type new values in the grid, nothing is saved yet. This "
                          "button, for example Review 3 changes, opens a panel that lists every "
                          "change before it happens.\n\nEach line shows the detail, the old "
                          "value, an arrow and the new value. A change that cannot be made is "
                          "marked with the reason, for example when the person has no contract, "
                          "or a name you typed does not exist. A value that is already the same "
                          "is left out.\n\nWhen you press Apply, the changes go to the people "
                          "who check changes in your company, if it asks for that. If it does "
                          "not, they are saved at once. A new bank account always has to be "
                          "approved by someone other than you.",
                    'vi': "Khi bạn gõ giá trị mới vào lưới, chưa có gì được lưu. Nút này, ví dụ "
                          "Xem lại 3 thay đổi, mở một bảng liệt kê mọi thay đổi trước khi chúng "
                          "xảy ra.\n\nMỗi dòng ghi tên thông tin, giá trị cũ, một mũi tên và giá "
                          "trị mới. Thay đổi nào không thực hiện được sẽ được đánh dấu kèm lý "
                          "do, ví dụ khi người đó không có hợp đồng, hoặc một tên bạn gõ không "
                          "tồn tại. Giá trị nào đã giống hệt thì được bỏ qua.\n\nKhi bạn bấm Áp "
                          "dụng, các thay đổi được gửi đến những người kiểm tra thay đổi trong "
                          "công ty bạn, nếu công ty yêu cầu như vậy. Nếu không, chúng được lưu "
                          "ngay. Tài khoản ngân hàng mới luôn phải được một người khác bạn phê "
                          "duyệt.",
                },
                'example': {
                    'en': "You change the department of An and Bình from Sales to Warehouse. For "
                          "Chi you type a department called Stores, which does not exist. The "
                          "button says Review 3 changes. The panel shows Sales → Warehouse for "
                          "An and Bình, and marks Chi's line with the reason. The Apply button "
                          "says Apply 2 · leave 1.",
                    'vi': "Bạn đổi phòng ban của An và Bình từ Kinh doanh sang Kho. Với Chi, bạn "
                          "gõ một phòng ban tên Kho phụ, vốn không tồn tại. Nút ghi Xem lại 3 "
                          "thay đổi. Bảng hiển thị Kinh doanh → Kho cho An và Bình, và đánh dấu "
                          "dòng của Chi kèm lý do. Nút áp dụng ghi Áp dụng 2 · bỏ qua 1.",
                },
                'note_kind': 'do',
                'note': {
                    'en': "Type a short reason in the Why? box before you apply, such as \"Moved "
                          "to the new warehouse\". It is saved in History, so anyone who looks "
                          "back later knows why the change was made.",
                    'vi': "Hãy gõ một lý do ngắn vào ô Lý do? trước khi áp dụng, ví dụ \"Chuyển "
                          "sang kho mới\". Lý do được lưu trong Lịch sử, để ai xem lại sau này "
                          "cũng biết vì sao có thay đổi.",
                },
            },
            {
                'key': 'history', 'derived': True,
                'info': False,
                'column': {'en': "History", 'vi': "Lịch sử"},
                'from': _DESK + ':get_history',
                'how': {
                    'en': 'History shows the twenty most recent entries, newest first. Look for the person who submitted the change, its date and its status. A proposal waiting for approval can already be on the list.',
                    'vi': 'Lịch sử hiển thị hai mươi lượt gần nhất, mới nhất ở trên. Bạn xem người gửi, ngày gửi và trạng thái. Đề nghị còn chờ duyệt cũng có thể xuất hiện trong danh sách.',
                },
                'if_changed': {
                    'en': 'Submitting a change can add an entry before the values take effect. Read its status when you need to know whether the employee’s record has changed.',
                    'vi': 'Khi bạn gửi thay đổi, Lịch sử có thể thêm một dòng trước khi giá trị có hiệu lực. Nếu cần biết hồ sơ nhân viên đã đổi hay chưa, hãy xem trạng thái của dòng đó.',
                },
                'used_by': [
                    {'label': {'en': "Which earlier values can be restored",
                               'vi': "Những giá trị cũ nào có thể khôi phục"},
                     'ref': _DESK + ':undo_apply',
                     'via': 'pb.records.apply.undone'},
                ],
                'anchor': 'rd-history',
                # PLAINWORDS P2a — plain help (tone B).
                'plain': {
                    'en': "A list of the changes made from this desk, newest first. Each line "
                          "shows a reference number, the date, how many values and people it "
                          "touched, who made it, the pay scheme (the set of pay rules the desk "
                          "is showing) and the reason they gave.\n\nSmall tags tell you more. "
                          "From a file means the values came from a spreadsheet. Already undone "
                          "means someone put the old values back. A change still waiting for "
                          "approval shows who it is waiting with, and a See the request button. "
                          "A change set to start on a later day shows that day.",
                    'vi': "Danh sách các thay đổi đã thực hiện từ bàn này, mới nhất ở trên. Mỗi "
                          "dòng ghi một số tham chiếu, ngày, số giá trị và số người bị ảnh "
                          "hưởng, người thực hiện, chương trình lương (bộ quy tắc tính lương mà "
                          "bàn đang hiển thị) và lý do họ ghi.\n\nCác nhãn nhỏ cho bạn biết "
                          "thêm. Từ một tệp nghĩa là giá trị lấy từ một bảng tính. Đã hoàn tác "
                          "nghĩa là ai đó đã đặt lại giá trị cũ. Thay đổi còn chờ phê duyệt sẽ "
                          "ghi đang chờ ai, kèm nút Xem yêu cầu. Thay đổi hẹn bắt đầu vào một "
                          "ngày sau sẽ ghi ngày đó.",
                },
                'example': {
                    'en': "On 14 December 2026 Lan changed the department of 3 people, with the "
                          "reason \"Moved to the new warehouse\". History shows a line saying 3 "
                          "values on 3 people, with Lan's name, the date, the reason and an Undo "
                          "button.",
                    'vi': "Ngày 14/12/2026, Lan đổi phòng ban của 3 người, với lý do \"Chuyển "
                          "sang kho mới\". Lịch sử hiện một dòng ghi 3 giá trị trên 3 người, kèm "
                          "tên Lan, ngày, lý do và nút Hoàn tác.",
                },
                'note_kind': 'know',
                'note': {
                    'en': "History shows only the 20 most recent changes. Older changes are "
                          "still kept, but they do not appear in this list.",
                    'vi': "Lịch sử chỉ hiện 20 thay đổi gần nhất. Các thay đổi cũ hơn vẫn được "
                          "lưu, nhưng không hiện trong danh sách này.",
                },
            },
            {
                'key': 'undo', 'derived': True,
                'target': ':root .rd-hist .pbim-btn-sm, .rd-toast button',
                'info': False,
                'column': {'en': "Undo", 'vi': "Hoàn tác"},
                'from': _DESK + ':undo_apply',
                'how': {
                    'en': 'For a change that took effect, the desk reads the value that was there before and checks what is there now. It can restore a value only if it still matches the one that change wrote.',
                    'vi': 'Với thay đổi đã có hiệu lực, hệ thống đọc giá trị trước đây và kiểm tra giá trị hiện tại. Chỉ khi giá trị hiện tại vẫn khớp với giá trị do lần thay đổi đó ghi vào thì mới có thể khôi phục.',
                },
                'if_changed': {
                    'en': 'Read the result to see what was restored and what was skipped. If someone changed the detail again afterwards, their newer value stays in place.',
                    'vi': 'Bạn đọc kết quả để biết giá trị nào đã khôi phục và giá trị nào bị bỏ qua. Nếu sau đó có người sửa cùng thông tin, giá trị mới hơn của họ được giữ lại.',
                },
                # PLAINWORDS P2a — plain help (tone B).
                'plain': {
                    'en': "Undo puts back the values that one change replaced. You find it "
                          "beside each change in History, and on the small message that appears "
                          "just after you apply.\n\nIt only puts back a value that is still the "
                          "way that change left it. If somebody has changed the same value again "
                          "since, Undo leaves it alone and tells you so.\n\nA change that has "
                          "not been saved yet has nothing to put back. If it is waiting for "
                          "approval, it shows See the request instead. If it is set to start on "
                          "a later day, it shows Cancel.",
                    'vi': "Hoàn tác đặt lại các giá trị mà một thay đổi đã thay thế. Bạn thấy "
                          "nút này cạnh mỗi thay đổi trong Lịch sử, và trên thông báo nhỏ hiện "
                          "ra ngay sau khi bạn áp dụng.\n\nNó chỉ đặt lại một giá trị nếu giá "
                          "trị đó vẫn đúng như lúc thay đổi để lại. Nếu sau đó có người đã sửa "
                          "lại chính giá trị ấy, Hoàn tác sẽ giữ nguyên và báo cho bạn "
                          "biết.\n\nMột thay đổi chưa được lưu thì chưa có gì để đặt lại. Nếu nó "
                          "đang chờ phê duyệt, nó hiện nút Xem yêu cầu thay vào đó. Nếu nó được "
                          "hẹn bắt đầu vào một ngày sau, nó hiện nút Hủy.",
                },
                'example': {
                    'en': "On 14 December you raised the wages of An and Bình from 15,000,000 ₫ "
                          "to 16,000,000 ₫. On 15 December a colleague changed Bình's wage "
                          "again, to 17,000,000 ₫. You press Undo on your change. An's wage goes "
                          "back to 15,000,000 ₫. Bình's stays at 17,000,000 ₫, and the message "
                          "says 1 was changed by somebody else since and was left alone.",
                    'vi': "Ngày 14/12, bạn tăng lương của An và Bình từ 15.000.000 ₫ lên "
                          "16.000.000 ₫. Ngày 15/12, một đồng nghiệp lại đổi lương của Bình "
                          "thành 17.000.000 ₫. Bạn bấm Hoàn tác trên thay đổi của mình. Lương "
                          "của An trở về 15.000.000 ₫. Lương của Bình giữ ở 17.000.000 ₫, và "
                          "thông báo ghi 1 giá trị đã bị người khác sửa sau đó nên được giữ "
                          "nguyên.",
                },
                'note_kind': 'know',
                'note': {
                    'en': "Undo does not wait for approval. It happens at once, because it only "
                          "puts back values that were already approved. It is written in History "
                          "as a line of its own, tagged Undo.",
                    'vi': "Hoàn tác không phải chờ phê duyệt. Nó xảy ra ngay, vì nó chỉ đặt lại "
                          "những giá trị đã được duyệt trước đó. Nó được ghi trong Lịch sử thành "
                          "một dòng riêng, có nhãn Hoàn tác.",
                },
            },
            {
                'key': 'export', 'derived': True,
                'target': '.rd-export > .pbim-btn:first-child',
                'info': False,
                'column': {'en': "Export with data", 'vi': "Xuất kèm dữ liệu"},
                'from': _IO + ':export_records',
                'how': {
                    'en': 'The workbook uses the people found by the current filters and the fields chosen for export. Export with data fills in their current values, so you have a starting point for your edits.',
                    'vi': 'Tệp bảng tính dùng các nhân viên tìm được theo bộ lọc và các mục thông tin đã chọn để xuất. Xuất kèm dữ liệu điền sẵn giá trị hiện tại để bạn sửa từ đó.',
                },
                'if_changed': {
                    'en': 'Editing the downloaded file changes your copy. To propose those values for the employee records, bring the file back with Import a file and review its changes.',
                    'vi': 'Khi sửa tệp đã tải xuống, bạn đang sửa bản sao. Muốn đề nghị cập nhật các giá trị đó vào hồ sơ nhân viên, bạn nhập lại tệp rồi xem các thay đổi.',
                },
                'anchor': 'rd-file',
                # PLAINWORDS P2a — plain help (tone B).
                'plain': {
                    'en': "Export with data downloads a spreadsheet file (.xlsx) of the grid as "
                          "it is now: the people your filters show, and the fields you picked, "
                          "with their current values. One file holds up to 10,000 people.\n\nIt "
                          "helps when you have many changes to make. You type the new values in "
                          "the file, then bring it back with Import a file. Export blank "
                          "template gives the same columns with no values in them.",
                    'vi': "Xuất kèm dữ liệu tải về một tệp bảng tính (.xlsx) của lưới như hiện "
                          "tại: những người mà bộ lọc của bạn đang hiển thị, và các trường bạn "
                          "đã chọn, kèm giá trị hiện có. Một tệp chứa tối đa 10.000 "
                          "người.\n\nCách này hữu ích khi bạn có nhiều thay đổi cần làm. Bạn gõ "
                          "giá trị mới vào tệp, rồi đưa tệp trở lại bằng Nhập từ tệp. Xuất mẫu "
                          "trống cho ra cùng các cột nhưng không có giá trị.",
                },
                'example': {
                    'en': "You need to update the department of 300 people in the Warehouse. You "
                          "filter on Warehouse, pick Department under Fields and press Export "
                          "with data. The file has 300 rows, each with the employee code, name, "
                          "work email and current department. You type the new departments in "
                          "the file and import it back.",
                    'vi': "Bạn cần cập nhật phòng ban của 300 người ở Kho. Bạn lọc theo Kho, "
                          "chọn Phòng ban ở mục Trường, rồi bấm Xuất kèm dữ liệu. Tệp có 300 "
                          "dòng, mỗi dòng có mã nhân viên, tên, email công việc và phòng ban "
                          "hiện tại. Bạn gõ phòng ban mới vào tệp rồi nhập tệp trở lại.",
                },
                'note_kind': 'mistake',
                'note': {
                    'en': "Correcting the employee code, name or email columns in the file. "
                          "Those columns are only used to find the right person when the file "
                          "comes back. They are never imported, so correct those details on the "
                          "employee's record instead.",
                    'vi': "Sửa các cột mã nhân viên, tên hay email trong tệp. Các cột này chỉ "
                          "dùng để tìm đúng người khi tệp được đưa trở lại. Chúng không bao giờ "
                          "được nhập vào, nên hãy sửa những thông tin đó trên hồ sơ nhân viên.",
                },
            },
            {
                'key': 'import', 'derived': True,
                'labels': [{'en': 'Drop a records file, or click', 'vi': 'Thả tệp hồ sơ vào đây, hoặc bấm để chọn tệp'}],
                'column': {'en': "Import a file", 'vi': "Nhập từ tệp"},
                'from': _IO + ':import_peek',
                'how': {
                    'en': 'The desk matches spreadsheet rows to employees and reads the columns you include. A blank cell is skipped. Review the rows that could not be matched before continuing.',
                    'vi': 'Hệ thống đối chiếu từng dòng trong tệp với nhân viên và đọc những cột bạn đã chọn. Ô trống được bỏ qua. Trước khi tiếp tục, bạn kiểm tra các dòng chưa tìm được nhân viên phù hợp.',
                },
                'if_changed': {
                    'en': 'Opening a file prepares a preview. Read the proposed values and any problems there. The employee records change only when an accepted proposal takes effect.',
                    'vi': 'Khi mở tệp, bạn sẽ thấy bản xem trước. Hãy đọc các giá trị được đề nghị và những vấn đề được báo. Hồ sơ nhân viên chỉ thay đổi khi đề nghị được chấp nhận và có hiệu lực.',
                },
                'anchor': 'rd-file',
                # PLAINWORDS P2a — plain help (tone B).
                'plain': {
                    'en': "Import a file brings a spreadsheet back into the desk. You can drop "
                          "the file anywhere on the grid, or choose it. It takes .xlsx, .xlsm "
                          "and .csv files up to 10 MB.\n\nThe system reads each row and finds "
                          "the person it belongs to: first by employee code, then by work email, "
                          "then by name. It then shows the same review panel as for typed "
                          "changes, with the old value beside each new one. Rows that found "
                          "nobody, and columns it did not understand, are listed "
                          "apart.\n\nReading the file saves nothing. Nothing changes until you "
                          "press Apply. No new person is ever created from a file.",
                    'vi': "Nhập từ tệp đưa một bảng tính trở lại bàn hồ sơ. Bạn có thể thả tệp "
                          "vào bất cứ đâu trên lưới, hoặc bấm để chọn tệp. Hệ thống nhận tệp "
                          ".xlsx, .xlsm và .csv, dung lượng tối đa 10 MB.\n\nHệ thống đọc từng "
                          "dòng và tìm người mà dòng đó thuộc về: trước hết theo mã nhân viên, "
                          "rồi theo email công việc, rồi theo tên. Sau đó nó hiện cùng bảng xem "
                          "lại như với thay đổi tự gõ, với giá trị cũ cạnh mỗi giá trị mới. Các "
                          "dòng không khớp với ai, và các cột hệ thống không hiểu, được liệt kê "
                          "riêng.\n\nĐọc tệp không lưu gì cả. Không có gì thay đổi cho đến khi "
                          "bạn bấm Áp dụng. Không bao giờ có người mới được tạo ra từ tệp.",
                },
                'example': {
                    'en': "You bring back the file with 300 rows, where you typed a new "
                          "department on 40 of them. Every row finds its person by employee "
                          "code. The panel shows the 40 changes, old value beside new. The other "
                          "260 rows are already the same, so nothing happens to them. You read "
                          "the list and press Apply.",
                    'vi': "Bạn đưa lại tệp có 300 dòng, trong đó bạn đã gõ phòng ban mới cho 40 "
                          "dòng. Mọi dòng đều khớp với một người theo mã nhân viên. Bảng hiển "
                          "thị 40 thay đổi, giá trị cũ cạnh giá trị mới. 260 dòng còn lại đã "
                          "giống hệt, nên không có gì xảy ra với chúng. Bạn đọc danh sách rồi "
                          "bấm Áp dụng.",
                },
                'note_kind': 'mistake',
                'note': {
                    'en': "Deleting the employee code column before you import. Rows are then "
                          "matched by work email or by name. Two people with the same name "
                          "cannot be told apart, so those rows are not matched. Keep the code "
                          "column in the file.",
                    'vi': "Xóa cột mã nhân viên trước khi nhập. Khi đó các dòng được khớp theo "
                          "email công việc hoặc theo tên. Hai người trùng tên thì không phân "
                          "biệt được, nên những dòng đó không khớp với ai. Hãy giữ cột mã trong "
                          "tệp.",
                },
            },
        ],
        'actions': [
            {'label': {'en': "Review your changes", 'vi': "Xem lại thay đổi"},
             'method': 'pb.records.desk.preview_changes',
             'effect': {'en': "Checks every typed change against the people and fields; "
                              "nothing is written.",
                        'vi': "Kiểm tra mọi thay đổi đã gõ so với nhân viên và trường; "
                              "không có gì được ghi."},
             'writes': False},
            {'label': {'en': "Apply 1 change", 'vi': "Áp dụng 1 thay đổi"},
             'method': 'pb.records.desk.apply_changes',
             'effect': {'en': "Sends the changes for approval, or applies them at once "
                              "where no approval is needed.",
                        'vi': "Gửi các thay đổi đi phê duyệt, hoặc áp dụng ngay nơi không "
                              "cần phê duyệt."},
             'writes': True},
            {'label': {'en': "Undo", 'vi': "Hoàn tác"},
             'method': 'pb.records.desk.undo_apply',
             'effect': {'en': "Puts back the earlier values of an applied change, leaving "
                              "alone any value changed since.",
                        'vi': "Đặt lại các giá trị trước đó của một thay đổi đã áp dụng, "
                              "giữ nguyên mọi giá trị đã bị đổi sau đó."},
             'writes': True},
            {'label': {'en': "History", 'vi': "Lịch sử"},
             'method': 'pb.records.desk.get_history',
             'effect': {'en': "Lists the changes made from this desk, newest first.",
                        'vi': "Liệt kê các thay đổi đã thực hiện từ bàn này, mới nhất trước."},
             'writes': False},
        ],
        'right_now': 'pb.records.desk.learn_right_now',
        'station': 'records',
        'tasks': ['sc_records'],
        'terms': ['recordsDesk', 'payScheme', 'payData', 'approvalRoute'],
    },
}
