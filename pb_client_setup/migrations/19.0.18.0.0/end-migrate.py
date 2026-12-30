"""Preserve the original cells after earlier releases recover their decisions."""
from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    if version:
        _keep_earlier_answers(api.Environment(cr, SUPERUSER_ID, {}))


def _keep_earlier_answers(database):
    from odoo.addons.pb_client_setup.models.released_upgrade import _upgrade_write
    from odoo.addons.pb_client_setup.models.reading import _PRIVATE_FILES
    from odoo.addons.pb_client_setup.released import value_key

    # Numbered cells no longer have the same meaning. Keep their old headings,
    # notes, evidence and decisions, including roles still waiting for approval.
    tables = {
        'HI-02', 'HI-04', 'HI-07', 'HI-09', 'HI-13', 'HI-15', 'OP-02',
        'LE-01', 'LE-04', 'LE-09', 'LE-10', 'LE-16', 'TA-09', 'TA-10',
        'WS-19', 'WS-21', 'WS-22', 'CM-03', 'CM-04', 'CM-06', 'IN-01', 'IN-02',
    }
    answers = database['pb.cs.answer'].with_context(active_test=False).search([
        ('question_id.bank_key', 'in', sorted(tables | {'TA-06'})), ('value', '!=', False)])
    decisions = database['pb.cs.requirement'].search([
        ('answer_id', 'in', answers.ids), ('decision', 'in', ['updated', 'pending', 'rejected'])])
    settled = {row.answer_id.id for row in decisions}
    live = database['pb.cs.plan']._is_live()
    for answer in answers:
        raw = answer.value or {}
        if answer.current_value_key == value_key(raw):
            continue
        key = answer.question_id.bank_key
        if key == 'TA-06':
            if raw.get('choice') == 'complete':
                value = dict(raw, choice='manager_done')
                _upgrade_write(answer, dict(value=value, current_value_key=value_key(value),
                                            released_current=False, released_value=raw))
                continue
            if raw.get('choice') not in ('release', 'date'):
                continue
        elif not raw.get('rows'):
            continue
        changes = dict(released_current=True, released_value=raw, current_value_key=False)
        if key != 'WS-19' and not live and answer.id not in settled and answer.state in ('answered', 'open'):
            changes['state'] = 'talk' if answer.clarification or answer.file_ids else 'open'
        _upgrade_write(answer, changes)

    # An earlier suggestion is still readable as evidence. It may no longer
    # fill private answers or put old cells under new headings.
    for line in database['pb.cs.line'].search([
            ('accepted_id', '=', False), ('confirmed', '=', False), ('dropped', '=', False),
            '|', '|', ('target_id.bank_key', 'in', sorted(tables | _PRIVATE_FILES | {'TA-06'})),
            ('target_id.hidden_from_client', '=', True), ('target_id.retired_into', '!=', False)]):
        _upgrade_write(line, dict(dropped=True, released_history=True, revision=line.revision + 1))
