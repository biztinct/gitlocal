# Part of Payobook. See LICENSE file for full copyright and licensing details.
"""`/my/work/remote` — ask to work from another place, and follow it.

THE ROUTE IS THE GATE. The employee is re-resolved from the SESSION on every
request (`_ess_employee`); no route accepts an employee, a rules record or a
state from the request. A person no rules record covers is sent to `/my`
(GET and POST alike; nothing is written) — unless they already have
requests: then the page stays, new requests are closed (no form, plainly
said), and a waiting request can still be withdrawn (PORTAL3 P4 review). A
request reached by id is served only when it is the session's own; anything
else is a styled 404.

BUSY, NOT BROKEN. Two sends of one person at the same moment clash on
purpose (`pb.me.remote._rw_lock`); the loser's whole request is replayed by
the server's own retry loop. Only when the LAST try clashes too does the page
answer, with the form as typed and "Please try again" — never earlier, so the
normal retries are untouched.

EVERY POST: guard → savepoint → redirect with `?done=` on success, or the same
page again with the reason on failure. Never a traceback, never a 500.

NO JAVASCRIPT NEEDED. The form posts `action=send` or `action=check`; "Check"
draws the page again with the summary for what was typed (and the fields a
place abroad needs), writing nothing. The script only does the same in place.

The abroad ticks of the last approver are drawn by the deciding doors
themselves (the approvals inbox and `/my/team/approvals`) from the request's
own declaration (`pb.remote.work._approval_decision_inputs`, PORTAL3 P4).
"""

import logging

from odoo import http
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.http import request
from odoo.service.model import MAX_TRIES_ON_CONCURRENCY_FAILURE, PG_CONCURRENCY_EXCEPTIONS_TO_RETRY

from odoo.addons.pb_me_team.controllers.portal import PbMeTeamPortal

_logger = logging.getLogger(__name__)

#: `?done=` keys the page says a toast for (the template owns the words).
_DONE = ('sent', 'withdrawn', 'cancelled')
_REFUSED = (AccessError, UserError, ValidationError)


def _reason(exc):
    return str(exc.args[0] if exc.args else exc)


class PbRemoteWorkPortal(PbMeTeamPortal):

    # ------------------------------------------------------------ helpers
    def _rw_covered(self):
        """(employee, rules) for the session. The rules are empty when none
        cover the person; the employee is None when the page is not for
        them at all (no rules and no requests of their own)."""
        emp = self._ess_employee()
        if not emp:
            return None, None
        Me = request.env['pb.me.remote']
        pol = Me.policy_for(emp)
        if pol or Me.has_requests(emp):
            return emp, pol
        return None, None

    def _rw_last_try(self):
        """Count this try of the HTTP request; True on the server's last one
        (the request object lives across the server's retries)."""
        tries = getattr(request, '_pbrw_tries', 0) + 1
        request._pbrw_tries = tries
        return tries >= MAX_TRIES_ON_CONCURRENCY_FAILURE

    def _rw_busy_words(self):
        return request.env._("Many requests arrived at the same moment, so this was not "
                             "saved. Please try again.")

    def _rw_not_found(self):
        return request.render('pb_remote_work.portal_remote_missing',
                              {'page_name': 'work_remote'}, status=404)

    def _rw_render(self, emp, vals, draft=None, error=None, done=None, status=200):
        Me = request.env['pb.me.remote']
        values = Me.page(emp, vals, draft=draft)
        values.update({
            'page_name': 'work_remote',
            'error': error,
            'done': done if done in _DONE else None,
        })
        return request.render('pb_remote_work.portal_my_remote', values, status=status)

    # =============================================================== page
    @http.route(['/my/work/remote'], type='http', auth='user', website=True, methods=['GET'])
    def portal_my_remote(self, again=None, change=None, done=None, **kw):
        emp, pol = self._rw_covered()
        if not emp:
            return request.redirect('/my')
        Me = request.env['pb.me.remote']
        vals, draft = Me.form_values({}), None
        if not pol:
            # new requests are closed: only the list (and withdrawing)
            return self._rw_render(emp, vals, done=done)
        if change:
            draft = Me.own_request(emp, change)
            if not draft or draft.state != 'draft':
                return self._rw_not_found()
            vals = Me.copy_values(draft)
        elif again:
            source = Me.own_request(emp, again)
            if not source:
                return self._rw_not_found()
            vals = Me.copy_values(source)
        return self._rw_render(emp, vals, draft=draft, done=done)

    @http.route(['/my/work/remote'], type='http', auth='user', website=True, methods=['POST'])
    def portal_my_remote_post(self, **post):
        emp, pol = self._rw_covered()
        if not emp:
            return request.redirect('/my')
        Me = request.env['pb.me.remote']
        vals = Me.form_values(request.httprequest.form)
        draft = None
        if post.get('draft_id'):
            draft = Me.own_request(emp, post.get('draft_id'))
            if not draft or draft.state != 'draft':
                return self._rw_not_found()
        if not pol:
            return self._rw_render(emp, Me.form_values({}), error=request.env._(
                "New remote work requests are closed for you, so nothing was sent."))
        if (post.get('action') or '') != 'send':
            # "Check" (or Enter without the script): draw it again, write nothing
            return self._rw_render(emp, vals, draft=draft)
        last = self._rw_last_try()
        try:
            with request.env.cr.savepoint():
                Me.send(emp, vals, draft=draft)
        except _REFUSED as exc:
            _logger.info('pb_remote_work: a request was refused: %s', exc)
            return self._rw_render(emp, vals, draft=draft, error=_reason(exc))
        except PG_CONCURRENCY_EXCEPTIONS_TO_RETRY:
            if not last:
                raise       # the server's retry loop replays the whole request
            _logger.info('pb_remote_work: a send was still busy after the last try')
            return self._rw_render(emp, vals, draft=draft, error=self._rw_busy_words())
        return request.redirect('/my/work/remote?done=sent')

    def _rw_post(self, rec_id, fn, done):
        emp, pol = self._rw_covered()
        if not emp:
            return request.redirect('/my')
        Me = request.env['pb.me.remote']
        rec = Me.own_request(emp, rec_id)
        if not rec:
            return self._rw_not_found()
        last = self._rw_last_try()
        try:
            with request.env.cr.savepoint():
                fn(emp, rec)
        except _REFUSED as exc:
            _logger.info('pb_remote_work: %s on %s was refused: %s', done, rec.id, exc)
            return self._rw_render(emp, Me.form_values({}), error=_reason(exc))
        except PG_CONCURRENCY_EXCEPTIONS_TO_RETRY:
            if not last:
                raise
            return self._rw_render(emp, Me.form_values({}), error=self._rw_busy_words())
        return request.redirect('/my/work/remote?done=%s' % done)

    @http.route(['/my/work/remote/<int:rec_id>/withdraw'], type='http', auth='user',
                website=True, methods=['POST'])
    def portal_my_remote_withdraw(self, rec_id, **post):
        return self._rw_post(rec_id, request.env['pb.me.remote'].withdraw, 'withdrawn')

    @http.route(['/my/work/remote/<int:rec_id>/cancel'], type='http', auth='user',
                website=True, methods=['POST'])
    def portal_my_remote_cancel(self, rec_id, **post):
        return self._rw_post(rec_id, request.env['pb.me.remote'].cancel, 'cancelled')
