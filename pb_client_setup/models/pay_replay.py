"""Private, resumable pay checks. Only pay_review can request a page.

Each transaction evaluates one bounded piece on temporary records. All
payloads crossing the rollback boundary are plain values. Trial cursors
are display-only and cannot supply a formula, mark a match or save a result.
"""
from copy import deepcopy
import math
from time import monotonic

from odoo import fields, models
from odoo.exceptions import UserError
from odoo.addons.pb_hr_payroll_formula.formula_engine import comparison
from odoo.addons.pb_hr_payroll_formula.formula_engine.evaluator import FormulaEvaluator
from odoo.addons.pb_hr_payroll_formula.models.formula_simulation import _evaluate_config_overlay

from . import pay_compare as check, pay_fit, pay_scheme
from .pay_draft import _checked, _digest, _errors

CHUNK = 40
SECONDS = 6
ACTIONS = ('replay', 'cause', 'try_fix', 'use_fix', 'exception')


def _partial(emp, month):
    for field in ('joining_date', 'first_contract_date', 'contract_date_start', 'departure_date'):
        if field in emp._fields and emp[field] and str(emp[field])[:7] == month:
            return True
    return False


def _evaluate(draft, jobs, overrides=None, trial=False):
    """Preflight each rule, then verify each result against the product's
    strict evaluator. The normal overlay deliberately returns zero on error.
    """
    overrides = overrides or {}
    account = draft.account
    rules = check.columns(account)
    results = []
    evaluator = FormulaEvaluator()
    with draft._engine_scheme(account) as config:
        by_code = {i['code']:k for k,i in rules.items()}
        mapping = {i['letter']:i['code'] for i in rules.values()}
        checks, invalid = {}, set()
        for rule in config.rule_ids:
            if rule.column_type != 'formula':
                if rules[by_code[rule.code]]['column_type'] == 'formula':
                    invalid.add(by_code[rule.code])
                continue
            formula = overrides.get(rule.code, rule.excel_formula)
            # The temporary builder already checked the saved expressions.
            if rule.code in overrides and not _checked(rule, formula, mapping):
                invalid.add(by_code[rule.code])
                continue
            checks[rule.code] = rule._convert_excel_to_python(formula, mapping)
        end = monotonic() + SECONDS
        for job in jobs:
            expected = job['source']
            inputs = {rules[k]['code']:v for k,v in expected.items() if rules[k]['column_type'] == 'input'}
            values = _evaluate_config_overlay(config, inputs, overrides)
            failures = invalid.copy()
            for code, expression in checks.items():
                # Recheck on settled inputs, not on the first forward pass.
                errors = []
                token = _errors.set(errors)
                try:
                    actual = evaluator.evaluate_single(expression, values)
                    if errors or not math.isfinite(actual) or actual != values.get(code):
                        failures.add(by_code[code])
                except Exception:
                    failures.add(by_code[code])
                finally:
                    _errors.reset(token)
            outcome = check.compare(account, job['month'], job['row'], expected, values, failures, comparison)
            results.append(dict(job, **outcome))
            if not trial and monotonic() >= end:
                break
    return results


class PayLine(models.Model):
    _name = 'pb.cs.pay.replay.line'
    _description = 'Private check for one person'
    _rec_name = 'month'

    replay_id = fields.Many2one('pb.cs.pay.replay', required=True, index=True, ondelete='cascade')
    employee_id = fields.Many2one('hr.employee', required=True, index=True, ondelete='cascade')
    month = fields.Char(required=True)
    row = fields.Integer(required=True)
    numbers = fields.Json()
    state = fields.Selection([('match', 'Match'), ('differs', 'Different'), ('exception', 'Exception')], required=True)
    note = fields.Text()
    noted_by = fields.Many2one('res.users', ondelete='restrict')
    _one = models.Constraint('UNIQUE(replay_id, employee_id, month)', 'This person was already checked for this month.')


