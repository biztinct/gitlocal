"""Demo form rate limit (2026-12-07): an address past its own allowance never
reaches the shared hourly counter, so a few bot addresses cannot lock real
visitors out. `_allow` commits through its own cursor, so the test reads and
clears the counter table through one as well."""
from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestDemoRequestLimit(TransactionCase):

    def _clear(self):
        with self.env.registry.cursor() as cr:
            cr.execute("DELETE FROM pb_demo_request_limit")

    def _shared(self):
        with self.env.registry.cursor() as cr:
            cr.execute("SELECT COALESCE(SUM(attempts), 0) FROM pb_demo_request_limit WHERE bucket LIKE '%all'")
            return cr.fetchone()[0]

    def test_a_bot_address_does_not_use_up_the_hour(self):
        self._clear()
        self.addCleanup(self._clear)
        Limit = self.env['pb.demo.request.limit']
        bot = [Limit._allow('bot-address') for _ in range(40)]
        self.assertEqual(bot, [True] * 5 + [False] * 35)
        # Only the bot's five allowed tries reached the shared counter.
        self.assertEqual(self._shared(), 5)
        # A real visitor still gets through.
        self.assertTrue(Limit._allow('real-visitor'))
        self.assertEqual(self._shared(), 6)
