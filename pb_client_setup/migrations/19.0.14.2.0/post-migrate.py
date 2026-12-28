"""Leave decisions and source values intact. Never guess shift ids or clock times."""
from odoo import SUPERUSER_ID, api
from odoo.addons.pb_client_setup.released import released_upgrade


def migrate(cr, version):
    if not version:
        return
    env = api.Environment(cr, SUPERUSER_ID, {})
    packs = ['work_weeks', 'repeating_roster', 'week_people', 'days_off', 'late_groups',
             'shift_cover', 'schedule_budget', 'overtime_rules']
    if released_upgrade(version):
        return  # The end step handles the released revision after all apps load.
    answers = env['pb.cs.answer'].search([
        ('question_id.adapter_key', 'in', packs), ('state', '=', 'answered')])
    history = env['pb.cs.requirement'].search([
        ('answer_id', 'in', answers.ids), ('decision', 'in', ['updated', 'pending', 'rejected'])])
    decided = {(r.answer_id.id, r.revision) for r in history}
    for answer in answers:
        value = answer.value or {}
        numbered = any(isinstance(r, dict) and any(k.isdecimal() for k in r) for r in value.get('rows', []))
        offsets = any('templates' in b or isinstance(b.get('from'), (float, int))
                      for g in (value.get('rules') or {}).get('groups', []) for b in g.get('bands', []))
        if (numbered or offsets) and (answer.id, answer.revision) not in decided:
            answer.write({'state': 'talk' if answer.clarification or answer.file_ids else 'open'})
