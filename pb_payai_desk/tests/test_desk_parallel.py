# -*- coding: utf-8 -*-
"""Questions asked at the same moment on one case, in real transactions: the
server runs a collided rpc again, and that must never pay for the AI twice."""
import threading
import time
from unittest.mock import patch

from odoo import api
from odoo.modules.registry import Registry
from odoo.service.model import retrying
from odoo.tests import BaseCase, get_db_name, tagged

from ..desk import registry as R

ASKS = 4


class SlowProvider:
    """Never sure, so every question also asks the hard model once."""

    def __init__(self):
        self.models = []

    def generate_json(self, messages, model=None, max_tokens=400):
        self.models.append(model)
        time.sleep(0.3)
        return {'text': '{"pick": "none", "sure": false}', 'tokens_in': 1, 'tokens_out': 1}


@tagged('post_install', '-at_install', 'payai_desk')
class TestDeskParallel(BaseCase):

    def setUp(self):
        super().setUp()
        self.registry = Registry(get_db_name())
        with self.registry.cursor() as cr:
            env = api.Environment(cr, api.SUPERUSER_ID, {})
            user = env.ref('base.user_admin')
            self.login_id = user.id
            self.case_id = env['payai.desk.case'].create({
                'user_id': user.id, 'company_id': user.company_id.id,
                'res_model': 'biz.approval.request', 'res_id': 1}).id
            cr.execute('SELECT id, used FROM payai_desk_usage WHERE user_id = %s', [self.login_id])
            self.before = dict(cr.fetchall())
        self.addCleanup(self.put_back)

    def put_back(self):
        with self.registry.cursor() as cr:
            cr.execute('DELETE FROM payai_desk_case WHERE id = %s', [self.case_id])
            cr.execute('DELETE FROM payai_desk_usage WHERE user_id = %s AND NOT id = ANY(%s)',
                       [self.login_id, list(self.before)])
            for row_id, used in self.before.items():
                cr.execute('UPDATE payai_desk_usage SET used = %s WHERE id = %s', [used, row_id])

    def test_one_question_is_paid_once(self):
        provider, start = SlowProvider(), threading.Barrier(ASKS)
        answers, errors = [], []
        finding = {'key': 'k', 'label': 'Checked', 'facts': [],
                   'verdict': R.info('code', 'Why?', 'Because.')}

        def ask(number):
            try:
                with self.registry.cursor() as cr:
                    env = api.Environment(cr, self.login_id, {})
                    env.user.name                       # the snapshot starts here
                    start.wait(30)
                    answers.append(retrying(lambda: env['payai.desk'].rpc_ask(
                        self.case_id, 'Question %s' % number), env))
            except Exception as error:                  # noqa: BLE001
                errors.append(error)

        Desk = self.registry['payai.desk']
        settings = {'enabled': True, 'limit': 0, 'model': 'everyday', 'hard_model': 'hard'}
        # The main thread holds the registry's own lock while tests run; the
        # threads need one they can take.
        with patch.object(Registry, '_lock', threading.RLock()), \
                patch.object(Desk, '_settings', lambda desk: dict(settings)), \
                patch.object(Desk, '_provider', lambda desk, _settings: provider), \
                patch.object(Desk, '_open', lambda desk, model, res_id: (
                    'ok', R.DeskContext(desk.env, desk.env.uid), '')), \
                patch.object(R, 'run_checks', lambda ctx: [finding]):
            threads = [threading.Thread(target=ask, args=(i,)) for i in range(ASKS)]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join()
        self.assertFalse(errors)
        self.assertEqual([a['state'] for a in answers], ['other'] * ASKS)
        self.assertEqual(sorted(provider.models), ['everyday'] * ASKS + ['hard'] * ASKS)
        with self.registry.cursor() as cr:
            env = api.Environment(cr, api.SUPERUSER_ID, {})
            case = env['payai.desk.case'].browse(self.case_id)
            self.assertEqual(case.ai_calls, 2 * ASKS)
            self.assertEqual(len(case._load('answer_json', [])), ASKS)
            cr.execute('SELECT id, used FROM payai_desk_usage WHERE user_id = %s', [self.login_id])
            after = dict(cr.fetchall())
        self.assertEqual(sum(after.values()) - sum(self.before.values()), 2 * ASKS)
