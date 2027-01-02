# -*- coding: utf-8 -*-
"""RFIT F3 (REC-032, REC-021) — the emails Hiring sends to a company's OWN
people, in English, Vietnamese and Bahasa Indonesia, beside the candidate
emails (`comms_i18n_p8`).

Same store as the candidate emails: a company row of
`pb.hiring.message.template` per key, `audience='staff'`, plain words with
`{{tokens}}`, one whole value per language (RC92: never `mail.template`'s
term-translated body). The KEY of a staff row is the xml name of the
`mail.template` it replaces; that record stays as the fallback when a
company has no row (`staff_mail_f3`).

The texts are DATA seeds written with `update_field_translations`, never
`.po` entries: a talent lead's edit survives every upgrade. A language is
written only where the row still carries the product's English and has no
text of its own in that language (the P2/P8 rule).

A line whose details are ALL empty is dropped when the email is drawn (an
interview with no agenda has no agenda line), so the words below can name
every detail the notice may carry.

White-label: no text below names the platform the product is built on, in
any language (test 8 scans every row).
"""

#: (key, name, when it goes, the details only that email can use, button)
#: Every staff email can also use `reader`, `role` and `brand`.
STAFF_ORDER = [
    ('mail_template_requisition_recruiter', 'A role is yours to recruit',
     'When a role lands on a recruiter’s desk.',
     ['department', 'headcount', 'where', 'wanted_by', 'requested_for'], True),
    # RFIT F4: the talent lead's copy and "the role is filled" were still
    # English-only templates outside the catalogue (found in the F4 walk).
    ('mail_template_requisition_recruiter_manager', 'A new role for your team',
     'When a role lands on a recruiter’s desk, to the talent lead — once per role.',
     ['department', 'headcount', 'where', 'wanted_by', 'recruiter'], True),
    ('mail_template_request_ask', 'Please complete the hiring request',
     'When a manager is asked for the hiring request, and each reminder.',
     ['asked_by', 'department', 'ask_message', 'reminder', 'reminder_note'], True),
    ('mail_template_request_sent_in', 'A hiring request was sent in',
     'When the manager sends the request in.', ['sent_by', 'budget_line'], True),
    ('mail_template_request_agreed', 'A hiring request is agreed',
     'When the request is agreed.', [], True),
    ('mail_template_budget_flag', 'A request is over budget',
     'When a request asks for more than the budget, once per figure.',
     ['headcount', 'department', 'asked', 'budget', 'budget_basis', 'over_by',
      'currency', 'also_told', 'recruiter'], True),
    ('mail_template_referral_recruiter', 'Somebody put a name forward',
     'When a colleague refers somebody for a role.',
     ['referrer', 'candidate', 'note'], True),
    ('mail_template_referral_open', 'A role is open to referrals',
     'When a role opens to referrals (a switch).', ['department', 'where'], True),
    ('mail_template_panel_invite', 'You are on an interview panel',
     'When an interview is arranged, to each panellist, with their scorecard link.',
     ['candidate', 'round', 'when', 'where', 'due', 'agenda'], True),
    ('mail_template_interview_recruiter', 'An interview is in the diary',
     'When an interview is arranged, to the recruiter.',
     ['candidate', 'round', 'when', 'video_link'], True),
    ('mail_template_feedback_ask', 'What did you think',
     'When an interview ends, to each panellist.', ['candidate', 'due'], True),
    ('mail_template_feedback_urgent', 'An opinion is late',
     'Once a day while a panellist’s opinion is late.', ['candidate', 'round'], True),
    ('mail_template_feedback_lead', 'An opinion is late (talent lead)',
     'When a late opinion has been chased and is still missing.',
     ['panellist', 'candidate', 'round', 'due'], True),
    ('mail_template_feedback_no_email', 'A panellist cannot be reminded',
     'When a late panellist has no email address, once per interview.',
     ['panellist', 'candidate', 'round'], True),
    ('mail_template_docreq_escalated', 'Papers still missing after the deadline',
     'When a candidate’s papers are late, to the talent lead.',
     ['candidate', 'deadline'], True),
    ('mail_template_offer_answered', 'The candidate has answered the offer',
     'When the candidate accepts or turns the offer down.',
     ['candidate', 'answer', 'comment', 'next_step'], True),
    ('mail_template_offer_signed', 'An offer is signed',
     'When the signed offer is recorded.', ['candidate', 'join_date'], True),
    ('mail_template_prejoin_buddy', 'Name a buddy for a new joiner',
     'When the manager is asked to name a buddy.',
     ['candidate', 'join_date', 'due'], True),
    ('mail_template_join_week', 'A week before somebody joins',
     'A week before the joining date: still on?', ['candidate', 'join_date'], True),
    ('mail_template_offer_closed', 'Somebody is joining',
     'When somebody is confirmed as joined, to their manager.',
     ['candidate', 'join_date'], True),
    ('mail_template_requisition_filled', 'A role is filled',
     'When everybody a role asked for has joined.',
     ['department', 'headcount', 'recruiter'], True),
    ('mail_template_share_granted', 'You were given access to a candidate',
     'When a recruiter shares parts of a candidate with a colleague.',
     ['granted_by', 'candidate', 'parts', 'note'], True),
]
STAFF_KEYS = [k for k, _n, _w, _t, _b in STAFF_ORDER]
STAFF_NAME = {k: n for k, n, _w, _t, _b in STAFF_ORDER}
STAFF_WHEN = {k: w for k, _n, w, _t, _b in STAFF_ORDER}
STAFF_EXTRA = {k: t for k, _n, _w, t, _b in STAFF_ORDER}
#: Every staff email can use these.
STAFF_COMMON = ['reader', 'role', 'brand']

#: Words for the editor's chips (the candidate ones are in `TOKEN_WORDS`).
STAFF_TOKEN_WORDS = {
    'reader': 'who reads it', 'candidate': 'the candidate', 'department': 'the department',
    'headcount': 'how many', 'wanted_by': 'wanted by', 'requested_for': 'who it is for',
    'asked_by': 'who asked', 'ask_message': 'the message with the ask',
    'reminder': 'reminder number (subject)', 'reminder_note': 'the reminder line',
    'sent_by': 'who sent it in', 'budget_line': 'the budget line',
    'asked': 'the amount asked for', 'budget': 'the budget', 'budget_basis': 'what the budget is',
    'over_by': 'over by', 'currency': 'the currency', 'also_told': 'who else was told',
    'recruiter': 'the recruiter', 'referrer': 'who referred them', 'note': 'their note',
    'due': 'wanted by', 'agenda': 'the agenda', 'round': 'the round',
    'panellist': 'the panellist', 'answer': 'their answer', 'comment': 'their comment',
    'granted_by': 'who shared it', 'parts': 'what they can see',
}

