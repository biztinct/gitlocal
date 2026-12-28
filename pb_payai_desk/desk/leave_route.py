# -*- coding: utf-8 -*-
"""WHO WOULD BE ASKED today to approve one ordinary day off for this person?

Nothing is stored and nobody is told. For every kind of time off this person can
ask for, a leave is built IN MEMORY and put to the approval engine's own helpers,
in the order `engine.submit`, `engine._build_steps` and `engine._activate_next` use
them: a hand-over that covers today is followed too. So it holds for a company on
approval paths and for one on its own time off route alike. The two ready-made
answers do not fit: `pb.timeoff.preview_request` creates a leave, and
`biz.approval.engine.preview` belongs to the people who set approvals up.

`env` is the asker's own. The engine finds the people by itself, as it
does for a real request; only names and a path the ASKER may read leave here. A
kind that cannot be told (nobody is found, somebody has no backup, a login is
switched off, no path is set) is None, and None is never spoken of.

THE DAY ASKED FOR is today, or, while the pay for today's month is being worked out,
the first day of the next month of which it is not (`_day`): a day in a month being
paid can take an extra step, and that is not the ordinary request.

THE OTHER REQUESTS (`_others`): would a long one, or one for days whose pay is being
worked out, be asked of other people here? The same steps are walked once more.
"""
from dateutil.relativedelta import relativedelta

from odoo import fields
from odoo.addons.biz_approval_workflow.models import definition as D
from odoo.addons.biz_approval_workflow.models import safeguards as S
from odoo.addons.biz_approval_workflow.models.chain_shim import step_grouping_ref
from odoo.exceptions import AccessError, MissingError, UserError

LEAVE, KIND, VERSION = 'hr.leave', 'hr.leave.type', 'biz.approval.workflow.version'
#: Approved at once: nobody is asked.
AT_ONCE = ()
#: How many months ahead an ordinary day is looked for.
MONTHS = 12
#: The requests that can go another way than the ordinary one.
LONG, PAID = 'long', 'paid'


def kinds(env, employee):
    """The kinds of time off this person can ask for, as the asker reads them."""
    company = employee.company_id
    rows = env[KIND].with_company(company).search([('company_id', 'in', (False, company.id))])
    Board = env.get('pb.timeoff')
    if Board is None or not hasattr(Board, '_type_country'):
        return rows
    place = Board._emp_country(employee)
    return rows.filtered(lambda kind: Board._type_country(kind) in ('', place))


def outcomes(env, employee, others=None):
    """{kind id: None, AT_ONCE, or ((everybody has to, login ids), …)}. ``others``: a set
    that is told which other requests (`LONG`, `PAID`) go another way here."""
    seen, rows = {}, kinds(env, employee)
    try:
        day = _day(env, employee)
    except (AccessError, MissingError, UserError):
        day = None
    others = set() if others is None else others
    return {kind.id: _outcome(env, employee, kind, day, seen, others) for kind in rows}


def _leave(env, employee, day, **values):
    """One day off, in memory only."""
    leave = env[LEAVE].with_company(employee.company_id).new(dict(
        values, employee_id=employee.id, request_date_from=day, request_date_to=day))
    leave.number_of_days = 1
    return leave


def _day(env, employee):
    """The first ordinary day from today on, or None when there is none to be found."""
    today = day = fields.Date.context_today(employee)
    for month in range(1, MONTHS + 1):
        if not _leave(env, employee, day)._leave_over_cutoff():
            return day
        day = today.replace(day=1) + relativedelta(months=month)
    return None


def _outcome(env, employee, kind, day, seen, others):
    if kind.leave_validation_type == 'no_validation':
        return AT_ONCE
    try:
        return _ask(env, employee, kind, day, seen, others) if day else None
    except (AccessError, MissingError, UserError):
        return None


def _ask(env, employee, kind, day, seen, others):
    company, today = employee.company_id, fields.Date.context_today(employee)
    me = employee.user_id.ids               # as if they ask for themselves
    leave = _leave(env, employee, day, holiday_status_id=kind.id, create_uid=me and me[0])
    if not leave._leave_engine_managed():
        return None                         # not on the approvals engine
    ctx = dict(leave._approval_context(), maker_uids=me, subject_uids=me,
               submitter_uid=me and me[0])
    if ctx['company_id'] != company.id:
        return None
    Engine = env['biz.approval.engine'].with_company(company)
    _binding, version, _trace, error = Engine._resolve_binding(
        company, leave._approval_process(), ctx.get('scope_keys'), ctx.get('kind_key'))
    version = env[VERSION].browse(version.id)
    if error or not version.has_access('read'):
        return None
    d = D.normalise(version.definition)
    safe = d['safeguards']
    if safe.get('approval_rules'):
        ctx = dict(leave._approval_policy_context(ctx, safe), maker_uids=me)
    facts = ctx['facts'] = dict(ctx.get('facts') or {})
    # Two kinds on one path, with the same answers to what it asks, end the same way.
    asked = {(s.get('condition') or {}).get('fact') for s in d['steps']} | {d['tiers'].get('fact')}
    same = (version.id, tuple(sorted((k, str(facts.get(k))) for k in asked if k)))
    if same not in seen:
        seen[same] = None
        seen[same] = _walk(env, Engine, leave, employee, d, ctx, company, today)
        if seen[same] is not None:
            others |= _others(asked, seen[same], facts, company, lambda changed: _walk(
                env, Engine, leave, employee, d, dict(ctx, facts=changed), company, today))
    return seen[same]


