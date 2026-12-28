"""Upgrade historical answers without inventing consent or changing a setting."""
from odoo import SUPERUSER_ID, api
from odoo.exceptions import UserError


def migrate(cr, version):
    if not version:
        return
    from odoo.addons.pb_client_setup.models.packs import _PACKS

    env = api.Environment(cr, SUPERUSER_ID, {})
    live = env['pb.cs.plan']._is_live()
    answers = env['pb.cs.answer'].search([('question_id.adapter_key', 'in', list(_PACKS))])
    decisions = env['pb.cs.requirement'].search([
        ('answer_id', 'in', answers.ids), ('decision', 'in', ('updated', 'rejected', 'pending'))])
    keep = {(row.answer_id.id, row.revision) for row in decisions}
    for answer in answers:
        pack = answer.question_id.with_company(answer.plan_id.company_id)._pack()
        changes = {}
        try:
            value = pack.from_answer(answer.value or {})
            # These choices still read directly. Keep their original words and
            # the old shape that identifies saves without an Undo snapshot.
            legacy_choice = pack.name in ('claim_payment', 'claim_over_limit') and 'choice' in (answer.value or {})
            if value != answer.value and not legacy_choice:
                changes['value'] = value
            converted = True
        except UserError:
            # Keep the exact choice, rows and words for the earlier-answer panel.
            converted = False
        if answer.state == 'answered' and (answer.id, answer.revision) not in keep and (not live or not converted):
            # Earlier autosaves did not ask for confirmation.
            changes['state'] = 'talk' if answer.file_ids or answer.clarification else 'open'
        if changes:
            answer.write(changes)

    for line in env['pb.cs.line'].search([
            ('target_id.adapter_key', 'in', list(_PACKS)), ('accepted_id', '=', False),
            ('confirmed', '=', False), ('dropped', '=', False)]):
        pack = line.target_id.with_company(line.plan_id.company_id)._pack()
        try:
            proposal = pack.from_answer(line.proposal or {})
            legacy_choice = pack.name in ('claim_payment', 'claim_over_limit') and 'choice' in (line.proposal or {})
            if proposal != line.proposal and not legacy_choice:
                line.write({'proposal': proposal, 'revision': line.revision + 1})
        except UserError:
            # Retire the suggestion, retaining its exact source and evidence.
            line.write({'dropped': True, 'revision': line.revision + 1})
