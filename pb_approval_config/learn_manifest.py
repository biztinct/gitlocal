# -*- coding: utf-8 -*-
"""LEARNREV P1 — screen manifest for Home › Approvals (the one inbox).

Read by pb_learn's guide; never imported by this module. Plain data only.
Labels, help texts and choice labels come from the request's own fields
(`biz.approval.request`, `fields_get()`); what is written here is purpose, how
a value is filled, who reads it (file:function, checked by the truth gate) and
what changing it does — every sentence in English and Vietnamese.
"""

_INBOX = 'pb_approval_config/static/src/xml/inbox.xml'
_INBOX_JS = 'pb_approval_config/static/src/js/inbox.js'
_DRAWER_JS = 'pb_approval_config/static/src/js/request_drawer.js'
_FACADE = 'pb_approval_config/models/inbox_facade.py'
_DESK_WORDS = 'pb_payai_desk/static/src/js/desk_words.js'
_MATRIX = 'pb_approval_config/static/src/xml/matrix_room.xml'
_MATRIX_JS = 'pb_approval_config/static/src/js/matrix_room.js'
_SENTENCE_JS = 'pb_approval_config/static/src/js/sentence.js'
_MATRIX_PY = 'pb_approval_config/models/matrix_facade.py'

MANIFESTS = {
    'approvals': {
        'model': 'biz.approval.request',
        'templates': [_INBOX, _INBOX_JS, _DRAWER_JS, _DESK_WORDS],
        'purpose': {
            'en': "Decide everything that is waiting for a sign-off, pay runs "
                  "included, each with the route it travels.",
            'vi': "Quyết định mọi thứ đang chờ phê duyệt, kể cả đợt lương, mỗi yêu "
                  "cầu kèm lộ trình nó đi qua.",
        },
        'path': {'tag': 'pb_home_hub', 'lens': 'approvals'},
        'before': [
            {'screen': 'payruns',
             'why': {'en': "A pay run arrives here when someone submits it for "
                           "approval.",
                     'vi': "Một đợt lương đến đây khi có người gửi nó đi phê duyệt."}},
        ],
        'after': [
            {'screen': 'payruns',
             'why': {'en': "An approved run moves to Done on the Runs board, ready "
                           "to pay.",
                     'vi': "Đợt lương đã duyệt chuyển sang Hoàn tất trên bảng Các đợt "
                           "lương, sẵn sàng chi trả."}},
        ],
        'fields': [
            {
                'key': 'state', 'field': 'state',
                'labels': [{'en': 'Awaiting your approval', 'vi': 'Chờ bạn phê duyệt'}, {'en': 'Stuck', 'vi': 'Đang kẹt'}, {'en': 'Sent back', 'vi': 'Đã trả lại'}, {'en': 'Done', 'vi': 'Hoàn tất'}, {'en': 'Approved', 'vi': 'Đã duyệt'}, {'en': 'Turned down', 'vi': 'Đã từ chối'}, {'en': 'Withdrawn', 'vi': 'Đã thu hồi'}],
                'info': False,
                'column': {'en': "Waiting for a decision", 'vi': "Đang chờ quyết định"},
                'filled_by': {
                    'en': "This tells you where the request has got to since it was sent in. "
                          "It changes as the people on its approval route make decisions. An "
                          "approval route is the order in which people are asked to decide.",
                    'vi': "Dòng này cho biết yêu cầu đang ở đâu kể từ khi được gửi đi. Trạng "
                          "thái thay đổi khi những người trên lộ trình phê duyệt đưa ra quyết "
                          "định. Lộ trình là thứ tự những người được hỏi ý kiến.",
                },
                # PLAINWORDS P2a: choices_when (all eight states) is with the plain help below.
                'used_by': [
                    {'label': {'en': '“Waiting on you” lists a pay run when the current approval step needs your decision.',
                               'vi': 'Mục “Đang chờ bạn” liệt kê đợt lương khi đến lượt bạn quyết định ở bước duyệt hiện tại.'},
                     'ref': 'pb_payruns/models/hr_payslip_run.py:_pb_runs_awaiting'},
                    {'label': {'en': 'The pay run card shows which approval step it has reached and who can decide next.',
                               'vi': 'Thẻ đợt lương cho biết yêu cầu đã đến bước duyệt nào và ai có thể quyết định tiếp theo.'},
                     'ref': 'pb_payruns/models/pb_payruns.py:_approval_chip_data'},
                    {'label': {'en': 'The pay run shows the status of its most recent approval request.',
                               'vi': 'Đợt lương hiển thị trạng thái của yêu cầu phê duyệt gần nhất.'},
                     'ref': 'biz_approval_workflow/models/adapter.py:_compute_approval'},
                    {'label': {'en': 'After Compute, you can see whether the pay data file is waiting for approval and who holds it.',
                               'vi': 'Sau khi chọn Tính lương, bạn có thể xem tệp dữ liệu lương có đang chờ duyệt hay không và ai đang giữ yêu cầu.'},
                     'ref': 'pb_payrun_wizard/models/pb_payrun_wizard.py:_batch_route'},
                ],
                'if_changed': {
                    'en': "Read the status before deciding what to do. If a request is "
                          "waiting for your decision, open it to see the actions available to "
                          "you.",
                    'vi': "Bạn đọc trạng thái trước khi quyết định cần làm gì. Nếu yêu cầu "
                          "đang chờ bạn quyết định, hãy mở yêu cầu để xem mình có thể làm gì.",
                },
                'anchor': 'ai-card',
                # PLAINWORDS P2a — plain help (tone B).
                'plain': {
                    'en': "Some things in Payobook need a yes from someone before they happen. A "
                          "pay run is one of them. Asking for that yes is called a request. "
                          "Saying yes is called approving it, and the person who decides is the "
                          "one who approves.\n\nThis screen is the one place where those "
                          "requests wait. Each card is one request. The small label on the card "
                          "tells you where it has got to: waiting for a decision, sent back, "
                          "turned down, stuck, or done.\n\nYou do not set this label. It changes "
                          "by itself when someone decides, sends the request back, or takes it "
                          "back.",
                    'vi': "Có những việc trong Payobook cần một người đồng ý trước khi được thực "
                          "hiện. Đợt lương là một ví dụ. Việc xin cái gật đầu đó gọi là một yêu "
                          "cầu. Đồng ý gọi là phê duyệt, và người quyết định là người phê "
                          "duyệt.\n\nMàn hình này là nơi duy nhất các yêu cầu đó nằm chờ. Mỗi "
                          "thẻ là một yêu cầu. Nhãn nhỏ trên thẻ cho bạn biết yêu cầu đã đi đến "
                          "đâu: đang chờ quyết định, bị trả lại, bị từ chối, đang kẹt, hay đã "
                          "hoàn tất.\n\nBạn không tự đặt nhãn này. Nó tự thay đổi khi có người "
                          "quyết định, trả lại yêu cầu, hoặc thu hồi nó.",
                },
                'example': {
                    'en': "On 26 December 2026 Chi presses Submit for approval on the December "
                          "pay run. A card for it appears here, waiting for a decision. On the "
                          "27th Minh, the finance manager, opens the card and presses Approve. "
                          "Minh was the last person who had to decide, so the card now says "
                          "Done. On the Pay runs board the pay run is Done too.",
                    'vi': "Ngày 26/12/2026, Chi bấm Gửi để phê duyệt cho đợt lương tháng 12. Một "
                          "thẻ cho đợt lương đó hiện ra ở đây, đang chờ quyết định. Ngày 27, "
                          "Minh, trưởng phòng tài chính, mở thẻ và bấm Phê duyệt. Minh là người "
                          "cuối cùng cần quyết định, nên thẻ giờ ghi Hoàn tất. Trên bảng Các đợt "
                          "lương, đợt lương cũng chuyển sang Hoàn tất.",
                },
                'choices_when': {
                    'draft': {
                        'en': "The request has been made but not sent in yet, so nobody has been "
                              "asked.",
                        'vi': "Yêu cầu đã được tạo nhưng chưa được gửi đi, nên chưa ai được hỏi.",
                    },
                    'pending': {
                        'en': "Someone still has to say yes or no. The card shows who it is "
                              "waiting for. If it is you, the card says Awaiting your approval.",
                        'vi': "Vẫn còn người cần đồng ý hoặc từ chối. Thẻ cho biết đang chờ ai. "
                              "Nếu là bạn, thẻ ghi Chờ bạn phê duyệt.",
                    },
                    'approved': {
                        'en': "Everyone has said yes, but the change has not been made yet. This "
                              "usually lasts only a moment. If it stays, the change could not be "
                              "made, and the request says why.",
                        'vi': "Mọi người đã đồng ý, nhưng thay đổi chưa được thực hiện. Thường "
                              "việc này chỉ kéo dài trong chốc lát. Nếu nó cứ nằm đó, tức là "
                              "thay đổi không thực hiện được, và yêu cầu sẽ cho biết lý do.",
                    },
                    'applied': {
                        'en': "Everyone has said yes and the change has been made. A pay run is "
                              "now Done.",
                        'vi': "Mọi người đã đồng ý và thay đổi đã được thực hiện. Đợt lương giờ "
                              "ở trạng thái Hoàn tất.",
                    },
                    'returned': {
                        'en': "Someone sent it back to the person who sent it in, with a note on "
                              "what to change. A pay run becomes a draft again, so it can be "
                              "corrected and sent in again.",
                        'vi': "Có người đã trả lại cho người gửi, kèm ghi chú về điều cần sửa. "
                              "Đợt lương trở lại thành bản nháp, để có thể sửa rồi gửi lại.",
                    },
                    'rejected': {
                        'en': "Someone said no. The request is closed for good. A pay run "
                              "becomes Rejected, which means it is thrown away.",
                        'vi': "Có người đã nói không. Yêu cầu bị đóng hẳn. Đợt lương chuyển sang "
                              "Đã từ chối, nghĩa là nó bị bỏ đi.",
                    },
                    'cancelled': {
                        'en': "The person who sent it in took it back before the decision was "
                              "finished. A pay run goes back to Draft.",
                        'vi': "Người gửi đã thu hồi yêu cầu trước khi việc quyết định xong. Đợt "
                              "lương trở về Nháp.",
                    },
                    'blocked': {
                        'en': "The request cannot move, because one of its steps has nobody to "
                              "decide it. The card says what is missing. Once that is set up, it "
                              "can carry on without being sent in again.",
                        'vi': "Yêu cầu không đi tiếp được, vì một bước của nó không có ai để "
                              "quyết định. Thẻ cho biết còn thiếu gì. Khi chỗ đó được thiết lập "
                              "xong, yêu cầu có thể đi tiếp mà không cần gửi lại.",
                    },
                },
                'note_kind': 'mistake',
                'note': {
                    'en': "Waiting for a Stuck request to sort itself out. It does not move by "
                          "itself. Someone who sets up approvals must name the missing person, "
                          "then open the request and press Try again now it is set up.",
                    'vi': "Chờ một yêu cầu Đang kẹt tự hết kẹt. Nó không tự đi tiếp. Người thiết "
                          "lập phê duyệt phải ghi tên người còn thiếu, rồi mở yêu cầu và bấm Thử "
                          "lại, giờ đã thiết lập xong.",
                },
            },
            {
                'key': 'sent_in_by', 'field': 'submitter_uid',
                'column': {'en': "sent in by", 'vi': "người gửi"},
                'filled_by': {
                    'en': "This is the person who submitted this request. On a pay run, it is "
                          "the person who pressed Submit for approval. It can be someone "
                          "other than the person now being asked to approve it.",
                    'vi': "Đây là người đã gửi yêu cầu. Với đợt lương, đó là người đã bấm Gửi "
                          "để phê duyệt. Người gửi có thể khác với người hiện được mời duyệt.",
                },
                'used_by': [
                    {'label': {'en': 'Home looks for the person who submitted the open request. If it cannot find a name, it shows who last changed the run.',
                               'vi': 'Trang chủ tìm người đã gửi yêu cầu đang mở. Nếu không tìm được tên, trang sẽ hiện người sửa đợt lương gần nhất.'},
                     'ref': 'pb_dashboard/models/home_data.py:_home_submitter'},
                    {'label': {'en': 'The approval history starts with the person who sent the request and the time they sent it.',
                               'vi': 'Lịch sử phê duyệt bắt đầu bằng tên người gửi yêu cầu và thời điểm họ gửi.'},
                     'ref': 'biz_approval_workflow/models/chain_shim.py:_chain_trail'},
                ],
                'if_changed': {
                    'en': "The sender’s name stays with this request as it passes from one "
                          "person to the next. Look at Waiting for to find out whose decision "
                          "is needed now.",
                    'vi': "Tên người gửi vẫn đi cùng yêu cầu khi yêu cầu chuyển từ người này "
                          "sang người khác. Bạn xem mục Đang chờ để biết hiện cần ai quyết "
                          "định.",
                },
                'anchor': 'ai-card',
                # PLAINWORDS P2a — plain help (tone B).
                'plain': {
                    'en': "The name of the person who asked for the approval, and when they did "
                          "it. To send something in means to pass it on to be checked. For a pay "
                          "run, this is the person who pressed Submit for approval.\n\nYou see "
                          "it on every card, in the line under the title. Only this person, or "
                          "someone who looks after approvals, can take the request back while it "
                          "is still waiting.",
                    'vi': "Tên người đã xin phê duyệt, và thời điểm họ gửi. Gửi một việc đi "
                          "nghĩa là chuyển nó cho người khác kiểm tra. Với đợt lương, đây là "
                          "người đã bấm Gửi để phê duyệt.\n\nBạn thấy thông tin này trên mọi "
                          "thẻ, ở dòng dưới tiêu đề. Chỉ người này, hoặc người phụ trách phê "
                          "duyệt, mới thu hồi được yêu cầu khi nó còn đang chờ.",
                },
                'example': {
                    'en': "Chi prepares the December pay run and presses Submit for approval on "
                          "26 December 2026. The line under the card's title then reads \"sent "
                          "in by Chi\", followed by when she did it.",
                    'vi': "Chi chuẩn bị đợt lương tháng 12 và bấm Gửi để phê duyệt vào ngày "
                          "26/12/2026. Dòng dưới tiêu đề của thẻ khi đó ghi \"người gửi Chi\", "
                          "kèm thời điểm Chi gửi.",
                },
                'note_kind': 'know',
                'note': {
                    'en': "If you sent something in by mistake, open it and press Withdraw it "
                          "while it is still waiting. A pay run goes back to Draft, and you can "
                          "send it in again later.",
                    'vi': "Nếu bạn lỡ gửi nhầm, hãy mở yêu cầu và bấm Thu hồi khi nó còn đang "
                          "chờ. Đợt lương trở về Nháp, và bạn có thể gửi lại sau.",
                },
            },
            {
                'key': 'due', 'field': 'due_at',
                'column': {'en': "Due", 'vi': "Hạn"},
                'filled_by': {
                    'en': "When the current step has a deadline, you see it here. It tells "
                          "the approver, the person who decides at this step, when the "
                          "decision is due.",
                    'vi': "Nếu bước hiện tại có hạn xử lý, hạn đó hiện ở đây để người duyệt "
                          "biết khi nào cần đưa ra quyết định.",
                },
                'used_by': [
                    {'label': {'en': 'When a reminder creates a task, the task uses the request’s due date. If the request has no due date, the task is due that day.',
                               'vi': 'Khi lời nhắc tạo việc cần làm, hạn của việc đó là ngày đến hạn của yêu cầu. Nếu yêu cầu chưa có hạn, việc đó đến hạn ngay trong ngày.'},
                     'ref': 'biz_approval_workflow/models/outbox.py:_deliver'},
                ],
                'if_changed': {
                    'en': "You can read the deadline here. When the request moves to another "
                          "step, check again because that step can have its own deadline.",
                    'vi': "Bạn có thể xem hạn xử lý ở đây. Khi yêu cầu chuyển sang bước khác, "
                          "hãy xem lại vì bước đó có thể có hạn riêng.",
                },
                'anchor': 'ai-card',
                # PLAINWORDS P2a — plain help (tone B).
                'plain': {
                    'en': "The date by which the step the request is on now should be decided. A "
                          "step is one stop on the request's way, such as \"HR lead\" or "
                          "\"Finance approver\".\n\nNot every step has a date. Your company "
                          "decides this when it sets up the route, so many cards show no Due at "
                          "all.\n\nWhen the date has passed and nobody has decided, the date "
                          "turns red. The people who must decide then get a reminder. If it is "
                          "still not decided, the person who looks after that route is told it "
                          "is late.",
                    'vi': "Ngày mà bước hiện tại của yêu cầu cần được quyết định. Một bước là "
                          "một trạm trên đường đi của yêu cầu, ví dụ \"Trưởng bộ phận Nhân sự\" "
                          "hay \"Người duyệt tài chính\".\n\nKhông phải bước nào cũng có hạn. "
                          "Công ty bạn quyết định điều này khi thiết lập lộ trình, nên nhiều thẻ "
                          "không có Hạn.\n\nKhi đã quá hạn mà chưa ai quyết định, ngày hạn "
                          "chuyển sang màu đỏ. Những người cần quyết định sẽ nhận được lời nhắc. "
                          "Nếu vẫn chưa quyết định, người phụ trách lộ trình đó sẽ được báo là "
                          "đã trễ.",
                },
                'example': {
                    'en': "The finance step of the December pay run is due on 28 December 2026. "
                          "Minh has not decided by then, so the date turns red. With the usual "
                          "settings, Minh gets a reminder on the 29th: \"Still waiting for your "
                          "approval\". If Minh still has not decided by the 30th, the person who "
                          "looks after the route is told.",
                    'vi': "Bước tài chính của đợt lương tháng 12 có hạn ngày 28/12/2026. Đến hạn "
                          "mà Minh chưa quyết định, nên ngày hạn chuyển sang màu đỏ. Với cài đặt "
                          "thông thường, Minh nhận lời nhắc vào ngày 29: \"Vẫn đang chờ bạn phê "
                          "duyệt\". Nếu đến ngày 30 Minh vẫn chưa quyết định, người phụ trách lộ "
                          "trình sẽ được báo.",
                },
                'note_kind': 'know',
                'note': {
                    'en': "The date is set when the step starts. If someone changes the "
                          "deadlines of the route later, the dates on requests already waiting "
                          "stay as they were.",
                    'vi': "Ngày hạn được đặt khi bước bắt đầu. Nếu sau đó có người đổi thời hạn "
                          "của lộ trình, ngày hạn trên các yêu cầu đang chờ vẫn giữ nguyên.",
                },
            },
            {
                'key': 'facts', 'field': 'facts',
                'target': '.pbam-k',
                'column': {'en': "The facts, as they were when it was sent in",
                           'vi': "Các dữ kiện, đúng như lúc yêu cầu được gửi đi"},
                'filled_by': {
                    'en': "These details were saved when the request was submitted. On a pay "
                          "run they let the reviewer see the pay figures that were sent for "
                          "approval.",
                    'vi': "Các chi tiết này được lưu khi yêu cầu được gửi. Với đợt lương, "
                          "người duyệt dùng chúng để xem đúng những số liệu lương đã được "
                          "trình duyệt.",
                },
                'used_by': [
                    {'label': {'en': 'Open the request to see the figures and details saved when it was sent.',
                               'vi': 'Mở yêu cầu để xem các số liệu và thông tin đã lưu tại thời điểm gửi.'},
                     'ref': _FACADE + ':_facts'},
                ],
                'if_changed': {
                    'en': "If you are checking what somebody was asked to approve, read the "
                          "figures in this section. They belong to the request as it was "
                          "submitted. Later changes to the source record do not rewrite them "
                          "here.",
                    'vi': "Nếu cần kiểm tra người duyệt đã được yêu cầu duyệt những gì, bạn "
                          "đọc số liệu ở phần này. Đây là số liệu tại thời điểm gửi. Việc sửa "
                          "hồ sơ gốc về sau không ghi đè các số đã lưu ở đây.",
                },
                'anchor': 'ai-facts',
                # PLAINWORDS P2a — plain help (tone B).
                'plain': {
                    'en': "A short list of the numbers that matter, taken at the moment the "
                          "request was sent in. It shows the people deciding exactly what they "
                          "are saying yes to. You see it when you open a card.\n\nFor a pay run "
                          "the list is: Total net pay, which is what staff will receive. Total "
                          "gross pay, which is what they earned before tax and insurance were "
                          "taken out. The number of payslips and employees. The change against "
                          "the last run, as a percentage of net pay. And whether the pay run "
                          "contains overtime.\n\nThese numbers are frozen. They stay exactly as "
                          "they were when the request was sent in.",
                    'vi': "Một danh sách ngắn các con số quan trọng, được chụp lại đúng lúc yêu "
                          "cầu được gửi đi. Nó cho người quyết định biết chính xác họ đang đồng "
                          "ý với điều gì. Bạn thấy danh sách này khi mở một thẻ.\n\nVới một đợt "
                          "lương, danh sách gồm: Tổng thực nhận, là số tiền nhân viên sẽ nhận. "
                          "Tổng thu nhập, là số họ làm ra trước khi trừ thuế và bảo hiểm. Số "
                          "phiếu lương và số nhân viên. Thay đổi so với kỳ trước, tính bằng phần "
                          "trăm của lương thực nhận. Và đợt lương có làm thêm giờ hay "
                          "không.\n\nCác con số này được giữ cố định. Chúng giữ đúng như lúc yêu "
                          "cầu được gửi đi.",
                },
                'example': {
                    'en': "November's pay run paid 360,000,000 ₫ in net pay. December's is sent "
                          "in with 378,000,000 ₫. Minh opens the card and reads: Total net pay "
                          "378,000,000 VND, Payslips 25, Employees 25, Change against the last "
                          "run 5, Contains overtime Yes. The 5 means net pay is 5% higher than "
                          "November, because 18,000,000 is 5% of 360,000,000. Minh expected "
                          "that, because of the overtime, so he approves.",
                    'vi': "Đợt lương tháng 11 trả 360.000.000 ₫ thực nhận. Đợt lương tháng 12 "
                          "được gửi đi với 378.000.000 ₫. Minh mở thẻ và đọc: Tổng thực nhận "
                          "378,000,000 VND, Phiếu lương 25, Nhân viên 25, Thay đổi so với kỳ "
                          "trước 5, Có làm thêm giờ Có. Số 5 nghĩa là thực nhận cao hơn tháng 11 "
                          "là 5%, vì 18.000.000 bằng 5% của 360.000.000. Minh đã lường trước "
                          "điều này vì có làm thêm giờ, nên anh phê duyệt.",
                },
                'note_kind': 'know',
                'note': {
                    'en': "An approval only covers what was sent in. If the pay run changes "
                          "after it was sent in, the system will not finish it when the last "
                          "person says yes. It says: \"This changed after it was sent in, so the "
                          "approval no longer covers it.\"",
                    'vi': "Một phê duyệt chỉ áp dụng cho đúng những gì đã được gửi. Nếu đợt "
                          "lương thay đổi sau khi gửi, hệ thống sẽ không hoàn tất nó khi người "
                          "cuối cùng đồng ý. Hệ thống báo: \"Việc này đã thay đổi sau khi gửi "
                          "đi, nên phê duyệt không còn bao phủ nữa.\"",
                },
            },
            {
                'key': 'waiting_for', 'derived': True,
                'column': {'en': "Waiting for", 'vi': "Đang chờ"},
                'from': _FACADE + ':_card',
                'how': {
                    'en': "This line shows whose decision the current step is waiting for. If "
                          "somebody is standing in for the usual reviewer, check the name "
                          "shown here before you chase the request.",
                    'vi': "Dòng này cho biết bước hiện tại đang chờ ai quyết định. Nếu có "
                          "người duyệt thay, bạn kiểm tra tên ở đây trước khi liên hệ hỏi "
                          "tiến độ.",
                },
                'if_changed': {
                    'en': "As the request moves on, the next step may name a different "
                          "person. If a step is stuck because nobody was found, the person "
                          "who sets up approvals can check who should receive it.",
                    'vi': "Khi yêu cầu chuyển bước, tên người chờ duyệt có thể thay đổi. Nếu "
                          "bước bị kẹt vì chưa tìm được ai, người phụ trách thiết lập phê "
                          "duyệt có thể kiểm tra xem cần giao cho ai.",
                },
                'anchor': 'ai-card',
                # PLAINWORDS P2a — plain help (tone B).
                'plain': {
                    'en': "The name of the person, or people, who must decide the step the "
                          "request is on now.\n\nTwo small words matter here. \"Or\" between "
                          "names means any one of them can decide. \"And\" means every one of "
                          "them must say yes. If someone is covering for a colleague who is "
                          "away, you see both names, for example \"Bình, covering for "
                          "Minh\".\n\nA stuck request shows what is missing in this place "
                          "instead. A request that was sent back shows the note that came with "
                          "it.",
                    'vi': "Tên của người, hoặc những người, phải quyết định bước hiện tại của "
                          "yêu cầu.\n\nCó hai chữ nhỏ cần để ý. Chữ \"hoặc\" giữa các tên nghĩa "
                          "là chỉ cần một người trong số đó quyết định. Chữ \"và\" nghĩa là tất "
                          "cả đều phải đồng ý. Nếu có người đang trực thay cho một đồng nghiệp "
                          "vắng mặt, bạn thấy cả hai tên, ví dụ \"Bình, trực thay cho "
                          "Minh\".\n\nMột yêu cầu đang kẹt sẽ hiện ở chỗ này điều còn thiếu. Một "
                          "yêu cầu bị trả lại sẽ hiện ghi chú đi kèm.",
                },
                'example': {
                    'en': "The last step of the December pay run is Finance, and either Minh or "
                          "Lan may decide. The card reads \"Waiting for Minh or Lan\". If the "
                          "step needed both of them, it would read \"Waiting for Minh and Lan\". "
                          "Once Minh approves, it reads \"Waiting for Lan\", with the label \"1 "
                          "of 2 approvals received\".",
                    'vi': "Bước cuối của đợt lương tháng 12 là Tài chính, và Minh hoặc Lan đều "
                          "có thể quyết định. Thẻ ghi \"Đang chờ Minh hoặc Lan\". Nếu bước này "
                          "cần cả hai người, thẻ sẽ ghi \"Đang chờ Minh và Lan\". Khi Minh đã "
                          "duyệt, thẻ ghi \"Đang chờ Lan\", kèm nhãn \"Đã nhận 1 trên 2 lượt phê "
                          "duyệt\".",
                },
                'note_kind': 'know',
                'note': {
                    'en': "Only the people named can decide. Anyone else who can see the request "
                          "can read it, but not decide it. If the person named has left, someone "
                          "who looks after approvals can press Move it to somebody else.",
                    'vi': "Chỉ những người được nêu tên mới quyết định được. Người khác xem được "
                          "yêu cầu thì đọc được, nhưng không quyết định được. Nếu người được nêu "
                          "tên đã nghỉ việc, người phụ trách phê duyệt có thể bấm Chuyển cho "
                          "người khác.",
                },
            },
            {
                'key': 'route', 'derived': True,
                'target': '.pbam-rt',
                'info': False,
                'column': {'en': "The route", 'vi': "Lộ trình"},
                'from': _FACADE + ':_card',
                'values': {
                    'done': {'en': "Decided", 'vi': "Đã quyết định"},
                    'current': {'en': "Waiting for a decision", 'vi': "Đang chờ quyết định"},
                    'next': {'en': "Not started", 'vi': "Chưa bắt đầu"},
                    'skipped': {'en': "Not needed", 'vi': "Không cần"},
                    'bad': {'en': "Sent back or stuck", 'vi': "Bị trả lại hoặc bị kẹt"},
                },
                'how': {
                    'en': "Read the dots in order. Each dot represents one step on the "
                          "approval route saved with this request. Its colour tells you what "
                          "has happened at that step.",
                    'vi': "Bạn đọc các chấm theo thứ tự. Mỗi chấm là một bước trên lộ trình "
                          "phê duyệt đã lưu cùng yêu cầu này. Màu chấm cho biết bước đó đang "
                          "ở trạng thái nào.",
                },
                'if_changed': {
                    'en': "A decision changes the dot for that step. If a new version of the "
                          "route is published later, this request still follows the version "
                          "it started with.",
                    'vi': "Khi có quyết định, chấm của bước đó thay đổi. Nếu sau này có phiên "
                          "bản lộ trình mới được công bố, yêu cầu này vẫn theo phiên bản ban "
                          "đầu.",
                },
                'anchor': 'ai-route',
                # PLAINWORDS P2a — plain help (tone B).
                'plain': {
                    'en': "The route is the list of steps a request must pass, one after the "
                          "other, before it is finished. Each step is a person or a group who "
                          "must say yes, for example \"HR lead\" and then \"Finance "
                          "approver\".\n\nOn the card, each step is a small dot with its name, "
                          "in order from left to right. The colour of each dot tells you how far "
                          "the request has got. Open the card to see the same route with "
                          "people's names and dates.",
                    'vi': "Lộ trình là danh sách các bước mà một yêu cầu phải đi qua, lần lượt "
                          "từng bước, trước khi xong. Mỗi bước là một người hay một nhóm phải "
                          "đồng ý, ví dụ \"Trưởng bộ phận Nhân sự\" rồi đến \"Người duyệt tài "
                          "chính\".\n\nTrên thẻ, mỗi bước là một chấm nhỏ kèm tên bước, xếp theo "
                          "thứ tự từ trái sang phải. Màu của mỗi chấm cho biết yêu cầu đã đi đến "
                          "đâu. Mở thẻ để xem cùng lộ trình đó, kèm tên người và ngày.",
                },
                'example': {
                    'en': "A pay run's route has three steps: Payroll manager, HR lead, Finance "
                          "approver. The first two have said yes. The card shows green dots for "
                          "Payroll manager and HR lead, and a purple dot for Finance approver. "
                          "So the pay run is waiting at its last step.",
                    'vi': "Lộ trình của một đợt lương có ba bước: Quản lý tiền lương, Trưởng bộ "
                          "phận Nhân sự, Người duyệt tài chính. Hai bước đầu đã đồng ý. Thẻ hiện "
                          "chấm xanh lá cho Quản lý tiền lương và Trưởng bộ phận Nhân sự, và "
                          "chấm tím cho Người duyệt tài chính. Vậy đợt lương đang chờ ở bước "
                          "cuối.",
                },
                'values_when': {
                    'done': {
                        'en': "A green dot. This step is finished: the people at this step have "
                              "decided.",
                        'vi': "Chấm xanh lá. Bước này đã xong: những người ở bước này đã quyết "
                              "định.",
                    },
                    'current': {
                        'en': "A purple dot with a ring. The request is at this step now, "
                              "waiting for a decision.",
                        'vi': "Chấm tím có viền. Yêu cầu đang ở bước này, chờ quyết định.",
                    },
                    'next': {
                        'en': "A grey dot. The request has not reached this step yet.",
                        'vi': "Chấm xám. Yêu cầu chưa đến bước này.",
                    },
                    'skipped': {
                        'en': "A faded dot. This step did not apply to this request, so it was "
                              "passed over. Open the card to see why.",
                        'vi': "Chấm mờ. Bước này không áp dụng cho yêu cầu này, nên được bỏ qua. "
                              "Mở thẻ để xem lý do.",
                    },
                    'bad': {
                        'en': "A red dot. At this step the request was sent back, or it got "
                              "stuck because nobody is named to decide it.",
                        'vi': "Chấm đỏ. Ở bước này yêu cầu đã bị trả lại, hoặc bị kẹt vì không "
                              "có ai được nêu tên để quyết định.",
                    },
                },
                'note_kind': 'know',
                'note': {
                    'en': "A request keeps the route it was sent in with. If someone changes the "
                          "route in the Approval Matrix later, requests already on their way are "
                          "not affected. Only new requests follow the new route.",
                    'vi': "Một yêu cầu giữ nguyên lộ trình lúc nó được gửi đi. Nếu sau đó có "
                          "người đổi lộ trình trong Ma trận phê duyệt, các yêu cầu đang đi không "
                          "bị ảnh hưởng. Chỉ yêu cầu mới đi theo lộ trình mới.",
                },
            },
            # PAYAI DESK P5 — the Desk's four controls (pb_payai_desk). No `anchor` and
            # no `target`: they have their own short label, and owner decision D3 wants
            # no card popping up on a row. They are read in the Fields list.
            {
                'key': 'desk_switch', 'derived': True,
                'column': {'en': "PayAI Desk", 'vi': "PayAI Desk"},
                'label_source': _DESK_WORDS,
                'from': 'pb_payai_desk/static/src/js/desk_switch.js:toggle',
                'how': {
                    'en': "You turn this switch on or off in the top bar. Your choice is "
                          "remembered.",
                    'vi': "Bạn bật hoặc tắt công tắc này trên thanh trên cùng. Lựa chọn của "
                          "bạn được ghi nhớ.",
                },
                'if_changed': {
                    'en': "On: a round button shows on every row you can ask about. Off: the "
                          "buttons go away. No record changes.",
                    'vi': "Bật: mỗi dòng có thể hỏi sẽ có một nút tròn. Tắt: các nút biến "
                          "mất. Không hồ sơ nào thay đổi.",
                },
                'plain': {
                    'en': "PayAI Desk lets you point at one record and ask why. For example, "
                          "why a request is still waiting.\n\nThe switch is only for you. It "
                          "does not change the screen for anybody else. If you do not see "
                          "it, your company does not use PayAI Desk.",
                    'vi': "PayAI Desk cho phép bạn chỉ vào một hồ sơ và hỏi vì sao. Ví dụ, vì "
                          "sao một yêu cầu vẫn đang chờ.\n\nCông tắc này chỉ dành cho bạn. "
                          "Màn hình của người khác không thay đổi. Nếu bạn không thấy công "
                          "tắc, công ty bạn chưa dùng PayAI Desk.",
                },
                'example': {
                    'en': "Lan turns the switch on in the morning. Each request in her Inbox "
                          "now has a round button. In the afternoon she turns it off, and "
                          "the buttons are gone.",
                    'vi': "Buổi sáng Lan bật công tắc. Mỗi yêu cầu trong Hộp thư của Lan giờ "
                          "có một nút tròn. Buổi chiều Lan tắt đi, và các nút biến mất.",
                },
            },
            {
                'key': 'desk_row', 'derived': True,
                'column': {'en': "Ask PayAI Desk", 'vi': "Hỏi PayAI Desk"},
                'label_source': _DESK_WORDS,
                'from': 'pb_payai_desk/static/src/js/desk_rows.js:_place',
                'how': {
                    'en': "This is the round button at the end of a row. It shows while the "
                          "PayAI Desk switch is on.",
                    'vi': "Đây là nút tròn ở cuối một dòng. Nút hiện khi công tắc PayAI Desk "
                          "đang bật.",
                },
                'if_changed': {
                    'en': "Pressing it opens PayAI about that row. It does not approve, send "
                          "or change anything.",
                    'vi': "Bấm nút này sẽ mở PayAI về dòng đó. Nút không duyệt, không gửi và "
                          "không thay đổi gì.",
                },
                'plain': {
                    'en': "Press it to ask about that one record. PayAI opens at the side and "
                          "shows questions you can press.\n\nA small amber dot on the button "
                          "means there is something to look at, for example a request that "
                          "is stuck.",
                    'vi': "Bấm nút này để hỏi về đúng hồ sơ đó. PayAI mở ở bên cạnh và đưa ra "
                          "các câu hỏi bạn có thể bấm.\n\nMột chấm nhỏ màu hổ phách trên nút "
                          "nghĩa là có điều cần xem, ví dụ một yêu cầu đang bị kẹt.",
                },
                'example': {
                    'en': "A leave request has waited for four days. Lan presses its round "
                          "button. PayAI offers the question Who is this waiting for?",
                    'vi': "Một đơn nghỉ đã chờ bốn ngày. Lan bấm nút tròn của đơn đó. PayAI "
                          "đưa ra câu hỏi Yêu cầu này đang chờ ai?",
                },
            },
            {
                'key': 'desk_looking', 'derived': True,
                'column': {'en': "Looking at", 'vi': "Đang xem"},
                'label_source': _DESK_WORDS,
                'from': 'pb_payai_desk/static/src/js/desk_cards.js:lookHTML',
                'how': {
                    'en': "PayAI fills this card from the row you pressed, using only what "
                          "you are allowed to see.",
                    'vi': "PayAI điền thẻ này từ dòng bạn đã bấm, chỉ dùng những gì bạn được "
                          "phép xem.",
                },
                'if_changed': {
                    'en': "Press another row to ask about that one instead. Press the cross "
                          "beside Asking about to go back to ordinary PayAI.",
                    'vi': "Bấm một dòng khác để hỏi về dòng đó. Bấm dấu nhân cạnh Đang hỏi về "
                          "để quay lại PayAI thông thường.",
                },
                'plain': {
                    'en': "The first card you see in PayAI after you press the round button. "
                          "It shows a small picture of the record, its name and a few "
                          "facts.\n\nRead it first, so you know PayAI is looking at the "
                          "right record. While this record is open, PayAI answers only about "
                          "it.",
                    'vi': "Thẻ đầu tiên bạn thấy trong PayAI sau khi bấm nút tròn. Thẻ có một "
                          "ảnh nhỏ của hồ sơ, tên và vài thông tin.\n\nHãy đọc thẻ này "
                          "trước để biết PayAI đang xem đúng hồ sơ. Khi hồ sơ này đang mở, "
                          "PayAI chỉ trả lời về hồ sơ đó.",
                },
                'example': {
                    'en': "Lan means to ask about Hoa's overtime, but the card says Minh's "
                          "overtime. She presses the round button on Hoa's row, and the card "
                          "changes.",
                    'vi': "Lan muốn hỏi về giờ làm thêm của Hoa, nhưng thẻ ghi giờ làm thêm "
                          "của Minh. Lan bấm nút tròn ở dòng của Hoa, và thẻ thay đổi.",
                },
            },
            {
                'key': 'desk_ticket', 'derived': True,
                'column': {'en': "Raise a ticket", 'vi': "Gửi yêu cầu hỗ trợ"},
                'label_source': _DESK_WORDS,
                'from': 'pb_payai_desk/static/src/js/desk_cards.js:raiseHTML',
                'how': {
                    'en': "PayAI offers this button when it is not sure, when No is pressed, "
                          "or when the support team has to make a change.",
                    'vi': "PayAI đưa ra nút này khi chưa chắc, khi bạn bấm Chưa, hoặc khi đội "
                          "hỗ trợ cần thay đổi.",
                },
                'if_changed': {
                    'en': "It opens the Add Ticket form, already filled in. Nothing is sent "
                          "until you press Create ticket.",
                    'vi': "Nút này mở biểu mẫu Thêm yêu cầu đã điền sẵn. Chưa có gì được gửi "
                          "cho đến khi bạn bấm Tạo yêu cầu.",
                },
                'plain': {
                    'en': "A ticket is a message to the support team. Your question, PayAI's "
                          "answer and two pictures are already in it.\n\nSet-up changes are "
                          "made by the support team, so you do not have to look for the "
                          "answer yourself. You read their reply in Helpdesk, under Tickets.",
                    'vi': "Yêu cầu hỗ trợ là một tin nhắn gửi đội hỗ trợ. Câu hỏi của bạn, "
                          "câu trả lời của PayAI và hai ảnh đã có sẵn trong đó.\n\nViệc "
                          "thay đổi phần thiết lập do đội hỗ trợ làm, nên bạn không phải tự "
                          "tìm câu trả lời. Bạn đọc trả lời của họ trong Helpdesk, ở mục Yêu "
                          "cầu.",
                },
                'example': {
                    'en': "PayAI tells Lan that a request is stuck and needs the support "
                          "team. She presses Raise a ticket, blacks out a phone number in "
                          "the picture, and presses Create ticket.",
                    'vi': "PayAI cho Lan biết một yêu cầu đang bị kẹt và cần đội hỗ trợ. Lan "
                          "bấm Gửi yêu cầu hỗ trợ, bôi đen một số điện thoại trong ảnh, rồi "
                          "bấm Tạo yêu cầu.",
                },
                'note_kind': 'know',
                'note': {
                    'en': "Pictures are sent as you see them. Press Black out an area to hide "
                          "a part, or Remove to leave a picture out.",
                    'vi': "Ảnh được gửi đúng như bạn thấy. Bấm Bôi đen một vùng để che một "
                          "phần, hoặc Bỏ để không gửi ảnh đó.",
                },
            },
        ],
        'actions': [
            {'label': {'en': "Approve", 'vi': "Phê duyệt"},
             'method': 'pb.approval.inbox.decide',
             'effect': {'en': "Records your approval; the request moves to its next "
                              "step, or is carried out after the last one.",
                        'vi': "Ghi nhận phê duyệt của bạn; yêu cầu chuyển sang bước "
                              "tiếp theo, hoặc được thực hiện sau bước cuối."},
             'writes': True},
            {'label': {'en': "Send it back", 'vi': "Trả lại"},
             'method': 'pb.approval.inbox.decide',
             'effect': {'en': "Returns it with your note on what to change. A pay run "
                              "is a draft again.",
                        'vi': "Trả lại kèm ghi chú của bạn về điều cần thay đổi. Một đợt "
                              "lương trở lại thành bản nháp."},
             'writes': True},
            {'label': {'en': "Turn it down", 'vi': "Từ chối"},
             'method': 'pb.approval.inbox.decide',
             'effect': {'en': "Ends the request for good. A pay run is Rejected.",
                        'vi': "Kết thúc hẳn yêu cầu. Đợt lương chuyển sang Đã từ chối."},
             'writes': True},
            {'label': {'en': "Move it to somebody else", 'vi': "Chuyển cho người khác"},
             'method': 'pb.approval.inbox.move_it',
             'effect': {'en': "Hands the current step to another person, with the "
                              "reason.",
                        'vi': "Giao bước hiện tại cho người khác, kèm lý do."},
             'writes': True},
            {'label': {'en': "Withdraw it", 'vi': "Thu hồi"},
             'method': 'pb.approval.inbox.cancel',
             'effect': {'en': "Takes the request back while it waits. A pay run returns "
                              "to Draft.",
                        'vi': "Lấy lại yêu cầu khi nó còn đang chờ. Một đợt lương trở về "
                              "Nháp."},
             'writes': True},
        ],
        'right_now': None,
        'station': 'approvals',
        'tasks': [],
        'terms': ['inbox', 'approvalRoute', 'routeStep', 'sentBack', 'turnedDown',
                  'approvalCover'],
    },

    # ------------------------------------------------------------------
    # LEARNREV P5a - Settings > Approval Matrix. Nothing on the grid is an
    # editable field: every cell is worked out per row by the matrix's own
    # read (`pb.approval.matrix`), so each entry is `derived` from it.
    'matrix': {
        'model': None,
        'templates': [_MATRIX, _MATRIX_JS, _SENTENCE_JS],
        'purpose': {
            'en': "See every process that needs a sign-off, the route it follows "
                  "and whether it is in use, and fix the ones that stop requests.",
            'vi': "Xem mọi quy trình cần phê duyệt, lộ trình nó đi theo và nó có "
                  "đang được dùng hay không, rồi sửa những quy trình làm dừng "
                  "yêu cầu.",
        },
        'path': {'xmlid': 'pb_approval_config.action_pb_approval_matrix'},
        'before': [],
        'after': [
            {'screen': 'approvals',
             'why': {'en': "New requests travel the route you publish, and arrive "
                           "in the inbox of whoever is named.",
                     'vi': "Yêu cầu mới đi theo lộ trình bạn ban hành và đến hộp "
                           "Phê duyệt của người được ghi tên."}},
        ],
        'fields': [
            {
                'key': 'route', 'derived': True,
                'column': {'en': "Process and the route it follows",
                           'vi': "Quy trình và lộ trình nó đi theo"},
                'from': _MATRIX_PY + ':_matrix_row',
                'how': {
                    'en': "Each row is one kind of request, such as a pay run. Read across to "
                          "see the steps in order. The row uses the published route when "
                          "there is one. If only a draft exists, it shows that draft.",
                    'vi': "Mỗi dòng là một loại yêu cầu, chẳng hạn một đợt lương. Bạn đọc "
                          "ngang để xem thứ tự các bước. Khi đã có lộ trình được công bố, "
                          "bảng hiện lộ trình đó. Nếu mới có bản nháp, bảng hiện bản nháp.",
                },
                'if_changed': {
                    'en': "Open the row to work on its route. Publishing a revised route "
                          "changes what happens to new requests. A request already sent in "
                          "keeps its original route.",
                    'vi': "Bạn mở dòng để làm việc với lộ trình. Khi công bố lộ trình đã sửa, "
                          "các yêu cầu mới sẽ theo lộ trình đó. Yêu cầu đã gửi vẫn giữ lộ "
                          "trình ban đầu.",
                },
                'anchor': 'am-table',
                # PLAINWORDS P2a — plain help (tone B).
                'plain': {
                    'en': "This list shows every kind of thing in Payobook that can need a yes "
                          "before it happens. Each kind is called a process, for example a pay "
                          "run, a leave request, or a change to someone's bank details. The "
                          "processes are grouped by area.\n\nUnder each process is its route: "
                          "the steps a request must pass, in order, with arrows between them. A "
                          "step is a person or a group who must say yes.\n\nYou see the "
                          "published route if there is one. Published means it is the route new "
                          "requests really follow. If nothing has been published yet, you see "
                          "the draft.",
                    'vi': "Danh sách này cho thấy mọi loại việc trong Payobook có thể cần người "
                          "đồng ý trước khi thực hiện. Mỗi loại gọi là một quy trình, ví dụ đợt "
                          "lương, đơn nghỉ phép, hay việc đổi tài khoản ngân hàng của một người. "
                          "Các quy trình được nhóm theo mảng.\n\nDưới mỗi quy trình là lộ trình "
                          "của nó: các bước mà một yêu cầu phải đi qua, theo thứ tự, có mũi tên "
                          "nối giữa các bước. Mỗi bước là một người hay một nhóm phải đồng "
                          "ý.\n\nNếu đã có lộ trình được ban hành, bạn thấy lộ trình đó. Ban "
                          "hành nghĩa là đây là lộ trình mà các yêu cầu mới thực sự đi theo. Nếu "
                          "chưa ban hành gì, bạn thấy bản nháp.",
                },
                'example': {
                    'en': "The Pay run row reads: Payroll manager → HR lead → Finance approver. "
                          "So every pay run is checked by the payroll manager, then by the HR "
                          "lead, then by the finance approver, before it is Done. A row that "
                          "says \"no approval needed\" happens at once, and nobody is asked.",
                    'vi': "Dòng Kỳ lương ghi: Quản lý tiền lương → Trưởng bộ phận Nhân sự → "
                          "Người duyệt tài chính. Vậy mỗi đợt lương được quản lý tiền lương kiểm "
                          "tra, rồi đến trưởng bộ phận nhân sự, rồi người duyệt tài chính, trước "
                          "khi Hoàn tất. Một dòng ghi \"không cần phê duyệt\" thì được thực hiện "
                          "ngay, và không ai được hỏi.",
                },
                'note_kind': 'know',
                'note': {
                    'en': "Open a row to change its route. Your change stays a draft until you "
                          "publish it. Once published, it applies to new requests only. Requests "
                          "already on their way keep the route they started with.",
                    'vi': "Mở một dòng để đổi lộ trình. Thay đổi của bạn vẫn là bản nháp cho tới "
                          "khi bạn ban hành. Khi đã ban hành, nó chỉ áp dụng cho yêu cầu mới. "
                          "Các yêu cầu đang đi giữ nguyên lộ trình lúc chúng bắt đầu.",
                },
            },
            {
                'key': 'applies', 'derived': True,
                'column': {'en': "Applies to", 'vi': "Áp dụng cho"},
                'from': _MATRIX_PY + ':_matrix_row',
                'how': {
                    'en': "This tells you which part of the company the row covers. A route "
                          "can cover the whole company or just one part. Under the main line "
                          "you may also see how many parts have their own arrangements.",
                    'vi': "Dòng này cho biết phạm vi áp dụng trong công ty. Một lộ trình có "
                          "thể dùng cho cả công ty hoặc chỉ một bộ phận. Bên dưới có thể hiện "
                          "số bộ phận có cách duyệt riêng.",
                },
                'if_changed': {
                    'en': "Open Where this applies to read the arrangements for this row. The "
                          "panel on the Approval Matrix lets you inspect them. Opening or "
                          "closing it leaves the route as it was.",
                    'vi': "Bạn mở Nơi áp dụng để xem cách duyệt của dòng này. Bảng "
                          "bên trên Ma trận phê duyệt cho phép bạn xem các thiết lập. Mở hoặc "
                          "đóng bảng không làm thay đổi lộ trình.",
                },
                'anchor': 'am-table',
                # PLAINWORDS P2a — plain help (tone B).
                'plain': {
                    'en': "This tells you where the route on this row is used.\n\nUsually it "
                          "shows your company's name and \"everywhere\". That means every "
                          "request of this kind in your company follows this route. Some parts "
                          "of a business need a different route. For example, one pay scheme, "
                          "which is one group of staff paid under the same rules, might need an "
                          "extra check. A part with its own route is called an exception. The "
                          "number of exceptions is shown under the text.\n\nYou may also see: "
                          "\"Not set up yet\", when the process has no route in your company. "
                          "\"Decided with …\", when another process already covers it. Or "
                          "\"Paused — nothing new is accepted\", when no new requests can be "
                          "sent in for now.",
                    'vi': "Ô này cho bạn biết lộ trình của dòng này được dùng ở đâu.\n\nThường "
                          "nó ghi tên công ty bạn kèm \"mọi nơi\". Nghĩa là mọi yêu cầu loại này "
                          "trong công ty bạn đều đi theo lộ trình này. Có những phần của doanh "
                          "nghiệp cần lộ trình khác. Ví dụ, một chương trình lương, tức là một "
                          "nhóm nhân viên được trả lương theo cùng quy tắc, có thể cần thêm một "
                          "bước kiểm tra. Một phần có lộ trình riêng gọi là ngoại lệ. Số ngoại "
                          "lệ được ghi ngay bên dưới.\n\nBạn cũng có thể thấy: \"Chưa thiết "
                          "lập\", khi quy trình chưa có lộ trình trong công ty bạn. \"Được quyết "
                          "định cùng …\", khi một quy trình khác đã bao gồm nó. Hoặc \"Đang tạm "
                          "dừng — không nhận yêu cầu mới\", khi tạm thời không gửi được yêu cầu "
                          "mới.",
                },
                'example': {
                    'en': "The Pay run row reads \"Payobook Logistics — everywhere\", and under "
                          "it \"1 exception\". All pay runs follow the company's route, except "
                          "the \"Factory staff\" scheme, which has its own route with an extra "
                          "step. Press the small building button at the end of the row to see "
                          "that exception.",
                    'vi': "Dòng Kỳ lương ghi \"Payobook Logistics — mọi nơi\", bên dưới là \"1 "
                          "ngoại lệ\". Mọi đợt lương đi theo lộ trình của công ty, trừ chương "
                          "trình lương \"Nhân viên nhà máy\", có lộ trình riêng với thêm một "
                          "bước. Bấm nút nhỏ hình tòa nhà ở cuối dòng để xem ngoại lệ đó.",
                },
                'note_kind': 'know',
                'note': {
                    'en': "The most specific route always wins. A pay run for Factory staff "
                          "follows the exception's route, not the company's.",
                    'vi': "Lộ trình cụ thể nhất luôn được ưu tiên. Một đợt lương của Nhân viên "
                          "nhà máy đi theo lộ trình của ngoại lệ, không theo lộ trình của công "
                          "ty.",
                },
            },
            {
                'key': 'status', 'derived': True,
                'column': {'en': "Status", 'vi': "Trạng thái"},
                'from': _MATRIX_PY + ':_matrix_row',
                'values': {
                    'live': {'en': "In use", 'vi': "Đang dùng"},
                    'draft': {'en': "Draft", 'vi': "Nháp"},
                    'needs': {'en': "Needs people", 'vi': "Cần bổ sung người"},
                    'soon': {'en': "Not connected yet", 'vi': "Chưa được nối"},
                    'covered': {'en': "Decided with another",
                                'vi': "Quyết định cùng mục khác"},
                },
                'how': {
                    'en': "The status tells you whether the route for this kind of request is "
                          "ready to use. A published route shows Needs people if a step "
                          "reaches a part of the company where nobody is named to decide.",
                    'vi': "Trạng thái cho biết lộ trình cho loại yêu cầu này đã sẵn sàng sử "
                          "dụng chưa. Một lộ trình đã công bố sẽ báo Cần bổ sung người nếu có "
                          "bước đến một bộ phận mà chưa có ai được chỉ định quyết định.",
                },
                'if_changed': {
                    'en': "If a route needs an approver, name the person who decides at that "
                          "step and check the status again. Opening the row by itself leaves "
                          "the route as it was.",
                    'vi': "Nếu lộ trình còn thiếu người duyệt, bạn chỉ định người có trách "
                          "nhiệm quyết định ở bước đó rồi kiểm tra lại trạng thái. Chỉ mở "
                          "dòng để xem thì lộ trình vẫn giữ nguyên.",
                },
                'anchor': 'am-table',
                # PLAINWORDS P2a — plain help (tone B).
                'plain': {
                    'en': "One short label that tells you whether this process is really being "
                          "checked today.\n\nA row says In use only when two things are true. "
                          "Its route has been published, and the part of Payobook it belongs to "
                          "is connected to approvals. So the screen never claims something is "
                          "checked when it is not.\n\nUse the status buttons above the list to "
                          "show only the rows with one status. Each button shows how many rows "
                          "have it.",
                    'vi': "Một nhãn ngắn cho bạn biết quy trình này hiện có thực sự được kiểm "
                          "tra hay không.\n\nMột dòng chỉ ghi Đang dùng khi có đủ hai điều. Lộ "
                          "trình của nó đã được ban hành, và phần Payobook mà nó thuộc về đã "
                          "được nối với phê duyệt. Vì vậy màn hình không bao giờ báo một việc "
                          "đang được kiểm tra khi thực ra không phải.\n\nDùng các nút trạng thái "
                          "phía trên danh sách để chỉ hiện các dòng có một trạng thái. Mỗi nút "
                          "cho biết có bao nhiêu dòng như vậy.",
                },
                'example': {
                    'en': "The Pay run row says In use. You add a Finance approver step to its "
                          "route and publish it. Nobody has been named as finance approver for "
                          "the Factory division yet, so the row now says Needs people. You name "
                          "Lan for it in People & backups, and the row says In use again.",
                    'vi': "Dòng Kỳ lương ghi Đang dùng. Bạn thêm bước Người duyệt tài chính vào "
                          "lộ trình và ban hành. Chưa ai được ghi tên làm người duyệt tài chính "
                          "cho bộ phận Nhà máy, nên dòng giờ ghi Cần bổ sung người. Bạn ghi tên "
                          "Lan cho vị trí đó trong Con người & người thay thế, và dòng lại ghi "
                          "Đang dùng.",
                },
                'values_when': {
                    'live': {
                        'en': "The route is published, everything is connected, and every step "
                              "has someone to decide it. New requests follow this route.",
                        'vi': "Lộ trình đã ban hành, mọi thứ đã được nối, và bước nào cũng có "
                              "người quyết định. Các yêu cầu mới đi theo lộ trình này.",
                    },
                    'draft': {
                        'en': "No route has been published for this process yet. Until one is, "
                              "requests of this kind cannot be sent in for approval.",
                        'vi': "Quy trình này chưa có lộ trình nào được ban hành. Cho tới khi có, "
                              "các yêu cầu loại này chưa gửi đi phê duyệt được.",
                    },
                    'needs': {
                        'en': "The route is published, but a step reaches a part of the business "
                              "where nobody is named to decide. Requests from there stop and "
                              "wait.",
                        'vi': "Lộ trình đã ban hành, nhưng có một bước đi đến một phần của doanh "
                              "nghiệp chưa có ai được ghi tên để quyết định. Yêu cầu từ phần đó "
                              "sẽ dừng lại chờ.",
                    },
                    'soon': {
                        'en': "The part of Payobook this process belongs to is not connected to "
                              "approvals yet. Nothing is checked, whatever the route says.",
                        'vi': "Phần Payobook mà quy trình này thuộc về chưa được nối với phê "
                              "duyệt. Không có gì được kiểm tra, dù lộ trình ghi gì đi nữa.",
                    },
                    'covered': {
                        'en': "This process is decided as part of another one, named under "
                              "Applies to. It needs no route of its own.",
                        'vi': "Quy trình này được quyết định cùng với một quy trình khác, có tên "
                              "ở cột Áp dụng cho. Nó không cần lộ trình riêng.",
                    },
                },
                'note_kind': 'know',
                'note': {
                    'en': "Working on a draft does not change a row that is In use. The "
                          "published route keeps being used until you publish your draft.",
                    'vi': "Việc sửa một bản nháp không làm thay đổi một dòng đang ở trạng thái "
                          "Đang dùng. Lộ trình đã ban hành vẫn được dùng cho tới khi bạn ban "
                          "hành bản nháp.",
                },
            },
            {
                'key': 'needs_people', 'derived': True,
                'info': False,
                'column': {'en': "Needs people", 'vi': "Cần bổ sung người"},
                'from': _MATRIX_PY + ':get_matrix',
                'how': {
                    'en': "This counts kinds of request with a published route that still "
                          "needs an approver. An approver is the person who decides at a "
                          "step. If the pay run route is missing two people, it still counts "
                          "once here. Press Needs people to see which rows are included.",
                    'vi': "Đây là số loại yêu cầu có lộ trình đã công bố nhưng vẫn thiếu "
                          "người duyệt. Người duyệt là người có trách nhiệm quyết định ở một "
                          "bước. Dù lộ trình đợt lương thiếu hai người, ở đây vẫn chỉ tính "
                          "một lần. Bạn bấm Cần bổ sung người để xem các dòng được tính.",
                },
                'if_changed': {
                    'en': "After naming the missing person, check whether any other gaps "
                          "remain on that route. If a request already stopped there, open the "
                          "stuck request and use Try again now it is set up. This asks the "
                          "system to find the reviewer again.",
                    'vi': "Sau khi chỉ định người còn thiếu, bạn kiểm tra xem lộ trình còn "
                          "thiếu ai nữa không. Nếu đã có yêu cầu bị kẹt ở bước đó, người phụ "
                          "trách thiết lập mở yêu cầu rồi bấm Thử lại, giờ đã thiết lập xong. "
                          "Hệ thống sẽ tìm lại người duyệt.",
                },
                'anchor': 'am-filters',
                'target': '.pbim-chips:last-child > button:nth-child(4) > span:first-child',
                # PLAINWORDS P2a — plain help (tone B).
                'plain': {
                    'en': "This warns you that requests can get stuck. It shows when a published "
                          "route has a step that cannot find anyone to decide it, in some part "
                          "of the business.\n\nHere is how that happens. A step often names a "
                          "job rather than a person, for example \"Finance approver\". The "
                          "screen calls such a job a responsibility. For each part of the "
                          "business, such as each division or pay scheme, the system looks up "
                          "who holds that job. If nobody is named for one part, requests from "
                          "that part stop at that step.\n\nThe Needs people button above the "
                          "list counts these processes. Press it to see only them. A line at the "
                          "top of the page warns about them too, with a Show me button.",
                    'vi': "Đây là lời cảnh báo rằng yêu cầu có thể bị kẹt. Nó hiện khi một lộ "
                          "trình đã ban hành có một bước không tìm được ai để quyết định, ở một "
                          "phần nào đó của doanh nghiệp.\n\nChuyện đó xảy ra như sau. Một bước "
                          "thường ghi một vị trí công việc thay vì một người, ví dụ \"Người "
                          "duyệt tài chính\". Màn hình gọi vị trí đó là một trách nhiệm. Với "
                          "từng phần của doanh nghiệp, như từng bộ phận hay từng chương trình "
                          "lương, hệ thống tìm xem ai giữ vị trí đó. Nếu một phần chưa có ai "
                          "được ghi tên, yêu cầu từ phần đó sẽ dừng ở bước ấy.\n\nNút Cần bổ "
                          "sung người phía trên danh sách đếm những quy trình như vậy. Bấm vào "
                          "để chỉ xem chúng. Một dòng ở đầu trang cũng cảnh báo về chúng, kèm "
                          "nút Cho tôi xem.",
                },
                'example': {
                    'en': "Your pay run route ends with the Finance approver. Minh is named as "
                          "finance approver for the Office division, but nobody is named for the "
                          "Factory division. The Pay run row shows Needs people. A Factory pay "
                          "run sent in now stops at that step, with the label Stuck. You open "
                          "People & backups and name Lan for the Factory division. New Factory "
                          "pay runs now go to Lan.",
                    'vi': "Lộ trình đợt lương của bạn kết thúc ở bước Người duyệt tài chính. "
                          "Minh được ghi tên làm người duyệt tài chính cho bộ phận Văn phòng, "
                          "nhưng bộ phận Nhà máy chưa có ai. Dòng Kỳ lương hiện Cần bổ sung "
                          "người. Một đợt lương của Nhà máy gửi đi lúc này sẽ dừng ở bước đó, "
                          "với nhãn Đang kẹt. Bạn mở Con người & người thay thế và ghi tên Lan "
                          "cho bộ phận Nhà máy. Từ giờ các đợt lương mới của Nhà máy sẽ đến Lan.",
                },
                'note_kind': 'do',
                'note': {
                    'en': "Name somebody in People & backups. That fixes new requests. A request "
                          "that is already stuck does not move by itself: open it in Approvals "
                          "and press Try again now it is set up.",
                    'vi': "Hãy ghi tên một người trong Con người & người thay thế. Việc đó sửa "
                          "được cho các yêu cầu mới. Một yêu cầu đã bị kẹt thì không tự đi tiếp: "
                          "hãy mở nó trong Phê duyệt và bấm Thử lại, giờ đã thiết lập xong.",
                },
            },
            {
                'key': 'version', 'derived': True,
                'column': {'en': "Version", 'vi': "Phiên bản"},
                'from': _MATRIX_PY + ':_matrix_row',
                'how': {
                    'en': "A number beside a route tells you which published version you are "
                          "reading. Draft means the row has a working copy and no published "
                          "version to show.",
                    'vi': "Số bên cạnh lộ trình cho biết bạn đang xem phiên bản đã công bố "
                          "nào. Nếu ghi Bản nháp thì dòng này có bản đang soạn và chưa có "
                          "phiên bản đã công bố để hiển thị.",
                },
                'if_changed': {
                    'en': "After a revised route is published, the row shows the published "
                          "version number. An older request can still show its earlier number "
                          "because it keeps the route it was sent in under.",
                    'vi': "Khi công bố lộ trình đã sửa, dòng sẽ hiện số phiên bản đã công bố. "
                          "Một yêu cầu cũ vẫn có thể hiện số trước đó vì yêu cầu giữ lộ trình "
                          "đã dùng lúc gửi.",
                },
                'anchor': 'am-table',
                # PLAINWORDS P2a — plain help (tone B).
                'plain': {
                    'en': "The number of the route that is in use. Each time someone publishes a "
                          "change to a route, it gets the next number: v1, then v2, and so "
                          "on.\n\nIf the route has never been published, this says Draft. If "
                          "there is no route at all, it is empty.\n\nOlder versions are not "
                          "lost. History, the third tab on this screen, records what was "
                          "published, by whom and when.",
                    'vi': "Số thứ tự của lộ trình đang được dùng. Mỗi lần có người ban hành một "
                          "thay đổi cho lộ trình, nó nhận số tiếp theo: v1, rồi v2, cứ thế tiếp "
                          "tục.\n\nNếu lộ trình chưa từng được ban hành, ô này ghi Nháp. Nếu "
                          "chưa có lộ trình nào, ô này để trống.\n\nCác phiên bản cũ không bị "
                          "mất. Lịch sử, thẻ thứ ba trên màn hình này, ghi lại những gì đã được "
                          "ban hành, do ai và vào lúc nào.",
                },
                'example': {
                    'en': "Your pay run route shows v2. You add a finance approver, the "
                          "person who checks the figures for Finance, then publish version 3. "
                          "The matrix shows v3. A request submitted under v2 still shows v2.",
                    'vi': "Lộ trình duyệt đợt lương đang ghi v2. Bạn thêm người duyệt tài "
                          "chính, tức người kiểm tra số liệu thay mặt bộ phận Tài chính, rồi "
                          "công bố phiên bản 3. Ma trận hiện v3. Yêu cầu đã gửi theo v2 vẫn "
                          "hiện v2.",
                },
                'note_kind': 'know',
                'note': {
                    'en': "Every card in Approvals shows the version it follows, for example \"· "
                          "v2\" after the route's name. That is why two requests of the same "
                          "kind can show different steps.",
                    'vi': "Mỗi thẻ trong Phê duyệt đều ghi phiên bản nó đi theo, ví dụ \"· v2\" "
                          "sau tên lộ trình. Đó là lý do hai yêu cầu cùng loại có thể có các "
                          "bước khác nhau.",
                },
            },
        ],
        'actions': [
            {'label': {'en': "Create a workflow", 'vi': "Tạo một luồng phê duyệt"},
             'method': 'pb.approval.matrix.create_workflow',
             'effect': {'en': "Starts a draft route from a ready-made pattern. "
                              "Nothing is published until you say so.",
                        'vi': "Bắt đầu một lộ trình nháp từ mẫu có sẵn. Không có gì "
                              "được ban hành cho tới khi bạn đồng ý."},
             'writes': True},
            {'label': {'en': "Bring in from a spreadsheet", 'vi': "Nạp từ bảng tính"},
             'method': 'pb.approval.matrix.import.run',
             'effect': {'en': "Reads the approvals your business already wrote "
                              "down and turns them into draft routes.",
                        'vi': "Đọc các quy định phê duyệt doanh nghiệp bạn đã ghi sẵn "
                              "và biến chúng thành lộ trình nháp."},
             'writes': True},
            {'label': {'en': "No approval needed for all",
                       'vi': "Không cần phê duyệt cho tất cả"},
             'method': 'pb.approval.matrix.set_no_approval_bulk',
             'effect': {'en': "After you review the list, switches the check off "
                              "for the processes shown. History keeps each use.",
                        'vi': "Sau khi bạn xem lại danh sách, tắt bước kiểm tra cho "
                              "các quy trình đang hiện. Lịch sử vẫn ghi mỗi lần dùng."},
             'writes': True},
        ],
        'right_now': 'pb.approval.matrix.learn_right_now',
        'station': 'matrix',
        'tasks': ['sc_matrix'],
        'terms': ['approvalRoute', 'routeStep'],
    },
}
