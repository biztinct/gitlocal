"""Keep earlier manual answers readable without treating them as scheme instructions."""
from odoo import SUPERUSER_ID, api


STOCK = {'answer_hint': {'id_ID': ('Negara\nTanggal mulai\nAwal tahun pajak\nTabel pajak\nDana dan aturan',
                           'Skema gaji\nBulan pertama tahun pajak'),
                 'vi_VN': ('Quốc gia\nNgày áp dụng\nĐầu năm thuế\nBảng thuế\nQuỹ và quy định',
                           'Chế độ lương\nTháng đầu tiên của năm tính thuế')},
 'detail': {'id_ID': ('Sebutkan tabel yang disetujui, negara, awal tahun pajak dan kapan tabel berubah.',
                      'Pilih satu bulan untuk setiap skema gaji. Spesialis penggajian Anda mengatur tabel '
                      'pajak dan dana secara terpisah di bagian Ketentuan hukum.'),
            'vi_VN': ('Nêu tên bảng đã duyệt, nước áp dụng, ngày bắt đầu năm thuế và thời điểm đổi bảng.',
                      'Chọn một tháng cho mỗi chế độ lương. Chuyên viên tiền lương thiết lập riêng bảng thuế '
                      'và các quỹ trong mục Quy định pháp luật.')},
 'example': {'id_ID': ('Untuk Vietnam, gunakan kebijakan asuransi dan tabel pajak yang disetujui untuk '
                       'Januari.',
                       'Jika tahun pajak dimulai pada April dan berakhir pada Maret, pilih April.'),
             'vi_VN': ('Tại Việt Nam, dùng chính sách bảo hiểm và bảng thuế đã duyệt cho tháng 1.',
                       'Nếu năm tính thuế từ tháng 4 đến tháng 3 năm sau, hãy chọn tháng 4.')},
 'name': {'id_ID': ('Dana dan tabel pajak apa untuk tiap negara dan skema gaji?',
                    'Pada bulan apa tahun pajak Anda dimulai?'),
          'vi_VN': ('Mỗi nước và chế độ lương dùng bảng thuế và quỹ nào?',
                    'Năm tính thuế của bạn bắt đầu vào tháng nào?')}}


def migrate(cr, version):
    if not version:
        return
    database = api.Environment(cr, SUPERUSER_ID, {})
    question = database.ref('pb_client_setup.q_py_19')
    languages = set(database['res.lang'].search([]).mapped('code'))
    for field, translations in STOCK.items():
        for language, (old, new) in translations.items():
            if language in languages and question.with_context(lang=language)[field] == old:
                question.update_field_translations(field, {language: new})

    answers = database['pb.cs.answer'].search([
        ('question_id.adapter_key', 'in', ['tax_year_start', 'normal_days', 'pay_month_dates']),
        ('state', '=', 'answered')])
    decisions = database['pb.cs.requirement'].search([
        ('answer_id', 'in', answers.ids), ('decision', 'in', ['updated', 'pending', 'rejected'])])
    decided = {(row.answer_id.id, row.revision) for row in decisions}
    for answer in answers:
        rows = (answer.value or {}).get('rows') or []
        if (answer.id, answer.revision) not in decided and any(
                isinstance(row, dict) and any(key.isdecimal() for key in row) for row in rows):
            answer.write({'state': 'talk' if answer.clarification or answer.file_ids else 'open'})
