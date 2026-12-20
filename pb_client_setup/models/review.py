"""The administrator reviews a snapshot of the answers that still belong to this plan."""
import hashlib
import json
import logging

from psycopg2 import OperationalError

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError

from .question_editor import APPROVERS, LATE
from .setting_adapters import adapter_for

_logger = logging.getLogger(__name__)


class Requirement(models.Model):
    _name = 'pb.cs.requirement'
    _description = 'Set-up requirement'
    _rec_name = 'answer_id'

    answer_id = fields.Many2one('pb.cs.answer', required=True, index=True, ondelete='cascade')
    revision = fields.Integer(required=True)
    decision = fields.Selection([('accepted', 'Accepted'), ('rejected', 'Rejected'), ('updated', 'Setting updated'),
                                 ('pending', 'Waiting for approval')])
    reviewed = fields.Json()
    records = fields.Json()
    fingerprint = fields.Char()
    request_ref = fields.Integer(index=True)
    problem = fields.Text()
    todo = fields.Selection([('new', 'Not started'), ('planned', 'Planned'), ('done', 'Done')], default='new')
    _one = models.Constraint('unique(answer_id, revision)', 'This answer has already been reviewed.')


class Review(models.Model):
    _inherit = 'pb.cs.plan'

    @api.model
    def _review_plan(self, changing=False):
        user = self.env.user
        if user.share or not user.has_group('base.group_user'):
            raise AccessError(self.env._('You cannot open this review.'))
        plan = self.sudo().with_context(active_test=True).search([('company_id', '=', self.env.company.id)], limit=1)
        if not user.has_group('base.group_system'):
            if not plan or plan.mode != 'analyst' or plan.analyst_id.id != user.id or changing:
                raise AccessError(self.env._('Only a platform administrator can update settings.'))
        if changing:
            if not plan or plan._is_live():
                raise UserError(self.env._('This company is already live. Make changes in Settings.'))
            plan._lock_for_change()
        return plan

    @api.model
    def _fingerprint(self, answer, payload):
        data = [answer.question_id.id, payload, answer.file_ids.attachment_id.mapped('checksum')]
        return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()

    @api.model
    def _edit_fields(self, q):
        def options(items):
            return [{'key': key, 'label': self.env._(label)} for key, label in items]

        if q.shape == 'path':
            return [{'key': 'kind', 'label': self.env._('Step'), 'options': options(APPROVERS)},
                    {'key': 'name', 'label': self.env._('Name'), 'kinds': ['person', 'role']},
                    {'key': 'amount', 'label': self.env._('Amount'), 'kinds': ['amount']},
                    {'key': 'currency', 'label': self.env._('Currency'), 'kinds': ['amount']}]
        if q.editor == 'late':
            return [{'key': 'from', 'label': self.env._('From')}, {'key': 'to', 'label': self.env._('To')},
                    {'key': 'outcome', 'label': self.env._('What happens'), 'options': options(LATE)},
                    {'key': 'who', 'label': self.env._('Who'), 'options': [
                        {'key': key, 'label': label} for key, label in q._audiences().items()]}]
        return q._columns() if q.answer_hint or q.editor == 'shifts' else []

    @api.model
    def _setting_names(self, questions):
        names = {}
        keys = questions.filtered('process_key').mapped('process_key')
        if keys and 'biz.approval.process' in self.env:
            processes = self.env['biz.approval.process'].sudo().search([('key', 'in', keys)])
            names = {item.key: item.name for item in processes}
        return {
            'WS-01': self.env._('Web address and sign-in'), 'WS-12': self.env._('Password reset message'),
            'WS-16': self.env._('What PayAI can do'), 'WS-19': self.env._('Staff roles'),
            'CO-01': self.env._('Registered name'), 'CO-02': self.env._('Registered address'),
            'CO-03': self.env._('Contact details'), 'CO-04': self.env._('Company logo'),
            'CO-05': self.env._('Branding'), 'WF-01': self.env._('Shifts'),
            'WF-02': self.env._('Working weeks'), 'WF-04': self.env._('Who works what'),
            'WF-05': self.env._('Holidays'), 'WF-07': self.env._('Late rules'),
            'WF-12': self.env._('Overtime limits'), 'WF-14': self.env._('Minimum overtime'),
            'AT-01': self.env._('Matching clock times'), 'AT-02': self.env._('Missing clock times'),
            'AT-04': self.env._('Holiday pay'), 'WF-08': self.env._('Late rules by person'), 'WF-15': self.env._('Overtime'),
            'WF-24': self.env._('Self-service'), 'WF-30': self.env._('Workforce menu'),
            'LV-01': self.env._('Leave by country'), 'LV-02': self.env._('Kinds of leave'),
            'PY-02': self.env._('Pay day'), 'AT-05': self.env._('Hours for pay'),
            'AR-03': self.env._('Who approves'), 'AR-04': self.env._('Cover for approvers'),
            **names,
        }

    @api.model
    def _manual_link(self, q):
        key = q.bank_key or ''
        action, label, context = 'pb_settings.action_pb_settings_hub', self.env._('Settings'), {}
        if key in ('WS-01', 'WS-02', 'WS-03', 'WS-04', 'WS-05', 'WS-06'):
            action, label = 'pb_tenants.action_pb_tenants', self.env._('Tenant Mission Control')
        elif key.startswith('LV-'):
            action, label = 'pb_leave_setup.action_pb_leave_set_up', self.env._('Workforce › Leave set-up')
            step = 'rules'
            if key in ('LV-03', 'LV-04'):
                step = 'kinds'
            elif key in ('LV-14', 'LV-15'):
                step = 'approve'
            elif key in ('LV-05', 'LV-06', 'LV-07', 'LV-08', 'LV-09', 'LV-13'):
                step = 'allowance'
            elif key == 'LV-18':
                step = 'holidays'
            context = {'pb_ls_step': step}
        elif key.startswith('AR-'):
            action, label = 'pb_approval_config.action_pb_approval_matrix', self.env._('Settings › Approvals')
        elif key.startswith('PY-') and key not in ('PY-02', 'PY-03'):
            action, label = 'pb_blueprint.action_pb_blueprint', self.env._('Payroll')
        elif key.startswith('PY-'):
            action, label = 'pb_blueprint.action_pb_blueprint', self.env._('Payroll › Pay calendar')
        elif key in ('WS-18', 'WS-20'):
            action, label = 'biz_access.action_pb_access_board', self.env._('Settings › Roles')
        elif key in ('WF-03', 'WF-06', 'WF-21', 'WF-22', 'WF-23', 'OP-14', 'OP-15'):
            action, label = 'pb_workforce_setup.action_setup_studio', self.env._('Workforce')
            context = {'pb_wfs_step': {'WF-03': 'weeks', 'WF-06': 'rules'}.get(key, 'clocks')}
        elif key.startswith('AT-') or key in ('WF-13', 'WF-14', 'WF-16', 'WF-17', 'WF-18', 'WF-19'):
            label, context = self.env._('Settings › Overtime rules'), {'pb_lens': 'work_overtime'}
        elif key.startswith('PE-'):
            action, label = 'pb_org_structure.action_pb_org_jobs', self.env._('People and jobs')
        elif key.startswith(('HI-', 'EX-', 'TA-', 'LE-')):
            label = q.area_id.name
            context = {'pb_lens': {'HI': 'hiring', 'EX': 'expenses', 'TA': 'reviews', 'LE': 'learning'}[key[:2]]}
        elif key in ('WS-08', 'WS-09'):
            context = {'pb_lens': 'zoho_sso'}
        elif key in ('WS-10', 'WS-11', 'NS-14'):
            context = {'pb_lens': 'email'}
        return {'action': action, 'label': label, 'context': context}

    @api.model
    def _review_lines(self, plan):
        if not plan:
            return [], []
        rows, skipped = self._form_lines(plan, plan._question_scope(plan.main_contact_id))
        known = plan._known_values()
        for row, answer, _, adapter in rows:
            if adapter and row['kind'] in ('draft', 'set'):
                row['before'] = known.get(answer.question_id.bank_key) or ''
        return rows, skipped

    @api.model
    def _form_lines(self, plan, questions):
        questions = questions.sorted('sequence')
        answers = plan.env['pb.cs.answer'].search([('plan_id', '=', plan.id),
            ('question_id', 'in', questions.ids), ('state', 'in', ['answered', 'talk', 'skipped'])])
        saved = {a.question_id.id: a for a in answers}
        decisions = plan.env['pb.cs.requirement'].search([('answer_id', 'in', answers.ids)])
        by_revision = {(r.answer_id.id, r.revision): r for r in decisions}
        latest = {r.answer_id.id: r for r in decisions.sorted('revision') if r.fingerprint}
        proposed = {entry.accepted_id.id: entry for entry in plan.env['pb.cs.line'].search([
            ('plan_id', '=', plan.id), ('accepted_id', 'in', answers.ids)]) if entry.accepted_revision == entry.accepted_id.revision}
        labels = self._setting_names(questions)
        actions = {}
        lines, skipped = [], []
        for q in questions:
            answer = saved.get(q.id)
            if not answer:
                continue
            if answer.state == 'skipped':
                skipped.append(q.name)
                continue
            requirement = by_revision.get((answer.id, answer.revision), plan.env['pb.cs.requirement'])
            adapter = adapter_for(self.env, q)
            payload = requirement.reviewed or answer.value or {}
            prior = latest.get(answer.id)
            if prior and requirement.decision != 'rejected' and prior.fingerprint == self._fingerprint(answer, payload):
                requirement = prior
            status = self._review_kind(answer, requirement, adapter, payload)
            if answer.id in proposed and status == 'set' and not requirement.decision:
                status = 'draft'
            sentence = adapter.preview(payload) if adapter else q._summary(payload)
            if answer.clarification and answer.clarification_revision == answer.revision:
                sentence = '\n'.join(filter(None, [sentence, answer.clarification]))
                if status == 'set' and not requirement.decision:
                    status = 'draft'
            if answer.file_ids:
                sentence = '\n'.join(filter(None, [sentence, ', '.join(answer.file_ids.mapped('name'))]))
            link = adapter.link() if adapter else self._manual_link(q)
            target = link.get('action')
            if target and target not in actions:
                actions[target] = bool(self.env.ref(target, raise_if_not_found=False))
            if not actions.get(target):
                link['action'] = False
            review = {'id': answer.id, 'revision': answer.revision, 'kind': status,
                      'name': q.name if status in ('todo', 'ask') else labels.get(q.process_key or q.bank_key) or q.name,
                      'area': q.area_id.name, 'text': sentence or q.name, 'link': link,
                      'source': self.env._('Set-up form, %(person)s', person=answer.answered_by.name or plan.company_id.name),
                      'question': q.id, 'detail': q._next_detail(payload).get('text', '') if status == 'draft' else '',
                      'issue': requirement.problem or '', 'todo': requirement.todo or 'new',
                      'suggestion': self._suggestion(q), 'fields': [], 'choices': []}
            if answer.sheet_revision and answer.sheet_revision == answer.revision:
                review['source'] = self.env._('Excel')
            if answer.id in proposed:
                review['source'] = plan._document_types().get(proposed[answer.id].source, self.env._('Own words'))
            if status == 'pending':
                review['request'] = requirement.request_ref
            if status == 'draft' or requirement.problem:
                review['fields'] = self._edit_fields(q)
                review['choices'] = q._choices() if q.shape == 'choice' else []
                review['single'] = q.bank_key in ('CO-01', 'CO-02', 'CO-03', 'CO-05', 'WS-19', 'PY-12', 'LE-12', 'LE-13')
                review['needs_date'] = adapter.needs_date
                review['value'] = payload
                review['amount_help'] = bool(q.process_key)
            lines.append((review, answer, requirement, adapter))
        return lines, skipped

    @api.model
    def _suggestion(self, question):
        if question.bank_key == 'EX-04':
            return self.env._('Ask the person checking claims to check the receipt amount by hand.')
        if question.bank_key == 'PE-01':
            return self.env._('Ask the people team to check and add missing departments before importing staff.')
        if question.bank_key == 'CO-06':
            return self.env._('Choose a language for each person and check translated documents separately.')
        if question.bank_key == 'WF-28':
            return self.env._('Ask the roster planner to check rest days before publishing each week.')
        return self.env._('Ask the team to check this by hand until it can be set up.')

    @api.model
    def _review_kind(self, answer, requirement, adapter, payload):
        q = answer.question_id
        if answer.state == 'talk':
            return 'ask'
        if requirement.decision in ('updated', 'rejected', 'pending'):
            return requirement.decision
        if q.bank_key in ('CO-06', 'WF-28', 'PE-01', 'EX-04'):
            return 'todo'
        if not adapter:
            return 'manual'
        if requirement.decision == 'accepted':
            return 'set'
        if adapter.review or payload.get('choice') == 'other' or adapter.validate(payload):
            return 'draft'
        return 'set'

    @api.model
    def _review_token(self, plan, lines):
        data = [(r['id'], r['revision'], r['kind'], r['todo'], req.id, r.get('before')) for r, _, req, _ in lines]
        return hashlib.sha256(json.dumps([self.env.company.id, plan.id, data]).encode()).hexdigest()

    @api.model
    def review_settings(self):
        plan = self._review_plan()
        lines, skipped = self._review_lines(plan)
        return {'journey': self._journey('configure'), 'company': self.env.company.name, 'live': self._is_live(),
                'admin': self.env.user.has_group('base.group_system'), 'skipped': skipped,
                'rows': [line[0] for line in lines], 'token': self._review_token(plan, lines)}

    @api.model
    def change_review(self, token, action, answer_id=False, value=None):
        # Only the real caller and the selected company reach a target. RPC context
        # must never provide approval-engine flags, defaults or a different company.
        self = self.with_context({'allowed_company_ids': [self.env.company.id], 'lang': self.env.lang,
                                  'tz': self.env.user.tz or 'UTC'})
        plan = self._review_plan(changing=True)
        lines, skipped = self._review_lines(plan)
        if token != self._review_token(plan, lines):
            raise UserError(self.env._('These answers have changed. Open the review again.'))
        if action == 'update':
            ready = {row['id'] for row, *_ in lines if row['kind'] == 'set'}
            if value is not None:
                if (not isinstance(value, list) or not value or any(type(i) is not int for i in value)
                        or not set(value) <= ready):
                    raise UserError(self.env._('Select settings that are ready to update.'))
                ready = set(value)
            # Breaks and rates amend the shift policy. The late bands are
            # required when confirming the very first policy.
            priority = {'WF-07': 1, 'WF-06': 2, 'WF-08': 3, 'WF-09': 3, 'WF-10': 3, 'WF-11': 3}
            for row, answer, requirement, adapter in sorted(
                    lines, key=lambda line: priority.get(line[1].question_id.bank_key, 0)):
                if row['kind'] == 'set' and row['id'] in ready:
                    self._apply_answer(answer, requirement, adapter)
            return self.review_settings()
        for row, answer, requirement, adapter in lines:
            if row['id'] != answer_id:
                continue
            if row['kind'] == 'todo' and action == 'todo' and value in ('new', 'planned', 'done'):
                changes = {'todo': value}
            elif (row['kind'] == 'draft' or row['issue']) and action == 'reject':
                changes = {'decision': 'rejected', 'problem': False}
            elif (row['kind'] == 'draft' or row['issue']) and action == 'accept':
                payload = answer.question_id._clean_answer(value) if value is not None else answer.value or {}
                if adapter.needs_date:
                    payload['start'] = (value or {}).get('start')
                if payload.get('choice') == 'other':
                    raise UserError(self.env._('Choose an available setting before accepting the draft.'))
                if answer.question_id.bank_key != 'CO-04':
                    issues = adapter.validate(payload)
                    if issues:
                        raise UserError(issues[0])
                changes = {'decision': 'accepted', 'reviewed': payload, 'problem': False}
            else:
                break
            self._save_review(answer, requirement, changes)
            return self.review_settings()
        raise UserError(self.env._('Choose a current row and try again.'))

    @api.model
    def _save_review(self, answer, requirement, changes):
        if not requirement:
            return answer.env['pb.cs.requirement'].create(dict(changes, answer_id=answer.id, revision=answer.revision))
        requirement.write(changes)
        return requirement

    @api.model
    def _apply_answer(self, answer, requirement, adapter):
        try:
            with self.env.cr.savepoint():
                payload = requirement.reviewed or answer.value or {}
                if answer.question_id.bank_key == 'CO-04':
                    if len(answer.file_ids) != 1:
                        raise UserError(self.env._('Choose one logo file.'))
                    payload = {'logo': answer.file_ids.attachment_id.datas}
                problems = adapter.validate(payload)
                if problems:
                    raise UserError(problems[0])
                fingerprint = self._fingerprint(answer, requirement.reviewed or answer.value or {})
                result = adapter.apply(payload)
                if result['state'] == 'pending':
                    self._save_review(answer, requirement, {
                        'decision': 'pending', 'request_ref': result['request_id'], 'fingerprint': fingerprint,
                        'records': result['records'], 'problem': False})
                    return
                saved = self._save_review(answer, requirement, {
                    'decision': 'updated', 'records': result['records'], 'fingerprint': fingerprint, 'problem': False})
                self._review_source(saved, adapter, payload)
            return
        except OperationalError:
            raise
        except AccessError:
            problem = self.env._('Ask someone who can change this setting to check it.')
        except UserError as error:
            problem = str(error)
            if 'odoo' in problem.lower() or '_' in problem or 'Traceback' in problem:
                problem = self.env._('Open this setting and check the details before trying again.')
        except (ValueError, TypeError, KeyError):
            problem = self.env._('Check the names, numbers and dates. Use year-month-day for dates.')
        except Exception:
            _logger.exception('Could not apply reviewed answer %s', answer.id)
            problem = self.env._('Open this setting and check the details before trying again.')
        self._save_review(answer, requirement, {'problem': problem})

    @api.model
    def _review_source(self, saved, adapter, payload):
        answer = saved.answer_id
        self.env['pb.settings.source'].sudo().create({
            'company_id': answer.plan_id.company_id.id, 'step_ref': adapter.ref, 'origin': 'form',
            'sentence': adapter.preview(payload) or answer.question_id.name,
            'author_id': answer.answered_by.id or self.env.uid,
            'answered_on': fields.Date.to_date(answer.write_date), 'requirement_id': saved.id,
            'reader_group_id': self.env.ref('base.group_system').id})


