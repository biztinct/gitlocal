# -*- coding: utf-8 -*-
"""RFIT F2 (RF-D12) — one line per country, and what that line changes.

WHAT A COUNTRY LINE NOW SAYS. The hiring rule (`pb.hiring.country.rule`)
already named the recruiter, the Talent lead and the cover stand-in. F2 adds
the last four facts a Talent lead used to look for in four other places:

  * **Told when over budget** (`budget_user_ids`) — added to the company's
    all-countries list and the hiring manager's own manager (RF-D4).
  * **Signs offers** (`signer_id`) — the company counter-signatory a NEW
    offer starts with, unless a country offer setup (cost profile) names its
    own when it is applied (that write comes later and wins).
  * **Stage set** (`stage_preset_id`) — the columns a NEW role in the
    country starts with; empty = the preset matching as before.
  * **Office time zone** (`tz`) — the clock a candidate's interview email is
    written in when the candidate has none of their own. Internal people
    keep their own.

Keep-candidate-data months are NOT copied here: the card reads and writes
the existing retention row for the same company and country (RC53).

`_readiness()` is the one place that decides whether a country is ready; the
card, the chip and the tests all read it.
"""

import logging

from odoo import _, api, fields, models
from odoo.addons.base.models.res_partner import _tz_get
from odoo.exceptions import UserError

from .hiring_common import GROUP_ADMIN, GROUP_MANAGER, GROUP_USER, as_id

_logger = logging.getLogger(__name__)

#: The office clock a new line starts with. Any other country takes the
#: first zone the time-zone database lists for it.
COUNTRY_TZ = {
    'IN': 'Asia/Kolkata',
    'VN': 'Asia/Ho_Chi_Minh',
    'ID': 'Asia/Jakarta',
    'SG': 'Asia/Singapore',
}

#: The people on a line. Missing any of them makes a country "almost" (one
#: or two) or "to do" (three or more).
PEOPLE_KEYS = ('recruiter', 'lead', 'standin', 'budget', 'signer')


def default_tz(country, company=None):
    """The office clock for a country: ours, else the zone database's
    first, else the company's own, else nothing."""
    code = ((country.code if country else '') or '').upper()
    if code in COUNTRY_TZ:
        return COUNTRY_TZ[code]
    try:
        import pytz
        zones = pytz.country_timezones.get(code) if code else None
        if zones:
            return zones[0]
    except Exception:                   # noqa: BLE001 — a default never fails
        pass
    return (company.sudo().partner_id.tz if company else False) or False


def usable_user(user, company):
    """An internal, active login allowed into `company`."""
    return bool(user and user.active and not user.share
                and company and company in user.company_ids)


