from odoo import api, fields, models


class DemoRequestLimit(models.TransientModel):
    _name = 'pb.demo.request.limit'
    _description = 'Hourly demo request counts'
    _transient_max_hours = 24

    bucket = fields.Char(required=True)
    attempts = fields.Integer()
    _bucket_unique = models.Constraint('UNIQUE(bucket)', 'Each hour and scope have one counter.')

    @api.model
    def _allow(self, ip_key):
        # Commit before calling the CAPTCHA provider. All workers share counts,
        # including requests whose subsequent form transaction rolls back.
        with self.env.registry.cursor() as cr:
            cr.execute('SET TRANSACTION ISOLATION LEVEL READ COMMITTED')
            def increment(scope):
                cr.execute("""
                    INSERT INTO pb_demo_request_limit
                        (bucket, attempts, create_date, write_date, create_uid, write_uid)
                    VALUES (to_char(now() AT TIME ZONE 'UTC', 'YYYYMMDDHH24') || %s,
                            1, now(), now(), 1, 1)
                    ON CONFLICT (bucket) DO UPDATE SET attempts = pb_demo_request_limit.attempts + 1
                    RETURNING attempts
                """, [scope])
                return cr.fetchone()[0]

            # The address's own allowance first: an address past it never
            # reaches the shared counter, so a handful of bot addresses can no
            # longer use up the hour for real visitors (2026-12-07: four
            # addresses sent ~300 posts an hour and held the shared cap).
            if increment(ip_key) > 5:
                return False
            total = increment('all')
            allowed = total <= 120
            if total == 30:
                report = self.env(cr=cr)['pb.demo.signup.report'].sudo()
                recipients = report._notify_recipients()
                if recipients:
                    report.env['mail.mail'].create({
                        'subject': 'Payobook demo request volume alert',
                        'body_html': '<p>The public demo form received 30 submission attempts this hour. Review the website access logs.</p>',
                        'email_to': ', '.join(recipients),
                        'email_from': report._notify_from(),
                        'auto_delete': True,
                    })
        return allowed