def _others(asked, ordinary, facts, company, walk):
    """Which of `LONG` and `PAID` are asked of other people than the ordinary request.
    Only what the route asks about counts, and an extra check only while it is on."""
    paths, out = 'pb_lp_adopted' in company._fields and company.pb_lp_adopted, set()
    for which, changed in (
            (LONG, {'days': 366, 'lp_extra_hr': paths and company.pb_lp_long_on}),
            (PAID, {'overlaps_payroll_cutoff': True,
                    'lp_extra_payroll': paths and company.pb_lp_payrun_on})):
        changed = {k: dict(facts.get(k) or {}, value=v) for k, v in changed.items()
                   if v and k in asked}
        if not changed:
            continue
        try:
            got = walk(dict(facts, **changed))
        except (AccessError, MissingError, UserError):
            continue
        if got is not None and got != ordinary:
            out.add(which)
    return out


def _walk(env, Engine, leave, employee, d, ctx, company, today):
    """The steps, one by one, as `_build_steps` fills them and `_acting` opens them."""
    who, safe, facts = [s['who'] for s in d['steps']], d['safeguards'], ctx['facts']
    if any(w.get('mode') == 'country' for w in who):
        facts.update(
            approval_work_country={'value': getattr(employee, 'payroll_country', False) or ''},
            approval_country_employee={'value': employee.id})
    if any(step_grouping_ref(w) for w in who):
        facts.update(Engine._grouping_unit_facts(d, employee, today))
    rules = safe.get('approval_rules')
    ctx = dict(ctx, approval_rules=rules)
    out, before, decided = [], [], []
    for step in d['steps']:
        if step['kind'] == 'notify':
            continue
        if step['kind'] == 'fast':
            return AT_ONCE
        if not Engine._step_included(d, step, ctx, record=leave)[0]:
            continue
        people, issue = Engine._resolve_step_people(step, ctx, company, today, record=leave)
        if rules and not (issue and issue['level'] == 'block'):
            people, _out, issue = Engine._eligible_people(safe, ctx, step, people, before)
        if issue and issue['level'] == 'block':
            return None
        if not rules:
            people, notes = Engine._conflict_swap(people, ctx, safe)
            if any(note['code'] == 'conflict_no_backup' for note in notes):
                return None
            if safe.get('repeated') == 'different':
                people = Engine._repeated_issue(step, people, before)[0]
        if not people or not all(person['active'] for person in people):
            return None
        joint = step['kind'] == 'joint'
        holders, acting = _acting(env, Engine, safe, ctx, company, joint, people, decided)
        if not acting:
            return None
        ids = tuple(sorted(set(acting)))
        users = env['res.users'].browse(ids)
        if len(users._filtered_access('read')) != len(ids):
            return None
        if not rules or len(people) == 1 or joint:
            before += [person['user_id'] for person in people]
            decided += holders + acting
        turn = (joint, ids)
        if turn not in out[-1:]:            # the same person twice in a row is one name
            out.append(turn)
    return tuple(out)


def _acting(env, Engine, safe, ctx, company, joint, people, decided):
    """(who holds the places of a step, who is asked today), as `_activate_next` settles
    it when the step opens. ``decided``: who approved the steps before it. Two empty
    lists when nobody could decide, or somebody asked would be refused."""
    rules, holders = safe.get('approval_rules'), [person['user_id'] for person in people]

    def stop(uid, covering=False):
        return S.evaluate(safe, ctx, uid, decided, covering)['stop']
    if rules:
        for i, person in enumerate(people):
            if stop(holders[i]):
                backup = env['res.users'].browse(person.get('backup_user_id') or ())
                fits = backup and backup.id not in holders and backup.has_access('read') \
                    and backup.active and not stop(backup.id)
                holders[i] = backup.id if fits else None
        if joint and None in holders:
            return [], []
        holders = [uid for uid in holders if uid]
    acting = list(holders)
    for i, uid in enumerate(holders):
        cover = env['biz.approval.delegation'].covering(env['res.users'].browse(uid), company)
        if not cover or cover.id == uid:
            continue
        if rules:
            if cover.id in acting or stop(cover.id, True) or stop(uid, True):
                continue                    # a stand-in who may not decide is not used
        elif safe.get('independent') and Engine._conflict_kind(cover.id, ctx):
            return [], []                   # asked, and then refused: nothing to say
        acting[i] = cover.id
    return holders, acting
