"""Old per-company answers never authorise a change to individual kinds."""
from odoo import SUPERUSER_ID, api
from odoo.addons.pb_client_setup.released import released_upgrade


def migrate(cr, version):
    if not version:
        return
    env = api.Environment(cr, SUPERUSER_ID, {})
    questions = env['pb.cs.question'].with_context(active_test=False).search([
        ('bank_key', '=like', 'LV-%'), ('adapter_key', '=like', 'leave_%')])
    if released_upgrade(version):
        return  # The end step handles the released revision after all apps load.
    answers = env['pb.cs.answer'].search([
        ('question_id', 'in', questions.ids), ('state', '=', 'answered')])
    decisions = env['pb.cs.requirement'].search([
        ('answer_id', 'in', answers.ids), ('decision', 'in', ['updated', 'pending', 'rejected'])])
    keep = {(r.answer_id.id, r.revision) for r in decisions}
    for answer in answers:
        if (answer.value or {}).keys() & {'kinds', 'keys', 'unpaid_on', 'payrun_on'}:
            continue
        if (answer.id, answer.revision) not in keep:
            # Preserve original JSON, words, attachments and decision history.
            # There is no safe way to infer which kinds an old answer covers.
            answer.write({'state': 'talk' if answer.clarification or answer.file_ids else 'open'})
