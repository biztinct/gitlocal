"""Correct the Vietnamese Workforce action and sidebar labels if still unchanged."""

RECORDS = (
    ('ir.actions.client', 'pb_mission.action_pb_workforce'),
    ('pb.sidebar.item', 'pb_mission.item_workforce'),
)
OLD = 'Lực lượng lao động'
NEW = 'Nhân sự'


def _apply(env):
    if not env['res.lang'].search_count([('code', '=', 'vi_VN'), ('active', '=', True)]):
        return
    for model, xmlid in RECORDS:
        record = env.ref(xmlid, raise_if_not_found=False)
        if (record and record._name == model
                and record.with_context(lang='en_US').name == 'Workforce'
                and record.with_context(lang='vi_VN').name == OLD):
            record.update_field_translations('name', {'vi_VN': NEW})


def migrate(cr, version):
    if version:
        from odoo import SUPERUSER_ID, api
        _apply(api.Environment(cr, SUPERUSER_ID, {}))
