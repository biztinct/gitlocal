# -*- coding: utf-8 -*-
"""THE PEOPLE PACK — why is this employee, or this contract, the way it is?

Subjects: `hr.employee` and `hr.contract`. Plain read access opens neither: the
rule of the screen itself is asked first (E2).

WHAT IS SAID, AND WHAT NEVER IS
  * An everyday detail missing on the person's own record is NAMED (D11, `info`),
    never with a word on how or where to change it. A role or a change that could
    not be carried out is `setup`: one soft sentence, the rest for support.
  * No amount of money, account number, identity number, address, health detail,
    leaving reason or typed reason is ever read into a verdict, a fact, a card or
    a dot (E3). Why a change failed goes into the `reason` of a `setup` verdict
    alone, which only the support note holds, and only when it has no digit in it.

A MISSING THING IS ONLY CALLED MISSING WHEN THE ASKER WOULD HAVE SEEN IT (E5)
  * contracts: a team manager's role shows them only some, and an HR officer may
    see none. `_would_see` puts a contract that does not exist through the
    asker's own access rules; without a yes, "no contract" is never said;
  * a contract with another company: the employee record's own count of contracts
    does not depend on who asks (`_counts`). When it differs from what the asker
    sees, something is hidden and nothing is said (`_left_out`);
  * a change that did not go through: only when the asker would also have seen a
    LATER change of that kind (`_sees_changes`);
  * the bank account, the login, the manager and the pay scheme are read from the
    record or from a product helper whose answer does not depend on who asks.
"""
import re

from odoo import fields
from odoo.addons.pb_contracts.models.pb_contracts import STATE_LABEL
from odoo.exceptions import AccessError, MissingError
from odoo.fields import Domain
from odoo.tools import date_utils, format_date
from odoo.tools.translate import LazyTranslate

from .checks_approvals import REQUEST, _dead
from .registry import (
    desk_check, desk_spot, desk_subject, fact, info, open_subject, setup,
)

_lt = LazyTranslate(__name__)

EMPLOYEE = 'hr.employee'
CONTRACT = 'hr.contract'
#: "Ends soon" is this many days or fewer.
ENDING_SOON = 30
#: E4 — who may be told that a change is on its way.
CHANGE_ROLES = ('hr.group_hr_manager', 'hr_contract.group_hr_contract_manager',
                'pb_pay.group_pay_manager', 'om_hr_payroll.group_hr_payroll_manager')

JOB, PAY, PROPOSAL = 'pb.job.change', 'pb.pay.change', 'pb.contract.proposal'
#: model -> (what it is called, the states in which somebody still has to decide)
CHANGES = {
    JOB: (_lt("Job change"), ('pending',)),
    PAY: (_lt("Pay change"), ('proposed', 'hr_review', 'finance')),
    'pb.bank.change.request': (_lt("Bank account change"), ('hr_review', 'finance_review')),
    'pb.profile.change.request': (_lt("Personal details change"), ('hr_review',)),
    'pb.contract.extension': (_lt("Contract extension"), ('pending',)),
    PROPOSAL: (_lt("Contract change"), ('pending',)),
}
#: model -> the state of a change that is approved and starts by itself on its first
#: day. Not a pay change: somebody applies it by hand, and one that was taken back is
#: "approved" again.
SCHEDULED = {JOB: 'scheduled'}
#: Where each kind keeps the record it is about: (for an employee, for a contract)
ABOUT = {
    JOB: ('employee_id', 'contract_id'),
    PAY: ('employee_id', 'contract_id'),
    'pb.bank.change.request': ('employee_id', None),
    'pb.profile.change.request': ('employee_id', None),
    'pb.contract.extension': ('employee_id', 'contract_id'),
    PROPOSAL: (None, 'target_id'),
}
#: How the approval behind an open change stands -> what that means for the change.
#: An approval that said yes while the change is still open could not be carried
#: out. No approval at all: the change waits on its own steps.
STANDING = {'pending': 'waiting', 'blocked': 'waiting', 'approved': 'failed', False: 'waiting'}
#: The employee types whose contracts the product's own count includes
#: (`hr.contract.history`). For anybody else that count says nothing.
COUNTED = ('employee', 'student', 'trainee', False)
#: The context key with which the "Paid by" chip asks for the MAIN pay scheme
#: (`pb_scheme_map.MAIN_QUESTION`; that module is optional, so it is not imported).
MAIN_SCHEME = {'pb_scheme_main_question': True}

