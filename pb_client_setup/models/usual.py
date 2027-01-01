"""Optional, company-specific answers. Never accept suggested values from the browser."""
from functools import lru_cache
from itertools import chain
import logging

from psycopg2 import DatabaseError, OperationalError

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools import format_date

from ..credentials import check_credentials
from ..released import value_key
from .packs import _text

_logger = logging.getLogger(__name__)

# Access, consent and permissions always require a separate decision.
_INDIVIDUAL = frozenset("""
    WS-13 WS-16 WS-17 IN-07 OP-02 OP-07 OP-11 OP-12 PE-08 WF-24
    HI-08 EX-03 LV-03 LV-08 LV-10 LE-16 TA-10 AT-05
""".split())
_NEUTRAL = frozenset('WS-16 WS-17 IN-07 OP-02 AT-05 WF-24 PY-12 OP-16'.split())


@lru_cache(maxsize=512)
def _warn_once(database, question_id, error):
    # Exceptions can contain names, submitted answers or settings.
    _logger.warning("Usual choice unavailable for question %s (%s)", question_id, error)


def _duration(env, amount, unit):
    from .time_packs import _display
    number = _display(amount, env.lang)
    if unit == 'day':
        return env._('1 day') if amount == 1 else env._('%(n)s days', n=number)
    if unit == 'month':
        return env._('1 month') if amount == 1 else env._('%(n)s months', n=number)
    if unit == 'year':
        return env._('1 year') if amount == 1 else env._('%(n)s years', n=number)
    if unit == 'minute':
        return env._('1 minute') if amount == 1 else env._('%(n)s minutes', n=number)
    return env._('1 hour') if amount == 1 else env._('%(n)s hours', n=number)


def _leave_sentences(env, row):
    if 'on' in row:
        yield env._('Staff can take this leave.') if row['on'] else env._('This leave is switched off.')
    if 'hr_only' in row:
        yield env._('Only HR can enter this leave.') if row['hr_only'] else env._('Staff can request this leave.')
    if 'unit' in row:
        yield {'day': env._('Request whole days.'), 'half_day': env._('Request half days.'),
               'hour': env._('Request leave in hours.')}[row['unit']]
    if 'earning' in row:
        if row['earning'] == 'none':
            yield env._('HR gives out the days.')
            return
        yield (env._('Add a share each month.') if row['earning'] == 'monthly' else
               env._('Add all the days once a year.'))
    if 'days_per_year' in row:
        yield env._('Staff get %(days)s each year.', days=_duration(env, row['days_per_year'], 'day'))
    if row.get('earn_from'):
        yield env._('Start in %(month)s.', month=format_date(env, fields.Date.to_date(row['earn_from']), date_format='MMMM y'))
    if 'waiting_months' in row:
        yield (env._('Wait %(time)s after joining.', time=_duration(env, row['waiting_months'], 'month'))
               if row['waiting_months'] else env._('There is no wait after joining.'))
    if 'expire_months' in row:
        yield (env._('Unused days run out %(time)s after the year ends.', time=_duration(env, row['expire_months'], 'month'))
               if row['expire_months'] else env._('Unused days never run out.'))
    if 'steps' in row:
        if not row['steps']:
            yield env._('There are no extra days for longer service.')
        for step in row['steps']:
            yield env._('After %(time)s, add %(days)s each year.', time=_duration(env, step['years'], 'year'),
                        days=_duration(env, step['days'], 'day'))
    if 'max_balance' in row:
        yield (env._('Staff can keep up to %(days)s.', days=_duration(env, row['max_balance'], 'day'))
               if row['max_balance'] else env._('There is no limit on days kept.'))
    if 'take_ahead' in row:
        yield env._('Staff can take days early.') if row['take_ahead'] else env._('Staff cannot take days early.')
    if 'backdate_ok' in row:
        yield env._('Allow requests for past dates.') if row['backdate_ok'] else env._('Block requests for past dates.')
    if 'backdate_alert' in row and row.get('backdate_ok', True):
        yield env._('Tell HR about these requests.') if row['backdate_alert'] else env._('Do not notify HR.')
    if 'document' in row:
        yield env._('Remind staff to attach a document.') if row['document'] else env._('Skip the document reminder.')
    if row.get('pay') == 'unpaid':
        yield env._('This leave is unpaid.')
        return
    if 'pay_pct' in row:
        yield env._('Pay %(rate)s%% of normal pay.', rate=row['pay_pct'])
    elif row.get('pay') == 'paid':
        yield env._('Pay the full amount.')
    if row.get('funding') == 'mixed':
        yield env._('The company pays %(rate)s%% and an outside fund pays the rest.', rate=row['employer_pct'])
    elif row.get('funding') == 'employer':
        yield env._('The company pays.')
    elif row.get('funding') == 'external':
        yield env._('An outside fund pays.')