#: Product English per key: subject, body, button.
STAFF_EMAILS = {
    'mail_template_requisition_recruiter': {
        'subject': '{{role}} is yours to recruit',
        'button': 'Open the hiring board',
        'body': ("Hello {{reader}},\n\n{{role}} is on your desk: the hiring rule for its country "
                 "names you as the recruiter.\n\nPart of the business: {{department}}\nHow many: "
                 "{{headcount}}\nWhere: {{where}}\nWanted by: {{wanted_by}}\nFor: {{requested_for}}"
                 "\n\nYou can publish it and meet candidates straight away. The hiring request "
                 "only has to be agreed before an offer is sent.\n\nThe hiring team"),
    },
    'mail_template_requisition_recruiter_manager': {
        'subject': 'A new role for your team to fill: {{role}}',
        'button': 'Open the hiring board',
        'body': ("Hello {{reader}},\n\n{{role}} ({{headcount}} to find, in {{department}}) is "
                 "being recruited by {{recruiter}}.\n\nWhere: {{where}}\nWanted by: "
                 "{{wanted_by}}\n\nYou are told at the same time so that the role is not "
                 "invisible if they are away.\n\nThe hiring team"),
    },
    'mail_template_request_ask': {
        'subject': '{{reminder}}Please complete the hiring request for {{role}}',
        'button': 'Open the request',
        'body': ("Hello {{reader}},\n\n{{reminder_note}}\n\n{{asked_by}} asked you to complete "
                 "the hiring request for {{role}} ({{department}}).\n\n{{ask_message}}\n\nIt is "
                 "one page. It saves as you type, so you can stop and come back. Sending it in at "
                 "the end is your agreement to the role.\n\nThe link is yours; there is nothing to "
                 "sign in to. The role can already be advertised and candidates met. The request "
                 "only has to be agreed before an offer is sent.\n\nThe hiring team"),
    },
    'mail_template_request_sent_in': {
        'subject': 'The request for {{role}} is sent in',
        'button': 'Open the hiring board',
        'body': ("Hello {{reader}},\n\nThe hiring request for {{role}} has been sent in by "
                 "{{sent_by}}. That is their agreement. The Head of HR is asked to agree it "
                 "now.\n\n{{budget_line}}\n\nThe hiring team"),
    },
    'mail_template_request_agreed': {
        'subject': 'The request for {{role}} is agreed',
        'button': 'Open the hiring board',
        'body': ("Hello {{reader}},\n\nThe hiring request for {{role}} is agreed. When you have "
                 "the person you want, the offer can be sent.\n\nThe hiring team"),
    },
    'mail_template_budget_flag': {
        'subject': 'Over budget: {{role}}',
        'button': 'Open the hiring board',
        'body': ("Hello {{reader}},\n\nThe hiring request for {{role}} ({{headcount}} ×, "
                 "{{department}}) asks for more than the budget.\n\nAsked for: {{asked}}\n"
                 "Budget: {{budget}} ({{budget_basis}})\nOver by: {{over_by}}\nCurrency: "
                 "{{currency}}\n\nAlso told: {{also_told}}\n\nYou are told because you watch the "
                 "budget. Nothing is waiting for you and nothing is blocked. If the figure needs "
                 "a conversation, reply to the recruiter, {{recruiter}}.\n\nThe hiring team"),
    },
    'mail_template_referral_recruiter': {
        'subject': '{{referrer}} put someone forward for {{role}}',
        'button': 'Open the hiring board',
        'body': ("Hello {{reader}},\n\n{{referrer}} has put {{candidate}} forward for {{role}}."
                 "\n\n{{note}}\n\nThey are already in the pipeline for that role, tagged as a "
                 "referral, with whatever was attached. A referral answered in a week is worth "
                 "ten answered in a month: the person who sent it is watching.\n\nThe hiring team"),
    },
    'mail_template_referral_open': {
        'subject': 'Know someone for {{role}}?',
        'button': 'Refer someone',
        'body': ("Hello {{reader}},\n\nWe are hiring for {{role}} ({{department}}, {{where}}). "
                 "If you know somebody good, put them forward. It takes a minute and you can "
                 "follow how far they get.\n\nThe hiring team"),
    },
    'mail_template_panel_invite': {
        'subject': 'You are interviewing {{candidate}} — {{role}}',
        'button': 'Your scorecard',
        'body': ("Hello {{reader}},\n\nYou are on the panel for {{candidate}}, {{round}}, for "
                 "{{role}}.\n\nWhen: {{when}}\nWhere: {{where}}\nYour view, by: {{due}}\n\n"
                 "{{agenda}}\n\nOpen your scorecard after the interview, or keep it open during "
                 "it. It takes a few minutes, needs no sign-in, and your answers stay hidden from "
                 "the other panellists until everyone is in. The calendar file is attached.\n\n"
                 "The hiring team"),
    },
    'mail_template_interview_recruiter': {
        'subject': 'In the diary: {{candidate}} — {{role}}',
        'button': 'Open the hiring board',
        'body': ("Hello {{reader}},\n\n{{round}} with {{candidate}} is arranged for {{when}}. "
                 "Everybody on the panel has been invited, each with their own scorecard link."
                 "\n\nVideo link: {{video_link}}\n\nTheir views are wanted a working day after it "
                 "ends. Anybody who is late is reminded every day, and the talent lead is told "
                 "when an opinion is late.\n\nThe hiring team"),
    },
    'mail_template_feedback_ask': {
        'subject': 'How did it go with {{candidate}}?',
        'button': 'Fill in your scorecard',
        'body': ("Hello {{reader}},\n\nHow did it go? You have just interviewed {{candidate}} for "
                 "{{role}}. Fill in your scorecard while it is fresh.\n\nIt is wanted by {{due}}. "
                 "No sign-in is needed, and your answers stay hidden from the other panellists "
                 "until everyone is in.\n\nThe hiring team"),
    },
    'mail_template_feedback_urgent': {
        'subject': 'Still waiting on you: {{candidate}} ({{round}})',
        'button': 'Fill in your scorecard',
        'body': ("Hello {{reader}},\n\n{{candidate}} ({{role}}, {{round}}) is waiting to hear "
                 "from us, and we are waiting on your scorecard.\n\nYou will get one reminder a "
                 "day until it is in. If you did not end up interviewing them, tell the recruiter "
                 "and they will take you off.\n\nThe hiring team"),
    },
    'mail_template_feedback_lead': {
        'subject': 'Feedback overdue: {{panellist}} on {{candidate}}',
        'button': 'Open the hiring board',
        'body': ("Hello {{reader}},\n\n{{panellist}} interviewed {{candidate}} for {{role}} "
                 "({{round}}) and has not said what they thought. It was wanted by {{due}}.\n\n"
                 "They are reminded every day. The candidate is not held up: the recruiter can "
                 "move them on, and can enter the opinion for them if it arrived another way.\n\n"
                 "The hiring team"),
    },
    'mail_template_feedback_no_email': {
        'subject': 'Nobody can remind {{panellist}}: {{candidate}}',
        'button': 'Open the hiring board',
        'body': ("Hello {{reader}},\n\n{{panellist}} interviewed {{candidate}} for {{role}} "
                 "({{round}}) and has not said what they thought. There is no email address for "
                 "them, so no reminder can reach them.\n\nAsk them in person, or add their work "
                 "email on their employee record. The recruiter can also enter the opinion for "
                 "them.\n\nThe hiring team"),
    },
    'mail_template_docreq_escalated': {
        'subject': 'Papers still missing: {{candidate}}',
        'button': 'Open the hiring board',
        'body': ("Hello {{reader}},\n\n{{candidate}} was asked for their papers for {{role}} and "
                 "the deadline ({{deadline}}) has passed with some still missing. The recruiter "
                 "has a to-do; this is so it does not sit unnoticed. Nothing is blocked.\n\n"
                 "The hiring team"),
    },
    'mail_template_offer_answered': {
        'subject': '{{candidate}} has answered the offer',
        'button': 'Open the hiring board',
        'body': ("Hello {{reader}},\n\n{{candidate}} has answered the offer for {{role}}.\n\n"
                 "{{answer}}\n\n{{comment}}\n\n{{next_step}}\n\n{{brand}}"),
    },
    'mail_template_offer_signed': {
        'subject': '{{candidate}} signed — joining {{join_date}}',
        'button': 'Open the hiring board',
        'body': ("Hello {{reader}},\n\n{{candidate}} has signed the offer for {{role}} and is "
                 "expected to join on {{join_date}}.\n\nUntil they start they are still a "
                 "candidate: nothing is set up on the employee side yet. The recruiter is running "
                 "the \"Before they join\" list (a buddy, their laptop and a first chat with the "
                 "team) and you may get a short question about the buddy.\n\nNothing is needed "
                 "from you today. This is the heads-up.\n\n{{brand}}"),
    },
    'mail_template_prejoin_buddy': {
        'subject': 'Who will look after {{candidate}} in their first weeks?',
        'button': 'Name a buddy',
        'body': ("Hello {{reader}},\n\n{{candidate}} joins your team as {{role}} on "
                 "{{join_date}}.\n\nA buddy is the colleague they can ask the small questions: "
                 "where things are, who to talk to, how things are really done. Name one person, "
                 "or a couple if you like; the first one you choose is their buddy on day one."
                 "\n\nIt takes a minute and there is no sign-in. Please answer by {{due}}.\n\n"
                 "{{brand}}"),
    },
    'mail_template_join_week': {
        'subject': '{{candidate}} joins on {{join_date}} — still on?',
        'button': 'Answer',
        'body': ("Hello {{reader}},\n\n{{candidate}} joins as {{role}} on {{join_date}}. Is that "
                 "still right?\n\nPress the button and pick one: still on, the date changed, or "
                 "they will not join. Nothing changes until you confirm on that page.\n\nOne "
                 "answer from any of you is enough; the others will see it.\n\n{{brand}}"),
    },
    'mail_template_offer_closed': {
        'subject': '{{candidate}} has started — {{join_date}}',
        'button': 'Open the hiring board',
        'body': ("Hello {{reader}},\n\n{{candidate}} has started as {{role}} on {{join_date}}."
                 "\n\nTheir record, their contract and their pay package are all ready, and their "
                 "welcome checklist has started. You will be asked for the few things only you "
                 "can do: a desk, an introduction, their first week.\n\nNothing is needed from "
                 "you today. This is the heads-up.\n\n{{brand}}"),
    },
    'mail_template_requisition_filled': {
        'subject': '{{role}} is filled',
        'button': 'Open the hiring board',
        'body': ("Hello {{reader}},\n\n{{role}} ({{department}}) is filled. Everybody it asked "
                 "for has joined.\n\nPeople asked for: {{headcount}}\nRecruiter: {{recruiter}}"
                 "\n\nThe role is off the careers page and closed to referrals.\n\n"
                 "The hiring team"),
    },
    'mail_template_share_granted': {
        'subject': 'You were given access to {{candidate}} on {{role}}',
        'button': 'Open the hiring board',
        'body': ("Hello {{reader}},\n\n{{granted_by}} gave you access to {{candidate}}, a "
                 "candidate for {{role}}.\n\nYou can see: {{parts}}.\n\n{{note}}\n\nOnly what was "
                 "shared with you is open to you; everything else stays with the hiring team.\n\n"
                 "{{brand}}"),
    },
}