MONTH = {'vi': "'tháng' M 'năm' y"}
MONTH_ELSE = 'MMMM y'


# ================================================================= the gates
def _employee_gate(env, record, ctx):
    if not env['pb.people']._vault_is_hr() or not record.has_access('read'):
        return False
    ctx.person(record.name)         # before any question can reach the AI (S6)
    return True


def _contract_gate(env, record, ctx):
    if not env['pb.contracts']._cd_may_read() or not record.has_access('read'):
        return False
    if record.employee_id.has_access('read'):
        ctx.person(record.employee_id.name)
    return True


def _person_of(ctx):
    """The employee a contract belongs to, as this person may read them."""
    employee = ctx.record.employee_id
    if employee and not employee.has_access('read'):
        raise AccessError('')
    return employee


def _employee_title(env, record, ctx):
    return record.name or ''


def _employee_facts_line(env, record, ctx):
    job, team = record.job_id, record.department_id
    return ' · '.join(x for x in (
        (job.name if job and job.has_access('read') else '') or record.job_title or '',
        (team.name if team and team.has_access('read') else '') or '') if x)


def _contract_title(env, record, ctx):
    try:
        employee = _person_of(ctx)
    except AccessError:
        employee = None
    return (employee and employee.name) or env._("Contract")


def _status(env, contract):
    """The word the contract screens show: the field's own word for a draft is "New"."""
    word = STATE_LABEL.get(contract.state)
    return env._(word) if word else ''


def _dates(env, ctx, contract):
    if contract.date_end:
        return env._("%(start)s to %(end)s", start=ctx.day(contract.date_start),
                     end=ctx.day(contract.date_end))
    return env._("From %s", ctx.day(contract.date_start)) if contract.date_start else ''


# `guess=False`: a person or a contract is a wide subject. The one problem there
# is does not answer whatever somebody typed.
desk_subject(EMPLOYEE, gate=_employee_gate, title=_employee_title,
             facts_line=_employee_facts_line, guess=False,
             private=lambda env, record: bool(_oneself(env, record)))
desk_subject(CONTRACT, gate=_contract_gate, title=_contract_title, guess=False,
             private=lambda env, record: bool(_oneself(env, record.employee_id)),
             facts_line=lambda env, record, ctx: ' · '.join(
                 x for x in (_status(env, record), _dates(env, ctx, record)) if x))


# =============================================================== small reads
def _today(env):
    return fields.Date.context_today(env[EMPLOYEE])


def _month(env):
    """(first day, last day) of the month it is for the person who asks."""
    return date_utils.get_month(_today(env))


def _month_name(env, day):
    return format_date(env, day, date_format=MONTH.get((env.lang or 'en')[:2], MONTH_ELSE))


def _would_read(env, model, known, rows):
    """E5 — for each set of values: would this person see such a record, were there
    one? A record nobody ever wrote goes through the asker's own access rules. Only
    the fields in ``known`` count: a condition on any other field could hide a
    record in a way this cannot show, so it is read as a "no"."""
    no = [False] * len(rows)
    if not rows or not env[model].has_access('read'):
        return no
    rules = Domain(env['ir.rule']._compute_domain(model, 'read'))
    if '!' in list(rules):              # under a "not", that "no" would be a yes
        return no
    rules = rules.map_conditions(
        lambda rule: rule if rule.field_expr.split('.')[0] in known else Domain.FALSE)
    blanks = [env[model].new(values) for values in rows]
    try:
        seen = env[model].concat(*blanks).filtered_domain(rules)
    except AccessError:
        return no
    return [blank in seen for blank in blanks]


def _would_see(env, employees):
    """The employees of whom this person would see EVERY contract with their company."""
    seen = _would_read(env, CONTRACT, ('employee_id', 'company_id'), [
        {'employee_id': e.id, 'company_id': e.company_id.id} for e in employees])
    return employees.browse([e.id for e, yes in zip(employees, seen) if yes])


def _runs(contract, start, end):
    """Would a pay run for these dates take this contract? The rule of the pay
    run itself: running, or closed with an end date, and the dates meet."""
    return bool(
        contract.active and contract.date_start and contract.date_start <= end
        and (contract.state == 'open' or (contract.state == 'close' and contract.date_end))
        and (not contract.date_end or contract.date_end >= start))