def _current_sentence(env, key, value, lines, pack, company):
    """Use the same projected values and company-scoped names as the answer card."""
    if key.startswith('LV-') and 'kinds' in value:
        kinds = value['kinds']
        parts = [name + '\n' + ' '.join(_leave_sentences(env, row)) for (name, _), row in zip(lines, kinds)]
        return '\n'.join(parts + [text for _, text in lines[len(kinds):]])
    if key == 'LV-15':
        extra = pack._extras(company)
        return ' '.join([
            env._('Send unpaid leave to HR too.') if value['unpaid_on'] else env._('Skip the extra HR check for unpaid leave.'),
            env._('Ask payroll if the pay run has started.') if value['payrun_on'] else env._('Skip the extra payroll check.'),
            env._('Check long leave from %(time)s.', time=_duration(env, extra['long_days'], 'day')) if extra['long_on']
            else env._('The long leave check is off.')])
    if key == 'EX-03':
        return (env._('Staff can send claims above their yearly limit.') if value['allow_over'] == 'yes'
                else env._('Claims must stay within the yearly limit.'))
    if key == 'EX-07':
        return (env._('Pay approved claims in the pay run.') if value['paid_by'] == 'payrun'
                else env._('Finance pays approved claims separately.'))
    if key == 'PY-19':
        return '\n'.join(env._('The tax year for %(name)s starts in %(month)s.', name=name, month=month)
                         for name, month in lines)
    if key == 'PY-04':
        return '\n'.join([lines[0][1]] + [month + '\n' + text for month, text in lines[1:]])
    if key == 'PY-03':
        parts = [lines[0][1]] if lines[0][0] == env._('Pay scheme') else []
        if value['rule'] == 'fixed':
            parts.extend([env._('Changes close on day %(day)s of each month.', day=value['day']), lines[-2][1]])
        elif value['rule'] == 'before_payday':
            days = value['days_before']
            parts.append(env._('Changes close 1 working day before payday.') if days == 1 else
                         env._('Changes close %(n)s working days before payday.', n=days) if days else
                         env._('Changes close on payday.'))
        else:
            parts.append(env._('Changes close on the last working day.'))
        parts.append(env._('For late changes, %(action)s.', action=lines[-1][1][:1].lower() + lines[-1][1][1:]))
        return '\n'.join(parts)
    if key == 'WF-09':
        return env._('Count clock readings from %(before)s before the shift to %(after)s after it.',
                     before=_duration(env, value['before'], 'hour'), after=_duration(env, value['after'], 'hour'))
    if key == 'WF-10':
        return (env._('Pay %(rate)s%% extra for night work from %(start)s to %(end)s.',
                      rate=value['extra'], start=value['from'], end=value['to']) if value['on']
                else env._('Night work has no extra pay.'))
    if key == 'WF-11':
        return env._('Pay overtime at %(work)s%% on workdays, %(rest)s%% on rest days and %(holiday)s%% on public holidays.',
                     work=value['normal'], rest=value['rest_day'], holiday=value['holiday'])
    if key == 'WF-12':
        return '\n'.join(env._('There is no limit for %(period)s.', period=label.lower()) if limit == env._('No limit')
                         else env._('The limit for %(period)s is %(limit)s.', period=label.lower(), limit=limit)
                         for label, limit in lines)
    if key == 'WF-20':
        return env._('Use the built-in count of extra hours.') if value['on'] else env._('Leave the built-in count of extra hours off.')
    if key == 'WF-23':
        return ' '.join([
            env._('Count up to %(time)s in one working day.', time=_duration(env, value['max_span_h'], 'hour')),
            env._('Count two taps within %(time)s as one.', time=_duration(env, value['double_tap_min'], 'minute'))
            if value['double_tap_min'] else env._('Count each tap separately.'),
            env._('Use the clock’s in and out buttons.') if value['trust_direction'] else env._('Ignore the clock’s in and out buttons.'),
            env._('Require an encrypted connection.') if value['encrypted'] else env._('Allow connections without encryption.'),
            env._('Email alerts about clock problems.') if value['alert_mail'] else env._('Skip email alerts about clock problems.')])
    if key == 'WF-30':
        return env._('Show Workforce as one menu.') if value['on'] else env._('Keep the Workforce menus separate.')


