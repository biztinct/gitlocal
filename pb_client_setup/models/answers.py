import base64
from datetime import datetime, timezone

from markupsafe import Markup

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools import email_normalize

from ..credentials import check_credentials
from ..released import answer_changed, value_key
from .plan import START_FILL


class SetupAnswer(models.Model):
    _name = 'pb.cs.answer'
    _description = 'Client answer'
    _rec_name = 'question_id'

    plan_id = fields.Many2one('pb.cs.plan', required=True, ondelete='cascade', index=True)
    question_id = fields.Many2one('pb.cs.question', required=True, ondelete='restrict', index=True)
    state = fields.Selection([('open', 'Not answered'), ('answered', 'Answered'), ('talk', 'To talk through'),
                              ('passed', 'With a colleague'), ('skipped', 'Not relevant')], default='open', required=True)
    value = fields.Json()
    usual_kept = fields.Boolean(string='Usual choice kept', copy=False)
    usual_by_client = fields.Boolean(copy=False)
    usual_token = fields.Char(copy=False)
    usual_route = fields.Json(string='Usual route', copy=False)  # Frozen wording and version for a route kept as is.
    released_value = fields.Json(copy=False)
    released_question_id = fields.Many2one('pb.cs.question', copy=False, ondelete='restrict')
    released_current = fields.Boolean(copy=False)
    # Current and old tables can use the very same numbered cells.
    current_value_key = fields.Char(copy=False)
    fill_warning = fields.Boolean(copy=False)
    fill_upload_id = fields.Many2one('pb.cs.upload', copy=False, ondelete='set null', index=True)
    # current_value_key changes on edit. Keep its original value for comparison only.
    fill_value_key = fields.Char(copy=False)
    fill_revision = fields.Integer(copy=False)
    fill_files = fields.Json(copy=False)
    staff_entered = fields.Boolean(copy=False)  # Preserve a pending client check across notes and files.
    clarification = fields.Text()
    clarification_revision = fields.Integer()
    guided_input = fields.Json()  # Unsubmitted words or the step needing clarification.

    @api.model
    def _reset_answer_recovery(self):
        from .released_upgrade import reset_recovery
        reset_recovery(self.env)

    def _register_hook(self):
        super()._register_hook()
        from .released_upgrade import recover
        recover(self.env)

    def write(self, vals):
        if 'value' in vals or 'revision' in vals or vals.get('fill_upload_id'):
            if len(self) > 1:
                return all(answer.write(vals) for answer in self)
            vals = dict(vals, usual_token=False)
            if (vals.get('fill_upload_id') or vals.get('state') == 'skipped'
                    or ('value' in vals and vals['value'] != self.value)):
                vals.update(usual_kept=False, usual_route=False, usual_by_client=False)
        if 'value' in vals and 'released_current' not in vals:
            vals = dict(vals, released_current=False, current_value_key=value_key(vals['value']))
        return super().write(vals)

    def _same_value(self, value, *, base=None):
        original = self.value if base is None else base.get('value')
        # An unchanged correction base remains valid even if a person or
        # choice on the original form is no longer available.
        if base is not None and value and value_key(value) == value_key(original):
            return True
        pack = self.question_id._pack()
        if not original or not value:
            return not original and not value
        try:
            if not pack:
                left, right = (self.question_id._clean_answer(v) for v in (value, original))
                return bool(left and right and not answer_changed(left, right))
            # A nonempty old row can read as an empty form. Cleaning that
            # form would incorrectly turn an unreadable row into "keep".
            left, right = (pack.read_answer(v) for v in (value, original))
            return bool(left and right and pack.equal(pack.clean(left), pack.clean(right)))
        except (UserError, KeyError, TypeError, ValueError, AttributeError):
            return False

    def _matches_plain_suggestion(self, entry):
        return bool(self and self.state == 'answered' and self.value and entry.target_id == self.question_id
                    and not entry.user_edited and not self.question_id._pack() and self._same_value(entry.proposal))

    def _current_requirement(self):
        self.ensure_one()
        return self.env['pb.cs.requirement'].search([
            ('answer_id', '=', self.id), ('revision', '=', self.revision)], limit=1)

    def _requirements_by_answer(self):
        # Read all current decisions for a list without a query per question.
        requirements = self.env['pb.cs.requirement']
        current = dict.fromkeys(self.ids, requirements)
        for decision in requirements.search([('answer_id', 'in', self.ids)]):
            if decision.revision == decision.answer_id.revision:
                current[decision.answer_id.id] = decision
        return current

    def _guided_value(self, decision=None, *, fallback=None):
        """Use the current correction for calculations. Keep the submission for editing."""
        self.ensure_one()
        if decision is None:
            decision = self._current_requirement()
        if (decision.answer_id == self and decision.revision == self.revision
                and not decision.released_reviewed and not self.released_current):
            correction = self._plain_correction(decision)
            if correction:
                return correction
        return (self.value or {}) if fallback is None else fallback

    def _plain_correction(self, decision):
        if (decision.accepted_correction and decision.decision != 'rejected'
                and (not decision.correction_base or self._same_value(self.value, base=decision.correction_base))):
            return decision.accepted_correction
        return False

    def _write_revision(self, changes, *, draft=False, confirming=False, client_save=False, staff_save=False,
                        keep_refusal=False):
        self.ensure_one()
        if self._client_note():
            changes = dict(changes, clarification_revision=changes['revision'])
        decisions = self.env['pb.cs.requirement']
        previous = decisions.search([('answer_id', '=', self.id), ('revision', '<=', self.revision)],
                                    order='revision desc', limit=1)
        # Never jump across a rejection or a later decision. A gap is safe
        # only if we can verify what the client had originally submitted.
        base = previous.correction_base
        carry = previous.accepted_correction and previous.decision != 'rejected'
        if carry and previous.revision != self.revision:
            carry = base and self._same_value(self.value, base=base)
        base = base or dict(value=self.value)
        guided = bool(self.question_id._pack())
        retire = carry and confirming and previous.released_reviewed
        # Plain saves are automatic. A different value hides a correction
        # until an administrator makes a new decision. It never erases it.
        replaced = (guided and carry and not draft and not retire and (confirming or 'value' in changes)
                    and not self._same_value(changes.get('value', self.value), base=base))
        # A note, attachment or change of status does not check a plain
        # answer. Keep its source until the client saves the value personally.
        if guided and confirming:
            changes = dict(changes, staff_entered=False)
        elif guided and 'answered_by' in changes and self._staff_pack_pending():
            # A note or attachment can change answered_by without confirming
            # the setting. Keep the pending check until a real confirmation.
            changes = dict(changes, staff_entered=True)
        if client_save:
            changes = dict(changes, staff_entered=False)
        elif guided and not confirming and self._start_unchecked():
            # Editing a guided draft or adding a note does not confirm it.
            changes = dict(changes, sheet_revision=changes['revision'])
        elif not guided and not confirming:
            same = 'value' not in changes or self._same_value(changes['value'])
            if same or staff_save:
                sheet = self.sheet_revision and self.sheet_revision == self.revision
                lines = self.env['pb.cs.line'].search([
                    ('accepted_id', '=', self.id), ('accepted_revision', '=', self.revision)])
                if sheet:
                    changes = dict(changes, sheet_revision=changes['revision'])
                if staff_save and not same and (sheet or lines):
                    changes = dict(changes, staff_entered=True)
                lines.write({'accepted_revision': changes['revision']})
            else:
                changes = dict(changes, staff_entered=False)
        keep_refusal = (keep_refusal and previous.decision == 'rejected' and previous.request_ref
                        and previous.revision == self.revision
                        and self._same_value(changes.get('value', self.value)))
        self.write(changes)
        # Only the system may create these copies. Keep the caller's identity
        # and check the answer write with its original permissions first.
        decisions = decisions.sudo()
        if keep_refusal:
            decisions.create(dict(answer_id=self.id, revision=self.revision, decision='rejected',
                                  request_ref=previous.request_ref))
        elif retire or replaced:
            # Stop later drafts from picking up a discarded correction, even
            # if the client eventually goes back to the first value.
            decisions.create(dict(answer_id=self.id, revision=self.revision))
        elif carry:
            decisions.create(dict(answer_id=self.id, revision=self.revision, correction_base=base,
                                  accepted_correction=previous.accepted_correction,
                                  reviewed=previous.reviewed or previous.accepted_correction,
                                  released_reviewed=previous.released_reviewed))
        return bool(carry and not replaced)

    def _has_earlier_correction(self):
        # Further client edits are not decisions. Only a later review ends
        # the reminder, including when the new answer matches settings.
        last = self.env['pb.cs.requirement'].search([
            ('answer_id', '=', self.id), ('revision', '<=', self.revision),
            '|', ('decision', '!=', False), '&', ('released_reviewed', '=', True),
            ('accepted_correction', '!=', False)], order='revision desc', limit=1)
        return bool(last.released_reviewed and last.accepted_correction and last.decision != 'rejected')

    def _start_unchecked(self):
        return bool(self and self.fill_upload_id and self.sheet_revision and self.sheet_revision == self.revision)

    def _start_files(self):
        return [[f.id, f.name, f.attachment_id.id, f.attachment_id.checksum] for f in self.file_ids]

    def _start_unchanged(self):
        # The staff list has no answer cells. Its file is part of the original value.
        return bool(self and self.fill_upload_id and self.fill_revision == self.revision
                    and self.state == 'answered' and not self.staff_entered and not self.guided_input
                    and not self.delegated_to and not self.clarification and not self.released_current
                    and self.fill_value_key == self.current_value_key == value_key(self.value)
                    and self._start_files() == (self.fill_files or [])
                    and not self._current_requirement()
                    and not self.env['pb.cs.answer.edit'].search_count([
                        ('answer_id', '=', self.id), ('base_revision', '=', self.revision)], limit=1))

    def _start_withdrawn(self):
        # Replacing a read-only preview also retires the upload, without Undo.
        return bool(self.fill_upload_id.state == 'removed' and self.fill_upload_id.confirmed_by)

    def _start_warning_text(self):
        if not self._start_withdrawn():
            return self.env._('A department in this answer was removed. Check this answer.')
        return self.env._('The records from %(file)s were removed. Check this answer.', file=self.fill_upload_id.name)

    def _start_created(self):
        return (self.fill_upload_id.state == 'confirmed' and self.question_id.bank_key in START_FILL['confirmed']
                and self._start_unchanged())

    def _page_flags(self):
        # Read only the rows already scoped for this page. Never use this
        # snapshot for a save, application or permission check.
        opened = self.filtered(lambda a: a.state == 'open')
        quotes = {('guided-request-%s' % a.id, (a.guided_input or {}).get('source_words') or a._client_note()): a.id
                  for a in opened}
        lines = self.env['pb.cs.line']
        sent = set()
        if quotes:
            for line in lines.search([('plan_id', 'in', opened.plan_id.ids), ('dropped', '=', False),
                                      ('subject', 'in', [s for s, _ in quotes])]):
                key = (line.subject, line.quote or '')
                if key in quotes:
                    sent.add(quotes[key])
        accepted = {(line.accepted_id.id, line.accepted_revision)
                    for line in lines.search([('accepted_id', 'in', self.ids)])}
        edits = self.env['pb.cs.answer.edit'].sudo().search([
            ('answer_id', 'in', self.ids), ('user_id', '=', self.env.uid)])
        return dict(sent=sent, accepted=accepted,
                    edits={(edit.answer_id.id, edit.base_revision): edit for edit in edits})

    def _staff_pack_pending(self):
        return bool(self and self.plan_id.mode == 'client' and self.state == 'answered'
                    and (self.staff_entered or not self.answered_by or not self.answered_by.share)
                    and self.question_id._pack() and self._current_requirement().decision != 'updated')

    def _awaiting_confirmation(self, *, flags=None):
        self.ensure_one()
        if self.env.user.share and self._staff_pack_pending():
            return True
        if self.sheet_revision and self.sheet_revision == self.revision:
            return True
        if flags is not None:
            return (self.id, self.revision) in flags['accepted']
        return bool(self.env['pb.cs.line'].search_count([
            ('accepted_id', '=', self.id), ('accepted_revision', '=', self.revision)], limit=1))

    def _earlier_answer(self, reviewed=None):
        question = self.released_question_id or self.question_id
        text = question._legacy_summary(reviewed or self.released_value or {})
        title = question._released_title()
        return '\n'.join([title, text]) if text and title != self.question_id.name else text

    def _choice_words(self):
        value = self.value or {}
        return value.get('choice') and value.get('words')

    def _converted_title(self):
        from .released_upgrade import NARROWED
        if (self.released_value and not self.current_value_key and not self.released_current
                and self.question_id.bank_key in NARROWED):
            return self.question_id._released_title()
        return ''

    def _client_note(self):
        return (self.clarification or '') if self.clarification_revision == self.revision else ''

    def _answer_notes(self):
        # Reading a suggestion never replaces the note typed by the client.
        source = (self.guided_input or {}).get('source_words')
        return '\n'.join(dict.fromkeys(filter(None, (self._client_note(), source))))

    def _review_words(self):
        return '\n'.join(dict.fromkeys(filter(None, (self._answer_notes(), self._choice_words()))))

    def _pack_request_sent(self, *, flags=None):
        self.ensure_one()
        if flags is not None:
            return self.id in flags['sent']
        return bool(self.env['pb.cs.line'].search_count([
            ('plan_id', '=', self.plan_id.id), ('subject', '=', 'guided-request-%s' % self.id),
            ('dropped', '=', False), ('quote', '=', (self.guided_input or {}).get('source_words') or self._client_note())]))

    def _answer_pack(self):
        from .packs import SchemeHistory
        pack = self.question_id._pack()
        if isinstance(pack, SchemeHistory) and self.state == 'answered':
            pack.bind_history(self.env['pb.cs.requirement'].search([
                ('answer_id', '=', self.id), ('revision', '=', self.revision)], limit=1))
        return pack

    def _kept_message(self, same=False):
        return (self.env._('This is how your site works today. Nothing needs to change.') if same else
                self.env._('Saved as your answer. Our team checks it before changing anything.'))

    def _kept_sentence(self, *, cache=None, lines=None):
        from .usual import _current_sentence
        if not self.usual_kept or self.usual_route:
            return
        question = self.question_id
        fixed = question._usual_sentence()
        if fixed or not question._pack():
            return fixed
        key = ('kept_sentence', self.id, self.revision)
        if cache is not None and key in cache:
            return cache[key]

        def describe():
            pack = self._answer_pack()
            pack._usual_cache = cache
            company = self.plan_id.company_id
            shown = lines if lines is not None else pack.client_lines(self.value, company)
            return _current_sentence(self.env, question.bank_key or '', self.value, shown, pack, company)

        text = question._optional_read(describe)
        if cache is not None:
            cache[key] = text
        return text

    def _answer_text(self, rows=False, *, cache=None):
        from .packs import SchemeHistory
        if self.usual_route:
            return self.usual_route['text']
        sentence = self._kept_sentence(cache=cache)
        if sentence:
            return sentence
        value = self.value or {}
        if self.released_current:
            return self._earlier_answer()
        if self.question_id.retired_into:
            # Before conversion, a retired answer can still use the original
            # choices or approval steps even if the question now has columns.
            earlier = self.question_id._legacy_summary(value)
            if earlier:
                return earlier
        if self._choice_words():
            return self.question_id._current_summary(value)
        pack = self._answer_pack()
        if pack and pack.name == 'late' and (self.guided_input or {}).get('auto_bands'):
            from .packs import _text
            return _text(pack.lines(value, self.plan_id.company_id, added=self.guided_input['auto_bands']))
        if pack and value and (isinstance(pack, SchemeHistory) or (cache is not None and not rows)):
            pack._usual_cache = cache
            return pack.preview(value)
        return self.question_id._row_summary(value) if rows else self.question_id._summary(value)

    def _explanation(self):
        self.ensure_one()
        value = self.value or {}
        q = self.question_id
        words = (value.get('words') if q.shape == 'words' and not q._pack()
                 else self._answer_text(rows=True))
        if (not self.released_current and q.editor in ('late', 'shifts') and value.get('rows')
                and not (self.guided_input or {}).get('auto_bands')):
            from .setting_adapters import adapter_for
            adapter = adapter_for(self.env, q)
            if adapter:
                words = adapter.preview(value)
        return '\n'.join(filter(None, (words, self._answer_notes())))

    revision = fields.Integer(default=0)
    answered_by = fields.Many2one('res.users', ondelete='restrict')
    delegated_to = fields.Many2one('pb.cs.contact', ondelete='restrict')
    file_ids = fields.One2many('pb.cs.answer.file', 'answer_id')
    active = fields.Boolean(default=True, required=True)
    prior_answer_id = fields.Many2one('pb.cs.answer', ondelete='restrict', groups='base.group_system')
    passed_by = fields.Many2one('res.users', ondelete='restrict')
    _once = models.Constraint('unique(plan_id, question_id, active)', 'There is already an answer to this question.')


