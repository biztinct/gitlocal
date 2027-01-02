"""OPENROLE P7: the Standard stage template's Indonesian name.

Only Vietnamese was ever seeded for it (19.0.2.8.0), so Indonesian screens
showed "Standard" in English. Fill `id_ID` only where the row still carries the
product's English ("Standard") and has no Indonesian of its own (missing, or
equal to the English). A name somebody typed is never touched. Idempotent: a
second run matches nothing.
"""
import logging

_logger = logging.getLogger(__name__)

STANDARD_EN = 'Standard'
STANDARD_ID = 'Standar'


def migrate(cr, version):
    cr.execute("SELECT 1 FROM res_lang WHERE code = 'id_ID' AND active")
    if not cr.fetchone():
        return
    cr.execute("""
        UPDATE pb_hiring_stage_preset
           SET name = name || jsonb_build_object('id_ID', %s::text)
         WHERE name->>'en_US' = %s
           AND (name->>'id_ID' IS NULL OR name->>'id_ID' = %s)
    """, (STANDARD_ID, STANDARD_EN, STANDARD_EN))
    _logger.info('pb_hiring 19.0.2.39.0: Indonesian name on %s Standard preset(s)', cr.rowcount)
