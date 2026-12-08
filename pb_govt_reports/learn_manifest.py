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
_FORM_SECTION = 'pb_form_lines/models/fund_form.py'
_FLOW = 'pb_govt_reports/models/pb_filing_flow.py'

MANIFESTS = {
    'govreports': {
        'model': None,
        'templates': [_XML, _JS, _FORM_SECTION],
        'purpose': {'en': 'Find the reports and tax forms available for the company and country shown. Open the report you need and check its period before preparing a file.',
                     'vi': 'Bạn tìm các báo cáo và tờ khai có sẵn cho công ty và quốc gia đang xem. Mở báo cáo cần dùng rồi kiểm tra kỳ trước khi lập tệp.'},
        'path': {'tag': 'pb_compliance_hub', 'lens': 'filings'},
        'before': [
            {'screen': 'payruns',
             'why': {'en': "A filing reads only runs that are computed, so finish the "
                           "month's runs first.",
                     'vi': "Một báo cáo chỉ đọc các đợt lương đã được tính, nên hãy "
                           "hoàn tất các đợt lương của tháng trước."}},
            {'screen': 'statutory',
             'why': {'en': "Open Insurance and tax to read the policy and tax table shown for the company.",
                     'vi': "Bạn mở Bảo hiểm và thuế để xem chính sách và bảng thuế đang hiển thị cho công ty."}},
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
                'how': {'en': 'The country shown at the top determines which reports can appear. The board groups the reports by the office that receives them. A separate group shows tax forms available for that country.',
                     'vi': 'Quốc gia ghi ở đầu trang quyết định những báo cáo có thể xuất hiện. Các báo cáo được xếp theo cơ quan tiếp nhận. Các tờ khai thuế hiện trong một nhóm riêng nếu có biểu mẫu cho quốc gia đó.'},
                'used_by': [
                    {'label': {'en': "The first step brings together the forms from the report groups shown on the board.",
                               'vi': "Bước đầu tiên tập hợp các biểu mẫu thuộc những nhóm báo cáo đang hiển thị trên bảng."},
                     'ref': _FLOW + ':start', 'via': 'pb.govt.reports.groups'},
                ],
                'if_changed': {'en': 'Choose Generate beside the report you want to prepare. Check the company and dates on the next screen before you make the file. Opening a report leaves its figures and the company’s records unchanged.',
                     'vi': 'Bạn chọn Tạo bên cạnh báo cáo cần lập. Trên màn hình tiếp theo, hãy kiểm tra công ty và kỳ báo cáo trước khi tạo tệp. Khi bạn mở báo cáo, số liệu và hồ sơ của công ty vẫn giữ nguyên.'},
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
                'label_source': _FORM_SECTION,
                'target': ':root .gov-forms[data-section=tax] .pbim-h2',
                'column': {'en': "Tax returns", 'vi': "Tờ khai thuế"},
                'from': _PY + ':_forms_for',
                'how': {'en': 'Each card names a form available for the country shown. Read its name and choose Prepare to check the period it covers. For example, the Vietnam income tax declaration for periods from July 2026 is set up by quarter. One quarter is three months.',
                     'vi': 'Mỗi thẻ ghi tên một biểu mẫu của quốc gia đang xem. Bạn đọc tên rồi chọn Lập để kiểm tra kỳ kê khai. Chẳng hạn, tờ khai thuế thu nhập cá nhân Việt Nam áp dụng từ tháng 7 năm 2026 được lập theo quý. Mỗi quý gồm ba tháng.'},
                'if_changed': {'en': 'Choose Prepare to open that form. Check its period and figures before asking for approval. If the card says Pay items to choose on Form lines, open Form lines to see which amounts still need to be matched to a line.',
                     'vi': 'Bạn chọn Lập để mở tờ khai. Kiểm tra kỳ và số liệu trước khi gửi duyệt. Nếu thẻ báo còn khoản lương cần chọn, hãy mở Dòng biểu mẫu để xem dòng nào còn thiếu khoản lương tương ứng.'},
                'anchor': 'gr-forms',
                # PLAINWORDS P2a — plain help (tone B).
                'plain': {'en': 'A tax return is a form that tells the tax office about income tax taken out of employees’ pay. The cards here show the returns available for the country you are looking at. Read the form name before choosing Prepare. The period depends on the form.\n\nForm lines links items on finished payslips to the amounts on the form. If an item still needs choosing, the card tells you to check Form lines. Otherwise, a card can ask you to check with your adviser before the first filing. Your adviser is the person who helps your company with tax.\n\nAfter you choose Prepare, check the period and figures before sending the return for approval. Downloading an approved file gives you a copy to file with the tax office.',
                     'vi': 'Tờ khai thuế cho cơ quan thuế biết số thuế thu nhập công ty đã khấu trừ từ lương nhân viên. Các thẻ ở đây là những tờ khai có sẵn cho quốc gia bạn đang xem. Bạn đọc tên biểu mẫu trước khi chọn Lập. Kỳ kê khai phụ thuộc vào từng biểu mẫu.\n\nMục Dòng biểu mẫu dùng để ghép các khoản trên phiếu lương đã hoàn tất với số liệu trên tờ khai. Nếu còn khoản cần chọn, thẻ nhắc bạn kiểm tra Dòng biểu mẫu. Trong trường hợp khác, thẻ có thể nhắc bạn hỏi người tư vấn trước lần nộp đầu tiên. Đây là người hỗ trợ công ty về thuế.\n\nSau khi chọn Lập, bạn kiểm tra kỳ và số liệu rồi mới gửi duyệt. Khi tải tệp đã duyệt về, bạn có bản để nộp cho cơ quan thuế.'},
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
                'how': {'en': 'The choices come from the company’s country and the countries of the pay rules set up for its staff. The Country buttons appear when there is more than one country to choose from.',
                     'vi': 'Các lựa chọn dựa trên quốc gia của công ty và quốc gia của các bộ quy tắc lương đã lập cho nhân viên. Khi có nhiều quốc gia để chọn, màn hình mới hiện các nút Quốc gia.'},
                'used_by': [
                    {'label': {'en': 'When you start a filing, the first step lists the reports available for the selected country.',
                               'vi': 'Khi bạn bắt đầu lập hồ sơ, bước đầu tiên liệt kê các báo cáo có sẵn cho quốc gia đã chọn.'},
                     'ref': _FLOW + ':start', 'via': 'pb.govt.reports.country_code'},
                ],
                'if_changed': {'en': 'Choose another country to see its reports and forms. You are still working in the same company. Check the company name before preparing a report.',
                     'vi': 'Bạn chọn quốc gia khác để xem các báo cáo và biểu mẫu tương ứng. Công ty đang làm việc vẫn giữ nguyên. Hãy kiểm tra tên công ty trước khi lập báo cáo.'},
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
                'how': {'en': 'The name comes from the company you are working in. The country beside it tells you which country’s reports the board is showing. Read both if you prepare reports for more than one company.',
                     'vi': 'Tên ở đây là tên công ty bạn đang làm việc. Quốc gia bên cạnh cho biết màn hình đang hiện bộ báo cáo của nước nào. Nếu lập báo cáo cho nhiều công ty, bạn nên kiểm tra cả hai.'},
                'if_changed': {'en': 'Use the company menu when you need to prepare a report for a different company. Choosing a different country on the board changes the reports you can see within the current company.',
                     'vi': 'Khi cần lập báo cáo cho công ty khác, bạn chọn công ty trong trình đơn công ty. Chọn quốc gia khác trên trang chỉ thay đổi bộ báo cáo đang xem trong công ty hiện tại.'},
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
             'effect': {'en': 'Generate opens the report you chose. When it opens the guided steps for a date range, the dates start with the month of the company’s latest payslip. If there are no payslips, they start with the current month. When Generate opens a separate form instead, its dates come from the month on the board. Check the dates before creating the file.',
                     'vi': 'Nút Tạo mở đúng báo cáo bạn chọn. Khi màn hình hướng dẫn yêu cầu một khoảng ngày, kỳ mặc định là tháng của phiếu lương gần nhất của công ty. Nếu chưa có phiếu lương, kỳ mặc định là tháng hiện tại. Khi nút Tạo mở một biểu mẫu riêng, ngày bắt đầu và kết thúc lấy theo tháng đang chọn trên trang báo cáo. Bạn kiểm tra lại ngày trước khi tạo tệp.'},
             'writes': False},
        ],
        'right_now': None,
        'station': 'govreports',
        'tasks': ['sc_filings'],
        'terms': ['filing', 'statutory', 'contribution', 'payrun'],
    },
}
