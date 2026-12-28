"""Retain historical decisions and require confirmation of old free-form paths."""
from odoo import SUPERUSER_ID, api
from odoo.addons.pb_client_setup.released import released_upgrade


def migrate(cr, version):
    if not version:
        return
    env = api.Environment(cr, SUPERUSER_ID, {})
    # XML installs the links and hidden flags on both upgrades and fresh
    # databases. Never move an answer to the replacement question.
    if released_upgrade(version):
        return  # The end step handles the released revision after all apps load.
    answers = env['pb.cs.answer'].search([
        ('question_id.adapter_key', '=', 'approval_path'), ('state', '=', 'answered'),
        ('question_id.retired_into', '=', False), ('question_id.hidden_from_client', '=', False)])
    decisions = env['pb.cs.requirement'].search([
        ('answer_id', 'in', answers.ids), ('decision', 'in', ['updated', 'pending', 'rejected'])])
    keep = {(r.answer_id.id, r.revision) for r in decisions}
    for answer in answers:
        if 'rows' in (answer.value or {}) and (answer.id, answer.revision) not in keep:
            answer.write({'state': 'talk' if answer.clarification or answer.file_ids else 'open'})
