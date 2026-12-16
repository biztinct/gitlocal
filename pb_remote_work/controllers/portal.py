# Part of Payobook. See LICENSE file for full copyright and licensing details.
"""`/my/work/remote` — ask to work from another place, and follow it.

THE ROUTE IS THE GATE. The employee is re-resolved from the SESSION on every
request (`_ess_employee`); no route accepts an employee, a rules record or a
state from the request. A person no rules record covers is sent to `/my`
(GET and POST alike; nothing is written). A request reached by id is served
only when it is the session's own; anything else is a styled 404.

EVERY POST: guard → savepoint → redirect with `?done=` on success, or the same
page again with the reason on failure. Never a traceback, never a 500.

NO JAVASCRIPT NEEDED. The form posts `action=send` or `action=check`; "Check"
draws the page again with the summary for what was typed (and the fields a
place abroad needs), writing nothing. The script only does the same in place.

The manager pages' decision (`/my/team/approvals/<id>/decide`) also passes
the two abroad ticks to the approval engine (`approval_inputs`), which asks
the request before it records an approval.
"""

import logging

from odoo import http
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.http import request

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
        """(employee, rules) for the session, or (None, None)."""
        emp = self._ess_employee()
        if not emp:
            return None, None
        pol = request.env['pb.me.remote'].policy_for(emp)
        return (emp, pol) if pol else (None, None)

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
        if (post.get('action') or '') != 'send':
            # "Check" (or Enter without the script): draw it again, write nothing
            return self._rw_render(emp, vals, draft=draft)
        try:
            with request.env.cr.savepoint():
                Me.send(emp, vals, draft=draft)
        except _REFUSED as exc:
            _logger.info('pb_remote_work: a request was refused: %s', exc)
            return self._rw_render(emp, vals, draft=draft, error=_reason(exc))
        return request.redirect('/my/work/remote?done=sent')

    def _rw_post(self, rec_id, fn, done):
        emp, pol = self._rw_covered()
        if not emp:
            return request.redirect('/my')
        Me = request.env['pb.me.remote']
        rec = Me.own_request(emp, rec_id)
        if not rec:
            return self._rw_not_found()
        try:
            with request.env.cr.savepoint():
                fn(emp, rec)
        except _REFUSED as exc:
            _logger.info('pb_remote_work: %s on %s was refused: %s', done, rec.id, exc)
            return self._rw_render(emp, Me.form_values({}), error=_reason(exc))
        return request.redirect('/my/work/remote?done=%s' % done)

    @http.route(['/my/work/remote/<int:rec_id>/withdraw'], type='http', auth='user',
                website=True, methods=['POST'])
    def portal_my_remote_withdraw(self, rec_id, **post):
        return self._rw_post(rec_id, request.env['pb.me.remote'].withdraw, 'withdrawn')

    @http.route(['/my/work/remote/<int:rec_id>/cancel'], type='http', auth='user',
                website=True, methods=['POST'])
    def portal_my_remote_cancel(self, rec_id, **post):
        return self._rw_post(rec_id, request.env['pb.me.remote'].cancel, 'cancelled')

    # ====================================================== manager pages
    @http.route()
    def portal_my_team_decide(self, request_id, **post):
        """The two abroad ticks travel to the engine with the decision."""
        inputs = {key: post.get(key) for key in ('abroad_ok', 'equipment_ok') if post.get(key)}
        if inputs:
            request.update_context(approval_inputs=inputs)
        return super().portal_my_team_decide(request_id, **post)
