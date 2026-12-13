# -*- coding: utf-8 -*-
"""RFIT F3 Part A (REC-032, REC-021) — staff emails in the READER's language,
edited by the talent lead beside the candidate emails.

THE SEAM. Every staff notice in `STAFF_ORDER` used to be a `mail.template`
sent with an explicit `email_to` (R6) from a dozen call sites
(`requests_p3._mail`, `interview._send`, `feedback._send_template`, the
joining and share senders…). They all end in `mail.template.send_mail`, so
that is where the switch is made — one door, no call site can be missed:

  * `mail.template.send_mail` asks "is this one of the staff notices?" (its
    xml name is a key of `STAFF_KEYS`). If the company has a catalogue row,
    `pb.hiring._staff_from_template` draws the row for every address in
    `email_to`, in that reader's language, and queues the mail itself.
  * No row (or anything at all going wrong) → the old `mail.template` sends
    exactly as before. The template stays the fallback, never deleted.

The gates (`notify_mail`, `auto_chase`, …) are all checked by the CALLERS
before they reach `send_mail`, so they are unchanged; the sender is the
template's own `email_from`; `model`/`res_id`, attachments (the calendar
file) and `reply_to` are carried over from the call.

THE READER'S LANGUAGE (`_pb_reader`): the internal login with that address
→ its language when this database has it switched on; otherwise the role's
country (VN → Vietnamese, ID → Bahasa Indonesia, anything else → English).
A missing language version falls back to English (the row's own English).

Lines whose details are all empty are dropped when the email is drawn
(no agenda → no agenda line); a staff notice is never held up by a missing
detail (a candidate email is, because a candidate must never get a broken
one).
"""

import logging
import re

from odoo import _, api, fields, models, tools
from odoo.exceptions import AccessError, UserError

from .comms_i18n_p8 import TOKEN_WORDS
from .comms_p8 import TOKEN_RE, lang_installed
from .hiring_common import leg
from .staff_i18n_f3 import (
    STAFF_COMMON, STAFF_EMAILS, STAFF_EXTRA, STAFF_I18N, STAFF_KEYS, STAFF_NAME,
    STAFF_ORDER, STAFF_TOKEN_WORDS, STAFF_WHEN, staff_sample, staff_words,
)

_logger = logging.getLogger(__name__)

_TODO = 'mail.mail_activity_data_todo'

#: The role's country picks the language of a reader with no login.
COUNTRY_LANG = {'VN': 'vi_VN', 'ID': 'id_ID'}
#: Staff emails left on the old English `mail.template` path, with why.
#: The agency email goes OUTSIDE the company and carries the advert as
#: formatted HTML; agency pages and emails are English (RC103, owner item).
LEGACY_INTERNAL = [('mail_template_agency_assigned', 'A role for an agency')]

_PAREN_EMPTY = re.compile(r'\s*\(\s*[,·]?\s*\)')
_PAREN_LEAD = re.compile(r'\(\s*,\s*')
_PAREN_TAIL = re.compile(r',\s*\)')


def _tidy(line):
    """"(Sales, )" → "(Sales)", "()" → "" — what an empty detail leaves."""
    line = _PAREN_EMPTY.sub('', line)
    line = _PAREN_LEAD.sub('(', line)
    return _PAREN_TAIL.sub(')', line)


def render_staff(text, tokens):
    """Fill `{{tokens}}`; a line whose details are ALL empty goes."""
    out = []
    for line in (text or '').split('\n'):
        keys = TOKEN_RE.findall(line)
        if keys and all(not str(tokens.get(k) or '').strip() for k in keys):
            continue
        out.append(_tidy(TOKEN_RE.sub(lambda m: str(tokens.get(m[1]) or ''), line)))
    body = '\n'.join(out)
    return re.sub(r'\n{3,}', '\n\n', body).strip()


# =========================================================================
#  The catalogue row: who it is for
# =========================================================================
class HiringMessageTemplateF3(models.Model):
    _inherit = 'pb.hiring.message.template'

    audience = fields.Selection(
        [('candidate', 'To candidates'), ('staff', 'To your own people')],
        string='Goes to', default='candidate', required=True, index=True)
    key = fields.Selection(
        selection_add=[(k, n) for k, n, _w, _t, _b in STAFF_ORDER],
        ondelete={k: 'cascade' for k in STAFF_KEYS})


