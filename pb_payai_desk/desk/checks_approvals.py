# -*- coding: utf-8 -*-
"""THE APPROVALS PACK — why is this request where it is?

Subjects: `biz.approval.request`, and `hr.leave` (mapped to its request).

WHERE EVERY FACT COMES FROM (S1, S2):
  * the request itself: `pb.approval.inbox.get_request(id, scope)`, the
    approvals screen's own answer for this person. That call IS the gate: any
    staff login can read approval steps straight from the database, so nothing
    here touches a step until that call has succeeded (`_open_request`);
  * steps, path versions, the business record, employees and logins: ordinary
    reads in the asker's own environment, each after `has_access('read')`.

TWO KINDS OF ANSWER (owner decisions D7-D9): `info` is shown to the person;
`setup` shows them one soft sentence, and everything else (`reason`, facts, fix
steps, where to change it) goes into the support note, which no screen of theirs
ever receives. When in doubt, a verdict is `setup`.

For a request seen through "My team" / "Everyone" the screen's own row carries
wider rights, so only technical pointers are taken off it (`_pointers`: ids,
model, state, process key). It is never handed to a check.
"""
from odoo import fields
from odoo.exceptions import AccessError, UserError
from odoo.tools.translate import LazyTranslate

from odoo.addons.biz_approval_workflow.models import definition as D
from odoo.addons.pb_payai_actions.payai import gate

from .registry import (
    DeskRefused, desk_check, desk_spot, desk_subject, fact, info, setup, weekdays_since,
)

_lt = LazyTranslate(__name__)

REQUEST = 'biz.approval.request'
SCOPES = ('me', 'team', 'org')
OPEN = ('pending', 'blocked')
#: More than this many weekdays on one step is "waiting long".
LONG_WAIT = 5

#: Kinds whose "their manager" is the login of the manager on the employee
#: record. Other kinds (expenses, hiring, contracts…) name somebody else, so
#: no reason about the employee record is ever given for them.
RECORD_MANAGER = frozenset((
    'hr.leave', 'hr.overtime.request', 'pb.remote.work', 'pb.timesheet.packet',
    'biz.approval.generic.request',
))


# ================================================================= the gate
def _pointers(row):
    return {'state': row.state, 'res_model': row.res_model or '', 'res_id': row.res_id,
            'version_id': row.version_id.id, 'process_key': row.process_id.key or '',
            'company_id': row.company_id.id}


def _open_request(env, record, ctx):
    """S2 — True only when the approvals screen shows this person the request,
    in a queue they hold. Fills `ctx.payload` with what that screen shows."""
    Inbox = env['pb.approval.inbox']
    for scope in SCOPES:
        try:
            payload = Inbox.get_request(record.id, scope)
            row = Inbox._readable(record.id, scope)
        except (AccessError, UserError):
            continue
        ctx.payload = payload
        ctx.ref = dict(_pointers(row), id=record.id, scope=scope)
        # Requests about roles and access are never explained (owner ruling
        # 2026-10-13, the one deny-list in pb_payai_actions).
        if gate.access_request(env, record, ctx.ref['process_key']):
            ctx.payload = {}
            ctx.ref = {'off_limits': True}
            return True
        ctx.person(payload.get('submitted_by'))
        for step in payload.get('steps') or []:
            for seat in step.get('seats') or []:
                ctx.person(seat.get('name'), seat.get('covering_for'))
        for row in payload.get('decisions') or []:
            ctx.person(row.get('who'), row.get('acting_for'))
        return True
    return False


def _status(env, ctx):
    """The status as the approvals screen says it, in the reader's language. That
    screen falls back on the plain list of statuses, which is always English; a
    kind of request with words of its own keeps them."""
    said, state = ctx.payload.get('state_label') or '', ctx.payload.get('state')
    field = env[REQUEST]._fields['state']
    if said and said == dict(field.selection).get(state):
        return dict(field._description_selection(env)).get(state) or said
    return said


def _request_facts_line(env, record, ctx):
    p = ctx.payload
    parts = [p.get('count'), _status(env, ctx)]
    if p.get('state') == 'pending' and p.get('waiting_for'):
        parts.append(env._("Waiting for %s", p['waiting_for']))
    return ' · '.join(str(x) for x in parts if x)


desk_subject(REQUEST, gate=_open_request, facts_line=_request_facts_line,
             title=lambda env, record, ctx: ctx.payload.get('title') or '')


