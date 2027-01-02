"""Keep old answers and decisions. Numbered columns and old switches need fresh confirmation."""
from odoo import SUPERUSER_ID, api
from odoo.addons.pb_client_setup.released import released_upgrade


def migrate(cr, version):
    if not version:
        return
    env = api.Environment(cr, SUPERUSER_ID, {})
    packs = ['rule_shifts', 'rule_clock_window', 'rule_night', 'rule_rates', 'ot_limits',
             'clock_extra_hours', 'clock_handling', 'self_service_time', 'workforce_menu', 'hours_for_pay']
    if released_upgrade(version):
        return  # The end step handles the released revision after all apps load.
    answers = env['pb.cs.answer'].search([
        ('question_id.adapter_key', 'in', packs), ('state', '=', 'answered')])
    history = env['pb.cs.requirement'].search([
        ('answer_id', 'in', answers.ids), ('decision', 'in', ['updated', 'pending', 'rejected'])])
    decided = {(r.answer_id.id, r.revision) for r in history}
    for answer in answers:
        value = answer.value or {}
        old = 'choice' in value or any(isinstance(r, dict) and any(k.isdecimal() for k in r)
                                        for r in value.get('rows', []))
        if old and (answer.id, answer.revision) not in decided:
            answer.write({'state': 'talk' if answer.clarification or answer.file_ids else 'open'})