def _contracts(env, employees):
    """{employee id: every contract this person may read, with any company},
    archived ones too, so that an archived contract is never called "none"."""
    out = {e.id: env[CONTRACT] for e in employees}
    for row in env[CONTRACT].with_context(active_test=False).search(
            [('employee_id', 'in', employees.ids)], order='date_start desc, id desc'):
        out[row.employee_id.id] += row
    return out


def _hosted(env, employees, start, end):
    """The employees a pay run takes for days worked here from another company,
    with no contract of their own. The pay run's own list: it is the same for
    everybody who asks, and one read for each company."""
    PayRun = env.get('pb.payrun.wizard')
    if PayRun is None or not hasattr(PayRun, '_segment_hosts'):
        return set()
    return {i for company in employees.company_id
            for i in PayRun.with_company(company)._segment_hosts(0, start, end)}


def _counts(env, employees):
    """{employee id: how many contracts they have, with any company}, archived ones
    left out: the number the employee form shows everybody (`contracts_count`), taken
    from the same place, for a whole list at once. Somebody the product does not
    count is not in it."""
    History = env['hr.contract.history']

    def forget():
        employees.invalidate_recordset(['contract_ids'])
        History.invalidate_model(['contract_ids', 'contract_count'])
    # The list of somebody's contracts is kept in memory once for everybody. What the
    # asker read before holds only what they see; what is read here holds everything.
    forget()
    counted = employees.filtered(lambda e: e.employee_type in COUNTED)
    try:
        return {row.id: row.contract_count for row in History.browse(counted.ids)}
    except MissingError:
        return {}
    finally:
        forget()


def _left_out(env, employees):
    """{employee id: their contracts with their company} for the people of whom it
    is certain that no contract runs this month. Not in it, so never spoken of:
    somebody whose contracts this person might not all see, whose contract runs with
    another company, or whom the pay run takes for days worked here."""
    employees = _would_see(env, employees.filtered(lambda e: e.active and e.company_id))
    if not employees:
        return {}
    start, end = _month(env)
    out, hosted, contracts = {}, _hosted(env, employees, start, end), _contracts(env, employees)
    counts = _counts(env, employees)
    for employee in employees:
        rows = contracts[employee.id]
        if employee.id in hosted or any(_runs(c, start, end) for c in rows) \
                or counts.get(employee.id) != len(rows.filtered('active')):
            continue
        out[employee.id] = rows.filtered(lambda c, e=employee: c.company_id == e.company_id)
    return out


def _is_ready(contract):
    """A draft somebody marked ready: it starts by itself on its first day."""
    return contract.state == 'draft' and contract.kanban_state == 'done'


def _clash(one, other):
    """Do two contracts cover the same days? The rule contracts are saved under
    (`hr.contract._check_current_contract`), end dates as that rule reads them."""
    if one == other or one.employee_id != other.employee_id \
            or one.company_id != other.company_id \
            or not (other.state in ('open', 'close') or _is_ready(other)):
        return False
    if not one.date_end:
        return not other.date_end or other.date_end >= one.date_start
    return other.date_start <= one.date_end and (
        not other.date_end or other.date_end > one.date_start)


def _clashes(env, drafts):
    """{draft contract id: a contract it would clash with once started}."""
    drafts = drafts.filtered(lambda c: c.state == 'draft' and c.employee_id and c.date_start)
    if not drafts:
        return {}
    others = env[CONTRACT].search([
        ('employee_id', 'in', drafts.employee_id.ids),
        ('state', 'in', ('draft', 'open', 'close'))], order='date_start desc, id desc')
    out = {}
    for draft in drafts:
        for other in others:
            if _clash(draft, other):
                out[draft.id] = other
                break
    return out


def _no_scheme(env, employee):
    """True when pay schemes are used here and none covers this person. The map
    works its answer out for everybody alike, so "none" is never a matter of what
    the asker may open; somebody it does not know at all gives no answer."""
    Map, Config = env.get('pb.scheme.map'), env.get('hr.formula.config')
    if Map is None or Config is None or not employee.active:
        return False
    cycle = env[EMPLOYEE]._pb_main_cycle(employee.company_id.id)
    if cycle == 'any' and not (Config.has_access('read') and Config.search_count(
            [('company_id', 'in', (False, employee.company_id.id)), ('state', '=', 'active')],
            limit=1)):
        return False
    answer = Map.with_context(**MAIN_SCHEME).resolve_many([employee.id], cycle).get(employee.id)
    return answer is not None and not answer.get('config_id')


