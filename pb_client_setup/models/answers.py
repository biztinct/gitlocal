import base64

from markupsafe import Markup

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools import email_normalize

from .question_editor import LATE


class SetupAnswer(models.Model):
    _name = 'pb.cs.answer'
    _description = 'Client answer'
    _rec_name = 'question_id'

    plan_id = fields.Many2one('pb.cs.plan', required=True, ondelete='cascade', index=True)
    question_id = fields.Many2one('pb.cs.question', required=True, ondelete='restrict', index=True)
    state = fields.Selection([('open', 'Not answered'), ('answered', 'Answered'), ('talk', 'To talk through'),
                              ('passed', 'With a colleague'), ('skipped', 'Not relevant')], default='open', required=True)
    value = fields.Json()
    clarification = fields.Text()
    clarification_revision = fields.Integer()

    def _explanation(self):
        self.ensure_one()
        value = self.value or {}
        q = self.question_id
        words = value.get('words') if q.shape == 'words' or value.get('choice') == 'other' else (
            '\n'.join(q._summary({'rows': [row]}) for row in value.get('rows', [])) or q._summary(value))
        if q.editor in ('late', 'shifts') and value.get('rows'):
            from .setting_adapters import adapter_for
            adapter = adapter_for(self.env, q)
            if adapter:
                words = adapter.preview(value)
        return '\n'.join(filter(None, (words, self.clarification if self.clarification_revision == self.revision else '')))

    revision = fields.Integer(default=0)
    answered_by = fields.Many2one('res.users', ondelete='restrict')
    delegated_to = fields.Many2one('pb.cs.contact', ondelete='restrict')
    file_ids = fields.One2many('pb.cs.answer.file', 'answer_id')
    active = fields.Boolean(default=True, required=True)
    prior_answer_id = fields.Many2one('pb.cs.answer', ondelete='restrict', groups='base.group_system')
    passed_by = fields.Many2one('res.users', ondelete='restrict')
    _once = models.Constraint('unique(plan_id, question_id, active)', 'There is already an answer to this question.')


class AnswerFile(models.Model):
    _name = 'pb.cs.answer.file'
    _description = 'File for a question'
    _order = 'id'

    answer_id = fields.Many2one('pb.cs.answer', required=True, ondelete='cascade', index=True)
    name = fields.Char(required=True)
    attachment_id = fields.Many2one('ir.attachment', required=True, ondelete='restrict')
    added_by = fields.Many2one('res.users', required=True, ondelete='restrict')