_VI_TEAM = 'Đội ngũ tuyển dụng'
_ID_TEAM = 'Tim rekrutmen'
_VI_BOARD = 'Mở bảng tuyển dụng'
_ID_BOARD = 'Buka papan rekrutmen'

#: Vietnamese and Bahasa Indonesia, by key. Placeholders are the English set.
STAFF_I18N = {
    'mail_template_requisition_recruiter': {
        'vi_VN': {
            'subject': 'Vị trí {{role}} được giao cho bạn tuyển dụng',
            'button': _VI_BOARD,
            'body': ("Chào {{reader}},\n\nVị trí {{role}} đã được giao cho bạn: quy tắc tuyển dụng "
                     "của quốc gia này chỉ định bạn là chuyên viên tuyển dụng.\n\nBộ phận: "
                     "{{department}}\nSố lượng: {{headcount}}\nĐịa điểm: {{where}}\nCần trước ngày: "
                     "{{wanted_by}}\nTuyển cho: {{requested_for}}\n\nBạn có thể đăng tuyển và gặp "
                     "ứng viên ngay. Yêu cầu tuyển dụng chỉ cần được duyệt trước khi gửi thư mời "
                     "nhận việc.\n\n" + _VI_TEAM),
        },
        'id_ID': {
            'subject': 'Posisi {{role}} kini menjadi tugas rekrutmen Anda',
            'button': _ID_BOARD,
            'body': ("Halo {{reader}},\n\nPosisi {{role}} kini ada di meja Anda: aturan rekrutmen "
                     "untuk negaranya menunjuk Anda sebagai perekrut.\n\nBagian: {{department}}\n"
                     "Jumlah: {{headcount}}\nLokasi: {{where}}\nDibutuhkan paling lambat: "
                     "{{wanted_by}}\nUntuk: {{requested_for}}\n\nAnda bisa langsung "
                     "memublikasikannya dan bertemu kandidat. Permintaan rekrutmen hanya perlu "
                     "disetujui sebelum penawaran dikirim.\n\n" + _ID_TEAM),
        },
    },
    'mail_template_requisition_recruiter_manager': {
        'vi_VN': {
            'subject': 'Vị trí mới cho nhóm của bạn: {{role}}',
            'button': _VI_BOARD,
            'body': ("Chào {{reader}},\n\nVị trí {{role}} (cần tuyển {{headcount}} người, thuộc "
                     "bộ phận {{department}}) do {{recruiter}} phụ trách tuyển dụng.\n\nĐịa điểm: "
                     "{{where}}\nCần trước ngày: {{wanted_by}}\n\nBạn được thông báo cùng lúc để "
                     "vị trí này không bị bỏ sót khi người phụ trách vắng mặt.\n\n" + _VI_TEAM),
        },
        'id_ID': {
            'subject': 'Posisi baru untuk diisi tim Anda: {{role}}',
            'button': _ID_BOARD,
            'body': ("Halo {{reader}},\n\nPosisi {{role}} ({{headcount}} orang dicari, di "
                     "{{department}}) sedang direkrut oleh {{recruiter}}.\n\nLokasi: {{where}}\n"
                     "Dibutuhkan sebelum: {{wanted_by}}\n\nAnda diberi tahu pada saat yang sama "
                     "agar posisi ini tidak terlewat jika perekrutnya sedang tidak ada.\n\n"
                     + _ID_TEAM),
        },
    },
    'mail_template_request_ask': {
        'vi_VN': {
            'subject': '{{reminder}}Vui lòng hoàn thành yêu cầu tuyển dụng cho vị trí {{role}}',
            'button': 'Mở yêu cầu',
            'body': ("Chào {{reader}},\n\n{{reminder_note}}\n\n{{asked_by}} đã nhờ bạn hoàn thành "
                     "yêu cầu tuyển dụng cho vị trí {{role}} ({{department}}).\n\n{{ask_message}}"
                     "\n\nChỉ có một trang. Nội dung được lưu ngay khi bạn gõ, nên bạn có thể dừng "
                     "lại và quay lại sau. Gửi yêu cầu ở cuối trang nghĩa là bạn đồng ý với vị trí "
                     "này.\n\nĐường dẫn này là của riêng bạn, không cần đăng nhập. Vị trí đã có thể "
                     "được đăng tuyển và gặp ứng viên. Yêu cầu chỉ cần được duyệt trước khi gửi thư "
                     "mời nhận việc.\n\n" + _VI_TEAM),
        },
        'id_ID': {
            'subject': '{{reminder}}Mohon lengkapi permintaan rekrutmen untuk posisi {{role}}',
            'button': 'Buka permintaan',
            'body': ("Halo {{reader}},\n\n{{reminder_note}}\n\n{{asked_by}} meminta Anda "
                     "melengkapi permintaan rekrutmen untuk posisi {{role}} ({{department}}).\n\n"
                     "{{ask_message}}\n\nHanya satu halaman. Isinya tersimpan saat Anda mengetik, "
                     "jadi Anda bisa berhenti dan kembali lagi nanti. Mengirimkannya di bagian akhir "
                     "berarti Anda menyetujui posisi ini.\n\nTautan ini khusus untuk Anda; tidak "
                     "perlu masuk akun. Posisi ini sudah bisa diiklankan dan kandidat sudah bisa "
                     "ditemui. Permintaan hanya perlu disetujui sebelum penawaran dikirim.\n\n"
                     + _ID_TEAM),
        },
    },
    'mail_template_request_sent_in': {
        'vi_VN': {
            'subject': 'Yêu cầu tuyển dụng cho vị trí {{role}} đã được gửi',
            'button': _VI_BOARD,
            'body': ("Chào {{reader}},\n\nYêu cầu tuyển dụng cho vị trí {{role}} đã được "
                     "{{sent_by}} gửi, đồng nghĩa với việc họ đồng ý. Trưởng phòng nhân sự đang "
                     "được đề nghị duyệt yêu cầu này.\n\n{{budget_line}}\n\n" + _VI_TEAM),
        },
        'id_ID': {
            'subject': 'Permintaan untuk posisi {{role}} sudah dikirim',
            'button': _ID_BOARD,
            'body': ("Halo {{reader}},\n\nPermintaan rekrutmen untuk posisi {{role}} telah dikirim "
                     "oleh {{sent_by}}. Itu berarti mereka setuju. Kepala HR kini diminta untuk "
                     "menyetujuinya.\n\n{{budget_line}}\n\n" + _ID_TEAM),
        },
    },
    'mail_template_request_agreed': {
        'vi_VN': {
            'subject': 'Yêu cầu tuyển dụng cho vị trí {{role}} đã được duyệt',
            'button': _VI_BOARD,
            'body': ("Chào {{reader}},\n\nYêu cầu tuyển dụng cho vị trí {{role}} đã được duyệt. "
                     "Khi bạn đã chọn được người phù hợp, có thể gửi thư mời nhận việc.\n\n"
                     + _VI_TEAM),
        },
        'id_ID': {
            'subject': 'Permintaan untuk posisi {{role}} sudah disetujui',
            'button': _ID_BOARD,
            'body': ("Halo {{reader}},\n\nPermintaan rekrutmen untuk posisi {{role}} sudah "
                     "disetujui. Begitu Anda menemukan orang yang tepat, penawaran bisa dikirim.\n\n"
                     + _ID_TEAM),
        },
    },
    'mail_template_budget_flag': {
        'vi_VN': {
            'subject': 'Vượt ngân sách: {{role}}',
            'button': _VI_BOARD,
            'body': ("Chào {{reader}},\n\nYêu cầu tuyển dụng cho vị trí {{role}} ({{headcount}} "
                     "người, {{department}}) đề nghị mức chi cao hơn ngân sách.\n\nĐề nghị: "
                     "{{asked}}\nNgân sách: {{budget}} ({{budget_basis}})\nVượt: {{over_by}}\n"
                     "Tiền tệ: {{currency}}\n\nNhững người cũng được báo: {{also_told}}\n\nBạn nhận "
                     "được email này vì bạn theo dõi ngân sách. Không có việc gì đang chờ bạn và "
                     "không có gì bị chặn. Nếu con số cần trao đổi thêm, hãy trả lời chuyên viên "
                     "tuyển dụng, {{recruiter}}.\n\n" + _VI_TEAM),
        },
        'id_ID': {
            'subject': 'Melebihi anggaran: {{role}}',
            'button': _ID_BOARD,
            'body': ("Halo {{reader}},\n\nPermintaan rekrutmen untuk posisi {{role}} "
                     "({{headcount}} orang, {{department}}) meminta lebih dari anggaran.\n\n"
                     "Diminta: {{asked}}\nAnggaran: {{budget}} ({{budget_basis}})\nKelebihan: "
                     "{{over_by}}\nMata uang: {{currency}}\n\nJuga diberi tahu: {{also_told}}\n\n"
                     "Anda menerima email ini karena Anda memantau anggaran. Tidak ada yang menunggu "
                     "Anda dan tidak ada yang diblokir. Jika angkanya perlu dibicarakan, balas ke "
                     "perekrut, {{recruiter}}.\n\n" + _ID_TEAM),
        },
    },
    'mail_template_referral_recruiter': {
        'vi_VN': {
            'subject': '{{referrer}} đã giới thiệu một người cho vị trí {{role}}',
            'button': _VI_BOARD,
            'body': ("Chào {{reader}},\n\n{{referrer}} đã giới thiệu {{candidate}} cho vị trí "
                     "{{role}}.\n\n{{note}}\n\nỨng viên đã có trong danh sách của vị trí này, được "
                     "gắn nhãn giới thiệu, kèm theo những gì đã được đính kèm. Một lời giới thiệu "
                     "được phản hồi trong một tuần đáng giá hơn nhiều so với phải chờ cả tháng: "
                     "người giới thiệu đang theo dõi.\n\n" + _VI_TEAM),
        },
        'id_ID': {
            'subject': '{{referrer}} merekomendasikan seseorang untuk posisi {{role}}',
            'button': _ID_BOARD,
            'body': ("Halo {{reader}},\n\n{{referrer}} merekomendasikan {{candidate}} untuk posisi "
                     "{{role}}.\n\n{{note}}\n\nKandidat ini sudah masuk ke daftar posisi tersebut, "
                     "ditandai sebagai rekomendasi, beserta lampirannya. Rekomendasi yang dijawab "
                     "dalam seminggu jauh lebih berharga daripada yang dijawab sebulan kemudian: "
                     "orang yang merekomendasikan sedang memantau.\n\n" + _ID_TEAM),
        },
    },
    'mail_template_referral_open': {
        'vi_VN': {
            'subject': 'Bạn có biết ai phù hợp với vị trí {{role}}?',
            'button': 'Giới thiệu ứng viên',
            'body': ("Chào {{reader}},\n\nChúng tôi đang tuyển vị trí {{role}} ({{department}}, "
                     "{{where}}). Nếu bạn biết ai giỏi, hãy giới thiệu họ. Chỉ mất một phút và bạn "
                     "có thể theo dõi họ đi được bao xa.\n\n" + _VI_TEAM),
        },
        'id_ID': {
            'subject': 'Kenal seseorang untuk posisi {{role}}?',
            'button': 'Rekomendasikan seseorang',
            'body': ("Halo {{reader}},\n\nKami sedang merekrut untuk posisi {{role}} "
                     "({{department}}, {{where}}). Jika Anda mengenal seseorang yang bagus, "
                     "rekomendasikan mereka. Hanya butuh satu menit dan Anda bisa mengikuti sejauh "
                     "mana prosesnya.\n\n" + _ID_TEAM),
        },
    },
    'mail_template_panel_invite': {
        'vi_VN': {
            'subject': 'Bạn sẽ phỏng vấn {{candidate}} — {{role}}',
            'button': 'Phiếu đánh giá của bạn',
            'body': ("Chào {{reader}},\n\nBạn có tên trong hội đồng phỏng vấn {{candidate}}, "
                     "{{round}}, cho vị trí {{role}}.\n\nThời gian: {{when}}\nĐịa điểm: {{where}}\n"
                     "Gửi nhận xét trước: {{due}}\n\n{{agenda}}\n\nHãy mở phiếu đánh giá sau buổi "
                     "phỏng vấn, hoặc mở sẵn trong lúc phỏng vấn. Chỉ mất vài phút, không cần đăng "
                     "nhập, và câu trả lời của bạn được ẩn với những người phỏng vấn khác cho đến "
                     "khi mọi người đều đã gửi. Tệp lịch được đính kèm.\n\n" + _VI_TEAM),
        },
        'id_ID': {
            'subject': 'Anda akan mewawancarai {{candidate}} — {{role}}',
            'button': 'Kartu penilaian Anda',
            'body': ("Halo {{reader}},\n\nAnda termasuk panel pewawancara untuk {{candidate}}, "
                     "{{round}}, posisi {{role}}.\n\nWaktu: {{when}}\nTempat: {{where}}\nPendapat "
                     "Anda, paling lambat: {{due}}\n\n{{agenda}}\n\nBuka kartu penilaian Anda "
                     "setelah wawancara, atau biarkan terbuka selama wawancara. Hanya butuh "
                     "beberapa menit, tanpa perlu masuk akun, dan jawaban Anda tidak terlihat oleh "
                     "pewawancara lain sampai semua sudah mengisi. Berkas kalender terlampir.\n\n"
                     + _ID_TEAM),
        },
    },
    'mail_template_interview_recruiter': {
        'vi_VN': {
            'subject': 'Đã lên lịch: {{candidate}} — {{role}}',
            'button': _VI_BOARD,
            'body': ("Chào {{reader}},\n\n{{round}} với {{candidate}} đã được sắp xếp vào {{when}}. "
                     "Mọi người trong hội đồng phỏng vấn đã được mời, mỗi người có đường dẫn phiếu "
                     "đánh giá riêng.\n\nĐường dẫn video: {{video_link}}\n\nNhận xét cần được gửi "
                     "trong vòng một ngày làm việc sau buổi phỏng vấn. Ai gửi trễ sẽ được nhắc mỗi "
                     "ngày, và trưởng nhóm tuyển dụng sẽ được báo khi nhận xét bị trễ.\n\n"
                     + _VI_TEAM),
        },
        'id_ID': {
            'subject': 'Terjadwal: {{candidate}} — {{role}}',
            'button': _ID_BOARD,
            'body': ("Halo {{reader}},\n\n{{round}} dengan {{candidate}} dijadwalkan pada {{when}}. "
                     "Semua anggota panel sudah diundang, masing-masing dengan tautan kartu "
                     "penilaian sendiri.\n\nTautan video: {{video_link}}\n\nPendapat mereka "
                     "dibutuhkan satu hari kerja setelah wawancara selesai. Siapa pun yang terlambat "
                     "diingatkan setiap hari, dan talent lead diberi tahu jika pendapat terlambat."
                     "\n\n" + _ID_TEAM),
        },
    },
    'mail_template_feedback_ask': {
        'vi_VN': {
            'subject': 'Buổi phỏng vấn với {{candidate}} thế nào?',
            'button': 'Điền phiếu đánh giá',
            'body': ("Chào {{reader}},\n\nBuổi phỏng vấn thế nào? Bạn vừa phỏng vấn {{candidate}} "
                     "cho vị trí {{role}}. Hãy điền phiếu đánh giá khi ấn tượng còn mới.\n\nHạn gửi: "
                     "{{due}}. Không cần đăng nhập, và câu trả lời của bạn được ẩn với những người "
                     "phỏng vấn khác cho đến khi mọi người đều đã gửi.\n\n" + _VI_TEAM),
        },
        'id_ID': {
            'subject': 'Bagaimana wawancara dengan {{candidate}}?',
            'button': 'Isi kartu penilaian',
            'body': ("Halo {{reader}},\n\nBagaimana hasilnya? Anda baru saja mewawancarai "
                     "{{candidate}} untuk posisi {{role}}. Isi kartu penilaian Anda selagi masih "
                     "segar.\n\nDibutuhkan paling lambat {{due}}. Tidak perlu masuk akun, dan "
                     "jawaban Anda tidak terlihat oleh pewawancara lain sampai semua sudah mengisi."
                     "\n\n" + _ID_TEAM),
        },
    },
    'mail_template_feedback_urgent': {
        'vi_VN': {
            'subject': 'Vẫn đang chờ bạn: {{candidate}} ({{round}})',
            'button': 'Điền phiếu đánh giá',
            'body': ("Chào {{reader}},\n\n{{candidate}} ({{role}}, {{round}}) đang chờ phản hồi từ "
                     "chúng tôi, và chúng tôi đang chờ phiếu đánh giá của bạn.\n\nBạn sẽ nhận một "
                     "lời nhắc mỗi ngày cho đến khi gửi. Nếu cuối cùng bạn không phỏng vấn ứng viên "
                     "này, hãy báo chuyên viên tuyển dụng để họ gỡ tên bạn.\n\n" + _VI_TEAM),
        },
        'id_ID': {
            'subject': 'Masih menunggu Anda: {{candidate}} ({{round}})',
            'button': 'Isi kartu penilaian',
            'body': ("Halo {{reader}},\n\n{{candidate}} ({{role}}, {{round}}) sedang menunggu kabar "
                     "dari kami, dan kami sedang menunggu kartu penilaian Anda.\n\nAnda akan "
                     "menerima satu pengingat setiap hari sampai kartu itu masuk. Jika ternyata Anda "
                     "tidak jadi mewawancarai kandidat ini, beri tahu perekrut agar nama Anda "
                     "dihapus.\n\n" + _ID_TEAM),
        },
    },
    'mail_template_feedback_lead': {
        'vi_VN': {
            'subject': 'Nhận xét bị trễ: {{panellist}} về {{candidate}}',
            'button': _VI_BOARD,
            'body': ("Chào {{reader}},\n\n{{panellist}} đã phỏng vấn {{candidate}} cho vị trí "
                     "{{role}} ({{round}}) nhưng chưa gửi nhận xét. Hạn gửi là {{due}}.\n\nHọ được "
                     "nhắc mỗi ngày. Ứng viên không bị giữ lại: chuyên viên tuyển dụng có thể chuyển "
                     "ứng viên sang bước tiếp theo, và có thể nhập nhận xét thay họ nếu nhận được "
                     "bằng cách khác.\n\n" + _VI_TEAM),
        },
        'id_ID': {
            'subject': 'Pendapat terlambat: {{panellist}} tentang {{candidate}}',
            'button': _ID_BOARD,
            'body': ("Halo {{reader}},\n\n{{panellist}} sudah mewawancarai {{candidate}} untuk "
                     "posisi {{role}} ({{round}}) tetapi belum menyampaikan pendapatnya. Batas "
                     "waktunya {{due}}.\n\nMereka diingatkan setiap hari. Kandidat tidak tertahan: "
                     "perekrut bisa memindahkan kandidat ke tahap berikutnya, dan bisa memasukkan "
                     "pendapat itu atas nama mereka jika diterima lewat cara lain.\n\n" + _ID_TEAM),
        },
    },
    'mail_template_feedback_no_email': {
        'vi_VN': {
            'subject': 'Không thể nhắc {{panellist}}: {{candidate}}',
            'button': _VI_BOARD,
            'body': ("Chào {{reader}},\n\n{{panellist}} đã phỏng vấn {{candidate}} cho vị trí "
                     "{{role}} ({{round}}) nhưng chưa gửi nhận xét. Không có địa chỉ email của họ, "
                     "nên không lời nhắc nào đến được với họ.\n\nHãy hỏi trực tiếp, hoặc thêm email "
                     "công việc vào hồ sơ nhân viên của họ. Chuyên viên tuyển dụng cũng có thể nhập "
                     "nhận xét thay họ.\n\n" + _VI_TEAM),
        },
        'id_ID': {
            'subject': 'Tidak ada yang bisa mengingatkan {{panellist}}: {{candidate}}',
            'button': _ID_BOARD,
            'body': ("Halo {{reader}},\n\n{{panellist}} sudah mewawancarai {{candidate}} untuk "
                     "posisi {{role}} ({{round}}) tetapi belum menyampaikan pendapatnya. Tidak ada "
                     "alamat email mereka, jadi pengingat tidak bisa sampai.\n\nTanyakan langsung, "
                     "atau tambahkan email kerja di data karyawan mereka. Perekrut juga bisa "
                     "memasukkan pendapat itu atas nama mereka.\n\n" + _ID_TEAM),
        },
    },
    'mail_template_docreq_escalated': {
        'vi_VN': {
            'subject': 'Vẫn thiếu giấy tờ: {{candidate}}',
            'button': _VI_BOARD,
            'body': ("Chào {{reader}},\n\n{{candidate}} đã được yêu cầu nộp giấy tờ cho vị trí "
                     "{{role}} và đã quá hạn ({{deadline}}) mà vẫn còn thiếu. Chuyên viên tuyển dụng "
                     "đã có việc cần làm; email này để việc đó không bị bỏ quên. Không có gì bị "
                     "chặn.\n\n" + _VI_TEAM),
        },
        'id_ID': {
            'subject': 'Dokumen masih kurang: {{candidate}}',
            'button': _ID_BOARD,
            'body': ("Halo {{reader}},\n\n{{candidate}} sudah diminta mengirim dokumen untuk "
                     "posisi {{role}} dan batas waktunya ({{deadline}}) sudah lewat, tetapi masih "
                     "ada yang kurang. Perekrut sudah mendapat tugas; email ini agar tidak terlewat. "
                     "Tidak ada yang diblokir.\n\n" + _ID_TEAM),
        },
    },
    'mail_template_offer_answered': {
        'vi_VN': {
            'subject': '{{candidate}} đã trả lời thư mời nhận việc',
            'button': _VI_BOARD,
            'body': ("Chào {{reader}},\n\n{{candidate}} đã trả lời thư mời nhận việc cho vị trí "
                     "{{role}}.\n\n{{answer}}\n\n{{comment}}\n\n{{next_step}}\n\n{{brand}}"),
        },
        'id_ID': {
            'subject': '{{candidate}} sudah menjawab penawaran',
            'button': _ID_BOARD,
            'body': ("Halo {{reader}},\n\n{{candidate}} sudah menjawab penawaran untuk posisi "
                     "{{role}}.\n\n{{answer}}\n\n{{comment}}\n\n{{next_step}}\n\n{{brand}}"),
        },
    },
    'mail_template_offer_signed': {
        'vi_VN': {
            'subject': '{{candidate}} đã ký — vào làm ngày {{join_date}}',
            'button': _VI_BOARD,
            'body': ("Chào {{reader}},\n\n{{candidate}} đã ký thư mời nhận việc cho vị trí {{role}} "
                     "và dự kiến vào làm ngày {{join_date}}.\n\nCho đến ngày bắt đầu, họ vẫn là ứng "
                     "viên: chưa có gì được thiết lập ở phía nhân viên. Chuyên viên tuyển dụng đang "
                     "thực hiện danh sách \"Trước khi vào làm\" (người đồng hành, máy tính và buổi "
                     "gặp đầu tiên với nhóm), và bạn có thể nhận một câu hỏi ngắn về người đồng "
                     "hành.\n\nHôm nay bạn không cần làm gì. Đây chỉ là thông báo trước.\n\n"
                     "{{brand}}"),
        },
        'id_ID': {
            'subject': '{{candidate}} sudah tanda tangan — bergabung {{join_date}}',
            'button': _ID_BOARD,
            'body': ("Halo {{reader}},\n\n{{candidate}} sudah menandatangani penawaran untuk posisi "
                     "{{role}} dan diperkirakan bergabung pada {{join_date}}.\n\nSampai hari "
                     "pertamanya, mereka masih berstatus kandidat: belum ada yang disiapkan di sisi "
                     "karyawan. Perekrut sedang menjalankan daftar \"Sebelum mereka bergabung\" "
                     "(buddy, laptop, dan obrolan pertama dengan tim), dan Anda mungkin akan menerima "
                     "pertanyaan singkat tentang buddy.\n\nTidak ada yang perlu Anda lakukan hari "
                     "ini. Ini sekadar pemberitahuan awal.\n\n{{brand}}"),
        },
    },
    'mail_template_prejoin_buddy': {
        'vi_VN': {
            'subject': 'Ai sẽ đồng hành cùng {{candidate}} trong những tuần đầu?',
            'button': 'Chọn người đồng hành',
            'body': ("Chào {{reader}},\n\n{{candidate}} sẽ gia nhập nhóm của bạn với vị trí "
                     "{{role}} vào {{join_date}}.\n\nNgười đồng hành là đồng nghiệp mà họ có thể hỏi "
                     "những điều nhỏ: đồ đạc ở đâu, nên nói chuyện với ai, mọi việc thực sự được làm "
                     "thế nào. Hãy chọn một người, hoặc vài người nếu bạn muốn; người đầu tiên bạn "
                     "chọn sẽ là người đồng hành trong ngày đầu.\n\nChỉ mất một phút và không cần "
                     "đăng nhập. Vui lòng trả lời trước {{due}}.\n\n{{brand}}"),
        },
        'id_ID': {
            'subject': 'Siapa yang akan mendampingi {{candidate}} di minggu-minggu pertamanya?',
            'button': 'Tunjuk buddy',
            'body': ("Halo {{reader}},\n\n{{candidate}} akan bergabung dengan tim Anda sebagai "
                     "{{role}} pada {{join_date}}.\n\nBuddy adalah rekan kerja tempat mereka bisa "
                     "menanyakan hal-hal kecil: di mana barang-barang, siapa yang perlu dihubungi, "
                     "bagaimana pekerjaan benar-benar dilakukan. Tunjuk satu orang, atau beberapa "
                     "jika Anda mau; orang pertama yang Anda pilih menjadi buddy mereka di hari "
                     "pertama.\n\nHanya butuh satu menit dan tanpa perlu masuk akun. Mohon jawab "
                     "paling lambat {{due}}.\n\n{{brand}}"),
        },
    },
    'mail_template_join_week': {
        'vi_VN': {
            'subject': '{{candidate}} vào làm ngày {{join_date}} — vẫn đúng chứ?',
            'button': 'Trả lời',
            'body': ("Chào {{reader}},\n\n{{candidate}} sẽ vào làm với vị trí {{role}} ngày "
                     "{{join_date}}. Thông tin này vẫn đúng chứ?\n\nBấm nút bên dưới và chọn một: "
                     "vẫn như cũ, ngày đã thay đổi, hoặc họ sẽ không vào làm. Không có gì thay đổi "
                     "cho đến khi bạn xác nhận trên trang đó.\n\nChỉ cần một người trả lời; những "
                     "người khác sẽ thấy câu trả lời.\n\n{{brand}}"),
        },
        'id_ID': {
            'subject': '{{candidate}} bergabung pada {{join_date}} — masih sesuai?',
            'button': 'Jawab',
            'body': ("Halo {{reader}},\n\n{{candidate}} bergabung sebagai {{role}} pada "
                     "{{join_date}}. Apakah itu masih benar?\n\nTekan tombol di bawah dan pilih "
                     "salah satu: tetap, tanggalnya berubah, atau mereka tidak jadi bergabung. Tidak "
                     "ada yang berubah sampai Anda mengonfirmasi di halaman itu.\n\nSatu jawaban "
                     "dari salah satu dari Anda sudah cukup; yang lain akan melihatnya.\n\n"
                     "{{brand}}"),
        },
    },
    'mail_template_offer_closed': {
        'vi_VN': {
            'subject': '{{candidate}} đã bắt đầu làm việc — {{join_date}}',
            'button': _VI_BOARD,
            'body': ("Chào {{reader}},\n\n{{candidate}} đã bắt đầu làm việc với vị trí {{role}} "
                     "ngày {{join_date}}.\n\nHồ sơ, hợp đồng và gói lương của họ đều đã sẵn sàng, "
                     "và danh sách chào đón đã bắt đầu. Bạn sẽ được nhờ làm vài việc chỉ bạn mới "
                     "làm được: chỗ ngồi, lời giới thiệu, tuần đầu tiên của họ.\n\nHôm nay bạn không "
                     "cần làm gì. Đây chỉ là thông báo trước.\n\n{{brand}}"),
        },
        'id_ID': {
            'subject': '{{candidate}} sudah mulai bekerja — {{join_date}}',
            'button': _ID_BOARD,
            'body': ("Halo {{reader}},\n\n{{candidate}} sudah mulai bekerja sebagai {{role}} pada "
                     "{{join_date}}.\n\nData karyawan, kontrak, dan paket gajinya sudah siap, dan "
                     "daftar sambutannya sudah dimulai. Anda akan diminta melakukan beberapa hal "
                     "yang hanya bisa Anda lakukan: meja kerja, perkenalan, minggu pertama mereka."
                     "\n\nTidak ada yang perlu Anda lakukan hari ini. Ini sekadar pemberitahuan awal."
                     "\n\n{{brand}}"),
        },
    },
    'mail_template_requisition_filled': {
        'vi_VN': {
            'subject': 'Vị trí {{role}} đã tuyển đủ',
            'button': _VI_BOARD,
            'body': ("Chào {{reader}},\n\nVị trí {{role}} ({{department}}) đã tuyển đủ. Tất cả "
                     "những người cần tuyển đã vào làm.\n\nSố lượng cần tuyển: {{headcount}}\n"
                     "Chuyên viên tuyển dụng: {{recruiter}}\n\nVị trí đã được gỡ khỏi trang tuyển "
                     "dụng và đã đóng giới thiệu ứng viên.\n\n" + _VI_TEAM),
        },
        'id_ID': {
            'subject': 'Posisi {{role}} sudah terisi',
            'button': _ID_BOARD,
            'body': ("Halo {{reader}},\n\nPosisi {{role}} ({{department}}) sudah terisi. Semua "
                     "orang yang dibutuhkan sudah bergabung.\n\nJumlah yang dibutuhkan: "
                     "{{headcount}}\nPerekrut: {{recruiter}}\n\nPosisi ini sudah dihapus dari "
                     "halaman karier dan ditutup untuk referensi.\n\n" + _ID_TEAM),
        },
    },
    'mail_template_share_granted': {
        'vi_VN': {
            'subject': 'Bạn được cấp quyền xem {{candidate}} cho vị trí {{role}}',
            'button': _VI_BOARD,
            'body': ("Chào {{reader}},\n\n{{granted_by}} đã cấp cho bạn quyền xem {{candidate}}, "
                     "ứng viên cho vị trí {{role}}.\n\nBạn có thể xem: {{parts}}.\n\n{{note}}\n\n"
                     "Bạn chỉ xem được những gì được chia sẻ với bạn; mọi thông tin khác vẫn thuộc "
                     "về đội ngũ tuyển dụng.\n\n{{brand}}"),
        },
        'id_ID': {
            'subject': 'Anda diberi akses ke {{candidate}} untuk posisi {{role}}',
            'button': _ID_BOARD,
            'body': ("Halo {{reader}},\n\n{{granted_by}} memberi Anda akses ke {{candidate}}, "
                     "kandidat untuk posisi {{role}}.\n\nYang bisa Anda lihat: {{parts}}.\n\n"
                     "{{note}}\n\nHanya yang dibagikan kepada Anda yang terbuka untuk Anda; "
                     "selebihnya tetap di tim rekrutmen.\n\n{{brand}}"),
        },
    },
}