def _leave_target(env, record, ctx):
    """The approval behind a leave this person may read. The link is worked out
    by the approvals module; whether they may SEE it is asked by its own gate."""
    if 'approval_request_id' not in record._fields:
        return None
    request = record.approval_request_id
    if not request:
        return None
    # They can read the leave. If the approval behind it is closed to them,
    # saying "you cannot open this record" would be untrue.
    ctx.ref['approval_only'] = True
    return REQUEST, request.id


def _state_label(env, record):
    return dict(record._fields['state']._description_selection(env)).get(record.state, '')


desk_subject('hr.leave', resolve=_leave_target,
             title=lambda env, record, ctx: record.display_name,
             facts_line=lambda env, record, ctx: _state_label(env, record))


# =============================================================== small reads
def _need(record):
    """The record, when this person may read it; else the check stops."""
    if not record.has_access('read'):
        raise AccessError('')
    return record


def _load_employees(env, ids, cache):
    """Employees as this person sees them: the full record when they hold it,
    else the staff directory. ``cache`` keeps id -> record (None: may not)."""
    left = [i for i in ids if i and i not in cache]
    for model in ('hr.employee', 'hr.employee.public'):
        if left and model in env:
            for employee in env[model].browse(left)._filtered_access('read'):
                cache[employee.id] = employee
            left = [i for i in left if i not in cache]
    cache.update(dict.fromkeys(left))


def _employee(env, employee_id, cache):
    people = cache.setdefault('employees', {})
    _load_employees(env, [employee_id], people)
    if not people[employee_id]:
        raise AccessError('')
    return people[employee_id]


def _load_business(env, refs, cache):
    """The records the requests are about, read as this person, all at once."""
    rows, ids = cache.setdefault('business', {}), {}
    for ref in refs:
        if (ref['res_model'], ref['res_id']) not in rows and ref['res_model'] in env:
            ids.setdefault(ref['res_model'], []).append(ref['res_id'])
    for model, wanted in ids.items():
        rows.update({(model, i): None for i in wanted})
        for record in env[model].browse(wanted).exists()._filtered_access('read'):
            rows[model, record.id] = record


def _business(env, ref, cache):
    if ref['res_model'] not in env:
        return None
    _load_business(env, [ref], cache)
    record = cache['business'][ref['res_model'], ref['res_id']]
    if not record:
        raise AccessError('')
    return record


def _load_directory(env, user_ids, cache):
    """{login: [employee ids]} from the staff directory."""
    known = cache.setdefault('directory', {})
    left = [u for u in user_ids if u not in known]
    if left:
        known.update({u: [] for u in left})
        for row in env['hr.employee.public'].search([('user_id', 'in', left)]):
            known[row.user_id.id].append(row.id)


def _subject_employee(env, ref, cache):
    """(business record, employee it is about) or (record, None)."""
    record = _business(env, ref, cache)
    if not record:
        return None, None
    field = record._fields.get('employee_id')
    if field is not None and field.comodel_name == 'hr.employee':
        employee_id = record.employee_id.id
    elif ref['res_model'] == 'biz.approval.generic.request':
        login = record.requester_user_id.id
        _load_directory(env, [login], cache)
        found = cache['directory'][login]
        employee_id = found[0] if len(found) == 1 else False
    else:
        employee_id = False
    return record, _employee(env, employee_id, cache) if employee_id else None


def _path(env, version_id, cache):
    """The path version the request runs on, as this person reads it."""
    if version_id not in cache:
        version = _need(env['biz.approval.workflow.version'].browse(version_id).exists()) \
            if version_id else None
        cache[version_id] = D.normalise(version.definition)['steps'] if version else []
    return cache[version_id]


def _steps(ctx):
    """The request's steps. Only ever reached after `_open_request` said yes."""
    if 'steps' not in ctx.cache:
        ctx.cache['steps'] = ctx.env['biz.approval.request.step'].search(
            [('request_id', '=', ctx.record.id)], order='sequence, id')
    return ctx.cache['steps']


def _dead_steps(env, steps):
    """{step id: the open seats nobody can use} for the ACTIVE steps that cannot
    be decided any more: whoever holds them has a login that is switched off, or
    no login at all. A step where one yes is enough goes on while one holder can
    still sign in. A login this person may not read counts as working."""
    steps = steps.filtered(lambda s: s.status == 'active')
    if not steps:
        return {}
    seats = env['biz.approval.request.seat'].search(
        [('step_id', 'in', steps.ids), ('status', '=', 'open')])
    off = seats.acting_user_id._filtered_access('read').filtered(lambda u: not u.active)
    out = {}
    for step in steps:
        held = seats.filtered(lambda s: s.step_id == step)
        shut = held.filtered(lambda s: not s.acting_user_id or s.acting_user_id in off)
        if shut == held or (shut and step.kind == 'joint'):
            out[step.id] = shut
    return out