# =========================================================================
#  The seam
# =========================================================================
class MailTemplateStaff(models.Model):
    _inherit = 'mail.template'

    def _pb_staff_key(self):
        """The staff key this template IS, or False (one indexed lookup)."""
        if len(self) != 1 or not (self.model or '').startswith('pb.hiring'):
            return False
        rows = self.env['ir.model.data'].sudo().search_read(
            [('model', '=', 'mail.template'), ('module', '=', 'pb_hiring'),
             ('res_id', '=', self.id)], ['name'], limit=1)
        name = rows[0]['name'] if rows else ''
        return name if name in STAFF_KEYS else False

    def send_mail(self, res_id, force_send=False, raise_exception=False, email_values=None,
                  email_layout_xmlid=False):
        key = self._pb_staff_key() if not self.env.context.get('pb_staff_legacy') else False
        if key:
            mail_id = False
            try:
                with self.env.cr.savepoint():
                    mail_id = self.env['pb.hiring'].sudo()._staff_from_template(
                        self, key, res_id, dict(email_values or {}))
            except Exception:           # noqa: BLE001 — the old path is the net
                _logger.warning('pb_hiring: the %s staff email fell back to its old '
                                'template', key, exc_info=True)
                mail_id = False
            if mail_id:
                if force_send:
                    self.env['mail.mail'].sudo().browse(mail_id).send(
                        raise_exception=raise_exception)
                return mail_id
            addresses = tools.mail.email_split_and_format_normalize((email_values or {}).get('email_to') or '')
            if addresses:
                hiring = self.env['pb.hiring'].sudo()
                record = self.env[self.model].browse(res_id)
                by_language = {}
                for address in addresses:
                    lang = hiring._pb_reader(address, record)['lang']
                    by_language.setdefault(lang, []).append(address)
                first_id = False
                for lang, recipients in by_language.items():
                    values = dict(email_values, email_to=', '.join(recipients))
                    if first_id:
                        values.update(email_cc=False, recipient_ids=[(5, 0, 0)])
                    localized = self.with_context(lang=lang, template_preview_lang=lang)
                    mail_id = super(MailTemplateStaff, localized).send_mail(
                        res_id, force_send=force_send, raise_exception=raise_exception,
                        email_values=values, email_layout_xmlid=email_layout_xmlid)
                    first_id = first_id or mail_id
                return first_id
        return super().send_mail(res_id, force_send=force_send,
                                 raise_exception=raise_exception, email_values=email_values,
                                 email_layout_xmlid=email_layout_xmlid)


