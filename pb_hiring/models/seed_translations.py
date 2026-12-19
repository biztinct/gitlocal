"""Translations of product-owned Hiring seed text."""

from lxml import etree

from odoo.modules.module import get_manifest
from odoo.tools import file_open


WORDS = {
    'Recruiter review': (
        'Chuyên viên tuyển dụng xem xét',
        'Ulasan perekrut'),
    "A short conversation: are they who the CV says, and is it worth the panel's time?": (
        'Một cuộc trao đổi ngắn: ứng viên có đúng như CV mô tả không, và có đáng để hội đồng dành thời gian không?',
        'Dalam percakapan singkat ini, periksa apakah pengalaman mereka sesuai dengan CV dan apakah mereka siap bertemu panel.'),
    'How did the conversation go?': (
        'Buổi trao đổi diễn ra thế nào?',
        'Bagaimana percakapannya?'),
    'Two or three sentences a hiring manager can read in ten seconds.': (
        'Hai hoặc ba câu mà quản lý tuyển dụng đọc được trong mười giây.',
        'Tulis dua atau tiga kalimat yang bisa dibaca manajer perekrutan dalam sepuluh detik.'),
    'Overall fit': (
        'Mức độ phù hợp chung',
        'Kecocokan secara keseluruhan'),
    'Five: you would put them in front of the panel tomorrow.': (
        'Năm sao: bạn sẵn sàng đưa họ gặp hội đồng ngay ngày mai.',
        'Nilai lima jika Anda siap mempertemukan mereka dengan panel besok.'),
    'Anything to check in the next round?': (
        'Có gì cần kiểm tra ở vòng tiếp theo không?',
        'Apa yang perlu diperiksa pada tahap berikutnya?'),
    'A doubt, a gap in the CV, a number to test.': (
        'Một điểm nghi ngờ, một khoảng trống trong CV, một con số cần kiểm chứng.',
        'Misalnya, hal yang masih meragukan, jeda dalam riwayat kerja, atau angka yang perlu diperiksa.'),
    'Tech': (
        'Kỹ thuật',
        'Teknologi'),
    'Score what you saw, not what the CV says.': (
        'Chấm điểm theo những gì bạn thấy, không theo những gì CV ghi.',
        'Beri nilai berdasarkan apa yang Anda lihat saat wawancara.'),
    'Skills for the role': (
        'Kỹ năng cho vị trí',
        'Keterampilan untuk peran ini'),
    'Five: they have done this exact work well.': (
        'Năm sao: họ đã làm tốt đúng công việc này.',
        'Nilai lima jika mereka pernah melakukan pekerjaan yang sama dengan baik.'),
    'Problem solving': (
        'Giải quyết vấn đề',
        'Pemecahan masalah'),
    'Five: given a problem they had never seen, they asked the right question first.': (
        'Năm sao: gặp một vấn đề chưa từng thấy, họ đặt đúng câu hỏi ngay từ đầu.',
        'Nilai lima jika mereka mengajukan pertanyaan yang tepat saat menghadapi masalah baru.'),
    'Depth': (
        'Chiều sâu',
        'Kedalaman pemahaman'),
    'Five: they went two levels deeper than you asked.': (
        'Năm sao: họ đi sâu hơn hai bậc so với câu bạn hỏi.',
        'Nilai lima jika penjelasan mereka dua tingkat lebih mendalam dari yang Anda minta.'),
    'Strengths': (
        'Điểm mạnh',
        'Kelebihan'),
    'Concerns': (
        'Điểm cần lưu ý',
        'Hal yang perlu diperhatikan'),
    'Business roles': (
        'Khối nghiệp vụ',
        'Peran bisnis'),
    'One thing they did well and one thing that worried you is more use than a paragraph of adjectives.': (
        'Một điểm họ làm tốt và một điểm khiến bạn lo ngại có ích hơn cả một đoạn tính từ.',
        'Sebutkan satu hal yang mereka lakukan dengan baik dan satu hal yang membuat Anda ragu. Contoh seperti ini lebih membantu daripada deskripsi panjang.'),
    'Communication': (
        'Giao tiếp',
        'Komunikasi'),
    'Five: a person outside their field would have followed every word.': (
        'Năm sao: một người ngoài ngành cũng hiểu được từng lời họ nói.',
        'Nilai lima jika orang di luar bidang mereka pun bisa memahami seluruh penjelasannya.'),
    'Values and ways of working': (
        'Giá trị và cách làm việc',
        'Nilai dan cara kerja'),
    'Five: you would put them in a room with a difficult colleague without worrying.': (
        'Năm sao: bạn yên tâm để họ làm việc cùng một đồng nghiệp khó tính.',
        'Nilai lima jika Anda yakin mereka bisa bekerja dengan rekan yang sulit diajak bekerja sama.'),
    'Operations': (
        'Vận hành',
        'Operasional'),
    'For roles in the field, on a site or on the road.': (
        'Dành cho vị trí làm việc thực địa, tại công trường hoặc di chuyển thường xuyên.',
        'Untuk pekerjaan di lapangan, di lokasi proyek, atau di jalan.'),
    'Field readiness': (
        'Sẵn sàng làm việc thực địa',
        'Kesiapan bekerja di lapangan'),
    'Five: they could run a day in the field on their own next week.': (
        'Năm sao: ngay tuần sau họ đã có thể tự mình đảm nhận một ngày làm việc thực địa.',
        'Nilai lima jika minggu depan mereka sudah bisa bekerja sendiri seharian di lapangan.'),
    'Judgement in scenarios': (
        'Khả năng phán đoán theo tình huống',
        'Pertimbangan dalam menghadapi situasi'),
    'Five: their answer to the scenario is the one you would give.': (
        'Năm sao: câu trả lời của họ cho tình huống chính là câu trả lời bạn sẽ đưa ra.',
        'Nilai lima jika Anda juga akan memilih jawaban mereka untuk situasi tersebut.'),
    'What stood out': (
        'Điểm nổi bật',
        'Hal yang menonjol'),
    'Sales and marketing': (
        'Kinh doanh và tiếp thị',
        'Penjualan dan pemasaran'),
    'For sales, marketing and partnership roles.': (
        'Dành cho vị trí kinh doanh, marketing và hợp tác đối tác.',
        'Untuk peran di bidang penjualan, pemasaran, dan kemitraan.'),
    'Commercial reasoning': (
        'Tư duy kinh doanh',
        'Pertimbangan bisnis'),
    'Five: they found the money in the case without being led.': (
        'Năm sao: họ tự tìm ra cơ hội doanh thu trong tình huống mà không cần gợi ý.',
        'Nilai lima jika mereka menemukan sendiri peluang pendapatan dalam studi kasus.'),
    'Stakeholder skills': (
        'Kỹ năng làm việc với các bên liên quan',
        'Kemampuan bekerja dengan pihak terkait'),
    'Five: you would send them to your hardest customer.': (
        'Năm sao: bạn sẵn sàng cử họ gặp khách hàng khó tính nhất của mình.',
        'Nilai lima jika Anda percaya mereka bisa menangani pelanggan Anda yang paling sulit.'),
    'Ask {manager} to name a buddy': (
        'Nhờ {manager} chọn người kèm cặp',
        'Minta {manager} menunjuk pendamping'),
    'Ask {name} for their laptop preferences': (
        'Hỏi {name} muốn dùng máy tính xách tay thế nào',
        'Tanyakan kepada {name} laptop seperti apa yang mereka inginkan'),
    'Set up a meet-the-team chat': (
        'Sắp xếp buổi gặp gỡ nhóm',
        'Atur pertemuan untuk berkenalan dengan tim'),
    'Send the first-day details': (
        'Gửi thông tin về ngày làm việc đầu tiên',
        'Kirim informasi tentang hari pertama'),
    'Who they are': (
        'Danh tính của ứng viên',
        'Identitas kandidat'),
    'A government photo ID, and the name on it matches the name on the offer.': (
        'Kiểm tra giấy tờ tùy thân có ảnh do cơ quan nhà nước cấp. Họ tên phải khớp với thư mời làm việc.',
        'Periksa tanda pengenal resmi berfoto. Namanya harus sama dengan yang tertera di surat penawaran.'),
    'Their highest qualification': (
        'Bằng cấp cao nhất của ứng viên',
        'Pendidikan tertinggi kandidat'),
    'The certificate exists and the institution confirms it, or the candidate has told us it cannot be confirmed and why.': (
        'Kiểm tra bằng và xác nhận với nơi cấp. Nếu không thể xác nhận, ghi lại lý do ứng viên cung cấp.',
        'Pastikan ijazahnya tersedia dan sudah dikonfirmasi oleh lembaga penerbit. Jika tidak bisa dikonfirmasi, catat alasan dari kandidat.'),
    'Their last employer': (
        'Nơi làm việc gần nhất',
        'Tempat kerja terakhir'),
    'The dates and the job title match what they told us. A company that will only confirm dates is a normal answer, not a problem.': (
        'Kiểm tra thời gian làm việc và chức danh theo lời ứng viên. Nếu công ty chỉ xác nhận thời gian làm việc thì vẫn chấp nhận được.',
        'Periksa apakah tanggal kerja dan jabatan sesuai dengan keterangan kandidat. Wajar jika perusahaan hanya dapat mengonfirmasi tanggal kerja.'),
    'The employer before that': (
        'Nơi làm việc trước đó',
        'Tempat kerja sebelumnya'),
    'The same again. Mark it "does not apply" for a first job — that is an answer, not a gap.': (
        'Kiểm tra tương tự. Nếu đây là công việc đầu tiên của ứng viên, chọn “Không áp dụng” để ghi nhận câu trả lời.',
        'Lakukan pemeriksaan yang sama. Jika ini pekerjaan pertama kandidat, pilih “Tidak berlaku” agar jawabannya tercatat.'),
    'Two people who have worked with them': (
        'Hai người từng làm việc với ứng viên',
        'Dua orang yang pernah bekerja bersama kandidat'),
    'Both spoken to, and at least one of them managed them. Write down what they said, not whether they were positive.': (
        'Trao đổi với cả hai người. Ít nhất một người từng quản lý ứng viên. Ghi lại nội dung họ chia sẻ, đừng chỉ ghi là nhận xét tích cực hay tiêu cực.',
        'Hubungi keduanya. Setidaknya satu orang pernah menjadi atasan kandidat. Catat apa yang mereka sampaikan, termasuk rincian tanggapan mereka.'),
    'Criminal record check': (
        'Kiểm tra lý lịch tư pháp',
        'Pemeriksaan catatan kriminal'),
    'Only where the role and the law call for it. Leave it alone otherwise.': (
        'Chỉ kiểm tra khi công việc và quy định pháp luật yêu cầu. Các trường hợp khác có thể bỏ qua.',
        'Lakukan hanya jika diperlukan untuk peran tersebut dan diwajibkan oleh hukum. Jika tidak, lewati.'),
    'Your passport or ID card': (
        'Hộ chiếu hoặc thẻ căn cước của bạn',
        'Paspor atau kartu identitas Anda'),
    'A clear photograph or scan of the page with your picture and details on it.': (
        'Gửi ảnh chụp hoặc bản quét rõ nét của trang có ảnh và thông tin cá nhân.',
        'Kirim foto atau pindaian yang jelas dari halaman yang memuat foto dan data diri Anda.'),
    'Your highest qualification': (
        'Bằng cấp cao nhất của bạn',
        'Ijazah tertinggi Anda'),
    'The certificate itself. If you cannot lay your hands on it, tell your recruiter — it is not a reason to hold anything up.': (
        'Gửi bản bằng. Nếu chưa tìm thấy, hãy báo cho chuyên viên tuyển dụng. Quy trình vẫn có thể tiếp tục.',
        'Kirim ijazahnya. Jika belum bisa menemukannya, beri tahu perekrut. Proses tetap bisa dilanjutkan.'),
    'Your last payslip or offer letter': (
        'Phiếu lương gần nhất hoặc thư mời làm việc của bạn',
        'Slip gaji terakhir atau surat penawaran Anda'),
    'Whichever you have. It is used to get your pay right from the first month.': (
        'Gửi một trong hai giấy tờ bạn có để chúng tôi tính đúng lương cho bạn ngay từ tháng đầu.',
        'Kirim salah satu yang Anda miliki agar gaji Anda dihitung dengan benar sejak bulan pertama.'),
    'Your bank details': (
        'Thông tin tài khoản ngân hàng của bạn',
        'Informasi rekening bank Anda'),
    'A photograph of your bank card or the top of a statement — the account number and the name on the account.': (
        'Gửi ảnh thẻ ngân hàng hoặc phần đầu của sao kê có số tài khoản và tên chủ tài khoản.',
        'Kirim foto kartu bank atau bagian atas rekening koran yang memperlihatkan nomor rekening dan nama pemiliknya.'),
    'A photograph of you': (
        'Ảnh của bạn',
        'Foto diri Anda'),
    'For your pass and your record here. A plain background is ideal and a phone photograph is fine.': (
        'Ảnh dùng cho thẻ ra vào và hồ sơ của bạn. Nên dùng nền trơn. Bạn có thể chụp bằng điện thoại.',
        'Foto ini untuk kartu akses dan data pegawai Anda. Sebaiknya gunakan latar polos. Foto dari ponsel boleh digunakan.'),
    'Your tax code': (
        'Mã số thuế của bạn',
        'Nomor pajak Anda'),
    'If you already have one. If this is your first job, leave it — we will sort it out for you.': (
        'Điền nếu bạn đã có mã số thuế. Nếu đây là công việc đầu tiên, hãy để trống. Chúng tôi sẽ hỗ trợ bạn.',
        'Isi jika sudah punya. Jika ini pekerjaan pertama Anda, kosongkan saja. Kami akan membantu mengurusnya.'),
}

