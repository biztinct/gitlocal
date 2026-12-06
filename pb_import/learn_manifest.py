# -*- coding: utf-8 -*-
"""LEARNREV P5 — screen manifest for Payroll › Inputs (was Pay Run › Import).

Read by pb_learn's guide; never imported by this module. Plain data only.
Nothing on this screen is an editable field: every count is worked out per
call (`pb.import.get_import_data`), so each entry is `derived` from the code
that computes it. Every sentence in English and Vietnamese.
"""

_XML = 'pb_import/static/src/xml/import.xml'
_JS = 'pb_import/static/src/js/import.js'
_PY = 'pb_import/models/pb_import.py'

MANIFESTS = {
    'import': {
        'model': None,
        'templates': [_XML, _JS],
        'purpose': {
            'en': "Bring this period's pay data in from a file or a connected "
                  "system, and see where every import batch stands.",
            'vi': "Đưa dữ liệu lương của kỳ này vào từ tệp hoặc hệ thống đã kết nối, "
                  "và xem mỗi đợt nhập liệu đang ở bước nào.",
        },
        'path': {'tag': 'pb_pay_hub', 'lens': 'import'},
        'before': [
            {'screen': 'runpayroll',
             'why': {'en': "Start from the pay run for the period you are loading.",
                     'vi': "Bắt đầu từ đợt lương của kỳ bạn đang tải dữ liệu."}},
        ],
        'after': [
            {'screen': 'payslips',
             'why': {'en': "Once the data is committed and the run is computed, "
                           "read the payslips.",
                     'vi': "Khi dữ liệu đã được ghi và đợt lương đã được tính, hãy "
                           "đọc các phiếu lương."}},
        ],
        'fields': [
            {
                'key': 'total_lines', 'derived': True,
                'column': {'en': "Lines", 'vi': "Dòng"},
                'from': _PY + ':get_import_data',
                'how': {
                    'en': "The number of rows read from the file or the connected "
                          "system into that batch.",
                    'vi': "Số dòng đã đọc từ tệp hoặc hệ thống đã kết nối vào đợt "
                          "nhập đó.",
                },
                'if_changed': {
                    'en': "Read-only. It changes when the batch is loaded again.",
                    'vi': "Chỉ xem. Nó thay đổi khi đợt nhập được tải lại.",
                },
                'anchor': 'im-batches',
                # PLAINWORDS P2a — plain help (tone B).
                'plain': {
                    'en': "Pay data are this period's figures for each person, such as the days "
                          "they worked, their overtime hours or a bonus. A batch is one load of "
                          "pay data: one file you uploaded, or one pull from a connected "
                          "system.\n\nLines is the number of rows that were read into this batch. "
                          "Usually one row is one person. The header row with the column names "
                          "is not counted.",
                    'vi': "Dữ liệu lương là các con số của kỳ này cho từng người, ví dụ số ngày "
                          "đã làm, số giờ tăng ca hay một khoản thưởng. Một đợt nhập là một lần "
                          "nạp dữ liệu lương: một tệp bạn đã tải lên, hoặc một lần lấy dữ liệu "
                          "từ hệ thống đã kết nối.\n\nDòng là số dòng đã được đọc vào đợt nhập "
                          "này. Thường mỗi dòng là một người. Dòng tiêu đề chứa tên các cột "
                          "không được tính.",
                },
                'example': {
                    'en': "You load the December 2026 file for Payobook Logistics. Under its "
                          "header row it has one row for each of your 48 staff. Lines shows 48.",
                    'vi': "Bạn nạp tệp tháng 12/2026 của Payobook Logistics. Bên dưới dòng tiêu "
                          "đề, tệp có mỗi nhân viên một dòng, tổng cộng 48 người. Cột Dòng hiện "
                          "48.",
                },
                'note_kind': 'know',
                'note': {
                    'en': "Lines counts every row, good or bad. Read it together with Matched "
                          "and Errors beside it. If Lines is 48 but Matched is 45, three rows "
                          "are not tied to a person yet.",
                    'vi': "Cột Dòng đếm mọi dòng, dù tốt hay có vấn đề. Hãy đọc nó cùng với cột "
                          "Đã khớp và Lỗi bên cạnh. Nếu Dòng là 48 mà Đã khớp chỉ là 45, thì có "
                          "ba dòng chưa gắn với người nào.",
                },
            },
            {
                'key': 'matched', 'derived': True,
                'column': {'en': "Matched", 'vi': "Đã khớp"},
                'from': _PY + ':get_import_data',
                'how': {
                    'en': "How many rows are tied to an existing person. Rows that "
                          "are not matched need you to pick the person or add them "
                          "as new.",
                    'vi': "Số dòng đã gắn với một nhân viên hiện có. Dòng chưa khớp "
                          "cần bạn chọn nhân viên hoặc thêm họ như người mới.",
                },
                'if_changed': {
                    'en': "Read-only here. Open the batch and match the rest "
                          "before committing.",
                    'vi': "Ở đây chỉ xem. Hãy mở đợt nhập và khớp phần còn lại "
                          "trước khi ghi.",
                },
                'anchor': 'im-batches',
                # PLAINWORDS P2a — plain help (tone B).
                'plain': {
                    'en': "The number of rows in the batch that are tied to a person who is "
                          "already in Payobook. A batch is one load of pay data, such as this "
                          "month's file.\n\nThe system ties a row to a person by the employee code "
                          "in the file first. If that does not work, it tries other details, "
                          "such as the email. A row it cannot tie to anyone is not counted here.",
                    'vi': "Số dòng trong đợt nhập đã được gắn với một người đã có trong "
                          "Payobook. Một đợt nhập là một lần nạp dữ liệu lương, ví dụ tệp của "
                          "tháng này.\n\nHệ thống gắn một dòng với một người trước hết bằng mã "
                          "nhân viên trong tệp. Nếu không được, nó thử các thông tin khác, ví dụ "
                          "email. Dòng nào không gắn được với ai thì không được đếm ở đây.",
                },
                'example': {
                    'en': "Your December 2026 file has 48 rows. 45 of them carry an employee "
                          "code that belongs to someone in Payobook, so Matched shows 45. The "
                          "other 3 rows are for An, Bình and Chi, who joined on 1 December and "
                          "have not been added to People yet.",
                    'vi': "Tệp tháng 12/2026 của bạn có 48 dòng. 45 dòng mang mã nhân viên của "
                          "người đã có trong Payobook, nên Đã khớp hiện 45. Ba dòng còn lại là "
                          "của An, Bình và Chi, những người vào làm từ ngày 1/12 và chưa được "
                          "thêm vào mục Nhân sự.",
                },
                'note_kind': 'mistake',
                'note': {
                    'en': "Expecting the file to add new staff. A file you load here is used for "
                          "this pay run only and saves nothing on anyone's record, so it never "
                          "creates a new employee. A row for someone who is not in Payobook yet "
                          "stops with \"Not in Payobook yet\" and is not paid. Add the person "
                          "first, then match their row or load the file again.",
                    'vi': "Nghĩ rằng tệp sẽ tự thêm nhân viên mới. Tệp bạn nạp ở đây chỉ dùng "
                          "cho đợt lương này và không lưu gì vào hồ sơ của ai, nên nó không bao "
                          "giờ tạo nhân viên mới. Dòng của người chưa có trong Payobook sẽ dừng "
                          "lại với lý do chưa có trong Payobook và không được trả lương. Hãy "
                          "thêm người đó trước, rồi khớp lại dòng của họ hoặc nạp lại tệp.",
                },
            },
            {
                'key': 'errors', 'derived': True,
                'column': {'en': "Errors", 'vi': "Lỗi"},
                'from': _PY + ':get_import_data',
                'how': {
                    'en': "Rows that failed a check, such as a missing person or an "
                          "unreadable value. The number turns red when it is above "
                          "zero.",
                    'vi': "Các dòng không qua được bước kiểm tra, ví dụ thiếu nhân "
                          "viên hoặc giá trị không đọc được. Con số chuyển đỏ khi "
                          "lớn hơn không.",
                },
                'if_changed': {
                    'en': "Read-only here. Fix the rows inside the batch; a row "
                          "left in error is not written.",
                    'vi': "Ở đây chỉ xem. Hãy sửa các dòng trong đợt nhập; dòng còn "
                          "lỗi sẽ không được ghi.",
                },
                'anchor': 'im-batches',
                # PLAINWORDS P2a — plain help (tone B).
                'plain': {
                    'en': "The number of rows in the batch that failed a check. A batch is one "
                          "load of pay data, such as this month's file.\n\nA row fails when "
                          "something it needs is missing or cannot be read, for example the "
                          "person's name or a value in a column that must be filled. It also "
                          "fails when the person is not in Payobook yet. A row that fails is not "
                          "written, so its figures do not reach the pay run. Rows you choose to "
                          "skip are counted here too. The number turns red when it is above zero.",
                    'vi': "Số dòng trong đợt nhập không qua được bước kiểm tra. Một đợt nhập là "
                          "một lần nạp dữ liệu lương, ví dụ tệp của tháng này.\n\nMột dòng bị lỗi "
                          "khi thiếu hoặc không đọc được thứ nó cần, ví dụ tên nhân viên hay giá "
                          "trị ở một cột bắt buộc. Dòng cũng bị lỗi khi người đó chưa có trong "
                          "Payobook. Dòng bị lỗi sẽ không được ghi, nên các con số của nó không "
                          "vào đợt lương. Các dòng bạn chọn bỏ qua cũng được đếm ở đây. Con số "
                          "chuyển màu đỏ khi lớn hơn không.",
                },
                'example': {
                    'en': "When your December 2026 batch is checked, Hà's row has an empty cell "
                          "in a column that must be filled. Errors shows 1 in red. You press the "
                          "batch's row, and the reason is written beside Hà's line. You correct "
                          "the cell in your spreadsheet and load the file again.",
                    'vi': "Khi đợt nhập tháng 12/2026 được kiểm tra, dòng của Hà có một ô trống "
                          "ở cột bắt buộc. Cột Lỗi hiện số 1 màu đỏ. Bạn bấm vào dòng của đợt "
                          "nhập, và lý do được ghi ngay cạnh dòng của Hà. Bạn sửa ô đó trong "
                          "bảng tính và nạp lại tệp.",
                },
                'note_kind': 'do',
                'note': {
                    'en': "Press the batch's row to open it, and deal with every row in error "
                          "before you commit. If a row is tied to nobody or to the wrong person, "
                          "press Match… and pick the right one. If a value is missing or wrong, "
                          "correct the file and load it again. A row left in error, or skipped, "
                          "is not written, so that person's figures are missing from the pay run.",
                    'vi': "Bấm vào dòng của đợt nhập để mở nó, và xử lý mọi dòng bị lỗi trước "
                          "khi ghi. Nếu dòng không gắn với ai hoặc gắn nhầm người, hãy bấm Khớp… "
                          "và chọn đúng người. Nếu một giá trị bị thiếu hoặc sai, hãy sửa tệp và "
                          "nạp lại. Dòng còn lỗi, hoặc đã bị bỏ qua, sẽ không được ghi, nên các "
                          "con số của người đó sẽ thiếu trong đợt lương.",
                },
            },
            {
                'key': 'status', 'derived': True,
                'column': {'en': "Status", 'vi': "Trạng thái"},
                'from': _PY + ':STATE_LABEL',
                'values': {
                    'draft': {'en': "Draft", 'vi': "Nháp"},
                    'loaded': {'en': "Loaded", 'vi': "Đã tải"},
                    'matched': {'en': "Matched", 'vi': "Đã khớp"},
                    'validated': {'en': "Validated", 'vi': "Đã kiểm tra"},
                    'processing': {'en': "Processing", 'vi': "Đang xử lý"},
                    'done': {'en': "Done", 'vi': "Hoàn tất"},
                },
                'how': {
                    'en': "Where the batch is: created, file read, people matched, "
                          "checked, being written, then committed.",
                    'vi': "Đợt nhập đang ở đâu: đã tạo, đã đọc tệp, đã khớp nhân "
                          "viên, đã kiểm tra, đang ghi, rồi đã ghi xong.",
                },
                'if_changed': {
                    'en': "Read-only. It moves forward as you work through the "
                          "guided flow; a batch that stops before commit has "
                          "changed nothing.",
                    'vi': "Chỉ xem. Nó tiến lên khi bạn đi qua luồng có hướng dẫn; "
                          "một đợt dừng trước bước ghi thì chưa thay đổi gì.",
                },
                'anchor': 'im-batches',
                # PLAINWORDS P2a — plain help (tone B).
                'plain': {
                    'en': "Status shows how far a batch has got. A batch is one load of pay "
                          "data, such as this month's file. It moves through six steps in order: "
                          "Draft, Loaded, Matched, Validated, Processing and Done.\n\nYou move it "
                          "forward with Load pay data, which walks you through choosing the "
                          "file, matching rows to people, checking them and committing. To "
                          "commit means to write the figures in for real. A batch can also stop "
                          "with an error or be cancelled. Then it is at none of the six steps.",
                    'vi': "Trạng thái cho biết một đợt nhập đã đi đến đâu. Một đợt nhập là một "
                          "lần nạp dữ liệu lương, ví dụ tệp của tháng này. Nó đi qua sáu bước "
                          "theo thứ tự: Nháp, Đã tải, Đã khớp, Đã kiểm tra, Đang xử lý và Hoàn "
                          "tất.\n\nBạn đưa nó đi tiếp bằng nút Tải dữ liệu lương, nút này dẫn bạn "
                          "qua các bước chọn tệp, khớp dòng với người, kiểm tra và ghi. Ghi "
                          "nghĩa là đưa các con số vào hệ thống thật sự. Một đợt nhập cũng có "
                          "thể dừng vì lỗi hoặc bị hủy. Khi đó nó không ở bước nào trong sáu "
                          "bước.",
                },
                'example': {
                    'en': "You press Load pay data for December 2026 and choose your file. After "
                          "Load & match the batch says Matched. You press Validate and it says "
                          "Validated. You press the last button to commit. For a moment it says "
                          "Processing, and then Done.",
                    'vi': "Bạn bấm Tải dữ liệu lương cho tháng 12/2026 và chọn tệp. Sau bước Tải "
                          "và khớp, đợt nhập ghi Đã khớp. Bạn bấm Kiểm tra và nó ghi Đã kiểm "
                          "tra. Bạn bấm nút cuối cùng để ghi. Trong chốc lát nó ghi Đang xử lý, "
                          "rồi Hoàn tất.",
                },
                'values_when': {
                    'draft': {
                        'en': "The batch has been started, but no file has been read into it yet.",
                        'vi': "Đợt nhập đã được tạo, nhưng chưa có tệp nào được đọc vào.",
                    },
                    'loaded': {
                        'en': "The file has been read, but its rows are not tied to people yet.",
                        'vi': "Tệp đã được đọc, nhưng các dòng chưa được gắn với người nào.",
                    },
                    'matched': {
                        'en': "Each row has been tied to a person, or marked as not found. "
                              "Nothing has been checked yet.",
                        'vi': "Mỗi dòng đã được gắn với một người, hoặc được đánh dấu là không "
                              "tìm thấy. Chưa có gì được kiểm tra.",
                    },
                    'validated': {
                        'en': "Every row has been checked, and rows with a problem are marked. "
                              "The batch is ready to commit.",
                        'vi': "Mọi dòng đã được kiểm tra, và các dòng có vấn đề đã được đánh "
                              "dấu. Đợt nhập sẵn sàng để ghi.",
                    },
                    'processing': {
                        'en': "The figures are being written in right now. Wait for it to finish.",
                        'vi': "Các con số đang được ghi vào ngay lúc này. Hãy chờ cho xong.",
                    },
                    'done': {
                        'en': "Finished. The rows without errors have been written in.",
                        'vi': "Đã xong. Các dòng không có lỗi đã được ghi vào.",
                    },
                },
                'note_kind': 'know',
                'note': {
                    'en': "Stopping half-way does no harm. A batch that has not reached "
                          "Processing has changed nothing yet. You can open it later and carry "
                          "on from where it stopped.",
                    'vi': "Dừng giữa chừng cũng không sao. Một đợt nhập chưa đến bước Đang xử lý "
                          "thì chưa thay đổi gì cả. Bạn có thể mở lại sau và làm tiếp từ chỗ đã "
                          "dừng.",
                },
            },
        ],
        'actions': [
            {'label': {'en': "Load pay data", 'vi': "Tải dữ liệu lương"},
             'method': 'pb.import.wizard.get_defaults',
             'effect': {'en': "Opens the guided flow: upload, review matches, fix "
                              "issues, then commit. Nothing is written until the "
                              "last step.",
                        'vi': "Mở luồng có hướng dẫn: tải lên, xem các dòng khớp, "
                              "sửa vấn đề, rồi ghi. Chưa có gì được ghi cho đến "
                              "bước cuối."},
             'writes': False},
        ],
        'right_now': 'pb.import.learn_right_now',
        'station': 'import',
        'tasks': ['sc_import'],
        'terms': ['importBatch', 'commitImport', 'payData', 'thisRunOnly'],
    },
}
