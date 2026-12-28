"""Keep local wording across the XML reload, including custom English text."""


def migrate(cr, version):
    if not version:
        return
    cr.execute("""
        CREATE TEMP TABLE IF NOT EXISTS cs_trip_help_copy ON COMMIT DROP AS
        SELECT d.name AS key, q.name, q.example, q.detail, q.answer_hint
          FROM pb_cs_question q JOIN ir_model_data d ON d.res_id = q.id
         WHERE d.module = 'pb_client_setup' AND d.model = 'pb.cs.question'
           AND q.bank_key = 'EX-05'
    """)
    # Keep the actual catalogue before the update adds and retires paths.
    cr.execute("""
        CREATE TEMP TABLE IF NOT EXISTS cs_approval_scope ON COMMIT DROP AS
        SELECT q.id, q.process_key, q.applies_to_id
          FROM pb_cs_question q JOIN ir_model_data d ON d.res_id = q.area_id
         WHERE d.module = 'pb_client_setup' AND d.model = 'pb.cs.area'
           AND d.name = 'area_approvals' AND q.active
    """)
