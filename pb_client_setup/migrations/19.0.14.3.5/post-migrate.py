"""Replace only superseded stock translations, keeping edited question titles."""
from odoo import SUPERUSER_ID, api


TITLES = {
    'q_wf_13': {
        'vi_VN': (
            'Mỗi nhóm bắt đầu tính giờ làm thêm từ khi nào?',
            'Công ty tính giờ làm thêm như thế nào?',
            'Công ty bạn tính thời gian làm thêm như thế nào?',
        ),
        'id_ID': (
            'Kapan lembur mulai dihitung untuk setiap kelompok?',
            'Bagaimana perusahaan menghitung lembur?',
            'Bagaimana perusahaan Anda menghitung waktu lembur?',
        ),
    },
    'q_wf_23': {
        'vi_VN': (
            'Cần xử lý thế nào khi chấm công lặp hoặc hai lần chấm cách nhau quá lâu?',
            'Máy chấm công gửi dữ liệu và đếm số lần chấm công như thế nào?',
            'Máy chấm công nên gửi dữ liệu và tính các lần chấm công như thế nào?',
        ),
        'id_ID': (
            'Bagaimana menangani catatan kehadiran ganda atau jeda panjang antara dua catatan?',
            'Bagaimana mesin absensi mengirim data dan menghitung ketukan?',
            'Bagaimana mesin absensi seharusnya mengirim data dan menghitung setiap kali staf melakukan absensi?',
        ),
    },
    'q_wf_30': {
        'vi_VN': (
            'Có nên gom các mục về ca làm và chấm công vào một mục Quản lý nhân lực không?',
            'Nhân viên có nên thấy một mục Nhân lực duy nhất trên trình đơn không?',
        ),
        'id_ID': (
            'Apakah pegawai perlu melihat satu menu Tenaga Kerja?',
            'Apakah staf sebaiknya melihat Tenaga Kerja sebagai satu bagian di menu?',
        ),
    },
    'q_op_13': {
        'vi_VN': (
            'Mỗi tuần, từng nhóm có lịch làm và giới hạn chi phí nào?',
            'Ngân sách nhân sự từng tuần là bao nhiêu?',
            'Ngân sách chi phí nhân viên cho mỗi tuần là bao nhiêu?',
        ),
        'id_ID': (
            'Jadwal kerja dan batas biaya apa yang berlaku untuk setiap tim tiap minggu?',
            'Berapa anggaran staf setiap minggu?',
            'Berapa anggaran biaya staf untuk setiap minggu?',
        ),
    },
}


def migrate(cr, version):
    if not version:
        return
    env = api.Environment(cr, SUPERUSER_ID, {})
    langs = set(env['res.lang'].search([]).mapped('code'))
    for key, titles in TITLES.items():
        question = env.ref('pb_client_setup.' + key)
        for lang, (*old, title) in titles.items():
            if lang in langs and question.with_context(lang=lang).name in old:
                question.update_field_translations('name', {lang: title})
