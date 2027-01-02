# -*- coding: utf-8 -*-
"""THE DESK REGISTRY — which records can be pointed at, and what is checked.

The one rule of this package: EVERYTHING HERE RUNS AS THE PERSON WHO ASKED.
There is no `sudo()` in `desk/`, no other user's environment for reading, and
no SQL. A check that would run with more than the asker's own rights is refused
before its first line (`_guard`), so a caller mistake cannot widen an answer.

  * `desk_subject(model, …)`   a record a person may point at. A model that is
                               not registered is never read at all.
  * `@desk_check(model, …)`    one ready-made, read-only check on it.
  * `@desk_spot(model)`        the cheap rule behind the amber dots.
"""
import functools
import logging

from odoo import fields
from odoo.exceptions import AccessError, MissingError, UserError
from odoo.tools import format_date, format_datetime
from odoo.tools.translate import LazyTranslate

_lt = LazyTranslate(__name__)
_logger = logging.getLogger(__name__)

#: model name -> Subject
SUBJECTS = {}
#: model name -> [Check]
CHECKS = {}
#: model name -> spot function
SPOTS = {}

#: Times as the approvals inbox writes them: "Sat 19 Dec, 18:00". Vietnamese puts
#: the time first, as that screen does for a Vietnamese reader.
WHEN = {'vi': 'HH:mm EEE, d MMM'}
WHEN_ELSE = 'EEE d MMM, HH:mm'
DAY = {'vi': 'EEE, d MMM y'}
DAY_ELSE = 'EEE d MMM y'

#: The most records one spot call looks at.
SPOT_LIMIT = 80


class DeskRefused(AccessError):
    """A check was started with rights that are not the asker's own."""


def _guard(env, caller_uid):
    """S3 — the asker's own environment, or nothing runs."""
    if env.su or not caller_uid or env.uid != caller_uid:
        raise DeskRefused(env._("This check only runs with your own access."))


class DeskContext:
    """What the checks of one look share. Built by `open_subject` only."""

    def __init__(self, env, caller_uid):
        self.env = env
        self.caller_uid = caller_uid
        self.model = ''
        self.record = None
        self.payload = {}       # what the approvals screen shows this person
        self.ref = {}           # technical pointers only: ids, model, state
        self.cache = {}
        self.people = []        # every name met: taken out before the AI

    def person(self, *names):
        """Remember people's names; returns the first one ('' for none)."""
        for name in names:
            name = (name or '').strip()
            if name and name not in self.people:
                self.people.append(name)
        return (names[0] or '') if names else ''

    def company_id(self):
        """The company the record belongs to (a pointer, never a fact)."""
        if 'company_id' in self.ref:
            return self.ref['company_id']
        return self.record.company_id.id if 'company_id' in self.record._fields else False

    def when(self, value):
        """A stored time in the reader's own time zone and language."""
        if not value:
            return ''
        return format_datetime(self.env, value, tz=self.env.user.tz or 'UTC',
                               dt_format=WHEN.get(self._language(), WHEN_ELSE))

    def day(self, value):
        """A stored date, written the same way."""
        if not value:
            return ''
        return format_date(self.env, value, date_format=DAY.get(self._language(), DAY_ELSE))

    def _language(self):
        return (self.env.lang or 'en_US')[:2]


# ----------------------------------------------------------------- building
def fact(label, value, ai=True):
    """One proof line. ``ai=False``: free text somebody typed (a reason, a step
    name) may hold a name nobody can recognise, so it never goes to the AI."""
    return {'label': str(label), 'value': str(value if value not in (None, False) else ''),
            'ai': bool(ai)}


def info(code, question, reason, problem=False, ai_reason=None):
    """A safe answer. The person sees ``reason`` and the finding's facts.
    ``problem``: worth a dot, and the likely answer when there is no AI."""
    return {'code': code, 'kind': 'info', 'problem': bool(problem), 'question': question,
            'reason': reason, 'ai_reason': ai_reason or reason}


def setup(code, question, reason_user, reason, fix_steps, where, problem=False, ai_reason=None):
    """Only a set-up change removes the cause (D7). The person sees
    ``reason_user`` and nothing else: one soft, true sentence that names no
    setting, no box on a record, no person and no fix. ``reason``, the facts,
    ``fix_steps`` and ``where`` are for the support note alone."""
    return {'code': code, 'kind': 'setup', 'problem': bool(problem), 'question': question,
            'reason_user': reason_user, 'reason': reason, 'ai_reason': ai_reason or reason,
            'fix_steps': [s for s in fix_steps if s], 'where': [w for w in where if w]}


# --------------------------------------------------------------- decorators
def _own_rights_gate(env, record, ctx):
    return record.has_access('read')


def desk_subject(model, title, facts_line, resolve=None, gate=None, guess=True, private=None,
                 questions=3):
    """Register a pointable model.

    ``gate(env, record, ctx)`` answers "may this person see it?" (default: the
    ordinary read right). ``resolve(env, record, ctx)`` may name another
    subject, ``(model, id)``, which then has to pass its OWN gate.
    ``guess``: without the AI, may the ONLY problem there is answer a typed
    question that names no finding? Right for a narrow subject (an approval).
    ``private(env, record)``: is the record about the asker themselves, so that what
    somebody else asked about it is not theirs to read?
    ``questions``: the most ready-made questions its card shows.
    """
    SUBJECTS[model] = {'model': model, 'title': title, 'facts_line': facts_line,
                       'resolve': resolve, 'gate': gate or _own_rights_gate,
                       'guess': guess, 'private': private, 'questions': questions}


