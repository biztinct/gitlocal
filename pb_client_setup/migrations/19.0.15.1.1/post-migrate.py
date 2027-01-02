from odoo import SUPERUSER_ID, api
from odoo.addons.pb_client_setup.question_wording import refresh_wording


def migrate(cr, version):
    if not version:
        return
    database = api.Environment(cr, SUPERUSER_ID, {})
    refresh_wording(database)
    action = database.ref('pb_client_setup.action_review')
    for language, old, new in [('vi_VN', 'Đưa vào hệ thống', 'Xem lại cài đặt'),
                               ('id_ID', 'Terapkan ke sistem', 'Tinjauan pengaturan')]:
        if database['res.lang']._lang_get(language) and action.with_context(lang=language).name == old:
            action.update_field_translations('name', {language: new})
