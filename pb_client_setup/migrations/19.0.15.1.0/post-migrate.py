"""Keep earlier manual answers readable without treating them as scheme instructions."""
from odoo import SUPERUSER_ID, api
from odoo.addons.pb_client_setup.released import released_upgrade
from odoo.addons.pb_client_setup.question_wording import refresh_wording


def migrate(cr, version):
    if not version:
        return
    database = api.Environment(cr, SUPERUSER_ID, {})
    refresh_wording(database)
    if released_upgrade(version):
        return  # The end step handles the released revision after all apps load.
    answers = database['pb.cs.answer'].search([
        ('question_id.adapter_key', 'in', ['tax_year_start', 'normal_days', 'pay_month_dates']),
        ('state', '=', 'answered')])
    decisions = database['pb.cs.requirement'].search([
        ('answer_id', 'in', answers.ids), ('decision', 'in', ['updated', 'pending', 'rejected'])])
    decided = {(row.answer_id.id, row.revision) for row in decisions}
    for answer in answers:
        rows = (answer.value or {}).get('rows') or []
        if (answer.id, answer.revision) not in decided and any(
                isinstance(row, dict) and any(key.isdecimal() for key in row) for row in rows):
            answer.write({'state': 'talk' if answer.clarification or answer.file_ids else 'open'})