# =================================================================== changes
def _oneself(env, employees):
    """Those of these employee records that are the asker: their login, or the same
    person under another employment. All of them when the asker's own records cannot
    be read for certain, so that nothing is said."""
    if not all(_would_read(env, EMPLOYEE, ('user_id',), [{'user_id': env.uid}])):
        return employees
    mine = env[EMPLOYEE].with_context(active_test=False).search([('user_id', '=', env.uid)])
    known = 'pb_person_id' in mine._fields
    persons = set(mine.pb_person_id.ids) if known else set()
    return employees.filtered(lambda e: e.user_id.id == env.uid or (
        known and e.pb_person_id.id in persons))


def _may_know(env, employees):
    """E4 — the employees whose changes this person may hear about: they hold one of
    the roles, and it is never about oneself."""
    if not employees or not any(env.user.has_group(role) for role in CHANGE_ROLES):
        return employees.browse()
    return employees - _oneself(env, employees)


def _change_rows(env, model, domain, **kw):
    if model not in env or not env[model].has_access('read'):
        return []
    return env[model].search(domain, order='id desc', **kw)


def _about(model, records):
    """(field, domain) for the changes of a kind about these records, or None."""
    field = ABOUT[model][records._name == CONTRACT]
    if not field:
        return None
    domain = [(field, 'in', records.ids)]
    return field, domain + [('target_model', '=', CONTRACT)] if model == PROPOSAL else domain


def _has_note(row):
    return bool('block_note' in row._fields and row.block_note)


def _standing(row):
    """'waiting', 'failed', or '' when it cannot be told, for a change that is still
    open. A change that could not be carried out stays open and mostly carries no
    note: the approval behind it is the one that says so. `approval_state` is the
    change's own field, so whoever may read the change may read it."""
    if _has_note(row):
        return 'failed'
    return STANDING.get(row.approval_state if 'approval_state' in row._fields else False, '')


def _waiting_changes(env, record, models=tuple(CHANGES)):
    """[(model, change)] still waiting for a decision."""
    out = []
    for model in models:
        about = _about(model, record)
        if about:
            out += [(model, row) for row in _change_rows(
                env, model, about[1] + [('state', 'in', CHANGES[model][1])], limit=10)
                if _standing(row) == 'waiting']
    return out


def _change_day(ctx, model, row):
    env = ctx.env
    if model in SCHEDULED and row.effective_date:
        return fact(env._("Starts on"), ctx.day(row.effective_date))
    return fact(env._("Made on"), ctx.when(row.create_date))


def _waiting_for(env, ctx, row):
    """Who it waits for, only when the approvals screen shows this person the
    request (E4, S2). Any other answer leaves the name out."""
    request = row.approval_request_id if 'approval_request_id' in row._fields else None
    if not request:
        return ''
    state, theirs = open_subject(env, ctx.caller_uid, REQUEST, request.id)
    if state != 'ok' or theirs.payload.get('state') != 'pending' or _dead(theirs) is not None:
        return ''
    for name in theirs.people:
        ctx.person(name)
    return ctx.person(theirs.payload.get('waiting_for'))


def _check_waiting(env, ctx, employee, record):
    if not _may_know(env, employee):
        return None
    rows = _waiting_changes(env, record)
    if not rows:
        return None
    facts = []
    for model, row in rows[:3]:
        facts += [fact(env._("Change"), env._(CHANGES[model][0])), _change_day(ctx, model, row)]
        who = _waiting_for(env, ctx, row)
        if who:
            facts.append(fact(env._("Waiting for"), who))
    return {'facts': facts, 'verdict': info(
        'change_waiting', env._("Is a change waiting for approval?"),
        env._("Yes. A change is waiting for approval. It does not count until it is "
              "approved."))}