TEMPLATE_FIELDS = {
    'bgv_identity': {
        'name': 'Who they are',
        'help_text': 'A government photo ID, and the name on it matches the name on the offer.',
    },
    'bgv_qualification': {
        'name': 'Their highest qualification',
        'help_text': 'The certificate exists and the institution confirms it, or the candidate has told us it cannot be confirmed and why.',
    },
    'bgv_employer_1': {
        'name': 'Their last employer',
        'help_text': 'The dates and the job title match what they told us. A company that will only confirm dates is a normal answer, not a problem.',
    },
    'bgv_employer_2': {
        'name': 'The employer before that',
        'help_text': 'The same again. Mark it "does not apply" for a first job — that is an answer, not a gap.',
    },
    'bgv_references': {
        'name': 'Two people who have worked with them',
        'help_text': 'Both spoken to, and at least one of them managed them. Write down what they said, not whether they were positive.',
    },
    'bgv_criminal': {
        'name': 'Criminal record check',
        'help_text': 'Only where the role and the law call for it. Leave it alone otherwise.',
    },
    'doc_id': {
        'name': 'Your passport or ID card',
        'help_text': 'A clear photograph or scan of the page with your picture and details on it.',
    },
    'doc_degree': {
        'name': 'Your highest qualification',
        'help_text': 'The certificate itself. If you cannot lay your hands on it, tell your recruiter — it is not a reason to hold anything up.',
    },
    'doc_payslip': {
        'name': 'Your last payslip or offer letter',
        'help_text': 'Whichever you have. It is used to get your pay right from the first month.',
    },
    'doc_bank': {
        'name': 'Your bank details',
        'help_text': 'A photograph of your bank card or the top of a statement — the account number and the name on the account.',
    },
    'doc_photo': {
        'name': 'A photograph of you',
        'help_text': 'For your pass and your record here. A plain background is ideal and a phone photograph is fine.',
    },
    'doc_tax': {
        'name': 'Your tax code',
        'help_text': 'If you already have one. If this is your first job, leave it — we will sort it out for you.',
    },
}