class SetupAnswers(models.Model):
    _inherit = 'pb.cs.plan'

    @api.model
    def _answer_actor(self):
        """Resolve identity before accessing any records with elevated permissions."""
        user = self.env.user
        if user._has_group('pb_client_setup.group_cs_client') and user.share:
            person = self.env['pb.cs.contact'].sudo().search([
                ('user_id', '=', user.id), ('plan_id.company_id', '=', user.sudo().company_id.id)], limit=1)
            if person:
                return person.plan_id.with_context(active_test=True), person
        elif not user.share:
            # Use the same company and staff checks as the review screen. Editing
            # answers does not require reassigning the plan or impersonating a client.
            plan = self._review_plan()
            if plan:
                return plan.with_context(active_test=True), self.env['pb.cs.contact']
        raise AccessError(self.env._('You do not have a question to answer on this plan.'))

    def _question_scope(self, person):
        self.ensure_one()
        enabled = self.area_ids.filtered('enabled')
        questions = self.env['pb.cs.question']._in_plan(self, enabled.area_id) - self.omitted_ids
        if person and person != self.main_contact_id:
            assigned = enabled.filtered(lambda row: row.owner_id == person and self.mode == 'client').area_id
            own = questions.filtered(lambda q: q.area_id in assigned)
            shares = self.env['pb.cs.answer'].search([('plan_id', '=', self.id), ('delegated_to', '=', person.id),
                                                      ('question_id', 'in', questions.ids)])
            return own | shares.question_id
        return questions

    @api.model
    def _answer_for(self, key, *, changing=False):
        plan, person = self._answer_actor()
        if changing:
            if not key:
                raise UserError(self.env._('Choose a question first.'))
            if plan._is_live():
                raise UserError(self.env._('This company is already live. You can read its answers.'))
            plan._lock_for_change()
        questions = plan._question_scope(person)
        question = questions.filtered(lambda q: q.id == key) if key else questions[:1]
        if key and not question:
            raise AccessError(self.env._('This question is not assigned to you.'))
        answer = plan.env['pb.cs.answer'].search([('plan_id', '=', plan.id), ('question_id', '=', question.id)], limit=1) if question else plan.env['pb.cs.answer']
        if changing and person and plan.mode == 'analyst' and answer.delegated_to != person:
            raise AccessError(self.env._('Your analyst is filling in this plan.'))
        if changing and answer.delegated_to and answer.delegated_to != person:
            raise UserError(self.env._('Your colleague is answering this question.'))
        return plan, person, questions, question, answer

    @api.model
    def _save_answer(self, key, revision, action, payload=None):
        plan, person, questions, question, answer = self._answer_for(key, changing=True)
        if not question:
            raise UserError(self.env._('Choose a question first.'))
        if revision != (answer.revision or 0):
            raise UserError(self.env._('Someone has changed this answer. Open it again to see their changes.'))
        if answer.state == 'skipped' and action not in ('skip', 'restore'):
            raise UserError(self.env._('Put this question back before changing its answer.'))
        vals = {'revision': answer.revision + 1, 'answered_by': self.env.uid}
        if answer.clarification and answer.clarification_revision == answer.revision:
            vals['clarification_revision'] = vals['revision']
        if action == 'save':
            value = question._clean_answer(payload or {})
            vals.update(value=value, state='answered' if value or answer.file_ids else 'open')
        elif action == 'clarify':
            words = payload.get('words') if isinstance(payload, dict) else None
            if not isinstance(words, str) or (not words.strip() and not answer.clarification) or len(words) > 12000 or '\x00' in words:
                raise UserError(self.env._('Enter up to 12,000 characters.'))
            vals.update(clarification=words.strip(), clarification_revision=vals['revision'],
                        state='answered' if answer.value or answer.file_ids else ('talk' if words.strip() else 'open'))
        elif action == 'talk':
            vals['state'] = 'talk'
        elif action == 'skip':
            vals['state'] = 'skipped'
        elif action == 'restore':
            vals['state'] = 'answered' if answer.value or answer.file_ids else 'open'
        else:
            raise UserError(self.env._('Choose an action for this question.'))
        if answer:
            answer.write(vals)
        else:
            answer = plan.env['pb.cs.answer'].create(dict(vals, plan_id=plan.id, question_id=question.id))
        return answer

    @api.model
    def _pass_question(self, key, revision, recipient_id, name, email):
        plan, person, questions, question, answer = self._answer_for(key, changing=True)
        if revision != (answer.revision or 0):
            raise UserError(self.env._('Someone has changed this answer. Open it again to see their changes.'))
        if answer.delegated_to or answer.state == 'skipped':
            raise UserError(self.env._('This question cannot be passed on now.'))
        if recipient_id:
            recipient = plan.contact_ids.filtered(lambda contact: contact.id == recipient_id)
        else:
            address = email_normalize(email or '')
            name = (name or '').strip()
            if not address or not name or len(name) > 150 or len(address) > 254:
                raise UserError(self.env._('Enter a name and a valid work email.'))
            recipient = plan.contact_ids.filtered(lambda contact: contact.email.lower() == address.lower())
            if not recipient:
                recipient = plan.env['pb.cs.contact'].create({'plan_id': plan.id, 'name': name, 'email': address})
        if not recipient or recipient == person:
            raise UserError(self.env._('Choose a colleague for this question.'))
        destination = '/client-setup/answers?question=%s' % question.id
        if not recipient.user_id:
            link = recipient._make_sign_in(destination)
            recipient.invited_at = fields.Datetime.now()
        else:
            if not recipient.user_id.active or not recipient.user_id.share or not recipient.user_id._has_group('pb_client_setup.group_cs_client'):
                raise UserError(self.env._('This person needs a client set-up sign-in.'))
            link = plan.company_id.get_base_url().rstrip('/') + destination
        translated = plan.with_context(lang=recipient.user_id.lang).env
        prompt = question.with_context(lang=recipient.user_id.lang).name
        body = Markup('<p>%s</p><p>%s</p><p><a href="%s">%s</a></p>') % (
            translated._('A colleague asked you to answer this question for %(company)s.', company=plan.company_id.name),
            prompt, link, translated._('Open the question'))
        plan.env['mail.mail'].create({'subject': translated._('A set-up question for you'),
                                      'email_to': recipient.email, 'body_html': body, 'auto_delete': True})
        vals = {'plan_id': plan.id, 'question_id': question.id, 'delegated_to': recipient.id,
                'passed_by': self.env.uid, 'state': 'passed', 'revision': (answer.revision or 0) + 1}
        # Keep the earlier files on their original private record. Every view of
        # the current answer, including summaries and calculations, starts clean.
        if answer:
            answer.active = False
            # INSERT checks the unique active answer before the ORM's deferred
            # updates would otherwise reach the database.
            answer.flush_recordset(['active'])
            vals['prior_answer_id'] = answer.id
        plan.env['pb.cs.answer'].create(vals)

    @api.model
    def _copy_leave_steps(self, key, revision):
        plan, person, questions, current, current_answer = self._answer_for(key, changing=True)
        if not current or current.shape != 'path' or revision != (current_answer.revision or 0):
            raise UserError(self.env._('Open the question again before copying the steps.'))
        if current_answer.delegated_to:
            raise AccessError(self.env._('You can answer this question on its own.'))
        requests = questions.filtered('process_key')
        leave = requests.filtered(lambda q: q.process_key == 'leave')
        answers = plan.env['pb.cs.answer'].search([('plan_id', '=', plan.id), ('question_id', 'in', requests.ids)])
        source = answers.filtered(lambda a: a.question_id == leave and a.state == 'answered')
        if not source or not (source.value or {}).get('rows'):
            raise UserError(self.env._('Answer the time off approval question first.'))
        saved = {a.question_id.id: a for a in answers}
        for question in requests - leave:
            answer = saved.get(question.id)
            if answer and (answer.state in ('skipped', 'passed') or answer.delegated_to):
                continue
            if not answer:
                answer = plan.env['pb.cs.answer'].create({'plan_id': plan.id, 'question_id': question.id})
            answer.write({'value': source.value, 'state': 'answered', 'answered_by': self.env.uid,
                          'revision': answer.revision + 1})

    @api.model
    def _attach_answer_file(self, key, revision, name, content):
        if not content or len(content) > 10 * 1024 * 1024:
            raise UserError(self.env._('Choose a file with some content, up to 10 MB.'))
        filename = str(name or '').replace('\\', '/').split('/')[-1].strip()
        if not filename or any(ord(char) < 32 for char in filename):
            raise UserError(self.env._('Give the file a name and try again.'))
        plan, person, questions, question, answer = self._answer_for(key, changing=True)
        if not question or revision != (answer.revision or 0):
            raise UserError(self.env._('Open the question again before adding your file.'))
        if answer.state == 'skipped':
            raise UserError(self.env._('Put this question back before changing its answer.'))
        if not answer:
            answer = plan.env['pb.cs.answer'].create({'plan_id': plan.id, 'question_id': question.id})
        attachment = plan.env['ir.attachment'].create({'name': filename[:240], 'res_model': 'pb.cs.answer',
                                                        'res_id': answer.id, 'public': False,
                                                        'datas': base64.b64encode(content)})
        plan.env['pb.cs.answer.file'].create({'answer_id': answer.id, 'attachment_id': attachment.id,
                                              'name': attachment.name, 'added_by': self.env.uid})
        changes = {'state': 'answered', 'revision': answer.revision + 1, 'answered_by': self.env.uid}
        if answer.clarification and answer.clarification_revision == answer.revision:
            changes['clarification_revision'] = changes['revision']
        answer.write(changes)
        return answer


    def _worked_example(self, question, by_question):
        if question.editor not in ('shifts', 'late'):
            answer = by_question.get(question.id)
            text = question._summary(answer.value or {}) if answer else ''
            title = self.env._('How it will run') if question.shape == 'path' else self.env._('What it means')
            return {'title': title, 'text': text or self.env._('Add your answer to see it here.')}
        from datetime import date, datetime, time, timedelta, timezone

        card = {'title': self.env._('A day under your rules'),
                'text': self.env._('Add a shift and a late-arrival rule to see the paid time.')}
        if 'pb.attendance.policy' not in self.env:
            card['text'] = self.env._('Attendance calculations are not available for this company.')
            return card
        from odoo.addons.pb_attendance_policy.engine import calculate

        editors = {row.question_id.editor: row.value.get('rows', []) for row in by_question.values()
                   if row.value and row.state not in ('skipped', 'passed') and row.question_id.editor}
        if not editors.get('shifts') or not editors.get('late'):
            return card
        shift = editors['shifts'][0]
        try:
            start = datetime.combine(date(2000, 1, 3), time.fromisoformat(shift['start']), tzinfo=timezone.utc)
            end = datetime.combine(start.date(), time.fromisoformat(shift['end']), tzinfo=timezone.utc)
            if end <= start:
                end += timedelta(days=1)
            length = int(shift.get('break') or 0)
            if length < 0 or length >= (end - start).total_seconds() / 60:
                return card
            middle = start + (end - start) / 2
            break_end = middle + timedelta(minutes=length / 2)
            break_start = break_end - timedelta(minutes=length)
            matching = [rule for rule in editors['late'] if rule.get('who') in ('all', 'worker')
                        and int(rule.get('from') or 0) <= 12
                        and (not rule.get('to') or 12 <= int(rule['to']))]
        except (ValueError, KeyError, TypeError, OverflowError):
            return card
        if not matching:
            card['text'] = self.env._('No rule covers 12 minutes late, so nothing happens.')
            return card
        if len(matching) != 1:
            card['text'] = self.env._('Two rules cover this arrival. Choose which one should apply.')
            return card
        outcome = matching[0]['outcome']
        if outcome == 'bonus':
            card['text'] = self.env._('The rule says the attendance bonus is lost. Your administrator will check it.')
            return card
        hours = {'none': 0, 'minutes': 0, 'half_hour': .5, 'hour': 1, 'four_hours': 4}[outcome]
        result = calculate([start + timedelta(minutes=12), end], start, end, end,
                           [(break_start, break_end)] if length else [],
                           [{'category': 'worker', 'minimum': 0, 'maximum': None, 'confirmed': True,
                             'hours': hours, 'pay_late_minutes': outcome != 'minutes'}], 'worker')
        if 'error' not in result:
            card['text'] = self.env._(
                'Linh clocks in at %(arrival)s, 12 minutes late, and leaves at %(end)s. '
                'The rule for this arrival is “%(rule)s”. Paid time: %(hours)s hours.',
                arrival=(start + timedelta(minutes=12)).strftime('%H:%M'), end=end.strftime('%H:%M'),
                rule=self.env._(dict(LATE)[outcome]),
                hours=round(result['normal_hours'] + result['overtime_hours'], 2))
        return card
