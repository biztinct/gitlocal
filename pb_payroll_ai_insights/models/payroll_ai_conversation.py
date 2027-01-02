# -*- coding: utf-8 -*-
"""The chat session — its messages, and the redaction table that rides with it.

TWO THINGS LEARNOS PHASE 6 PUT HERE
-----------------------------------
1. **The per-conversation redaction mapping.** Until Phase 6 the placeholder
   table was built from scratch for every question, so a name restored into
   turn 2's answer was unrecognisable in turn 3's history and went back out to
   the provider in full. The mapping now lives on the conversation row, which
   is the only place with exactly the right lifetime.
2. **The voice seam.** `rpc_transcribe_voice` replaces `rpc_send_voice_message`
   and does strictly less: it transcribes and RETURNS THE TEXT. It cannot send
   anything, and that is a property of the method rather than a promise about
   it — see the comment on the method and `tests/test_egress.py::test_04b`.

RETENTION OF THE MAPPING, stated where the mechanism is (the ledger's standing
rule) rather than only in a report:

  * it is a JSON object of `{"[person-N]": "<name as stored>"}` on the
    conversation row, and it contains no salary, no id and no contact detail —
    only the association "this conversation talked about this person";
  * it is deleted with the conversation (an ordinary column, so `unlink`
    takes it) and by `action_clear`, which deleting a past chat runs first:
    clearing the messages that the placeholders refer to and keeping the table
    that decodes them would be keeping the worse half. ("Clear chat" in the
    window deletes nothing: it starts a new chat, and the old one, mapping
    included, stays in its owner's Past chats until they delete it there);
  * it is capped at `MAP_CAP` people. Past that the LOWEST-numbered (the
    earliest, whose turns have long scrolled away) are dropped. A placeholder
    whose entry is gone restores to itself — `restore_names` leaves an unknown
    number exactly as the model wrote it — so the reader's failure mode is a
    visible `[person-3]`, never somebody else's name.
    **THE EGRESS SIDE OF THE CAP, stated because it is a real residual:** a
    dropped person is no longer matchable, so if their name is still sitting in
    a history turn that scrolls into the next prompt, it goes out in full — the
    same state the whole conversation was in before Phase 6. It needs a
    four-hundred-person conversation to happen, and the alternative (an
    unbounded column) is worse, but it is not nothing;
  * (closed by PAYAIPRIVACY, 29 Dec 2026) a PayAI MANAGER used to read it:
    `rule_conversation_manager` gave that group every conversation, and the
    mapping is a column on the conversation, so it rode along — a list of who
    a colleague discussed with PayAI. The global owner rule now holds every
    conversation to the person it belongs to;
  * there is no cron. A mapping with no conversation cannot exist, so a
    sweeper would have nothing to sweep; conversations themselves have never
    had a retention policy in this module and giving one to their side-table
    alone would be theatre.
"""

from odoo import models, fields, api, _
from odoo.exceptions import AccessError, ConcurrencyError, UserError
import json
import logging
import re

from .ai_redaction import _PERSON_RE
from .payroll_ai_consent import VOICE_FLAG, flag_on

# How many messages a chat shows when it is opened.
HISTORY_LIMIT = 200
# Advisory-lock namespace for "one first conversation per person".
_SESSION_LOCK = 0x50414941  # 'PAIA'

_logger = logging.getLogger(__name__)

# How many people one conversation may carry placeholders for. Four hundred is
# far past any real chat and small enough that the column stays a few KB.
MAP_CAP = 400

# THE CEILING ON ONE RECORDING, IN BASE64 CHARACTERS, CHECKED BEFORE A BYTE IS
# DECODED. The browser stops at sixty seconds, and the browser is not the
# control: this endpoint is reachable by RPC from anything holding a session,
# so a caller can post a gigabyte of "audio" and make this worker decode it
# into memory before any of our own code looks at it. Eight megabytes of base64
# is about six of audio — several minutes of speech in Opus, and far past what
# a held button produces.
MAX_AUDIO_B64 = 8 * 1024 * 1024

# ONECHAT OC3 — WHAT THE BROWSER MAY SAY IT RECORDED. Chrome and Firefox record
# WebM/Opus, Safari and iOS record MP4; the file name the speech service sees
# follows the real type (it reads the container from the name). Anything else
# is refused with a plain sentence — the name is never built from client text.
VOICE_FILES = {
    'audio/webm': 'voice.webm',
    'audio/mp4': 'voice.mp4',
    'audio/ogg': 'voice.ogg',
}

# The two recognition languages. None (the default) means "let the service
# tell": the provider then gets NO language argument at all (ledger OC15).
VOICE_LANGS = ('en', 'vi')

