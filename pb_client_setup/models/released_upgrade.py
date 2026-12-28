"""Convert old answer formats once per revision, after all apps have loaded."""
import logging

from odoo.exceptions import UserError

from ..released import labels, numbered

_logger = logging.getLogger(__name__)
STAMP = 'pb_client_setup.released_answers_10'


def changed_columns(question, raw):
    # Only “Approval” became “Who checks it (set in Approvals)”.
    if question.bank_key in ('PY-11', 'PY-29') or not numbered(raw):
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
        value = pack.from_released(raw) if pack.name == 'shifts' else pack.from_answer(raw)
    except UserError:
        return None
    # Their old shape identifies a save without a snapshot. Keep the
    # accompanying free text even when the selected choice is understood.
    if pack.name in ('claim_payment', 'claim_over_limit') and 'choice' in raw:
        return raw
    return value


def _released(question, raw):
    """Only the released form used these keys on pack questions."""
    if not raw:
        return False
    if question.hidden_from_client or question.retired_into:
        return True
    pack = question._pack()
    if not pack:
        return changed_columns(question, raw) or raw.get('choice') == 'split' or bool(
            'choice' in raw and raw.get('words') and raw['choice'] != 'advance')
    if numbered(raw) or 'choice' in raw or 'words' in raw:
        return True
    rows = raw.get('rows') or []
    if pack.name == 'shifts':
        return any('break_minutes' not in row or 'break' in row for row in rows)
    return bool(rows and pack.name in ('late', 'leave_approval', 'approval_route'))


def _answer(answer, settled, live):
    raw = answer.value or {}
    if not raw or (answer.format_revision == answer.revision and (answer.revision or answer.released_value)):
        return
    original = answer.question_id.with_context(active_test=True).with_company(answer.plan_id.company_id)
    if not _released(original, raw):
        return
    question = original if live or settled else _destination(original)
    pack = question._pack()
    history = question.retired_into or question.hidden_from_client
    value = _convert(pack, raw) if pack and not history and _available(pack) else None
    changes = {}
    if original != question:
        if (value is None or answer.file_ids or answer.clarification or answer.delegated_to
                or answer.state != 'answered' or not answer.active
                or answer.search_count([('plan_id', '=', answer.plan_id.id), ('question_id', '=', question.id)])):
            history, value = True, None
        else:
            changes.update(question_id=question.id, released_question_id=original.id)
    if value is not None and value != raw:
        changes['value'] = value
        added = pack.added_bands(raw, value)
        if added:
            changes['guided_input'] = dict(answer.guided_input or {}, auto_bands=added)
    changed = pack or changed_columns(original, raw) or raw.get('choice') == 'split'
    if changed and not history and not live and not settled and answer.state == 'answered':
        changes['state'] = 'talk' if answer.file_ids or answer.clarification else 'open'
    # Invalidate a tab opened before the change, including sparse tables
    # whose cell numbers are still valid but now mean something else.
    revision = answer.revision
    if changes or (changed and not history and value is None):
        revision += 1
        changes['revision'] = revision
        for field in ('clarification_revision', 'sheet_revision'):
            if answer[field] and answer[field] == answer.revision:
                changes[field] = revision
        answer.env['pb.cs.requirement'].search([
            ('answer_id', '=', answer.id), ('revision', '=', answer.revision)]).write({'revision': revision})
        answer.env['pb.cs.line'].search([
            ('accepted_id', '=', answer.id), ('accepted_revision', '=', answer.revision)]).write(
                {'accepted_revision': revision})
    changes.update(released_value=raw, released_current=bool(value is None and (changed or history)),
                   format_revision=revision, released_revision=revision)
    answer.write(changes)


def _suggestion(line):
    if line.accepted_id or line.confirmed or line.dropped or not line.target_id:
        return
    original = line.target_id.with_context(active_test=True).with_company(line.plan_id.company_id)
    raw = line.proposal or {}
    if line.format_revision and line.format_revision == line.revision:
        return
    if not (original.hidden_from_client or original.retired_into or _released(original, raw)):
        return
    question = _destination(original)
    pack = question._pack()
    if question.hidden_from_client or question.retired_into or (original != question and (
            line.private_contact_id or line.plan_id.env['pb.cs.answer'].search_count([
                ('plan_id', '=', line.plan_id.id), ('question_id', '=', question.id)]))):
        value = None
    elif not pack and not changed_columns(question, raw):
        return
    elif not _available(pack):
        value = None
    else:
        value = _convert(pack, raw) if pack else None
    if value is None:
        line.write(dict(dropped=True, released_history=True, revision=line.revision + 1))
    else:
        revision = line.revision + 1
        line.write(dict(target_id=question.id, proposal=value, revision=revision, format_revision=revision,
                        released_proposal=raw, released_target_id=original.id))


