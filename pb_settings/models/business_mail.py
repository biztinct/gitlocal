"""Company exclusions for business mail, independent of logins and access roles."""
import re

from odoo import _, api, models, tools
from odoo.exceptions import ValidationError

# Only the server's account and security flows can supply this object.
ACCOUNT_NOTICE = object()
_BUSINESS_MAIL = object()


def _key(company):
    return 'pb_settings.business_mail_exclusions.%d' % company.id


def excluded_addresses(company):
    raw = company.env['ir.config_parameter'].sudo().get_param(_key(company), '')
    return frozenset(raw.split(',')) if raw else frozenset()


def set_excluded_addresses(company, raw):
    if not isinstance(raw, str):
        raise ValidationError(_('Enter email addresses separated by commas.'))
    entries = set()
    for entry in re.split(r'[,;\n]', raw):
        address = entry.strip().lower()
        if not address:
            continue
        if not tools.email_normalize(address) or tools.email_normalize(address).lower() != address:
            raise ValidationError(_('Check each email address. For example, name@example.com.'))
        entries.add(address)
    if entries and (not _sender(company) or _sender(company) in entries):
        raise ValidationError(_('Set a different company sender before excluding this address.'))
    company.env['ir.config_parameter'].sudo().set_param(_key(company), ','.join(sorted(entries)) or False)


def _sender(company):
    server = company.pb_outgoing_mail_server_id
    return (tools.email_normalize(server.from_filter if server else company.email or '') or '').lower()


def _matches(raw, excluded):
    return any(a.lower() in excluded for a in tools.mail.email_normalize_all(raw or ''))


class BusinessMail(models.Model):
    _inherit = 'mail.mail'

    def _pb_filter_business_mail(self, excluded):
        """Filter both direct and personalised recipients, including queued retries.

        Keep the original chatter and followers. Mark skipped notifications as
        cancelled so a successful copy to somebody else cannot mark them sent.
        """
        self.ensure_one()
        changes = {}
        for field in ('email_to', 'email_cc'):
            if _matches(self[field], excluded):
                allowed = [a for a in tools.mail.email_split_and_format_normalize(self[field])
                           if not _matches(a, excluded)]
                changes[field] = ', '.join(allowed) or False
        skipped = self.recipient_ids.filtered(lambda p: _matches(p.email, excluded))
        if skipped:
            changes['recipient_ids'] = [(3, pid) for pid in skipped.ids]
        if not changes:
            return True
        remaining = (changes.get('email_to', self.email_to) or changes.get('email_cc', self.email_cc)
                     or self.recipient_ids - skipped)
        if not remaining:
            changes.update(state='cancel', failure_type=False,
                           failure_reason=_('Skipped by the business email setting.'))
        self.write(changes)
        notices = self.env['mail.notification'].sudo().search([
            ('mail_mail_id', '=', self.id), ('notification_type', '=', 'email'),
            ('notification_status', 'not in', ('sent', 'canceled'))])
        if remaining:
            notices = notices.filtered(lambda n: n.res_partner_id in skipped
                                       or _matches(n.mail_email_address, excluded))
        notices.write({'notification_status': 'canceled'})
        return bool(remaining)

    def _split_by_mail_configuration(self):
        # Replace the SMTP envelope too, including messages with an explicit server.
        ctx = self.env.context
        for server_id, alias_id, sender, ids in super()._split_by_mail_configuration():
            if (ctx.get('_pb_mail_policy') is _BUSINESS_MAIL
                    and _matches(sender, ctx['_pb_excluded'])):
                sender = ctx['_pb_sender']
            yield server_id, alias_id, sender, ids

    def send(self, *args, **kwargs):
        if not self:
            return True
        # Select the company recorded on the message, falling back to the
        # creator's company for standalone messages sent by a scheduled job.
        batches = self.grouped(lambda m: m.sudo().record_company_id or
                               m.sudo().create_uid.company_id or m.env.company.sudo())
        for company, mails in batches.items():
            excluded = excluded_addresses(company)
            if excluded:
                if self.env.context.get('_pb_account_notice') is not ACCOUNT_NOTICE:
                    mails = mails.filtered(lambda m: m.state != 'outgoing'
                                           or m._pb_filter_business_mail(excluded))
                mails = mails.with_context(_pb_mail_policy=_BUSINESS_MAIL,
                                           _pb_excluded=excluded, _pb_sender=_sender(company))
            if mails:
                super(BusinessMail, mails).send(*args, **kwargs)
        return True


class BusinessMailServer(models.Model):
    _inherit = 'ir.mail_server'

    @api.model
    def _build_email__(self, email_from, email_to, subject, body, email_cc=None,
                       email_bcc=None, reply_to=False, *args, **kwargs):
        # Stock reads From from the parent message, outside the prepared
        # recipient list. Substitute here without rewriting the stored author.
        ctx = self.env.context
        if ctx.get('_pb_mail_policy') is _BUSINESS_MAIL:
            excluded = ctx['_pb_excluded']
            if _matches(email_from, excluded) or _matches(reply_to, excluded):
                sender = ctx['_pb_sender']
                if not sender or sender in excluded:
                    raise ValidationError(_('Choose a company sender outside the email exclusion list.'))
                if _matches(email_from, excluded):
                    email_from = sender
                if _matches(reply_to, excluded):
                    reply_to = sender
        return super()._build_email__(email_from, email_to, subject, body, email_cc,
                                       email_bcc, reply_to, *args, **kwargs)
