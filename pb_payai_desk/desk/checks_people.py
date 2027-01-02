# -*- coding: utf-8 -*-
"""THE PEOPLE PACK — why is this employee, or this contract, the way it is?

Subjects: `hr.employee` and `hr.contract`. Plain read access opens neither: the
rule of the screen itself is asked first (E2).

PROBLEMS, AND EVERYDAY ANSWERS (P8)
  A problem comes first. When a check finds nothing wrong it says what is so: the
  pay run, who approves time off, the manager, the login. These answers never add
  a dot, and their facts and names never go to the AI (`ai_reason`, `ai=False`).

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
    record or from a product helper whose answer does not depend on who asks;
  * a payslip: "none yet" only for somebody who would see every payslip of this
    person (`_payslip_facts`);
  * who approves time off: only when the approval engine finds everybody, and the
    asker may read each name (`leave_route`).
"""
import re
from collections import Counter
from functools import reduce

from dateutil.relativedelta import relativedelta

from odoo import fields
from odoo.addons.pb_contracts.models.pb_contracts import STATE_LABEL
from odoo.exceptions import AccessError, MissingError
from odoo.fields import Domain
from odoo.tools import date_utils, format_date
from odoo.tools.translate import LazyTranslate

from . import leave_route
from .checks_approvals import REQUEST, _dead
from .registry import (
    desk_check, desk_spot, desk_subject, fact, info, open_subject, setup,
)

_lt = LazyTranslate(__name__)

EMPLOYEE = 'hr.employee'
CONTRACT = 'hr.contract'
PAYSLIP = 'hr.payslip'
#: The most names one step of a path is told with, and the most ways that are listed.
NAMES = 4
#: Where kinds of time off differ: one label for each way, naming no kind.
WAYS = (_lt("One way"), _lt("Another way"), _lt("A third way"), _lt("A fourth way"))
#: A payslip's status in the Desk's own words: not every site has the field's own ones in
#: Vietnamese. Any other status keeps the field's.
SLIP_STATUS = {'draft': _lt("Draft"), 'verify': _lt("Waiting"), 'done': _lt("Done")}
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
desk_subject(EMPLOYEE, gate=_employee_gate, title=_employee_title, questions=5,
             facts_line=_employee_facts_line, guess=False,
             private=lambda env, record: bool(_oneself(env, record)))
