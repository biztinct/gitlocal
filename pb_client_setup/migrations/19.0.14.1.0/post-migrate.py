"""Reconfirm the old group table as one dated page. Retired answers remain history."""
from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    if not version:
        return
    env = api.Environment(cr, SUPERUSER_ID, {})
    answers = env['pb.cs.answer'].search([
        ('question_id.bank_key', '=', 'WF-13'), ('state', '=', 'answered')])
    history = env['pb.cs.requirement'].search([
        ('answer_id', 'in', answers.ids), ('decision', 'in', ['updated', 'pending', 'rejected'])])
    decided = {(r.answer_id.id, r.revision) for r in history}
    for answer in answers:
        if 'rows' in (answer.value or {}) and (answer.id, answer.revision) not in decided:
            answer.write({'state': 'talk' if answer.clarification or answer.file_ids else 'open'})
