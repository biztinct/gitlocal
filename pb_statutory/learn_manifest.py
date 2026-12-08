# -*- coding: utf-8 -*-
"""LEARNREV P5a — screen manifest for the Statutory cockpit (insurance and tax).

Read by pb_learn's guide; never imported by this module. Plain data only.
The figures on this screen are worked out per call by `pb.statutory`
(`get_statutory_data`), so every entry is `derived` from that function and the
truth gate checks the column text against the template. "Right now" is
`pb.statutory.learn_right_now` (models/statutory_learn.py). Every sentence in
English and Vietnamese.
"""

_XML = 'pb_statutory/static/src/xml/statutory.xml'
_JS = 'pb_statutory/static/src/js/statutory.js'
_PY = 'pb_statutory/models/pb_statutory.py'
_ANALYTICS = 'pb_hr_payroll_vietnam/models/hr_formula_config_analytics_vietnam.py'
_WIZ = 'pb_hr_payroll_vietnam/wizards/vietnam_insurance_analytics.py'
_TAX = 'pb_hr_payroll_formula/models/payroll_tax_table.py'

_READ_ONLY = {'en': 'You can read the policy here. To record a change that begins on a different date, use Insurance policy to enter the new rates and their start date. Check the pay rules separately before relying on a new rate in a payslip.',
                     'vi': 'Bạn xem chính sách ở đây. Nếu mức đóng thay đổi từ một ngày khác, hãy chọn Chính sách bảo hiểm để nhập tỷ lệ mới và ngày bắt đầu. Trước khi dùng phiếu lương tính theo mức mới, bạn cần kiểm tra riêng quy tắc tính lương.'}


def _insurance_readers(field):
    """The reports that read this policy value."""
    via = 'vietnam.insurance.policy.' + field
    return [
        {'label': {'en': "The insurance report uses the employee and employer rates and the salary ceiling to calculate social insurance for enrolled employees.",
                   'vi': "Báo cáo bảo hiểm dùng tỷ lệ đóng của người lao động và công ty cùng mức trần tiền lương để tính bảo hiểm xã hội cho nhân viên đã tham gia."},
         'ref': _WIZ + ':_compute_contribution_totals', 'via': via},
        {'label': {'en': "The insurance totals for staff paid under the same rules",
                   'vi': "Tổng bảo hiểm của nhóm nhân viên được tính lương theo cùng quy tắc"},
         'ref': _ANALYTICS + ':_compute_insurance_data', 'via': via},
    ]


