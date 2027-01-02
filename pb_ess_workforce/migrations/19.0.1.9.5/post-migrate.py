"""Update only the listed translations that still have their old wording."""

# Language, model, field, external ID, English source, previous translation, replacement.
TERMS = (
    ('id_ID', 'ir.ui.view', 'arch_db', 'pb_ess_workforce.portal_my_work_timesheet',
     'My Timesheet',
     'Catatan waktu saya',
     'Lembar waktu'),
    ('id_ID', 'ir.ui.view', 'arch_db', 'pb_ess_workforce.portal_my_home_work',
     'My Timesheet',
     'Catatan waktu saya',
     'Lembar waktu'),
    ('id_ID', 'ir.ui.view', 'arch_db', 'pb_ess_workforce.portal_work_breadcrumbs',
     'My Timesheet',
     'Catatan waktu saya',
     'Lembar waktu'),
    ('id_ID', 'ir.ui.view', 'arch_db', 'pb_ess_workforce.portal_my_work_clock',
     '<span>If it keeps happening, ask your manager for a fix on your timesheet.</span>',
     '<span>Jika masih terjadi, minta manajer memperbaiki lembar waktu Anda.</span>',
     '<span>Jika masih terjadi, minta atasan memperbaiki lembar waktu Anda.</span>'),
    ('id_ID', 'ir.ui.view', 'arch_db', 'pb_ess_workforce.portal_my_work_overtime',
     'Actual',
     'Sebenarnya',
     'Aktual'),
    ('id_ID', 'ir.ui.view', 'arch_db', 'pb_ess_workforce.ack_token_page',
     'Check that you copied the whole address, or ask your manager to send it again.',
     'Periksa apakah Anda menyalin seluruh alamat, atau minta manajer Anda mengirimkannya lagi.',
     'Periksa apakah Anda menyalin seluruh alamat, atau minta atasan Anda mengirimkannya lagi.'),
    ('id_ID', 'ir.ui.view', 'arch_db', 'pb_ess_workforce.ack_token_page',
     'Confirmations close when a shift begins. Speak to your manager if something is wrong.',
     'Konfirmasi ditutup saat sif dimulai. Bicaralah dengan manajer Anda jika ada yang salah.',
     'Konfirmasi ditutup saat sif dimulai. Bicaralah dengan atasan Anda jika ada yang salah.'),
    ('id_ID', 'ir.ui.view', 'arch_db', 'pb_ess_workforce.ack_token_page',
     'It was withdrawn or rescheduled after this link was sent. Your manager will send a new one.',
     'Itu ditarik atau dijadwalkan ulang setelah tautan ini dikirim. Manajer Anda akan mengirimkan yang baru.',
     'Itu ditarik atau dijadwalkan ulang setelah tautan ini dikirim. Atasan Anda akan mengirimkan yang baru.'),
    ('id_ID', 'ir.ui.view', 'arch_db', 'pb_ess_workforce.portal_my_work_clock',
     'Last clocked out today at',
     'Terakhir keluar hari ini pukul',
     'Terakhir absen pulang hari ini pukul'),
    ('id_ID', 'ir.ui.view', 'arch_db', 'pb_ess_workforce.portal_my_work_overtime',
     'Rate',
     'Nilai',
     'Tarif'),
    ('id_ID', 'ir.ui.view', 'arch_db', 'pb_ess_workforce.portal_my_work_timesheet',
     'This goes to your manager as an attendance correction. It is filed for you and nobody else — you cannot file one for a colleague.',
     'Ini dikirimkan ke manajer Anda sebagai koreksi kehadiran. Ini diajukan untuk Anda dan bukan untuk orang lain — Anda tidak dapat mengajukannya untuk rekan kerja.',
     'Permintaan perbaikan absensi ini dikirim ke atasan Anda. Anda hanya dapat mengajukannya untuk diri sendiri.'),
    ('id_ID', 'ir.ui.view', 'arch_db', 'pb_ess_workforce.portal_my_work_leave',
     'To change a request, withdraw or cancel it and ask again.',
     'Untuk mengubah permintaan, tarik atau batalkan dan tanyakan lagi.',
     'Untuk mengubah pengajuan, tarik atau batalkan dan ajukan lagi.'),
    ('id_ID', 'ir.ui.view', 'arch_db', 'pb_ess_workforce.portal_my_work_leave',
     'Why are you cancelling it? Your manager will see this.',
     'Mengapa Anda membatalkannya? Manajer Anda akan melihat ini.',
     'Mengapa Anda membatalkannya? Atasan Anda akan melihat ini.'),
    ('id_ID', 'ir.ui.view', 'arch_db', 'pb_ess_workforce.ack_token_page',
     'Your manager can now see that you have this shift.',
     'Manajer Anda sekarang dapat melihat bahwa Anda mengalami perubahan ini.',
     'Atasan Anda kini dapat melihat bahwa Anda sudah mengonfirmasi sif ini.'),
    ('id_ID', 'ir.ui.view', 'arch_db', 'pb_ess_workforce.portal_my_work_schedule',
     'Your published shifts. Confirm the ones you have seen so your manager knows the roster landed.',
     'Sif Anda yang diterbitkan. Konfirmasikan daftar nama yang telah Anda lihat sehingga manajer Anda mengetahui daftar tersebut telah diterima.',
     'Ini jadwal sif Anda. Konfirmasikan sif yang sudah Anda lihat agar atasan tahu Anda sudah menerima jadwalnya.'),
    ('id_ID', 'ir.ui.view', 'arch_db', 'pb_ess_workforce.portal_my_work_timesheet',
     'Your timesheet appears once your attendance is set up.',
     'Timesheet Anda muncul setelah kehadiran Anda diatur.',
     'Lembar waktu akan muncul setelah pengaturan absensi selesai.'),
    ('id_ID', 'ir.ui.view', 'arch_db', 'pb_ess_workforce.portal_my_work_clock',
     'at',
     'di',
     'pukul'),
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
