"""Convert old answer formats without changing the revision, after all apps have loaded."""
import logging

from odoo.exceptions import UserError
from odoo.tools import SQL

from ..released import answer_changed, labels, numbered, value_key

_logger = logging.getLogger(__name__)
STAMP = 'pb_client_setup.released_answers_10'
ATTEMPTS = STAMP + '_attempts'

# Closing a pay month and extending a contract are no longer covered by
# the questions on reopening a month and approving a resignation.
NARROWED = ('AP-35', 'AP-48')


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
    if 'choice' in raw and (raw.get('words') or pack.name in ('claim_payment', 'claim_over_limit')):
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


def _upgrade_write(record, changes):
    # Reformatting an answer is neither a client submission nor a new decision.
    record.flush_recordset()
    date, author = record.write_date, record.write_uid.id
    record.write(changes)
    record.flush_recordset()
    record.env.cr.execute(SQL(
        "UPDATE %s SET write_date = %s, write_uid = %s WHERE id = %s",
        SQL.identifier(record._table), date, author or None, record.id))
    record.invalidate_recordset(['write_date', 'write_uid'])


def _answer(answer, decision, live):
    raw = answer.value or {}
    if raw and answer.current_value_key == value_key(raw):
        return
    original = answer.question_id.with_context(active_test=True).with_company(answer.plan_id.company_id)
    if not _released(original, raw):
        # A file alone was an answer on the released form. The administrator
        # could then supply the first choice, including on today's guided forms.
        if (decision and decision.decision != 'rejected' and decision.reviewed
                and not decision.before and not decision.accepted_correction):
            pack = original._pack()
            if not raw and pack:
                converted = _convert(pack, decision.reviewed) if _available(pack) else None
                reviewed = converted or decision.reviewed
                _upgrade_write(decision, dict(reviewed=reviewed, accepted_correction=reviewed,
                                              correction_base=dict(value=raw), released_reviewed=converted is None))
            elif not pack and answer_changed(raw, decision.reviewed):
                _upgrade_write(decision, dict(accepted_correction=decision.reviewed, correction_base=dict(value=raw)))
        # Old files do not know about the marker, even when clearing an answer.
        if answer.released_current:
            _upgrade_write(answer, dict(released_current=False, released_value=False, released_question_id=False))
        return
    if answer.released_value == raw and not answer.current_value_key:
        return  # Already handled, including an app that was unavailable.
    question = original if live or decision else _destination(original)
    pack = question._pack()
    history = bool(question.retired_into or question.hidden_from_client)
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
    if decision and decision.reviewed and not decision.before:
        # Released decisions stored what the reviewer accepted. A later save
        # with a settings snapshot can contain resolved data instead.
        reviewed = decision.reviewed
        updates = {}
        if value is not None:
            converted = value if reviewed == raw else _convert(pack, reviewed)
            if converted is None:
                updates['released_reviewed'] = True
            elif converted != reviewed:
                reviewed = converted
                updates.update(reviewed=reviewed, released_reviewed=False)
        if decision.decision != 'rejected' and (
                pack.released_correction(value or raw, reviewed) if pack else answer_changed(raw, reviewed)):
            updates.update(accepted_correction=reviewed, correction_base=dict(value=value or raw))
            if pack and value is None:
                # Keep the earlier pair together even if only the client's
                # side was unreadable. Neither can be used as a new draft.
                updates['released_reviewed'] = True
        if updates:
            _upgrade_write(decision, updates)
    earlier = value is None and (pack or history or changed_columns(original, raw) or raw.get('choice') == 'split')
    if (earlier or original.bank_key in NARROWED) and not (history or live or decision) and answer.state == 'answered':
        changes['state'] = 'open'
    # Evidence, signed checks, comments and decisions refer to the original
    # revision. Changing the representation is not a new client submission.
    changes.update(released_value=raw, released_current=bool(earlier),
                   current_value_key=False)
    _upgrade_write(answer, changes)


def _suggestion(line):
    if line.accepted_id or line.confirmed or line.dropped or not line.target_id:
        return
    original = line.target_id.with_context(active_test=True).with_company(line.plan_id.company_id)
    raw = line.proposal or {}
    if raw and (line.current_proposal_key == value_key(raw) or line.released_proposal == raw):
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
        _upgrade_write(line, dict(dropped=True, released_history=True, revision=line.revision + 1))
    else:
        _upgrade_write(line, dict(target_id=question.id, proposal=value, current_proposal_key=False,
                        released_proposal=raw, released_target_id=original.id))


def _attempt(env, failures, kind, record, operation, *args):
    try:
        with env.cr.savepoint():
            return operation(record, *args)
    except Exception as exc:
        if failures is None:
            _logger.warning("Skipped the sign-again notice for %s %s (%s).", kind, record.id, type(exc).__name__)
        else:
            failures.append(record.id)
            _logger.error("Client set-up could not convert %s %s (%s).", kind, record.id, type(exc).__name__)