# =========================================================================
#  The one helper, the reader, the details
# =========================================================================
class PbHiringStaffMail(models.AbstractModel):
    _inherit = 'pb.hiring'

    # ---------------------------------------------------------- the seed
    @api.model
    def _seed_f3(self):
        return seed_staff(self.env)

    # ---------------------------------------------------------- the reader
    @api.model
    def _pb_staff_req(self, record):
        """The role a notice is about, whatever it was sent from."""
        if not record:
            return self.env['pb.hiring.requisition']
        rec = record.sudo()
        if rec._name == 'pb.hiring.requisition':
            return rec
        for path in ('requisition_id', 'offer_id.requisition_id',
                     'interview_id.requisition_id', 'applicant_id.pb_requisition_id'):
            head, _dot, tail = path.partition('.')
            if head not in rec._fields:
                continue
            value = rec[head]
            if tail:
                value = value[tail] if value and tail in value._fields else False
            if value:
                return value
        return self.env['pb.hiring.requisition']

    @api.model
    def _pb_role_lang(self, req):
        code = (req.country_id.code or '').upper() if req else ''
        lang = COUNTRY_LANG.get(code, 'en_US')
        return lang if lang in lang_installed(self.env) else 'en_US'

    @api.model
    def _pb_reader(self, address, record=None):
        """{lang, name, user} for one address. A login's own language when
        this database has it on, else the role country's, else English."""
        address = (address or '').strip()
        email = address
        m = re.search(r'<([^>]+)>', address)
        if m:
            email = m.group(1).strip()
        installed = lang_installed(self.env)
        user = self.env['res.users']
        name = ''
        if email:
            user = self.env['res.users'].sudo().search(
                [('share', '=', False), '|', ('email', '=ilike', email),
                 ('login', '=ilike', email)], limit=1)
            if not user:
                emp = self.env['hr.employee'].sudo().search(
                    [('work_email', '=ilike', email)], limit=1)
                if emp:
                    name = emp.name or ''
                    user = emp.user_id if emp.user_id and not emp.user_id.share else user
        if user:
            name = name or user.name or ''
            lang = user.lang if user.lang in installed else ''
        else:
            lang = ''
        if not lang:
            lang = self._pb_role_lang(self._pb_staff_req(record))
        return {'lang': lang, 'name': name, 'user': user}

    # ---------------------------------------------------------- the details
    @api.model
    def _pb_staff_values(self, record, key, lang, reader=None, ctx=None):
        """Every detail a staff email about `record` can use, as plain words
        in `lang`. Never raises for a detail (an empty one is a dropped line)."""
        ctx = ctx or {}
        reader = reader or {}
        w = staff_words(lang)
        rec = record.sudo().with_context(lang=lang)
        req = self._pb_staff_req(rec)
        company = (rec.company_id if 'company_id' in rec._fields else False) \
            or (req.company_id if req else False) or self.env.company
        base = self.env['ir.config_parameter'].sudo().get_param('web.base.url', '').rstrip('/')
        board = '%s/bizapp/action-pb_hiring.action_pb_hiring_board' % base
        user = reader.get('user')
        tz = (user.tz if user else '') or ''
        values = {
            'reader': reader.get('name') or w['reader'],
            'role': (req.title if req else '') or '',
            'brand': company._hiring_brand() if hasattr(company, '_hiring_brand') else company.name,
            'link': board,
        }

        def when(dt, tzname=None):
            return self._pb_when(dt, lang, tzname or tz or 'UTC') if dt else ''

        def day(d, fmt='EEEE d MMMM'):
            return self._pb_day(d, lang, fmt) if d else ''

        name = rec._name
        if name == 'pb.hiring.requisition':
            values.update({
                'department': rec.department_id.name or '',
                'headcount': str(rec.headcount or 1),
                'where': rec.location or rec.country_id.name or '',
                'wanted_by': day(rec.pb_target_close_date) if 'pb_target_close_date' in rec._fields else '',
                'requested_for': rec.requested_by_id.name or '',
                'recruiter': rec.recruiter_id.name or '',
            })
            if key == 'mail_template_request_ask':
                n = ctx.get('pb_reminder')
                values.update({
                    'asked_by': rec.asked_by_id.name or rec.recruiter_id.name or '',
                    'ask_message': (rec.ask_message or '').strip(),
                    'reminder': (w['reminder'] % n) if n else '',
                    'reminder_note': (w['reminder_note'] % n) if n else '',
                    'link': rec.pb_request_url or board,
                })
            elif key == 'mail_template_request_sent_in':
                values['sent_by'] = rec.manager_agreed_by_id.name or w['sent_by']
                values['budget_line'] = self._pb_budget_line(rec, lang) \
                    if rec.budget_status == 'over' else ''
            elif key == 'mail_template_budget_flag':
                values.update(self._pb_budget_values(rec, lang, reader))
            elif key == 'mail_template_referral_open':
                values['link'] = '%s/my/refer' % (rec.get_base_url() or base)
        elif name == 'pb.hiring.referral':
            values.update({'referrer': rec.employee_id.name or '',
                           'candidate': rec.candidate_name or '',
                           'note': (rec.note or '').strip()})
        elif name == 'pb.hiring.feedback':
            interview = rec.interview_id
            card = rec.scorecard_id or interview.scorecard_id
            values.update({
                'candidate': interview.candidate_name or '',
                'round': card.name if card else (w['round'] % (interview.round_no or 1)),
                'panellist': rec.panel_employee_id.name or '',
                'due': when(rec.due_at, tz or interview._pb_tz()),
                'when': when(interview.start, tz or interview._pb_tz()),
                'where': interview.pb_join_url or (interview.location or '').strip(),
                'agenda': (interview.pb_agenda or '').strip(),
            })
            if key in ('mail_template_panel_invite', 'mail_template_feedback_ask',
                       'mail_template_feedback_urgent'):
                values['link'] = rec.pb_link_url or board
            if ctx.get('pb_panellists'):
                values['panellist'] = ctx['pb_panellists']
        elif name == 'pb.hiring.interview':
            card = rec.scorecard_id if 'scorecard_id' in rec._fields else False
            values.update({
                'candidate': rec.candidate_name or '',
                'round': card.name if card else (w['round'] % (rec.round_no or 1)),
                'when': when(rec.start, tz or rec._pb_tz()),
                'video_link': rec.pb_join_url or '',
            })
        elif name == 'pb.hiring.docreq':
            values.update({'candidate': rec.candidate_name or '',
                           'deadline': day(rec.deadline)})
        elif name == 'pb.hiring.offer':
            join = rec.joined_on if rec.state == 'joined' and rec.joined_on else (
                rec.expected_join_date or rec.start_date)
            accepted = rec.candidate_decision == 'accepted'
            values.update({
                'candidate': rec.candidate_name or '',
                'role': values['role'] or rec.job_title or '',
                'join_date': day(join, 'EEEE d MMMM y'),
                'answer': w['accepted'] if accepted else w['declined'],
                'comment': (rec.candidate_comment or '').strip(),
                'next_step': w['next_accepted'] if accepted else w['next_declined'],
            })
        elif name in ('pb.hiring.prejoin', 'pb.hiring.join.ask'):
            offer = rec.offer_id
            join = rec.round_date if name == 'pb.hiring.join.ask' and rec.round_date else (
                offer.expected_join_date or offer.start_date)
            values.update({
                'candidate': offer.candidate_name or '',
                'role': values['role'] or offer.job_title or '',
                'join_date': day(join, 'EEEE d MMMM y'),
                'due': day(rec.due_date) if 'due_date' in rec._fields else '',
                'link': rec.pb_link_url or board,
            })
        elif name == 'pb.hiring.share':
            app = rec.applicant_id
            values.update({
                'candidate': app.partner_name or '',
                'role': values['role'] or rec.pb_role_title or '',
                'granted_by': rec.granted_by_id.name or '',
                'parts': rec.with_context(lang=lang).pb_parts_words or '',
                'note': (rec.note or '').strip(),
            })
        return values

    # ---------------------------------------------------------- the budget
    @api.model
    def _pb_budget_numbers(self, req, lang):
        """(asked, budget, basis, over, currency) — each in its own
        currency, the difference only when both are the same one."""
        w = staff_words(lang)
        asked_cur = req.currency_id
        held_cur = req.budget_currency_id or req.currency_id
        asked = self._pb_money(req.budget_cost, asked_cur, lang) if asked_cur else str(req.budget_cost or 0)
        confirmed = bool(req.budget_confirmed) and (req.budget_cost or 0) > (req.budget_confirmed or 0)
        budget = self._pb_money(req.budget_remaining, held_cur, lang) if held_cur \
            else str(req.budget_remaining or 0)
        basis = w['budget_confirmed'] if confirmed else (
            w['budget_left'] % (req.department_id.name or '').strip()).replace('  ', ' ')
        if asked_cur and held_cur and asked_cur != held_cur:
            over = w['two_currencies']
            currency = '%s / %s' % (asked_cur.name, held_cur.name)
        else:
            over = self._pb_money(req.budget_over_by, held_cur, lang) if held_cur \
                else str(req.budget_over_by or 0)
            currency = (held_cur.name if held_cur else '') or ''
        return asked, budget, basis, over, currency

    @api.model
    def _pb_budget_line(self, req, lang):
        asked, budget, basis, over, _cur = self._pb_budget_numbers(req, lang)
        return staff_words(lang)['budget_line'] % {
            'asked': asked, 'budget': budget, 'basis': '(%s)' % basis, 'over': over}

    @api.model
    def _pb_budget_values(self, req, lang, reader):
        asked, budget, basis, over, currency = self._pb_budget_numbers(req, lang)
        user = (reader or {}).get('user')
        try:
            people = req._budget_people()
        except Exception:               # noqa: BLE001
            people = self.env['res.users']
        others = people.filtered(lambda u: not user or u.id != user.id)
        return {'asked': asked, 'budget': budget, 'budget_basis': basis, 'over_by': over,
                'currency': currency, 'also_told': ', '.join(others.mapped('name')),
                'headcount': str(req.headcount or 1)}

    # ---------------------------------------------------------- drawing
    @api.model
    def _pb_staff_row(self, key, company):
        row = self._pb_template(key, company)
        if not row:
            seed_staff(self.env, companies=company, fill=False)
            row = self._pb_template(key, company)
        return row

    @api.model
    def _pb_render_staff(self, row, tokens, lang, text=None):
        text = text or row._pb_text(lang)
        return {'subject': _tidy(TOKEN_RE.sub(lambda m: str(tokens.get(m[1]) or ''),
                                              text.get('subject') or '')).strip(),
                'body': render_staff(text.get('body') or '', tokens),
                'button': (text.get('button') or '').strip(),
                'link': str(tokens.get('link') or '').strip()}

    @api.model
    def _staff_mail(self, record, key, to, attachments=None, reply_to=None, email_from=None,
                    ctx=None):
        """ONE staff email to ONE reader (a res.users, an hr.employee or an
        address), drawn from the company's catalogue row in the reader's
        language. Returns the mail id, or False when the company has no row
        or there is nowhere to send it (the caller falls back)."""
        rec = record.sudo()
        if isinstance(to, models.BaseModel):
            to = (to.email if 'email' in to._fields else '') or \
                 (to.work_email if 'work_email' in to._fields else '') or ''
        address = (to or '').strip()
        if not address:
            return False
        req = self._pb_staff_req(rec)
        company = (rec.company_id if 'company_id' in rec._fields else False) \
            or (req.company_id if req else False) or self.env.company
        row = self._pb_staff_row(key, company)
        if not row:
            return False
        reader = self._pb_reader(address, rec)
        wanted = reader['lang']
        used = wanted if row._pb_has_lang(wanted) else 'en_US'
        tokens = self._pb_staff_values(rec, key, used, reader, ctx)
        drawn = self._pb_render_staff(row, tokens, used)
        if not drawn['subject'] or not drawn['body']:
            return False
        html = self._pb_email_html(drawn['body'], drawn['button'], drawn['link'], used)
        vals = {'subject': drawn['subject'], 'body_html': html, 'email_to': address,
                'email_from': email_from or self._sender(company), 'auto_delete': False,
                'model': rec._name, 'res_id': rec.id}
        if reply_to:
            vals['reply_to'] = reply_to
        if attachments:
            vals['attachment_ids'] = [(6, 0, list(attachments))]
        return self.env['mail.mail'].sudo().create(vals).id

    @api.model
    def _staff_from_template(self, template, key, res_id, email_values):
        """`send_mail` of a staff template, through the catalogue. One mail
        per address (each reader their own language and greeting)."""
        record = self.env[template.model].sudo().browse(res_id).exists()
        if not record:
            return False
        raw = email_values.get('email_to') or ''
        addresses = [a.strip() for a in re.split(r'[,;]', raw) if a.strip()]
        if not addresses:
            return False
        req = self._pb_staff_req(record)
        company = (record.company_id if 'company_id' in record._fields else False) \
            or (req.company_id if req else False) or self.env.company
        if not self._pb_staff_row(key, company):
            return False
        try:
            sender = template._render_field('email_from', [res_id])[res_id]
        except Exception:               # noqa: BLE001
            sender = ''
        attachments = []
        for cmd in email_values.get('attachment_ids') or []:
            if isinstance(cmd, (list, tuple)) and cmd and cmd[0] == 6:
                attachments += list(cmd[2])
            elif isinstance(cmd, (list, tuple)) and cmd and cmd[0] == 4:
                attachments.append(cmd[1])
            elif isinstance(cmd, int):
                attachments.append(cmd)
        ctx = dict(template.env.context)
        first = False
        for address in addresses:
            mail_id = self._staff_mail(record, key, address, attachments=attachments or None,
                                       reply_to=email_values.get('reply_to'),
                                       email_from=sender or None, ctx=ctx)
            if not mail_id:
                return first
            first = first or mail_id
        return first

    # =====================================================================
    #  The Emails screen — two groups, one editor
    # =====================================================================
    @api.model
    def _pb_is_staff(self, tpl):
        return tpl.audience == 'staff' or tpl.key in STAFF_KEYS

    @api.model
    def _pb_email_row(self, tpl, langs):
        row = super()._pb_email_row(tpl, langs)
        if not self._pb_is_staff(tpl):
            row['audience'] = 'candidate'
            return row
        row.update({
            'audience': 'staff',
            'name': _(STAFF_NAME.get(tpl.key) or row['name']),
            'when': _(STAFF_WHEN[tpl.key]) if STAFF_WHEN.get(tpl.key) else '',
            'tokens': [{'key': t, 'words': _(STAFF_TOKEN_WORDS.get(t) or TOKEN_WORDS.get(t, t))}
                       for t in STAFF_COMMON + STAFF_EXTRA.get(tpl.key, [])],
        })
        return row

    @api.model
    def get_emails(self):
        """Candidate emails (`rows`) and the company's own people's emails
        (`staff`), one editor for both. The hiring team only: a line manager
        who can read the board never opens this screen."""
        if not self._can_recruit():
            raise AccessError(_('This screen is for the hiring team.'))
        company = self.env.company
        Tpl = self.env['pb.hiring.message.template'].sudo()
        if Tpl.search_count([('company_id', '=', company.id), ('key', 'in', STAFF_KEYS)]) \
                < len(STAFF_KEYS):
            seed_staff(self.env, companies=company, fill=False)
        res = super().get_emails()
        langs = res['langs']
        rows = [r for r in res['rows'] if r.get('audience') != 'staff']
        order = {k: i for i, k in enumerate(STAFF_KEYS)}
        staff_tpls = Tpl.search([('company_id', '=', company.id), ('active', '=', True),
                                 ('key', 'in', STAFF_KEYS)])
        seen, staff = set(), []
        for tpl in staff_tpls.sorted(lambda t: (order.get(t.key, 99), t.id)):
            if tpl.key in seen:
                continue
            seen.add(tpl.key)
            staff.append(self._pb_email_row(tpl, langs))
        admin = self.env.user.has_group('base.group_system')
        internal = []
        for xmlid, words in LEGACY_INTERNAL:
            rec = self.env.ref('pb_hiring.' + xmlid, raise_if_not_found=False)
            if rec:
                internal.append({'id': rec.id, 'name': _(words), 'can_open': admin})
        res.update({
            'rows': rows, 'staff': staff, 'internal': internal,
            'missing': sum(1 for r in rows for v in r['langs'].values() if v == 'missing'),
            'staff_missing': sum(1 for r in staff for v in r['langs'].values() if v == 'missing'),
        })
        return res

    @api.model
    def get_setup(self):
        res = super().get_setup()
        emails = res.get('emails')
        if emails:
            for card in res.get('cards', []):
                if card['key'] == 'emails' and emails.get('mail_on'):
                    n, s = len(emails['rows']), len(emails.get('staff') or [])
                    miss = emails['missing'] + emails.get('staff_missing', 0)
                    card['status'] = (_("%(n)s candidate emails, %(s)s to your own people, in "
                                        "every language.", n=n, s=s) if not miss else
                                      _("%(n)s candidate emails, %(s)s to your own people · "
                                        "%(m)s language versions missing", n=n, s=s, m=miss))
        return res

    @api.model
    def _pb_standard(self, key):
        if key in STAFF_EMAILS:
            out = {'en_US': dict(STAFF_EMAILS[key])}
            for lg, words in (STAFF_I18N.get(key) or {}).items():
                out[lg] = dict(words)
            return out
        return super()._pb_standard(key)

    @api.model
    def _pb_check_tokens(self, tpl, subject, body):
        if not self._pb_is_staff(tpl):
            return super()._pb_check_tokens(tpl, subject, body)
        allowed = set(STAFF_COMMON) | set(STAFF_EXTRA.get(tpl.key, []))
        bad = sorted(set(TOKEN_RE.findall((subject or '') + (body or ''))) - allowed)
        if bad:
            raise UserError(_(
                "%(bad)s is not a detail this email can fill. Use one of the chips under "
                "the editor instead.", bad=', '.join('{{%s}}' % b for b in bad)))

    @api.model
    def get_email_preview(self, template_id, lang='en_US', subject=None, body=None, button=None):
        tpl = self._pb_email_tpl({'id': template_id})
        if not self._pb_is_staff(tpl):
            return super().get_email_preview(template_id, lang, subject, body, button)
        if not self._can_recruit():
            raise AccessError(_('This screen is for the hiring team.'))
        text = tpl._pb_text(lang)
        if subject is not None:
            text = {'subject': subject or '', 'body': body or '', 'button': button or ''}
        try:
            self._pb_check_tokens(tpl, text['subject'], text['body'])
            tokens = staff_sample(lang)
            tokens['brand'] = tpl.company_id._hiring_brand()
            drawn = self._pb_render_staff(tpl, tokens, lang, text=text)
            if not drawn['subject'] or not drawn['body']:
                raise UserError(_("The email needs a subject and some words."))
        except UserError as exc:
            return {'ok': False, 'error': str(exc.args[0] if exc.args else exc)}
        return {'ok': True, 'subject': drawn['subject'],
                'html': str(self._pb_email_html(drawn['body'], drawn['button'],
                                                drawn['link'], lang)),
                'candidate': tokens['reader']}


