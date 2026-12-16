"""Candidate-only projections of retained outgoing mail, never a mailbox search."""
from datetime import datetime, timedelta
from hashlib import sha256
from html import unescape
import json
import re

from odoo import _, api, fields, models, tools
from odoo.exceptions import AccessError, UserError
from odoo.fields import Domain
from odoo.tools.misc import format_datetime

from .comms_i18n_p8 import WORDS
from .hiring_common import as_id, flag, P_CANDIDATE_MAIL, P_OFFER_MAIL
from .reading import mail_text

PAGE = 20
DOCUMENTS = ('pb.hiring.offer', 'pb.hiring.interview', 'pb.hiring.docreq',
             'pb.hiring.prejoin', 'pb.hiring.booking', 'pb.joining')


def _addresses(*values):
    return {address for value in values if value
            for address in tools.mail.email_normalize_all(value)}


def _documents(env, app):
    """The same narrow scope for address changes, page reads and retries."""
    company = app.company_id or app.pb_requisition_id.company_id
    records = {app._name: app}
    for model in DOCUMENTS:
        if model not in env:
            continue
        # sudo: only the IDs belonging to this application and company.
        rows = env[model].sudo().search([
            ('applicant_id', '=', app.id), ('company_id', '=', company.id)])
        if rows:
            records[model] = rows
    domain = Domain.OR(
        Domain('model', '=', model) & Domain('res_id', 'in', rows.ids)
        for model, rows in records.items()
    ) & Domain('record_company_id', 'in', [False, company.id])
    return records, domain


def _mail_tokens(records):
    # Staff feedback and joining requests can contain keys too. Their mail
    # stays outside the document scope even when a key needs masking.
    sources = list(records.values())
    for model, field in (('pb.hiring.interview', 'feedback_ids'), ('pb.hiring.offer', 'join_ask_ids')):
        if model in records:
            sources.append(records[model].mapped(field))
    return {token for rows in sources if 'token' in rows._fields
            for token in rows.mapped('token') if token}


def _interview_place(interview):
    # Same priority as the candidate template's "where" value.
    return (interview._pb_join_link() or interview.location or '').strip()


def _interview_facts(interview, body):
    place = _interview_place(interview)
    printed = (place in body if place else
               any(words['where_later'] in body for words in WORDS.values()))
    return {'start': fields.Datetime.to_string(interview.start),
            'place': sha256(place.encode()).hexdigest() if printed else False}


def _interview_changed(interview, mail):
    body = unescape(str(mail.body_html or ''))
    saved = mail.pb_interview_facts
    if saved:
        # A custom template can leave the place out altogether.
        current = _interview_facts(interview, body)
        return saved['start'] != current['start'] or bool(saved['place'] and saved['place'] != current['place'])
    # Older invitations predate the snapshot. Require the actual rendered
    # time and place, in any of the languages the sender supports.
    place = _interview_place(interview)
    if place and place not in body:
        return True
    when = interview._pb_values('interview_invite')['when']
    return not any(when(lang) in body for lang in ('en_US', 'vi_VN', 'id_ID'))


class OutgoingMail(models.Model):
    _inherit = 'mail.mail'

    pb_merge_stopped = fields.Boolean(string='Stopped when applications were merged', readonly=True, copy=False)

    # The first queue time is create_date. Later edits (for instance a
    # subject correction) must not restart the clock. Include admin retries.
    pb_requeued_at = fields.Datetime(string='Queued again on', readonly=True, copy=False)

    # Keep a timestamp and a digest only. A video URL can itself be private.
    pb_interview_facts = fields.Json(string='Interview details when emailed', readonly=True, copy=False,
                                     groups='base.group_system')

    @api.model_create_multi
    def create(self, vals_list):
        # Hiring's candidate sender creates mail as the system. Do not
        # grant another caller access to an interview through mail creation.
        invites = [v for v in vals_list if self.env.su and v.get('model') == 'pb.hiring.interview'
                   and v.get('res_id')]
        if invites:
            ids = {v['res_id'] for v in invites}
            interviews = {iv.id: iv for iv in self.env['pb.hiring.interview'].browse(list(ids)).exists()}
            for vals in invites:
                interview = interviews.get(vals['res_id'])
                if interview:
                    body = unescape(str(vals.get('body_html') or ''))
                    vals['pb_interview_facts'] = _interview_facts(interview, body)
        return super().create(vals_list)

    def write(self, vals):
        if vals.get('state') == 'outgoing':
            vals = dict(vals, pb_requeued_at=fields.Datetime.now())
        return super().write(vals)