class HiringCountryRuleF2(models.Model):
    _inherit = 'pb.hiring.country.rule'

    budget_user_ids = fields.Many2many(
        'res.users', 'pb_hiring_country_rule_budget_rel', 'rule_id', 'user_id',
        string='Told when a request is over budget',
        domain="[('share', '=', False)]",
        help='Told about an over-budget request in this country, as well as '
             'the company-wide list and the hiring manager\'s own manager.')
    signer_id = fields.Many2one(
        'res.users', string='Signs offers for the company',
        domain="[('share', '=', False)]",
        help='A new offer in this country starts with this person as the '
             'company\'s signer. Nobody: the candidate signs alone.')
    stage_preset_id = fields.Many2one(
        'pb.hiring.stage.preset', string='Stage set', ondelete='set null',
        help='The columns a new role in this country starts with. Empty: '
             'the preset for the department, then the Standard one.')
    tz = fields.Selection(
        _tz_get, string='Office time zone',
        help='Interview times in emails to candidates are written in this '
             'time zone when the candidate has none of their own.')

    @api.model_create_multi
    def create(self, vals_list):
        Country = self.env['res.country'].sudo()
        Company = self.env['res.company'].sudo()
        for vals in vals_list:
            if not vals.get('tz'):
                country = Country.browse(as_id(vals.get('country_id'))).exists()
                company = Company.browse(as_id(vals.get('company_id'))).exists() \
                    or self.env.company
                tz = default_tz(country, company)
                if tz:
                    vals['tz'] = tz
        return super().create(vals_list)

    # ------------------------------------------------------------ readiness
    def _pb_retention_row(self):
        self.ensure_one()
        if not self.country_id:
            return self.env['pb.hiring.retention.rule']
        return self.env['pb.hiring.retention.rule']._for(
            self.company_id, self.country_id)

    def _pb_budget_people(self):
        """This line's own budget people (usable logins only)."""
        self.ensure_one()
        return self.sudo().budget_user_ids.filtered(
            lambda u: usable_user(u, self.company_id))

    def _readiness(self):
        """[{key, ok, state, label, hint}] — the one answer to "is this
        country ready". `state` is ok / warn / missing / info; only the five
        people lines (PEOPLE_KEYS) decide the country's status."""
        self.ensure_one()
        rule = self.sudo()
        company = rule.company_id
        out = []

        def add(key, ok, label, hint, state=None):
            out.append({'key': key, 'ok': bool(ok),
                        'state': state or ('ok' if ok else 'missing'),
                        'label': label, 'hint': '' if ok and not state else hint})

        add('recruiter', usable_user(rule.recruiter_id, company), _('Recruiter'),
            _('Not set — requests wait for a recruiter'))
        add('lead', usable_user(rule.ta_lead_id, company), _('Talent lead'),
            _('Not set — no lead hears of new requests'))
        add('standin', usable_user(rule.cover_hr_fallback_id, company),
            _('Stands in when the Talent lead is away'),
            _('Not set — cover waits while the lead is away'))
        company_budget = company.pb_budget_flag_user_ids.filtered(
            lambda u: usable_user(u, company))
        add('budget', rule._pb_budget_people() or company_budget,
            _('Told when over budget'),
            _('Not set — only the manager above hears'))
        add('signer', usable_user(rule.signer_id, company), _('Signs offers'),
            _('Not set — the candidate signs alone'))
        if rule.country_id:
            own = rule._pb_retention_row()
            months = own.months if own else \
                self.env['pb.hiring.retention.rule']._months_for(company, rule.country_id)
            add('months', True, _('Keep candidate data'),
                '' if own else _('Using the company default of %s months', months),
                state='ok' if own else 'warn')
        else:
            add('months', True, _('Keep candidate data'),
                _('The company default'), state='ok')
        add('stages', True, _('Stage set'),
            rule.stage_preset_id.name or _('Standard'), state='ok')
        return out

    def _pb_status(self, readiness=None):
        """ready (every person set) / almost (one or two missing) / todo."""
        self.ensure_one()
        readiness = readiness if readiness is not None else self._readiness()
        missing = sum(1 for r in readiness
                      if r['key'] in PEOPLE_KEYS and not r['ok'])
        if not missing:
            return 'ready', 0
        return ('almost' if missing <= 2 else 'todo'), missing


# =========================================================================
#  What a country line changes on a role
# =========================================================================
class HiringRequisitionCountryF2(models.Model):
    _inherit = 'pb.hiring.requisition'

    def _pb_country_rule(self):
        """The line that covers this role: its country, else the company's
        own, else the company's "all other countries" line."""
        self.ensure_one()
        rec = self.sudo()
        return self.env['pb.hiring.country.rule'].rule_for(
            rec.company_id, rec.country_id or rec.company_id.country_id)

    # Over budget (RF-D4 + RF-D12): the country's own people join the list.
    def _budget_people(self):
        people = super()._budget_people()
        rule = self._pb_country_rule()
        if rule:
            people |= rule._pb_budget_people()
        return people

    def _budget_named(self):
        named = super()._budget_named()
        rule = self._pb_country_rule()
        if rule:
            named |= rule._pb_budget_people()
        return named

    # Stage set: a NEW role in a country with its own set starts with it.
    # OPENROLE P2: answered as the PRESET (`_pb_default_preset` in board_p1
    # asks this first), so the studio can name the template a role started
    # from; `_pb_default_stage_ids` reads the same answer.
    def _pb_country_preset(self):
        rule = self._pb_country_rule()
        preset = rule.stage_preset_id.sudo() if rule else False
        if preset and preset.active and preset.company_id == self.company_id \
                and preset.stage_ids:
            return preset
        return super()._pb_country_preset()

    def _pb_country_signer(self, country=None):
        rule = (self.env['pb.hiring.country.rule'].with_context(active_test=True).rule_for(
            self.company_id, country) if country else self._pb_country_rule())
        signer = rule.signer_id if rule else self.env['res.users']
        return signer if usable_user(signer, self.company_id) else self.env['res.users']

    def _pb_office_tz(self):
        rule = self._pb_country_rule()
        return (rule.tz if rule else False) or False


