"""Let the chosen, signed-in company manager use one confirmed answer."""
import json
import logging

from odoo import SUPERUSER_ID, api, fields, models, tools
from odoo.exceptions import AccessDenied, ConcurrencyError, UserError
from odoo.http import request
from odoo.service.model import MAX_TRIES_ON_CONCURRENCY_FAILURE, PG_CONCURRENCY_EXCEPTIONS_TO_RETRY

from ..apply_policy import confirmed, matches, needs_password, permitted, recent_failures
from .packs import Pack, SchemeHistory

_logger = logging.getLogger(__name__)


class ApplicationRefusal(UserError):
    """Only these messages can be returned from a settings operation."""


class ClientApply(models.Model):
    _inherit = 'pb.cs.plan'

    def _allows_application(self, question, pack):
        if (not self._client_apply_on() or not isinstance(pack, Pack)
                or getattr(question, 'process_key', None) in ('roles', 'support', 'tenant', 'hiring_cover')
                or not permitted(self.apply_mode, question.bank_key, pack)):
            return False
        return not pack.shared or not self.env['res.company'].sudo().with_context(active_test=False).search_count(
            [('id', '!=', self.company_id.id)], limit=1)

    def _application_confirmed(self, answer, pack):
        return (answer.state == 'answered' and not self._confirmation_block(answer, pack)
                and not answer._staff_pack_pending())

    def _application_ready(self, answer, requirement):
        return (not answer.fill_warning and not answer._start_created() and not answer.usual_route
                and not answer.released_current and not requirement.released_reviewed
                and requirement.decision not in ('rejected', 'updated', 'pending')
                and not requirement.taken_back and not self.env['pb.cs.answer.edit'].search_count([
                    ('answer_id', '=', answer.id), ('base_revision', '=', answer.revision)], limit=1))

    def _review_note(self, answer, person):
        if (not self._client_apply_on() or not person or not answer or answer.plan_id != self
                or person.plan_id != self or (answer.delegated_to and answer.delegated_to != person)
                or self.mode != 'client' or self._is_live() or answer.state != 'answered' or answer.usual_route):
            return ''
        pack = answer.question_id._pack()
        if not self._application_confirmed(answer, pack):
            return ''
        decision = answer._current_requirement()
        if decision.decision == 'updated' or (
                pack and pack.name == 'approval_route' and pack.no_change(answer._guided_value(decision))):
            return ''
        if (self.apply_user_id and self._allows_application(answer.question_id, pack)
                and self._application_ready(answer, decision)):
            return self.env._('Your administrator will check this')
        return self.env._('The Payobook team will check this')

    def _application_details(self, answer, requirement, pack):
        # Only the grantor's normal pack rights. Never serialize the general
        # review row, resolved people, record IDs, action links or raw errors.
        company = self.env.company
        if isinstance(pack, SchemeHistory):
            pack.bind_history(requirement)
        if pack.private_current or pack.review_access(company):
            return dict(help_needed=True), ()
        source = self._pack_input(answer, requirement, pack)
        payload = pack.review_payload(company, source, requirement.reviewed if pack.resolve_people else None)
        if ((pack.name == 'approval_route' and payload.get('mode') == 'none')
                or (pack.name == 'company_details' and answer.question_id.bank_key == 'CO-02'
                    and payload.get('country_id') != company.country_id.id)):
            return dict(help_needed=True), ()
        if pack.no_change(payload):
            return dict(team=True), ()
        if pack.blocked(company, payload) or pack.save_access(company, payload):
            return dict(help_needed=True), ()
        if pack.name == 'approval_route' and (pack.unresolved(payload) or pack._checks(company, payload)[2]):
            return dict(help_needed=True), ()
        info = pack.compare(company, payload)
        if info['blocked']:
            return dict(help_needed=True), ()
        if info['already']:
            return dict(already=True), ()
        before = info['before']
        display = source if pack.name in ('company_details', 'joiner_note') else payload
        approval = pack.name in ('approval_route', 'approval_holders', 'approval_cover')
        extra = pack.extra_lines if approval else pack.client_extra_lines
        lines = pack.client_lines(display, company) + extra(company, display)
        if pack.name in ('week_people', 'late_groups'):
            state = (before or {}).get('previous', {})
            count = sum(bool(item) if pack.name == 'week_people' else bool(item.get('group'))
                        for item in state.values())
            if count == 1:
                summary = self.env._('Current settings cover one person.')
            elif count:
                summary = self.env._('Current settings cover %(count)s people.', count=count)
            else:
                summary = self.env._('Not set yet')
            previous = [('', summary)]
        elif before is None:
            previous = [('', self.env._('Not set yet'))]
        elif pack.name in ('company_details', 'joiner_note'):
            previous = pack.lines(before, company)
        else:
            previous = pack.client_lines(before, company)
        if not lines:
            return dict(help_needed=True), ()
        cells = [dict(id=i, name=group['name'], cells=group['cells'])
                 for i, group in enumerate(pack.review_cells(company, before, payload))]
        warnings = pack.confirmation(payload, company)
        details = dict(before_lines=previous, after_lines=lines, change_cells=cells,
                       change_notes=pack.review_notes(payload, lines) if cells or approval else [],
                       confirmations=[dict(code=str(i), message=w['message']) for i, w in enumerate(warnings)])
        if pack.name in ('company_details', 'joiner_note') and before is not None:
            # Compare the resolved settings, not the words shown for keep and remove.
            keys = [key for key in pack.fields if key in display]
            details['unchanged'] = [i for i, key in enumerate(keys) if key in pack.optional
                                    and (payload.get(key) or '') == (before.get(key) or '')]
        if approval and details['change_notes']:
            details['comparison_after_lines'] = lines[:-len(details['change_notes'])]
        # Bind the underlying codes and values, including those we cannot show.
        data = [company.id, self.id, self.apply_user_id.id, self.apply_mode, self.env.uid,
                self.apply_guard['grant'], answer.id, answer.revision, answer.question_id.id, pack.name,
                requirement.id, self._fingerprint(answer, source), before, payload, pack.hidden(company, payload),
                info.get('revision_key'), warnings, details]
        details['token'] = tools.hmac(self.env(su=True), 'client-setup-apply',
                                      json.dumps(data, sort_keys=True, default=str))
        return details, tuple(w['code'] for w in warnings)

    def _signed_in_manager(self):
        return (request and request.session.uid == request.env.uid == self.env.uid == self.apply_user_id.id
                and self.env.company == self.company_id and self.mode == 'client' and not self._is_live()
                and self._client_apply_on() and not self._ineligible(self.apply_user_id)
                and not self.env['pb.cs.contact'].search_count([('user_id', '=', self.env.uid)], limit=1))

    def _needs_password(self):
        last = request.session.get('cs_last_press') or {}
        return needs_password(last, self.apply_guard['grant'], fields.Datetime.now())

    def _password_check(self, password):
        if not self._needs_password() and not password:
            return
        if not password:
            return dict(password=True, error=self.env._('Enter your password to continue.'))
        user = self.apply_user_id.with_user(self.env.uid)
        try:
            if not isinstance(password, str) or len(password) > 1024:
                raise AccessDenied()
            info = user._check_credentials(dict(type='password', login=user.login, password=password),
                                           {'interactive': True})
            if info.get('auth_method') != 'password' or info.get('uid') != user.id:
                raise AccessDenied()
        except AccessDenied:
            failures = recent_failures(self.apply_guard.get('failures', []), fields.Datetime.now())
            if len(failures) >= 5:
                self._revoke_application('attempts')
                return dict(stopped=True, error=self._end_reason('attempts'))
            self._record_failures(failures)
            return dict(password=True, error=(self.env._('One more incorrect password will turn off your permission.')
                                              if len(failures) == 4 else self.env._('Check your password and try again.')))

    def _application_operation(self, answer, *, press=None):
        """The only switch to the granting account, for preview or a locked press."""
        help_needed = self.env._('The Payobook team needs to help with this one.')
        changed = self.env._('This changed while you were reading. Read it again.')
        if not self._signed_in_manager() or answer.plan_id != self:
            raise ApplicationRefusal(help_needed)
        owner = self.apply_mode_user_id
        if not self._giver_eligible():
            raise ApplicationRefusal(help_needed)
        admin = self.with_context({}, allowed_company_ids=self.company_id.ids, lang=self.env.lang).with_user(owner.id)
        if (admin.env.su or not admin.env.user.has_group('base.group_system')
                or admin._review_plan() != self):
            raise ApplicationRefusal(help_needed)
        pack = answer.question_id.with_env(admin.env)._pack()
        decision = answer._current_requirement()
        if (not self._allows_application(answer.question_id, pack)
                or not self._application_confirmed(answer, pack) or not self._application_ready(answer, decision)):
            if press is not None:
                raise ApplicationRefusal(changed)
            return dict(team=True)
        with self._setting_savepoint(pack):
            details, codes = admin._application_details(answer, decision, pack)
            if press is None:
                return details
            token, ticks = press
            if details.get('help_needed'):
                raise ApplicationRefusal(help_needed)
            if 'token' not in details or not matches(token, details['token']):
                raise ApplicationRefusal(changed)
            offered = [item['code'] for item in details['confirmations']]
            if not confirmed(ticks, offered):
                raise ApplicationRefusal(self.env._('Read the changes and tick each box shown.'))
            pack.confirmations = codes
            saved = admin._apply_answer(answer, decision, pack, pressed_by=self.env.uid)
            if not saved or saved.decision != 'updated' or saved.applied_by != self.apply_user_id:
                raise ApplicationRefusal(help_needed)
            return dict(saved=True)

    def _check_application(self):
        self._lock_for_change()
        user = self.apply_user_id
        check = self._sign_in_check(user) if user else False
        eligibility = self._ineligible(user)
        if eligibility == 'own-password':
            reason = eligibility
        elif not check or not matches((self.apply_guard or {}).get('check'), check):
            reason = 'sign-in'
        elif not self._giver_eligible():
            reason = 'giver'
        elif self._is_live():
            reason = 'live'
        elif self.mode != 'client':
            reason = 'mode'
        else:
            reason = eligibility
            if not reason and self.env['pb.cs.contact'].search_count([('user_id', '=', user.id)], limit=1):
                reason = 'role'
        if reason:
            self._revoke_application(reason)
            return dict(stopped=True, error=self._end_reason(reason))

    def _run_application(self, operation=None):
        """Keep a permission ending even when the requested action cannot go ahead."""
        message = self.env._('The Payobook team needs to help with this one.')
        if (not self or not self.apply_user_id or not self._client_apply_on()
                or (operation is not None and self.apply_user_id.id != self.env.uid)):
            return dict(error=message)
        try:
            with self.env.cr.savepoint():
                refusal = self._check_application()
                if operation is None:
                    # Other reviewers keep their usual view, even if a grant just ended.
                    return {}
                if refusal:
                    return refusal
                if not self._signed_in_manager():
                    return dict(error=message)
                return operation()
        except ApplicationRefusal as error:
            return dict(error=str(error))
        except (ConcurrencyError, *PG_CONCURRENCY_EXCEPTIONS_TO_RETRY):
            if request:
                request._cs_retries = getattr(request, '_cs_retries', 0) + 1
                if request._cs_retries < MAX_TRIES_ON_CONCURRENCY_FAILURE:
                    raise
            return dict(error=self.env._('This changed while you were reading. Read it again.'))
        except Exception as error:
            _logger.warning('Client setting change failed (%s)', type(error).__name__)
            return dict(error=message)

    @api.model
    def use_answer(self, answer_id, revision, ticks, token, password=None):
        message = self.env._('The Payobook team needs to help with this one.')
        if self.env.su or not self._client_apply_on():
            return dict(error=message)
        try:
            service = self.with_context({'allowed_company_ids': [self.env.company.id], 'lang': self.env.lang})
            plan = service._review_plan(checking=True)
        except UserError:
            return dict(error=message)

        def press():
            error = plan._password_check(password)
            if error:
                return error
            if type(answer_id) is not int or not 0 < answer_id <= 2147483647:
                return dict(error=message)
            answer = plan.env['pb.cs.answer'].search([('plan_id', '=', plan.id), ('id', '=', answer_id)], limit=1)
            if (not answer or type(revision) is not int or answer.revision != revision
                    or answer.question_id not in plan._question_scope(plan.main_contact_id)):
                return dict(error=self.env._('This changed while you were reading. Read it again.'))
            return plan._application_operation(answer, press=(token, ticks))

        result = plan._run_application(press)
        if result.get('saved'):
            request.session['cs_last_press'] = dict(grant=plan.apply_guard['grant'],
                                                    at=fields.Datetime.to_string(fields.Datetime.now()))
        return result

    def _manager_review(self, service, lines, check_id):
        rows = []
        scope = self._question_scope(self.main_contact_id)
        in_use = set()
        for source, answer, _decision, adapter in lines:
            if not answer or answer.question_id not in scope or source['kind'] == 'unavailable':
                continue
            q = answer.question_id
            row = dict(id=answer.id, revision=answer.revision, question_name=q.name, kind=source['kind'])
            if source['kind'] == 'updated':
                in_use.add(q.id)
            elif source.get('waiting_confirmation'):
                row.update(waiting_confirmation=True, blocked=source['blocked'])
            elif source['kind'] == 'draft' and self._allows_application(q, adapter):
                row.update(pack=adapter.name, can_send_back=True)
                if check_id == answer.id:
                    try:
                        with self.env.cr.savepoint():
                            row.update(self._application_operation(answer))
                    except (ConcurrencyError, *PG_CONCURRENCY_EXCEPTIONS_TO_RETRY):
                        raise
                    except Exception:
                        row.update(help_needed=True)
            elif source['kind'] != 'ask':
                row['team'] = True
            rows.append(row)
        return dict(manager=True, admin=False, live=False, rows=rows, password=self._needs_password(),
                    # Count by topic, as the plan page does. Some questions wait for a setting
                    # this reader may not see, so their own view would count fewer.
                    total=sum(topic['count'] for topic in
                              self.with_user(SUPERUSER_ID)._topics(self.main_contact_id)),
                    in_use=sum(self._question_counts(questions)[0] for questions in
                               scope.filtered(lambda q: q.id in in_use).grouped('area_id').values()),
                    company=self.company_id.name,
                    journey=service._journey('configure'), token=service._review_token(self, lines))
