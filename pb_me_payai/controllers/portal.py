# -*- coding: utf-8 -*-
"""`/my/ask-policy` — PayAI for employees, answered from company policies.

THE ROUTE IS THE GATE (ledger T-R11). The employee is re-resolved from the
SESSION on every request; no route accepts an employee id. A person whose
company has not switched PayAI on, has no AI account, or has published no
policy is sent back to their home: they see nothing of it (E5).

"Ask HR" with the question filled in: a POST to `/my/ask-policy/ask-hr`
(the question travels in the form body, never in the address, so it is not
kept in browser history or server logs) draws Ask HR's own new-question form
with the subject and details written in. The form is still the person's to
read, change and send; nothing is sent for them. pb_ask_hr is not edited:
its own form helper is called.

Helpers carry the `_pbpa_` prefix: every portal controller of every module is
merged into ONE class.
"""
import logging

from odoo import http
from odoo.http import request

from odoo.addons.pb_ask_hr.controllers.portal import PbAskHrPortal

from ..models.policy_answer import MAX_QUESTION

_logger = logging.getLogger(__name__)


class PbMePayaiPortal(PbAskHrPortal):

    def _pbpa_ready(self, emp):
        try:
            return bool(emp) and request.env['pb.policy.answer']._ready_for(emp)
        except Exception:               # noqa: BLE001 — never a 500 on /my
            _logger.warning('pb_me_payai: readiness check failed', exc_info=True)
            return False

    def _pbpa_videos(self, result):
        env = request.env
        if not result or result['state'] not in (
                'answered', 'not_found', 'failed', 'limit_person', 'limit_company'):
            return []
        if 'pb.help.videos' not in env:
            return []
        try:
            with env.cr.savepoint(flush=False):
                return env['pb.help.videos']._offer(env.user, result['question'], role='employee')
        except Exception:
            # Optional help cannot roll back an answer or log the question.
            _logger.warning('Could not load help videos for this answer')
            return []

    def _pbpa_page(self, emp, result=None):
        docs = request.env['pb.policy.answer']._documents(emp)
        values = {
            'page_name': 'pbpa_ask',
            'policies': [d.name for d in docs if d.section_ids][:30],
            'result': result,
            'help_videos': self._pbpa_videos(result),
            'max_question': MAX_QUESTION,
        }
        return request.render('pb_me_payai.portal_ask_policy', values)

    # ------------------------------------------------------ home counter
    def _prepare_home_portal_values(self, counters):
        values = super()._prepare_home_portal_values(counters)
        if 'pbpa_count' in counters:
            values['pbpa_count'] = 1 if self._pbpa_ready(self._ess_employee()) else 0
        return values

    # ============================================================== page
    @http.route(['/my/ask-policy'], type='http', auth='user', website=True,
                methods=['GET'])
    def portal_ask_policy(self, **kw):
        emp = self._ess_employee()
        if not self._pbpa_ready(emp):
            return request.redirect('/my')
        return self._pbpa_page(emp)

    @http.route(['/my/ask-policy'], type='http', auth='user', website=True,
                methods=['POST'])
    def portal_ask_policy_post(self, **post):
        emp = self._ess_employee()
        if not self._pbpa_ready(emp):
            return request.redirect('/my')
        question = (post.get('question') or '').strip()[:MAX_QUESTION]
        try:
            result = request.env['pb.policy.answer'].ask(emp, question)
        except Exception:               # noqa: BLE001 — never a 500 on /my
            _logger.warning('pb_me_payai: a question failed', exc_info=True)
            result = {'state': 'failed', 'answer': '', 'sources': [],
                      'question': question}
        return self._pbpa_page(emp, result)

    # ===================================== Ask HR, with the question in it
    @http.route(['/my/ask-policy/ask-hr'], type='http', auth='user',
                website=True, methods=['POST'])
    def portal_ask_policy_to_hr(self, **post):
        if not self._ess_employee():
            return request.redirect('/my')
        question = (post.get('question') or '').strip()[:MAX_QUESTION]
        if not question:
            return request.redirect('/my/ask-hr/new?category=other')
        subject = question if len(question) <= 120 else question[:117].rstrip() + '...'
        return self._ask_hr_render_new({'category': 'other', 'subject': subject,
                                        'text': question})