def _dead(ctx):
    """The waiting step nobody can decide, as `_dead_steps` gives it; else None.
    While there is one, no safe answer may name its holder as somebody who is
    simply still deciding: `check_waiting_long` gives the set-up reason."""
    if 'dead' not in ctx.cache:
        found = _dead_steps(ctx.env, _steps(ctx)) if ctx.payload.get('state') == 'pending' else {}
        ctx.cache['dead'] = next(iter(found.values()), None)
    return ctx.cache['dead']


def _manager_case(env, ref, cache):
    """Who the engine would ask as "their manager" today, and whether that
    person can be asked.

    The engine reads two different boxes. For leave it is the Time Off Approver,
    and the Manager's login only when that box is empty; for the other kinds
    here it is the Manager's login. Name, login and box all come from the ONE
    box that decided, so an answer can never blame the person in the other.

    `case`: none · no_login · login_off · asking · other_company · unclear ·
    ready. `box`: 'approver' or 'manager'. None when this kind does not take
    its manager from the employee record. Every value is read as the asker.
    """
    if ref['res_model'] not in RECORD_MANAGER:
        return None
    record, employee = _subject_employee(env, ref, cache)
    if not employee:
        return None
    leave = ref['res_model'] == 'hr.leave'
    manager, box = None, 'manager'
    if leave and employee.leave_manager_id:
        login, box = employee.leave_manager_id, 'approver'
    else:
        if employee.parent_id:
            manager = _employee(env, employee.parent_id.id, cache)
        login = manager.user_id if manager else env['res.users']
    company_id = record.company_id.id if 'company_id' in record._fields else False
    out = {'employee': employee.name or '', 'box': box, 'login_id': login.id,
           'manager': (manager.name if manager else login.name) or ''}
    if not login:
        out['case'] = 'no_login' if manager else 'none'
    elif not login.active:
        out['case'] = 'login_off'
    elif leave and login.id in (record.create_uid.id, employee.user_id.id):
        out['case'] = 'asking'
    elif company_id and not login.share and company_id not in login.company_ids.ids:
        out['case'] = 'other_company'
    elif login.share or (manager and not manager.active):
        out['case'] = 'unclear'
    else:
        out['case'] = 'ready'
    return out


def _case_of(ctx):
    if 'manager' not in ctx.cache:
        case = _manager_case(ctx.env, ctx.ref, ctx.cache)
        if case:
            ctx.person(case['employee'], case['manager'])
        ctx.cache['manager'] = case
    return ctx.cache['manager']


def _manager_has_it(ctx):
    """Is the request with the person's manager right now? A path may reach them
    by name or by role, with no step that says "their manager"."""
    if ctx.payload.get('state') != 'pending':
        return False
    try:
        case = _case_of(ctx)
    except AccessError:
        return False
    if not case or not case['login_id']:
        return False
    now = _steps(ctx).filtered(lambda s: s.status == 'active')
    return bool(ctx.env['biz.approval.request.seat'].search_count(
        [('step_id', 'in', now.ids), ('status', '=', 'open'),
         ('user_id', '=', case['login_id'])], limit=1))


def _manager_skipped(spec, included):
    """Was this step left out BECAUSE no manager could be asked? Read off the
    path itself, never guessed from a sentence."""
    if included or (spec.get('who') or {}).get('mode') != 'manager':
        return False
    condition = spec.get('condition') or {}
    if condition.get('fact') == 'lp_has_manager':
        return True
    return (spec['who'].get('missing_manager') == 'next'
            and not condition and not spec.get('min_amount'))


# ======================================================== the support note
# Everything below this line and above `checks` is written for the support team
# only. The person who asked never receives a word of it.
def _box(env, case):
    return env._("Time Off Approver") if case['box'] == 'approver' else env._("Manager")


def _box_place(env, case):
    """Where to change it: "Lan's record: Time Off Approver"."""
    return env._("%(who)s's record: %(box)s", who=case['employee'], box=_box(env, case))


def _request_place(env):
    return env._("Approvals: this request")


def _again(env):
    return env._("Open the request and press “Try again now it is set up”. If nobody does, "
                 "it is tried again every hour.")


def _manager_facts(env, case):
    who, boss = case['employee'], case['manager']
    facts = [fact(env._("%(box)s on %(who)s's record", box=_box(env, case), who=who),
                  boss or env._("Empty"))]
    login = {'no_login': env._("None"), 'login_off': env._("Switched off"),
             'ready': env._("Ready")}.get(case['case'])
    if login:
        facts.append(fact(env._("%s's login", boss), login))
    return facts


