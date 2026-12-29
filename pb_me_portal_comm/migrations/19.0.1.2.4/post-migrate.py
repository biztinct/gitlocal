"""Update only the listed translations that still have their old wording."""

# Language, model, field, external ID, English source, previous translation, replacement.
TERMS = (
    ('id_ID', 'ir.ui.view', 'arch_db', 'pb_me_portal_comm.wall_links',
     '<i class="fa fa-comments-o" aria-hidden="true"/> The wall',
     '<i class="fa fa-comments-o" aria-hidden="true"/> Dinding',
     '<i class="fa fa-comments-o" aria-hidden="true"/> Papan informasi'),
    ('id_ID', 'ir.ui.view', 'arch_db', 'pb_me_portal_comm.employee_wall',
     'The wall',
     'Dinding',
     'Papan informasi'),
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