# The hint the speech service is given, in the helper's language: product
# NOUNS only. Never a person's name (the hint goes out with every recording),
# and never a decision verb — a hint that says "approve" makes the service
# more likely to hear "approve" in noise (ledger OC14).
VOICE_VOCAB = {
    'en': 'Payobook, pay run, payslip, pay scheme, overtime, BHXH, BHYT, BHTN',
    'vi': 'Payobook, đợt lương, phiếu lương, chương trình lương, tăng ca, BHXH, BHYT, BHTN',
}

# ONECHAT OC1 — THE MARKER. Every turn the one helper chat shows that did NOT
# come from PayAI (a guide answer, Explain this screen, a practice turn, a
# choice, a miss, the capability card, small talk, a short note) is recorded
# in the person's conversation as ONE assistant row carrying this intent and
# an AUTHORED label — never the question, never client text (ledger OC-R2).
# Two things depend on it: the thread survives a reload, and PayAI's "last
# thing I showed you" rule (`runner._is_latest`) stays true — a guide answer
# after a plan means a spoken "go ahead" no longer confirms that plan
# (ledger OC-R3). The marker carries no `task_id`, so it can never make an old
# plan "latest".
HELPER_NOTE = 'helper_note'
# CHATFOLLOW — a report asked for in the chat (pb_payai_reports) leaves its two
# turns here so they are still there after a reload. They are the report
# page's record, not PayAI's own answers: like the helper's markers they are
# never part of the history handed to the model.
REPORT_TURN = 'payai_report'
NOTE_KINDS = ('guide', 'composed', 'explain', 'practice', 'choose', 'miss',
              'capability', 'note', 'smalltalk')
#: Kinds whose key is a chrome string (one of the router's own sentences).
_CHROME_KINDS = ('choose', 'miss', 'note', 'smalltalk')
_SLUG = re.compile(r'^[a-z0-9_]{1,64}$')