def _manager_note(env, case):
    """(reason, first fix step, where) for the person the engine asks, or None
    when the records do not prove a reason."""
    who, boss, box = case['employee'], case['manager'], _box(env, case)
    place = _box_place(env, case)
    return {
        'none': (
            env._("Nobody is set as the manager of %s, so nobody can be asked.", who),
            env._("Choose a manager on %s's record.", who), [place]),
        'no_login': (
            env._("%(boss)s (%(box)s of %(who)s) has no login. Somebody without a login "
                  "cannot approve.", boss=boss, box=box, who=who),
            env._("Give %(boss)s a login, or choose somebody else as %(box)s on %(who)s's "
                  "record.", boss=boss, box=box, who=who),
            [env._("%s's record: login", boss), place]),
        'login_off': (
            env._("The login of %(boss)s (%(box)s of %(who)s) is switched off.",
                  boss=boss, box=box, who=who),
            env._("Switch the login of %(boss)s on, or choose somebody else as %(box)s on "
                  "%(who)s's record.", boss=boss, box=box, who=who),
            [env._("%s's login", boss), place]),
        'other_company': (
            env._("%(boss)s (%(box)s of %(who)s) does not work in the company of this "
                  "request.", boss=boss, box=box, who=who),
            env._("Give %(boss)s access to that company, or choose somebody else as %(box)s "
                  "on %(who)s's record.", boss=boss, box=box, who=who),
            [place]),
        'asking': (
            env._("%(boss)s (%(box)s of %(who)s) sent this in, or it is about them. Nobody "
                  "can approve their own request.", boss=boss, box=box, who=who),
            env._("Choose somebody else as %(box)s on %(who)s's record, or leave it with the "
                  "person who has it now.", box=box, who=who),
            [place]),
    }.get(case['case'])


# =================================================================== checks
@desk_check(REQUEST, 'state', _lt("Read this request"))
def check_state(env, record, ctx):
    p = ctx.payload
    state = p.get('state')
    facts = [fact(env._("Status"), _status(env, ctx))]
    if p.get('submitted_by'):
        facts.append(fact(env._("Sent in by"), p['submitted_by']))
    if p.get('submitted_at'):
        facts.append(fact(env._("Sent in"), ctx.when(p['submitted_at'])))
    got = None
    if state == 'pending' and p.get('waiting_for'):
        facts.append(fact(env._("Waiting for"), p['waiting_for']))
        if _dead(ctx) is None:
            got = info('waiting_for', env._("Who is this waiting for?"),
                       env._("This request is waiting for %s.", p['waiting_for']))
    elif state in ('approved', 'applied', 'rejected', 'returned', 'cancelled'):
        action = {'rejected': 'reject', 'returned': 'return',
                  'cancelled': 'cancel'}.get(state, 'approve')
        rows = [d for d in p.get('decisions') or [] if d.get('action') == action]
        last = rows[-1] if rows else {}
        who, when = last.get('who') or '', ctx.when(last.get('when'))
        if who:
            facts.append(fact(env._("Decided by"), who))
            facts.append(fact(env._("Decided"), when))
            reason = {
                'approve': env._("%(who)s approved this on %(when)s.", who=who, when=when),
                'reject': env._("%(who)s turned this down on %(when)s.", who=who, when=when),
                'return': env._("%(who)s sent this back on %(when)s.", who=who, when=when),
                'cancel': env._("%(who)s withdrew this on %(when)s.", who=who, when=when),
            }[action]
            if last.get('reason') and action in ('reject', 'return', 'cancel'):
                facts.append(fact(env._("Reason given"), last['reason'], ai=False))
            got = info('decided', env._("Who decided this, and when?"), reason)
        elif state in ('approved', 'applied'):
            got = info('no_decision', env._("Who decided this, and when?"),
                       env._("Nobody had to approve this."))
    return {'facts': facts, 'verdict': got}


def _path_fact(env, ctx):
    return fact(env._("Approval path"), ctx.payload.get('workflow'), ai=False)