class HiringOfferSignerF2(models.Model):
    _inherit = 'pb.hiring.offer'

    @api.model_create_multi
    def create(self, vals_list):
        """A new offer starts with its country's signer. A country offer
        setup applied later writes its own signer over this one (it keeps
        precedence, `offer_cost.action_country_offer_setup`)."""
        # Only look up the candidate's country and this company's active rules.
        Rule = self.env['pb.hiring.country.rule'].sudo()
        for vals in vals_list:
            role = self.env['pb.hiring.requisition'].browse(
                vals.get('requisition_id') or self.env.context.get('default_requisition_id'))
            if not role:
                continue
            if role.pb_reach == 'one':
                vals['pb_hire_country_id'] = role.country_id.id
            elif 'pb_hire_country_id' not in vals:
                app = self.env['hr.applicant'].browse(
                    vals.get('applicant_id') or self.env.context.get('default_applicant_id'))
                country = app.pb_country_id
                matched = country and Rule.search_count([
                    ('company_id', '=', role.company_id.id), ('country_id', '=', country.id),
                    ('active', '=', True)], limit=1)
                vals['pb_hire_country_id'] = country.id if matched else False
            if not vals.get('pb_company_signer_id'):
                probe = self.new({'requisition_id': role.id,
                                  'pb_hire_country_id': vals['pb_hire_country_id']})
                vals['pb_company_signer_id'] = role._pb_country_signer(probe._pb_hire_country()).id
        return super().create(vals_list)

    def _pb_country_defaults(self, country):
        self.ensure_one()
        role = self.requisition_id
        # Letters and costs go stale even when countries share a currency.
        changes = dict(pb_company_signer_id=role._pb_country_signer(country).id,
                       letter_template_id=self._pick_template(role, country).id,
                       pb_cost_profile_id=False, pb_cost_inputs='{}',
                       attachment_id=False, rendered_html=False)
        if not self.line_ids:
            local = role.country_id if role.pb_reach == 'one' else country
            changes['currency_id'] = (local.currency_id or role.currency_id or role.company_id.currency_id).id
        return changes

    def write(self, vals):
        if 'pb_hire_country_id' not in vals:
            return super().write(vals)
        self.check_access('write')
        for offer in self:
            role = offer.requisition_id
            country_id = as_id(vals['pb_hire_country_id']) or False
            if country_id == offer.pb_hire_country_id.id:
                super(HiringOfferSignerF2, offer).write(dict(vals, pb_hire_country_id=country_id))
                continue
            if role.pb_reach == 'one' or offer.state != 'draft':
                raise UserError(_("You can only choose a country on a draft offer for several countries or anywhere."))
            offer._check_signing_edit()
            if country_id and not self.env['res.country'].browse(country_id).exists():
                raise UserError(_("Choose countries from the list."))
            probe = self.new({'requisition_id': role.id, 'pb_hire_country_id': country_id})
            changes = dict(vals, pb_hire_country_id=country_id)
            changes.update(offer._pb_country_defaults(probe._pb_hire_country()))
            if offer.line_ids or vals.get('line_ids'):
                # Never relabel an amount as part of a country edit.
                changes.pop('currency_id', None)
            super(HiringOfferSignerF2, offer).write(changes)
        return True


