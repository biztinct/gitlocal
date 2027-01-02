"""Keep local wording across the XML reload, including custom English text."""


def migrate(cr, version):
    if not version:
        return
    cr.execute("""
        CREATE TEMP TABLE IF NOT EXISTS cs_company_copy ON COMMIT DROP AS
        SELECT d.name AS key, q.name, q.example, q.detail, q.answer_hint
          FROM pb_cs_question q JOIN ir_model_data d ON d.res_id = q.id
         WHERE d.module = 'pb_client_setup' AND d.model = 'pb.cs.question'
           AND (q.bank_key LIKE 'CO-%%' OR q.bank_key LIKE 'PE-%%' OR q.bank_key = 'NS-03')
    """)