class SetupAccessRequest(models.Model):
    _inherit = 'pb.access.request'

    def _setup_requirement(self, request):
        if not request.id or self.approval_request_id != request:
            return self.env['pb.cs.requirement']
        return self.env['pb.cs.requirement'].sudo().search([
            ('request_ref', '=', request.id), ('decision', '=', 'pending'),
            ('answer_id.plan_id.company_id', '=', self.company_id.id)], limit=1)

    def _approval_apply(self, request):
        requirement = self._setup_requirement(request)
        if requirement:
            answer = requirement.answer_id
            plan = answer.plan_id
            plan._lock_for_change()
            if (plan._is_live() or not answer.active or answer.revision != requirement.revision
                    or answer.state != 'answered' or answer.question_id not in plan._question_scope(plan.main_contact_id)):
                raise UserError(self.env._('Set-up has changed or ended. Check the role in Settings.'))
        result = super()._approval_apply(request)
        if requirement and self.state == 'applied':
            requirement.write({'decision': 'updated'})
            plan._review_source(requirement, adapter_for(self.env, answer.question_id), requirement.reviewed)
        return result

    def _approval_reject(self, request, reason):
        result = super()._approval_reject(request, reason)
        self._setup_requirement(request).write({'decision': 'rejected', 'fingerprint': False})
        return result


class Launch(models.AbstractModel):
    _inherit = 'pb.settings'

    @api.model
    def go_live(self, page='main', visible=None):
        if page == 'main':
            self._require_system()
            # Launch applies to the database. Serialize with every company's
            # set-up transaction, so an older snapshot cannot apply afterwards.
            for plan in self.env['pb.cs.plan'].sudo().search([], order='id'):
                plan._lock_for_change()
                if plan.main_contact_id.user_id and not plan._is_live() and not plan.with_company(plan.company_id)._all_signed():
                    raise UserError(self.env._('Ask the main contact to sign each area before going live.'))
        return super().go_live(page, visible)
