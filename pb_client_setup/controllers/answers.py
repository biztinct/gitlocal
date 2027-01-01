import json

from odoo import http
from odoo.exceptions import AccessError, ConcurrencyError, UserError
from odoo.http import request
from odoo.modules.module import Manifest
from werkzeug.exceptions import BadRequest, Forbidden

from ..models.payai import _BUSY
from ..models.money import money_digits, money_labels
from ..models.approval_page import routes
from ..models.question_editor import APPROVERS, LATE
from ..models.setting_adapters import adapter_for


def render_client_page(template, data):
    # These standalone scripts do not get the asset bundle's cache key.
    data['asset_version'] = Manifest.for_addon('pb_client_setup').version
    response = request.render(template, data)
    response.headers['Cache-Control'] = 'no-store'
    return response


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

    def _updated_answers(self, question, result, *, editing=False, status=200):
        # Rebuild the same scoped view including newly unlocked questions.
        page = self._render_answers(question, editing=editing)
        page.flatten()
        return self._response(dict(result, page=page.get_data(as_text=True)), status)

    def _pack_labels(self, secret_hint):
        return {
            'usual': request.env._('Usual choice'),
            'keepUsual': request.env._('Keep the usual choice'),
            'restoreUsual': request.env._('Use the usual choice instead'),
            'chooseOther': request.env._('Choose something else'),
            'keptUsual': request.env._('You kept the usual choice'),
            'money': money_labels(request.env),
            'jobTitle': request.env._('Job title'),
            'level': request.env._('Level'),
            'code': request.env._('Code'),
            'secretHint': secret_hint,
            'country': request.env._('Country'),
            'clearDates': request.env._("Remove the talent lead's away dates"),
            'taskName': request.env._('Task name'),
            'taskType': request.env._('Type of task'),
            'taskOwner': request.env._('Who does it'),
            'taskDays': request.env._('Days from the start date'),
            'taskHelp': request.env._('Use −1 for the day before joining, 0 for the first day and 1 for the day after.'),
            'moveUp': request.env._('Move up'),
            'moveDown': request.env._('Move down'),
            'scoreTotal': request.env._('Total out of 100'),
            'scopeName': request.env._('Full name or work email'),
            'figures': request.env._('Which figures?'),
            'limitTo': request.env._('Limit to'),
            'keepLimit': request.env._('Everything asks for full access. Your Payobook team checks this request.'),
            'sharedLevel': request.env._('Shared level. Its name stays the same.'),
            'keepValue': request.env._('Keep as it is'),
            'keepHelp': request.env._('Leave optional boxes blank to keep the current details. Select Remove to clear a box.'),
            'noProvince': request.env._('No state or province'),
            'yourNote': request.env._('Your note'),
            'reviewNote': request.env._('Review my note'),
            'saveNote': request.env._('Save my note'),
            'payScheme': request.env._('Pay scheme'),
            'taxMonth': request.env._('First month of the tax year'),
            'dayBasis': request.env._('How to count working days'),
            'fixedDays': request.env._('Days per month'),
            'month': request.env._('Month'),
            'closeDate': request.env._('Closing date'),
            'payday': request.env._('Payday'),
            'reminders': request.env._('Days before closing'),
            'reminderHelp': request.env._('For reminders, enter days separated by commas. For example, 5, 2, 0 means five days before, two days before and on the closing date.'),
            'closed': request.env._('Closed'),
            'shift': request.env._('Shift'),
            'breakTotal': request.env._('Total unpaid minutes'),
            'name': request.env._('Name'),
            'dayOff': request.env._('Day off'),
            'allDepartments': request.env._('All departments'),
            'anyShift': request.env._('Any shift'),
            'department': request.env._('Department'),
            'date': request.env._('Date'),
            'weekday': request.env._('Weekday'),
            'when': request.env._('When?'),
            'headcount': request.env._('People needed'),
            'weekStart': request.env._('Week starting'),
            'budget': request.env._('Budget'),
            'week': request.env._('Working week'),
            'start': request.env._('Start date'),
            'startsOn': request.env._('Start in week'),
            'mode': request.env._('Other working weeks'),
            'who': request.env._('Who?'),
            'lateGroup': request.env._('Late group'),
            'names': request.env._('Enter one full name per line.'),
            'first': request.env._('First day'),
            'last': request.env._('Last day'),
            'kind': request.env._('Kind of day off'),
            'weekNumber': request.env._('Week %s'),
            'addWeek': request.env._('Add a week'),
            'dayNumber': request.env._('Day %s'),
            'addDay': request.env._('Add a day'),
            'holidays': request.env._('Work on public holidays?'),
            'team': request.env._('Team'),
            'teamDay': request.env._('Start on day'),
            'addTeam': request.env._('Add a team'),
            'savedPattern': request.env._('Edit a saved pattern'),
            'currentSettings': request.env._('Current settings'),
            'missingChoice': request.env._('No longer available. Choose again.'),
            'removeMissing': request.env._('No longer available. Untick this box.'),
            'dayForTime': request.env._('Day for %s'),
            'readFailed': request.env._('We could not fill in the answer from your words. Complete the fields or send your words to our administrator.'),
            'tableWords': request.env._('We kept your words. Complete the table or send your words to our administrator.'),
            'reviewRequest': request.env._('Review my message'),
            'rulesUnavailable': request.env._('Overtime rules are unavailable. Ask your administrator to set them up.'),
            'newPattern': request.env._('New pattern'),
            'moreRules': request.env._('Hours, late arrivals and early finishes'),
            'addGroup': request.env._('Add a staff group'),
            'addBreak': request.env._('Add a break'),
            'addBand': request.env._('Add a finishing time'),
            'finish': request.env._('Normal finishing time'),
            'sameDay': request.env._('Day the shift starts'),
            'laterDays': request.env._('%s days later'),
            'autoDay': request.env._('Use the shift times'),
            'attention': request.env._('Choose an answer again'),
            'earlier': request.env._('Your earlier answer'),
            'restore': request.env._('Put it back'),
            'incomplete': request.env._('Finish this request before you submit: %s'),
            'showIt': request.env._('Show it'),
            'routeLead': request.env._('Change only the requests that need different steps.'),
            'addArea': request.env._('Add another area'),
            'addCover': request.env._('Add another period of cover'),
            'addLimit': request.env._('Add another approver above a limit'),
            'addMember': request.env._('Add another person'),
            'area': request.env._('Part of the business'),
            'assign': request.env._('Choose people'),
            'away': request.env._('Who will be away?'),
            'backup': request.env._('Backup (optional)'),
            'checkLimit': request.env._('Choose what to check, a limit and an extra approver.'),
            'copyCount': request.env._('Copy to %s lines'),
            'willChange': request.env._('Lines to change (%s)'),
            'undoCopy': request.env._('Undo copy'),
            'cancelCopy': request.env._('Cancel'),
            'copied': request.env._('Copied to %s requests.'),
            'copy': request.env._('Copy to other lines'),
            'cover': request.env._('Who will cover for them?'),
            'custom': request.env._('Choose the steps…'),
            'decision': request.env._('Who should approve?'),
            'different': request.env._('Who else should check the next step?'),
            'done': request.env._('Who approves what — done'),
            'existing': request.env._('You already changed this line.'),
            'extra': request.env._('Extra approver'),
            'find': request.env._('Find a request'),
            'from': request.env._('From'),
            'fullName': request.env._('Full name or email'),
            'holder': request.env._('Who approves?'),
            'measure': request.env._('What should we check?'),
            'member': request.env._('Group member'),
            'more': request.env._('More than %(limit)s means %(next)s and up.'),
            'noChange': request.env._('Keep what is set now'),
            'noLimit': request.env._('This request uses a different limit or unit.'),
            'noResults': request.env._('No requests match these filters.'),
            'noRoles': request.env._('No responsibilities are needed yet. Choose the approval steps first.'),
            'nobody': request.env._('Nobody yet'),
            'onlyChanged': request.env._('Show only lines I changed'),
            'over': request.env._('More than'),
            'people': request.env._('Who can approve'),
            'pickRoles': request.env._('Choose responsibilities'),
            'pickStep': request.env._('Choose someone for each step.'),
            'reason': request.env._('Reason for cover'),
            'request': request.env._('Kind of request'),
            'role': request.env._('Responsibility'),
            'second': request.env._('This pays money. Who is the second person to check it?'),
            'skipped': request.env._('Skipped requests (%s)'),
            'step': request.env._('Step %s'),
            'tell': request.env._('Tell us what should happen instead.'),
            'then': request.env._('Their manager, then %s'),
            'to': request.env._('To'),
            'today': request.env._('Today: %s'),
            'unavailable': request.env._('This kind of request does not offer that step.'),
            'words': request.env._('Or tell us in your own words'),
            'submit': request.env._('Submit'),
            'none': request.env._('None of these fit'),
            'change': request.env._('Change my answer'),
            'keep': request.env._('Keep my answer'),
            'approver': request.env._('Approver'),
            'follow': request.env._('One more thing'),
            'steer': request.env._('You said “%s”. Pick the closest one.'),
            'edit': request.env._('Edit'),
            'add': request.env._('Add another'),
            'add_step': request.env._('Add another step'),
            'remove': request.env._('Remove'),
            'remove_row': request.env._('Remove row %s'),
            'pick': request.env._('Choose one'),
            'leave_kind': request.env._('Kind of leave'),
            'yes': request.env._('Yes'),
            'no': request.env._('No'),
            'add_kind': request.env._('Add a kind of leave'),
            'more_leave': request.env._('Waiting time and when days run out'),
            'already_made': request.env._('Already added'),
            'pay_question': request.env._('Answer the pay question'),
            'pay_after_save': request.env._('You can decide pay after your administrator has saved this.'),
            'not_decided': request.env._('Not decided yet'),
            'current_value': request.env._('Current: %s'),
            'no_extra_days': request.env._('No extra days'),
            'before': request.env._('Before'),
            'after': request.env._('After'),
            'your_answer': request.env._('Your answer'),
            'review': request.env._('Is this right?'),
            'confirm': request.env._("Yes, that's right"),
            'person': request.env._('This one needs a person'),
            'send': request.env._('Send this request to our administrator'),
            'sent': request.env._('Sent to your administrator. You can still answer this question.'),
            'confirmed': request.env._('You confirmed'),
            'draft': request.env._('Draft for your administrator'),
            'saved': request.env._('Saved in settings'),
            'see': request.env._('See the draft'),
            'lead': request.env._('Choose what your company does.'),
            'answers': request.env._('Your answers so far'),
            'help': request.env._('Help with this question'),
            'documents': request.env._('From your documents'),
            'use': request.env._('Use this'),
            'attach': request.env._('Attach a file'),
            'read_files': request.env._('Read attached files'),
        }

    def _answer_summary(self, row, plan, person, cache=None):
        if row.state not in ('answered', 'talk'):
            return False
        question = row.question_id
        pack = row._answer_pack()
        if pack:
            pack._usual_cache = cache
        sentence = row._kept_sentence(cache=cache)
        earlier = row.released_current or row._choice_words() or sentence
        if earlier:
            lines = [('', sentence or row._answer_text(cache=cache))]
        elif pack:
            value = pack.read_answer(row.value or {})
            added = pack.added_bands(row.value or {}, value, (row.guided_input or {}).get('auto_bands'))
            complete = plan._pack_confirmed(row, pack, flags=cache.get('flags') if cache else None) or not pack.validate(value)
            lines = (pack.client_lines(value, plan.company_id, added) if complete
                     else pack.client_partial_lines(value) if row.value else [])
        else:
            lines = [('', line) for line in (question._summary(row.value or {}) or '').splitlines() if line]
        if not earlier and pack and hasattr(pack, 'short_summary') and lines:
            summary = pack.short_summary(value, parts=lines)
            lines = [('', summary)]
        if not lines and row.clarification and row.clarification_revision == row.revision:
            lines = [('', row.clarification)]
        editable = (not plan._is_live() and not plan._saved_week_readonly(row)
                    and not (person and plan.mode == 'analyst' and row.delegated_to != person)
                    and not (row.delegated_to and row.delegated_to != person))
        href = '/client-setup/answers?question=%s' % question.id
        if editable and pack:
            href += '#cs-edit-answer'
        return {'id': question.id, 'name': question.name, 'lines': lines, 'state': row.state,
                'href': href, 'edit_label': request.env._('Edit') if editable else request.env._('View answer')}

    @staticmethod
    def _topic_bands(groups, progress, current_id, area_name):
        """Keep blocked rows visible, but only count and visit questions that can open."""
        def answered(entries):
            return sum((progress[e['id']]['status'] in ('done', 'answered', 'pending') if progress
                        else e['state'] == 'answered') for e in entries if not e.get('unchecked'))

        bands, ready, optional = [], [], []
        for key in ('files', 'usual', 'own', 'later', 'history'):
            if key not in groups:
                continue
            entries = groups[key]
            links = [e for e in entries if not e.get('later')]
            heading = ''
            if key == 'later':
                optional = links
                heading = (request.env._('Can wait · 1 question') if len(links) == 1 else
                           request.env._('Can wait · %(count)s questions', count=len(links)))
                done = answered(links)
                if done:
                    heading += ' · ' + request.env._('%(count)s answered', count=done)
            else:
                ready.extend(links)
                if key == 'files':
                    heading = request.env._('From your files')
                elif key == 'usual':
                    heading = request.env._('Usual choice ready')
                elif key == 'own' and ('files' in groups or 'later' in groups or 'usual' in groups
                                      or any(e.get('no_usual') for e in entries)):
                    heading = request.env._('Your answers')
            bands.append(dict(key=key, heading=heading, entries=entries))

        done = answered(ready)
        for entry in ready:
            if entry['id'] == current_id and (entry.get('unchecked') or entry.get('no_usual')):
                base = done - answered([entry])
                entry['remaining_count'] = (request.env._('%(done)s of %(total)s answered', done=base, total=len(ready))
                                            if base else request.env._('1 question') if len(ready) == 1
                                            else request.env._('%(count)s questions', count=len(ready)))
                entry['checked_count'] = request.env._('%(done)s of %(total)s answered',
                                                        done=base + 1, total=len(ready))
        if done:
            counts = request.env._('%(done)s of %(total)s answered', done=done, total=len(ready))
        elif not ready and optional:
            counts = request.env._('%(count)s can wait', count=len(optional))
        elif len(ready) == 1:
            counts = request.env._('1 question')
        else:
            counts = request.env._('%(count)s questions', count=len(ready))
        ids = [e['id'] for e in ready]
        tail = [e['id'] for e in optional]
        position = ''
        if current_id in ids:
            position = request.env._('Question %(number)s of %(total)s in %(area)s',
                                     number=ids.index(current_id) + 1, total=len(ids), area=area_name)
        elif current_id in tail:
            position = request.env._('Can wait · %(number)s of %(total)s',
                                     number=tail.index(current_id) + 1, total=len(tail))
        return bands, counts, ids, tail, position

    @http.route('/client-setup/answers', type='http', auth='user', methods=['GET'], sitemap=False)
    def answers(self, question=None):
        return self._render_answers(question)

    def _render_answers(self, question, error='', draft=None, *, editing=False):
        service = self._start()
        key = self._integer(question)
        usual_cache = {}
        page = {'reads': usual_cache}
        try:
            plan, person, questions, current, answer = service._answer_for(key, page=page)
        except AccessError:
            try:
                plan, person = service._answer_actor()
            except AccessError:
                raise Forbidden() from None
            assigned = plan._assigned_questions(person)
            # Old bookmarks may point across topics. Check both sides before
            # revealing a destination, and never redirect a submitted answer.
            if request.httprequest.method == 'GET':
                old = plan.env['pb.cs.question'].search([
                    ('id', '=', key), ('hidden_from_client', '=', False),
                    ('area_id', 'in', plan._line_scope(person).ids), ('id', 'not in', plan.omitted_ids.ids),
                    ('retired_into', 'in', assigned.ids)])
                if old:
                    return request.redirect_query('/client-setup/answers', query={'question': old.retired_into.id}, code=303)
            assigned = assigned.filtered(lambda q: q.id == key)
            reason = plan._later_questions(assigned).get(assigned.id) if assigned else None
            if reason:
                return request.render('pb_client_setup.deferred_answer', dict(
                    lang=request.env.lang, title=assigned.name, reason=reason['client']), status=403)
            raise Forbidden() from None
        rows = plan.env['pb.cs.answer'].search([('plan_id', '=', plan.id), ('question_id', 'in', questions.ids)])
        by_question = {row.question_id.id: row for row in rows}
        progress = plan._progress(questions) if plan._is_live() else {}
        paths = routes(questions) if not plan._is_live() else questions.browse()
        flags = rows._page_flags() if rows else None
        if flags is not None:
            usual_cache['flags'] = flags
        pay_fills = {key for key, saved in by_question.items() if saved.fill_upload_id.kind == 'pay'}
        usuals = plan._usual_choices(questions, by_question, person, usual_cache)
        seed = usuals.get(current.id) if editing else None
        usual_paths = bool(set(paths.ids).intersection(usuals))
        if not question and current and usuals:
            first = questions.filtered(lambda q: q.area_id == current.area_id).sorted(
                lambda q: (0 if q.id in pay_fills or q._answer_band()[0] == 'files' else 1 if q.id in usuals else 2, q._answer_order()))[:1]
            current = first
            answer = by_question.get(current.id, plan.env['pb.cs.answer'])
        if not question and paths and current and current in paths:
            current = paths[:1]
            answer = by_question.get(current.id, plan.env['pb.cs.answer'])
        table = current in paths if current else False
        anchor = current if table else paths[:1]
        table_title = request.env._('Who approves what')
        table_help = (request.env._('Change only the requests that need different steps.'),
                      request.env._('For example, choose a manager first and an HR lead next.'))
        done = bool(paths) and not usual_paths and plan._routes_done(paths, by_question, usual_cache)
        rail, counted_ids, optional_ids = [], [], []
        position = ''
        theme_icons = {'shield': 'shield-check', 'banknote': 'credit-card', 'fileText': 'file-text',
                       'briefcase': 'id-card', 'graduationCap': 'book-open', 'link': 'globe'}
        assigned, later = page['assigned'], page['later']
        # Retired questions are history, outside the actionable question
        # scope. Show only history belonging to this reader's assigned area
        # or explicitly passed to them.
        historical = plan.env['pb.cs.answer'].search([
            ('plan_id', '=', plan.id), ('question_id.retired_into', '!=', False)])
        areas = plan.area_ids.filtered('enabled').area_id
        if person and person != plan.main_contact_id:
            areas = plan.area_ids.filtered(lambda row: row.enabled and row.owner_id == person
                                           and plan.mode == 'client').area_id
        historical = historical.filtered(lambda row: (
            row.question_id.area_id in areas or (person and row.delegated_to == person))
            and (not person or not row.delegated_to or row.delegated_to == person)
            and (row.value or row.clarification or row.file_ids))
        by_area = assigned.sorted(lambda q: q._answer_order()).grouped('area_id')
        for area in (assigned.area_id | historical.question_id.area_id).sorted(lambda a: (a.sequence, a.id)):
            groups = {}
            group = by_area.get(area, assigned.browse())
            choices = [usuals[q.id] for q in group if q.id in usuals and not usuals[q.id]['individual']]
            if paths and anchor in group:
                group = anchor | (group - paths)
            for q in group:
                if q in paths:
                    band = 'usual' if usual_paths else 'own'
                else:
                    band = 'files' if q.id in pay_fills else 'usual' if q.id in usuals else q._answer_band()[0]
                entries = groups.setdefault(band, [])
                if q in paths:
                    entries.append(dict(id=q.id, name=table_title, no_usual=True, state='answered' if done else 'open',
                                        status=request.env._('Done') if done else request.env._('Not answered'),
                                        detail=table_help[0], example=table_help[1]))
                    continue
                if q.id in later:
                    entries.append(dict(id=q.id, name=q.name, later=later[q.id]['client'],
                                        status=later[q.id].get('status') or request.env._('Later')))
                    continue
                saved = by_question.get(q.id)
                q_pack = q._pack()
                detail, example = q_pack.client_help() if q_pack else (q.detail, q.example)
                entries.append({'id': q.id, 'name': q.name, 'state': saved.state if saved else 'open',
                                'individual': usuals.get(q.id, {}).get('individual'),
                                'unchecked': bool(saved and saved._start_unchecked()),
                                'no_usual': q.band == 'usual' and not progress,
                                'status': progress[q.id]['label'] if progress and not (saved and saved._start_unchecked())
                                else self._status(q, saved, usual_cache), 'example': example, 'detail': detail})
            for old in historical.filtered(lambda row: row.question_id.area_id == area):
                q = old.question_id
                destination = q.retired_into.name
                if q.bank_key == 'OP-04':
                    destination += ' · ' + plan.env.ref('pb_client_setup.q_hi_15').name
                entries = groups.setdefault('history', [])
                entries.append(dict(id=q.id, name=q.name, status=request.env._('Earlier answer'),
                    later=request.env._('Now asked under %(question)s', question=destination),
                    history="\n".join(filter(None, [old._explanation() or q._legacy_summary(old.value or {}),
                                                     *old.file_ids.mapped('name')]))))
            bands, counts, ids, tail, here = self._topic_bands(groups, progress, current.id, area.name)
            counted_ids.extend(ids)
            optional_ids.extend(tail)
            position = here or position
            rail.append(dict(id=area.id, name=area.name, icon=theme_icons.get(area.icon, area.icon),
                             keep_title=request.env._('Keep all usual choices (%(count)s)', count=len(choices)),
                             keep_one=request.env._('Keep the usual choice'),
                             keep_action=request.env._('Keep all %(count)s', count=len(choices)),
                             choices=choices, bands=bands, counts=counts, current=bool(here), in_fold=current.id in tail))
        languages = plan.env['res.lang'].search([('code', 'in', ['en_US', 'vi_VN', 'id_ID'])])
        own_words = questions.filtered(lambda q: q.bank_key == 'IN-16')
        data = {'route_table': table, 'table_title': table_title,
                'card': {} if table else plan._application_card(answer, person),
                'route_cards': plan._route_application_cards(paths, by_question, person) if table else [],
                'own_title': request.env._('Your answers'), 'editing_answer': False,
                'usual': usuals.get(current.id) if not table and not editing else None,
                'restore_usual': seed or (plan._draft_usual(current, answer, person, usual_cache) if current and not table else None),
                'journey': plan._journey('answers', person), 'words_id': own_words.id, 'page_title': request.env._('Answers') + ' · Payobook', 'plan': plan, 'person': person, 'topics': rail, 'question_position': position, 'current': current, 'answer': answer,
                'lang': request.env.lang, 'languages': languages, 'live': plan._is_live(),
                'admin': not person and request.env.user.has_group('base.group_system'),
                'locked': plan._is_live() or bool(person and plan.mode == 'analyst' and answer.delegated_to != person) or bool(answer.delegated_to and answer.delegated_to != person),
                'with_colleague': bool(answer.delegated_to and answer.delegated_to != person),
                'colleagues': [(p.id, p.name) for p in plan.contact_ids if p != person] if not answer.delegated_to else [],
                'help_keys': ','.join(str(q.id) for q in questions if q not in paths or q == anchor), 'reader_id': request.env.uid,
                'understood': [] if progress else [self._answer_summary(row, plan, person, usual_cache) for row in rows.sorted(lambda row: row.question_id.sequence)
                               if row.state in ('answered', 'talk') and row.question_id not in paths],
                'files': answer.file_ids if answer else [], 'pack': False, 'pack_view': False, 'local_only': False, 'pack_readonly': False, 'choices': [], 'columns': [], 'rows': [],
                'outcomes': [(k, request.env._(v)) for k, v in LATE],
                'steps': [(k, request.env._(v)) for k, v in APPROVERS]}
        if done:
            data['understood'].append(dict(id=anchor.id, name=table_title, state='answered',
                lines=[('', request.env._('Done'))], edit_label=request.env._('View answer'),
                href='/client-setup/answers?question=%s' % anchor.id))
        prior = answer.prior_answer_id if answer and answer.passed_by.id == request.env.uid else None
        data['prior_text'] = prior._answer_text() if prior else ''
        data['current_words'] = ''
        data['clarification'] = answer._client_note() if answer and not data['with_colleague'] else ''
        data['prior_files'] = prior.file_ids if prior else []
        pack = current._pack() if current else None
        if pack:
            pack._usual_cache = usual_cache
        data['example_label'] = request.env._('Example')
        data['secret_hint'] = request.env._('Never type a password or a key here.')
        if current:
            if current.band != 'usual' and not data['locked'] and not table:
                extra = current._optional_read(lambda: plan._usual_choice(current, answer, person, usual_cache))
                if editing:
                    seed = extra
                else:
                    data['card_choice'] = extra
            data.setdefault('card_choice', data['usual'])
            data['payai'] = plan._payai_card(current, person, answer, data['card_choice'], usual_cache)
            data['ai_labels'] = dict(
                simple=request.env._('In simple words'),
                busy=request.env._('PayAI is reading…'),
                draft=request.env._('PayAI draft · not checked yet'),
                use=request.env._('Use this'),
                fill=request.env._('Fill it from my files'),
                files=request.env._('PayAI reads the shared files you can open and files on this question. This uses one read.'))
            data['payai_drafts_json'] = json.dumps(data['payai']['drafts'], ensure_ascii=False)
            data['ai_pending'] = bool(answer and answer.state == 'open' and answer.value and
                                      plan.env['pb.cs.line'].sudo().search_count([
                                          ('accepted_id', '=', answer.id), ('accepted_revision', '=', answer.revision),
                                          ('card_draft', '=', True)], limit=1))
        if current and not data['live']:
            data['read_reason'] = data['payai']['reason']
            # Only the plain fieldset renders a gap and sheet choices. Running
            # next_step here would build the entire guided editor a second time
            # on a separate pack, outside the shared page reads.
            data['gap'] = {} if pack or answer.released_current else current._next_detail(answer.value or {})
            data['workbooks'] = plan._department_files(person, scope=questions) if current.bank_key == 'PE-01' else {}
            data['can_add'] = current.area_id in plan._line_scope(person)
            if current.bank_key in ('WS-21', 'TA-10'):
                data['destination'] = request.env._('Note for your team')
            elif not pack:
                # Only the plain editor has a "Where this goes" label.
                destination = adapter_for(plan.env, current)
                data['destination'] = destination.label if destination else plan._manual_link(current)['label']
            data['found'] = []
            written = plan._written(person, scope=questions)
            proof_items = plan._inventory(person, lookup=True, scope=questions) if written.filtered('evidence') else {}
            for line in written.filtered(lambda r: not r.confirmed and (
                    r.from_question_id == current or (not r.from_question_id and r.target_id == current))):
                adapter = adapter_for(plan.env, line.target_id) if line.target_id else None
                data['found'].append({'row': line, 'proof': plan._proof(line, proof_items, plan._document_types()),
                                      'same_answer': answer._matches_plain_suggestion(line),
                                      'existing': bool(line.target_id == current and
                                      (answer.value or answer.file_ids)), 'preview': adapter.preview(line.proposal) if adapter else '', 'label': request.env._('Fits: %(topic)s', topic=line.target_id.name)
                    if line.target_id else {'todo': request.env._("We can't do this yet: on the to-do list"),
                    'ask': request.env._('Question for the client'),
                    'manual': request.env._('We can do this: draft ready for checking')}[line.kind]})
        if current:
            ids = counted_ids + optional_ids
            if current.process_key and not current._pack():
                path_questions = questions.filtered('process_key')
                processes = plan.env['biz.approval.process'].search([('key', 'in', path_questions.mapped('process_key'))])
                names = {process.key: process.name for process in processes}
                data['paths'] = [{'id': q.id, 'name': names.get(q.process_key) or q.name,
                                  'status': self._status(q, by_question.get(q.id))}
                                 for q in path_questions.sorted('sequence') if q != current]
            at = ids.index(current.id)
            value = answer.value or {} if answer else {}
            from ..models.reading import _LOCAL_CLAIMS, _LOCAL_SETUP, _PRIVATE_FILES, local_pay_answer
            data['local_pay'] = (local_pay_answer(current) or current.adapter_key in (*_LOCAL_CLAIMS, *_LOCAL_SETUP)
                                 or current.bank_key in _PRIVATE_FILES or current.bank_key in ('WS-21', 'TA-10'))
            if answer.released_value and not table and not data['with_colleague']:
                if answer._choice_words() and value == answer.released_value and not answer.released_current:
                    if value['choice'] != 'other' and not data['live']:
                        data['current_words'] = answer._answer_text()
                else:
                    data['prior_text'] = '\n'.join(filter(None, (data['prior_text'], answer._earlier_answer())))
            if answer.released_current and not pack:
                value = {}
            if pack and value:
                editable = pack.read_answer(value)
                if not editable and not answer.released_value and not table and pack.validate(value):
                    data['prior_text'] = '\n'.join(filter(None, (data['prior_text'], pack.previous_text(value))))
                value = editable
            data.update(value=value, columns=[] if pack else current._columns(),
                        choices=[] if pack else current._choices(), audiences=[] if pack else current._audiences(),
                        previous=ids[at - 1] if at else False,
                        following=ids[at + 1] if at + 1 < len(ids) else False, rows=value.get('rows', []),
                        worked={} if pack or progress else plan._worked_example(current, by_question))
            if current.bank_key == 'WS-21':
                for column in data['columns']:
                    if column['key'] == '5':
                        column['label'] = request.env._('Name of the person responsible')
            if current.shape == 'path' and not pack:
                currency = plan.company_id.currency_id
                data['amount_spec'] = json.dumps(dict(money_labels(request.env), unit=currency.name, digits=money_digits(currency)))
            if pack:
                data['pack'] = pack.name
                data['pack_help'] = pack.client_help()
                data['pack_labels'] = self._pack_labels(data['secret_hint'])
                if plan._can_check_start(person) and answer._start_unchecked():
                    data['pack_labels']['confirmAfterCheck'] = data['pack_labels']['confirm']
                    data['pack_labels']['confirm'] = request.env._('Looks right')
                data['pack_labels_json'] = json.dumps(data['pack_labels'], ensure_ascii=False)
                if table:
                    data['pack_help'] = table_help
                    data['pack_view'] = json.dumps(plan._approval_page(person, questions, by_question, usuals, usual_cache), ensure_ascii=False)
                elif answer.state != 'skipped' and not data['with_colleague']:
                    view = plan._pack_client_view(current, answer, include_edit=not data['locked'], cache=usual_cache, usual=seed)
                    data['editing_answer'] = view['editing']
                    view['question_ids'] = questions.ids
                    if data['locked'] or view.get('readonly'):
                        data['pack_readonly'] = view
                    else:
                        data['local_only'] = view.get('local_only')
                        view['suggestions'] = plan._pack_document_suggestions(current, person, written=written)
                        shown = {suggestion['id'] for suggestion in view['suggestions']}
                        data['found'] = [item for item in data.get('found', []) if item['row'].evidence and item['row'].id not in shown]
                        data['pack_view'] = json.dumps(view, ensure_ascii=False)
        if progress and current:
            info = progress[current.id]
            admin = data['admin']
            todo = set(plan._live_todo(questions, progress))
            candidates = [i for i in ids if i != current.id and i in todo]
            payload = answer.value or {}
            original = answer._answer_text(rows=payload.get('rows') and current.shape != 'path', cache=usual_cache) if answer else ''
            data.update(info=info, events=plan._event_labels(), live_error=error, draft=draft or {},
                        next_open=next((i for i in candidates if ids.index(i) > at), candidates[0] if candidates else False),
                        original=original,
                        can_reply=admin or not data['with_colleague'] and not (
                            person and plan.mode == 'analyst' and answer.delegated_to != person),
                        can_sign=bool(person and person == plan.main_contact_id and info['status'] == 'done'
                                      and not info['signed'] and not data['with_colleague']))
        return render_client_page('pb_client_setup.answers', data)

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
    def _status(question, answer, cache=None):
        if not answer:
            return request.env._('Not answered')
        labels = {'talk': request.env._('1 to talk through'), 'passed': request.env._('With a colleague'),
                  'skipped': request.env._('Not relevant, skipped'), 'open': request.env._('Not answered')}
        if answer._start_unchecked() and answer.state in ('answered', 'open'):
            return request.env._('Filled, please check')
        if answer.state == 'open' and question._pack() and answer._pack_request_sent(
                flags=cache.get('flags') if cache else None):
            return request.env._('Sent to your administrator')
        if answer.state in labels:
            return labels[answer.state]
        if question.adapter_key == 'approval_cover' and answer.state == 'answered':
            return request.env._('Answered')
        words = answer._answer_text(cache=cache)
        return words if words and len(words) <= 48 else request.env._('Answered')

    def _application_html(self, answer, person):
        card = answer.plan_id._application_card(answer, person)
        return str(request.env['ir.ui.view']._render_template('pb_client_setup.client_application', {'card': card})) if card else ''

    @http.route('/client-setup/answers/apply', type='http', auth='user', methods=['POST'], csrf=True, sitemap=False)
    def apply_answer(self, answer, revision, ticks, question=None, token=None, password=None, **extra):
        if not request.env['pb.cs.plan']._client_apply_on():
            return self._response({'error': request.env._('This is not available on this site yet.')}, 403)
        if extra or len(ticks) > 100000:
            raise BadRequest()
        try:
            codes = json.loads(ticks)
        except ValueError:
            raise BadRequest() from None
        service = self._start()
        key = self._integer(answer)

        def page_question(row):
            q = row.question_id
            if question and q.adapter_key == 'approval_path':
                visible = routes(row.plan_id._question_scope(row.plan_id.main_contact_id))
                anchor = self._integer(question)
                if anchor in visible.ids:
                    return anchor
            return q.id

        try:
            row = service._client_apply(key, self._integer(revision), codes, token, password=password)
        except ConcurrencyError:
            raise
        except AccessError as error:
            return self._response({'error': str(error)}, 403)
        except UserError as error:
            # A changed answer, permission or warning needs a fresh panel.
            # Never use a failed lookup as permission to render another plan.
            plan, person = service._answer_actor()
            row = plan.env['pb.cs.answer'].search([
                ('plan_id', '=', plan.id), ('id', '=', key)], limit=1) if key <= 2147483647 else None
            if row and row.question_id in plan._question_scope(person):
                return self._updated_answers(page_question(row), dict(error=str(error)), status=409)
            return self._response({'error': str(error)}, 409)
        message = (request.env._('Done. This is now on your site.') if row._current_requirement().applied_by_client
                   else request.env._('This is already set on your site.'))
        return self._updated_answers(page_question(row), dict(message=message))

    @http.route('/client-setup/payai', type='http', auth='user', methods=['POST'], sitemap=False)
    def payai(self, question, revision, action, text='', item=0):
        try:
            service = self._start()
            args = (self._integer(question), self._integer(revision), action, text, self._integer(item))
            if action in ('explain', 'follow', 'fill'):
                result = service._payai_transaction(lambda reader: reader._payai_request(*args))
            else:
                for attempt in range(2):
                    try:
                        with request.env.cr.savepoint():
                            request.env.cr.execute("SET LOCAL lock_timeout = '3s'")
                            result = service._payai_action(*args)
                            if action in ('ask', 'close', 'use') and 'draft' not in result and 'error' not in result:
                                return self._updated_answers(question, result)
                        break
                    except _BUSY:
                        if attempt:
                            raise service._payai_busy() from None
            return self._response(result, 409 if result.get('error') else 200)
        except AccessError:
            raise Forbidden() from None
        except UserError as error:
            return self._response({'error': str(error)}, 409)

    @http.route('/client-setup/answers/save', type='http', auth='user', methods=['POST'], sitemap=False)
    def save(self, question, revision, action, value='{}', column_signature=''):
        service = self._start()
        try:
            if len(value) > 1000000:
                raise BadRequest()
            try:
                value = json.loads(value)
            except ValueError:
                raise BadRequest() from None
            if action == 'pack_read':
                def read(reader):
                    row = reader._change_pack_answer(self._integer(question), self._integer(revision), action, value)
                    return self._saved_answer(reader, row, action)
                return service._payai_transaction(read)
            with request.env.cr.savepoint():
                if action in ('usual_keep', 'usual_edit', 'usual_restore'):
                    if not isinstance(value, dict):
                        raise BadRequest()
                    result = service._keep_usual(self._integer(value.get('area')), value.get('choices'),
                                                 edit=action == 'usual_edit', restore=action == 'usual_restore')
                    return self._updated_answers(question, result, editing=action == 'usual_edit')
                if action in ('routes_preview', 'routes_confirm', 'routes_draft', 'routes_restore'):
                    result = service._post_approval_page(self._integer(question), action, value)
                    if action in ('routes_restore', 'routes_confirm'):
                        return self._updated_answers(question, result)
                    return self._response(result)
                # A stale single-question tab cannot submit a fixed table line.
                if action in ('confirm', 'save', 'pack_confirm', 'pack_submit', 'pack_submit_many', 'pack_edit', 'pack_edit_many'):
                    q = service.env['pb.cs.question'].sudo().browse(self._integer(question)).exists()
                    if q and q.adapter_key == 'approval_path':
                        plan, person, questions, target, answer = service._answer_for(q.id)
                        reason = plan._route_fixed(person, answer, target._pack())
                        if reason:
                            raise UserError(reason)
                row = (service._change_pack_answer(self._integer(question), self._integer(revision), action, value)
                       if action.startswith('pack_') else
                       service._save_answer(self._integer(question), self._integer(revision), action, value,
                                            column_signature=column_signature))
                return self._saved_answer(service, row, action)
        except AccessError:
            raise Forbidden() from None
        except UserError as error:
            if hasattr(error, 'time_box'):
                return self._response({'error': str(error), 'box': error.time_box}, 409)
            if hasattr(error, 'approval_box'):
                return self._response({'error': str(error), 'box': error.approval_box}, 409)
            return self._response({'error': str(error)}, 409)

    def _saved_answer(self, service, row, action):
        plan, person, questions, q, current = service._answer_for(row.question_id.id)
        visible = plan.env['pb.cs.answer'].search([('plan_id', '=', plan.id), ('question_id', 'in', questions.ids)])
        application = self._application_html(row, person)
        restore = plan._draft_usual(q, row, person)
        restore_token = restore['token'] if restore else False
        if action.startswith('pack_') or (action == 'start_empty' and q._pack()):
            view = plan._pack_client_view(q, row)
            view['question_ids'] = questions.ids
            view['suggestions'] = plan._pack_document_suggestions(q, person)
            return self._response({'application': application, 'revision': row.revision, 'usual_kept': row.usual_kept and not view['editing'],
                                   'restore_usual': restore_token, 'status': self._status(q, row),
                                   'state': row.state, 'pack_view': view, 'start_unchecked': row._start_unchecked(), 'start_warning': row.fill_warning,
                                   'summary': row._answer_text() if row.state == 'answered' else '',
                                   'summary_item': self._answer_summary(row, plan, person)})
        return self._response({'application': application, 'revision': row.revision, 'usual_kept': row.usual_kept, 'restore_usual': restore_token, 'gap': {} if row.released_current else q._next_detail(row.value or {}), 'status': self._status(q, row), 'state': row.state,
                               'start_unchecked': row._start_unchecked(), 'start_warning': row.fill_warning,
                               'summary': (row._answer_text() or q.name) if row.state in ('answered', 'talk') else '',
                               'summary_item': self._answer_summary(row, plan, person), 'worked': plan._worked_example(q, {r.question_id.id: r for r in visible})})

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
                _, person = service._answer_actor()
                return self._response({'application': self._application_html(answer, person),
                                       'revision': answer.revision, 'name': answer.file_ids[-1].name,
                                       'status': self._status(answer.question_id, answer)})
        except AccessError:
            raise Forbidden() from None
        except UserError as error:
            return self._response({'error': str(error)}, 409)
