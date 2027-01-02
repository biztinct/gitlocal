"""Read the active company configuration. No time entries or requests are posted."""
from datetime import date, datetime, timedelta, timezone
from math import ceil

from odoo import models
from odoo.exceptions import UserError
from odoo.tools import format_date

from .setting_adapters import approval_name
from .approval_route import display_number, example_context, limit_facts, limit_samples


def edges(bands, extra=0):
    minutes = {1, 12}
    for band in bands:
        for edge in (band['minimum'], band['maximum']):
            if edge is not None:
                minutes.update((ceil(edge) - 1, ceil(edge)))
    minutes = {m for m in minutes if 0 <= m <= 1440}
    for n in range(2, 1441):
        if not extra:
            break
        if n not in minutes:
            minutes.add(n)
            extra -= 1
    return sorted(minutes)


class Cases(models.Model):
    _inherit = 'pb.cs.plan'

    def _case(self, topic, title, detail, outcome, rule):
        return dict(topic=topic, title=title, detail=detail, outcome=outcome, rule=rule)

    def _gap(self, topic, title, detail=''):
        return self._case(topic, title, detail, self.env._('No rule was given. Do you want one?'),
                          self.env._('No matching rule'))

    def _active_policy(self):
        if 'pb.attendance.policy' not in self.env:
            return None
        policy = self.env['pb.attendance.policy'].search([
            ('company_id', '=', self.company_id.id), ('state', '=', 'active')], limit=2)
        return policy if len(policy) == 1 else None

    def _bands(self, policy):
        return [dict(category=b.category, minimum=b.minimum, maximum=None if b.open_ended else b.maximum,
                     hours=b.hours, confirmed=b.confirmed, pay_late_minutes=b.pay_late_minutes)
                for b in policy.band_ids] if policy else []

    def _arrival(self, shift, bands, category, minute):
        from odoo.addons.pb_attendance_policy.engine import calculate

        start = datetime(2028, 1, 31, tzinfo=timezone.utc) + timedelta(hours=shift.template_id.start_hour)
        end = start + timedelta(hours=shift.normal_end_offset)
        breaks = [(start + timedelta(hours=a), start + timedelta(hours=a + b))
                  for a, b in shift._break_offsets() if b]
        return calculate([start + timedelta(minutes=minute), end], start, end, end, breaks, bands, category)

    def _cases_attendance(self, saved, extra):
        policy = self._active_policy()
        bands = self._bands(policy)
        rows = []
        if not policy or not policy.shift_ids:
            return [self._gap('WF-07', self.env._('Arrives 12 minutes late'))]
        for category, label in [('worker', self.env._('Worker')), ('manager', self.env._('Manager'))]:
            relevant = [b for b in bands if b['category'] == category]
            for minute in edges(relevant, extra if category == 'worker' else 0):
                shift = policy.shift_ids[0]
                title = (self.env._('Arrives %(minutes)s minutes late', minutes=minute) if minute
                         else self.env._('Arrives on time'))
                detail = '%s · %s' % (label, shift.template_id.name)
                result = self._arrival(shift, bands, category, minute)
                if 'error' in result:
                    rows.append(self._gap('WF-07', title, detail))
                    continue
                paid = round(result['normal_hours'] + result['overtime_hours'], 2)
                band = next((b for b in relevant if b['minimum'] <= minute and
                             (b['maximum'] is None or minute < b['maximum'])), None)
                rule = (self.env._('From %(start)s minutes late. Extra deduction of %(hours)s hours.',
                                   start=display_number(self.env, band['minimum']),
                                   hours=display_number(self.env, band['hours'])) if band else
                        self.env._('On time'))
                rows.append(self._case('WF-07', title, detail,
                                       self.env._('Paid time is %(hours)s hours.', hours=paid), rule))
        return rows

    def _cases_roster(self, saved, extra):
        weeks = saved.get('WF-02')
        rows = []
        if weeks and 'pb.shift.pattern' in self.env:
            for week in self.env['pb.shift.pattern'].search([
                    ('company_id', '=', self.company_id.id), ('id', 'in', weeks.records or [])]):
                slots = week._pb_slot_map()
                for offset in range(7 + extra):
                    day = date(2028, 1, 31) + timedelta(days=offset)
                    shift = slots.get(week._pb_cycle_index(day))
                    hours = (self.env._('Ends the next day') if shift and shift.is_overnight
                             else self.env._('Same day') if shift else self.env._('Day off'))
                    rows.append(self._case('WF-02', format_date(self.env, day, date_format='EEE d MMM'),
                              week.name, shift.name if shift else self.env._('No shift'), hours))
        return rows or [self._gap('WF-02', self.env._('A week that crosses into a new month'))]

    def _payday_later(self):
        payday = self.env.ref('pb_client_setup.q_py_02')
        if payday not in self._assigned_questions(False):
            return False
        reason = self._later_questions(payday).get(payday.id)
        return reason and reason['client']

    def _cases_payroll(self, saved, extra):
        if self._payday_later():
            return []
        rows = []
        proof = saved.get('PY-02') or saved.get('PY-03')
        if proof and 'pb.formula.blueprint' in self.env:
            scheme = self.env['pb.formula.blueprint'].search([
                ('company_id', '=', self.company_id.id), ('config_id.parent_branch_id', '=', False),
                ('id', 'in', proof.records or [])])
            if len(scheme) == 1:
                studio = self.env['pb.blueprint.studio']
                prefs = studio._calendar_prefs(scheme)[0]
                for m in range(1, 4 + extra):
                    month = '%04d-%02d' % (2028 + (m-1)//12, 1 + (m-1)%12)
                    data = studio._payday_preview(scheme.config_id, scheme, prefs, month)
                    if data and data.get('cutoff'):
                        rows.append(self._case('PY-02', data['month_label'] + ' ' + str(data['year']),
                            self.env._('Pay day'), data['long'],
                            self.env._('Changes close on %(day)s.', day=data['cutoff']['long'])))
        return rows or [self._gap('PY-02', self.env._('Pay day at the end of February'))]


    def _cases_leave(self, saved, extra):
        rows = []
        for key in ('LV-01', 'LV-02'):
            if key not in saved:
                continue
            kinds = self.env['hr.leave.type'].with_context(active_test=False).search([
                ('company_id', '=', self.company_id.id), ('id', 'in', saved[key].records or [])])
            for kind in kinds:
                for n in range(1, 2 + extra):
                    if not kind.active:
                        result = self.env._('This type of time off is switched off.')
                    elif kind.requires_allocation in (False, 'no'):
                        result = self.env._('No balance is needed.')
                    elif kind.pb_ls_take_ahead:
                        result = self.env._('The rule allows time off before it is earned.')
                    else:
                        result = self.env._('The person needs a balance first.')
                    rows.append(self._case(key, self.env._('Asks for %(days)s days with no balance', days=n),
                                           kind.name, result, self.env._('When time off may be taken')))
        return rows or [self._gap('LV-02', self.env._('Asks for a day off with no balance'))]

    def _cases_expenses(self, saved, extra):
        company = self.company_id
        values = []
        if 'pb_claims_paid_by' in company._fields:
            route = company.pb_claims_paid_by
            if route:
                values.append(self._case('EX-07', self.env._('A claim has been approved'),
                    self.env._('Payment'), self.env._('In the next pay run') if route == 'payrun'
                    else self.env._('By finance'), self.env._('How claims are paid')))
        if 'pb_expense_allow_over' in company._fields:
            for amount in range(1, extra + 2):
                values.append(self._case('EX-03', self.env._('Over the yearly limit by %(amount)s', amount=amount),
                    company.currency_id.name, self.env._('May go over the limit.') if company.pb_expense_allow_over else
                    self.env._('Must stay within the limit.'), self.env._('Yearly limit')))
        return values or [self._gap('EX-07', self.env._('A claim has been approved'))]

    def _cases_approvals(self, saved, extra, values_override=None):
        rows = []
        for key, item in saved.items():
            # The decision came from the reader's language. A signed comparison
            # must use the language of this run for the question title too.
            q = item.answer_id.question_id.with_env(self.env)
            if not q.process_key or not item.records or len(item.records) != 2:
                continue
            workflow = self.env['biz.approval.workflow'].search([
                ('company_id', '=', self.company_id.id), ('id', '=', item.records[0]),
                ('process_id.key', '=', q.process_key)])
            version = workflow.published_version_id
            if not version or version.id != item.records[1]:
                rows.append(self._gap(key, q.name))
                continue
            engine = self.env['biz.approval.engine']
            facts = limit_facts(self.env, engine._capabilities_of(workflow.process_id), self.company_id, q.process_key)
            # A guided route has at most one conditional step. Older routes
            # may have several thresholds on the same fact.
            conditions = [step['condition'] for step in version.definition.get('steps', [])
                          if (step.get('condition') or {}).get('op') == 'gt']
            keys = {c['fact'] for c in conditions}
            if len(keys) > 1 or not keys.issubset(facts):
                rows.append(self._gap(key, q.name))
                continue
            fact = next(iter(keys), 'amount' if 'amount' in facts else None)
            spec = facts.get(fact)
            try:
                thresholds = [self._past_approval_value(c['value'], fact, spec)
                              if isinstance(c['value'], str) else c['value'] for c in conditions]
            except (UserError, ValueError, OverflowError):
                rows.append(self._case(key, q.name, spec['label'],
                                       self.env._('We could not read the amount in this approval rule.'),
                                       self.env._('No matching rule')))
                continue
            values = {1}
            for threshold in thresholds:
                delta = self.company_id.currency_id.rounding if spec['unit'] == self.company_id.currency_id.name else 1
                values.add(threshold)
                values.update(limit_samples(threshold, delta))
            if spec:
                for i in range(extra):
                    values.add(limit_samples(max(values), 1)[1])
            # A stored title can be the name of a former or support account.
            named = {step['key']: ' + '.join(approval_name(self.env, self.company_id, uid)
                                             for uid in step['who'].get('user_ids', []))
                     for step in version.definition['steps'] if step.get('who', {}).get('mode') == 'people'}
            if values_override is not None:
                # Resolve the published fact first. Its currency may differ from
                # the company's, for example on a foreign pay scheme.
                values = {self._past_approval_value(raw, fact, spec) for raw in values_override}
            for number in sorted(values):
                ctx = example_context(self.company_id, q.process_key, fact, number, spec and spec['unit'])
                preview = engine.preview(version.id, ctx)
                names = [named.get(s['key'], s['title']) for s in preview['steps']
                         if s['included'] and s['kind'] == 'approve']
                result = ' → '.join(names) or self.env._('No approval step applies.')
                if preview['level'] == 'block':
                    result += ' ' + self.env._('Check who can approve this request.')
                detail = ('%s · %s %s' % (spec['label'], display_number(self.env, number), spec['unit']) if spec
                          else self.env._('Approval steps'))
                rows.append(self._case(key, q.name, detail, result, self.env._('Published approval steps')))
        if values_override is None:
            questions = self._question_scope(False).filtered(lambda q: q.adapter_key == 'approval_path')
            answers = self.env['pb.cs.answer'].search([
                ('plan_id', '=', self.id), ('question_id', 'in', questions.ids), ('state', '=', 'answered')])
            decisions = answers._requirements_by_answer()
            kept = answers.filtered(lambda a: a.question_id._pack().no_change(
                a._guided_value(decisions[a.id]))).sorted(lambda a: a.question_id.sequence)
            if kept:
                rows.append(self._case(kept[0].question_id.bank_key, self.env._('Who approves what'),
                                       self.env._('Keep what is set now'),
                                       self.env._('%(count)s requests: no change', count=len(kept)),
                                       self.env._('No change')))
        return rows or [self._gap('AP-17', self.env._('A request needs approval'))]
