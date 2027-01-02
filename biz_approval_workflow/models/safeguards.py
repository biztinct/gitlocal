"""Published rules. Absence of 'approval_rules' means the original version,
including the original record-specific checks. Never infer consent on upgrade.
"""

from odoo import _
from odoo.exceptions import UserError


def rules_for(request):
    if request:
        return (request.sudo().version_id.definition or {}).get(
            'safeguards', {}).get('approval_rules')
    return None


def validate(sg, env, company):
    rules = sg.get('approval_rules')
    if rules is None and 'approval_rules' not in sg:
        return
    if (not isinstance(rules, dict)
            or set(rules) != {'prepared', 'personal', 'reason', 'notify', 'exceptions'}
            or any(type(rules.get(k)) is not bool for k in ('prepared', 'personal', 'reason'))
            or type(rules['notify']) is not int
            or not isinstance(rules['exceptions'], list)
            or any(type(uid) is not int or uid < 1 for uid in rules['exceptions'])
            or (rules['exceptions'] and rules['prepared'])
            or sg.get('repeated') not in ('different', 'reason', 'allow')):
        raise UserError(_('Check the answers under Safeguards. Choose a preset and try again.'))
    ids = set(rules['exceptions'])
    if rules['notify']:
        ids.add(rules['notify'])
    users = env['res.users'].sudo().browse(sorted(ids)).exists()
    if len(users) != len(ids) or any(not user.active or user.share or company not in user.company_ids
                                      for user in users):
        raise UserError(_('Choose active staff in this company for notifications and exceptions.'))


def evaluate(sg, ctx, uid, previous=(), covering=False):
    """All matching restrictions apply. In particular, a sender exception
    never permits a personal change or passes through a hand-over."""
    rules = sg['approval_rules']
    personal = uid in (ctx.get('subject_uids') or ())
    sender = uid == ctx.get('submitter_uid') or uid in (ctx.get('maker_uids') or ())
    repeat = uid in previous
    exception = sender and not rules['prepared'] and not covering and uid in rules['exceptions']
    stop = ''
    if personal and not rules['personal']:
        stop = _('This request is about them.')
    elif sender and not rules['prepared'] and not exception:
        stop = _('They prepared or sent this request.')
    elif repeat and sg['repeated'] == 'different':
        stop = _('They already approved an earlier step.')
    return {
        'stop': stop, 'personal': personal, 'prepared': sender, 'repeat': repeat,
        'exception': exception,
        'reason': exception or ((personal or sender) and rules['reason'])
                  or (repeat and sg['repeated'] == 'reason'),
    }


def decision(sg, request, step, user, principal):
    ctx = {'maker_uids': request.maker_uids, 'subject_uids': request.subject_uids,
           'submitter_uid': request.submitter_uid.id}
    past = request.sudo().decision_ids.filtered(lambda d: d.action == 'approve')
    same = past.filtered(lambda d: d.step_id == step)
    previous = set((past.user_id | past.acting_for_uid).ids)
    result = evaluate(sg, ctx, user.id, previous, user != principal)
    if user != principal:
        other = evaluate(sg, ctx, principal.id, previous, True)
        result['stop'] = result['stop'] or other['stop']
        for key in ('reason', 'personal', 'prepared', 'repeat'):
            result[key] |= other[key]
    if {user.id, principal.id}.intersection((same.user_id | same.acting_for_uid).ids):
        result['stop'] = _('Every place on this step needs a different person.')
    return result


def bank_approved(request):
    """An intentional no-approval route is separate from self-approval.
    A missing conditional step or an empty route is never permission to pay."""
    req = request.sudo()
    if req.state not in ('approved', 'applied'):
        return False
    steps = req.step_ids.filtered(lambda s: s.included and s.kind != 'notify')
    if not steps:
        return False
    if len(steps) == 1 and steps.kind == 'fast':
        return True
    approved = req.decision_ids.filtered(lambda d: d.action == 'approve'
        and d.source_revision == req.source_revision and d.seat_id.status == 'approved')
    return all(s.status == 'done' and s in approved.step_id for s in steps)
