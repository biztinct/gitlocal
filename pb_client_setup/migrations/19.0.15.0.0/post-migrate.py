"""Keep older answers, revisions and decisions. Ask again before any new save."""
from odoo import SUPERUSER_ID, api


# Translated titles can survive XML updates. Replace only the old stock wording.
TITLES = {'q_at_06': {'id_ID': ('Apa patokan hari dan jam kerja biasa untuk penggajian?',
                       'Berapa hari kerja yang digunakan untuk menghitung gaji setiap bulan?'),
             'vi_VN': ('Khi tính lương, dùng số ngày và số giờ nào làm giờ công bình thường?',
                       'Mỗi tháng tính lương theo bao nhiêu ngày làm việc?')},
 'q_ns_12': {'id_ID': ('Apakah penggajian menerima lembar kerja dan membuat catatan akuntansi?',
                       'Komponen gaji mana yang berasal dari lembar kerja?'),
             'vi_VN': ('Có nhận dữ liệu lương từ bảng tính và ghi vào sổ kế toán không?',
                       'Khoản lương nào lấy từ bảng tính?')},
 'q_op_16': {'id_ID': ('Bolehkah pembayaran masuk ke rekening atas nama orang lain?',
                       'Apakah berkas bank dari daftar pembayaran perlu menyertakan rekening atas nama orang '
                       'lain?'),
             'vi_VN': ('Có thể chuyển tiền vào tài khoản đứng tên người khác không?',
                       'Tệp ngân hàng lập từ danh sách thanh toán có bao gồm tài khoản đứng tên người khác '
                       'không?')},
 'q_py_04': {'id_ID': ('Tanggal penting, hari libur, dan pengingat apa yang berlaku untuk bulan gaji ini?',
                       'Kapan tanggal penutupan, gajian, dan pengingat tiap bulan?'),
             'vi_VN': ('Trong tháng lương này có những mốc ngày, ngày lễ và lời nhắc nào?',
                       'Mỗi tháng chốt thay đổi, trả lương và nhắc việc vào ngày nào?')},
 'q_py_05': {'id_ID': ('Apakah gaji dibayar sekali sebulan atau dalam beberapa kali pembayaran?',
                       'Apakah gaji bulanan dibayar sekali atau dibagi menjadi dua pembayaran?'),
             'vi_VN': ('Bạn trả lương một lần mỗi tháng hay chia thành nhiều đợt?',
                       'Bạn trả lương mỗi tháng một lần hay chia thành hai lần?')},
 'q_py_10': {'id_ID': ('Bagaimana menghitung gaji jika masuk atau keluar di tengah periode?',
                       'Bagaimana tim Anda menghitung gaji untuk sebagian bulan?'),
             'vi_VN': ('Tính lương thế nào nếu vào làm hoặc nghỉ việc giữa kỳ?',
                       'Nhóm của bạn tính lương cho một phần tháng như thế nào?')},
 'q_py_16': {'id_ID': ('Bank dan penanda rekening mana untuk tiap penggajian?',
                       'Apa nama panggilan rekening untuk membayar gaji?'),
             'vi_VN': ('Mỗi kỳ lương dùng ngân hàng và tên gọi tài khoản nào?',
                       'Bạn gọi tài khoản dùng để trả lương là gì?')},
 'q_py_27': {'id_ID': ('Apa batas peninjauan gaji dan kapan perlu bagian Keuangan?',
                       'Batas tinjauan gaji apa yang perlu diketahui tim Anda?'),
             'vi_VN': ('Xét tăng lương có giới hạn nào và khi nào cần Tài chính?',
                       'Nhóm của bạn cần biết giới hạn nào khi xét lương?')}}


def migrate(cr, version):
    if not version:
        return
    database = api.Environment(cr, SUPERUSER_ID, {})
    languages = set(database['res.lang'].search([]).mapped('code'))
    for key, translations in TITLES.items():
        question = database.ref('pb_client_setup.' + key)
        for language, (old, new) in translations.items():
            if language in languages and question.with_context(lang=language).name == old:
                question.update_field_translations('name', {language: new})
    answers = database['pb.cs.answer'].search([
        ('question_id.adapter_key', 'in', ['pay_closing_day', 'pay_change_alert', 'other_name_account']),
        ('state', '=', 'answered')])
    history = database['pb.cs.requirement'].search([
        ('answer_id', 'in', answers.ids), ('decision', 'in', ['updated', 'pending', 'rejected'])])
    decided = {(row.answer_id.id, row.revision) for row in history}
    for answer in answers:
        if (answer.id, answer.revision) in decided:
            continue
        if {'choice', 'rows'} & (answer.value or {}).keys():
            answer.write({'state': 'talk' if answer.clarification or answer.file_ids else 'open'})