# =========================================================================
#  Automations: the fixed sentences in the reader's language
# =========================================================================
class HiringAutomationRuleF3(models.Model):
    _inherit = 'pb.hiring.automation.rule'

    def _internal_mail(self, email, app, req):
        """The rule's own words are the talent lead's (as typed); the
        sentences the code adds — the subject when none was typed, "Sent by
        the automation", the button — follow the reader's language."""
        Hiring = self.env['pb.hiring']
        record = req or app
        lang = Hiring._pb_reader(email, record)['lang'] if record else 'en_US'
        if lang == 'en_US':
            return super()._internal_mail(email, app, req)
        w = staff_words(lang)
        base = self.env['ir.config_parameter'].sudo().get_param('web.base.url', '').rstrip('/')
        name = (app.partner_name if app else '') or ''
        role = (req.title if req else '') or (app.job_id.name if app else '') or ''
        subject = (self.message_subject or '').strip() or (
            '%s · %s' % (name, role) if name else role or w['hiring'])
        subject = subject.replace('{{name}}', name).replace('{{role}}', role)
        body = (self.message_body or '').strip() or self.name
        body = body.replace('{{name}}', name).replace('{{role}}', role)
        body += '\n\n' + (w['auto_sent'] % self.name)
        html = Hiring._pb_email_html(body, w['board'],
                                     '%s/bizapp/action-pb_hiring.action_pb_hiring_board' % base,
                                     lang)
        company = (req.company_id if req else False) or (app.company_id if app else False) \
            or self.company_id
        target = app or req
        return self.env['mail.mail'].sudo().create({
            'subject': subject, 'body_html': html, 'email_to': email,
            'email_from': Hiring._sender(company), 'auto_delete': False,
            'model': target._name if target else False, 'res_id': target.id if target else False})


