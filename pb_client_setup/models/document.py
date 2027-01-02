"""The requirements document and the private history of edits and decisions."""
from collections import Counter, defaultdict
import hashlib
import json

from markupsafe import Markup

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools import format_date

from ..credentials import check_credentials
from .packs import Pack, _text
from .setting_adapters import adapter_for


class DocumentLine(models.Model):
    _name = 'pb.cs.line'
    _description = 'Written requirement'
    _order = 'id'

    plan_id = fields.Many2one('pb.cs.plan', required=True, index=True, ondelete='cascade')
    area_id = fields.Many2one('pb.cs.area', required=True, ondelete='restrict')
    author_id = fields.Many2one('res.users', required=True, ondelete='restrict')
    statement = fields.Text(required=True)
    source = fields.Char(required=True)
    quote = fields.Text(required=True)
    kind = fields.Selection([('ask', 'Question'), ('todo', 'To-do'), ('manual', 'Needs you')], required=True)
    revision = fields.Integer(default=1)
    dropped = fields.Boolean()
    todo = fields.Selection([('new', 'Not started'), ('planned', 'Planned'), ('done', 'Done')], default='new')


class DocumentEvent(models.Model):
    _name = 'pb.cs.document.event'
    _description = 'Requirements document history'
    _order = 'id'

    plan_id = fields.Many2one('pb.cs.plan', required=True, index=True, ondelete='cascade')
    user_id = fields.Many2one('res.users', required=True, ondelete='restrict')
    number = fields.Char()
    revision = fields.Integer()
    action = fields.Char(required=True)
    text = fields.Text()
    token = fields.Char()


