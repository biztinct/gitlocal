# -*- coding: utf-8 -*-
"""LEARNREV P1 — screen manifests for the screens this module owns.

Read by pb_learn (`learn.guide`), never imported by this module itself: a
product module does not know the learning system exists. Plain data only —
no Odoo import, no model access — so the truth gate can read it anywhere.

WHAT MAY BE WRITTEN HERE, AND WHAT MAY NOT
------------------------------------------
Labels, help texts and choice labels are NEVER written here: the guide reads
them from the field (`fields_get()`), translated. A wrong label is fixed in the
field's `string=` / `help=` and its .po, not papered over in this file. What is
written here is what the code cannot say for itself: one sentence of purpose,
how a value gets filled, who reads it (`ref` = file:function, checked by the
gate), and what changing it does. Every sentence carries `en` AND `vi`.

`column` is the header exactly as the screen draws it (the gate finds it in
`templates`, and its Vietnamese in this module's .po).
"""

_TR = 'pb_formula_studio/static/src/xml/component_treatment.xml'
_TR_JS = 'pb_formula_studio/static/src/js/component_treatment.js'

# The copied field every pay-role reader goes through: the role is stamped on
# each payslip line when payslips are computed (formula engine) or imported.
_LINE_ROLE = 'hr.payslip.line.pay_role'
_LINE_DETAIL = 'hr.payslip.line.component_detail'

