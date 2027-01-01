"""A live plan is a record of decisions. Only the normal settings screens apply changes."""
import hashlib
import json

from markupsafe import Markup

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError

from ..credentials import check_credentials
from .setting_adapters import adapter_for


class FollowUp(models.Model):
    _name = 'pb.cs.followup'
    _description = 'Question history after launch'
    _order = 'id desc'

    plan_id = fields.Many2one('pb.cs.plan', required=True, index=True, ondelete='cascade')
    question_id = fields.Many2one('pb.cs.question', required=True, index=True, ondelete='restrict')
    actor_id = fields.Many2one('res.users', required=True, ondelete='restrict')
    kind = fields.Char(required=True)
    text = fields.Text()
    reason = fields.Text()
    effective = fields.Date()
    next_review = fields.Date()
    baseline = fields.Char()
    current = fields.Text()


class Ongoing(models.Model):
    _inherit = 'pb.cs.plan'

    def _known_values(self):
        c = self.company_id
        def join(values):
            return ' · '.join(str(v) for v in values if v)
        # Never treat a default as an instruction. Keep booleans distinct from missing fields.
        values = {
            'CO-01': join([c.name, c.vat, c.company_registry]),
            'CO-02': join([c.street, c.street2, c.city, c.state_id.name, c.zip, c.country_id.name]),
            'CO-03': join([c.phone, c.email, c.website]),
        }
        if 'hr.payslip.run' in self.env:
            runs = self.env['hr.payslip.run'].with_context(pb_review_pct=None)
            if hasattr(runs, 'pb_review_change_pct'):
                values['PY-12'] = '%g%%' % runs.pb_review_change_pct()
        # Use only company-specific lists. Never expose people, pay amounts or credentials.
        domain = [('company_id', '=', c.id)]
        def clock(hour):
            minutes = round(hour * 60)
            return '%02d:%02d' % divmod(minutes, 60)
        if 'hr.shift.template' in self.env:
            shifts = self.env['hr.shift.template'].sudo().search(domain, order='id')
            values['WF-01'] = join(['%s (%s–%s)' % (s.name, clock(s.start_hour), clock(s.end_hour))
                                    for s in shifts])
        if 'hr.leave.type' in self.env:
            kinds = self.env['hr.leave.type'].sudo().search(domain, order='id')
            values['LV-02'] = join(kinds.mapped('name'))
        if 'pb_claims_paid_by' in c._fields:
            values['EX-07'] = {'finance': self.env._('By finance'), 'payrun': self.env._('In the next pay run')}.get(c.pb_claims_paid_by)
        if 'pb_expense_allow_over' in c._fields:
            values['EX-03'] = self.env._('Yes') if c.pb_expense_allow_over else self.env._('No')
        return values

    def _event_labels(self):
        return {'answer': self.env._('Answer supplied'), 'request': self.env._('Change requested'),
                'confirm': self.env._('Confirmed'), 'complete': self.env._('Reviewed in Settings'),
                'reopen': self.env._('Reopened'), 'skip': self.env._('Not relevant'),
                'review': self.env._('Review requested'), 'sign': self.env._('Signed off')}

    def _progress(self, questions):
        self.ensure_one()
        domain = [('plan_id', '=', self.id), ('question_id', 'in', questions.ids)]
        answers = {a.question_id.id: a for a in self.env['pb.cs.answer'].search(domain)}
        events = self.env['pb.cs.followup'].sudo().search(domain).grouped('question_id')
        known = self._known_values()
        canonical = self.with_context(lang='en_US')._known_values()
        today = fields.Date.context_today(self)
        labels = dict(open=self.env._('Unanswered'), configured=self.env._('Check current value'),
                      pending=self.env._('Needs review'), done=self.env._('Completed'),
                      skipped=self.env._('Not relevant'), changed=self.env._('Setting changed'),
                      due=self.env._('Review due'), answered=self.env._('Answered'))
        result = {}
        for q in questions:
            a = answers.get(q.id)
            history = events.get(q, self.env['pb.cs.followup'].sudo())
            last = history[:1]
            current = known.get(q.bank_key) or ''
            raw = canonical.get(q.bank_key) or ''
            fingerprint = hashlib.sha256(raw.encode()).hexdigest()
            state = 'configured' if current else 'open'
            if a and a.state in ('answered', 'skipped', 'passed'):
                state = {'skipped': 'skipped', 'answered': 'answered', 'passed': 'pending'}[a.state]
            if last:
                state = {'answer': 'pending', 'request': 'pending', 'skip': 'skipped', 'review': 'due',
                         'reopen': 'open', 'complete': 'done', 'confirm': 'done', 'sign': 'done'}[last.kind]
                if state == 'done' and last.next_review and last.next_review <= today:
                    state = 'due'
                if last.baseline and last.baseline != fingerprint and state in ('done', 'due'):
                    state = 'changed'
            token = hashlib.sha256(json.dumps([self.id, q.id, a.id if a else 0,
                a.revision if a else 0, last.id, fingerprint, state]).encode()).hexdigest()
            result[q.id] = dict(status=state, label=labels[state], current=current, fingerprint=fingerprint,
                                history=history, token=token, last=last, answer=a, signed=bool(
                                    last.kind == 'sign' and state == 'done'))
        return result

    def _live_topics(self, topics):
        ids = [item['id'] for t in topics for item in t['questions']]
        qs = self.env['pb.cs.question'].browse(ids)
        status = self._progress(qs)
        by_id = {q.id: q for q in qs}
        targets = {}
        for topic in topics:
            for item in topic['questions']:
                q = by_id[item['id']]
                progress = status[q.id]
                adapter = adapter_for(self.env, q)
                link = adapter.link() if adapter else self._manual_link(q)
                target = link.get('action')
                if target and target not in targets:
                    targets[target] = bool(self.env.ref(target, raise_if_not_found=False))
                if (target == 'pb_statutory.action_pb_statutory' and targets.get(target)
                        and ('hr.payroll.tax.table' not in self.env
                             or not self.env['hr.payroll.tax.table'].has_access('read'))):
                    link['denied'] = True
                item.update(status=progress['status'], label=progress['label'], current=progress['current'],
                            signed=progress['signed'], link=link if targets.get(target) else None,
                            new=bool(q.create_date and q.create_date > self.create_date and not progress['last']
                                     and not progress['answer']))
            active = [x for x in topic['questions'] if not x['removed']]
            topic['signed'] = bool(active) and all(x['signed'] or x['status'] == 'skipped' for x in active)

    def _live_todo(self, questions, progress):
        # A requested review or a changed setting always needs attention, even in Can wait.
        return [q.id for q in questions if progress[q.id]['status'] in ('due', 'changed')
                or (q._answer_band()[0] != 'later' and progress[q.id]['status'] in ('open', 'configured'))]

    def _welcome_progress(self, person):
        if not self._is_live():
            return {'live': False}
        qs = self._question_scope(person).sorted(lambda q: q._answer_order())
        status = self._progress(qs)
        todo = self._live_todo(qs, status)
        prior = [q.id for q in qs if status[q.id]['status'] in ('answered', 'done', 'pending')]
        return dict(live=True, left=len(todo), first=todo[0] if todo else False,
                    prior=prior[0] if prior else False)

    def _record_followup(self, question, kind, **values):
        self.env['pb.cs.followup'].sudo().create(dict(plan_id=self.id, question_id=question.id,
            actor_id=self.env.uid, kind=kind, **values))

    def _review_area(self, key):
        qs = self._question_scope(False).filtered(lambda q: q.area_id.id == key)
        if not qs:
            raise UserError(self.env._('Choose a topic with questions.'))
        area = self.area_ids.filtered(lambda row: row.area_id.id == key)
        area.review_round += 1
        statuses = self._progress(qs)
        for q in qs:
            if statuses[q.id]['status'] in ('answered', 'done', 'configured', 'changed'):
                self._record_followup(q, 'review')

    def _remind_people(self):
        recipients = self.main_contact_id | self.area_ids.filtered('enabled').owner_id
        recipients = recipients.filtered(lambda p: p.user_id and self._welcome_progress(p)['left'])
        users = recipients.user_id if self.mode == 'client' else self.analyst_id
        if not users:
            raise UserError(self.env._('There is nobody to remind. Check invitations and open questions.'))
        for user in users:
            if not user.email:
                raise UserError(self.env._('Add a work email before sending a reminder.'))
            lang = self.with_context(lang=user.lang).env
            link = self.company_id.get_base_url().rstrip('/') + ('/client-setup' if user.share else '/client-setup/answers')
            body = Markup('<p>%s</p><a href="%s">%s</a>') % (
                lang._('Please check your questions for %(company)s.', company=self.company_id.name),
                link, lang._('Open my questions'))
            self.env['mail.mail'].sudo().create({'subject': lang._('Your Payobook questions'),
                'body_html': body, 'email_to': user.email, 'auto_delete': True})

    @api.model
    def _follow_up(self, key, token, kind, text='', reason='', effective='', next_review=''):
        plan, person, questions, q, answer = self._answer_for(key)
        if not key or not plan._is_live():
            raise AccessError(self.env._('Open a question for a live company.'))
        plan._lock_for_change()
        info = plan._progress(q)[q.id]
        if info['token'] != token:
            raise UserError(self.env._('This question changed. Open it again.'))
        admin = not self.env.user.share and self.env.user.has_group('base.group_system')
        if answer.delegated_to and answer.delegated_to != person and not admin:
            raise AccessError(self.env._('Your colleague is answering this question.'))
        if person and plan.mode == 'analyst' and person != answer.delegated_to and kind != 'sign':
            raise AccessError(self.env._('Your analyst is filling in this plan.'))
        state = info['status']
        allowed = {'request'}
        if state in ('open', 'due', 'changed', 'configured'):
            allowed |= {'answer', 'skip'}
        if state in ('answered', 'configured', 'due', 'changed') and (
                info['current'] or answer.state == 'answered' or info['history'].filtered('text')):
            allowed.add('confirm')
        if state == 'skipped' or admin:
            allowed.add('reopen')
        if admin and state in ('pending', 'answered', 'configured', 'changed', 'due'):
            allowed.add('complete')
        if person and person == plan.main_contact_id and state == 'done' and not info['signed']:
            allowed.add('sign')
        if kind not in allowed:
            raise AccessError(self.env._('Choose an available action for this question.'))
        if not all(isinstance(v, str) for v in (text, reason, effective, next_review)):
            raise UserError(self.env._('Enter your answer or proposed change.'))
        check_credentials(self.env, text, reason)
        text, reason = text.strip(), reason.strip()
        if kind in ('answer', 'request') and not text:
            raise UserError(self.env._('Enter your answer or proposed change.'))
        if kind == 'request' and not reason:
            raise UserError(self.env._('Explain why you want this change.'))
        if len(text) > 12000 or len(reason) > 2000:
            raise UserError(self.env._('Shorten your answer or reason.'))
        try:
            when = fields.Date.to_date(effective) if effective and kind == 'request' else False
            due = fields.Date.to_date(next_review) if next_review and admin and kind == 'complete' else False
        except (TypeError, ValueError):
            raise UserError(self.env._('Choose a valid date.')) from None
        if kind == 'sign':
            due = info['last'].next_review
        if due and due <= fields.Date.context_today(plan):
            raise UserError(self.env._('Choose a future review date.'))
        plan._record_followup(q, kind, text=text if kind in ('answer', 'request', 'complete') else False,
                              reason=reason if kind == 'request' else False, effective=when, next_review=due,
                              current=info['current'], baseline=info['fingerprint'])
