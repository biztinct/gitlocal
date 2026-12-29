"""Update only the listed translations that still have their old wording."""

# Language, model, field, external ID, English source, previous translation, replacement.
TERMS = (
    ('id_ID', 'ir.ui.view', 'arch_db', 'pb_me_portal.portal_my_home_ess',
     'The wall',
     'Dinding',
     'Papan informasi'),
    ('id_ID', 'ir.ui.view', 'arch_db', 'pb_me_portal.employee_alerts',
     'See updates about your pay, leave and shifts.',
     'Lihat kabar terbaru tentang gaji, cuti, dan giliran kerja Anda.',
     'Lihat kabar terbaru tentang gaji, cuti, dan sif Anda.'),
    ('id_ID', 'ir.ui.view', 'arch_db', 'pb_me_portal.portal_my_payslips',
     'Every pay period, with a themed PDF to download.',
     'Setiap periode pembayaran, dengan PDF bertema untuk diunduh.',
     'Unduh slip gaji dalam format PDF untuk setiap periode penggajian.'),
    ('vi_VN', 'ir.ui.view', 'arch_db', 'pb_me_portal.portal_my_payslips',
     '<span class="pbme-pay-net-l">Net pay</span>',
     '<span class="pbme-pay-net-l">Tiền lương ròng</span>',
     '<span class="pbme-pay-net-l">Lương thực nhận</span>'),
    ('vi_VN', 'ir.ui.view', 'arch_db', 'pb_me_portal.portal_my_payslips',
     'Every pay period, with a themed PDF to download.',
     'Mỗi kỳ thanh toán đều có bản PDF theo chủ đề để tải xuống.',
     'Tải phiếu lương của từng kỳ dưới dạng PDF.'),
    ('id_ID', 'ir.ui.view', 'arch_db', 'pb_me_portal.pbme_need_row',
     '<span class="pbme-need-body"><b>Your goals are waiting to be set</b><span class="pbme-need-d">Agree them with your manager</span></span>',
     '<span class="pbme-need-body"><b>Tujuan Anda sedang menunggu untuk ditetapkan</b><span class="pbme-need-d">Setujui dengan manajer Anda</span></span>',
     '<span class="pbme-need-body"><b>Tujuan Anda belum ditetapkan</b><span class="pbme-need-d">Sepakati tujuan bersama atasan Anda</span></span>'),
    ('id_ID', 'ir.ui.view', 'arch_db', 'pb_me_portal.pbme_need_row',
     '<span class="pbme-need-d">With your manager</span>',
     '<span class="pbme-need-d">Menunggu manajer Anda</span>',
     '<span class="pbme-need-d">Menunggu persetujuan atasan Anda</span>'),
    ('id_ID', 'ir.ui.view', 'arch_db', 'pb_me_portal.portal_my_profile',
     'Edit any field below and submit for HR review. Blank fields are left unchanged.',
     'Edit bidang apa pun di bawah dan kirimkan untuk peninjauan SDM. Bidang kosong dibiarkan tidak berubah.',
     'Ubah data di bawah ini, lalu kirim untuk ditinjau oleh HR. Kolom yang kosong tidak akan diubah.'),
    ('id_ID', 'ir.ui.view', 'arch_db', 'pb_me_portal.pbme_need_sentence',
     'HR <b>approved</b> your profile change.',
     'SDM <b>disetujui</b> perubahan profil Anda.',
     'HR <b>menyetujui</b> perubahan profil Anda.'),
    ('id_ID', 'ir.ui.view', 'arch_db', 'pb_me_portal.pbme_need_sentence',
     'Your overtime request is <b>waiting with your manager.</b>',
     'Permintaan lembur Anda adalah <b>menunggu bersama manajermu.</b>',
     'Pengajuan lembur Anda <b>menunggu persetujuan atasan.</b>'),
    ('id_ID', 'ir.ui.view', 'arch_db', 'pb_me_portal.pbme_need_sentence',
     'Your profile change is <b>with HR.</b>',
     'Perubahan profil Anda adalah <b>dengan SDM.</b>',
     'Perubahan profil Anda <b>sedang ditinjau HR.</b>'),
    ('id_ID', 'ir.ui.view', 'arch_db', 'pb_me_portal.pbme_need_sentence',
     'are waiting with your manager.',
     'menunggu persetujuan manajer Anda.',
     'menunggu persetujuan atasan Anda.'),
)


def _apply(env):
    active = set(env['res.lang'].search([('active', '=', True)]).mapped('code'))
    for lang, model, field, xmlid, source, old, new in TERMS:
        if lang not in active:
            continue
        record = env.ref(xmlid, raise_if_not_found=False)
        if not record or record._name != model:
            continue
        english = record.with_context(lang='en_US')[field]
        current = record.with_context(lang=lang)[field]
        if field == 'arch_db':
            words = record._fields[field].get_translation_dictionary(english, {lang: current})
            if words.get(source, {}).get(lang) == old:
                record.update_field_translations(field, {lang: {source: new}})


def migrate(cr, version):
    if version:
        from odoo import SUPERUSER_ID, api
        _apply(api.Environment(cr, SUPERUSER_ID, {}))
