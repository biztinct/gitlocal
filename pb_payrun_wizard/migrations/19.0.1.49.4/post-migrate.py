"""Repair only the shipped Vietnamese label and help for the extra run's people."""

FIELD_ID = 'pb_payrun_wizard.field_hr_payslip_run__pb_extra_employee_ids'
TERMS = (
    ('vi_VN', 'ir.model.fields', 'field_description', FIELD_ID,
     'People picked for this extra run',
     ('Những người được chọn cho kỳ lương bổ sung này',),
     'Những người được chọn cho đợt lương thêm này'),
    ('vi_VN', 'ir.model.fields', 'help', FIELD_ID,
     'The people this extra run is for. A pay data file loaded into the run keeps only their rows.',
     ('Những người mà kỳ lương bổ sung này dành cho. Tệp dữ liệu lương tải vào kỳ lương chỉ giữ các dòng của họ.',),
     'Đợt lương thêm này dành cho những người đã chọn. Khi bạn tải tệp dữ liệu lương lên, '
     'hệ thống chỉ giữ lại các dòng của họ.'),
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
        if english == source and current in old and current != new:
            record.update_field_translations(field, {lang: new})


def migrate(cr, version):
    if version:
        from odoo import SUPERUSER_ID, api
        _apply(api.Environment(cr, SUPERUSER_ID, {}))