def _recover_prior(answer, prior, live):
    # The released fingerprint usually describes the saved setting. Never
    # assume that setting was the value the client submitted.
    current = None
    if prior.decision != 'rejected' and prior.reviewed and (not prior.before or prior.accepted_correction):
        base = prior.correction_base
        if not base:
            suggestion = answer.env['pb.cs.line'].search([
                ('accepted_id', '=', answer.id), ('accepted_revision', '=', prior.revision),
                ('proposal', '!=', False)], limit=1)
            if suggestion:
                base = dict(value=suggestion.proposal)
            elif prior.fingerprint and prior.fingerprint == answer.plan_id._fingerprint(answer, answer.value or {}):
                base = dict(value=answer.value)
        # Upgrade only. Two unreadable forms can still be the very same
        # stored submission. Never compare their empty editable versions.
        if base and (answer._same_value(answer.value, base=base)
                     or (answer.value and value_key(base['value']) == value_key(answer.value))):
            pack = answer.question_id._pack()
            reviewed = prior.accepted_correction or prior.reviewed
            changed = pack.released_correction(answer.value, reviewed) if pack else answer_changed(answer.value, reviewed)
            if changed:
                converted = _convert(pack, reviewed) if pack and _available(pack) else None
                current = answer.env['pb.cs.requirement'].create(dict(
                    answer_id=answer.id, revision=answer.revision, correction_base=base,
                    reviewed=converted or reviewed, accepted_correction=converted or reviewed,
                    released_reviewed=bool(pack and converted is None)))
        elif prior.accepted_correction or answer_changed(answer.value, prior.reviewed):
            _logger.warning("Check the earlier correction for %s (decision %s). "
                            "The original answer could not be verified.", answer.question_id.name, prior.id)
    _answer(answer, current, live)


def _scan(env, failures):
    decisions = env['pb.cs.requirement'].search([], order='revision')
    latest = {row.answer_id.id: row for row in decisions if row.revision <= row.answer_id.revision}
    reviewed = [row.answer_id.id for row in decisions if row.reviewed and row.decision != 'rejected']
    answers = env['pb.cs.answer'].with_context(active_test=False).search([
        '|', '|', ('value', '!=', False), ('released_current', '=', True), ('id', 'in', reviewed)])
    live = env['pb.cs.plan']._is_live()
    for answer in answers:
        decision = latest.get(answer.id)
        if decision and decision.revision < answer.revision:
            _attempt(env, failures, 'answer', answer, _recover_prior, decision, live)
        else:
            settled = decision if decision and (decision.decision or decision.accepted_correction) else None
            _attempt(env, failures, 'answer', answer, _answer, settled, live)
    for line in env['pb.cs.line'].search([
            ('target_id', '!=', False), ('accepted_id', '=', False),
            ('confirmed', '=', False), ('dropped', '=', False)]):
        _attempt(env, failures, 'suggestion', line, _suggestion)


def convert(env, *, rescan=False):
    params = env['ir.config_parameter'].sudo()
    if not rescan and params.get_param(STAMP) != 'needed':
        return
    failures = []
    try:
        with env.cr.savepoint():
            verified = []
            # An interrupted upgrade may reach startup with the catalogue intact.
            # _signed_comparisons checks for it before reading any comparisons.
            try:
                with env.cr.savepoint():
                    verified = _signed_comparisons(env)
            except Exception as exc:
                _logger.warning("Skipped past approval notices (%s).", type(exc).__name__)
            _scan(env, failures)
            for check, canonical in verified:
                _attempt(env, None, 'approval comparison', check, _stamp_comparison, canonical)
            env.cr.execute("DROP TABLE IF EXISTS pb_cs_upgrade_1719_scope")
            params.set_param(STAMP, 'needed' if failures else 'done')
    except Exception as exc:
        _logger.error("Client set-up could not finish the answer upgrade (%s).", type(exc).__name__)
        return False
    return not failures


def reset_recovery(env):
    params = env['ir.config_parameter'].sudo()
    params.set_param(ATTEMPTS, False)
    if params.get_param(STAMP) == 'stopped':
        params.set_param(STAMP, 'needed')


def recover(env):
    """One cached read when idle. Only the worker holding the lock counts an attempt."""
    try:
        params = env['ir.config_parameter'].sudo()
        if params.get_param(STAMP) != 'needed':
            return
        with env.cr.savepoint():
            env.cr.execute("SELECT pg_try_advisory_xact_lock(hashtext(current_database()), hashtext(%s))", [STAMP])
            if not env.cr.fetchone()[0]:
                return
            if convert(env) is False:
                attempts = int(params.get_param(ATTEMPTS, '0')) + 1
                params.set_param(ATTEMPTS, str(attempts))
                if attempts >= 3:
                    params.set_param(STAMP, 'stopped')
                    _logger.error("Client set-up stopped retrying the answer upgrade after three failed starts "
                                  "on %s. Check the failed records before the next upgrade.", env.cr.dbname)
    except Exception as exc:
        _logger.error("Client set-up could not run answer recovery (%s).", type(exc).__name__)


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
            canonical = _attempt(database, None, 'signed comparison', check, _verify, area, catalogue, available)
            if canonical is not None:
                verified.append((check, canonical))
    return verified


def _verify(check, area, catalogue, available):
    from .checks import check_digest
    enabled = set(check.plan_id.area_ids.filtered('enabled').area_id.ids)
    omitted = set(check.plan_id.omitted_ids.ids)
    scope = sorted(ident for ident, process, applies in catalogue if ident not in omitted
                   and (not process or (process in available and (not applies or applies in enabled))))
    plan = check.plan_id.with_company(check.plan_id.company_id)
    source = plan._past_file('approvals')
    if not source.mapping:
        return
    _questions, saved, state = plan._check_inputs(area, scope=scope)
    past = plan.with_context(lang=source.mapping)._past_results('approvals', saved, source.cells)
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


def _stamp_comparison(check, canonical):
    from .checks import comparison_digest
    plan = check.plan_id.with_company(check.plan_id.company_id)
    source = plan._past_file('approvals')
    _questions, _saved, visible = plan._check_inputs(plan.env.ref('pb_client_setup.area_approvals'))
    visible.extend([source.id, source.mapping])
    check.comparison_snapshot = comparison_digest(visible, canonical)