@desk_check(REQUEST, 'stuck', _lt("Checked if it is stuck"))
def check_stuck(env, record, ctx):
    p = ctx.payload
    question = env._("Why is this stuck?")
    if p.get('state') == 'approved' and p.get('block_reason'):
        return {'facts': [fact(env._("What stopped it"), p['block_reason'], ai=False),
                          _path_fact(env, ctx)],
                'verdict': setup(
                    'not_carried_out', question,
                    env._("This was approved, but the change could not be made."),
                    env._("Approved, but it could not be carried out: %s", p['block_reason']),
                    [env._("Fix what the reason says."),
                     env._("Then open the request and try it again.")],
                    [_request_place(env)], problem=True,
                    ai_reason=env._("This was approved, but the change could not be made."))}
    if p.get('state') != 'blocked':
        if p.get('nobody_note'):
            return {'facts': [fact(env._("What the app says"), p['nobody_note'], ai=False),
                              _path_fact(env, ctx)],
                    'verdict': setup(
                        'nobody_can_decide', env._("Why can nobody approve this?"),
                        env._("Everybody who could approve this is part of the request."),
                        env._("Everybody on this step took part in the request, so nobody on "
                              "it may approve."),
                        [env._("Name one more person for this step on the approval path, or "
                               "move this request to somebody else.")],
                        [env._("Approvals: the approval path"), _request_place(env)],
                        problem=True)}
        return None
    said = p.get('block_reason') or ''
    facts = [fact(env._("What stopped it"), said, ai=False), _path_fact(env, ctx)]
    try:
        step = _steps(ctx).filtered(lambda s: s.status == 'blocked')[:1]
        path = _path(env, ctx.ref['version_id'], ctx.cache.setdefault('paths', {}))
        spec = next((s for s in path if step and s['key'] == step.key), {})
        case = _case_of(ctx) if (spec.get('who') or {}).get('mode') == 'manager' else None
    except AccessError:
        # The record behind it is closed to this person. What the approvals
        # screen itself shows them about the stop is still a reason.
        case = None
    note = _manager_note(env, case) if case else None
    if case:
        facts += _manager_facts(env, case)
    if note:
        reason, step_one, where = note
        user = env._("This is stuck because there is nobody to ask yet.") \
            if case['case'] == 'none' \
            else env._("This is stuck because the manager cannot approve yet.")
        return {'facts': facts, 'verdict': setup(
            'stuck_%s' % case['case'], question, user, reason, [step_one, _again(env)],
            where, problem=True)}
    if case and case['case'] == 'ready':
        return {'facts': facts, 'verdict': setup(
            'stuck_ready_now', question,
            env._("This is stuck because the manager could not be asked at first."),
            env._("%(boss)s can be asked now (%(box)s of %(who)s). The request has not been "
                  "tried again since.", boss=case['manager'], box=_box(env, case),
                  who=case['employee']),
            [_again(env)], [_request_place(env)], problem=True)}
    return {'facts': facts, 'verdict': setup(
        'stuck', question,
        env._("This is stuck because nobody can decide the next step yet."),
        said or env._("Nobody could be found to decide the next step."),
        [env._("Set what the reason says is missing."), _again(env)],
        [env._("Approvals: the approval path"), _request_place(env)], problem=True,
        ai_reason=env._("Nobody could be found to decide the next step."))}


