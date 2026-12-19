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
                'from': _PY + ':_batch_row',
                'how': {
                    'en': 'Lines counts the rows saved in this batch. Two rows for the same employee count twice.',
                    'vi': 'Dòng là số dòng đã lưu trong đợt nhập này. Nếu cùng một nhân viên có hai dòng thì cả hai đều được tính.',
                },
                'if_changed': {
                    'en': 'Adding or removing a row changes this count. Matching a row that is already there changes who it belongs to and leaves the number of rows the same.',
                    'vi': 'Khi thêm hoặc bỏ một dòng, tổng số dòng sẽ đổi. Khớp một dòng đã có với nhân viên chỉ xác định dòng đó thuộc về ai; tổng số dòng vẫn giữ nguyên.',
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
                    'en': 'Compare Lines with Matched and Errors. If there are 48 rows and 45 matched, open the batch to check the other three. A row marked for a new employee is outside Matched too.',
                    'vi': 'Bạn so sánh Dòng với Đã khớp và Lỗi. Nếu có 48 dòng và 45 dòng đã khớp, hãy mở đợt nhập để xem ba dòng còn lại. Dòng được đánh dấu dành cho nhân viên mới cũng không được tính vào Đã khớp.',
                },
            },
            {
                'key': 'matched', 'derived': True,
                'column': {'en': "Matched", 'vi': "Đã khớp"},
                'from': _PY + ':_batch_row',
                'how': {
                    'en': 'Matched counts each row linked to an existing employee. Rows marked for a new employee are counted separately, even when they have a name.',
                    'vi': 'Đã khớp đếm từng dòng đã liên kết với nhân viên hiện có. Dòng dành cho nhân viên mới được tính riêng, kể cả khi đã có tên.',
                },
                'if_changed': {
                    'en': 'Open the batch to check which person a row belongs to. Two rows linked to Mai add two to Matched, even though both belong to the same employee.',
                    'vi': 'Bạn mở đợt nhập để kiểm tra mỗi dòng thuộc về ai. Nếu hai dòng đều liên kết với Mai thì mục Đã khớp tính hai dòng dù chỉ có một nhân viên.',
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
                    'en': 'Check who each row belongs to before processing it. A load for this pay run only needs an existing employee. A load that saves to employee records can also create an employee, so check how the batch was set up before relying on the count.',
                    'vi': 'Trước khi xử lý, bạn kiểm tra từng dòng thuộc về ai. Nếu chỉ nạp số liệu cho đợt lương này thì nhân viên phải có sẵn trong hệ thống. Nếu đợt nhập được thiết lập để lưu vào hồ sơ thì hệ thống còn có thể tạo nhân viên mới. Hãy kiểm tra cách thiết lập đợt nhập trước khi dùng số liệu này.',
                },
            },
            {
                'key': 'errors', 'derived': True,
                'column': {'en': "Errors", 'vi': "Lỗi"},
                'from': _PY + ':_batch_row',
                'how': {
                    'en': 'Errors counts rows marked with an error in this batch. If one row has several problems, it still counts as one row.',
                    'vi': 'Lỗi là số dòng được đánh dấu có lỗi trong đợt nhập. Nếu một dòng có nhiều vấn đề thì dòng đó vẫn chỉ được tính một lần.',
                },
                'if_changed': {
                    'en': 'Open the batch and read the reason on the affected row. Once the row is checked again and its error status clears, it drops out of the count.',
                    'vi': 'Bạn mở đợt nhập rồi đọc lý do trên dòng có lỗi. Khi dòng đó được kiểm tra lại và không còn ở trạng thái lỗi, mục Lỗi sẽ không còn tính dòng đó.',
                },
                'anchor': 'im-batches',
                # PLAINWORDS P2a — plain help (tone B).
                'plain': {
                    'en': 'Errors shows how many rows in this batch currently have an error. The number appears in red when at least one row needs attention. Open the batch and read the reason on each affected row. A missing value and a person the system could not identify call for different corrections.',
                    'vi': 'Lỗi cho biết hiện có bao nhiêu dòng trong đợt nhập đang có lỗi. Khi có ít nhất một dòng cần kiểm tra, con số hiển thị màu đỏ. Bạn mở đợt nhập và đọc lý do ở từng dòng có lỗi. Thiếu giá trị và không tìm được nhân viên là hai trường hợp cần sửa theo cách khác nhau.',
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
                    'error': {'en': 'Error', 'vi': 'Lỗi'},
                    'cancelled': {'en': 'Cancelled', 'vi': 'Đã hủy'},
                },
                'how': {
                    'en': 'Status shows the stage recorded for the whole batch. Read the row counts beside it to see how many rows matched or have errors.',
                    'vi': 'Trạng thái cho biết đợt nhập đang ở bước nào. Bạn xem các số trên cùng hàng để biết có bao nhiêu dòng đã khớp hoặc có lỗi.',
                },
                'if_changed': {
                    'en': 'Open the batch to check the results for individual people. If the stage changes to Done, check Errors again before relying on the figures.',
                    'vi': 'Bạn mở đợt nhập để xem kết quả của từng người. Khi trạng thái chuyển sang Hoàn tất, hãy xem lại cột Lỗi trước khi sử dụng số liệu.',
                },
                'anchor': 'im-batches',
                # PLAINWORDS P2a — plain help (tone B).
                'plain': {
                    'en': 'Status tells you which stage this batch has reached. Loaded means its data has been read. Matched means the matching step has run. Validated means the checks have run. Look at Errors as well: a checked batch can still contain rows that need attention.\n\nWhen the batch reaches Done, open it to see the results for the people in it. Some rows can have errors even after processing finishes.',
                    'vi': 'Trạng thái cho biết đợt nhập đã đến bước nào. Đã tải nghĩa là dữ liệu đã được đọc. Đã khớp nghĩa là hệ thống đã chạy bước đối chiếu nhân viên. Đã kiểm tra nghĩa là hệ thống đã chạy các bước kiểm tra. Bạn xem thêm cột Lỗi vì đợt nhập đã kiểm tra vẫn có thể có dòng cần xử lý.\n\nKhi đợt nhập hiển thị Hoàn tất, bạn mở đợt nhập để xem kết quả của từng người. Một số dòng vẫn có thể có lỗi sau khi quá trình xử lý kết thúc.',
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
                        'en': 'The employee matching step has run. Check Matched beside Lines to see how many rows were linked to existing employees.',
                        'vi': 'Đợt nhập đã chạy bước đối chiếu nhân viên. Bạn so sánh Đã khớp với Dòng để biết có bao nhiêu dòng đã liên kết với nhân viên hiện có.',
                    },
                    'validated': {
                        'en': 'The batch has been checked. Open any rows counted under Errors to read what needs attention.',
                        'vi': 'Đợt nhập đã được kiểm tra. Bạn mở những dòng được tính trong cột Lỗi để xem vấn đề cần xử lý.',
                    },
                    'processing': {
                        'en': "The figures are being written in right now. Wait for it to finish.",
                        'vi': "Các con số đang được ghi vào ngay lúc này. Hãy chờ cho xong.",
                    },
                    'done': {
                        'en': "Finished. The rows without errors have been written in.",
                        'vi': "Đã xong. Các dòng không có lỗi đã được ghi vào.",
                    },
                    'error': {
                        'en': 'The batch stopped with an error. Open it to read the reason before deciding whether to try again.',
                        'vi': 'Đợt nhập đã dừng do lỗi. Bạn mở đợt nhập để xem nguyên nhân trước khi quyết định có thử lại hay không.',
                    },
                    'cancelled': {
                        'en': 'The batch was cancelled. If you are checking a person’s pay, find the batch that was used for that pay run.',
                        'vi': 'Đợt nhập đã bị hủy. Nếu đang kiểm tra lương của một nhân viên, bạn tìm đợt nhập đã được dùng cho kỳ lương đó.',
                    },
                },
                'note_kind': 'know',
                'note': {
                    'en': 'Read Status and Errors together before telling someone their pay figures were loaded. For example, if the batch shows Done and two errors, open those two rows to see whose figures need another check.',
                    'vi': 'Trước khi báo cho ai đó rằng số liệu lương của họ đã được nạp, bạn xem cả Trạng thái và Lỗi. Ví dụ, nếu đợt nhập hiển thị Hoàn tất và có hai lỗi, hãy mở hai dòng đó để xem số liệu của ai cần kiểm tra lại.',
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
