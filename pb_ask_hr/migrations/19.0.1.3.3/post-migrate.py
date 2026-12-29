"""Update only the listed translations that still have their old wording."""

# Language, model, field, external ID, English source, previous translation, replacement.
TERMS = (
    ('id_ID', 'ir.ui.view', 'arch_db', 'pb_ask_hr.pbah_picker',
     '<span class="pbah-drop-t"><b>Attach files</b><span>PDF, JPG or PNG. Up to 3 files, 10 MB each.</span></span>',
     '<span class="pbah-drop-t"><b>Lampirkan file</b><span>PDF, JPG atau PNG, masing-masing hingga 3, 10 MB</span></span>',
     '<span class="pbah-drop-t"><b>Lampirkan file</b><span>PDF, JPG atau PNG. Maksimal 3 file, masing-masing hingga 10 MB.</span></span>'),
    ('id_ID', 'ir.ui.view', 'arch_db', 'pb_ask_hr.portal_ask_hr_ticket',
     '<span>HR answered. Reply if you need more, or tell them it solved it.</span>',
     '<span>jawab HR. Balas jika Anda membutuhkan lebih banyak, atau beri tahu mereka bahwa masalah tersebut sudah terselesaikan.</span>',
     '<span>HR sudah menjawab. Balas jika Anda masih perlu bantuan, atau beri tahu HR bahwa masalahnya sudah teratasi.</span>'),
    ('id_ID', 'ir.ui.view', 'arch_db', 'pb_ask_hr.portal_ask_hr_ticket',
     '<span>Sorted it another way?</span>',
     '<span>Mengurutkannya dengan cara lain?</span>',
     '<span>Sudah teratasi dengan cara lain?</span>'),
    ('id_ID', 'ir.ui.view', 'arch_db', 'pb_ask_hr.portal_ask_hr_ticket',
     '<span>With HR. They usually answer within a working day, and we e-mail you when they do.</span>',
     '<span>Dengan SDM. Mereka biasanya menjawab dalam satu hari kerja, dan kami akan mengirimkan email kepada Anda jika mereka menjawabnya.</span>',
     '<span>HR sedang menanganinya. Biasanya HR menjawab dalam satu hari kerja. Kami akan mengirim email saat HR menjawab.</span>'),
    ('id_ID', 'ir.ui.view', 'arch_db', 'pb_ask_hr.pbah_toast',
     'Already open. HR has it.',
     'Sudah terbuka. SDM memilikinya.',
     'Pertanyaan ini sudah terbuka dan sedang ditangani HR.'),
    ('id_ID', 'ir.ui.view', 'arch_db', 'pb_ask_hr.portal_ask_hr_list',
     'Open',
     'Buka',
     'Terbuka'),
    ('id_ID', 'ir.ui.view', 'arch_db', 'pb_ask_hr.pbah_pill',
     'With HR',
     'Di bagian SDM',
     'Sedang ditangani HR'),
    ('id_ID', 'ir.ui.view', 'arch_db', 'pb_ask_hr.portal_ask_hr_list',
     'answered',
     'sudah menjawab',
     'sudah dijawab'),
    ('id_ID', 'ir.ui.view', 'arch_db', 'pb_ask_hr.pbah_ago',
     'days ago',
     'beberapa hari yang lalu',
     'hari yang lalu'),
    ('id_ID', 'ir.ui.view', 'arch_db', 'pb_ask_hr.portal_ask_hr_list',
     'with HR',
     'dengan SDM',
     'sedang ditangani HR'),
    ('vi_VN', 'ir.ui.view', 'arch_db', 'pb_ask_hr.pbah_picker',
     '<span class="pbah-drop-t"><b>Attach files</b><span>PDF, JPG or PNG. Up to 3 files, 10 MB each.</span></span>',
     '<span class="pbah-drop-t"><b>Đính kèm tệp</b><span>PDF, JPG hoặc PNG, tối đa 3 tệp, mỗi tệp 10 MB</span></span>',
     '<span class="pbah-drop-t"><b>Đính kèm tệp</b><span>PDF, JPG hoặc PNG. Tối đa 3 tệp, mỗi tệp tối đa 10 MB.</span></span>'),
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
