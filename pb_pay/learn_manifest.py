# -*- coding: utf-8 -*-
"""LEARNREV P5 — screen manifest for People › Pay › Pay review and Pay changes.

Read by pb_learn's guide; never imported by this module. Plain data only.
The meters, the blockers and the buttons are worked out per call
(`pb.pay.reviews`), so each entry is `derived` from the function that
produces it. Every sentence in English and Vietnamese.
"""

_XML = 'pb_pay/static/src/xml/pay_review.xml'
_PY = 'pb_pay/models/pb_pay_reviews.py'

MANIFESTS = {
    'paybands': {
        'model': None,
        'templates': ['pb_pay/static/src/xml/pay.xml', 'pb_pay/static/src/js/pay_hub.js',
                      'pb_pay/models/pb_pay_bands.py'],
        'purpose': {
            'en': 'Compare contract wages with the ranges set for jobs, then open a check to see which people or bands it counted.',
            'vi': 'Bạn so lương trên hợp đồng với khoảng lương đặt cho công việc, rồi mở từng mục kiểm tra để xem những người hoặc khoảng lương được tính.',
        },
        'path': {
            'tag': 'pb_people_hub',
            'lens': 'pay',
        },
        'before': [],
        'after': [],
        'fields': [
            {
                'key': 'below',
                'derived': True,
                'column': {
                    'en': 'Paid below the band',
                    'vi': 'Được trả dưới khoảng lương',
                },
                'anchor': 'pp-health',
                'target': '.pay-hc[data-pay-check="below"] .pay-hc-l',
                'note_kind': 'know',
                'from': 'pb_pay/models/pb_pay_bands.py:_card_outside',
                'plain': {
                    'en': 'This counts employees whose pay is below the lowest amount in their assigned pay band. A pay band is the range the company has set for work at that level.',
                    'vi': 'Mục này đếm những nhân viên có lương thấp hơn mức thấp nhất trong khoảng lương được xếp. Khoảng lương là khoảng tiền công ty đã đặt ra cho công việc ở cấp đó.',
                },
                'example': {
                    'en': 'Mai earns 9 million đồng a month and her band starts at 10 million. She is 1 million below the band. Closing that difference for twelve months would cost 12 million đồng.',
                    'vi': 'Mai hưởng lương 9 triệu đồng mỗi tháng, còn khoảng lương bắt đầu từ 10 triệu. Mai đang thấp hơn mức tối thiểu 1 triệu mỗi tháng. Bù phần chênh lệch này trong mười hai tháng sẽ tốn 12 triệu đồng.',
                },
                'how': {
                    'en': 'The board compares pay with the lower edge of the band. For the yearly figure, it adds the monthly shortfalls and multiplies by twelve, keeping each company’s amounts together.',
                    'vi': 'Bảng so mức lương với giới hạn dưới của khoảng lương. Để tính chi phí cả năm, bảng cộng phần thiếu mỗi tháng rồi nhân với mười hai, tính riêng cho từng công ty.',
                },
                'if_changed': {
                    'en': 'Open the card to read the people and amounts behind the count. The yearly figure helps you discuss the cost before proposing a change.',
                    'vi': 'Bạn mở thẻ để xem những người được tính và các số tiền liên quan. Chi phí cả năm giúp bạn cân nhắc trước khi đề nghị thay đổi.',
                },
                'note': {
                    'en': 'Changing a band’s minimum can change this count while employees keep the same pay. Check both the current wage and the band before proposing a raise.',
                    'vi': 'Đổi mức tối thiểu của khoảng lương có thể làm thay đổi số đếm dù lương nhân viên vẫn giữ nguyên. Trước khi đề nghị tăng lương, bạn kiểm tra cả mức lương hiện tại và khoảng lương.',
                },
            },
            {
                'key': 'above',
                'derived': True,
                'column': {
                    'en': 'Paid above the band',
                    'vi': 'Được trả trên khoảng lương',
                },
                'anchor': 'pp-health',
                'target': '.pay-hc[data-pay-check="above"] .pay-hc-l',
                'note_kind': 'know',
                'from': 'pb_pay/models/pb_pay_bands.py:_card_outside',
                'plain': {
                    'en': 'This counts employees whose current pay is higher than the maximum in their assigned band. Open the card to compare the person’s pay with the upper amount.',
                    'vi': 'Mục này đếm nhân viên có lương hiện tại cao hơn mức tối đa của khoảng lương được xếp. Bạn mở thẻ để đối chiếu lương của họ với mức cao nhất đó.',
                },
                'example': {
                    'en': 'Hùng earns 18 million đồng a month. His band ends at 17 million. He appears here even if his pay has stayed the same since the last review.',
                    'vi': 'Hùng có lương tháng 18 triệu đồng. Khoảng lương của Hùng có mức tối đa 17 triệu. Hùng vẫn xuất hiện ở đây dù lương chưa đổi từ đợt xét lương trước.',
                },
                'how': {
                    'en': 'The board uses the people’s pay and the bands assigned to them. A person needs a band before their pay can be compared with its maximum.',
                    'vi': 'Bảng dùng mức lương và khoảng lương được xếp cho từng người. Phải có khoảng lương mới so được lương của người đó với mức tối đa.',
                },
                'if_changed': {
                    'en': 'Opening this card shows the people to check. It does not reduce anyone’s pay or change a contract.',
                    'vi': 'Mở thẻ sẽ hiển thị những người cần kiểm tra. Lương và hợp đồng của họ vẫn giữ nguyên.',
                },
                'note': {
                    'en': 'Read the job and band when a name appears. A wage above the range tells you what to investigate. You still need the reason for that person’s pay.',
                    'vi': 'Khi thấy tên một người, bạn đọc cả chức danh và khoảng lương. Con số cho biết lương đang cao hơn khoảng đã đặt. Bạn vẫn cần tìm hiểu lý do người đó hưởng mức lương này.',
                },
            },
            {
                'key': 'compression',
                'derived': True,
                'column': {
                    'en': 'Newer people paid more',
                    'vi': 'Người mới được trả cao hơn',
                },
                'anchor': 'pp-health',
                'target': '.pay-hc[data-pay-check="compression"] .pay-hc-l',
                'note_kind': 'know',
                'from': 'pb_pay/models/pb_pay_bands.py:_card_compression',
                'plain': {
                    'en': 'This counts people with less than twelve months of service whose pay exceeds the middle pay of longer-serving colleagues in the same job and company. The comparison needs at least three colleagues with thirty-six months of service or more.',
                    'vi': 'Mục này đếm người làm chưa đủ mười hai tháng có lương cao hơn mức giữa của đồng nghiệp lâu năm cùng công việc và công ty. Cần có ít nhất ba đồng nghiệp đã làm từ ba mươi sáu tháng trở lên để đối chiếu.',
                },
                'example': {
                    'en': 'Three experienced colleagues earn 11, 12 and 15 million đồng. The middle pay is 12 million. A new colleague in that job earning 13 million appears here.',
                    'vi': 'Ba đồng nghiệp lâu năm hưởng lương 11, 12 và 15 triệu đồng. Mức giữa là 12 triệu. Đồng nghiệp mới làm cùng công việc và hưởng 13 triệu sẽ xuất hiện ở đây.',
                },
                'how': {
                    'en': 'The board counts months from the start of the earliest contract still open for each person. It orders the longer-serving group’s wages and uses the middle value. When there are two middle wages, it takes their average.',
                    'vi': 'Với mỗi người, bảng tính số tháng từ tháng bắt đầu của hợp đồng còn hiệu lực có ngày bắt đầu sớm nhất. Bảng xếp lương của nhóm lâu năm theo thứ tự rồi lấy giá trị ở giữa. Nếu có hai giá trị ở giữa, bảng lấy trung bình của hai mức lương đó.',
                },
                'if_changed': {
                    'en': 'Open the card to see the newer employee’s wage and the comparison amount before discussing pay for the job.',
                    'vi': 'Bạn mở thẻ để xem lương của nhân viên mới và mức dùng để đối chiếu trước khi bàn về lương của công việc đó.',
                },
                'note': {
                    'en': 'A zero can mean there were too few longer-serving people to compare. It does not prove everyone doing the job receives similar pay.',
                    'vi': 'Số không có thể do chưa đủ đồng nghiệp lâu năm để đối chiếu. Chỉ nhìn con số này chưa thể kết luận mọi người cùng công việc đều có lương gần bằng nhau.',
                },
            },
            {
                'key': 'inversion',
                'derived': True,
                'column': {
                    'en': 'A manager paid less',
                    'vi': 'Quản lý được trả thấp hơn',
                },
                'anchor': 'pp-health',
                'target': '.pay-hc[data-pay-check="inversion"] .pay-hc-l',
                'note_kind': 'know',
                'from': 'pb_pay/models/pb_pay_bands.py:_card_inversion',
                'plain': {
                    'en': 'This counts pairs in which a manager earns less than someone who reports directly to them in the same company. It uses wages on open contracts.',
                    'vi': 'Mục này đếm từng cặp mà quản lý có lương thấp hơn một cấp dưới trực tiếp trong cùng công ty. Mức lương lấy từ các hợp đồng đang mở.',
                },
                'example': {
                    'en': 'Two members of Lan’s team earn more than Lan. The card can count two comparisons even though both involve the same manager.',
                    'vi': 'Hai nhân viên do Lan trực tiếp quản lý đều có lương cao hơn Lan. Thẻ có thể tính hai cặp dù cả hai đều có cùng một quản lý.',
                },
                'how': {
                    'en': 'For each direct reporting relationship, the board compares the employee’s wage with the manager’s wage. It leaves out pairs paid by different companies.',
                    'vi': 'Với từng quan hệ quản lý trực tiếp, bảng so lương của nhân viên với lương của quản lý. Các cặp do hai công ty khác nhau trả lương được bỏ qua.',
                },
                'if_changed': {
                    'en': 'Open the card to read which manager and team member form each pair. The comparison does not change the reporting relationship.',
                    'vi': 'Bạn mở thẻ để xem quản lý và nhân viên trong từng cặp. Quan hệ báo cáo vẫn giữ nguyên.',
                },
                'note': {
                    'en': 'People in specialist roles can have different pay agreements. Check both roles before treating a difference as a mistake.',
                    'vi': 'Người làm công việc chuyên môn có thể có thỏa thuận lương khác. Bạn xem vai trò của cả hai người trước khi kết luận chênh lệch là sai sót.',
                },
            },
            {
                'key': 'spread',
                'derived': True,
                'column': {
                    'en': 'How wide each band has become',
                    'vi': 'Mỗi khoảng lương đã rộng ra bao nhiêu',
                },
                'anchor': 'pp-health',
                'target': '.pay-hc[data-pay-check="spread"] .pay-hc-l',
                'note_kind': 'know',
                'from': 'pb_pay/models/pb_pay_bands.py:_card_spread',
                'plain': {
                    'en': 'This compares the highest and lowest contract wages recorded in each band. The count highlights bands where the difference reaches 100 percent of the lowest pay after rounding. Open the card to see the percentages for the bands compared.',
                    'vi': 'Mục này so mức lương hợp đồng cao nhất và thấp nhất trong từng khoảng lương. Con số đếm những khoảng có chênh lệch đạt 100 phần trăm mức thấp nhất sau khi làm tròn. Bạn mở thẻ để xem tỷ lệ của từng khoảng được so sánh.',
                },
                'example': {
                    'en': 'In one band the lowest wage is 10 million đồng and the highest is 20 million. The difference equals the whole of the lower wage, so the spread is 100 percent.',
                    'vi': 'Trong một khoảng lương, mức thấp nhất là 10 triệu đồng và mức cao nhất là 20 triệu. Phần chênh lệch bằng toàn bộ mức lương thấp nhất nên tỷ lệ chênh lệch là 100 phần trăm.',
                },
                'how': {
                    'en': 'The board needs at least two wages in a band and a positive lowest wage. It divides the difference between the highest and lowest by the lowest wage.',
                    'vi': 'Bảng cần ít nhất hai mức lương trong cùng khoảng và mức thấp nhất phải lớn hơn không. Bảng lấy hiệu giữa mức cao nhất và thấp nhất rồi chia cho mức thấp nhất.',
                },
                'if_changed': {
                    'en': 'The list can include bands with a smaller difference too. Read the percentage beside the band you want to check.',
                    'vi': 'Danh sách còn có thể gồm những khoảng lương có mức chênh lệch nhỏ hơn. Bạn đọc tỷ lệ bên cạnh đúng khoảng lương cần xem.',
                },
                'note': {
                    'en': 'The figures use what people earn. The maximum and minimum drawn on the band are the company’s intended range and can be different.',
                    'vi': 'Các số liệu ở đây dùng lương nhân viên đang hưởng. Mức tối đa và tối thiểu vẽ trên khoảng lương là giới hạn công ty đặt ra nên có thể khác.',
                },
            },
        ],
        'actions': [],
        'station': 'paybands',
    },
    'payreview': {
        'model': None,
        'templates': [_XML],
        'purpose': {
            'en': "Run the yearly pay review inside a budget, calibrate it, and "
                  "take it through approval; single pay changes sit beside it.",
            'vi': "Chạy đợt xét lương hằng năm trong một ngân sách, cân chỉnh, rồi "
                  "đưa đi phê duyệt; các thay đổi lương lẻ nằm cạnh đó.",
        },
        'path': {'tag': 'pb_people_hub', 'lens': 'pay'},
        'before': [
            {'screen': 'paybands',
             'why': {'en': "Set the pay bands first; the review checks pay against them.",
                     'vi': "Đặt các khoảng lương trước; đợt xét lương đối chiếu lương "
                           "với chúng."}},
        ],
        'after': [
            {'screen': 'approvals',
             'why': {'en': "Each approval step decides in the one approvals inbox.",
                     'vi': "Mỗi bước phê duyệt được quyết định trong hộp phê duyệt "
                           "duy nhất."}},
        ],
        'fields': [
            {
                'key': 'budget', 'derived': True,
                'column': {'en': "Budget", 'vi': "Ngân sách"},
                'from': _PY + ':_card',
                'how': {
                    'en': 'The review adds up a full year of each proposed monthly pay change. If the review has a budget, it shows that total beside the amount set aside.',
                    'vi': 'Đợt xét lương cộng phần thay đổi lương tháng của từng người cho cả một năm. Nếu đợt xét có ngân sách, bạn sẽ thấy số tổng bên cạnh khoản tiền đã dành cho đợt này.',
                },
                'if_changed': {
                    'en': 'Changing a proposed monthly rise can change the annual total. If it takes the review over its budget, check What stops approval to see how much needs attention.',
                    'vi': 'Đổi mức tăng lương tháng đề nghị có thể làm thay đổi số tổng cả năm. Nếu tổng vượt ngân sách, bạn xem Điều gì chặn duyệt để biết số tiền vượt.',
                },
                'anchor': 'pp-meters',
                # PLAINWORDS P2a — plain help (tone B).
                'plain': {
                    'en': "A pay review is the once-a-year job of deciding who gets a pay rise, and how "
                          "much. A rise is the extra money a person will earn each month from now on.\n\n"
                          "The budget is the money your company has set aside for all the rises "
                          "together, for one year. You type it when you start the review, in Budget for "
                          "the year.\n\nThis bar shows how much of that money the rises use up. For each "
                          "person, the system takes the extra pay per month and counts it twelve times, "
                          "because a rise is paid every month of the year. Then it adds everyone up. The "
                          "bar fills as you add or raise rises. If it goes past the budget, it turns "
                          "red.",
                    'vi': "Đợt xét lương là công việc mỗi năm một lần để quyết định ai được tăng lương "
                          "và tăng bao nhiêu. Mức tăng là số tiền một người sẽ được nhận thêm mỗi tháng "
                          "kể từ đó.\n\nNgân sách là số tiền công ty bạn dành riêng cho tất cả các mức "
                          "tăng cộng lại, trong một năm. Bạn nhập con số này khi bắt đầu đợt xét lương, ở "
                          "ô Ngân sách cả năm.\n\nThanh này cho thấy các mức tăng đã dùng hết bao nhiêu "
                          "trong số tiền đó. Với mỗi người, hệ thống lấy phần lương tăng thêm mỗi tháng "
                          "và nhân với mười hai, vì mức tăng được trả mỗi tháng trong năm. Rồi hệ thống "
                          "cộng tất cả mọi người lại. Thanh đầy dần khi bạn thêm hoặc nâng các mức tăng. "
                          "Nếu vượt ngân sách, thanh chuyển sang màu đỏ.",
                },
                'example': {
                    'en': "The review for Payobook Logistics has a budget for the year of 120,000,000 ₫. "
                          "Minh earns 20,000,000 ₫ a month. You give Minh a rise of 5%, which is "
                          "1,000,000 ₫ more a month, so 12,000,000 ₫ over a year. When you add up "
                          "everyone's rises, they come to 132,000,000 ₫ a year. The bar shows \"132M ₫ "
                          "of 120M ₫\" and is full. Over budget appears under What stops approval, "
                          "saying the review proposes 12,000,000 ₫ more than its budget.",
                    'vi': "Đợt xét lương của Payobook Logistics có ngân sách cả năm là 120.000.000 ₫. "
                          "Minh có lương 20.000.000 ₫ một tháng. Bạn cho Minh tăng 5%, tức là thêm "
                          "1.000.000 ₫ mỗi tháng, nên một năm là 12.000.000 ₫. Khi cộng mức tăng của mọi "
                          "người lại, tổng là 132.000.000 ₫ một năm. Thanh hiện \"132triệu ₫ trên "
                          "120triệu ₫\" và đã đầy. Mục Vượt ngân sách hiện trong Điều gì chặn duyệt, cho biết "
                          "đợt xét lương đề xuất nhiều hơn ngân sách 12.000.000 ₫.",
                },
                'note_kind': 'know',
                'note': {
                    'en': "The bar counts each rise for a full twelve months, even when the new pay "
                          "starts part of the way through the year. It also counts the rise in wages "
                          "only, not any extra insurance the company pays on top. If no budget was typed "
                          "when the review was started, you see only the total, with nothing to compare "
                          "it against.",
                    'vi': "Thanh này tính mỗi mức tăng đủ mười hai tháng, kể cả khi lương mới bắt đầu "
                          "từ giữa năm. Nó cũng chỉ tính phần lương tăng thêm, không tính khoản bảo hiểm "
                          "công ty phải đóng thêm. Nếu lúc bắt đầu đợt xét lương không nhập ngân sách, "
                          "bạn chỉ thấy con số tổng, không có gì để so sánh.",
                },
            },
            {
                'key': 'fairness', 'derived': True,
                'column': {'en': "Fairness", 'vi': "Công bằng"},
                'from': _PY + ':open_review',
                'how': {
                    'en': 'The review compares the middle pay of women and men using today’s pay, then repeats the comparison using the proposed pay. It compares people within levels where available, or within jobs when there are no levels.',
                    'vi': 'Hệ thống so sánh mức lương ở giữa của nữ và nam theo lương hiện tại, rồi so lại theo lương đề nghị. Hệ thống so những người cùng cấp bậc nếu có cấp bậc, hoặc cùng vị trí nếu chưa có cấp bậc.',
                },
                'if_changed': {
                    'en': 'After a proposal changes, read the sentence again to see whether the measured gap grows, shrinks or stays about the same.',
                    'vi': 'Sau khi đề nghị thay đổi, bạn đọc lại nhận xét để biết chênh lệch đo được tăng lên, thu hẹp hay gần như giữ nguyên.',
                },
                'anchor': 'pp-meters',
                # PLAINWORDS P2a — plain help (tone B).
                'plain': {
                    'en': "This line answers one question: are women paid less than men for the same "
                          "work, and will this review make that better or worse? The difference is "
                          "called the pay gap. It is written as a percentage.\n\nThe system compares "
                          "women and men at the same level. A level is a step in your pay bands, which "
                          "are the lowest-to-highest pay your company has set for a kind of job. If you "
                          "have no pay bands yet, it compares women and men in the same job instead. In "
                          "each group it takes the middle pay of the women and the middle pay of the men. "
                          "Middle pay means: line everyone up from lowest to highest pay and take the "
                          "person in the middle.\n\nIt works the gap out twice: once with today's pay "
                          "and once with the new pay this review proposes. The sentence then tells you "
                          "whether the review narrows the gap, widens it, or leaves it where it is.",
                    'vi': "Dòng này trả lời một câu hỏi: phụ nữ có được trả lương thấp hơn nam giới cho "
                          "cùng một công việc không, và đợt xét lương này làm điều đó tốt lên hay tệ đi? "
                          "Phần chênh lệch đó gọi là chênh lệch lương. Nó được ghi bằng phần trăm.\n\nHệ "
                          "thống so sánh phụ nữ và nam giới ở cùng một bậc. Bậc là một nấc trong các "
                          "khoảng lương của bạn, tức là mức lương thấp nhất đến cao nhất công ty đặt cho "
                          "một loại công việc. Nếu bạn chưa có khoảng lương, hệ thống so sánh phụ nữ và "
                          "nam giới trong cùng một chức danh. Trong mỗi nhóm, hệ thống lấy mức lương ở "
                          "giữa của phụ nữ và mức lương ở giữa của nam giới. Mức lương ở giữa nghĩa là: "
                          "xếp mọi người từ lương thấp nhất đến cao nhất rồi lấy người đứng ở giữa.\n\n"
                          "Hệ thống tính chênh lệch hai lần: một lần với lương hiện tại, một lần với lương "
                          "mới mà đợt xét lương này đề xuất. Câu hiển thị sẽ cho bạn biết đợt xét lương "
                          "thu hẹp chênh lệch, nới rộng nó, hay giữ nguyên.",
                },
                'example': {
                    'en': "At level 3 of Payobook Logistics there are 5 women and 5 men. No other level "
                          "has enough people to compare. Today the "
                          "middle pay of the women is 18,000,000 ₫ and of the men 20,000,000 ₫. The "
                          "women earn 2,000,000 ₫ less, which is 10% of the men's 20,000,000 ₫. In the "
                          "review you give the women bigger rises, and their middle pay becomes "
                          "19,000,000 ₫. The men's stays at 20,000,000 ₫. Now the gap is 5%. The line "
                          "says: \"This review narrows the gap in Payobook Logistics from 10.0% to "
                          "5.0%.\"",
                    'vi': "Ở bậc 3 của Payobook Logistics có 5 phụ nữ và 5 nam giới. Không bậc nào khác "
                          "đủ người để so sánh. Hiện nay mức lương "
                          "ở giữa của phụ nữ là 18.000.000 ₫, của nam giới là 20.000.000 ₫. Phụ nữ nhận "
                          "ít hơn 2.000.000 ₫, tức là 10% so với 20.000.000 ₫ của nam giới. Trong đợt xét "
                          "lương, bạn cho phụ nữ mức tăng cao hơn, và mức lương ở giữa của họ thành "
                          "19.000.000 ₫. Của nam giới vẫn là 20.000.000 ₫. Giờ chênh lệch là 5%. Dòng này "
                          "ghi: \"Đợt xét lương này thu hẹp chênh lệch ở Payobook Logistics từ 10.0% "
                          "thành 5.0%.\"",
                },
                'note_kind': 'know',
                'note': {
                    'en': "A group is only compared when it has at least 5 women and 5 men, because a "
                          "gap measured on fewer people is not reliable. Smaller groups are left out. "
                          "If no group is big enough, the line says there are not enough people with a "
                          "recorded sex to measure the gap fairly. The sex is the one written on each "
                          "employee's record. This line looks at women and men only. It does not check "
                          "any other kind of fairness.",
                    'vi': "Một nhóm chỉ được so sánh khi có ít nhất 5 phụ nữ và 5 nam giới, vì chênh "
                          "lệch đo trên ít người hơn thì không đáng tin. Các nhóm nhỏ hơn bị bỏ qua. Nếu "
                          "không nhóm nào đủ lớn, dòng này báo không đủ người có giới tính trên hồ sơ để "
                          "đo chênh lệch một cách công bằng. Giới tính là giới tính ghi trên hồ sơ của mỗi "
                          "nhân viên. Dòng này chỉ xét phụ nữ và nam giới. Nó không kiểm tra kiểu công "
                          "bằng nào khác.",
                },
            },
            {
                'key': 'blockers', 'derived': True,
                'target': '.pay-h',
                'column': {'en': "What stops approval", 'vi': "Điều gì chặn duyệt"},
                'from': _PY + ':_blockers',
                'how': {
                    'en': 'The box groups blocking issues of the same kind. Beside each kind you see the number of affected rows and one example. Going over the review budget appears separately.',
                    'vi': 'Mục này gộp các vấn đề cùng loại đang chặn phê duyệt. Bên cạnh mỗi loại có số dòng bị ảnh hưởng và một ví dụ. Nếu tổng vượt ngân sách, hệ thống hiện riêng phần vượt.',
                },
                'if_changed': {
                    'en': 'Correct each affected proposal, then check the list again. Clearing the last problem means that issue no longer holds up the review. Sending it still requires a separate action.',
                    'vi': 'Bạn sửa từng đề nghị bị ảnh hưởng rồi kiểm tra lại danh sách. Khi vấn đề cuối cùng đã được xử lý, đợt xét không còn bị chặn vì vấn đề đó. Bạn vẫn cần chọn gửi duyệt.',
                },
                'anchor': 'pp-stops',
                # PLAINWORDS P2a — plain help (tone B).
                'plain': {
                    'en': "This box lists what must be fixed before the review can go to the people who "
                          "approve it. While anything is listed here, Send for approval will not go "
                          "through. When nothing is wrong, the box is not shown at all.\n\nA review has "
                          "limits, which are rules your company has set for rises. For example: nobody "
                          "rises by more than a set percentage, or nobody ends up paid above the top of "
                          "their pay band. Each limit is set either to stop the review or only to show a "
                          "warning. Only the limits that stop the review are listed here.\n\nEach item "
                          "says how many rows break that limit, with one of the rows written out as a "
                          "plain sentence. A row is one person in the review. If the rises together cost "
                          "more than the budget, an item called Over budget is listed too.",
                    'vi': "Ô này liệt kê những gì phải sửa trước khi đợt xét lương được gửi tới những "
                          "người duyệt nó. Khi còn mục nào ở đây, Gửi duyệt sẽ không thực hiện được. Khi "
                          "không có gì sai, ô này không hiện ra.\n\nMột đợt xét lương có các giới hạn, tức "
                          "là quy tắc công ty bạn đặt cho các mức tăng. Ví dụ: không ai được tăng quá một "
                          "tỷ lệ phần trăm nhất định, hoặc không ai được trả cao hơn mức trên cùng của "
                          "khoảng lương của mình. Mỗi giới hạn được đặt để chặn đợt xét lương, hoặc chỉ "
                          "để hiện cảnh báo. Chỉ những giới hạn chặn đợt xét lương mới được liệt kê ở "
                          "đây.\n\nMỗi mục cho biết có bao nhiêu dòng vi phạm giới hạn đó, kèm một dòng "
                          "được viết ra thành một câu dễ hiểu. Một dòng là một người trong đợt xét lương. "
                          "Nếu tổng các mức tăng tốn nhiều hơn ngân sách, một mục tên Vượt ngân sách cũng "
                          "được liệt kê.",
                },
                'example': {
                    'en': "Your company's limit says nobody rises by more than 10%, and it is set to "
                          "stop the review. You gave Lan 12%, Hà 15% and Bình 11%. The box shows \"3 "
                          "rows\" with the sentence \"12% is above the 10% this review allows.\" You "
                          "lower all three rises to 10%. The item disappears, and you can press Send for "
                          "approval.",
                    'vi': "Giới hạn của công ty bạn là không ai được tăng quá 10%, và giới hạn này được "
                          "đặt để chặn đợt xét lương. Bạn đã cho Lan tăng 12%, Hà 15% và Bình 11%. Ô này "
                          "hiện \"3 dòng\" kèm câu \"12% cao hơn mức 10% mà đợt xét lương này cho phép.\" "
                          "Bạn hạ cả ba mức tăng xuống 10%. Mục đó biến mất, và bạn có thể bấm Gửi duyệt.",
                },
                'note_kind': 'do',
                'note': {
                    'en': "In the list of people, filter on Stops approval to see every person behind "
                          "an item, not just the one written out. Change their rises until they fit the "
                          "limit. For Over budget, lower some rises until the total fits inside the "
                          "budget. Then press Send for approval again.",
                    'vi': "Trong danh sách người, lọc theo Chặn duyệt để xem mọi người nằm sau một mục, "
                          "không chỉ người được viết ra. Đổi mức tăng của họ cho tới khi nằm trong giới hạn. Với "
                          "Vượt ngân sách, hãy giảm bớt vài mức tăng cho tới khi tổng nằm trong ngân "
                          "sách. Rồi bấm Gửi duyệt lại.",
                },
            },
            {
                'key': 'scores', 'derived': True,
                'column': {'en': "Scores", 'vi': "Điểm đánh giá"},
                'from': _PY + ':open_review',
                'how': {
                    'en': 'This counts people whose review row has no performance score. When the usual guidance is applied to an unscored row, it uses the middle rating to suggest a rise.',
                    'vi': 'Mục này đếm những người chưa có điểm đánh giá trong đợt xét. Khi áp dụng hướng dẫn thông thường cho dòng chưa có điểm, hệ thống dùng mức đánh giá ở giữa để đề xuất mức tăng.',
                },
                'if_changed': {
                    'en': 'When checking who still needs a score, read the filters as well. Once the filter counts have loaded, the number follows the other filters on the worksheet.',
                    'vi': 'Khi kiểm tra ai còn thiếu điểm, bạn xem cả bộ lọc. Sau khi hệ thống tính xong số lượng theo bộ lọc, con số này sẽ theo các bộ lọc khác trên bảng.',
                },
                'anchor': 'pp-meters',
                # PLAINWORDS P2a — plain help (tone B).
                'plain': {
                    'en': "A score says how well a person did this year, for example Needs support, "
                          "Doing well or Outstanding. Usually their manager gives it.\n\nThe review uses "
                          "the score to suggest each person's rise. It does this with the guidance, a "
                          "table your company sets up. The table gives a suggested rise for each score, "
                          "and for where the person's pay sits in their pay band today.\n\nThis line "
                          "appears only when some people have no score yet. It tells you how many. For "
                          "them the guidance used the middle score, so their suggested rise is only a "
                          "stand-in until someone scores them. Each of these people also has a note on "
                          "their row.",
                    'vi': "Điểm đánh giá cho biết một người đã làm việc tốt đến đâu trong năm, ví dụ Cần "
                          "hỗ trợ, Làm tốt hay Xuất sắc. Thường thì người quản lý của họ chấm điểm.\n\n"
                          "Đợt xét lương dùng điểm này để gợi ý mức tăng cho từng người. Việc này dựa vào "
                          "Hướng dẫn, một bảng công ty bạn thiết lập. Bảng cho một mức tăng gợi ý theo "
                          "từng điểm, và theo vị trí lương hiện tại của người đó trong khoảng lương của "
                          "họ.\n\nDòng này chỉ hiện khi còn người chưa có điểm. Nó cho biết có bao nhiêu "
                          "người như vậy. Với họ, Hướng dẫn đã dùng điểm ở giữa, nên mức tăng gợi ý của họ "
                          "chỉ là tạm thời cho tới khi có người chấm điểm. Dòng của mỗi người này cũng có "
                          "một ghi chú.",
                },
                'example': {
                    'en': "The review has 40 people. Chi, Dũng and Giang have no score, so the line says "
                          "\"3 people have not been scored, so the guidance used the middle for them.\" "
                          "The guidance treated all three as Doing well, and suggested 5% each. Chi's "
                          "manager then scores Chi as Outstanding. The system looks up the guidance "
                          "again. In your table that is 8%, so Chi's rise changes to 8%, and the line "
                          "now says 2 people.",
                    'vi': "Đợt xét lương có 40 người. Chi, Dũng và Giang chưa có điểm, nên dòng này ghi "
                          "\"3 người chưa được chấm điểm, nên hướng dẫn đã dùng mức giữa cho họ.\" Hướng "
                          "dẫn coi cả ba người là Làm tốt và gợi ý mỗi người tăng 5%. Sau đó người quản "
                          "lý của Chi chấm Chi là Xuất sắc. Hệ thống tra lại Hướng dẫn. Trong bảng của "
                          "bạn, mức đó là 8%, nên mức tăng của Chi đổi thành 8%, và dòng này giờ ghi 2 "
                          "người.",
                },
                'note_kind': 'mistake',
                'note': {
                    'en': "Typing rises by hand before the scores are in. When a person gets a score, "
                          "their row goes back to the rise the guidance suggests, and a rise you typed "
                          "on that row is replaced. Paste scores and Read scores in do this for every row "
                          "at once. So add all the scores first, and change rises by hand afterwards.",
                    'vi': "Nhập mức tăng bằng tay trước khi có điểm. Khi một người được chấm điểm, dòng "
                          "của họ quay về mức tăng mà Hướng dẫn gợi ý, và mức tăng bạn đã nhập ở dòng đó "
                          "bị thay thế. Dán điểm đánh giá và Đọc điểm đánh giá vào làm việc này cho mọi "
                          "dòng cùng lúc. Vì vậy hãy thêm hết điểm trước, rồi mới đổi mức tăng bằng tay.",
                },
            },
        ],
        'actions': [
            {'label': {'en': "New review", 'vi': "Đợt xét lương mới"},
             'method': 'pb.pay.reviews.create_review',
             'effect': {'en': "Starts a review with a suggested rise already on "
                              "every row. Nothing is paid until it is applied.",
                        'vi': "Bắt đầu một đợt xét lương với mức tăng gợi ý sẵn ở "
                              "mọi dòng. Chưa có gì được trả cho đến khi áp dụng."},
             'writes': True},
            {'label': {'en': "Set up guidance", 'vi': "Thiết lập hướng dẫn"},
             'method': 'pb.pay.reviews.make_default_guidance',
             'effect': {'en': "Creates the default table of suggested rises, which "
                              "you can then edit.",
                        'vi': "Tạo bảng mức tăng gợi ý mặc định, sau đó bạn có thể "
                              "chỉnh sửa."},
             'writes': True},
            {'label': {'en': "Send for approval", 'vi': "Gửi duyệt"},
             'method': 'pb.pay.reviews.act',
             'effect': {'en': "Sends the review to HR, the first approval step. "
                              "Clear what stops approval before you press it.",
                        'vi': "Gửi đợt xét lương cho nhân sự, bước phê duyệt đầu "
                              "tiên. Hãy xử lý điều chặn duyệt trước khi bấm."},
             'writes': True},
            {'label': {'en': "Apply", 'vi': "Áp dụng"},
             'method': 'pb.pay.reviews.apply',
             'effect': {'en': "Writes the approved new pay onto the contracts. You "
                              "can take it back for a short time afterwards.",
                        'vi': "Ghi mức lương mới đã duyệt vào các hợp đồng. Sau đó "
                              "bạn có thể lấy lại trong một thời gian ngắn."},
             'writes': True},
            {'label': {'en': "Take it back", 'vi': "Lấy lại"},
             'method': 'pb.pay.reviews.undo',
             'effect': {'en': "Puts the old pay back on the contracts, while the "
                              "time allowed has not run out.",
                        'vi': "Trả mức lương cũ về các hợp đồng, khi thời gian cho "
                              "phép chưa hết."},
             'writes': True},
        ],
        'right_now': None,
        'station': 'payreview',
        'tasks': ['sc_payreview'],
        'terms': ['payReview', 'calibration', 'payBand', 'inTheBand'],
    },
}
