# -*- coding: utf-8 -*-
"""`payai.desk.case` — one row per record a person pointed at — and
`payai.desk.usage`, the count behind the monthly limit.

WRITTEN BY THE SERVER ONLY. Staff hold no access line here: rows are made and
read through `payai.desk`, which always looks them up by the caller's own id.
The one `sudo()` (`_mine`), the row lock and the counting SQL below are that
bookkeeping and nothing else; no business record is ever read through them.
"""
import json
import random
import time

from psycopg2 import OperationalError, errorcodes

from odoo import api, fields, models

STATES = [
    ('looking', 'Looking'),
    ('answered', 'Answered'),
    ('setup', 'Needs a set-up change'),
    ('other', 'Passed to PayAI'),
    ('unsure', 'Not sure'),
    ('solved', 'Solved'),
    ('unsolved', 'Not solved'),
    ('ticket', 'Ticket added'),
]

#: How often a count is tried again when others count at the same moment.
TRIES = 20


class PayaiDeskCase(models.Model):
    _name = 'payai.desk.case'
    _description = 'PayAI Desk case'
    _order = 'id desc'
    _rec_name = 'subject_title'

    user_id = fields.Many2one('res.users', string='Asked by', required=True,
                              index=True, ondelete='cascade')
    company_id = fields.Many2one('res.company', string='Company', required=True,
                                 index=True)
    res_model = fields.Char(string='Kind of record', required=True)
    res_id = fields.Integer(string='Record number', required=True)
    subject_title = fields.Char(string='Record')
    question = fields.Text(string='Question')
    state = fields.Selection(STATES, string='Status', required=True,
                             default='looking', index=True)
    answer_json = fields.Text(string='Answer')
    tried_json = fields.Text(string='Already tried')
    # D7/D8: the full reason and the fix, for the Payobook support team. Closed
    # to every login, administrators included: only the server's own code may
    # read it, and the only method that does is `payai.desk._support_note`.
    support_json = fields.Text(string='Support note', groups=fields.NO_ACCESS, copy=False)
    model_used = fields.Char(string='AI model')
    ai_calls = fields.Integer(string='AI questions')
    tokens_in = fields.Integer(string='AI words read')
    tokens_out = fields.Integer(string='AI words written')
    ticket_ref = fields.Char(string='Ticket')

    @api.model
    def _mine(self, domain, uid=None):
        """The newest case of ONE person that fits, or an empty set. The only way
        this module reads cases with sudo (S7): the person is always part of it."""
        return self.sudo().search([('user_id', '=', uid or self.env.uid), *domain], limit=1)

    @api.model
    def _own(self, case_id, uid=None):
        """A person's own case, or an empty set."""
        case_id = case_id if type(case_id) in (int, str) else 0
        try:
            case_id = int(case_id)
        except ValueError:
            case_id = 0
        if not 0 < case_id < 2 ** 31:
            return self.browse()
        return self._mine([('id', '=', case_id)], uid)

    @api.model
    def _ticket_of(self, model, res_id):
        """The number of the last ticket the CALLER raised about this record, or
        ''. Never says that somebody else raised one."""
        return self._mine([('res_model', '=', model), ('res_id', '=', res_id),
                           ('ticket_ref', '!=', False)]).ticket_ref or ''

    def _lock(self):
        """Hold this case until the rpc ends. Questions on one case wait here for
        each other; one that waited is run again by the server from the start,
        BEFORE it has asked the AI anything. (`lock_for_update` does not wait.)"""
        self.ensure_one()
        self.env.cr.execute('SELECT id FROM payai_desk_case WHERE id = %s FOR UPDATE',
                            [self.id], log_exceptions=False)

    def _count(self, usage):
        self.ensure_one()
        self.write({'ai_calls': self.ai_calls + 1,
                    'tokens_in': self.tokens_in + int(usage.get('tokens_in') or 0),
                    'tokens_out': self.tokens_out + int(usage.get('tokens_out') or 0)})

    def _load(self, field, empty):
        self.ensure_one()
        try:
            data = json.loads(self[field] or 'null')
        except (TypeError, ValueError):
            data = None
        return data if isinstance(data, type(empty)) else empty


class PayaiDeskUsage(models.Model):
    _name = 'payai.desk.usage'
    _description = 'PayAI Desk monthly count'
    _rec_name = 'month'

    user_id = fields.Many2one('res.users', string='Person', required=True,
                              index=True, ondelete='cascade')
    company_id = fields.Many2one('res.company', string='Company', required=True,
                                 index=True, ondelete='cascade')
    month = fields.Char(string='Month', required=True)
    used = fields.Integer(string='AI questions')

    _one_row = models.Constraint('UNIQUE(user_id, company_id, month)')

    @api.model
    def _month(self):
        """'2026-12' on the company's own calendar."""
        zone = self.env.company.partner_id.tz or 'UTC'
        now = fields.Datetime.context_timestamp(
            self.with_context(tz=zone), fields.Datetime.now())
        return now.strftime('%Y-%m')

    @api.model
    def _run(self, query, **params):
        """One counting statement on the CALLER'S OWN row for the current company
        (the record's: `payai.desk._in`), S7, in its own short transaction: the
        count is saved before the AI is called and every other request sees it.
        The database locks that row, so questions asked at the same moment are
        counted one after the other."""
        params.update(uid=self.env.uid, company=self.env.company.id, month=self._month())
        for attempt in range(TRIES):
            try:
                with self.env.registry.cursor() as cr:
                    cr.execute(query, params, log_exceptions=False)
                    row = cr.fetchone()
                return row[0] if row else None
            except OperationalError as error:
                if error.pgcode not in (errorcodes.SERIALIZATION_FAILURE,
                                        errorcodes.DEADLOCK_DETECTED) or attempt == TRIES - 1:
                    raise
                time.sleep(random.uniform(0.005, 0.05))

    @api.model
    def _used(self):
        """AI calls the caller made this month, in this company."""
        return self._run("""
            SELECT used FROM payai_desk_usage
             WHERE user_id = %(uid)s AND company_id = %(company)s
               AND month = %(month)s""") or 0

    @api.model
    def _reserve(self, limit):
        """Take one AI call BEFORE it is made: the new count, or None when the
        month is used up. The limit is hard, however many ask at once."""
        return self._run("""
            INSERT INTO payai_desk_usage (user_id, company_id, month, used)
                 VALUES (%(uid)s, %(company)s, %(month)s, 1)
            ON CONFLICT (user_id, company_id, month) DO UPDATE SET used = payai_desk_usage.used + 1
                  WHERE %(limit)s = 0 OR payai_desk_usage.used < %(limit)s
            RETURNING used""", limit=limit)

    @api.model
    def _give_back(self):
        """The AI did not answer: the reserved call is not counted."""
        self._run("""
            UPDATE payai_desk_usage SET used = GREATEST(used - 1, 0)
             WHERE user_id = %(uid)s AND company_id = %(company)s
               AND month = %(month)s RETURNING used""")
