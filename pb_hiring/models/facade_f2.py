# -*- coding: utf-8 -*-
"""RFIT F2 — Hiring set-up › Countries, Who sees what, and the three F1
leftovers (RF-D12, REC-008, F2 handover §6).

THE COUNTRIES CARD. One row per country line (the company's "all other
countries" line pinned last), a readiness mark per row, and an editor that
opens in place: one decision per line, saved on change, Undo in the toast.
Every verb is the Talent lead's or the Head of hiring's (`_require_write`);
the hiring team may read; nobody else gets the payload.

WHO SEES WHAT. A read-only grid of the stage policies with one press that
lays the recommended set for the company where nothing is set yet, and an
Undo that takes exactly those rows away again.

THE LEFTOVERS. (a) The referral credit sheet's verb exists (F1); the screen
gets its button. (b) The request's interview steps can be written on the
role's Details tab (`request_steps`) so a send-in refused for them is one
step away. (c) A board move answer carries the fresh cards of the people it
moved, so the "Outcome to log" chip goes before the toast says "Moved".
"""

import logging

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.addons.base.models.res_partner import _tz_get

from .countries_f2 import default_tz, usable_user
from .hiring_common import as_id

_logger = logging.getLogger(__name__)

#: The parts of a candidate, in the order the grid draws them, with the icon.
PART_ICONS = [
    ('profile', 'user'), ('cv', 'fileText'), ('portfolio', 'briefcase'),
    ('assignment', 'listChecks'), ('attachments', 'paperclip'),
    ('answers', 'messageSquare'), ('scorecards', 'star'),
    ('expected_pay', 'wallet'),
]
PART_WORDS = {
    'profile': 'Profile', 'cv': 'CV', 'portfolio': 'Portfolio',
    'assignment': 'Assignment', 'attachments': 'Other files',
    'answers': 'Application answers', 'scorecards': 'Scorecards',
    'expected_pay': 'Expected pay',
}

#: One person per line; the payload key → the rule's field.
PERSON_FIELDS = {
    'recruiter': 'recruiter_id',
    'lead': 'ta_lead_id',
    'standin': 'cover_hr_fallback_id',
    'signer': 'signer_id',
}
SAVE_FIELDS = set(PERSON_FIELDS) | {'budget', 'away', 'months', 'preset', 'tz'}


def _initials(name):
    words = [w for w in (name or '').split() if w]
    return ''.join(w[0] for w in words[:2]).upper() or '?'


