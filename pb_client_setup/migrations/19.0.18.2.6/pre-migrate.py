"""Remember local edits before the HI-01 question is reloaded."""


def migrate(cr, version):
    if version:
        cr.execute("""
            CREATE TEMP TABLE cs_hiring_term_copy ON COMMIT DROP AS
            SELECT name, example, detail, answer_hint FROM pb_cs_question WHERE bank_key = 'HI-01'
        """)