@desk_check(REQUEST, 'manager_not_asked', _lt("Read who is asked"))
def check_manager_not_asked(env, record, ctx):
    p = ctx.payload
    if p.get('state') == 'blocked':
        return None                                     # `stuck` says it
    if _manager_has_it(ctx):
        return None                                     # the manager IS asked, now
    path = _path(env, ctx.ref['version_id'], ctx.cache.setdefault('paths', {}))
    if not path:
        return None
    question = env._("Why was the manager not asked?")
    still_open = p.get('state') in OPEN
    specs = [s for s in path if (s.get('who') or {}).get('mode') == 'manager'
             and s.get('kind') not in ('notify', 'fast')]
    waiting = [fact(env._("Waiting for"), p['waiting_for'])] \
        if p.get('state') == 'pending' and p.get('waiting_for') else []
    path_place = [env._("Approvals: the approval path")]
    if not specs:
        names = ', '.join(s.get('title') or '' for s in p.get('steps') or [])
        return {'facts': [_path_fact(env, ctx),
                          fact(env._("Steps on the path"), names, ai=False)] + waiting,
                'verdict': setup(
                    'path_without_manager', question,
                    env._("This kind of request does not go to the manager at the moment."),
                    env._("The approval path of this request has no step for the manager."),
                    [env._("If the manager should be asked, add a manager step to the path. "
                           "It counts for new requests.")], path_place)}
    included = {s.key: s.included for s in _steps(ctx)}
    if any(included.get(s['key']) for s in specs):
        return None                                     # the manager is on it
    skipped = [fact(env._("Manager step"), env._("Skipped")), _path_fact(env, ctx)] + waiting
    if not any(_manager_skipped(s, included.get(s['key'], True)) for s in specs):
        return {'facts': skipped, 'verdict': setup(
            'manager_not_needed', question,
            env._("This request did not have to go to the manager."),
            env._("The manager step has a condition, and this request did not meet it."),
            [env._("Check the condition on the manager step of the path.")], path_place)}
    move = env._("To move this request now, open it and press “Move it to somebody else”. New "
                 "requests go to the manager once this is set.")
    try:
        case = _case_of(ctx)
    except AccessError:
        case = None
    note = _manager_note(env, case) if case else None
    facts = (_manager_facts(env, case) if case else []) + skipped
    if note:
        reason, step_one, where = note
        user = {
            'none': env._("This went to somebody else because there was no manager to ask."),
            'asking': env._("The manager is part of this request, so somebody else has to "
                            "approve it."),
        }.get(case['case']) or env._(
            "This went to somebody else because the manager cannot approve yet.")
        return {'facts': facts, 'verdict': setup(
            'manager_%s' % case['case'], question, user, reason, [step_one, move], where,
            problem=still_open and case['case'] != 'asking')}
    if case and case['case'] == 'ready' and env['biz.approval.request.seat'].search_count(
            [('request_id', '=', record.id), ('user_id', '=', case['login_id'])], limit=1):
        return {'facts': waiting, 'verdict': info(
            'manager_on_another_step', question,
            env._("The manager is already asked on another step of this request."))}
    if case and case['case'] == 'ready':
        reason = env._("%(boss)s (%(box)s of %(who)s) could not be asked when this was sent "
                       "in, but can be asked now.", boss=case['manager'],
                       box=_box(env, case), who=case['employee'])
    else:
        reason = env._("The manager step was skipped, but the records the person may open do "
                       "not show why.")
    return {'facts': facts, 'verdict': setup(
        'manager_ready_now' if case and case['case'] == 'ready' else 'manager_unclear',
        question, env._("The manager could not be asked when this was sent in."), reason,
        [env._("Check who is set as the manager for this request."), move],
        [_box_place(env, case) if case else _request_place(env)])}


@desk_check(REQUEST, 'stand_in', _lt("Checked who is standing in"))
def check_stand_in(env, record, ctx):
    p = ctx.payload
    if p.get('state') not in OPEN or _dead(ctx) is not None:
        return None
    question = env._("Why is somebody else asked?")
    for step in p.get('steps') or []:
        if step.get('status') != 'active':
            continue
        for seat in step.get('seats') or []:
            if seat.get('covering_for') and seat.get('status') == 'open':
                return {'facts': [
                    fact(env._("Whose step"), seat['covering_for']),
                    fact(env._("Who decides now"), seat['name']),
                ], 'verdict': info(
                    'stand_in', question,
                    env._("%(who)s is standing in for %(whose)s, so %(who)s is asked.",
                          who=seat['name'], whose=seat['covering_for']))}
    moved = [d for d in p.get('decisions') or [] if d.get('action') == 'reassign']
    if moved:
        last = moved[-1]
        facts = [fact(env._("Moved on"), ctx.when(last.get('when')))]
        if last.get('reason'):
            facts.append(fact(env._("Reason given"), last['reason'], ai=False))
        return {'facts': facts, 'verdict': info(
            'moved', question, env._("This step was moved to somebody else on %s.",
                                     ctx.when(last.get('when'))))}
    if not p.get('nobody_note') and any(p.get('seat_notes') or []):
        return {'facts': [], 'verdict': info(
            'backup_asked', question,
            env._("The person first named is part of this request, so somebody else "
                  "decides."))}
    return None


@desk_check(REQUEST, 'older_path', _lt("Read the approval steps it follows"))
def check_older_path(env, record, ctx):
    p = ctx.payload
    if p.get('state') not in OPEN or not ctx.ref['version_id']:
        return None
    used = _need(env['biz.approval.workflow.version'].browse(ctx.ref['version_id']).exists())
    now = used.workflow_id.published_version_id
    sent = fields.Datetime.to_datetime(p.get('submitted_at') or None)
    if not now or now == used or now.revision <= used.revision \
            or not (sent and now.published_at and now.published_at > sent):
        return None
    fresh = p.get('state') == 'blocked' and not any(
        s.activated_at or s.decided_at for s in _steps(ctx)) and not p.get('decisions')
    step = env._("Open the request and press “Use published v%s”.", now.revision) \
        if p.get('new_route') or fresh \
        else env._("To use the new path, the request has to be withdrawn and sent in again.")
    return {'facts': [
        _path_fact(env, ctx),
        fact(env._("Path used"), 'v%s' % used.revision),
        fact(env._("Path in use now"), 'v%s' % now.revision),
        fact(env._("Path changed on"), ctx.when(now.published_at)),
    ], 'verdict': setup(
        'older_path', env._("Why does this not follow the new steps?"),
        env._("This was sent in before the approval steps changed, so it follows the earlier "
              "ones."),
        env._("The request runs on an older version of its approval path."),
        [step], [_request_place(env)])}


