"""Refresh help for claims and travel, preserving custom wording."""
from odoo import SUPERUSER_ID, api
from odoo.addons.pb_client_setup.released import released_upgrade
from odoo.addons.pb_client_setup.question_wording import refresh_wording, stock_wording


def migrate(cr, version):
    if not version:
        return
    database = api.Environment(cr, SUPERUSER_ID, {})
    refresh_wording(database)
    active = {'en_US', *dict(database['res.lang'].get_installed())}
    cr.execute("SELECT to_regclass('pg_temp.cs_claim_copy')")
    if cr.fetchone()[0]:
        cr.execute("SELECT * FROM pg_temp.cs_claim_copy")
        for old in cr.dictfetchall():
            question = database.ref('pb_client_setup.' + old['key'])
            for field, translations in stock_wording().get(old['key'], {}).items():
                custom = {lang: value for lang, value in (old[field] or {}).items()
                          if lang in active and value and value not in translations.get(lang, ())}
                if custom:
                    question.update_field_translations(field, custom)
        cr.execute("DROP TABLE pg_temp.cs_claim_copy")

    # Old choices and numbered cells must be confirmed in the new controls.
    # Keep the original values and any settled decisions as history.
    from odoo.addons.pb_client_setup.question_wording import _current_company_answer
    if released_upgrade(version):
        return  # The end step handles the released revision after all apps load.
    answers = database['pb.cs.answer'].search([
        ('question_id.bank_key', 'in', ['EX-02', 'EX-03', 'EX-05', 'EX-07']), ('state', '=', 'answered')])
    decisions = database['pb.cs.requirement'].search([
        ('answer_id', 'in', answers.ids), ('decision', 'in', ['updated', 'pending', 'rejected'])])
    settled = {(item.answer_id.id, item.revision) for item in decisions}
    for answer in answers:
        if ((answer.id, answer.revision) not in settled
                and not _current_company_answer(answer.question_id._pack(), answer.value)):
            answer.write({'state': 'talk' if answer.file_ids or answer.clarification else 'open'})
