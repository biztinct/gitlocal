"""Project the scoped Start pack into the same values a client can submit."""
from collections import Counter, defaultdict

from odoo.exceptions import UserError

from ..released import value_key
from .plan import START_FILL
from .start_changes import optional_step
from .start_files import normal, problem
from .time_packs import _row_error


class FillProblems(Exception):
    """Roll back master data before saving the row problems on the upload."""

    def __init__(self, problems):
        self.problems = problems


def _team(row):
    return normal(row.get('parent')), normal(row['department'])


def _late_rows(preview, restoring):
    # On Undo a missing child must never widen a rule to its former parent.
    # Use the people in the original rows if the old tree no longer fits.
    by_name = restoring and (
        any(token not in preview.records['department'] or ('department', token) in preview.ambiguous
            for token in preview.order)
        or any(row['staff'] not in preview.matches
               or preview.matches[row['staff']].department_id != preview.records['department'].get(_team(row))
               for row in preview.rows))

    # A department includes its descendants. Missing staff and blank groups
    # rule out a department-wide answer, including for a parent department.
    groups, members = defaultdict(set), defaultdict(list)
    matched = {e.id for e in preview.matches.values()}
    for emp in preview.existing['staff']:
        if emp.id not in matched:
            department = emp.department_id
            while department:
                groups[department.id].add(None)
                department = department.parent_id
    for row in preview.rows:
        token = _team(row)
        while token and token not in preview.records['department']:
            token = preview.parents.get(token)
        dept = preview.records['department'].get(token)
        while dept:
            groups[dept.id].add(row.get('group'))
            members[dept.id].append(row)
            dept = dept.parent_id
    buckets, covered = {}, set()
    for token in ([] if by_name else preview.order):
        dept = preview.records['department'].get(token)
        if not dept or len(groups[dept.id]) != 1 or None in groups[dept.id]:
            continue
        rows = members[dept.id]
        if rows[0]['row'] in covered:
            continue
        group = rows[0]['group']
        _, data = buckets.setdefault(('departments', group), (rows[0]['row'],
            dict(audience='departments', departments=[], people=[], group=group)))
        data['departments'].append(dept.id)
        covered.update(r['row'] for r in rows)
    for row in preview.rows:
        group = row.get('group')
        if group and row['row'] not in covered:
            _, data = buckets.setdefault(('names', group), (row['row'],
                dict(audience='names', departments=[], people=[], group=group)))
            data['people'].append(row['name'])
    return list(buckets.values())


def centre_problems(plan, preview):
    # Validate the client's cells with the typed row cleaner. Team ids do not
    # exist yet, so give each distinct file team a local position for this pass.
    if not preview.links['department']:
        return []
    question = plan._plan_questions().filtered(lambda q: q.bank_key == 'PE-04')
    if not question:
        return []
    pack = question._pack()
    options = dict(teams={}, centres={})
    seen, result, errors = set(), [], []
    title_rows = {normal(r['code']): r['row'] for r in reversed(preview.rows) if r.get('code') and r.get('centre')}
    for row in preview.rows:
        if not row.get('code') or _team(row) in seen:
            continue
        seen.add(_team(row))
        team = len(seen)
        options['teams'][team] = row['department']
        code = normal(row['code'])
        title = preview.links['code'].get(code) or row['code']
        try:
            result.append(pack._clean(dict(code=row['code'], name=title, team=team), options, result))
        except UserError as exc:
            column = 'centre' if getattr(exc, 'column', '') == 'name' else 'code'
            line = title_rows.get(code, row['row']) if column == 'centre' else row['row']
            errors.append(problem(line, preview.labels[column], str(exc)))
    return errors


