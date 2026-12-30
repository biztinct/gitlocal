"""Keep local wording while the question bank reloads."""


def migrate(cr, version):
    if not version:
        return
    cr.execute("""
        CREATE TEMP TABLE IF NOT EXISTS cs_stage_eight_copy ON COMMIT DROP AS
        SELECT d.name AS key, q.name, q.example, q.detail, q.answer_hint
          FROM pb_cs_question q JOIN ir_model_data d ON d.res_id = q.id
         WHERE d.module = 'pb_client_setup' AND d.model = 'pb.cs.question'
           AND (left(q.bank_key, 3) IN ('WS-', 'HI-', 'LE-', 'TA-', 'IN-', 'CM-')
                OR q.bank_key IN ('NS-13', 'OP-02', 'OP-06', 'OP-08', 'PY-17'))
    """)
