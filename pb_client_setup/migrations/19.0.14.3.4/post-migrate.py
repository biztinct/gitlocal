"""Replace only superseded stock translations, keeping edited question titles."""
from odoo import SUPERUSER_ID, api


TITLES = {
    'q_wf_20': {
        'vi_VN': ('Bạn có muốn xem cả số giờ làm thêm do máy chấm công ghi nhận không?',
                  'Có dùng quy tắc có sẵn để tính giờ làm thêm trên bảng chấm công không?'),
        'id_ID': ('Apakah jam lembur dari mesin absensi juga perlu ditampilkan?',
                  'Gunakan aturan bawaan untuk menghitung jam tambahan pada catatan kehadiran?'),
    },
    'q_wf_26': {
        'vi_VN': ('Mỗi ca cần bao nhiêu người và cần những kỹ năng nào?', 'Mỗi ca cần bao nhiêu người?'),
        'id_ID': ('Berapa orang dan keterampilan apa yang diperlukan pada setiap sif?',
                  'Berapa orang yang diperlukan untuk setiap sif?'),
    },
}


def migrate(cr, version):
    if not version:
        return
    env = api.Environment(cr, SUPERUSER_ID, {})
    langs = set(env['res.lang'].search([]).mapped('code'))
    for key, titles in TITLES.items():
        question = env.ref('pb_client_setup.' + key)
        for lang, (old, title) in titles.items():
            if lang in langs and question.with_context(lang=lang).name == old:
                question.update_field_translations('name', {lang: title})
    # Existing undo notes were stored in the operator's language.
    env['pb.cs.requirement'].search([
        ('problem', 'in', ['Đã hoàn tác thay đổi này.', 'Perubahan ini telah dibatalkan.']),
    ]).write({'problem': 'This change was undone.'})