def _inputs(upload, preview, confirming, restoring):
    """Keep the workbook row beside each proposed answer row until cleaning succeeds."""
    inputs = defaultdict(list)

    def add(key, row, **cells):
        inputs[key].append((row['row'], cells))

    rows = upload.rows
    if upload.kind == 'calendar':
        for day in rows['days']:
            add('WF-05', day, **{k: day[k] for k in ('name', 'date', 'date_to', 'kind')})
        for shift in rows['shifts']:
            if shift.get('start') and shift.get('end') and 'break' in shift:
                add('WF-01', shift, name=shift['name'], start=shift['start'], end=shift['end'],
                    break_minutes=shift['break'])
    else:
        sites = Counter(normal(r['workplace']) for r in rows if r.get('workplace'))
        if sites:
            common = sites.most_common(1)[0][0]
            row = next(r for r in rows if normal(r.get('workplace')) == common)
            add('PE-02', row, **{'0': row['workplace']})
        contracts, jobs = set(), set()
        for row in rows:
            # Check job titles before creation can shorten one. Only the
            # confirmed pass below uses the final job and level as an answer.
            if not confirming and row.get('job') and row.get('level') and normal(row['job']) not in jobs:
                jobs.add(normal(row['job']))
                add('PE-03', row, job=row['job'], level=row['level'])
            if row.get('contract') and normal(row['contract']) not in contracts:
                contracts.add(normal(row['contract']))
                add('PE-17', row, **{'0': row['contract'], '1': '', '2': '', '3': ''})
        if any(r.get('group') for r in rows):
            inputs['WF-08'] = _late_rows(preview, restoring)
    if confirming:
        codes = {r['country'].upper() for r in rows if r.get('country')}
        countries = {c.code: c.name for c in upload.env['res.country'].search([('code', 'in', list(codes))])}
        # After Undo a name from the earlier file may no longer resolve.
        # Omit the whole affected answer, never a partial list of its rows.
        missing = set()
        by_dept = {(normal(r.get('parent')), normal(r['department'])): r for r in rows}
        parents = {normal(r['parent']): r for r in rows if r.get('parent')}
        for token in preview.order:
            dept = preview.records['department'].get(token)
            source = by_dept.get(token) or parents.get(token[1])
            if not dept or not source:
                missing.add('PE-01')
                break
            add('PE-01', source, **{'0': dept.name, '1': dept.parent_id.name or ''})
        jobs, teams = set(), set()
        for row in rows:
            if row.get('job') and row.get('level'):
                job = preview.records['job'].get(normal(row['job']))
                if not job or not job.pb_level_id:
                    missing.add('PE-03')
                elif job.id not in jobs:
                    jobs.add(job.id)
                    add('PE-03', row, job=job.name, level=job.pb_level_id.name)
            if row.get('code'):
                team = preview.records['department'].get(_team(row))
                if not team or not team.pb_cost_centre_id:
                    missing.add('PE-04')
                elif team.id not in teams:
                    teams.add(team.id)
                    centre = team.pb_cost_centre_id
                    add('PE-04', row, team=team.id, code=centre.code, name=centre.name)
            if row.get('manager'):
                number = row['manager']
                manager = preview.names['staff'].get(number)
                if not manager and (match := preview.index.get(number)):
                    manager = match[1].name
                if not manager:
                    missing.add('PE-05')
                else:
                    add('PE-05', row, **{'0': row['name'], '1': manager,
                                         '2': countries.get(row.get('country', '').upper(), ''),
                                         '3': row['department'], '4': ''})
            if row.get('clock'):
                add('OP-15', row, **{'0': row['clock'], '1': row['staff']})
        for key in missing:
            inputs[key] = []  # Distinguish an unresolved answer from an absent column.
        add('PE-06', rows[0])
    return inputs


def _remove_copy(answer):
    # Only called after checking the original revision and file identities.
    if answer.file_ids:
        copies = answer.file_ids.attachment_id.filtered(
            lambda f: f.res_model == answer._name and f.res_id == answer.id and not f.public)
        answer.file_ids.unlink()
        copies.unlink()


