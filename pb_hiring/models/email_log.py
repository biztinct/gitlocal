"""Candidate-only projections of retained outgoing mail, never a mailbox search."""
from datetime import timedelta
import re

from odoo import _, api, fields, models, tools
from odoo.exceptions import AccessError, UserError
from odoo.fields import Domain
from odoo.tools.misc import format_datetime

from .hiring_common import as_id, flag, P_CANDIDATE_MAIL, P_OFFER_MAIL
from .reading import mail_text

PAGE = 20


def _addresses(*values):
    return {address for value in values if value
            for address in tools.mail.email_normalize_all(value)}


class CandidateMail:
    """Created only after the applicant, company and recruiting gates pass."""

    def __init__(self, env, app):
        self.env = env
        self.app = app
        self.now = fields.Datetime.now()
        self.company = app.company_id or app.pb_requisition_id.company_id
        self.records = {app._name: app}
        self.addresses = _addresses(app.email_from)
        for model in ('pb.hiring.offer', 'pb.hiring.interview', 'pb.hiring.docreq',
                      'pb.hiring.prejoin', 'pb.hiring.booking', 'pb.joining'):
            if model not in env:
                continue
            # sudo: only this applicant's related rows in this company. In
            # particular a joining email can differ from today's applicant email.
            rows = env[model].sudo().search([
                ('applicant_id', '=', app.id), ('company_id', '=', self.company.id)])
            if rows:
                self.records[model] = rows
                field = 'email' if model == 'pb.joining' else 'candidate_email'
                if field in rows._fields:
                    self.addresses.update(_addresses(*rows.mapped(field)))
        self.tokens = {token for rows in self.records.values() if 'token' in rows._fields
                       for token in rows.mapped('token') if token}
        self.domain = Domain.OR(
            Domain('model', '=', model) & Domain('res_id', 'in', rows.ids)
            for model, rows in self.records.items()
        ) & Domain('record_company_id', 'in', [False, self.company.id]) & Domain(
            'state', 'in', ['outgoing', 'sent', 'exception', 'cancel'])
        # sudo: mail is technical data. Both reads and retries use this same
        # document domain AND an exact recipient match, never a supplied address.
        self.mail = env['mail.mail'].sudo()
        self.blocked = self._blocked_addresses()
        # sudo: only whether a shared outgoing server exists, never its settings.
        servers = env['ir.mail_server'].sudo()
        domain = [('active', '=', True), ('owner_user_id', '=', False)]
        if 'company_id' in servers._fields:
            domain.append(('company_id', 'in', [False, self.company.id]))
        self.has_server = bool(servers.search_count(domain, limit=1))

    def _failure(self, mail):
        """Only return categories. SMTP diagnostics can contain credentials and URLs."""
        kind = mail.failure_type
        reason = (mail.failure_reason or '').lower()
        if kind in ('mail_bl', 'mail_optout') or re.search(
                r'block(?:ed|list)|blacklist|test or demo address|opted out|suppression', reason):
            return 'blocked', _('Address blocked')
        if kind in ('mail_email_invalid', 'mail_email_missing') or re.search(
                r'invalid (?:email |recipient )?address|invalid email|wrong address|'
                r'user unknown|no such user|5\.1\.1', reason):
            return 'wrong', _('Wrong address')
        if kind == 'mail_spam' or re.search(
                r'recipients? refused|recipientsrefused|mailbox|rejected|\b55[0-4]\b', reason):
            return 'refused', _('Mailbox refused it')
        if kind == 'mail_smtp' or re.search(
                r'timed? out|timeout|connection refused|unreachable|server disconnected|connect to smtp', reason):
            return 'server', _('The mail server did not answer')
        return 'other', _('Ask your administrator')

    def _blocked_addresses(self):
        # sudo: check only this person's addresses against the current block list.
        blocked = set(self.env['mail.blacklist'].sudo().search([
            ('email', 'in', list(self.addresses)), ('active', '=', True)]).mapped('email'))
        if hasattr(self.mail, '_biz_all_recipients_blocked'):
            from odoo.addons.biz_mail_debrand.models.blocked_recipients import blocked_domains, is_blocked
            domains = blocked_domains(self.env)
            blocked.update(a for a in self.addresses if is_blocked(a, domains))
        return blocked

    def _recipients(self, mail):
        return _addresses(mail.email_to, mail.email_cc, *mail.recipient_ids.mapped('email'))

    def _valid_links(self, mail, links):
        if mail.model == 'pb.hiring.offer':
            offer = self.records[mail.model].browse(mail.res_id)
            if offer.state != 'sent' or offer.candidate_decision in ('accepted', 'declined'):
                return False
        if mail.model == 'pb.hiring.docreq':
            doc = self.records[mail.model].browse(mail.res_id)
            if doc.state == 'complete' or doc.offer_id.state in ('joined', 'dropped', 'declined', 'refused'):
                return False
        if mail.model == 'pb.joining':
            joining = self.records[mail.model].browse(mail.res_id)
            if joining.state == 'cancelled' or joining._for_token(joining.token)[1] != 'ok':
                return False
        if mail.model == 'pb.hiring.booking':
            booking = self.records[mail.model].browse(mail.res_id)
            if booking.state != 'ready' or booking.expires_at <= self.now:
                return False
        if mail.model == 'pb.hiring.interview':
            interview = self.records[mail.model].browse(mail.res_id)
            if not interview.start or interview.start <= self.now or interview.state in ('cancelled', 'rescheduled'):
                return False
        for route, token in links:
            model = {'hiring/o': 'pb.hiring.offer', 'hiring/d': 'pb.hiring.docreq',
                     'hiring/book': 'pb.hiring.booking', 'hiring/l': 'pb.hiring.prejoin',
                     'join': 'pb.joining'}.get(route)
            records = self.records.get(model)
            if not records:
                return False
            match = records.filtered(lambda rec: rec.token == token)
            if not match or (mail.model == model and match.id != mail.res_id):
                return False
            if route == 'hiring/book':
                if match.state != 'ready' or match.expires_at <= self.now:
                    return False
            elif route == 'join':
                if match._for_token(token)[1] != 'ok':
                    return False
            elif route == 'hiring/l':
                if match._request_for_token(token, 'laptop')[1] != 'ok':
                    return False
            elif match._request_for_token(token)[1] != 'ok' or (
                    route == 'hiring/o' and match.state != 'sent'):
                return False
        return True

    def _row(self, mail, recipients):
        address = sorted(self.addresses & recipients)[0]
        subject, body, links = mail_text(mail.subject, mail.body_html, _('(private link)'), self.tokens)
        at = mail.create_date
        reason, retry = '', False
        if mail.state == 'sent':
            label = _('Sent')
            at = mail.write_date or at  # the queue worker writes 'sent' on handoff
        elif mail.state == 'outgoing':
            label = _('Waiting to go')
            if not self.has_server or self.now - at > timedelta(hours=1):
                reason = _('Waiting: email may be switched off. Ask your administrator.')
        elif mail.state == 'cancel':
            label = _('Stopped')
            if self._failure(mail)[0] == 'blocked':
                reason = _('Address blocked')
        else:
            label = _('Did not go')
            kind, reason = self._failure(mail)
            # Never resend to an additional recipient the confirmation did not name.
            retry = (recipients == {address} and address not in self.blocked
                     and kind != 'blocked' and self.now - at <= timedelta(days=30)
                     and flag(self.env, P_OFFER_MAIL if mail.model == 'pb.hiring.offer'
                              else P_CANDIDATE_MAIL)
                     and self._valid_links(mail, links))
        return {'id': mail.id, 'subject': subject or address, 'body': body, 'to': address,
                'when': format_datetime(self.env, at, dt_format='d MMM y, HH:mm'),
                'state': mail.state, 'label': label, 'reason': reason, 'retry': retry}

    def _invitations(self):
        # Codes are deliberately deleted by pb_joining. A dated invitation
        # without retained mail is evidence of queueing only, never of handoff.
        rows = []
        for joining in self.records.get('pb.joining', ()):
            at = joining.link_sent_at
            if not at or not tools.email_normalize(joining.email):
                continue
            if self.mail.search_count(self.domain & Domain('model', '=', 'pb.joining')
                                      & Domain('res_id', '=', joining.id)
                                      & Domain('create_date', '>=', at - timedelta(minutes=1))
                                      & Domain('create_date', '<=', at + timedelta(minutes=1)), limit=1):
                continue
            rows.append((at, -joining.id, joining))
        return rows

    def page(self, offset):
        # Apply the offset AFTER matching recipients. Fetch addresses in
        # batches, then prefetch bodies only for the twenty visible messages.
        matches = self._invitations()
        cursor = 0
        needed = len(matches) + offset + PAGE + 1
        while len(matches) < needed:
            batch = self.mail.search_fetch(
                self.domain, ['email_to', 'email_cc', 'recipient_ids', 'create_date'],
                order='create_date desc, id desc', limit=100, offset=cursor)
            for mail in batch:
                recipients = self._recipients(mail)
                if self.addresses & recipients:
                    matches.append((mail.create_date, mail.id, recipients))
            cursor += len(batch)
            if len(batch) < 100:
                break
        matches.sort(reverse=True)
        window = matches[offset:offset + PAGE]
        mails = iter(self.mail.browse([key for _, key, _ in window if key > 0]))
        rows = []
        for at, key, value in window:
            if key < 0:
                rows.append({'id': key, 'subject': _('Joining invitation'), 'body': '',
                             'when': format_datetime(self.env, at, dt_format='d MMM y, HH:mm'),
                             'to': tools.email_normalize(value.email) or '', 'state': 'unknown',
                             'label': _('Delivery unknown'), 'reason': '', 'retry': False})
            else:
                rows.append(self._row(next(mails), value))
        return {'rows': rows, 'more': len(matches) > offset + PAGE}

    def retry(self, mail_id):
        mail = self.mail.search(self.domain & Domain('id', '=', mail_id), limit=1)
        if not mail or not (self.addresses & self._recipients(mail)):
            raise AccessError(_('This email is not available.'))
        # Lock and recheck before touching the original queue entry. A second
        # click must neither create another mail nor add a second history note.
        if not mail.try_lock_for_update():
            return False
        mail.invalidate_recordset()
        if mail.state == 'outgoing':
            return False
        recipients = self._recipients(mail)
        if not (self.addresses & recipients) or not self._row(mail, recipients)['retry']:
            raise UserError(_('This email cannot be sent again.'))
        mail.write({'state': 'outgoing', 'failure_type': False, 'failure_reason': False,
                    'scheduled_date': False})
        # sudo applicant from _applicant: one internal history note only.
        self.app.message_post(body=_('Email queued again.'), message_type='comment',
                              subtype_xmlid='mail.mt_note', author_id=self.env.user.partner_id.id)
        return True


class HiringEmailLog(models.AbstractModel):
    _inherit = 'pb.hiring'

    def _candidate_mail(self, applicant_id):
        app = self._applicant(applicant_id)
        req = app.pb_requisition_id
        self._require_recruit(req)
        company = app.company_id or req.company_id
        if company not in self.env.companies or (req and req.company_id != company):
            raise AccessError(_('This candidate is on a role you are not part of.'))
        return CandidateMail(self.env, app)

    @api.model
    def get_candidate_emails(self, applicant_id, offset=0):
        log = self._candidate_mail(applicant_id)
        return log.page(max(0, as_id(offset)))

    @api.model
    def retry_candidate_email(self, applicant_id, mail_id):
        log = self._candidate_mail(applicant_id)
        return log.retry(as_id(mail_id))
