"""Keep local wording across the XML reload, including custom English text."""


def migrate(cr, version):
    if not version:
        return
    cr.execute("""
        CREATE TEMP TABLE IF NOT EXISTS cs_limit_help_copy ON COMMIT DROP AS
        SELECT d.name AS key, q.name, q.example, q.detail, q.answer_hint
          FROM pb_cs_question q JOIN ir_model_data d ON d.res_id = q.id
         WHERE d.module = 'pb_client_setup' AND d.model = 'pb.cs.question'
           AND q.bank_key = 'EX-02'
    """)
    from odoo.addons.pb_client_setup.released import from_released_site
    if not from_released_site(version):
        return
    # Keep the actual catalogue before the update adds and retires paths.
    # Module loads may commit and switch connections before end-migrate.
    # This table holds catalogue ids only and is removed by the end step.
    cr.execute("""
        CREATE TABLE IF NOT EXISTS pb_cs_upgrade_1719_scope AS
        SELECT q.id, q.process_key, q.applies_to_id
          FROM pb_cs_question q JOIN ir_model_data d ON d.res_id = q.area_id
         WHERE d.module = 'pb_client_setup' AND d.model = 'pb.cs.area'
           AND d.name = 'area_approvals' AND q.active
    """)