class UsualQuestion(models.Model):
    _inherit = 'pb.cs.question'

    usual_answer = fields.Text(translate=True, string='Usual choice')

    def _usual_sentence(self):
        if self.bank_key == 'OP-03':
            return self.env._('Remind people a day before the interview. Ask once for feedback after two days. Tell the hiring lead when feedback arrives.')
        elif self.bank_key == 'PY-11':
            return self.env._('The payroll manager includes an earlier pay rise as a separate adjustment in the next pay run.')
        elif self.bank_key == 'LE-11':
            return self.env._('Up to 500 a morning. Most companies never reach it.')

        elif self.bank_key == 'AT-05':
            return self.env._('Use approved weeks for pay. A pay run can start while other weeks wait for approval.')
        elif self.bank_key == 'AT-07':
            return self.env._('Flag arrivals 5 minutes late, departures 10 minutes early and missing clock-outs after 14 hours.')
        elif self.bank_key == 'AT-08':
            return self.env._('Check differences over 15 minutes per clock reading or 1 hour per week.')
        elif self.bank_key == 'EX-01':
            return self.env._('Staff can claim meals, travel and office supplies.')
        elif self.bank_key == 'HI-02':
            return self.env._('Use three steps. Screening comes first, then an interview and an offer.')
        elif self.bank_key == 'HI-08':
            return self.env._('At the interview, interviewers can see the résumé and their own notes. The proposed salary stays hidden.')
        elif self.bank_key == 'HI-09':
            return self.env._('Get written confirmation from references before making an offer.')
        elif self.bank_key == 'HI-10':
            return self.env._('New staff must send proof of their right to work and signed forms before their first day.')
        elif self.bank_key == 'HI-15':
            return self.env._('Remind interviewers to give feedback.')
        elif self.bank_key == 'IN-07':
            return self.env._('Require approval before changing personal details from a staff sheet.')
        elif self.bank_key == 'LE-09':
            return self.env._('Send course reminders. Tell the manager after 2 days overdue and HR after 5 days.')
        elif self.bank_key == 'LE-10':
            return self.env._('Send a renewal reminder 60 days before a certificate expires.')
        elif self.bank_key == 'LE-12':
            return self.env._('Ask learners for feedback. Follow up with their manager after 30 days.')
        elif self.bank_key == 'LE-16':
            return self.env._('Show everyone the guide and help in Payobook.')
        elif self.bank_key == 'LV-12':
            return self.env._('Count only scheduled workdays, up to the remaining leave balance.')
        elif self.bank_key == 'NS-02':
            return self.env._('Tell HR 30 days before a contract ends and 60 days before a work permit expires.')
        elif self.bank_key == 'OP-01':
            return self.env._('Remind the recruiter after 3 days without a job description or 14 days without progress.')
        elif self.bank_key == 'OP-02':
            return self.env._('Recruiters move candidates. Keep notes private and wait for the last interview result.')
        elif self.bank_key == 'OP-07':
            return self.env._('Agencies must wait 6 months before submitting the same candidate again.')
        elif self.bank_key == 'OP-09':
            return self.env._('Email learners when they finish. If they fail the test, keep the course open for another try.')
        elif self.bank_key == 'OP-16':
            return self.env._('Leave accounts in another person’s name out of bank files.')
        elif self.bank_key == 'PY-12':
            return self.env._('Flag a 30% change in take-home pay for review.')
        elif self.bank_key == 'TA-07':
            return self.env._('Agree on a goal for 6 weeks. Review it weekly with coaching from the manager.')
        elif self.bank_key == 'TA-10':
            return self.env._('Keep birthdays off the staff wall. Share work anniversaries only with permission.')
        elif self.bank_key == 'WF-24':
            return self.env._('Staff can clock in and record project time on their own page.')
        elif self.bank_key == 'WF-29':
            return self.env._('Publish the first 2 weeks of the roster.')
        elif self.bank_key == 'WS-16':
            return self.env._('Keep staff lookups and preparation of changes in PayAI switched off.')
        elif self.bank_key == 'WS-17':
            return self.env._('Keep staff questions about company policies switched off.')

    def _written_usual(self):
        self.ensure_one()
        text = (self.usual_answer or '').strip()
        if not text:
            return
        if self.shape == 'choice':
            if text in {item['key'] for item in self._choices()}:
                return {'choice': text}
        elif self.shape == 'words':
            return {'words': text}
        elif self.shape in ('list', 'rules'):
            keys = [col['key'] for col in self.with_context(lang='en_US')._columns()]
            rows = []
            for line in text.splitlines():
                cells = [cell.strip() for cell in line.split('|')]
                if len(cells) != len(keys) or not all(cells):
                    raise ValueError('Incomplete usual answer')
                rows.append(dict(zip(keys, cells)))
            return {'rows': rows}

    def _optional_preview(self, read, default=None):
        try:
            return read()
        except DatabaseError:
            raise
        except Exception as exc:
            _warn_once(self.env.cr.dbname, self.id, type(exc).__name__)
            return default

    def _optional_read(self, read, default=None):
        """A broken optional reader, including a failed query, cannot abort the page."""
        try:
            with self.env.cr.savepoint(flush=False):
                return read()
        except Exception as exc:
            _warn_once(self.env.cr.dbname, self.id, type(exc).__name__)
            return default