#: Words the CODE puts into a staff email, in the email's own language.
STAFF_WORDS = {
    'en_US': {
        'reader': 'there', 'reminder': 'Reminder %s: ',
        'reminder_note': 'A friendly reminder: this is reminder %s.',
        'sent_by': 'the manager', 'round': 'Round %s',
        'accepted': 'They have accepted.', 'declined': 'They have turned it down.',
        'next_accepted': ('Get the signed copy back and record it on the offer. That is what '
                          'turns them into a joiner.'),
        'next_declined': ('Nothing has changed on the board: the role is still open and they are '
                          'still a candidate. It is worth asking why. It is usually the money or '
                          'the notice period.'),
        'budget_left': 'left in the %s budget this year',
        'budget_confirmed': 'confirmed for this role',
        'two_currencies': 'cannot be worked out: the figures are in different currencies',
        'budget_line': 'Over budget: %(asked)s asked for, %(budget)s %(basis)s, over by %(over)s.',
        'auto_sent': 'Sent by the automation: %s', 'board': 'Open the hiring board',
        'hiring': 'Hiring',
    },
    'vi_VN': {
        'reader': 'anh/chị', 'reminder': 'Nhắc lần %s: ',
        'reminder_note': 'Lời nhắc nhẹ: đây là lần nhắc thứ %s.',
        'sent_by': 'người quản lý', 'round': 'Vòng %s',
        'accepted': 'Ứng viên đã đồng ý.', 'declined': 'Ứng viên đã từ chối.',
        'next_accepted': ('Hãy nhận lại bản đã ký và ghi nhận trên thư mời. Đó là bước để ứng viên '
                          'trở thành người sắp vào làm.'),
        'next_declined': ('Trên bảng tuyển dụng không có gì thay đổi: vị trí vẫn mở và họ vẫn là '
                          'ứng viên. Nên hỏi lý do. Thường là vì mức lương hoặc thời gian báo '
                          'nghỉ việc.'),
        'budget_left': 'còn lại trong ngân sách %s năm nay',
        'budget_confirmed': 'đã xác nhận cho vị trí này',
        'two_currencies': 'không tính được: các con số dùng các loại tiền tệ khác nhau',
        'budget_line': 'Vượt ngân sách: đề nghị %(asked)s, ngân sách %(budget)s %(basis)s, vượt %(over)s.',
        'auto_sent': 'Gửi bởi quy tắc tự động: %s', 'board': 'Mở bảng tuyển dụng',
        'hiring': 'Tuyển dụng',
    },
    'id_ID': {
        'reader': 'Bapak/Ibu', 'reminder': 'Pengingat %s: ',
        'reminder_note': 'Pengingat ramah: ini pengingat ke-%s.',
        'sent_by': 'manajer', 'round': 'Putaran %s',
        'accepted': 'Kandidat menerima penawaran.', 'declined': 'Kandidat menolak penawaran.',
        'next_accepted': ('Minta salinan yang sudah ditandatangani dan catat di penawaran. Itulah '
                          'yang menjadikan mereka karyawan baru.'),
        'next_declined': ('Tidak ada yang berubah di papan: posisi masih terbuka dan mereka masih '
                          'kandidat. Ada baiknya menanyakan alasannya. Biasanya soal gaji atau masa '
                          'pemberitahuan.'),
        'budget_left': 'sisa anggaran %s tahun ini',
        'budget_confirmed': 'yang dikonfirmasi untuk posisi ini',
        'two_currencies': 'tidak bisa dihitung: angkanya memakai mata uang berbeda',
        'budget_line': 'Melebihi anggaran: diminta %(asked)s, anggaran %(budget)s %(basis)s, lebih %(over)s.',
        'auto_sent': 'Dikirim oleh otomasi: %s', 'board': 'Buka papan rekrutmen',
        'hiring': 'Rekrutmen',
    },
}


