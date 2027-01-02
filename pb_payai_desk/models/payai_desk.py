# -*- coding: utf-8 -*-
"""`payai.desk` — everything the screen can ask the Desk.

THE SECURITY SHAPE
  * every rpc starts with `_caller()`: a signed-in back-office user, in their
    own environment, or nothing (S8);
  * a record is opened by `registry.open_subject` only, again on EVERY call: a
    case is a memory of a question, never a key to the record;
  * what a person may read comes from `answer.shown` and nowhere else. The full
    reason and the fix go to `support_json`, which no rpc returns to anybody
    (D7, D8, D9). `_support_note` hands it to the Helpdesk, on the server;
  * the RECORD'S company decides on/off, models, limit, count and AI, never the
    companies ticked in the top bar (`_in`);
  * `sudo()` is bookkeeping (S7): the caller's own case row — and, since
    PAYAIPRIVACY, the one read in `rpc_case` of a case that is NOT the
    caller's, for an administrator only. The administrator holds no access
    line on the table any more; what of the case they may see is decided by
    the checks that follow that read, as before.
"""
import json
import logging

from odoo import api, fields, models
from odoo.exceptions import AccessError

from ..desk import answer as A
from ..desk import registry as R

_logger = logging.getLogger(__name__)

PAYAI_ROLE = 'pb_payroll_ai_insights.group_payai_user'
STEP_KINDS = ('solved', 'unsolved', 'ticket')
MAX_ROWS = 50