def _sees_changes(env, model, records):
    """E5 — the records of which this person would see every change of this kind,
    whoever prepared it and whoever was asked."""
    contract, rows = records._name == CONTRACT, []
    for record in records:
        employee = record.employee_id if contract else record
        for company in record.company_id | employee.company_id:
            values = {'company_id': company.id, 'employee_id': employee.id}
            if contract:
                values['contract_id'] = record.id
            rows.append((record.id, {
                k: v for k, v in values.items() if k in env[model]._fields}))
    seen = _would_read(env, model, ('company_id', 'employee_id', 'contract_id'),
                       [values for _id, values in rows])
    hidden = {i for (i, _values), yes in zip(rows, seen) if not yes}
    return records.filtered(lambda r: r.company_id and r.id not in hidden)


def _refused_ids(env, model, ids):
    """The changes among these whose approval said yes and could not be carried out,
    as far as this person may read approvals. One read for the whole list."""
    if not env[REQUEST].has_access('read'):
        return set()
    return set(env[REQUEST].search([
        ('res_model', '=', model), ('res_id', 'in', ids), ('state', '=', 'approved'),
        ('block_reason', '!=', False)]).mapped('res_id'))


def _failed_changes(env, records, dots=False):
    """{employee or contract id: (model, change)} where the LATEST change of its
    kind could not be carried out. An older one that failed is history.

    ``dots``: a whole list, so the approvals are read at once and as the asker. A dot
    is then left out for somebody who may not open the approval; the answer on the
    record itself still tells them."""
    out = {}
    for model, (_word, still_open) in CHANGES.items():
        if model not in env or not _about(model, records):
            continue
        sure = _sees_changes(env, model, records)
        if not sure:
            continue
        field, domain = _about(model, sure)
        latest = {}
        for row in _change_rows(env, model, domain + [('state', '!=', 'draft')]):
            latest.setdefault(row[field] if field == 'target_id' else row[field].id, row)
        noted = {i: row for i, row in latest.items() if _has_note(row)
                 and row.state in still_open + ('scheduled', 'returned')}
        silent = {i: row for i, row in latest.items()
                  if i not in noted and row.state in still_open}
        if dots and silent:
            refused = _refused_ids(env, model, [row.id for row in silent.values()])
            silent = {i: row for i, row in silent.items() if row.id in refused}
        noted.update({i: row for i, row in silent.items() if _standing(row) == 'failed'})
        for i, row in noted.items():
            out.setdefault(i, (model, row))
    return out


def _why_failed(env, row):
    """For the support note alone. Any number in it may be somebody's pay or a bank
    account, in whatever way it is written, so then the whole reason stays out (E3)."""
    why = row.block_note if _has_note(row) else ''
    if not why and 'approval_request_id' in row._fields:
        request = row.approval_request_id
        why = request.block_reason if request and request.has_access('read') else ''
    if re.search(r'\d', why or ''):
        return env._("The reason has a number in it, so it is left out here. Read it on the "
                     "request %s.", row.name or '')
    return why or env._("The approval holds the reason.")


def _after_failed(env, row):
    """What support does about it. A change that waits for its first day is tried
    again by itself; an approved one is tried again from its approval."""
    if row.state == 'scheduled':
        return [env._("Put right what the reason says."),
                env._("Nobody has to send the change in again: it is tried again by itself. "
                      "If it fails on three days, it is sent back and has to be prepared again.")]
    if row.state == 'returned':
        return [env._("Open the change and put right what the reason says."),
                env._("Then send it in again.")]
    return [env._("Open the approval and put right what the reason says."),
            env._("Then try it again from the approval. If something else was changed in the "
                  "meantime, cancel this change and prepare a new one.")]


def _check_failed(env, ctx, employee, record):
    if not _may_know(env, employee):
        return None
    model, row = _failed_changes(env, record).get(record.id, (None, None))
    if not row:
        return None
    kind = env._(CHANGES[model][0])
    contract = record._name == CONTRACT
    return {'facts': [
        fact(env._("Change"), kind),
        fact(env._("Reference"), row.name, ai=False),
        _change_day(ctx, model, row),
    ], 'verdict': setup(
        'change_failed',
        env._("Why was the change not made?"),
        env._("A change to this contract could not be made yet.") if contract
        else env._("A change for this person could not be made yet."),
        env._("%(kind)s %(ref)s could not be carried out: %(note)s",
              kind=kind, ref=row.name or '', note=_why_failed(env, row)),
        _after_failed(env, row),
        [env._("Job changes: %s", row.name or '') if model == JOB
         else env._("Approvals: %s", row.name or '')],
        problem=True,
        ai_reason=env._("An approved change could not be carried out."))}