class AnswerEdit(models.Model):
    _name = 'pb.cs.answer.edit'
    _description = 'Unconfirmed change to a client answer'

    answer_id = fields.Many2one('pb.cs.answer', required=True, ondelete='cascade', index=True)
    user_id = fields.Many2one('res.users', required=True, ondelete='cascade')
    base_revision = fields.Integer(required=True)
    revision = fields.Integer(default=1)
    value = fields.Json()
    guided_input = fields.Json()
    _once = models.Constraint('unique(answer_id, user_id)', 'Only one pending change per person and answer.')


class AnswerFile(models.Model):
    _name = 'pb.cs.answer.file'
    _description = 'File for a question'
    _order = 'id'

    answer_id = fields.Many2one('pb.cs.answer', required=True, ondelete='cascade', index=True)
    name = fields.Char(required=True)
    attachment_id = fields.Many2one('ir.attachment', required=True, ondelete='restrict')
    added_by = fields.Many2one('res.users', required=True, ondelete='restrict')
    added_revision = fields.Integer(copy=False)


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

    def _later_questions(self, questions, cache=None):
        if self._is_live():
            return {}
        later = {}
        # Per-kind questions share one prerequisite. Check it once per
        # scope calculation, never across requests or setting changes.
        prerequisites = {}
        for question in questions.filtered('adapter_key'):
            pack = question._pack()
            if not pack:
                continue
            key = pack.later_group or question.id
            if key not in prerequisites:
                pack._usual_cache = cache
                prerequisites[key] = pack.later(self.company_id)
            reason = prerequisites[key]
            if reason:
                later[question.id] = reason
        if later and self.id:
            # Existing answers, including work in progress, stay accessible
            # even if the company later removes its last scheme.
            saved = self.env['pb.cs.answer'].search([
                ('plan_id', '=', self.id), ('question_id', 'in', list(later))])
            for question in saved.question_id:
                later.pop(question.id, None)
        return later

    def _question_scope(self, person, *, page=None):
        questions = self._assigned_questions(person)
        later = self._later_questions(questions, page['reads'] if page is not None else None)
        if page is not None:
            # Only return scope computed for this actor. Never take it from a request.
            page.update(assigned=questions, later=later)
        return questions.filtered(lambda q: q.id not in later) if later else questions

    def _unavailable_questions(self, questions):
        from .reading import _LOCAL_SETUP
        return questions.filtered(lambda q: q.adapter_key in _LOCAL_SETUP and not q._pack().available())

    def _plan_questions(self):
        self.ensure_one()
        areas = self.area_ids.filtered('enabled').area_id
        return self.env['pb.cs.question']._in_plan(self, areas) - self.omitted_ids

    def _assigned_questions(self, person):
        # An unavailable app has no editable question, even for staff or on a
        # live site. Only the administrator's review reads the original list.
        questions = self._plan_questions()
        questions -= self._unavailable_questions(questions)
        if person and person != self.main_contact_id:
            enabled = self.area_ids.filtered('enabled')
            assigned = enabled.filtered(lambda row: row.owner_id == person and self.mode == 'client').area_id
            own = questions.filtered(lambda q: q.area_id in assigned)
            shares = self.env['pb.cs.answer'].search([('plan_id', '=', self.id), ('delegated_to', '=', person.id),
                                                      ('question_id', 'in', questions.ids)])
            return own | shares.question_id
        return questions

    @api.model
    def _answer_for(self, key, *, changing=False, locked_scope=None, page=None):
        # A table submission has already resolved the actor and locked this
        # plan once. The private tuple never comes from HTTP or RPC data.
        if locked_scope is None:
            plan, person = self._answer_actor()
        else:
            plan, person, questions = locked_scope
        if changing:
            if not key:
                raise UserError(self.env._('Choose a question first.'))
            if plan._is_live():
                raise UserError(self.env._('This company is already live. You can read its answers.'))
            if locked_scope is None:
                plan._lock_for_change()
        if locked_scope is None:
            questions = plan._question_scope(person, page=page)
        question = questions.filtered(lambda q: q.id == key) if key else questions.sorted(lambda q: q._answer_order())[:1]
        if key and not question:
            raise AccessError(self.env._('This question is not assigned to you.'))
        answer = plan.env['pb.cs.answer'].search([('plan_id', '=', plan.id), ('question_id', '=', question.id)], limit=1) if question else plan.env['pb.cs.answer']
        if changing and person and plan.mode == 'analyst' and answer.delegated_to != person:
            raise AccessError(self.env._('Your analyst is filling in this plan.'))
        if changing and answer.delegated_to and answer.delegated_to != person:
            raise UserError(self.env._('Your colleague is answering this question.'))
        if changing and plan._saved_week_readonly(answer):
            raise UserError(self.env._('This working week has already been saved. Ask your administrator to change it.'))
        return plan, person, questions, question, answer

    def _can_check_start(self, person):
        return bool(person or (self.mode == 'analyst' and self.analyst_id.id == self.env.uid))

    def _saved_week_readonly(self, answer):
        if not answer or answer.state != 'answered' or answer.question_id.adapter_key != 'week_people':
            return False
        pack = answer.question_id._pack()
        if not pack or not self._saved_roster_answer(answer, pack):
            return False
        if pack.model not in self.env:
            return True
        today = str(pack.service(self.company_id)._today())
        return any(row.get('date_from') and row['date_from'] < today for row in answer._guided_value().get('rows', []))

    @api.model
    def _save_answer(self, key, revision, action, payload=None, *, locked_scope=None, column_signature=None, words_changed=False):
        plan, person, questions, question, answer = self._answer_for(key, changing=True, locked_scope=locked_scope)
        if not question:
            raise UserError(self.env._('Choose a question first.'))
        check_credentials(self.env, payload)
        if action == 'save' and column_signature is not None and column_signature != question._column_signature():
            raise UserError(self.env._('This page is out of date. Refresh and answer again.'))
        if revision != (answer.revision or 0):
            raise UserError(self.env._('Someone has changed this answer. Open it again to see their changes.'))
        if answer.state == 'skipped' and action not in ('skip', 'restore'):
            raise UserError(self.env._('Put this question back before changing its answer.'))
        vals = {'revision': answer.revision + 1, 'answered_by': self.env.uid}
        pack = question._pack()
        if action == 'start_empty':
            if not plan._can_check_start(person) or not answer._start_unchecked():
                raise UserError(self.env._('Open the question again before changing this answer.'))
            answer._write_revision(dict(vals, state='open', value={}, guided_input={}, fill_upload_id=False,
                                        fill_value_key=False, fill_revision=0, fill_files=False, sheet_filename=False, sheet_revision=0, fill_warning=False),
                                   client_save=True)
            return answer
        if action == 'confirm' and answer._start_unchecked() and not plan._can_check_start(person):
            raise UserError(self.env._('Ask the client to confirm this answer first.'))
        # A note or file on a historical role does not cancel an approval.
        earlier = answer.released_current and question.bank_key != 'WS-19'
        has_words = bool(answer._review_words())
        if pack and action in ('save', 'confirm'):
            if pack.name == 'joining_list' and isinstance(payload, dict):
                # Change my answer reopens the submitted titles, even for a
                # different contact. Keep their original language on every
                # revision and never trust a language supplied by the browser.
                language = answer.value.get('lang') if isinstance(answer.value, dict) else None
                payload = dict(payload, lang=language or self.env.lang)
            if answer.value and not answer.released_value and not pack.read_answer(answer.value):
                vals['released_value'] = answer.value
            vals['guided_input'] = {}
            if pack.name == 'trip_cost_types' and answer.value and not pack.read_answer(answer.value):
                # Adding an empty input can trigger an autosave before typing.
                # A blank form must not discard an earlier numbered list.
                additions = pack.read_answer(payload).get('rows', [])
                if not any(row['name'].strip() for row in additions):
                    raise UserError(self.env._('Please answer this question again.'))
            # Only a confirmation promotes a partial answer to the review queue.
            if action == 'confirm':
                value = pack.from_answer(answer.value) if payload is None else pack.clean(payload)
                added = pack.added_bands(payload or answer.value or {}, value, (answer.guided_input or {}).get('auto_bands'))
                if added:
                    vals['guided_input'] = {'auto_bands': added}
                vals.update(value=value, state='answered')
            else:
                vals.update(value=pack.draft(payload), state='open')
        elif action == 'save':
            value = question._clean_answer(payload or {})
            vals.update(value=value, state='answered' if value or answer.file_ids else 'open')
        elif action == 'clarify':
            words = payload.get('words') if isinstance(payload, dict) else None
            if not isinstance(words, str) or (not words.strip() and not answer.clarification) or len(words) > 12000 or '\x00' in words:
                raise UserError(self.env._('Enter up to 12,000 characters.'))
            question._check_account_nickname(words, index=None)
            vals.update(clarification=words.strip(), clarification_revision=vals['revision'],
                        state='answered' if not pack and not earlier and (answer.value or answer.file_ids) else ('talk' if words.strip() else 'open'))
        elif action == 'talk':
            vals['state'] = 'talk'
        elif action == 'skip':
            vals['state'] = 'skipped'
        elif action == 'restore':
            vals['state'] = 'answered' if not pack and not earlier and (answer.value or answer.file_ids) else 'open'
        else:
            raise UserError(self.env._('Choose an action for this question.'))
        if answer:
            if answer.fill_warning and action in ('save', 'confirm') and plan._can_check_start(person):
                vals['fill_warning'] = False
            if (not words_changed and (action == 'confirm' or (action == 'save' and not pack))
                    and not answer.usual_route and not answer.released_current and answer._same_value(vals['value'])):
                if (answer._start_unchecked() and plan._can_check_start(person) and answer._start_unchanged()):
                    # Checking the original cells changes the status, not the source.
                    vals['fill_revision'] = vals['revision']
                if (vals['state'] == answer.state and 'fill_warning' not in vals and not answer._awaiting_confirmation()
                        and not plan.env['pb.cs.requirement'].search_count([
                            ('answer_id', '=', answer.id), ('revision', '=', revision), ('released_reviewed', '=', True)])):
                    return answer
                # A change of state counts, but the unchanged evidence still applies.
                plan._carry_evidence(answer, vals['revision'])
                if not answer._converted_title() and (not pack or answer._choice_words()):
                    vals.pop('value')
            # A note or file reopens a refused request even during a discussion.
            keep_refusal = action in ('talk', 'skip', 'restore') or (action == 'save' and not words_changed)
            checking = bool(person) or (answer._start_unchecked() and plan._can_check_start(person))
            recheck = answer._write_revision(vals, draft=action == 'save', confirming=action == 'confirm',
                                      keep_refusal=keep_refusal, client_save=not pack and action == 'save' and checking,
                                      staff_save=not pack and action == 'save' and not checking)
            if recheck and action != 'save':
                return answer  # An administrator must recheck the correction.
        else:
            answer = plan.env['pb.cs.answer'].create(dict(vals, plan_id=plan.id, question_id=question.id,
                                                        current_value_key=value_key(vals.get('value'))))
        if action == 'save' and not pack and locked_scope is None:
            plan._carry_card_typing(question, person, answer, revision)
        if (not words_changed and pack and action == 'confirm' and not has_words
                and pack.name != 'site_brand' and not pack.private_current
                and not pack.no_change(value) and not pack.blocked(plan.company_id, value)):
            if pack.equal(pack.current(plan.company_id, value), value) and not answer._has_earlier_correction():
                current = plan.env['pb.cs.requirement'].search([
                    ('answer_id', '=', answer.id), ('revision', '=', answer.revision)], limit=1)
                plan._record_match(answer, current, pack, value)
        return answer

    def _saved_roster_answer(self, answer, pack):
        from .roster_packs import RosterTable
        return isinstance(pack, RosterTable) and answer.state == 'answered' and not pack.previous_text(answer.value) and bool(
            self.env['pb.cs.requirement'].search_count([
                ('answer_id', '=', answer.id), ('revision', '=', answer.revision),
                ('decision', '=', 'updated')], limit=1))

    def _pack_confirmed(self, answer, pack, *, flags=None):
        if answer.state != 'answered':
            return False
        from .pay_rows import PayTable
        value = pack.read_answer(answer.value or {})
        if getattr(pack, 'check_saved', False):
            # Check the stored structure, independent of renamed or archived choices.
            from ..question_wording import _current_company_answer
            if not _current_company_answer(pack, value):
                return False
        elif isinstance(pack, PayTable):
            if not value.get('rows'):
                return False
        elif pack.name == 'approval_cover':
            try:
                pack.confirmed_cover(value)
            except UserError:
                return False
        elif not self._saved_roster_answer(answer, pack) and pack.validate(value):
            return False
        # Calendar prerequisites pass a scoped plan but keep the answer and
        # pack under the payroll user's rights. Only check the confirmation
        # flag with the plan's access. Never return a written requirement.
        return not answer.with_env(self.env)._awaiting_confirmation(flags=flags)

    def _pack_pending_edit(self, answer, current=True):
        edits = self.env['pb.cs.answer.edit'].sudo()
        if not answer:
            return edits
        domain = [('answer_id', '=', answer.id), ('user_id', '=', self.env.uid)]
        if current:
            domain.append(('base_revision', '=', answer.revision))
        return edits.search(domain, limit=1)

    def _pack_client_view(self, question, answer, include_edit=True, *, cache=None, usual=None):
        self.ensure_one()
        pack = question._pack()
        pack._usual_cache = cache
        confirmed = self._pack_confirmed(answer, pack)
        readonly = self._saved_week_readonly(answer)
        edit = self._pack_pending_edit(answer) if include_edit and confirmed and not readonly else False
        source = edit or answer
        if confirmed and not edit:
            pack = answer._answer_pack()
            pack._usual_cache = cache
        draft = usual['value'] if usual else (source.guided_input or {}).get('read_value') or source.value or {}
        value = pack.read_answer(draft)
        company = self.company_id
        historical_cover = confirmed and not edit and pack.name == 'approval_cover'
        # Start dates and archived choices constrain new drafts, not saved revisions.
        from .pay_rows import PayTable
        historical_table = confirmed and not edit and (
            isinstance(pack, PayTable) or getattr(pack, 'check_saved', False) or self._saved_roster_answer(answer, pack))
        complete = historical_cover or historical_table or not pack.validate(value)
        steps = pack.client_steps(value)
        next_step = None if historical_cover or historical_table else pack.client_next_step(value)
        step = next((item for item in steps if next_step and item['id'] == next_step['id']), None)
        # Prefill the control, but require the client to submit it themselves.
        initial = {}
        if not draft or (pack.name == 'overtime_rules' and not value):
            initial = (question._optional_read(lambda: pack.prefill(company), {})
                       if question.band == 'usual' else pack.prefill(company))
        guided = source.guided_input or {}
        added = pack.added_bands(source.value or {}, value, guided.get('auto_bands'))
        steering = guided.get('steering')
        editing_step = steps[0]['id'] if usual and steps else steering or guided.get('step')
        if editing_step:
            step = next((item for item in steps if item['id'] == editing_step), step or steps[0])
        can_steer = bool(steering and step and step['control'] in ('one', 'several', 'ordered', 'leave_table', 'leave_starters'))
        sent = bool(guided.get('sent') or (answer and answer.state == 'open' and answer._pack_request_sent()))
        parts = [] if historical_table else pack.client_parts(value)
        for part in parts:
            part['summary_lines'] = pack.client_part_lines(part, value, added)
        from .company_packs import OptionalValues, LocalAnswer, LocalValues
        from .reading import _LOCAL_TIME, _LOCAL_PAY, _LOCAL_COMPANY, _LOCAL_CLAIMS, _LOCAL_SETUP
        from .packs import SchemeCalendar
        from .roster_packs import NamedRows
        from .time_packs import TimeAnswer
        if pack.name == 'clock_handling' and pack.can_open(company):
            current = question._optional_read(lambda: dict(pack.lines(pack.current(company) or {}, company)), {})
            for item in steps:
                item['current'] = current.get(item['question'])
        result = dict(time_page=isinstance(pack, TimeAnswer), local_only=pack.name in (*_LOCAL_TIME, *_LOCAL_PAY, *_LOCAL_COMPANY, *_LOCAL_CLAIMS, *_LOCAL_SETUP), readonly=readonly,
                      value=value, initial=initial, step=step, steps=steps,
                      parts=parts, words=guided.get('words', '') if steering else '',
                      draft_words=guided.get('draft_words', ''), steering=can_steer,
                      failed_read=bool(steering), sent=sent,
                      confirmed=confirmed and not edit, editing=bool(edit),
                      edit_id=edit.id if edit else False, edit_revision=edit.revision if edit else False,
                      complete=complete, lines=[], example='', status='',
                      request_option=pack.client_request_option() or bool(steering))
        if usual:
            result['usual_seed'] = usual['token']
        if 'return_reason' in guided and not confirmed:
            result['return_reason'] = guided['return_reason'] or self.env._(
                'Your Payobook team asked you to check this answer.')
        if pack.name in _LOCAL_SETUP:
            result.update(setup_form=pack.name, company_answer=True)
        if isinstance(pack, LocalAnswer):
            result['company_answer'] = True
        if isinstance(pack, LocalValues):
            result['company_form'] = pack.client_form()
        if pack.name == 'site_brand':
            result['note'] = pack.client_note()
        if not complete and draft:
            previous = pack.previous_text(draft) if not value else ''
            result['lines'] = [('', previous)] if previous else pack.client_partial_lines(value)
        same = False
        if complete:
            payload = pack.confirmed_cover(value) if historical_cover else value if historical_table else pack.from_answer(value)
            result['lines'] = pack.client_lines(payload, company, added)
            scope = payload
            if result['confirmed'] and not pack.private_current:
                decision = answer.with_env(self.env)._current_requirement()
                if decision.accepted_correction:
                    scope = pack.comparison_value(answer._guided_value(decision, fallback=payload))
            try:
                result['example'] = pack.client_example(scope, company)
            except UserError:
                pass
            if result.get('note'):
                result.update(status=result['note'], saved=False, before_lines=[], after_lines=[])
            elif result['confirmed'] and pack.no_change(scope):
                same = True
                result.update(status=self.env._('No change'), saved=True, before_lines=[], after_lines=result['lines'])
            elif result['confirmed'] and pack.private_current:
                # Only echo the submitted answer. Do not send comparison data
                # or a progress indicator even after an administrator reviews it.
                result.update(status=self.env._('Sent for review'), private_review=True,
                              saved=False, before_lines=[], after_lines=[], step=None, parts=[])
            elif result['confirmed']:
                snapshot = decision.before or {}
                recorded = pack.recorded_match(decision)
                checked_save = (getattr(pack, 'check_saved', False) and decision.decision == 'updated')
                if recorded or checked_save:
                    before, same = pack.client_match(company, decision)
                    expected = decision.reviewed
                    matches = False  # The recorded decision takes precedence over a fresh suggestion.
                else:
                    if getattr(pack, 'check_saved', False):
                        before = pack.available_current(company, scope)
                    else:
                        before = pack.current(company, scope) if pack.model in self.env else None
                    expected = pack.review_payload(company, scope) if isinstance(pack, OptionalValues) else scope
                    same = pack.equal(before, expected)
                    matches = same and not pack.blocked(company, scope)
                stale_match = (recorded or checked_save) and not same
                saved = decision.decision == 'updated' and not stale_match
                if stale_match:
                    snapshot = {}
                # Compare the current setting before replacing it with the
                # historical value. An inaccessible scheme is not evidence of a change.
                changed = saved and not recorded and not same and (
                    pack.name == 'overtime_rules' or (before is not None and isinstance(pack, SchemeCalendar)))
                not_set = pack.not_set_yet(company) if before is None else False
                after = scope
                if saved and snapshot and not snapshot.get('already'):
                    before = snapshot.get('value')
                    not_set = snapshot.get('before_not_set', False)
                # The client never receives the administrator's reasons or warnings.
                private = ('approval_holders', 'approval_cover', 'week_people', 'late_groups')
                render_before = pack.client_lines if pack.name in private else pack.lines
                before_lines = (render_before(before, company) if before is not None else
                                [('', self.env._('Not set yet'))] if not_set else [])
                if isinstance(pack, NamedRows) and before is not None:
                    before_lines = pack.before_lines(company, scope, before)
                already = matches and not saved and not (
                    answer._review_words() or decision.accepted_correction or answer._has_earlier_correction())
                if isinstance(pack, OptionalValues) and saved:
                    # Stored snapshots contain actual empty fields, never instructions.
                    after = decision.reviewed or expected
                    render_after = pack.lines(after, company)
                else:
                    render_after = pack.client_lines(after, company, added)
                result.update(status=self.env._('Sent for review') if stale_match else
                              self.env._('Changed since this answer') if changed else
                              self.env._('Already set this way') if already else (
                    self.env._('Saved in settings') if saved else self.env._('Draft for your administrator')),
                    saved=bool(saved or already), before_lines=before_lines,
                    after_lines=render_after + pack.client_extra_lines(company, after, snapshot))
        if not complete and not edit and value and answer.state == 'answered':
            decision = self.env['pb.cs.requirement'].search([
                ('answer_id', '=', answer.id), ('revision', '=', answer.revision),
                ('decision', '=', 'updated')], limit=1)
            if pack.recorded_match(decision) and not pack.private_current:
                # An archived choice or elapsed start date need not change the setting.
                bound = answer._answer_pack()
                _current, same = bound.client_match(company, decision)
                result.update(status=self.env._('Saved in settings') if same else self.env._('Sent for review'),
                              saved=same, confirmed=True, before_lines=[], after_lines=result['lines'])
            elif decision and pack.name == 'overtime_rules':
                # A moved finish can make a once valid clock range impossible.
                result.update(status=self.env._('Changed since this answer'), saved=True,
                              lines=pack.client_lines(value, company, added))
        if (not edit and not value and answer.state == 'answered' and not pack.private_current
                and pack.name in ('pay_closing_day', 'company_details', 'site_brand') and (answer.value or answer.file_ids)):
            if self.env['pb.cs.requirement'].search_count([
                    ('answer_id', '=', answer.id), ('revision', '=', answer.revision), ('decision', '=', 'updated')]):
                result.update(status=self.env._('Saved in settings'), saved=True, confirmed=True, readonly=True,
                              lines=[('', answer._answer_text() or ', '.join(answer.file_ids.mapped('name')))])
        if confirmed and not edit and answer.usual_kept:
            result['usual_kept'] = True
            result['status'] = answer._kept_message(same and not pack.private_current)
        if confirmed and not edit and (sentence := answer._kept_sentence(cache=cache, lines=result['lines'])):
            result['lines'] = [('', sentence)]
            if result.get('after_lines'):
                result['after_lines'] = result['lines']
        if not result['status'] and answer.value:
            result['status'] = self.env._('Draft for your administrator')
        if pack.name in ('claim_payment', 'claim_over_limit') and pack.later(company):
            result.update(readonly=True, saved=False, status=pack.later(company)['client'])
        if pack.name in ('trip_cost_types', 'claim_year_limits') and not pack._ready():
            result.update(readonly=True, saved=False, status=pack.later(company)['client'])
        return result

    def _pack_document_suggestions(self, question, person, *, written=None):
        pack = question._pack()
        suggestions = []
        if written is None:
            written = self._written(person)
        entries = written.filtered(lambda row: (row.target_id == question or
                row.guided_question_id == question) and row.evidence and not row.confirmed and not row.user_edited)
        if not entries:
            return suggestions
        items = self._inventory(person, lookup=True)
        for entry in entries:
            value = pack.read_answer(entry.proposal or entry.guided_proposal or {})
            if not value:
                continue
            complete = not pack.validate(value)
            added = pack.added_bands(entry.released_proposal or entry.proposal or {}, value)
            if complete:
                payload = pack.from_answer(value)
                lines = pack.lines(payload, self.company_id, added=added) if added else pack.lines(payload, self.company_id)
            else:
                lines = pack.client_partial_lines(value)
            suggestions.append(dict(id=entry.id, revision=entry.revision, lines=lines,
                                    warning=self._number_warning(entry),
                                    proof=self._proof(entry, items, self._document_types())))
        return suggestions

    @api.model
    def _change_pack_answer(self, key, revision, action, data, *, locked_scope=None):
        preparing = action == 'pack_read' and locked_scope is None
        if preparing:
            locked_scope = self._answer_for(key)[:3]
        plan, person, questions, question, answer = self._answer_for(key, changing=True, locked_scope=locked_scope)
        pack = question._pack()
        check_credentials(self.env, data)
        if not pack or not isinstance(data, dict):
            raise UserError(self.env._('Choose an answer and try again.'))
        if pack.name in ('claim_payment', 'claim_over_limit'):
            reason = pack.later(plan.company_id)
            if reason:
                raise UserError(reason['client'])
        if pack.name in ('trip_cost_types', 'claim_year_limits'):
            pack._require_service(plan.company_id)
        if revision != (answer.revision or 0):
            raise UserError(self.env._('Someone has changed this answer. Open it again to see their changes.'))
        if answer.state == 'skipped':
            raise UserError(self.env._('Put this question back before changing its answer.'))
        confirmed = plan._pack_confirmed(answer, pack)
        edit = plan._pack_pending_edit(answer) if confirmed else False
        if confirmed and action == 'pack_change' and not edit and not data.get('edit_id'):
            plan._pack_pending_edit(answer, current=False).unlink()
            # Start from the choices only. The original words still belong
            # to the confirmed answer until a replacement is confirmed.
            plan.env['pb.cs.answer.edit'].sudo().create({
                'answer_id': answer.id, 'user_id': self.env.uid, 'base_revision': answer.revision,
                'value': pack.read_answer(answer.value) if pack.name == 'trip_cost_types' else answer.value,
                'guided_input': answer.guided_input,
            })
            return answer
        if edit:
            if action == 'pack_change' and not data.get('edit_id'):
                return answer
            if data.get('edit_id') != edit.id or data.get('edit_revision') != edit.revision:
                raise UserError(self.env._('Someone has changed this answer. Open it again to see their changes.'))
            if action == 'pack_keep':
                edit.unlink()
                return answer
        elif data.get('edit_id'):
            raise UserError(self.env._('Someone has changed this answer. Open it again to see their changes.'))
        elif confirmed:
            if action in ('pack_keep', 'pack_confirm'):
                return answer
            raise UserError(self.env._('Choose Change my answer first.'))
        source = edit or answer
        guided = source.guided_input or {}
        value = pack.read_answer(guided.get('read_value') or source.value or {})
        if data.get('usual_seed'):
            choice = plan._usual_choice(question, answer, person)
            if not choice or choice['token'] != data['usual_seed'] or edit or confirmed:
                raise UserError(self.env._('Open the question again before changing this answer.'))
            value = pack.read_answer(choice['value'])
        words = data.get('words', '')
        previous_added = pack.added_bands(source.value or {}, value, guided.get('auto_bands'))
        source_words = guided.get('source_words', '')
        prior = value
        if pack.name == 'pay_month_dates' and action in ('pack_edit', 'pack_submit', 'pack_edit_many', 'pack_submit_many'):
            changes = data.get('changes')
            if isinstance(changes, dict) and 'rows' in changes:
                # The edit revision may already describe a different scheme.
                # Check the scheme that supplied the rendered table separately.
                selected = pack._selected(value, plan.company_id)
                source_id = data.get('rows_scheme_id')
                if ((source_id is None and len(pack._schemes(plan.company_id)) > 1)
                        or (source_id is not None and str(source_id) != str(selected))
                        or str(changes.get('scheme_id', selected)) != str(selected)):
                    raise UserError(self.env._('Check the dates for this pay scheme, then send again.'))
        if not isinstance(words, str) or len(words) > 12000 or '\x00' in words:
            raise UserError(self.env._('Enter up to 12,000 characters.'))
        if action == 'pack_read':
            if not words.strip():
                raise UserError(self.env._('Tell us in your own words first.'))
            steps = pack.client_steps(value)
            requested = data.get('step') or guided.get('steering')
            active = next((step for step in steps if step['id'] == requested), None)
            active = active or pack.client_next_step(value) or steps[0]
            from .reading import _LOCAL_ANSWERS
            understood = False
            if preparing:
                stamp = plan._payai_stamp(question)
            if pack.name not in _LOCAL_ANSWERS:
                value, understood = plan._read_pack_words(question, pack, value, words, focus=active['id'])
            if preparing and not understood:
                # A local fallback may have returned before the reservation.
                plan._lock_for_change()
                if stamp != plan._payai_stamp(question):
                    raise UserError(self.env._('The answer changed while PayAI was reading. Try again.'))
            source_words = words
            guided = {} if understood else {'steering': active['id'], 'words': words}
        elif action in ('pack_edit', 'pack_submit'):
            changes = data.get('changes')
            if not isinstance(changes, dict) or len(changes) != 1:
                raise UserError(self.env._('Choose one answer at a time.'))
            field = next(iter(changes))
            steps = pack.client_steps(value)
            if field not in {step['id'] for step in steps}:
                raise UserError(self.env._('Choose an answer and try again.'))
            value = pack.edit(value, changes)
            if action == 'pack_submit':
                pack.validate_client_step(changes, value)
                if answer and answer._pack_request_sent():
                    source_words = ''
                guided = {}
        elif action in ('pack_edit_many', 'pack_submit_many') and (
                edit or getattr(pack, 'own_rights', False) or pack.name in ('company_details', 'joiner_note', 'site_brand')):
            changes = data.get('changes')
            steps = pack.client_steps(value)
            if not isinstance(changes, dict) or any(key not in pack.fields for key in changes):
                raise UserError(self.env._('Choose an answer and try again.'))
            # A mode change can introduce the steps and optional limit
            # in the very same edit. Use the pack's field order for this route.
            fields_to_edit = (pack.fields if getattr(pack, 'own_rights', False) or pack.name in ('approval_route', 'payday', 'pay_closing_day', 'pay_month_dates')
                              else [step['id'] for step in steps])
            for field in fields_to_edit:
                if field not in changes:
                    continue
                # The last available limit may have disappeared since the draft.
                clear_limit = pack.name == 'approval_route' and field == 'limit' and changes[field] is False
                if clear_limit or field in {item['id'] for item in pack.client_steps(value)}:
                    value = pack.edit(value, {field: changes[field]})
            if action == 'pack_submit_many':
                from .time_packs import TimeAnswer
                if (pack.name in ('approval_holders', 'approval_cover') or
                        (isinstance(pack, TimeAnswer) and pack.fields == ('rows',))):
                    pack.clean(value)  # Preserve the submitted row and field on a refusal.
                errors = pack.validate(value)
                next_step = pack.client_next_step(value)
                if errors and (not next_step or next_step['id'] in changes or next_step.get('row') is not None):
                    if isinstance(pack, TimeAnswer) or pack.name in ('payday', 'pay_closing_day'):
                        pack.clean(value)  # Keep the field location on a rejected submission.
                    raise UserError(errors[0])
                guided = {}
            else:
                if not guided.get('steering'):
                    guided = {key: item for key, item in guided.items() if key not in ('draft_words', 'draft_at', 'step')}
        elif action == 'pack_suggestion':
            available = plan._pack_document_suggestions(question, person)
            suggestion = next((item for item in available if item['id'] == data.get('id')
                               and item['revision'] == data.get('revision')), None)
            if not suggestion:
                raise UserError(self.env._('Open the document again before deciding.'))
            entry = plan.env['pb.cs.line'].browse(suggestion['id'])
            value = pack.read_answer(entry.proposal or entry.guided_proposal or {})
            guided = {}
            previous_added = pack.added_bands(entry.released_proposal or entry.proposal or {}, value)
            source_words = entry.quote or ''
        elif action == 'pack_request':
            if not words.strip():
                raise UserError(self.env._('Tell us what should happen instead.'))
            source_words = words
            guided = {'sent': True} if edit else {}
        elif action == 'pack_words':
            requested = data.get('step')
            steps = pack.client_steps(value)
            active = next((step for step in steps if step['id'] == requested), None)
            active = active or pack.client_next_step(value) or steps[0]
            guided = {'draft_words': words, 'step': active['id']}
            if words:
                guided['draft_at'] = datetime.now(timezone.utc).replace(tzinfo=None).isoformat()
        elif action == 'pack_change':
            guided = {}
        elif action == 'pack_confirm':
            if guided.get('steering') or guided.get('draft_words'):
                raise UserError(self.env._('Choose an answer and try again.'))
            guided = {}
        else:
            raise UserError(self.env._('Choose an action for this question.'))
        if action in ('pack_edit', 'pack_submit', 'pack_edit_many', 'pack_submit_many'):
            # Completing a partial reading can retain its words. Replacing a
            # choice it described cannot, even after an intermediate autosave.
            if any(value.get(key) != item for key, item in prior.items()):
                source_words = ''
        added = pack.added_bands(value, pack.read_answer(value), previous_added)
        if added:
            guided = dict(guided, auto_bands=added)
        else:
            guided = {key: item for key, item in guided.items() if key != 'auto_bands'}
        if action != 'pack_confirm' and 'return_reason' in (source.guided_input or {}):
            guided = dict(guided, return_reason=source.guided_input['return_reason'])
        if action not in ('pack_words', 'pack_read') and 'read_value' in guided:
            guided = {key: item for key, item in guided.items() if key != 'read_value'}
        if action == 'pack_read' and understood:
            guided = dict(guided, read_value=pack.draft(value))
        elif action in ('pack_words', 'pack_read') and 'read_value' in (source.guided_input or {}):
            guided = dict(guided, read_value=source.guided_input['read_value'])
        guided = {k: v for k, v in guided.items() if k != 'source_words'}
        if source_words:
            guided['source_words'] = source_words
        words_changed = source_words != (answer.guided_input or {}).get('source_words', '')
        if edit and action != 'pack_confirm':
            changes = dict(guided_input=guided, revision=edit.revision + 1)
            if action != 'pack_read':
                changes['value'] = pack.draft(value)
            edit.write(changes)
            row = answer
        else:
            if edit and not words_changed and not plan.env['pb.cs.requirement'].search_count([
                    ('answer_id', '=', answer.id), ('revision', '=', revision), ('released_reviewed', '=', True)]):
                # Compare against the stored revision. Its records may now be archived.
                previous_value = pack.comparison_value(answer.value or {})
                # A matching cost may have acquired a different spelling in Settings.
                # An untouched submission still belongs to the original revision.
                if (pack.name == 'trip_cost_types' and value == previous_value) or answer._same_value(pack.clean(value)):
                    edit.unlink()
                    return answer
            if action == 'pack_read' or (action in ('pack_request', 'pack_words') and answer and answer.value):
                # Reading words creates a suggestion. Only a later edit or
                # confirmation can replace the answer and its original cells.
                changes = dict(state='open', answered_by=self.env.uid, revision=answer.revision + 1)
                row = answer
                if row:
                    row._write_revision(changes, draft=True)
                else:
                    row = plan.env['pb.cs.answer'].create(dict(changes, plan_id=plan.id, question_id=question.id))
            else:
                row = self._save_answer(key, revision, 'confirm' if action == 'pack_confirm' else 'save', value,
                                        locked_scope=locked_scope, words_changed=words_changed)
            row.write({'guided_input': guided})
            if action in ('pack_words', 'pack_edit', 'pack_submit', 'pack_edit_many', 'pack_submit_many'):
                plan._carry_card_typing(question, person, row, revision)
            if edit:
                edit.unlink()
            if action == 'pack_suggestion' and not pack.validate(value):
                entry.write({'accepted_id': row.id, 'accepted_revision': row.revision})
        if action == 'pack_request':
            library = plan.env['pb.cs.line']
            subject = 'guided-request-%s' % row.id
            requests = library.search([
                ('plan_id', '=', plan.id), ('subject', '=', subject), ('from_question_id', '=', question.id),
                ('source', '=', 'own'), ('kind', '=', 'todo'), ('dropped', '=', False)])
            matching = requests.filtered(lambda entry: entry.quote == words)[:1]
            if pack.name == 'approval_route':
                for previous in requests - matching:
                    previous.write({'dropped': True, 'revision': previous.revision + 1})
            if not matching:
                library.create(dict(plan_id=plan.id, area_id=question.area_id.id, author_id=self.env.uid,
                    statement=words, quote=words, source='own', kind='todo', subject=subject,
                    from_question_id=question.id, confirmed=True,
                    private_contact_id=person.id if person and person != plan.main_contact_id else False))
        return row

    @api.model
    def _pass_question(self, key, revision, recipient_id, name, email):
        check_credentials(self.env, name, email)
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
    def _attach_answer_file(self, key, revision, name, content):
        if not content or len(content) > 10 * 1024 * 1024:
            raise UserError(self.env._('Choose a file with some content, up to 10 MB.'))
        filename = str(name or '').replace('\\', '/').split('/')[-1].strip()
        check_credentials(self.env, filename)
        if not filename or any(ord(char) < 32 for char in filename):
            raise UserError(self.env._('Give the file a name and try again.'))
        plan, person, questions, question, answer = self._answer_for(key, changing=True)
        if not question or revision != (answer.revision or 0):
            raise UserError(self.env._('Open the question again before adding your file.'))
        if question.bank_key in ('CO-04', 'CO-05'):
            raise UserError(self.env._('Change the logo in Settings › Your company.'))
        if answer.state == 'skipped':
            raise UserError(self.env._('Put this question back before changing its answer.'))
        if not answer:
            answer = plan.env['pb.cs.answer'].create({'plan_id': plan.id, 'question_id': question.id})
        attachment = plan.env['ir.attachment'].create({'name': filename[:240], 'res_model': 'pb.cs.answer',
                                                        'res_id': answer.id, 'public': False,
                                                        'datas': base64.b64encode(content)})
        plan.env['pb.cs.answer.file'].create({'answer_id': answer.id, 'attachment_id': attachment.id,
                                              'name': attachment.name, 'added_by': self.env.uid,
                                              'added_revision': answer.revision + 1})
        pack = question._pack()
        if pack and plan._pack_confirmed(answer, pack):
            return answer
        earlier = answer.released_current and question.bank_key != 'WS-19'
        changes = {'state': 'talk' if pack or earlier else 'answered',
                   'revision': answer.revision + 1, 'answered_by': self.env.uid}
        answer._write_revision(changes)
        return answer


    def _worked_example(self, question, by_question):
        if question.editor not in ('shifts', 'late'):
            answer = by_question.get(question.id)
            text = answer._answer_text() if answer else ''
            title = self.env._('How it will run') if question.shape == 'path' else self.env._('What it means')
            return {'title': title, 'text': text or self.env._('Add your answer to see it here.')}
        from datetime import date, datetime, time, timedelta, timezone

        card = {'title': self.env._('A day under your rules'),
                'text': self.env._('Add a shift and a late-arrival rule to see the paid time.')}
        if 'pb.attendance.policy' not in self.env:
            card['text'] = self.env._('Attendance calculations are not available for this company.')
            return card
        from odoo.addons.pb_attendance_policy.engine import calculate

        editors = {row.question_id.editor: row for row in by_question.values()
                   if row.state not in ('skipped', 'passed') and row.question_id.editor}
        if not editors.get('shifts') or not editors.get('late'):
            return card
        late = editors['late']
        shifts = editors['shifts']
        late_value = late._guided_value()
        shift_value = shifts._guided_value()
        if not late_value or not shift_value:
            return card
        try:
            shift = shift_value['rows'][0]
            shift_pack = shifts.question_id._pack()
            if shift_pack and 'break' not in shift:
                shift = shift_pack.from_answer(shift_value)['rows'][0]
                length = shift['break_minutes']
            else:
                length = int(shift.get('break') or 0)
            start = datetime.combine(date(2000, 1, 3), time.fromisoformat(shift['start']), tzinfo=timezone.utc)
            end = datetime.combine(start.date(), time.fromisoformat(shift['end']), tzinfo=timezone.utc)
            if end <= start:
                end += timedelta(days=1)
            if length < 0 or length >= (end - start).total_seconds() / 60:
                return card
            middle = start + (end - start) / 2
            break_end = middle + timedelta(minutes=length / 2)
            break_start = break_end - timedelta(minutes=length)
            if 'rows' in late_value:
                # Incomplete, pre-upgrade drafts can contain gaps or overlaps.
                matching = [rule for rule in late_value['rows'] if rule.get('who') in ('all', 'worker')
                            and int(rule.get('from') or 0) <= 12
                            and (not rule.get('to') or 12 <= int(rule['to']))]
                if not matching:
                    card['text'] = self.env._('No rule covers 12 minutes late, so nothing happens.')
                    return card
                if len(matching) != 1:
                    card['text'] = self.env._('Two rules cover this arrival. Choose which one should apply.')
                    return card
                if matching[0]['outcome'] == 'bonus':
                    card['text'] = self.env._('The rule says the attendance bonus is lost. Your administrator will check it.')
                    return card
                outcome = matching[0]['outcome']
                hours = {'none': 0, 'minutes': 0, 'half_hour': .5, 'hour': 1, 'four_hours': 4}[outcome]
                bands = [{'category': 'worker', 'minimum': 0, 'maximum': None, 'confirmed': True,
                          'hours': hours, 'pay_late_minutes': outcome != 'minutes'}]
            else:
                pack = late.question_id._pack()
                value = pack.from_answer(late_value)
                bands = pack.calculation_bands(value, 'worker')
        except (UserError, ValueError, KeyError, TypeError, OverflowError, IndexError):
            return card
        result = calculate([start + timedelta(minutes=12), end], start, end, end,
                           [(break_start, break_end)] if length else [], bands, 'worker')
        if 'error' not in result and 'rows' in late_value:
            from .question_editor import LATE
            card['text'] = self.env._(
                'Linh clocks in at %(arrival)s, 12 minutes late, and leaves at %(end)s. '
                'The rule for this arrival is “%(rule)s”. Paid time: %(hours)s hours.',
                arrival=(start + timedelta(minutes=12)).strftime('%H:%M'), end=end.strftime('%H:%M'),
                rule=self.env._(dict(LATE)[matching[0]['outcome']]),
                hours=round(result['normal_hours'] + result['overtime_hours'], 2))
        elif 'error' not in result:
            card['text'] = self.env._(
                'Linh clocks in at %(arrival)s, 12 minutes late, and leaves at %(end)s. '
                '%(rule)s Paid time is %(hours)s hours.',
                arrival=(start + timedelta(minutes=12)).strftime('%H:%M'), end=end.strftime('%H:%M'),
                rule=pack.effect(result),
                hours=round(result['normal_hours'] + result['overtime_hours'], 2))
        return card