class PbHiringCountriesF2(models.AbstractModel):
    _inherit = 'pb.hiring'

    # =====================================================================
    #  Countries — the payload
    # =====================================================================
    @api.model
    def _f2_person(self, user):
        if not user:
            return False
        return {'id': user.id, 'name': user.name or '',
                'initials': _initials(user.name)}

    @api.model
    def _f2_tz_label(self, tz):
        if not tz:
            return ''
        try:
            import pytz
            offset = fields.Datetime.now().replace(tzinfo=pytz.utc).astimezone(
                pytz.timezone(tz)).strftime('%z')
            offset = '%s:%s' % (offset[:3], offset[3:])
        except Exception:               # noqa: BLE001 — a label never fails
            offset = ''
        city = tz.split('/')[-1].replace('_', ' ')
        return '%s (UTC%s)' % (city, offset) if offset else city

    @api.model
    def _f2_tz_choices(self, rule):
        """The country's own zones, the four we ship, the line's current one
        and the company's — a short list, never the 600 of them."""
        zones = []
        code = (rule.country_id.code or '').upper()
        try:
            import pytz
            zones = list(pytz.country_timezones.get(code) or []) if code else []
        except Exception:               # noqa: BLE001
            zones = []
        from .countries_f2 import COUNTRY_TZ
        extra = [rule.tz, rule.company_id.partner_id.tz] + list(COUNTRY_TZ.values()) \
            if not rule.country_id else [rule.tz]
        seen, out = set(), []
        for z in zones + extra + ['UTC']:
            if z and z not in seen:
                seen.add(z)
                out.append({'key': z, 'label': self._f2_tz_label(z)})
        return out

    @api.model
    def _f2_connections(self, company):
        """Three facts for the footer, read-only. Informational: they never
        make a country red; the company's IT connects them."""
        Conn = self.env['pb.hiring.connection'].sudo()

        def on(provider):
            row = Conn._for_company(provider, company)
            return bool(row and row.enabled and row.check_ok)
        calendar = on('google') or on('microsoft')
        esign = on('docusign')
        mail = bool(self.env['ir.mail_server'].sudo().search_count(
            [('active', '=', True)]))
        return [
            {'key': 'calendar', 'ok': calendar, 'icon': 'calendar',
             'label': _('Calendar connected') if calendar else _('Calendar not connected')},
            {'key': 'esign', 'ok': esign, 'icon': 'stamp',
             'label': _('E-signature connected') if esign else _('E-signature not connected')},
            {'key': 'mail', 'ok': mail, 'icon': 'mail',
             'label': _('Email sending on') if mail else _('Email sending not set up')},
        ]

    @api.model
    def _f2_row(self, rule, connections):
        rule = rule.sudo()
        company = rule.company_id
        readiness = rule._readiness()
        status, missing = rule._pb_status(readiness)
        own_ret = rule._pb_retention_row()
        Ret = self.env['pb.hiring.retention.rule']
        company_months = (company.pb_retention_months or 0) or 12
        months = own_ret.months if own_ret else (
            Ret._months_for(company, rule.country_id) if rule.country_id
            else company_months)
        company_budget = company.pb_budget_flag_user_ids.filtered(
            lambda u: usable_user(u, company))
        return {
            'id': rule.id,
            'country_id': rule.country_id.id or False,
            'country': rule.country_id.name or _('All other countries'),
            'code': (rule.country_id.code or '').upper() or '·',
            'fallback': not rule.country_id,
            'status': status,
            'missing': missing,
            'status_label': _('Ready') if status == 'ready' else (
                _('1 to fill') if missing == 1 else _('%s to fill', missing)),
            'recruiter': self._f2_person(rule.recruiter_id),
            'lead': self._f2_person(rule.ta_lead_id),
            'standin': self._f2_person(rule.cover_hr_fallback_id),
            'away_from': str(rule.ta_absent_from or ''),
            'away_until': str(rule.ta_absent_until or ''),
            'budget': [self._f2_person(u) for u in rule._pb_budget_people()],
            'company_budget': company_budget.mapped('name'),
            'signer': self._f2_person(rule.signer_id),
            'months': months,
            'months_own': bool(own_ret),
            'company_months': company_months,
            'preset_id': rule.stage_preset_id.id or False,
            'preset': rule.stage_preset_id.name or '',
            'tz': rule.tz or '',
            'tz_label': self._f2_tz_label(rule.tz),
            'tz_choices': self._f2_tz_choices(rule),
            'readiness': readiness,
            'connections': connections,
        }

    @api.model
    def _f2_suggested_countries(self, company):
        """The company's own country, its sister companies' countries and
        the countries its roles name: offered first in "Add a country"."""
        ids = []
        for c in (company | self.env.companies):
            if c.sudo().partner_id.country_id:
                ids.append(c.sudo().partner_id.country_id.id)
        roles = self.env['pb.hiring.requisition'].sudo().search_read(
            [('company_id', '=', company.id), ('country_id', '!=', False)],
            ['country_id'], limit=500)
        ids += [r['country_id'][0] for r in roles if r.get('country_id')]
        out = []
        for i in ids:
            if i not in out:
                out.append(i)
        return out

    @api.model
    def get_countries(self):
        """Hiring set-up › Countries. The hiring team reads; the Talent lead
        and the Head of hiring change (`can_edit`)."""
        if not self._can_recruit():
            raise AccessError(_("The countries list is for the hiring team."))
        company = self.env.company
        Rule = self.env['pb.hiring.country.rule'].sudo()
        rules = Rule.search([('company_id', '=', company.id)])
        rules = rules.sorted(lambda r: (not r.country_id, r.country_id.name or ''))
        connections = self._safe(lambda: self._f2_connections(company), default=[])
        rows = [self._f2_row(r, connections) for r in rules]
        ready = sum(1 for r in rows if r['status'] == 'ready')
        taken = set(rules.with_context(active_test=False).search(
            [('company_id', '=', company.id)]).mapped('country_id').ids)
        archived = {r.country_id.id: r.id for r in Rule.with_context(
            active_test=False).search([('company_id', '=', company.id),
                                       ('active', '=', False)])}
        suggested = self._f2_suggested_countries(company)
        countries = self.env['res.country'].sudo().search([])
        choices = [{'id': c.id, 'name': c.name or '', 'code': (c.code or '').upper(),
                    'suggested': c.id in suggested,
                    'removed': c.id in archived}
                   for c in countries if c.id not in taken or c.id in archived]
        choices.sort(key=lambda c: (not c['suggested'], c['name']))
        home = company.sudo().partner_id.country_id
        presets = self.env['pb.hiring.stage.preset'].sudo().search(
            [('company_id', '=', company.id), ('is_standard', '=', False)])
        return {
            'can_edit': bool(self._can_write()),
            'company': company.name or '',
            'home': {'id': home.id, 'name': home.name} if home else False,
            'rows': rows,
            'ready': ready,
            'total': len(rows),
            'chip': _('%(ready)s of %(total)s ready', ready=ready, total=len(rows))
            if rows else _('Not set up yet'),
            'has_fallback': any(r['fallback'] for r in rows),
            'fallback_removed': any(not r.country_id for r in Rule.with_context(
                active_test=False).search([('company_id', '=', company.id),
                                           ('active', '=', False)])),
            'add_choices': choices,
            'presets': [{'id': p.id, 'name': p.name or ''} for p in presets],
            'me': self._f2_person(self.env.user)
            if usable_user(self.env.user, company) else False,
        }

    # =====================================================================
    #  Countries — the verbs
    # =====================================================================
    @api.model
    def _f2_rule(self, payload):
        self._require_write()
        rule = self.env['pb.hiring.country.rule'].sudo().with_context(
            active_test=False).browse(as_id(payload.get('id'))).exists()
        if not rule or rule.company_id != self.env.company:
            raise UserError(_("That country is no longer on the list. Reload "
                              "the page."))
        return rule

    @api.model
    def _f2_user(self, value, company, allow_empty=True):
        uid = as_id(value)
        if not uid:
            if allow_empty:
                return self.env['res.users']
            raise UserError(_("Pick somebody."))
        user = self.env['res.users'].sudo().browse(uid).exists()
        if not usable_user(user, company):
            raise UserError(_(
                "%(who)s cannot be picked: only people with a login in "
                "%(company)s can.", who=user.name or _('That person'),
                company=company.name or ''))
        return user

    @api.model
    def _f2_where(self, rule):
        return rule.country_id.name or _('all other countries')

    def _act_country_people(self, payload):
        """Search the company's internal logins by name (the pickers). The
        hiring team comes first."""
        self._require_write()
        company = self.env.company
        q = (payload.get('q') or '').strip()
        domain = [('share', '=', False), ('active', '=', True),
                  ('company_ids', 'in', company.id)]
        if q:
            domain.append(('name', 'ilike', q))
        users = self.env['res.users'].sudo().search(domain, order='name', limit=40)
        from .countries_f2 import hiring_team
        rows = [{'id': u.id, 'name': u.name or '', 'initials': _initials(u.name),
                 'hiring': hiring_team(u)} for u in users]
        rows.sort(key=lambda r: (not r['hiring'], r['name']))
        return {'rows': rows[:8]}

    def _act_country_add(self, payload):
        self._require_write()
        company = self.env.company
        Rule = self.env['pb.hiring.country.rule'].sudo().with_context(active_test=False)
        fallback = bool(payload.get('fallback'))
        country = self.env['res.country'].sudo().browse(
            as_id(payload.get('country_id'))).exists()
        if not fallback and not country:
            raise UserError(_("Pick a country."))
        domain = [('company_id', '=', company.id),
                  ('country_id', '=', False if fallback else country.id)]
        where = _('all other countries') if fallback else country.name
        old = Rule.search(domain, limit=1)
        if old and old.active:
            raise UserError(_("%s already has its line. Change it there.",
                              where[:1].upper() + where[1:]))
        recruiter = self._f2_user(payload.get('recruiter_id'), company,
                                  allow_empty=bool(old))
        if old:
            vals = {'active': True}
            if recruiter:
                vals['recruiter_id'] = recruiter.id
            old.write(vals)
            return {'id': old.id, 'note': _(
                "%s is back, with the people it had before.",
                where[:1].upper() + where[1:])}
        rule = Rule.create({
            'company_id': company.id,
            'country_id': False if fallback else country.id,
            'recruiter_id': recruiter.id,
            'tz': default_tz(country, company) if country else
            (company.partner_id.tz or False),
        })
        return {'id': rule.id, 'note': _(
            "%s added. Fill the lines that are not set.",
            where[:1].upper() + where[1:])}

    def _act_country_save(self, payload):
        """One line of one country. Returns `before` (the value to send back
        for Undo) and the line's new readiness."""
        rule = self._f2_rule(payload)
        company = rule.company_id
        field = payload.get('field')
        if field not in SAVE_FIELDS:
            raise UserError(_("That is not something this card can change."))
        value = payload.get('value')
        where = self._f2_where(rule)
        before = None
        if field in PERSON_FIELDS:
            fname = PERSON_FIELDS[field]
            user = self._f2_user(value, company, allow_empty=(field != 'recruiter'))
            if field == 'recruiter' and not user:
                raise UserError(_("A country needs a recruiter. Pick another "
                                  "person instead."))
            before = rule[fname].id or False
            rule.write({fname: user.id or False})
        elif field == 'budget':
            ids = value if isinstance(value, (list, tuple)) else []
            users = self.env['res.users']
            for uid in ids:
                users |= self._f2_user(uid, company)
            before = rule.budget_user_ids.ids
            rule.write({'budget_user_ids': [(6, 0, users.ids)]})
        elif field == 'away':
            value = value or {}
            start = fields.Date.to_date(value.get('from') or False) if isinstance(value, dict) else False
            stop = fields.Date.to_date(value.get('until') or False) if isinstance(value, dict) else False
            if bool(start) != bool(stop):
                raise UserError(_("Give both away dates, or neither."))
            if start and stop < start:
                raise UserError(_("The last away day comes after the first."))
            before = {'from': str(rule.ta_absent_from or ''),
                      'until': str(rule.ta_absent_until or '')}
            rule.write({'ta_absent_from': start or False,
                        'ta_absent_until': stop or False})
        elif field == 'months':
            before = self._f2_save_months(rule, value)
        elif field == 'preset':
            preset = self.env['pb.hiring.stage.preset'].sudo().browse(
                as_id(value)).exists()
            if preset and preset.company_id != company:
                raise UserError(_("That stage set belongs to another company."))
            before = rule.stage_preset_id.id or False
            rule.write({'stage_preset_id': preset.id or False})
        elif field == 'tz':
            tz = (value or '').strip() if isinstance(value, str) else ''
            valid = dict(_tz_get(rule))
            if tz and tz not in valid:
                raise UserError(_("That time zone is not one this system knows."))
            before = rule.tz or False
            rule.write({'tz': tz or False})
        return {'id': rule.id, 'field': field, 'before': before,
                'note': _("Saved for %s.", where)}

    @api.model
    def _f2_save_months(self, rule, value):
        """Keep-candidate-data months live on the retention row for the same
        company and country (RC53). The "all other countries" line's months
        are the company's own number. `value` False takes a country back to
        the company's number. Returns the value Undo sends back."""
        company = rule.company_id
        months = None
        if value not in (False, None, ''):
            try:
                months = int(value)
            except (TypeError, ValueError):
                raise UserError(_("Type the months as a number."))
            if not 1 <= months <= 120:
                raise UserError(_("Keep candidate data for between 1 and 120 months."))
        if not rule.country_id:
            if months is None:
                raise UserError(_("Every other country needs a number of months."))
            before = company.pb_retention_months or 12
            company.sudo().write({'pb_retention_months': months})
            return before
        Ret = self.env['pb.hiring.retention.rule'].sudo()
        own = Ret._for(company, rule.country_id)
        before = own.months if own else False
        if months is None:
            if own:
                own.unlink()
            return before
        if own:
            own.write({'months': months})
        else:
            Ret.create({'company_id': company.id, 'country_id': rule.country_id.id,
                        'months': months})
        return before

    def _act_country_remove(self, payload):
        rule = self._f2_rule(payload)
        rule.write({'active': False})
        where = self._f2_where(rule)
        return {'id': rule.id, 'note': _(
            "%s is off the list. Roles there keep their recruiter.",
            where[:1].upper() + where[1:])}

    def _act_country_restore(self, payload):
        rule = self._f2_rule(payload)
        rule.write({'active': True})
        where = self._f2_where(rule)
        return {'id': rule.id, 'note': _("%s is back.", where[:1].upper() + where[1:])}

    # =====================================================================
    #  Who sees what
    # =====================================================================
    @api.model
    def _f2_visibility(self):
        company = self.env.company
        Policy = self.env['pb.hiring.visibility.policy'].sudo()
        rows = Policy.search([('company_id', '=', company.id)])
        Stage = self.env['hr.recruitment.stage'].sudo()
        stages = Stage.search([('pb_key', '!=', False), ('pb_family', '!=', 'closed')],
                              order='sequence,id')
        grid = []
        for st in stages:
            cell = {}
            for aud in ('manager', 'panel'):
                hit = rows.filtered(lambda p, st=st, aud=aud: p.stage_id == st
                                    and p.audience == aud)
                cell[aud] = [k for k, _i in PART_ICONS if any(p[k] for p in hit)] \
                    if hit else None
            if cell['manager'] is None and cell['panel'] is None and \
                    st.pb_key in ('screening', 'shortlist', 'joined'):
                continue
            grid.append({'id': st.id, 'name': st.name or '', 'manager': cell['manager'],
                         'panel': cell['panel']})
        groups = len(rows.filtered(lambda p: p.audience == 'group'))
        n = len(rows)
        return {
            'empty': not n,
            'count': n,
            'groups': groups,
            'grid': grid,
            'parts': [{'key': k, 'icon': i, 'label': _(PART_WORDS[k])}
                      for k, i in PART_ICONS],
            'chip': _('Shares only') if not n else (
                _('1 stage rule') if n == 1 else _('%s stage rules', n)),
            'can_edit': bool(self._can_write()),
        }

    def _act_visibility_recommended(self, payload):
        self._require_write()
        made = self.env['pb.hiring.visibility.policy']._pb_apply_recommended(
            self.env.company)
        if not made:
            return {'ids': [], 'note': _("Every stage already has its rule. "
                                         "Nothing was added.")}
        return {'ids': made.ids, 'note': _(
            "The recommended set is in use: %s stage rules.", len(made))}

    def _act_visibility_undo(self, payload):
        self._require_write()
        ids = [as_id(i) for i in payload.get('ids') or [] if as_id(i)]
        rows = self.env['pb.hiring.visibility.policy'].sudo().with_context(
            active_test=False).browse(ids).exists().filtered(
                lambda p: p.company_id == self.env.company)
        n = len(rows)
        rows.unlink()
        return {'ids': [], 'note': _("Taken back: %s stage rules. Shares decide "
                                     "again.", n)}

    # =====================================================================
    #  The set-up page: two cards, first in the list
    # =====================================================================
    @api.model
    def get_setup(self):
        res = super().get_setup()
        cards = res.get('cards') or []
        if self._can_recruit():
            countries = self._safe(lambda: self.get_countries(), default=None)
            res['countries'] = countries
            res['visibility'] = self._safe(lambda: self._f2_visibility(), default=None)
            country_card = {
                'key': 'countries', 'title': _('Countries'), 'icon': 'globe',
                'status': _('Who looks after hiring in each country'),
                'chip': (countries or {}).get('chip') or '',
                'chip_tone': 'ok' if countries and countries['total']
                and countries['ready'] == countries['total'] else 'amber',
                'action': False, 'inline': True}
            vis = res['visibility'] or {}
            vis_card = {
                'key': 'visibility', 'title': _('Who sees what'), 'icon': 'eye',
                'status': _('What a manager and a panellist see, stage by stage'),
                'chip': vis.get('chip') or '', 'chip_tone': '' if vis.get('count') else 'amber',
                'action': False, 'inline': True}
            cards = [country_card, vis_card] + [c for c in cards if c.get('key') not in
                                                ('countries', 'visibility')]
        res['cards'] = cards
        return res

    # =====================================================================
    #  The doors that used to open the raw "Hiring rules" list
    # =====================================================================
    def _act_open_rules(self, payload):
        """The board's "Hiring rules" button and the no-recruiter notice now
        open Hiring set-up › Countries. The raw list stays for system
        administrators (its action is theirs only)."""
        action = self.env['ir.actions.actions']._for_xml_id(
            'pb_hiring.action_pb_hiring_countries')
        if payload.get('country_id'):
            action['context'] = {'pb_setup_focus': 'countries',
                                 'pb_setup_country': as_id(payload['country_id'])}
        return action

    # =====================================================================
    #  The offer: who signs for the company
    # =====================================================================
    def _offer_row(self, offer, full=False):
        row = super()._offer_row(offer, full=full)
        try:
            so = offer.sudo()
            signer = so.pb_company_signer_id
            req = so.requisition_id
            country = so._pb_hire_country()
            if full and req.pb_reach != 'one' and self._can_recruit(req):
                row['hire_country_id'] = so.pb_hire_country_id.id
                row['hire_countries'] = so.pb_hire_country_options
                row['salary_currencies'] = (so.salary_currency_ids | so.currency_id).sorted('name').read(['name'])
                row['currency_id'] = so.currency_id.id
            row['signer'] = {
                'name': signer.name or '',
                'set': bool(signer),
                'country_id': country.id if country else False,
                'can_setup': bool(self._can_write()),
            }
        except Exception:               # noqa: BLE001 — a line is a courtesy
            _logger.info('pb_hiring: no signer line for offer %s', offer.id,
                         exc_info=True)
        return row

    # =====================================================================
    #  The scheduling sheet: the office's clock
    # =====================================================================
    @api.model
    def get_schedule_defaults(self, applicant_id, step_id=None, mode=None):
        res = super().get_schedule_defaults(applicant_id, step_id=step_id, mode=mode)
        try:
            app = self.env['hr.applicant'].sudo().browse(as_id(applicant_id)).exists()
            req = app.pb_requisition_id if app else False
            tz = req._pb_office_tz() if req else False
            if tz:
                country = req.country_id or req.company_id.country_id
                res['office'] = {'tz': tz, 'country': country.name or ''}
        except Exception:               # noqa: BLE001
            _logger.info('pb_hiring: no office clock for %s', applicant_id,
                         exc_info=True)
        return res

    # =====================================================================
    #  §6b — the request's interview steps, from the Details tab
    # =====================================================================
    @api.model
    def _request_block(self, req):
        block = super()._request_block(req)
        try:
            rec = req.sudo()
            words = dict((k, w) for k, _ok, w in rec._request_checklist())
            block['missing_steps'] = bool(words.get('rounds')) and bool(block.get('missing'))
            block['focus'] = rec._page_focus()
            block['can_steps'] = bool(block.get('can_send_in')) or bool(self._can_recruit())
        except Exception:               # noqa: BLE001
            _logger.info('pb_hiring: no steps facts for %s', req.id, exc_info=True)
        return block

    def _act_request_steps(self, payload):
        """What each discussion should find out, written on the role's
        Details tab. The same three lines the manager's emailed page has,
        saved the same way (`_save_focus`)."""
        req = self._get(payload)
        rec = req.sudo()
        if not (self._can_recruit() or rec._may_send_in(self.env.user)):
            raise AccessError(_("Interview steps are written by the hiring team "
                                "or the manager the request was asked of."))
        focus = {k: str(payload.get(k) or '').strip()[:600]
                 for k in ('focus_1', 'focus_2', 'focus_3') if k in payload}
        if not any(focus.values()):
            raise UserError(_("Write what the first discussion should find out."))
        rec._save_focus(focus)
        missing = rec._missing_for_send_in()
        return {'id': req.id, 'missing': missing,
                'note': _("Interview steps saved. It can be sent in now.")
                if not missing else _("Interview steps saved. Still to fill in: %s.",
                                      ', '.join(missing))}

    # =====================================================================
    #  §6c — a move answer carries the moved people's fresh cards
    # =====================================================================
    def _act_journey_stage(self, payload):
        res = super()._act_journey_stage(payload)
        if not isinstance(res, dict) or res.get('locked') or res.get('ok') is False:
            return res
        try:
            ids = [m.get('id') for m in res.get('moved') or [] if m.get('id')]
            if ids:
                apps = self.env['hr.applicant'].sudo().with_context(
                    active_test=False).browse(ids).exists()
                cards = {}
                for req in apps.mapped('pb_requisition_id'):
                    mine = apps.filtered(lambda a, r=req: a.pb_requisition_id == r)
                    for card in self.with_context(pb_hiring_app_ids=mine.ids)._candidates(req):
                        cards[card['id']] = card
                res['cards'] = cards
        except Exception:               # noqa: BLE001 — the move already happened
            _logger.info('pb_hiring: no fresh cards after a move', exc_info=True)
        return res