# ================================================================== employee
@desk_check(EMPLOYEE, 'archived', _lt("Read this person's record"))
def check_left(env, record, ctx):
    if record.active:
        return None
    facts = [fact(env._("Status"), env._("Archived"))]
    if 'departure_date' in record._fields and record.departure_date:
        facts.append(fact(env._("Last day"), ctx.day(record.departure_date)))
    return {'facts': facts, 'verdict': info(
        'left', env._("Why is this person not in the list?"),
        env._("This person's record is archived. The normal lists only show people whose "
              "record is active."))}


@desk_check(EMPLOYEE, 'contract', _lt("Looked for a contract this month"))
def check_pay_run(env, record, ctx):
    rows = _left_out(env, record).get(record.id)
    if rows is None:
        return None
    # Every sentence names the company: another one is another matter.
    (start, end), company = _month(env), record.company_id.name
    month = _month_name(env, start)
    question = env._("Why is this person missing from this month's pay run?")
    facts = [fact(env._("Month"), month)]
    if not rows:
        return {'facts': facts, 'verdict': info(
            'no_contract', question,
            env._("This person has no contract with %(company)s. A pay run needs a contract "
                  "that runs in %(month)s.", company=company, month=month),
            problem=True,
            ai_reason=env._("This person has no contract."))}
    today = _today(env)
    live = rows.filtered('active')
    later = live.filtered(lambda c: c.date_start and (
        (c.state == 'open' and c.date_start > end)
        or (_is_ready(c) and c.date_start > today))).sorted('date_start')[:1]
    ended = live.filtered(lambda c: c.state in ('open', 'close') and c.date_end
                          and c.date_end < start).sorted('date_end', reverse=True)[:1]
    # An old draft that was never used does not explain a later contract's end.
    draft = live.filtered(lambda c: c.state == 'draft' and (
        not ended or not c.date_start or c.date_start > ended.date_start))[:1]
    if later:
        code, about = 'starts_later', later
        reason = env._("This person's contract with %(company)s has not started yet. It starts "
                       "on %(day)s.", company=company, day=ctx.day(later.date_start))
    elif draft:
        code, about = 'not_running', draft
        reason = env._("This person's contract with %(company)s is still a draft. It is not "
                       "running, so a pay run for %(month)s leaves them out.",
                       company=company, month=month)
    elif ended:
        code, about = 'ended', ended
        reason = env._("This person's last contract with %(company)s ended on %(day)s. No "
                       "contract runs in %(month)s.", company=company,
                       day=ctx.day(ended.date_end), month=month)
    else:
        code, about = 'not_running', (live or rows)[:1]
        reason = env._("This person's contract with %(company)s is not running, so a pay run "
                       "for %(month)s leaves them out.", company=company, month=month)
    facts.append(fact(env._("Contract"),
                      _status(env, about) if about.active else env._("Archived")))
    if about.date_start:
        facts.append(fact(env._("Contract starts"), ctx.day(about.date_start)))
    if about.date_end:
        facts.append(fact(env._("Contract ends"), ctx.day(about.date_end)))
    return {'facts': facts, 'verdict': info(code, question, reason, problem=True)}


@desk_check(EMPLOYEE, 'change_failed', _lt("Looked for a change that did not go through"))
def check_employee_failed(env, record, ctx):
    return _check_failed(env, ctx, record, record)


@desk_check(EMPLOYEE, 'scheme', _lt("Looked for a pay scheme"))
def check_scheme(env, record, ctx):
    if not _no_scheme(env, record):
        return None
    return {'facts': [], 'verdict': info(
        'no_scheme', env._("Which pay scheme does this person have?"),
        env._("No pay scheme covers this person. A pay scheme says how somebody's pay is "
              "worked out."), problem=True)}


@desk_check(EMPLOYEE, 'bank', _lt("Looked for a bank account"))
def check_bank(env, record, ctx):
    # `pb_bank_on_record` answers yes or no for both places an approved account
    # is kept, whoever asks. No number is read here.
    if not record.active or 'pb_bank_on_record' not in record._fields \
            or record.pb_bank_on_record:
        return None
    # Older boxes and the country boxes hold an account that nobody approved yet
    # or that nothing pays from. That is not "nothing saved", so nothing is said.
    if any(record[name] for name, field in record._fields.items()
           if name.endswith('account_number') and field.type == 'char'):
        return None
    question = env._("Why can this person not be paid by bank?")
    if _may_know(env, record):
        waiting = _waiting_changes(env, record, ('pb.bank.change.request',))
        if waiting:
            return {'facts': [_change_day(ctx, *waiting[0])], 'verdict': info(
                'no_bank', question,
                env._("This person has no approved bank account yet. A bank account is waiting "
                      "for approval."), problem=True)}
    return {'facts': [], 'verdict': info(
        'no_bank', question, env._("This person has no bank account saved."), problem=True)}