@desk_check(REQUEST, 'cannot_approve', _lt("Checked what you are allowed to do"))
def check_cannot_approve(env, record, ctx):
    p = ctx.payload
    if p.get('state') != 'pending':
        return None
    question = env._("Why can I not approve this?")
    conflict = p.get('conflict') or {}
    if p.get('mine'):
        if not conflict.get('blocked'):
            return None
        why = {
            'submitter': env._("You sent this in, so somebody else has to approve it."),
            'maker': env._("You prepared this, so somebody else has to approve it."),
            'subject': env._("This is about you, so somebody else has to approve it."),
        }.get(conflict.get('kind'), env._("Somebody else has to approve this."))
        return {'facts': [fact(env._("Their part in it"), conflict.get('text'), ai=False),
                          _path_fact(env, ctx)],
                'verdict': setup(
                    'own_request', question, why,
                    env._("The person who asked holds this step, but took part in the request. "
                          "Nobody may approve their own request."),
                    [env._("Open the request and press “Move it to somebody else”.")],
                    [_request_place(env)])}
    if not p.get('waiting_for') or _dead(ctx) is not None:
        return None
    return {'facts': [fact(env._("Waiting for"), p['waiting_for'])],
            'verdict': info(
                'not_your_turn', question,
                env._("This request is waiting for %s. Only the person it is waiting for can "
                      "approve it.", p['waiting_for']))}


def _holder_cannot_decide(env, seats, facts):
    """The step waits for a login that is switched off, or for nobody."""
    off = [u.name or '' for u in seats.acting_user_id]
    names = ', '.join(off)
    move = env._("Open the request and press “Move it to somebody else”.")
    later = env._("Choose somebody else for this step on the approval path too, so new "
                  "requests do not stop here.")
    places = [_request_place(env), env._("Approvals: the approval path")]
    if off:
        reason = env._("The login of %s is switched off, so this step cannot be decided.", names)
        steps = [env._("If they should still approve, switch the login of %s on. If not, do the "
                       "next steps.", names), move, later]
        places.insert(0, env._("%s's login", names))
        logins = [fact(env._("%s's login", name), env._("Switched off")) for name in off]
    else:
        reason = env._("Nobody with a login holds this step, so it cannot be decided.")
        steps, logins = [move, later], [fact(env._("Whose step"), env._("Empty"))]
    return {'facts': logins + facts, 'verdict': setup(
        'holder_login_off' if off else 'holder_no_login', env._("Why is this still waiting?"),
        env._("This is waiting because the person it went to cannot approve yet."),
        reason, steps, places, problem=True)}


@desk_check(REQUEST, 'waiting_long', _lt("Checked how long it has waited"))
def check_waiting_long(env, record, ctx):
    if ctx.payload.get('state') != 'pending':
        return None
    step = _steps(ctx).filtered(lambda s: s.status == 'active')[:1]
    days = weekdays_since(step.activated_at) if step else 0
    dead = _dead(ctx)
    if not days and dead is None:
        return None
    facts = [fact(env._("Waiting since"), ctx.when(step.activated_at)),
             fact(env._("Weekdays waited"), days)]
    if dead is not None:
        return _holder_cannot_decide(env, dead, facts)
    if days <= LONG_WAIT:
        return {'facts': facts}
    who = ctx.payload.get('waiting_for') or ''
    return {'facts': facts, 'verdict': info(
        'waiting_long', env._("Why is this still waiting?"),
        env._("%(who)s has not decided yet. It has waited %(days)s weekdays.",
              who=who, days=days) if who
        else env._("Nobody has decided yet. It has waited %s weekdays.", days),
        problem=True)}


@desk_check('hr.leave', 'leave_state', _lt("Read this leave request"))
def check_leave_state(env, record, ctx):
    """A leave with no approval request behind it (nobody had to approve it, or
    approvals are not used for leave here)."""
    label = _state_label(env, record)
    return {'facts': [
        fact(env._("Status"), label),
        fact(env._("First day"), ctx.day(record.request_date_from)),
        fact(env._("Last day"), ctx.day(record.request_date_to)),
    ], 'verdict': info(
        'leave_state', env._("Where is this request now?"),
        env._("The status is “%s”. This request did not go through the Approvals screen.",
              label))}


