# -*- coding: utf-8 -*-
"""One PayAI conversation per person (PAYAI CALM close-out, ledger C21).

A brand-new person's first helper open asks for the status and the history
at the same moment; each request used to create its own conversation. The
markers went to one, a reload read the other, and the earlier answers were
gone. `get_or_create_session` now takes a per-person advisory lock, looks
for a concurrently committed conversation with a fresh cursor and has the
request retried instead of creating a twin; `_active_session` heals the
people who already have twins.
"""
from contextlib import contextmanager
from unittest.mock import patch

from odoo.exceptions import ConcurrencyError
from odoo.tests.common import TransactionCase, tagged

from odoo.addons.pb_payroll_ai_insights.tests.common import payai_group_ids


@tagged('post_install', '-at_install', 'payaicalm')
class TestOneSession(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        Users = cls.env['res.users'].with_context(no_reset_password=True)
        cls.anna = Users.create({
            'name': 'One Session Anna', 'login': 'one.session.anna@test.invalid',
            'group_ids': [(6, 0, [cls.env.ref('base.group_user').id] + payai_group_ids(cls.env))]})

    def _conv(self):
        return self.env['payroll.ai.conversation'].with_user(self.anna)

    def _count(self):
        return self.env['payroll.ai.conversation'].sudo().search_count(
            [('user_id', '=', self.anna.id), ('state', '=', 'active')])

    def test_01_first_call_creates_one_and_the_next_reuses_it(self):
        self.assertEqual(self._count(), 0)
        first = self._conv().get_or_create_session()
        again = self._conv().get_or_create_session()
        self.assertEqual(first, again)
        self.assertEqual(self._count(), 1)

    def test_02_a_twin_committed_meanwhile_means_retry_not_a_second_one(self):
        """The fresh cursor sees a conversation this transaction cannot:
        the request is retried (ConcurrencyError), nothing is created."""
        class _Cr:
            def execute(self, *a, **k):
                return None

            def fetchone(self):
                return (1,)

        @contextmanager
        def cursor():
            yield _Cr()

        with patch.object(type(self.env.registry), 'cursor', lambda self_: cursor()):
            with self.assertRaises(ConcurrencyError):
                self._conv().get_or_create_session()
        self.assertEqual(self._count(), 0)

    def test_03_the_twin_that_holds_the_answers_wins(self):
        """People the old race already split: the conversation with messages
        is the one that comes back, not its newer empty twin."""
        Conv = self._conv()
        kept = Conv.create({'name': 'PayAI Chat', 'user_id': self.anna.id})
        kept.add_message('assistant', 'An earlier answer')
        empty = Conv.create({'name': 'PayAI Chat', 'user_id': self.anna.id})
        self.assertNotEqual(kept, empty)
        self.assertEqual(Conv.get_or_create_session(), kept)
        self.assertEqual(Conv.rpc_helper_status()['session_id'], kept.id)

    def test_04_two_empty_twins_give_the_newest(self):
        Conv = self._conv()
        Conv.create({'name': 'PayAI Chat', 'user_id': self.anna.id})
        newer = Conv.create({'name': 'PayAI Chat', 'user_id': self.anna.id})
        self.assertEqual(Conv.get_or_create_session(), newer)