class PayrollAIConversation(models.Model):
    """Chat conversation model for PayAI — persists chat sessions with chart history."""

    _name = 'payroll.ai.conversation'
    _description = 'PayAI Conversation'
    _order = 'create_date desc'

    name = fields.Char(
        string='Session Name',
        default=lambda self: _('PayAI Chat'),
        required=True,
    )

    user_id = fields.Many2one(
        'res.users',
        string='User',
        default=lambda self: self.env.user,
        required=True,
    )

    message_ids = fields.One2many(
        'payroll.ai.message',
        'conversation_id',
        string='Messages',
    )

    state = fields.Selection([
        ('active', 'Active'),
        ('archived', 'Archived'),
    ], default='active', string='Status')

    message_count = fields.Integer(
        compute='_compute_message_count',
        string='Messages',
    )

    # ADDITIVE COLUMN, and that is the whole migration story: a new nullable
    # Text field on an existing model plus one new model
    # (`payroll.ai.consent`). Odoo's own schema update creates both on `-u`;
    # there is nothing to carry, nothing to rename and nothing to back-fill —
    # an existing conversation simply starts with an empty mapping, which is
    # exactly the Phase-5 behaviour it already had. No pre-migrate script.
    redaction_map = fields.Text(
        string='Redaction map',
        help="JSON: which placeholder stands for which person in this "
             "conversation. Never leaves the server; see the retention note "
             "at the top of this file.",
    )

    @api.depends('message_ids')
    def _compute_message_count(self):
        for rec in self:
            rec.message_count = len(rec.message_ids)

    # ------------------------------------------------ PAYAIPRIVACY: the owner
    def _is_owner(self):
        """This conversation is the caller's own (or the server is asking)."""
        self.ensure_one()
        # The owner is read as the server: the record rules hide somebody
        # else's conversation, and reading a field of a hidden record raises
        # an access error that names the record — where this must simply
        # answer "not yours".
        return self.env.su or self.sudo().user_id.id == self.env.uid

    def _check_owner(self):
        """A chat holds answers about pay. Nobody else opens it, adds to it
        or clears it — not a PayAI Manager either. The record rules say the
        same (`rule_payai_conversation_owner`, `rule_payai_message_owner`);
        this says it again at each door, so a door never depends on a rule
        alone."""
        for conv in self:
            if not conv._is_owner():
                raise AccessError(_('That conversation belongs to somebody else.'))

    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.su:
            for vals in vals_list:
                if vals.get('user_id') and int(vals['user_id']) != self.env.uid:
                    raise AccessError(_('A conversation is started by the person it belongs to.'))
        return super().create(vals_list)

    def write(self, vals):
        # Handing a conversation to somebody else would plant a whole chat,
        # made-up answers included, in that person's PayAI.
        if 'user_id' in vals and not self.env.su and any(
                conv.user_id.id != vals['user_id'] for conv in self):
            raise AccessError(_('A conversation cannot be given to somebody else.'))
        return super().write(vals)

    @api.model
    def get_or_create_session(self, user_id=None):
        """Get active session for user or create new one.

        PAYAIPRIVACY — `user_id` is honoured for the server only. A browser
        that names somebody else gets its own conversation: before this, the
        call told the caller whether that person had an open chat."""
        if not self.env.su:
            user_id = self.env.uid
        user_id = user_id or self.env.user.id
        session = self._active_session(user_id)
        if session:
            return session

        # First conversation for this person. The helper asks for its status
        # and its history at the same moment, and each request used to make
        # its own conversation: the markers went to one, a reload read the
        # other (empty) one, and the person's earlier answers were gone.
        # One creator at a time per person:
        self.env.cr.execute(
            "SELECT pg_advisory_xact_lock(%s, %s)", (_SESSION_LOCK, int(user_id)))
        # The lock is held until the winner commits, but this transaction's
        # snapshot (REPEATABLE READ) predates that commit and cannot see the
        # winner's row. Look with a fresh cursor; if a conversation is there,
        # have the request retried — the retry finds it in the search above.
        # (Named `fresh`, never `cr`: `_()` below looks for a local of that
        # name to find the reader's language when there is no web request,
        # and would pick up this one after it has been closed.)
        with self.env.registry.cursor() as fresh:
            fresh.execute(
                "SELECT 1 FROM payroll_ai_conversation "
                "WHERE user_id = %s AND state = 'active' LIMIT 1", (int(user_id),))
            taken = fresh.fetchone()
        if taken and not self._active_session(user_id):
            raise ConcurrencyError("PayAI conversation created concurrently")
        return self.create({
            'name': _('PayAI Chat'),
            'user_id': user_id,
        })

    @api.model
    def _active_session(self, user_id):
        """The person's active conversation. Where an earlier race left two
        (see `get_or_create_session`), the one that holds messages wins over
        its empty twin, so the answers already given come back."""
        sessions = self.search([
            ('user_id', '=', user_id),
            ('state', '=', 'active'),
        ], limit=5, order='create_date desc, id desc')
        if len(sessions) > 1:
            for session in sessions:
                if session.message_ids:
                    return session
        return sessions[:1]

    @api.private
    def add_message(self, role, content, chart_config=None, insights=None, intent=None,
                    card=None):
        """Add a message to the conversation.

        `card` (PAYAI P1) is the command card an answer carries — its own
        column, never `chart_config`, which feeds the chart renderer and
        pin-to-dashboard.

        PAYAIPRIVACY — server code only (`@api.private`), and only into the
        caller's own conversation: as a public method it took a conversation
        id from the browser and wrote an "assistant" row into it.
        """
        self.ensure_one()
        self._check_owner()
        return self.env['payroll.ai.message'].create({
            'conversation_id': self.id,
            'role': role,
            'content': content,
            'chart_config': json.dumps(chart_config) if chart_config else False,
            'insights': json.dumps(insights) if insights else False,
            'intent': intent or False,
            'card': json.dumps(card, default=str) if card else False,
        })

    def get_history(self, limit=20, skip_intents=()):
        """Get conversation history as list of dicts.

        `skip_intents` (ONECHAT OC1): leave these rows out BEFORE the limit is
        applied — `rpc_send_message` builds the model's history without the
        helper's markers, so a marker never takes the place of a real turn and
        never reaches the model."""
        self.ensure_one()
        self._check_owner()
        messages = self.message_ids
        if skip_intents:
            messages = messages.filtered(lambda m: (m.intent or '') not in skip_intents)
        messages = messages.sorted('create_date')[-limit:]
        return [
            {
                # the row's own number, so the browser can name a message
                # ("explain the chart of THIS answer"); every call that takes
                # it checks again that the chat is the caller's own
                'id': msg.id,
                **msg._history_extras(),
                'role': msg.role,
                'content': msg.content,
                'chart': json.loads(msg.chart_config) if msg.chart_config else None,
                'insights': json.loads(msg.insights) if msg.insights else [],
                # Stored times are UTC. Without the "Z" a browser reads the
                # digits as its own local time and shows the wrong hour.
                'timestamp': (msg.create_date.isoformat() + 'Z') if msg.create_date else '',
                'intent': msg.intent or '',
                'card': msg._card_dict(),
            }
            for msg in messages
        ]

    def action_clear(self):
        """Clear all messages in conversation — and the table that decodes them.

        Keeping the mapping across a clear would leave the one part of the
        conversation that names real people standing after the part that
        mentioned them is gone.
        """
        self.ensure_one()
        self._check_owner()
        self.message_ids.unlink()
        self.write({'redaction_map': False})
        return True

    # ------------------------------------------------ the redaction mapping
    @api.private
    def load_redaction_map(self):
        """`{placeholder: name}` for this conversation, or `{}`.

        Total on every shape. The column is written by `store_redaction_map`
        alone, but a hand edit or a half-finished migration must degrade to
        "no mapping yet" — which is Phase 5's behaviour — rather than to a
        traceback in the middle of somebody's question.

        PAYAIPRIVACY — server code only: the mapping names real people.
        """
        self.ensure_one()
        self._check_owner()
        try:
            data = json.loads(self.redaction_map or '{}')
        except (TypeError, ValueError):
            return {}
        if not isinstance(data, dict):
            return {}
        return {k: v for k, v in data.items()
                if isinstance(k, str) and isinstance(v, str)
                and _PERSON_RE.fullmatch(k)}

    @api.private
    def store_redaction_map(self, mapping):
        """Persist the extended mapping, capped, without a write when nothing
        changed (a knowledge question extends nothing, and a write per turn
        would touch `write_date` on every conversation for no reason)."""
        self.ensure_one()
        self._check_owner()
        mapping = {k: v for k, v in (mapping or {}).items()
                   if isinstance(k, str) and isinstance(v, str)
                   and _PERSON_RE.fullmatch(k)}
        if len(mapping) > MAP_CAP:
            keep = sorted(mapping,
                          key=lambda k: int(_PERSON_RE.fullmatch(k).group(1)),
                          reverse=True)[:MAP_CAP]
            mapping = {k: mapping[k] for k in keep}
        blob = json.dumps(mapping, ensure_ascii=False) if mapping else False
        if (self.redaction_map or False) != blob:
            self.write({'redaction_map': blob})
        return True

    # --------------------------------------------------- CLEANWIN: past chats
    @api.private
    @api.model
    def _start_chat(self):
        """A clean conversation for the caller, always a new row: two windows
        given the same empty chat would mix their questions and the names
        each of them mentioned. The chats before are not touched (one of them
        may be waiting for its answer right now, in another window).

        Rows nobody ever used are removed here after two days."""
        self.env.cr.execute("""
            SELECT c.id FROM payroll_ai_conversation c
             WHERE c.user_id = %s AND c.create_date < (now() AT TIME ZONE 'utc') - INTERVAL '2 days'
               AND NOT EXISTS (SELECT 1 FROM payroll_ai_message m WHERE m.conversation_id = c.id)
             LIMIT 100 FOR UPDATE OF c SKIP LOCKED""", [self.env.uid])
        self.browse([row[0] for row in self.env.cr.fetchall()]).unlink()
        return self.create({'name': _('PayAI Chat'), 'user_id': self.env.uid})

    @api.private
    @api.model
    def _past_chat(self, chat_id):
        """The caller's own chat with exactly this number, or AccessError.
        Strict, because one of its callers deletes: True is not chat 1."""
        if type(chat_id) is not int or chat_id <= 0:
            raise AccessError(_('That conversation belongs to somebody else.'))
        return self._own_session(chat_id)

    @api.private
    @api.model
    def _past_chats(self, search='', limit=50):
        """`(rows, more)` — the caller's own chats that hold something, the
        latest first. The title is the first thing the person asked; a chat of
        guide answers only is named after the first of them."""
        self.check_access('read')
        self.env['payroll.ai.message'].check_access('read')
        self.env['payroll.ai.message'].flush_model()
        self.flush_model()
        find, params = '', [self.env.uid]
        words = ' '.join(search.split())[:80] if isinstance(search, str) else ''
        if words:
            like = '%' + re.sub(r'([\\%_])', r'\\\1', words) + '%'
            find = ("AND EXISTS (SELECT 1 FROM payroll_ai_message f WHERE f.conversation_id = c.id "
                    "AND f.role = 'user' AND f.content ILIKE %s)")
            params.append(like)
        # The owner is in the query itself: raw SQL passes no record rule.
        self.env.cr.execute("""
            SELECT c.id, last.at, COALESCE(asked.content, first.content, '')
              FROM payroll_ai_conversation c
              JOIN LATERAL (SELECT MAX(m.create_date) AS at FROM payroll_ai_message m
                             WHERE m.conversation_id = c.id) last ON last.at IS NOT NULL
              LEFT JOIN LATERAL (SELECT m.content FROM payroll_ai_message m
                             WHERE m.conversation_id = c.id AND m.role = 'user'
                             ORDER BY m.create_date, m.id LIMIT 1) asked ON TRUE
              LEFT JOIN LATERAL (SELECT m.content FROM payroll_ai_message m
                             WHERE m.conversation_id = c.id
                             ORDER BY m.create_date, m.id LIMIT 1) first ON TRUE
             WHERE c.user_id = %s """ + find + """
             ORDER BY last.at DESC, c.id DESC LIMIT %s""", params + [limit + 1])
        found = self.env.cr.fetchall()
        rows = []
        for conv_id, at, text in found[:limit]:
            title = ' '.join((text or '').split()) or _('PayAI Chat')
            rows.append({'id': conv_id, 'at': at.isoformat() + 'Z',
                         'title': title if len(title) <= 90 else title[:89].rstrip() + '…'})
        return rows, len(found) > limit

    # --- RPC methods called from frontend ---

    @api.model
    def rpc_start_chat(self):
        """The window was opened, or "Clear chat" was pressed: a clean chat.
        Nothing is deleted. `last` is the chat to offer as "Go back to your
        last chat", or False."""
        session = self._start_chat()
        rows, _more = self._past_chats(limit=1)
        return {'session_id': session.id, 'last': rows[0] if rows else False}

    @api.model
    def rpc_past_chats(self, search=''):
        """The caller's own past chats: `{chats: [{id, title, at}], more}`.
        `search` looks in what the person asked."""
        rows, more = self._past_chats(search)
        return {'chats': rows, 'more': more}

    @api.model
    def rpc_open_chat(self, chat_id):
        """One past chat, to read and go on with. Somebody else's, or one that
        is gone, is refused (never swapped for another chat)."""
        session = self._past_chat(chat_id)
        return {'session_id': session.id, 'messages': session.get_history(limit=HISTORY_LIMIT)}

    @api.model
    def rpc_delete_chat(self, chat_id):
        """Delete one past chat for good. `action_clear` first: it also stops
        the plans still waiting in it and drops the name mapping."""
        session = self._past_chat(chat_id)
        session.action_clear()
        session.unlink()
        return True

    @api.model
    def rpc_send_message(self, message, session_id=None, screen=None, resolve=None):
        """
        RPC endpoint for the chat widget.

        Args:
            message (str): User's message
            session_id (int): Optional session ID to continue conversation
            resolve (dict): PAYAI P1 — a chip / follow-up answering a PayAI
                card: `{task_id, slot, value, action?}`. Passed to the engine
                untouched; the command path validates every part of it.

        Returns:
            dict: AI response with chart config
        """
        # Get or create session. PAYAIPRIVACY — an id that names nothing (a
        # stale tab, a cleared chat) OR somebody else's conversation gets the
        # caller's own: the message is never written into another person's
        # chat, and the caller is not told whose id it was.
        session = self._session_or_own(session_id)

        # Save user message
        session.add_message('user', message)

        # Get conversation history — without the helper's markers (ONECHAT
        # OC1): what reaches the model is exactly what it was before them.
        history = session.get_history(limit=10, skip_intents=(HELPER_NOTE, REPORT_TURN))

        # Process through AI engine.
        #
        # `conversation_id` is what lets the engine load, extend and save this
        # conversation's redaction mapping — the Phase 6 closure of the
        # prior-turn-names residual. It is an id and not a recordset because
        # `process_message` is an `@api.model` entry point that other callers
        # reach with no session at all.
        engine = self.env['payroll.ai.engine']
        result = engine.process_message(
            message,
            conversation_history=history[:-1],  # Exclude the message we just added
            context={'user_id': self.env.user.id, 'screen': screen,
                     'conversation_id': session.id,
                     'payai_resolve': resolve if isinstance(resolve, dict) else None},
        )

        # Save assistant response
        saved = session.add_message(
            'assistant',
            result.get('response', ''),
            chart_config=result.get('chart'),
            insights=result.get('insights'),
            intent=result.get('intent'),
            card=result.get('card'),
        )

        return {
            'session_id': session.id,
            'message_id': saved.id,
            'response': result.get('response', ''),
            'chart': result.get('chart'),
            'insights': result.get('insights', []),
            'follow_up_questions': result.get('follow_up_questions', []),
            'intent': result.get('intent', ''),
            'drilldown_model': result.get('drilldown_model', ''),
            'drilldown_kind': result.get('drilldown_kind', ''),
            'drilldown_keys': result.get('drilldown_keys') or {},
            'action': result.get('action'),
            'card': result.get('card'),
        }

    # ------------------------------------------------------------------
    # ONECHAT OC1 — ONE CONVERSATION
    # ------------------------------------------------------------------
    @api.model
    def _session_or_own(self, session_id=None):
        """The caller's conversation `session_id`; without an id their active
        one. CLEANWIN — an id that is gone (deleted in another window) or not
        theirs gets a clean chat: the question must not land in the middle of
        another of their chats."""
        try:
            session = self.browse(int(session_id)).exists() if session_id else self.browse()
        except (TypeError, ValueError):
            session = self.browse()
        if not session or not session._is_owner():
            session = self._start_chat() if session_id else self.get_or_create_session()
        return session

    @api.model
    def _own_session(self, session_id=None):
        """The caller's OWN conversation, or AccessError.

        A marker written on a colleague's conversation would change THAT
        person's "last thing I showed you" — so this door checks the owner
        itself, and says no in plain words. No id → the caller's active
        conversation."""
        if not session_id:
            return self.get_or_create_session()
        try:
            session = self.browse(int(session_id)).exists()
        except (TypeError, ValueError):
            session = self.browse()
        if not session or not session._is_owner():
            raise AccessError(_('That conversation belongs to somebody else.'))
        return session

    @api.model
    def _note_label(self, kind, key, screen_key=None):
        """The AUTHORED words a marker carries, in the reader's language
        (`env.lang`), or None when `key` names nothing of that kind. Looked up
        in the content plane by key — the client sends a key, never words."""
        Content = self.env['learn.content']
        lang = self.env.lang or 'en_US'

        def text(pair):
            if not pair:
                return ''
            if isinstance(pair, str):
                return pair
            return pair.get('vi' if lang.startswith('vi') else 'en') or pair.get('en') or ''

        if kind == 'guide':
            if key and key.startswith('column:'):
                col_key = key.split(':', 1)[1]
                column = next((c for c in Content.columns() if c['key'] == col_key), None)
                return text(column['label']) if column else None
            intent = Content.intent(key) if key else None
            return text(intent['label']) if intent else None
        if kind == 'composed':
            return Content.chrome_text('composedAnswer', lang) if not key else None
        if kind == 'explain':
            screen = Content.screen((key or '').split(':', 1)[-1])
            if not screen:
                return None
            return '%s: %s' % (Content.chrome_text('explainScreen', lang), text(screen['name']))
        if kind == 'practice':
            if not key:
                return Content.chrome_text('practiceMode', lang)
            scenario = Content.scenario(key)
            return text(scenario['name']) if scenario and not scenario.get('retired') else None
        if kind == 'capability':
            return Content.chrome_text('capTitle', lang) if not key else None
        if kind in _CHROME_KINDS:
            if not key or key not in Content.chrome():
                return None
            return Content.chrome_text(key, lang)
        return None

    @api.model
    def rpc_chart_bar(self, kind, key):
        """CHATLOOK — the people behind a clicked bar of a chat chart."""
        self.env['payroll.ai.engine']._check_payai_role()
        return self.env['payroll.data.query']._chart_bar(kind, key)

    @api.model
    def rpc_note_turn(self, session_id, kind, key=None, source_kind=None, screen_key=None):
        """Record one non-PayAI turn of the helper chat as a marker row.

        NO TEXT PARAMETER, on purpose (ledger OC-R2): the label is looked up
        here from the content plane by `key`, so a guide question — which the
        guide never stores — cannot reach the conversation through this door
        either, and nothing a browser types is ever written. `task_id` is
        never written from any argument: the card is built here."""
        session = self._own_session(session_id)
        if kind not in NOTE_KINDS:
            raise UserError(_('That note cannot be recorded.'))
        key = key if isinstance(key, str) and key else None
        if key is not None and (len(key) > 80 or not re.match(r'^[a-z0-9_:]+$', key, re.I)):
            raise UserError(_('That note cannot be recorded.'))
        for value in (source_kind, screen_key):
            if value is not None and value is not False and (
                    not isinstance(value, str) or not _SLUG.match(value)):
                raise UserError(_('That note cannot be recorded.'))
        if screen_key and not self.env['learn.content'].screen(screen_key):
            raise UserError(_('That note cannot be recorded.'))
        label = self._note_label(kind, key, screen_key)
        if not label:
            raise UserError(_('That note cannot be recorded.'))
        card = {'kind': kind, 'key': key or '', 'source_kind': source_kind or '',
                'screen_key': screen_key or ''}
        message = session.add_message('assistant', label, intent=HELPER_NOTE, card=card)
        return {'session_id': session.id, 'message_id': message.id}

    @api.model
    def rpc_helper_status(self, session_id=None):
        """Everything the helper chat needs on mount, in one call.

        `can_answer` — the assistant can answer at all here; `can_act` — PayAI
        may act (pb_payai_actions supplies it); `voice_go_ahead` — the
        company counts a spoken go-ahead (pb_payai_actions)."""
        try:
            session = self._own_session(session_id)
        except AccessError:
            session = self._start_chat()
        Helper = self.env['learn.helper']
        return {
            'session_id': session.id,
            'voice': self.rpc_voice_status(),
            'can_answer': bool(Helper._payai_available()),
            'can_act': bool(Helper._can_act()),
            'voice_go_ahead': False,
            'icon_url': self.env['payroll.ai.config'].rpc_get_ai_icon_url(),
        }

    @api.model
    def rpc_get_history(self, session_id=None):
        """RPC endpoint to get chat history (the caller's own, always).

        CLEANWIN — without an id: the last chat used, whichever that is. The
        full page asks this way."""
        last = [] if session_id else self._past_chats(limit=1)[0]
        session = self._session_or_own(last[0]['id'] if last else session_id)

        return {
            'session_id': session.id,
            'messages': session.get_history(limit=HISTORY_LIMIT),
        }

    @api.model
    def rpc_clear_history(self, session_id=None):
        """RPC endpoint to clear chat history (the caller's own, never
        somebody else's: a foreign id clears nothing)."""
        try:
            session = self.browse(int(session_id)).exists() if session_id else self.browse()
        except (TypeError, ValueError):
            session = self.browse()
        if session and session._is_owner():
            session.action_clear()
        return True

    # ------------------------------------------------------------------
    # VOICE
    #
    # THE SHAPE OF THIS SEAM IS THE CONTROL. `rpc_send_voice_message` used to
    # decode the audio, transcribe it, and CALL `rpc_send_message` with
    # whatever came back — so a mis-heard sentence went to a language model
    # before the person who said it had seen it, and a person who mumbled a
    # colleague's salary into a hot microphone found out afterwards.
    #
    # It is replaced, not patched, by a method that transcribes and returns.
    # There is no branch in it that sends, no flag that makes it send, and
    # nothing for a future edit to re-enable: sending is a second, separate
    # press by the learner on the ordinary send button, over the ordinary
    # `rpc_send_message` path, with the ordinary redaction. `test_egress`
    # asserts the absence structurally, and the negative control (calling
    # `rpc_send_message` from inside it) fails that test.
    # ------------------------------------------------------------------
    @api.model
    def rpc_voice_status(self):
        """What the drawer needs to decide whether to draw a microphone.

        THE BUTTON IS ABSENT, NOT DISABLED, when voice is unavailable. A
        disabled control with a tooltip is a promise the tenant never made and
        an explanation nobody asked for; on a database with no speech provider
        the honest interface has no microphone in it.

        `ask` is the one state where the button IS drawn and pressing it opens
        the consent card instead of the recorder.
        """
        Consent = self.env['payroll.ai.consent']
        # PAYAIPRIVACY — no PayAI role, no microphone (see the engine).
        role = self.env.su or self.env.user.has_group(
            'pb_payroll_ai_insights.group_payai_user')
        enabled = bool(role) and flag_on(self.env, VOICE_FLAG)
        state = Consent.voice_state()
        ready = self._speech_provider() is not None if enabled else False
        available = bool(enabled and ready)
        return {
            'available': available and state != 'declined',
            'ask': available and state == 'unset',
            'consent': state,
            # ONECHAT OC3 — so the More menu knows when "Use my voice" (after
            # a past "no") can actually give the person a microphone.
            'switch_on': bool(enabled),
            'provider_ready': bool(ready),
            # The service's hint words, so the browser can drop a transcript
            # that is only the hint echoed back on silence (ledger OC14).
            'vocab': dict(VOICE_VOCAB),
            # Server-rendered so it follows the READER's language through the
            # ordinary `_()` path — this module's copy contract since D1.
            #
            # NO CONSENT CARD COPY (owner ruling 2026-10-15): the "Send
            # recordings for transcription?" card and its Yes / No buttons are
            # gone from the drawer; the first tap on the microphone records
            # the agreement (`rpc_set_voice_consent`). `ask` stays in this
            # payload so the browser knows that first tap must save it — the
            # server gate in `rpc_transcribe_voice` is unchanged.
            'copy': {
                'tap_hint': _('Tap to speak'),
                'check_hint': _('This is what I heard. Edit it, then press send.'),
                'listen_label': _('Read answers aloud'),
                'failed': _('I could not turn that into text. Please try typing.'),
            },
        }

    @api.model
    def rpc_set_voice_consent(self, granted):
        """Record this user's answer to the card above. Asked once, either way."""
        return self.env['payroll.ai.consent'].set_voice(bool(granted))

    @api.model
    def _speech_provider(self):
        """The configured provider IF it can transcribe, else None.

        `get_provider` — the method `payroll.ai.config` actually has. What
        the voice path used to call was a factory name that never existed (not
        written out here: `tests/test_egress.py` greps this file for it), and
        the bare `except` around it turned that into a feature which answered
        "voice requires Whisper support" on every database forever. Repairing the lookup is switching
        an egress path ON, so it happens in the same change as the gate above
        and the audio residual written into ai_redaction.py.
        """
        try:
            config = self.env['payroll.ai.config'].get_active_config()
            if not config:
                return None
            provider = config.get_provider()
        except Exception as exc:                                # noqa: BLE001
            _logger.warning("PayAI voice: no usable provider (%s)", exc)
            return None
        return provider if hasattr(provider, 'transcribe_audio') else None

    @api.model
    def rpc_transcribe_voice(self, audio_base64, lang=None, mime=None):
        """Audio in, TEXT OUT. This method never sends a message.

        Both gates are re-asked here and not only in the browser: this is
        reachable over RPC from anything holding a session, so the tenant flag
        and the user's consent are checked on the server, in that order, before
        a single byte is decoded.

        ONECHAT OC3 — `lang` ('en' | 'vi', anything else = None) asks the
        service for one language; None lets it tell, and then NO language is
        passed at all (ledger OC15). `mime` names what the browser recorded;
        only the types in VOICE_FILES are accepted, and the file name the
        service sees comes from that table, never from the caller.
        """
        # PAYAIPRIVACY — a recording goes to the company's speech service on
        # the company's account: only for a person who holds the PayAI role.
        self.env['payroll.ai.engine']._check_payai_role()
        Consent = self.env['payroll.ai.consent']
        if not flag_on(self.env, VOICE_FLAG):
            return {'error': _('Voice input is switched off for this database.')}
        if not Consent.voice_granted():
            return {'error': _('Voice input needs your agreement first.')}

        provider = self._speech_provider()
        if provider is None:
            return {'error': _('No speech service is set up here.')}

        # THE CEILING FIRST. Measuring the string we were handed costs
        # nothing; decoding it is what allocates.
        if not isinstance(audio_base64, str):
            return {'error': _('That recording did not arrive in one piece.')}
        if len(audio_base64) > MAX_AUDIO_B64:
            _logger.warning(
                "PayAI voice: refused a %d-character payload (ceiling %d)",
                len(audio_base64), MAX_AUDIO_B64)
            return {'error': _('That recording is too long. Try a shorter one.')}

        lang = lang if lang in VOICE_LANGS else None
        kind = str(mime or 'audio/webm').split(';')[0].strip().lower()
        filename = VOICE_FILES.get(kind)
        if not filename:
            return {'error': _('This kind of recording cannot be used here. Please try typing.')}

        import base64
        try:
            audio_bytes = base64.b64decode(audio_base64 or '')
        except Exception as exc:                                # noqa: BLE001
            _logger.error("PayAI voice: failed to decode audio: %s", exc)
            return {'error': _('That recording did not arrive in one piece.')}
        if not audio_bytes:
            return {'error': _('That recording was empty.')}

        # The hint follows the language asked for, else the reader's.
        hint_lang = lang or ('vi' if str(self.env.lang or '').startswith('vi') else 'en')
        options = {'filename': filename, 'prompt': VOICE_VOCAB[hint_lang]}
        if lang:
            # Only when asked: omitted, the service detects the language.
            options['language'] = lang
        try:
            text = provider.transcribe_audio(audio_bytes, **options)
        except Exception as exc:                                # noqa: BLE001
            # The provider's own words are not shown to the reader: an API
            # error string is not copy, and it can carry the request back.
            _logger.error("PayAI voice transcription failed: %s", exc)
            return {'error': _('I could not turn that into text. Please try typing.')}

        text = (text or '').strip()
        if not text:
            return {'error': _('I did not catch anything in that recording.')}
        # The transcript goes back to the person who spoke it. Nothing here
        # stores it, and nothing here sends it.
        return {'text': text[:2000]}


