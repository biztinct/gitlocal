"""Update only the old Indonesian defaults. Keep any edits to the view."""

VIEW = 'pb_me_trip.portal_trip_form'
# English source, previously shipped translation, new translation.
TERMS = (
    ('day away, counting both ends',
     'hari lagi, menghitung kedua ujungnya',
     'hari, termasuk hari pertama dan terakhir'),
    ('days away, counting both ends',
     'beberapa hari lagi, menghitung kedua ujungnya',
     'hari, termasuk hari pertama dan terakhir'),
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