@desk_check(EMPLOYEE, 'login', _lt("Checked the login"))
def check_login(env, record, ctx):
    if not record.active:
        return None
    question = env._("Why can this person not sign in?")
    login = record.user_id
    if not login:
        return {'facts': [], 'verdict': info(
            'no_login', question, env._("No login is linked to this person."), problem=True)}
    if login.id == env.uid or not login.has_access('read') or login.active:
        return None
    return {'facts': [], 'verdict': info(
        'login_off', question, env._("The login of this person is switched off."),
        problem=True)}


@desk_check(EMPLOYEE, 'manager', _lt("Looked for a manager"))
def check_manager(env, record, ctx):
    if not record.active or record.parent_id:
        return None
    facts, approver = [], record.leave_manager_id if 'leave_manager_id' in record._fields else None
    if approver and approver.has_access('read'):
        facts.append(fact(env._("Approves time off"), ctx.person(approver.name)))
    return {'facts': facts, 'verdict': info(
        'no_manager', env._("Who approves for this person?"),
        env._("This person has no manager saved."), problem=True)}


@desk_check(EMPLOYEE, 'change_waiting', _lt("Looked for a change that is waiting"))
def check_employee_waiting(env, record, ctx):
    return _check_waiting(env, ctx, record, record)


@desk_check(EMPLOYEE, 'change_scheduled', _lt("Looked for a change that starts later"))
def check_employee_scheduled(env, record, ctx):
    if not _may_know(env, record):
        return None
    today, rows = _today(env), []
    for model, state in SCHEDULED.items():
        for row in _change_rows(env, model, [
                ('employee_id', '=', record.id), ('state', '=', state),
                ('effective_date', '>', today)], limit=3):
            if not _has_note(row):
                rows.append((row.effective_date, model))
    if not rows:
        return None
    day, model = min(rows)
    kind = env._(CHANGES[model][0])
    return {'facts': [fact(env._("Change"), kind), fact(env._("Starts on"), ctx.day(day))],
            'verdict': info(
                'change_scheduled', env._("When does the approved change start?"),
                env._("A change is approved. It starts on %s.", ctx.day(day)))}


# ================================================================== contract
@desk_check(CONTRACT, 'overlap', _lt("Looked for another contract on the same dates"))
def check_overlap(env, record, ctx):
    other = _clashes(env, record).get(record.id)
    if not other:
        return None
    return {'facts': [
        fact(env._("The other contract"), _status(env, other)),
        fact(env._("Its first day"), ctx.day(other.date_start)),
        fact(env._("Its last day"),
             ctx.day(other.date_end) if other.date_end else env._("No end date")),
    ], 'verdict': info(
        'overlap', env._("Why can this contract not start?"),
        env._("This person has another contract for the same dates. Two contracts cannot run "
              "at the same time."), problem=True)}


@desk_check(CONTRACT, 'change_failed', _lt("Looked for a change that did not go through"))
def check_contract_failed(env, record, ctx):
    return _check_failed(env, ctx, _person_of(ctx), record)


@desk_check(CONTRACT, 'missing', _lt("Checked that the contract is complete"))
def check_missing(env, record, ctx):
    if record.state not in ('draft', 'open'):
        return None
    missing = []
    if not record.resource_calendar_id:
        missing.append(env._("working hours"))
    # The pay category box is on no contract form. The category people see and
    # fill in is this one.
    if 'type_id' in record._fields and not record.type_id:
        missing.append(env._("employee category"))
    if env['pb.contracts']._cd_unmask_wage() and not record.wage:
        missing.append(env._("pay amount"))
    if 'struct_id' in record._fields and not record.struct_id:
        employee = _person_of(ctx)
        if employee and _no_scheme(env, employee):
            missing.append(env._("pay scheme"))
    if not missing:
        return None
    return {'facts': [], 'verdict': info(
        'missing_details', env._("What is missing on this contract?"),
        env._("Missing on this contract: %s.", ', '.join(missing)), problem=True)}


