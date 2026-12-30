"""A legacy answer is evidence, never permission to change a new setting."""
from odoo import SUPERUSER_ID, api
from odoo.addons.pb_client_setup.models.reading import _LOCAL_SETUP
from odoo.addons.pb_client_setup.models.released_upgrade import _released, _upgrade_write


def migrate(cr, version):
    if not version:
        return
    db = api.Environment(cr, SUPERUSER_ID, {'active_test': False})
    answers = db['pb.cs.answer'].search([('question_id.adapter_key', 'in', _LOCAL_SETUP)])
    decisions = db['pb.cs.requirement'].search([('answer_id', 'in', answers.ids)])
    settled = {d.answer_id.id for d in decisions if d.decision in ('updated', 'pending', 'rejected')}
    current = {d.answer_id.id: d for d in decisions if d.revision == d.answer_id.revision}
    live = db['pb.cs.plan']._is_live()
    for answer in answers:
        decision = current.get(answer.id)
        if decision and _released(answer.question_id, decision.reviewed or {}):
            _upgrade_write(decision, dict(released_reviewed=True))
        if not _released(answer.question_id, answer.value or {}):
            continue
        changes = dict(released_current=True, released_value=answer.released_value or answer.value,
                       current_value_key=False)
        if not live and answer.id not in settled and answer.state in ('answered', 'open'):
            changes['state'] = 'talk' if answer.clarification or answer.file_ids else 'open'
        _upgrade_write(answer, changes)
    for line in db['pb.cs.line'].search([
            ('target_id.adapter_key', 'in', _LOCAL_SETUP), ('accepted_id', '=', False),
            ('confirmed', '=', False), ('dropped', '=', False)]):
        _upgrade_write(line, dict(dropped=True, released_history=True, revision=line.revision + 1))