MANIFESTS = {
    # =================================================================
    # Mapping › Component treatment
    # =================================================================
    'treatment': {
        'model': 'hr.formula.rule',
        'templates': [_TR, _TR_JS],
        'purpose': {
            'en': 'Use this board to tell the set of pay rules how each pay item should be counted. For example, it shows whether a meal allowance adds to take-home pay and whether another total already includes it.',
            'vi': 'Trên bảng này, bạn cho biết bộ quy tắc lương cần tính từng khoản như thế nào. Ví dụ, bạn xem phụ cấp ăn trưa có cộng vào tiền thực nhận hay đã nằm trong một số tổng khác chưa.',
        },
        'path': {'tag': 'pb_mapping_studio', 'lens': 'treatment'},
        # LEARNREV P4 — the "Fix figures that do not add up" walkthrough's Try
        # on the demo company waits for the person's own change, checked here
        # (read-only, as the person; pb_learn gates it to demo sessions).
        'checks': {
            'sc_treatment.fix': 'hr.formula.config.learn_check_treatment',
            'sc_treatment.recompute': 'hr.formula.config.learn_check_treatment',
        },
        'before': [
            {'screen': 'formula',
             'why': {'en': "Most answers on this board are worked out from the "
                           "scheme's formulas.",
                     'vi': "Phần lớn câu trả lời trên bảng này được suy ra từ các "
                           "công thức của chương trình lương."}},
        ],
        'after': [
            {'screen': 'runpayroll',
             'why': {'en': "Recompute the pay run so its figures use what you saved.",
                     'vi': "Tính lại đợt lương để số liệu dùng những gì bạn vừa lưu."}},
            {'screen': 'payruns',
             'why': {'en': "Each run's card says whether its figures add up.",
                     'vi': "Thẻ của mỗi đợt lương cho biết số liệu có khớp không."}},
        ],
        'fields': [
            # ---------------------------------------------- Comes from
            {
                'key': 'lane', 'derived': True,
                'column': {'en': "Comes from", 'vi': "Đến từ"},
                'from': 'pb_hr_payroll_formula/models/formula_config.py:_value_kind_lane',
                'values': {
                    'calculated': {'en': "Calculated by a formula",
                                   'vi': "Tính bằng công thức"},
                    'feed': {'en': "Connected system", 'vi': "Hệ thống được kết nối"},
                    'excel': {'en': "Spreadsheet", 'vi': "Bảng tính"},
                    'contract_component': {'en': "Contract", 'vi': "Hợp đồng"},
                    'constant': {'en': "Fixed value", 'vi': "Giá trị cố định"},
                },
                'how': {
                    'en': 'Look along the row to see where this pay item gets its value. A lunch allowance might come from the contract, while overtime hours might come from the monthly spreadsheet. The small labels beside the source show examples of values received.',
                    'vi': 'Bạn nhìn dọc theo dòng để biết khoản này lấy giá trị từ đâu. Phụ cấp ăn trưa có thể lấy từ hợp đồng, còn giờ tăng ca có thể lấy từ bảng tính tháng. Các nhãn nhỏ bên cạnh nguồn là ví dụ về những giá trị đã nhận.',
                },
                'if_changed': {
                    'en': 'If an item needs to read from a different place, open Connections to check its sources. This column shows what has been set up for the item.',
                    'vi': 'Nếu cần lấy giá trị từ nơi khác, bạn mở Liên kết để kiểm tra các nguồn. Cột này cho biết nguồn đã được thiết lập cho khoản đang xem.',
                },
                'anchor': 'tr-table',
                # PLAINWORDS P2a — plain help (tone B).
                'plain': {
                    'en': "A component is one line of pay, such as the wage, a lunch allowance or "
                          "the tax. Every component needs a value for every person, every month. "
                          "This column tells you where that value comes from.\n\nThere are five "
                          "places. A formula works it out from other components. A connected "
                          "system, which is another system linked to Payobook, sends it. The "
                          "spreadsheet of pay figures you add for the month holds it. The "
                          "person's contract holds it. Or it is one fixed value, the same for "
                          "everyone.\n\nThe small grey labels beside it show up to three values "
                          "that really arrived in your latest pay data. They let you see what the "
                          "system actually received.",
                    'vi': "Một thành phần là một dòng lương, như lương cơ bản, phụ cấp ăn trưa "
                          "hay thuế. Mỗi thành phần cần có giá trị cho từng người, mỗi tháng. Cột "
                          "này cho bạn biết giá trị đó đến từ đâu.\n\nCó năm nơi. Một công thức "
                          "tự tính ra nó từ các thành phần khác. Một hệ thống được kết nối, tức "
                          "là một hệ thống khác nối với Payobook, gửi nó sang. Bảng tính số liệu "
                          "lương bạn thêm vào mỗi tháng chứa nó. Hợp đồng của người đó chứa nó. "
                          "Hoặc nó là một giá trị cố định, giống nhau cho mọi người.\n\nCác nhãn "
                          "xám nhỏ bên cạnh cho thấy tối đa ba giá trị đã thực sự đến trong dữ "
                          "liệu lương gần nhất của bạn. Nhờ đó bạn thấy được hệ thống thực sự đã "
                          "nhận gì.",
                },
                'example': {
                    'en': "Payobook Logistics has three components. Overtime hours comes from the "
                          "Spreadsheet, and its grey labels show 8, 12 and 0, the hours three "
                          "people did. Base salary comes from the Contract. Overtime pay is "
                          "Calculated by a formula, from the overtime hours and the salary.",
                    'vi': "Payobook Logistics có ba thành phần. Số giờ tăng ca đến từ Bảng tính, "
                          "và các nhãn xám của nó hiện 8, 12 và 0, là số giờ của ba người. Lương "
                          "cơ bản đến từ Hợp đồng. Tiền tăng ca được Tính bằng công thức, từ số "
                          "giờ tăng ca và mức lương.",
                },
                'values_when': {
                    'calculated': {
                        'en': "A formula works the value out from other components, for example "
                              "overtime pay from the overtime hours.",
                        'vi': "Một công thức tự tính ra giá trị từ các thành phần khác, ví dụ "
                              "tiền tăng ca tính từ số giờ tăng ca.",
                    },
                    'feed': {
                        'en': "Another system linked to Payobook, such as an attendance or HR "
                              "system, sends the value.",
                        'vi': "Một hệ thống khác nối với Payobook, như hệ thống chấm công hay hệ "
                              "thống nhân sự, gửi giá trị sang.",
                    },
                    'excel': {
                        'en': "The value is read from the pay data you add for the month, usually "
                              "a spreadsheet.",
                        'vi': "Giá trị được đọc từ dữ liệu lương bạn thêm vào mỗi tháng, thường "
                              "là một bảng tính.",
                    },
                    'contract_component': {
                        'en': "The value is kept on each person's contract, and the system reads "
                              "it from there.",
                        'vi': "Giá trị được lưu trên hợp đồng của từng người, và hệ thống đọc nó "
                              "từ đó.",
                    },
                    'constant': {
                        'en': "One value, the same for everyone, written once in the pay rules.",
                        'vi': "Một giá trị duy nhất, giống nhau cho mọi người, được ghi một lần "
                              "trong các quy tắc lương.",
                    },
                },
                'note_kind': 'know',
                'note': {
                    'en': "You cannot change this column here. To change where an input's value "
                          "comes from, go to Mapping › Connections. A formula or a fixed value is "
                          "changed in Settings › Formula Engine.",
                    'vi': "Bạn không đổi được cột này ở đây. Để đổi nơi giá trị của một đầu vào "
                          "đến từ, hãy vào Ánh xạ › Liên kết. Một công thức hay một giá trị cố "
                          "định được sửa ở Cài đặt › Bộ máy công thức.",
                },
            },
            # ---------------------------------------------- Report group
            {
                'key': 'report_group', 'field': 'component_type',
                'column': {'en': "Report group", 'vi': "Nhóm báo cáo"},
                'source_field': 'component_type_source',
                'filled_by': {
                    'en': 'The heading comes from what the item does to pay. Earnings, for example, groups what a person earns. An item with a mixture of roles can be filed under Mixed. An item with no recognised role goes under Needs review. You can enter your own heading or clear the box to use the suggested one again.',
                    'vi': 'Tiêu đề nhóm dựa vào cách khoản này được tính vào lương. Ví dụ, nhóm thu nhập tập hợp những khoản người lao động được hưởng. Khoản có nhiều vai trò có thể được xếp vào nhóm hỗn hợp. Khoản chưa xác định được vai trò nằm trong nhóm cần xem xét. Bạn có thể nhập tiêu đề riêng hoặc xóa nội dung ô để dùng lại tiêu đề gợi ý.',
                },
                'used_by': [
                    {'label': {'en': 'The payslip line carries the group assigned to the pay item.',
                               'vi': 'Dòng trên phiếu lương mang nhóm đã gán cho khoản lương đó.'},
                     'ref': 'pb_hr_payroll_formula/models/hr_payslip_formula.py:'
                            '_create_payslip_lines_from_formulas',
                     'via': 'hr.payslip.line.component_type'},
                    {'label': {'en': 'Formula Studio uses the group to organise the rows you see together.',
                               'vi': 'Trang Công thức lương dùng nhóm này để xếp các dòng liên quan gần nhau.'},
                     'ref': 'pb_formula_studio/models/studio_experience.py:get_studio_data'},
                    {'label': {'en': 'In Mapping, Journey uses this group to arrange the pay items you trace back to their sources.',
                               'vi': 'Trong mục Ánh xạ, Hành trình dùng nhóm này để sắp xếp các khoản lương khi bạn tra nguồn dữ liệu.'},
                     'ref': 'pb_source_atlas/models/pb_source_atlas.py:_atlas_components'},
                ],
                'if_changed': {
                    'en': 'Saving a new group changes the heading used for the item. For example, moving a phone allowance into an Allowances group leaves its amount the same. A slip already calculated keeps the group saved on its line until you calculate the slip again.',
                    'vi': 'Lưu nhóm mới sẽ đổi tiêu đề dùng cho khoản này. Chẳng hạn, khi chuyển phụ cấp điện thoại sang nhóm Phụ cấp, số tiền vẫn giữ nguyên. Phiếu đã tính vẫn giữ tên nhóm đã lưu trên dòng đó cho đến khi bạn tính lại phiếu.',
                },
                'anchor': 'tr-table',
                # PLAINWORDS P2a — plain help (tone B).
                'plain': {
                    'en': "A component is one line of pay, such as the wage or the tax. Every "
                          "component sits in a group, such as Earnings, or Deductions (money "
                          "taken off pay). The group decides under which heading the line is "
                          "listed: in the Formula Engine, on Mapping › Journey and on each "
                          "payslip line.\n\nThe system fills the group in for you, from the Pay "
                          "role in the next column. For example, a component that is added to net "
                          "pay, the money a person takes home, goes into Earnings. You can type a "
                          "group of your own in the box, and the system keeps it. If you empty "
                          "the box, the automatic group comes back.\n\nThe small words under the "
                          "box tell you which it is: from pay role, or you set this.",
                    'vi': "Một thành phần là một dòng lương, như lương cơ bản hay thuế. Mỗi thành "
                          "phần nằm trong một nhóm, như Thu nhập (Earnings), hoặc Khấu trừ "
                          "(Deductions, tức tiền bị trừ khỏi lương). Nhóm quyết định dòng đó được "
                          "xếp dưới tiêu đề nào: trong Bộ máy công thức, ở Ánh xạ › Hành trình và "
                          "trên mỗi dòng phiếu lương.\n\nHệ thống tự điền nhóm cho bạn, dựa theo "
                          "Vai trò trong lương ở cột bên cạnh. Ví dụ, một thành phần được cộng "
                          "vào lương thực nhận, tức số tiền một người mang về, sẽ vào nhóm Thu "
                          "nhập. Bạn có thể tự gõ tên nhóm vào ô, và hệ thống sẽ giữ nguyên. Nếu "
                          "bạn xoá trống ô, nhóm tự động sẽ quay lại.\n\nDòng chữ nhỏ dưới ô cho "
                          "bạn biết nhóm đang là loại nào: theo vai trò trong lương, hay do bạn "
                          "đặt.",
                },
                'example': {
                    'en': "The Phone allowance component is added to net pay, so the system puts "
                          "it in Earnings. Your finance team wants all allowances listed "
                          "together, so you type Allowances in the box and press Save. Payslips "
                          "worked out from then on list Phone allowance under Allowances. Its "
                          "amount, 500,000 ₫, does not change.",
                    'vi': "Thành phần Phụ cấp điện thoại được cộng vào lương thực nhận, nên hệ "
                          "thống xếp nó vào nhóm Thu nhập (Earnings). Bộ phận tài chính muốn mọi "
                          "khoản phụ cấp nằm chung một chỗ, nên bạn gõ Phụ cấp vào ô và bấm Lưu. "
                          "Các phiếu lương tính từ lúc đó xếp Phụ cấp điện thoại dưới nhóm Phụ "
                          "cấp. Số tiền của nó, 500.000 ₫, không đổi.",
                },
                'example_short': {
                    'en': "Allowances, a group you type to keep all allowances together.",
                    'vi': "Phụ cấp, một nhóm bạn tự gõ để gom mọi khoản phụ cấp lại với nhau.",
                },
                'note_kind': 'know',
                'note': {
                    'en': "The group only changes how lines are sorted and headed. It never "
                          "changes an amount, and it does not decide what counts as gross or net "
                          "pay: the Pay role does that. Payslips already worked out keep the old "
                          "group until you recompute the pay run, which means working its pay out "
                          "again.",
                    'vi': "Nhóm chỉ đổi cách các dòng được sắp xếp và đặt tiêu đề. Nó không bao "
                          "giờ đổi số tiền, và không quyết định khoản nào tính vào tổng thu nhập "
                          "hay lương thực nhận: việc đó do Vai trò trong lương quyết định. Các "
                          "phiếu lương đã tính giữ nhóm cũ cho tới khi bạn tính lại đợt lương, "
                          "tức là tính lương lại từ đầu.",
                },
            },
            # ---------------------------------------------- Pay role
            {
                'key': 'pay_role', 'field': 'net_role',
                'column': {'en': "Pay role", 'vi': "Vai trò trong lương"},
                'source_field': 'net_role_source',
                'filled_by': {
                    'en': 'The pay formulas suggest what each item does to take-home pay. You can choose a different role yourself. Your choice stays when the formulas are checked again. Money, whole numbers and decimal numbers can carry a role that adds to pay or takes money off. For example, hours can help calculate overtime, but the hours themselves are information.',
                    'vi': 'Các công thức lương gợi ý cách tính từng khoản vào tiền thực nhận. Bạn có thể tự chọn vai trò khác. Hệ thống giữ lựa chọn của bạn khi kiểm tra lại các công thức. Số tiền, số nguyên và số thập phân đều có thể mang vai trò cộng vào hoặc trừ khỏi lương. Ví dụ, số giờ dùng để tính tiền tăng ca, còn bản thân số giờ chỉ là thông tin.',
                },
                'used_by': [
                    {'label': {'en': 'When the run calculates a payslip, it copies the item’s role onto the new line so the line can be counted in the right total.',
                               'vi': 'Khi tính phiếu lương, hệ thống ghi vai trò của khoản lương lên dòng mới để cộng dòng đó vào đúng tổng.'},
                     'ref': 'pb_hr_payroll_formula/models/hr_payslip_formula.py:'
                            '_create_payslip_lines_from_formulas',
                     'via': _LINE_ROLE},
                    {'label': {'en': 'Payslips prepared from a pay data file also keep the role on each line they create.',
                               'vi': 'Phiếu lương lập từ tệp dữ liệu lương cũng ghi vai trò của khoản lương trên từng dòng được tạo.'},
                     'ref': 'pb_hr_payroll_formula/models/payroll_import_batch.py:'
                            '_compute_and_create_payslip_lines',
                     'via': _LINE_ROLE},
                    {'label': {'en': 'The Runs board uses the role to put each line into the appropriate total, such as deductions or take-home pay.',
                               'vi': 'Bảng Các đợt lương dùng vai trò để xếp từng dòng vào đúng tổng, chẳng hạn như tổng khấu trừ hoặc tiền thực lĩnh.'},
                     'ref': 'pb_payruns/models/hr_payslip_run.py:_pb_bucket_sql',
                     'via': _LINE_ROLE},
                    {'label': {'en': 'The check on the Runs board uses each payslip’s earnings, deductions and take-home pay to find figures that need a closer look.',
                               'vi': 'Bảng Các đợt lương đối chiếu thu nhập, khấu trừ và tiền thực lĩnh của từng phiếu để tìm số liệu cần kiểm tra.'},
                     'ref': 'pb_payruns/models/hr_payslip_run.py:_pb_slip_totals',
                     'via': _LINE_ROLE},
                    {'label': {'en': 'Home shows the totals already saved on each run. Those totals depend on how the payslip lines were counted.',
                               'vi': 'Trang chủ hiển thị các tổng đã lưu trên từng đợt lương. Những tổng này phụ thuộc vào cách các dòng phiếu lương được tính.'},
                     'ref': 'pb_dashboard/models/home_data.py:_home_money',
                     'via': 'hr.payslip.run.pb_total_net'},
                    {'label': {'en': 'The payslip uses the role to tell an earning from a deduction or a take-home amount.',
                               'vi': 'Phiếu lương dùng vai trò để phân biệt khoản thu nhập, khoản khấu trừ và tiền thực lĩnh.'},
                     'ref': 'om_hr_payroll/models/pay_bands.py:pb_pay_band',
                     'via': _LINE_ROLE},
                    {'label': {'en': 'The statement an employee receives uses the role when it groups the lines and identifies take-home pay.',
                               'vi': 'Bảng kê nhân viên nhận được dùng vai trò để nhóm các dòng và xác định tiền thực lĩnh.'},
                     'ref': 'pb_payslip/models/hr_payslip.py:_pb_build_statement',
                     'via': _LINE_ROLE},
                    {'label': {'en': 'The bank file looks for the line marked as take-home pay to find the amount for that employee.',
                               'vi': 'Tệp ngân hàng lấy số tiền của từng nhân viên từ dòng được đánh dấu là tiền thực lĩnh.'},
                     'ref': 'pb_pay_delivery/models/bank_export_wizard.py:_slip_net',
                     'via': 'hr.payslip.line.pb_net_line'},
                    {'label': {'en': 'The Payslips checks use the roles on the lines when deciding which payslips need review.',
                               'vi': 'Mục Phiếu lương dùng vai trò trên từng dòng để xác định phiếu nào cần xem lại.'},
                     'ref': 'pb_payslip_review/models/review_flags.py:pb_review_flags',
                     'via': _LINE_ROLE},
                    {'label': {'en': 'Analytics Explorer uses the role to group amounts into the figures it reports.',
                               'vi': 'Mục Khám phá dữ liệu dùng vai trò để xếp các khoản tiền vào đúng nhóm số liệu trong báo cáo.'},
                     'ref': 'pb_explorer/models/pb_fact_builder.py:_PAY_ROLE_TO_TYPE',
                     'via': _LINE_ROLE},
                    {'label': {'en': 'When someone leaves, the final settlement uses the roles to identify deductions and take-home pay.',
                               'vi': 'Khi nhân viên nghỉ việc, bảng quyết toán dùng các vai trò để xác định khoản khấu trừ và tiền thực lĩnh.'},
                     'ref': 'pb_hr_fullandfinal/models/full_and_final.py:'
                            '_build_component_summary'},
                    {'label': {'en': 'Decision Room checks how each pay item counts towards take-home pay when working out a plan’s cost.',
                               'vi': 'Khi tính chi phí cho một phương án, Phòng quyết định kiểm tra từng khoản lương được tính vào tiền thực lĩnh như thế nào.'},
                     'ref': 'pb_decision_room/models/pb_decision_exact.py:_classified'},
                    {'label': {'en': 'When a month is split into periods of work, the calculation reads how each pay item is counted.',
                               'vi': 'Khi một tháng được chia thành các giai đoạn làm việc, hệ thống đọc cách tính của từng khoản lương.'},
                     'ref': 'pb_workseg/models/pb_work_segment.py:_roles_for'},
                    {'label': {'en': 'Journey shows how the selected pay setup classifies an item so you can check its place in the pay calculation.',
                               'vi': 'Mục Hành trình cho biết cách thiết lập lương đang chọn phân loại một khoản để bạn kiểm tra khoản đó được tính thế nào.'},
                     'ref': 'pb_source_atlas/models/pb_source_atlas.py:_atlas_components'},
                ],
                'if_changed': {
                    'en': 'The next time the pay is calculated, each new payslip line records the role you chose. A payslip that has already been calculated keeps the role saved on its line until the slip is calculated again.',
                    'vi': 'Lần tính lương tiếp theo, mỗi dòng mới trên phiếu sẽ ghi vai trò bạn đã chọn. Phiếu đã tính vẫn giữ vai trò đã lưu trên từng dòng cho đến khi được tính lại.',
                },
                'anchor': 'tr-table',
                # PLAINWORDS P2a — plain help (tone B).
                'choices_when': {
                    'earning': {
                        'en': "Money the person earns, such as the wage, an allowance or overtime "
                              "pay. It is part of gross pay, and it makes take-home pay bigger.",
                        'vi': "Tiền người đó làm ra, như lương, phụ cấp hay tiền tăng ca. Nó là "
                              "một phần của tổng thu nhập, và làm tiền thực nhận lớn hơn.",
                    },
                    'deduction': {
                        'en': "Money taken off the person's pay before they receive it, such as "
                              "their own share of insurance, income tax or a loan repayment.",
                        'vi': "Tiền bị trừ khỏi lương của người đó trước khi họ nhận, như phần "
                              "bảo hiểm của chính họ, thuế thu nhập hay tiền trả nợ vay.",
                    },
                    'net': {
                        'en': "The take-home pay itself: what is left after everything is taken "
                              "off. A scheme has one component like this, and the bank file pays "
                              "this amount.",
                        'vi': "Chính là tiền thực nhận: phần còn lại sau khi đã trừ mọi khoản. "
                              "Một chương trình lương có một thành phần như vậy, và tệp ngân hàng "
                              "chi trả đúng số tiền này.",
                    },
                    'employer_cost': {
                        'en': "Money the company pays on top of the pay, such as the company's "
                              "share of insurance. It is never paid to the person, and never "
                              "taken from them.",
                        'vi': "Tiền công ty trả thêm ngoài lương, như phần bảo hiểm công ty đóng. "
                              "Khoản này không bao giờ trả cho người lao động, và cũng không bao "
                              "giờ trừ vào lương của họ.",
                    },
                    'info': {
                        'en': "Not money that is paid or taken. It is there to read, such as "
                              "hours, days, rates, codes or dates, and no money total counts it.",
                        'vi': "Không phải tiền được trả hay bị trừ. Nó chỉ để đọc, như số giờ, số "
                              "ngày, tỷ lệ, mã hay ngày tháng, và không tổng tiền nào tính nó.",
                    },
                    'mixed': {
                        'en': "The formulas both add it and take it off, so it has no single "
                              "place, and the money totals leave it out. It usually needs "
                              "splitting into two components: one added, one taken off.",
                        'vi': "Các công thức vừa cộng vừa trừ nó, nên nó không có một chỗ rõ "
                              "ràng, và các tổng tiền bỏ nó ra. Thường cần tách nó thành hai "
                              "thành phần: một khoản cộng, một khoản trừ.",
                    },
                },
                'plain': {
                    'en': "This tells every total in Payobook what this component does to a "
                          "person's pay. A component is one line of pay, such as the wage, an "
                          "allowance or the tax.\n\nNet pay is the money a person takes home. "
                          "Each component either adds to it, is taken off it, is the net pay "
                          "itself, is a cost the company pays on top, or is just information. The "
                          "pay run's Gross, Deductions (money taken off pay) and Net totals, the "
                          "payslip people receive and the reports all read this choice.\n\nThe "
                          "system works it out from the formulas of the scheme, which is the set "
                          "of pay rules for one group of staff. If you choose a role yourself, "
                          "the system keeps your choice and does not work it out again. Only "
                          "money, or a plain number, can be added to or taken off net pay. Hours, "
                          "days, percentages and text can only be Information only.",
                    'vi': "Ô này cho mọi tổng số trong Payobook biết thành phần này tác động thế "
                          "nào đến lương của một người. Một thành phần là một dòng lương, như "
                          "lương cơ bản, một khoản phụ cấp hay thuế.\n\nLương thực nhận là số "
                          "tiền một người mang về. Mỗi thành phần hoặc cộng vào số đó, hoặc bị "
                          "trừ khỏi số đó, hoặc chính là số thực nhận, hoặc là chi phí công ty "
                          "trả thêm, hoặc chỉ là thông tin. Các tổng Tổng thu nhập, Khấu trừ và "
                          "Thực nhận của đợt lương, phiếu lương người lao động nhận và các báo "
                          "cáo đều đọc lựa chọn này.\n\nHệ thống tự suy ra nó từ các công thức "
                          "của chương trình lương, tức bộ quy tắc lương cho một nhóm nhân viên. "
                          "Nếu bạn tự chọn vai trò, hệ thống giữ lựa chọn của bạn và không suy ra "
                          "lại nữa. Chỉ tiền, hoặc một con số thông thường, mới được cộng vào hay "
                          "trừ khỏi lương thực nhận. Giờ, ngày, phần trăm và chữ chỉ có thể là "
                          "Chỉ để tham khảo.",
                },
                'example': {
                    'en': "An's payslip has four components. Base salary, 15,000,000 ₫, is Added "
                          "to net pay. Insurance, 1,575,000 ₫, is Taken off net pay. Company "
                          "insurance, 3,225,000 ₫, is Employer cost. Take-home pay, 13,425,000 ₫, "
                          "is Net pay itself. The company insurance is not taken from An, so "
                          "15,000,000 − 1,575,000 = 13,425,000 ₫.",
                    'vi': "Phiếu lương của An có bốn thành phần. Lương cơ bản, 15.000.000 ₫, là "
                          "Cộng vào thực nhận. Bảo hiểm, 1.575.000 ₫, là Trừ khỏi thực nhận. Bảo "
                          "hiểm công ty đóng, 3.225.000 ₫, là Chi phí doanh nghiệp. Tiền thực "
                          "nhận, 13.425.000 ₫, là Chính là thực nhận. Bảo hiểm công ty đóng không "
                          "bị trừ vào lương của An, nên 15.000.000 − 1.575.000 = 13.425.000 ₫.",
                },
                'example_short': {
                    'en': "Taken off net pay, for the person's own share of insurance.",
                    'vi': "Trừ khỏi thực nhận, cho phần bảo hiểm của chính người lao động.",
                },
                'note_kind': 'mistake',
                'note': {
                    'en': "Setting a company cost, such as the company's share of insurance, to "
                          "Taken off net pay. The totals then say that money came out of staff "
                          "pay, and the pay run warns that its figures do not add up. Choose "
                          "Employer cost and save. Then recompute the pay run, which means "
                          "working its pay out again, so the payslips use the new role.",
                    'vi': "Đặt một khoản chi phí của công ty, như phần bảo hiểm công ty đóng, "
                          "thành Trừ khỏi thực nhận. Khi đó các tổng sẽ coi khoản tiền ấy bị trừ "
                          "vào lương nhân viên, và đợt lương sẽ cảnh báo số liệu không khớp. Hãy "
                          "chọn Chi phí doanh nghiệp rồi lưu. Sau đó tính lại đợt lương, để các "
                          "phiếu lương dùng vai trò mới.",
                },
            },
            # ---------------------------------------------- Included in another total
            {
                'key': 'rollup', 'field': 'net_role_detail',
                'column': {'en': "Included in another total",
                           'vi': "Đã tính trong một tổng khác"},
                'source_field': 'net_role_source',
                'filled_by': {
                    'en': 'The formulas can show that one pay item already sits inside a larger total. For example, Total allowances may already include the meal allowance. If you set the tick yourself, checking the formulas again keeps your choice.',
                    'vi': 'Từ công thức, hệ thống có thể nhận ra một khoản đã nằm trong một tổng lớn hơn. Chẳng hạn, Tổng phụ cấp có thể đã gồm tiền ăn trưa. Nếu bạn tự chỉnh dấu chọn, hệ thống sẽ giữ lựa chọn đó khi kiểm tra lại công thức.',
                },
                'used_by': [
                    {'label': {'en': 'Each new payslip line records whether its amount is already included in another line.',
                               'vi': 'Mỗi dòng mới trên phiếu lương ghi nhận số tiền của nó đã nằm trong dòng khác hay chưa.'},
                     'ref': 'pb_hr_payroll_formula/models/hr_payslip_formula.py:'
                            '_create_payslip_lines_from_formulas',
                     'via': _LINE_DETAIL},
                    {'label': {'en': 'The run checks this mark before adding a payslip line into a total, so an allowance inside a larger amount can be counted once.',
                               'vi': 'Đợt lương kiểm tra dấu này trước khi cộng một dòng vào tổng để khoản phụ cấp đã gộp trong một khoản lớn hơn chỉ được tính một lần.'},
                     'ref': 'pb_payruns/models/hr_payslip_run.py:_pb_slip_totals',
                     'via': _LINE_DETAIL},
                    {'label': {'en': 'When adding payslip amounts, the system checks whether another line already includes this amount.',
                               'vi': 'Khi cộng các khoản trên phiếu lương, hệ thống kiểm tra xem số tiền này đã nằm trong một dòng khác hay chưa.'},
                     'ref': 'om_hr_payroll/models/pay_bands.py:pb_counts_in_totals',
                     'via': _LINE_DETAIL},
                    {'label': {'en': 'The employee’s statement uses the mark to distinguish the parts of an amount from the total that includes them.',
                               'vi': 'Bảng kê của nhân viên dùng dấu này để phân biệt các khoản thành phần với tổng đã bao gồm những khoản đó.'},
                     'ref': 'pb_payslip/models/hr_payslip.py:_pb_build_statement',
                     'via': _LINE_DETAIL},
                    {'label': {'en': 'Decision Room checks whether an amount is already part of another item when it groups the costs of a plan.',
                               'vi': 'Khi nhóm chi phí của một phương án, Phòng quyết định kiểm tra xem số tiền đã được tính trong khoản khác hay chưa.'},
                     'ref': 'pb_decision_room/models/pb_decision_exact.py:_classified'},
                    {'label': {'en': 'When the system adds up the employer’s cost for a period of work, it skips earnings and employer costs marked as already included.',
                               'vi': 'Khi cộng chi phí của công ty cho một giai đoạn làm việc, hệ thống bỏ qua các khoản thu nhập và chi phí đã được đánh dấu là nằm trong khoản khác.'},
                     'ref': 'pb_workseg/models/pb_work_segment.py:_employer_cost',
                     'via': _LINE_DETAIL},
                ],
                'if_changed': {
                    'en': 'Suppose the payslip lists two allowances and a total for both. Mark the two allowances as included in another total so the run can count the combined amount once. A line for take-home pay is always kept when the run adds up take-home pay. Calculate the slips again if an existing run needs the new setting.',
                    'vi': 'Giả sử phiếu lương có hai khoản phụ cấp và một dòng tổng của cả hai. Bạn đánh dấu hai khoản là đã nằm trong một tổng khác để đợt lương chỉ cộng số tiền chung một lần. Khi cộng tiền thực nhận, hệ thống luôn giữ dòng tiền thực nhận. Nếu đợt lương hiện có cần dùng thiết lập mới, hãy tính lại các phiếu.',
                },
                'anchor': 'tr-table',
                # PLAINWORDS P2a — plain help (tone B).
                'plain': {
                    'en': "Some payslips show a few lines and then a line with their total. For "
                          "example: a lunch allowance, a phone allowance, and then Total "
                          "allowances. If the system added up all three lines, the same money "
                          "would be counted twice.\n\nA tick here means: this amount is already "
                          "inside another total, so leave it out when adding up. The pay run's "
                          "totals and the Gross, Deductions (money taken off pay) and Net on each "
                          "payslip then count the total line only. The ticked line still shows on "
                          "the payslip, so people can see the detail.\n\nThe system ticks it for "
                          "you, from the formulas. You can tick or untick it yourself, and "
                          "Re-classify from the formulas keeps your choice.",
                    'vi': "Một số phiếu lương có vài dòng rồi thêm một dòng tổng của chúng. Ví "
                          "dụ: phụ cấp ăn trưa, phụ cấp điện thoại, rồi Tổng phụ cấp. Nếu hệ "
                          "thống cộng cả ba dòng, cùng một khoản tiền sẽ bị tính hai lần.\n\nĐánh "
                          "dấu ở đây nghĩa là: số tiền này đã nằm trong một tổng khác, nên đừng "
                          "cộng nó khi tính tổng. Khi đó các tổng của đợt lương và Tổng thu nhập, "
                          "Khấu trừ, Thực nhận trên mỗi phiếu lương chỉ tính dòng tổng. Dòng được "
                          "đánh dấu vẫn hiện trên phiếu lương, để mọi người xem được chi "
                          "tiết.\n\nHệ thống tự đánh dấu cho bạn, dựa theo các công thức. Bạn có "
                          "thể tự đánh dấu hoặc bỏ dấu, và Phân loại lại từ các công thức sẽ giữ "
                          "lựa chọn của bạn.",
                },
                'example': {
                    'en': "Lunch allowance is 1,000,000 ₫ and phone allowance is 500,000 ₫. A "
                          "third line, Total allowances, adds them up to 1,500,000 ₫. Tick "
                          "Included in another total for Lunch allowance and Phone allowance. "
                          "Gross pay then counts the 1,500,000 ₫ once, not 3,000,000 ₫.",
                    'vi': "Phụ cấp ăn trưa là 1.000.000 ₫ và phụ cấp điện thoại là 500.000 ₫. "
                          "Dòng thứ ba, Tổng phụ cấp, cộng chúng lại thành 1.500.000 ₫. Hãy đánh "
                          "dấu Đã tính trong một tổng khác cho Phụ cấp ăn trưa và Phụ cấp điện "
                          "thoại. Khi đó tổng thu nhập tính 1.500.000 ₫ một lần, chứ không phải "
                          "3.000.000 ₫.",
                },
                'example_short': {
                    'en': "Ticked for Lunch allowance, because Total allowances already includes "
                          "it.",
                    'vi': "Đánh dấu cho Phụ cấp ăn trưa, vì Tổng phụ cấp đã bao gồm nó.",
                },
                'note_kind': 'mistake',
                'note': {
                    'en': "Unticking a line that really is inside another total. The same money "
                          "is then counted twice, gross pay looks too high, and the pay run warns "
                          "that its figures do not add up. Saving alone does not change payslips "
                          "already made: recompute the pay run afterwards, which means working "
                          "its pay out again.",
                    'vi': "Bỏ dấu một dòng thực sự đã nằm trong một tổng khác. Khi đó cùng một "
                          "khoản tiền bị tính hai lần, tổng thu nhập trông quá cao, và đợt lương "
                          "cảnh báo số liệu không khớp. Chỉ lưu thôi thì không đổi các phiếu "
                          "lương đã tạo: sau đó hãy tính lại đợt lương.",
                },
            },
            # ---------------------------------------------- Run signal
            {
                'key': 'run_signal', 'field': 'payroll_signal',
                'column': {'en': "Run signal", 'vi': "Tín hiệu cho đợt lương"},
                'filled_by': {
                    'en': 'Look for the item that tells payroll whether a person still works here, or the item that holds their actual hours. The name and sample values help suggest which item to use. Leave this blank for ordinary earnings such as a meal allowance.',
                    'vi': 'Bạn tìm mục cho biết nhân viên còn làm việc hay không hoặc mục ghi số giờ thực tế của họ. Tên và các giá trị mẫu giúp hệ thống gợi ý mục phù hợp. Với khoản thu nhập thông thường như phụ cấp ăn trưa, hãy để trống ô này.',
                },
                'used_by': [
                    {'label': {'en': 'When you choose employment statuses for a pay run, the run reads the status supplied for each person.',
                               'vi': 'Khi bạn chọn trạng thái làm việc cho một đợt lương, hệ thống lấy trạng thái được cung cấp cho từng người.'},
                     'ref': 'pb_payrun_wizard/models/pb_payrun_wizard.py:_employee_signals',
                     'via': 'hr.formula.config.employee_signal_map'},
                    {'label': {'en': 'The pay setup looks for the item you chose to supply a particular detail, such as employment status.',
                               'vi': 'Thiết lập lương tìm khoản bạn đã chọn để cung cấp một thông tin cụ thể, chẳng hạn như trạng thái làm việc.'},
                     'ref': 'pb_hr_payroll_formula/models/formula_config.py:'
                            '_signal_component'},
                    {'label': {'en': 'When the system chooses which contract amounts to adjust for part of a month, it skips items that supply details such as hours or employment status.',
                               'vi': 'Khi hệ thống tự chọn các khoản theo hợp đồng cần điều chỉnh cho một phần tháng, những mục cung cấp thông tin như số giờ hoặc trạng thái làm việc sẽ được bỏ qua.'},
                     'ref': 'pb_workseg/models/pb_work_segment.py:_prorated_codes'},
                ],
                'if_changed': {
                    'en': 'When payroll next decides who should have a slip, it can use the item you have chosen. Check the people included in the next run, especially anyone who left during the month.',
                    'vi': 'Lần sau khi xác định ai cần có phiếu lương, hệ thống có thể dùng mục bạn đã chọn. Hãy kiểm tra danh sách người trong đợt tới, nhất là những người nghỉ việc trong tháng.',
                },
                'anchor': 'tr-table',
                # PLAINWORDS P2a — plain help (tone B).
                'choices_when': {
                    'employment_status': {
                        'en': "This component says whether the person still works for you, for "
                              "example Active or Resigned. Run payroll uses it to decide who gets "
                              "a payslip.",
                        'vi': "Thành phần này cho biết người đó còn làm việc cho bạn hay không, "
                              "ví dụ Active hoặc Resigned. Chạy lương dùng nó để quyết định ai "
                              "nhận phiếu lương.",
                    },
                    'worked_hours': {
                        'en': "This component holds the hours each person really worked this "
                              "month, and the pay run reads it as that.",
                        'vi': "Thành phần này chứa số giờ mỗi người thực sự đã làm trong tháng, "
                              "và đợt lương đọc nó đúng như vậy.",
                    },
                },
                'plain': {
                    'en': "Most components are about money. A component is one line of pay, such "
                          "as the wage or the tax. A few components say something about the "
                          "person instead, and the pay run has to act on them. This column marks "
                          "those few. Leave it empty (—) for every ordinary pay "
                          "component.\n\nThere are two signals. Whether the person is still "
                          "employed: on Run payroll, the Include row then lists each status found "
                          "in your pay data, with how many people have it. People who have left "
                          "are left out by default. Hours actually worked: the pay run reads this "
                          "component as the hours each person really worked.\n\nThe system "
                          "suggests a signal when the pay rules are first set up, from the "
                          "component's name and its values. You confirm or change it here.",
                    'vi': "Phần lớn thành phần là về tiền. Một thành phần là một dòng lương, như "
                          "lương cơ bản hay thuế. Một vài thành phần lại nói điều gì đó về con "
                          "người, và đợt lương phải hành động theo chúng. Cột này đánh dấu những "
                          "thành phần đó. Hãy để trống (—) với mọi thành phần lương bình "
                          "thường.\n\nCó hai tín hiệu. Người đó còn đang làm việc hay không: ở "
                          "màn hình Chạy lương, hàng Include sẽ liệt kê từng trạng thái có trong "
                          "dữ liệu lương của bạn, kèm số người có trạng thái đó. Người đã nghỉ "
                          "việc mặc định bị bỏ ra. Số giờ thực tế đã làm: đợt lương đọc thành "
                          "phần này là số giờ mỗi người thực sự đã làm.\n\nHệ thống gợi ý tín "
                          "hiệu khi các quy tắc lương được thiết lập lần đầu, dựa trên tên và giá "
                          "trị của thành phần. Bạn xác nhận hoặc đổi nó ở đây.",
                },
                'example': {
                    'en': "Your monthly spreadsheet has a Status column: Active for 46 people and "
                          "Resigned for 4. You set Run signal to Whether the person is still "
                          "employed for that component. When you run payroll for December, "
                          "Include shows Active 46 and Resigned 4, with Resigned not picked. The "
                          "pay run makes 46 payslips. If you still owe a leaver money, pick "
                          "Resigned too.",
                    'vi': "Bảng tính hằng tháng của bạn có cột Trạng thái: Active cho 46 người và "
                          "Resigned cho 4 người. Bạn đặt Tín hiệu cho đợt lương của thành phần đó "
                          "là Người đó còn đang làm việc hay không. Khi chạy lương tháng 12, hàng "
                          "Include hiện Active 46 và Resigned 4, trong đó Resigned không được "
                          "chọn. Đợt lương tạo 46 phiếu lương. Nếu bạn vẫn còn nợ tiền một người "
                          "đã nghỉ, hãy chọn thêm Resigned.",
                },
                'example_short': {
                    'en': "Whether the person is still employed, for your Status column.",
                    'vi': "Người đó còn đang làm việc hay không, cho cột Trạng thái của bạn.",
                },
                'note_kind': 'mistake',
                'note': {
                    'en': "Leaving the status component without its signal. The pay run then "
                          "cannot tell who has left, and it pays everyone with a running "
                          "contract, leavers included. After you change a signal, check how many "
                          "people the next pay run covers.",
                    'vi': "Để thành phần trạng thái không có tín hiệu. Khi đó đợt lương không "
                          "biết ai đã nghỉ việc, và trả lương cho mọi người có hợp đồng đang "
                          "chạy, kể cả người đã nghỉ. Sau khi đổi tín hiệu, hãy kiểm tra đợt "
                          "lương tiếp theo có bao nhiêu người.",
                },
            },
            # ---------------------------------------------- Value type
            {
                'key': 'value_kind', 'field': 'value_kind',
                'column': {'en': "Value type", 'vi': "Loại giá trị"},
                'source_field': 'value_kind_source',
                'filled_by': {
                    'en': 'The pay setup looks at sample values, spreadsheet formats and formulas to work out what each item holds. If an employee number has leading zeros, for example, check that its type keeps the whole code. A type you set yourself stays when the setup checks again.',
                    'vi': 'Hệ thống xem giá trị mẫu, định dạng trong bảng tính và công thức để nhận biết kiểu dữ liệu của từng mục. Chẳng hạn, nếu mã nhân viên có số không ở đầu, bạn kiểm tra kiểu dữ liệu có giữ đủ mã hay không. Kiểu bạn tự chọn được giữ nguyên khi hệ thống kiểm tra lại.',
                },
                'used_by': [
                    {'label': {'en': 'When a payslip is calculated, the type helps decide whether this item can appear as a numbered amount.',
                               'vi': 'Khi tính phiếu lương, loại giá trị giúp xác định mục này có thể xuất hiện dưới dạng một khoản bằng số hay không.'},
                     'ref': 'pb_hr_payroll_formula/models/hr_payslip_formula.py:'
                            '_create_payslip_lines_from_formulas'},
                    {'label': {'en': 'The import uses the type to read each spreadsheet cell. An account number marked as a code keeps its zeros at the beginning.',
                               'vi': 'Khi nhập bảng tính, hệ thống đọc từng ô theo loại giá trị. Số tài khoản được đánh dấu là mã sẽ giữ các số 0 ở đầu.'},
                     'ref': 'pb_hr_payroll_formula/models/payroll_import_batch.py:'
                            'normalize_input_value'},
                    {'label': {'en': 'When a pay data file is turned into payslips, text items are skipped when creating lines for amounts.',
                               'vi': 'Khi lập phiếu lương từ tệp dữ liệu lương, hệ thống bỏ qua các mục văn bản lúc tạo các dòng số tiền.'},
                     'ref': 'pb_hr_payroll_formula/models/payroll_import_batch.py:'
                            '_compute_and_create_payslip_lines'},
                    {'label': {'en': 'A connected system can send digits as text. The type you choose helps determine whether those digits stay as a code or become a number.',
                               'vi': 'Hệ thống kết nối có thể gửi chữ số dưới dạng văn bản. Loại bạn chọn giúp xác định dãy chữ số đó được giữ làm mã hay chuyển thành số.'},
                     'ref': 'pb_hr_payroll_formula/models/integration_field_mapping.py:'
                            'transform_value'},
                    {'label': {'en': 'The contract panel reads the type when it shows the value beside the pay item.',
                               'vi': 'Khung hợp đồng đọc loại giá trị khi hiển thị giá trị bên cạnh khoản lương.'},
                     'ref': 'pb_contracts/models/pb_contract_360.py:_cd_comp_row'},
                    {'label': {'en': 'Decision Room reads the type and the item’s part in net pay when it works out the cost of a plan.',
                               'vi': 'Khi tính chi phí của một phương án, Phòng quyết định đọc loại giá trị và vai trò của khoản đó trong tiền thực lĩnh.'},
                     'ref': 'pb_decision_room/models/pb_decision_exact.py:_classified'},
                    {'label': {'en': 'Mapping uses the type to display the value. A date and an employee code can then be shown in the right format.',
                               'vi': 'Mục Ánh xạ dùng loại giá trị để hiển thị dữ liệu. Nhờ vậy, ngày và mã nhân viên có thể hiện đúng định dạng.'},
                     'ref': 'pb_source_atlas/models/pb_source_atlas.py:_atlas_components'},
                ],
                'if_changed': {
                    'en': 'Choose the type that describes the value. A code such as 0017 needs to keep its first two zeros. A whole number or decimal can be used as an amount when its pay role calls for that. Hours, days and percentages can feed formulas, but cannot themselves be classed as money added to or taken off pay.',
                    'vi': 'Bạn chọn kiểu phù hợp với giá trị. Chẳng hạn, mã 0017 cần giữ hai số không ở đầu. Số nguyên hoặc số thập phân có thể dùng như một khoản tiền nếu có vai trò tính lương phù hợp. Giờ, ngày và phần trăm có thể dùng trong công thức nhưng không thể tự mang vai trò là khoản tiền cộng vào hay trừ khỏi lương.',
                },
                'anchor': 'tr-table',
                # PLAINWORDS P2a — plain help (tone B).
                'choices_when': {
                    'money': {
                        'en': "An amount of money, such as a wage or an allowance. It can be "
                              "added to or taken off net pay.",
                        'vi': "Một số tiền, như lương hay phụ cấp. Nó có thể được cộng vào hoặc "
                              "trừ khỏi lương thực nhận.",
                    },
                    'decimal': {
                        'en': "A plain number that may have decimals, such as 1.5. It can still "
                              "be used as money.",
                        'vi': "Một con số thông thường có thể có phần thập phân, như 1,5. Nó vẫn "
                              "có thể được dùng như tiền.",
                    },
                    'integer': {
                        'en': "A whole number, such as a number of children. It is always rounded "
                              "to a whole number, and it can still be used as money.",
                        'vi': "Một số nguyên, như số con. Nó luôn được làm tròn thành số nguyên, "
                              "và vẫn có thể được dùng như tiền.",
                    },
                    'quantity': {
                        'en': "Hours or days, such as 8 overtime hours. It cannot be added to net "
                              "pay by itself: a formula multiplies it by an amount to make pay. "
                              "Its pay role can only be Information only.",
                        'vi': "Số giờ hoặc số ngày, như 8 giờ tăng ca. Bản thân nó không được "
                              "cộng vào lương thực nhận: một công thức nhân nó với một số tiền để "
                              "ra tiền lương. Vai trò trong lương của nó chỉ có thể là Chỉ để "
                              "tham khảo.",
                    },
                    'rate': {
                        'en': "A percentage or rate, such as 8% for insurance. Its pay role can "
                              "only be Information only.",
                        'vi': "Một phần trăm hay tỷ lệ, như 8% cho bảo hiểm. Vai trò trong lương "
                              "của nó chỉ có thể là Chỉ để tham khảo.",
                    },
                    'identifier': {
                        'en': "A code that names something, such as a bank account number or an "
                              "insurance book number. It is kept exactly as written and never "
                              "turned into a number.",
                        'vi': "Một mã để nhận biết, như số tài khoản ngân hàng hay số sổ bảo "
                              "hiểm. Nó được giữ đúng như khi viết và không bao giờ bị đổi thành "
                              "con số.",
                    },
                    'text': {
                        'en': "Words, kept exactly as they arrive, such as a work location that a "
                              "formula checks.",
                        'vi': "Chữ, được giữ đúng như khi đến, như một nơi làm việc mà công thức "
                              "đem ra kiểm tra.",
                    },
                    'date': {
                        'en': "A date, such as the day a person started. It is kept as a date, "
                              "not as a number.",
                        'vi': "Một ngày, như ngày một người bắt đầu làm việc. Nó được giữ là "
                              "ngày, không phải con số.",
                    },
                    'boolean': {
                        'en': "A yes or no answer, such as whether the person has a company car.",
                        'vi': "Một câu trả lời có hoặc không, như người đó có xe của công ty hay "
                              "không.",
                    },
                },
                'plain': {
                    'en': "This tells the system what kind of value a component holds, so it "
                          "reads the value the right way. A component is one line of pay, such as "
                          "the wage, the overtime hours or the tax.\n\nSome values are numbers, "
                          "such as money, hours or a percentage. Others are not numbers at all, "
                          "such as a bank account number, a place name or a date. The system "
                          "calculates with numbers. It keeps everything else exactly as it "
                          "arrived, and never turns it into a number.\n\nThe type decides two "
                          "more things. Only a number can become a line on a payslip. And only "
                          "money, or a plain number, can be added to or taken off net pay, the "
                          "money a person takes home.\n\nThe system works the type out by itself, "
                          "from the values and the formulas. A type you choose yourself is never "
                          "changed by the system.",
                    'vi': "Ô này cho hệ thống biết một thành phần chứa loại giá trị gì, để hệ "
                          "thống đọc giá trị cho đúng. Một thành phần là một dòng lương, như "
                          "lương cơ bản, số giờ tăng ca hay thuế.\n\nMột số giá trị là con số, "
                          "như tiền, số giờ hay phần trăm. Những giá trị khác hoàn toàn không "
                          "phải con số, như số tài khoản ngân hàng, tên một địa điểm hay một "
                          "ngày. Hệ thống tính toán với con số. Mọi thứ khác được giữ đúng như "
                          "khi đến, và không bao giờ bị đổi thành con số.\n\nLoại giá trị còn "
                          "quyết định hai điều nữa. Chỉ con số mới trở thành một dòng trên phiếu "
                          "lương. Và chỉ tiền, hoặc một con số thông thường, mới được cộng vào "
                          "hay trừ khỏi lương thực nhận, tức số tiền một người mang về.\n\nHệ "
                          "thống tự suy ra loại giá trị, từ các giá trị và các công thức. Loại "
                          "bạn tự chọn sẽ không bao giờ bị hệ thống đổi.",
                },
                'example': {
                    'en': "Lan's bank account number is 0071000123456. As an amount of money, it "
                          "would read as about 71 billion đồng, and could end up in money totals. "
                          "With the type set to a reference code (ID or code), it is kept exactly "
                          "as written, and no total counts it.",
                    'vi': "Số tài khoản ngân hàng của Lan là 0071000123456. Nếu là một số tiền, "
                          "nó sẽ bị đọc thành khoảng 71 tỷ đồng, và có thể lọt vào các tổng tiền. "
                          "Khi loại giá trị là mã tham chiếu (Mã định danh), nó được giữ đúng như "
                          "khi viết, và không tổng nào tính nó.",
                },
                'example_short': {
                    'en': "Quantity (hours, days), for a column of overtime hours.",
                    'vi': "Số lượng (giờ, ngày), cho một cột số giờ tăng ca.",
                },
                'note_kind': 'mistake',
                'note': {
                    'en': "Leaving hours or days set as an amount of money. They could then be "
                          "counted as if they were đồng. Choose the quantity type instead. Any "
                          "type that is not a plain number or money also sets the pay role to "
                          "Information only. Payslips already worked out keep the old values "
                          "until you recompute the pay run, which means working its pay out again.",
                    'vi': "Để số giờ hay số ngày ở loại số tiền. Khi đó chúng có thể bị tính như "
                          "thể là tiền đồng. Hãy chọn loại số lượng. Mọi loại không phải tiền hay "
                          "con số thông thường cũng đặt vai trò trong lương thành Chỉ để tham "
                          "khảo. Các phiếu lương đã tính giữ giá trị cũ cho tới khi bạn tính lại "
                          "đợt lương.",
                },
            },
        ],
        'actions': [
            {'label': {'en': "Re-classify from the formulas",
                       'vi': "Phân loại lại từ các công thức"},
             'method': 'hr.formula.config.reclassify_from_formulas',
             'effect': {'en': "Works out value types, pay roles, totals and report "
                              "groups again. Choices you saved are kept.",
                        'vi': "Suy ra lại loại giá trị, vai trò trong lương, các tổng "
                              "và nhóm báo cáo. Những lựa chọn bạn đã lưu được giữ "
                              "nguyên."},
             'writes': True},
            {'label': {'en': "Set all of them to Information only",
                       'vi': "Đặt tất cả thành Chỉ để tham khảo"},
             'method': 'hr.formula.config.fix_role_conflicts',
             'effect': {'en': "Every row whose value type says otherwise becomes "
                              "Information only, marked as set by you.",
                        'vi': "Mọi dòng có loại giá trị nói khác trở thành Chỉ để "
                              "tham khảo, được đánh dấu là do bạn đặt."},
             'writes': True},
            {'label': {'en': "Save", 'vi': "Lưu"},
             'method': 'hr.formula.config.set_component_setup',
             'effect': {'en': "Saves the rows you changed. Payslips keep their "
                              "values until you recompute the run.",
                        'vi': "Lưu các dòng bạn đã đổi. Phiếu lương giữ nguyên giá trị "
                              "cho tới khi bạn tính lại đợt lương."},
             'writes': True},
        ],
        'right_now': 'hr.formula.config.learn_right_now',
        'station': 'treatment',
        'tasks': ['sc_treatment'],
        'terms': ['componentTreatment', 'payRole', 'subtotal', 'valueType'],
        'retired_labels': {'en': ["Group", "Subtotal", "Tells the run",
                                  "Net Pay Role", "Folded Into a Total"],
                           'vi': ["Tổng phụ", "Báo cho đợt lương"]},
    },
}