MANIFESTS = {
    'statutory': {
        'model': None,
        'templates': [_XML, _JS],
        'purpose': {'en': 'Read the insurance policy and tax table shown here. Contributions shows insurance amounts recorded on payslips in the latest pay run.',
                     'vi': 'Bạn xem chính sách bảo hiểm và bảng thuế đang hiển thị. Mục Khoản đóng cho biết các khoản bảo hiểm ghi trên phiếu của đợt lương gần nhất.'},
        'path': {'xmlid': 'pb_statutory.action_pb_statutory'},
        'before': [
            {'screen': 'structures',
             'why': {'en': 'A pay scheme is the set of rules used to work out pay for a group of employees. Check its insurance and tax rules when you need to know how a payslip was calculated.',
                     'vi': 'Chương trình lương là bộ quy tắc dùng để tính lương cho một nhóm nhân viên. Khi cần biết một phiếu lương được tính thế nào, bạn kiểm tra các quy tắc bảo hiểm và thuế của chương trình đó.'}},
        ],
        'after': [
            {'screen': 'govreports',
             'why': {'en': 'Open Government reports to find the insurance report and check the period it covers.',
                     'vi': 'Bạn mở Báo cáo cơ quan nhà nước để tìm báo cáo bảo hiểm và xem báo cáo dành cho kỳ nào.'}},
        ],
        'fields': [
            {
                'key': 'rates', 'derived': True,
                'column': {'en': "Active insurance rates",
                           'vi': "Tỷ lệ bảo hiểm đang áp dụng"},
                'from': _PY + ':get_statutory_data',
                'how': {'en': 'The screen looks at active insurance policies for the companies you have open. It picks the one with the latest start date and shows that date above the table. Check the date if you are reviewing an earlier period.',
                     'vi': 'Hệ thống tìm các chính sách bảo hiểm đang bật trong những công ty bạn đang mở. Chính sách có ngày bắt đầu muộn nhất được chọn. Ngày đó hiện phía trên bảng để bạn đối chiếu khi xem một kỳ trước.'},
                'if_changed': _READ_ONLY,
                'anchor': 'st-effective',
                # PLAINWORDS P2a — plain help (tone B).
                'plain': {
                    'en': "In Vietnam the law says part of each person's pay must go into three "
                          "kinds of state insurance. Social insurance (BHXH) pays for things "
                          "such as sick leave and maternity leave. Health insurance (BHYT) pays "
                          "for medical care. Unemployment insurance (BHTN) helps a person who "
                          "loses their job.\n\nThe money for each kind comes from two sides. One "
                          "share is taken out of the person's pay. The other share is paid by "
                          "the company, on top of the pay. This table shows both shares as "
                          "percentages, one row for each kind of insurance, and a Total row that "
                          "adds them up.\n\nThe rates come from your company's insurance policy. "
                          "An insurance policy here simply means the record that holds these "
                          "rates and the day they start. If you have more than one, the table "
                          "shows the active one with the latest start date. That date is in the "
                          "small box beside the heading.",
                    'vi': "Ở Việt Nam, luật quy định một phần lương của mỗi người phải đóng vào "
                          "ba loại bảo hiểm nhà nước. Bảo hiểm xã hội (BHXH) chi trả cho những "
                          "việc như nghỉ ốm và nghỉ thai sản. Bảo hiểm y tế (BHYT) chi trả cho "
                          "việc khám chữa bệnh. Bảo hiểm thất nghiệp (BHTN) hỗ trợ người bị mất "
                          "việc.\n\nTiền cho mỗi loại đến từ hai phía. Một phần được trừ vào "
                          "lương của người lao động. Phần còn lại do công ty đóng thêm, ngoài "
                          "tiền lương. Bảng này hiển thị cả hai phần dưới dạng phần trăm, mỗi "
                          "loại bảo hiểm một dòng, và một dòng Tổng cộng cộng các dòng "
                          "lại.\n\nCác tỷ lệ này lấy từ chính sách bảo hiểm của công ty bạn. "
                          "Chính sách bảo hiểm ở đây đơn giản là bản ghi chứa các tỷ lệ này và "
                          "ngày bắt đầu áp dụng. Nếu bạn có nhiều chính sách, bảng hiển thị "
                          "chính sách đang hoạt động có ngày bắt đầu muộn nhất. Ngày đó nằm "
                          "trong ô nhỏ cạnh tiêu đề.",
                },
                'example': {
                    'en': "Payobook Logistics has one policy, which starts on 1 July 2026. For "
                          "social insurance it shows 8% under Employee and 17.5% under Employer. "
                          "For health insurance it shows 1.5% and 3%, and for unemployment "
                          "insurance 1% and 1%. The Total row shows 10.5% for the employee, "
                          "because 8 + 1.5 + 1 = 10.5, and 21.5% for the employer, because 17.5 "
                          "+ 3 + 1 = 21.5.",
                    'vi': "Payobook Logistics có một chính sách, bắt đầu từ ngày 1/7/2026. Với "
                          "bảo hiểm xã hội, nó ghi 8% ở cột Nhân viên và 17,5% ở cột Doanh "
                          "nghiệp. Với bảo hiểm y tế là 1,5% và 3%, còn bảo hiểm thất nghiệp là "
                          "1% và 1%. Dòng Tổng cộng ghi 10,5% cho nhân viên, vì 8 + 1,5 + 1 = "
                          "10,5, và 21,5% cho doanh nghiệp, vì 17,5 + 3 + 1 = 21,5.",
                },
                'note_kind': 'know',
                'note': {
                    'en': "This table does not change anyone's pay by itself. Payslips work out "
                          "insurance with the formulas of their pay scheme (the set of pay rules "
                          "for a group of staff). So when a rate changes, also check that your "
                          "pay scheme uses the new rate.",
                    'vi': "Bảng này tự nó không làm thay đổi lương của ai. Phiếu lương tính bảo "
                          "hiểm bằng các công thức của chương trình lương (bộ quy tắc tính lương "
                          "cho một nhóm nhân viên). Vì vậy khi một tỷ lệ thay đổi, hãy kiểm tra "
                          "thêm xem chương trình lương của bạn đã dùng tỷ lệ mới chưa.",
                },
            },
            {
                'key': 'employee', 'derived': True,
                'column': {'en': "Employee", 'vi': "Nhân viên"},
                'from': _PY + ':get_statutory_data',
                'how': {'en': 'Read across from the kind of insurance you want to check. Employee shows the share assigned to the employee on the selected policy. The Total row adds the percentages in this column.',
                     'vi': 'Bạn tìm dòng của loại bảo hiểm cần xem. Cột Nhân viên hiển thị tỷ lệ người lao động đóng theo chính sách đang chọn. Dòng Tổng cộng cho biết tổng các tỷ lệ trong cột này.'},
                'used_by': _insurance_readers('si_employee_rate'),
                'if_changed': _READ_ONLY,
                'anchor': 'st-rates',
                # PLAINWORDS P2a — plain help (tone B).
                'plain': {
                    'en': "The share of insurance that is taken out of the person's own pay, as "
                          "a percentage. Each kind of insurance has its own figure.\n\nThe "
                          "percentage is worked out on the person's insured pay. Insured pay is "
                          "the pay that insurance is counted on, for example the wage plus some "
                          "allowances. If the insured pay is higher than the ceiling in the same "
                          "row, only the ceiling is used.\n\nThis money is taken out of pay "
                          "before the person receives it, so it lowers their take-home pay.",
                    'vi': "Phần bảo hiểm được trừ vào lương của chính người lao động, tính theo "
                          "phần trăm. Mỗi loại bảo hiểm có một con số riêng.\n\nPhần trăm này "
                          "được tính trên lương đóng bảo hiểm của người đó. Lương đóng bảo hiểm "
                          "là khoản lương dùng để tính bảo hiểm, ví dụ lương cộng một số khoản "
                          "phụ cấp. Nếu lương đóng bảo hiểm cao hơn mức trần ở cùng dòng, thì "
                          "chỉ tính theo mức trần.\n\nKhoản tiền này bị trừ khỏi lương trước khi "
                          "người đó nhận, nên nó làm giảm số tiền thực nhận của họ.",
                },
                'example': {
                    'en': "An's insured pay is 15,000,000 ₫. The social insurance row shows 8% "
                          "under Employee. 8% of 15,000,000 ₫ is 1,200,000 ₫, so 1,200,000 ₫ is "
                          "taken from An's pay for social insurance. Add health insurance at "
                          "1.5% (225,000 ₫) and unemployment insurance at 1% (150,000 ₫), and An "
                          "pays 1,575,000 ₫ in all.",
                    'vi': "Lương đóng bảo hiểm của An là 15.000.000 ₫. Dòng bảo hiểm xã hội ghi "
                          "8% ở cột Nhân viên. 8% của 15.000.000 ₫ là 1.200.000 ₫, nên 1.200.000 "
                          "₫ bị trừ vào lương của An cho bảo hiểm xã hội. Cộng thêm bảo hiểm y "
                          "tế 1,5% (225.000 ₫) và bảo hiểm thất nghiệp 1% (150.000 ₫), An đóng "
                          "tổng cộng 1.575.000 ₫.",
                },
                'note_kind': 'mistake',
                'note': {
                    'en': "Typing a rate as a fraction when you fill in a new policy, such as "
                          "0.08 for 8%. The rates here are percentages, so 0.08 means 0.08%, a "
                          "hundred times too small. Type 8.",
                    'vi': "Nhập tỷ lệ dưới dạng số thập phân khi điền một chính sách mới, ví dụ "
                          "0,08 cho 8%. Các tỷ lệ ở đây là phần trăm, nên 0,08 nghĩa là 0,08%, "
                          "nhỏ hơn đúng một trăm lần. Hãy nhập 8.",
                },
            },
            {
                'key': 'employer', 'derived': True,
                'column': {'en': "Employer", 'vi': "Doanh nghiệp"},
                'from': _PY + ':get_statutory_data',
                'how': {'en': 'On each insurance row, Employer shows the percentage assigned to the company in the selected policy. Read the Employee column on the same row to see the separate share assigned to the person.',
                     'vi': 'Trên mỗi dòng bảo hiểm, cột Doanh nghiệp hiển thị tỷ lệ công ty đóng theo chính sách đang chọn. Bạn xem cột Nhân viên trên cùng dòng để biết phần của nhân viên.'},
                'used_by': _insurance_readers('si_employer_rate'),
                'if_changed': _READ_ONLY,
                'anchor': 'st-rates',
                # PLAINWORDS P2a — plain help (tone B).
                'plain': {
                    'en': "The share of insurance your company pays for each person, as a "
                          "percentage. It is paid on top of the person's pay. It is not taken "
                          "out of their pay.\n\nIt is worked out on the same insured pay as the "
                          "employee's share, up to the same ceiling. The word employer simply "
                          "means the company that employs the staff.\n\nThis money is a cost to "
                          "the company, on top of wages. That is why a member of staff costs the "
                          "company more than their wage.",
                    'vi': "Phần bảo hiểm mà công ty bạn đóng cho mỗi người, tính theo phần trăm. "
                          "Phần này được đóng thêm, ngoài lương của người đó. Nó không bị trừ "
                          "vào lương của họ.\n\nPhần này được tính trên cùng mức lương đóng bảo "
                          "hiểm như phần của nhân viên, tối đa bằng cùng mức trần. Doanh nghiệp "
                          "ở đây đơn giản là công ty thuê người lao động.\n\nKhoản tiền này là "
                          "chi phí của công ty, cộng thêm vào tiền lương. Vì vậy một nhân viên "
                          "luôn tốn của công ty nhiều hơn tiền lương của họ.",
                },
                'example': {
                    'en': "An's insured pay is 15,000,000 ₫. The social insurance row shows "
                          "17.5% under Employer. 17.5% of 15,000,000 ₫ is 2,625,000 ₫. The "
                          "company pays that for An, and An's take-home pay does not change. Add "
                          "health insurance at 3% (450,000 ₫) and unemployment insurance at 1% "
                          "(150,000 ₫), and the company pays 3,225,000 ₫ for An each month.",
                    'vi': "Lương đóng bảo hiểm của An là 15.000.000 ₫. Dòng bảo hiểm xã hội ghi "
                          "17,5% ở cột Doanh nghiệp. 17,5% của 15.000.000 ₫ là 2.625.000 ₫. Công "
                          "ty đóng số tiền đó cho An, và số tiền thực nhận của An không thay "
                          "đổi. Cộng thêm bảo hiểm y tế 3% (450.000 ₫) và bảo hiểm thất nghiệp "
                          "1% (150.000 ₫), mỗi tháng công ty đóng 3.225.000 ₫ cho An.",
                },
                'note_kind': 'know',
                'note': {
                    'en': "Count this share when you work out what a new person will cost. With "
                          "the rates in the example, a person with 15,000,000 ₫ insured pay "
                          "costs the company 3,225,000 ₫ a month on top of their wage.",
                    'vi': "Hãy tính cả phần này khi bạn ước tính chi phí của một người mới. Với "
                          "các tỷ lệ trong ví dụ, một người có lương đóng bảo hiểm 15.000.000 ₫ "
                          "khiến công ty tốn thêm 3.225.000 ₫ mỗi tháng, ngoài tiền lương.",
                },
            },
            {
                'key': 'ceiling', 'derived': True,
                'column': {'en': "Ceiling", 'vi': "Mức trần"},
                'from': _PY + ':get_statutory_data',
                'how': {'en': 'A ceiling is the highest salary amount used as the starting figure for that kind of insurance under the policy. Each insurance row has its own ceiling. Read the ceiling on the same row as the percentage you want to check.',
                     'vi': 'Mức trần là số tiền lương cao nhất dùng làm căn cứ tính khoản bảo hiểm đó theo chính sách. Mỗi dòng bảo hiểm có mức trần riêng. Bạn xem mức trần trên cùng dòng với tỷ lệ cần kiểm tra.'},
                'used_by': _insurance_readers('si_max_salary_ceiling'),
                'if_changed': _READ_ONLY,
                'anchor': 'st-rates',
                # PLAINWORDS P2a — plain help (tone B).
                'plain': {
                    'en': "The highest insured pay that insurance is worked out on. Pay above "
                          "this amount is not counted.\n\nThink of it as a cap. A person who "
                          "earns more than the ceiling pays the same insurance as a person who "
                          "earns exactly the ceiling. Each kind of insurance has its own "
                          "ceiling, so the three rows can show different amounts.\n\nThe ceiling "
                          "is set by law and changes from time to time. It is typed on the "
                          "insurance policy.",
                    'vi': "Mức lương đóng bảo hiểm cao nhất được dùng để tính bảo hiểm. Phần "
                          "lương vượt quá mức này không được tính.\n\nHãy hình dung đây là một "
                          "cái trần. Người có lương cao hơn mức trần đóng bảo hiểm bằng đúng "
                          "người có lương bằng mức trần. Mỗi loại bảo hiểm có mức trần riêng, "
                          "nên ba dòng có thể hiển thị số tiền khác nhau.\n\nMức trần do luật "
                          "quy định và thay đổi theo thời gian. Nó được nhập trên chính sách bảo "
                          "hiểm.",
                },
                'example': {
                    'en': "The social insurance row shows a ceiling of 46,800,000 ₫ and 8% under "
                          "Employee. Minh earns 60,000,000 ₫. Social insurance is worked out on "
                          "46,800,000 ₫, not on 60,000,000 ₫. So Minh pays 8% of 46,800,000 ₫, "
                          "which is 3,744,000 ₫, and not 4,800,000 ₫.",
                    'vi': "Dòng bảo hiểm xã hội ghi mức trần 46.800.000 ₫ và 8% ở cột Nhân viên. "
                          "Minh có lương 60.000.000 ₫. Bảo hiểm xã hội được tính trên 46.800.000 "
                          "₫, không phải trên 60.000.000 ₫. Vì vậy Minh đóng 8% của 46.800.000 "
                          "₫, tức là 3.744.000 ₫, chứ không phải 4.800.000 ₫.",
                },
                'note_kind': 'mistake',
                'note': {
                    'en': "Keeping an old ceiling after the law changes it. Insurance for people "
                          "with high pay is then worked out on the wrong amount. Do not edit the "
                          "policy in use. Add a new policy, dated from the day the new ceiling "
                          "starts.",
                    'vi': "Giữ mức trần cũ sau khi luật đã thay đổi. Khi đó bảo hiểm của những "
                          "người lương cao bị tính trên một con số sai. Đừng sửa chính sách đang "
                          "dùng. Hãy thêm một chính sách mới, đề ngày bắt đầu áp dụng mức trần "
                          "mới.",
                },
            },
            {
                'key': 'brackets', 'derived': True,
                'target': ':root .sta-cols > .pbim-panel:nth-child(2) > .pbim-panel-h > .pbim-h2',
                'column': {'en': "Tax brackets", 'vi': "Bậc thuế"},
                'from': _PY + ':get_statutory_data',
                'how': {'en': 'A tax bracket is a range of income with a rate beside it. The screen looks for a published table for the selected country whose dates include today. For Vietnam it can also show the active Vietnam table with the latest tax year when it finds no such published table.',
                     'vi': 'Bậc thuế là một khoảng thu nhập có thuế suất ghi bên cạnh. Hệ thống tìm bảng đã công bố cho quốc gia đang chọn và còn hiệu lực hôm nay. Riêng Việt Nam, nếu không tìm được bảng như vậy, hệ thống có thể hiện bảng Việt Nam đang bật có năm thuế mới nhất.'},
                'used_by': [
                    {'label': {'en': 'Payroll can look up the income limit and tax rate for each numbered band in this table.',
                               'vi': 'Bộ phận tính lương có thể tra mức thu nhập tối đa và thuế suất của từng bậc theo số thứ tự trong bảng này.'},
                     'ref': _TAX + ':_values',
                     'via': 'hr.payroll.tax.band.income_to'},
                    {'label': {'en': 'The table checks that the income limits rise from one band to the next. The last band uses zero to mean there is no upper limit.',
                               'vi': 'Bảng kiểm tra để bảo đảm mức trần thu nhập tăng dần qua từng bậc. Bậc cuối dùng số 0 để thể hiện thu nhập không có giới hạn trên.'},
                     'ref': _TAX + ':_validate_edition',
                     'via': 'hr.payroll.tax.band.income_to'},
                ],
                'if_changed': {'en': 'Read the table name and the income limits before comparing two rates. Choosing another tax country can change which table appears. The figures already recorded on a payslip stay on that payslip.',
                     'vi': 'Bạn đọc tên bảng và giới hạn thu nhập trước khi so hai thuế suất. Chọn quốc gia tính thuế khác có thể làm bảng hiển thị thay đổi. Các số đã ghi trên phiếu lương vẫn giữ nguyên trên phiếu đó.'},
                'anchor': 'st-slabs',
                # PLAINWORDS P2a — plain help (tone B).
                'plain': {
                    'en': "Income tax is the tax a person pays on what they earn. The company "
                          "takes it out of their pay each month and passes it to the tax office. "
                          "This table shows how much tax is charged on how much income.\n\nThe "
                          "income is cut into slices, called brackets. Each row is one bracket. "
                          "From (or Above) is where the slice starts, Up to is where it ends, "
                          "and Rate is the tax on the money inside that slice. The last bracket "
                          "has no end, so its Up to shows ∞.\n\nThis is the table in force today "
                          "for the country chosen in Tax country. The year in the small box "
                          "beside the heading is the year the table belongs to.",
                    'vi': "Thuế thu nhập cá nhân là thuế một người phải nộp trên số tiền họ kiếm "
                          "được. Công ty trừ khoản thuế này vào lương hằng tháng của họ và nộp "
                          "cho cơ quan thuế. Bảng này cho biết mức thu nhập nào thì bị tính bao "
                          "nhiêu thuế.\n\nThu nhập được chia thành từng phần, gọi là bậc thuế. "
                          "Mỗi dòng là một bậc. Từ (hoặc Trên) là nơi phần đó bắt đầu, Đến là "
                          "nơi nó kết thúc, và Tỷ lệ là mức thuế áp cho số tiền nằm trong phần "
                          "đó. Bậc cuối cùng không có điểm kết thúc, nên cột Đến hiện ∞.\n\nĐây "
                          "là bảng đang có hiệu lực hôm nay cho quốc gia được chọn ở ô Quốc gia "
                          "tính thuế. Năm trong ô nhỏ cạnh tiêu đề là năm của bảng đó.",
                },
                'example': {
                    'en': "Lan's taxable income this month is 15,000,000 ₫. Taxable income is "
                          "the part of her pay that tax is charged on. The table has a bracket "
                          "up to 5,000,000 ₫ at 5%, one from 5,000,000 ₫ to 10,000,000 ₫ at 10%, "
                          "and one from 10,000,000 ₫ to 18,000,000 ₫ at 15%. Lan pays 250,000 ₫ "
                          "+ 500,000 ₫ + 750,000 ₫ = 1,500,000 ₫.",
                    'vi': "Thu nhập tính thuế tháng này của Lan là 15.000.000 ₫. Thu nhập tính "
                          "thuế là phần lương bị tính thuế. Bảng có một bậc đến 5.000.000 ₫ với "
                          "mức 5%, một bậc từ 5.000.000 ₫ đến 10.000.000 ₫ với mức 10%, và một "
                          "bậc từ 10.000.000 ₫ đến 18.000.000 ₫ với mức 15%. Lan nộp 250.000 ₫ + "
                          "500.000 ₫ + 750.000 ₫ = 1.500.000 ₫.",
                },
                'note_kind': 'know',
                'note': {
                    'en': "A new tax table does not reach payslips on its own. Pay schemes (the "
                          "sets of pay rules for groups of staff) keep their own copy of these "
                          "numbers, called payroll constants. After a new table is published, "
                          "press Refresh payroll constants to review and update a pay scheme "
                          "that is still a draft or being tested.",
                    'vi': "Một bảng thuế mới không tự đi vào phiếu lương. Các chương trình lương "
                          "(bộ quy tắc tính lương cho từng nhóm nhân viên) giữ một bản sao riêng "
                          "của các con số này, gọi là hằng số tính lương. Sau khi một bảng mới "
                          "được phát hành, hãy bấm Làm mới hằng số tính lương để xem lại và cập "
                          "nhật chương trình lương còn ở dạng nháp hoặc đang thử.",
                },
            },
            {
                'key': 'rate', 'derived': True,
                'column': {'en': "Rate", 'vi': "Tỷ lệ"},
                'from': _PY + ':get_statutory_data',
                'how': {'en': 'The percentage belongs to the income range on that row. To understand what the percentage applies to, check the method used by the table. Some tables apply a rate to one slice of income. Others use a single rate for the whole amount.',
                     'vi': 'Tỷ lệ phần trăm thuộc về khoảng thu nhập trên cùng dòng. Muốn biết tỷ lệ áp dụng cho số tiền nào, bạn kiểm tra phương pháp của bảng thuế. Có bảng tính riêng từng phần thu nhập. Có bảng dùng một tỷ lệ cho cả số tiền.'},
                'used_by': [
                    {'label': {'en': 'Payroll can look up the income limit and tax rate for each numbered band in this table.',
                               'vi': 'Bộ phận tính lương có thể tra mức thu nhập tối đa và thuế suất của từng bậc theo số thứ tự trong bảng này.'},
                     'ref': _TAX + ':_values',
                     'via': 'hr.payroll.tax.band.tax_rate'},
                ],
                'if_changed': {'en': 'Read the percentage here. If you are checking a person’s tax, open their payslip and the rules that calculated it before drawing a conclusion from this table.',
                     'vi': 'Bạn xem tỷ lệ phần trăm tại đây. Nếu cần kiểm tra thuế của một nhân viên, hãy mở phiếu lương và xem quy tắc tính thuế của phiếu trước khi kết luận từ bảng này.'},
                'anchor': 'st-slabs',
                # PLAINWORDS P2a — plain help (tone B).
                'plain': {
                    'en': "The tax rate for one bracket, as a percentage. It is charged only on "
                          "the part of the income that falls inside that bracket, not on the "
                          "whole income.\n\nMost tables work this way. A country table says so "
                          "in the line above it: Progressive marginal bands. Some countries use "
                          "another method, and that line says Selected rate applies to whole "
                          "income. There, the income decides which row applies, and that one "
                          "rate is charged on all of the income.",
                    'vi': "Mức thuế của một bậc, tính theo phần trăm. Mức này chỉ áp cho phần "
                          "thu nhập nằm trong bậc đó, không áp cho toàn bộ thu nhập.\n\nĐa số "
                          "bảng thuế tính theo cách này. Một bảng thuế của quốc gia ghi rõ điều "
                          "đó ở dòng phía trên bảng: Biểu lũy tiến từng phần. Một số quốc gia "
                          "dùng cách khác, và dòng đó ghi Mức thuế suất được chọn áp dụng cho "
                          "toàn bộ thu nhập. Khi đó, thu nhập quyết định dòng nào được áp dụng, "
                          "và một mức thuế đó được tính trên toàn bộ thu nhập.",
                },
                'example': {
                    'en': "Bình's taxable income this month is 8,000,000 ₫. The first 5,000,000 "
                          "₫ falls in the 5% bracket: 250,000 ₫. The other 3,000,000 ₫ falls in "
                          "the 10% bracket: 300,000 ₫. Bình pays 550,000 ₫ in tax. The 10% is "
                          "charged only on the 3,000,000 ₫, not on all 8,000,000 ₫.",
                    'vi': "Thu nhập tính thuế tháng này của Bình là 8.000.000 ₫. 5.000.000 ₫ đầu "
                          "tiên nằm trong bậc 5%: 250.000 ₫. 3.000.000 ₫ còn lại nằm trong bậc "
                          "10%: 300.000 ₫. Bình nộp 550.000 ₫ tiền thuế. Mức 10% chỉ tính trên "
                          "3.000.000 ₫, không tính trên cả 8.000.000 ₫.",
                },
                'note_kind': 'know',
                'note': {'en': 'In a table that taxes income in slices, only the part of income inside a higher bracket is taxed at that bracket’s rate. The example here uses that method. If your table uses one rate on the whole income, check that method before applying the example.',
                     'vi': 'Với bảng tính thuế theo từng phần thu nhập, chỉ phần nằm trong bậc cao hơn mới chịu thuế suất của bậc đó. Ví dụ ở đây dùng cách tính này. Nếu bảng của bạn dùng một thuế suất cho cả khoản thu nhập, hãy kiểm tra phương pháp trước khi áp dụng ví dụ.'},
            },
            {
                'key': 'contributions', 'derived': True,
                'column': {'en': "Contributions", 'vi': "Khoản đóng"},
                'from': _PY + ':get_statutory_data',
                'how': {'en': 'The screen uses the pay run with the latest end date it can see. It adds the recognised insurance amounts on that run’s payslips for employees and for the company. A draft run can appear here.',
                     'vi': 'Hệ thống chọn đợt lương có ngày kết thúc muộn nhất trong số các đợt có thể xem. Sau đó hệ thống cộng những khoản bảo hiểm nhận diện được trên các phiếu, gồm phần nhân viên và phần công ty. Đợt lương còn ở dạng nháp cũng có thể xuất hiện.'},
                'if_changed': {'en': 'This figure comes from amounts already on payslips. Changing a percentage in the policy table does not update those amounts. If you are checking a difference, read the run name and the insurance lines on its payslips.',
                     'vi': 'Con số này lấy từ các khoản đã ghi trên phiếu lương. Đổi tỷ lệ trong bảng chính sách không cập nhật các khoản đó. Nếu đang kiểm tra chênh lệch, bạn đọc tên đợt lương rồi xem từng dòng bảo hiểm trên các phiếu của đợt đó.'},
                'anchor': 'st-kpis',
                # PLAINWORDS P2a — plain help (tone B).
                'plain': {
                    'en': "The total insurance paid in your latest pay run. A pay run is the job "
                          "of paying one group of staff for one period, usually a month. This is "
                          "the first figure in the line of numbers at the top of the page.\n\nIt "
                          "adds up two parts, shown right next to it. Employee leg is the "
                          "insurance taken out of people's pay. Employer leg is the insurance "
                          "the company paid on top. Contributions is the two added "
                          "together.\n\nThe system adds these up from the insurance lines on the "
                          "payslips of that pay run. A payslip is the page that shows one "
                          "person's pay. You do not type these figures.",
                    'vi': "Tổng tiền bảo hiểm đã đóng trong đợt lương gần nhất của bạn. Một đợt "
                          "lương là công việc trả lương cho một nhóm nhân viên trong một kỳ, "
                          "thường là một tháng. Đây là con số đầu tiên trong dòng số liệu ở đầu "
                          "trang.\n\nNó cộng hai phần, hiển thị ngay bên cạnh. Phần người lao "
                          "động là tiền bảo hiểm trừ vào lương của mọi người. Phần doanh nghiệp "
                          "là tiền bảo hiểm công ty đóng thêm. Khoản đóng là hai phần đó cộng "
                          "lại.\n\nHệ thống tự cộng các con số này từ các dòng bảo hiểm trên "
                          "phiếu lương của đợt lương đó. Phiếu lương là trang thể hiện lương của "
                          "một người. Bạn không phải gõ các con số này.",
                },
                'example': {
                    'en': "Your latest pay run is December 2026, with 20 people. Each has an "
                          "insured pay of 15,000,000 ₫, pays 1,575,000 ₫, and the company pays "
                          "3,225,000 ₫ for them. Employee leg shows ₫31.5M (20 × 1,575,000 ₫). "
                          "Employer leg shows ₫64.5M (20 × 3,225,000 ₫). Contributions shows "
                          "₫96.0M. M means million.",
                    'vi': "Đợt lương gần nhất của bạn là tháng 12/2026, có 20 người. Mỗi người "
                          "có lương đóng bảo hiểm 15.000.000 ₫, tự đóng 1.575.000 ₫, và công ty "
                          "đóng 3.225.000 ₫ cho họ. Phần người lao động hiển thị ₫31.5M (20 × "
                          "1.575.000 ₫). Phần doanh nghiệp hiển thị ₫64.5M (20 × 3.225.000 ₫). "
                          "Khoản đóng hiển thị ₫96.0M. M nghĩa là triệu.",
                },
                'note_kind': 'know',
                'note': {'en': 'The pay run with the latest end date may still be a draft. A zero here can also mean that the screen found no insurance lines it recognises. Check the run and its payslips before using this figure in a report.',
                     'vi': 'Đợt lương có ngày kết thúc muộn nhất có thể vẫn còn ở dạng nháp. Số không ở đây cũng có thể do hệ thống chưa tìm thấy dòng bảo hiểm nào mà màn hình này nhận diện được. Bạn kiểm tra đợt lương và các phiếu trong đợt trước khi dùng con số này để lập báo cáo.'},
            },
        ],
        'actions': [
            {'label': {'en': "Insurance policy", 'vi': "Chính sách bảo hiểm"},
             'method': 'pb.statutory.wizard.create_policy',
             'effect': {'en': "Opens a form for a new policy. Saving it applies it, or "
                              "sends it for approval first if your company asks for one.",
                        'vi': "Mở biểu mẫu cho một chính sách mới. Lưu là áp dụng, hoặc "
                              "gửi đi phê duyệt trước nếu công ty bạn yêu cầu."},
             'writes': True},
            {'label': {'en': "Tax table", 'vi': "Bảng thuế"},
             'method': 'pb.statutory.wizard.create_tax_table',
             'effect': {'en': "Opens a form for a new tax table. Saving it applies it, "
                              "or sends it for approval first if your company asks "
                              "for one.",
                        'vi': "Mở biểu mẫu cho một bảng thuế mới. Lưu là áp dụng, hoặc "
                              "gửi đi phê duyệt trước nếu công ty bạn yêu cầu."},
             'writes': True},
        ],
        'right_now': 'pb.statutory.learn_right_now',
        'station': 'statutory',
        'tasks': [],
        'terms': ['statutory', 'contribution', 'bhxh', 'ceiling', 'policy', 'pit'],
    },
}
