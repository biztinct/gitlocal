"""One confirmed answer, in the main contact's own company."""
import hmac
import json
import logging

from psycopg2 import OperationalError

from odoo import api, models, tools
from odoo.exceptions import AccessError, ConcurrencyError, UserError
from odoo.tools import format_date

from .packs import Pack, SchemeHistory, _text


_logger = logging.getLogger(__name__)


class ApplicationRefusal(UserError):
    """A message that is safe to return to the contact."""


def _allows_application(self, question, pack):
    if (not isinstance(pack, Pack) or question.bank_key in ('WS-19', 'CO-05')
            or pack.private_current or pack.name == 'site_brand'):
        return False
    sensitivity = type(pack).__dict__.get('sensitivity', 'team')
    if not (self.apply_mode == 'everyday' and sensitivity == 'everyday'
            or self.apply_mode == 'all' and sensitivity in ('everyday', 'pay', 'approvals', 'access')):
        return False
    return not pack.shared or not self.env['res.company'].sudo().with_context(active_test=True).search_count(
        [('id', '!=', self.company_id.id)], limit=1)


class ClientApply(models.Model):
    _inherit = 'pb.cs.plan'

    def _allows_application(self, question, pack):
        return self._client_apply_on() and _allows_application(self, question, pack)

    def _application_confirmed(self, answer, pack):
        return (answer.state == 'answered' and not self._confirmation_block(answer, pack)
                and not answer._staff_pack_pending())

    def _application_ready(self, answer, requirement):
        return (not answer.fill_warning and not answer._start_created() and not answer.usual_route
                and not answer.released_current and not requirement.released_reviewed
                and requirement.decision not in ('rejected', 'updated', 'pending')
                and not requirement.taken_back and not self._pack_pending_edit(answer))

    def _application_details(self, answer, requirement, pack):
        # This method and the pack always run as the administrator. Leave
        # administrator-only names and links out of client summaries.
        company = self.env.company
        if isinstance(pack, SchemeHistory):
            pack.bind_history(requirement)
        if pack.private_current:
            return dict(team=True)
        if pack.review_access(company):
            return dict(help_needed=True)
        source = self._pack_input(answer, requirement, pack)
        payload = pack.review_payload(company, source, requirement.reviewed if pack.resolve_people else None)
        # These are restrictions on the actual change, independent of the
        # administrator's own rights. Check before generating any warnings.
        if ((pack.name == 'approval_route' and payload.get('mode') == 'none')
                or (pack.name == 'company_details' and answer.question_id.bank_key == 'CO-02'
                    and payload.get('country_id') != company.country_id.id)
                or (pack.name == 'people_scope' and pack._outside_plan_company(company, payload))):
            return dict(help_needed=True)
        if pack.no_change(payload):
            return dict(team=True)
        reason = pack.blocked(company, payload)
        if reason:
            return dict(blocked=reason) if pack.client_safe_reason(reason) else dict(help_needed=True)
        if pack.save_access(company, payload):
            return dict(help_needed=True)
        if pack.name == 'approval_route' and (pack.unresolved(payload) or pack._checks(company, payload)[2]):
            return dict(help_needed=True)
        info = pack.compare(company, payload)
        if info['blocked']:
            reason = info['blocked']
            return dict(blocked=reason) if pack.client_safe_reason(reason) else dict(help_needed=True)
        if info['already']:
            return dict(already=True)
        # Administrator comparison lines can contain resolved employees and
        # their earlier assignments. Only the client renderers supply text.
        before = info['before']
        details = dict(ticks=pack.confirmation(payload, company))
        if before is not None and pack.name not in ('week_people', 'late_groups'):
            details['before'] = _text(pack.client_lines(before, company))
        display = source if pack.name in ('company_details', 'joiner_note') else payload
        details['after'] = _text(pack.client_lines(display, company) + pack.client_extra_lines(company, display))
        # Bind hidden values too, without exposing a guessable digest of them.
        data = [company.id, self.id, self.apply_contact_id.id, self.apply_mode, self.env.uid,
                self.apply_mode_date, self.apply_account_id.id, self.apply_identity, self.apply_password_mark,
                answer.id, answer.revision, answer.question_id.id,
                before, payload, info.get('revision_key'), details]
        details['token'] = tools.hmac(self.env(su=True), 'client-setup-apply',
                                      json.dumps(data, sort_keys=True, default=str))
        return details

    def _application_preview(self, answer):
        admin = self._application_admin()
        if not admin:
            return dict(help_needed=True)
        row = answer.with_env(admin.env)
        pack = row.question_id._pack()
        # A preview has its own reads under the administrator's normal rights.
        # Never reuse the contact's reads or carry these into the actual press.
        pack._usual_cache = {}
        return admin._application_details(row, row._current_requirement(), pack)

    def _route_application_cards(self, paths, answers, person):
        if not self._client_apply_on() or not person or person != self.main_contact_id or self.mode != 'client' or self._is_live():
            return []
        rows = [answers[q.id] for q in paths if answers.get(q.id)]
        rows = [a for a in rows if not a.usual_route and (not a.delegated_to or a.delegated_to == person)
                and (a.value or {}).get('mode') != 'keep']
        if not rows:
            return []
        history = self.env['pb.cs.requirement'].sudo().search([
            ('answer_id', 'in', [a.id for a in rows])]).grouped('answer_id')
        cards = []
        password_error = self.sudo()._password_refusal()
        for answer in rows:
            q = answer.question_id
            decisions = history.get(answer, self.env['pb.cs.requirement'].sudo())
            card = self._application_card(answer, person, decisions=decisions, password_error=password_error)
            if card:
                cards.append(dict(card, question=q.name))
        return cards

    def _application_card(self, answer, person, *, decisions=None, password_error=None):
        if not self._client_apply_on() or not person or not answer or answer.plan_id != self or person.plan_id != self or self._is_live():
            return {}
        self = self.sudo().with_context({}, lang=self.env.lang, allowed_company_ids=self.company_id.ids)
        answer = answer.with_env(self.env)
        requirement = (answer._current_requirement() if decisions is None else
                       decisions.with_env(self.env).filtered(lambda d: d.revision == answer.revision)[:1])
        card = dict(id=answer.id, revision=answer.revision)
        question = answer.question_id
        pack = question._pack()
        if person != self.main_contact_id or self.mode != 'client' or (pack and pack.private_current):
            return {}
        if password_error is None:
            password_error = self._password_refusal()
        if password_error:
            return dict(card, status=password_error)
        if requirement.taken_back:
            if not requirement.client_undo:
                return {}
            note = (self.env._('This change was undone.') if requirement.taken_back == 'This change was undone.'
                    else requirement.taken_back)
            return dict(card, undone=note)
        if requirement.decision == 'updated':
            if requirement.applied_by_client and requirement.applied_by:
                return dict(card, status=self.env._('On your site · %(date)s · %(name)s',
                    date=format_date(self.env, requirement.applied_at), name=requirement.applied_by.name))
            if pack and pack.recorded_match(requirement) and self.apply_contact_id == person:
                same = question._optional_read(lambda: pack.client_match(self.company_id, requirement)[1])
                if same:
                    return dict(card, already=True)
            return {}
        if decisions is None:
            card['changed'] = bool(self.env['pb.cs.requirement'].search_count([
                ('answer_id', '=', answer.id), ('revision', '<', answer.revision),
                ('decision', '=', 'updated'), ('applied_by_client', '=', True)], limit=1))
        else:
            card['changed'] = any(d.revision < answer.revision and d.decision == 'updated'
                                  and d.applied_by_client for d in decisions)
        if answer.state != 'answered':
            return card if card['changed'] else {}
        if (self.apply_contact_id != person or not self._allows_application(question, pack)
                or not self._application_confirmed(answer, pack) or not self._application_ready(answer, requirement)):
            return dict(card, team=True)
        details = question._optional_read(lambda: self._application_preview(answer))
        return dict(card, **(details or dict(help_needed=True)))

    @api.model
    def _client_apply(self, answer_id, revision, ticks, token=None, *, password=None):
        if not self._client_apply_on():
            raise AccessError(self.env._('This is not available on this site yet.'))
        # Resolve the session before elevation. Discard all request defaults,
        # company overrides and flags. The contact owns checks 1 through 6.
        try:
            plan, person = self.with_context({}, allowed_company_ids=[], lang=self.env.lang)._answer_actor()
        except AccessError:
            person = False
        if not person or person != plan.main_contact_id:
            raise AccessError(self.env._('Only the main contact can apply answers.'))
        plan = plan.sudo().with_context(allowed_company_ids=plan.company_id.ids)
        plan._lock_for_change()
        if not plan._client_apply_site_ok()[0]:
            raise UserError(self.env._('Your answers are saved. The team will check them and apply them.'))
        try:
            plan._verify_apply_password(person, password)
        except (UserError, ConcurrencyError, OperationalError):
            raise
        except Exception:
            _logger.warning('Client password check failed. No setting was applied.')
            raise AccessError(self.env._('The Payobook team needs to help with this one.')) from None
        answers = plan.env['pb.cs.answer']
        answer = answers
        if type(answer_id) is int and 0 < answer_id <= 2147483647:
            answer = answers.search([('plan_id', '=', plan.id), ('id', '=', answer_id)], limit=1)
        if not answer or answer.question_id not in plan._plan_questions():
            raise UserError(self.env._('Choose an answer on your plan.'))
        if plan.mode != 'client':
            raise UserError(self.env._('Your analyst is filling in this plan.'))
        pack = answer.question_id._pack()
        if plan.apply_reset_reason in ('password', 'attempts', 'daily'):
            raise UserError(plan._password_refusal(locked=True))
        if plan.apply_contact_id != person or not plan._allows_application(answer.question_id, pack):
            raise UserError(self.env._('The Payobook team will check this and turn it on.'))
        if not plan._identity_matches():
            plan._pause_application()
            raise UserError(self.env._('The Payobook team needs to help with this one.'))
        password_error = plan._password_refusal(locked=True)
        if password_error:
            raise UserError(password_error)
        if not plan._application_confirmed(answer, pack):
            raise UserError(self.env._('Check and confirm this answer before applying it.'))
        if type(revision) is not int or revision != answer.revision:
            raise UserError(self.env._('This answer changed. Read it again.'))
        requirement = answer._current_requirement()
        if not plan._application_ready(answer, requirement):
            raise UserError(self.env._('Check and confirm this answer before applying it.'))
        try:
            with plan._setting_savepoint(pack):
                admin = plan._application_admin()
                message = self.env._('The Payobook team needs to help with this one.')
                if not admin:
                    raise ApplicationRefusal(message)
                # Same split as change_review. Only scoped answer/decision
                # bookkeeping uses the review plan. The service, pack and all
                # settings checks use the administrator's ordinary environment.
                scoped = admin._review_plan()
                if scoped != plan:
                    raise ApplicationRefusal(message)
                row = answer.with_env(scoped.env)
                decision = requirement.with_env(scoped.env)
                pack = answer.question_id.with_env(admin.env)._pack()
                details = admin._application_details(row, decision, pack)
                if details.get('already'):
                    raise ApplicationRefusal(self.env._('This changed while you were reading. Read it again.'))
                if 'ticks' not in details:
                    if details.get('blocked'):
                        message += ' ' + details['blocked']
                    raise ApplicationRefusal(message)
                if (not isinstance(token, str) or not token.isascii()
                        or not hmac.compare_digest(token, details['token'])):
                    raise ApplicationRefusal(self.env._('This changed while you were reading. Read it again.'))
                offered = [item['code'] for item in details['ticks']]
                if (not isinstance(ticks, list) or not all(isinstance(code, str) for code in ticks)
                        or sorted(ticks) != sorted(offered)):
                    raise ApplicationRefusal(self.env._('Read the changes and tick each box shown.'))
                pack.confirmations = tuple(offered)
                saved = admin._apply_answer(row, decision, pack, pressed_by=self.env.uid)
                if not saved or saved.decision != 'updated':
                    raise ApplicationRefusal(message)
        except (OperationalError, ConcurrencyError, ApplicationRefusal):
            raise
        except Exception as error:
            # Constraint and verification failures can include private values.
            # The savepoint has already rolled back any partial changes.
            _logger.warning('Client apply failed for answer %s (%s)', answer.id, type(error).__name__)
            raise UserError(self.env._('The Payobook team needs to help with this one.')) from None
        return answer