class HiringInterviewOfficeTz(models.Model):
    _inherit = 'pb.hiring.interview'

    def _pb_tz(self):
        """The clock a CANDIDATE's interview email is written in: their own,
        else the role's country office, else as before (the recruiter's,
        then the company's)."""
        self.ensure_one()
        rec = self.sudo()
        app = rec.applicant_id
        own = False
        if app and 'partner_id' in app._fields:
            own = app.partner_id.tz
        if own:
            return own
        office = rec.requisition_id._pb_office_tz() if rec.requisition_id else False
        return office or super()._pb_tz()


class HiringVisibilityRecommended(models.Model):
    _inherit = 'pb.hiring.visibility.policy'

    #: REC-008. What the hiring manager sees from their own review on, and
    #: what a panellist sees while they interview. Never the expected pay or
    #: other people's scorecards for a panellist.
    RECOMMENDED_MANAGER = ('profile', 'cv', 'portfolio', 'assignment', 'answers',
                           'scorecards', 'expected_pay')
    RECOMMENDED_PANEL = ('profile', 'cv', 'portfolio', 'assignment', 'answers')
    PANEL_STAGE_KEYS = ('assignment', 'discussion_1', 'discussion_2',
                        'discussion_3', 'reference')

    @api.model
    def _pb_recommended_plan(self):
        """[(stage, audience, parts)] — Hiring manager review through
        Post-offer for the manager (in board order, a company's own stages
        in between included); the interview stages for the panel."""
        Stage = self.env['hr.recruitment.stage'].sudo()
        first = Stage._pb_stage('panel_review')
        last = Stage._pb_stage('post_offer')
        plan = []
        if first and last:
            for st in Stage.search([('pb_key', '!=', False),
                                    ('pb_family', '=', 'open')],
                                   order='sequence,id'):
                if first.sequence <= st.sequence <= last.sequence:
                    plan.append((st, 'manager', self.RECOMMENDED_MANAGER))
        for key in self.PANEL_STAGE_KEYS:
            st = Stage._pb_stage(key)
            if st:
                plan.append((st, 'panel', self.RECOMMENDED_PANEL))
        return plan

    @api.model
    def _pb_apply_recommended(self, company):
        """Create the recommended rows for `company` where no row (in use or
        not) exists for that stage and audience. Returns what was created."""
        Policy = self.sudo().with_context(active_test=False)
        existing = {(p.stage_id.id, p.audience) for p in Policy.search([
            ('company_id', '=', company.id), ('group_id', '=', False)])}
        vals_list = []
        for stage, audience, parts in self._pb_recommended_plan():
            if (stage.id, audience) in existing:
                continue
            vals = {'company_id': company.id, 'stage_id': stage.id,
                    'audience': audience}
            vals.update({k: True for k in parts})
            vals_list.append(vals)
            existing.add((stage.id, audience))
        if not vals_list:
            return self.sudo().browse()
        return self.sudo().create(vals_list)


def hiring_team(user):
    """Recruiter, Talent lead or Head of hiring."""
    return bool(user) and any(user.has_group(g) for g in
                              (GROUP_USER, GROUP_MANAGER, GROUP_ADMIN))


def fill_office_clocks(env):
    """RFIT F3 C3 (RF18): a country line with no office time zone gets its
    country's default (`default_tz`, the table F2's seed used). A line that
    has one is never touched. Returns (lines given a clock, lines left
    without one)."""
    Rule = env['pb.hiring.country.rule'].sudo().with_context(active_test=False)
    given = left = 0
    valid = None
    for rule in Rule.search([('tz', '=', False), ('country_id', '!=', False)]):
        if valid is None:
            valid = {k for k, _v in rule._fields['tz']._description_selection(env)}
        tz = default_tz(rule.country_id, rule.company_id)
        if tz and tz in valid:
            rule.write({'tz': tz})
            given += 1
        else:
            left += 1
    return given, left
