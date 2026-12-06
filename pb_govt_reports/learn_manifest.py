# -*- coding: utf-8 -*-
"""LEARNREV P5a — screen manifest for Compliance › Filings (the board).

Read by pb_learn's guide; never imported by this module. Plain data only.
The board is a thin front door: `pb.govt.reports.get_govt_reports_data` picks
the filings for the company's country, and the Generate button opens the
filing flow (`pb.filing.flow`). Nothing here is an editable field, so every
entry is `derived`. No "Right now": a filing has nothing pending until a person
chooses a month. Every sentence in English and Vietnamese.
"""

_XML = 'pb_govt_reports/static/src/xml/govt_reports.xml'
_JS = 'pb_govt_reports/static/src/js/govt_reports.js'
_PY = 'pb_govt_reports/models/pb_govt_reports.py'
_FLOW = 'pb_govt_reports/models/pb_filing_flow.py'

MANIFESTS = {
    'govreports': {
        'model': None,
        'templates': [_XML, _JS],
        'purpose': {
            'en': "The government filings this company's country asks for, grouped "
                  "by authority and ready to generate for one month.",
            'vi': "Các báo cáo nộp cơ quan nhà nước mà quốc gia của công ty này yêu "
                  "cầu, nhóm theo cơ quan và sẵn sàng kết xuất cho một tháng.",
        },
        'path': {'tag': 'pb_compliance_hub', 'lens': 'filings'},
        'before': [
            {'screen': 'payruns',
             'why': {'en': "A filing reads only runs that are computed, so finish the "
                           "month's runs first.",
                     'vi': "Một báo cáo chỉ đọc các đợt lương đã được tính, nên hãy "
                           "hoàn tất các đợt lương của tháng trước."}},
            {'screen': 'statutory',
             'why': {'en': "The insurance and tax rates the filings use are set here.",
                     'vi': "Các tỷ lệ bảo hiểm và thuế mà báo cáo dùng được đặt ở "
                           "đây."}},
        ],
        'after': [
            {'screen': 'filing_flow',
             'why': {'en': "Generate opens the three-step flow: choose the filing, "
                           "set its scope, then produce the file.",
                     'vi': "Nút Tạo mở quy trình ba bước: chọn báo cáo, đặt phạm vi, "
                           "rồi tạo tệp."}},
        ],
        'fields': [
            {
                'key': 'filings', 'derived': True,
                'target': ':root .gov-board .pbim-h1, .gov-board .pbim-panel:not(.gov-forms) > .pbim-panel-h > .pbim-h2',
                'column': {'en': "Government Reports", 'vi': "Báo cáo chính phủ"},
                'from': _PY + ':_CATALOG',
                'how': {
                    'en': "A fixed list for each country, grouped by authority. A tile "
                          "shows only when the country's report tool is installed.",
                    'vi': "Một danh sách cố định cho mỗi quốc gia, nhóm theo cơ quan. "
                          "Biểu mẫu chỉ hiện khi công cụ báo cáo của quốc gia đó đã "
                          "được cài.",
                },
                'used_by': [
                    {'label': {'en': "The filing flow's first step",
                               'vi': "Bước đầu của quy trình nộp báo cáo"},
                     'ref': _FLOW + ':start', 'via': 'pb.govt.reports.groups'},
                ],
                'if_changed': {
                    'en': "Read-only. A country with no tile is shown as coming soon; "
                          "nothing on this board can add one.",
                    'vi': "Chỉ xem. Quốc gia chưa có biểu mẫu được hiện là sắp ra "
                          "mắt; không có gì trên bảng này thêm được biểu mẫu.",
                },
                'anchor': 'gr-grid',
                # PLAINWORDS P2a — plain help (tone B).
                'plain': {
                    'en': "These are the reports your company must send to government offices "
                          "about its staff, for the country shown. Each card is one report. The "
                          "cards are grouped by the office they go to.\n\nFor Vietnam, the "
                          "Social Insurance (BHXH) group holds reports for the social insurance "
                          "office, such as Sickness & Maternity. The Labour Changes group holds "
                          "Headcount Increase and Headcount Decrease, which tell the office who "
                          "joined and who left. Each card shows the English name, with the "
                          "official Vietnamese name under it.\n\nGenerate opens the steps that "
                          "make the report's file. There you set the dates and choose the "
                          "people, and the system fills the file in from the records in Payobook.",
                    'vi': "Đây là các báo cáo mà công ty bạn phải gửi cho cơ quan nhà nước về "
                          "nhân viên của mình, theo quốc gia đang hiển thị. Mỗi thẻ là một báo "
                          "cáo. Các thẻ được nhóm theo cơ quan nhận báo cáo.\n\nVới Việt Nam, "
                          "nhóm Social Insurance (BHXH) gồm các báo cáo gửi cơ quan bảo hiểm xã "
                          "hội, như BHXH630 · Ốm đau / Thai sản. Nhóm Labour Changes gồm Báo "
                          "tăng lao động và Báo giảm lao động, để báo cho cơ quan biết ai mới "
                          "vào làm và ai đã nghỉ. Mỗi thẻ ghi tên tiếng Anh, và tên chính thức "
                          "bằng tiếng Việt ở bên dưới.\n\nNút Tạo mở các bước để làm ra tệp của "
                          "báo cáo. Ở đó bạn đặt ngày và chọn người, rồi hệ thống điền tệp từ dữ "
                          "liệu trong Payobook.",
                },
                'example': {
                    'en': "Giang and Hà joined Payobook Logistics in December 2026, so the "
                          "social insurance office must be told. You press Generate on Headcount "
                          "Increase. In the next steps you set the dates 1 to 31 December 2026, "
                          "and the system makes the file. You then hand the file in to the "
                          "office yourself.",
                    'vi': "Giang và Hà vào làm ở Payobook Logistics trong tháng 12/2026, nên "
                          "phải báo cho cơ quan bảo hiểm xã hội. Bạn bấm Tạo trên thẻ Báo tăng "
                          "lao động. Ở các bước tiếp theo, bạn đặt ngày từ 1 đến 31/12/2026, và "
                          "hệ thống tạo tệp. Sau đó bạn tự nộp tệp cho cơ quan.",
                },
                'note_kind': 'know',
                'note': {
                    'en': "Generate only makes a file. Nothing is sent to any government office "
                          "from Payobook. Handing the file in is still your job.",
                    'vi': "Nút Tạo chỉ làm ra một tệp. Payobook không gửi gì cho bất kỳ cơ quan "
                          "nhà nước nào. Việc nộp tệp vẫn là việc của bạn.",
                },
            },
            {
                # WDGAP S2-A — the tax returns of the form catalogue
                'key': 'tax_returns', 'derived': True,
                'column': {'en': "Tax returns", 'vi': "Tờ khai thuế"},
                'from': _PY + ':_forms_for',
                'how': {
                    'en': "The monthly tax returns this country has, filled from finished "
                          "payslips through Form lines. Each says \"Check with your "
                          "adviser before first filing\" until a payroll manager marks "
                          "it accepted by the authority.",
                    'vi': "Các tờ khai thuế hằng tháng của quốc gia này, lấy số liệu từ "
                          "phiếu lương đã hoàn tất qua Dòng biểu mẫu. Mỗi tờ khai ghi "
                          "\"Hãy hỏi ý kiến tư vấn trước lần nộp đầu tiên\" cho đến khi "
                          "quản lý lương đánh dấu được cơ quan chấp nhận.",
                },
                'if_changed': {
                    'en': "Prepare opens the steps: period, check, send for approval, "
                          "download. Nothing is filed with the authority from here.",
                    'vi': "Nút Lập mở các bước: kỳ, kiểm tra, gửi duyệt, tải xuống. "
                          "Không có gì được nộp cho cơ quan từ đây.",
                },
                'anchor': 'gr-forms',
                # PLAINWORDS P2a — plain help (tone B).
                'plain': {
                    'en': "A tax return is a form a company sends to the tax office. It reports "
                          "the income tax the company took out of its staff's pay. These cards "
                          "are the tax returns Payobook can fill in for the country shown. There "
                          "may be other groups below, such as Year-end and Fund files.\n\nThe "
                          "figures come from finished payslips, meaning payslips that are done "
                          "or paid. Form lines is where you tell the system which pay item goes "
                          "on which line of the form. Prepare opens four steps: choose the "
                          "period, check the figures, send it for approval, then download the "
                          "files.\n\nUntil a payroll manager marks a return as accepted by the "
                          "tax office, its card says Check with your adviser before first "
                          "filing. An adviser is the accountant or tax expert who helps your "
                          "company. You see these cards only if you have the payroll officer "
                          "permission.",
                    'vi': "Tờ khai thuế là biểu mẫu công ty gửi cho cơ quan thuế. Nó khai số "
                          "thuế thu nhập mà công ty đã trừ vào lương của nhân viên. Các thẻ này "
                          "là những tờ khai thuế Payobook có thể điền sẵn cho quốc gia đang hiển "
                          "thị. Bên dưới có thể còn các nhóm khác, như Cuối năm và Tệp nộp "
                          "quỹ.\n\nSố liệu lấy từ các phiếu lương đã hoàn tất, nghĩa là phiếu "
                          "lương đã xong hoặc đã trả. Dòng biểu mẫu là nơi bạn cho hệ thống biết "
                          "khoản lương nào đi vào dòng nào của tờ khai. Nút Lập mở bốn bước: "
                          "chọn kỳ, kiểm tra số liệu, gửi duyệt, rồi tải tệp xuống.\n\nCho đến "
                          "khi một quản lý lương đánh dấu tờ khai là đã được cơ quan thuế chấp "
                          "nhận, thẻ của nó ghi Hãy hỏi ý kiến tư vấn trước lần nộp đầu tiên. "
                          "Người tư vấn là kế toán hoặc chuyên gia thuế hỗ trợ công ty bạn. Bạn "
                          "chỉ thấy các thẻ này nếu có quyền chuyên viên lương.",
                },
                'example': {
                    'en': "Payobook Logistics in Vietnam has the card Personal income tax "
                          "declaration 05/KK-TNCN (from July 2026, by quarter). After paying "
                          "staff for October, November and December 2026, you press Prepare. You "
                          "choose that quarter, check the totals and send it for approval. Once "
                          "it is approved, you download the file and hand it in to the tax "
                          "office.",
                    'vi': "Payobook Logistics ở Việt Nam có thẻ Personal income tax declaration "
                          "05/KK-TNCN (Tờ khai thuế thu nhập cá nhân, theo quý từ tháng 7/2026). "
                          "Sau khi trả lương tháng 10, 11 và 12/2026, bạn bấm Lập. Bạn chọn quý "
                          "đó, kiểm tra các tổng số rồi gửi duyệt. Khi đã được duyệt, bạn tải "
                          "tệp xuống và nộp cho cơ quan thuế.",
                },
                'note_kind': 'mistake',
                'note': {
                    'en': "Preparing a return while its card says Pay items to choose on Form "
                          "lines. Some lines the form must have are not linked to any pay item "
                          "yet, so their figures are missing. Press Form lines and choose them "
                          "first.",
                    'vi': "Lập tờ khai khi thẻ của nó còn ghi Cần chọn khoản lương ở Dòng biểu "
                          "mẫu. Một số dòng bắt buộc của tờ khai chưa được gắn với khoản lương "
                          "nào, nên thiếu số liệu. Hãy bấm Dòng biểu mẫu và chọn chúng trước.",
                },
            },
            {
                'key': 'country', 'derived': True,
                'column': {'en': "Country", 'vi': "Quốc gia"},
                'from': _PY + ':get_govt_reports_data',
                'how': {
                    'en': "The company's own country, plus any country its pay schemes "
                          "are set up for. The chips show only when there is more "
                          "than one.",
                    'vi': "Quốc gia của chính công ty, cộng các quốc gia mà chương "
                          "trình lương của công ty được thiết lập. Các nút chỉ hiện "
                          "khi có nhiều hơn một.",
                },
                'used_by': [
                    {'label': {'en': "Which filings the flow offers",
                               'vi': "Quy trình nộp báo cáo đưa ra những báo cáo nào"},
                     'ref': _FLOW + ':start', 'via': 'pb.govt.reports.country_code'},
                ],
                'if_changed': {
                    'en': "Choosing a chip changes the list of filings, not the "
                          "company or any data.",
                    'vi': "Chọn một nút chỉ đổi danh sách báo cáo, không đổi công ty "
                          "hay dữ liệu nào.",
                },
                'anchor': 'gr-countries',
                # PLAINWORDS P2a — plain help (tone B).
                'plain': {
                    'en': "Each country has its own government reports. These buttons choose "
                          "which country's reports the page shows.\n\nThe list holds your "
                          "company's own country, plus every country one of its pay schemes is "
                          "set up for. A pay scheme is the set of pay rules for one group of "
                          "staff. The buttons appear only when there is more than one country to "
                          "choose from.",
                    'vi': "Mỗi quốc gia có các báo cáo nhà nước riêng. Các nút này chọn xem "
                          "trang hiển thị báo cáo của quốc gia nào.\n\nDanh sách gồm quốc gia "
                          "của chính công ty bạn, cộng mọi quốc gia mà một chương trình lương "
                          "của công ty được thiết lập cho. Chương trình lương là bộ quy tắc tính "
                          "lương cho một nhóm nhân viên. Các nút chỉ hiện khi có từ hai quốc gia "
                          "trở lên để chọn.",
                },
                'example': {
                    'en': "Payobook Logistics is a Vietnamese company, and it also pays a sales "
                          "team in Singapore with a Singapore pay scheme. The page shows two "
                          "buttons, Singapore and Vietnam. Press Singapore to see the Singapore "
                          "reports. Press Vietnam to go back.",
                    'vi': "Payobook Logistics là công ty Việt Nam, và còn trả lương cho một nhóm "
                          "kinh doanh ở Singapore bằng một chương trình lương Singapore. Trang "
                          "hiển thị hai nút, Singapore và Vietnam. Bấm Singapore để xem báo cáo "
                          "của Singapore. Bấm Vietnam để quay lại.",
                },
                'note_kind': 'know',
                'note': {
                    'en': "Choosing a country only changes the list of reports. It does not "
                          "switch your company, and it changes no data.",
                    'vi': "Chọn một quốc gia chỉ đổi danh sách báo cáo. Nó không đổi công ty bạn "
                          "đang làm việc, và không thay đổi dữ liệu nào.",
                },
            },
            {
                'key': 'company_line', 'derived': True,
                'target': '.pbim-sub',
                'column': {'en': "Statutory filings for",
                           'vi': "Hồ sơ theo luật định cho"},
                'from': _PY + ':get_govt_reports_data',
                'how': {
                    'en': "The company you are working in and the country whose "
                          "filings are on show.",
                    'vi': "Công ty bạn đang làm việc và quốc gia có các báo cáo đang "
                          "hiển thị.",
                },
                'if_changed': {
                    'en': "Read-only. Switch company from the company menu to see "
                          "another company's filings.",
                    'vi': "Chỉ xem. Hãy đổi công ty từ menu công ty để xem báo cáo của "
                          "công ty khác.",
                },
                'anchor': 'gr-head',
                # PLAINWORDS P2a — plain help (tone B).
                'plain': {
                    'en': "The line under the page title. It tells you whose reports you are "
                          "looking at: the company you are working in, and the country whose "
                          "reports are shown.\n\nStatutory means required by law. Statutory "
                          "filings are the reports the law says a company must send to "
                          "government offices.",
                    'vi': "Dòng nằm dưới tiêu đề trang. Nó cho bạn biết bạn đang xem báo cáo của "
                          "ai: công ty bạn đang làm việc, và quốc gia có các báo cáo đang hiển "
                          "thị.\n\n\"Theo luật định\" nghĩa là do luật bắt buộc. Hồ sơ theo luật "
                          "định là các báo cáo mà luật yêu cầu công ty phải gửi cho cơ quan nhà "
                          "nước.",
                },
                'example': {
                    'en': "You are working in Payobook Logistics, a company in Vietnam. The line "
                          "reads: Statutory filings for Payobook Logistics · Vietnam. To make "
                          "reports for another company, switch company first. The line then "
                          "shows that company's name.",
                    'vi': "Bạn đang làm việc trong Payobook Logistics, một công ty ở Việt Nam. "
                          "Dòng này ghi: Hồ sơ theo luật định cho Payobook Logistics · Vietnam. "
                          "Để làm báo cáo cho công ty khác, hãy đổi công ty trước. Khi đó dòng "
                          "này hiện tên công ty kia.",
                },
                'note_kind': 'know',
                'note': {
                    'en': "Each company sends its own reports. Before you make a file, check "
                          "that this line names the company you mean.",
                    'vi': "Mỗi công ty nộp báo cáo riêng của mình. Trước khi tạo tệp, hãy kiểm "
                          "tra dòng này có đúng tên công ty bạn muốn không.",
                },
            },
        ],
        'actions': [
            {'label': {'en': "Generate", 'vi': "Tạo"},
             'method': 'pb.filing.flow.start',
             'effect': {'en': "Opens the filing flow with this report chosen and the "
                              "month you picked. The file is made in its last step.",
                        'vi': "Mở quy trình nộp báo cáo với báo cáo này đã chọn và "
                              "tháng bạn đã chọn. Tệp được tạo ở bước cuối."},
             'writes': False},
        ],
        'right_now': None,
        'station': 'govreports',
        'tasks': ['sc_filings'],
        'terms': ['filing', 'statutory', 'contribution', 'payrun'],
    },
}