class PayCause(models.Model):
    _name = 'pb.cs.pay.replay.cause'
    _description = 'Reason for a pay difference'
    _rec_name = 'kind'

    replay_id = fields.Many2one('pb.cs.pay.replay', required=True, index=True, ondelete='cascade')
    component = fields.Char(required=True)
    kind = fields.Char(required=True)
    members = fields.Json()
    people = fields.Integer()
    months = fields.Json()
    typical = fields.Float()
    fix = fields.Json()


class PayReplay(models.Model):
    _name = 'pb.cs.pay.replay'
    _description = 'Check against your files'
    _rec_name = 'plan_id'

    plan_id = fields.Many2one('pb.cs.plan', required=True, index=True, ondelete='cascade')
    draft_id = fields.Many2one('pb.cs.pay.draft', required=True, index=True, ondelete='cascade')
    fingerprint = fields.Char(required=True)
    ran_by = fields.Many2one('res.users', required=True, ondelete='restrict')
    months = fields.Json()
    errors = fields.Json()
    pending = fields.Json()
    checklist = fields.Json()
    complete = fields.Boolean(default=True)
    done = fields.Boolean()
    line_ids = fields.One2many('pb.cs.pay.replay.line', 'replay_id')
    cause_ids = fields.One2many('pb.cs.pay.replay.cause', 'replay_id')
    _one = models.Constraint('UNIQUE(plan_id)', 'This plan already has a pay check.')

    def _piece(self, readings, draft, initial=None):
        # Delay even the run header until the first conversion has rolled back.
        run = self
        months = deepcopy(initial['months'] if initial else run.months)
        for reading in readings:
            month = reading.upload_id.pay_month.isoformat()[:7]
            stats = months[month]
            if stats['checked'] == stats['total']:
                continue
            rows, matches = draft.plan_id._verified_rows(reading)
            offset = stats['checked']
            selected = [p for p in rows if str(p['row']) in matches][offset:offset+CHUNK]
            staff = self.env['hr.employee'].browse([matches[str(p['row'])] for p in selected])
            jobs = [dict(employee=emp.id, row=p['row'], month=month, partial=_partial(emp, month),
                         source=check.source_values(draft.account, month, p)) for p,emp in zip(selected, staff)]
            if not jobs:
                raise UserError(self.env._('The staff list changed. Check matches again.'))
            results = _evaluate(draft, jobs)
            # Never move these writes into the temporary engine transaction.
            if initial:
                run = self.create(initial)
            self.env['pb.cs.pay.replay.line'].create([
                dict(replay_id=run.id, employee_id=r['employee'], row=r['row'], month=month,
                     numbers=r, state='match' if r['matched'] else 'differs') for r in results])
            errors, pending = set(run.errors or []), set(run.pending or [])
            for r in results:
                stats['checked'] += 1
                stats['matched'] += int(r['matched'])
                errors.update(r['errors'])
                pending.update(r['roots'])
                for key in check.TOTALS:
                    if key in r['pairs']:
                        a,b = r['pairs'][key]
                        total = stats['totals'].setdefault(key, [0,0,0,0,0])
                        total[0] += a
                        total[1] += b
                        total[2] += 1
                        total[3] += bool(a)
                        total[4] += bool(b)
            run.write(dict(months=months, errors=sorted(errors), pending=sorted(pending),
                            complete=run.complete and all(r['complete'] for r in results)))
            if pending or any(m['checked'] < m['total'] for m in months.values()):
                return run
            break
        # Group one column per follow-up request. Fetch its evidence only
        # when needed and never put a person's amounts on the summary page.
        if run.pending:
            key, *rest = run.pending
            # Avoid loading every amount from up to six wide workbooks.
            # Only the target and its direct inputs can be used for a fix.
            deps = draft.account.get(key, {}).get('deps', [])
            keys = [key] + [k for k,i in draft.account.items() if i.get('letter') in deps]
            self.env['pb.cs.pay.replay.line'].flush_model()
            self.env.cr.execute("""SELECT id, employee_id, month, "row",
                numbers->'partial', numbers->'roots', numbers->'pairs'->%s::text,
                (SELECT jsonb_object_agg(k,v) FROM jsonb_each(numbers->'source') AS src(k,v)
                 WHERE k = ANY(%s))
                FROM pb_cs_pay_replay_line WHERE replay_id = %s ORDER BY id""", [key, keys, run.id])
            lines = [dict(id=i, employee=e, month=m, row=n, partial=p, roots=roots,
                          pairs={key:pair} if pair else {}, source=source or {})
                     for i,e,m,n,p,roots,pair,source in self.env.cr.fetchall()]
            for group in check.causes(key, lines, draft.account, pay_fit, pay_scheme):
                self.env['pb.cs.pay.replay.cause'].create(dict(group, replay_id=run.id))
            run.pending = rest
            if rest:
                return run
        run.done = True
        run._checklist()
        return run

    def _checklist(self):
        self.env['pb.cs.pay.replay.line'].flush_model(['replay_id','employee_id','state','note'])
        self.env.cr.execute("""SELECT employee_id, state, coalesce(note,'') <> ''
            FROM pb_cs_pay_replay_line WHERE replay_id = %s""", [self.id])
        states = self.env.cr.fetchall()
        count = sum(m['unreviewed'] for m in self.months.values())
        self.checklist = check.checklist(states, len(self.months), count, self.errors,
                                         self.complete and len(states) == sum(m['total'] for m in self.months.values()))

    def _summary(self):
        account = self.draft_id.account
        names = dict(gross=self.env._('Gross pay'), deductions=self.env._('Total deductions'), net=self.env._('Net pay'))
        names.update({k:i['label'] for k,i in account.items()})
        labels = dict(typed=self.env._('Typed by hand in your file'), partial=self.env._('Part of a month'),
                      round=self.env._('Rounding'), limit=self.env._('A limit'), unknown=self.env._('Not explained'))
        causes = []
        for c in self.cause_ids if self.done else []:
            words = ''
            if c.fix:
                words = pay_scheme.rule_words(dict(account[c.component], formula=c.fix['formula'], bands=None),
                                              account, self.env._)
            causes.append(dict(id=c.id, column=names[c.component], reason=labels[c.kind], people=c.people,
                               months=c.months, typical=c.typical if c.people > 1 else None, fix=words, kind=c.kind))
        months = []
        for month, stats in sorted(self.months.items(), reverse=True):
            totals = []
            for key in check.TOTALS:
                a,b,n,x,y = stats['totals'].get(key, [0]*5)
                show = n == stats['total'] and n > 1 and x != 1 and y != 1
                totals.append(dict(name=names[key], file=a if show else None, rebuilt=b if show else None))
            months.append(dict(stats, month=month, totals=totals))
        return dict(id=self.id, months=months, done=self.done, causes=causes, checklist=self.checklist,
                    errors=[names[k] for k in self.errors or []], grouping=bool(self.pending and all(
                        m['total'] == m['checked'] for m in months)))

    def _cause_action(self, action, cause_id, line_id, note, offset):
        cause = self.cause_ids.filtered(lambda c: c.id == cause_id and type(cause_id) is int)
        if not self.done or not cause or type(offset) is not int or offset < 0:
            raise UserError(self.env._('Check your files again.'))
        lines = self.env['pb.cs.pay.replay.line']
        if action == 'exception':
            if (type(line_id) is not int or line_id not in cause.members or not isinstance(note, str)
                    or not note.strip() or len(note) > 500 or '\x00' in note):
                raise UserError(self.env._('Write a short reason for this exception.'))
            line = lines.browse(line_id).exists()
            if not line or line.replay_id != self or line.numbers['errors']:
                raise UserError(self.env._('Check your files again.'))
            line.write(dict(state='exception', note=note.strip(), noted_by=self.env.uid))
            self._checklist()
        if action in ('cause', 'exception'):
            details = []
            for l in lines.browse(cause.members[offset:offset+50]).exists():
                if l.replay_id == self and l.employee_id.company_id == self.plan_id.company_id:
                    a,b = l.numbers['pairs'][cause.component]
                    details.append(dict(id=l.id, name=l.employee_id.name, month=l.month, file=a, rebuilt=b,
                                        note=l.note, failed=bool(l.numbers['errors'])))
            return dict(opened=cause.id, details=details, offset=offset, more=offset+50 < len(cause.members))
        if not cause.fix:
            raise UserError(self.env._('Check your files again.'))
        draft = self.draft_id
        data = deepcopy(draft.account)
        item = data[cause.component]
        fix = cause.fix
        item.update(formula=fix['formula'], deps=fix['deps'], state='accepted')
        for field in ('bands','suggestion'):
            item.pop(field, None)
        item['evidence'] = fix['evidence']
        if action == 'use_fix':
            draft.write(dict(account=data, reviewed=True, fingerprint=_digest(data), revision=draft.revision+1))
            return dict(stale=True)
        # Keep each person's months together for the at-least-one-month rule.
        self.env.cr.execute('SELECT DISTINCT employee_id FROM pb_cs_pay_replay_line WHERE replay_id=%s ORDER BY employee_id',
                            [self.id])
        people = [pid for pid, in self.env.cr.fetchall()]
        chosen = people[offset:offset+max(1, CHUNK//len(self.months))]
        batch = lines.search([('replay_id', '=', self.id), ('employee_id', 'in', chosen)])
        jobs = [l.numbers for l in batch]
        results = _evaluate(draft, jobs, {item['code']:fix['formula']}, trial=True) if jobs else []
        return dict(trial=dict(next=offset+len(chosen), total=len(people),
                               matched=len({r['employee'] for r in results if r['matched']}),
                               failed=any(r['errors'] for r in results)))


class ReplayPlan(models.Model):
    _inherit = 'pb.cs.plan'

    def _replay_page(self, page, action='open', token=None, cause=None, line=None, note=None, offset=0, run=None):
        draft = self.pay_draft_id
        if not draft or page['stale'] or page['changed'] or page['unsupported']:
            if action != 'open':
                raise UserError(self.env._('Check and confirm the reading first.'))
            return None
        model = self.env['pb.cs.pay.replay']
        current = model.search([('plan_id', '=', self.id)])
        fingerprint = _digest([draft.id, draft.revision, draft.fingerprint, draft.sources])
        stale = current and (current.draft_id != draft or current.fingerprint != fingerprint)
        if action == 'open':
            return dict(stale=True) if stale else current._summary() if current else None
        continuing = (action == 'replay' and stale and type(run) is int and run == current.id
                      and current.draft_id == draft)
        if page['token'] != token and not continuing:
            raise UserError(self.env._('The draft changed. Check it again.'))
        if action == 'replay':
            readings = self._pay_sources()
            if stale:
                current.unlink()
                current = model
            initial = None
            if not current:
                months = {}
                for r in readings:
                    if not r.matched_count:
                        self._verified_rows(r)
                    omitted = [k for k,v in (r.decisions or {}).items() if not v]
                    months[r.upload_id.pay_month.isoformat()[:7]] = dict(
                        total=r.matched_count, matched=0, checked=0, totals={},
                        unmatched=r.unmatched_count, omitted=len(omitted),
                        unreviewed=r.unmatched_count + sum(not (r.leave_notes or {}).get(k) for k in omitted))
                initial = dict(plan_id=self.id, draft_id=draft.id, fingerprint=fingerprint,
                               ran_by=self.env.uid, months=months)
            if initial or not current.done:
                current = current._piece(readings, draft, initial)
            return dict(current._summary(), restarted=bool(stale))
        if stale or not current or type(run) is not int or current.id != run:
            raise UserError(self.env._('Check your files again.'))
        extra = current._cause_action(action, cause, line, note, offset)
        return extra if action == 'use_fix' else dict(current._summary(), **extra)
