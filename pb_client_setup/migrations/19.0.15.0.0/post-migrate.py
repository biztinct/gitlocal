"""Keep older answers, revisions and decisions. Ask again before any new save."""
from odoo import SUPERUSER_ID, api
from odoo.addons.pb_client_setup.question_wording import refresh_wording


def migrate(cr, version):
    if not version:
        return
    database = api.Environment(cr, SUPERUSER_ID, {})
    refresh_wording(database)
    answers = database['pb.cs.answer'].search([
        ('question_id.adapter_key', 'in', ['pay_closing_day', 'pay_change_alert', 'other_name_account']),
        ('state', '=', 'answered')])
    history = database['pb.cs.requirement'].search([
        ('answer_id', 'in', answers.ids), ('decision', 'in', ['updated', 'pending', 'rejected'])])
    decided = {(row.answer_id.id, row.revision) for row in history}
    for answer in answers:
        if (answer.id, answer.revision) in decided:
            continue
        if {'choice', 'rows'} & (answer.value or {}).keys():
            answer.write({'state': 'talk' if answer.clarification or answer.file_ids else 'open'})