class PayrollAIMessage(models.Model):
    """Individual message in a PayAI conversation."""

    _name = 'payroll.ai.message'
    _description = 'PayAI Message'
    # a question and its answer are saved at the same moment: the row number settles the tie
    _order = 'create_date asc, id asc'

    conversation_id = fields.Many2one(
        'payroll.ai.conversation',
        string='Conversation',
        required=True,
        index=True,
        ondelete='cascade',
    )

    role = fields.Selection([
        ('user', 'User'),
        ('assistant', 'PayAI'),
        ('system', 'System'),
    ], string='Role', required=True)

    content = fields.Text(string='Content', required=True)

    chart_config = fields.Text(
        string='Chart Configuration',
        help='JSON Chart.js configuration for inline chart rendering',
    )

    insights = fields.Text(
        string='Insights',
        help='JSON list of insight strings',
    )

    intent = fields.Char(
        string='Intent',
        help='Classified intent: payroll_data, payroll_knowledge, general',
    )

    # PAYAI P1 — the command card this answer carried (JSON), so a reloaded
    # chat redraws it. Its own column: `chart_config` feeds the chart
    # renderer and pin-to-dashboard and must never hold anything else.
    card = fields.Text(
        string='PayAI card',
        help='JSON card for a PayAI command answer (open, show, refuse, ask).',
    )

    def write(self, vals):
        # PAYAIPRIVACY — a row stays in the chat it was said in. Moving one
        # would plant a made-up answer in somebody else's conversation.
        if 'conversation_id' in vals and not self.env.su and any(
                msg.conversation_id.id != vals['conversation_id'] for msg in self):
            raise AccessError(_('A message cannot be moved to another conversation.'))
        return super().write(vals)

    def _history_extras(self):
        """More keys for this row in `get_history`; other modules add theirs."""
        self.ensure_one()
        return {}

    def _card_dict(self):
        self.ensure_one()
        if not self.card:
            return None
        try:
            data = json.loads(self.card)
        except (TypeError, ValueError):
            return None
        return data if isinstance(data, dict) else None