# =========================================================================
#  C5 (RF8): a panellist with no email can never be reminded — tell the
#  talent lead at once, once per interview.
# =========================================================================
class HiringInterviewNoEmail(models.Model):
    _inherit = 'pb.hiring.interview'

    pb_noemail_told_at = fields.Datetime(
        string='Talent lead told: a panellist has no email', readonly=True, copy=False)


class HiringFeedbackNoEmail(models.Model):
    _inherit = 'pb.hiring.feedback'

    def _chase(self, manual=False):
        res = super()._chase(manual=manual)
        for row in self:
            if res and row.state == 'pending' and not row._address():
                leg(self.env, 'telling the talent lead opinion %s cannot be chased' % row.id,
                    row._pb_tell_no_email)
        return res

    def _pb_tell_no_email(self):
        """One to-do and one email per talent lead, once per interview,
        naming every panellist on it who has no address and is still due."""
        self.ensure_one()
        interview = self.interview_id.sudo()
        if interview.pb_noemail_told_at:
            return False
        interview.write({'pb_noemail_told_at': fields.Datetime.now()})
        stuck = interview.feedback_ids.sudo().filtered(
            lambda f: f.state == 'pending' and not f._address())
        names = ', '.join(n for n in stuck.mapped('panel_employee_id.name') if n) \
            or (self.panel_employee_id.sudo().name or '')
        Hiring = self.env['pb.hiring']
        told = 0
        for lead in self._lead_uids()[:5]:
            # the to-do in the lead's own language (never a local named `user`
            # around `_()`, RF27)
            env = self.with_context(lang=lead.lang or 'en_US').env
            interview.activity_schedule(
                _TODO,
                summary=env._("Nobody can remind %s", names),
                note=env._("%(who)s interviewed %(candidate)s and has no email address, so no "
                           "reminder can reach them. Ask them in person, or add their work "
                           "email on their employee record. You can also enter the opinion for "
                           "them.", who=names, candidate=interview.candidate_name or ''),
                user_id=lead.id, date_deadline=fields.Date.context_today(self))
            if lead.email and Hiring._staff_mail(self, 'mail_template_feedback_no_email', lead,
                                                 ctx={'pb_panellists': names}):
                told += 1
        return told or True