@desk_check(CONTRACT, 'state', _lt("Read this contract"))
def check_contract_state(env, record, ctx):
    today = _today(env)
    facts = [fact(env._("Status"), _status(env, record)),
             fact(env._("Contract starts"), ctx.day(record.date_start))]
    if record.date_end:
        facts.append(fact(env._("Contract ends"), ctx.day(record.date_end)))
    question = env._("Why is this contract not running?")
    later = record.date_start and record.date_start > today
    if later and (record.state == 'open' or _is_ready(record)):
        got = ('starts_later', env._("This contract has not started yet. It starts on %s.",
                                     ctx.day(record.date_start)))
    elif record.state == 'draft':
        got = ('draft', env._("This contract is still a draft. It has not been started."))
    elif record.state == 'cancel':
        got = ('cancelled', env._("This contract was cancelled."))
    elif record.state == 'close':
        got = ('ended', env._("This contract ended on %s.", ctx.day(record.date_end))
               if record.date_end and record.date_end <= today
               else env._("This contract is closed."))
    elif record.date_end and record.date_end < today:
        got = ('ended', env._("This contract ended on %s.", ctx.day(record.date_end)))
    else:
        return {'facts': facts}
    return {'facts': facts, 'verdict': info(got[0], question, got[1])}


@desk_check(CONTRACT, 'ending', _lt("Checked the end date"))
def check_ending(env, record, ctx):
    if record.state != 'open' or not record.date_end:
        return None
    days = (record.date_end - _today(env)).days
    if not 0 <= days <= ENDING_SOON:
        return None
    return {'facts': [fact(env._("Contract ends"), ctx.day(record.date_end)),
                      fact(env._("Days left"), days)],
            'verdict': info('ending_soon', env._("When does this contract end?"),
                            env._("This contract ends soon, on %s.", ctx.day(record.date_end)))}


@desk_check(CONTRACT, 'change_waiting', _lt("Looked for a change that is waiting"))
def check_contract_waiting(env, record, ctx):
    return _check_waiting(env, ctx, _person_of(ctx), record)


@desk_check(CONTRACT, 'cannot_edit', _lt("Checked what you are allowed to do"))
def check_cannot_edit(env, record, ctx):
    if env['pb.contracts']._cd_may_write():
        return None
    return {'facts': [], 'verdict': setup(
        'cannot_edit', env._("Why can I not change this contract?"),
        env._("You can read this contract, but you cannot change it."),
        env._("The person who asked does not hold the role that may change contracts."),
        [env._("If they should change contracts, give them the contract manager role.")],
        [env._("The role of the person who asked")])}


# ====================================================================== dots
def _open_to(env, model, ids, enabled):
    """The records of a list this person may ask about, where the Desk is on."""
    rows = env[model].browse(ids).exists()._filtered_access('read')
    return rows.filtered(lambda r: enabled(r.company_id.id))


def _failed_notes(env, records, person):
    """A dot for a failed change, under the same two rules as the answer (E4)."""
    known = _may_know(env, records.mapped(person))
    records = records.filtered(lambda r: person(r) in known)
    return {i: env._("A change could not be made.") for i in
            (_failed_changes(env, records, dots=True) if records else ())}


@desk_spot(EMPLOYEE)
def spot_employees(env, ids, caller_uid, enabled):
    if not env['pb.people']._vault_is_hr():
        return {}
    people = _open_to(env, EMPLOYEE, ids, enabled)
    notes = _failed_notes(env, people, lambda e: e)
    out = _left_out(env, people)
    notes.update({e.id: env._("No contract with %s runs this month.", e.company_id.name)
                  for e in people if e.id in out})
    return notes


@desk_spot(CONTRACT)
def spot_contracts(env, ids, caller_uid, enabled):
    if not env['pb.contracts']._cd_may_read():
        return {}
    rows = _open_to(env, CONTRACT, ids, enabled)
    readable = rows.employee_id._filtered_access('read')
    notes = _failed_notes(env, rows.filtered(lambda c: c.employee_id in readable),
                          lambda c: c.employee_id)
    notes.update(dict.fromkeys(_clashes(env, rows), env._(
        "Another contract covers the same dates.")))
    return notes