def fill_fields(record, expected):
    """Only fill a language that still shows the product's English."""
    changed = False
    for field, english in expected.items():
        if not english or record.with_context(lang='en_US')[field] != english:
            continue
        values = {
            lang: words for lang, words in zip(('vi_VN', 'id_ID'), WORDS[english])
            if lang in dict(record.env['res.lang'].get_installed())
            and record.with_context(lang=lang)[field] == english
        }
        if values:
            record.update_field_translations(field, values)
            changed = True
    return changed


def fill_shared_templates(env):
    changed = 0
    for key, expected in TEMPLATE_FIELDS.items():
        record = env.ref('pb_hiring.' + key, raise_if_not_found=False)
        if record and record.active:
            changed += fill_fields(record, expected)
    return changed


def refresh_role_locations(env):
    """Upgrade only the original, noupdate mail bodies. Leave personal edits alone."""
    from .forms_p2 import _raw

    for suffix, key in (('data', 'requisition_recruiter'), ('requests', 'referral_open'),
                        ('p7', 'agency_assigned')):
        xml_id = 'mail_template_' + key
        template = env.ref('pb_hiring.' + xml_id, raise_if_not_found=False)
        if not template or not template.active:
            continue
        with file_open('pb_hiring/data/mail_template_%s.xml' % suffix, 'rb') as source:
            body = etree.parse(source).find(".//record[@id='%s']/field[@name='body_html']" % xml_id)
        english = ''.join(etree.tostring(child, encoding='unicode') for child in body)
        old = 'object.country_id' if suffix == 'p7' else 'object.location or object.country_id'
        new = 'object._pb_where_words()' if suffix == 'p7' else 'object._pb_where_words(with_location=True)'
        stored = _raw(template, 'body_html').get(template.id, {})
        changes = {}
        for lang, _name in env['res.lang'].get_installed():
            if lang not in stored or lang not in ('en_US', 'vi_VN', 'id_ID'):
                continue
            local = template.with_context(lang=lang)
            text = english if lang == 'en_US' else local.env._(english)
            previous = text.replace('t-if="%s"' % new, 't-if="%s"' % old).replace(
                't-out="%s"' % new, 't-out="%s"' % (old + ".name or ''"))
            if stored[lang] == template._fields['body_html'].convert_to_cache(previous, local):
                changes[lang] = text
        if changes:
            template.update_field_translations('body_html', changes)