desk_subject(CONTRACT, gate=_contract_gate, title=_contract_title, guess=False, questions=5,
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


def _every_contract(env, employee):
    """This person's contracts, archived ones left out, or None when the asker may
    not see them all, or one of them is with another company (E5)."""
    if not employee.active or not employee.company_id or not _would_see(env, employee):
        return None
    rows = _contracts(env, employee)[employee.id].filtered('active')
    if _counts(env, employee).get(employee.id) != len(rows) \
            or rows.company_id - employee.company_id:
        return None
    return rows


def _sees_payslips(env, employee):
    """Would this person see every payslip there could be?"""
    return PAYSLIP in env and all(_would_read(
        env, PAYSLIP, ('employee_id', 'company_id'),
        [{'employee_id': employee.id, 'company_id': employee.company_id.id}]))


def _status_word(env, slip):
    if slip.state in SLIP_STATUS:
        return env._(SLIP_STATUS[slip.state])
    return dict(slip._fields['state']._description_selection(env)).get(slip.state) or ''


def _extra(slip):
    """Something on top of the normal month (a top-up, an extra run, an advance): it
    does not show that the month was paid. None when this person cannot tell."""
    run = slip.payslip_run_id
    if run and 'pb_run_kind' in run._fields:
        if not run.has_access('read'):
            return None
        if run.pb_run_kind != 'regular':
            return True
    config = slip.formula_config_id if 'formula_config_id' in slip._fields else None
    if config:
        return config.cycle_type == 'mid_cycle' if config.has_access('read') else None
    return False


def _payslip_on(env, employee, day):
    """(can it be told, the normal payslip that covers this day). A refund of that day,
    or a payslip with another company, and it cannot be told."""
    none = env[PAYSLIP] if PAYSLIP in env else None
    if not _sees_payslips(env, employee):
        return False, none
    slips = none.search([
        ('employee_id', '=', employee.id), ('state', '!=', 'cancel'),
        ('date_from', '<=', day), ('date_to', '>=', day)], order='date_to desc, id desc')
    if any(slips.mapped('credit_note')) or slips.company_id - employee.company_id:
        return False, none
    kinds = {slip.id: _extra(slip) for slip in slips}
    normal = slips.filtered(lambda slip: kinds[slip.id] is False)[:1]
    return bool(normal) or None not in kinds.values(), normal


def _own_payslips(env, employee, limit):
    """The newest payslips with their company. A refund is never one of them."""
    return env[PAYSLIP].search([
        ('employee_id', '=', employee.id), ('company_id', '=', employee.company_id.id),
        ('state', '!=', 'cancel'), ('credit_note', '=', False)],
        order='date_to desc, id desc', limit=limit)


def _other_periods(env, employee):
    """Is this person paid for periods that are not calendar months, such as the 21st to
    the 20th? Then no sentence may say which month's pay run takes them."""
    if not _sees_payslips(env, employee):
        return False
    normal = _own_payslips(env, employee, 6).filtered(lambda slip: _extra(slip) is False)[:1]
    return bool(normal) and normal.date_from.replace(day=1) != normal.date_to.replace(day=1)


def _slip_period(env, ctx, slip):
    """The month a payslip is for, or its days when it is not for one whole month."""
    if (slip.date_from, slip.date_to) == date_utils.get_month(slip.date_to):
        return _month_name(env, slip.date_to)
    return env._("%(start)s to %(end)s", start=ctx.day(slip.date_from), end=ctx.day(slip.date_to))


def _slip_there(env, ctx, slip):
    return env._("The payslip for %(month)s is there. Its status is: %(status)s.",
                 month=_slip_period(env, ctx, slip), status=_status_word(env, slip))


def _payslip_facts(env, ctx, employee, start):
    """The newest payslip: its month or its days, its pay run, its status. Never an amount.
    Nothing at all unless this person would see every payslip there could be, and no
    "newest" when a refund or a payslip with another company is as new."""
    if not _sees_payslips(env, employee):
        return []
    slip, facts = _own_payslips(env, employee, 1), []
    every = [('employee_id', '=', employee.id), ('state', '!=', 'cancel')]
    if not env[PAYSLIP].search_count(every + [('date_to', '>=', start)], limit=1):
        facts.append(fact(env._("Payslip for %s", _month_name(env, start)),
                          env._("No payslip yet"), ai=False))
    if slip and not env[PAYSLIP].search_count(every + [
            ('date_to', '>=', slip.date_from), '|', ('credit_note', '=', True),
            ('company_id', '!=', employee.company_id.id)], limit=1):
        period = _slip_period(env, ctx, slip)
        facts += [fact(env._("Newest payslip"),
                       env._("%s, an extra payslip", period) if _extra(slip) else period, ai=False),
                  fact(env._("Payslip status"), _status_word(env, slip), ai=False)]
        run = slip.payslip_run_id
        if run and run.has_access('read'):
            facts.append(fact(env._("Pay run"), run.name, ai=False))
    return facts


def _scheme_name(env, employee):
    """The scheme the "Pay scheme" block of the employee page names, or ''. That
    block asks its own question about who may read it."""
    Board = env.get('pb.scheme.board')
    if Board is None or not hasattr(Board, 'person_scheme') or not employee.active:
        return ''
    return ((Board.person_scheme(employee.id).get('main') or {}).get('name') or '').strip()


def _scheme_found(env, employee, code):
    name = _scheme_name(env, employee)
    return name and {'facts': [], 'verdict': info(
        code, env._("Which pay scheme does this person have?"),
        env._("The pay scheme “%s” covers this person.", name),
        ai_reason=env._("Names the pay scheme of this person."))}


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


def _last_month(env, ctx, employee, ended, start):
    """What is true of last month's pay run for a contract that ended in it, or ''."""
    _told, slip = _payslip_on(env, employee, ended.date_end)
    if slip:
        return _slip_there(env, ctx, slip)
    end = date_utils.end_of(start, 'month')
    if _no_scheme(env, employee) or _other_periods(env, employee) \
            or _hosted(env, employee, start, end):
        return ''
    return env._("A pay run for %(month)s can take this person, up to %(day)s.",
                 month=_month_name(env, start), day=ctx.day(ended.date_end))


def _paid_anyway(env, ctx, employee, start, end):
    """(is there a payslip in this month, what may be said of it) for somebody no contract
    takes into the month's pay run. Nothing for who would not see every payslip."""
    if not _sees_payslips(env, employee):
        return False, ''
    slips = env[PAYSLIP].search([
        ('employee_id', '=', employee.id), ('state', '!=', 'cancel'),
        ('date_from', '<=', end), ('date_to', '>=', start)], order='date_to desc, id desc')
    if any(slips.mapped('credit_note')) or slips.company_id - employee.company_id:
        return True, ''
    normal = slips.filtered(lambda slip: _extra(slip) is False)[:1]
    return bool(slips), _slip_there(env, ctx, normal) if normal else ''


@desk_check(EMPLOYEE, 'contract', _lt("Looked for a contract this month"))
def check_pay_run(env, record, ctx):
    rows = _left_out(env, record).get(record.id)
    if rows is None:
        return None
    # Every sentence names the company: another one is another matter.
    (start, end), company = _month(env), record.company_id.name
    month = _month_name(env, start)
    paid, slip_there = _paid_anyway(env, ctx, record, start, end)
    question = env._("Is this person in this month's pay run?") if paid \
        else env._("Why is this person missing from this month's pay run?")
    facts = [fact(env._("Month"), month)]
    if not rows:
        return {'facts': facts, 'verdict': info(
            'no_contract', question,
            ' '.join(x for x in (
                env._("This person has no contract with %(company)s. A pay run needs a contract "
                      "that runs in %(month)s.", company=company, month=month), slip_there) if x),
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
    before, ai_reason = start - relativedelta(months=1), None
    if slip_there:
        reason = '%s %s' % (reason, slip_there)
    if ended and ended.date_end >= before:
        if about != ended:
            reason = '%s %s' % (reason, env._("The contract before that ended on %s.",
                                              ctx.day(ended.date_end)))
        # Last month's pay is often made in the first days of this one.
        reason = ' '.join(x for x in (reason, _last_month(env, ctx, record, ended, before)) if x)
        facts += _payslip_facts(env, ctx, record, before)
        ai_reason = env._("This person has no contract that runs this month. Also says what is "
                          "known of last month's pay run, salary or payslip.")
    return {'facts': facts, 'verdict': info(code, question, reason, problem=True,
                                            ai_reason=ai_reason)}


@desk_check(EMPLOYEE, 'change_failed', _lt("Looked for a change that did not go through"))
def check_employee_failed(env, record, ctx):
    return _check_failed(env, ctx, record, record)


def _months_out(env, employee, rows, last, follows):
    """The months after ``last`` in which no contract runs, as (first, last of them),
    or () when there are none: up to the month the next contract runs in, or just the
    one month when there is no next contract. None when the pay run may still take them
    for days worked here from another company."""
    month = last.replace(day=1) + relativedelta(months=1)
    until = follows.date_start.replace(day=1) if follows else month + relativedelta(months=1)
    first, out = month, ()
    while month < until:
        end = date_utils.end_of(month, 'month')
        if any(_runs(c, month, end) for c in rows):
            break
        if _hosted(env, employee, month, end):
            return None
        out = (first, month)
        month += relativedelta(months=1)
    return out


def _which_months(env, last, end, problem, schemeless, out):
    """Which calendar month's pay run can take somebody whose contract ends, and which
    ones leave them out."""
    said = []
    if problem and not schemeless:
        said.append(env._("A pay run for %s can still take them, up to that day.",
                          _month_name(env, end)))
    elif last > end and not schemeless:
        first = end + relativedelta(days=1)
        said.append(
            env._("A pay run for %s can take them, up to that day.", _month_name(env, last))
            if last.replace(day=1) == first else        # 30 January, and it ends on 1 March
            env._("Pay runs from %(first)s to %(last)s can take them, up to that day.",
                  first=_month_name(env, first), last=_month_name(env, last)))
    if out:
        said.append(
            env._("A pay run for %s leaves them out.", _month_name(env, out[0]))
            if out[0] == out[1] else
            env._("Pay runs from %(first)s to %(last)s leave them out.",
                  first=_month_name(env, out[0]), last=_month_name(env, out[1])))
    return said


@desk_check(EMPLOYEE, 'pay_run', _lt("Checked this month's pay run"))
def check_pay_run_now(env, record, ctx):
    """For somebody a pay run for this month can take (`_runs`); who is not such a
    person is `check_pay_run`'s. "Can": who is really in it is chosen on the pay
    run, so why one run left somebody out is never claimed.

    A problem only when the contract has ended, no payslip covers its last day, and the
    asker would have seen one. Who may not see payslips hears nothing that says or
    hints that pay was or was not made ("can", never "can still").

    The order: this month, then the end date, then the months after it. A problem
    begins with the end date: that is the reason asked for."""
    rows, (start, end), today = _every_contract(env, record), _month(env), _today(env)
    if rows is None or record.id in _hosted(env, record, start, end):
        return None
    now = rows.filtered(lambda c: _runs(c, start, end)).sorted('date_start')
    if not now:
        return None
    last = None if any(not c.date_end for c in now) else max(now.mapped('date_end'))
    follows = rows.filtered(lambda c: c not in now and c.date_start and c.date_start > today
                            and (c.state == 'open' or _is_ready(c))).sorted('date_start')[:1]
    # Only a draft that starts after the end can be the next one, never an old unused one.
    draft = last and rows.filtered(lambda c: c.state == 'draft' and not _is_ready(c)
                                   and c.date_start and c.date_start > last)[:1]
    schemeless, company, month = _no_scheme(env, record), record.company_id.name, \
        _month_name(env, start)
    told, slip = _payslip_on(env, record, min(last or end, end))
    odd = _other_periods(env, record)
    this_month = ''
    if slip:
        this_month = _slip_there(env, ctx, slip)
    # A pay period that is no calendar month: only true for certain with a contract that
    # runs all month.
    elif not schemeless and not (odd and (now[0].date_start > start or (last and last < end))):
        this_month = env._("A pay run for %(month)s can take this person, up to %(day)s.",
                           month=month, day=ctx.day(last)) if last and last < end \
            else env._("A pay run for %s can take this person.", month)
    said, code, problem = [this_month], 'pay_run', False
    if last and (last - today).days <= ENDING_SOON:
        out = _months_out(env, record, rows, last, follows)
        if out is None:
            return None
        ends = env._("This person's contract with %(company)s ended on %(day)s.",
                     company=company, day=ctx.day(last)) if last < today \
            else env._("This person's contract with %(company)s ends on %(day)s.",
                       company=company, day=ctx.day(last))
        said.append(ends)
        if out:
            code = 'pay_ended' if last < today else 'pay_ending'
            problem = bool(last < today and told and not slip)
        if problem:
            said = [ends]
        if odd:
            if out and not slip and not schemeless:
                said.append(env._("A pay run can take them only for the days up to that day."))
        else:
            said += _which_months(env, last, end, problem, schemeless, out)
        if follows:
            said.append(env._("Their next contract starts on %s.", ctx.day(follows.date_start)))
        elif draft:
            said.append(env._("Their next contract is still a draft."))
    if not any(said):
        return None
    if len(now) > 1:
        facts = [fact(env._("Contract"), _dates(env, ctx, c), ai=False) for c in now]
    else:
        facts = [fact(env._("Contract starts"), ctx.day(now.date_start), ai=False),
                 fact(env._("Contract ends"), ctx.day(last) if last else env._("No end date"),
                      ai=False)]
    return {'facts': facts + _payslip_facts(env, ctx, record, start), 'verdict': info(
        code, env._("Why is this person's payroll not made?") if problem
        else env._("Is this person in this month's pay run?"),
        ' '.join(x for x in said if x), problem=problem,
        ai_reason=env._(
            "This person's contract has ended. Says which pay run can still take them, and why "
            "their payroll or payslip is not made after that.") if problem else env._(
            "Says if this month's pay run can take this person. Answers why their payroll, "
            "salary or payslip is made or not made."))}


# ------------------------------------------------------------------ time off
def _turn(env, ctx, everybody, ids):
    names = [ctx.person(user.name) for user in env['res.users'].browse(ids)]
    if len(names) == 1:
        return names[0]
    some = ', '.join(names[:NAMES])
    if len(names) > NAMES:
        some = env._("%(names)s and %(n)s more", names=some, n=len(names) - NAMES)
    return env._("all of %s", some) if everybody else env._("one of %s", some)


def _time_off(env, record, ctx):
    """(which kinds: 'all', 'most' or 'differs'; the steps in order, or for 'differs'
    a few of the ways there are; how many more ways; is any kind approved at once; which
    requests can go another way), or None when it cannot be told. Worked out once for the
    two answers that need it.

    No kind of time off is ever named: the list itself can hold one that is private."""
    if 'time_off' not in ctx.cache:
        ctx.cache['time_off'] = None
        if record.active and record.company_id and leave_route.LEAVE in env:
            others = set()
            each = list(leave_route.outcomes(env, record, others).values())
            known = Counter(x for x in each if x is not None)

            def told(steps):
                return [_turn(env, ctx, *turn) for turn in steps]
            if known:
                steps, n = known.most_common(1)[0]
                at_once = leave_route.AT_ONCE in known
                if n * 2 > len(each):
                    ctx.cache['time_off'] = (
                        'all' if n == len(each) else 'most', told(steps), 0, at_once, others)
                elif len(known) > 1:
                    ways = [_in_order(env, told(way)) if way else env._("Approved at once")
                            for way, _n in known.most_common(len(WAYS))]
                    ctx.cache['time_off'] = 'differs', ways, \
                        len(known) - len(ways), at_once, others
    return ctx.cache['time_off']


def _in_order(env, turns):
    return reduce(lambda one, two: env._("%(one)s, then to %(two)s", one=one, two=two), turns)


def _time_off_facts(env, share, turns, more):
    facts = [fact(env._(WAYS[n - 1]) if share == 'differs' else env._("Step %s", n), turn,
                  ai=False) for n, turn in enumerate(turns, 1)]
    return facts + [fact(env._("More ways, not listed here"), more, ai=False)] if more else facts


def _another_way(env, others):
    """Which requests do not go the ordinary way: only what can be true at this company.
    Somebody can always be away, and hand over to a stand-in."""
    if {leave_route.LONG, leave_route.PAID} <= others:
        return env._("Some requests go another way, for example a long one, one for days whose "
                     "pay is already being worked out, or when somebody is away.")
    if leave_route.LONG in others:
        return env._("Some requests go another way, for example a long one, or when somebody is "
                     "away.")
    if leave_route.PAID in others:
        return env._("Some requests go another way, for example one for days whose pay is "
                     "already being worked out, or when somebody is away.")
    return env._("A request can go another way when somebody is away.")


@desk_check(EMPLOYEE, 'time_off', _lt("Read who approves time off"))
def check_time_off(env, record, ctx):
    got = _time_off(env, record, ctx)
    if not got:
        return None
    share, turns, more, _at_once, others = got
    if share == 'differs':
        reason = env._("It depends on the kind of time off. Not every kind goes to the same "
                       "people.")
    elif not turns and leave_route.LONG in others:
        reason = env._("Most time off for this person is approved at once, and nobody is asked. "
                       "Some requests still need approval, for example a long one.")
    elif not turns and leave_route.PAID in others:
        reason = env._("Most time off for this person is approved at once, and nobody is asked. "
                       "Some requests still need approval, for example one for days whose pay is "
                       "already being worked out.")
    elif not turns:
        reason = env._("Time off for this person is approved at once. Nobody is asked.") \
            if share == 'all' else env._(
                "Most kinds of time off for this person are approved at once. Nobody is asked.")
    else:
        order = _in_order(env, turns)
        reason = '%s %s' % (
            env._("Time off for this person goes to %s.", order) if share == 'all'
            else env._("Most kinds of time off for this person go to %s.", order),
            _another_way(env, others))
    return {'facts': _time_off_facts(env, share, turns, more), 'verdict': info(
        'time_off_path', env._("Who approves this person's time off?"), reason,
        ai_reason=env._("Names who is asked to approve this person's time off or leave, in "
                        "order."))}


@desk_check(EMPLOYEE, 'time_off_only', _lt("Looked for other approvers"))
def check_time_off_only(env, record, ctx):
    got = _time_off(env, record, ctx)
    if not got:
        return None
    share, turns, more, at_once, _others = got
    if share != 'differs' and not turns:        # approved at once: no steps to tell of
        return None
    company = record.company_id
    paths = 'pb_lp_adopted' in company._fields and company.pb_lp_adopted
    only = env._("Time off for this person goes only to the people on its approval steps, and to "
                 "whoever stands in for them.")
    if at_once:
        only = env._("Some kinds of time off for this person are approved at once. The kinds "
                     "that need approval go only to the people on their approval steps, and to "
                     "whoever stands in for them.")
    return {'facts': _time_off_facts(env, share, turns, more), 'verdict': setup(
        'time_off_only',
        env._("Why does this person's time off not go to somebody else?"),
        only,
        env._("The facts show who is asked today, stand-ins included. Who that is differs from "
              "one kind of time off to another.") if share == 'differs'
        else env._("The facts show who is asked today, stand-ins included."),
        [env._("Find out who was meant. If the facts name them, or somebody standing in for "
               "them, nothing is missing: look at the request itself."),
         env._("Find out who should be asked, and for which kinds of time off."),
         env._("Add that person as a step to the approval path these kinds use, and "
               "publish it."),
         env._("A request that is already waiting keeps its old steps.")],
        [env._("Leave set-up: Approvals") if paths
         else env._("Approvals: the approval path")],
        ai_reason=env._("Somebody who is not asked to approve this person's time off or "
                        "leave, for example the CEO, a director or another manager."))}


@desk_check(EMPLOYEE, 'manager', _lt("Looked for a manager"))
def check_manager(env, record, ctx):
    if not record.active:
        return None
    question, boss = env._("Who is this person's manager?"), record.parent_id
    if boss:
        if not boss.has_access('read'):
            return None
        name = ctx.person(boss.name)
        return {'facts': [], 'verdict': info(
            'manager', question,
            env._("This person's manager is %s.", name) if boss.active
            else env._("This person's manager is %s. The record of that manager is archived.",
                       name),
            ai_reason=env._("Names the manager, the boss, of this person."))}
    facts, approver = [], record.leave_manager_id if 'leave_manager_id' in record._fields else None
    if approver and approver.has_access('read'):
        facts.append(fact(env._("Approves time off"), ctx.person(approver.name)))
    return {'facts': facts, 'verdict': info(
        'no_manager', question, env._("This person has no manager saved."), problem=True)}


@desk_check(EMPLOYEE, 'time_off_waiting', _lt("Looked for time off that is waiting"))
def check_time_off_waiting(env, record, ctx):
    """Only a request the approvals screen shows this person (S2). The kind of time
    off and the typed reason are never read. "None waiting" is never said."""
    if leave_route.LEAVE not in env or not env[leave_route.LEAVE].has_access('read'):
        return None
    rows = []
    for leave in env[leave_route.LEAVE].search(
            [('employee_id', '=', record.id), ('state', 'in', ('confirm', 'validate1'))],
            order='request_date_from, id', limit=5):
        who = _waiting_for(env, ctx, leave)
        if who:
            rows.append((leave, who))
    if not rows:
        return None
    facts = []
    for leave, who in rows:
        facts += [fact(env._("First day off"), ctx.day(leave.request_date_from), ai=False),
                  fact(env._("Waiting for"), who, ai=False)]
    return {'facts': facts, 'verdict': info(
        'time_off_waiting', env._("Is a time off request waiting for approval?"),
        env._("Yes. A time off request of this person is waiting for %s.", rows[0][1])
        if len(rows) == 1 else
        env._("Yes. Some time off requests of this person are waiting for approval."),
        ai_reason=env._("A time off request or leave request of this person is waiting for "
                        "approval, and for whom."))}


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


@desk_check(EMPLOYEE, 'scheme', _lt("Looked for a pay scheme"))
def check_scheme(env, record, ctx):
    if not _no_scheme(env, record):
        return _scheme_found(env, record, 'scheme')
    return {'facts': [], 'verdict': info(
        'no_scheme', env._("Which pay scheme does this person have?"),
        env._("No pay scheme covers this person. A pay scheme says how somebody's pay is "
              "worked out."), problem=True)}


@desk_check(EMPLOYEE, 'bank', _lt("Looked for a bank account"))
def check_bank(env, record, ctx):
    # `pb_bank_on_record` answers yes or no for both places an approved account
    # is kept, whoever asks. No number is read here.
    if not record.active or 'pb_bank_on_record' not in record._fields:
        return None
    if record.pb_bank_on_record:
        return {'facts': [], 'verdict': info(
            'bank', env._("Does this person have a bank account saved?"),
            env._("Yes. This person has a bank account saved."))}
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
    if not login.has_access('read'):
        return None
    if login.active:
        return {'facts': [], 'verdict': info(
            'login', env._("Can this person sign in?"),
            env._("This person has a login, and it is switched on."))}
    return {'facts': [], 'verdict': info(
        'login_off', question, env._("The login of this person is switched off."),
        problem=True)}


@desk_check(EMPLOYEE, 'dates', _lt("Read the contract dates"))
def check_dates(env, record, ctx):
    """The contract that runs today, as the asker may read it. When none does: the
    newest one that ended, only for somebody who sees every contract there is."""
    if not record.active or not env[CONTRACT].has_access('read'):
        return None
    today = _today(env)
    now = _contracts(env, record)[record.id].filtered(
        lambda c: c.active and c.company_id == record.company_id and c.state == 'open'
        and c.date_start and c.date_start <= today and (not c.date_end or c.date_end >= today))
    if not now:
        ended = (_every_contract(env, record) or now).filtered(
            lambda c: c.state in ('open', 'close') and c.date_end and c.date_end < today)
        last = ended.sorted('date_end', reverse=True)[:1]
        return last and {'facts': [], 'verdict': info(
            'dates_ended', env._("When did this person's contract end?"),
            env._("This person's contract with %(company)s ended on %(day)s.",
                  company=last.company_id.name, day=ctx.day(last.date_end)),
            ai_reason=env._("The last day of this person's contract."))} or None
    if len(now) != 1:
        return None
    company, start = now.company_id.name, ctx.day(now.date_start)
    return {'facts': [], 'verdict': info(
        'dates', env._("When does this person's contract start and end?"),
        env._("This person's contract with %(company)s runs from %(start)s to %(end)s.",
              company=company, start=start, end=ctx.day(now.date_end)) if now.date_end
        else env._("This person's contract with %(company)s started on %(start)s. It has no end "
                   "date.", company=company, start=start),
        ai_reason=env._("The first and last day of this person's contract."))}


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
    later = record.date_start and record.date_start > today
    # The facts of an everyday answer stay here (P8); those of a problem help the AI.
    runs = record.state == 'open' and not later and not (
        record.date_end and record.date_end < today)
    facts = [fact(env._("Status"), _status(env, record), ai=not runs),
             fact(env._("Contract starts"), ctx.day(record.date_start), ai=not runs)]
    if record.date_end:
        facts.append(fact(env._("Contract ends"), ctx.day(record.date_end), ai=not runs))
    question = env._("Why is this contract not running?")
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
    elif runs:
        question = env._("Is this contract running?")
        got = ('running', env._("Yes. This contract is running."))
    else:
        got = ('ended', env._("This contract ended on %s.", ctx.day(record.date_end)))
    return {'facts': facts, 'verdict': info(got[0], question, got[1])}


@desk_check(CONTRACT, 'ending', _lt("Checked the end date"))
def check_ending(env, record, ctx):
    if record.state != 'open':
        return None
    question = env._("When does this contract end?")
    if not record.date_end:
        return {'facts': [], 'verdict': info(
            'no_end', question, env._("This contract has no end date."))}
    days = (record.date_end - _today(env)).days
    if days < 0:
        return None
    if days > ENDING_SOON:
        return {'facts': [], 'verdict': info(
            'ends', question, env._("This contract ends on %s.", ctx.day(record.date_end)),
            ai_reason=env._("Says when this contract ends."))}
    return {'facts': [fact(env._("Contract ends"), ctx.day(record.date_end)),
                      fact(env._("Days left"), days)],
            'verdict': info('ending_soon', question,
                            env._("This contract ends soon, on %s.", ctx.day(record.date_end)))}


@desk_check(CONTRACT, 'change_waiting', _lt("Looked for a change that is waiting"))
def check_contract_waiting(env, record, ctx):
    return _check_waiting(env, ctx, _person_of(ctx), record)


@desk_check(CONTRACT, 'scheme', _lt("Looked for a pay scheme"))
def check_contract_scheme(env, record, ctx):
    employee = _person_of(ctx)
    if record.state != 'open' or not employee or record.company_id != employee.company_id:
        return None
    return _scheme_found(env, employee, 'scheme')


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