def withdraw_answers(plan, upload, *, unchecked_only=False):
    for answer in plan.env['pb.cs.answer'].search([
            ('plan_id', '=', plan.id), ('fill_upload_id', '=', upload.id)]):
        if unchecked_only and not answer._start_unchecked():
            continue
        if answer._start_unchanged():
            _remove_copy(answer)
            answer.unlink()
        else:
            answer.fill_warning = True


def _check_job_cells(question, rows):
    # Check the same text and duplicate rules as typed rows, without looking
    # up the company's jobs until the active records have been resolved.
    pack = question._pack()
    result = []
    for index, (_, row) in enumerate(rows):
        try:
            result.append(pack._clean(row, dict(job={}, level={}), result))
        except UserError as exc:
            raise _row_error(index, getattr(exc, 'column', 'job'), exc) from None


def _clean(question, rows, notices):
    cells = [item for _, item in rows]
    if question.shape == 'file':
        return question._clean_answer({})
    if not question._pack() and len(cells) > 600:
        remaining = len(cells) - 599
        if question.bank_key in ('PE-05', 'OP-15'):
            last = question.env._('…and %(count)s more people in your People file', count=remaining)
        else:
            last = question.env._('…and %(count)s more rows in your People file', count=remaining)
        try:
            return question._clean_answer({'rows': cells[:599] + [{'0': last}]})
        except UserError:
            notices.add('long')
            return None
    return question._clean_answer({'rows': cells})


def _problem(question, rows, error):
    location = getattr(error, 'time_box', {})
    index = location.get('row', 0)
    if question.editor == 'shifts' and not location:
        for index, (_, shift) in enumerate(rows):
            try:
                question._clean_answer({'rows': [shift]})
            except UserError:
                break
    message = str(error)
    if 'row' in location:
        prefix = str(_row_error(index, location.get('field'), ''))
        message = message.removeprefix(prefix).strip()
    line = rows[min(index, len(rows) - 1)][0]
    return problem(line, question.name, message)


# A problem invalidates only answers built from that detail. The original
# file itself remains available. Late groups can fall back to named people.
_RESTORE_COLUMNS = {
    'PE-01': ('department', 'parent'),
    'PE-02': ('workplace',),
    'PE-03': ('job', 'level'),
    'PE-04': ('department', 'parent', 'code', 'centre'),
    'PE-05': ('staff', 'name', 'manager', 'country', 'department'),
    'PE-17': ('contract',),
    'OP-15': ('staff', 'clock'),
    'WF-08': ('staff', 'name', 'group'),
}


