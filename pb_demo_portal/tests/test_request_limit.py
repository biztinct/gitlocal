from datetime import timedelta

from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestClosedDemoForm(TransactionCase):
    def test_daily_summary(self):
        counter = self.env['pb.demo.request.limit']
        mail = self.env['mail.mail']
        self.env.cr.execute("SELECT (now() AT TIME ZONE 'Australia/Sydney')::date")
        today = self.env.cr.fetchone()[0]
        # The test runs in a rolled-back transaction, including the mail queue.
        self.env.cr.execute("DELETE FROM pb_demo_request_limit WHERE bucket LIKE 'closed:%'")
        domain = [('subject', '=', 'Payobook daily demo summary — ' + today.isoformat())]
        before = mail.search_count(domain)
        for _ in range(35):
            counter._count_closed_form()
        self.assertFalse(counter._queue_daily_summary(today))
        self.assertEqual(mail.search_count(domain), before)
        tomorrow = today + timedelta(days=1)
        self.assertTrue(counter._queue_daily_summary(tomorrow))
        self.assertFalse(counter._queue_daily_summary(tomorrow))
        self.assertEqual(mail.search_count(domain), before + 1)
        self.assertIn('35', mail.search(domain, order='id desc', limit=1).body_html)