class ApplicantMailHistory(models.Model):
    _inherit = 'hr.applicant'

    # email_from is not a tracked field. Bound each old address by the last
    # existing mail ID, so changing an address cannot expose older staff mail.
    pb_mail_history = fields.Json(string='Email history limits', readonly=True,
                                  copy=False, groups='base.group_system')

    def write(self, vals):
        watched = {'email_from', 'partner_id', 'stage_id', 'pb_requisition_id', 'job_id',
                   'company_id', 'pb_anonymised_on', 'pb_screen'}
        if not watched.intersection(vals):
            return super().write(vals)
        # sudo: capture only the old values on the rows being changed.
        before = {}
        for app in self.sudo():
            old = tools.email_normalize(app.email_from or '')
            move = any(key in vals and vals[key] != app[key].id
                       for key in ('stage_id', 'job_id', 'pb_requisition_id'))
            move |= 'pb_screen' in vals and vals['pb_screen'] != app.pb_screen
            if not move and not {'email_from', 'partner_id', 'company_id', 'pb_anonymised_on'}.intersection(vals):
                continue
            # Capture the high-water mark BEFORE a move can trigger new mail.
            # IDs also distinguish several changes made in the same second.
            _, domain = _documents(self.env, app)
            # sudo: only the last mail id in this applicant's document scope.
            last = self.env['mail.mail'].sudo().search(domain, order='id desc', limit=1)
            before[app.id] = (old, move, last.id or 0, app.company_id.id)
        result = super().write(vals)
        # sudo: only this protected history, after the caller's write passed.
        for app in self.sudo().browse(list(before)):
            old, move, last, company_id = before[app.id]
            history = dict(app.pb_mail_history or {})
            if app.pb_anonymised_on or app.company_id.id != company_id:
                history = {}
            else:
                # Zero matters too: a first move can produce the first email.
                if move:
                    history['stage_end'] = last
                if last and old != tools.email_normalize(app.email_from or ''):
                    periods = history.get('addresses', [])
                    if not periods or last > periods[-1][0]:
                        history['addresses'] = [*periods, [last, old]]
            if history != (app.pb_mail_history or {}):
                app.write({'pb_mail_history': history or False})
        return result


