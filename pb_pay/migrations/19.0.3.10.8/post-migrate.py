"""Update only the old Indonesian defaults. Keep any edits to the view."""

VIEW = 'pb_pay.portal_my_pay'
# English source, previously shipped translation, new translation.
TERMS = (
    ('Everything here is about you and nobody else. If a figure looks\n              wrong, your manager or the people team can look at it with you.',
     'Halaman ini hanya memuat data Anda sendiri. Jika ada angka yang tampak keliru, hubungi manajer atau tim SDM untuk memeriksanya bersama.',
     'Halaman ini hanya memuat data Anda sendiri. Jika ada angka yang tampak keliru, hubungi atasan atau HR untuk memeriksanya bersama.'),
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