class UsualPlan(models.Model):
    _inherit = 'pb.cs.plan'

    def _usual_choice(self, question, answer, person, cache=None, *, restore=False, preview=False):
        if question.shape == 'file' or (not preview and cache is None and self._is_live()):
            return
        flags = cache.get('flags') if cache else None
        if (answer and not answer.usual_route and (answer.state != 'open' or answer.file_ids
                        or ((answer.value or answer.guided_input) and not restore)
                        or answer.clarification or answer.released_current or answer.released_value
                        or answer.fill_upload_id or answer.delegated_to or answer._awaiting_confirmation(flags=flags))):
            return
        if not preview and bool(person) == (self.mode == 'analyst'):
            return
        company = self.company_id
        pack = question._pack()
        route = None
        if pack:
            pack._usual_cache = cache
            raw = None
            if pack.usual == 'current' and not pack.private_current:
                if pack.name == 'approval_route':
                    route = pack.current(company)
                    if answer.usual_route and (
                            (route and route['version'] == answer.usual_route['version'])
                            or answer.state not in ('answered', 'talk')
                            or (answer.delegated_to and answer.delegated_to != person)
                            or (flags['edits'].get((answer.id, answer.revision)) if flags is not None
                                else self._pack_pending_edit(answer))):
                        return
                    if route:
                        raw = pack.prefill(company)
                        if not raw or not pack.no_change(raw):
                            return
                else:
                    raw = pack.usual_current(company)
            if not raw:
                raw = pack.usual_values(company)
            if not raw or (pack.name == 'approval_route' and self._route_fixed(person, answer, pack)):
                return
        else:
            raw = question._written_usual()
        if not raw:
            return
        check_credentials(self.env, raw)
        value = pack.usual_preview(raw) if pack else question._legacy_answer(raw)
        if not value:
            return
        text = question._usual_sentence()
        if not text and pack:
            lines = pack.client_lines(route or value, company)
            text = _current_sentence(question.env, question.bank_key or '', value, lines, pack, company)
            if not text:
                text = pack.short_summary(value, parts=lines) if hasattr(pack, 'short_summary') else _text(lines)
        elif not text:
            text = question._summary(value)
        if not text or not text.strip():
            return
        # Bind the exact displayed proposal to the plan, question, language and revision.
        token = value_key([self.id, question.id, answer.revision or 0, self.env.lang,
                           question.name, value, text, route])
        return dict(id=question.id, name=question.name, token=token, value=value, text=text,
                    individual=question.bank_key in _INDIVIDUAL, neutral=bool(
                        question.bank_key in _NEUTRAL or (pack and pack.private_current)),
                    route_version=route['version'] if route else None)

    def _draft_usual(self, question, answer, person, cache=None):
        if (not answer or question.band != 'usual' or answer.state != 'open' or answer.usual_route
                or not (answer.value or answer.guided_input) or self._is_live()
                or answer._pack_request_sent(flags=cache.get('flags') if cache else None)):
            return
        return question._optional_read(lambda: self._usual_choice(question, answer, person, cache, restore=True))

    def _usual_choices(self, questions, answers, person, cache=None):
        result = {}
        if self._is_live() or bool(person) == (self.mode == 'analyst'):
            return result
        empty = self.env['pb.cs.answer']
        cache = {} if cache is None else cache
        # One savepoint for the whole read-only run. On a failed query the
        # iterator is already past that question. Roll back, discard partial
        # reader state and resume the remainder in a fresh savepoint.
        # A reader may trigger a flush. Keep earlier writes outside its rollback.
        self.env.flush_all()
        pending = iter(questions.filtered(lambda q: q.band == 'usual'))
        for first in pending:
            question = first
            try:
                with self.env.cr.savepoint(flush=False):
                    for question in chain((first,), pending):
                        answer = answers.get(question.id, empty)
                        if answer and answer.state != 'open' and not answer.usual_route:
                            continue
                        choice = question._optional_preview(lambda: self._usual_choice(question, answer, person, cache))
                        if choice:
                            result[question.id] = choice
            except DatabaseError as exc:
                _warn_once(self.env.cr.dbname, question.id, type(exc).__name__)
                cache.clear()
        return result

    def _mark_usual(self, saved, choice, person, cache=None):
        version = choice['route_version']
        saved.write(dict(usual_kept=True, usual_by_client=bool(person), usual_token=choice['token'],
                         usual_route=dict(text=choice['text'], version=version) if version else False))
        if version:
            pack = saved.question_id._pack()
            pack._usual_cache = cache
            self._record_match(saved, saved._current_requirement(), pack, saved.value)

    @api.model
    def _keep_usual(self, area_id, selections, *, edit=False, restore=False):
        plan, person = self._answer_actor()
        if plan._is_live():
            raise AccessError(self.env._('This company is already live. You can read its answers.'))
        plan._lock_for_change()
        questions = plan._question_scope(person)
        topic = questions.filtered(lambda q: q.area_id.id == area_id)
        invalid = self.env._('Open the question again before changing this answer.')
        if not isinstance(selections, list) or not selections or len(selections) > len(topic):
            raise UserError(invalid)
        tokens = {s['id']: s['token'] for s in selections if isinstance(s, dict)
                  and type(s.get('id')) is int and isinstance(s.get('token'), str)}
        if len(tokens) != len(selections) or tokens.keys() - set(topic.ids) or ((edit or restore) and len(tokens) != 1):
            raise UserError(invalid)
        selected = topic.filtered(lambda q: q.id in tokens)
        if (bool(person) == (plan.mode == 'analyst')
                or (len(selected) > 1 and any(q.band != 'usual' or q.bank_key in _INDIVIDUAL for q in selected))):
            raise UserError(invalid)
        scope = plan, person, questions
        missing = []
        cache = {}  # Locked selection changes answers only, never the underlying settings.
        for q in selected:
            try:
                with self.env.cr.savepoint():
                    answer = self._answer_for(q.id, changing=True, locked_scope=scope)[-1]
                    if not edit and answer.usual_kept and answer.usual_token == tokens[q.id]:
                        continue  # Reply lost after the same revision was kept.
                    choice = (plan._draft_usual(q, answer, person) if restore and answer and (answer.value or answer.guided_input)
                              else plan._usual_choice(q, answer, person, cache))
                    if not choice or choice['token'] != tokens[q.id]:
                        raise UserError(invalid)
                    pack = q._pack()
                    if edit:
                        if pack and pack.name == 'approval_route':
                            raise UserError(invalid)
                        return {}  # Only the page is changing. Leave the answer and bulk offer intact.
                    action = 'confirm' if pack else 'save'
                    saved = self._save_answer(q.id, answer.revision or 0, action, choice['value'], locked_scope=scope)
                    if saved.state != 'answered' or saved._awaiting_confirmation():
                        raise UserError(invalid)
                    plan._mark_usual(saved, choice, person, cache)
            except OperationalError:
                raise  # Allow the request's normal transaction retry.
            except Exception as exc:
                cache.clear()
                _warn_once(self.env.cr.dbname, q.id, type(exc).__name__)
                if len(tokens) == 1:
                    if isinstance(exc, UserError):
                        raise
                    raise UserError(self.env._('Could not keep this answer. %(name)s', name=q.name)) from exc
                missing.append(q.name)
        count = len(tokens) - len(missing)
        message = (self.env._('Kept 1 usual choice.') if count == 1 else
                   self.env._('Kept %(count)s usual choices.', count=count))
        if len(tokens) > 1:
            separate = topic.filtered(lambda q: q.bank_key in _INDIVIDUAL)
            if separate:
                rows = plan.env['pb.cs.answer'].search([('plan_id', '=', plan.id), ('question_id', 'in', separate.ids)])
                left = len(plan._usual_choices(separate, {a.question_id.id: a for a in rows}, person, cache))
                if left == 1:
                    message = self.env._('Kept %(count)s. 1 more needs a look because it depends on your own details. Open it to keep or change.', count=count)
                elif left:
                    message = self.env._('Kept %(count)s. %(left)s more need a look because they depend on your own details. Open them to keep or change.',
                                         count=count, left=left)
        if len(missing) == 1:
            message += ' ' + self.env._('Could not keep this answer. %(name)s', name=missing[0])
        elif missing:
            message += ' ' + self.env._('Could not keep these answers. %(names)s', names=' · '.join(missing))
        return dict(kept=count, missing=missing, message=message)