def staff_words(lang):
    return STAFF_WORDS.get(lang) or STAFF_WORDS['en_US']


def staff_sample(lang):
    """The sample details the editor's preview and "Send me a test" use."""
    w = staff_words(lang)
    return {
        'reader': 'Linh Tran', 'role': 'Territory Manager', 'candidate': 'Nguyễn Thị Lan',
        'department': 'Sales', 'headcount': '2', 'where': 'Ho Chi Minh City',
        'wanted_by': 'Friday 30 January', 'requested_for': 'Minh Pham', 'asked_by': 'Linh Tran',
        'ask_message': '', 'reminder': '', 'reminder_note': '', 'sent_by': 'Minh Pham',
        'budget_line': w['budget_line'] % {'asked': '45,000,000 ₫', 'budget': '40,000,000 ₫',
                                           'basis': '(%s)' % (w['budget_left'] % 'Sales'),
                                           'over': '5,000,000 ₫'},
        'asked': '45,000,000 ₫', 'budget': '40,000,000 ₫',
        'budget_basis': w['budget_left'] % 'Sales', 'over_by': '5,000,000 ₫', 'currency': 'VND',
        'also_told': 'Minh Pham', 'recruiter': 'Linh Tran', 'referrer': 'An Le', 'note': '',
        'round': w['round'] % 2, 'when': 'Tuesday 7 October, 10:00 (Ho Chi Minh)',
        'due': 'Wednesday 8 October, 17:00 (Ho Chi Minh)', 'agenda': '', 'video_link': '',
        'panellist': 'An Le', 'deadline': 'Friday 10 October', 'answer': w['accepted'],
        'comment': '', 'next_step': w['next_accepted'], 'join_date': 'Monday 3 November',
        'granted_by': 'Linh Tran', 'parts': 'profile, CV, scorecards',
        'link': 'https://example.com/your-own-page',
    }