def fill_answers(plan, person, upload, preview=None, *, confirming=False, restoring=False, refreshing=False):
    """Caller has resolved the actor, checked live status and locked this plan."""
    if upload.state != ('confirmed' if restoring else 'read') or upload.kind not in ('people', 'calendar') or upload.plan_id != plan:
        return
    keys = set(START_FILL[upload.kind])
    if confirming:
        keys.update(START_FILL['confirmed'])
    inputs = _inputs(upload, preview, confirming, restoring)
    skipped = []
    if restoring:
        bad = {p['column'] for p in preview.problems}
        for key, columns in _RESTORE_COLUMNS.items():
            if key in inputs and any(preview.labels[col] in bad for col in columns):
                inputs[key] = []
    if restoring or refreshing:
        # Undo covers the whole file, including topics hidden since upload.
        questions = plan.env['pb.cs.question'].search([
            ('bank_key', 'in', list(keys.union(inputs))), ('retired_into', '=', False),
            ('hidden_from_client', '=', False)])
    else:
        questions = plan._assigned_questions(person).filtered(lambda q: q.bank_key in keys or q.bank_key in inputs)
    answers = plan.env['pb.cs.answer']
    saved = {a.question_id.id: a for a in answers.search([
        ('plan_id', '=', plan.id), ('question_id', 'in', questions.ids)])}
    ready, problems, notices = [], [], set()
    for question in questions:
        key = question.bank_key
        answer = saved.get(question.id)
        if refreshing and answer:
            if answer.fill_upload_id != upload:
                continue
            if key == 'WF-08' and answer._start_unchecked() and not answer._start_unchanged():
                # A note protects this revision from refill even when the
                # workbook still reads cleanly. Never retain dead IDs silently.
                ids = {dept for row in (answer.value or {}).get('rows', [])
                       for dept in row.get('departments', [])}
                if ids and ids - set(preview.existing['department'].ids):
                    answer.fill_warning = True
                continue
        if answer:
            if (restoring or key not in keys or answer.fill_upload_id.kind != upload.kind
                    or answer._start_withdrawn() or not answer._start_unchanged()):
                continue
            if not answer._start_unchecked() and not (confirming and answer._start_created()):
                continue
        rows = inputs.get(key)
        if restoring:
            if key in inputs:
                # One invalid answer or missing attachment must not cancel
                # the others. The original file stays untouched.
                restored = False
                with optional_step(plan.env, upload.id, 'restore answer %s' % question.id):
                    try:
                        value = _clean(question, rows, notices) if rows else None
                    except UserError:
                        value = None
                    if value is not None:
                        _store_fill(plan, upload, question, None, value, upload.confirmed_by.id)
                        restored = True
                if not restored:
                    skipped.append(question.id)
            continue
        value = None
        if rows:
            try:
                if key == 'PE-03' and not confirming:
                    _check_job_cells(question, rows)
                    continue
                if key == 'PE-03' and getattr(preview, 'archived_level', False):
                    notices.add('job')
                else:
                    value = _clean(question, rows, notices)
            except UserError as error:
                if key in ('PE-03', 'PE-04') and confirming:
                    # Client cells passed their row cleaners at reading.
                    notices.add('job' if key == 'PE-03' else 'centre')
                elif key == 'WF-08':
                    notices.add('long')
                else:
                    problems.append(_problem(question, rows, error))
                    continue
        if key in keys and (not refreshing or answer):
            ready.append((question, answer, value))
    if problems:
        if confirming:
            raise FillProblems(problems)
        upload.write(dict(problems=problems, state='problems'))
        return
    if not restoring and (notices or upload.summary.get('fill_notices')):
        upload.write({'summary': dict(upload.summary, fill_notices=sorted(notices))})
    author = upload.uploaded_by.id if refreshing else plan.env.uid
    for question, answer, value in ready:
        if value is None:
            if answer:
                _remove_copy(answer)
                answer.unlink()
            continue
        if answer and answer.fill_upload_id == upload and answer.value == value:
            continue
        _store_fill(plan, upload, question, answer, value, author)
    return skipped


def _store_fill(plan, upload, question, answer, value, author):
    revision = answer.revision + 1 if answer else 1
    key = value_key(value)
    checked = question.bank_key in START_FILL['confirmed'] and question.bank_key != 'PE-05'
    values = dict(state='answered', value=value, revision=revision, answered_by=author,
                  fill_upload_id=upload.id, fill_revision=revision, current_value_key=key, fill_value_key=key,
                  sheet_revision=0 if checked else revision, sheet_filename=upload.name)
    if answer:
        _remove_copy(answer)
        answer.write(values)
    else:
        answer = plan.env['pb.cs.answer'].create(dict(values, plan_id=plan.id, question_id=question.id))
    if question.bank_key == 'PE-06':
        # Answer downloads require a private attachment owned by the answer itself.
        original = upload._attachment()
        file = plan.env['ir.attachment'].create(dict(name=upload.name, raw=original.raw,
            mimetype=original.mimetype, company_id=plan.company_id.id, public=False,
            res_model=answer._name, res_id=answer.id))
        plan.env['pb.cs.answer.file'].create(dict(answer_id=answer.id, attachment_id=file.id,
            name=file.name, added_by=author, added_revision=revision))
        answer.fill_files = answer._start_files()
