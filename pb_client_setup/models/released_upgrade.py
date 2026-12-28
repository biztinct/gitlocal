"""Convert released records only. Never sweep later drafts on a retry."""
import json

from odoo.exceptions import UserError

from ..released import labels, numbered

STAMP = 'pb_client_setup.released_answers_10'


def changed_columns(question, raw):
    if not numbered(raw):
        return False
    old = labels()['en_US']['columns'].get(question.bank_key)
    return bool(old and old != [c['label'] for c in question.with_context(lang='en_US')._columns()])


def _destination(question):
    # Both questions concern bank changes. Other mergers broaden or narrow
    # the scope, or need information the source never asked for.
    if question.retired_into and (question.bank_key, question.retired_into.bank_key) == ('AP-06', 'AP-45'):
        return question.retired_into
    return question


def _available(pack):
    if not pack:
        return True
    if pack.model not in pack.env:
        return False
    if pack.name in ('claim_year_limits', 'trip_cost_types') and not pack._ready():
        return False
    if pack.name in ('claim_over_limit', 'claim_payment') and pack.later(pack.env.company):
        return False
    if pack.name == 'approval_route':
        return 'biz.approval.engine' in pack.env and not pack.question._unavailable_paths()
    return True


def _convert(pack, raw):
    try:
        value = pack.from_answer(raw)
    except UserError:
        return None
    # Their old shape identifies a save without a snapshot. Keep the
    # accompanying free text even when the selected choice is understood.
    if pack.name in ('claim_payment', 'claim_over_limit') and 'choice' in raw:
        return raw
    return value


def _answer(answer, settled, live):
    original = answer.question_id.with_context(active_test=True).with_company(answer.plan_id.company_id)
    question = _destination(original)
    if question.retired_into:
        return True  # The original, including attachments, stays in review history.
    pack = question._pack()
    raw = answer.value or {}
    if not pack and not changed_columns(question, raw):
        return True
    if not _available(pack):
        return False
    value = _convert(pack, raw) if pack else None
    changes = {}
    if original != question:
        # Do not move a decision, replace another answer, or change the
        # audience for an attachment or a colleague's private submission.
        if (settled or value is None or answer.file_ids or answer.clarification or answer.delegated_to
                or answer.state != 'answered' or not answer.active
                or answer.search_count([('plan_id', '=', answer.plan_id.id), ('question_id', '=', question.id)])):
            return True
        changes.update(question_id=question.id, released_question_id=original.id)
    if value is None or value != raw or ('choice' in raw and raw.get('words')):
        changes.update(released_value=raw, released_current=value is None)
    if value is not None and value != raw:
        changes['value'] = value
        added = pack.added_bands(raw, value)
        if added:
            changes['guided_input'] = dict(answer.guided_input or {}, auto_bands=added)
    if (answer.state == 'answered' and not settled and not question.hidden_from_client
            and (not live or value is None or original != question)):
        changes['state'] = 'talk' if answer.file_ids or answer.clarification else 'open'
    if changes:
        answer.write(changes)
    return True


def _suggestion(line):
    if line.accepted_id or line.confirmed or line.dropped or not line.target_id:
        return True
    original = line.target_id.with_context(active_test=True).with_company(line.plan_id.company_id)
    question = _destination(original)
    pack = question._pack()
    raw = line.proposal or {}
    if question.retired_into or (original != question and (
            line.private_contact_id or line.plan_id.env['pb.cs.answer'].search_count([
                ('plan_id', '=', line.plan_id.id), ('question_id', '=', question.id)]))):
        value = None
    elif not pack and not changed_columns(question, raw):
        return True
    elif not _available(pack):
        return False
    else:
        value = _convert(pack, raw) if pack else None
    if value is None:
        line.write(dict(dropped=True, released_history=True, revision=line.revision + 1))
    elif value != raw or original != question:
        line.write(dict(target_id=question.id, proposal=value, revision=line.revision + 1,
                        released_proposal=raw, released_target_id=original.id))
    return True


def convert(env, initial=False):
    # One cached lookup on later registry loads. Only ids and revisions of
    # missing providers are queued. Never retry over a newer client edit.
    params = env['ir.config_parameter'].sudo()
    stamp = params.get_param(STAMP)
    if stamp == 'done' or not (stamp or initial):
        return
    queue = json.loads(stamp) if stamp else None
    pending = {}
    for model, domain in [('pb.cs.answer', []), ('pb.cs.line', [('target_id', '!=', False),
            ('accepted_id', '=', False), ('confirmed', '=', False), ('dropped', '=', False)])]:
        records = env[model].with_context(active_test=False)
        if queue is not None:
            revisions = dict(queue.get(model, []))
            records = records.browse(list(revisions)).exists().filtered(lambda r: r.revision == revisions[r.id])
        else:
            records = records.search(domain)
        if model == 'pb.cs.answer':
            decisions = env['pb.cs.requirement'].search([
                ('answer_id', 'in', records.ids), ('decision', 'in', ['updated', 'rejected', 'pending'])])
            keep = {(row.answer_id.id, row.revision) for row in decisions}
            live = env['pb.cs.plan']._is_live()
        for record in records:
            done = (_answer(record, (record.id, record.revision) in keep, live)
                    if model == 'pb.cs.answer' else _suggestion(record))
            if not done:
                pending.setdefault(model, []).append([record.id, record.revision])
    updated = json.dumps(pending) if pending else 'done'
    if updated != stamp:
        params.set_param(STAMP, updated)