class CandidateMail:
    """Created only after the applicant, company and recruiting gates pass."""

    def __init__(self, env, app):
        self.env = env
        self.app = app
        self.now = fields.Datetime.now()
        self.records, self.domain = _documents(env, app)
        # An interview/booking can move to an application with a different
        # address. Split its mail at the merge, including on retry requests.
        # Keep the archived application's recipient checks for the old half.
        parent = app.pb_merged_into_id
        for merge in (parent or app).pb_merge_history or []:
            for model, key, before, _after in merge['changes']:
                if model not in ('pb.hiring.interview', 'pb.hiring.booking'):
                    continue
                if parent and before.get('applicant_id') != app.id:
                    continue
                doc = (Domain('model', '=', model) & Domain('res_id', '=', key)
                       & Domain('id', '<=', merge['last_mail']))
                if not parent:
                    self.domain &= ~doc
                else:
                    # sudo: only a previously moved document that still belongs
                    # to this parent and company. Include its tokens for masking.
                    row = env[model].sudo().browse(key).exists()
                    if row and row.applicant_id == parent and row.company_id == app.company_id:
                        self.domain |= doc & Domain('record_company_id', 'in', [False, app.company_id.id])
                        self.records[model] = self.records.get(model, row.browse()) | row
        self.current = tools.email_normalize(app.email_from or '')
        history = app.pb_mail_history or {}
        self.periods = history.get('addresses', [])
        self.redirected = history.get('redirected', {})
        self.stage_end = history.get('stage_end')
        self.joining_periods = history.get('joining', {})
        self.candidate_mail = flag(env, P_CANDIDATE_MAIL)
        self.addresses = {addr for _, addr in self.periods if addr}
        self.addresses.update(self.redirected.values())
        for joining in self.records.get('pb.joining', ()):
            self.addresses.update(address for _, address in self.joining_periods.get(str(joining.id), [])
                                  if address)
        if self.current:
            self.addresses.add(self.current)
        # A separate joining address is evidence for that document only. It
        # cannot make a staff email on the application into candidate mail.
        self.other = {}
        for model, rows in self.records.items():
            field = 'email' if model == 'pb.joining' else 'candidate_email'
            if field in rows._fields:
                for row in rows:
                    if parent and 'applicant_id' in row._fields and row.applicant_id == parent:
                        continue  # its computed email now belongs to the kept application
                    address = tools.email_normalize(row[field] or '')
                    if address and address != self.current:
                        self.other[model, row.id] = address
                        self.addresses.add(address)
        self.tokens = _mail_tokens(self.records)
        # Narrow in SQL before parsing formatted addresses. Only the exact
        # match below, in the right address period, authorises a row.
        recipient = Domain.OR(
            Domain(field, 'ilike', address)
            for address in self.addresses for field in ('email_to', 'email_cc', 'recipient_ids.email'))
        self.domain &= recipient & Domain('state', 'in', ['outgoing', 'sent', 'exception', 'cancel'])
        if app.pb_anonymised_on:
            self.domain = Domain.FALSE
        # sudo: the above document and recipient constraints govern every operation.
        self.mail = env['mail.mail'].sudo()
        self.blocked = self._blocked_addresses()

    def _destination(self, mail):
        if mail.model == 'pb.joining':
            joining = self.records[mail.model].browse(mail.res_id)
            return tools.email_normalize(joining.email or '')
        return self.current

    def _address(self, mail, recipients):
        if mail.model == 'pb.joining' and self.records[mail.model].browse(mail.res_id).erased_at:
            return False
        periods = (self.joining_periods.get(str(mail.res_id), [])
                   if mail.model == 'pb.joining' else self.periods)
        then = next((address for last, address in periods if mail.id <= last), self._destination(mail))
        then = self.redirected.get(str(mail.id), then)
        if then and then in recipients:
            return then
        if mail.model == 'pb.joining':
            return False
        other = self.other.get((mail.model, mail.res_id))
        return other if other in recipients else False

    def _still_current(self, mail):
        app = self.app
        req = app.pb_requisition_id
        if (not app.active or app.pb_anonymised_on or app.employee_id or app.refuse_reason_id
                or app.application_status != 'ongoing' or app.pb_screen in ('rejected', 'future_fit', 'other_role')
                or app.stage_id.hired_stage or app.stage_id.pb_family != 'open'
                or not req or req.state != 'open' or not req.job_id.active
                or app.job_id != req.job_id or app.pb_merged_into_id):
            return False
        # create_date is the transaction start. The stage clock can already
        # be seconds later when a move queues its email. Use the pre-move
        # mail id for tracked moves, even when the previous id was zero.
        if self.stage_end is not None:
            if mail.id <= self.stage_end:
                return False
        elif app.create_date != mail.create_date and any(
                at and at > mail.create_date for at in (app.date_last_stage_update, app.pb_screen_on)):
            return False
        if any(o.state in ('joined', 'dropped', 'declined', 'refused')
               or o.candidate_decision == 'declined' or o.join_status in ('confirmed', 'dropped')
               for o in self.records.get('pb.hiring.offer', ())):
            return False
        return not any(j.state in ('added', 'cancelled') for j in self.records.get('pb.joining', ()))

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
        if mail.model == 'pb.hiring.prejoin':
            task = self.records[mail.model].browse(mail.res_id)
            if task.state != 'open':
                return False
        if mail.model == 'pb.hiring.booking':
            booking = self.records[mail.model].browse(mail.res_id)
            if booking.state != 'ready' or booking.expires_at <= self.now:
                return False
        if mail.model == 'pb.hiring.interview':
            interview = self.records[mail.model].browse(mail.res_id)
            if not interview.start or interview.start <= self.now or interview.state != 'scheduled':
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
                # A joining link must never follow an application's address.
                if mail.model != 'pb.joining' or match._for_token(token)[1] != 'ok':
                    return False
            elif route == 'hiring/l':
                if match._request_for_token(token, 'laptop')[1] != 'ok':
                    return False
            elif match._request_for_token(token)[1] != 'ok' or (
                    route == 'hiring/o' and match.state != 'sent'):
                return False
        return True

    def _row(self, mail, recipients):
        address = self._address(mail, recipients)
        subject, body, links = mail_text(mail.subject, mail.body_html, _('(private link)'), self.tokens)
        at = mail.create_date
        reason, retry, correct, new_to = '', False, False, False
        if mail.state == 'sent':
            label = _('Sent')
            at = mail.write_date or at  # the queue worker writes 'sent' on handoff
        elif mail.state == 'outgoing':
            label = _('Waiting to go')
            # The deployment can have default SMTP settings without a server row.
            at = max(at, mail.pb_requeued_at or at, mail.scheduled_date or at)
            if self.now - at > timedelta(hours=1):
                reason = _('Waiting: email may be switched off. Ask your administrator.')
        elif mail.state == 'cancel':
            label = _('Stopped')
            if mail.pb_merge_stopped:
                reason = _('The applications were merged.')
            elif address in self.blocked or self._failure(mail)[0] == 'blocked':
                reason = _('Address blocked')
        else:
            label = _('Did not go')
            kind, reason = self._failure(mail)
            destination = self._destination(mail)
            changed = (mail.model == 'pb.hiring.interview'
                       and _interview_changed(self.records[mail.model].browse(mail.res_id), mail))
            if address in self.blocked:
                reason = _('Address blocked')
            elif changed:
                reason = _('The interview details have changed. Send a new invitation.')
            # Never resend to an additional recipient the confirmation did not name.
            eligible = (not changed and recipients == {address} and address not in self.blocked
                        and kind != 'blocked' and self.now - at <= timedelta(days=30)
                        and self._still_current(mail)
                        and (flag(self.env, P_OFFER_MAIL) if mail.model == 'pb.hiring.offer'
                             else self.candidate_mail)
                        and self._valid_links(mail, links))
            if eligible and kind == 'wrong':
                if not destination or destination == address:
                    correct = True
                elif destination not in self.blocked:
                    new_to = destination
                    retry = True
            elif eligible and (address == destination or (
                    mail.model != 'pb.joining' and address == self.other.get((mail.model, mail.res_id)))):
                retry = True
        return {'id': mail.id, 'subject': subject or address, 'body': body, 'to': address,
                'when': format_datetime(self.env, at, dt_format='d MMM y, HH:mm'),
                'state': mail.state, 'label': label, 'reason': reason, 'retry': retry,
                'correct': correct, 'new_to': new_to}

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

    def _matches(self, cursor):
        if self.app.pb_anonymised_on:
            return []
        boundary = None
        if cursor:
            try:
                boundary = (datetime.fromisoformat(cursor['at']), int(cursor['id']))
                if boundary[0].tzinfo:
                    raise ValueError
            except (TypeError, KeyError, ValueError, OverflowError):
                raise UserError(_('Please refresh the email list.')) from None
        matches = [item for item in self._invitations() if not boundary or item[:2] < boundary]
        # Collect one extra exact recipient after the last displayed (date, id).
        # A false positive in SQL must never consume a slot or stall the cursor.
        needed = len(matches) + PAGE + 1
        while len(matches) < needed:
            domain = self.domain
            if boundary:
                at, key = boundary
                domain &= (Domain('create_date', '<', at) |
                           (Domain('create_date', '=', at) & Domain('id', '<', key)))
            batch = self.mail.search_fetch(
                domain, ['email_to', 'email_cc', 'recipient_ids', 'create_date'],
                order='create_date desc, id desc', limit=PAGE + 1)
            for mail in batch:
                recipients = self._recipients(mail)
                if self._address(mail, recipients):
                    matches.append((mail.create_date, mail.id, recipients))
            if len(batch) <= PAGE:
                break
            boundary = (batch[-1].create_date, batch[-1].id)
        return [(at, key, value, self) for at, key, value in matches]

    def page(self, cursor, history=()):
        # Each original application keeps its own recipient periods. Only
        # combine already authorised rows, before applying the shared cursor.
        matches = self._matches(cursor)
        for old in history:
            matches.extend(old._matches(cursor))
        matches.sort(key=lambda item: item[:2], reverse=True)
        window = matches[:PAGE]
        mails = iter(self.mail.browse([key for _, key, _, _log in window if key > 0]))
        rows = []
        for at, key, value, log in window:
            if key < 0:
                rows.append({'id': key, 'subject': _('Joining invitation'), 'body': '',
                             'when': format_datetime(self.env, at, dt_format='d MMM y, HH:mm'),
                             'to': tools.email_normalize(value.email) or '', 'state': 'unknown',
                             'label': _('Delivery unknown'), 'reason': '', 'retry': False})
            else:
                rows.append(log._row(next(mails), value))
        more = len(matches) > PAGE
        can_setup = not self.candidate_mail and (
            self.env['pb.hiring']._can_write() or self.env.user.has_group('base.group_system'))
        return {'rows': rows, 'more': more, 'candidate_mail': self.candidate_mail,
                'can_setup': can_setup,
                'cursor': {'at': window[-1][0].isoformat(), 'id': window[-1][1]} if more else False}

    def _locked_mail(self, mail_id):
        mail = self.mail.search(self.domain & Domain('id', '=', mail_id), limit=1)
        if not mail or not self._address(mail, self._recipients(mail)):
            raise AccessError(_('This email is not available.'))
        if not mail.try_lock_for_update():
            return False
        mail.invalidate_recordset()
        if mail.model in ('pb.joining', 'pb.hiring.interview'):
            document = self.records[mail.model].browse(mail.res_id)
            if not document.try_lock_for_update():
                raise UserError(_('Please refresh the email list.'))
            document.invalidate_recordset()
        return mail

    def correct(self, mail_id, address):
        mail = self._locked_mail(mail_id)
        if not mail or not self._row(mail, self._recipients(mail))['correct']:
            raise UserError(_('Please refresh the email list.'))
        address = address.strip() if isinstance(address, str) else ''
        normalized = tools.email_normalize(address)
        if (not normalized or normalized != address.lower() or len(address) > 128
                or not re.fullmatch(r'[^@\s,;<>]+@[^@\s,;<>]+\.[^@\s,;<>]+', address)
                or normalized == self._destination(mail)):
            raise UserError(_('Enter a different, valid email address.'))
        # sudo: only the gated document. A joining correction must change
        # the sign-in destination, never the application or shared contact.
        joining = mail.model == 'pb.joining'
        if joining:
            self.records[mail.model].browse(mail.res_id).write({'email': normalized})
        else:
            self.app.write({'partner_id': False, 'email_from': normalized})
        updated = CandidateMail(self.env, self.app)
        if updated._destination(mail) != normalized:
            raise UserError(_('Please refresh the email list.'))
        return {'address': False if joining else normalized,
                'row': updated._row(mail, updated._recipients(mail))}

    def retry(self, mail_id, confirmed_to):
        mail = self._locked_mail(mail_id)
        if not mail or mail.state == 'outgoing':
            return False
        row = self._row(mail, self._recipients(mail))
        # Older callers omit the destination on an unchanged-address retry.
        expected = row['new_to'] or row['to']
        if (not row['retry'] or (row['new_to'] and not confirmed_to)
                or (confirmed_to and confirmed_to != expected)):
            if mail.model == 'pb.hiring.interview' and _interview_changed(
                    self.records[mail.model].browse(mail.res_id), mail):
                raise UserError(_('The interview details have changed. Send a new invitation.'))
            raise UserError(_('This email cannot be sent again.'))
        values = {'state': 'outgoing', 'failure_type': False, 'failure_reason': False,
                  'scheduled_date': False}
        if row['new_to']:
            # Never use a caller-supplied address as the destination.
            values.update(email_to=row['new_to'], email_cc=False, recipient_ids=[(5, 0, 0)])
        mail.write(values)
        if row['new_to']:
            # The row keeps its original id even after a confirmed redirect.
            history = dict(self.app.pb_mail_history or {})
            history['redirected'] = {**history.get('redirected', {}), str(mail.id): row['new_to']}
            self.app.write({'pb_mail_history': history})
        # sudo applicant from _applicant: one internal history note only.
        self.app.message_post(body=_('Email queued again.'), message_type='comment',
                              subtype_xmlid='mail.mt_note', author_id=self.env.user.partner_id.id)
        return True