def _treatment_field(key, **over):
    """One of Component treatment's field cards, reused on another screen that
    edits the same field — written once, so two screens never explain one
    field two ways."""
    card = dict(next(f for f in MANIFESTS['treatment']['fields'] if f['key'] == key))
    card.update(over)
    return card


# =====================================================================
# Mapping › Connections (the desk: one input component at a time)
# =====================================================================
_DESK = 'pb_formula_studio/static/src/xml/connection_desk.xml'
_DESK_JS = 'pb_formula_studio/static/src/js/mapping/connection_desk.js'

MANIFESTS['mapping'] = {
    'model': 'hr.formula.rule',
    'templates': [_DESK, _DESK_JS],
    'purpose': {
        'en': 'Choose where each pay item gets its value. For example, if hours can come from both a file and a connected time clock, the order here determines which source payroll tries first.',
        'vi': 'Bạn chọn nơi lấy giá trị cho từng khoản. Ví dụ, nếu cả tệp và máy chấm công kết nối đều có số giờ, thứ tự ở đây quyết định nguồn nào được hỏi trước.',
    },
    'path': {'tag': 'pb_mapping_studio', 'lens': 'desk'},
    'before': [
        {'screen': 'integrations',
         'why': {'en': "A connected system is set up there before its fields can "
                       "be wired here.",
                 'vi': "Một hệ thống được kết nối cần được thiết lập ở đó trước khi "
                       "các trường của nó được nối ở đây."}},
    ],
    'after': [
        {'screen': 'treatment',
         'why': {'en': "Then say what payroll does with each component.",
                 'vi': "Sau đó cho biết bảng lương làm gì với từng thành phần."}},
        {'screen': 'runpayroll',
         'why': {'en': "The next pay run reads each value in the order set here.",
                 'vi': "Đợt lương tiếp theo đọc từng giá trị theo thứ tự đặt ở đây."}},
    ],
    'fields': [
        {
            'key': 'sources', 'derived': True,
            'column': {'en': "Component / read order",
                       'vi': "Thành phần / thứ tự đọc"},
            'from': 'pb_hr_payroll_formula/models/formula_rule_source.py:kind',
            'values': {
                'excel': {'en': "Spreadsheet", 'vi': "Bảng tính"},
                'feed': {'en': "Connected system", 'vi': "Hệ thống được kết nối"},
                'rule': {'en': "Rule output", 'vi': "Đầu ra quy tắc"},
            },
            'how': {
                'en': 'Read the places under the pay item from first to last. If the first place has a value for this person, payroll uses it. A zero or a No is a value. A blank sends the search on to the next place.',
                'vi': 'Bạn đọc các nguồn dưới từng khoản theo thứ tự từ đầu đến cuối. Nếu nguồn đầu tiên có giá trị cho người này, hệ thống sẽ dùng giá trị đó. Số không và câu trả lời Không đều là giá trị. Khi gặp ô trống, hệ thống mới tìm tiếp ở nguồn sau.',
            },
            'used_by': [
                {'label': {'en': 'When there is more than one place to look for a value, the pay run uses the order set for this pay setup.',
                           'vi': 'Khi có nhiều nơi để tìm một giá trị, đợt lương sử dụng thứ tự đã đặt cho cách tính lương này.'},
                 'ref': 'pb_hr_payroll_formula/models/payroll_import_batch.py:'
                        '_declared_source_plan',
                 'via': 'hr.formula.rule.declared_sources'},
            ],
            'if_changed': {
                'en': 'The next calculation uses the order you save. If you need an existing slip to use a different source, check the inputs and calculate that slip again.',
                'vi': 'Lần tính tiếp theo sẽ dùng thứ tự bạn đã lưu. Nếu muốn một phiếu đã có dùng nguồn khác, hãy kiểm tra dữ liệu đầu vào rồi tính lại phiếu đó.',
            },
            # LEARNREV P2 (LR23): Connections' component list.
            'anchor': 'md-list',
            # PLAINWORDS P2a — plain help (tone B).
            'plain': {
                'en': "This list shows each input component and where it gets its value. A "
                      "component is one line of pay. An input component is one the system does "
                      "not calculate: its value has to arrive from somewhere, such as the hours a "
                      "person worked.\n\nThe small labels under each name are the places it reads "
                      "from, numbered in order. When the pay run needs the value, it tries place "
                      "1 first. If place 1 has nothing for that person, it tries place 2, and so "
                      "on. A zero, or a No, counts as an answer and stops the search. Only an "
                      "empty value moves on to the next place.\n\nA component with nowhere to "
                      "read from shows No source. The Need a source button lists them.",
                'vi': "Danh sách này cho thấy từng thành phần đầu vào và nơi nó lấy giá trị. Một "
                      "thành phần là một dòng lương. Thành phần đầu vào là thành phần hệ thống "
                      "không tự tính: giá trị của nó phải đến từ một nơi nào đó, như số giờ một "
                      "người đã làm.\n\nCác nhãn nhỏ dưới mỗi tên là những nơi nó đọc giá trị, "
                      "được đánh số theo thứ tự. Khi đợt lương cần giá trị, nó thử nơi số 1 "
                      "trước. Nếu nơi số 1 không có gì cho người đó, nó thử nơi số 2, và cứ thế. "
                      "Số không, hoặc Không, vẫn được tính là một câu trả lời và dừng việc tìm. "
                      "Chỉ giá trị trống mới chuyển sang nơi tiếp theo.\n\nThành phần chưa có nơi "
                      "nào để đọc sẽ hiện Không có nguồn. Nút Cần nguồn dữ liệu liệt kê những "
                      "thành phần đó.",
            },
            'example': {
                'en': "Overtime hours has two labels: 1 Connected system, 2 Spreadsheet. For "
                      "Bình, the attendance system sends 12 hours, so the pay run uses 12. For "
                      "Chi, the attendance system sends nothing, so the pay run uses the 6 hours "
                      "in your spreadsheet. Had the attendance system sent 0 for Chi, the pay run "
                      "would use 0.",
                'vi': "Số giờ tăng ca có hai nhãn: 1 Hệ thống được kết nối, 2 Bảng tính. Với "
                      "Bình, hệ thống chấm công gửi 12 giờ, nên đợt lương dùng 12. Với Chi, hệ "
                      "thống chấm công không gửi gì, nên đợt lương dùng 6 giờ trong bảng tính của "
                      "bạn. Nếu hệ thống chấm công đã gửi 0 cho Chi, đợt lương sẽ dùng 0.",
            },
            'values_when': {
                'excel': {
                    'en': "A column in the spreadsheet of pay figures you add each month.",
                    'vi': "Một cột trong bảng tính số liệu lương bạn thêm vào mỗi tháng.",
                },
                'feed': {
                    'en': "A value sent by another system linked to Payobook, such as an "
                          "attendance system.",
                    'vi': "Một giá trị do một hệ thống khác nối với Payobook gửi sang, như hệ "
                          "thống chấm công.",
                },
                'rule': {
                    'en': "A value worked out from a connected system's data by a rule you set up "
                          "with Create a transformation.",
                    'vi': "Một giá trị được tính ra từ dữ liệu của hệ thống được kết nối, bằng "
                          "một quy tắc bạn thiết lập qua Tạo phép chuyển đổi.",
                },
            },
            'note_kind': 'mistake',
            'note': {
                'en': "Expecting a zero to be filled in from the next place. It will not be, "
                      "because 0 is an answer. If a connected system sends 0 for people it knows "
                      "nothing about, those people get 0. Fix it in that system, or put "
                      "spreadsheets first with Source order.",
                'vi': "Nghĩ rằng số không sẽ được lấy bù từ nơi tiếp theo. Không phải vậy, vì 0 "
                      "là một câu trả lời. Nếu một hệ thống được kết nối gửi 0 cho những người nó "
                      "không biết, những người đó nhận 0. Hãy sửa trong hệ thống đó, hoặc đưa "
                      "bảng tính lên trước bằng Thứ tự nguồn.",
            },
        },
        {
            'key': 'source_order', 'derived': True,
            'target': ':root .pbcdesk-actions > .pbim-btn:first-child',
            'info': False,
            'column': {'en': "Source order", 'vi': "Thứ tự nguồn"},
            'from': 'pb_hr_payroll_formula/models/formula_config.py:_PRIORITY_LANES',
            'values': {
                'api': {'en': "Connected systems", 'vi': "Hệ thống kết nối"},
                'excel': {'en': "Spreadsheets", 'vi': "Bảng tính"},
                'records': {'en': "Employee & contract records",
                            'vi': "Hồ sơ nhân viên và hợp đồng"},
            },
            'how': {
                'en': 'This is one order for the whole set of pay rules. If a connected system and a spreadsheet both supply a value for the same pay item, the source placed first gets the first chance to supply it. The value supplied by the pay period itself is tried last.',
                'vi': 'Thứ tự này dùng cho cả bộ quy tắc lương. Nếu hệ thống kết nối và bảng tính đều có dữ liệu cho cùng một khoản, nguồn đứng trước sẽ được hỏi trước. Giá trị lấy từ chính kỳ lương được thử sau cùng.',
            },
            'if_changed': {
                'en': 'Read Review the impact before saving. It lists the items whose sources would change order. What a person is actually paid still depends on which sources have figures for them when payroll runs.',
                'vi': 'Trước khi lưu, bạn xem phần đánh giá ảnh hưởng để biết mục nào sẽ đổi thứ tự nguồn. Số tiền thực tế của mỗi người còn phụ thuộc vào nguồn nào có dữ liệu của người đó khi tính lương.',
            },
            # PLAINWORDS P2a — plain help (tone B).
            'plain': {
                'en': "When a value can come from more than one kind of place, this order decides "
                      "which one wins. It is one order for the whole scheme, which is the set of "
                      "pay rules for one group of staff. Every input component follows it. An "
                      "input component is a line of pay whose value comes in from outside, such "
                      "as hours worked.\n\nThere are three kinds of place: connected systems, "
                      "spreadsheets, and the employee and contract records kept in Payobook. The "
                      "first one in the list that has a value for the person is used. Values that "
                      "come from the pay period itself, such as the number of working days in the "
                      "month, always come last.",
                'vi': "Khi một giá trị có thể đến từ nhiều loại nơi, thứ tự này quyết định nơi "
                      "nào được dùng. Đó là một thứ tự cho cả chương trình lương, tức bộ quy tắc "
                      "lương cho một nhóm nhân viên. Mọi thành phần đầu vào đều theo thứ tự này. "
                      "Thành phần đầu vào là một dòng lương có giá trị đến từ bên ngoài, như số "
                      "giờ làm việc.\n\nCó ba loại nơi: hệ thống kết nối, bảng tính, và hồ sơ "
                      "nhân viên và hợp đồng lưu trong Payobook. Nơi đầu tiên trong danh sách có "
                      "giá trị cho người đó sẽ được dùng. Các giá trị đến từ chính kỳ lương, như "
                      "số ngày làm việc trong tháng, luôn đứng cuối.",
            },
            'example': {
                'en': "The order is 1 Connected systems, 2 Spreadsheets, 3 Employee & contract "
                      "records. Minh's contract says a base salary of 20,000,000 ₫, but your "
                      "December spreadsheet says 21,000,000 ₫. Spreadsheets come before records, "
                      "so the pay run uses 21,000,000 ₫. Move Employee & contract records to the "
                      "top, and the contract's 20,000,000 ₫ wins.",
                'vi': "Thứ tự là 1 Hệ thống kết nối, 2 Bảng tính, 3 Hồ sơ nhân viên và hợp đồng. "
                      "Hợp đồng của Minh ghi lương cơ bản 20.000.000 ₫, nhưng bảng tính tháng 12 "
                      "của bạn ghi 21.000.000 ₫. Bảng tính đứng trước hồ sơ, nên đợt lương dùng "
                      "21.000.000 ₫. Nếu đưa Hồ sơ nhân viên và hợp đồng lên đầu, 20.000.000 ₫ "
                      "của hợp đồng sẽ được dùng.",
            },
            'values_when': {
                'api': {
                    'en': "Values sent by other systems linked to Payobook, such as an attendance "
                          "or HR system.",
                    'vi': "Các giá trị do những hệ thống khác nối với Payobook gửi sang, như hệ "
                          "thống chấm công hay nhân sự.",
                },
                'excel': {
                    'en': "Values in the spreadsheet of pay figures you add for the month.",
                    'vi': "Các giá trị trong bảng tính số liệu lương bạn thêm vào mỗi tháng.",
                },
                'records': {
                    'en': "Values kept in Payobook itself: the employee's record, their contract "
                          "and their bank account.",
                    'vi': "Các giá trị lưu ngay trong Payobook: hồ sơ nhân viên, hợp đồng và tài "
                          "khoản ngân hàng của họ.",
                },
            },
            'note_kind': 'know',
            'note': {
                'en': "Saving the order changes nothing straight away. It does not fetch data or "
                      "start any job. The next pay run reads in the new order. Before you press "
                      "Save order for this scheme, the window lists the components whose order "
                      "changes.",
                'vi': "Lưu thứ tự không làm thay đổi gì ngay lập tức. Nó không lấy dữ liệu và "
                      "không bắt đầu tác vụ nào. Đợt lương tiếp theo sẽ đọc theo thứ tự mới. "
                      "Trước khi bạn bấm Lưu thứ tự cho chương trình lương này, cửa sổ liệt kê "
                      "các thành phần có thứ tự thay đổi.",
            },
        },
        {
            'key': 'sample', 'derived': True,
            'column': {'en': "Sample value", 'vi': "Giá trị mẫu"},
            'from': 'pb_formula_studio/models/mapping_experience.py:mapping_workspace_data',
            'how': {
                'en': 'Connections shows the result for the first sample saved with these pay rules. Look below the list for the sample’s name. If the rules have no sample, the screen says there are no sample values to show.',
                'vi': 'Mục Liên kết hiển thị kết quả của mẫu đầu tiên được lưu cùng bộ quy tắc lương này. Bạn xem tên mẫu bên dưới danh sách. Nếu bộ quy tắc chưa có mẫu, màn hình sẽ báo không có giá trị mẫu để hiển thị.',
            },
            'if_changed': {
                'en': 'Use the name below the list when you check a figure. The latest recorded run source beside an item can belong to a different employee. Reading either value here leaves the employee’s pay unchanged.',
                'vi': 'Khi kiểm tra một con số, bạn xem tên mẫu dưới danh sách. Nguồn được ghi lại từ đợt lương gần nhất bên cạnh khoản này có thể thuộc về một nhân viên khác. Bạn có thể xem cả hai giá trị mà không làm thay đổi lương của nhân viên.',
            },
            'anchor': 'md-list',
            # PLAINWORDS P2a — plain help (tone B).
            'plain': {
                'en': "This is a preview. It shows the value each component would have for one "
                      "sample employee, so you can check that a component reads something "
                      "sensible. A component is one line of pay.\n\nA sample employee is an "
                      "example row kept with the pay rules, for example from the spreadsheet they "
                      "were built from. The system works the values out with the same formulas a "
                      "real payslip uses. Nothing is saved, and nobody's pay changes.\n\nThe note "
                      "under the list names the sample being used.",
                'vi': "Đây là phần xem trước. Nó cho thấy giá trị mỗi thành phần sẽ có với một "
                      "nhân viên mẫu, để bạn kiểm tra thành phần có đọc ra con số hợp lý không. "
                      "Một thành phần là một dòng lương.\n\nNhân viên mẫu là một dòng ví dụ được "
                      "lưu cùng các quy tắc lương, chẳng hạn lấy từ bảng tính dùng để dựng các "
                      "quy tắc đó. Hệ thống tính các giá trị bằng đúng những công thức mà phiếu "
                      "lương thật dùng. Không có gì được lưu, và lương của không ai thay "
                      "đổi.\n\nDòng ghi chú dưới danh sách cho biết nhân viên mẫu đang được dùng.",
            },
            'example': {
                'en': "The note says the values are shown for the sample An. Overtime hours shows "
                      "10 and Overtime pay shows 1,500,000 ₫, which is 150,000 ₫ an hour. That is "
                      "what you expect, so the overtime formula reads the right hours.",
                'vi': "Dòng ghi chú cho biết giá trị đang hiện cho nhân viên mẫu An. Số giờ tăng "
                      "ca hiện 10 và Tiền tăng ca hiện 1.500.000 ₫, tức 150.000 ₫ một giờ. Đúng "
                      "như bạn mong đợi, vậy công thức tăng ca đã đọc đúng số giờ.",
            },
            'note_kind': 'know',
            'note': {
                'en': "The sample is not a real pay run. A real pay run reads each person's own "
                      "data in the source order, so its figures can differ. To see what a past "
                      "pay run really used, pick the component and look at Latest recorded run "
                      "source.",
                'vi': "Nhân viên mẫu không phải một đợt lương thật. Đợt lương thật đọc dữ liệu "
                      "riêng của từng người theo thứ tự nguồn, nên số liệu có thể khác. Để xem "
                      "một đợt lương trước đã thực sự dùng gì, hãy chọn thành phần và xem Nguồn "
                      "được ghi nhận trong kỳ lương gần nhất.",
            },
        },
        {
            'key': 'storage', 'field': 'is_contract_component',
            'target': 'button[role=tab]:nth-child(2)',
            'info': False,
            'column': {'en': "Contract storage", 'vi': "Lưu trữ hợp đồng"},
            'filled_by': {
                'en': 'Use contract storage for a value that should be kept with each person’s contract. Choose text for words or a code that must keep its first zero. Choose an amount for a number you will calculate with.',
                'vi': 'Bạn dùng nơi lưu trên hợp đồng khi cần giữ một giá trị theo từng hợp đồng lao động. Chọn dạng chữ cho nội dung văn bản hoặc mã cần giữ số không đầu tiên. Chọn dạng số tiền cho giá trị dùng để tính toán.',
            },
            'used_by': [
                {'label': {'en': 'A pay run can look up a value on the employee or the contract when that is where the pay item is set to read it.',
                           'vi': 'Đợt lương có thể tra giá trị trên hồ sơ nhân viên hoặc hợp đồng khi khoản lương được thiết lập để lấy dữ liệu từ đó.'},
                 'ref': 'pb_hr_payroll_formula/models/hr_payslip_formula.py:'
                        '_get_formula_input_values'},
                {'label': {'en': 'When a pay file is imported, this setting helps identify the pay items that belong on the contract.',
                           'vi': 'Khi nhập tệp lương, thiết lập này giúp xác định những khoản lương thuộc về hợp đồng.'},
                 'ref': 'pb_hr_payroll_formula/models/payroll_import_batch.py:'
                        '_get_contract_component_rules'},
                {'label': {'en': 'The contract panel checks whether an imported column can fill this item again when the next pay file arrives.',
                           'vi': 'Khung hợp đồng kiểm tra xem một cột dữ liệu nhập có thể điền lại mục này khi có tệp lương tiếp theo hay không.'},
                 'ref': 'pb_contracts/models/pb_contract_360.py:_cd_is_filled_by_mapping'},
            ],
            'if_changed': {
                'en': 'Check the storage choice before the next import that writes values to contracts. Choosing a new place for future values leaves the values already saved on people’s contracts where they are.',
                'vi': 'Bạn kiểm tra nơi lưu trước lần nhập dữ liệu có ghi giá trị vào hợp đồng. Khi bạn chọn nơi lưu mới cho dữ liệu sau này, các giá trị đã lưu trên hợp đồng vẫn ở chỗ cũ.',
            },
            'anchor': 'md-inspector',
            # PLAINWORDS P2a — plain help (tone B).
            'plain': {
                'en': "A component is one line of pay, such as a housing allowance. This decides "
                      "whether its value is also saved on each person's contract. A contract is "
                      "the agreement that holds a person's pay, such as their wage and fixed "
                      "allowances.\n\nIf you keep it on the contract, each time pay data is "
                      "brought in, the system writes the value onto the person's contract. A "
                      "later pay run can read it back from the contract, even when that month's "
                      "data does not have it.\n\nThere are two kinds. A Text component keeps "
                      "words, grades or reference codes. An Amount component keeps a number the "
                      "system can calculate with.",
                'vi': "Một thành phần là một dòng lương, như phụ cấp nhà ở. Ô này quyết định giá "
                      "trị của nó có được lưu thêm trên hợp đồng của từng người hay không. Hợp "
                      "đồng là thỏa thuận chứa thông tin lương của một người, như lương cơ bản và "
                      "các khoản phụ cấp cố định.\n\nNếu bạn chọn lưu trên hợp đồng, mỗi lần dữ "
                      "liệu lương được nhập vào, hệ thống ghi giá trị lên hợp đồng của người đó. "
                      "Một đợt lương sau có thể đọc lại nó từ hợp đồng, kể cả khi dữ liệu tháng "
                      "đó không có nó.\n\nCó hai loại. Thành phần dạng chữ giữ chữ, bậc lương hay "
                      "mã tham chiếu. Thành phần số tiền giữ một con số mà hệ thống có thể tính "
                      "toán.",
            },
            'example': {
                'en': "Hà's housing allowance of 2,000,000 ₫ arrives in the November spreadsheet. "
                      "Housing allowance is kept as an Amount component, so 2,000,000 ₫ is saved "
                      "on Hà's contract. The December spreadsheet has no housing column, so the "
                      "December pay run reads 2,000,000 ₫ from the contract.",
                'vi': "Phụ cấp nhà ở 2.000.000 ₫ của Hà có trong bảng tính tháng 11. Phụ cấp nhà "
                      "ở được lưu là Thành phần số tiền, nên 2.000.000 ₫ được ghi lên hợp đồng "
                      "của Hà. Bảng tính tháng 12 không có cột nhà ở, nên đợt lương tháng 12 đọc "
                      "2.000.000 ₫ từ hợp đồng.",
            },
            'example_short': {
                'en': "Amount component, for a housing allowance that stays the same each month.",
                'vi': "Thành phần số tiền, cho một khoản phụ cấp nhà ở giữ nguyên mỗi tháng.",
            },
            'note_kind': 'mistake',
            'note': {
                'en': "Choosing Text component for a number, or Amount component for words. When "
                      "the storage and the value type do not match, the screen says Check the "
                      "value type and will not save the new storage. Values already on contracts "
                      "are not changed when you switch.",
                'vi': "Chọn Thành phần dạng chữ cho một con số, hoặc Thành phần số tiền cho chữ. "
                      "Khi cách lưu và loại giá trị không khớp, màn hình báo Check the value type "
                      "và không lưu cách lưu mới. Các giá trị đã có trên hợp đồng không bị đổi "
                      "khi bạn chuyển.",
            },
        },
        # LEARNREV P2 (LR23): the panel for the picked component.
        _treatment_field('value_kind', anchor='md-inspector'),
        _treatment_field('pay_role', anchor='md-inspector'),
    ],
    'actions': [
        {'label': {'en': "Save setup", 'vi': "Lưu thiết lập"},
         'method': 'pb.formula.studio.mapping_component_setup',
         'effect': {'en': "Saves this component's storage, value type and pay role. "
                          "Existing pay runs keep their results until recomputed.",
                    'vi': "Lưu cách lưu trữ, loại giá trị và vai trò trong lương của "
                          "thành phần này. Các đợt lương hiện có giữ nguyên kết quả "
                          "cho tới khi được tính lại."},
         'writes': True},
        {'label': {'en': "Save order for this scheme",
                   'vi': "Lưu thứ tự cho chương trình lương này"},
         'method': 'pb.formula.studio.mapping_priority_save',
         'effect': {'en': "Saves the source order for every input component on the "
                          "scheme.",
                    'vi': "Lưu thứ tự nguồn cho mọi thành phần đầu vào của chương "
                          "trình lương."},
         'writes': True},
        {'label': {'en': "Save component", 'vi': "Lưu thành phần"},
         'method': 'pb.formula.studio.mapping_component_create',
         'effect': {'en': "Creates the new input component. Choose its source next.",
                    'vi': "Tạo thành phần đầu vào mới. Tiếp theo hãy chọn nguồn của nó."},
         'writes': True},
    ],
    'right_now': None,
    'station': 'mapping',
    # sc_mapping is retired; the Mapping walkthrough is the Journey one.
    'tasks': ['sc_mapjourney'],
    'terms': ['mapping', 'dataSource', 'sourcePriority', 'valueType', 'payRole'],
}


