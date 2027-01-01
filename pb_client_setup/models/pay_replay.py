"""Private, resumable pay checks. Only pay_review can request a page.

Each transaction evaluates one bounded piece on temporary records. All
payloads crossing the rollback boundary are plain values. Trial cursors
are display-only and cannot supply a formula, mark a match or save a result.
"""
from copy import deepcopy
from calendar import monthrange
from datetime import date
import math
from time import monotonic

from odoo.addons.pb_payruns.models.payslip_money import uses_signed_deductions
from odoo import fields, models
from odoo.exceptions import UserError
from odoo.addons.pb_hr_payroll_formula.formula_engine import comparison
from odoo.addons.pb_hr_payroll_formula.formula_engine.evaluator import FormulaEvaluator
from odoo.addons.pb_hr_payroll_formula.models.formula_simulation import _evaluate_config_overlay

from . import pay_compare as check, pay_fit, pay_scheme
from .start_pack import _when
from .pay_draft import BUILD_SECONDS, PayTimeout, _budget, _checked, _digest, _errors

CHUNK = 40
SECONDS = 6
ACTIONS = ('replay', 'recheck', 'cause', 'try_fix', 'use_fix', 'exception', 'bulk', 'edit_note', 'remove_note', 'exclude', 'restore')


def _note_group(note):
    return _digest([note.get(k) for k in ('text','user','when')])


def _partial(emp, month):
    first = date.fromisoformat(month + '-01')
    last = first.replace(day=monthrange(first.year, first.month)[1])

    def dates(*names):
        return [emp[f] for f in names if f in emp._fields and emp[f]]

    starts = dates('first_contract_date', 'joining_date', 'contract_date_start')
    ends = dates('departure_date', 'contract_date_end')
    if 'version_ids' in emp._fields:
        contracts = emp.version_ids.filtered('contract_date_start')
        if contracts:
            starts.extend(contracts.mapped('contract_date_start'))
            latest = max(contracts, key=lambda v: (v.contract_date_start, v.date_version))
            ends = dates('departure_date') + ([latest.contract_date_end] if latest.contract_date_end else [])
    return bool((starts and first < min(starts) <= last) or (ends and first <= max(ends) < last))


def _evaluate(draft, jobs, overrides=None):
    try:
        return _evaluate_rows(draft, jobs, overrides)
    except PayTimeout:
        raise UserError(draft.env._('This file has too many columns to check in one go. Leave out the columns you do not need.')) from None