class HiringEmailLog(models.AbstractModel):
    _inherit = 'pb.hiring'

    def _candidate_mail(self, applicant_id, lock=False):
        app = self._applicant(applicant_id)
        req = app.pb_requisition_id
        self._require_recruit(req)
        company = app.company_id or req.company_id
        if company not in self.env.companies or (req and req.company_id != company):
            raise AccessError(_('This candidate is on a role you are not part of.'))
        if app.pb_merged_into_id and (lock or req not in self._person_roles()):
            raise AccessError(_('This candidate is on a role you are not part of.'))
        if lock:
            # A move or address edit racing a retry must not change the meaning
            # of the confirmation. The normal ORM transaction handles conflicts.
            if not app.try_lock_for_update() or (req and not req.try_lock_for_update()):
                raise UserError(_('Please refresh the email list.'))
        return CandidateMail(self.env, app)

    @api.model
    def get_candidate_emails(self, applicant_id, cursor=None):
        log = self._candidate_mail(applicant_id)
        if not log.app.pb_merge_history:
            return log.page(cursor)
        roles = self._person_roles()
        # The document may have moved, but emails sent before the merge
        # still belong to its original address and are never retried.
        history = {}
        for merge in log.app.pb_merge_history:
            for app in log.app.browse(merge['ids'][1:]).exists():
                if (app.pb_merged_into_id == log.app and app.company_id == log.app.company_id
                        and app.pb_requisition_id in roles and not app.pb_anonymised_on):
                    history[app.id] = CandidateMail(self.env, app)
        return log.page(cursor, history.values())

    @api.model
    def correct_candidate_email(self, applicant_id, mail_id, address):
        log = self._candidate_mail(applicant_id, lock=True)
        return log.correct(as_id(mail_id), address)

    @api.model
    def retry_candidate_email(self, applicant_id, mail_id, confirmed_to=False):
        log = self._candidate_mail(applicant_id, lock=True)
        return log.retry(as_id(mail_id), confirmed_to)