def desk_check(subject_model, key, label):
    """Register ``fn(env, record, ctx) -> dict | None``. The registered (and
    returned) function is the guarded one: there is no unguarded way in."""
    def register(fn):
        @functools.wraps(fn)
        def guarded(env, record, ctx):
            _guard(env, ctx.caller_uid)
            _guard(record.env, ctx.caller_uid)
            return fn(env, record, ctx)
        CHECKS.setdefault(subject_model, []).append(
            {'key': key, 'label': label, 'run': guarded})
        return guarded
    return register


def desk_spot(subject_model):
    def register(fn):
        @functools.wraps(fn)
        def guarded(env, ids, caller_uid, enabled):
            _guard(env, caller_uid)
            return fn(env, ids, caller_uid, enabled)
        SPOTS[subject_model] = guarded
        return guarded
    return register


# ------------------------------------------------------------------ opening
def subject_models(env):
    return sorted(m for m in SUBJECTS if m in env)


def _to_id(value):
    if isinstance(value, bool):
        return 0
    try:
        return int(value or 0)
    except (TypeError, ValueError):
        return 0


def open_subject(env, caller_uid, model, res_id, _depth=0):
    """(state, ctx) — state in 'ok' | 'unknown' | 'gone' | 'no_access'.

    S1/S2/S4: the model must be registered, the record must exist, and the
    subject's own gate must say yes for this person. Nothing but the id is
    looked at before the gate has answered.
    """
    _guard(env, caller_uid)
    ctx = DeskContext(env, caller_uid)
    subject = SUBJECTS.get(model) if isinstance(model, str) else None
    if not subject or model not in env or _depth > 1:
        return 'unknown', ctx
    record = env[model].browse(_to_id(res_id)).exists()
    if not record:
        return 'gone', ctx
    try:
        if not subject['gate'](env, record, ctx):
            return 'no_access', ctx
        if ctx.ref.get('off_limits'):
            return 'unknown', ctx
        target = subject['resolve'](env, record, ctx) if subject['resolve'] else None
    except (AccessError, MissingError):
        return 'no_access', ctx
    if target and tuple(target) != (model, record.id):
        # The canonical subject has its own gate. Its "no" is the answer:
        # a readable leave never opens an approval this person cannot see.
        state, theirs = open_subject(env, caller_uid, target[0], target[1], _depth + 1)
        if state == 'no_access' and ctx.ref.get('approval_only'):
            theirs.ref['approval_only'] = True          # which "no" to say
        return state, theirs
    ctx.model, ctx.record = model, record
    return 'ok', ctx


def subject_card(ctx):
    subject = SUBJECTS[ctx.model]
    env = ctx.env
    return {'title': subject['title'](env, ctx.record, ctx) or '',
            'facts_line': subject['facts_line'](env, ctx.record, ctx) or ''}


def question_limit(ctx):
    return SUBJECTS[ctx.model]['questions']


def may_guess(ctx):
    return SUBJECTS[ctx.model]['guess']


def is_private(ctx):
    """True when the record is about the asker, or when that cannot be told."""
    private = SUBJECTS[ctx.model]['private']
    try:
        return bool(private and private(ctx.env, ctx.record))
    except (AccessError, MissingError):
        return True


# ------------------------------------------------------------------ running
def run_checks(ctx):
    """The findings. A check that meets a record this person cannot open adds
    nothing, and nothing about that record leaves this function."""
    env, findings = ctx.env, []
    _guard(env, ctx.caller_uid)
    for check in CHECKS.get(ctx.model, []):
        try:
            got = check['run'](env, ctx.record, ctx)
        except DeskRefused:
            raise
        except (AccessError, MissingError):
            _logger.info('PayAI Desk: check %s met a record the asker cannot open',
                         check['key'])
            continue
        except UserError:
            _logger.info('PayAI Desk: check %s stopped', check['key'])
            continue
        except Exception:                               # noqa: BLE001
            _logger.exception('PayAI Desk: check %s failed', check['key'])
            continue
        if got:
            findings.append({'key': check['key'], 'label': env._(check['label']),
                             'facts': got.get('facts') or [],
                             'verdict': got.get('verdict')})
    return findings


def run_spot(env, caller_uid, model, ids, enabled=lambda company_id: True):
    """{id: short note}. Silent for anything this person cannot see, and for
    records of a company where ``enabled(company_id)`` says the Desk is off."""
    _guard(env, caller_uid)
    if not isinstance(model, str) or model not in SPOTS or model not in env:
        return {}
    wanted = []
    for value in (ids if isinstance(ids, (list, tuple)) else [])[:SPOT_LIMIT]:
        value = _to_id(value)
        if value > 0 and value not in wanted:
            wanted.append(value)
    if not wanted:
        return {}
    try:
        return SPOTS[model](env, wanted, caller_uid, enabled)
    except DeskRefused:
        raise
    except (AccessError, MissingError):
        return {}
    except Exception:                                   # noqa: BLE001
        _logger.exception('PayAI Desk: the dots for %s failed', model)
        return {}


def weekdays_since(value, now=None):
    """Whole Mondays-to-Fridays that have passed since ``value``."""
    if not value:
        return 0
    start = fields.Datetime.to_datetime(value).date()
    end = (now or fields.Datetime.now()).date()
    days = (end - start).days
    if days <= 0:
        return 0
    weeks, rest = divmod(days, 7)
    return weeks * 5 + sum(
        1 for i in range(1, rest + 1) if (start.weekday() + i) % 7 < 5)
