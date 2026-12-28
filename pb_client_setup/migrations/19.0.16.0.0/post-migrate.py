"""Preserve old submissions as history. Never infer a new instruction from a file."""
from odoo import SUPERUSER_ID, api
from odoo.addons.pb_client_setup.question_wording import refresh_wording, stock_wording
from odoo.addons.pb_client_setup.models.reading import _LOCAL_COMPANY


def migrate(cr, version):
    if not version:
        return
    database = api.Environment(cr, SUPERUSER_ID, {})
    refresh_wording(database)
    cr.execute("SELECT to_regclass('pg_temp.cs_company_copy')")
    if cr.fetchone()[0]:
        cr.execute("SELECT * FROM pg_temp.cs_company_copy")
        for old in cr.dictfetchall():
            question = database.ref('pb_client_setup.' + old['key'])
            for field, translations in stock_wording().get(old['key'], {}).items():
                custom = {lang: value for lang, value in (old[field] or {}).items()
                          if value and value not in translations.get(lang, ())}
                if custom:
                    question.update_field_translations(field, custom)
        cr.execute("DROP TABLE pg_temp.cs_company_copy")
    answers = database['pb.cs.answer'].search([
        ('question_id.adapter_key', 'in', _LOCAL_COMPANY), ('state', '=', 'answered')])
    decisions = database['pb.cs.requirement'].search([
        ('answer_id', 'in', answers.ids), ('decision', 'in', ['updated', 'pending', 'rejected'])])
    decided = {(r.answer_id.id, r.revision) for r in decisions}
    for answer in answers:
        value = answer.value or {}
        if (answer.id, answer.revision) in decided:
            continue
        if not value or 'words' in value or any('0' in row for row in value.get('rows', [])):
            answer.write({'state': 'talk' if answer.file_ids or answer.clarification else 'open'})