def _scan(env):
    answers = env['pb.cs.answer'].with_context(active_test=False).search([('value', '!=', False)])
    decisions = env['pb.cs.requirement'].search([
        ('answer_id', 'in', answers.ids), ('decision', 'in', ['accepted', 'updated', 'rejected', 'pending'])])
    keep = {(row.answer_id.id, row.revision) for row in decisions}
    live = env['pb.cs.plan']._is_live()
    for answer in answers:
        _answer(answer, (answer.id, answer.revision) in keep, live)
    for line in env['pb.cs.line'].search([
            ('target_id', '!=', False), ('accepted_id', '=', False),
            ('confirmed', '=', False), ('dropped', '=', False)]):
        _suggestion(line)


def convert(env, *, rescan=False):
    params = env['ir.config_parameter'].sudo()
    if not rescan and params.get_param(STAMP) != 'needed':
        return
    with env.cr.savepoint():
        verified = _signed_comparisons(env)
    with env.cr.savepoint():
        _scan(env)
    with env.cr.savepoint():
        _stamp_comparisons(env, verified)
        params.set_param(STAMP, 'done')


def recover(env):
    """One cached read on ordinary starts. A failed worker must not block startup."""
    try:
        if env['ir.config_parameter'].sudo().get_param(STAMP) != 'needed':
            return
        with env.cr.savepoint():
            env.cr.execute("SELECT pg_try_advisory_xact_lock(hashtext(current_database()), hashtext(%s))", [STAMP])
            if env.cr.fetchone()[0]:
                convert(env)
    except Exception as exc:
        _logger.error("Client set-up could not finish the answer upgrade (%s). It will retry on startup.",
                      type(exc).__name__)


def _signed_comparisons(database):
    cr = database.cr
    verified = []
    cr.execute("SELECT to_regclass('pb_cs_upgrade_1719_scope')")
    if cr.fetchone()[0]:
        cr.execute("SELECT * FROM pb_cs_upgrade_1719_scope")
        catalogue = cr.fetchall()
        available = set(database['biz.approval.process'].search([]).mapped('key')) if (
            'biz.approval.process' in database) else set()
        area = database.ref('pb_client_setup.area_approvals')
        # Only the latest check per plan can appear on the comparison page.
        seen = set()
        for check in database['pb.cs.check'].search([
                ('area', '=', 'approvals'), ('mode', '=', 'past')], order='id desc'):
            plan = check.plan_id
            if plan.id in seen:
                continue
            seen.add(plan.id)
            if not check.signed_at or check.comparison_snapshot:
                continue
            enabled = set(plan.area_ids.filtered('enabled').area_id.ids)
            omitted = set(plan.omitted_ids.ids)
            scope = sorted(ident for ident, process, applies in catalogue if ident not in omitted
                           and (not process or (process in available and (not applies or applies in enabled))))
            try:
                with cr.savepoint():
                    canonical = _verify(check, area, scope)
            except (AttributeError, KeyError, TypeError, ValueError, IndexError, ArithmeticError):
                _logger.warning("Skipped an unreadable past approval comparison (check %s).", check.id)
                continue
            if canonical is not None:
                verified.append((check, canonical))
    return verified


def _verify(check, area, scope):
    from .checks import check_digest
    plan = check.plan_id.with_company(check.plan_id.company_id)
    source = plan._past_file('approvals')
    if not source.mapping:
        return
    _questions, saved, state = plan._check_inputs(area, scope=scope)
    try:
        past = plan.with_context(lang=source.mapping)._past_results('approvals', saved, source.cells)
    except UserError:
        return
    canonical = [past['rows'], past['total'], past['sample']]
    state.extend([source.id, source.mapping])
    if check_digest(state, canonical) != check.snapshot:
        return
    # Only questions removed by the upgrade may drop out of the evidence.
    # Newly answered questions or changed rules require a normal recheck.
    _current, _saved, visible = plan._check_inputs(area)
    if any(set(visible[i]) - set(state[i]) for i in (4, 5)):
        return
    if len(visible) > 6 and set(visible[7]) - set(state[7]):
        return
    return canonical


def _stamp_comparisons(env, verified):
    from .checks import comparison_digest
    for check, canonical in verified:
        plan = check.plan_id.with_company(check.plan_id.company_id)
        source = plan._past_file('approvals')
        _questions, _saved, visible = plan._check_inputs(env.ref('pb_client_setup.area_approvals'))
        visible.extend([source.id, source.mapping])
        check.comparison_snapshot = comparison_digest(visible, canonical)
    env.cr.execute("DROP TABLE IF EXISTS pb_cs_upgrade_1719_scope")
