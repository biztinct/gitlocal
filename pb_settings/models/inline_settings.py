# -*- coding: utf-8 -*-
"""SETTINGSFLOW P3 — the two server answers the inline Settings steps need
beyond `pb_read_section` / `pb_save_section` (native_sections.py).

  * `pb.settings.askhr_people(term)` — the Ask HR step's person picker: active
    internal users of the CURRENT company whose name matches, at most eight.
  * `pb.settings.email_test()` — the Outgoing email step's "Send a test email to
    me": one real email to the person pressing it, through the company's SAVED
    server, answered as `{ok, to, reason}` in plain words.

The password rule (owner, standing): the email server's password never leaves
the server. Nothing here returns it, logs it, or puts it in an error: a failure
is mapped from the exception's CLASS to one plain reason, and only the class
name is logged.
"""
import logging
import smtplib
import socket
import ssl

from odoo import api, models, tools
from odoo.exceptions import AccessError, UserError
from odoo.tools import email_normalize

from .outgoing_email import may_manage_email

_logger = logging.getLogger(__name__)

#: The picker's page size (handover §1 row 4).
PEOPLE_LIMIT = 8
#: A name search starts at this many letters.
PEOPLE_MIN_TERM = 2


def _causes(error):
    """The exception and everything it was raised from or during."""
    seen = []
    while error is not None and error not in seen:
        seen.append(error)
        error = error.__cause__ or error.__context__
    return seen


class PbSettingsInline(models.AbstractModel):
    _inherit = 'pb.settings'

    # ------------------------------------------------------------ Ask HR
    @api.model
    def askhr_people(self, term=''):
        """`[{id, name, avatar_url}]` — who may be named to answer staff questions.

        The same rule `pb_save_section('ask_hr', …)` validates: an active
        internal user of this company. Platform administrators only, like the
        save it feeds.
        """
        if not self.env.user.has_group('base.group_system'):
            raise AccessError(self.env._("Only platform administrators can change these settings."))
        term = (term or '').strip() if isinstance(term, str) else ''
        if len(term) < PEOPLE_MIN_TERM:
            return []
        users = self.env['res.users'].search([
            ('share', '=', False), ('active', '=', True),
            ('company_ids', 'in', self.env.company.id), ('name', 'ilike', term),
        ], limit=PEOPLE_LIMIT, order='name, id')
        return [{'id': user.id, 'name': user.name,
                 'avatar_url': '/web/image/res.users/%d/avatar_128' % user.id} for user in users]

    # ------------------------------------------------------------ Outgoing email
    @api.model
    def email_has_server(self):
        """Is there ANY outgoing server on this database?

        An active `ir.mail_server` row, or a server named in the configuration
        file other than the built-in `localhost` default. No server at all means
        the database is silent on purpose (owner 2026-11-11, ledger SF-R12).
        Callers read `ir.mail_server` under their own rights.
        """
        if self.env['ir.mail_server'].search_count([('active', '=', True)], limit=1):
            return True
        host = (tools.config.get('smtp_server') or '').strip().lower()
        return bool(host) and host not in ('localhost', '127.0.0.1', '::1')

    @api.model
    def email_test(self):
        """Send one test email to the person pressing the button.

        `{ok: bool, to: str, reason: str}` — `reason` is a short plain phrase
        when `ok` is False. Never raises a raw error; never returns or logs the
        server's password.
        """
        if not may_manage_email(self.env):
            raise AccessError(self.env._('Only a Tenant Administrator or Platform Administrator can configure outgoing email.'))
        _ = self.env._
        to = email_normalize(self.env.user.email or '')
        if not to:
            return {'ok': False, 'to': '', 'reason': _("Add an email address to your user first.")}
        # The wizard's own reading of "this company's server" (pb.company.mail.settings._company).
        company = self.env.user.company_id.sudo()
        server = company.pb_outgoing_mail_server_id
        Mail = self.env['ir.mail_server'].sudo()
        if not server and not self.sudo().email_has_server():
            return {'ok': False, 'to': to, 'reason': _("no mail server is set up here")}
        sender = (email_normalize(server.from_filter) if server and server.from_filter
                  else Mail._get_default_from_address())
        if not sender:
            return {'ok': False, 'to': to, 'reason': _("there is no sender address")}
        subject = _("Test email from %(company)s", company=company.name)
        body = '<p>%s</p>' % tools.html_escape(
            _("This is a test from %(company)s. Your email settings work.", company=company.name))
        try:
            message = Mail._build_email__(email_from=sender, email_to=[to], subject=subject,
                                       body=body, subtype='html')
            self._pb_email_test_deliver(server, message)
        except Exception as error:                      # noqa: BLE001 — mapped, never raised
            reason = self._pb_email_reason(error)
            _logger.info('pb_settings: test email not sent (%s)', type(error).__name__)
            return {'ok': False, 'to': to, 'reason': reason}
        return {'ok': True, 'to': to, 'reason': ''}

    def _pb_email_test_deliver(self, server, message):
        """Open the connection and send — the ONE place that talks to a mail
        server (tests patch it). An inactive saved server may be tested before
        it is switched on, exactly as the pop-up's connection test allows."""
        Mail = self.env['ir.mail_server'].sudo()
        smtp = Mail._connect__(mail_server_id=server.id if server else None,
                               smtp_from=message['From'], allow_archived=True)
        try:
            Mail.send_email(message, mail_server_id=server.id if server else None, smtp_session=smtp)
        finally:
            if smtp is not None:
                try:
                    smtp.quit()
                except Exception:                       # noqa: BLE001 — closing is best effort
                    pass

    def _pb_email_reason(self, error):
        """One plain phrase for a failed send, chosen by the exception's class."""
        _ = self.env._
        for cause in _causes(error):
            if isinstance(cause, smtplib.SMTPAuthenticationError):
                return _("the mail server refused the sign-in")
            if isinstance(cause, smtplib.SMTPSenderRefused):
                return _("the mail server refused the sender address")
            if isinstance(cause, smtplib.SMTPRecipientsRefused):
                return _("the mail server refused your address")
            if isinstance(cause, (smtplib.SMTPConnectError, smtplib.SMTPServerDisconnected,
                                  ConnectionError, socket.timeout, socket.gaierror, ssl.SSLError)):
                return _("the mail server did not answer")
        for cause in _causes(error):
            if isinstance(cause, OSError):
                return _("the mail server did not answer")
            if isinstance(cause, UserError) and 'SMTP' in str(cause.args[0] if cause.args else ''):
                return _("no mail server is set up here")
        return _("the mail server did not take the email")

