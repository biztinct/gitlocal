from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    if not version:
        return
    database = api.Environment(cr, SUPERUSER_ID, {})
    if database['res.lang']._lang_get('vi_VN'):
        for key in ('action_pb_ot_ceiling', 'menu_ot_ceiling_config'):
            record = database.ref('pb_hr_workforce.' + key)
            if record.with_context(lang='vi_VN').name == 'Mức trần làm thêm giờ':
                record.update_field_translations('name', {'vi_VN': 'Giới hạn làm thêm giờ'})