# =========================================================================
#  The seed — every load (data/rfit_f3.xml) and the 19.0.2.26.0 migration.
#  Never overwrites a row somebody has edited.
# =========================================================================
def seed_staff(env, companies=None, fill=True):
    from .comms_p8 import _seed_lang
    Tpl = env['pb.hiring.message.template'].sudo().with_context(active_test=False, lang='en_US')
    langs = [lg for lg in lang_installed(env) if lg != 'en_US']
    companies = companies or env['res.company'].sudo().search([])
    made = 0
    for company in companies:
        have = set(Tpl.search([('company_id', '=', company.id),
                               ('key', 'in', STAFF_KEYS)]).mapped('key'))
        for i, key in enumerate(STAFF_KEYS):
            if key in have:
                continue
            en = STAFF_EMAILS[key]
            row = Tpl.create({'company_id': company.id, 'key': key, 'audience': 'staff',
                              'name': STAFF_NAME[key], 'subject': en['subject'],
                              'body': en['body'], 'button': en['button'] or False,
                              'sequence': 500 + i * 10})
            for lg in langs:
                words = (STAFF_I18N.get(key) or {}).get(lg)
                if words:
                    row.update_field_translations('subject', {lg: words['subject']})
                    row.update_field_translations('body', {lg: words['body']})
                    if words.get('button'):
                        row.update_field_translations('button', {lg: words['button']})
            made += 1
    # A language switched on after the rows were made: written only where the
    # row still carries the product's English and has none of its own.
    filled = 0
    if langs and fill:
        for key, by_lang in STAFF_I18N.items():
            filled += _seed_lang(env, Tpl.with_context(active_test=False), key,
                                 STAFF_EMAILS[key], by_lang, langs)
    # Rows that predate the audience field keep their key: mark them.
    wrong = Tpl.search([('key', 'in', STAFF_KEYS), ('audience', '!=', 'staff')]) if fill \
        else Tpl.browse()
    if wrong:
        wrong.write({'audience': 'staff'})
    if made or filled:
        _logger.info('pb_hiring F3: %s staff emails made, %s language versions written',
                     made, filled)
    return {'made': made, 'filled': filled}