# =====================================================================
# Formula Engine (Formula Studio) — reached from Settings › Formula Engine
# =====================================================================
_ST = 'pb_formula_studio/static/src/xml/studio.xml'
_SX = 'pb_formula_studio/static/src/xml/studio_experience.xml'
_SX_JS = 'pb_formula_studio/static/src/js/studio_experience.js'
# PLAINWORDS P1b: the Grid view draws "Formula" as a row label inside
# data-coach="grid-canvas" (the field's anchor there).
_GRID = 'pb_formula_studio/static/src/xml/grid_studio.xml'

MANIFESTS['formula'] = {
    'model': 'hr.formula.rule',
    'templates': [_SX, _ST, _SX_JS, _GRID],
    'purpose': {
        'en': 'Open the set of pay rules for the group you want to check. You can see where a pay item gets its value, read its formula if it has one, and check the result for a sample employee.',
        'vi': 'Bạn mở bộ quy tắc lương của nhóm cần kiểm tra. Tại đây, bạn xem từng khoản lấy giá trị ở đâu, đọc công thức nếu có và kiểm tra kết quả bằng số liệu của nhân viên mẫu.',
    },
    'path': {'tag': 'pb_settings_hub', 'lens': 'formula'},
    'after': [
        {'screen': 'treatment',
         'why': {'en': "Once the formulas are right, say what each component is.",
                 'vi': "Khi các công thức đã đúng, hãy cho biết mỗi thành phần là gì."}},
        {'screen': 'runpayroll',
         'why': {'en': "A pay run computes with the scheme once it is active.",
                 'vi': "Một đợt lương tính theo chương trình lương khi chương trình "
                       "đã được kích hoạt."}},
    ],
    'fields': [
        {
            'key': 'component', 'field': 'name',
            'target': ':root [data-coach=fs-components] .t, .g2-corner',
            'column': {'en': "Component", 'vi': "Thành phần"},
            'filled_by': {
                'en': 'When you add a pay item, give it a name people will recognise, such as Lunch allowance. For an item brought in from a spreadsheet, the name can come from its column heading.',
                'vi': 'Khi thêm khoản lương, bạn đặt tên dễ nhận ra, chẳng hạn Phụ cấp ăn trưa. Với khoản lấy từ bảng tính, tên có thể lấy từ tiêu đề cột.',
            },
            'used_by': [
                {'label': {'en': 'When this item produces a payslip line, its name identifies that line.',
                           'vi': 'Khi khoản này tạo một dòng trên phiếu lương, tên khoản lương giúp bạn nhận ra dòng đó.'},
                 'ref': 'pb_hr_payroll_formula/models/hr_payslip_formula.py:'
                        '_create_payslip_lines_from_formulas'},
            ],
            'if_changed': {
                'en': 'When a payslip line is created, it records the name in use at that time. Renaming the item leaves lines on slips already calculated with the names they were given.',
                'vi': 'Khi tạo dòng phiếu lương, hệ thống ghi tên đang dùng lúc đó. Nếu bạn đổi tên khoản lương, các dòng đã tạo trên phiếu vẫn giữ tên cũ.',
            },
            # LEARNREV P2 (LR23): the default Table view's header row. The
            # Cards view's fs-* anchors are not on screen until Cards is picked.
            'anchor': 'sx-table',
            # PLAINWORDS P2a — plain help (tone B).
            'plain': {
                'en': "A component is one line of pay, such as the base salary, a lunch "
                      "allowance, overtime pay or the tax. A payroll scheme, which is the set of "
                      "pay rules for one group of staff, is built from many components. Each "
                      "person's payslip is made from them.\n\nThis column shows each component's "
                      "name, its short code, and the letter it has in the scheme. Formulas use "
                      "that letter to point at the component. The name is what people read on "
                      "their payslip.",
                'vi': "Một thành phần là một dòng lương, như lương cơ bản, phụ cấp ăn trưa, tiền "
                      "tăng ca hay thuế. Một chương trình lương, tức bộ quy tắc lương cho một "
                      "nhóm nhân viên, được dựng từ nhiều thành phần. Phiếu lương của mỗi người "
                      "được tạo từ các thành phần đó.\n\nCột này cho thấy tên của từng thành "
                      "phần, mã ngắn của nó, và chữ cái của nó trong chương trình lương. Các công "
                      "thức dùng chữ cái đó để chỉ đến thành phần. Tên là thứ mọi người đọc trên "
                      "phiếu lương.",
            },
            'example': {
                'en': "The scheme has A Base salary, B Lunch allowance and C Gross pay, whose "
                      "formula is =A1+B1. An's payslip shows Base salary 15,000,000 ₫, Lunch "
                      "allowance 1,000,000 ₫ and Gross pay 16,000,000 ₫.",
                'vi': "Chương trình lương có A Lương cơ bản, B Phụ cấp ăn trưa và C Tổng thu "
                      "nhập, với công thức =A1+B1. Phiếu lương của An hiện Lương cơ bản "
                      "15.000.000 ₫, Phụ cấp ăn trưa 1.000.000 ₫ và Tổng thu nhập 16.000.000 ₫.",
            },
            'example_short': {
                'en': "Overtime hours, the name people will read on the payslip.",
                'vi': "Số giờ tăng ca, tên mọi người sẽ đọc trên phiếu lương.",
            },
            'note_kind': 'know',
            'note': {
                'en': "Renaming a component changes only the name people read. Payslips made "
                      "after the change show the new name, and payslips already made keep the old "
                      "one. Formulas keep working, because they point at the letter or the code, "
                      "not the name.",
                'vi': "Đổi tên một thành phần chỉ đổi cái tên mọi người đọc. Các phiếu lương tạo "
                      "sau khi đổi hiện tên mới, còn các phiếu lương đã tạo giữ tên cũ. Các công "
                      "thức vẫn chạy bình thường, vì chúng chỉ đến chữ cái hoặc mã, không phải "
                      "tên.",
            },
        },
        {
            'key': 'source', 'field': 'column_type',
            'column': {'en': "Source / calculation", 'vi': "Nguồn / phép tính"},
            'filled_by': {
                'en': 'Choose how this pay item gets its answer. Hours might come from a file, overtime pay might be calculated from those hours, and a fixed allowance might use the same amount for everyone on these rules.',
                'vi': 'Bạn chọn cách lấy giá trị cho khoản này. Số giờ có thể lấy từ tệp, tiền tăng ca có thể tính từ số giờ đó, còn phụ cấp cố định có thể dùng cùng một số tiền cho mọi người áp dụng bộ quy tắc này.',
            },
            'used_by': [
                {'label': {'en': 'The pay calculation reads an input value for an input row and works out a formula row from the values it needs.',
                           'vi': 'Khi tính lương, hệ thống đọc giá trị đầu vào của dòng dữ liệu và tính dòng công thức từ các giá trị mà dòng đó cần.'},
                 'ref': 'pb_hr_payroll_formula/models/hr_payslip_formula.py:'
                        '_evaluate_rules_with_dependencies'},
                {'label': {'en': 'When you import a spreadsheet, the pay setup uses its column links to look for the value of each input item.',
                           'vi': 'Khi bạn nhập bảng tính, thiết lập lương dùng các liên kết cột để tìm giá trị cho từng mục đầu vào.'},
                 'ref': 'pb_hr_payroll_formula/models/payroll_import_batch.py:'
                        '_transform_data_to_formula_inputs'},
                {'label': {'en': 'When the setup suggests a value type, it can use examples of the data each item receives.',
                           'vi': 'Khi đề xuất loại giá trị, hệ thống có thể dùng các giá trị mẫu mà từng mục nhận được.'},
                 'ref': 'pb_hr_payroll_formula/models/formula_config.py:'
                        'classify_value_kinds'},
            ],
            'if_changed': {
                'en': 'On the next calculation, an input takes the value supplied for it. A formula works out the answer. A fixed value uses the amount entered in the rule. Check the preview after changing between them.',
                'vi': 'Ở lần tính tiếp theo, đầu vào dùng giá trị được cung cấp, công thức tính ra kết quả, còn giá trị cố định dùng số đã nhập trong quy tắc. Sau khi đổi cách lấy giá trị, bạn kiểm tra phần xem trước.',
            },
            'anchor': 'sx-table',
            # PLAINWORDS P2a — plain help (tone B).
            'choices_when': {
                'input': {
                    'en': "The value comes in from outside, such as a spreadsheet, a connected "
                          "system or the employee's records. The system does not calculate it. "
                          "Example: hours worked.",
                    'vi': "Giá trị đến từ bên ngoài, như bảng tính, hệ thống được kết nối hay hồ "
                          "sơ nhân viên. Hệ thống không tự tính nó. Ví dụ: số giờ làm việc.",
                },
                'formula': {
                    'en': "The system works the value out from other components with a formula. "
                          "Example: overtime pay.",
                    'vi': "Hệ thống tự tính giá trị từ các thành phần khác bằng một công thức. Ví "
                          "dụ: tiền tăng ca.",
                },
                'constant': {
                    'en': "One fixed value, the same for every person, such as 150,000 ₫ for each "
                          "overtime hour.",
                    'vi': "Một giá trị cố định, giống nhau cho mọi người, như 150.000 ₫ cho mỗi "
                          "giờ tăng ca.",
                },
            },
            'plain': {
                'en': "This column tells you how each component gets its value. A component is "
                      "one line of pay. There are three ways.\n\nAn Input comes in from outside, "
                      "for example from your monthly spreadsheet or another system linked to "
                      "Payobook. A Formula is worked out by the system from other components. A "
                      "Constant is one fixed value, the same for everyone.\n\nFor a formula, the "
                      "column shows the formula itself, such as =A1+B1. For an input, it shows "
                      "where the value is read from, such as Spreadsheet or Connected system.",
                'vi': "Cột này cho bạn biết mỗi thành phần lấy giá trị bằng cách nào. Một thành "
                      "phần là một dòng lương. Có ba cách.\n\nĐầu vào đến từ bên ngoài, ví dụ từ "
                      "bảng tính hằng tháng của bạn hoặc một hệ thống khác nối với Payobook. Công "
                      "thức do hệ thống tự tính ra từ các thành phần khác. Hằng số là một giá trị "
                      "cố định, giống nhau cho mọi người.\n\nVới một công thức, cột này hiện "
                      "chính công thức đó, như =A1+B1. Với một đầu vào, cột hiện nơi giá trị được "
                      "đọc, như Bảng tính hay Hệ thống được kết nối.",
            },
            'example': {
                'en': "A Overtime hours is an Input: the attendance system sends it each month. B "
                      "Overtime rate is a Constant of 150,000 ₫ an hour for everyone. C Overtime "
                      "pay is a Formula, =A1*B1. For 10 hours, that is 10 × 150,000 ₫ = 1,500,000 "
                      "₫.",
                'vi': "A Số giờ tăng ca là Đầu vào: hệ thống chấm công gửi sang mỗi tháng. B Đơn "
                      "giá tăng ca là Hằng số 150.000 ₫ một giờ cho mọi người. C Tiền tăng ca là "
                      "Công thức, =A1*B1. Với 10 giờ, kết quả là 10 × 150.000 ₫ = 1.500.000 ₫.",
            },
            'example_short': {
                'en': "Formula — calculated, for overtime pay worked out from the hours.",
                'vi': "Công thức — được tính, cho tiền tăng ca tính từ số giờ.",
            },
            'note_kind': 'know',
            'note': {
                'en': "Changing this changes how the next pay run gets the value. An input waits "
                      "for data, a formula is worked out, and a constant is the same for "
                      "everyone. Payslips already made are not changed.",
                'vi': "Đổi ô này sẽ đổi cách đợt lương tiếp theo lấy giá trị. Đầu vào chờ dữ "
                      "liệu, công thức được tính ra, còn hằng số giống nhau cho mọi người. Các "
                      "phiếu lương đã tạo không bị thay đổi.",
            },
        },
        {
            'key': 'formula', 'field': 'excel_formula',
            'target': ':root .ed-label-row > .ed-label, .ce-label-row > .ce-label',
            'column': {'en': "Formula", 'vi': "Công thức"},
            'filled_by': {
                'en': 'A formula tells payroll how to work out one pay item from other figures. You can write it in the editor or bring it in with a spreadsheet. For example, multiplying hours by an hourly rate gives pay for those hours.',
                'vi': 'Công thức cho biết cách tính một khoản lương từ các số liệu khác. Bạn có thể viết công thức trong trình chỉnh sửa hoặc nhập từ bảng tính. Chẳng hạn, lấy số giờ nhân đơn giá một giờ sẽ ra tiền lương cho số giờ đó.',
            },
            'used_by': [
                {'label': {'en': 'The pay run uses the formula to work out this item after the values it needs are available.',
                           'vi': 'Đợt lương dùng công thức để tính mục này khi đã có những giá trị cần thiết.'},
                 'ref': 'pb_hr_payroll_formula/models/hr_payslip_formula.py:'
                        '_evaluate_rules_with_dependencies'},
                {'label': {'en': 'The setup reads the formula to list the other pay items it refers to.',
                           'vi': 'Thiết lập lương đọc công thức để liệt kê các khoản lương khác mà công thức tham chiếu.'},
                 'ref': 'pb_hr_payroll_formula/models/formula_rule.py:'
                        '_compute_dependencies'},
                {'label': {'en': 'The setup follows the links between formulas to work out how pay items contribute to net pay.',
                           'vi': 'Hệ thống lần theo liên kết giữa các công thức để xác định các khoản lương góp vào tiền thực lĩnh như thế nào.'},
                 'ref': 'pb_hr_payroll_formula/models/formula_net_role.py:'
                        '_net_role_edges'},
            ],
            'if_changed': {
                'en': 'Check the new result with a sample before you use the rule for payroll. The new formula is used when pay is next calculated. Saving the formula leaves previously calculated payslips as they were.',
                'vi': 'Bạn kiểm tra kết quả mới bằng một mẫu trước khi dùng quy tắc để tính lương. Công thức mới sẽ được dùng ở lần tính tiếp theo. Việc lưu công thức giữ nguyên các phiếu lương đã tính.',
            },
            # Cards view only: no header in the default Table view, so no (i);
            # the card is in the Guide's Fields section.
            'anchor': 'grid-canvas',
            # PLAINWORDS P2a — plain help (tone B).
            'plain': {
                'en': "A formula is a small sum that tells the system how to work out a "
                      "component, just like a formula in a spreadsheet. A component is one line "
                      "of pay. A formula starts with an equals sign.\n\nEach letter points at "
                      "another component. A1 means the component with the letter A, B1 the one "
                      "with the letter B, and so on. You can use +, -, * and / and spreadsheet "
                      "functions such as SUM and IF.\n\nIn every pay run, the system works out "
                      "each formula for each person, with that person's own values.",
                'vi': "Công thức là một phép tính nhỏ cho hệ thống biết cách tính một thành phần, "
                      "giống hệt công thức trong bảng tính. Một thành phần là một dòng lương. "
                      "Công thức bắt đầu bằng dấu bằng.\n\nMỗi chữ cái chỉ đến một thành phần "
                      "khác. A1 nghĩa là thành phần có chữ cái A, B1 là thành phần có chữ cái B, "
                      "và cứ thế. Bạn có thể dùng +, -, * và / cùng các hàm bảng tính như SUM và "
                      "IF.\n\nTrong mỗi đợt lương, hệ thống tính từng công thức cho từng người, "
                      "với giá trị riêng của người đó.",
            },
            'example': {
                'en': "Insurance is 8% of the base salary. Base salary has the letter A, so the "
                      "formula for Insurance is =A1*0.08. For An, with a base salary of "
                      "15,000,000 ₫, the system works out 15,000,000 × 0.08 = 1,200,000 ₫.",
                'vi': "Bảo hiểm bằng 8% lương cơ bản. Lương cơ bản có chữ cái A, nên công thức "
                      "của Bảo hiểm là =A1*0.08. Với An, lương cơ bản 15.000.000 ₫, hệ thống tính "
                      "15.000.000 × 0,08 = 1.200.000 ₫.",
            },
            'example_short': {
                'en': "=A1*0.08, which is 8% of the component with the letter A.",
                'vi': "=A1*0.08, tức 8% của thành phần có chữ cái A.",
            },
            'note_kind': 'mistake',
            'note': {
                'en': "Changing a formula and trusting it without a check. The next pay run uses "
                      "the new formula for everyone. Check it first: look at Preview value, and "
                      "use Validate or Compare. Payslips already made are not rewritten.",
                'vi': "Sửa công thức rồi tin ngay mà không kiểm tra. Đợt lương tiếp theo dùng "
                      "công thức mới cho mọi người. Hãy kiểm tra trước: xem Giá trị xem trước, và "
                      "dùng Xác thực hoặc So sánh. Các phiếu lương đã tạo không bị viết lại.",
            },
        },
        {
            'key': 'depends', 'field': 'formula_dependencies',
            'column': {'en': "Feeds from", 'vi': "Lấy từ"},
            'filled_by': {
                'en': 'When you save a formula, the screen lists the pay items that formula reads. For example, a formula that multiplies hours by an hourly rate needs both those figures.',
                'vi': 'Khi lưu công thức, bạn sẽ thấy danh sách các mục công thức lấy giá trị. Ví dụ, công thức lấy số giờ nhân đơn giá một giờ sẽ cần cả hai giá trị này.',
            },
            'used_by': [
                {'label': {'en': 'The pay calculation uses these links to put an item before the formulas that need its result.',
                           'vi': 'Khi tính lương, hệ thống dùng các liên kết này để tính một mục trước các công thức cần kết quả của mục đó.'},
                 'ref': 'pb_hr_payroll_formula/formula_engine/evaluator.py:'
                        '_topological_sort'},
                {'label': {'en': 'The setup checks whether following the links would bring a formula back to itself.',
                           'vi': 'Hệ thống kiểm tra xem có chuỗi liên kết nào dẫn một công thức quay lại chính nó hay không.'},
                 'ref': 'pb_hr_payroll_formula/formula_engine/validator.py:'
                        'check_circular_references'},
            ],
            'if_changed': {
                'en': 'Edit the formula if it should use another figure. Save it, then read this list again to check which figures it now uses.',
                'vi': 'Nếu cần dùng con số khác, bạn sửa công thức rồi lưu. Sau đó xem lại danh sách này để kiểm tra công thức hiện dùng những số liệu nào.',
            },
            'anchor': 'fs-deps',
            # PLAINWORDS P2a — plain help (tone B).
            'plain': {
                'en': "This lists every component that a formula reads. In other words, the "
                      "components this one is worked out from. A component is one line of "
                      "pay.\n\nThe system fills it in by itself each time the formula is saved. "
                      "It uses the list to work components out in the right order: first the ones "
                      "that are read, then the ones that read them. It also uses it to check that "
                      "no formula ends up reading itself in a circle.\n\nA component that reads "
                      "nothing shows: nothing — this is a starting value.",
                'vi': "Ô này liệt kê mọi thành phần mà một công thức đọc. Nói cách khác, đó là "
                      "những thành phần dùng để tính ra thành phần này. Một thành phần là một "
                      "dòng lương.\n\nHệ thống tự điền mỗi lần công thức được lưu. Nó dùng danh "
                      "sách này để tính các thành phần theo đúng thứ tự: trước hết là những thành "
                      "phần được đọc, sau đó là những thành phần đọc chúng. Nó cũng dùng danh "
                      "sách để kiểm tra không có công thức nào vòng lại đọc chính nó.\n\nThành "
                      "phần không đọc gì sẽ hiện: không có — đây là giá trị khởi đầu.",
            },
            'example': {
                'en': "Gross pay has the formula =A1+B1, where A is Base salary and B is Lunch "
                      "allowance. Feeds from shows Base salary and Lunch allowance. So the system "
                      "works those two out first, then Gross pay.",
                'vi': "Tổng thu nhập có công thức =A1+B1, trong đó A là Lương cơ bản và B là Phụ "
                      "cấp ăn trưa. Lấy từ hiện Lương cơ bản và Phụ cấp ăn trưa. Vì vậy hệ thống "
                      "tính hai thành phần đó trước, rồi mới tính Tổng thu nhập.",
            },
            'note_kind': 'mistake',
            'note': {
                'en': "A circle. If Net pay reads Tax, and Tax reads Net pay, neither can be "
                      "worked out first. When the pay rules are checked, the system marks the "
                      "components caught in the circle. Change one of the formulas to break it.",
                'vi': "Một vòng lặp. Nếu Thực nhận đọc Thuế, và Thuế lại đọc Thực nhận, thì không "
                      "cái nào tính trước được. Khi các quy tắc lương được kiểm tra, hệ thống "
                      "đánh dấu các thành phần nằm trong vòng lặp. Hãy sửa một trong các công "
                      "thức để phá vòng lặp.",
            },
        },
        _treatment_field('value_kind', anchor='sx-table'),
        {
            'key': 'preview', 'derived': True,
            'target': ':root [data-coach=fs-preview] .t',
            'column': {'en': "Preview value", 'vi': "Giá trị xem trước"},
            'from': 'pb_formula_studio/models/pb_formula_studio.py:compute_preview',
            'how': {
                'en': 'The preview works through the set of pay rules with one sample employee’s figures. It shows what each line would contain for that sample. Opening the preview does not create a payslip.',
                'vi': 'Phần xem trước tính thử cả bộ quy tắc lương bằng số liệu của một nhân viên mẫu. Bạn xem được giá trị từng dòng của mẫu đó. Mở phần xem trước không tạo phiếu lương.',
            },
            'if_changed': {
                'en': 'Choose another employee under Preview for to compare the results for a different sample. To change the calculation itself, edit the relevant pay rule.',
                'vi': 'Bạn chọn nhân viên khác ở mục xem trước để đối chiếu kết quả của mẫu khác. Nếu cần thay đổi cách tính, hãy sửa quy tắc lương liên quan.',
            },
            'anchor': 'sx-table',
            # PLAINWORDS P2a — plain help (tone B).
            'plain': {
                'en': "This shows the value each component would have for one sample person, so "
                      "you can see the formulas working before any real pay run. A component is "
                      "one line of pay.\n\nChoose the person in Preview for, at the top. A sample "
                      "is an example person kept with the pay rules, and you can add more in "
                      "Validate. Actual payslip shows a real person's figures instead. Nothing is "
                      "saved, and nobody's pay changes.\n\nUnder the table, Sample outcomes shows "
                      "the sample's net pay, the money they would take home.",
                'vi': "Cột này cho thấy giá trị mỗi thành phần sẽ có với một người mẫu, để bạn "
                      "thấy các công thức hoạt động trước khi có đợt lương thật. Một thành phần "
                      "là một dòng lương.\n\nHãy chọn người ở Xem trước cho, phía trên. Người mẫu "
                      "là một người ví dụ được lưu cùng các quy tắc lương, và bạn có thể thêm "
                      "người mẫu ở Xác thực. Phiếu lương thực tế cho xem số liệu của một người "
                      "thật. Không có gì được lưu, và lương của không ai thay đổi.\n\nDưới bảng, "
                      "Kết quả mẫu hiện lương thực nhận của người mẫu, tức số tiền họ sẽ mang về.",
            },
            'example': {
                'en': "Preview for is set to a sample with a base salary of 15,000,000 ₫ and a "
                      "lunch allowance of 1,000,000 ₫. Preview value shows Gross pay 16,000,000 "
                      "₫. If you expected 17,000,000 ₫, open Gross pay and check its formula.",
                'vi': "Xem trước cho đang chọn một người mẫu có lương cơ bản 15.000.000 ₫ và phụ "
                      "cấp ăn trưa 1.000.000 ₫. Giá trị xem trước hiện Tổng thu nhập 16.000.000 "
                      "₫. Nếu bạn chờ đợi 17.000.000 ₫, hãy mở Tổng thu nhập và kiểm tra công "
                      "thức của nó.",
            },
            'note_kind': 'know',
            'note': {
                'en': "A preview shows what the formulas give for this one person. It does not "
                      "prove everyone else is right. Use Validate to check several samples "
                      "against the results you expect.",
                'vi': "Phần xem trước chỉ cho thấy kết quả của các công thức với một người này. "
                      "Nó không chứng minh mọi người khác đều đúng. Hãy dùng Xác thực để kiểm tra "
                      "nhiều người mẫu với kết quả bạn mong đợi.",
            },
        },
        {
            'key': 'on_payslip', 'field': 'appears_on_payslip',
            'target': ':root .ce-sec-h:first-child + .ce-grid2 + .ce-toggles > .ce-tog:first-child, .g2-bulkpop > .g2-bulk-f:nth-of-type(3)',
            'column': {'en': "Appears on payslip", 'vi': "Xuất hiện trên phiếu lương"},
            'filled_by': {
                'en': 'When you edit a pay rule, look under Appearance for this box. Use it for a number that should have its own line on the payslip, such as a meal allowance. A daily rate used only to calculate another amount can stay off the slip.',
                'vi': 'Khi sửa quy tắc tính lương, bạn tìm ô này trong mục Ngoại hình. Hãy đánh dấu cho số cần có dòng riêng trên phiếu lương, chẳng hạn phụ cấp ăn trưa. Đơn giá một ngày chỉ dùng để tính khoản khác thì có thể để ngoài phiếu.',
            },
            'used_by': [
                {'label': {'en': 'When payslip lines are made, this choice helps decide whether the item is included.',
                           'vi': 'Khi tạo các dòng phiếu lương, lựa chọn này giúp xác định khoản lương có được đưa vào hay không.'},
                 'ref': 'pb_hr_payroll_formula/models/hr_payslip_formula.py:'
                        '_create_payslip_lines_from_formulas'},
                {'label': {'en': 'Payroll Results includes a column for an item marked for the payslip or for reporting.',
                           'vi': 'Kết quả tính lương có một cột cho khoản được chọn hiển thị trên phiếu lương hoặc trong báo cáo.'},
                 'ref': 'pb_payrun_results/models/payrun_results.py:_columns'},
            ],
            'if_changed': {
                'en': 'When you clear this box, the next calculation skips this payslip line. Other formulas can still use its value. Totals that add up payslip lines can change because they no longer have this line to count.',
                'vi': 'Khi bạn bỏ dấu, lần tính lương tiếp theo sẽ bỏ qua dòng này trên phiếu lương. Các công thức khác vẫn có thể dùng giá trị đó. Những số tổng được cộng từ các dòng phiếu lương có thể thay đổi vì không còn dòng này để cộng.',
            },
            # PLAINWORDS P2a — plain help (tone B).
            'plain': {
                'en': 'A pay rule can work out a number that another rule needs. For example, the pay for a day of unpaid leave may use a daily rate. You can leave the daily rate out of the payslip and still use it in that calculation.\n\nTick this box when a number should have a payslip line of its own. Clearing the box leaves that line out of the next calculation’s payslip and out of totals that add up those lines. Text, dates and reference codes such as an employee number cannot become payslip amounts, even when the box is ticked.',
                'vi': 'Một quy tắc tính lương có thể tính ra con số mà quy tắc khác cần dùng. Ví dụ, để tính tiền nghỉ không lương một ngày, bạn có thể cần đơn giá một ngày. Phép tính vẫn dùng được đơn giá dù trên phiếu lương không có dòng đơn giá riêng.\n\nBạn đánh dấu ô này khi muốn một con số có dòng riêng trên phiếu lương. Bỏ dấu thì phiếu lương được tính lần sau sẽ không có dòng đó, nên các số tổng cộng từ các dòng cũng bỏ qua khoản này. Chữ, ngày tháng và mã như mã nhân viên không thể thành số tiền trên phiếu lương, kể cả khi đã đánh dấu.',
            },
            'example': {
                'en': "Daily rate is the base salary divided by 26 working days: 15,600,000 ₫ ÷ "
                      "26 = 600,000 ₫. It is only used to work out unpaid leave. You untick "
                      "Appears on payslip for Daily rate. An's payslip then shows Base salary and "
                      "Unpaid leave, but not the 600,000 ₫ working value.",
                'vi': "Đơn giá một ngày bằng lương cơ bản chia cho 26 ngày công: 15.600.000 ₫ ÷ "
                      "26 = 600.000 ₫. Nó chỉ dùng để tính nghỉ không lương. Bạn bỏ dấu Xuất hiện "
                      "trên phiếu lương cho Đơn giá một ngày. Khi đó phiếu lương của An hiện "
                      "Lương cơ bản và Nghỉ không lương, nhưng không hiện giá trị trung gian "
                      "600.000 ₫.",
            },
            'example_short': {
                'en': "Unticked for Daily rate, a working value nobody needs to read.",
                'vi': "Bỏ dấu cho Đơn giá một ngày, một giá trị trung gian không ai cần đọc.",
            },
            'note_kind': 'mistake',
            'note': {
                'en': "Unticking real pay, or a real amount taken off pay, just to tidy the "
                      "payslip. Because no line is made, the amount drops out of the pay run's "
                      "totals, and the figures may stop adding up. Untick only working values.",
                'vi': "Bỏ dấu một khoản thu nhập hay khấu trừ thật chỉ để phiếu lương gọn hơn. Vì "
                      "không có dòng nào được tạo, số tiền đó bị rơi khỏi các tổng của đợt lương, "
                      "và số liệu có thể không còn khớp. Chỉ bỏ dấu các giá trị trung gian.",
            },
        },
    ],
    'actions': [
        {'label': {'en': "Add component", 'vi': "Thêm thành phần"},
         'method': 'pb.formula.studio.add_component',
         'effect': {'en': "Adds a component to the scheme: an input, a formula or a "
                          "fixed value.",
                    'vi': "Thêm một thành phần vào chương trình lương: đầu vào, công "
                          "thức hoặc giá trị cố định."},
         'writes': True},
        {'label': {'en': "Save", 'vi': "Lưu"},
         'method': 'pb.formula.studio.save_component',
         'effect': {'en': "Saves the component you are editing. Payslips already "
                          "computed are not rewritten.",
                    'vi': "Lưu thành phần bạn đang sửa. Các phiếu lương đã tính không "
                          "bị viết lại."},
         'writes': True},
        {'label': {'en': "Activate", 'vi': "Kích hoạt"},
         'method': 'pb.formula.studio.advance',
         'effect': {'en': "Moves the scheme one step on: Draft, Testing, Validated, "
                          "Active. Only an active scheme pays people.",
                    'vi': "Đưa chương trình lương lên một bước: Nháp, Kiểm thử, Đã "
                          "xác thực, Đang hoạt động. Chỉ chương trình đang hoạt động "
                          "mới trả lương."},
         'writes': True},
        {'label': {'en': "Review value types", 'vi': "Xem lại loại giá trị"},
         'method': 'pb.formula.studio.experience_review_types',
         'effect': {'en': "Lists components whose value type looks wrong, with a "
                          "suggested correction for each.",
                    'vi': "Liệt kê các thành phần có loại giá trị trông chưa đúng, "
                          "kèm gợi ý sửa cho từng thành phần."},
         'writes': False},
    ],
    'right_now': None,
    'station': 'formula',
    'tasks': ['sc_formula'],
    'terms': ['formulaConfig', 'component', 'configCode'],
}