def pending_candidate_mail(env, apps):
    """Preview and confirm use identical recipient checks. Look up documents
    for the selection in batches, then apply P3 address periods to queued mail.
    Never use subject text or a substring match to decide whom to stop.
    """
    if not apps:
        return
    owners = {('hr.applicant', app.id): app for app in apps}
    documents = {'hr.applicant': apps.ids}
    # sudo: these applications have passed the role and company checks.
    for model in DOCUMENTS:
        if model not in env:
            continue
        rows = env[model].sudo().search([('applicant_id', 'in', apps.ids),
                                         ('company_id', 'in', apps.company_id.ids)])
        if model == 'pb.hiring.interview':
            # A future arranged interview can only merge within its role.
            # Its own record moves intact, so all three queues must keep it.
            now = fields.Datetime.now()
            rows = rows.filtered(lambda iv: not (
                iv.state == 'scheduled' and iv.start and iv.start > now))
        if rows:
            documents[model] = rows.ids
            owners.update({(model, row.id): row.applicant_id for row in rows})

    def scope(prefix=''):
        return Domain.OR(Domain(prefix + 'model', '=', model) & Domain(prefix + 'res_id', 'in', ids)
                         for model, ids in documents.items())

    # sudo: only the three queues for the above documents. Staff-only sends stay.
    logs = {}
    for mail in env['mail.mail'].sudo().search(scope() & Domain('state', '=', 'outgoing')):
        app = owners[mail.model, mail.res_id]
        if mail.record_company_id and mail.record_company_id != app.company_id:
            continue
        if app.id not in logs:
            logs[app.id] = CandidateMail(env, app)
        log = logs[app.id]
        address = log._address(mail, log._recipients(mail))
        if address:
            yield app, mail, address
    posts = env['mail.scheduled.message'].sudo().search(scope())
    notices = env['mail.message.schedule'].sudo().search(scope('mail_message_id.'))
    for queue in (posts, notices):
        for item in queue:
            post = item._name == 'mail.scheduled.message'
            message = item if post else item.mail_message_id
            app = owners[message.model, message.res_id]
            address = tools.email_normalize(app.email_from or '')
            if not address:
                continue
            document = env[message.model].sudo().browse(message.res_id)
            # Include implicit followers only when this subtype actually notifies them.
            try:
                params = json.loads(item.notification_parameters or '{}')
            except ValueError:
                params = {}
            values = {}
            if post:
                values = {'partner_ids': item.partner_ids.ids, 'author_id': item.author_id.id,
                          'message_type': 'comment', 'outgoing_email_to': False,
                          'subtype_id': env.ref('mail.mt_note' if item.is_note else 'mail.mt_comment').id}
            recipients = _addresses(*message.partner_ids.mapped('email'))
            if hasattr(document, '_notify_get_recipients'):
                data = document._notify_get_recipients(
                    env['mail.message'] if post else message, msg_vals=values,
                    notify_skip_followers=isinstance(params, dict) and params.get('notify_skip_followers', False))
                recipients.update(r['email_normalized'] for r in data)
            if not post:
                recipients.update(_addresses(message.outgoing_email_to))
            if address in recipients:
                yield app, item, address
