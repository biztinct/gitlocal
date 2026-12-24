"""Old numbered columns do not identify accounts or record a reason for cover."""
from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    if not version:
        return
    env = api.Environment(cr, SUPERUSER_ID, {})
    answers = env['pb.cs.answer'].search([
        ('question_id.adapter_key', 'in', ['approval_holders', 'approval_cover']), ('state', '=', 'answered')])
    history = env['pb.cs.requirement'].search([
        ('answer_id', 'in', answers.ids), ('decision', 'in', ['updated', 'pending', 'rejected'])])
    decided = {(r.answer_id.id, r.revision) for r in history}
    for answer in answers:
        rows = (answer.value or {}).get('rows') or []
        numbered = any(isinstance(row, dict) and any(k.isdecimal() for k in row) for row in rows)
        if (answer.id, answer.revision) not in decided and numbered:
            answer.write({'state': 'talk' if answer.clarification or answer.file_ids else 'open'})
