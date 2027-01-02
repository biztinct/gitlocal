from datetime import timedelta

from markupsafe import Markup

from odoo import api, fields, models


class DemoRequestLimit(models.TransientModel):
    _name = 'pb.demo.request.limit'
    _description = 'Daily counts of rejected demo submissions'
    _transient_max_hours = 72

    bucket = fields.Char(required=True)
    attempts = fields.Integer()
    _bucket_unique = models.Constraint('UNIQUE(bucket)', 'One count per day.')

    @api.model
    def _count_closed_form(self):
        # Keep only an aggregate. No IP address, form content or contact record.
        self.env.cr.execute("""
            INSERT INTO pb_demo_request_limit
                (bucket, attempts, create_date, write_date, create_uid, write_uid)
            VALUES ('closed:' || to_char(now() AT TIME ZONE 'Australia/Sydney', 'YYYY-MM-DD'),
                    1, now(), now(), 1, 1)
            ON CONFLICT (bucket) DO UPDATE SET
                attempts = pb_demo_request_limit.attempts + 1, write_date = now()
        """)

    @api.model
    def _queue_daily_summary(self, today):
        day = today - timedelta(days=1)
        report = self.env['pb.demo.signup.report'].sudo()
        recipients = report._notify_recipients()
        if not recipients:
            return False
        # Consume the counter in the mail transaction. A retry cannot send
        # twice, and a failed mail creation rolls back the deletion.
        self.env.cr.execute("""
            DELETE FROM pb_demo_request_limit WHERE bucket = %s RETURNING attempts
        """, ['closed:' + day.isoformat()])
        row = self.env.cr.fetchone()
        if not row:
            return False
        report.env['mail.mail'].create({
            'subject': 'Payobook daily demo summary — %s' % day.isoformat(),
            'body_html': Markup(
                '<p>Attempts blocked at the closed demo form on {} (Sydney time): <strong>{}</strong>.</p>'
                '<p>These attempts created no leads or accounts. Customers can request '
                'a demo by emailing hello@payobook.com.</p>'
            ).format(day.strftime('%d %B %Y'), row[0]),
            'email_to': ', '.join(recipients),
            'email_from': report._notify_from(),
            'auto_delete': True,
        })
        return True
