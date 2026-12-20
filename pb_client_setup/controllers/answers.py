import json

from odoo import http
from odoo.exceptions import AccessError, UserError
from odoo.http import request
from werkzeug.exceptions import BadRequest, Forbidden

from ..models.question_editor import APPROVERS, LATE
from ..models.setting_adapters import adapter_for


class ClientAnswers(http.Controller):
    def _start(self):
        lang = request.session.get('cs_language') or request.env.user.lang or 'en_US'
        request.update_context(lang=lang)
        return request.env['pb.cs.plan']

    def _integer(self, value):
        try:
            result = int(value or 0)
        except (TypeError, ValueError):
            raise BadRequest() from None
        if result < 0:
            raise BadRequest()
        return result

    def _response(self, values, status=200):
        return request.make_json_response(values, status=status, headers=[('Cache-Control', 'no-store')])

    @http.route('/client-setup/answers', type='http', auth='user', methods=['GET'], sitemap=False)
    def answers(self, question=None):
        return self._render_answers(question)

    def _render_answers(self, question, error='', draft=None):
        service = self._start()
        try:
            plan, person, questions, current, answer = service._answer_for(self._integer(question))
        except AccessError:
            raise Forbidden() from None
        rows = plan.env['pb.cs.answer'].search([('plan_id', '=', plan.id), ('question_id', 'in', questions.ids)])
        by_question = {row.question_id.id: row for row in rows}
        progress = plan._progress(questions) if plan._is_live() else {}
        rail = []
        theme_icons = {'shield': 'shield-check', 'banknote': 'credit-card', 'fileText': 'file-text',
                       'briefcase': 'id-card', 'graduationCap': 'book-open', 'link': 'globe'}
        for area in questions.area_id.sorted('sequence'):
            entries = []
            for q in questions.filtered(lambda q: q.area_id == area).sorted('sequence'):
                saved = by_question.get(q.id)
                entries.append({'id': q.id, 'name': q.name, 'state': saved.state if saved else 'open',
                                'status': progress[q.id]['label'] if progress else self._status(q, saved), 'example': q.example, 'detail': q.detail})
            answered = sum(progress[e['id']]['status'] in ('done', 'answered', 'pending') if progress
                           else e['state'] == 'answered' for e in entries)
            counts = (request.env._('%(done)s of %(total)s answered', done=answered, total=len(entries))
                      if answered else request.env._('%(count)s questions', count=len(entries)))
            rail.append({'name': area.name, 'icon': theme_icons.get(area.icon, area.icon),
                         'entries': entries, 'counts': counts})
        languages = plan.env['res.lang'].search([('code', 'in', ['en_US', 'vi_VN', 'id_ID'])])
        own_words = questions.filtered(lambda q: q.bank_key == 'IN-16')
        data = {'journey': plan._journey('answers', person), 'words_id': own_words.id, 'page_title': request.env._('Answers') + ' · Payobook', 'plan': plan, 'person': person, 'topics': rail, 'current': current, 'answer': answer,
                'lang': request.env.lang, 'languages': languages, 'live': plan._is_live(),
                'admin': not person and request.env.user.has_group('base.group_system'),
                'locked': plan._is_live() or bool(person and plan.mode == 'analyst' and answer.delegated_to != person) or bool(answer.delegated_to and answer.delegated_to != person),
                'with_colleague': bool(answer.delegated_to and answer.delegated_to != person),
                'colleagues': [(p.id, p.name) for p in plan.contact_ids if p != person] if not answer.delegated_to else [],
                'help_keys': ','.join(str(q.id) for q in questions), 'reader_id': request.env.uid,
                'understood': [{'id': row.question_id.id, 'text': row.question_id._summary(row.value or {}) or row.question_id.name, 'state': row.state} for row in rows
                               if row.state in ('answered', 'talk')],
                'files': answer.file_ids if answer else [], 'choices': [], 'columns': [], 'rows': [],
                'outcomes': [(k, request.env._(v)) for k, v in LATE],
                'steps': [(k, request.env._(v)) for k, v in APPROVERS]}
        prior = answer.prior_answer_id if answer and answer.passed_by.id == request.env.uid else None
        data['prior_text'] = current._summary(prior.value or {}) if prior else ''
        data['prior_files'] = prior.file_ids if prior else []
        if current and not data['live']:
            data.update(plan._read_status(person))
            data['gap'] = current._next_detail(answer.value or {})
            data['clarification'] = answer.clarification if answer and answer.clarification_revision == answer.revision else ''
            data['workbooks'] = plan._department_files(person) if current.bank_key == 'PE-01' else {}
            data['can_add'] = current.area_id in plan._line_scope(person)
            destination = adapter_for(plan.env, current)
            data['destination'] = destination.label if destination else plan._manual_link(current)['label']
            data['found'] = []
            for line in plan._written(person).filtered(lambda r: not r.confirmed and (
                    r.from_question_id == current or (not r.from_question_id and r.target_id == current))):
                adapter = adapter_for(plan.env, line.target_id) if line.target_id else None
                data['found'].append({'row': line, 'existing': bool(line.target_id == current and
                                      (answer.value or answer.file_ids)), 'preview': adapter.preview(line.proposal) if adapter else '', 'label': request.env._('Fits: %(topic)s', topic=line.target_id.name)
                    if line.target_id else {'todo': request.env._("We can't do this yet: on the to-do list"),
                    'ask': request.env._('Question for the client'),
                    'manual': request.env._('We can do this: draft ready for checking')}[line.kind]})
        if current:
            ids = [entry['id'] for topic in rail for entry in topic['entries']]
            if current.process_key:
                path_questions = questions.filtered('process_key')
                processes = plan.env['biz.approval.process'].search([('key', 'in', path_questions.mapped('process_key'))])
                names = {process.key: process.name for process in processes}
                data['paths'] = [{'id': q.id, 'name': names.get(q.process_key) or q.name,
                                  'status': self._status(q, by_question.get(q.id))}
                                 for q in path_questions.sorted('sequence') if q != current]
            at = ids.index(current.id)
            value = answer.value or {} if answer else {}
            data.update(value=value, columns=current._columns(), choices=current._choices(),
                        audiences=current._audiences(), previous=ids[at - 1] if at else False,
                        following=ids[at + 1] if at + 1 < len(ids) else False, rows=value.get('rows', []),
                        worked=plan._worked_example(current, by_question))
            if not answer and current.editor == 'shifts':
                data['rows'] = [{'name': request.env._('Day'), 'start': '07:30', 'end': '16:30', 'break': '60'},
                                {'name': request.env._('Night'), 'start': '19:30', 'end': '04:30', 'break': '60'}]
        if progress and current:
            info = progress[current.id]
            admin = data['admin']
            candidates = [i for i in ids if i != current.id and progress[i]['status'] in (
                'open', 'configured', 'changed', 'due')]
            payload = answer.value or {}
            original = current._summary(payload)
            if payload.get('rows') and current.shape != 'path':
                original = '\n'.join(current._summary({'rows': [row]}) for row in payload['rows'])
            data.update(info=info, events=plan._event_labels(), live_error=error, draft=draft or {},
                        next_open=next((i for i in candidates if ids.index(i) > at), candidates[0] if candidates else False),
                        original=original,
                        can_reply=admin or not data['with_colleague'] and not (
                            person and plan.mode == 'analyst' and answer.delegated_to != person),
                        can_sign=bool(person and person == plan.main_contact_id and info['status'] == 'done'
                                      and not info['signed'] and not data['with_colleague']))
        response = request.render('pb_client_setup.answers', data)
        response.headers['Cache-Control'] = 'no-store'
        return response

    @http.route('/client-setup/follow-up', type='http', auth='user', methods=['POST'], sitemap=False)
    def follow_up(self, question, token, kind, text='', reason='', effective='', next_review='', **kw):
        service = self._start()
        key = self._integer(question)
        try:
            with request.env.cr.savepoint():
                service._follow_up(key, token, kind, text, reason, effective, next_review)
        except AccessError:
            raise Forbidden() from None
        except UserError as exc:
            return self._render_answers(question, str(exc), dict(
                text=text[:12000], reason=reason[:2000], effective=effective[:10], next_review=next_review[:10]))
        return request.redirect_query('/client-setup/answers', query={'question': key}, code=303)

    @staticmethod
    def _status(question, answer):
        if not answer:
            return request.env._('Not answered')
        labels = {'talk': request.env._('1 to talk through'), 'passed': request.env._('With a colleague'),
                  'skipped': request.env._('Not relevant, skipped'), 'open': request.env._('Not answered')}
        if answer.state in labels:
            return labels[answer.state]
        words = question._summary(answer.value or {})
        return words if words and len(words) <= 48 else request.env._('Answered')

    @http.route('/client-setup/answers/save', type='http', auth='user', methods=['POST'], sitemap=False)
    def save(self, question, revision, action, value='{}'):
        service = self._start()
        try:
            if len(value) > 1000000:
                raise BadRequest()
            try:
                value = json.loads(value)
            except ValueError:
                raise BadRequest() from None
            with request.env.cr.savepoint():
                if action == 'copy_leave':
                    service._copy_leave_steps(self._integer(question), self._integer(revision))
                    return self._response({'reload': True})
                row = service._save_answer(self._integer(question), self._integer(revision), action, value)
                plan, person, questions, q, current = service._answer_for(row.question_id.id)
                visible = plan.env['pb.cs.answer'].search([('plan_id', '=', plan.id), ('question_id', 'in', questions.ids)])
                return self._response({'revision': row.revision, 'gap': q._next_detail(row.value or {}), 'status': self._status(q, row), 'state': row.state,
                                       'summary': (q._summary(row.value or {}) or q.name) if row.state in ('answered', 'talk') else '',
                                       'worked': plan._worked_example(q, {r.question_id.id: r for r in visible})})
        except AccessError:
            raise Forbidden() from None
        except UserError as error:
            return self._response({'error': str(error)}, 409)

    @http.route('/client-setup/answers/departments', type='http', auth='user', methods=['POST'], sitemap=False)
    def departments(self, question, revision, source):
        try:
            return self._response(self._start()._departments(self._integer(question), self._integer(revision), source))
        except AccessError:
            raise Forbidden() from None
        except UserError as error:
            return self._response({'error': str(error)}, 409)

    @http.route('/client-setup/answers/pass', type='http', auth='user', methods=['POST'], sitemap=False)
    def pass_question(self, question, revision, recipient=None, name=None, email=None):
        service = self._start()
        try:
            with request.env.cr.savepoint():
                service._pass_question(self._integer(question), self._integer(revision), self._integer(recipient), name, email)
            return self._response({'reload': True})
        except AccessError:
            raise Forbidden() from None
        except UserError as error:
            return self._response({'error': str(error)}, 409)

    @http.route('/client-setup/answers/file', type='http', auth='user', methods=['POST'], sitemap=False,
                max_content_length=11 * 1024 * 1024)
    def upload(self, question, revision, file=None):
        service = self._start()
        if not file:
            raise BadRequest()
        try:
            with request.env.cr.savepoint():
                answer = service._attach_answer_file(self._integer(question), self._integer(revision),
                                                      file.filename, file.read(10 * 1024 * 1024 + 1))
                return self._response({'revision': answer.revision, 'name': answer.file_ids[-1].name,
                                       'status': self._status(answer.question_id, answer)})
        except AccessError:
            raise Forbidden() from None
        except UserError as error:
            return self._response({'error': str(error)}, 409)