def fill_xml_seed_translations(env):
    """Fill missing translations only while the complete English field matches its XML seed."""
    fields_by_model = {
        'mail.template': ('subject', 'name', 'body_html'),
        'pb.letter.template': ('subject', 'name', 'body_html'),
        'pb.hiring.criterion': ('name', 'help_text'),
        'biz.approval.process': ('description',),
        'ir.actions.report': ('print_report_name',),
        'hr.applicant.refuse.reason': ('name',),
    }
    files = {'data/letter_template_offer.xml', 'data/hiring_criteria.xml',
             'data/approval_process.xml', 'data/recruit_p6.xml', 'report/hiring_offer_report.xml'}
    languages = [code for code, _name in env['res.lang'].get_installed()
                 if code in ('vi_VN', 'id_ID')]
    for filename in get_manifest('pb_hiring')['data']:
        if filename not in files and not filename.startswith('data/mail_template'):
            continue
        with file_open('pb_hiring/' + filename, 'rb') as source:
            elements = etree.parse(source).xpath('//record')
        for element in elements:
            names = fields_by_model.get(element.get('model'))
            if not names:
                continue
            record = env.ref('pb_hiring.' + element.get('id'), raise_if_not_found=False)
            if not record or ('active' in record._fields and not record.active):
                continue
            for node in element.findall('field'):
                name = node.get('name')
                if name not in names or not record._fields[name].translate:
                    continue
                english = (''.join(etree.tostring(child, encoding='unicode') for child in node)
                           if len(node) else node.text)
                field = record._fields[name]
                original = record.with_context(lang='en_US')
                english = field.convert_to_cache(english, original)
                if not english or original[name] != english:
                    continue
                values = {}
                for lang in languages:
                    local = record.with_context(lang=lang)
                    if local[name] != english:
                        continue
                    if callable(field.translate):
                        terms = {term: local.env._(term) for term in field.get_trans_terms(english)}
                        translated = {a: b for a, b in terms.items() if a != b}
                        if translated:
                            values[lang] = translated
                    else:
                        translated = local.env._(english)
                        if translated != english:
                            values[lang] = translated
                if values:
                    original.update_field_translations(name, values)
