"""Retire contact permissions without transferring a single grant."""


def migrate(cr, version):
    if not version:
        return
    cr.execute("ALTER TABLE IF EXISTS pb_cs_requirement DROP COLUMN IF EXISTS client_undo")
    cr.execute("UPDATE ir_config_parameter SET value = '0' WHERE key = 'pb_client_setup.client_apply'")
    cr.execute("""
        ALTER TABLE pb_cs_plan
            DROP COLUMN IF EXISTS apply_contact_id,
            DROP COLUMN IF EXISTS apply_account_id,
            DROP COLUMN IF EXISTS apply_identity,
            DROP COLUMN IF EXISTS apply_password_mark,
            DROP COLUMN IF EXISTS apply_link_hash,
            DROP COLUMN IF EXISTS apply_link_deadline,
            DROP COLUMN IF EXISTS apply_link_attempts,
            DROP COLUMN IF EXISTS apply_pending_mode,
            DROP COLUMN IF EXISTS apply_confirmed_at,
            DROP COLUMN IF EXISTS apply_failures,
            DROP COLUMN IF EXISTS apply_reset_name
    """)
    cr.execute("""
        SELECT 1 FROM information_schema.columns
        WHERE table_name = 'pb_cs_plan' AND column_name = 'apply_mode'
    """)
    if cr.fetchone():
        cr.execute("""
            UPDATE pb_cs_plan SET apply_mode = 'team', apply_mode_user_id = NULL,
                apply_mode_date = NULL, apply_reset_reason = NULL
        """)