class Document(models.Model):
    _inherit = 'pb.cs.plan'

    def _line_scope(self, person):
        enabled = self.area_ids.filtered('enabled')
        if person and person != self.main_contact_id:
            enabled = enabled.filtered(lambda a: a.owner_id == person and self.mode == 'client')
        return enabled.area_id.sorted('sequence')

    def _written(self, person):
        domain = [('plan_id', '=', self.id), ('dropped', '=', False),
                  ('area_id', 'in', self._line_scope(person).ids)]
        if person and person != self.main_contact_id:
            domain.append(('author_id', '=', person.user_id.id))
        return self.env['pb.cs.line'].search(domain)

    def _document_types(self):
        return {'form': self.env._('Form'), 'sheet': self.env._('Excel'), **self._source_kinds(), 'own': self.env._('Own words')}

    def _document_numbers(self):
        # All revisions, including superseded answers and dropped statements,
        # retain their places. Never renumber by area, filter, or reader.
        answers = self.env['pb.cs.answer'].with_context(active_test=False).search(
            [('plan_id', '=', self.id)], order='id')
        own = self.env.ref('pb_client_setup.q_in_16')
        written = self.env['pb.cs.line'].search([('plan_id', '=', self.id)], order='id')
        counts = Counter()
        numbers = {}
        for answer in answers:
            prefix = 'W' if answer.question_id == own else 'F'
            counts[prefix] += 1
            numbers[answer.id] = '%s-%02d' % (prefix, counts[prefix])
        for i, entry in enumerate(written, 1):
            numbers[-entry.id] = 'R-%02d' % i
        return numbers

    def _written_row(self, entry, types, numbers):
        source = types.get(entry.source, self.env._('Own words'))
        return {'id': -entry.id, 'number': numbers[-entry.id], 'revision': entry.revision,
                'area': entry.area_id.name, 'name': entry.statement if entry.kind != 'manual' else self.env._('Requirements document'), 'text': entry.statement,
                'source': self.env._('%(place)s, %(person)s, %(date)s', place=source,
                    person=entry.author_id.name, date=format_date(self.env, entry.create_date.date())),
                'kind': entry.kind, 'link': {'label': self.env._('Requirements document'), 'action': False},
                'todo': entry.todo, 'issue': '', 'suggestion': entry.suggestion or self.env._('Ask the team to check this by hand until it can be set up.')}

    @api.model
    def _review_lines(self, plan, *, record_matches=True):
        rows, skipped = super()._review_lines(plan, record_matches=record_matches)
        if plan:
            types = plan._document_types()
            numbers = plan._document_numbers()
            for line in plan._written(plan.main_contact_id):
                rows.append((plan._written_row(line, types, numbers), plan.env['pb.cs.answer'], line, None))
        return rows, skipped

    @api.model
    def _save_review(self, answer, requirement, changes):
        if requirement._name == 'pb.cs.line':
            if set(changes) != {'todo'} or requirement.kind != 'todo':
                raise AccessError(self.env._('Choose a current row and try again.'))
            requirement.write(changes)
            return requirement
        return super()._save_review(answer, requirement, changes)

    @api.model
    def _document(self, plan, person):
        questions = plan._question_scope(person)
        areas = (plan._line_scope(person) | questions.area_id).sorted('sequence')
        types = plan._document_types()
        numbers = plan._document_numbers()
        rows = []
        # Use the scoped current answers only. Earlier records never contribute
        # a summary, a filename, a comment, or an export row after a referral.
        form, _skips = self._form_lines(plan, questions, document=True)
        dates = []
        for row, answer, decision, adapter in form:
            q = answer.question_id
            kind = row['kind']
            if kind in ('manual', 'rejected'):
                kind = 'draft'
            if (kind == 'updated' and isinstance(adapter, Pack)
                    and (adapter.recorded_match(decision) or getattr(adapter, 'check_saved', False))
                    and not adapter.private_current):
                # Read with the same scoped plan and scheme binding as the client page.
                _current, same = answer._answer_pack().client_match(plan.company_id, decision)
                if not same:
                    kind = 'draft'
            if kind in ('updated', 'pending'):
                kind = 'set'
            own = q.bank_key == 'IN-16'
            value = answer.value or {}
            quote = answer._answer_text(rows=True) if 'choice' in value else value.get('words') or answer._answer_text(rows=True)
            if answer.file_ids:
                quote = '\n'.join(filter(None, [quote, ', '.join(answer.file_ids.mapped('name'))]))
            link = row['link']
            label = link['label']
            url = ''
            if not person and link.get('action') and kind in ('set', 'draft'):
                action = self.env.ref(link['action'], raise_if_not_found=False)
                if action:
                    url = '/bizapp/' + (action.sudo().path or 'action-%s' % action.id)
            note = self.env._('Draft in: %(place)s', place=label) if kind == 'draft' else self.env._('Setting: %(place)s', place=label)
            if row.get('pack') == 'site_brand' and row['kind'] == 'manual':
                # The document has no way to carry the Branding step in a URL.
                note = adapter.client_note() if person else row['detail']
                url = ''
            elif kind == 'todo':
                note = row['suggestion']
            elif kind == 'ask':
                note = self.env._('The client needs to answer this question.')
            # A decision in the review must not reveal a match in the
            # client's requirements page or its downloaded copy either.
            private = person and getattr(adapter, 'private_current', False)
            if private and kind != 'ask':
                kind = 'draft'
                note = self.env._('Sent for review')
            if answer._start_created():
                kind, note, url = 'set', self.env._('Set from your People file'), ''
            statement = (quote or q.name) if private else row['text']
            if statement != q.name and not own:
                if row['name'].endswith('?'):
                    statement = row['name'] + ' ' + statement
                else:
                    statement = self.env._('%(name)s: %(answer)s', name=row['name'], answer=statement)
            rows.append(dict(number=numbers[answer.id], area=q.area_id.id,
                revision=answer.revision, statement=statement, kind=kind, source='own' if own else 'form',
                origin=row['source'], quote=quote or q.name, note=note, url=url, question=q.id,
                edited=bool(not private and row.get('corrected')), entry=0))
            if answer.sheet_revision and answer.revision == answer.sheet_revision and not answer.staff_entered:
                rows[-1]['source'] = 'sheet'
            dates.append(answer.write_date)
        written = plan._written(person)
        accepted = plan.env['pb.cs.line'].search([('plan_id', '=', plan.id), ('accepted_id', 'in', [a.id for _, a, _, _ in form])])
        items = plan._inventory(person, lookup=True) if accepted or written.filtered('evidence') else {}
        by_answer = {a.id: row for (_, a, _, _), row in zip(form, rows)}
        by_question = {a.question_id.id: a for _, a, _, _ in form}
        targets = (written.target_id & questions).filtered(lambda q: q.id not in by_question)
        if targets:
            by_question.update({a.question_id.id: a for a in plan.env['pb.cs.answer'].search([
                ('plan_id', '=', plan.id), ('question_id', 'in', targets.ids)])})
        for entry in accepted:
            if (not entry.accepted_id.staff_entered and entry.accepted_revision == entry.accepted_id.revision
                    and plan._evidence_current(entry, items)):
                row = by_answer[entry.accepted_id.id]
                proof = plan._proof(entry, items, types)
                row.update(number=numbers[-entry.id], proof=proof, origin=proof[0]['name'], quote=proof[0]['quote'], source=entry.source)
        for entry in written:
            row = plan._written_row(entry, types, numbers)
            note = row['suggestion'] if entry.kind == 'todo' else self.env._('This needs a person to check it.')
            rows.append(dict(number=row['number'], area=entry.area_id.id, revision=entry.revision,
                statement=entry.statement, kind='draft' if entry.kind == 'manual' else entry.kind,
                source=entry.source, origin=row['source'], quote=entry.quote, note=note, url='',
                question=entry.from_question_id.id if entry.from_question_id in questions else 0, edited=entry.user_edited if entry.evidence else entry.revision > 1, entry=entry.id))
            if entry.evidence:
                proof = plan._proof(entry, items, types)
                target = entry.target_id
                adapter = adapter_for(self.env, target) if target and not target.retired_into else None
                rows[-1].update(proof=proof, origin=proof[0]['name'], proposal=bool(adapter))
                existing = by_question.get(target.id)
                if existing and existing._matches_plain_suggestion(entry):
                    rows[-1].update(proposal=False, already_answered=True, note=self.env._('Already answered this way.'))
                elif adapter:
                    if existing and (plan._read_has_answer(existing) or existing.file_ids):
                        rows[-1]['replace_revision'] = existing.revision
                    rows[-1]['note'] = self.env._('Draft in: %(place)s', place=adapter.label)
                    rows[-1]['preview'] = adapter.preview(entry.proposal)
                    rows[-1]['warning'] = plan._number_warning(entry)
                    if isinstance(adapter, Pack) and adapter.name == 'late':
                        added = adapter.added_bands(entry.released_proposal or {}, entry.proposal or {})
                        if added:
                            rows[-1]['preview'] = _text(adapter.lines(entry.proposal, plan.company_id, added=added))
            dates.append(entry.write_date)
        # The digest must agree for readers using different languages.
        token = hashlib.sha256(json.dumps([plan.id, plan.main_contact_id.id,
            sorted((r['number'], r['revision'], r['area']) for r in rows),
            sorted((a.id, d.id, d.decision or '') for _, a, d, _ in form)]).encode()).hexdigest()
        by_area = defaultdict(list)
        indexed = {}
        for row in rows:
            row.update(sent=False, comments=[])
            indexed[row['number']] = row
            by_area[row['area']].append(row)
        confirmation = ''
        history = plan.env['pb.cs.document.event'].search([('plan_id', '=', plan.id),
            ('action', 'in', ['comment', 'send', 'share', 'confirm'])])
        for event in history:
            if event.action in ('share', 'confirm') and event.token == token:
                confirmation = event.action
            row = indexed.get(event.number)
            if not row or event.revision != row['revision']:
                continue
            if event.action == 'send':
                row['sent'] = True
            if event.action == 'comment':
                row['comments'].append((event.user_id.name, event.text))
        sources = Counter()
        for row in rows:
            row['from_keys'] = sorted({p['source'] for p in row.get('proof', [])} or {row['source']})
            sources.update(row['from_keys'])
        counts = Counter(r['kind'] for r in rows)
        writable = set(plan._line_scope(person).ids)
        sections = [{'area': a, 'rows': by_area[a.id], 'open': any(r['kind'] == 'ask' for r in by_area[a.id]),
                     'add': a.id in writable} for a in areas]
        return {'outcomes': {'set': self.env._('Updates the setting'), 'draft': self.env._('We can do this'),
                    'ask': self.env._('Question for the client'), 'todo': self.env._('We can’t do this yet')},
                'lines': rows, 'sections': sections, 'token': token, 'confirmation': confirmation,
                'types': types, 'sources': sources, 'counts': counts, 'updated': format_date(plan.env,
                    max(dates).date() if dates else fields.Date.context_today(plan)),
                'kinds': {'set': self.env._('Setting'), 'draft': self.env._('Draft'),
                          'ask': self.env._('Question'), 'todo': self.env._('To-do')},
                'asks': [r for r in rows if r['kind'] == 'ask'],
                'unsent': [r for r in rows if r['kind'] == 'ask' and not r['sent']]}

    def _check_document_recipient(self, person, question_id=False):
        if not person.user_id.active or not person.user_id.share or not person.user_id._has_group('pb_client_setup.group_cs_client'):
            if question_id:
                raise UserError(self.env._('Invite the main contact first, so there is someone to send this back to.'))
            raise UserError(self.env._('Invite the main contact before sending the document.'))

    def _send_document(self, questions, recipient=None, question_id=False):
        person = recipient or self.main_contact_id
        self._check_document_recipient(person, question_id)
        language = self.with_context(lang=person.user_id.lang).env
        title = language._('Questions for you') if questions else language._('Please check the requirements document')
        destination = '/client-setup/answers?question=%s' % question_id if question_id else '/client-setup/requirements?view=document'
        link = self.company_id.get_base_url().rstrip('/') + destination
        label = language._('Open the question') if question_id else language._('Requirements document')
        body = Markup('<p>%s</p><p><a href="%s">%s</a></p>') % (title, link, label)
        self.env['mail.mail'].create({'email_to': person.user_id.login, 'subject': title,
                                     'body_html': body, 'auto_delete': True})

    @api.model
    def _change_document(self, action, token, number='', statement='', area=0, source='', kind='manual',
                         *, review_recipient=None, replace=False, answer_revision=None):
        plan, person = self._document_actor(changing=True)
        doc = self._document(plan, person)
        if token != doc['token']:
            raise UserError(self.env._('The document changed. Open it again before continuing.'))
        check_credentials(self.env, statement)
        statement = statement.strip()
        if action in ('add', 'edit', 'comment') and (not statement or len(statement) > 6000 or '\x00' in statement):
            raise UserError(self.env._('Write up to 6,000 characters.'))
        row = next((r for r in doc['lines'] if r['number'] == number), None)

        def record(selected=None, text=''):
            plan.env['pb.cs.document.event'].create({'plan_id': plan.id, 'user_id': self.env.uid,
                'action': action, 'number': selected['number'] if selected else False, 'token': token,
                'revision': selected['revision'] if selected else 0, 'text': text})

        if action == 'add' and area in plan._line_scope(person).ids and source in doc['types'] and (
                source != 'form' and kind in ('ask', 'manual', 'todo')):
            plan.env['pb.cs.line'].create({'plan_id': plan.id, 'area_id': area, 'author_id': self.env.uid,
                'statement': statement, 'source': source, 'quote': statement, 'kind': kind})
        elif action in ('edit', 'drop', 'accept') and row and row['entry'] and row.get('proof'):
            self._decide_proposal(row['entry'], row['revision'], action, statement,
                                  replace=replace, answer_revision=answer_revision)
        elif action in ('edit', 'drop') and row and row['entry']:
            entry = plan.env['pb.cs.line'].browse(row['entry'])
            record(row, entry.statement)
            entry.write({'revision': entry.revision + 1, **(
                {'statement': statement} if action == 'edit' else {'dropped': True})})
        elif action == 'comment' and row:
            record(row, statement)
            if doc['confirmation'] == 'confirm':
                plan.env['pb.cs.document.event'].create({'plan_id': plan.id, 'user_id': self.env.uid,
                    'action': 'share', 'token': token})
        elif action == 'confirm' and person and person == plan.main_contact_id and doc['confirmation'] == 'share':
            record()
        elif action == 'share' and not person and doc['lines'] and doc['confirmation'] != 'share':
            plan._send_document(False)
            record()
        elif action == 'send' and not person:
            selected = [r for r in doc['unsent'] if not number or r['number'] == number]
            if not selected:
                raise UserError(self.env._('There are no new questions to send.'))
            if review_recipient:
                if review_recipient.plan_id != plan or len(selected) != 1 or not selected[0]['question']:
                    raise AccessError(self.env._('You cannot make that change to this document.'))
                plan._send_document(True, recipient=review_recipient, question_id=selected[0]['question'])
            else:
                plan._send_document(True)
            for question in selected:
                record(question)
        else:
            raise AccessError(self.env._('You cannot make that change to this document.'))