# ===================================================================== dots
def _visible(env, domain, enabled):
    """{request id: pointers} for the requests the approvals screen shows this
    person, in companies where the Desk is on — the same three queues and the
    same rule as `_open_request` (`_scoped` is what `get_request` itself reads),
    asked once per queue."""
    Inbox, found = env['pb.approval.inbox'], {}
    for scope in SCOPES:
        try:
            Request, boundary = Inbox._scoped(scope)
        except AccessError:
            continue
        for row in Request.search(domain + list(boundary) + [('state', 'in', OPEN)]):
            if row.id in found:
                continue
            ref = dict(_pointers(row), id=row.id, scope=scope, attempt=row.attempt)
            if ref['process_key'] in gate.ACCESS_PROCESS_KEYS \
                    or ref['res_model'] in gate.ACCESS_MODELS:
                continue
            if enabled(ref['company_id']):
                found[row.id] = ref
    return found


def _load_everybody(env, refs, cache):
    """Records, their employees and those people's managers in a few reads for
    the whole list, instead of a few for every row."""
    refs = [r for r in refs if r['res_model'] in RECORD_MANAGER]
    _load_business(env, refs, cache)
    ids, logins = set(), set()
    for (model, _res_id), record in cache['business'].items():
        if not record:
            continue
        if model == 'biz.approval.generic.request':
            logins.add(record.requester_user_id.id)
        elif 'employee_id' in record._fields:
            ids.add(record.employee_id.id)
    _load_directory(env, sorted(logins - {False}), cache)
    ids |= {i for found in cache.get('directory', {}).values() for i in found}
    people = cache.setdefault('employees', {})
    _load_employees(env, sorted(ids - {False}), people)
    _load_employees(env, sorted({e.parent_id.id for e in list(people.values())
                                 if e and e.parent_id}), people)


def _notes(env, refs):
    """{request id: note} — a dot where `stuck`, `manager_not_asked` or
    `waiting_long` would call it a problem."""
    if not refs:
        return {}
    by_request = {}
    every = env['biz.approval.request.step'].search([('request_id', 'in', list(refs))])
    dead = _dead_steps(env, every)
    for step in every:
        by_request.setdefault(step.request_id.id, []).append(step)
    out, paths, cache = {}, {}, {}
    _load_everybody(env, [r for r in refs.values() if r['state'] == 'pending'], cache)
    for request_id, ref in refs.items():
        steps = by_request.get(request_id, [])
        if ref['state'] == 'blocked':
            out[request_id] = env._("Stuck. Something needs setting up.")
            continue
        if ref['state'] == 'pending' and any(s.id in dead for s in steps):
            out[request_id] = env._("The person asked cannot approve yet.")
            continue
        days = max([weekdays_since(s.activated_at) for s in steps if s.status == 'active'],
                   default=0)
        if days > LONG_WAIT:
            out[request_id] = env._("Waiting for %s weekdays.", days)
            continue
        try:
            specs = {s['key']: s for s in _path(env, ref['version_id'], paths)}
            manager = [s for s in steps if (specs.get(s.key, {}).get('who') or {}).get(
                'mode') == 'manager' and s.kind not in ('notify', 'fast')]
            if not manager or any(s.included for s in manager) or not any(
                    _manager_skipped(specs[s.key], s.included) for s in manager):
                continue
            case = _manager_case(env, ref, cache)
        except DeskRefused:
            raise
        except AccessError:
            continue
        if case and case['case'] in ('none', 'no_login', 'login_off', 'other_company'):
            out[request_id] = env._("The manager was not asked.")
    return out


@desk_spot(REQUEST)
def spot_requests(env, ids, caller_uid, enabled):
    return _notes(env, _visible(env, [('id', 'in', ids)], enabled))


@desk_spot('hr.leave')
def spot_leaves(env, ids, caller_uid, enabled):
    leaves = env['hr.leave'].browse(ids).exists()._filtered_access('read')
    if not leaves:
        return {}
    refs = _visible(env, [('res_model', '=', 'hr.leave'), ('res_id', 'in', leaves.ids)], enabled)
    latest = {}
    for ref in refs.values():
        best = latest.get(ref['res_id'])
        if not best or (ref['attempt'], ref['id']) > (best['attempt'], best['id']):
            latest[ref['res_id']] = ref
    notes = _notes(env, {ref['id']: ref for ref in latest.values()})
    return {ref['res_id']: notes[ref['id']] for ref in latest.values() if ref['id'] in notes}