def _evaluate_rows(draft, jobs, overrides):
    """Preflight each rule, then verify each result against the product's
    strict evaluator. The normal overlay deliberately returns zero on error.
    """
    build_until = monotonic() + BUILD_SECONDS
    overrides = overrides or {}
    account = pay_scheme.for_month(draft.account, jobs[0]['month'])
    rules = check.columns(account)
    results = []
    evaluator = FormulaEvaluator()
    rounding = draft.plan_id.company_id.currency_id.rounding
    with draft._engine_scheme(account, build_until) as config:
        by_code = {i['code']:k for k,i in rules.items()}
        mapping = {i['letter']:i['code'] for i in rules.values()}
        checks, invalid = {}, set()
        for rule in config.rule_ids:
            _budget(draft.env, build_until)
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
        deadline = monotonic() + SECONDS
        for job in jobs:
            if results and monotonic() >= deadline - .15:
                break
            expected = job['source']
            inputs = {rules[k]['code']:v for k,v in expected.items() if rules[k]['column_type'] == 'input'}
            constants = {i['code']:i['monthly'][job['month']] for i in rules.values()
                         if job['month'] in i.get('monthly', {})}
            values = _evaluate_config_overlay(config, inputs, overrides, constants)
            file_values = dict(values)
            for key, amount in expected.items():
                file_values[rules[key]['code']] = file_values[rules[key]['letter']] = amount
            local = {}
            failures = invalid.copy()
            for code, expression in checks.items():
                # Recheck on settled inputs, not on the first forward pass.
                errors = []
                token = _errors.set(errors)
                try:
                    actual = evaluator.evaluate_single(expression, values)
                    own = evaluator.evaluate_single(expression, file_values)
                    if math.isfinite(own):
                        local[by_code[code]] = own
                    if errors or not math.isfinite(own) or not math.isfinite(actual) or actual != values.get(code):
                        failures.add(by_code[code])
                except Exception:
                    failures.add(by_code[code])
                finally:
                    _errors.reset(token)
            outcome = check.compare(account, job['month'], job['row'], expected, values, failures,
                                    comparison, local, uses_signed_deductions, rounding)
            results.append(dict(job, **outcome))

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
    notes = fields.Json()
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
    gap_range = fields.Json()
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

    carried = fields.Json()
    dropped = fields.Integer()

    def _carry(self, readings):
        """Tie notes to a person, month, exact file values and source column.
        Include notes awaiting a later piece of an interrupted run.
        """
        saved = deepcopy(self.carried or {})
        for line in self.line_ids.filtered('note'):
            data = line.numbers
            notes = deepcopy(line.notes or {})
            for k in data['roots']:
                ref = self.draft_id.account.get(k, {}).get('sources', {}).get(line.month, k)
                if not line.notes:
                    notes[ref] = dict(text=line.note, user=line.noted_by.id)
                if ref in notes and 'difference' not in notes[ref]:
                    notes[ref]['difference'] = check.difference(data, k)
            saved['%s/%s' % (line.month, line.employee_id.id)] = dict(digest=data.get('digest'), notes=notes)
        if not saved:
            return {}, 0
        kept = {}
        for reading in readings:
            rows, matches = self.plan_id._verified_rows(reading)
            month = reading.upload_id.pay_month.isoformat()[:7]
            for p in rows:
                key = '%s/%s' % (month, matches.get(str(p['row'])))
                if key in saved and saved[key]['digest'] == _digest(p['values']):
                    kept[key] = saved.pop(key)
        return kept, sum(len(v['notes']) for v in saved.values())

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
                         digest=_digest(p['values']), source=check.source_values(draft.account, month, p)) for p,emp in zip(selected, staff)]
            if not jobs:
                raise UserError(self.env._('The staff list changed. Check matches again.'))
            results = _evaluate(draft, jobs)
            # Never move these writes into the temporary engine transaction.
            if initial:
                run = self.create(initial)
            carried, dropped, batch = deepcopy(run.carried or {}), run.dropped, []
            rounding = draft.plan_id.company_id.currency_id.rounding
            for r in results:
                old = carried.pop('%s/%s' % (month, r['employee']), {}).get('notes', {})
                notes = {}
                for k in r['roots']:
                    ref = draft.account.get(k, {}).get('sources', {}).get(month, k)
                    if ref in old:
                        prior = old[ref]
                        if check.same_difference(prior.get('difference'), check.difference(r, k),
                                                 draft.account.get(k, {}), rounding):
                            # Keep the original signed gap. Many small changes
                            # must not move a note far from what was reviewed.
                            notes[ref] = old.pop(ref)
                dropped += len(old)
                settled = notes and len(notes) == len(r['roots']) and not r['errors'] and r['complete']
                batch.append(dict(replay_id=run.id, employee_id=r['employee'], row=r['row'], month=month,
                    numbers=r, notes=notes, note='\n'.join(n['text'] for n in notes.values()),
                    noted_by=next(iter(notes.values()))['user'] if notes else False,
                    state='match' if r['matched'] else 'exception' if settled else 'differs'))
            if batch:
                self.env['pb.cs.pay.replay.line'].create(batch)
            errors, pending = set(run.errors or []), set(run.pending or [])
            for r in results:
                matched = set(r['typed_matches'])
                if stats['checked']:
                    matched.intersection_update(stats.get('typedMatches', ()))
                stats['typedMatches'] = sorted(matched)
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
            run.write(dict(months=months, carried=carried, dropped=dropped, errors=sorted(errors), pending=sorted(pending),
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
                numbers->'partial', numbers->'roots', coalesce(numbers->'isolated'->%s::text, numbers->'pairs'->%s::text),
                (SELECT jsonb_object_agg(k,v) FROM jsonb_each(numbers->'source') AS src(k,v)
                 WHERE k = ANY(%s))
                FROM pb_cs_pay_replay_line WHERE replay_id = %s ORDER BY id""", [key, key, keys, run.id])
            lines = [dict(id=i, employee=e, month=m, row=n, partial=p, roots=roots,
                          pairs={key:pair} if pair else {}, source=source or {})
                     for i,e,m,n,p,roots,pair,source in self.env.cr.fetchall() if not months[m].get('excluded')]
            account = deepcopy(draft.account)
            if key in account:
                rounding = draft.plan_id.company_id.currency_id.rounding
                account[key]['tolerance'] = check.tolerance(account[key], comparison, rounding)
                account[key]['rounding_unit'] = dict(hours=.0001, percentage=.0001, integer=1).get(
                    account[key].get('number_format'),rounding)
            for group in check.causes(key, lines, account, pay_fit, pay_scheme):
                self.env['pb.cs.pay.replay.cause'].create(dict(group, replay_id=run.id))
            run.pending = rest
            if rest:
                return run
        run.done = True
        run._checklist()
        return run

    def _checklist(self):
        self.env['pb.cs.pay.replay.line'].flush_model()
        self.env.cr.execute("""SELECT month, employee_id, state, coalesce(note,'') <> '',
            numbers->'errors', numbers->'complete' FROM pb_cs_pay_replay_line WHERE replay_id = %s""", [self.id])
        months = deepcopy(self.months)
        for m in months.values():
            m.update(notes=0, left=0, matched=0)
        errors, states, complete = set(), [], True
        for month, person, state, noted, failed, ok in self.env.cr.fetchall():
            m = months[month]
            m['matched'] += int(state == 'match')
            m['notes'] += int(state == 'exception' and noted)
            m['left'] += int(state != 'match' and not (state == 'exception' and noted))
            if not m.get('excluded'):
                states.append((person,state,noted))
                errors.update(failed or [])
                complete &= bool(ok)
        active = [m for m in months.values() if not m.get('excluded')]
        count = sum(m['unreviewed'] for m in active)
        result = check.checklist(states, len(active), count, errors,
                                 complete and len(states) == sum(m['total'] for m in active))
        result['leftMonths'] = sum(bool(m['left']) for m in active)
        self.write(dict(months=months, errors=sorted(errors), checklist=result))

    def _month(self, month, reason):
        months = deepcopy(self.months)
        if not self.done or not isinstance(month, str) or month not in months or (
                reason is not None and (not isinstance(reason, str) or not reason.strip()
                or len(reason) > 500 or '\x00' in reason)):
            raise UserError(self.env._('Choose a month and give a short reason.'))
        months[month]['excluded'] = reason.strip() if reason else False
        if not any(m['total'] and not m.get('excluded') for m in months.values()):
            raise UserError(self.env._('Keep at least one month in the check.'))
        self.cause_ids.unlink()
        self.env.cr.execute("""SELECT DISTINCT jsonb_array_elements_text(numbers->'roots')
            FROM pb_cs_pay_replay_line WHERE replay_id = %s""", [self.id])
        keys = sorted(k for k, in self.env.cr.fetchall())
        self.write(dict(months=months, done=not keys, pending=keys))
        self._checklist()

    def _summary(self):
        account = self.draft_id.account
        names = dict(gross=self.env._('Gross pay'), deductions=self.env._('Total deductions'), net=self.env._('Net pay'))
        names.update({k:i['label'] for k,i in account.items()})
        labels = dict(pasted=self.env._('Your file used typed amounts that month.'),
                      different=self.env._('A different formula in your file'), typed=self.env._('Typed by hand in your file'), partial=self.env._('Part of a month'),
                      round=self.env._('Rounding'), limit=self.env._('A limit'), unknown=self.env._('Not explained'))
        causes = []
        replies = self.env['pb.cs.pay.ask'].search([('draft_id','=',self.draft_id.id),
            ('kind','=','typed'), ('answer','!=',False)]) if self.done else []
        noted = {l.id:l for l in self.env['pb.cs.pay.replay.line'].search(
            [('replay_id','=',self.id), ('note','!=',False)])} if self.done else {}
        for c in self.cause_ids if self.done else []:
            groups = {}
            remaining = len(c.members)
            for line_id in c.members:
                line = noted.get(line_id)
                if not line:
                    continue
                ref = account.get(c.component, {}).get('sources', {}).get(line.month, c.component)
                note = (line.notes or {}).get(ref)
                if note:
                    remaining -= 1
                    group = _note_group(note)
                    if group not in groups:
                        when = fields.Datetime.to_datetime(note.get('when')) or line.write_date
                        groups[group] = dict(key=group, text=note['text'], when=_when(self.env,when),
                            who=self.env['res.users'].browse(note['user']).name, people=set())
                    groups[group]['people'].add(line.employee_id.id)
            for group in groups.values():
                group['count'] = len(group.pop('people'))
            words = ''
            if c.fix:
                words = self.draft_id._words(dict(account[c.component], formula=c.fix['formula'], bands=None), account)
            causes.append(dict(id=c.id, saved=list(groups.values()), remaining=remaining, replies=[q.answer for q in replies if c.kind == 'typed'
                                and q.component == c.component and q.month in c.months],
                               column=names[c.component], reason=labels[c.kind], people=c.people,
                               fromMonth=(c.fix or {}).get('from_month'), untilMonth=(c.fix or {}).get('until_month'),
                               months=c.months, range=c.gap_range if c.people > 1 else [], typical=c.typical if c.people > 1 else None, fix=words, kind=c.kind))
        months = []
        for month, stats in sorted(self.months.items(), reverse=True):
            totals = []
            for key in check.TOTALS:
                a,b,n,x,y = stats['totals'].get(key, [0]*5)
                show = n == stats['total'] and n > 1 and x != 1 and y != 1
                totals.append(dict(name=names[key], derived=key == 'deductions' and not any(
                    i.get('total') == key and month in i['sources'] for i in account.values()), file=a if show else None, rebuilt=b if show else None))
            matches = [names[k] for k in stats.get('typedMatches', ())] if self.done and not stats.get('excluded') else []
            months.append(dict(stats, month=month, totals=totals, typedMatches=matches))
        return dict(id=self.id, dropped=self.dropped, months=months, done=self.done, causes=causes, checklist=self.checklist,
                    errors=[names[k] for k in self.errors or []], grouping=bool(self.pending and all(
                        m['total'] == m['checked'] for m in months)))

    def _cause_action(self, action, cause_id, line_id, note, offset):
        cause = self.cause_ids.filtered(lambda c: c.id == cause_id and type(cause_id) is int)
        if not self.done or not cause or type(offset) is not int or offset < 0:
            raise UserError(self.env._('Check your files again.'))
        lines = self.env['pb.cs.pay.replay.line']
        def reference(line):
            return self.draft_id.account.get(cause.component, {}).get('sources', {}).get(line.month, cause.component)

        if action in ('exception', 'bulk', 'edit_note', 'remove_note'):
            bulk = action == 'bulk'
            group = action in ('edit_note', 'remove_note')
            if ((bulk and cause.kind != 'typed') or
                    (not bulk and not group and (type(line_id) is not int or line_id not in cause.members)) or
                    (action != 'remove_note' and (not isinstance(note, str) or not note.strip()
                                                  or len(note) > 500 or '\x00' in note))):
                raise UserError(self.env._('Write a short reason for this exception.'))
            selected = lines.browse(cause.members if bulk or group else [line_id]).exists()
            if group:
                selected = selected.filtered(lambda l: reference(l) in (l.notes or {}) and
                                             _note_group(l.notes[reference(l)]) == line_id)
            if not selected or any(l.replay_id != self or l.numbers['errors'] or not l.numbers['complete']
                                   or l.employee_id.company_id != self.plan_id.company_id for l in selected):
                raise UserError(self.env._('Check your files again.'))
            # One save has one timestamp, even when it spans many rows.
            when = fields.Datetime.to_string(fields.Datetime.now())
            for line in selected:
                notes = dict(line.notes or {})
                if bulk and reference(line) in notes:
                    continue
                if action == 'remove_note':
                    notes.pop(reference(line))
                else:
                    notes[reference(line)] = dict(text=note.strip(), user=self.env.uid,
                        when=when, difference=check.difference(line.numbers, cause.component))
                line.write(dict(state='exception' if len(notes) == len(line.numbers['roots']) else 'differs',
                                notes=notes, note='\n'.join(n['text'] for n in notes.values()), noted_by=self.env.uid if notes else False))
            self._checklist()
            if group or bulk:
                return {}
        if action in ('cause', 'exception'):
            details = []
            for l in lines.browse(cause.members[offset:offset+50]).exists():
                if l.replay_id == self and l.employee_id.company_id == self.plan_id.company_id:
                    a,b = l.numbers.get('isolated', {}).get(cause.component, l.numbers['pairs'][cause.component])
                    details.append(dict(id=l.id, name=l.employee_id.name, month=l.month, file=a, rebuilt=b,
                                        note=(l.notes or {}).get(reference(l), {}).get('text'), failed=bool(l.numbers['errors'])))
            return dict(opened=cause.id, details=details, offset=offset, more=offset+50 < len(cause.members))
        if not cause.fix:
            raise UserError(self.env._('Check your files again.'))
        draft = self.draft_id
        data = deepcopy(draft.account)
        item = data[cause.component]
        fix = cause.fix
        pay_scheme.apply_fix(item, fix)
        if action == 'use_fix':
            draft.write(dict(account=data, reviewed=True, fingerprint=_digest(data), revision=draft.revision+1))
            return dict(stale=True)
        domain = [('replay_id', '=', self.id), ('month', 'in', [m for m,v in self.months.items() if not v.get('excluded')])]
        batch = lines.search(domain, order='id', offset=offset, limit=CHUNK)
        jobs = [l.numbers for l in batch if l.month == batch[0].month]
        override = {item['code']:fix['formula']} if jobs and jobs[0]['month'] in fix['months'] else {}
        results = _evaluate(draft, jobs, override) if jobs else []
        return dict(trial=dict(next=offset+len(results), total=lines.search_count(domain),
                               matched=sum(r['matched'] for r in results),
                               failed=any(r['errors'] for r in results)))


class ReplayPlan(models.Model):
    _inherit = 'pb.cs.plan'

    def _replay_page(self, page, action='open', token=None, cause=None, line=None, note=None, offset=0, run=None,
                     month=None, discard=None):
        draft = self.pay_draft_id
        if not draft or page['stale'] or page['changed'] or page['unsupported']:
            if action != 'open':
                raise UserError(self.env._('Check and confirm the reading first.'))
            return None
        model = self.env['pb.cs.pay.replay']
        current = model.search([('plan_id', '=', self.id)])
        fingerprint = draft._replay_key()
        stale = current and (current.draft_id != draft or current.fingerprint != fingerprint)
        if action == 'open':
            return dict(stale=True) if stale else current._summary() if current else None
        continuing = (action == 'replay' and stale and type(run) is int and run == current.id
                      and current.draft_id == draft)
        if page['token'] != token and not continuing:
            raise UserError(self.env._('The draft changed. Check it again.'))
        if action in ('exclude', 'restore'):
            if stale or not current or run != current.id or action == 'exclude' and not note:
                raise UserError(self.env._('Choose a month and give a short reason.'))
            current._month(month, note if action == 'exclude' else None)
            return current._summary()
        if action in ('replay', 'recheck'):
            readings = self._pay_sources()
            carried, previous = {}, {}
            if current and (stale or action == 'recheck'):
                carried, lost = current._carry(readings)
                if lost and (type(discard) is not int or discard != lost or run != current.id):
                    return dict(id=current.id, lost=lost)
                previous = current.months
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
                if any(v['total'] and not previous.get(m, {}).get('excluded') for m,v in months.items()):
                    for m,v in months.items():
                        v['excluded'] = previous.get(m, {}).get('excluded', False)
                initial = dict(carried=carried, plan_id=self.id, draft_id=draft.id, fingerprint=fingerprint,
                               ran_by=self.env.uid, months=months)
            if initial or not current.done:
                current = current._piece(readings, draft, initial)
            return dict(current._summary(), restarted=bool(stale))
        if stale or not current or type(run) is not int or current.id != run:
            raise UserError(self.env._('Check your files again.'))
        extra = current._cause_action(action, cause, line, note, offset)
        return extra if action == 'use_fix' else dict(current._summary(), **extra)
