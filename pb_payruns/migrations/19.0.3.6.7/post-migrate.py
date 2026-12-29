"""Correct only known Vietnamese defaults for pay runs. Preserve customer edits."""

# Earlier installations can retain a dependency's wording for the shared model and field.
# Language, model, field, external ID, English source, shipped defaults, replacement.
TERMS = (
    ('vi_VN', 'ir.actions.client', 'name', 'pb_payruns.action_pb_payruns',
     'Pay Runs',
     ('Các đợt lương', 'kỳ lương'),
     'Các đợt lương'),
    ('vi_VN', 'ir.actions.act_window', 'name', 'pb_payruns.action_pb_payruns_kanban',
     'Pay Runs',
     ('Các đợt lương', 'kỳ lương'),
     'Các đợt lương'),
    ('vi_VN', 'ir.model.fields', 'field_description', 'pb_payruns.field_hr_payslip__payslip_run_id',
     'Payslip Batches',
     ('Phiếu lương Đợt', 'Bảng lương', 'Các đợt lương'),
     'Đợt lương'),
    ('vi_VN', 'ir.model', 'name', 'pb_payruns.model_hr_payslip_run',
     'Payslip Batches',
     ('Phiếu lương Đợt', 'Bảng lương', 'Đợt lương', 'Kỳ trả lương', 'Các kỳ tính lương', 'Các đợt lập phiếu lương', 'Đợt phiếu lương'),
     'Các đợt lương'),
    ('vi_VN', 'ir.model.fields', 'field_description', 'pb_payruns.field_pb_payrun_reject__run_id',
     'Pay run',
     ('Kỳ lương',),
     'Đợt lương'),
    ('vi_VN', 'ir.ui.view', 'arch_db', 'pb_payruns.hr_payslip_run_form_pb_enhance',
     'Run settings',
     ('Cài đặt kỳ lương',),
     'Cài đặt đợt lương'),
    ('vi_VN', 'ir.ui.view', 'arch_db', 'pb_payruns.hr_payslip_run_form_pb_enhance',
     'Run name',
     ('Tên kỳ lương',),
     'Tên đợt lương'),
    ('vi_VN', 'ir.ui.view', 'arch_db', 'pb_payruns.hr_payslip_run_form_pb_enhance',
     'Reverses an earlier run',
     ('Đảo ngược một kỳ lương trước',),
     'Đảo ngược một đợt lương trước'),
    ('vi_VN', 'ir.ui.view', 'arch_db', 'pb_payruns.hr_payslip_run_form_pb_enhance',
     'Turn on only to cancel out a run that was paid by mistake.',
     ('Chỉ bật khi cần hủy bỏ một kỳ lương đã trả nhầm.',),
     'Chỉ bật khi cần hủy bỏ một đợt lương đã trả nhầm.'),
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
            stored = words.get(source, {}).get(lang)
            if stored in old and stored != new:
                record.update_field_translations(field, {lang: {source: new}})
        elif english == source and current in old and current != new:
            record.update_field_translations(field, {lang: new})


def migrate(cr, version):
    if version:
        from odoo import SUPERUSER_ID, api
        _apply(api.Environment(cr, SUPERUSER_ID, {}))
