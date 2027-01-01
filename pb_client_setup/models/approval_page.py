"""One guided page, with the existing per-question permissions and revisions."""
from odoo import api, models
from odoo.exceptions import AccessError, UserError

from .approval_currency import MONEY_FACTS
from .packs import _text
from .setting_adapters import approval_name


def routes(questions):
    return questions.filtered(lambda q: q.adapter_key == 'approval_path').sorted('sequence')


def short_name(question):
    name = question.name
    for start in (question.env._('Who should sign off on'), question.env._('Who should approve'),
                  question.env._('Who can approve')):
        if name.startswith(start + ' '):
            name = name[len(start):].strip().rstrip('?')
            if question.env.lang in (None, 'en_US'):
                for article in ('a ', 'an '):
                    if name.startswith(article):
                        name = name[len(article):]
            break
    return name[:1].upper() + name[1:]


def _token(answer, edit):
    return [answer.revision or 0, edit.id if edit else False, edit.revision if edit else False]


class ApprovalPage(models.Model):
    _inherit = 'pb.cs.plan'

    def _route_fixed(self, person, answer, pack, options=None):
        if answer.delegated_to and answer.delegated_to != person:
            return self.env._('Your colleague is answering this question.')
        if person and self.mode == 'analyst' and answer.delegated_to != person:
            return self.env._('Your analyst is filling in this plan.')
        if answer.state == 'skipped':
            return self.env._('Not relevant, skipped')
        return options['fixed'] if options is not None else pack.answer_blocked(self.company_id)

    def _routes_done(self, questions, answers, cache=None):
        cache = {} if cache is None else cache
        flags = cache.get('flags')
        for q in questions:
            answer = answers.get(q.id, self.env['pb.cs.answer'])
            if answer.state == 'skipped':
                continue
            if (answer.state == 'open'
                    and not (answer.guided_input or {}).get('draft_words') and answer._pack_request_sent(flags=flags)):
                continue
            pack = q._pack()
            pack._usual_cache = cache
            if not self._pack_confirmed(answer, pack, flags=flags) and not q._optional_read(lambda: pack.answer_blocked(self.company_id)):
                return False
        return True

    def _approval_page(self, person, questions, answers, usuals=None, cache=None):
        if not questions:
            return dict(routes=[], summary=[], confirmed=False)
        return questions[:1]._optional_read(
            lambda: self._route_rows(person, questions, answers, usuals, cache),
            dict(routes=[], summary=[('', self.env._('Please check this question again later.'))], confirmed=False))

    def _route_rows(self, person, questions, answers, usuals, cache):
        cache = {} if cache is None else cache
        company = self.company_id
        flags = cache.get('flags')
        items, summary = [], []
        selected = routes(questions) | questions.filtered(lambda q: q.adapter_key == 'leave_approval')
        decisions = self.env['pb.cs.requirement'].search([
            ('answer_id', 'in', [answers[q.id].id for q in selected if answers.get(q.id)]),
            ('decision', '=', 'updated')])
        matches = {(d.answer_id.id, d.revision): d for d in decisions if (d.before or {}).get('already')}
        # The plan maps request types to more specific topics (e.g. Hiring
        # and Learning both belong to People in the approval catalogue).
        areas = {key: self.env.ref('pb_client_setup.area_' + ref) for key, ref in (
            ('people', 'ppl'), ('pay', 'pay'), ('data', 'pay'), ('time', 'time'), ('money', 'claims'),
            ('platform', 'plat'), ('setup', 'co'))}
        categories = {p.key: areas.get(p.area) for p in self.env['biz.approval.process'].sudo().search([
            ('key', 'in', selected.mapped('process_key'))])}
        groups = {q.id: q.applies_to_id or categories.get(q.process_key) or q.area_id for q in selected}
        for q in selected.sorted(lambda q: (groups[q.id].sequence, groups[q.id].id, q.sequence)):
            pack = q._pack()
            pack._usual_cache = cache
            area = groups[q.id]
            item = dict(id=q.id, name=short_name(q), group=area.name)
            items.append(item)
            if pack.name == 'leave_approval':
                link = self.env._("answered under '%(question)s'", question=q.name)
                item.update(leave=True, fixed=link, current=link)
                continue
            answer = answers.get(q.id, self.env['pb.cs.answer'])
            options = q._optional_preview(lambda: pack.choices(company))
            if not options:
                item.update(current='', fixed=self.env._('Please check this question again later.'))
                continue
            item.update(current=options.pop('current'), fixed=self._route_fixed(person, answer, pack, options))
            can_read = (not answer.delegated_to or answer.delegated_to == person) and not (
                person and self.mode == 'analyst' and answer.delegated_to != person)
            if can_read:
                item['usual_kept'] = answer.usual_kept and answer.state == 'answered'
                if item['usual_kept'] and answer.usual_route and q.id not in (usuals or {}):
                    item['kept_text'] = answer.usual_route['text']
                    summary.append((item['name'], item['kept_text'] + '\n' + self.env._('You kept the usual choice')))
                item['note'] = answer._client_note()
                if item['note']:
                    summary.append((item['name'] + ' · ' + self.env._('Your note'), item['note']))
            if item['fixed']:
                if answer.state == 'skipped' and can_read:
                    item.update(restore=True, token=_token(answer, False))
                continue
            confirmed = self._pack_confirmed(answer, pack, flags=flags)
            edit = False
            if confirmed:
                edit = (flags['edits'].get((answer.id, answer.revision)) if flags is not None
                        else self._pack_pending_edit(answer))
            source = edit or answer
            decision = matches.get((answer.id, answer.revision))
            same = False
            if decision and confirmed and not edit:
                if answer.usual_route:
                    same = pack.target_ids(company, answer.value)[-1:] == [answer.usual_route['version']]
                else:
                    _current, same = pack.client_match(company, decision)
                item['status'] = self.env._('Saved in settings') if same else self.env._('Sent for review')
            if edit:
                item['usual_kept'] = False
            elif item.get('usual_kept'):
                item['status'] = answer._kept_message(same)
            guided = source.guided_input or {}
            draft = guided.get('read_value') or source.value
            usual = (usuals or {}).get(q.id)
            if usual:
                item.pop('status', None)
                item['usual_kept'] = confirmed = False
                item['usual'] = dict(token=usual['token'], text=usual['text'], area=q.area_id.id)
            elif not confirmed and (alternative := self._draft_usual(q, answer, person, cache)):
                item['restore_usual'] = dict(token=alternative['token'], area=q.area_id.id)
            value = (usual['value'] if usual else pack.read_answer(draft) if draft else
                     q._optional_preview(lambda: pack.clean(pack.prefill(company)), {}))
            sent = bool(not guided.get('draft_words') and ((edit and guided.get('sent')) or (
                not edit and answer.state == 'open'
                and answer._pack_request_sent(flags=flags))))
            words = (guided.get('source_words', '' if edit else answer._client_note()) if sent else guided.get('draft_words')) or ''
            # Never reinterpret an old limit in a new currency or silently
            # replace an unreadable earlier answer with keep.
            errors = pack.validate(value)
            if answer.released_value and not confirmed:
                item['earlier'] = answer._earlier_answer()
            if errors and draft and not words:
                item['earlier'] = item.get('earlier') or pack.previous_text(draft)
                item['error'] = self.env._('Please check this answer. %(reason)s', reason=errors[0])
                value = dict(mode='attention')
            for key, fact in options['facts'].items():
                fact['currency'] = key in MONEY_FACTS
            if words:
                summary.append((item['name'], words))
            elif value and not errors and not pack.no_change(value):
                detail = _text(pack.lines(value, company))
                if item.get('usual_kept') and not edit:
                    detail += '\n' + self.env._('You kept the usual choice')
                summary.append((item['name'], ' · '.join(filter(None, [detail, item.get('status')]))))
            # Only label accounts used in this answer.
            names = {}
            if value.get('mode') == 'steps' and not errors:
                for step in pack._all_steps(value):
                    if type(step.get('person')) is int:
                        names[step['person']] = approval_name(self.env, company, step['person'])
            item.update(options=options, token=_token(answer, edit), value=value, names=names, words=words,
                        sent=sent, confirmed=bool(sent or (not edit and confirmed)))
        editable = [item for item in items if not item['fixed']]
        return dict(routes=items, summary=summary, confirmed=bool(editable) and all(item['confirmed'] for item in editable)
                    and not any(item.get('restore') for item in items),
                    edit_id=False, edit_revision=False)

    def _withdraw_route_words(self, changes):
        # Only the guided to-dos of the replaced lines. Preserve unrelated
        # client notes, documents and the administrator's history.
        targets = {'guided-request-%s' % answer.id: (answer, edit)
                   for q, answer, edit, value, words, confirmed in changes if answer and not words}
        if not targets:
            return
        entries = self.env['pb.cs.line'].search([
            ('plan_id', '=', self.id), ('subject', 'in', list(targets)),
            ('source', '=', 'own'), ('kind', '=', 'todo'), ('dropped', '=', False)])
        for entry in entries:
            answer, edit = targets[entry.subject]
            if entry.from_question_id != answer.question_id:
                continue
            for source in (answer, edit):
                if source and (source.guided_input or {}).get('source_words') == entry.quote:
                    source.guided_input = {k: v for k, v in source.guided_input.items()
                                           if k not in ('source_words', 'sent')}
            entry.write({'dropped': True, 'revision': entry.revision + 1})

    @api.model
    def _post_approval_page(self, key, action, data):
        """Validate the whole selection before forwarding any answer to its usual service."""
        plan, person, questions, current, origin = self._answer_for(key)
        if plan._is_live() or current.adapter_key != 'approval_path':
            raise AccessError(self.env._('This question is not assigned to you.'))
        if action not in ('routes_preview', 'routes_confirm', 'routes_draft', 'routes_restore'):
            raise UserError(self.env._('Choose an action for this question.'))
        if action != 'routes_preview':
            plan._lock_for_change()
        eligible = routes(questions)
        answers = {a.question_id.id: a for a in plan.env['pb.cs.answer'].search([
            ('plan_id', '=', plan.id), ('question_id', 'in', eligible.ids)])}
        stale = self.env._('Someone has changed this answer. Open it again to see their changes.')
        rows = data.get('rows') if isinstance(data, dict) else None
        if not isinstance(rows, list) or len(rows) > len(eligible):
            raise UserError(stale)
        supplied = {r['id']: r for r in rows if isinstance(r, dict) and type(r.get('id')) is int}
        if len(supplied) != len(rows) or set(supplied) - set(eligible.ids):
            raise UserError(stale)
        scope = (plan, person, questions)
        if action == 'routes_restore':
            if len(rows) != 1:
                raise UserError(stale)
            row = rows[0]
            answer = answers.get(row['id'])
            if (not answer or answer.state != 'skipped' or row.get('token') != _token(answer, False)
                    or set(row) != {'id', 'token'}):
                raise UserError(stale)
            self._save_answer(row['id'], answer.revision, 'restore', locked_scope=scope)
            return dict(revision=origin.revision or 0)
        changes, summary, tokens, alternatives = [], [], {}, {}
        cache = {}
        offers = plan._usual_choices(eligible, answers, person, cache) if action != 'routes_draft' else {}
        refreshed = {}
        kept = 0
        for q in eligible:
            if action == 'routes_draft' and q.id not in supplied:
                continue
            answer = answers.get(q.id, plan.env['pb.cs.answer'])
            pack = q._pack()
            pack._usual_cache = cache
            fixed = plan._route_fixed(person, answer, pack)
            if fixed:
                if q.id in supplied:
                    raise UserError(fixed)
                continue
            row = supplied.get(q.id)
            confirmed = plan._pack_confirmed(answer, pack)
            edit = plan._pack_pending_edit(answer) if confirmed else False
            if (not row or row.get('token') != _token(answer, edit)
                    or set(row) not in ({'id', 'token', 'value'}, {'id', 'token', 'words'},
                                        {'id', 'token', 'value', 'usual_token'})
                    or ('usual_token' in row and (q.id not in offers or row['usual_token'] != offers[q.id]['token']))):
                raise UserError(stale)
            # Only the server can designate an invalid stored answer. Leave
            # it unfinished and unchanged while the other rows are confirmed.
            if row.get('value') == {'mode': 'attention'}:
                source = edit or answer
                if not source.value or not pack.validate(pack.read_answer(source.value)):
                    raise UserError(stale)
                summary.append((short_name(q), self.env._('Still needs an answer.')))
                continue
            words = row.get('words', '')
            if not isinstance(words, str) or len(words) > 12000 or '\x00' in words:
                raise UserError(self.env._('Enter up to 12,000 characters.'))
            try:
                if 'words' in row:
                    if not words.strip():
                        raise UserError(self.env._('Tell us what should happen instead.'))
                    value = None
                    summary.append((short_name(q), words))
                else:
                    value = pack.clean(row.get('value'))
                    if pack.no_change(value):
                        kept += 1
                        if action == 'routes_confirm' and answer.usual_route and q.id not in offers:
                            # A delegated contact in analyst mode has no offer.
                            # Keep refers to the route now shown, not the old version.
                            route = pack.current(plan.company_id)
                            if not route:
                                raise UserError(stale)
                            if not confirmed or edit or route['version'] != answer.usual_route['version']:
                                refreshed[q.id] = dict(
                                    token=False, route_version=route['version'],
                                    text=_text(pack.client_lines(route, plan.company_id)))
                    else:
                        summary.append((short_name(q), _text(pack.lines(value, plan.company_id))))
            except UserError as exc:
                # Currency can change while the table is open. Only skip the
                # exact stored draft, never an invalid new submission.
                if (action != 'routes_draft' and edit and row.get('value') == edit.value
                        and pack._currency_issue(plan.company_id, edit.value)):
                    summary.append((short_name(q), self.env._('Still needs an answer.')))
                    continue
                if hasattr(exc, 'approval_box'):
                    raise
                raise UserError(self.env._('%(request)s — %(reason)s', request=short_name(q), reason=str(exc))) from None
            changes.append((q, answer, edit, value, words, confirmed))
        if action == 'routes_preview':
            summary.append(('', self.env._('Everything else stays as it is today (1 request).') if kept == 1 else
                            self.env._('Everything else stays as it is today (%(count)s requests).', count=kept)))
            return dict(revision=origin.revision or 0, lines=summary)
        plan._withdraw_route_words(changes)
        for q, answer, edit, value, words, confirmed in changes:
            revision = answer.revision or 0
            choice = offers.get(q.id)
            refresh = refreshed.get(q.id)
            if not edit and (refresh or (choice and value == choice['value'])):
                saved = self._save_answer(q.id, revision, 'confirm', value, locked_scope=scope)
                plan._mark_usual(saved, refresh or choice, person, cache)
                tokens[q.id] = _token(saved, False)
                continue
            if not edit and confirmed and value == answer.value:
                continue
            source = edit or answer
            guided = source.guided_input or {}
            if (words and guided.get('source_words', '' if edit else answer._client_note()) == words and not guided.get('draft_words')
                    and (guided.get('sent') if edit else answer._pack_request_sent())):
                continue
            if confirmed and not edit:
                self._change_pack_answer(q.id, revision, 'pack_change', {}, locked_scope=scope)
                edit = plan._pack_pending_edit(answer)
            args = dict(edit_id=edit.id, edit_revision=edit.revision) if edit else {}
            if words:
                operation = 'pack_request' if action == 'routes_confirm' else 'pack_words'
                answer = self._change_pack_answer(q.id, revision, operation, dict(args, words=words), locked_scope=scope)
            elif edit:
                changeset = dict(value, limit=value.get('limit', False)) if value['mode'] == 'steps' else value
                answer = self._change_pack_answer(q.id, revision, 'pack_submit_many',
                                                  dict(args, changes=changeset), locked_scope=scope)
                if action == 'routes_confirm':
                    answer = self._change_pack_answer(q.id, revision, 'pack_confirm',
                                                      dict(edit_id=edit.id, edit_revision=edit.revision), locked_scope=scope)
                    if refresh:
                        plan._mark_usual(answer, refresh, person, cache)
            else:
                answer = self._save_answer(q.id, revision, 'confirm' if action == 'routes_confirm' else 'save', value,
                                           locked_scope=scope)
            pending = plan._pack_pending_edit(answer) if confirmed and (words or action == 'routes_draft') else False
            tokens[q.id] = _token(answer, pending)
            if action == 'routes_draft' and (alternative := plan._draft_usual(q, answer, person)):
                alternatives[q.id] = dict(token=alternative['token'], area=q.area_id.id)
        return dict(revision=tokens.get(key, [origin.revision or 0])[0], tokens=tokens, alternatives=alternatives)
