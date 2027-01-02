"""Correct three Indonesian clock messages where the old term is still stored."""

VIEW = 'pb_ess_workforce.portal_my_work_clock'
# English source, previous translation, correction. The live dot is part of the term.
TERMS = (
    ('You are already clocked out.',
     'Anda sudah absen keluar.',
     'Anda sudah absen pulang.'),
    ('<i class="pbew-livedot" aria-hidden="true"/>You are clocked in. The timer keeps going until you clock out.',
     '<i class="pbew-livedot" aria-hidden="true"/>Anda sudah masuk jam masuk. Pengatur waktu terus berjalan sampai Anda keluar jam kerja.',
     '<i class="pbew-livedot" aria-hidden="true"/>Anda sudah absen masuk. Waktu kerja terus dihitung sampai Anda absen pulang.'),
    ('You are clocked out. Your hours are on your timesheet.',
     'Anda kehabisan waktu. Jam kerja Anda ada di lembar waktu Anda.',
     'Anda sudah absen pulang. Jam kerja Anda tercatat di lembar waktu.'),
)


def _apply(env):
    if not env['res.lang'].search_count([('code', '=', 'id_ID'), ('active', '=', True)]):
        return
    view = env.ref(VIEW, raise_if_not_found=False)
    if not view or view._name != 'ir.ui.view':
        return
    words = view._fields['arch_db'].get_translation_dictionary(
        view.with_context(lang='en_US').arch_db,
        {'id_ID': view.with_context(lang='id_ID').arch_db},
    )
    changes = {source: new for source, old, new in TERMS
               if words.get(source, {}).get('id_ID') == old}
    if changes:
        view.update_field_translations('arch_db', {'id_ID': changes})


def migrate(cr, version):
    if version:
        from odoo import SUPERUSER_ID, api
        _apply(api.Environment(cr, SUPERUSER_ID, {}))