class PayaiDesk(models.AbstractModel):
    _name = 'payai.desk'
    _description = 'PayAI Desk'

    # ================================================================ the gate
    @api.model
    def _caller(self):
        """S8 + S3. Portal and public logins, and any call that carries more
        than the caller's own rights, stop here."""
        if self.env.su or not self.env.user._is_internal():
            raise AccessError(self.env._("PayAI Desk is for office staff only."))
        return self.env.uid

    @api.model
    def _reader(self):
        """The caller's own environment, over ALL the companies they work in.
        The approvals screen does the same: which companies are ticked in the top
        bar must not change why a request is waiting. Same user, same rights."""
        user = self.env.user
        first = self.env.company
        ids = first.ids + [i for i in user.company_ids.ids if i != first.id]
        return self.with_context(allowed_company_ids=ids).env

    @api.model
    def _in(self, company_id):
        """The Desk inside the company of a record (none on it: the caller's main
        company), or None when the caller does not work there. Everything about
        settings, AI and counting reads `env.company`, so it follows from here."""
        user = self.env.user
        company_id = company_id or user.company_id.id
        return self.with_company(company_id) if company_id in user.company_ids.ids else None

    @api.model
    def _open(self, model, res_id):
        """(state, ctx, what to say when it is not 'ok')."""
        uid = self._caller()
        state, ctx = R.open_subject(self._reader(), uid, model, res_id)
        return state, ctx, '' if state == 'ok' else self._refusal(state, ctx)

    @api.model
    def _refusal(self, state, ctx=None):
        _ = self.env._
        if state == 'no_access' and ctx and ctx.ref.get('approval_only'):
            return _("I can only explain approvals you can see on the Approvals screen.")
        return {
            'no_access': _("You cannot open this record, so PayAI cannot explain it."),
            'gone': _("This record is no longer there."),
        }.get(state, _("PayAI cannot explain this kind of record yet."))

    # ================================================================ settings
    @api.model
    def _settings(self):
        return self.env['payroll.ai.config']._desk_settings()

    @api.model
    def _provider(self, settings):
        """The AI connection for this person (`_desk_connection`), or None. PayAI
        is a role: a person without it still gets the checks, just no AI matching."""
        if not settings['enabled'] or not self.env.user.has_group(PAYAI_ROLE):
            return None
        try:
            config = self.env['payroll.ai.config']._desk_connection()
            provider = config.get_provider() if config else None
            if provider and provider.is_available() and hasattr(provider, 'generate_json'):
                return provider
        except Exception:                               # noqa: BLE001
            _logger.info('PayAI Desk: no AI connection', exc_info=True)
        return None

    @api.model
    def _meter(self, settings):
        return {'used': self.env['payai.desk.usage']._used(), 'limit': settings['limit']}

    # ==================================================================== rpcs
    @api.model
    def rpc_status(self):
        self._caller()
        settings = self._settings()
        return dict(self._meter(settings), enabled=settings['enabled'],
                    ai=bool(self._provider(settings)),
                    subjects=R.subject_models(self.env) if settings['enabled'] else [])

    @api.model
    def rpc_spot(self, res_model, ids):
        uid, switched = self._caller(), {}

        def enabled(company_id):
            if company_id not in switched:
                desk = self._in(company_id)
                switched[company_id] = bool(desk is not None and desk._settings()['enabled'])
            return switched[company_id]
        return R.run_spot(self._reader(), uid, res_model, ids, enabled)

    @api.model
    def rpc_look(self, res_model, res_id):
        self._caller()
        # Opened first: only the record says which company's settings count.
        state, ctx, refusal = self._open(res_model, res_id)
        if state != 'ok':
            return {'ok': False, 'state': state, 'text': refusal}
        desk = self._in(ctx.company_id())
        if desk is None:
            return {'ok': False, 'state': 'no_access', 'text': self._refusal('no_access')}
        settings = desk._settings()
        if not settings['enabled']:
            return {'ok': False, 'state': 'unknown',
                    'text': self.env._("PayAI Desk is switched off.")}
        card = R.subject_card(ctx)
        ticket = self.env['payai.desk.case']._ticket_of(res_model, int(res_id))
        # sudo: the caller's own case row (S7).
        case = self.env['payai.desk.case'].sudo().create({
            'user_id': self.env.uid,
            'company_id': desk.env.company.id,
            'res_model': res_model, 'res_id': int(res_id),
            'subject_title': card['title'][:200],
        })
        findings = R.run_checks(ctx)
        ready = A.questions(findings)[:R.question_limit(ctx)]
        # `more`: for the card that found no match, so every answer can be reached.
        return dict(desk._meter(settings), ok=True, case_id=case.id,
                    subject=dict(card, model=res_model, id=int(res_id)),
                    questions=ready, more=A.rest(findings, ready),
                    ticket_ref=ticket)

    @api.model
    def rpc_ask(self, case_id, question):
        """One of: `answer` (headline + facts), `setup` (one soft sentence, D7),
        `other` (not about this record: the screen hands it to normal PayAI),
        `unsure`, `no_access`, `gone`."""
        self._caller()
        case = self.env['payai.desk.case']._own(case_id)
        if not case:
            return self._reply(self._settings(), 0, 'gone', self._refusal('gone'))
        desk = self._in(case.company_id.id)
        if desk is None:                                # they left that company
            return self._reply(self._settings(), case.id, 'no_access',
                               self._refusal('no_access'))
        return desk._ask(case, question)

    @api.model
    def _ask(self, case, question):
        """`rpc_ask`, inside the company of the case."""
        # Before anything is counted: a collision on this case now happens here,
        # so the server's re-run of the rpc never pays for the AI a second time.
        case._lock()
        settings = self._settings()
        if not settings['enabled']:
            return self._reply(settings, case.id, 'other',
                               self.env._("PayAI Desk is switched off."))
        state, ctx, refusal = self._open(case.res_model, case.res_id)
        if state != 'ok':
            return self._reply(settings, case.id, state if state == 'gone' else 'no_access',
                               refusal)
        question = ' '.join(str(question or '').split())[:A.QUESTION_CLIP]
        findings = R.run_checks(ctx)
        picked, miss, model_name, limit_hit, ai = self._match(
            settings, case, ctx, findings, question)
        seen = A.shown(picked) if picked else {
            'state': miss,
            'headline': self.env._("I am not sure.") if miss == 'unsure' else ''}
        result = self._reply(settings, case.id, checks=[f['label'] for f in findings],
                             limit_hit=limit_hit, ai=ai, **seen)
        lines = case._load('answer_json', [])
        lines.append({'question': question, 'state': result['state'],
                      'headline': result['headline'],
                      'at': fields.Datetime.to_string(fields.Datetime.now())})
        vals = {'question': question, 'model_used': model_name or False,
                'state': 'answered' if result['state'] == 'answer' else result['state'],
                'answer_json': json.dumps(lines[-MAX_ROWS:], ensure_ascii=False)}
        if result['state'] == 'setup':
            vals['support_json'] = json.dumps(A.support_note(picked), ensure_ascii=False)
        case.write(vals)
        return result

    @api.model
    def rpc_step(self, case_id, kind, text=''):
        """What the person said after the answer: solved, not solved, or that
        they raised a ticket (`text` is then the ticket's number)."""
        self._caller()
        case = self.env['payai.desk.case']._own(case_id)
        if not case or kind not in STEP_KINDS:
            return {'ok': False}
        text = ' '.join(str(text or '').split())[:300]
        tried = case._load('tried_json', [])
        tried.append({'kind': kind, 'text': text,
                      'at': fields.Datetime.to_string(fields.Datetime.now())})
        vals = {'state': kind,
                'tried_json': json.dumps(tried[-MAX_ROWS:], ensure_ascii=False)}
        if kind == 'ticket' and text:
            vals['ticket_ref'] = text[:64]
        case.write(vals)
        return {'ok': True}

    @api.model
    def rpc_case(self, case_id):
        """What the person SAW, for the ticket. Own cases; administrators any, except
        what somebody else asked about the administrator's own record (E4).
        The record is opened again first: no access now, no old answer."""
        self._caller()
        case = self.env['payai.desk.case']._own(case_id)
        theirs = not case
        if theirs and self.env.user.has_group('base.group_system'):
            # The administrator holds no access line on the table (see the
            # security file): the read is the server's, and the checks below
            # decide what of it the administrator may see.
            case = self.env['payai.desk.case'].sudo().browse(R._to_id(case_id)).exists()
        if not case:
            return {'ok': False, 'text': self.env._("This is not one of your questions.")}
        state, ctx, refusal = self._open(case.res_model, case.res_id)
        if state != 'ok':
            return {'ok': False, 'text': refusal}
        if theirs and R.is_private(ctx):
            return {'ok': False, 'text': self._refusal('no_access')}
        lines = case._load('answer_json', [])
        return {
            'ok': True, 'case_id': case.id, 'state': case.state,
            'subject': {'model': case.res_model, 'id': case.res_id,
                        'title': case.subject_title or ''},
            'question': case.question or '',
            'headline': lines[-1]['headline'] if lines else '',
            'lines': lines, 'tried': case._load('tried_json', []),
            'ticket_ref': case.ticket_ref or '',
            'created': fields.Datetime.to_string(case.create_date),
            'updated': fields.Datetime.to_string(case.write_date),
        }

    # ========================================================= the support note
    @api.model
    def _support_note(self, case_id, uid):
        """{reason, facts, fix_steps, where} of ``uid``'s own case, or {}.

        NOT AN RPC: the leading underscore keeps the browser out. The Helpdesk
        calls it on the server while a ticket is made (`helpdesk.py`). A person's
        environment may only ask for that same person. A ticket is about the last
        question: when that one was not about the record, no note belongs to it."""
        if type(uid) is not int or uid <= 0 or not (self.env.su or uid == self.env.uid):
            return {}
        case = self.env['payai.desk.case']._own(case_id, uid)
        lines = case._load('answer_json', []) if case else []
        if lines and lines[-1].get('state') == 'other':
            return {}
        note = case._load('support_json', {}) if case else {}
        return {key: note[key] for key in ('reason', 'facts', 'fix_steps', 'where')
                if key in note}

    # =============================================================== matching
    @api.model
    def _match(self, settings, case, ctx, findings, question):
        """(finding | None, 'unsure' | 'other' when None, model name, limit_hit, ai).
        ``ai``: why the AI did not pick, for the card: 'off', 'failed', 'limit' or ''."""
        # A ready-made question names its own finding: no AI call, no count.
        pressed = A.ready_made(findings, question)
        if pressed:
            return pressed, '', '', False, ''
        provider, limit_hit = self._provider(settings), False
        ai = '' if provider else 'off'
        if provider and A.verdicts(findings) and question:
            try:
                matcher = A.Matcher(ctx, findings, question)
                got = self._call(settings, case, provider, matcher, settings['model'],
                                 A.EVERYDAY_TOKENS)
                if got:
                    code, sure = got
                    name, hard = settings['model'], settings['hard_model']
                    if hard and not (code and sure):
                        try:
                            second = self._call(settings, case, provider, matcher, hard,
                                                A.HARD_TOKENS)
                        except Exception as error:      # noqa: BLE001
                            # The everyday model was not sure and nobody else
                            # could say: "not sure" is the answer, never a guess.
                            self._ai_failed(error)
                            return None, 'unsure', name, False, ''
                        if second:
                            (code, sure), name = second, hard
                        else:
                            limit_hit = True
                    if code and sure:
                        return A.by_code(findings, code), '', name, False, ''
                    # A pick it would not stand behind is about this record; no
                    # pick at all is a question for normal PayAI.
                    return None, 'unsure' if code else 'other', name, limit_hit, ''
                limit_hit, ai = True, 'limit'
            except Exception as error:                  # noqa: BLE001
                self._ai_failed(error)
                ai = 'failed'
        picked = A.without_ai(findings, question, R.may_guess(ctx), R.subject_card(ctx)['title'])
        return picked, 'other', '', limit_hit, ai

    @api.model
    def _ai_failed(self, error):
        # The type only: a provider's own text may quote the prompt.
        _logger.warning('PayAI Desk: the AI did not answer (%s)', type(error).__name__)

    @api.model
    def _call(self, settings, case, provider, matcher, model, max_tokens):
        """(code, sure), or None when the month is used up."""
        Usage = self.env['payai.desk.usage']
        if Usage._reserve(settings['limit']) is None:
            return None
        try:
            code, sure, usage = matcher.ask(provider, model, max_tokens)
        except Exception:
            Usage._give_back()
            raise
        case._count(usage)
        return code, sure

    @api.model
    def _reply(self, settings, case_id, state, headline, checks=(), limit_hit=False, ai='',
               facts=None):
        """The whole contract of `rpc_ask`. Facts exist for `answer` only."""
        out = dict(self._meter(settings), case_id=case_id, state=state, headline=headline,
                   checks=list(checks), limit_hit=limit_hit, ai=ai)
        if state == 'answer':
            out['facts'] = facts or []
        return out
